# Redis mất kết nối, hot key hoặc tăng cache miss trên Alibaba Cloud

## 1. Mục tiêu bài học và phạm vi

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học thiết kế, triển khai và vận hành ứng dụng trên Alibaba Cloud: RAM, VPC, ECS, OSS, RDS, container, serverless, giám sát, bảo mật và chi phí. Ở chương **Khắc phục sự cố**, bài **Redis mất kết nối, hot key hoặc tăng cache miss** cung cấp quy trình chẩn đoán một lớp cache có thể trở thành điểm nghẽn của toàn ứng dụng.

Tên dịch vụ trong tài liệu chính thức Alibaba Cloud hiện hành là **Tair (Redis OSS-compatible)**, bao gồm những lựa chọn tương thích Redis OSS và các edition/architecture Tair. Trong bài, từ **Redis** chỉ mô hình/luồng giao thức Redis-compatible; các tính năng quản trị cụ thể như **CloudDBA, Top Key Statistics, read/write splitting, instance diagnostics** phải được đối chiếu theo **edition, engine/minor version, architecture (standard/cluster), connection mode (proxy/direct) và region** của instance đang dùng. Không giả định mọi lệnh, thông số và màn hình console có trên mọi edition.

Sau bài học, người học có thể:

1. Phân biệt lỗi **kết nối TCP/DNS/VPC/whitelist**, lỗi **TLS và xác thực**, **pool exhaustion**, **timeout vì Redis chậm**, và lỗi tạm thời khi **primary/secondary switchover**.
2. Giải thích sự khác nhau giữa **hot key**, **big/large key**, **cache stampede/breakdown**, **cache avalanche**, **cache penetration** và **eviction**.
3. Xây dựng cây quyết định từ **triệu chứng → phép đo → giả thuyết → phép thử → biện pháp giảm tác động → xác minh**.
4. Dùng Tair console/CloudDBA, CloudMonitor, ARMS, SLS và phép đo của Spring Boot/Lettuce/Jedis để tương quan lỗi cache với độ trễ API và tải RDS.
5. Đọc các metric `keyspace_hits`, `keyspace_misses`, `expired_keys`, `evicted_keys`, `connected_clients`, CPU, memory, QPS, bandwidth, p95/p99 và hit rate **theo cửa sổ thời gian**, không suy diễn từ bộ đếm tích lũy.
6. Xử lý hot key bằng local cache/single-flight, phân tán tải đọc có kiểm soát, giảm truy vấn đắt và thận trọng với đồng bộ dữ liệu.
7. Thiết kế cache-aside, TTL jitter, negative caching, refresh ahead và circuit breaker có giới hạn để giảm ảnh hưởng lên database.
8. Viết runbook sự cố và bài thực hành an toàn, chứng minh điều kiện phục hồi theo SLO thay vì chỉ thấy lệnh `PING` trả `PONG`.

**Tình huống xuyên suốt:** `order-service` Spring Boot chạy trên ECS/ACK phía sau ALB, kết nối một Tair instance qua VPC để cache thông tin sản phẩm và giá, trong khi RDS MySQL là nguồn dữ liệu gốc. Trong đợt flash sale, đồng thời xuất hiện:

- Ứng dụng báo `RedisConnectionFailureException` hoặc `RedisCommandTimeoutException`.
- Một key `product:flash-sale:sku-42` chiếm QPS quá lớn.
- Hit rate giảm, RDS tăng CPU/slow SQL và API checkout p95 tăng mạnh.

Ba triệu chứng **có thể liên quan**, nhưng phải xác định thứ tự nguyên nhân. Ví dụ hot key khiến Redis quá tải và timeout, app coi timeout là miss rồi đổ truy vấn xuống RDS. Ngược lại, một release đổi namespace keys cũng có thể làm hit rate giảm trước, khiến Redis ghi thêm và connection pool tăng.

## 2. Redis trong kiến trúc Alibaba Cloud: hiểu điểm kết nối trước khi sửa

### 2.1. Sơ đồ thành phần

```mermaid
flowchart LR
  Client["User / API request"] --> ALB["ALB / Ingress"]
  ALB --> App["Spring Boot trên ECS/ACK"]
  App -->|"Redis protocol / TLS / VPC"| Tair["Tair (Redis OSS-compatible)"]
  App -->|"cache miss / fallback"| RDS[("RDS MySQL - source of truth")]
  App -. "metrics, logs, traces" .-> ARMS["ARMS / SLS / CloudMonitor"]
  Tair -. "CPU, QPS, keys, connections" .-> DBA["CloudDBA / Performance Trends"]
  RDS -. "CPU, SQL latency, connections" .-> ARMS
```

Cần phân biệt **dùng Redis như cache có thể tái tạo** và **dùng Redis như kho trạng thái nghiệp vụ**. Nếu Redis chỉ cache catalog, có thể fallback về RDS trong ngân sách tải nhất định. Nếu Redis đang chứa **distributed lock, idempotency key, session bắt buộc, inventory reservation, rate-limit security hoặc queue**, việc “fail-open” khi Redis lỗi có thể dẫn tới **double charge, vượt tồn kho hoặc bỏ qua giới hạn bảo mật**. Chọn phương án dự phòng theo ý nghĩa dữ liệu, không theo sở thích công cụ.

### 2.2. Kiến trúc kết nối ảnh hưởng cách xử lý

| Dạng Tair | Đặc điểm | Rủi ro/điều cần kiểm |
| --- | --- | --- |
| **Standard primary/secondary** | Endpoint đến instance HA; secondary dùng cho failover | Switchover có thể gây mất kết nối tạm thời; client phải reconnect |
| **Cluster proxy mode** | Client qua proxy đến shards; proxy xử lý định tuyến | Proxy connections, pending requests, cấu hình proxy, skew tại data node |
| **Cluster direct mode** | Client hiểu Redis Cluster protocol, truy cập shards trực tiếp | Topology refresh, `MOVED`/`ASK`, đủ route tới các shard, TLS/edition constraints |
| **Read/write splitting** | Đọc được proxy phân phối tới read replicas, ghi tới primary | Stale read do replication lag; thay cấu hình có thể ngắt kết nối tạm |
| **Self-managed Redis trên ECS/ACK** | Operator quản OS, Sentinel/Cluster, persistence và monitoring | Cần kiểm Redis process/systemd/pod, disk, failover, config riêng |

Với **cloud-native cluster instance** một số connection mode được chọn khi tạo instance, **không thể chuyển proxy↔direct tại chỗ**; phải tạo/khôi phục instance mới hoặc di chuyển dữ liệu theo quy trình được hỗ trợ. Không coi đổi endpoint trong Spring Boot là đủ để biến client thông thường thành Redis Cluster client.

**Sự thật vận hành:** endpoint dạng **DNS name** thường giữ nguyên sau switchover theo hỗ trợ của Tair; không hardcode IP backend hoặc IP primary data node. Tài liệu Tair ghi sự gián đoạn ngắn khi failover, một số trường hợp đến khoảng **30 giây** theo instance/operation; ứng dụng vẫn phải có retry/reconnect và xử lý request thất bại.

## 3. Ưu tiên bảo vệ hệ thống: 5 phút đầu của incident

Trước khi chạy lệnh Redis, xác định mức độ ảnh hưởng:

- API nào bị lỗi? **Đọc catalog**, **checkout**, **login**, **payment** hay background jobs?
- Có mất an toàn dữ liệu không? Có **hai luồng ghi**, mất idempotency hoặc ghi đơn trùng không?
- Mức độ lan truyền: một pod/instance, một AZ, một Redis shard hay toàn application?
- Có thay đổi gần đây: deploy image, rotate secret, modify whitelist, TLS, RDS/Redis scaling, hot sale, TTL policy hay cache clear?
- Tải RDS còn chịu được bao nhiêu phần trăm fallback? Nếu Redis miss tăng 10 lần, có thể cần **rate limit/load shedding** ngay thay vì cho toàn bộ traffic đổ xuống DB.

### 3.1. Thứ tự thao tác khi sự cố đang xảy ra

1. **Kích hoạt incident owner**, ghi thời gian bắt đầu theo UTC, service/region/instance ID và request impact; đóng băng các thay đổi không cấp thiết.
2. **Không** chạy `FLUSHALL`, `FLUSHDB`, `KEYS *`, `MONITOR` kéo dài hoặc restart Tair trên production chỉ vì “cache trục trặc”.
3. Đọc nhanh dashboard: cache success/error, QPS, hit rate, connected clients, Redis CPU/memory/traffic, RDS QPS/CPU/connection pool, HTTP 5xx/p95.
4. Chọn đúng một trong ba nhánh chính: **kết nối** / **hot key-saturation** / **cache miss tăng**. Nếu nhiều nhánh cùng đúng, xếp sự kiện theo thời gian để tìm nguyên nhân ban đầu.
5. **Giảm blast radius**: hạ traffic không thiết yếu, tắt batch/cache warmer lỗi, giữ stale catalog có giới hạn hoặc chặn các request làm RDS cạn connections.
6. Thu thập bằng chứng trước khi restart/thay đổi cấu hình; sau đó thay **một biến mỗi lần** khi có thể, đo kết quả.

### 3.2. Sơ đồ quyết định ban đầu

```mermaid
flowchart TD
  A["Alert Redis lỗi / API chậm / cache miss tăng"] --> B{"App kết nối/TLS/AUTH được?"}
  B -->|"Không"| C["Kiểm endpoint, DNS, VPC, whitelist, TLS, credentials"]
  B -->|"Có"| D{"Redis command latency/QPS/CPU/traffic cao?"}
  D -->|"Có"| E["CloudDBA: shard, Top Key, slowlog, pending requests"]
  D -->|"Không"| F{"Hit ratio giảm / RDS miss path tăng?"}
  F -->|"Có"| G["So TTL/expired/evicted, deployment, namespace, key generation"]
  F -->|"Không"| H["Xem app pool, timeout, serialization, tracing và workload mix"]
  C --> I["Khắc phục theo giả thuyết; test từ cùng workload"]
  E --> I
  G --> I
  H --> I
  I --> J{"SLO API + RDS + Tair ổn qua cửa sổ theo dõi?"}
  J -->|"Không"| A
  J -->|"Có"| K["Đóng incident, lưu evidence và corrective action"]
```

**Không dùng một `PING` thành công để tuyên bố mọi Redis operation bình thường.** `PING` có thể qua được trong khi `GET` key lớn/slow Lua, pool exhaustion, proxy queue hay RDS fallback vẫn làm checkout hỏng.

