# ApsaraDB for Redis, Tair và mô hình triển khai cache trên Alibaba Cloud

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **Redis OSS**, tên sản phẩm cũ **ApsaraDB for Redis**, **Tair (Redis OSS-compatible)** và hai edition **Redis Open-Source Edition** / **Tair (Enterprise Edition)** của Alibaba Cloud.
2. Chọn giữa **standard (master–replica)**, **cluster/sharding** và **read/write splitting** dựa trên kích thước dữ liệu, tỉ lệ đọc/ghi, tính sẵn sàng, độ trễ và ngân sách.
3. Hiểu tác động của **DRAM**, **persistent memory (NVM/PMEM)** và **ESSD/SSD** tới latency, durability và tính năng.
4. Thiết kế cache cho ứng dụng **Spring Boot + RDS + OSS** theo các mô hình **cache-aside**, write-through, write-behind, read-through; xử lý invalidation, TTL, cache stampede, penetration, avalanche và hot keys.
5. Dùng đúng **Redis data types**, key naming, TTL, eviction policy, memory sizing, pipeline và atomic operations; nhận diện big keys và giới hạn multi-key trong Redis Cluster.
6. Cấu hình kết nối từ **ECS/ACK/Function Compute** qua VPC, whitelist, account/password, TLS và Redis client; tránh đưa secret vào mã nguồn.
7. Giải thích **failover, replication lag, backup/restore và cross-region DR**, phân biệt cache dùng để tái tạo được với trạng thái nghiệp vụ không thể mất.
8. Xây dựng lab có kiểm tra cache hit/miss, consistency, bảo vệ RDS, benchmark throughput và ước tính chi phí.

## 1. Vị trí cache trong kiến trúc cloud

Trong module **CLOUD_PROVIDERS_ALIBABA**, nền tảng thương mại điện tử có frontend qua ALB, API Spring Boot trên ECS/ACK, dữ liệu giao dịch ở **ApsaraDB RDS**, ảnh sản phẩm trên **OSS**. Một truy vấn catalog có thể đọc cùng một sản phẩm hàng nghìn lần mỗi phút. Nếu mọi GET đều chạy SQL lên RDS, chi phí và độ trễ sẽ tăng, đặc biệt trong đợt sale.

**Cache** lưu dữ liệu đã tính hoặc tải từ nguồn chính trong một tầng truy cập nhanh. Với một bộ đệm tốt, API đọc dữ liệu từ Redis/Tair thay vì truy vấn RDS trên **cache hit**, nhưng RDS vẫn là **source of truth** đối với đơn hàng, tồn kho hoặc giá cần giao dịch.

~~~mermaid
flowchart TB
    USER["Browser / App"] --> ALB["ALB"]
    ALB --> API1["Spring Boot API - ACK Pod A"]
    ALB --> API2["Spring Boot API - ACK Pod B"]
    API1 --> CACHE["Tair / Redis-compatible cache"]
    API2 --> CACHE
    API1 --> DB["RDS: transactional source of truth"]
    API2 --> DB
    CACHE -. "Cache miss: load from RDS" .-> DB
    API1 --> OSS["OSS: product images"]
    API2 --> OSS
~~~

**Cache hit:** key đã tồn tại và hợp lệ → trả từ Redis/Tair. **Cache miss:** key chưa có/hết hạn/đã bị eviction → lấy từ RDS, sau đó cache lại khi phù hợp. Cache là **lớp tăng tốc**, không tự giải quyết lỗi SQL hay lỗi consistency.

### 1.1. Cache giải quyết gì, không giải quyết gì?

| Nhu cầu | Cache giúp thế nào? | Giới hạn |
| --- | --- | --- |
| Đọc catalog nhiều lần | Giảm số SQL reads, giảm p95 latency | Dữ liệu có thể cũ trước TTL |
| Dữ liệu phiên đăng nhập | Tra session/token state nhanh | Cần TTL, security và chiến lược mất session |
| Rate limiting | Counter có thời gian sống, atomic increment | Distributed limiter phải xử lý failover, clock và race |
| Leaderboard | Sorted Set hỗ trợ rank/score | Hot key và size/range lớn cần tối ưu |
| Job state ngắn hạn | Lưu progress/timestamp, queue metadata | Không thay durable queue/DB khi mất dữ liệu là nghiêm trọng |
| Inventory/checkout | Cập nhật counter nhanh | **Không tự thay RDS transaction/constraint** |
| Lưu ảnh/video lớn | Không phù hợp | Dùng OSS + CDN, chỉ cache URL/metadata |
| Giảm lỗi khi RDS down | Cache hit có thể phục vụ đọc tạm | Cache miss/write cần degrade/fail đúng |

Khi không có cache, hệ thống vẫn phải **đúng** về mặt nghiệp vụ: cache là một tối ưu hóa. Với state dùng Redis làm nguồn dữ liệu chính, phải chọn edition, persistence và chiến lược phục hồi riêng; không gọi mặc định là cache dễ mất.

## 2. Tên gọi: ApsaraDB for Redis và Tair

Tài liệu Alibaba Cloud năm **2026** dùng tên **Tair (Redis OSS-compatible)** cho dịch vụ managed Redis-compatible trước đây thường được gọi là **ApsaraDB for Redis**. Trong service này có **hai edition**, đừng nhầm:

| Khái niệm | Diễn giải | Điểm cần nhớ |
| --- | --- | --- |
| **Redis OSS / Redis Open Source** | Engine/protocol/dữ liệu Redis nguồn mở | Tự quản trị trên ECS là bài toán khác dịch vụ managed |
| **ApsaraDB for Redis** | Tên cũ/quen thuộc của dịch vụ Redis managed Alibaba Cloud | Nhiều bài hướng dẫn và endpoint vẫn dùng tên này |
| **Tair (Redis OSS-compatible)** | Tên dịch vụ managed tương thích Redis protocol | Bao gồm **Redis Open-Source Edition** và **Tair Enterprise Edition** |
| **Redis Open-Source Edition** | Edition tương thích Redis phổ biến, chạy managed trên Alibaba Cloud | Dễ chuyển app Redis hiện có, vẫn cần kiểm tra version/command |
| **Tair (Enterprise Edition)** | Engine/tính năng nâng cao do Alibaba Cloud phát triển | DRAM, persistent memory hoặc ESSD/SSD; một số tính năng Tair riêng |
| **Tair native data structures** | exString, exHash, exZset, Bloom, Vector, GIS, Doc, TS... | Không phải mọi edition/storage type/Redis client đều hỗ trợ hết |

**Tương thích Redis protocol không đồng nghĩa mọi Redis command/module đều khả dụng**: một số lệnh quản trị nguy hiểm bị chặn, lệnh trong Cluster có giới hạn cross-slot, còn các cấu trúc dữ liệu Tair riêng cần command/client tương thích. Với hệ thống cần tính di động, ưu tiên các kiểu dữ liệu/command Redis chuẩn và xem **command compatibility** đúng edition/version.

### 2.1. Redis Open-Source Edition: khi nào đủ?

Thích hợp nếu:

- Cache catalog/session, rate-limiting counters, sorted-set leaderboard ở mức vừa.
- Team đã dùng Redis protocol/Lettuce/Jedis và muốn managed HA/monitoring/backup.
- Dữ liệu chủ yếu hot trong RAM, dung lượng vừa phải hoặc cluster shards khi mở rộng.
- Không cần các lệnh Tair proprietary hoặc thiết bị lưu trữ chuyên biệt.

Lợi ích lớn nhất không chỉ là tốc độ RAM: Alibaba Cloud quản lý provisioning, failover, bản vá/backup và giám sát; **ứng dụng vẫn phải xử lý timeout/reconnect, cache consistency và chi phí**.

### 2.2. Tair Enterprise Edition: DRAM, PMEM và ESSD/SSD

| Storage series | Đặc điểm | Workload phù hợp | Đánh đổi |
| --- | --- | --- | --- |
| **DRAM / memory-optimized** | Engine đa luồng, hiệu năng cao, hỗ trợ cấu trúc Tair mở rộng | Hot-key traffic cao, thao tác dữ liệu phong phú | Chi phí RAM, durability phụ thuộc chính sách |
| **Persistent memory-optimized (PMEM/NVM)** | Lưu dữ liệu trên persistent memory, độ trễ thấp, persistence ở mức thao tác | Cần Redis-compatible store với durability tốt hơn DRAM | Không hỗ trợ toàn bộ command/eviction như DRAM |
| **ESSD/SSD-based** | Dữ liệu trên disk với memory caching, sức chứa lớn, giá/GB thấp hơn | Warm/cold KV, tập dữ liệu lớn ít được truy cập | Latency/throughput thường thấp hơn DRAM, hạn chế command/features |

Theo product overview 2026, DRAM-based có thể đạt **khoảng 3 lần throughput** so với Redis Open-Source Edition cùng cấu hình trong benchmark của nhà cung cấp; ESSD/SSD series ưu tiên dung lượng/giá và có thể đạt khoảng **60% hiệu năng** trong mô tả sản phẩm. Những con số này **không phải cam kết** cho workload ứng dụng cụ thể: phải load test trên Region, instance class, client và payload thực.

**Persistent memory/disk series không tự biến mọi thao tác thành transaction xuyên nhiều key/Region**, và không thay backup độc lập. Cần xem hỗ trợ commands và giới hạn theo series trước khi chuyển từ Redis OSS sang Tair Enterprise.

## 3. Các kiến trúc triển khai: Standard, Cluster, Read/Write Splitting

### 3.1. Standard architecture: một shard, master–replica

~~~mermaid
flowchart LR
    APP["Ứng dụng"] --> EP["Tair internal endpoint"]
    EP --> MASTER["Master - read/write"]
    MASTER -. "Replication" .-> REPLICA["Replica - HA standby"]
    HA["HA controller"] -. "Promote khi lỗi" .-> REPLICA
~~~

**Standard** dùng một logical shard. Master phục vụ đọc/ghi; một hoặc nhiều replica chờ failover. Với một số cloud-native configurations có nhiều replicas, nhưng chúng **không tự nhận read traffic** trừ khi bật read/write splitting.

Ưu điểm: đơn giản, phần lớn thao tác Redis multi-key/transaction nằm cùng một shard, dễ debug. Giới hạn: **dung lượng/QPS của master** không tăng vô hạn, một hot key có thể chiếm tài nguyên đáng kể.

Ví dụ workload: catalog API 20.000 RPS với phần lớn request đọc key nhỏ, sau benchmark có thể bắt đầu standard rồi scale khi CPU/QPS/latency gần ngưỡng; **không suy đúng instance class chỉ từ RPS**, vì mỗi request có thể sinh nhiều Redis commands.

### 3.2. Cluster architecture: phân vùng keys thành shards

~~~mermaid
flowchart TB
    APP["Spring Boot / Lettuce"]
    APP --> PROXY["Tair Proxy endpoint"]
    PROXY --> SHARD1["Shard 1: master+replica"]
    PROXY --> SHARD2["Shard 2: master+replica"]
    PROXY --> SHARD3["Shard 3: master+replica"]
    SHARD1 --> DATA1["Keys thuộc slot group 1"]
    SHARD2 --> DATA2["Keys thuộc slot group 2"]
    SHARD3 --> DATA3["Keys thuộc slot group 3"]
~~~

**Cluster** chia keyspace theo hash slots, tăng khả năng mở rộng memory/QPS và phục vụ dataset lớn hơn một shard. Mỗi shard có HA riêng. Alibaba Cloud hỗ trợ **proxy mode** hoặc **direct connection mode** theo instance type; một số cấu hình chỉ chọn được **một mode tại lúc tạo**.

| Phương án | Proxy mode | Direct mode |
| --- | --- | --- |
| Kết nối client | Thường giống standard: một proxy endpoint | Redis cluster-aware client theo topology/shards |
| Định tuyến key | Proxy xử lý routing | Client theo Redis Cluster protocol, MOVED/ASK |
| Độ phức tạp code | Thấp hơn | Cao hơn; cần topology refresh |
| Network hop | Có thêm proxy hop | Ít hơn khi direct đến shard |
| Tính năng tăng cường | Proxy hotkey cache, routing, một số command hỗ trợ | Tận dụng Redis Cluster semantics |
| Multi-key/transaction | Vẫn có giới hạn cùng hash slot | Phải đặt keys liên quan cùng slot |

**Không mặc định proxy mode hỗ trợ MSET/transaction đa shard tự do.** Ví dụ DEL/EXISTS có thể được proxy xử lý cross-slot ở một số phiên bản, nhưng transaction/Lua với keys nhiều slot vẫn bị giới hạn. Kiểm tra tài liệu **command restrictions** và test trên cluster lab.

### 3.3. Read/write splitting: nhiều read replicas

~~~mermaid
flowchart LR
    API["Catalog / Reporting API"] --> PROXY["RW-splitting proxy"]
    PROXY -->|Writes| M["Master"]
    M -. "Async replication" .-> R1["Read replica 1"]
    M -. "Async replication" .-> R2["Read replica 2"]
    PROXY -->|Reads| R1
    PROXY -->|Reads| R2
~~~

Read/write splitting tăng khả năng đọc khi traffic **read-heavy**. Proxy định tuyến writes tới master, reads tới replicas. Với cloud-native, tính năng có thể được **bật động** trên standard hoặc cluster proxy mode được hỗ trợ, nhưng quá trình **enable/disable có thể gây ngắt kết nối ngắn**.

**Nhược điểm:** Replica nhận update bất đồng bộ nên GET ngay sau SET có thể đọc **giá trị cũ** nếu yêu cầu đi tới replica chưa đồng bộ. Không chọn read/write splitting cho **inventory, lock, idempotency record, OTP state hoặc business flow đòi read-your-writes** chỉ vì muốn giảm latency; phân loại key/command và dùng primary hoặc DB transaction khi cần.

### 3.4. Ma trận lựa chọn kiến trúc

