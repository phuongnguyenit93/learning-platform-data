# Lập phương án vận hành khi cả cache và nguồn đều chậm

## 1. Tình huống: cache không lỗi hẳn, nguồn cũng chưa chết, nhưng mọi request đều chậm

Một API danh mục trong ứng dụng Spring Boot thường có đường đọc:

```text
Client -> Spring Controller -> Caffeine L1
                                |
                                +-> Redis L2 -> Database / API nguồn
```

Trong trạng thái khỏe:

- Caffeine L1 hit trong bộ nhớ JVM, nhanh nhưng dung lượng nhỏ và không chia sẻ giữa pod.
- Redis L2 trả một snapshot gần đây; nhiều pod dùng chung dữ liệu đã được serialize.
- Database hoặc API nguồn chỉ được gọi khi cache miss, bị invalidated hoặc cần kiểm tra tính đúng đắn.

Bây giờ giả sử:

```text
Redis GET p99:          15 ms -> 450 ms
Database SELECT p99:    25 ms -> 900 ms
API deadline:           1.000 ms
Traffic:                4.000 requests/s
L1 hit rate:            30%
```

Các số trên **chỉ minh họa**. Khi một request miss L1, nó chờ Redis; Redis quá chậm thì request có thể chuyển sang database, nhưng database cũng đang quá tải. Nếu mỗi tầng timeout sau 800 ms rồi retry hai lần, thời gian xử lý vượt xa deadline user, pool thread/connection bị chiếm, request mới xếp hàng, cuối cùng **cả service sụp dù cache và nguồn chưa thực sự mất kết nối**.

Vấn đề ở đây không chỉ là “cache hit rate thấp”, mà là **dual slowness / correlated degradation**: cả cache lẫn nguồn không cung cấp dữ liệu đủ nhanh trong thời gian và tải cho phép. Một phương án chịu lỗi đúng phải quản lý **toàn bộ ngân sách thời gian, tài nguyên và tính đúng đắn của dữ liệu**.

Bài thuộc chương **Khả năng chịu lỗi** của module **DATA_CACHING**: học thiết kế cache để giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán; áp dụng Caffeine, Redis, Spring Cache và đo hiệu quả vận hành. Trọng tâm là **lập kế hoạch vận hành khi cả đường cache và đường source đều chậm**, không chỉ cấu hình một timeout cho Redis.

Sau bài học, bạn có thể:

1. Phân biệt **cache miss, cache timeout, cache overload, source overload và dữ liệu stale**.
2. Xây request deadline chung, phân bổ thời gian cho L1/L2/source thay vì cộng nhiều timeout.
3. Định nghĩa **degraded mode theo loại dữ liệu**, có thể trả stale hay phải fail-closed.
4. Dùng single-flight, bulkhead, bounded queue, rate limit, circuit breaker và load shedding đúng tầng.
5. Không để retry/cancellation làm tăng số tác vụ nguồn hoặc gây cache stampede.
6. Triển khai nguyên tắc với Spring, Caffeine, Redis và client database/API có timeout thật.
7. Đo p95/p99, in-flight work, saturation, stale age, origin QPS, lỗi và chi phí khi failover.
8. Viết game-day/fault test, runbook giảm tải, kế hoạch phục hồi tránh thundering herd.

## 2. “Chậm” khác “lỗi” và khác “không có dữ liệu”

Ba loại kết quả không được trộn:

| Trạng thái | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Cache hit hợp lệ** | Redis trả `ProductView` revision 42, chưa quá freshness limit | Có dữ liệu dùng được theo hợp đồng |
| **Cache miss** | Key không tồn tại hoặc đã expire | Cần nguồn hoặc một lớp khác |
| **Cache slow/timeout** | Redis không trả trong ngân sách được cấp | Chưa biết key có tồn tại; không được kết luận là miss |
| **Cache invalid/stale** | Có value nhưng schema/tenant/revision/age không đạt | Không được dùng cho thao tác đòi dữ liệu mới hơn |
| **Source not found** | DB/API xác nhận 404/không có record | Một kết quả nghiệp vụ có thể negative-cache theo policy |
| **Source slow/timeout** | SQL chờ lock, pool hoặc network timeout | Không biết nguồn đã xử lý đến đâu; khác not found |
| **Source error** | 503, SQL connection failure | Có thể kích hoạt fallback nếu policy cho phép |
| **Overload rejection** | Semaphore/queue hết permit | Service chủ động từ chối để tránh sụp dây chuyền |

**Nguyên tắc:** Một `TimeoutException` từ Redis không biến key thành absent; một `TimeoutException` từ database không chứng minh SKU không tồn tại. Nếu cache kết quả lỗi thành null hoặc negative hit, một sự cố tạm thời có thể biến thành “không có dữ liệu” tồn tại nhiều phút.

### 2.1. Tại sao chậm nguy hiểm hơn lỗi nhanh?

Khi Redis từ chối kết nối ngay, application có thể đổi nhánh nhanh và bảo vệ nguồn. Khi Redis **treo 800 ms**, mỗi request giữ thread/future, socket và đôi khi connection pool slot. Nhiều request đang chờ có thể tạo:

```text
Latency tăng
  -> in-flight requests tăng
  -> hàng đợi tăng
  -> thời gian chờ còn tăng
  -> timeout và retry tăng
  -> số request thực sự tới cache/DB tăng
  -> thêm latency
```

Đây là vòng **positive feedback của overload**. Giải pháp không chỉ tăng timeout vì “hệ thống cần thời gian”; tăng timeout vô hạn thường làm tình hình xấu hơn.

## 3. Mô hình ba ngân sách: thời gian, tải và độ cũ cho phép

Một quyết định degrade cần đồng thời trả lời:

**Ngân sách thời gian:** Request còn bao nhiêu mili giây trước khi khách hoặc API gateway bỏ cuộc?

**Ngân sách tải:** Redis/source còn chấp nhận bao nhiêu request, connection, transaction, loader và memory?

**Ngân sách độ cũ:** Business có cho phép trả snapshot cũ không, và cũ đến mức nào?

```mermaid
flowchart TD
    A["Request đến có deadline"] --> B{"Caffeine L1 có value hợp lệ?"}
    B -->|Có| C["Trả fresh"]
    B -->|Không| D{"Cache L2 còn budget & capacity?"}
    D -->|Có| E["Redis GET có timeout riêng"]
    D -->|Không| F["Bỏ qua L2 chậm / reject hoặc fallback"]
    E -->|Fresh hit| C
    E -->|Miss/timeout| G{"Nguồn còn budget & load permit?"}
    F --> G
    G -->|Có| H["DB/API load có deadline"]
    G -->|Không| I{"Stale hợp lệ theo nghiệp vụ?"}
    H -->|Fresh result| J["Publish version-safe, trả mới"]
    H -->|Timeout/error| I
    I -->|Có| K["Trả stale được gắn nhãn/đo tuổi"]
    I -->|Không| L["Trả degraded/error nhanh, không giữ queue vô hạn"]
```

Sơ đồ là **hợp đồng ý định**, không bắt buộc phải thử Redis rồi DB trong mọi request. Nếu Redis đang trong circuit-open và DB sắp overload, có thể bỏ qua cả hai và trả một bản dữ liệu cũ có kiểm soát, hoặc từ chối sớm nếu không đủ điều kiện.

### 3.1. Phải biết rõ đối tượng nào được phép stale

Ví dụ:

| Use case | Trả stale khi Redis và nguồn đều chậm? | Điều kiện |
| --- | --- | --- |
| Trang danh mục công khai | Có thể | Snapshot đúng version/locale, còn trong giới hạn độ cũ |
| Bài viết/metadata công khai ít đổi | Có thể | Không bị gỡ/thu hồi, đã xác định stale budget |
| Dashboard thống kê theo phút | Có thể | Gắn `dataAsOf` và cảnh báo số liệu chậm |
| Giá tham khảo trên trang sản phẩm | Có thể rất thận trọng | Hiển thị là tham khảo, checkout tính lại |
| Giá chốt order/payment | Không dùng stale tùy tiện | Quote/nguồn có thẩm quyền và điều khoản còn hiệu lực |
| Số dư, quyền truy cập, token revocation | Thường fail-closed | Tính đúng đắn/bảo mật cao hơn availability |
| Inventory reservation/khuyến mãi quota | Không dùng cache để commit | Atomic validation và transaction/ledger |

**Không có một chế độ fallback áp dụng cho toàn service.** L1 có thể phục vụ snapshot công khai, nhưng nguồn chậm không phải lý do được bỏ qua authorization hoặc ghi nhận tiền sai.

## 4. Deadline end-to-end: giới hạn chung thay vì cộng timeout

Giả sử API phải phản hồi trong 800 ms. Một cách sai là:

```text
Redis timeout:         500 ms
Redis retry:           500 ms
Database timeout:    1.000 ms
Database retry:      1.000 ms
JSON/response:         50 ms
----------------------------
Tổng xấu nhất:       3.050 ms
```

Timeout được cấu hình riêng ở mỗi client **không tự phối hợp**. Khi các tầng chậm cùng lúc, tổng latency vượt deadline gấp nhiều lần.

Một ví dụ phân bổ ngân sách:

```text
API hard deadline:        800 ms
Edge/network/serialization reserve: 80 ms
Business logic reserve:   40 ms
L2 Redis attempt budget: 100 ms
Origin attempt budget:   450 ms
Remaining guard margin:  130 ms
```

Đây là con số **minh họa**, phải đo p95/p99 thật và network topology. Không nhất thiết luôn đợi 100 ms rồi mới thử source: có thể **bypass L2 khi circuit open** hoặc dùng parallel/hedged read có kiểm soát khi đã đánh giá tải.

### 4.1. Bất biến deadline

```text
requestEndTime = monotonicNow() + hardDeadline
remaining = requestEndTime - monotonicNow()

before any blocking operation:
  if remaining <= safetyMargin: reject or serve valid fallback

for each hop:
  hopBudget <= remaining - responseReserve
```

**Không reset deadline khi chuyển từ Redis sang database hoặc khi retry.** Một request đã tiêu 500 ms đợi cache không được mặc nhiên cấp mới 800 ms cho nguồn.

### 4.2. Dùng clock đơn điệu cho thời gian chờ trong JVM

`System.nanoTime()` đo khoảng thời gian trôi, phù hợp tính remaining budget; `Instant.now()` là wall clock, có thể nhảy do NTP hoặc đồng bộ hệ thống. Với deadline **trong cùng JVM**, dùng monotonic elapsed time. Nếu truyền deadline xuyên HTTP service, cần chuẩn giao thức/phân tích clock skew và phân bổ duration nhận được, không bê nguyên giá trị `nanoTime` giữa máy.

## 5. Hàng đợi là một phần của độ trễ, không phải “miễn phí”

Một request mất 800 ms không nhất thiết vì Redis/DB thật sự chạy 800 ms:

```text
Waiting in servlet worker queue          100 ms
Waiting for Redis connection              90 ms
Redis network roundtrip                  150 ms
Waiting for DB pool permit               180 ms
SQL execution                             95 ms
JSON mapping/response                     25 ms
-----------------------------------------------
Total                                     640 ms
```

Nếu chỉ đo thời gian `redisTemplate.opsForValue().get` mà không tách pool wait/network/deserialize, có thể bỏ sót saturation thực. Tương tự, SQL query thực 20 ms nhưng Hikari pool acquisition mất 700 ms nghĩa là **nguồn request path vẫn chậm**, có thể do pool exhaustion/lock contention/upstream overload.

### 5.1. Little’s Law để ước lượng concurrent work

Với hệ tương đối ổn định, số tác vụ đang tồn tại có quan hệ gần đúng:

\[
L = \lambda W
\]

Trong đó `L` là concurrent requests trung bình, `λ` là throughput requests/s và `W` là thời gian request trung bình (giây).

Nếu 2.000 req/s và mean latency từ 0,05 lên 0,5 giây:

```text
Trước:  L ≈ 2.000 × 0,05 = 100 requests in flight
Sau:    L ≈ 2.000 × 0,5  = 1.000 requests in flight
```

Giả định throughput vẫn giữ và hệ chưa sụp. Khi nguồn bị saturation mạnh, queue có thể tăng không giới hạn và công thức ổn định không còn áp dụng trực tiếp. Điểm chính: latency tăng 10 lần có thể làm **số công việc đang giữ tài nguyên tăng 10 lần**.

### 5.2. Không định cỡ thread pool từ CPU cores đơn thuần

I/O-bound service có thể cần nhiều concurrent waits hơn CPU-bound service, nhưng không thể tăng thread pool vô hạn: mỗi task giữ stack/memory, context switching và connection demand. Cần đo capacity thực của **Redis, DB, JVM executor và downstream** cùng lúc; giới hạn theo điểm nghẽn, không theo một metric CPU duy nhất.

## 6. Ma trận hai chiều: cache chậm và nguồn chậm

| Cache | Source | Phương án có thể chọn | Rủi ro |
| --- | --- | --- | --- |
| Nhanh, fresh hit | Chậm | Trả từ cache ngay | Freshness/version vẫn phải đúng |
| Nhanh, miss | Nhanh | Load source, populate cache nếu được phép | Cache stampede nếu đồng thời nhiều miss |
| Nhanh, stale | Chậm | Stale fallback trong hard budget hoặc fail-closed | Sai nghiệp vụ nếu stale quá hạn |
| Chậm | Nhanh | Cache timeout nhanh, bypass/skip cache khi unhealthy | Lũ miss chuyển sang nguồn |
| Chậm | Chậm | Load shedding, bounded work, fallback theo domain | Dây chuyền saturation nếu retry vô hạn |
| Timeout | Timeout | Trả degraded/error nhanh sau budget | Không thể tự dựng dữ liệu mới có thẩm quyền |
| Unavailable | Unavailable | Snapshot read-only nếu hợp lệ; command fail-closed | Độ cũ tăng theo thời gian |
| Phục hồi nhưng cold | Phục hồi | Warm-up có quota, gradual traffic | Thundering herd trong recovery |