## 4. Metric và cách đọc đúng trước khi kết luận

### 4.1. Dashboard nhiều tầng

| Nguồn | Metric/chỉ số | Câu hỏi |
| --- | --- | --- |
| **Ứng dụng/ARMS** | Redis command success/error/timeout, p50/p95/p99, cache hit/miss theo cache name, fallback, circuit-open count | App thực sự đang nhìn thấy vấn đề nào? |
| **Tair CloudDBA Performance Trends** | CPU, used memory, QPS, connection count, response time, network traffic, key hit ratio | Tải/độ trễ Tair thay đổi từ khi nào? |
| **Tair Top Key Statistics** | Hot key QPS, big key size/element count, historical top keys | Có một số keys tạo lệch tải? |
| **Tair slow query logs** | Command, duration, client/source, time | Command nào chặn những requests khác? |
| **CloudMonitor Redis integration** | `hits`, `misses`, `evicted_s`, `expired`, `memory_usage`, `redis_up` | Miss tăng vì TTL, eviction hay truy cập mới? |
| **Tair instance/cluster** | Per-node/shard CPU/memory, proxy latency, connection utilization, traffic in/out | Chỉ một shard nghẽn hay cả instance? |
| **ECS/ACK** | CPU throttling, GC, network, DNS, pod restarts, connection pool wait | Lỗi xuất phát từ client runtime? |
| **RDS** | QPS, CPU/IOPS, slow queries, DB connection usage, p95 | Cache miss đang gây thác lũ về nguồn? |
| **ALB/HTTP** | Successful RPS, 5xx, p95 checkout, rate limit | Tác động tới người dùng là bao nhiêu? |

Metric **Tair Redis cache hit ratio** có thể lấy từ dịch vụ/console; **application hit ratio** cần được gắn nhãn riêng vì chúng không đo cùng tập hoạt động.

### 4.2. Hit rate phải tính theo khoảng thời gian

Bộ đếm Redis như `keyspace_hits` và `keyspace_misses` là giá trị **tích lũy** từ khi process được khởi động; thường tăng, trừ restart/failover/reset. Vì vậy không lấy:

```text
HIT_1 / (HIT_1 + MISS_1)
```

ở một thời điểm rồi so với tháng trước mà không xét uptime/traffic mix. Đối với cửa sổ `[t0,t1]`:

```text
ΔH = keyspace_hits(t1)   - keyspace_hits(t0)
ΔM = keyspace_misses(t1) - keyspace_misses(t0)

Redis_keyspace_hit_rate_5m = ΔH / (ΔH + ΔM) × 100%

Ví dụ:
  ΔH = 9.000, ΔM = 1.000 -> 90% trong 5 phút
  Sau sự cố: ΔH = 6.000, ΔM = 4.000 -> 60%
  Miss count tăng: 4.000 / 1.000 = 4 lần ở cùng request mix
```

Nếu `ΔH + ΔM = 0` thì tỷ lệ **không xác định**, không gán tự động 100%. Nếu counter giảm do restart/HA switchover, phải đánh dấu **counter reset** và tính lại cửa sổ hợp lệ. Với Prometheus dùng `rate()`/`increase()` phù hợp thay vì trực tiếp trừ qua restart.

**Chú ý:** `keyspace_hits/misses` đếm một lớp thao tác Redis và phụ thuộc loại command; nó **không hoàn toàn bằng tỷ lệ @Cacheable cache hit** trong ứng dụng, cũng không phản ánh local L1 cache hay HTTP cache. Application instrumentation cần phân biệt `cache_hit`, `cache_miss`, `cache_error`, `cache_bypass` và `fallback_success`.

### 4.3. Metric phải đọc theo chuỗi nhân quả

Ví dụ:

```text
10:00 deploy v2 -> cache key prefix thay đổi
10:01 application cache misses tăng
10:02 RDS QPS và connection count tăng
10:03 Redis SET và memory usage tăng
10:04 checkout p95 tăng, 5xx xuất hiện

=> Nghi vấn ưu tiên: key namespace/change, KHÔNG phải đầu tiên nâng CPU Tair.
```

Ngược lại:

```text
10:00 marketing mở flash sale SKU-42
10:01 Tair một shard CPU 95%, hot key SKU-42 QPS rất cao
10:02 Redis latency/command timeout tăng
10:03 app fallback RDS nhiều, hit ratio phía app giảm
10:04 RDS p95 tăng, checkout lỗi

=> Nghi vấn ưu tiên: hot key/saturation tạo timeout dẫn đến fallback storm.
```

Chỉ có cùng timestamp và correlation ID/trace mới phân biệt được **nguyên nhân** với **triệu chứng thứ cấp**.

## 5. Nhánh A: Redis không kết nối được

### 5.1. Bản đồ lỗi và hướng điều tra

| Lỗi ở Java/Redis client | Hướng giả thuyết | Kiểm tra đầu tiên |
| --- | --- | --- |
| `UnknownHostException`, host unresolved | DNS, endpoint sai, DNS private không phân giải | Domain Tair, VPC DNS, resolution trong **pod/ECS đang lỗi** |
| `connect timed out` | Đường mạng/VPC, SG/whitelist, network partition, handshake | TCP từ cùng source subnet, routing, whitelist |
| `Connection refused` | Endpoint/port sai, không có listener, instance/switchover/network proxy | Endpoint+port đúng theo Console, instance status |
| `NOAUTH`, `WRONGPASS` | Thiếu credentials/rotate secret, ACL username/password | RAM/Secret config, DB user credentials, không log password |
| `NOPERM` | Redis ACL/command permissions | Truy vấn ứng dụng đang gọi command nào, user có quyền? |
| `ERR client IP is not in the whitelist` | IP/CIDR workload chưa được whitelist | IP nguồn thực sau NAT/ENI/VPC và IP whitelist |
| `ERR max number of clients reached` | Leak, connection churn, quá `maxclients` | Connected/blocked clients, app pool config/replicas |
| `Could not get a resource from the pool` | Jedis pool cạn, pending requests, leak, slow commands | Pool active/idle/wait, timeout, concurrency |
| `Read timed out` / `RedisCommandTimeoutException` | Server chậm, big key, slow Lua, network, proxy queue | Command latency, slowlogs, shard CPU, event |
| `READONLY` / `NOWRITE` | Failover/endpoint read-only, routing sai | HA/switchover events, architecture, write target |
| `MOVED` / `ASK` / `CROSSSLOT` | Cluster topology/client mode, multi-key không cùng slot | Proxy/direct mode, cluster-aware client, key hash tags |
| `ERR too many pending requests` | Proxy/backend queue đầy, pipeline quá lớn | Pending queue/proxy, pipeline batch size, hot/slow commands |
| TLS handshake/`must use SSL connection` | TLS mode/port/cert/CA/SNI không khớp | Console TLS setting, JVM truststore và certificate |

Một lỗi `Read timed out` **không chứng minh đường mạng bị đứt**; nó có thể do Redis event loop quá tải bởi hot key hoặc command đắt. Tương tự lỗi pool cạn không phải luôn “tăng maxActive là xong”.

### 5.2. Kiểm tra nguồn kết nối thực sự

Cần xác định:

- **Tair instance ID, region, VPC ID, vSwitch, architecture, network type**.
- **ECS/ACK workload** đang chạy ở region/VPC nào, source IP nào sau các network hops.
- Có CEN/VPC peering giữa VPCs không? **Same region nhưng khác VPC** cũng không mặc nhiên kết nối được.
- Endpoint đang dùng là **VPC endpoint**, public endpoint hay **direct connection endpoint**?
- Client Redis **TLS bật hay tắt**, đúng port/CA không?
- Whitelist có chứa client/source address thực, có thay đổi sau rollout/node scale không?
- Security group/NACL/route/DNS/private network path có cho phép không?

Alibaba Cloud khuyến nghị với ECS và Tair nằm cùng VPC nên dùng **VPC endpoint**, không bật public Tair chỉ để “sửa lỗi nhanh”. Nếu khác VPC/region/account, thiết kế kết nối có định tuyến/peering/CEN được hỗ trợ và bảo vệ quyền; không cố dùng private endpoint qua mạng không định tuyến.

### 5.3. Bộ lệnh chẩn đoán an toàn từ host/pod có quyền

Các lệnh sau **chỉ là ví dụ đọc/kiểm tra trên máy lab hoặc workload đã được phê duyệt**, không được tự chạy trên sản xuất ngoài scope. Thay endpoint bằng endpoint VPC trong Console.

```bash
# Thực thi trên đúng ECS host hoặc trong pod gặp lỗi.
# Kiểm tra DNS, không cố định IP resolved vào cấu hình ứng dụng.
getent hosts tair-vpc.example.internal

# Kiểm tra TCP port; nc phải được cài sẵn và network policy cho phép.
nc -vz -w 3 tair-vpc.example.internal 6379

# Ví dụ không TLS: dùng credential qua secret/env, không truyền -a trên argv.
# REDISCLI_AUTH cần được cấp bí mật từ nguồn an toàn trước khi chạy.
redis-cli -h tair-vpc.example.internal -p 6379 --no-auth-warning PING

# Ví dụ TLS: chỉ khi instance/cổng hỗ trợ và có CA đúng.
redis-cli --tls --cacert /path/to/trusted-ca.pem \
  -h tair-vpc.example.internal -p 6379 PING
```

Lưu ý: không chạy lệnh chứa password inline trong shell history, command-line arguments hay chat logs. Cơ chế `REDISCLI_AUTH` vẫn có nguy cơ lộ qua môi trường process nếu host bị chiếm, nên chỉ dùng secret injection an toàn, thu hồi giá trị sau kiểm thử và tuân thủ quy định tổ chức.

Khi `redis-cli PING` trả `PONG`:

- TCP/auth/TLS và xử lý lệnh đơn giản thành công **tại thời điểm test**.
- Chưa chứng minh GET/SET ở shard bị nóng, command timeout ở p99, pool JDBC hay ứng dụng load test thành công.
- Nên chạy tiếp **một GET/SET trên test prefix được cho phép** nếu cần xác minh read/write role, không dùng key production hoặc `FLUSHALL`.

Nếu không có `nc`/`redis-cli`, dùng công cụ kiểm tra network được chuẩn hóa trong môi trường hoặc kiểm tra từ Console; không cài công cụ chẩn đoán vào production image một cách tùy tiện.