| Nhu cầu | Phương án khởi đầu | Khi nâng cấp |
| --- | --- | --- |
| Cache thông thường, vừa RAM | **Standard Redis Open-Source Edition** | Tăng size, giám sát QPS |
| Đọc rất nhiều, ghi ít | **Standard + read/write splitting** nếu chấp nhận lag | Tăng read replicas, bảo vệ hot keys |
| Dataset vượt sức chứa một node | **Cluster** | Thêm shards/resize dựa trên skew |
| RPS lớn + nhiều hot keys | **Tair DRAM / Cluster + proxy cache** nếu phù hợp | Benchmark latency, stale read |
| KV lớn, giá/GB quan trọng | **Tair ESSD/SSD** | Chọn disk tier, benchmark I/O |
| Cần persistence tốt hơn RAM | **Tair PMEM** hoặc durable datastore | Xem failure model, data recovery |
| API đa AZ, cache có thể tái tạo | **Multi-zone HA** | DR liên Region nếu cần |
| Đòi dữ liệu giao dịch đúng tuyệt đối | **RDS primary, constraints/transactions** | Cache chỉ là bản sao tăng tốc |

### 3.5. Cloud-native và classic là một chiều chọn khác

Tên gọi **cloud-native** và **classic** mô tả deployment mode của instance, **khác với Standard/Cluster**. Một standard instance vẫn có thể cloud-native; một cluster instance có thể có backend/proxy architecture khác. Một số tính năng chỉ khả dụng khi **cloud-native**, trong khi classic cũ đã ngừng bán ở một vài cấu hình.

Không tự suy rằng có thể đổi proxy↔direct connection trong instance hiện hữu. Tài liệu cloud-native cluster nói có trường hợp phải **restore backup thành instance mới** khi đổi connection mode, cập nhật client và cutover có kiểm soát. Đọc chính xác instance type/version/Region trước khi lên kế hoạch.

## 4. Redis data types và thiết kế keys có vòng đời

Redis/Tair hỗ trợ các kiểu dữ liệu cơ bản như **String, Hash, List, Set, Sorted Set (ZSET), Stream** và các cơ chế Pub/Sub, atomic commands, scripting trong phạm vi edition/version được hỗ trợ. Việc chọn đúng data type giảm lượng dữ liệu truyền và tránh phải tải một JSON rất lớn để chỉnh một field nhỏ.

### 4.1. Bảng ánh xạ nghiệp vụ

| Data type | Ví dụ key / command | Tình huống | Lưu ý |
| --- | --- | --- | --- |
| **String** | product:123:detail → GET/SET | JSON sản phẩm, token, counter | Tránh JSON quá lớn, TTL |
| **Hash** | cart:42 → HSET/HGET | Tập field của giỏ hàng | Giới hạn số fields, tránh big hash |
| **List** | recent:42 → LPUSH/LRANGE | Lịch sử gần đây giới hạn kích thước | Cắt phần tử bằng LTRIM |
| **Set** | active-users → SADD/SISMEMBER | Tập phần tử không trùng | Không để tăng vô hạn |
| **Sorted Set** | leaderboard:day → ZADD/ZREVRANGE | Bảng xếp hạng score | Hot key, cardinality |
| **Stream** | events:orders → XADD/XREADGROUP | Event log/consumer group cỡ phù hợp | Cần retention, ACK, pending recovery |
| **Pub/Sub** | PUBLISH/SUBSCRIBE | Thông báo realtime best effort | Không phải durable queue khi subscriber mất kết nối |
| **Tair ex data types** | Tair hash/search/vector tùy series | Bloom, địa lý, search, vector | Giới hạn edition/commands, không tự tương thích mọi Redis OSS |

### 4.2. Quy tắc đặt tên key

Nên thống nhất:

~~~text
<env>:<app>:<entity>:<id>:<version>

prod:shop:product:123:v1
prod:shop:price:123:v2
prod:shop:cart:customer-98
prod:shop:catalog:category-42:v3
staging:shop:product:123:v1
~~~

**Key prefix** giúp audit, xóa có giới hạn và tách môi trường theo logic, nhưng **không phải security boundary**. Không dùng cùng một instance cho prod/dev nếu hệ quả mất cache, lỗi eviction, truy cập trái phép hoặc cùng quota gây rủi ro; ưu tiên instance riêng khi cần.

Giữ key ngắn vừa đủ và tránh đưa **email, token, số thẻ hoặc PII** vào key. Key xuất hiện trong monitoring, logs và key analysis, nên tên phải hạn chế thông tin nhạy cảm. Với multi-tenant, luôn xác minh authorization tại ứng dụng; prefix tenant không thay quyền truy cập.

### 4.3. TTL: cơ chế giới hạn thời gian sống

~~~redis
# Ví dụ ở redis-cli trên một instance LAB có quyền.
SET lab:product:123 "{\"name\":\"Áo\",\"price\":250000}" EX 300
GET lab:product:123
TTL lab:product:123

# NX: chỉ tạo nếu key chưa tồn tại, TTL 30 giây.
SET lab:lock:import-job:42 "owner-token" NX PX 30000

# Phép tăng counter nguyên tử:
INCR lab:requests:minute:20261129T1030
EXPIRE lab:requests:minute:20261129T1030 120
~~~

Kết quả **TTL** thường:

- Số nguyên không âm: số giây còn lại.
- **-1:** key tồn tại nhưng không có expiration.
- **-2:** key không tồn tại.

Lưu ý lệnh **INCR rồi EXPIRE** gồm **hai lệnh riêng**: nếu client crash sau INCR, key có thể không nhận TTL. Với counters/rate limit nghiêm túc, dùng **Lua script**, transaction phù hợp cùng slot hoặc lệnh có semantics nguyên tử để kết hợp update và expiry.

### 4.4. TTL không phải cam kết một key sẽ tồn tại đến hết hạn

Một key có TTL 300 giây có thể:

1. Hết hạn sau 300 giây rồi bị dọn bằng cơ chế passive/active expiration.
2. Bị **eviction sớm** khi memory full nếu chính sách cho phép.
3. Bị xóa thủ công hoặc invalidation khi dữ liệu nguồn thay đổi.
4. Mất trong một sự cố nghiêm trọng do persistence/replication policy.
5. Bị thay bởi SET mới, lúc đó TTL có thể thay theo semantics của command.

**TTL = mức stale tối đa theo chính sách ứng dụng, không phải cam kết thời gian hiện diện.** Ứng dụng phải có chiến lược cache miss và fallback.

### 4.5. Chọn TTL theo dữ liệu, không đặt một thời gian cho tất cả

| Dữ liệu | TTL tham khảo để thiết kế | Điều kiện |
| --- | --- | --- |
| Danh mục ít đổi | 5–30 phút | Có event invalidation khi cập nhật |
| Giá sản phẩm | 15–60 giây hoặc versioned key | Không chấp nhận tính tiền bằng giá cache cũ |
| Session/token state | Theo expiry thật của session/token | Bảo mật/đăng xuất/thu hồi quyền |
| Rate-limit window | Theo cửa sổ giới hạn | Atomic update + TTL |
| Leaderboard theo ngày | Hết ngày + retention dự phòng | Không xóa trước khi chốt thống kê |
| Inventory snapshot | TTL rất ngắn nếu chỉ hiển thị | Checkout luôn kiểm tra RDS/transaction |
| Cache negative (không tồn tại) | 5–30 giây | Tránh lưu NOT_FOUND quá lâu khi object mới được tạo |

Các TTL trên **chỉ minh họa**, cần đo yêu cầu freshness, tần suất update, hiệu quả hit ratio và tác động khi dữ liệu bị cũ. Nhiều TTL có cùng hạn tuyệt đối gây **cache avalanche** khi hết hạn đồng thời; hãy thêm **jitter** trong một phạm vi an toàn.

### 4.6. Key Hash Tags và giới hạn Cluster

Redis Cluster dùng **16.384 hash slots**. Các keys cần chạy multi-key operation trong cùng một transaction/Lua script thường phải thuộc **cùng slot**. Có thể dùng **hash tag** trong cặp ngoặc nhọn:

~~~redis
# Các key có chung hash tag {cart:42} sẽ băm tới cùng slot.
HSET shop:{cart:42}:items sku-1 2
HSET shop:{cart:42}:meta updatedAt 2026-11-29

# Transaction chỉ trên các keys cùng slot (nếu commands được hỗ trợ):
MULTI
HGETALL shop:{cart:42}:items
HGETALL shop:{cart:42}:meta
EXEC
~~~

Không gom mọi đơn hàng vào tag **{all-orders}** vì sẽ dồn toàn bộ dữ liệu vào **một shard** và vô hiệu hóa lợi ích scale-out. Hash tag nên bám business aggregate nhỏ như **cartId** hoặc **tenantId** đủ phân tán. Proxy mode có một số ngoại lệ cho lệnh nhất định; không áp dụng chúng cho transactions cross-slot khi không có tài liệu đảm bảo.

## 5. Các mô hình cache triển khai với RDS

### 5.1. Cache-aside (lazy loading): lựa chọn mặc định phổ biến

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as Spring Boot
    participant C as Redis/Tair
    participant D as RDS
    U->>A: GET /products/123
    A->>C: GET product:123
    alt Cache hit
      C-->>A: Cached product
    else Cache miss
      C-->>A: nil
      A->>D: SELECT product 123
      D-->>A: Product row
      A->>C: SET product:123 with TTL
    end
    A-->>U: Product response
~~~

**Cách đọc:** Application chủ động kiểm tra cache. Khi miss, đọc RDS và lưu giá trị/TTL. RDS là nguồn dữ liệu gốc; Redis/Tair chỉ tăng tốc. Ưu điểm là dễ triển khai, phù hợp với catalog, product details, configuration và read-mostly APIs.

**Nhược điểm:** First request chậm hơn, có thể có race khi nhiều request cùng miss; cache có thể stale sau khi RDS được update. Cần thiết kế invalidation, không chỉ đặt TTL rồi quên.

### 5.2. Khi ghi dữ liệu: update DB rồi invalidate cache

Một lựa chọn thực tiễn:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as Spring Boot
    participant D as RDS
    participant C as Redis/Tair
    U->>A: PUT /products/123 price=200000
    A->>D: BEGIN; UPDATE; COMMIT
    D-->>A: Committed
    A->>C: DEL product:123
    A-->>U: Success
    Note over A,C: GET tiếp theo miss, tải giá mới từ RDS
~~~

**Delete cache sau DB commit** giảm nguy cơ cache chứa giá trị chưa commit. Tuy nhiên đây **không phải distributed atomic transaction**: nếu ứng dụng crash sau commit nhưng trước DEL, cache cũ còn đến TTL. Cần:

- TTL hợp lý để giới hạn stale window.
- Retry invalidation có giới hạn, idempotent.
- **Outbox/event** khi yêu cầu delivery đáng tin hơn, để xử lý invalidation sau commit.
- Với thông tin rất quan trọng, đọc trực tiếp RDS hoặc version-check.

**Race đặc biệt:** Request A miss và đọc DB giá cũ, request B update DB và DEL cache, rồi A mới SET giá cũ lại. Lúc này TTL vẫn còn và cache stale. Các cách giảm: versioned keys, compare-and-set theo version, read-repair, publish event sau commit và cache fill có kiểm tra version; khi consistency nghiêm ngặt, không dùng cache cho quyết định cuối cùng.

### 5.3. Write-through, write-behind và read-through

| Pattern | Khi đọc | Khi ghi | Ưu điểm | Điểm khó |
| --- | --- | --- | --- | --- |
| **Cache-aside** | App GET cache, miss→DB | App update DB rồi invalidate | Đơn giản, kiểm soát logic | Cache stampede, stale race |
| **Read-through** | Cache/loader tự lấy DB khi miss | Thường app/DB riêng | App code gọn | Cần library/service loader hỗ trợ |
| **Write-through** | Đọc cache | Write qua lớp cache và cập nhật DB đồng bộ theo thiết kế | Đồng bộ hai tầng dễ quản lý hơn | Latency ghi, failure mode và transaction |
| **Write-behind/write-back** | Đọc cache | Ghi cache trước, đẩy DB sau bất đồng bộ | Throughput writes cao | Nguy cơ mất dữ liệu, ordering, retry, consistency |
| **Cache-only** | Đọc/ghi Redis | Không có DB khác | Đơn giản với dữ liệu tạm | Persistence/HA trở nên thiết yếu nếu không tái tạo |

**Redis SET rồi giả định một hệ thống tự ghi xuống RDS** không phải write-through: bạn phải xây/cấu hình worker, queue hoặc data access layer đảm nhiệm thao tác đó. Với đơn hàng và thanh toán, **write-behind không có durable log/transaction** là rủi ro lớn; RDS + outbox/queue thường an toàn hơn.

### 5.4. Local cache L1 và Redis/Tair L2

~~~mermaid
flowchart LR
    A1["Pod A: Caffeine L1"] --> L2["Tair L2"]
    A2["Pod B: Caffeine L1"] --> L2
    L2 --> RDS["RDS"]
    EVENTS["Change event / invalidation"] -.-> A1
    EVENTS -.-> A2
~~~

Hai tầng cache có thể giảm network latency và tải Tair, nhưng làm tăng **nguồn stale**. Cần phân biệt:

- **L1 local:** nhanh nhất nhưng khác nhau giữa Pods, bị mất khi Pod restart.
- **L2 distributed Tair:** chia sẻ giữa Pods nhưng vẫn có TTL/eviction/failover.
- **RDS:** nguồn dữ liệu gốc, có transaction và backup.

Khi update dữ liệu, xóa cache L2 **không tự xóa** mọi L1 nếu không có event/invalidation channel. Pub/Sub chỉ là tín hiệu best effort; nếu Pod offline bỏ lỡ message, TTL/version check phải đảm bảo eventual refresh.

### 5.5. Những sự cố cache kinh điển

| Tình huống | Mô tả | Giải pháp |
| --- | --- | --- |
| **Cache penetration** | Nhiều request hỏi ID không tồn tại, luôn miss và truy DB | Negative caching TTL ngắn, input validation, Bloom filter khi phù hợp |
| **Cache breakdown / stampede** | Một hot key hết hạn, hàng nghìn request cùng đọc DB | Singleflight/key lock, stale-while-revalidate, prewarm |
| **Cache avalanche** | Hàng loạt keys hết hạn cùng lúc hoặc cache outage | TTL jitter, staggered refresh, degrade/rate limit |
| **Hot key** | Một key chịu QPS rất cao, một shard/proxy quá tải | Hotkey analysis, proxy hotkey cache, replica reads, app L1 |
| **Big key** | Một String/Hash/Set có kích thước rất lớn | Chia keys, bounded collections, UNLINK, OSS |
| **Cache pollution** | Cache chứa nhiều dữ liệu hiếm dùng, đẩy hot items | TTL/filter/eviction phù hợp, admission policy |
| **Cache inconsistency** | DB đã update nhưng cache trả bản cũ | Invalidation, version, TTL và read repair |
| **Cache stampede on startup** | Toàn bộ app Pods warm cùng lúc | Giới hạn prewarm, concurrency, batch và jitter |