**Tất cả trạng thái đều cần telemetry riêng.** “Source chậm” có thể là database pool wait, SQL lock, HTTP API hoặc một dependency bên trong nguồn; “Redis chậm” có thể là network, CPU, GC của client, read replica lag hay contention.

## 7. Bốn chế độ vận hành tường minh

Thay vì code nhiều nhánh fallback tùy hứng, xác định **degradation state machine** theo tín hiệu đo:

```text
NORMAL:
  Cache và nguồn đáp ứng deadline, normal freshness policy.

CACHE_DEGRADED:
  Cache L2 latency/error cao, hạn chế/bypass L2.
  Tăng bảo vệ source, không fallback đồng loạt vô hạn.

DUAL_DEGRADED:
  Cache và source đều chậm/saturated.
  Chỉ phục vụ stale với domain được phép; còn lại reject nhanh.

RECOVERING:
  Dependency có dấu hiệu khỏe, mở traffic theo từng nấc.
  Cache warming, giảm fallback, tránh herd và circuit flapping.
```

### 7.1. Không điều khiển tất cả traffic bằng một cờ global thiếu bối cảnh

Một circuit breaker cho Redis toàn hệ thống có thể hữu ích nhưng làm những operation khác cùng chịu hậu quả. Ví dụ Redis GET của vùng `catalog` chậm do large payload, trong khi `session` hoặc `inventory` có yêu cầu khác. Nên phân tách theo **dependency, endpoint class và failure domain** khi cần, nhưng tránh tạo breaker cho từng raw cache key gây cardinality và complexity không kiểm soát.

### 7.2. Điều kiện chuyển trạng thái và hysteresis

Nếu cứ p99 tăng một mẫu là chuyển `DUAL_DEGRADED` rồi p99 giảm một mẫu là quay về `NORMAL`, hệ sẽ **flap**. Cần cửa sổ quan sát, số mẫu tối thiểu, thresholds vào/ra khác nhau, cooldown và kiểm thử sự ổn định. Không lấy số threshold ví dụ trong bài làm production defaults.

## 8. Điểm cốt lõi: không tạo thêm tải khi mất cache

Giả sử traffic 5.000 req/s và Redis L2 đang chịu 90% hit trên những request không hit L1. Khi Redis chậm khiến ứng dụng bỏ qua L2:

```text
5.000 req/s
L1 hit 20% -> 4.000 req/s qua L2
Giả sử Redis L2 hit 90%:
  Normal source load ~400 req/s

Nếu bypass Redis toàn bộ:
  Source load có thể tăng tới ~4.000 req/s
  Tăng xấp xỉ 10 lần (mô hình đơn giản)
```

Nếu database được định cỡ khoảng 600 req/s, **bypass cache không giới hạn** sẽ biến sự cố Redis thành sự cố database. Vì vậy, “Redis lỗi thì gọi thẳng DB” chỉ an toàn khi đã có **source capacity guard, admission/rate limits, timeout và degraded policy**.

### 8.1. Load shedding là một phần của khả năng chịu lỗi

Một lựa chọn có kiểm soát:

```text
Origin max admitted loads = 500/s
Requests có stale public catalog hợp lệ -> trả stale
Requests không có stale -> 503/429 theo hợp đồng
Checkout critical -> ưu tiên theo bảo đảm nghiệp vụ,
  nhưng vẫn không bypass bảo vệ transaction và DB.
```

Không vì muốn có “100% HTTP 200” mà nhận công việc không thể hoàn tất đúng. **Từ chối nhanh** có thể bảo vệ phần hệ thống còn sống và giúp recovery diễn ra.

## 9. Caffeine L1: vùng đệm cục bộ khi Redis và nguồn cùng chậm

Một Caffeine cache nhỏ ở JVM có thể giúp trả các snapshot **hot, đúng phiên bản và còn hiệu lực** mà không cần hỏi Redis/DB mỗi request.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<CatalogKey, CatalogSnapshot> catalogL1 =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();
```

`CatalogKey` và `CatalogSnapshot` là các immutable domain types cần định nghĩa riêng. TTL 5 phút là **retention minh họa**, không chứng minh snapshot fresh 5 phút. Nếu hợp đồng cho fresh tối đa 30 giây và stale fallback 2 phút, code đọc phải kiểm tra metadata `loadedAt`, `freshUntil` và `staleUntil` trước khi trả, bất kể Caffeine chưa evict.

### 9.1. L1 giải quyết được gì?

- Redis latency spike có thể không ảnh hưởng request **L1 fresh hit**.
- Trong một số trường hợp, L1 có thể giữ stale snapshot **được phép fallback** ngay cả khi Redis không truy cập được.
- Giảm Redis read QPS và lượng deserialization dưới tải ổn định.

### 9.2. L1 không giải quyết được gì?

- Khi pod vừa restart, **L1 lạnh**; cả Redis và database chậm thì không có data để fallback.
- Một pod offline có thể bỏ lỡ invalidation; snapshot có thể stale vượt correctness contract.
- Caffeine thường giữ Java object theo tham chiếu; caller làm thay đổi mutable DTO sẽ phá snapshot cho request khác.
- Không bảo đảm cùng revision giữa các pod.
- Nhiều L1 misses độc lập vẫn có thể tạo **N nguồn requests** nếu không được coalesce.

**Không coi `expireAfterAccess` tự kéo dài snapshot công khai thành quyền dùng dữ liệu cũ vô hạn.** Cần hard maximum age nếu business giới hạn stale.

## 10. Redis L2: phát hiện chậm và phân biệt network, server, client

Redis GET p99 tăng không nhất thiết do Redis process quá tải. Đường chờ gồm:

```text
Wait for client connection/permit
  -> serialization key
  -> network RTT
  -> Redis command execution
  -> response transfer
  -> deserialize value
  -> optional validation of snapshot/revision
```

Phân tích ít nhất:

| Nút thắt | Dấu hiệu | Hướng kiểm tra |
| --- | --- | --- |
| Connection pool/driver queue | Pool wait cao, server CPU thấp | Client metrics, connection limits, outstanding commands |
| Network chậm/mất gói | RTT tăng, timeout theo AZ | Network latency và placement |
| Redis server CPU | Command duration/p99 cao, CPU cao | Slow commands, big keys, Lua/SCAN/KEYS |
| Redis memory pressure | Evictions/fragmentation cao | `used_memory`, `maxmemory`, policy, key/cardinality |
| Hot key/slot | Một shard/node bận hơn | Hot key distribution, Redis Cluster slots |
| Payload lớn | Bandwidth/deserialize/GC cao | Value size, codec cost, compression tradeoff |
| TLS/client CPU | JVM CPU/GCPause cao | Thread/CPU profiler, TLS overhead |
| Failover/replica | MOVED/ASK/reconnect spikes, lag | Topology logs, driver retries, promotion |

### 10.1. Không chẩn đoán Redis bằng một lệnh nặng khi đang sự cố

Trong outage, chạy `KEYS *` toàn keyspace lớn, `MONITOR` dài hạn, hoặc quét mọi key rất dễ tăng gánh. Ưu tiên metrics sẵn có, sampling có giới hạn và công cụ observability của hệ thống. Bất kỳ `SCAN`/size sampling nào cũng phải có rate/concurrency budget.

### 10.2. Redis timeout không đồng nghĩa Redis key đã bị xóa

Nếu `GET` timeout sau khi server đã xử lý request, ứng dụng không biết dữ liệu có tồn tại hay không. Đừng ngay lập tức ghi một null marker mới vào cache để “chặn load” rồi biến kết quả chưa biết thành negative cache. Phân biệt **unknown**, **not found** và **found but stale** trong API cache adapter.

### 10.3. Không bắn mọi request sang Redis replica khi primary chậm

Read replica có thể giảm tải đọc nhưng có thể lag hoặc trong failover giữ state cũ; các ứng dụng có read-your-writes hoặc revision floor không được mù quáng đọc replica chỉ vì nó nhanh. Đường fallback phải kiểm tra data revision và yêu cầu consistency.

## 11. Nguồn dữ liệu chậm: phân biệt pool, lock, query và API dependency

Database được gọi là “chậm” dù SQL được tối ưu có thể do:

- HikariCP hoặc pool khác hết connection permits;
- Long-running transaction giữ lock;
- Replica lag, replication conflict hoặc failover;
- DB CPU/IO/buffer pool pressure;
- Query plan regressions, missing index, high row count;
- Application thread starvation trước khi SQL thực sự bắt đầu;
- Microservice nguồn có queue/circuit breaker riêng.

### 11.1. Mỗi request không nên tự retry lỗi pool wait

Khi connection pool đầy, retry cấp ứng dụng thường làm **nhiều waiter hơn**, không tạo ra connection capacity. Nên trả overload sớm nếu deadline ngắn, bảo vệ pool bằng concurrency cap và giảm upstream traffic.

### 11.2. Hạn chế query fan-out

Một product page có thể load price, promotion, inventory và recommendations. Khi tất cả nguồn chậm, chạy 4 lời gọi tuần tự sẽ vượt deadline; chạy vô hạn song song cũng gây quá tải. Thiết kế:

```text
Critical fields:
  thông tin xác thực/bảo mật bắt buộc, giá tại checkout

Optional fields:
  recommendations, banner, count/comment statistics

Policy:
  Optional fields có thể omit/degrade nhanh,
  critical command không giả dữ liệu hiện hành.
```

Đối với trang tổng hợp, một số dữ liệu có thể trả riêng dưới trạng thái “đang cập nhật” thay vì chặn cả response cho recommendation service.

## 12. Stale fallback có ranh giới: freshness, retention và business validity

Để có dữ liệu cũ dùng khi cache L2 và nguồn chậm, cần lưu **snapshot với metadata**:

```json
{
  "keySchemaVersion": 3,
  "tenantId": "tenant-A",
  "dataRevision": 42,
  "sourceCommittedAt": "2026-12-05T03:00:00Z",
  "loadedAt": "2026-12-05T03:00:02Z",
  "freshUntil": "2026-12-05T03:00:32Z",
  "displayStaleUntil": "2026-12-05T03:02:02Z",
  "payload": {"sku":"SKU-42","title":"Example"}
}
```

**Ba khái niệm cần tách:**

- **Freshness:** lúc nào có thể coi bản sao là mới để trả bình thường?
- **Stale fallback budget:** được trả bản cũ đến đâu trong degraded mode?
- **Physical retention:** cache provider còn giữ value được bao lâu? Entry có thể bị evict trước hạn vì capacity.

Nếu Redis đặt TTL bằng 30 giây nhưng stale fallback cần 2 phút, Redis thường không còn entry sau 30 giây. Cần retention dài hơn hoặc một bản snapshot riêng. Với Caffeine, giữ entry lâu không đồng nghĩa có quyền trả nó khi quá business validity.

### 12.1. Kiểm tra đúng phạm vi trước khi dùng stale

Điều kiện tối thiểu:

```text
snapshot belongs to the authorized tenant and variant
AND snapshot schema can be decoded
AND snapshot not revoked / deleted by known generation
AND snapshot.revision >= caller.minRevision if required
AND now < snapshot.staleAllowedUntil
AND endpoint policy allows stale in this failure state
```

Stale một sản phẩm công khai có thể chấp nhận; stale quyền người dùng, số dư, giá chốt đơn hoặc quota khuyến mãi có thể vi phạm hợp đồng. **Không cho phép circuit-open tự chuyển tất cả endpoint sang chế độ “trả cache cũ”.**

### 12.2. HTTP stale directives khác data cache stale

HTTP `stale-if-error` và `stale-while-revalidate` là response directives cho browser/CDN/proxy có hỗ trợ. Chúng không tự chỉ dẫn Redis `GET` hoặc Caffeine `Cache.getIfPresent` được trả value quá expiration. Nếu muốn ứng dụng trả stale trong data layer, phải thực hiện logic tương ứng như mô hình trên.

### 12.3. Khi nguồn lỗi kéo dài

```text
t0:  snapshot mới được nạp
t0+30s:  fresh window kết thúc
t0+100s: nguồn chậm, cho phép fallback stale nếu policy
t0+180s: hard stale budget kết thúc
t0+200s: nguồn vẫn chậm
```

Ở t0+200s, không tự gán lại `loadedAt=now` khi trả cache để kéo dài vô hạn. Nếu không có dữ liệu đúng hạn, trả degraded/error đúng nghiệp vụ. Một API có thể tiếp tục trả nội dung tĩnh đã được phê duyệt khác với dữ liệu cached, nhưng phải **khai báo rõ không phải thông tin hiện hành**.

## 13. Single-flight: gộp loader cùng key trước khi xuống nguồn

Nếu Redis timeout đồng loạt, hàng nghìn request cho một SKU có thể cùng gọi database. *Single-flight* chỉ cho **một lời gọi load đang chạy cho cùng logical key trong một scope**, các request khác có thể đợi kết quả hoặc dùng fallback.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant F as Single-flight registry
    participant DB as Origin DB
    A->>F: load(K)
    F->>DB: start one load(K)
    B->>F: load(K)
    C->>F: load(K)
    Note over F: B/C join existing flight
    DB-->>F: result revision 42
    F-->>A: result
    F-->>B: result (if deadline)
    F-->>C: result (if deadline)
```

### 13.1. Một pod không phải toàn cluster