## 6. Kết nối tới Tair: TLS, DNS, whitelist, ACL và cluster mode

### 6.1. DNS và endpoint

DNS/endpoint là nguyên nhân phổ biến sau:

- Đổi instance/spec, chuyển VPC hoặc bật TLS khiến endpoint/port thay đổi theo cấu hình hỗ trợ.
- App chuyển sang ACK node pool mới; source IP whitelist không gồm VPC CIDR/ENI mới.
- Hardcode IP primary data node; HA switchover khiến IP đó không còn đúng.
- Chọn endpoint **direct mode** nhưng client dùng Redis standalone không xử lý Redis Cluster redirection.
- Dùng endpoint public cho pod chỉ có private egress hoặc ngược lại.

**Quy trình xác minh:** đối chiếu endpoint ở Tair Console → Connection Information, kiểm DNS và TCP ngay trong container đang lỗi, kiểm source IP/whitelist, rồi mới kiểm credentials/TLS. Tránh suy ra từ việc máy laptop kết nối được rằng container production cũng kết nối được.

### 6.2. TLS và xác thực

Tair có tùy chọn TLS/SSL phụ thuộc architecture/mode. Nếu TLS bật mà client gửi plaintext, có thể nhận `Connection reset by peer` hoặc thông báo bắt buộc SSL. Nếu JVM không tin CA hoặc hostname không khớp certificate, lỗi handshake có thể xuất hiện dù port mở.

**Hướng xử lý:**

1. Xác nhận feature TLS, endpoint, port và certificate/CA tương ứng với instance.
2. Cấu hình TLS cho Redis client (Lettuce/Jedis) theo **Spring Boot/client version thật**.
3. Kiểm tra truststore/SNI/hostname verification, không tắt verification ở production để né lỗi.
4. Kiểm tra Redis ACL username (nếu instance sử dụng) và password qua secret manager; tránh plaintext trong Git.
5. Sau rotate password, đảm bảo mọi pods/instances đã nhận secret revision mới và không giữ old connection pool vô hạn.

**Không khuyến nghị tắt TLS** chỉ vì lỗi certificate; đó là dấu hiệu cần sửa trust chain/endpoint và kiểm chính sách vận hành trước.

### 6.3. Redis Cluster: `MOVED`, `ASK` và `CROSSSLOT`

Trong **direct connection cluster**, client phải hỗ trợ Redis Cluster, duy trì topology/slot cache, xử lý `MOVED`/`ASK` và kết nối tới shard endpoints được phép. Trong **proxy mode**, proxy có thể xử lý định tuyến; tập lệnh multi-key được hỗ trợ **khác** theo edition/architecture.

Ví dụ các keys:

```text
order:1001
order:1002

CROSSSLOT có thể xuất hiện nếu một command yêu cầu các keys cùng slot.

Redis Cluster hash tag:
order:{customer-88}:1001
order:{customer-88}:1002

Cả hai được hash theo "customer-88" nên cùng slot,
nhưng dùng hash tag quá rộng có thể tạo skew/hot shard.
```

Không tự thêm cùng một hash tag cho toàn bộ keyspace để “sửa CROSSSLOT” vì điều đó có thể gom tất cả tải vào một shard.

## 7. Connection pool của Java: phải tính cùng số replicas và RPS

### 7.1. Nguyên nhân pool exhaustion

Giả sử có 20 app pods, mỗi pod cấu hình `maxTotal=50` connections Jedis. Giới hạn lý thuyết của tổng pool có thể lên tới **1.000 client connections**, chưa tính sidecars, batch jobs, admin tools và connection churn. Nếu Redis instance có giới hạn thấp hơn hoặc một proxy bị lệch tải, app có thể gặp `ERR max number of clients reached`.

```text
Potential_client_connections ≈
  Σ_pod(pool_max_per_pod)
  + background_workers
  + observability/admin_clients

Không nên lấy số vCPU × một hệ số tùy ý để tăng pool.
Đo active, idle, pending borrowers, avg/max wait,
server connected_clients và QPS per connection.
```

Khi Redis server chậm, mỗi connection giữ lâu hơn. Dù không leak, **pool wait** vẫn tăng; tăng `maxTotal` có thể dồn thêm traffic lên server, làm tệ hơn.

### 7.2. Lettuce khác Jedis

- **Spring Boot mặc định dùng Lettuce** cho `spring-boot-starter-data-redis`, phù hợp các ứng dụng synchronous/reactive tùy cấu hình.
- Lettuce có khả năng dùng shared native connection/multiplexing cho nhiều lệnh; **pool không bắt buộc trong mọi cấu hình**. Nếu bật pooling hoặc dùng operations yêu cầu dedicated connection, theo dõi pool thật.
- Jedis thường dùng **JedisPool**; phải trả tài nguyên về pool sau sử dụng (`try-with-resources`/`close` theo API), không chia một Jedis connection không thread-safe cho nhiều threads.
- Timeout gồm **connection acquisition**, **TCP connect**, **command/read timeout** và đôi khi **reconnect/backoff**. Chúng khác nhau; một số property thay đổi theo Spring Boot version và driver.

### 7.3. Ví dụ cấu hình Spring Boot dùng Lettuce

```yaml
# Ví dụ cho dòng Spring Boot hiện hành với prefix spring.data.redis.*
# Tùy phiên bản, property names/SSL support cần đối chiếu Spring Boot docs.
spring:
  data:
    redis:
      host: ${TAIR_HOST}
      port: 6379
      username: ${TAIR_USERNAME:default}
      password: ${TAIR_PASSWORD}
      connect-timeout: 1s
      timeout: 2s
      ssl:
        enabled: true
      lettuce:
        pool:
          enabled: true
          max-active: 16
          max-idle: 8
          min-idle: 0
          max-wait: 250ms
```

**Điều kiện:** cấu hình trên là minh họa cho **standalone/proxy endpoint có TLS**, phải thay host/port/TLS/username và thêm `commons-pool2` nếu client pooling cần dependency này; **không tự dùng cấu hình standalone cho direct Redis Cluster mode**. `username=default` không áp cho mọi loại tài khoản Tair; dùng thông tin authentication thật của instance và account.

**Định hướng điều chỉnh:**

- `connect-timeout` đủ ngắn để nhận biết lỗi đường mạng, nhưng không quá ngắn so với latency thực giữa source và region.
- `timeout` dựa trên p99 command latency, latency budget của API và fallback; kéo timeout lên vài chục giây để che Redis chậm sẽ kéo theo queueing.
- `max-wait` **phải hữu hạn** với request latency-sensitive; không để request chờ pool vô hạn.
- Pool size phải tương quan Redis capacity, số pods, failover storm và RDS fallback; **load test** trước khi đẩy production.
- Nếu Redis là cache không-authoritative, có thể dùng circuit breaker, **rate-limited DB fallback** và stale value có giới hạn. Nếu Redis là lock/idempotency source, cần fail-closed hoặc cơ chế thay thế có tính đúng đắn được chứng minh.

### 7.4. Thực hành chống kết nối thất bại hàng loạt

- Reconnect với **bounded exponential backoff + jitter** để các pods không cùng retry một nhịp.
- Giới hạn retries theo **deadline của HTTP request**; không retry vô hạn làm khuếch đại traffic.
- Giới hạn số in-flight Redis commands; dùng bulkhead cho Redis client.
- Tránh mỗi request tạo một Redis client/TCP socket mới; tái sử dụng connection factory phù hợp.
- Khi cần deploy/rotate secret, kiểm tra readiness và graceful shutdown thay vì kill mọi client đồng thời.
- Phân biệt **retry read idempotent** và **retry write không idempotent**; với increment/transaction/lock, timeout có thể xảy ra **sau khi server đã thực thi** lệnh.

## 8. Nhánh B: hot key và big key – hai vấn đề khác nhau

### 8.1. Hot key không phải luôn big key

**Hot key** là key có số requests/QPS hoặc traffic bất thường so với các keys khác. Một key `product:flash-sale:sku-42` chỉ 300 bytes nhưng bị GET 30.000 lần/giây vẫn có thể làm một shard/CPU nóng.

**Big/large key** là key có kích thước hoặc số phần tử lớn: một String chứa hàng chục MB, Hash/List/Set với rất nhiều entries. Một big key ít truy cập vẫn có thể gây khó khăn khi `HGETALL`, serialize, replicate, expire hoặc delete.

| Tình huống | Loại | Dấu hiệu |
| --- | --- | --- |
| SKU nhỏ được GET liên tục từ hàng ngàn clients | Hot key | Một shard CPU/QPS cao, latency key cụ thể |
| Hash chứa hàng trăm nghìn thuộc tính | Big key | Memory/traffic cao, `HGETALL`/`DEL` chậm |
| Một key vừa rất lớn vừa được GET thường xuyên | Hot **và** big | CPU + bandwidth + client output buffer đều cao |
| Key không tồn tại được truy vấn liên tục | Hot missing key / penetration | Miss cao, RDS fallback tăng, Top Key có thể hiện not-exist-key |
| Một nhóm keys cùng hash tag | Hot shard/data skew | Một node nóng dù QPS toàn cluster còn dư |

Cluster có nhiều shards **không tự chia một key thành nhiều shards**. Scale-out nhiều shards trong khi key hot vẫn nằm một shard có thể không giải quyết bottleneck.

### 8.2. Dùng Top Key Statistics trước khi quét keys

Trong **Tair Console → instance → CloudDBA → Top Key Statistics**, theo tài liệu 2026 có các bảng:

- Real-time Large Keys, Historical Large Keys.
- Real-time Hot Keys, Historical Hot Keys.
- Hot key theo QPS (ví dụ ngưỡng mặc định hiện hành **5.000 QPS**, có thể chỉnh `hotkey-threshold` ở các version hỗ trợ).
- Với một số edition/minor versions, có **hot key by traffic**, size và access frequency.

**Giới hạn:** thống kê chỉ dựa trên keys thực sự được client truy cập trong khoảng quan sát, không quét tất cả keys trong Redis. Sau restart/HA switchover, thống kê có thể được reset; feature/threshold khác theo version. Vì vậy “Top Keys trống” không chứng minh không có big keys đang nằm im, và “không thấy key” không chứng minh app không gặp hotspot.

Để điều tra keyspace rộng hơn, dùng **offline key analysis** qua dịch vụ khi phù hợp, hoặc công cụ scan an toàn trên staging. Không dùng `KEYS *` để khám phá hàng triệu keys lúc production đang nghẽn.