### 5.6. Singleflight và stale-while-revalidate

Ví dụ sản phẩm bán chạy **product:123** mất cache:

~~~text
Không bảo vệ:
  2.000 requests/giây → 2.000 SQL queries lên RDS

Có singleflight/lock theo key:
  Request đầu tiên lấy quyền refresh → 1 SQL query
  Các requests còn lại chờ ngắn hoặc dùng stale snapshot
  Sau refresh: tất cả đọc cache mới
~~~

Một lock Redis để hạn chế refresh thừa có thể dùng:

~~~redis
SET lock:product:123 "unique-owner-token" NX PX 3000
~~~

**Khi release lock**, không dùng DEL mù vì lock có thể đã hết TTL và được request khác chiếm. Phải **kiểm tra owner token và xóa trong một thao tác nguyên tử** bằng Lua hoặc primitive có semantics phù hợp và version hỗ trợ. **Cache refresh lock không phải distributed transaction bảo vệ tiền/tồn kho.**

Trong một số trường hợp cho phép stale:

- Cache có **soft TTL** (nên refresh) và **hard TTL** (không dùng sau mốc).
- Khi soft TTL qua nhưng hard TTL chưa qua, API trả dữ liệu cũ có đánh dấu, worker refresh async.
- Nếu giá/tồn kho ảnh hưởng giao dịch, endpoint checkout đọc/validate RDS và không dựa vào stale catalog cache.

### 5.7. Negative caching và Bloom filter

Khi request liên tục hỏi **/products/999999999** không tồn tại:

1. Kiểm tra input/schema/authorization trước.
2. Cache **NOT_FOUND** ngắn, phân biệt với null do Redis fail.
3. Với tập ID rất lớn, cân nhắc **Bloom filter** để loại request chắc chắn không tồn tại theo tính chất xác suất; Bloom có thể **false positive**, nhưng nếu cập nhật đúng thì không nên có false negative cho các phần tử đã thêm.
4. Khi tạo sản phẩm mới, invalidation negative cache/bloom update cần được xử lý.

Không dùng Bloom filter duy nhất làm quyết định “user này không có quyền xem order” vì false positives và việc không đồng bộ dữ liệu có thể gây lỗi nghiệp vụ/bảo mật. Authorization phải dựa vào nguồn đáng tin.

## 6. RAM sizing, eviction policies và memory pressure

### 6.1. Dung lượng instance không bằng tổng payload của keys

Với Redis/Tair, memory không chỉ chứa chuỗi giá trị:

- Key names, value encodings, Redis object headers, internal hash tables và allocator overhead.
- TTL metadata, data structures, module-specific state.
- Network connections, buffers, replication/AOF/background tasks và proxy overhead tùy kiến trúc.
- Memory fragmentation, internal cache và temporary allocations.
- Những key chưa dọn/hết hạn, non-cache data nếu dùng chung instance.

Ví dụ dataset **10 triệu products × 300 bytes JSON** có payload khoảng **3 GB decimal**; memory thực có thể lớn hơn vì key names, object overhead, allocator, TTL và fragmentation. Nếu average key size rất nhỏ, overhead **chiếm tỉ lệ lớn**.

**Không chọn instance 3 GB chỉ vì JSON payload cộng lại bằng 3 GB.** Sử dụng benchmark dataset mẫu, đo **used_memory, used_memory_rss, fragmentation, QPS, network bandwidth, hit rate** và headroom. Với Cluster, cần xem **từng shard**, không chỉ tổng GB của cluster.

### 6.2. Khác nhau giữa TTL expiry và eviction

- **Expiry:** Key hết hạn theo thời gian được đặt qua SET EX/PX/EXPIRE; thực hiện bằng kiểm tra khi truy cập và tiến trình dọn nền.
- **Eviction:** Khi memory full, engine chọn key để loại sớm theo **maxmemory-policy**, ngay cả key vẫn chưa hết TTL.

Ví dụ cấu hình **volatile-lru** có thể xóa một sản phẩm với TTL còn 10 phút nếu bộ nhớ chạm giới hạn. Nếu một key **không có TTL**, volatile-lru sẽ không chọn key đó làm ứng viên; khi không còn key eligible, writes có thể trả lỗi out-of-memory.

### 6.3. Bảng eviction policies

| Policy | Tập key có thể bị xóa | Khi phù hợp |
| --- | --- | --- |
| **volatile-lru** | Key có TTL, gần đây ít được dùng | Cache dùng TTL rộng rãi |
| **volatile-lfu** | Key có TTL, tần suất thấp | Workload có key truy cập lặp lại |
| **volatile-ttl** | Key có TTL sắp hết hạn nhất | Business chủ động dùng TTL phân mức quan trọng |
| **volatile-random** | Chọn ngẫu nhiên key có TTL | Phân bố truy cập tương đối đều |
| **allkeys-lru** | Bất kỳ key, theo recency | Cache thuần túy có nhiều key không đặt TTL |
| **allkeys-lfu** | Bất kỳ key, theo frequency | Pareto/hotset ổn định |
| **allkeys-random** | Bất kỳ key, ngẫu nhiên | Dữ liệu ít khác biệt về giá trị |
| **noeviction** | Không xóa để nhường chỗ | State cần phát hiện write failure thay vì silently lose |

Theo tài liệu Tair **2026**, default với **Redis Open-Source Edition và Tair DRAM-based** là **volatile-lru**; với **Tair persistent memory** mặc định **noeviction**; **ESSD/SSD-based series không hỗ trợ key eviction** theo bảng sản phẩm. Vì vậy **không copy** cấu hình allkeys-lru sang mọi storage series.

Thực tế Redis LRU/LFU dùng thuật toán **xấp xỉ/sampling**, không phải phép đo lý tưởng tuyệt đối. Lựa chọn policy là quyết định nghiệp vụ:

- **Cache thuần có thể xây lại:** allkeys-lru hoặc allkeys-lfu thường dễ chấp nhận.
- **Session/state cần TTL:** volatile-* nếu xác định rõ rủi ro mất state sớm.
- **State không thể mất:** không dựa vào RAM cache với eviction, dùng durable datastore và backup.
- **Mixed cache + critical keys:** tránh đặt chúng chung instance, vì eviction policy toàn instance không phân biệt độ quan trọng nghiệp vụ tinh vi.

### 6.4. Các lệnh quan sát memory trên LAB

~~~redis
INFO memory
INFO stats
INFO keyspace
MEMORY STATS
TTL lab:product:123
TYPE lab:product:123
STRLEN lab:product:123
HLEN lab:cart:42
ZCARD lab:leaderboard:daily
~~~

Kết quả phụ thuộc supported commands của edition/proxy mode. **Không dùng KEYS * trên production**, vì duyệt toàn bộ keyspace theo cách blocking hoặc ảnh hưởng latency. Để quét có giới hạn dùng **SCAN** với COUNT phù hợp, phân trang và backoff; SCAN không cung cấp snapshot nhất quán khi keys đang thay đổi.

**MEMORY USAGE** có thể tốn tài nguyên với key lớn/phức tạp; chỉ chạy trên key cụ thể đã được xác định, kiểm tra giới hạn sản phẩm và thời gian thích hợp. Dùng **CloudDBA Top Key Statistics/Offline Key Analysis** cho điều tra thường nhật thay vì tự chạy full scan vào giờ cao điểm.

### 6.5. Big keys và hot keys: hai vấn đề khác nhau

**Big key** là key chiếm nhiều memory hoặc có rất nhiều fields/elements (ví dụ một hash chứa 5 triệu fields). **Hot key** là key có tần suất truy cập quá cao. Một key nhỏ có thể hot; một key lớn ít được dùng có thể gây blocking chỉ khi bị đọc/xóa.

| Loại | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| **Big String/JSON** | Response vài MB, network/latency cao | Split fields, nén hợp lý, lưu payload lớn trên OSS |
| **Big Hash/Set/ZSET** | HLEN/SCARD/ZCARD tăng quá lớn | Shard theo user/time/category, bounded collections |
| **Hot product key** | QPS một key vượt nhiều ngàn, 1 shard CPU cao | L1 cache, proxy hotkey cache, replication read scaling |
| **Skewed cluster shard** | Một shard full memory còn shard khác trống | Thiết kế hash tag/key distribution, reshard |
| **Delete big key** | DEL gây chậm, latency spikes | UNLINK nếu supported, chia dữ liệu rồi cleanup |

**Ngưỡng hotkey 5.000 QPS** xuất hiện trong Top Key Statistics 2026 ở phiên bản tương thích; đây là **tiêu chí công cụ**, không có nghĩa một key 4.000 QPS luôn an toàn. Tùy payload, lệnh, CPU và bandwidth, vấn đề có thể xảy ra ở ngưỡng thấp hơn nhiều.

### 6.6. Một shard full trước khi cluster full

~~~text
Tổng cluster memory: 64 GB, 4 shards × 16 GB
Shard A: 15.8 GB (gần đầy)
Shard B:  4.0 GB
Shard C:  5.0 GB
Shard D:  4.5 GB

Tổng sử dụng = 29.3 GB / 64 GB ~ 46%
Nhưng Shard A vẫn có thể bắt đầu eviction/write OOM.
~~~

Nếu hash tag cố định hoặc một tenant có key rất lớn, tăng tổng memory mà không giải quyết skew có thể không hiệu quả. Theo dõi **per-shard memory, CPU, QPS, key count, traffic**, phân tích key distribution rồi mới reshard/resize. Với direct mode, client phải xử lý MOVED/ASK và refresh topology khi resharding.

## 7. High Availability, replication và giới hạn consistency

### 7.1. Standard HA và cluster HA

Tair/Redis Open-Source Edition managed hỗ trợ **master-replica failover** theo architecture/instance type. HA controller theo dõi health của master, khi lỗi có thể promote replica thành master mới, cập nhật routing/proxy để ứng dụng reconnect.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant EP as Tair endpoint / Proxy
    participant P as Master cũ
    participant S as Replica
    participant HA as HA system
    A->>EP: GET product:123
    EP->>P: Route request
    P-->>EP: Value
    Note over P: Node failure
    HA->>S: Promote replica to master
    HA-->>EP: Update routing
    Note over A: Existing sockets may disconnect/time out
    A->>EP: Reconnect + retry GET
    EP->>S: Route to new master
    S-->>A: Value or cache miss depending on replication state
~~~

Theo architecture docs, một số standard/cluster HA switchovers được mô tả **hoàn thành trong khoảng 30 giây**. Đó là **mốc trong tài liệu**, không phải SLA ứng dụng hay bảo đảm mọi failover đều đúng 30 giây. Client reconnect, DNS/proxy routing, retry, pending commands và downstream có thể kéo dài gián đoạn nhìn từ API.

### 7.2. Primary–replica replication có thể lag

Replication thường **bất đồng bộ** với Redis Open-Source Edition; updates có thể chưa đến replica khi master hỏng. Một số Tair DRAM configurations hỗ trợ **semi-synchronous replication**, nhưng **không suy rằng mọi edition/storage/Region đều RPO=0**. Xem tài liệu durability/recovery cho đúng series.

Ví dụ:

~~~text
12:00:00  App SET session:42 = active, primary ACK
12:00:01  Primary lỗi trước khi update đến replica
12:00:15  Replica được promote
12:00:16  GET session:42 → cache miss
~~~

Nếu session được lưu duy nhất trong Redis và không có DB để khôi phục, người dùng có thể bị logout. Nếu key là **cache sản phẩm** còn RDS là nguồn, ứng dụng có thể tải lại và tiếp tục chạy. **Phân loại key theo khả năng mất dữ liệu** trước khi chọn HA/persistence.

### 7.3. Single-zone vs multi-zone HA

| Topology | Master | Replica | Bảo vệ tốt hơn khỏi |
| --- | --- | --- | --- |
| **Single-zone HA** | AZ A | AZ A | Host/node failure |
| **Multi-zone HA** | AZ A | AZ B cùng Region | Host và một AZ failure |
| **Multi-region DR** | Region A | Region B | Region outage theo cơ chế DR riêng |

Đặt cache ở **multi-zone** có thể cải thiện availability, nhưng nếu chỉ có một ACK node ở AZ A thì API vẫn có single point of failure. HA phải xuyên suốt **ALB, ECS/ACK, RDS, OSS, Redis/Tair, network**.

Tài liệu Tair DR nêu **automatic backups thường lưu cùng Region**, nên backup trong Region A không tự đảm bảo khả dụng khi cả Region A không thể truy cập. Với yêu cầu cross-region cần Global Distributed Cache, DTS hoặc phương án DR được hỗ trợ và kiểm thử **cutover/failback**.

### 7.4. Cross-region Global Distributed Cache và DTS

**Global Distributed Cache (GDC)** của Alibaba Cloud Tair cho một số cấu hình multi-region có các child instances và đồng bộ dữ liệu qua kênh riêng; tùy sản phẩm/topology có thể hỗ trợ các kịch bản địa lý/phân tải. **Data Transmission Service (DTS)** là một lựa chọn khác để sync/migrate dữ liệu theo tính năng/giới hạn hiện hành.

Không hiểu **cross-region sync** là transaction đa Region luôn mạnh nhất quán. Nếu cả Region A và B đều có writer, phải xác định **conflict resolution, lag, routing, failover policy và split-brain fencing** theo sản phẩm. Đừng cấu hình hai Redis caches cùng key nhận ghi độc lập rồi giả định dữ liệu sẽ tự được hợp nhất.

### 7.5. Định nghĩa RTO, RPO cho cache

- **RTO:** thời gian tối đa chấp nhận cache hoặc toàn bộ API quay lại trạng thái phục vụ.
- **RPO:** thời điểm dữ liệu mất mát gần nhất có thể chấp nhận khi node/Region lỗi.