Nếu 20 pod cùng có registry local, chúng vẫn có thể tạo 20 loaders cho một key. Muốn gộp xuyên pod có thể dùng coordination/distributed lock phù hợp, nhưng cần owner token, TTL, fencing, crash recovery và single-flight fallback. Không mặc định Redis vẫn đáng tin làm **lock service** trong chính sự cố Redis đang chậm.

### 13.2. Per-key single-flight không giới hạn số key độc nhất

```text
1 key × 10.000 requests -> có thể coalesce còn 1 loader/pod
10.000 distinct keys × 1 request -> vẫn có 10.000 loaders
```

Vì vậy cần thêm **global concurrency limit** và **rate limit** cho origin, cùng admission control cho các key long-tail.

### 13.3. Không để người chờ chiếm hết permits nguồn

Đừng cấp một DB semaphore permit cho từng request rồi mới phát hiện mọi người đang đợi cùng future. Quy trình hợp lý:

```text
lookup or create in-flight flight by key
  -> only flight creator obtains one origin-load permit
  -> joined waiters do not each consume origin permit
  -> every waiter has its own deadline
```

Nếu creator bị hủy, đừng phá flight dùng chung khi các waiter khác vẫn cần kết quả; cần lifecycle rõ cho future/flight và dọn registry khi công việc thực sự kết thúc.

## 14. Bulkhead và bounded concurrency: giữ nguồn còn sống

*Bulkhead* chia ranh giới tài nguyên để một dependency/endpoint không nuốt hết thread, connection và queue của hệ thống.

Ví dụ:

```text
Redis read concurrent budget:      128 in flight/pod
DB fallback concurrent budget:      24 in flight/pod
Background refresh concurrent:       8 in flight/pod
Load queue max:                     32 tasks/pod
```

Các số là **minh họa**; phải điều chỉnh từ load test và capacity theo số pod. Nếu 20 pod cùng cho 24 DB fallback loads, tổng là 480, chưa kể traffic từ các service khác. Không coi 24/pod là cap toàn cluster.

### 14.1. Bounded queue bắt buộc có policy khi đầy

```text
Admission:
  if in-flight/queue capacity available -> chạy.
  else:
    public read with valid stale -> serve stale;
    optional data -> omit / degrade;
    critical fresh read -> reject/deadline exceeded;
    command -> fail-closed, retry safe policy.
```

Không tạo queue vô hạn chỉ để giữ status 200 lâu hơn. Khi queue time lớn hơn request deadline, giữ task trong queue không còn ích.

### 14.2. Bulkhead theo class of service

Ví dụ tách permit đọc catalog khỏi command checkout. Nhưng tách API thread pool **không đủ** nếu cả hai cùng chia một Hikari pool nhỏ tại DB: optional traffic vẫn có thể làm critical requests đói connection. Cần phân tích toàn đường và khi cần tách connection pool/quota hoặc service boundary.

### 14.3. Concurrency cap khác rate limit

- **Concurrency cap:** số công việc đang chạy tại một thời điểm.
- **Rate limit:** số công việc được bắt đầu trong một đơn vị thời gian.

Một loader 10 ms và một loader 1 s có cùng concurrency cap nhưng throughput khác 100 lần. Để tránh đẩy quá nhiều QPS xuống nguồn khi cache fail-open, có thể cần **cả hai**.

## 15. Circuit breaker riêng cho cache và nguồn

Circuit breaker giúp tránh tiếp tục gọi một dependency đang liên tục chậm/lỗi, tạo cơ hội phục hồi và trả lỗi/fallback nhanh hơn. Có thể dùng trạng thái:

```text
CLOSED:    cho qua, ghi nhận latency/error.
OPEN:      từ chối nhanh, không gọi dependency theo policy.
HALF_OPEN: cho một số probe giới hạn để đánh giá hồi phục.
```

### 15.1. Không có một circuit breaker thay cho toàn bộ logic

Nên phân biệt ít nhất:

- **Redis circuit:** có nên cố đọc/ghi Redis L2 lúc này không?
- **Origin circuit:** có nên gọi DB/downstream source lúc này không?
- **Endpoint policy:** khi cả hai không thể dùng, trả stale, partial response hay 503?

```mermaid
flowchart TD
    R["Request miss Caffeine"] --> RC{"Redis circuit?"}
    RC -->|Closed/Half-open permit| RD["Redis read within budget"]
    RC -->|Open| OC{"Origin circuit + admission?"}
    RD -->|Fresh hit| OK["Return fresh"]
    RD -->|Miss/slow/error| OC
    OC -->|Closed & permit| OD["Origin read with deadline"]
    OC -->|Open/overloaded| S{"Safe stale snapshot exists?"}
    OD -->|Fresh| OK
    OD -->|Slow/error| S
    S -->|Yes, domain allows| ST["Serve stale and record reason"]
    S -->|No| RE["Reject/degraded with reason"]
```

**Không phải cache miss là failure của Redis circuit.** Một `MISS` nhanh là hành vi bình thường, không nên tăng failure rate của Redis. Ngược lại, một Redis GET trả thành công sau 700 ms có thể là *slow call* đáng ghi nhận khi budget chỉ 100 ms.

### 15.2. Khi half-open, không thả hết traffic qua một lúc

Nếu circuit Redis vừa đóng lại, 10.000 requests đồng thời mở lại cùng lúc sẽ tạo spike mới. Sử dụng số probe có giới hạn, cooldown, half-open sampling, sau đó khôi phục traffic theo nấc. Nếu vẫn lỗi, quay OPEN; tránh flapping vì vài probe ngẫu nhiên.

### 15.3. Circuit open không phải bằng chứng stale hợp lệ

Việc Redis circuit OPEN chỉ nói không muốn chờ Redis. **Nó không cấp quyền trả dữ liệu cũ** thuộc tenant khác, quá hard stale age, đã bị revoked hoặc dưới `minRevision` yêu cầu. Fallback phải đi qua **domain validation** độc lập.

### 15.4. Tránh lạm dụng circuit breaker với database pool

Circuit breaker nhận diện lỗi, nhưng không sửa được SQL lock, thiếu index hay pool starvation. Có thể dùng nó để reject sớm trong sự cố, song phải có quy trình điều tra nút thắt và **cơ chế thử phục hồi** để tránh khóa vĩnh viễn nguồn đã khỏe.

## 16. Retry budget: retry không được nhân tải khi cùng lúc cache và DB chậm

Một lỗi vận hành rất phổ biến là nhiều lớp đều retry:

```text
HTTP gateway retry = 2 lần
Service cache client retry = 3 lần
Service origin client retry = 3 lần
ORM/driver retry = 2 lần
```

Số attempts của một request có thể tăng theo tích các lớp khi chúng lồng nhau. Ngay cả khi mỗi retry “chỉ một lần”, tổng đã có thể vượt capacity. Không có một default an toàn cho mọi hệ thống.

### 16.1. Mô hình thời gian retry

```text
Attempt 1 cache timeout: 100 ms
Backoff:                 30 ms
Attempt 2 cache timeout: 100 ms
DB attempt:             450 ms
DB retry/backoff:       100 ms
Response overhead:       70 ms
------------------------------
Total:                  850 ms
```

Nếu request deadline 800 ms, DB retry thứ hai **không được bắt đầu** chỉ vì driver cho phép. Retry phải tiêu từ **cùng deadline còn lại** và ngân sách retry toàn hệ thống.

### 16.2. Chỉ retry khi idempotent và có cơ hội thành công

| Thao tác | Retry có thể chấp nhận? | Điều kiện |
| --- | --- | --- |
| Redis GET | Có thể, rất giới hạn | Còn deadline/capacity; lỗi transient thật; không nhân tải |
| DB read | Có thể, có chọn lọc | Đọc idempotent, không đang overload/pool depleted |
| Refresh catalog nền | Có thể với backoff/jitter | Không làm nghẽn request foreground |
| Redis SET cache value | Có thể nếu version-aware/idempotent | Không ghi lùi revision hoặc reset TTL sai |
| Reserve inventory/charge payment | Không retry mù | Idempotency key + durable outcome/transaction reconciliation |
| Invalidate after commit | Có thể với durable event replay | Consumer idempotent, event order/version |

**Timeout một lệnh ghi không chứng minh lệnh chưa thực hiện.** Retry command có side effect phải có idempotency, không chỉ thêm annotation retry.

### 16.3. Jitter và retry storm

Khi Redis node failover, hàng chục pod có thể retry đúng sau 100 ms khiến load đồng bộ tăng vọt. Exponential backoff với jitter giúp phân tán thời điểm, nhưng **không được kéo request synchronous quá deadline**. Dùng retry dài hơn ở background workflow có queue bền, không bắt user request giữ connection nhiều phút.

## 17. Cancellation: hết hạn chờ không có nghĩa load nguồn đã dừng

Một request timed out nhưng DB query vẫn tiếp tục chạy chiếm connection là một nguồn overload bị che giấu.

```text
t0       Request A bắt đầu origin load
t0+250ms Request A hết HTTP deadline, trả 503
t0+900ms DB query vẫn chạy xong nếu không có timeout/cancel thật
```

Nếu 2.000 requests/s bị timeout sau 250 ms mà DB tiếp tục làm 900 ms, số tác vụ backend thực có thể vẫn tăng dù application đã “trả lỗi nhanh”.

### 17.1. Ba timeout cần phân biệt

1. **Caller wait timeout:** request thôi chờ kết quả.
2. **Client I/O timeout:** HTTP/JDBC/Redis client dừng chờ ở socket/driver.
3. **Server-side execution/statement timeout:** database hoặc downstream có cơ chế dừng công việc quá budget.

Chúng có thể không đồng bộ hoặc không được hỗ trợ giống nhau giữa drivers. Khi hủy `Future` bằng `cancel(true)`, Java chỉ cố interrupt thread; **không bảo đảm network request, SQL hoặc remote work đã dừng**.

### 17.2. Giữ permits tới lúc load thật kết thúc

Nếu một semaphore permit đại diện cho **một công việc đang dùng DB**, đừng release ngay khi waiter HTTP timeout nếu underlying loader vẫn đang chiếm connection. Cần bọc acquisition/release theo lifecycle của **task nguồn thực**, không theo thời gian request frontend bỏ cuộc.

### 17.3. Joined waiter không được hủy shared flight

Khi nhiều request cùng tham gia single-flight:

```text
Request A deadline 200 ms -> timeout
Request B deadline 800 ms -> còn đợi
Shared loader hoàn tất sau 400 ms
```

Nếu A áp `orTimeout(200ms)` trực tiếp lên **shared CompletableFuture**, future chung có thể bị hoàn thành lỗi, làm B mất kết quả dù deadline còn. Tạo **per-waiter view/future** có deadline riêng hoặc thiết kế coordinator không để cancellation một waiter phá công việc người khác đang cần.

## 18. Hedged request và parallel fallback: chỉ dùng khi đã kiểm soát tải

Một ý tưởng giảm tail latency là gửi lời gọi thứ hai sau một ngưỡng chờ (*hedging*) hoặc gọi Redis và nguồn song song. Điều này có thể giảm p99 khi các nguồn độc lập và còn spare capacity, nhưng trong tình huống **cả Redis và DB đều chậm vì saturation**, hedging có thể nhân tải lên đúng chỗ đang quá tải.

### 18.1. Điều kiện để cân nhắc hedging

- Request idempotent, không có side effect.
- Có đo xác suất tail latency độc lập, không bị correlated overload.
- Có **hedge request budget** nhỏ và hard cap theo cluster.
- Chỉ thực hiện khi nguồn phụ còn headroom; tránh trong dual-degraded mode.
- Có cơ chế xử lý response race, cancellation và version check.

### 18.2. Không lấy response nhanh hơn bất kể revision

```text
Redis replica trả revision 41 sau 20 ms.
DB primary trả revision 42 sau 50 ms.
Caller yêu cầu minRevision=42.
```

Không được trả revision 41 chỉ vì nó “thắng cuộc đua” nhanh hơn. Hedged read vẫn phải validate **schema, tenant, revision và freshness policy**.

### 18.3. Trong dual-degraded mode, ưu tiên giảm việc thừa

Khi cả hai dependency đang bão hòa, chiến lược thường an toàn hơn là:

```text
short cache budget
  -> bounded origin attempt nếu còn permit/deadline
  -> stale fallback chỉ theo domain policy
  -> reject nhanh thay vì fan-out/hàng loạt retry
```

Đó là lý do **load shedding** thường đem lại nhiều ổn định hơn “tìm đường nhanh nhất bằng mọi giá”.

## 19. Thứ tự ưu tiên request: không hi sinh giao dịch quan trọng để tải ảnh/badge

Giả sử database connection pool chỉ còn ít capacity. Tại một trang sản phẩm:

- **Critical:** kiểm tra quote/đặt hàng, quyết định quyền.
- **Important read:** giá hiển thị đã được cho phép stale ngắn.
- **Optional:** danh sách gợi ý, số lượt xem, review badge.

Khi nguồn bão hòa, nếu mọi request có cùng priority trong một queue, 1000 requests lấy recommendations có thể khiến checkout không có connection.

### 19.1. Graceful degradation theo endpoint

| Nhóm request | Khi cache và source cùng chậm | Trạng thái user-facing |
| --- | --- | --- |
| Public catalog read | Stale hợp lệ hoặc partial response | `200` có dấu hiệu data-as-of, nếu policy cho phép |
| Recommendation widget | Bỏ qua/hide widget, không chặn trang chính | Partial page hoặc response có optional section trống rõ nghĩa |
| Auth/security check | Từ chối nếu không thể xác minh | `401/403` chỉ khi thực sự xác minh logic, hoặc `503` khi nguồn auth không sẵn |
| Checkout/stock reservation | Fail-closed nếu nguồn thẩm quyền không xác nhận | `503`/domain degraded, idempotency để retry |
| Admin read-after-write | Require minimum revision | Trả chưa đồng bộ/timeout đúng hợp đồng, không giả fresh |
| Background warming | Tạm dừng/giảm quota | Không gây lỗi user trực tiếp |