### 8.3. Slow logs và truy vết request

Theo tài liệu Tair, có **SLOWLOG**/Console/`DescribeSlowLogRecords` cho data/proxy nodes. Chạy **truy vấn đọc giới hạn** sau khi xác minh lệnh được phép:

```redis
SLOWLOG LEN
SLOWLOG GET 10
```

Lưu ý:

- Slow log đo **thời gian thực thi Redis command** theo loại dữ liệu/log source, không phải toàn bộ network RTT, queue time, serialization và HTTP latency.
- Với một số mode, cần xem **proxy slow logs** riêng.
- Nếu p99 tăng nhưng SLOWLOG ít, kiểm tra bandwidth/proxy queue, client pool, network và GC.
- `MONITOR` in gần như toàn bộ commands, có thể rất tốn CPU/network và lộ keys/dữ liệu; **không bật liên tục trên production**. Chỉ dùng trong trường hợp đặc biệt có phê duyệt/thời lượng và giới hạn.
- **Tair Real-time Log Tracing** cho một số phiên bản Tair Enterprise mới có filters, duration/entry limit để tìm client hot keys; **không mặc định có trên Redis OSS edition**.

### 8.4. Khắc phục hot key đúng với mẫu tải

| Biện pháp | Phù hợp | Rủi ro |
| --- | --- | --- |
| **L1 local cache** (Caffeine) ngắn hạn trên mỗi JVM | Read-heavy dữ liệu có thể hơi stale | Invalidation, memory từng pod, cache coherence |
| **Single-flight** theo key | Nhiều requests cùng miss/refresh | Cần giới hạn số request đợi, timeout và retry |
| **Serve stale-while-revalidate** | Catalog/giá hiển thị có stale budget được phép | Không dùng dữ liệu stale cho giá checkout/tồn kho cần nhất quán |
| **Read/write splitting** | Đọc nhiều, ghi ít, chấp nhận eventual consistency | Replica lag, thay cấu hình gây transient disconnection, thêm phí |
| **Copy hot key thành nhiều replicas/shard** | Tình huống khẩn cấp khó xử lý khác | App code cần đồng bộ updates, consistency phức tạp |
| **Rate-limit/key-specific load shedding** | Một key gây quá tải do bot/campaign | Có thể trả 429/503 và giảm UX |
| **Optimize access pattern** | Nhiều lệnh GET/JSON parse/serialize không cần | Cần thay code và test nghiệp vụ |
| **Split large key** | Key vừa lớn vừa hot | Migration dữ liệu, nhiều keys/requests, correctness |
| **Tăng cấp/loại instance** | Tải toàn shard/instance thực sự vượt capacity | Chỉ chữa triệu chứng; không tách single hot key |

Alibaba Cloud khuyến nghị dùng **read/write splitting** cho workload đọc nhiều/ghi ít, nhưng read replicas **đồng bộ bất đồng bộ** với primary; nếu checkout cần thấy cập nhật giá/tồn kho tức thời, không dùng stale read cho quyết định thanh toán. Theo tài liệu Tair, bật/tắt read/write splitting **có thể gây gián đoạn kết nối ngắn**; phải có change window, kiểm tra edition/architecture và lập phí mới.

### 8.5. Big key: giảm nguy cơ chặn event loop

Ví dụ cần lấy 2 trường trong Hash 100.000 fields:

```redis
# Hạn chế trên big key:
HGETALL product:huge-details

# Chỉ lấy các trường cần thiết:
HMGET product:huge-details price stockStatus
```

Một số gợi ý:

- Không dùng `SMEMBERS`/`LRANGE 0 -1`/`HGETALL` nếu collection quá lớn; phân trang hoặc tách key.
- Tránh `DEL` đồng bộ với dữ liệu cực lớn; khi engine/edition hỗ trợ có thể dùng `UNLINK` để giải phóng theo phương thức bất đồng bộ, nhưng **thử trên lab** và nhớ bảo đảm key không còn cần thiết.
- Nếu String payload quá lớn, lưu object lớn ở **OSS** và chỉ cache metadata/URL/key.
- Đặt giới hạn kích thước value và số elements tại tầng ứng dụng.
- Khi sửa cấu trúc key, cần thiết kế version/prefix và migration không làm tăng miss cùng lúc.

## 9. Nhánh C: cache miss tăng – TTL, eviction, penetration hay key mismatch?

### 9.1. Ba dạng sự cố dễ nhầm

| Tên | Cơ chế | Ví dụ | Tác động |
| --- | --- | --- | --- |
| **Cache avalanche** | Nhiều keys cùng hết TTL/Redis unavailable | Deploy đặt TTL đúng 10:00 cho cả triệu keys | Lượng truy vấn RDS tăng đột ngột |
| **Cache breakdown / stampede** | **Một** key hot bị miss, nhiều requests cùng rebuild | Flash sale SKU-42 cache vừa hết TTL | Hàng nghìn SELECT cùng vào RDS |
| **Cache penetration** | Request đến keys không tồn tại/không cache được | Bot hỏi product IDs ngẫu nhiên | Mỗi request đi thẳng xuống DB |
| **Eviction-driven miss** | Memory đầy khiến keys bị đẩy khỏi cache trước TTL | Redis `maxmemory` cao, `evicted_keys` tăng | Miss tăng liên tục, tái nạp tốn CPU |
| **Namespace/version mismatch** | App tạo key khác với key đang có | v2 thêm prefix `v2:` khi rollout | Cold cache sau release, dữ liệu cũ không được hit |
| **Serialization mismatch** | Read bằng serializer mới không hiểu byte cũ | Java type thay nhưng vẫn dùng key cũ | Miss logic hoặc exception, thậm chí dữ liệu sai |
| **Client-side timeout interpreted as miss** | Redis có value nhưng GET timeout | Hot shard; app fallback khi timeout | Hit rate phía app giảm, Redis keyspace misses có thể không tăng |

**Tách được loại sự cố trước khi can thiệp** rất quan trọng. Với timeout gây fallback, tăng TTL không phải sửa nguyên nhân. Với namespace mismatch, nâng Redis memory có thể lãng phí.

### 9.2. TTL và expired vs evicted

- **Expired:** key đã hết TTL theo ứng dụng; Redis loại bỏ khi truy cập hoặc theo background expiry.
- **Evicted:** Redis loại bỏ key **trước khi TTL hết** khi cần giải phóng bộ nhớ theo `maxmemory-policy`, nếu architecture/engine hỗ trợ eviction.
- **No eviction policy:** khi hết memory, Redis có thể trả **OOM** cho write thay vì tự xóa keys; với Tair persistent/ESSD/SSD edition khả năng eviction cũng khác.
- **Miss do sai key:** không phụ thuộc TTL/memory; cách tạo key từ app thay đổi.

Metric cần đối chiếu:

```text
keyspace_hit_rate_5m   ↓
expired_keys_rate      ↑  => kiểm tra TTL alignment
evicted_keys_rate      ↑  => kiểm tra maxmemory, large keys, eviction policy
used_memory / maxmemory ↑ => có thể cache đang đầy
DB fallback QPS        ↑  => kiểm tra RDS capacity, source reads
app Redis timeout      ↑  => kiểm tra hot shard/proxy/network, chưa chắc "miss"
```

**Chú ý chính sách:** `maxmemory-policy` mặc định phụ thuộc loại instance. Theo tài liệu Tair, Redis OSS-compatible/Tair DRAM có thể mặc định **volatile-lru**, persistent memory-optimized có thể **noeviction**, ESSD/SSD-based có giới hạn eviction. Không giả định tất cả instances dùng `allkeys-lru`.

### 9.3. TTL jitter để tránh avalanche

Ví dụ ứng dụng dùng TTL danh mục trung bình 10 phút:

```text
TTL = 600 giây + random(-60..+60 giây)
=> Mỗi key tồn tại khoảng 9–11 phút, tránh hàng loạt cùng hết hạn.

Nếu dữ liệu bắt buộc hết hạn pháp lý ở mốc 600 giây,
KHÔNG tăng TTL vượt 600; dùng random(0..600) hoặc giới hạn phù hợp.
```

TTL jitter giúp phân tán **expiration**, nhưng không chữa được miss do toàn Redis unavailable. Với flash sale, nên kết hợp **single-flight**, warm cache có rate limit và DB backpressure.

### 9.4. Negative caching chống penetration

Nếu sản phẩm `sku:999999` không tồn tại, mỗi request không nên truy vấn RDS vô hạn. Có thể cache một sentinel `NOT_FOUND` TTL ngắn 10–30 giây tùy nghiệp vụ:

```text
GET product:sku:999999
  -> cache không có
  -> DB SELECT ... WHERE sku=999999 => NOT FOUND
  -> SET product:sku:999999 "__NOT_FOUND__" EX 15
  -> 404 theo quy tắc API
```

Cần xem xét:

- **Dữ liệu mới vừa được tạo:** negative cache cũ có thể che một SKU vừa thêm; dùng TTL ngắn và invalidate khi tạo.
- **BOLA/auth:** không cache “không tìm thấy” của user A bằng key toàn cục khiến user B bị che dữ liệu họ có quyền xem.
- **Data exfiltration:** kiểm soát request IDs, validation và rate limit ngoài cache.
- **Bloom filter:** có thể giảm hit DB cho keys chắc chắn không tồn tại, nhưng false positives/updates phải được xử lý; không thay DB authorization.

### 9.5. Key naming và cache namespace

Ví dụ:

```text
v1 writer: product:sku-42
v2 reader: catalog:product:sku-42

Redis vẫn còn v1 key.
V2 không bao giờ hit vì namespace khác; miss tăng ngay sau rollout.
```

Khi đổi prefix/serializer:

1. Dùng **dual read** có kiểm soát trong cửa sổ chuyển tiếp nếu phù hợp.
2. Không xóa toàn bộ keyspace production để “sạch version cũ”.
3. Có bản test object serialization giữa versions và tiêu chí fallback.
4. Chỉ giảm TTL version cũ hoặc dọn key bằng `SCAN` giới hạn ở đúng prefix khi không còn consumer.
5. Đo cache hit riêng cho v1/v2 thay vì gộp chung khiến lỗi bị che.

## 10. Thiết kế cache-aside an toàn trong Spring Boot

### 10.1. Luồng chuẩn