Với **cache thuần**, có thể chấp nhận RPO gần như “mất tất cả cache” nếu có khả năng rebuild an toàn từ RDS mà không gây quá tải. Với **session, queue, token state, counters và locks**, mất dữ liệu/nhân đôi event có tác động khác. Cần ghi mục tiêu theo từng keyspace, không lấy một con số RPO áp dụng cho mọi key.

### 7.6. Failover không đảm bảo lệnh đang chạy có kết quả rõ ràng

Khi ứng dụng gửi **INCR**, connection reset trước khi nhận response, lệnh có thể **đã áp dụng** tại master cũ hoặc chưa. Retry INCR mù có thể tăng counter hai lần. Với **SET cache** có thể chấp nhận overwrite theo cùng value; với token consumption/quota/payment state phải dùng idempotency token, unique operation ID hoặc transaction ở RDS.

**Phân loại retry:**

| Lệnh/tác vụ | Retry sau connection failure? | Lý do |
| --- | --- | --- |
| GET | Thường có, với deadline/backoff | Idempotent read, chấp nhận có thể stale/miss |
| SET key cùng value và TTL | Có thể nếu business cho phép | Gần idempotent, TTL được làm mới |
| DEL key cache thuần | Thường có, nếu key đúng scope | Idempotent invalidation |
| INCR/LPUSH/XADD | Không retry mù | Có thể tạo double increment/event |
| Distributed lock acquire | Phải có owner token và deadline | Retry có thể thay ownership assumption |
| Giao dịch nhiều keys | Cần check outcome/constraints | Cross-slot/failover và partial logic |

Trong thiết kế sản phẩm, ưu tiên **idempotency ở RDS/queue** khi side effect thật sự quan trọng. Redis/Tair được dùng để tăng tốc hoặc hỗ trợ coordination theo phạm vi của nó.

## 8. Persistence, backup và phục hồi dữ liệu

### 8.1. RDB, AOF và Tair-Binlog khác nhau

| Cơ chế | Cách ghi | Được gì | Không thay thế |
| --- | --- | --- | --- |
| **RDB snapshot** | Chụp snapshot định kỳ | Bản khôi phục theo mốc, dữ liệu có thể tải/restore | Những updates sau snapshot |
| **AOF (Append Only File)** | Ghi log commands thay đổi, fsync theo policy | Phục hồi gần hơn thời điểm sự cố | Không bảo đảm 0 mất dữ liệu khi crash nghiêm trọng |
| **Tair-Binlog** | Tair DRAM enhanced incremental archive với timestamp | PITR của một số enterprise instances | Không áp dụng mọi edition |
| **PMEM command-level persistence** | Ghi bền vững qua persistent memory | Giảm mất data do mất nguồn RAM/host | DR whole Region và backup/consistency nghiệp vụ |
| **Replica HA** | Đồng bộ master→replica | Nhanh phục vụ khi node lỗi | Khôi phục dữ liệu xóa nhầm |

Theo Tair Backup Overview 2026, **RDB automatic backup mặc định mỗi ngày một lần** và **AOF mặc định everysec** trong các instance hỗ trợ. Nếu tắt AOF, dữ liệu ghi sau backup gần nhất có thể không recover trong một số lỗi cực đoan. **Tair-Binlog/PITR** được mô tả cho **Tair Enterprise DRAM-based** theo điều kiện tính năng; không áp dụng cho Redis Open-Source Edition chỉ vì cùng dùng protocol Redis.

### 8.2. Không coi bản replica là bản backup lịch sử

Nếu ứng dụng chạy:

~~~redis
DEL lab:critical:session:42
~~~

thì delete hợp lệ cũng có thể được replicate tới standby. Muốn phục hồi trước thời điểm xóa nhầm cần **backup/snapshot/PITR** còn retention, chứ không đơn giản promote replica và mong key quay lại.

Các bước an toàn:

1. Phát hiện lỗi và ngừng job đang xóa nhầm.
2. Xác định thời điểm sự cố, keyspace/nhóm keys bị ảnh hưởng.
3. Xem backup retention/PITR support.
4. Restore vào **instance mới** hoặc dùng workflow restore phù hợp; kiểm chứng trước khi cutover.
5. Chỉ khôi phục key cần thiết, tránh ghi đè những thay đổi hợp lệ sau lỗi.
6. Test kết nối, TTL, serializer, account/ACL, scripts và application behavior.

### 8.3. Backup retention và cost

Automatic backups có retention/giới hạn theo loại instance. Tài liệu 2026 nêu một số automatic RDB backups được giữ **7 ngày** theo chính sách mặc định; phải kiểm tra khả năng chỉnh retention ở instance thực. Tài liệu cũng giới hạn manual backups và thao tác xóa/retention khác nhau giữa classic và cloud-native.

**Không dựa vào bản backup mặc định của cùng Region để cam kết DR toàn Region.** Nếu cache chứa state kinh doanh không tái tạo được, hãy thiết kế storage/persistence/DR phù hợp và thử phục hồi hoàn chỉnh.

### 8.4. Thuật toán chống cache avalanche sau mất cache

Khi cluster/cache reboot hoặc restore, rất nhiều keys có thể mất, dẫn tới RDS chịu áp lực lớn. Runbook:

1. Kích hoạt **rate limit** tại API.
2. Giảm số cache misses được phép truy RDS đồng thời (singleflight/semaphore).
3. Prewarm **một tập hot keys có chọn lọc**, không quét cả RDS bằng hàng nghìn workers.
4. TTL jitter để tránh hết hạn đồng loạt.
5. Cho phép trả stale data ở các endpoint đọc không quan trọng (nếu đã thiết kế).
6. Theo dõi RDS CPU/connections, cache hit ratio và request error rate.
7. Dừng prewarm nếu gây áp lực database; cache ổn định mới tăng traffic.

## 9. Tạo instance và kết nối an toàn từ ECS/ACK

### 9.1. Quy trình lựa chọn tài nguyên

Trong **Tair (Redis OSS-compatible) Console → Instances → Create Instance** (tên menu có thể đổi):

1. Chọn **Region** gần các API services và RDS. Cùng Region thường giảm latency và phí mạng so với đọc cache liên Region.
2. Chọn edition: Redis Open-Source Edition hoặc Tair Enterprise.
3. Chọn storage series nếu Enterprise: DRAM, persistent memory hoặc ESSD/SSD theo nhu cầu.
4. Chọn architecture: **Standard**, **Cluster**, hoặc **Read/write splitting** theo tỉ lệ đọc/ghi.
5. Chọn deployment **cloud-native** khi tính năng đang cần được hỗ trợ; xác minh khả năng chọn proxy/direct connection lúc tạo.
6. Chọn **multi-zone** nếu yêu cầu chịu lỗi AZ; xác minh Region/AZ hỗ trợ.
7. Chọn instance memory, shard count, replicas/read replicas và bandwidth/QPS limits.
8. Chọn **VPC + vSwitch**, private endpoint, instance account/password/TLS.
9. Gắn resource group/tags, backup policy, monitoring và budget.
10. Review giá và policy; chỉ tạo trên môi trường **được cấp quyền**.

**Không mở public endpoint** chỉ vì chạy redis-cli trên laptop cho nhanh. Với developer access có thể dùng jump host/Bastionhost/VPN được cấp quyền thay vì đưa Redis ra Internet.

### 9.2. VPC endpoint, whitelist và account authentication

Một đường kết nối thường gặp:

~~~mermaid
flowchart LR
    APP["ECS / ACK Pod in VPC"] --> SG["Security group / network policy"]
    SG --> VPC["VPC private path"]
    VPC --> EP["Tair internal endpoint :6379"]
    EP --> ACL["Instance IP whitelist + account auth"]
    ACL --> NODE["Redis/Tair master or proxy"]
~~~

Trước khi kết nối:

- Kiểm tra **VPC của ECS/ACK** và instance Tair trùng hoặc có route hợp lệ (CEN/VPN theo điều kiện sản phẩm).
- Xác định **source IP** thật của ECS/Pod/NAT, tránh whitelist sai CIDR.
- Cấu hình **Tair IP whitelist** cho đúng IP/CIDR hoặc security group được hỗ trợ.
- Dùng username/password có phân quyền, không dùng tài khoản quản trị cho mọi microservice.
- Kiểm tra port/TLS và DNS resolution trong môi trường runtime.

**Điểm bảo mật cần biết:** Tài liệu Tair 2026 nêu khi bật **password-free access trong VPC**, có những chế độ mà clients trong cùng VPC vẫn kết nối dù không khớp whitelist, trừ khi bật cấu hình **#no_loose_check-whitelist-always**. Vì vậy **không coi VPC password-free là không rủi ro**, và phải thử effective access controls. Với production có nhiều ứng dụng/team, ưu tiên password/ACL và whitelist nghiêm ngặt.

### 9.3. Ba cách xác thực

| Cách | Phù hợp | Lưu ý |
| --- | --- | --- |
| **Password-only** | Tương thích Redis clients đơn giản | Một shared password khó phân tách quyền/audit |
| **Username + password** | **Khuyến nghị cho production** nếu version hỗ trợ | Tạo account/permission theo role |
| **Password-free VPC** | Chỉ môi trường được quản trị rất chặt | Có thể bỏ qua whitelist theo chế độ, rủi ro lateral movement |

Khi cấp account, dùng least privilege: API chỉ GET/SET trên tập cache cần thiết, reporting chỉ đọc, không cho EVAL/CONFIG/FLUSHALL nếu không cần. Tair managed có những **command restrictions**; xem danh sách hỗ trợ theo edition/engine version.

### 9.4. Mã hóa TLS khi kết nối

Alibaba Cloud hỗ trợ **TLS encrypted connections** trên các cấu hình Tair/Redis tương thích. Khi bật TLS:

1. Bật **TLS** tại console cho instance đúng loại/Region.
2. Tải CA certificate từ console, lưu an toàn trong hệ thống quản lý chứng chỉ.
3. Cấu hình Lettuce/Jedis dùng TLS và **xác minh chứng chỉ/hostname**.
4. Ghi nhận certificate rotation/renewal và chính sách bảo trì.
5. Test kết nối/throughput; TLS có overhead CPU/network.

Đừng dùng cấu hình “trust all certificates” hoặc tắt hostname verification khi gặp SSLHandshakeException; cần xử lý CA chain/TLS endpoint. Chỉ private VPC **không tự bảo đảm** nội dung traffic đang được mã hóa end-to-end.

### 9.5. Kết nối bằng redis-cli cho LAB

~~~bash
# Tên endpoint là ví dụ, phải thay bằng endpoint trong console.
REDIS_HOST="r-example.redis.rds.aliyuncs.com"

# Kiểm tra TCP, không cần password.
nc -vz "$REDIS_HOST" 6379

# Sau khi thiết lập REDISCLI_AUTH trong terminal an toàn:
redis-cli -h "$REDIS_HOST" -p 6379 --user shop_cache PING

# Khi TLS được bật, thêm --tls và đường dẫn CA do console cung cấp:
redis-cli --tls --cacert ./Tair-CA-Chain.pem \
  -h "$REDIS_HOST" -p 6379 --user shop_cache PING
~~~

**REDISCLI_AUTH** phải được nạp từ secret manager/terminal session an toàn, không ghi literal password trong ví dụ. Lệnh **redis-cli -a password** hoặc URL chứa password có thể lộ qua process list/shell history. Tên file CA chỉ minh họa, lấy tên thực từ console.

Các lệnh kết nối có thể thất bại dù PING TCP thành công nếu sai **ACL username/password, TLS mode, instance whitelist hoặc Redis Cluster client mode**. Cần phân biệt network failure, auth failure và command restricted.

### 9.6. Cách ACK Pod truy cập Tair

Trong ACK, Pod có thể dùng **Terway** (Pod ENI/private IP) hoặc **Flannel** (network topology khác). Tùy CNI/NAT, Tair nhìn thấy **IP của Pod, node hoặc SNAT source IP**. Đừng tự thêm toàn bộ **10.0.0.0/8** vào whitelist chỉ vì không chắc nguồn.

Nên:

- Xác định nguồn kết nối thực bằng network diagnostics và Tair connection monitoring.
- Phân quyền Redis credential bằng Kubernetes Secret hoặc secret manager tích hợp; không hardcode vào ConfigMap/Git.
- Giới hạn Pod egress qua NetworkPolicy/SG khi CNI hỗ trợ.
- Cấu hình DNS/network timeouts và pool theo replicas/instance connections limit.
- Áp dụng namespace/service-account RBAC, không dùng Kubernetes admin credential cho ứng dụng.

## 10. Spring Boot + Spring Data Redis: ví dụ cấu hình cache-aside

### 10.1. Dependency và application configuration

Với **Spring Boot 3.x**, thường thêm dependency **spring-boot-starter-data-redis** (Lettuce mặc định) và **spring-boot-starter-cache** nếu muốn dùng Spring Cache annotations. Đảm bảo Redis driver phù hợp với TLS, ACL và **direct cluster mode** nếu đã chọn.

~~~xml
<!-- Fragment pom.xml, version quản lý bởi Spring Boot dependency management. -->
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-cache</artifactId>
  </dependency>
</dependencies>
~~~

~~~yaml
# application.yml minh họa cho Standard/Proxy endpoint.
# Cấp password qua biến môi trường SPRING_DATA_REDIS_PASSWORD
# hoặc Secret Manager; không commit password vào repository.
spring:
  data:
    redis:
      host: r-example.redis.rds.aliyuncs.com
      port: 6379
      username: shop_cache
      timeout: 2s
      connect-timeout: 1s
      lettuce:
        pool:
          enabled: true
          max-active: 32
          max-idle: 8
          min-idle: 2
          max-wait: 200ms
  cache:
    type: redis
~~~

**Các thông số pool chỉ là ví dụ lab**. Tổng kết nối tiềm năng = số replicas × max-active + các clients khác. Với 30 ACK Pods × 32 = **960 connections** chỉ từ API; cần so với connection quota thực tế của instance/proxy. Lettuce chia sẻ connection theo thiết kế; pool chỉ có lợi cho một số thao tác/driver, không mặc định cần pool lớn.