**Không trả `403` cho lỗi kết nối hệ thống auth** nếu thực tế không biết người dùng được phép hay không: `403` nghĩa là quyết định từ chối xác thực quyền, còn outage có thể cần `503` nhưng vẫn **không cấp quyền**.

### 19.2. “Ưu tiên checkout” không đồng nghĩa cấp tài nguyên vô hạn

Ngay cả critical endpoint vẫn cần **deadline, bounded concurrency, idempotency và admission**. Việc từ chối một số giao dịch có kiểm soát có thể tốt hơn nhận tất cả rồi timeout, làm nghẽn DB và khó khôi phục.

## 20. Phối hợp cached state và nguồn với version/generation guard

Khi cả Redis và DB chậm, loader cũ có thể kết thúc sau khi writer đã thay dữ liệu mới. Nếu source call ban đầu đọc revision 40 rồi bị queue chậm, nó có thể publish vào cache sau một event revision 41.

```mermaid
sequenceDiagram
    participant L as Loader chậm
    participant DB as Database
    participant W as Writer
    participant C as Cache
    L->>DB: SELECT K
    DB-->>L: revision 40
    Note over L: Chờ queue/network
    W->>DB: COMMIT revision 41
    W->>C: Invalidate K / revision floor 41
    L->>C: PUT revision 40 đến muộn
    Note over C: Nếu PUT vô điều kiện, dữ liệu cũ sống lại
```

### 20.1. Phân biệt các version

- `schemaVersion`: biểu diễn value/key serializer.
- `dataRevision`: thứ tự thay đổi của record/query snapshot do nguồn cấp.
- `cacheGeneration/epoch`: thế hệ cache khi cutover/deploy/purge diện rộng.

Tại điểm publish:

```text
incoming.schema is supported
AND incoming.generation == currentActiveGeneration
AND incoming.dataRevision >= knownRevisionFloor
AND incoming.dataRevision >= currentlyCachedRevision
```

Một số hệ thống cần điều kiện mạnh hơn (ví dụ exactly current epoch, compare-and-swap theo giá trị). **Không trộn timestamp nạp cache với data revision**; một snapshot vừa nạp từ replica lag vẫn có thể chứa dữ liệu cũ.

### 20.2. Guard phải nguyên tử khi cạnh tranh

Trong Redis, một Lua/CAS flow có thể kiểm tra revision và write trong cùng thao tác/slot phù hợp. Hai roundtrips `GET revision` rồi `SET value` chưa đủ chống race. Với Caffeine, dùng atomic map compute/compare logic. Với nhiều pod, chỉ kiểm tra local revision chưa đủ nếu pod offline bỏ lỡ event.

### 20.3. Stale fallback cũng phải đi qua version validation

Một dashboard công khai có thể trả bản data revision 40 khi source revision thực đã 41 nhưng chưa biết; đó là mức eventual stale được chấp nhận nếu business cho phép. Nhưng khi request có `minRevision=41` do người dùng vừa update, reader **biết rõ** snapshot 40 không hợp lệ. Circuit-open **không** cho phép bỏ minRevision đi để trả 200 nhanh.

## 21. Java: một request deadline theo monotonic clock

Lớp sau minh họa một **ngân sách chung** dùng `System.nanoTime`, phù hợp khi truyền object trong cùng JVM:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class RequestDeadline {
    private final long endNanos;

    public RequestDeadline(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        if (budget.compareTo(Duration.ofMinutes(10)) > 0) {
            // Giới hạn tùy chọn của ví dụ để tránh overflow khi cộng lớn.
            throw new IllegalArgumentException("Budget too large");
        }
        endNanos = System.nanoTime() + budget.toNanos();
    }

    public long remainingNanos() {
        return Math.max(0L, endNanos - System.nanoTime());
    }

    public boolean hasRoom(Duration reserve) {
        if (reserve.isNegative()) {
            throw new IllegalArgumentException("Negative reserve");
        }
        return remainingNanos() > reserve.toNanos();
    }

    public long timeoutMillisCapped(Duration hopCap) {
        if (hopCap.isNegative() || hopCap.isZero()) {
            return 0;
        }
        long allowed = Math.min(
            remainingNanos(), hopCap.toNanos());
        // Quy đổi sang ms, chặn tối thiểu 1ms nếu còn ngân sách;
        // vẫn cần deadline enforcement thực ở client/driver.
        return allowed <= 0 ? 0 :
            Math.max(1, TimeUnit.NANOSECONDS.toMillis(allowed));
    }
}
```

**Lưu ý kỹ thuật:** đây là ví dụ cấu trúc; giới hạn 10 phút chỉ để tránh dùng duration cực lớn, không phải business default. Phương thức `timeoutMillisCapped` làm tròn xuống mili giây (và tối thiểu 1ms), nên một HTTP/JDBC client cũng phải tự áp deadline **thực**; không thể dùng nó làm chứng cứ tuyệt đối rằng I/O kết thúc trước hạn ở độ phân giải nanosecond. Với dữ liệu xuyên JVM, **không gửi raw `System.nanoTime()` sang service khác**, vì giá trị phụ thuộc mỗi process/máy.

### 21.1. Dùng một deadline qua các hop

```java
RequestDeadline deadline =
    new RequestDeadline(Duration.ofMillis(800));

long redisMs =
    deadline.timeoutMillisCapped(Duration.ofMillis(100));

// Thực hiện cache attempt với timeout phù hợp, không giả định GET
// luôn chặn đúng redisMs nếu client chưa được cấu hình.

long dbMs =
    deadline.timeoutMillisCapped(Duration.ofMillis(450));

// Nếu remaining quá ít để kịp serialize response, chuyển
// sang safe fallback/degraded thay vì tiếp tục chờ DB.
```

Trong production, cần trừ **response reserve** trước khi cấp `redisMs`/`dbMs`. Nếu frontend/proxy đã tiêu thời gian trước khi service nhận request, hợp đồng propagated deadline phải phản ánh phần đó.

## 22. Java: xác định giá trị stale nào được phép dùng

Đây là một chính sách thuần Java giúp unit test tách khỏi Redis/Caffeine:

```java
import java.time.Instant;
import java.util.Objects;

record CachedSnapshot<T>(
    String tenantId,
    int schemaVersion,
    long dataRevision,
    Instant freshUntil,
    Instant staleUntil,
    T payload
) {
    CachedSnapshot {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(freshUntil);
        Objects.requireNonNull(staleUntil);
        Objects.requireNonNull(payload);
        if (staleUntil.isBefore(freshUntil)) {
            throw new IllegalArgumentException(
                "staleUntil before freshUntil");
        }
    }
}

enum SnapshotDecision {
    FRESH, STALE_ALLOWED, NOT_USABLE
}

final class SnapshotPolicy {
    static <T> SnapshotDecision evaluate(
            CachedSnapshot<T> v,
            String authorizedTenant,
            int requiredSchema,
            long minRevision,
            Instant now,
            boolean domainAllowsStale,
            boolean qualifyingDegradedCondition) {

        if (v == null ||
            !v.tenantId().equals(authorizedTenant) ||
            v.schemaVersion() != requiredSchema ||
            v.dataRevision() < minRevision) {
            return SnapshotDecision.NOT_USABLE;
        }

        if (now.isBefore(v.freshUntil())) {
            return SnapshotDecision.FRESH;
        }

        if (domainAllowsStale &&
            qualifyingDegradedCondition &&
            now.isBefore(v.staleUntil())) {
            return SnapshotDecision.STALE_ALLOWED;
        }
        return SnapshotDecision.NOT_USABLE;
    }
}
```

Ở đây `authorizedTenant` phải được lấy từ principal/session đã xác thực, **không chỉ tin tenant do client tự gửi**. `minRevision` cần đến từ nguồn đáng tin hoặc hợp đồng read-your-writes. Chính sách chưa kiểm tra deletion/revocation epoch, object state và business-specific hard validity (giá/coupon); phải thêm trước khi dùng cho dữ liệu nhạy cảm.

### 22.1. Vì sao cần tách `qualifyingDegradedCondition`?

Nếu source khỏe mà giá trị đã stale, hệ có thể tải bản mới thay vì trả stale ngay. Với `qualifyingDegradedCondition=true`, app đã phát hiện điều kiện degrade hợp lệ (ví dụ cả Redis và nguồn bị timeout), nhưng **điều kiện này vẫn không vượt được giới hạn staleUntil hoặc minRevision**.

### 22.2. Stale hit cũng phải được đo như stale

Không cộng `STALE_ALLOWED` vào số **fresh cache hit** rồi báo hit rate “99%”. Nên tách metric `fresh_hit`, `stale_fallback`, `stale_rejected`, `source_loaded`. Nếu degraded mode tồn tại lâu, stale age tăng dần tới hard limit và request bắt đầu chuyển sang error đúng chính sách.

## 23. Spring Boot: tách orchestration khỏi `@Cacheable`

`@Cacheable` hữu ích khi lookup/TTL bình thường; nhưng nó không tự cung cấp một flow kiểm soát **cache timeout 100ms rồi có điều kiện dùng stale snapshot sau khi nguồn timeout**. Một service phức tạp nên bọc Redis/Caffeine/source bằng **adapter tường minh** có kết quả phân loại:

```java
// Các interface/domain types minh họa; không phải API Spring có sẵn.
interface CacheReadPort<K, V> {
    CacheReadResult<V> tryRead(K key, Duration budget);
}

interface SourceReadPort<K, V> {
    V load(K key, Duration budget);
}

sealed interface CacheReadResult<T>
    permits CacheHit, CacheMiss, CacheUnavailable {}

record CacheHit<T>(CachedSnapshot<T> value)
    implements CacheReadResult<T> {}

record CacheMiss<T>()
    implements CacheReadResult<T> {}

record CacheUnavailable<T>(String reason)
    implements CacheReadResult<T> {}
```

`CacheUnavailable` **khác** `CacheMiss`: timeout không phải bằng chứng dữ liệu absent. `tryRead` và `load` phải dùng client thực được cấu hình **I/O timeout và bounded concurrency**; truyền `Duration budget` mà implementation vẫn gọi client với infinite timeout là một contract bug.

### 23.1. Pseudocode của orchestration service

```text
readPublicCatalog(authorizedTenant, key, minRevision, requestDeadline):
    cachedCandidate = l1.peek(key)
    if validFresh(cachedCandidate, minRevision):
        return freshResponse(cachedCandidate)

    if redisCircuit.admits() and redisPermitAvailable()
       and deadline.remaining >= redisBudget + responseReserve:
        result = redis.readWithinBudget(key)
        if result is freshValid:
            l1.putVersionAware(result)
            return freshResponse(result)
        if result is staleCandidate:
            cachedCandidate = chooseNewerValidCandidate(
                cachedCandidate, result)
        // Timeout != miss, record separate telemetry.

    if originCircuit.admits() and originPermitAvailable()
       and deadline.remaining >= sourceAttempt + responseReserve:
        try:
            value = singleFlightLoad(key, deadline)
            publishIfNotOlder(key, value)
            return freshResponse(value)
        catch qualifyingTimeoutOrSourceError:
            recordSourceFailure()

    if eligibleStale(cachedCandidate, authorizedTenant, minRevision):
        return degradedStaleResponse(cachedCandidate)

    return 503 Service Unavailable
```

**Pseudocode không hứa mọi request phải đọc nguồn khi Redis chậm.** Admission/breakers có thể chặn ngay nếu quota nguồn đã hết. Cũng không fallback stale với nguồn trả `403/404` hợp lệ, dữ liệu sai tenant, revoked hoặc under-minRevision.

### 23.2. Vì sao không đặt mọi logic trong `CacheErrorHandler`?

Spring Cache `CacheErrorHandler` có thể xử lý một số cache exception, nhưng không tự biết:

- Độ trễ đã tiêu bao nhiêu theo request deadline?
- Dữ liệu stale còn hợp lệ theo domain không?
- Source concurrency budget còn bao nhiêu?
- Query source là read-only hay command side effect?
- Có phải dữ liệu vừa được user sửa với minRevision mới không?

Việc “nuốt lỗi cache rồi chạy repository” có thể là fail-open đúng trong một workload nhẹ, nhưng khi **cả cache và DB đều chậm**, đó có thể là đường tạo **DB load spike**. Tường minh hóa policy ở service giúp kiểm soát.

### 23.3. Vòng đời Spring proxy

Với Spring AOP proxy mode thông thường, `this.someCachedMethod()` trong cùng bean có thể không đi qua `@Cacheable`. Test qua Spring-managed bean/proxy và adapter thật; không suy behavior từ unit test tạo đối tượng bằng `new`.

## 24. Resilience4j/Spring configuration: minh họa, không phải default production

Một ứng dụng có thể dùng Resilience4j circuit breaker/bulkhead/time limiter qua dependency tương thích với Spring Boot version. Ví dụ **cấu hình minh họa**:

```yaml
resilience4j:
  circuitbreaker:
    instances:
      redisRead:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 50
        minimumNumberOfCalls: 20
        failureRateThreshold: 50
        slowCallRateThreshold: 50
        slowCallDurationThreshold: 150ms
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 5
      originRead:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 50
        minimumNumberOfCalls: 20
        failureRateThreshold: 40
        slowCallRateThreshold: 40
        slowCallDurationThreshold: 500ms
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 5
  bulkhead:
    instances:
      originRead:
        maxConcurrentCalls: 24
        maxWaitDuration: 0ms