```mermaid
flowchart TD
  Request["GET /products/sku-42"] --> RedisGet["Redis GET product:sku-42"]
  RedisGet --> Has{"Cache hit?"}
  Has -->|"Có"| Return["Trả value đã validate"]
  Has -->|"Miss"| Lock["Single-flight / bounded coalescing"]
  Lock --> DB["SELECT từ RDS"]
  DB --> Found{"Có product?"}
  Found -->|"Có"| Set["Cache SET với TTL + jitter"]
  Found -->|"Không"| Neg["Negative cache TTL ngắn"]
  Set --> Return
  Neg --> NF["HTTP 404 theo policy"]
  RedisGet -. "Timeout/Error" .-> Policy["Circuit breaker + fallback budget"]
  Policy --> Safe{"Cache chỉ là dữ liệu phụ?"}
  Safe -->|"Có"| DB
  Safe -->|"Không"| Deny["Fail closed / 503 có kiểm soát"]
```

Redis được dùng để **giảm latency/tải DB** nhưng cache-aside **không tự bảo đảm tính nhất quán** khi dữ liệu thay đổi. Ví dụ nếu giá được update trên RDS, cần invalidate key hoặc write-through phù hợp; đừng dùng giá cache stale để tính tiền nếu yêu cầu business cần giá mới nhất.

### 10.2. Ví dụ pseudocode cho stale-while-revalidate

```java
// Pseudocode nhằm minh họa chính sách, KHÔNG phải code production hoàn chỉnh.
ProductView getProduct(String sku) {
    CacheValue<ProductView> cached = l1Cache.getIfPresent(sku);

    if (cached != null && cached.isFresh()) {
        return cached.value();
    }

    if (redisCircuitBreaker.isOpen()) {
        if (cached != null && cached.isWithinAllowedStaleWindow()) {
            return cached.value(); // Chỉ dữ liệu catalog được phép stale
        }
        return rateLimitedDatabaseFallback(sku);
    }

    try {
        var redisValue = redisClient.get(keyFor(sku));
        if (redisValue != null) {
            return deserializeAndValidate(redisValue);
        }
    } catch (RedisTimeoutException ex) {
        recordCacheError(ex);
    }

    // Coalescing phải giới hạn thời gian chờ và số lượng keys được giữ.
    return singleFlight(sku, () -> {
        ProductView value = database.findProduct(sku);
        if (value != null) {
            redisTrySetWithJitter(sku, value);
        } else {
            cacheNotFoundBriefly(sku);
        }
        return value;
    });
}
```

**Điều kiện quan trọng:**

- `singleFlight` phải được xây hoặc dùng thư viện với locking/concurrency an toàn; code trên chỉ là giao diện ý tưởng.
- **Không dùng stale** cho các quyết định giữ tồn kho, thanh toán, idempotency, authorization hoặc dữ liệu mang tính pháp lý trừ khi đã có contract riêng.
- Fallback DB phải có **rate limit / bulkhead / timeout / circuit breaker**. Không cho vô hạn requests đồng loạt vào RDS.
- Cache set lỗi không nên làm lệnh đọc catalog thất bại nếu DB trả kết quả hợp lệ và hợp đồng cho phép.
- Với dữ liệu nhạy cảm, không log payload Redis hoặc cache key chứa token/PII.

### 10.3. Spring Cache và TTL

Spring Data Redis cung cấp `RedisCacheManager` và `RedisCacheConfiguration`. Ví dụ Java cấu hình TTL 10 phút:

```java
// Minh họa bean cho Spring Data Redis phù hợp phiên bản đang dùng.
@Bean
RedisCacheManager cacheManager(RedisConnectionFactory factory) {
    RedisCacheConfiguration config =
            RedisCacheConfiguration.defaultCacheConfig()
                    .entryTtl(Duration.ofMinutes(10))
                    .disableCachingNullValues();

    return RedisCacheManager.builder(factory)
            .cacheDefaults(config)
            .build();
}
```

**Lưu ý:**

- `disableCachingNullValues()` chặn lưu null qua Spring Cache abstraction; để chống cache penetration có thể **tự thiết kế negative cache sentinel** có TTL ngắn với cơ chế phù hợp.
- Theo Spring Data Redis, **cache clear mặc định có thể dùng `KEYS`/`DEL`**. Với keyspace lớn, cần xem `RedisCacheWriter` dùng chiến lược `SCAN` được hỗ trợ; `KEYS` trên production có nguy cơ latency spike.
- `@Cacheable(sync=true)` và locking writer có phạm vi bảo đảm khác nhau, không mặc nhiên là global per-key single-flight giữa nhiều pods; cần kiểm tài liệu thư viện và thiết kế distributed locking khi thực sự cần.
- TTL thông thường reset khi ghi; đọc một key không mặc nhiên kéo dài TTL. Cấu hình **time-to-idle** trong Spring Data Redis mới yêu cầu lệnh như `GETEX` và version server hỗ trợ.

## 11. Khả năng phục hồi: cache có thể fail-open ở đâu và phải fail-closed ở đâu?

| Dữ liệu dùng Redis | Redis unavailable | Cách ứng xử đề xuất |
| --- | --- | --- |
| Catalog/title/ảnh/khuyến nghị | Có thể fetch từ RDS/OSS trong hạn mức hoặc serve stale | **Graceful degrade** nếu stale policy cho phép |
| Tìm kiếm/filter không quan trọng | Có thể giảm chức năng tạm | Trả thông báo hạn chế/giới hạn kết quả |
| Product price hiển thị | Có thể stale trong UX nhưng phải revalidate trước checkout | Không tính tiền từ stale nếu nghiệp vụ yêu cầu giá hiện hành |
| Stock reservation | Có thể gây oversell | **Fail closed** hoặc dùng authoritative transaction DB được thiết kế |
| Idempotency key thanh toán | Retry có thể double-charge | **Fail closed** hoặc chuyển sang bảng idempotency durable, không bypass |
| Distributed lock | Mất lock dẫn đến concurrent writes | **Fail closed**, xem fencing tokens/lease semantics |
| Authentication/session | Có thể mất khả năng xác minh session | Thực thi chính sách security, không cho truy cập mặc định |
| Rate-limit bảo mật | Có thể bị bot vượt giới hạn | Fail closed hoặc gateway fallback với giới hạn bảo vệ |
| Notification de-dup | Event có thể gửi trùng | Durable dedup/outbox, không bỏ qua kiểm tra |

**Quy tắc:** Redis không luôn chỉ là cache. Nếu Redis đang giữ **source of truth**, không thể tái tạo an toàn từ RDS khi mất, phương án “đọc thẳng DB” có thể sai hoàn toàn. Phải phân loại từng keyspace theo **mức độ quan trọng, độ cũ được phép và quyền ghi**.

## 12. Tải tăng, hot key và khả năng bảo vệ RDS

### 12.1. Ví dụ thác lũ cache miss

Giả sử API đọc sản phẩm có `10.000 request/s`, baseline hit rate 95%. Số read misses xấp xỉ:

```text
Baseline:
  10.000 × (1 - 0,95) = 500 misses/s

Sự cố:
  Hit rate giảm xuống 50%
  10.000 × (1 - 0,50) = 5.000 misses/s

Tải miss tiềm năng tăng: 5.000 / 500 = 10 lần.
```

**Đây là phép tính giả định** với mỗi miss tạo tối đa một truy vấn DB và request mix giữ nguyên. Với single-flight tốt, số DB calls có thể thấp hơn; với query N+1 hoặc retries, còn cao hơn. Dù Redis hit ratio giảm không nhiều, RDS có thể đã tăng nhiều lần nếu lưu lượng gốc cao.

### 12.2. Các guardrails bắt buộc

1. **Giới hạn fallback concurrency** từ app sang RDS, tránh RDS connection pool cạn.
2. **Rate limit** theo endpoint/tenant/key hợp lý; với flash sale, có thể degrade non-critical catalog refresh.
3. **Circuit breaker** để ngừng gọi Redis khi dependency lỗi rõ ràng, nhưng có chiến lược half-open/jitter tránh tái kết nối đồng loạt.
4. **Single-flight** theo key để một đợt misses không tạo hàng nghìn SELECT giống nhau.
5. **TTL jitter + warmup** có giới hạn cho key quan trọng, không prefetch toàn bộ catalog một lúc.
6. **Negative caching** ngắn hạn cho IDs không tồn tại, vẫn phải bảo vệ authorization.
7. **Đánh giá DB capacity** sau khi cache bỏ qua: read replicas/primary topology, connection pool, SQL indexes, read/write correctness.
8. **Đo lại successful orders**, không chỉ Redis CPU giảm.

Nếu RDS đã đạt 90% CPU, **không tự tăng maximum Redis fallback requests** để “giúp người dùng”; phương án đúng có thể là 429/503 có Retry-After hoặc read-only mode cho endpoint phù hợp.

## 13. Runbook sự cố 1: Redis kết nối lúc được lúc không

### 13.1. Triệu chứng

ARMS cho thấy spike `RedisCommandTimeoutException` sau khi tăng replicas từ 5 lên 30; Tair CPU không quá cao nhưng connection count tăng mạnh. Một số pods vừa tạo ở vSwitch mới không kết nối được.

**Giả thuyết cần kiểm theo thứ tự:**

1. Các pods lỗi đều ở node pool/vSwitch/SG nào? Có route/private DNS đúng không?
2. Whitelist Tair đã bao gồm IP/CIDR nguồn của node/ENI mới chưa?
3. Config map/secret revision có khác giữa pods? Có TLS/password rotation?
4. Connection pool tổng có vượt Tair max connections sau scale-out?
5. Có switchover/resize/maintenance đúng thời điểm lỗi?
6. Server/proxy slow logs, pending requests, network traffic có tăng bất thường không?

### 13.2. Trình tự xử lý

1. **Tạm dừng scale-out không cần thiết** hoặc rate-limit endpoint chịu ảnh hưởng; không kill các pods healthy bừa.
2. Xác định lỗi **chỉ một subnet/node** hay toàn instance.
3. Từ pod lỗi, kiểm DNS/TCP/TLS/auth với **test account** được phép.
4. Nếu whitelist sai, cập nhật theo **CIDR tối thiểu** đã duyệt; không thêm `0.0.0.0/0` hay mở public endpoint.
5. Nếu pool cạn, kiểm app release có leak/không close Jedis; kiểm max wait/active/idle và server connection utilization.
6. Nếu HA switchover, xác minh instance đã Running, client reconnect ổn và requests được retry đúng tính idempotent.
7. Nếu proxy/server command latency tăng, chuyển sang nhánh hotkey/slowlog thay vì chỉ chỉnh timeout.
8. Khi đã sửa, thực hiện một synthetic GET/SET trên key test, load nhỏ, đo error/latency trong tối thiểu một cửa sổ tương ứng workload.