Khi bật TLS, phải cấu hình thêm **spring.data.redis.ssl.enabled** theo Spring Boot version và trust store/CA; không chỉ thêm URI **rediss://** rồi bỏ qua xác minh certificate. Nếu dùng direct cluster, cấu hình **spring.data.redis.cluster.nodes** với các seed nodes phù hợp và cluster-aware Lettuce; không kết nối direct cluster endpoint như một single-node host rồi bỏ qua MOVED/ASK.

### 10.2. Cấu hình cache manager và TTL riêng từng cache

~~~java
// Mẫu Java Spring Boot 3.x minh họa; rà soát serializer theo DTO thực.
@Configuration
@EnableCaching
public class RedisCacheConfigurationClass {
    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration common =
            RedisCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues()
                .entryTtl(Duration.ofMinutes(5));

        return RedisCacheManager.builder(factory)
            .cacheDefaults(common)
            .withInitialCacheConfigurations(Map.of(
                "products", common.entryTtl(Duration.ofMinutes(10)),
                "prices", common.entryTtl(Duration.ofSeconds(30))))
            .build();
    }
}
~~~

Trong source thật cần imports/classes tương ứng. **Serializer mặc định** của Spring Cache có thể không phù hợp để đọc dữ liệu ngoài dự án hoặc cho phép thay đổi class tùy ý. Chọn **JSON serializer có danh sách kiểu dữ liệu được phép** và schema/version rõ ràng; tránh sử dụng Java native deserialization của dữ liệu không tin cậy.

### 10.3. Đọc sản phẩm với @Cacheable

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#productId",
               unless = "#result == null")
    public ProductDto findProduct(Long productId) {
        return repository.findById(productId)
            .map(ProductDto::fromEntity)
            .orElse(null);
    }
}
~~~

Ở đây Spring Cache tự kiểm tra Redis key **products::<productId>** theo prefix mặc định; miss thì gọi repository, rồi cache kết quả. **Self-invocation** (method cùng class gọi nhau không đi qua Spring proxy) có thể bỏ qua annotation, nên test qua bean/service đúng cách.

**Đọc giá/checkout:** Nếu business yêu cầu giá chính xác ở thời điểm thanh toán, **không chỉ dựa trên ProductDto từ @Cacheable**. Luồng checkout phải xác minh giá/stock và cập nhật RDS transaction, bảo vệ với constraints/locking phù hợp.

### 10.4. Invalidate cache sau commit

Các mẫu hay gặp là **@CacheEvict** hoặc xóa key qua RedisTemplate. Với @Transactional, cần kiểm tra **thứ tự advice** và thời điểm eviction, vì xóa trước khi DB COMMIT có thể tạo race cache cũ. Một cách rõ ràng là **afterCommit callback**:

~~~java
// Pseudocode gần Java thật: method gọi bên trong transaction Spring.
@Transactional
public void updateProductPrice(Long productId, BigDecimal price) {
    Product product = repository.findById(productId).orElseThrow();
    product.setPrice(price);
    repository.save(product);

    TransactionSynchronizationManager.registerSynchronization(
        new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                redisTemplate.delete("products::" + productId);
            }
        }
    );
}
~~~

**Điều kiện:** Có transaction đồng bộ Spring đang hoạt động và prefix key khớp đúng cache manager. Đoạn này chỉ là **mẫu minh họa**, cần imports, dependency injection và exception handling. Nó **không bảo đảm atomicity DB+Redis**: app crash giữa COMMIT và afterCommit sẽ bỏ lỡ invalidation. Nếu mục tiêu correctness cao, dùng **transactional outbox + worker/event consumer** để retry invalidation theo key/version, đồng thời TTL là lớp an toàn cuối cùng.

### 10.5. Cache stampede trong Spring Boot

Spring Cache hỗ trợ **sync=true** ở một số cache managers cho một cache load **trong một process** tùy provider. Tuy nhiên **không giả định** nó tạo singleflight xuyên tất cả ACK Pods. Để tránh 100 Pods cùng đọc RDS khi một hot key miss:

- Dùng distributed singleflight có TTL, owner token và timeout hợp lý.
- Có cơ chế fallback khi lock holder fail; không chờ vô hạn.
- Cân nhắc **stale-while-revalidate** cho danh mục ít critical.
- Thêm jitter cho TTL và prewarm các keys hot trước chiến dịch.
- Đặt semaphore/rate-limit để bảo vệ RDS ngay cả khi Redis không khả dụng.

### 10.6. Fallback khi Tair bị timeout

Tình huống:

~~~text
GET /products/123
  Redis GET timeout 200 ms
  → fallback SELECT từ RDS
  → API trả product nếu DB còn healthy
~~~

**Fallback chỉ hữu ích khi có giới hạn đồng thời.** Nếu cả triệu request cùng fallback khi cache down, RDS có thể chết theo. Sử dụng circuit breaker, bulkhead/semaphore, degraded response và rate limit. Với request checkout, fallback phải đi qua RDS transaction/authorization, không trả thành công dựa trên snapshot cũ.

Một ứng dụng nên định nghĩa:

- Cache timeout nhỏ phù hợp latency budget (ví dụ 100–300 ms trong lab, không phải default).
- DB timeout/ngưỡng kết nối.
- Số cache-miss fallback concurrent tối đa.
- Chế độ degrade: trả stale catalog hoặc thông báo tạm thời, **không bán vượt tồn kho**.
- Metrics phân biệt cache unavailable, cache miss hợp lệ, serialization errors và RDS failure.

## 11. Atomic counters, locks, sessions và rate limiting

### 11.1. INCR atomic nhưng workflow có thể không atomic

Redis/Tair **INCR** trên một key đơn lẻ thường nguyên tử trong phạm vi node/shard. Tuy nhiên tổ hợp **INCR + EXPIRE + external RDS write** không là một transaction thống nhất. Khi cần rate limit chính xác hơn:

~~~lua
-- Lua script lab: đếm request trong một cửa sổ TTL cố định.
local current = redis.call('INCR', KEYS[1])
if current == 1 then
  redis.call('PEXPIRE', KEYS[1], tonumber(ARGV[1]))
end
return current
~~~

Kịch bản gọi script với **một key** tương thích cluster slot. Cần giới hạn script execution time và xác minh khả năng EVAL/EVALSHA theo edition, proxy/direct mode và version. Rate limiting phân tán cần xử lý network partitions, retries và clock semantics; một script không tự giải quyết mọi tình huống quota theo user.

### 11.2. Distributed lock: dùng đúng phạm vi

Để ngăn một job refresh cache cùng lúc:

~~~redis
SET lab:refresh-lock:product-123 "random-owner-token" NX PX 5000
~~~

Luồng an toàn hơn:

1. **Lấy lock** với owner token duy nhất và TTL.
2. Chỉ holder mới refresh hoặc cập nhật output tạm.
3. **Release atomically** nếu token còn khớp; không DEL mù.
4. Xử lý hết lease TTL khi holder đang làm việc; có timeout/retry/backoff.
5. Các yêu cầu không lấy được lock dùng stale value hoặc chờ giới hạn.

**Không dùng Redis lock như bảo đảm duy nhất cho thao tác chuyển tiền/hạn chế tồn kho**: failover, clock, paused process, lease expiration có thể cho phép hai tác nhân tin rằng cùng giữ lock. Với correctness thật cần **fencing token**, DB unique constraint/transaction hoặc hệ thống điều phối có ngữ nghĩa phù hợp.

### 11.3. Session cache và bảo mật

Tair có thể dùng làm Spring Session store, nhưng cần:

- Session TTL phù hợp login policy, refresh và logout invalidation.
- Cookies **HttpOnly, Secure, SameSite** theo ứng dụng.
- Tránh lưu password/token bí mật dạng plain text; có chính sách mã hóa/tokenization.
- Phân tách prod/dev, account/ACL theo ứng dụng.
- Plan HA/lost session khi failover; nếu session không thể mất thì cân nhắc data store durability hơn.

Với JWT stateless, Tair có thể chứa **revocation list** hoặc session metadata; phải đảm bảo TTL đến expiry và hành vi khi cache down không mở đường xác thực trái phép.

### 11.4. Pub/Sub và Stream không thay durable event bus tự động

| Cơ chế | Khi thích hợp | Giới hạn |
| --- | --- | --- |
| **Redis Pub/Sub** | Thông báo realtime cho subscribers đang online | Không lưu message cho offline subscribers |
| **Redis Stream** | Event stream/consumer groups quy mô vừa | Retention, pending entries, replay và cluster hot key |
| **SMQ/RocketMQ/EventBridge** | Event workflow, retries, DLQ và tích hợp đa dịch vụ | Cấu hình riêng, phí và delivery semantics |
| **RDS Outbox + Queue** | Side effect giao dịch cần tái thử | Cần worker, cleanup và observability |

Không dùng Pub/Sub làm **nguồn duy nhất** cho thanh toán hay đơn hàng vì messages có thể bị mất khi consumer disconnect. Với Stream, phải có chiến lược **XACK**, đọc pending và trimming; stream trong một key rất lớn có thể thành **hot/big key**.

## 12. Monitoring, performance tuning và capacity planning

### 12.1. Quan sát cả ứng dụng, Tair và RDS

~~~mermaid
flowchart LR
    API["Spring Boot metrics"] --> DASH["Dashboard + alerts"]
    TAIR["Tair CloudDBA / CloudMonitor"] --> DASH
    RDS["RDS performance metrics"] --> DASH
    DASH --> RUN["Incident runbook"]
~~~

Nếu **cache hit rate tăng** nhưng p99 latency vẫn chậm, có thể hot key, command lớn, serializer, network, pool hoặc GC. Nếu **cache hit rate giảm** cùng lúc RDS CPU tăng, cache eviction/expiration hoặc mất kết nối có thể gây tải trực tiếp lên database.

| Metric | Nguồn/ý nghĩa | Khi cảnh báo |
| --- | --- | --- |
| **Cache hit/miss count và ratio** | Spring Cache/ứng dụng, Redis INFO stats | Miss tăng đột biến, chênh theo endpoint |
| **Redis QPS/ops/s** | CloudDBA Performance Trends/CloudMonitor | Cao bất thường theo shard |
| **Command latency p95/p99** | Tair proxy metrics/client tracing | Vượt latency budget dù CPU chưa cao |
| **CPU utilization** | Tair instance/node/proxy | Gần quota hoặc load skew |
| **Memory usage/fragmentation** | Per-node memory, INFO memory | Chạm ngưỡng, OOM/eviction |
| **Evicted keys / expired keys** | INFO stats/console | Eviction tăng sớm, TTL không hợp lý |
| **Connected clients / new connections** | Proxy vs data-node monitoring | Connection leak/storm |
| **Inbound/outbound bandwidth** | CloudMonitor/Tair | Hot large payloads hoặc saturation |
| **Big/hot key analysis** | CloudDBA Top Key / DAS | Một key chiếm nhiều RAM/QPS |
| **Cluster slot/skew** | Per-shard metrics, key distribution | Một shard full CPU/memory |
| **Read replica lag** | Read/write splitting metrics | Stale reads vượt yêu cầu |
| **Failover events** | Console, ActionTrail/instance events | Lỗi kết nối sau role switch |
| **RDS QPS/CPU/connections** | RDS monitoring | Cache stampede đẩy DB bão hòa |
| **HTTP p95/5xx** | ALB/SLS/APM | Khách hàng chịu ảnh hưởng |
| **App fallback count** | Circuit breaker metrics | Redis down gây pressure lên DB |

**Không đánh giá chỉ bằng QPS tuyệt đối.** Tài liệu Tair 2026 cho biết cloud-native cluster có thể không hiển thị “QPS utilization rate” do không có một trần QPS cố định; CPU, memory, bandwidth, latency và per-shard skew phản ánh giới hạn tốt hơn.

### 12.2. CloudDBA Performance Trends và Top Key

Trong **Tair/Redis Console → Instances → chọn instance → Performance Monitoring** hoặc **CloudDBA → Performance Trends / Top Key Statistics**:

1. Chọn đúng Region, instance và time range.
2. So sánh CPU, memory, connections, QPS, response latency và bandwidth.
3. Với Cluster, xem **per-shard** thay vì chỉ tổng.
4. Với proxy mode, xem **proxy-node connections**; data-node connections có thể hiển thị thấp vì được proxy dùng lại.
5. Xem **Top Key Statistics** để tìm big/hot keys, phân biệt hot QPS và traffic bytes.
6. Đối chiếu cùng khoảng thời gian với Spring Boot metrics và RDS CPU.

Top Key Statistics chủ yếu quan sát các key **đã được client truy cập**, không phải full inventory. Sau HA switchover/restart, thống kê có thể được làm mới. Nếu cần offline full key analysis, kiểm tra tính năng/edition và chi phí/tác động; đừng mong kết quả online luôn chứa mọi key.

### 12.3. Hit rate đo thế nào?

Đặt:

\[
H = \text{số cache hits},\quad M = \text{số cache misses}.
\]

Khi \(H+M>0\):

\[
\text{Hit ratio} = \frac{H}{H+M} \times 100\%.
\]

Ví dụ: **9.000 hits, 1.000 misses** → **90% hit rate**. Nhưng hit ratio 90% không tự bảo đảm chi phí RDS thấp nếu 10% misses là các truy vấn nặng hoặc thiếu index. Nên quan sát **DB queries avoided**, bytes/latency per key và số cache misses theo endpoint.

Ngoài ra, từ **Redis INFO keyspace_hits/keyspace_misses** có thể đo hiệu quả toàn instance, nhưng nó không phân biệt workload/proxy cache L1 theo từng app. Với shared instance, dùng metrics ở ứng dụng để đánh giá thật.

### 12.4. Little's Law cho số kết nối/requests

Giả sử **50.000 Redis commands/s**, average end-to-end command time **2 milliseconds**, số commands in-flight xấp xỉ:

\[
C \approx 50{,}000 \times 0.002 = 100.
\]

Đây là **average concurrent commands**, không phải số TCP connections bắt buộc. Redis client có pipelining/multiplexing; một connection có thể phục vụ nhiều in-flight operations theo driver. Sizing client pools phải dựa trên **driver concurrency model, blocking commands, pipeline, connection limits và workload**, không lấy C rồi yêu cầu mỗi command một socket.

### 12.5. Pipeline và batch operations