```

**Các con số trên không được sao chép trực tiếp vào production.** Ngưỡng slow call 150ms ở Redis chỉ để dễ thấy ý tưởng; nếu request Redis budget 100ms thì cần điều chỉnh cho phù hợp. Schema/config property có thể khác giữa Resilience4j/Spring Boot versions; xác minh dependency và integration đang dùng.

### 24.1. Time limiter và bulkhead không tự xử lý I/O timeout

Một `TimeLimiter`/future timeout có thể chỉ kết thúc **việc chờ phía caller**; nếu driver/database tiếp tục chạy, tài nguyên nguồn vẫn bị chiếm. Cần Redis connect/command timeout, HTTP client timeouts, JDBC query/statement timeout và bounded connection pool. Thực nghiệm khi giả lập server treo là bắt buộc.

### 24.2. Circuit breaker metric cần đo thành công chậm

Nếu Redis trả kết quả hợp lệ nhưng mất 600 ms, một breaker chỉ tính exception có thể vẫn CLOSED. Đưa **slow-call duration** và percentiles vào observability; đừng xem “HTTP 200 từ Redis” là khỏe khi nó đã tiêu gần hết deadline.

### 24.3. Thứ tự decorator ảnh hưởng hành vi

Một pipeline có thể gồm:

```text
admission/bulkhead -> circuit breaker -> timeout-bound client -> metrics
```

hoặc thứ tự khác tùy framework. Cần xác định **khi permit được cấp/release**, failure/success được breaker tính ở đâu và wait time nằm trong SLO nào. Không trang trí nhiều annotation rồi nghĩ thứ tự không quan trọng.

## 25. HTTP/API response khi chủ động từ chối

Khi nguồn không thể phục vụ đúng trong deadline, một response rõ ngữ nghĩa tốt hơn request treo không dứt.

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 2

{
  "type": "about:blank",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "Current data cannot be confirmed within deadline"
}
```

`Retry-After` chỉ có ý nghĩa khi retry sau khoảng đó là phù hợp; không phát một thời điểm tùy ý làm client đồng loạt retry. Có thể thêm jitter phía client và idempotency policy. Với rate limit **do chính ứng dụng áp** và đúng hợp đồng, `429 Too Many Requests` có thể phù hợp; nếu upstream outage/saturation, `503` thường diễn tả service unavailability rõ hơn. Đừng sử dụng HTTP status như quy tắc duy nhất; API contract và user experience cũng quan trọng.

### 25.1. Trả stale công khai mà không che giấu tình trạng

Với endpoint cho phép stale fallback, có thể trả `200` kèm metadata `dataAsOf`/revision và telemetry. Tránh phát một header debug làm lộ raw key/tenant/coupon. Nếu qua CDN, phải cân nhắc `Cache-Control` để CDN không biến **degraded stale response** thành một fresh entry mới vượt business hard age.

### 25.2. Command và idempotency trong sự cố

Nếu request checkout timeout, server có thể đã commit lệnh. Client retry phải gửi cùng idempotency key; server tra outcome authoritative, không tự tạo order mới vì request đầu tiên không trả response. Không dùng `@Cacheable` method result làm durable idempotency store cho giao dịch có tiền/hàng hóa.

## 26. Tránh thundering herd khi recovery

Khi Redis phục hồi sau 5 phút outage, nhiều entry có thể đã expired, pod mới restart thì L1 lạnh, database vừa hết lock storm. Nếu mở tất cả breakers/traffic cùng lúc, source có thể nhận đợt miss mới và **sụp lần thứ hai**.

```mermaid
flowchart TD
    A["Redis + DB vừa có tín hiệu phục hồi"] --> B["Half-open probes có giới hạn"]
    B --> C{"Latency/error dưới ngưỡng ổn định?"}
    C -->|Không| D["Giữ degraded mode; backoff/cooldown"]
    C -->|Có| E["Mở traffic theo nấc / tăng permits"]
    E --> F["Warm hot keys có quota thấp"]
    F --> G["Quan sát source QPS, queue và stale age"]
    G --> H{"Ổn định đủ thời gian?"}
    H -->|Không| D
    H -->|Có| I["NORMAL mode; giảm stale fallback"]
```

### 26.1. Recovery là một phase, không phải một boolean

Đừng coi `PING Redis = PONG` hay `SELECT 1` trả nhanh là đủ để bật lại toàn bộ load. Một health probe nhẹ chỉ chứng minh một đường đơn giản còn hoạt động, không chứng minh:

- Redis hot key với payload lớn đã trở lại p99 bình thường;
- Database pool không còn cạn;
- SQL chậm/lock đã hết;
- Replica data revision đã bắt kịp;
- Warm-up không tạo 10.000 writes/s;
- Background tasks/flight registry không còn hàng đợi mắc kẹt.

### 26.2. Dùng traffic ramp và warm-up ưu tiên

Ví dụ minh họa:

```text
Half-open: 5 probes / breaker
Phase 1: 10% bình thường, origin 100 loads/s
Phase 2: 25% nếu 2 phút ổn
Phase 3: 50% nếu latency/error còn đạt yêu cầu
Phase 4: 100% sau ổn định và cache warming vừa đủ
```

Các ngưỡng/thời gian **không phải runbook production mặc định**. Với flash sale, tăng 10% traffic cũng có thể quá nhiều; với hệ nội bộ nhỏ, không cần nhiều phase. Chọn theo load test và SLO.

### 26.3. Warm-up không nên ưu tiên hơn request người dùng

Nếu nguồn chỉ còn 200 QPS an toàn, một job preload 1.000 keys/s sẽ tranh tài nguyên với requests thật. Warm-up phải có quota, có thể pause khi origin p99 hoặc queue tăng, chọn hot set theo dữ liệu có sẵn mà **không đọc tràn keyspace bằng lệnh nặng**.

### 26.4. Đừng xóa toàn bộ stale data khi vừa recovery

Một số cache stale đã được phép làm fallback nếu đợt phục hồi thất bại. Clear toàn bộ vùng trước khi chứng minh origin ổn định có thể xóa lớp bảo vệ cuối cùng, sau đó cả cache và DB lại chậm sẽ không còn giá trị dùng thay thế.

## 27. Capacity planning: từ load bình thường đến trạng thái không cache

Một capacity plan cần trả lời: nếu Redis L2 mất 100% hit, DB/API nguồn chịu bao nhiêu tải?

Giả sử:

```text
Peak API traffic                = 8.000 requests/s
Caffeine L1 hit                 = 40%
Redis L2 hit trong L1 misses    = 80%

L1 misses                       = 8.000 × 0,6 = 4.800/s
Normal source loads (simplified)= 4.800 × 0,2 = 960/s
If Redis L2 bypassed            = 4.800/s
Source load amplification       = 5×
```

Mô hình đơn giản bỏ qua single-flight, multiple source calls/request, negative caching và revalidation; con số thực có thể cao hoặc thấp hơn. Nếu source chỉ chịu 1.200 loads/s, phải **shed/admit có giới hạn**, không hy vọng database chịu 4.800/s.

### 27.1. Có thể tính ngân sách theo mỗi instance

Nếu 20 pods và source budget 1.000 loads/s toàn cluster, phân tán đều cho mỗi pod 50/s chỉ đúng khi traffic/capacity tương đối đều và không có writer quan trọng dùng chung. Nên có headroom và điều phối quota khi hệ yêu cầu; không lấy “source QPS / pod count” làm hard guarantee khi autoscale/uneven traffic.

### 27.2. Little’s Law ở origin loader

Nếu database reads mean latency 0,1 giây, throughput 500 loads/s:

```text
Expected in-flight DB loads ≈ 500 × 0,1 = 50
```

Khi latency lên 1 giây, để giữ 500/s cần ~500 in-flight loads — có thể vượt số connections an toàn. Đó là lý do **giảm admission khi latency tăng** thường cần thiết, không tăng concurrent connections để duy trì throughput bằng mọi giá.

### 27.3. Load shedding theo mức độ quan trọng

Một hệ thống có thể dành quota cho:

```text
Order/auth critical source reads     : reserved capacity
Normal catalog reads                : capped capacity
Recommendations / analytics reads   : low priority
Background refresh / warm-up        : residual capacity
```

Quota cụ thể phải dựa vào business SLO và nguồn có thẩm quyền. Quan trọng là **optional work không được chiếm nguồn lực duy nhất của critical path**.

## 28. Adaptive concurrency: phản ứng theo saturation thay vì một giá trị cố định

Một semaphore cố định 24 loaders/pod có thể phù hợp khi DB khỏe, nhưng trong incident DB p99 tăng gấp 10, 24 requests đang chờ lâu vẫn có thể góp phần làm quá tải.

*Adaptive concurrency limiting* điều chỉnh số công việc được nhận dựa trên latency/queue signals, thử tăng khi nguồn khỏe và giảm khi bắt đầu congestion. Dù dùng thuật toán tự điều chỉnh hay cấu hình tĩnh, cần:

1. **Hard ceiling** không vượt connection/source budget.
2. **Minimum safe floor** cho control probes hoặc critical operations phù hợp.
3. **Smoothing/hysteresis** tránh dao động vì mẫu nhỏ.
4. Phân biệt client-side waiting và server-side execution latency.
5. Không dùng adaptive limit để xử lý correctness (revision/tenant) thay cho domain validation.

### 28.1. Không chuyển mọi lỗi thành một “hạ concurrency” duy nhất

Nếu một query fail nhanh do invalid parameter, giảm origin concurrency là vô lý; nếu HTTP `429` do nguồn rate limit, cần tuân `Retry-After`/budget; nếu network packet loss, có thể giảm attempts nhưng phải điều tra hạ tầng. Classify signal trước khi điều chỉnh.

## 29. Kịch bản hai dependency cùng slow do cùng một nguyên nhân

Redis và database có thể cùng chậm không phải vì hai sự cố độc lập, mà vì:

- Một AZ/network backbone bị nghẽn;
- TLS/certificate rotation gây CPU và reconnect storm;
- Một deployment tạo GC pauses;
- Kubernetes node CPU throttling;
- Hệ thống tracing/logging synchronous làm mọi request chậm;
- Redis and DB requests cùng chạy trên một executor/connection resource;
- Retry storm từ các services upstream.

### 29.1. Fallback sang nguồn có thể không giúp gì

Nếu cả Redis và DB cùng ở remote AZ bị lỗi mạng, bypass Redis để gọi DB **cũng đi qua đường mạng đó**. Retry/hedging sang DB tăng traffic trên đường nghẽn, khiến incident kéo dài.

### 29.2. Dependency graph thay vì “mỗi service một breaker”

```mermaid
flowchart TD
    G["Gateway"] --> A["Catalog API"]
    G --> B["Checkout API"]
    A --> R["Redis"]
    A --> D["Product DB"]
    B --> R
    B --> D
    R --> N["Shared network / AZ"]
    D --> N
```

Nếu Redis và DB cùng nằm trên đường lỗi chung, circuit breaker riêng **vẫn hữu ích để giới hạn công việc**, nhưng root cause analysis cần nhìn shared failure domain, không kết luận “Redis lỗi do DB lỗi” dựa trên correlation.

### 29.3. Health endpoint không được trở thành sự cố mới

Một readiness endpoint gọi Redis GET + DB SELECT có thể bị treo cùng các dependency chậm; orchestrator liên tục restart pods, làm Caffeine L1 lạnh và nhân cache misses. Thiết kế liveness/readiness theo đúng semantics:

- **Liveness:** process còn sống, không nên tùy tiện phụ thuộc một service downstream để quyết định kill JVM.
- **Readiness:** pod có đủ khả năng phục vụ loại traffic dự kiến hay phải tạm rút khỏi load balancing; cần xét degraded mode.
- **Dependency health:** có metric/probe riêng, với timeout và rate giới hạn.

Không tự biến **“Redis chậm” thành “kill mọi pod”**, vì sẽ làm mất local stale snapshots và tăng tải phục hồi.

## 30. Observability: tách symptom, saturation và correctness

Một dashboard có thể báo cache hit rate 95% nhưng p99 1,2 giây vì **hit Redis quá chậm**. Vì vậy cần metric theo:

| Nhóm | Tín hiệu nên đo | Câu hỏi |
| --- | --- | --- |
| Client | End-to-end p50/p95/p99, timeout, 503/429 | User đang đợi bao lâu? |
| Cache | L1/L2 fresh/stale hits, misses, timeouts, slow calls | Chậm ở đâu? |
| Redis client | Pool wait, in-flight commands, RTT, timeout, reconnect | Chậm trước/server/sau Redis? |
| Redis server | CPU, latency, slow operations, memory, evictions, hot slots | Redis có saturation thật? |
| Origin | QPS, SQL p95/p99, connection pool wait, locks, 5xx | Bypass cache có làm nguồn quá tải? |
| Admission | Load permits in-use, queue depth, rejects | Có bảo vệ được capacity? |
| Retry | Attempts/original request, retry budget exhausted | Có amplification? |
| Circuit | OPEN/HALF_OPEN/CLOSED, slow rate, probes | Breaker có flap không? |
| Background | Refresh in-flight, failures, warm-up QPS | Tác vụ nền có chiếm nguồn? |
| Correctness | Stale age, revision mismatch, rejected stale, cross-tenant incidents | Response có còn đúng? |
| Recovery | Cache warm progress, error rate trend, replica lag | Hệ có phục hồi ổn định? |

### 30.1. Các metric có thể bổ sung