### 13.3. Điều kiện phục hồi

- Kết nối thành công từ **tất cả node pools/AZs** đang chạy, không chỉ một ECS.
- App Redis timeout/retry và pool wait giảm về ngưỡng SLO đã duyệt.
- Tair connection utilization còn headroom, không còn `maxclients` hoặc proxy pending alerts.
- RDS fallback QPS không còn tăng mất kiểm soát.
- API checkout p95/5xx và business transactions ổn trong khoảng quan sát.

## 14. Runbook sự cố 2: flash sale tạo hot key

### 14.1. Triệu chứng và điều tra

10:00 mở chương trình flash sale. `product:flash-sale:sku-42` được GET 20.000 lần/s; một data shard CPU chạm ngưỡng trong khi shards khác dưới 30%, Redis p99 tăng, RDS QPS tăng vì app timeout fallback.

**Dấu hiệu xác nhận:**

- CloudDBA Top Key Statistics cho thấy key có QPS/traffic cao.
- Per-shard CPU/bandwidth skew, không chỉ instance average.
- ARMS spans cho thấy nhiều GET cùng key hoặc lớp truy cập sản phẩm; RDS load tăng **sau** Redis latency.
- Không có deploy hoặc namespace change trước spike, hoặc đã loại trừ được.

### 14.2. Phương án giảm tác động theo mức rủi ro

**Ngắn hạn:**

1. Bật **local L1 cache** 1–5 giây cho dữ liệu catalog có stale budget; tránh áp cho reservation/authorization.
2. Rate-limit key/endpoint bị khai thác hoặc áp timeout/circuit breaker để chặn cascading failures.
3. Single-flight refresh khi key miss, giữ stale có giới hạn nếu hợp đồng cho phép.
4. Kiểm client có gọi `HGETALL` hoặc payload quá lớn không; chỉ lấy trường cần thiết.
5. Nếu read-heavy và edition hỗ trợ, **đánh giá read/write splitting** khi có change window và chấp nhận replica lag.
6. Giữ RDS headroom; nếu giảm cache giúp giảm Redis CPU nhưng DB đang sắp chết, phải hạ nonessential traffic.

**Dài hạn:**

- Chuẩn hóa cache key và TTL, prewarm trước chiến dịch có rate limit.
- Tách read model giá hiển thị khỏi authoritative inventory/checkout decisions.
- Chuyển dữ liệu lớn sang OSS, chia Hash/Set nếu big key.
- Đo request distribution theo key và client, có dashboard hotkey.
- Xem replica/instance sizing khi CPU/QPS thực sự liên tục vượt capacity; không coi scale shards giải quyết single hot key.

### 14.3. Điều kiện phục hồi

Tair hot-shard p95/CPU/bandwidth ổn, Redis timeout giảm, RDS QPS không tăng, catalog read stale trong giới hạn, checkout tính giá/tồn kho đúng theo source of truth và p95 HTTP trở về SLO.

## 15. Runbook sự cố 3: cache hit giảm sau release hoặc TTL change

### 15.1. Tình huống 1 – Rename prefix

Release v2 thêm tiền tố `catalog:v2:`. Redis còn đầy keys `catalog:v1:`, nhưng app v2 không tìm thấy, hit rate ứng dụng rơi từ 94% xuống 15%.

**Điều tra:**

1. So deploy timestamp với app miss rate và RDS QPS.
2. Kiểm prefix/serializer/TTL trong v1/v2; tránh dump plaintext keys.
3. Đo Redis `keyspace_hits/misses` và ứng dụng cache hits theo namespace, xem counter reset.
4. Kiểm keys v2 có được populate với TTL đúng không, có lỗi serialization khi read không.
5. Kiểm Redis memory/evicted rate có thực sự là nguyên nhân không.

**Giải pháp:** rollback **app** nếu backward-compatible và an toàn, hoặc triển khai **dual-read/warmup theo giới hạn** để chuyển dữ liệu sang prefix mới. Không xóa hàng loạt v1 keys khi còn pods v1; tránh tạo avalanche mới.

### 15.2. Tình huống 2 – TTL đồng loạt

Batch nạp 500.000 keys với `EX 600` cùng lúc; 10 phút sau hàng loạt hết hạn. Redis `expired_keys` và RDS queries tăng.

**Giải pháp:** giới hạn batch warmup, thêm jitter, refresh ahead theo độ nóng, single-flight. Nếu TTL liên quan business rule cứng, không vượt max age được phép. Giám sát thời gian tồn tại key theo nhóm và hậu quả về RDS.

### 15.3. Tình huống 3 – Memory/eviction pressure

Redis used memory sát max, `evicted_keys` tăng dù TTL dài. Keys bị đẩy sớm, hit rate giảm.

**Giải pháp:** phân tích cache size/large keys/non-expiring keys, chia big key, bỏ dữ liệu không nên cache, điều chỉnh TTL và size instance theo nhu cầu. Không tăng maxmemory hoặc đổi eviction policy mù trên managed service khi chưa kiểm impact của edition. **Eviction policy không phải backup**; nếu Redis là nguồn dữ liệu quan trọng, cần persistence/backup và data recovery plan tương ứng.

### 15.4. Điều kiện phục hồi

Hit rate đo **theo cửa sổ và theo keyspace/business cache**, RDS fallback QPS/slow SQL, p95 API và memory eviction đều trở lại SLO; các bản release đồng thời không đọc sai giá trị hoặc bị đổi serializer.

## 16. Giới hạn nguy hiểm của các lệnh điều tra

Một số Redis commands nghe có vẻ tiện nhưng không nên dùng bừa khi sự cố:

| Lệnh/hoạt động | Vì sao nguy hiểm | Lựa chọn |
| --- | --- | --- |
| `KEYS *` | O(N), block event loop, tốn CPU và tạo spike latency | CloudDBA Top Key/offline analysis, `SCAN` **giới hạn** khi cần |
| `MONITOR` kéo dài | Truyền toàn bộ commands, tốn network/CPU, lộ key/value | Real-time tracing được hỗ trợ, time-bound và filter |
| `FLUSHALL`/`FLUSHDB` | Xóa toàn bộ cache hoặc dữ liệu Redis | Chỉ xóa key test được phép; thay release và cache namespace |
| `HGETALL`/`SMEMBERS` big collection | Dồn payload lớn, block/traffic, client buffer | `HMGET`, phân trang/chia keys |
| `DEL` big key | Giải phóng dữ liệu lớn đồng bộ có thể block | `UNLINK` khi hỗ trợ và đã review |
| `CONFIG SET`/thay eviction policy | Thay toàn bộ hành vi instance và dữ liệu | Phân tích metrics, approval/change window |
| `CLIENT KILL` hàng loạt | Ngắt ứng dụng khác, gây reconnect storm | Chỉ terminate session được xác định sau triage |
| Restart Tair/upgrade giữa incident | Mất kết nối, có thể gây failover/cold cache | Giữ bằng chứng, làm theo runbook sản phẩm |
| Mở public endpoint/whitelist rộng | Tăng exposure, nguy cơ lộ dữ liệu/credentials | Sửa VPC/routes/whitelist scoped |
| Tăng Redis timeout lên phút | Che điểm nghẽn, request queue tăng, kéo p99 | Chẩn đoán server latency và đặt deadline hợp lý |

**Không dùng ứng dụng/Redis làm nơi lưu password hoặc token test trong logs.** Khi cần trace hot key, có thể hash/obfuscate key theo policy để giảm lộ PII.

## 17. Bảo mật, HA và chi phí gắn với troubleshooting

### 17.1. Bảo mật

- Kết nối Tair qua **private VPC endpoint**, whitelist scoped, security groups và network routes tối thiểu; TLS khi policy hỗ trợ/yêu cầu.
- Không dùng primary Alibaba Cloud access key trong app để xử lý Redis; database credentials quản lý qua secret store/credential rotation.
- Redis ACL/user permissions theo nhóm commands/keyspace phù hợp; không cấp `FLUSHALL` hoặc `CONFIG SET` cho runtime app.
- Phân quyền Console/CloudDBA và audit ai xem/chỉnh parameters, whitelist, TLS, scale instance, key analysis.
- Dữ liệu nhạy cảm/token không nên đưa vào shared cache nếu chưa có TTL, encryption, access controls và xóa đúng policy.
- Không để endpoint diagnostic/Actuator/JVM heap dump public làm lộ Redis password hoặc cached PII.

### 17.2. HA và failover

- HA switchover có thể gây gián đoạn **ngắn**; app phải reconnect với backoff/jitter và ngừng retry khi request deadline đã hết.
- Read/write splitting có eventual consistency; giao dịch cần read-your-writes phải chọn đường authoritative phù hợp.
- Cluster proxy/direct mode có semantics khác về routing/topology và failure; không dùng không đúng client type.
- Mọi pod/zone đều phải kiểm lại private DNS/network/whitelist sau mở rộng ACK/ECS, đặc biệt khi node IP thay.
- Một Tair instance trong cùng region không thay **DR đa region**; nếu cache có thể xây lại thì ưu tiên bảo vệ DB source of truth, nhưng vẫn cần warmup có rate limit khi phục hồi.

### 17.3. Chi phí và tối ưu

| Hành động | Chi phí có thể tăng | Giá trị/khi nào hợp lý |
| --- | --- | --- |
| Nâng Tair instance memory/CPU/bandwidth | Tair compute/storage | Khi tải thực luôn vượt capacity |
| Read/write splitting, thêm read replicas | Replica capacity, traffic | Read-heavy, chấp nhận eventual consistency |
| Chuyển sang cluster với nhiều shards | Tair shards/proxy, vận hành | Tải phân tán thực sự; không chữa single hot key |
| L1 local cache | JVM memory và invalidation complexity | Key hot nhưng stale budget rõ |
| Tăng TTL | Dữ liệu stale, cache memory usage | Dữ liệu đọc nhiều, ít thay đổi |
| Warmup/preload | Tải RDS, Redis writes, egress | Có kiểm soát và giới hạn tốc độ |
| Circuit breaker/fallback | RDS connection/IOPS, lỗi/429 khi degrade | Ngăn cascading failure |
| Top Key/trace/logs | Metrics/log retention và operator time | Dùng đúng phạm vi/thời gian |
| Scale RDS để chịu cache miss | DB compute/IOPS | Chỉ khi source cần headroom; không thay sửa miss |
| HA/DR/backup | Standby/backup storage | Khi dữ liệu/trạng thái yêu cầu phục hồi |