**Pipelining** gửi nhiều Redis commands liên tiếp trước khi đọc responses, giúp giảm round trips. Phù hợp với batch read/write độc lập:

~~~text
Không pipeline:
  SET key1 → RTT
  SET key2 → RTT
  SET key3 → RTT

Có pipeline:
  SET key1
  SET key2
  SET key3
  → Đọc 3 responses theo thứ tự
~~~

Nhưng pipeline **không phải transaction**. Nếu một command thất bại, commands khác có thể đã thành công. Batch quá lớn giữ nhiều responses trong memory, tăng latency head-of-line và cản trở traffic khác. Với Cluster, batch/transaction phải xử lý slot-routing và restrictions.

### 12.6. Sizing dung lượng và headroom

Một cách dự toán:

\[
\text{Memory required}
\approx \text{estimated dataset}
\times \text{overhead factor}
\times (1+\text{headroom ratio}).
\]

Ví dụ **10 GB dataset đã đo**, overhead factor **1.3**, headroom **30%**:

\[
10 \times 1.3 \times 1.3 \approx 16.9\text{ GB}.
\]

Những hệ số này **để lập kế hoạch**, không phải hằng số Alibaba Cloud. Đo bộ dữ liệu mẫu trong instance lab, số key, fragmentation, peak GC/backup/replica buffers và khả năng thay đổi theo engine version. Với Cluster, tính thêm **phân bổ không đều** và số shards thực.

### 12.7. Benchmark theo nhu cầu ứng dụng

Chạy test ở môi trường được phép:

| Test | Dữ liệu | Mục tiêu |
| --- | --- | --- |
| SET/GET 1 KB payload | 100.000 keys lab | p50/p95/p99, QPS, connection reuse |
| Hot key read | Một product key được đọc lặp | Tìm bottleneck CPU/proxy, L1 benefit |
| Cluster cross-slot | Multi-key với keys khác slot | Xác minh lỗi/khả năng hỗ trợ |
| TTL + eviction | Dữ liệu giả, memory giới hạn lab | Khi nào key mất trước TTL |
| Cache-aside | RDS data nhỏ, GET lặp | DB QPS giảm bao nhiêu |
| Cache stampede | 100 requests đồng thời miss | Có singleflight và DB protection không |
| Read/write splitting | SET rồi GET ngay | Đo lag/stale read |
| Failover/resize | Chỉ trên instance lab | Reconnect, lost writes, application error |

Không chạy **redis-benchmark hoặc full key scan** vào instance production không được phép; traffic test có thể gây chi phí, eviction, CPU spikes và ảnh hưởng dữ liệu thật.

## 13. Billing và kiến trúc kiểm soát chi phí

### 13.1. Instance được tính phí theo cấu hình, không phải số key hiện có

Theo **Tair Billing Methods (28/03/2026)**:

- **Pay-as-you-go**: tính theo giờ và thông số instance; một phần giờ có thể được làm tròn theo quy tắc dịch vụ.
- **Subscription**: trả trước theo kỳ tháng/năm, thích hợp tải ổn định.
- Một **instance 2 GB chứa 256 MB dữ liệu** vẫn trả theo **2 GB instance specification**.
- Thay đổi instance class trong một billing cycle có thể áp dụng đơn giá của class cao nhất trong cycle theo chính sách.

Chi phí cần dự toán:

| Hạng mục | Ảnh hưởng |
| --- | --- |
| **Edition/series** | Redis OSS-compatible DRAM, Tair DRAM/PMEM/ESSD có giá khác |
| **Capacity GB và shard count** | Tăng khi dataset, QPS hoặc load skew tăng |
| **Replicas/read replicas** | HA và read scaling có thể tăng phí |
| **Multi-zone/Region** | Kiểm tra tính năng và phí theo bảng giá thực |
| **Proxy/dedicated features** | Theo architecture/connection mode/tier |
| **Subscription vs hourly** | Cam kết dài hạn vs linh hoạt lab |
| **Internet/cross-region transfer** | Network/DR sync, DTS/GDC theo cấu hình |
| **Backup/retention, SLS, CloudDBA** | Storage, log retention, analytics, API usage |
| **ECS/ACK app và RDS** | Tác động gián tiếp của cache hit ratio |

**Không cố định một con số USD/GB/tháng** trong bài vì giá phụ thuộc Region, discounts, engine/version, HA topology, storage series và thời điểm mua.

### 13.2. Mô hình tính chi phí hiệu quả

\[
\text{Total cost} =
\text{Tair instance}
+ \text{network/DR}
+ \text{backup/monitoring}
+ \text{remaining RDS workload}.
\]

Giả sử (số liệu minh họa, không phải bảng giá):

~~~text
Không dùng cache:
  RDS cần xử lý 2.000 SQL reads/s vào giờ cao điểm.
  RDS instance class + scale out có chi phí C_db_high.

Có cache hit 90%:
  RDS xử lý khoảng 200 reads/s nếu mỗi miss tương ứng một SQL query.
  Tair instance có chi phí C_cache.
  RDS có thể giảm load, nhưng vẫn cần capacity write/transaction.

Lợi ích kinh tế gần đúng:
  Saved RDS cost/latency benefit - C_cache - operational complexity
~~~

**Tỉ lệ 90% hits không đồng nghĩa RDS được giảm 90% tổng chi phí**: DB vẫn xử lý writes, complex queries, backup và đảm bảo dữ liệu. Benchmark trước khi downsize RDS; nếu cache thất bại, RDS phải chịu một phần tải fallback có kiểm soát.

### 13.3. Những cách giảm chi phí mà không phá correctness

1. Chọn **Standard** khi một shard đủ RAM/QPS; không mua Cluster 64 shards khi không cần.
2. Tách dữ liệu **hot** sang DRAM, **warm/cold** sang hệ thống rẻ hơn như OSS/RDS/ESSD khi phù hợp.
3. Dùng TTL hợp lý, không giữ key vĩnh viễn chỉ vì cache còn chỗ.
4. Theo dõi **evicted keys, hit ratio, big keys**, giảm cache pollution.
5. Tối ưu **serialization/compression** nhưng đo CPU cost.
6. Chọn subscription khi workload ổn định, pay-as-you-go cho lab/seasonal dựa trên thực tế.
7. Tắt/release **pay-as-you-go lab instances** sau bài thực hành nếu đã được phép và không có owner khác.
8. Đặt **tags project, env, owner, costcenter**, Budget alert và log retention.
9. Chỉ mua read replicas nếu traffic thực sự read-heavy và ứng dụng chấp nhận lag.
10. Đừng dùng cache để giữ **large binary files**; OSS + CDN có thể rẻ và phù hợp hơn.

## 14. Troubleshooting theo triệu chứng

### 14.1. Bảng lỗi phổ biến

| Triệu chứng | Khả năng gây lỗi | Cách kiểm tra |
| --- | --- | --- |
| ECS/ACK timeout khi connect | VPC/vSwitch route, SG, whitelist, DNS, TLS | Endpoint/private IP path, connection diagnostics |
| **NOAUTH** hoặc **WRONGPASS** | Sai username/password, ACL | Account auth mode, secret rotation |
| Access denied dù whitelist có CIDR | ACL/TLS/source IP khác dự kiến | Effective source IP, password-free mode |
| Client truy cập được dù không trong whitelist | Password-free VPC mode + whitelist behavior | Kiểm tra parameter #no_loose_check-whitelist-always |
| **MOVED/ASK** | Direct cluster client không hỗ trợ routing | Dùng cluster-aware Lettuce/Jedis |
| **CROSSSLOT** | Multi-key operation khác hash slot | Hash tags/thiết kế transaction |
| GET trả nil bất ngờ | TTL expired, eviction, replica lag, failover | TTL, INFO stats, storage/replication status |
| Một số keys mất sớm | volatile-lru/allkeys policy, full memory | maxmemory-policy, evictions, per-shard memory |
| **OOM command not allowed** | noeviction hoặc hết candidate | Memory, policy/series và sizing |
| Cluster tổng RAM thấp nhưng một shard full | Hash skew, hot/big key | Per-shard metrics, Top Key Statistics |
| CPU tăng, p99 chậm | Hot key, big command, Lua blocking, scan | Top Key, slowlog, per-shard CPU |
| Network bandwidth tăng | GET/SET payload lớn, hot key | Tair network metrics, data size |
| Hit ratio giảm sau deploy | Prefix/serializer/TTL đổi, cache cold | Key naming, CacheManager, invalidation |
| RDS CPU tăng sau Redis outage | Cache stampede/fallback không giới hạn | Circuit breaker, RDS connections/QPS |
| Giá đọc sau UPDATE vẫn cũ | Cache-aside race, TTL quá dài, replica lag | Invalidation logs, version, read route |
| Client connection reset khi failover | Master switched, old sockets | Retry/backoff, endpoint, driver refresh |
| GET ngay sau SET ra giá trị cũ | Read/write splitting replica lag | Strong reads qua primary |
| Pipeline có một phần lệnh thành công | Pipeline không transactional | Per-command replies và idempotency |
| Redis Streams pending tăng | Consumers chưa XACK hoặc bị crash | XPENDING/XAUTOCLAIM theo version |
| Cache có PII trong key/log | Thiết kế key và logging sai | Redact, data classification, audit |
| Cost cao khi ít data | Instance billing theo size, không theo GB sử dụng | Billing console, downsize có kiểm tra |

### 14.2. Runbook khoanh vùng trong 10 bước

1. Xác nhận **client error type** (timeout, auth, OOM, MOVED, CROSSSLOT, application exception).
2. Xem **instance Running/HA events, Region, VPC**, connection endpoint và TLS.
3. Đối chiếu **source IP thực** với whitelist/security group và authentication mode.
4. Kiểm tra **client driver connection mode** (standard/proxy/direct cluster).
5. Đọc **CloudDBA/CloudMonitor metrics** tại cùng thời điểm: CPU, memory, QPS, network, latency.
6. Với Cluster, xem **từng shard**, proxy node metrics, hotkey/bigkey statistics.
7. So sánh cache hit/miss và **RDS fallback queries**.
8. Xác định query/application code vừa deploy, TTL/key serializer/version có thay không.
9. Tái hiện trên lab với key giả; thay **một biến mỗi lần** và so latency/error/cost.
10. Có mitigation, rollback/cutover plan và ghi incident timeline, owner, follow-up.

### 14.3. Không dùng lệnh nguy hiểm để debug production