```text
cache_read_seconds{tier, region, outcome}
cache_miss_total{region}
cache_timeout_total{tier, region}
origin_load_seconds{operation_class, outcome}
origin_load_rejected_total{reason}
singleflight_waiters{region}
cache_stale_served_total{region, reason}
cache_stale_age_seconds{region}
request_budget_exhausted_total{stage}
retry_attempts_per_request
breaker_state{dependency_class}
cache_version_regression_rejected_total{region}
invalidation_event_lag_seconds{region}
```

Đây là **tên metric gợi ý**, không phải mọi Micrometer/Redis/Spring tự phát hành. Không đưa raw `sku`, tenant ID, user ID hoặc Redis key vào label; cardinality có thể cực lớn và rò dữ liệu.

### 30.2. Correlation ID và trace không đồng nghĩa có thể log mọi key

Một trace nên có các span:

```text
HTTP request
  -> L1 lookup
  -> Redis GET / timeout
  -> source admission
  -> DB pool wait
  -> SQL execution
  -> response serialize
```

Ghi nhận outcome, duration và bounded key class (ví dụ `catalog`, `price`) thay vì full cache key có thông tin cá nhân. Trong sự cố p99, nếu chỉ bật sync debug logs ở mọi request có thể làm vấn đề tệ hơn; dùng sampling.

### 30.3. Định nghĩa SLI degraded mode

Ngoài HTTP availability, nên đo:

```text
fresh_response_rate
stale_allowed_response_rate
stale_rejected_rate
source_attempt_admission_rate
deadline_exceeded_rate
origin_load_amplification
time_to_recover_to_normal
```

Một API có thể trả 200 100% vì stale fallback, nhưng origin mất 30 phút và stale gần vượt hard limit. **User-visible 200 không chứng minh recovery**; dashboard phải cho thấy source health và tuổi bản sao.

## 31. Tín hiệu chuyển chế độ vận hành: tránh auto-failover thiếu kiểm soát

Một điều phối degraded mode cần dữ liệu vừa đủ để quyết định, không nhất thiết một state machine global phức tạp. Ví dụ:

```text
Redis unhealthy signal:
  slow-call-rate cao hơn mức đã thử nghiệm
  hoặc cache timeout-rate tăng liên tục

Origin unhealthy signal:
  DB pool wait p95 tăng
  và origin error/slow rate cao

DUAL_DEGRADED:
  cả cache lẫn origin unhealthy,
  hoặc source admission gần hết quota và cache slow.

Recovery:
  probe success đủ mẫu,
  queue/backlog giảm,
  source capacity ổn qua cửa sổ quan sát,
  cache rebuild không tạo herd.
```

Không chọn threshold chính xác từ bài học; đo baseline theo traffic/time-of-day. Nếu chỉ nhìn Redis p99 mà Redis hit rate cực thấp, có thể đang báo động sai; nếu chỉ nhìn DB CPU mà pool wait tăng do lock, có thể bỏ sót saturation.

### 31.1. Tránh dùng một số đo dạng trung bình

Một mean latency 30 ms có thể che 1% request timeout 3 giây, đặc biệt với endpoint nhiều traffic. Dùng p95/p99, histogram bucket và số requests vượt deadline; tính cùng cửa sổ với error rate và concurrent work.

### 31.2. Điều khiển thủ công và khả năng rollback

Trong incident, cần có cơ chế được phân quyền để:

- Giảm origin admission/refresh/warm-up quota;
- Bật bypass Redis L2 có giới hạn;
- Điều chỉnh stale policy **chỉ trong giới hạn business cho phép**;
- Tạm dừng optional endpoints/refresh jobs;
- Mở traffic phục hồi theo từng nấc;
- Tắt cấu hình mới nếu canary làm chậm cache/source.

Không dùng công tắc “disable all consistency checks” để giảm latency. Thay đổi runbook/feature flag phải có audit, scope, TTL/owner và khả năng rollback.

## 32. Runbook 0–10 phút đầu khi cả cache và nguồn đều chậm

Không có runbook chung nào thay được knowledge về hệ thống, nhưng một quy trình mẫu:

### Pha A — Xác nhận phạm vi và tác động

1. Xác nhận p95/p99 ở API, error rate, in-flight/queue và các endpoint bị ảnh hưởng.
2. So sánh Redis GET latency/timeout với DB/API source latency/pool wait.
3. Kiểm tra có thay đổi traffic, deploy, failover, key schema hoặc cache eviction đột ngột không.
4. Phân loại **read-only public**, **personalized**, **security/checkout command** để không áp fallback sai.
5. Ghi mốc bắt đầu sự cố, dependency/AZ, trạng thái canary/feature flags.

### Pha B — Chặn vòng retry và bảo vệ nguồn

1. Ngừng **retry không cần thiết** ở gateway/clients; không tăng timeout đồng loạt.
2. Kích hoạt/bảo đảm Redis và origin circuit breakers phân loại timeout/slow calls đúng.
3. Giới hạn origin fallback loads bằng concurrency cap và QPS quota.
4. Dừng warm-up/refresh nền không thiết yếu; ưu tiên critical requests.
5. Nếu cache có stale hợp lệ, chỉ cho endpoint đã được business phê duyệt trả stale.
6. Với request không thể phục vụ đúng, trả 503/degraded sớm thay vì queue vô hạn.

### Pha C — Tìm bottleneck

1. Redis: pool wait, RTT, server latency, evictions, big keys, reconnect/failover.
2. Database: pool wait, locks, slow SQL, CPU/IO, replica lag, connection limits.
3. App: thread/worker saturation, CPU throttling, GC, bounded queue, active retries.
4. Common failure domain: AZ/network, deployment mới, shared executor.
5. Kiểm tra cancellation: request timeout rồi SQL có tiếp tục chạy không?

### Pha D — Bảo vệ correctness

1. Khẳng định stale fallback không vượt `staleUntil` hoặc minRevision.
2. Không trả private data sai tenant, quyền đã bị thu hồi hoặc giá/tồn kho chốt từ cache cũ.
3. Theo dõi write/commit và invalidation lag; xác nhận không có stale fill hồi sinh revision cũ.
4. Không `FLUSHALL`/clear toàn cache trong outage khi còn cần stale snapshot để phục vụ an toàn.
5. Nếu command path không thể xác nhận dữ liệu, fail-closed và lưu idempotency outcome thích hợp.

## 33. Runbook phục hồi: từ dual-degraded trở lại bình thường

### Pha E — Kiểm tra nguồn đã khỏe thật chưa

```text
Đủ tín hiệu:
  Source read p95/p99 và pool wait giảm
  Redis GET/SET p95/p99 và errors giảm
  Retries/queues không còn tăng
  Invalidation backlog đang được xử lý
  Pod không restart vòng do readiness/liveness
  Replica/revision lag ở ngưỡng cho phép
```

Nếu chỉ một health endpoint xanh nhưng DB transaction vẫn timeout 80%, chưa được coi là recovery.

### Pha F — Mở lại tải theo nấc

1. Cho circuit-breaker half-open probes với permits giới hạn.
2. Mở một phần request có traffic đại diện; đo p95/p99 và source QPS.
3. Warm hot cache entries theo quota thấp hơn foreground demand.
4. Tăng admission theo nhịp kiểm soát, có thể rollback nấc nếu error/queue tăng.
5. Khi snapshot mới đạt revision/freshness, giảm stale fallback tự nhiên, không reset tất cả cache trước.

### Pha G — Xác nhận và hậu kiểm

```text
Recovery criteria:
  API SLO lại đạt trong thời gian quan sát
  Redis, source latency và queue ở baseline
  Stale-served rate giảm
  Không có stale vượt budget hoặc revision regression
  Invalidation/reconciliation backlog không còn lớn
  Không có order/permission correctness incident mới
```

Sau sự cố, phân tích tại sao cả hai tầng chậm: có chung AZ/CPU pool, retry fan-out, deployment làm cache lạnh hay dữ liệu lớn? Cập nhật chaos tests, số permits và dashboard theo nguyên nhân thật, không chỉ tăng cache TTL.

## 34. Fault injection: kiểm thử đúng sự cố “chậm nhưng chưa down”

Điểm khó nhất là mô phỏng **latency tail và queue saturation**, chứ không chỉ tắt Redis hoặc DB.

### 34.1. Ma trận test tối thiểu

| Redis L2 | Source | L1 | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| Nhanh | Nhanh | Miss | Fresh result, cache fill có kiểm soát |
| Chậm 500 ms | Nhanh | Miss | Bỏ/timeout L2 theo budget, source load không vượt permit |
| Nhanh hit | Chậm 2 s | Miss | Trả Redis fresh nếu hợp lệ, không gọi source |
| Chậm | Chậm | Fresh hit | Trả L1 fresh, không chờ L2/source |
| Chậm | Chậm | Stale public hợp lệ | Trả stale đúng policy, không kéo dài vô hạn |
| Chậm | Chậm | Stale quá hard age | Từ chối/degraded, không giả fresh |
| Chậm | Chậm | Không có snapshot | Bounded rejection, p99 không chờ nhiều timeout nối nhau |
| Redis outage | Source healthy | Miss | Bypass có quota, tránh DB overload |
| Redis recovering | Source recovering | Cold | Traffic ramp, warm-up có quota |
| Redis slow | Source slow | Wrong tenant/revision | Không serve snapshot sai scope/version |

### 34.2. Công cụ test

Có thể dùng proxy mạng test để thêm latency/drop packet, failover Redis trong môi trường cô lập, network fault ở DB/API source, hoặc test adapter giả có latency/cancellation được điều khiển. **Không thực hiện fault injection trực tiếp trên production khi chưa có change control/rollback và SLO phù hợp.**

### 34.3. Đừng viết test chỉ dựa trên `Thread.sleep`

`Thread.sleep(500)` trong unit test dễ flaky và chậm, không mô phỏng pool wait hoặc cancellation. Với state policy, dùng fake clock/ticker và controlled futures/latches; với integration test, dùng proxy thật và đo I/O metrics. Khi test deadline, ưu tiên assertion trên **tổng elapsed time có tolerance** và kiểm tra số source attempts, không đòi exact millisecond.

## 35. Unit test: stale policy không được vượt ranh giới

Ví dụ JUnit 5 kiểm tra `SnapshotPolicy` ở phần 22:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class SnapshotPolicyTest {
    private final Instant t0 =
        Instant.parse("2026-12-05T03:00:00Z");

    private final CachedSnapshot<String> entry =
        new CachedSnapshot<>(
            "tenant-A", 3, 42L,
            t0.plusSeconds(30),
            t0.plusSeconds(120),
            "public-catalog");

    @Test
    void freshBeforeSoftDeadline() {
        assertEquals(SnapshotDecision.FRESH,
            SnapshotPolicy.evaluate(entry, "tenant-A", 3, 42L,
                t0.plusSeconds(20), true, false));
    }

    @Test
    void staleOnlyInApprovedDegradedWindow() {
        assertEquals(SnapshotDecision.STALE_ALLOWED,
            SnapshotPolicy.evaluate(entry, "tenant-A", 3, 42L,
                t0.plusSeconds(60), true, true));

        assertEquals(SnapshotDecision.NOT_USABLE,
            SnapshotPolicy.evaluate(entry, "tenant-A", 3, 42L,
                t0.plusSeconds(60), true, false));

        assertEquals(SnapshotDecision.NOT_USABLE,
            SnapshotPolicy.evaluate(entry, "tenant-A", 3, 42L,
                t0.plusSeconds(121), true, true));
    }

    @Test
    void rejectsDifferentTenantOrInsufficientRevision() {
        assertEquals(SnapshotDecision.NOT_USABLE,
            SnapshotPolicy.evaluate(entry, "tenant-B", 3, 42L,
                t0.plusSeconds(20), true, true));
        assertEquals(SnapshotDecision.NOT_USABLE,
            SnapshotPolicy.evaluate(entry, "tenant-A", 3, 43L,
                t0.plusSeconds(20), true, true));
    }
}
```

Test này chứng minh **logic thuần** phân loại snapshot. Nó **không chứng minh Redis timeout I/O thực**, không chứng minh revision floor tồn tại sau failover, không chứng minh request authorization ở Spring controller. Các điểm đó cần integration/fault tests riêng.

### 35.1. Boundary exact time

Theo code `now.isBefore(freshUntil)`, tại đúng `freshUntil` entry không còn fresh. Tại đúng `staleUntil` cũng không còn stale được phép. Test ở trước/đúng/sau boundary nếu đây là hợp đồng domain. Không dùng wall-clock ngẫu nhiên để test boundary.

### 35.2. Stale validity không cho phép cache null/negative nhầm

Nếu không có entry hợp lệ hoặc source chỉ timeout, không tạo `CachedSnapshot(payload=null)` để coi là “không tìm thấy”. Negative cache cần một **marker đã được nguồn xác nhận vắng mặt**, TTL riêng và invalidation khi entity được tạo.

## 36. Concurrency test: single-flight, bulkhead và cancellation

Để chứng minh giải pháp chống stampede, không chỉ xem response đúng mà phải kiểm tra **số tác vụ nguồn được khởi tạo và còn chạy**.

### 36.1. Test nhiều request cùng một key

```text
Given:
  Cache L1 miss và Redis GET timeout.
  Source load cho key K bị giữ bởi CountDownLatch.
  Origin bulkhead capacity = 8.

When:
  1.000 requests cùng hỏi K, trong cùng pod.

Then:
  Per-key single-flight tạo tối đa 1 loader K đang chạy,
  không 1.000 source calls.
  Waiters có request deadlines riêng.
  Origin semaphore dùng 1 permit cho flight, không 1.000.
  Flight registry được cleanup dù loader success/fail.
```

Thử thêm variant `tenant B + same SKU`. Nếu key scoping phân biệt tenant, hai flight có thể là hai key khác nhau, không được dùng nhầm một kết quả.

### 36.2. Test nhiều key khác nhau

```text
Given:
  Origin capacity = 8 in-flight loads,
  queue capacity = 16.