**Tối ưu phải dựa trên cost per successful request/order** và SLO. Một thay đổi giúp Redis CPU giảm nhưng đẩy RDS CPU lên 100% không phải tối ưu tổng thể.

## 18. Alert và observability để phát hiện sớm

### 18.1. Dashboard cảnh báo theo mối liên hệ

| Alert | Gợi ý tín hiệu | Hành động |
| --- | --- | --- |
| Redis unreachable | `redis_up`/connect error rate tăng | Kiểm VPC/TLS/endpoint/instance/whitelist |
| Timeout p99 tăng | App Redis command p99 và Tair latency/slowlogs | Xem CPU, key hotspot, traffic, pool |
| Pool exhaustion | Client active ≈ max, wait p95 tăng, connection errors | Kiểm leaks/số pods, server connections |
| Shard CPU skew | Một shard CPU cao hơn các shards còn lại | Top Key Statistics, big/hot keys |
| Cache miss surge | Hit ratio 5 phút giảm, miss count tăng | So deploy/TTL/eviction/missing key |
| Eviction storm | `evicted_keys` delta cao và memory sát max | Phân tích keyspace/size/policy |
| Expiry burst | `expired_keys` delta tăng tại cùng mốc | TTL jitter, warmup/throttle |
| RDS overload from fallback | RDS QPS/CPU/connection pool tăng sau miss | Circuit breaker/load shedding |
| HA failover | Tair status/switchover event và client reconnect spike | Verify reconnection và retry safety |
| Hot missing key | Top keys có `not-exist-key`/miss traffic | Negative cache, rate limit, input validation |

Ngưỡng cảnh báo phải xuất phát từ **baseline instance thật**. Ví dụ CPU 80% không phải cùng mức nguy hiểm ở một workload ngắn và một shard đã bão hòa liên tục. Cần quan sát ít nhất p95/p99 API, Redis command latency, RDS load và availability cùng lúc.

### 18.2. Số liệu không được đo lường thiếu

Dùng tên metric rõ:

```text
cache_redis_command_total{cmd="GET",outcome="success|timeout|error"}
cache_application_lookup_total{cache="catalog",outcome="hit|miss|error|bypass"}
cache_fallback_total{cache="catalog",result="success|rejected|error"}
cache_loader_inflight{cache="catalog"}
redis_pool_active_connections{service="order-service"}
redis_pool_wait_seconds_bucket{service="order-service"}
redis_keyspace_hit_rate_5m  # tính từ delta/rate, xử lý reset
rds_read_qps
http_server_request_duration_seconds{route="/products/{id}"}
```

**Tuyệt đối không dùng raw product IDs/user IDs làm label của mọi metric**, sẽ tạo high-cardinality và tăng chi phí/áp lực Prometheus/SLS/ARMS. Theo dõi top keys qua công cụ chuyên dụng hoặc log có lấy mẫu/ẩn thông tin, không biến mỗi key thành một time series.

### 18.3. Ví dụ PromQL khi có Redis exporter tương thích

```promql
sum(rate(redis_keyspace_hits_total[5m]))
/
clamp_min(
  sum(rate(redis_keyspace_hits_total[5m]))
  + sum(rate(redis_keyspace_misses_total[5m])),
  1
)
```

**Đây là ví dụ khi hệ thống thật có metrics exporter và tên metric như trên**; CloudMonitor 2.0 Redis integration có thể cung cấp tên tương đương, nhưng nhãn/metric names phụ thuộc exporter/dataset. Kiểm tra dashboard schema thực tế trước khi dùng. Kết quả khi cả hits/misses bằng 0 cần được xử lý là **không có traffic** thay vì coi 0% hit là một sự cố.

## 19. Bài thực hành: diễn tập ba sự cố Redis an toàn

### 19.1. Chuẩn bị lab

- Tair (Redis OSS-compatible) **test instance** ở VPC riêng, edition có thể khác nên ghi rõ mode/engine version.
- Spring Boot `catalog-service` hoặc `order-service` demo trên ECS/ACK, kết nối qua private endpoint.
- RDS MySQL test database giữ dữ liệu catalog và một số order giả.
- ARMS/SLS/CloudMonitor có metric HTTP, Redis command/errors, RDS queries.
- Có quyền Console CloudDBA/Top Key/instance diagnostic tương ứng, không yêu cầu full administrator.
- Không dùng credential, PII hay object production; không làm mất dữ liệu thật khi thực hiện lab.

### 19.2. Bài A – Kết nối lỗi

1. Ghi Tair instance ID, VPC, subnet, endpoint, TLS state, whitelist và credentials test.
2. Xác nhận kết nối từ ECS/pod test bằng DNS/TCP/`PING`; ghi connection latency.
3. Trong **môi trường lab đã cô lập**, tạo cấu hình ứng dụng sử dụng endpoint sai hoặc secret không hợp lệ; không cần chỉnh whitelist toàn production.
4. Quan sát lỗi: `UnknownHostException`/`WRONGPASS`/connect timeout khác nhau thế nào.
5. Sửa từng nguyên nhân; xác minh app reconnect, p95 và pool active/wait phục hồi.
6. Nếu Tair lab có chế độ HA và được phép, thử failover theo tài liệu Console; kiểm tra retry và request consistency.

**Minh chứng:** error category, log ID, DNS/TCP result, latency trước/sau, không in password.

### 19.3. Bài B – Hot key và big key

1. Tạo keys test `lab:product:sku-42` và `lab:product:sku-43` cùng payload nhỏ.
2. Dùng load generator đã kiểm soát **từ 20 tới 100 RPS** trên **lab** cho một key rồi chia đều sang 10 keys; so p95 và CPU theo shard.
3. Nếu edition có **Top Key Statistics**, kiểm tra hot key QPS, giới hạn thu thập và threshold. Ở tải thấp ngưỡng chính thức có thể **không hiện key**, không kết luận feature hỏng.
4. Tạo một Hash kích thước vừa đủ để minh họa, không tạo object hàng trăm MB; so `HMGET` với `HGETALL` trong **lab**.
5. Thêm Caffeine L1 TTL 1–3 giây cho GET catalog; đo mức giảm Redis QPS/latency.
6. Thử single-flight khi key test hết hạn, đo số RDS calls so với số concurrent requests.

**Minh chứng:** workload mix, hot key presence/absence có giải thích, p95 Redis/HTTP, RDS QPS, CPU theo node.

### 19.4. Bài C – Cache miss tăng

1. Tạo 1.000 keys **lab** với TTL cố định và quan sát gần mốc hết hạn.
2. Lặp lại với TTL jitter trong khoảng hợp lệ; so `expired_keys` rate, miss/DB QPS và p95.
3. Deploy app v2 test thay prefix từ `lab:v1:` thành `lab:v2:`, xác nhận hit rate phía app giảm mà không cần Redis evict.
4. Thiết kế dual-read/warmup đúng phiên bản; kiểm tra khi v1/v2 cùng chạy.
5. Tạo lookup tới 100 SKU không tồn tại, thêm negative cache sentinel TTL ngắn, đo DB queries giảm.
6. Thử Redis unavailable: GET catalog có rate-limited fallback; route yêu cầu idempotency phải fail-closed hoặc dùng durable guard được thiết kế.
7. Phân biệt metric `keyspace_hits/misses` với app cache lookup hit/miss khi có local L1.

**Minh chứng:** đồ thị 5 phút, expired/evicted counters, request success, DB calls, mô tả tính đúng dữ liệu.

### 19.5. Mẫu report nộp bài

```yaml
# Nội bộ phục vụ lab, không phải định dạng Alibaba Cloud API.
incident_id: LAB-REDIS-009
environment: staging
service: order-service
tair_instance: example-instance-id
region: example-region
architecture: standard-or-cluster-proxy
start_time_utc: "2026-11-29T08:00:00Z"
symptom:
  - "cache hit rate drop"
  - "Redis command timeout"
baseline:
  app_cache_hit_ratio_pct: 94
  redis_cmd_p95_ms: 3
  rds_read_qps: 300
during_incident:
  app_cache_hit_ratio_pct: 60
  redis_cmd_p95_ms: 80
  rds_read_qps: 1400
hypotheses:
  - "hot key on one shard"
  - "TTL alignment / namespace change"
evidence:
  - "Top Key Statistics screenshot / run id"
  - "ARMS trace/CloudDBA chart links"
action: "single-flight + bounded fallback + TTL jitter"
verification: "same request mix, p95 and DB QPS recovered"
owner: "on-call SRE"
```

Các số và timestamp là **dữ liệu giả định**, không phải đo từ một Tair instance thực. Khi làm thật, ghi cả phiên bản app, DB schema, tool edition, tải yêu cầu và tải đạt, ngưỡng dừng test.

### 19.6. Tiêu chí đánh giá

| Tiêu chí | Bằng chứng |
| --- | --- |
| Định tuyến VPC | Đúng endpoint/whitelist/TLS/credentials, không mở public bừa |
| Chẩn đoán lỗi | Phân biệt connect timeout, read timeout, pool exhaustion, Redis failover |
| Hot vs big key | Chỉ rõ QPS/size và per-shard skew, không suy từ CPU trung bình |
| Cache hit | Tính theo delta/rate, xử lý counter reset, phân biệt app vs Redis |
| TTL/eviction | Phân biệt expired và evicted, xác định policy/edition |
| Fallback | Có bulkhead/rate limit, fail closed với dữ liệu nghiệp vụ quan trọng |
| Observability | Correlate ARMS + CloudDBA + RDS + HTTP, có timestamp |
| Correctness | Không tạo double order/payment, không phục vụ stale ngoài contract |
| Chứng minh cải thiện | Test cùng workload trước/sau và metrics đạt SLO |
| An toàn/chi phí | Không `FLUSHALL`/`KEYS *`/`MONITOR` production; phí scale được tính |

### 19.7. Câu hỏi tự kiểm tra