**Tránh chạy trên production:** \`FLUSHALL\`, \`FLUSHDB\`, \`KEYS *\`, full \`MONITOR\`, long-running Lua, \`DEBUG OBJECT\`, full key scans, large \`SORT\`, xóa big key bằng \`DEL\` khi không biết chi phí. Một số command có thể bị Tair managed chặn, nhưng không dựa vào chặn đó để coi hành vi an toàn.

Thay bằng:

- **SCAN** từng batch với backoff nếu bắt buộc điều tra keys.
- **CloudDBA Top Key Statistics** và offline analysis được sản phẩm hỗ trợ.
- **UNLINK** để xóa big key trên engine tương thích (và phải đúng scope).
- **SLOWLOG**/performance analytics khi được hỗ trợ, không log PII/password.
- Key prefix lab riêng và workload giới hạn.

### 14.4. Xử lý sự cố hot key

Giả định product **P-42** nhận 8.000 GET/s và Shard 2 CPU cao:

1. Xác nhận key tại Top Key Statistics/tracing.
2. Kiểm tra value size, hit/miss, CPU và network.
3. Nếu chỉ đọc/cho phép stale ngắn, bật Tair proxy hotkey cache nếu instance/proxy hỗ trợ; kiểm tra độ trễ invalidation.
4. Thử **L1 local cache** TTL ngắn tại Spring Boot API Pods, gắn version.
5. Tăng read replicas nếu workload read-heavy và nhất quán cho phép.
6. Với write-heavy hot key, tránh cố nhân bản key theo cách tạo nhiều bản ghi có thể bất nhất; cần thay data model hoặc phân phối load.
7. Theo dõi p95/p99 và consistency trên API, không chỉ nhìn Redis CPU.

**Proxy query cache** là cache bổ sung tại proxy; tài liệu Tair ghi khi hot key bị update, cache response có thể vẫn cũ đến hết TTL/validity. Không bật cho giá checkout, inventory hay key đòi read-after-write tuyệt đối mà chưa có chiến lược consistency.

## 15. Bài thực hành: xây dựng tầng cache cho ứng dụng Spring Boot

### 15.1. Bối cảnh và giới hạn

Nền tảng shop có **Spring Boot API** chạy trên ECS/ACK, **RDS MySQL** làm nguồn giao dịch, **Tair (Redis OSS-compatible)** giữ catalog cache và session tạm, **OSS + CDN** phục vụ hình ảnh, **ALB** nhận request.

| Mục tiêu | Giá trị minh họa |
| --- | --- |
| Product GET p95 | Dưới 100 ms khi warm |
| Cache hit ratio | Ít nhất 85% ở bộ test lặp |
| RDS read QPS | Giảm so với không cache |
| Sai giá tại checkout | Không chấp nhận; checkout verify RDS |
| Cache outage | Không gây RDS overload |
| TTL product detail | 5 phút ± jitter |
| Failover | App reconnect và vẫn đúng dữ liệu đơn hàng |
| Bảo mật | VPC private, username/password, TLS nếu cần |
| Chi phí | Budget và cleanup instance lab |

Các con số chỉ là **SLO minh họa**, không phải benchmark Alibaba Cloud. Nếu không có môi trường cloud được phép, có thể nộp sơ đồ, manifests và test plan trên giấy; không bắt buộc tạo tài nguyên có phí.

### 15.2. Nhiệm vụ A – Chọn edition và series

Lập ma trận:

| Tiêu chí | Redis OSS Standard | Tair DRAM | Tair PMEM | Tair ESSD/SSD |
| --- | --- | --- | --- | --- |
| Catalog cache nhỏ | Phù hợp | Có thể dư năng lực | Cần cân nhắc | Thường không cần |
| Hot key QPS rất cao | Giới hạn theo node | Có thể lợi về throughput | Theo thông số | Cần benchmark disk |
| Tập KV rất lớn | Tốn RAM | Tốn DRAM | Dung lượng/cost khác | Cân nhắc warm/cold |
| Durability tốt hơn RAM | AOF/backup và vẫn có failure gap | Tair-Binlog/PITR nếu hỗ trợ | Command-level persistence | Disk persistence |
| Portability Redis | Cao nếu dùng commands chuẩn | Có thể cao với Redis subset | Một số lệnh hạn chế | Một số lệnh hạn chế |
| Tair Bloom/Vector/Doc | Không mặc định | Chỉ khi feature hỗ trợ | Kiểm tra | Kiểm tra |

Giải thích vì sao **Standard Redis Open-Source Edition multi-zone** là điểm xuất phát hợp lý cho catalog và khi nào cần **Cluster**, **read replicas** hoặc Tair Enterprise. Không chọn sản phẩm chỉ vì thông số QPS quảng cáo.

### 15.3. Nhiệm vụ B – Vẽ Standard và Cluster

**Thiết kế 1:** Standard master–replica HA, API qua private endpoint.

**Thiết kế 2:** Cluster bốn shards với proxy mode, mỗi shard có master/replica.

Trong hai sơ đồ phải ghi Region/VPC/AZ, edition/series, RAM, shard count, whitelist/ACL/TLS, routing, failover, data consistency và chi phí. Với Cluster cần nêu cách phân bổ keys theo hash slots và thời điểm cần tăng shards.

Ví dụ sizing với dữ liệu giả:

~~~text
1.000.000 products
Average serialized cache value = 1 KiB
Key/encoding overhead giả định = 60%
Desired headroom = 30%
~~~

\[
\begin{aligned}
\text{Payload} &\approx 1{,}000{,}000\times1\,\text{KiB}
   \approx 0.954\,\text{GiB},\\
\text{Memory budget} &\approx 0.954\times1.6\times1.3
   \approx 1.98\,\text{GiB}.
\end{aligned}
\]

**Đây là phép ước lượng**, không phải cấu hình đủ chắc chắn. Với key dài, TTL metadata, fragmentation, client buffers hoặc shard skew, nhu cầu memory có thể lớn hơn đáng kể; đo với data thật.

### 15.4. Nhiệm vụ C – Tạo instance LAB và kiểm tra network

Chỉ khi được cấp quyền và budget:

1. Tạo Redis Open-Source Edition **Standard HA** tại Region/VPC của ECS/ACK lab.
2. Chọn billing method phù hợp, lưu instance ID/class/endpoint và topology.
3. Thiết lập **IP whitelist** đúng nguồn kết nối, không mở 0.0.0.0/0.
4. Tạo account application, mật khẩu lưu qua secret manager; bật TLS khi yêu cầu.
5. Kiểm tra PING, SET/GET/TTL của key lab.
6. Xem CloudDBA Performance Trends/metrics và backup policy.
7. Nếu không có lab, lập bảng cấu hình và expected results thay thao tác thực tế.

### 15.5. Nhiệm vụ D – Đo hiệu quả cache-aside

1. Tạm tắt Spring Cache trong môi trường lab, gửi **100 GET/s** trong thời gian có kiểm soát; đo RDS QPS và latency.
2. Bật Spring Cache Redis với TTL **5 phút**, chạy lại cùng dataset/traffic pattern.
3. Đo cache hit/miss, p50/p95/p99 response, Redis QPS và RDS SELECT count.
4. Xóa **một key riêng của lab** và gửi 100 requests cùng key để đo cache stampede.
5. Thêm singleflight/TTL jitter, chạy lại và so kết quả.
6. Giải thích nguy cơ stale và không dùng cache cho quyết định checkout.

| Metric | Không cache | Cache-aside | Cache-aside + stampede protection |
| --- | --- | --- | --- |
| HTTP RPS | Điền | Điền | Điền |
| HTTP p95 latency | Điền | Điền | Điền |
| Redis hit ratio | N/A | Điền | Điền |
| RDS SELECT QPS | Điền | Điền | Điền |
| Redis QPS | 0 | Điền | Điền |
| Số SQL trên cùng key khi miss | Điền | Điền | Điền |
| Errors/timeout | Điền | Điền | Điền |

Không kết luận hit 90% tức RDS bill giảm 90%: còn ghi, backups, DB instance class và các truy vấn khác.

### 15.6. Nhiệm vụ E – TTL, invalidation và bảo vệ giá/stock

1. PUT product JSON với TTL 60 giây vào key lab.
2. GET, xác nhận cache hit và TTL.
3. Update giá ở **RDS lab** và commit.
4. Invalidate key sau commit hoặc qua outbox worker; GET tiếp sẽ thấy giá mới từ RDS.
5. Mô phỏng app crash sau DB commit nhưng trước invalidation; giải thích TTL/version check như safety net.
6. Test negative cache cho product ID không tồn tại, TTL ngắn.
7. Mô phỏng nhiều keys hết hạn đồng thời, thêm jitter để tránh avalanche.
8. Với checkout, luôn xác minh **giá/tồn kho bằng RDS transaction**, không chấp nhận stale cache làm giá thanh toán.

**Kết quả:** Có timeline và bằng chứng xử lý race condition DB update → cache fill; xác định rõ trường hợp chấp nhận stale read.

### 15.7. Nhiệm vụ F – Read/write splitting

Nếu instance cloud-native/series hỗ trợ và có approval:

1. Kiểm tra điều kiện **High-availability**, RAM, edition và cluster proxy mode.
2. Đọc trước cảnh báo **ngắt kết nối ngắn** khi enable/disable.
3. Ghi master/read replica count và proxy endpoint.
4. Chạy SET rồi GET ngay trên test key nhiều lần ở tải thấp; đo khả năng nhận giá trị cũ do lag.
5. Phân loại API nào được phép stale (catalog) và API nào không (checkout).
6. So chi phí/tốc độ đọc với kiến trúc không splitting.

Không chạy test trên OTP/session/payment state thật. Nếu không có quyền bật splitting, trình bày sơ đồ và expected behavior theo tài liệu.

### 15.8. Nhiệm vụ G – Cluster slots và hash tags

Trên Redis Cluster lab có quyền, thử:

~~~redis
CLUSTER KEYSLOT shop:{cart:42}:items
CLUSTER KEYSLOT shop:{cart:42}:meta
CLUSTER KEYSLOT shop:product:42
~~~

Hai keys có hash tag **{cart:42}** cùng slot; key thứ ba có thể thuộc slot khác. Kiểm tra lệnh multi-key qua cluster-aware client và giải thích **CROSSSLOT**. Không gom tất cả keys vào tag **{all-carts}** vì tạo shard skew. Nếu managed proxy chặn CLUSTER KEYSLOT, dùng cluster-aware client hoặc local Redis Cluster lab, không bypass command restrictions.

### 15.9. Nhiệm vụ H – Kiểm tra memory, big/hot keys

1. Chỉ tạo keys trong prefix **lab:shop:**.
2. Nạp dữ liệu giả tăng dần với budget giới hạn; theo dõi **used_memory**, evicted_keys và latency.
3. Tạo hash/list lab có kích thước có kiểm soát, đo HLEN/LLEN và memory impact.
4. Đọc một key nhiều lần, xem CPU per-shard và Top Key Statistics nếu feature hỗ trợ.
5. Thử **UNLINK** trên big key chỉ trong lab.
6. Phân biệt **TTL expiration** và **eviction trước hạn**.
7. So volatile-lru với allkeys-lru trong môi trường được phép; không sửa policy production.

Không chạy **KEYS \*** hoặc **MONITOR** trên production, không làm load test gây nghẽn instance shared.

### 15.10. Nhiệm vụ I – Diễn tập mất cache/failover

**Không kill master hoặc phá hạ tầng managed production.** Nếu instance lab có manual primary/replica switch được hỗ trợ và có phê duyệt:

1. Ghi Tair endpoint, HA topology, API p95, errors, cache hit/miss.
2. Thực hiện switchover theo console trên lab, hoặc mô phỏng Redis timeout trong ứng dụng test.
3. Theo dõi client reconnect và số lệnh lỗi/timeout.
4. Xác minh **GET retry** có giới hạn; không retry mù INCR/lock.
5. Theo dõi RDS read QPS trong lúc cache unavailable; bảo vệ bằng circuit breaker/semaphore.
6. Xác minh RDS transactions không mất hoặc nhân đôi.
7. Khi cache trở lại, prewarm một tập hot keys có throttling thay vì quét toàn bộ DB.

| Thời điểm | Tình huống giả định | Quan sát |
| --- | --- | --- |
| 10:00:00 | Master sẵn sàng | Cache hit 92% |
| 10:00:01 | Switchover lab | Một số timeout |
| 10:00:12 | Route tới master mới | Client reconnect |
| 10:00:17 | API p95 về baseline | RDS QPS hạ dần |

Các mốc **hoàn toàn minh họa**, không phải SLA/failover benchmark của Alibaba Cloud.

### 15.11. Nhiệm vụ J – Kiểm tra bảo mật và chi phí

| Lớp | Checklist |
| --- | --- |
| **Edition/series** | Có bằng chứng để chọn Redis OSS, DRAM, PMEM, ESSD? |
| **Capacity** | Memory headroom, shard skew, connection quota? |
| **HA/DR** | Multi-zone đủ hay cần cross-region? |
| **Network** | Private endpoint, whitelist đúng nguồn, no password-free exposure? |
| **Authentication** | Tài khoản riêng/ACL, secret rotation, không lộ password? |
| **TLS** | CA/hostname verification và khả năng xoay chứng chỉ? |
| **Backup** | Retention và thử restore có đạt RPO? |
| **Application** | Redis timeout, idempotency, fallback, stale tolerance? |
| **Billing** | Pay-as-you-go/subscription, HA replicas, SLS/DR costs? |
| **Cleanup** | Đúng instance lab/owner trước khi release? |

**Tiêu chí hoàn thành:** Hai sơ đồ Standard/Cluster, ma trận edition, cấu hình connection an toàn, báo cáo hoặc kế hoạch đo cache hit/miss, TTL/invalidation, hot/big key, hash slots, failover/fallback, RDS safety và chi phí. Phân biệt rõ **số đo thực** với **giả lập**.

## 16. Sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Coi Redis/Tair giống RDS transaction DB | Mất đơn hàng/state | RDS làm nguồn dữ liệu, xác minh durability riêng |
| Nhầm ApsaraDB for Redis và Tair là protocol khác nhau hoàn toàn | Chọn client sai | Tair Redis OSS-compatible, khác nhau ở edition/features |
| Chọn Cluster quá sớm | Tăng phí và complexity | Benchmark Standard trước |
| Nhầm HA standby và read replica | Kỳ vọng standby nhận SELECT | Bật read/write splitting nếu cần, hiểu lag |
| Dùng read replicas cho strong consistency | Read-after-write stale | Route critical reads về primary/RDS |
| Multi-key transaction qua nhiều slots | CROSSSLOT | Hash tags hoặc đổi data model |
| Đặt cùng hash tag cho mọi key | Một shard quá tải | Partition theo aggregate |
| Đặt TTL bằng nhau cho tất cả cache | Avalanche khi đồng loạt hết hạn | TTL jitter/staggered refresh |
| Không invalidate sau DB commit | Cache stale | AfterCommit/outbox, TTL/version |
| Xóa cache trước commit và coi là atomic | Cache cũ có thể được ghi lại | Sửa thứ tự và race handling |
| Redis down thì mọi request fallback DB | RDS overload | Circuit breaker, bulkhead, rate limit |
| Chọn eviction policy sai storage series | OOM/không evict được | Xem DRAM/PMEM/ESSD constraints |
| Coi TTL là cam kết key sống đủ thời gian | Eviction hoặc failover làm mất | Cache miss handling |
| Chạy KEYS * hay MONITOR trên production | Blocking, CPU/latency spike | CloudDBA/SCAN có giới hạn |
| Lưu ảnh/video trực tiếp trong Redis | Big key và RAM/network cao | OSS + CDN |
| Bật password-free VPC rồi tin whitelist luôn chặn | Lateral movement | Kiểm tra effective policy/parameter |
| Hardcode password trong YAML/Git | Credential leak | Secret manager, least privilege |
| Tắt TLS verification để sửa lỗi | Rò rỉ/MITM | Sửa CA/hostname |
| Dùng IP của master thay endpoint | Đứt kết nối khi HA switch | Dùng private endpoint chính thức |
| Retry INCR/LPUSH mù sau timeout | Đếm hai lần/duplicate event | Idempotency/reconcile |
| Nghĩ replica HA là backup trước DEL nhầm | Dữ liệu xóa ở cả hai | Backup/PITR/restore plan |
| Nghĩ multi-zone bảo vệ mất cả Region | DR không có | Cross-region plan |
| Thêm nhiều API Pods mà không sizing pool | Vượt Redis connection quota | Per-pod pool × replicas |
| Mua subscription cho workload ngắn | Commit cost quá lâu | So billing theo lifecycle |
| Xóa instance shared khi cleanup | Gây mất dịch vụ | Kiểm tra owner và change approval |

## 17. Câu hỏi tự kiểm tra

**1. ApsaraDB for Redis và Tair có phải hai loại database với hai giao thức hoàn toàn khác nhau không?**

Không. **Tair (Redis OSS-compatible)** là tên dịch vụ managed mới của hệ sinh thái trước đây quen gọi ApsaraDB for Redis; có **Redis Open-Source Edition** và **Tair Enterprise Edition**, đều hỗ trợ giao thức Redis trong phạm vi tương thích.

**2. Khi nào Redis Open-Source Edition Standard là lựa chọn hợp lý?**

Khi dữ liệu và QPS phù hợp một shard, cần Redis-compatible cache cho catalog/session/counters và muốn đơn giản hóa vận hành; cần chọn HA/multi-zone theo availability.

**3. Tair DRAM, PMEM và ESSD/SSD khác nhau thế nào?**

DRAM tối ưu hiệu năng/Redis commands mở rộng; PMEM nhấn mạnh persistence trên bộ nhớ bền vững; ESSD/SSD tối ưu dung lượng/chi phí nhưng có latency và command limitations khác. Chọn bằng benchmark và yêu cầu durability.

**4. Standard architecture có tự phân tải đọc lên HA replica không?**

Không trong mô hình master–replica standby thông thường. Muốn dùng read-only nodes để mở rộng đọc phải bật **read/write splitting** hoặc chọn kiến trúc hỗ trợ.

**5. Vì sao read/write splitting không nên dùng cho mọi key?**

Read replicas thường đồng bộ bất đồng bộ và có replication lag; đọc ngay sau write có thể lấy giá trị cũ. Với stock, lock, idempotency cần consistency chặt nên dùng primary/RDS.

**6. Proxy mode khác direct cluster mode ra sao?**

Proxy route keys tới shards giúp client đơn giản; direct dùng Redis Cluster-aware client để nhận biết slots, MOVED/ASK. Direct có thể giảm proxy hop nhưng đòi client xử lý topology.

**7. Có thể dùng một multi-key transaction với các keys nằm ở hai hash slots khác nhau không?**

Thông thường không với Redis Cluster semantics; dùng hash tag để cùng slot hoặc đổi thiết kế. Proxy có ngoại lệ cho một vài commands nhưng không làm mọi transaction cross-slot hợp lệ.

**8. Hash tag có nhược điểm gì?**

Nếu gắn tất cả keys với một tag chung, chúng dồn lên một shard, tạo skew và mất lợi ích scale-out.

**9. TTL khác eviction như thế nào?**

TTL là hết hạn theo thời gian; eviction xóa key sớm khi memory full theo policy. Key có TTL 300 giây vẫn có thể bị eviction trước 300 giây.

**10. Default eviction của Redis Open-Source Edition/Tair DRAM và Tair PMEM khác nhau thế nào?**

Theo tài liệu 2026, Redis Open-Source Edition và DRAM-based Tair mặc định **volatile-lru**; Tair PMEM mặc định **noeviction**. ESSD/SSD series không hỗ trợ eviction giống DRAM.

**11. Cache-aside có những bước gì khi cache miss?**

Application GET cache; miss thì đọc RDS, SET value kèm TTL, rồi trả response. Khi cập nhật DB phải invalidate hoặc version-check để giảm stale.

**12. Tại sao DB commit rồi mới xóa cache vẫn chưa bảo đảm nhất quán tuyệt đối?**

App có thể crash sau commit trước khi DEL, hoặc một request miss trước đó SET bản cũ sau invalidation. Có thể dùng outbox, version check và TTL làm các lớp bảo vệ.

**13. Cache stampede xảy ra khi nào?**

Khi một hot key hết hạn/miss và nhiều requests cùng đi tới RDS. Giảm bằng singleflight, stale-while-revalidate, prewarm và giới hạn fallback concurrency.

**14. Cache avalanche khác cache penetration ở đâu?**

Avalanche là nhiều keys hết hạn/cả cache mất đồng thời; penetration là requests lặp lại vào key vốn không tồn tại. Cách xử lý tương ứng là TTL jitter/load shedding và negative caching/Bloom filter.

**15. Big key và hot key có nhất thiết là cùng một key không?**

Không. Big key là dung lượng lớn hoặc collection có nhiều elements; hot key có QPS/traffic cao. Một value nhỏ cũng có thể là hot key.

**16. Tại sao một cluster 64 GB có thể OOM khi mới dùng 40 GB?**

Vì dữ liệu phân bổ không đều giữa shards; một shard có thể full trước dù tổng cluster memory còn dư.

**17. Khi nào một cache nên dùng RDS làm source of truth?**

Khi dữ liệu là đơn hàng, thanh toán, số lượng tồn kho cần transaction hoặc recovery chặt. Redis/Tair cache chỉ tăng tốc đọc/hiển thị và phải chịu được miss/stale.

**18. HA replica có bảo vệ khỏi DELETE nhầm không?**

Không. DELETE hợp lệ có thể replicate sang standby; cần backup/PITR/retention và restore plan.

**19. Multi-zone HA có bảo vệ khỏi lỗi toàn Region không?**

Không. Multi-zone vẫn trong một Region. Cross-region DR cần GDC/DTS/backup/giải pháp riêng và test cutover.

**20. Nếu SET/INCR timeout do failover, có thể retry ngay không?**

GET và một số SET idempotent có thể retry có giới hạn; **INCR** không retry mù vì có thể đã được thực thi trước khi phản hồi mất. Cần idempotency/reconciliation.

**21. Vì sao không lưu Redis password trong application.yml được commit lên Git?**

Lộ credentials cho người có quyền đọc repository/log/build artifacts; nên dùng secret manager, environment injection an toàn và rotate.

**22. Bật password-free VPC có bảo đảm whitelist luôn được thực thi không?**

Không trong một số mode được tài liệu Tair mô tả. Phải kiểm tra hiệu lực password-free/whitelist và parameter **#no_loose_check-whitelist-always** theo chính sách.

**23. Có nên dùng KEYS * để thống kê keyspace production không?**

Không. Dùng CloudDBA Top Key Statistics, metrics hoặc SCAN có giới hạn khi được phép; tránh blocking/latency spike.

**24. Vì sao cache hit ratio 90% không đồng nghĩa RDS bill giảm 90%?**

RDS vẫn xử lý writes, transactions, backup và các queries không cache; instance class và billing không tự giảm theo số SELECT giảm.

**25. Read-only proxy hotkey cache có thể trả dữ liệu stale không?**

Có. Khi key thay đổi, response cache tại proxy có thể chưa invalidated và stale tới khi hết thời gian validity; không dùng cho key yêu cầu strong read-after-write nếu chưa có cơ chế bảo đảm.

## 18. Thuật ngữ

| Thuật ngữ | Giải nghĩa |
| --- | --- |
| **Redis** | Data structure server/protocol dùng cho cache, counter, stream và KV |
| **ApsaraDB for Redis** | Tên quen thuộc/cũ của dịch vụ managed Redis Alibaba Cloud |
| **Tair (Redis OSS-compatible)** | Dịch vụ managed Redis-protocol compatible của Alibaba Cloud |
| **Redis Open-Source Edition** | Edition tương thích Redis nguồn mở |
| **Tair Enterprise Edition** | Edition tăng hiệu năng/tính năng/lựa chọn medium lưu trữ |
| **DRAM** | Bộ nhớ động, thiên về latency và tốc độ |
| **PMEM/NVM** | Persistent/non-volatile memory, giữ dữ liệu không lệ thuộc RAM volatile |
| **ESSD/SSD** | Enterprise Solid State Drive / Solid State Drive |
| **Standard architecture** | Một logical data shard, master và HA replica |
| **Cluster architecture** | Sharded keyspace, nhiều data shards |
| **Read/write splitting** | Proxy đưa đọc lên read replicas, writes lên master |
| **Proxy mode** | Client kết nối proxy, proxy route đến shards |
| **Direct mode** | Client cluster-aware kết nối trực tiếp data shards |
| **Hash slot / hash tag** | Cơ chế băm/nhóm keys dùng Redis Cluster |
| **Master/replica** | Node chính nhận ghi / bản sao dự phòng hoặc phục vụ đọc |
| **Failover** | Promote replica thay master sau lỗi |
| **Replication lag** | Độ trễ update từ master sang replica |
| **TTL / expiry** | Thời gian sống và việc hết hạn key |
| **Eviction** | Xóa key trước hết hạn khi memory pressure |
| **LRU / LFU** | Least Recently Used / Least Frequently Used |
| **Cache hit / miss** | Đọc cache có sẵn / không có giá trị |
| **Cache-aside** | App điều phối GET cache, miss→DB rồi set cache |
| **Read-through** | Lớp cache tự nạp DB khi miss qua loader |
| **Write-through** | Write đi qua cache layer và đồng bộ tới nguồn theo thiết kế |
| **Write-behind** | Write cache trước, đẩy về nguồn sau bằng async worker |
| **Stampede / breakdown** | Nhiều requests cùng miss một hot key |
| **Avalanche** | Nhiều keys hoặc toàn cache mất/hết hạn đồng thời |
| **Penetration** | Requests liên tục vào keys không có trong DB |
| **Negative cache** | Cache tạm kết quả không tồn tại |
| **Bloom filter** | Bộ lọc xác suất tập thành viên, có thể false positive |
| **Big key** | Key chiếm nhiều memory/nhiều elements |
| **Hot key** | Key chịu QPS/bandwidth cao |
| **Pipeline** | Gửi nhiều commands trước khi đọc replies |
| **Atomic operation** | Lệnh/nhóm thao tác không bị xen kẽ theo phạm vi đảm bảo |
| **Distributed lock** | Cơ chế phối hợp nhiều clients qua một shared key |
| **Fencing token** | Số/token đơn điệu giúp ngăn holder quá hạn tác động ngoài lock |
| **RDB / AOF** | Snapshot data / log ghi lệnh thay đổi |
| **Tair-Binlog** | Incremental archive của một số Tair DRAM instances hỗ trợ PITR |
| **PITR** | Point-in-Time Recovery, khôi phục tới thời điểm cụ thể |
| **HA / DR** | High Availability / Disaster Recovery |
| **GDC / DTS** | Global Distributed Cache / Data Transmission Service |
| **VPC / IP whitelist** | Mạng riêng ảo và danh sách nguồn IP được phép |
| **TLS / ACL** | Mã hóa đường truyền và phân quyền truy cập |
| **Lettuce / Jedis** | Java Redis clients |
| **Spring Data Redis / Spring Cache** | Thư viện ứng dụng cho truy cập Redis và cache abstractions |
| **CloudDBA / CloudMonitor** | Công cụ chẩn đoán DB và metrics trên Alibaba Cloud |
| **QPS / p95 / p99** | Queries per second và phân vị độ trễ |

## Tài liệu tham khảo chính thức

Các tài liệu **Alibaba Cloud Documentation Center** sau được đối chiếu theo nội dung hiện hành năm **2026**, bao gồm thuật ngữ mới **Tair (Redis OSS-compatible)**. Tính năng, quotas, version, prices, latency và menus có thể thay đổi theo Region, edition/series, classic/cloud-native và phiên bản proxy; cần kiểm tra đúng instance trước khi vận hành production.

1. [Tair (Redis OSS-compatible) – What is Tair?](https://www.alibabacloud.com/help/en/redis/product-overview/what-is-apsaradb-for-redis).
2. [Tair Enterprise Edition – DRAM, PMEM, ESSD](https://www.alibabacloud.com/help/en/redis/product-overview/overview-1).
3. [Tair instance specifications overview](https://www.alibabacloud.com/help/en/redis/product-overview/overview-4).
4. [Tair – Service architectures](https://www.alibabacloud.com/help/en/redis/product-overview/product-architecture).
5. [Tair – Standard master-replica instances](https://www.alibabacloud.com/help/en/redis/product-overview/standard-master-replica-instances).
6. [Tair – Cluster master-replica and proxy/direct modes](https://www.alibabacloud.com/help/en/redis/product-overview/cluster-master-replica-instances).
7. [Tair – Read/write splitting architecture](https://www.alibabacloud.com/help/en/redis/product-overview/read-or-write-splitting-instances-1).
8. [Tair – Enable read/write splitting and its interruption risks](https://www.alibabacloud.com/help/en/redis/user-guide/enable-read-write-splitting).
9. [Tair – Limits on commands in cluster and splitting](https://www.alibabacloud.com/help/en/redis/developer-reference/limits-on-commands-supported-by-cluster-and-read-write-splitting-instances).
10. [Tair – Tair Proxy features and hotkey query cache](https://www.alibabacloud.com/help/en/redis/product-overview/features-of-proxy-nodes).
11. [Tair – Eviction policy defaults and available policies](https://www.alibabacloud.com/help/en/redis/support/how-does-apsaradb-for-redis-evict-data-by-default).
12. [Tair – Supported Redis parameters](https://www.alibabacloud.com/help/en/redis/user-guide/supported-parameters).
13. [Tair – High memory usage troubleshooting](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-the-high-memory-usage-of-an-apsaradb-for-redis-instance).
14. [Tair – Identify and handle large/hot keys](https://www.alibabacloud.com/help/en/redis/user-guide/identify-and-handle-large-keys-and-hotkeys).
15. [Tair – Top key statistics](https://www.alibabacloud.com/help/en/redis/user-guide/use-the-real-time-key-statistics-feature).
16. [Tair – Performance monitoring](https://www.alibabacloud.com/help/en/redis/user-guide/view-monitoring-data).
17. [Tair – Backup and restoration solutions](https://www.alibabacloud.com/help/en/redis/user-guide/backup-and-restoration-solutions/).
18. [Tair – Automatic and manual backup](https://www.alibabacloud.com/help/en/redis/user-guide/automatic-or-manual-backup).
19. [Tair – Disaster recovery across zones and regions](https://www.alibabacloud.com/help/en/redis/product-overview/disaster-recovery).
20. [Tair – Connection prerequisites](https://www.alibabacloud.com/help/en/redis/user-guide/connection-preparation).
21. [Tair – Configure IP whitelist](https://www.alibabacloud.com/help/en/redis/user-guide/configure-whitelists).
22. [Tair – Authentication methods](https://www.alibabacloud.com/help/en/redis/user-guide/logon-methods).
23. [Tair – Enable TLS encrypted connections with a client](https://www.alibabacloud.com/help/en/redis/user-guide/use-a-client-to-connect-to-an-apsaradb-for-redis-instance-that-has-ssl-encryption-enabled).
24. [Tair – Billing methods](https://www.alibabacloud.com/help/en/redis/product-overview/billing-methods).
25. [Tair – Cluster proxy/direct mode migration limitations](https://www.alibabacloud.com/help/en/redis/support/why-am-i-unable-to-switch-between-the-proxy-mode-and-the-direct-connection-mode-when-i-use-cloud-disk-based-cluster-instances).
26. [Tair – DRAM-based engine](https://www.alibabacloud.com/help/en/redis/product-overview/dram-based-instances).

**Ghi nhớ:** **Tair (Redis OSS-compatible) không chỉ là “Redis nhanh”**: cần chọn đúng **edition/series + standard/cluster/splitting**, thiết kế **cache-aside/invalidation/TTL/eviction**, hiểu **consistency/HA/persistence**, và bảo vệ nguồn dữ liệu **RDS** khỏi stampede. Kiến trúc hiệu quả phải kết hợp **private VPC/TLS/ACL, per-shard monitoring, retry/idempotency, budget** và diễn tập mất cache; không đổi tính đúng đắn nghiệp vụ lấy vài mili giây cache hit.