When:
  10.000 requests cho 10.000 key khác nhau đồng thời.

Then:
  Origin running loads không vượt 8;
  pending queue không vượt 16;
  requests còn lại nhận stale hợp lệ hoặc overload response;
  không tạo 10.000 threads/futures trong queue vô hạn.
```

Một test mock chỉ tăng counter tại call site có thể bỏ sót I/O thật tiếp tục sau timeout; cần đo **active backend requests**, connections và cancellation behavior trong test tích hợp.

### 36.3. Test waiter timeout không hủy shared loader

```text
Shared flight load(K) hoàn tất sau 400 ms.
Waiter A deadline 200 ms.
Waiter B deadline 800 ms.

Expected:
  A timeout / stale fallback đúng policy.
  B vẫn có thể nhận kết quả khi 400 ms.
  Future chung không bị hoàn thành lỗi do A timeout.
  Flight cleanup một lần; no permit leak.
```

### 36.4. Test task nguồn tiếp tục sau HTTP timeout

```text
Given:
  DB statement giả treo 3 giây.
  HTTP request deadline 200 ms.

When:
  Request timeout; caller ngừng chờ.

Then:
  DB/driver query timeout/cancellation dừng công việc trong
  một giới hạn đã chọn; nếu không, metric phải lộ
  active DB work và permits chưa được release.
```

**Nếu chỉ có `Future.cancel(true)` nhưng backend vẫn chạy 3 giây**, test phải coi hệ thống chưa được bảo vệ đủ. Giới hạn ở request layer không thay giới hạn ở server.

## 37. Game day: giả lập sự cố phối hợp nhiều tầng

Một bài diễn tập có thể tiến hành trên môi trường staging với Redis, nguồn DB và Spring instances thật, traffic cô lập.

### 37.1. Giai đoạn bình thường

```text
t0:
  4.000 req/s (mô phỏng)
  Caffeine L1 hit 40%
  Redis L2 hit 80% trong L1 misses
  Origin tải trong ngưỡng
  p99 API đạt SLO
```

Ghi baseline: p50/p95/p99, hit/miss, Redis timeout, DB QPS, pool wait, in-flight, stale age, circuit states, retry attempts, memory.

### 37.2. Giai đoạn Redis tăng độ trễ

```text
t1: Inject Redis roundtrip delay 300–500 ms
```

Kỳ vọng:

1. Redis calls bị giới hạn theo budget, không để mọi request chờ 500 ms nếu budget thấp hơn.
2. Redis circuit nhận diện slow calls/timeout sau đủ mẫu, chuyển OPEN có kiểm soát.
3. Origin fallback QPS tăng nhưng **không vượt budget**.
4. Cached L1 fresh hits tiếp tục nhanh.
5. Queue/thread/connection usage không tăng vô hạn.

### 37.3. Giai đoạn source cũng tăng độ trễ

```text
t2: Inject DB pool wait hoặc slow SELECT 500–900 ms
```

Kỳ vọng:

- Nguồn chỉ nhận số loads theo admission/bulkhead.
- Public catalog có stale snapshot hợp lệ có thể trả nhanh (kèm metadata).
- Read không có stale bị từ chối/degraded đúng deadline.
- Checkout/permission không bypass xác minh thẩm quyền.
- Không tạo storm retries khi cả hai dependency không khỏe.
- Không có unbounded pending queue hoặc thread leak.

### 37.4. Giai đoạn phục hồi

```text
t3: Gỡ Redis latency.
t4: Gỡ DB latency.
t5: Khôi phục traffic từ từ.
```

Kỳ vọng:

1. Redis/source half-open probes có số lượng giới hạn.
2. Warm-up không chiếm permits của foreground critical requests.
3. Origin QPS không vọt lên vượt safe level vì cache cold.
4. Không serve stale quá hard age hoặc dưới minRevision.
5. Stale usage giảm, cache fresh rate tăng, p99 và queue về baseline.

### 37.5. Điều kiện thất bại của diễn tập

```text
FAIL nếu:
  Checkout được chốt bằng data cache không kiểm chứng;
  Cross-tenant snapshot được trả;
  Cache stale age vượt hard budget;
  DB active requests vượt giới hạn lâu vì cancellation kém;
  Retry amplification làm source tải lớn hơn mức an toàn;
  Circuit OPEN mãi không có recovery probes;
  Queue hoặc flight registry tăng không giới hạn;
  Tải phục hồi làm hệ sụp lần hai.
```

Không chỉ báo PASS vì “API vẫn trả 200” trong lúc nguồn đang lỗi; đó có thể là stale fallback và còn nhiều vấn đề correctness/recovery.

## 38. Tình huống thực hành: cache và database cùng chậm do một AZ bị nghẽn

### 38.1. Bối cảnh giả định

Một API đọc catalog chạy 16 Spring pods ở hai AZ:

```text
Peak traffic:                 6.000 req/s
API deadline:                 700 ms
L1 Caffeine hit:              35%
Redis L2 hit:                 85% trên L1 misses
Origin database:              1.000 safe loads/s (giả định)

Incident:
  Một AZ có network RTT tăng 300 ms.
  Redis và DB đều truy cập qua AZ có vấn đề.
  Retry ở gateway đang bật, có nguy cơ nhân traffic.
```

Các số đều **minh họa bài toán**, không phải dự báo cho Redis hay database thật.

### 38.2. Vì sao “bỏ Redis, gọi DB” thất bại?

```text
6.000 req/s
L1 misses = 6.000 × 0,65 = 3.900/s
Normal source load ≈ 3.900 × 0,15 = 585/s
If bypass Redis L2 completely = 3.900 source loads/s
Amplification ≈ 6,7 lần so với normal
```

Nếu gateway retry doubling request traffic trước khi tới service, số source attempts có thể **còn cao hơn**, trong khi database safe capacity chỉ 1.000/s. Kết quả là DB overload, pool exhaustion, timeout và retry loop.

### 38.3. Phương án đề xuất

```mermaid
flowchart LR
    U["Gateway: retry budget & deadlines"] --> API["Spring API"]
    API --> L1["Caffeine fresh/stale snapshots"]
    API --> RC["Redis budget + circuit/bulkhead"]
    RC --> R["Redis L2"]
    RC --> OC["Origin budget + circuit/bulkhead"]
    OC --> DB["DB Source"]
    API --> F["Domain-safe fallback / 503"]
    API --> T["Metrics + incident state"]