1. `connect timed out` và `Read timed out` khác nhau ở tầng nào?
2. Vì sao một pod vừa được tạo trong vSwitch mới có thể không được Tair whitelist?
3. Tại sao `PING PONG` không chứng minh ứng dụng checkout healthy?
4. Vì sao không hardcode IP Tair primary sau HA switchover?
5. Chuyển Redis cluster direct endpoint sang proxy có thể cần thay gì ở client/instance?
6. Jedis pool tăng `maxTotal` luôn làm hệ thống nhanh hơn không?
7. Khác nhau giữa Lettuce shared connection và JedisPool là gì?
8. Hot key nhỏ và big key ít truy cập khác nhau ra sao?
9. Vì sao thêm shard không luôn giải quyết hot key một slot?
10. CloudDBA Top Key Statistics có quét mọi key đang nằm trong Redis không?
11. `MONITOR` có nguy cơ gì khi bật dài trên production?
12. Khi nào read/write splitting giúp hot key và tại sao có thể stale?
13. `keyspace_hits/misses` là cumulative counter hay rate? Cách tính 5 phút?
14. Khi app đã thêm L1 local cache, tỷ lệ hit Redis có còn bằng hit rate toàn ứng dụng?
15. Cache avalanche, breakdown/stampede và penetration khác nhau thế nào?
16. `expired_keys` và `evicted_keys` tăng nói lên những loại vấn đề gì?
17. Vì sao `maxmemory-policy` không giống nhau trên mọi loại Tair?
18. Có thể dùng stale product price để quyết định thanh toán không?
19. Khi Redis timeout, route idempotency có được fail-open như catalog không?
20. Tại sao fallback 5.000 QPS xuống RDS có thể nguy hiểm hơn trả 429?
21. Spring Data Redis cache clear mặc định có thể dùng lệnh gì nguy hiểm trên keyspace lớn?
22. Nếu namespace `v1:`→`v2:`, bạn xử lý rollout mixed-version thế nào?
23. Vì sao phải phân biệt API success rate và số DB fallback calls khi đánh giá giải pháp?
24. Khi nào nên nâng Tair memory/CPU thay vì sửa mã và TTL?

## 20. Những sai lầm thường gặp và bài học vận hành

**Sai lầm 1 – Xem tất cả timeout là lỗi mạng.** `RedisCommandTimeoutException` có thể do slow command, hot shard, bandwidth hoặc pool wait; đối chiếu server metrics/slowlogs.

**Sai lầm 2 – Mở public Tair/whitelist `0.0.0.0/0` để “test nhanh”.** Tạo bề mặt tấn công không cần thiết; sửa đúng VPC, routing, source whitelist và TLS.

**Sai lầm 3 – Hardcode backend IP thay vì instance endpoint.** HA switchover có thể thay IP; nên dùng DNS endpoint và client reconnect.

**Sai lầm 4 – Tăng mọi timeout lên 30 giây.** Request threads/queues sẽ tích tụ, p99 và DB fallback càng xấu; cần giới hạn deadline và giải quyết bottleneck.

**Sai lầm 5 – Tăng Jedis pool mà không đếm tổng pods.** Có thể vượt server `maxclients` hoặc tạo connection storm.

**Sai lầm 6 – Chạy `KEYS *` và `MONITOR` kéo dài để tìm hot key.** Có thể khiến incident nặng hơn; dùng Top Key Statistics/offline key analysis hoặc tracing có giới hạn.

**Sai lầm 7 – Gọi một big key là hot key.** Kích thước và QPS là hai chiều khác nhau; phải đo và chọn biện pháp thích hợp.

**Sai lầm 8 – Tăng shard và mặc định hot key biến mất.** Một key vẫn thuộc một shard; cần thay read pattern/local cache/replica.

**Sai lầm 9 – Bật read/write splitting cho checkout mà bỏ qua lag.** Read replica bất đồng bộ có thể trả stale data, cần business consistency gate.

**Sai lầm 10 – Đọc cumulative hit ratio mà không xử lý restart.** Metrics có thể reset; tính delta/rate theo cửa sổ và ghi missing-data.

**Sai lầm 11 – Tăng TTL vô hạn để cải thiện hit rate.** Cache stale có thể vi phạm nghiệp vụ hoặc bảo mật; TTL phải theo freshness contract.

**Sai lầm 12 – Cho hàng triệu keys cùng một TTL và thời điểm nạp.** Tạo avalanche; thêm jitter, warmup theo rate và single-flight.

**Sai lầm 13 – Bỏ qua eviction vì “TTL còn 1 giờ”.** Keys có thể bị evict trước TTL khi đầy memory theo policy.

**Sai lầm 14 – Khi Redis lỗi thì toàn bộ app fallback RDS không giới hạn.** Dẫn đến RDS overload, cascading failure; cần bulkhead/rate limit/serve stale có điều kiện.

**Sai lầm 15 – Cho phép fail-open idempotency/lock/session.** Có thể double charge, oversell hoặc bypass authorization.

**Sai lầm 16 – Dùng `@Cacheable(sync=true)` rồi coi có distributed lock giữa mọi pods.** Xem phạm vi bảo đảm của thư viện; cần single-flight đúng scope.

**Sai lầm 17 – Không so app cache hit và Redis keyspace hit.** L1 cache, timeouts và serializer lỗi làm hai tỷ lệ khác nhau.

**Sai lầm 18 – Nâng Tair chỉ vì CPU cao một shard.** Phải phân tích hot key/big key, per-node traffic và client behavior trước.

**Sai lầm 19 – Không kiểm thử sau failover/config changes.** Mọi pods/zone phải reconnect; test lệnh ghi đúng role, RDS không bị lũ fallback.

**Sai lầm 20 – Chỉ nhìn cache metrics, bỏ qua đơn hàng.** Điều kiện phục hồi thật là API/SLO và transaction correctness đạt, không chỉ Redis `PONG`.

## 21. Tài liệu tham khảo chính thức

Các tài liệu Alibaba Cloud sau được dùng để đối chiếu cơ chế, cần kiểm tra lại **engine/minor version, instance architecture, edition, region và quy tắc giá** tại thời điểm triển khai:

1. [Tair (Redis OSS-compatible) – Troubleshoot connection issues](https://www.alibabacloud.com/help/en/redis/support/troubleshooting-and-solving-redis-connection-problems) – VPC endpoint, whitelist, failover, diagnostics.
2. [Tair – Common connection and client errors](https://www.alibabacloud.com/help/en/redis/support/common-errors-and-troubleshooting) – `NOAUTH`, `WRONGPASS`, `maxclients`, `Read timed out`, proxy pending requests.
3. [Tair – View connection endpoints](https://www.alibabacloud.com/help/en/redis/user-guide/view-endpoints) – DNS endpoint, proxy/direct mode và HA switchover.
4. [Tair – Direct connection mode with Redis Cluster clients](https://www.alibabacloud.com/help/en/redis/user-guide/use-a-private-endpoint-to-connect-to-an-apsaradb-for-redis-instance) – `MOVED`, topology, supported clients.
5. [Tair – Manage direct connection endpoints](https://www.alibabacloud.com/help/en/redis/user-guide/manage-direct-address/) – conditions theo classic/cloud-native cluster.
6. [Tair – Enable TLS encryption](https://www.alibabacloud.com/help/en/redis/user-guide/enable-tls-encryption) – certificate/port/connection constraints.
7. [Tair – Performance Trends (CloudDBA)](https://www.alibabacloud.com/help/en/redis/user-guide/performance-trends) – CPU, QPS, hit ratio, connections, memory, bandwidth.
8. [Tair – Top Key Statistics](https://www.alibabacloud.com/help/en/redis/user-guide/use-the-real-time-key-statistics-feature) – hot/large keys, version/threshold, historical and real-time collection.
9. [Tair – Identify and handle large keys and hotkeys](https://www.alibabacloud.com/help/en/redis/user-guide/identify-and-handle-large-keys-and-hotkeys) – cache sizing, split big keys, local hot key mitigation.
10. [Tair – Read/write splitting](https://www.alibabacloud.com/help/en/redis/user-guide/enable-read-write-splitting) – supported architecture, fees, transient disconnects.
11. [Tair – Mitigate hot keys with read/write splitting](https://www.alibabacloud.com/help/en/redis/user-guide/use-read-write-splitting-to-mitigate-issues-caused-by-hotkeys) – read-heavy workload, replica lag.
12. [Tair – Slow query logs and timeouts](https://www.alibabacloud.com/help/en/redis/user-guide/use-slow-logs-to-troubleshoot-timeout-issues) – data node/proxy slowlogs.
13. [Tair – High CPU troubleshooting](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-high-cpu-utilization-on-an-apsaradb-for-redis-instance) – hot key, big key, slow commands.
14. [Tair – High memory troubleshooting](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-the-high-memory-usage-of-an-apsaradb-for-redis-instance) – memory distribution, key analysis.
15. [Tair – Default eviction policy](https://www.alibabacloud.com/help/en/redis/support/how-does-apsaradb-for-redis-evict-data-by-default) – volatile-lru/noeviction and edition differences.
16. [Tair – Clear expired keys](https://www.alibabacloud.com/help/en/redis/support/how-do-i-clear-expired-keys) – active/passive expiration, memory pressure.
17. [Tair – Real-time log tracing](https://www.alibabacloud.com/help/en/redis/user-guide/real-time-tracking-log) – availability limits for Tair Enterprise minor versions.
18. [Tair – JedisPool optimization](https://www.alibabacloud.com/help/en/redis/use-cases/jedispool-optimization) – pool sizing and connection management.
19. [Cloud Monitor 2.0 – Integrate Redis/Valkey](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/integrate-redis) – hit rate, evictions, expirations, memory and alerts.
20. [Spring Boot – Working with NoSQL/Redis](https://docs.spring.io/spring-boot/reference/data/nosql.html) – Lettuce/Jedis setup and connection properties.
21. [Spring Data Redis – Redis Cache](https://docs.spring.io/spring-data/redis/reference/redis/redis-cache.html) – TTL, null caching, key prefixes, locking writer và `SCAN` strategy.

**Thông điệp kết thúc:** đừng sửa Redis bằng cách đoán hoặc chỉ tăng instance size. Hãy xác định **lỗi đầu tiên xuất hiện ở client/network, shard/command hay chính sách cache**, đo theo **cửa sổ thời gian và đúng tầng**, giảm tải bảo vệ RDS, áp biện pháp phù hợp và cuối cùng xác minh **API, dữ liệu và chi phí** cùng hồi phục. Redis/Tair là một thành phần trong chuỗi phục vụ nghiệp vụ, không phải thước đo thành công duy nhất của incident.