```

Trong thiết kế này:

1. Gateway **giảm retries** khi xác nhận server overloaded; không nhân traffic mù.
2. Spring bảo vệ request deadline 700 ms, reserve thời gian serialize response.
3. Redis có budget ngắn hơn và circuit breaker phân loại slow call, nhưng không coi miss là failure.
4. Origin có quota toàn hệ thống dưới safe capacity, được chia/điều phối giữa pods.
5. Catalog public có snapshot L1 cũ hợp lệ có thể serve stale theo hard age; minRevision/tenant/schema phải đúng.
6. Nếu không có snapshot và nguồn hết quota, trả 503 sớm kèm retry policy có jitter.
7. Khi AZ khỏe, mở traffic theo nấc và warm hot keys, không clear toàn cache.

### 38.4. Nếu API là checkout thay vì catalog?

Giữ nguyên biện pháp bảo vệ thời gian/tải, nhưng **không trả stale price/quota/stock để chốt giao dịch**. Nếu không thể xác nhận quote hoặc reserve tồn kho một cách đúng đắn, trả lỗi/tạm hoãn có idempotency và UX tương ứng. **Latency SLO không vượt lên trên bất biến tiền/hàng.**

### 38.5. Tiêu chí thành công

| Tiêu chí | Mức yêu cầu |
| --- | --- |
| API p99 | Trong degraded SLO được phê duyệt, không timeout kéo dài vô hạn |
| Origin load | Không vượt safe QPS/concurrency budget |
| Retry amplification | Được giới hạn và có metric |
| Cache stale age | Không vượt business hard age |
| Cross-tenant/revision violations | Không được xảy ra |
| Command correctness | Không chốt khi chưa có nguồn có thẩm quyền |
| Recovery | Không lặp lại DB/Redis overload vì cold-cache herd |

Không lấy số giả định làm pass thresholds production; ghi SLO thật của mỗi endpoint và mỗi tầng.

## 39. Những nhầm lẫn phổ biến khi xử lý dual-slow-path

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Cache timeout nghĩa là cache miss.” | Timeout chỉ là unknown; có thể key tồn tại. |
| “Redis chậm thì cứ gọi thẳng DB.” | Bypass L2 có thể nhân tải DB nhiều lần; phải có source admission. |
| “Redis và DB chưa mất kết nối thì không cần degraded mode.” | Latency/queue saturation vẫn có thể khiến service không đáp ứng deadline. |
| “Tăng timeout để hệ có thời gian hồi phục.” | Timeout dài giữ tài nguyên lâu, tăng in-flight và có thể làm overload nặng hơn. |
| “Timeout mỗi tầng 500ms không ảnh hưởng API deadline 800ms.” | Các timeout cộng dồn và retry có thể vượt deadline. |
| “Circuit breaker tự quyết định có trả stale được không.” | Domain, tenant, revision, hard validity mới quyết định. |
| “Cache hit 200 nghĩa là hệ ổn.” | Redis hit có thể rất chậm; response có thể stale hoặc sai version. |
| “Caffeine L1 tự đồng bộ mọi pod.” | L1 là state theo JVM; cần invalidation/version guard. |
| “Redis L2 shared là strongly consistent với DB.” | Replication/invalidation/outbox có lag và failover rủi ro. |
| “Cache TTL=30s thì còn stale fallback 2 phút.” | Entry có thể bị xóa sau 30s; retention khác freshness. |
| “`@Cacheable` tự có circuit breaker, SWR và source quota.” | Không; cần adapter/policy/provider integration. |
| “Single-flight một pod nghĩa toàn cluster chỉ một DB load.” | Mỗi pod có registry riêng; nhiều keys/pods vẫn tạo nhiều loads. |
| “Join cùng future là dùng mỗi waiter một origin permit.” | Permits nên theo underlying loader, không theo mỗi waiter. |
| “Retry GET không gây hại vì idempotent.” | Vẫn nhân tải và tăng tail latency trong overload. |
| “`Future.cancel(true)` dừng ngay SQL ở database.” | Không bảo đảm remote I/O đã dừng; cần driver/statement timeout. |
| “Waiter A hết hạn nên shared future của B cũng phải timeout.” | Mỗi waiter có deadline riêng, không phá flight chung. |
| “Hedging luôn giúp p99.” | Khi sources cùng saturation, hedging có thể làm tệ hơn. |
| “Bật breaker một lần sẽ không cần hồi phục theo nấc.” | Half-open/recovery ramp cần kiểm soát để tránh herd và flapping. |
| “Redis PING xanh nghĩa cache khỏe.” | PING không đo full value read, deserialize, hot shard và queue under load. |
| “Liveness fail vì Redis chậm nên restart mọi JVM.” | Có thể làm L1 lạnh và nhân misses; readiness/liveness cần đúng semantics. |
| “Thêm replica Redis là tự giải quyết độ mới.” | Replica có thể lag; minRevision/consistency phải kiểm soát. |
| “Khi outage nên clear cache để lấy dữ liệu mới.” | Clear có thể xóa stale fallback và tạo cold-cache storm. |
| “Trả stale 200 đồng nghĩa người dùng có thông tin hiện hành.” | Cần data-as-of, hard stale policy và correctness guard. |
| “Trả 403 khi auth service timeout là hợp lý.” | Không nên giả quyết định deny đã được xác minh; có thể fail-closed bằng 503. |
| “Tất cả request đều cần ưu tiên như nhau.” | Optional work có thể làm critical operation không còn permit/connection. |
| “Mở lại 100% traffic khi Redis vừa PONG là recovery.” | Cần half-open probes, warm-up có quota và quan sát source QPS/p99. |
| “Metric labels càng chi tiết theo key càng tốt.” | Raw key/user/SKU gây cardinality cao và có thể lộ dữ liệu. |
| “Cache chứa revision thấp nhưng nhanh thì cứ trả.” | Nếu caller yêu cầu minRevision cao hơn, phải từ chối. |
| “Một `@Transactional` làm Redis và DB trở thành một commit.” | DB/cache transactions thường không atomic xuyên hệ, cần outbox/fencing nếu cần. |

## 40. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao cache và database “còn sống” nhưng vẫn cần chế độ chịu lỗi?

**Câu 2.** Cache miss khác cache timeout ở điểm nào?

**Câu 3.** Với API deadline 800ms, Redis timeout 500ms và DB timeout 700ms có đảm bảo trả đúng deadline không?

**Câu 4.** Vì sao deadline nên dùng monotonic clock trong cùng JVM?

**Câu 5.** Little’s Law giải thích ra sao khi p99/mean latency tăng?

**Câu 6.** Redis L2 hit cao, nhưng Redis GET p99 lên 500ms. Có thể kết luận cache khỏe không?

**Câu 7.** Tại sao Redis timeout không được cache thành `NOT_FOUND`?

**Câu 8.** Caffeine L1 có thể giúp lúc Redis chậm như thế nào? Giới hạn lớn nhất là gì?

**Câu 9.** Nêu ba điều kiện phải kiểm tra trước khi trả một stale snapshot.

**Câu 10.** Nếu stale snapshot có revision 42 nhưng caller yêu cầu minRevision=43, circuit OPEN có cho phép trả 42 không?

**Câu 11.** Một source DB chỉ chịu an toàn 600 loads/s; bình thường cache giới hạn source load 200/s, bypass cache thành 2.000/s. Cần làm gì?

**Câu 12.** Single-flight có bảo đảm mọi pod chỉ một source load cho cùng key không?

**Câu 13.** Khi 10.000 requests hỏi 10.000 key độc nhất, single-flight theo key có giảm còn 1 load không?

**Câu 14.** Vì sao kết hợp concurrency limit và rate limit tốt hơn chỉ dùng một trong hai?

**Câu 15.** Circuit Redis nên coi một cache miss nhanh là failure không? Một slow hit thì sao?

**Câu 16.** Vì sao retry hai tầng có thể tạo retry storm trong dual degraded mode?

**Câu 17.** `Future.cancel(true)` có chắc dừng SQL từ xa không?

**Câu 18.** Waiter A timeout trong shared flight, B còn chờ. Điều gì không được xảy ra?

**Câu 19.** Khi nào hedged requests có thể làm hệ thống tệ hơn?

**Câu 20.** Vì sao optional recommendations không nên dùng hết DB permits của checkout?

**Câu 21.** Một loader revision 41 đến Redis sau khi writer commit revision 42. Cần cơ chế gì?

**Câu 22.** Nếu Redis TTL vật lý là 30s nhưng business cho phép stale fallback tới 2 phút, có còn snapshot sau 60s không?

**Câu 23.** Health `PING` Redis thành công có chứng minh mọi cache region khỏe không?

**Câu 24.** Vì sao restart mọi pod khi Redis chậm có thể làm sự cố nặng hơn?

**Câu 25.** Trong recovery, vì sao cache warm-up phải có quota riêng?

**Câu 26.** Dashboard chỉ có HTTP 200 rate, thiếu thông tin gì khi dùng stale-if-error?

**Câu 27.** Khi DB connection pool wait cao, retry SQL ngay có thể giúp hay hại?

**Câu 28.** Một request checkout đang timeout mà không biết order đã commit chưa, retry an toàn cần gì?

**Câu 29.** Vì sao 429 và 503 không hoàn toàn thay thế nhau?

**Câu 30.** Một kiến trúc Redis và DB cùng remote AZ bị nghẽn, parallel fallback có chắc giảm latency không?

### Đáp án gợi ý

1. Latency và queue saturation có thể làm API vượt deadline, chiếm thread/connection dù dependency chưa down.
2. Miss xác nhận key không có; timeout là chưa biết kết quả, không được suy not found.
3. Không; timeout cộng dồn và overhead vượt 800ms, phải có request deadline chung.
4. Monotonic clock đo elapsed time ổn định khi wall clock điều chỉnh; không dùng raw nanoTime xuyên máy.
5. Với throughput tương đối ổn định, concurrent work ~ throughput × latency; latency tăng kéo in-flight tăng và dễ saturation.
6. Không; phải đo timeouts/slow-call rate, pool wait, deserialization và p99 cuối request.
7. Lỗi hạ tầng không chứng minh bản ghi vắng mặt; negative cache cần confirmed absence.
8. Fresh/stale đã được phép ở L1 tránh Redis; nhưng pod cold, memory, invalidation và consistency giữa pod là giới hạn.
9. Tenant/variant đúng, schema hợp lệ, đủ revision, chưa vượt staleUntil, endpoint cho phép và không có revocation.
10. Không; phải tải nguồn đủ version hoặc trả degraded/timeout đúng hợp đồng.
11. Giới hạn source admissions dưới capacity, serve stale hợp lệ/partial hoặc reject sớm; không bypass vô hạn.
12. Không; registry local chỉ một pod, nếu muốn xuyên pod cần coordination phù hợp hoặc chấp nhận nhiều loads.
13. Không, key khác nhau vẫn tạo nhiều loads; cần global concurrency/rate/queue limits.
14. Concurrency cap số tác vụ đồng thời, rate cap số bắt đầu mỗi giây; tốc độ loader thay đổi sẽ làm throughput khác nhau.
15. Miss nhanh không phải lỗi; slow hit có thể được tính slow-call nếu vượt ngưỡng độ trễ.
16. Gateway/Redis/DB cùng retry làm số attempts tăng và giữ tài nguyên vượt deadline.
17. Không; phải cấu hình client I/O và DB statement/server timeout, kiểm tra backend work thực tế.
18. Không được hoàn thành lỗi shared future đang phục vụ B chỉ vì A hết deadline.
19. Khi nguồn cùng overload hoặc không có spare capacity, request phụ chỉ nhân tải.
20. Optional work có thể làm critical path không còn connections/permits, cần phân loại priority.
21. Revision/generation fence và publish-if-not-older nguyên tử, không PUT vô điều kiện.
22. Không chắc, key Redis có thể đã expire; phải có physical retention phù hợp khác freshness.
23. Không, PING chỉ thử đường đơn giản, không phản ánh payload/hot shard/latency tails.
24. Mất L1 snapshots, cache lạnh và tăng source loads; readiness/liveness phải phản ánh đúng chức năng.
25. Warm-up có thể tranh capacity với requests thật; cần bounded, pausable và theo dõi source headroom.
26. Thiếu origin errors/timeout, stale served count/age, revision mismatches và recovery progress.
27. Thường có hại nếu pool đã saturated; cần admission, phân tích locks/SQL, retry có budget.
28. Idempotency key và ledger/outcome có thẩm quyền để tránh tạo order/charge lần hai.
29. `429` thường thể hiện rate limit với client; `503` thể hiện service temporarily unavailable, theo API contract.
30. Không; cùng failure domain, parallel/hedged requests có thể tăng network/DB saturation.

## 41. Checklist production cho tình huống cache và nguồn đều chậm

### 41.1. Hợp đồng nghiệp vụ và freshness

- [ ] Mỗi endpoint có latency SLO, hard deadline và response reserve được định nghĩa rõ.
- [ ] Có phân loại endpoint **public read**, **private read**, **authorization/security**, **checkout/command** và optional workload.
- [ ] Có bảng cho biết dữ liệu nào được phép stale, tối đa bao lâu, và khi nào phải fail-closed.
- [ ] Stale entry có metadata schema/tenant/revision/freshUntil/staleUntil hợp lệ; không dùng Redis TTL như bằng chứng business validity.
- [ ] Không trả stale khi caller yêu cầu `minRevision` lớn hơn, đã biết revocation hoặc dữ liệu ngoài phạm vi quyền.
- [ ] Không dùng cached price/stock/coupon quota để chốt giao dịch khi nguồn thẩm quyền không thể xác minh.
- [ ] Không biến cache timeout/source timeout thành negative-cache `NOT_FOUND`.
- [ ] Có cơ chế thông báo `dataAsOf` hoặc trạng thái degraded phù hợp cho response công khai.

### 41.2. Deadline và I/O

- [ ] Có request deadline **chung** xuyên Redis/source, không cộng nhiều timeout dẫn tới vượt SLO.
- [ ] Thời gian chờ permit/queue/connection pool được tính vào tổng deadline.
- [ ] Redis connect/command timeout, HTTP client timeouts và DB statement/query timeout được cấu hình ở driver/server nơi có thể.
- [ ] Khi caller timeout, kiểm tra underlying I/O/SQL có dừng không; không chỉ hủy `Future` rồi release permit sớm.
- [ ] Shared flight không bị hủy bởi timeout một waiter; mỗi waiter có deadline riêng.
- [ ] Retry có budget, backoff/jitter, không nhiều tầng cùng nhân attempts và không retry command không idempotent.

### 41.3. Bảo vệ năng lực nguồn

- [ ] Redis và origin có circuit breaker/slow-call policy độc lập khi cần, không coi miss nhanh là lỗi.
- [ ] Origin loads có concurrency cap, QPS cap, bounded queue và chủ động reject khi bão hòa.
- [ ] Tính giới hạn **toàn cluster**, không chỉ per-pod; tính cả traffic từ service khác và warm-up.
- [ ] Dùng per-key single-flight cho hot keys; vẫn giới hạn nhiều distinct keys.
- [ ] Optional workloads và background refresh không tranh hết connection/permits của critical operations.
- [ ] Hedged/parallel reads chỉ được bật khi có spare capacity và correctness/version guard.
- [ ] Không tăng thread pool, connection pool hoặc timeout tùy hứng khi cả Redis/DB đã saturated.
- [ ] Caffeine L1 có size bound, immutable snapshots, đúng invalidation/generation và không dùng stale vô hạn.

### 41.4. Consistency và an toàn dữ liệu

- [ ] Cache key chứa đủ tenant/locale/authorization-dependent scope; không lộ thông tin nhạy cảm trong key/log.
- [ ] Cache envelope có schemaVersion, dataRevision/generation khi nghiệp vụ yêu cầu.
- [ ] Cache publish chặn kết quả loader đến muộn bằng conditional compare/fence.
- [ ] DB update/invalidation có after-commit/outbox/replay nếu không thể mất event.
- [ ] Redis replica/failover được test với lag và floor state recovery.
- [ ] Circuit-open/fallback **không** bypass authorization, quota, checkout validation hoặc atomic inventory reservation.
- [ ] Idempotency ledger cho command được lưu bền theo cửa sổ retry, không chỉ dựa vào method cache.

### 41.5. Quan sát và cảnh báo

- [ ] Có end-to-end p50/p95/p99, deadline exceeded, 503/429 và client retry rate.
- [ ] Có Redis hit/miss/timeout/slow call, client pool wait, server latency/memory/evictions.
- [ ] Có origin QPS, SQL query p95/p99, DB pool wait/locks và source errors.
- [ ] Có in-flight permit counts, queue depth, admission rejects, single-flight waiter count.
- [ ] Có breaker state/half-open probes, retry amplification, background refresh load.
- [ ] Có stale-served count/age, stale-rejected, revision mismatch, invalidation event lag.
- [ ] Metrics không gắn raw key/SKU/user ID làm labels; tracing có sampling phù hợp.
- [ ] Dashboard phân biệt source đã phục hồi với chỉ số HTTP 200 đang được stale fallback che.

### 41.6. Diễn tập và phục hồi

- [ ] Có fault test Redis slow 300–500ms **chứ không chỉ Redis down**.
- [ ] Có fault test database connection pool wait/SQL slow trong cùng window.
- [ ] Có test request deadline cạn, source permit hết và không có stale value.
- [ ] Có test stale hợp lệ/quá hạn/sai tenant/revision, bao gồm clock boundaries.
- [ ] Có load test 1 hot key và 10.000 distinct keys, kiểm tra bounded concurrency/queue.
- [ ] Có test waiter timeout không giết shared flight và I/O thật dừng theo policy.
- [ ] Có diễn tập Redis/DB phục hồi, cache cold start, half-open traffic và warm-up có quota.
- [ ] Liveness/readiness không tự làm restart storm và mất Caffeine snapshots trong outage.
- [ ] Runbook có owner, điều kiện chuyển chế độ, rollback feature flags và quy trình hậu kiểm.
- [ ] Recovery xác nhận **freshness + source latency + capacity + correctness**, không chỉ dependency health probe xanh.

## 42. Tổng kết: ổn định hệ thống là quản lý công việc chưa hoàn tất

Khi **cache và nguồn đều chậm**, khả năng chịu lỗi không đến từ một timeout, một circuit breaker hay một `@Cacheable` annotation. Nó là sự phối hợp ba bất biến:

1. **Thời gian:** mỗi request có deadline chung, mỗi hop chỉ được chi tiêu trong phần ngân sách còn lại, và I/O thực phải có timeout/cancellation phù hợp.
2. **Tải:** mỗi nguồn có bounded concurrency, rate quota, bounded queues; single-flight tránh lặp loader hot key, còn load shedding tránh nhận công việc không thể hoàn tất.
3. **Tính đúng đắn:** stale fallback chỉ tồn tại trong phạm vi domain cho phép, đúng tenant/schema/revision và không vượt hard stale age; command giao dịch không được chốt bằng snapshot chưa xác nhận.

```mermaid
flowchart TD
    A["Request + request deadline"] --> B{"Có L1 fresh hit?"}
    B -->|Có| OK["Trả fresh"]
    B -->|Không| C{"Redis L2 còn circuit/permit/budget?"}
    C -->|Có| D["Bounded Redis attempt"]
    D -->|Fresh hit| OK
    D -->|Miss/slow| E{"Origin còn admission và deadline?"}
    C -->|Không| E
    E -->|Có| F["Single-flight + bounded origin load"]
    F -->|Fresh| G["Version-safe publish + return"]
    F -->|Error/slow| S{"Có stale đúng domain?"}
    E -->|Không| S
    S -->|Có| T["Trả stale trong hard budget + telemetry"]
    S -->|Không| R["Reject/degraded nhanh; bảo vệ hệ thống"]
    G --> M["Observability + recovery control"]
    T --> M
    R --> M
```

**Kết luận cốt lõi:** Ở module **DATA_CACHING**, cache phải giúp giảm độ trễ và tải nguồn trong trạng thái khỏe, nhưng khi Redis và database/API nguồn cùng chậm, mục tiêu chuyển thành **bảo vệ năng lực phục hồi và giữ dữ liệu đúng theo hợp đồng**. Không mở vô hạn retries, không bỏ giới hạn nguồn khi bypass cache, không reset stale age để duy trì HTTP 200 và không làm pod restart hàng loạt vì dependency slow. Một hệ thống vận hành đáng tin cậy biết **trả nhanh khi có dữ liệu hợp lệ, thử nguồn trong ngân sách, phục vụ stale có giới hạn, từ chối đúng lúc và khôi phục traffic từ từ**. Chỉ khi các quyết định này được kiểm chứng qua fault/load tests, đo latency cùng saturation và duy trì data correctness, phương án chịu lỗi mới thực sự hoàn chỉnh.
