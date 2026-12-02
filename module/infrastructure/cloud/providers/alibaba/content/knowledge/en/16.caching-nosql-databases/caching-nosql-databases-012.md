# Capacity planning và kiểm soát hotspot cho dịch vụ dữ liệu trên Alibaba Cloud

## 1. Bối cảnh: database còn dung lượng nhưng hệ thống vẫn chậm

Một nền tảng học trực tuyến có **Spring Boot API**, dữ liệu quan hệ ở **ApsaraDB RDS**, bộ nhớ đệm ở **Tair (Redis OSS-compatible)**, bảng sự kiện/tiến độ trong **Tablestore** hoặc **Lindorm**, và có thể dùng **ApsaraDB for MongoDB** cho tài liệu linh hoạt. Trước giờ thi, hàng chục nghìn học viên đồng thời xem một thông báo hoặc cùng cập nhật trạng thái thi.

Nhóm vận hành nhìn dashboard thấy tổng CPU database chưa cao, tổng memory còn nhiều và storage mới sử dụng một nửa. Tuy nhiên một số request có p99 cao, Redis timeout, lệnh cache bị từ chối hoặc Tablestore báo hết capacity units. Lý do có thể là **hotspot**: lưu lượng bị dồn vào **một key, một shard, một partition hoặc một row**, thay vì phân đều.

**Capacity planning** không chỉ mua thêm GiB. Nó gồm dự báo:

- Dung lượng dữ liệu thực tế sau khi tính TTL, encoding, key metadata và replica.
- **OPS/QPS/TPS**, tỷ lệ đọc/ghi, kích thước request/response và mức sử dụng băng thông.
- CPU, memory, disk IOPS/throughput, network, connections, độ trễ p95/p99.
- Cách **key/partition/shard** quyết định dữ liệu và requests được phân bổ.
- Yêu cầu consistency, availability, failover, backup, retention và khôi phục.
- Chi phí hàng tháng, mức dự phòng giờ cao điểm và giới hạn account/region.

Bài thuộc chương **Cache và cơ sở dữ liệu NoSQL** trong module **CLOUD_PROVIDERS_ALIBABA**. Nội dung gắn với việc xây dựng ứng dụng Alibaba Cloud an toàn trên VPC/ECS/ACK/SAE, sử dụng RAM, RDS, OSS, cache/NoSQL, giám sát và quản lý chi phí.

### 1.1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **hot key, big key, hot row, hot partition, hot shard**, cache stampede và data skew.
2. Lập **capacity model** theo request rate, payload, TTL, working set, growth và HA.
3. Đọc dashboard Tair theo **data node/shard**, không chỉ trung bình toàn instance.
4. Phát hiện key nóng/lớn bằng công cụ Tair an toàn, tránh `KEYS *` hoặc `MONITOR` kéo dài trên production.
5. Dùng TTL jitter, negative caching, request coalescing, L1/L2 cache, salting và throttling đúng điều kiện.
6. Chọn partition key Tablestore, row key Lindorm và MongoDB shard key nhằm giảm phân phối lệch.
7. Tính **Tablestore read/write CU** và hiểu vì sao tăng tổng reserved CU không chữa được single-key hotspot.
8. Thiết kế ứng dụng Java/Spring Boot với Redis cache-aside, retry có giới hạn, idempotency và circuit breaker.
9. Chọn cách scale Tair/Tablestore/Lindorm/MongoDB mà không đánh mất consistency hay gây downtime ngoài kế hoạch.
10. Thực hành benchmark, kiểm tra hot keys/partitions, đánh giá chi phí, bảo mật và runbook xử lý sự cố.

## 2. Phân loại dịch vụ và bản chất hotspot

### 2.1. Tair và Redis OSS-compatible

**Tair (Redis OSS-compatible)** có các kiến trúc standard, cluster và read/write splitting tùy edition/instance family. Một key Redis được hash vào **một shard**; key không tự chia đôi thành hai shard. Khi một key được đọc hoặc ghi nhiều lần, tăng số shard chưa chắc giảm tải trên shard sở hữu key.

**Big key** là một key có dữ liệu lớn hoặc quá nhiều members; **hot key** là key có tần suất truy cập cao. Hai khái niệm khác nhau: một String 100 byte có thể nhận 50.000 GET/s và rất nóng; một Hash 2 GiB có thể rất lớn dù hiếm được truy cập. Khi big key đồng thời hot, CPU/network/memory impact cộng dồn.

### 2.2. Tablestore

**Tablestore** là dịch vụ NoSQL được quản lý với mô hình wide table và các dạng dữ liệu khác. Với wide table, cột primary key **đầu tiên** là partition key; Tablestore phân chia thành những partition theo **range** trên key này.

Nếu dùng timestamp tăng dần làm partition key, các bản ghi mới luôn tập trung vào **phân vùng cuối**. Dù Tablestore tự split partition khi lớn, workload vẫn có thể tiếp tục ghi vào đầu mút key range và tạo **tail hotspot**.

Tablestore dùng **read/write Capacity Units (CU)** cho billing/throughput, không phải CU của SAE hay vCPU. Mỗi row read/write cỡ tối đa 4 KiB tương ứng một đơn vị theo quy tắc size/operation cụ thể.

### 2.3. Lindorm

**Lindorm wide table engine** phân chia dữ liệu theo row key ranges thành các **regions**, phân phối cho nodes. Nó có thể tự split/migrate khi region lớn hoặc có hotspot. Nhưng **một row key đơn lẻ** luôn do một node phục vụ; hotspot chỉ ở đúng một row hoặc ở một phần key range quá hẹp không thể giải quyết triệt để bằng tăng số nodes.

Ví dụ khóa đầu là sequence toàn cục `20261129000001`, `20261129000002`, ... khiến write vào region chứa các key lớn nhất, dù các regions khác rảnh.

### 2.4. MongoDB

**ApsaraDB for MongoDB sharded cluster** dùng shard key và balancer để phân phối collections. Chọn shard key có ít giá trị, quá lệch về một tenant hoặc tăng đơn điệu làm một shard/chunk nóng. Hashed sharding phân đều writes tốt hơn theo trường có độ phân biệt cao, nhưng có thể làm range query phải quét nhiều shard.

### 2.5. Ma trận khái niệm

| Vấn đề | Tair/Redis | Tablestore | Lindorm | MongoDB |
| --- | --- | --- | --- | --- |
| Đơn vị thường gây hotspot | Key/Hash slot/shard | Partition key value/range | Row/region range | Shard key/chunk/shard |
| Điều hướng dữ liệu | Hash của Redis key | Range của first primary key column | Range của row key | Range/hashed/compound shard key |
| Dấu hiệu | QPS, CPU, bandwidth của một shard tăng | CU/throttling lệch trên partition | Region/node latency, write skew | Shard utilization/chunk skew |
| Cách sửa gốc | Đổi key model; L1/L2; phân tán reads | Đổi partition key, hash/buckets | Đổi row key/salting/pre-split | Chọn/reshard shard key |
| Scale thêm nodes có tự hết? | Không nếu một key vẫn hot | Không nếu một key/range vẫn tập trung | Không với single-row/tail hotspot | Không nếu shard key kém |
| Rủi ro consistency | Key replica/TTL/invalidation | Fan-out reads và thứ tự theo key | Query range/atomic updates | Cross-shard queries/transactions |

## 3. Capacity planning: từ nhu cầu nghiệp vụ đến tài nguyên

### 3.1. Phải bắt đầu bằng workload profile

Mẫu câu hỏi trước khi mua instance:

- Có bao nhiêu **người dùng hoạt động đồng thời** ở peak?
- Mỗi người phát ra bao nhiêu **request/giây**, một API phát ra bao nhiêu Redis/NoSQL operations?
- Phần trăm **GET vs SET**, reads vs writes là bao nhiêu?
- Key/value size **p50/p95/p99**, max size và số members trong collection?
- Phần trăm cache **hits/misses**, TTL, refresh rate và số keys sống?
- Phần lớn requests có đổ vào **top 1% keys** hay đều nhau?
- Băng thông data node/proxy/network và connection count giới hạn gì?
- Có job batch, import, leaderboard hoặc sự kiện thi cùng giờ không?
- Retention, backup, replicas/HA, cross-region DR và budget ra sao?

Không chỉ hỏi “đang lưu bao nhiêu GB”; nhiều cache nhỏ vẫn nghẽn ở **QPS của một shard**.

### 3.2. Tính OPS/QPS từ traffic API

Giả sử một API học tập:

~~~text
Peak incoming HTTP requests        = 15.000 req/s
Cache reads per HTTP request        = 1,4 GET
Cache writes per HTTP request       = 0,1 SET
NoSQL writes per HTTP request       = 0,3
Cache hits observed                 = 92%

Estimated Redis read commands/s     = 15.000 × 1,4 = 21.000 GET/s
Estimated Redis write commands/s    = 15.000 × 0,1 =  1.500 SET/s
Estimated NoSQL write operations/s  = 15.000 × 0,3 =  4.500 writes/s

Estimated Redis miss reads/s        = 21.000 × 8% = 1.680 misses/s
~~~

Đây là **mô hình giả định**, chưa tính pipelines, retries, batch, invalidation, MGET/MSET, đa kết nối, query fan-out hoặc request coalescing. Trong Tair **QPS là command rate**, một API request có thể tạo nhiều commands; hệ số phải đo từ tracing/monitoring.

### 3.3. Tính băng thông theo payload và protocol overhead

Giả sử 21.000 GET/s, giá trị trung bình 1 KiB:

~~~text
Raw reply payload      = 21.000 × 1.024 B/s
                       = 21.504.000 B/s
                       ≈ 20,5 MiB/s
                       ≈ 172 Mbps decimal bandwidth

Nếu value p99 = 32 KiB và nhiều GET cùng lấy big value,
instantaneous bandwidth có thể lớn hơn mức trung bình rất nhiều.
~~~

Còn phải cộng **Redis protocol headers, request bytes, replication traffic, TLS/proxy overhead và các lệnh khác**. Quy đổi `bytes/s × 8` cho bits/s, chú ý Mb/MiB không tương đương.

Khi gần giới hạn network, latency có thể tăng dù CPU dưới 50%. Đừng dùng instance-level bandwidth trung bình thay cho **peak mỗi shard**.

### 3.4. Tính working set memory cho Redis

Một mô hình sơ bộ:

~~~text
N = 8.000.000 active keys
Average Redis key + value payload = 280 bytes
Base data payload = 8.000.000 × 280
                  = 2.240.000.000 bytes ≈ 2,09 GiB

Assumed per-key metadata overhead = 100 bytes/key (minh họa)
Metadata = 800.000.000 bytes ≈ 0,75 GiB

Estimated used memory = ≈ 2,84 GiB
Reserve for allocator fragmentation, buffers and growth = 40%
Target memory budget ≈ 2,84 / 0,60 ≈ 4,73 GiB
~~~

**100 bytes/key và 40% headroom chỉ là giả định để học tính toán**. Memory thực thay đổi theo Redis version, encoding, key lengths, hash/list structure, allocator, TTL, replicas và persistence buffers. Dùng **INFO memory**, Top Key Statistics và measured dataset để hiệu chỉnh.

Không nhân đôi primary memory rồi kết luận đó là usable cache capacity: **replica là bản sao dữ liệu nhằm availability/reads**, không thêm không gian key độc lập vào cùng logical dataset. Trong cluster, dung lượng mỗi data shard mới quyết định khả năng chứa keys được hash vào shard đó.

### 3.5. Tính TTL và số keys đang sống

Nếu có 50.000 unique cache entries mới/giây với TTL 60s, không trùng key và không eviction:

~~~text
Steady-state live keys ≈ creation_rate × TTL
                       ≈ 50.000 × 60 = 3.000.000 keys
~~~

Từ đây nhân average size và overhead để ước lượng memory. Nhưng key được **overwrite thường xuyên** không tăng số key; nonuniform arrivals và TTL distribution làm số keys sống khác mô hình.

Nếu 90% entries có TTL 1 phút và 10% entries TTL 24 giờ, **long-tail entries** có thể chiếm phần lớn memory. Cần tính theo phân phối TTL/size thay vì một giá trị trung bình duy nhất.

### 3.6. Headroom phải theo shard, không chỉ tổng cluster

Giả sử 4 data shards, mỗi shard 4 GiB usable limit:

~~~text
Data shard A: 3,8 GiB used  (95%)  ← rủi ro OOM/eviction
Data shard B: 1,2 GiB used  (30%)
Data shard C: 1,0 GiB used  (25%)
Data shard D: 1,0 GiB used  (25%)

Cluster total used = 7 GiB / 16 GiB = 43,75%
~~~

**43,75% tổng** trông an toàn, nhưng shard A đã gần trần. Theo Tair, các cảnh báo có thể kích hoạt từ **data node metric** dù dashboard instance average thấp. Nếu hash tag sai hoặc một big key sống trên A, thêm shard nhưng không đổi key distribution chưa chắc giải quyết được.

### 3.7. Phương pháp sizing qua nhiều giới hạn

Một thiết kế không thể chỉ đảm bảo một trong các giới hạn sau:

~~~text
Required capacity must pass all checks:
  memory_per_shard     <= maxmemory with safe headroom
  peak_qps_per_shard   <= tested sustainable QPS
  bytes_per_second     <= shard/proxy/network throughput
  connections         <= instance/proxy/client limits
  write/read CU        <= NoSQL table/partition throughput
  disk IOPS/storage    <= storage service limits
  recovery time/RPO    <= business requirements
  monthly cost         <= approved budget
~~~

**Thông số “Reference QPS”** trong catalog Tair/Redis là chỉ số tham khảo theo workload benchmark của nhà cung cấp, không phải QPS đạt p99 SLO của bất kỳ ứng dụng nào. Hãy benchmark với key distribution, value sizes, commands và TLS thật.

## 4. Tair/Redis: mô hình phân phối key và giới hạn hot key

### 4.1. Key → hash slot → shard

Redis Cluster thường có **16.384 hash slots**. Mỗi key được gán một slot, và slot thuộc một data shard. Cluster có thể phân phối slots giữa các shards khi resharding.

~~~mermaid
flowchart TB
    API["Spring Boot + Redis client"] --> ROUTER["Proxy hoặc cluster-aware client"]
    ROUTER --> SLOT["Key hash → slot"]
    SLOT --> A["Shard A"]
    SLOT --> B["Shard B"]
    SLOT --> C["Shard C"]
    SLOT --> D["Shard D"]
    A --> R1["Replica A (HA)"]
    B --> R2["Replica B (HA)"]
    C --> R3["Replica C (HA)"]
    D --> R4["Replica D (HA)"]
    HOT["hot key: course:123:summary"] -. "Một slot" .-> A
~~~

**Một key không bị cắt thành nhiều shards**. Nếu key `course:123:summary` nhận 30.000 GET/s, tất cả các requests đó thường hội tụ tại một shard sở hữu hash slot, dù có 16 shards khác không tải.

Hash tags trong tên key (phần trong dấu ngoặc nhọn kiểu `{course:123}`) buộc những keys cùng tag vào cùng hash slot để hỗ trợ multi-key operations. Đây là tính năng có ích nhưng **dùng tag quá rộng có thể tạo data skew**: `{all-courses}:123` và `{all-courses}:456` đều dồn cùng slot.

### 4.2. Standard, cluster, proxy và direct modes

| Kiến trúc/connection | Ý nghĩa | Chú ý khi scale |
| --- | --- | --- |
| Standard instance | Một logical data node (kèm HA tùy SKU) | Trần CPU/bandwidth từng node, không thể chia hot key |
| Cluster proxy mode | Proxy định tuyến tới data shards, client có thể kết nối kiểu standalone | Proxy cũng có bandwidth/connection quota |
| Cluster direct mode | Client xử lý Redis Cluster redirect/slots | Java driver phải cluster-aware |
| Read/write splitting | Phân tải reads tới replicas khi hỗ trợ | Có thể đọc dữ liệu chưa đồng bộ |
| Tair memory-optimized vs disk/persistent families | Hiệu năng, eviction, storage và giá khác | Không áp một eviction/default cho mọi SKU |

Theo tài liệu Tair cập nhật 2026, **cloud-native cluster không cho đổi proxy ↔ direct mode trực tiếp trên instance đang chạy**; cần tạo/khôi phục/migrate sang instance mới theo workflow và sửa client endpoint/driver. Trước khi scale phải xác nhận **cloud-native vs classic cluster**, edition và connection mode.

### 4.3. Scale số shard không phải fix mọi hotspot

Tair cho phép thêm shards cho cluster đủ điều kiện. Tuy nhiên:

- **Cloud-native** thêm shard có thể seamless về kết nối, nhưng latency dao động khi rebalance.
- **Classic cluster** có thể chuyển/migrate sang instance mới và gây transient disconnections hoặc trạng thái read-only ngắn.
- Thêm shard làm tăng aggregate capacity nhưng **không chia một hot key**.
- Khi giảm shards, data/slots migrate có thể gây connection interruption và tăng utilization các shards còn lại.
- Chi phí và limit shards khác nhau theo SKU.

Điều cần đo là **CPU/QPS/bandwidth/used memory của shard nóng nhất**, trước và sau scale, không chỉ tổng number of shards.

### 4.4. Big key và hot key khác nhau như thế nào?

| Đặc điểm | Big key | Hot key |
| --- | --- | --- |
| Định nghĩa thực tế | Lớn theo bytes hoặc members | Cao theo QPS/traffic |
| Ví dụ | Một Hash lưu 2 triệu learners | Một String 1KiB có 20.000 GET/s |
| Rủi ro chính | Memory skew, blocking commands, network bytes | CPU/network/connection skew, latency |
| Thường phát hiện bằng | Top Key Statistics large keys, offline key analysis | Top Key Statistics hot keys, app telemetry |
| Fix căn bản | Chia key, phân mảnh members, offload OSS | Cache L1/replicate read-only/split business key |
| Có thể cùng xảy ra? | Có | Có |

Một big key tạo traffic cao khi bị tải thường xuyên; một hot key nhỏ có thể gây hàng nghìn lượt mạng dù chiếm rất ít memory.

## 5. Phát hiện hot key, big key và lệch shard an toàn

### 5.1. Bắt đầu bằng công cụ Tair CloudDBA

Tài liệu **Top Key Statistics** cập nhật **25/08/2026** mô tả công cụ trong Tair console:

1. Mở **Tair (Redis OSS-Compatible) Console → Instances**.
2. Chọn region và instance đúng môi trường.
3. Vào **CloudDBA → Top Key Statistics / Real-time Key Statistics**.
4. So sánh **hot keys theo QPS**, large keys theo members/memory.
5. Xem **node/shard** mà key được truy cập và lịch sử trong phạm vi console hỗ trợ.
6. Đối chiếu **Performance Monitoring → Data Node** với proxy/instance metrics.

Các bản Tair/Redis có thể hỗ trợ hot key stats theo phiên bản khác nhau. Theo tài liệu 2026, ngưỡng nhận diện key nóng **có thể là 5.000 QPS** ở một số bản mới và điều chỉnh qua `hotkey-threshold`; bản cũ có ngưỡng khác. Đây là **ngưỡng công cụ đo**, không phải định nghĩa universal rằng 4.999 QPS luôn an toàn.

### 5.2. Console Real-time và Offline Key Analysis có phạm vi khác nhau

- **Real-time Top Key:** chỉ thu thập các keys đang được request; không quét tất cả keys.
- **Offline Full Key Analysis:** phân tích RDB backup để tìm dung lượng/TTL/distribution, không phải nguồn hot QPS real-time.
- Một số features không hỗ trợ mọi **Tair edition, Redis version hoặc disk-backed instance**.
- Sau instance restart/HA switchover, thống kê top keys có thể bị reset; thời điểm đọc dashboard phải được ghi nhận.

**Không dùng “Top 10 hot keys trống” làm bằng chứng không có hotspot** nếu collection bị reset hoặc loại instance không hỗ trợ.

### 5.3. Redis CLI chẩn đoán thấp rủi ro

Chỉ chạy trên **instance test hoặc production đã được phê duyệt**, dùng VPC-private endpoint, TLS/credential theo policy:

~~~bash
# Endpoint và credential lấy từ secret store, không ghi password vào command history.
# Lệnh INFO có thể bị hạn chế theo edition/ACL.
redis-cli -h "<tair-private-host>" -p 6379 INFO stats
redis-cli -h "<tair-private-host>" -p 6379 INFO memory
redis-cli -h "<tair-private-host>" -p 6379 INFO commandstats

# Tra cứu một key đã biết, không quét cả keyspace.
redis-cli -h "<tair-private-host>" -p 6379 TYPE "course:123:summary"
redis-cli -h "<tair-private-host>" -p 6379 STRLEN "course:123:summary"
redis-cli -h "<tair-private-host>" -p 6379 TTL "course:123:summary"
~~~

Ví dụ chỉ mang tính minh họa: Tair có ACL/endpoint/TLS khác nhau, và không mọi command được phép ở mọi architecture. Tránh đặt raw password vào `-a password` để không lộ trong shell history/process listing; sử dụng cơ chế credential/tunnel được đội bảo mật phê duyệt.

Các chỉ số tham khảo:

| Metric | Diễn giải |
| --- | --- |
| `keyspace_hits / keyspace_misses` | Hiệu quả hit theo Redis key lookups |
| `evicted_keys` | Key bị loại do memory pressure/eviction policy |
| `expired_keys` | Key hết hạn và được thu hồi |
| `used_memory` | Memory theo định nghĩa engine |
| `instantaneous_ops_per_sec` | Throughput engine tại thời điểm đo |
| `connected_clients` | Client connections, chưa đồng nghĩa concurrency SQL |
| `total_net_input_bytes/output_bytes` | Đo băng thông theo thời gian |
| Commandstats/slow logs | Phân bố lệnh và thời gian chậm |

### 5.4. Những lệnh có thể gây sự cố

**Không chạy trên production theo thói quen:**

- `KEYS *`: quét toàn bộ keyspace, có thể chặn event loop.
- `HGETALL` trên Hash cực lớn hoặc `LRANGE 0 -1` trên List lớn: kéo rất nhiều dữ liệu.
- `MONITOR` dài: thêm overhead mạng/CPU, lộ nội dung keys/commands.
- `DEBUG OBJECT` hoặc `MEMORY USAGE` tràn lan: tùy implementation/size có thể tăng áp lực.
- `FLUSHALL`/`FLUSHDB`: thao tác phá hủy dữ liệu.
- `DEL` một big key khổng lồ có thể block; dùng `UNLINK` khi version hỗ trợ và đã đánh giá impact.

`redis-cli --bigkeys`/`--memkeys`/`--hotkeys` có thể duyệt nhiều keys và tạo tải; chỉ dùng có đánh giá an toàn, phù hợp dataset/edition và ngoài peak. Ưu tiên console khi hoạt động.

### 5.5. Điều tra per-shard skew

Giả định monitoring:

~~~text
Shard A  CPU 92%  Memory 94%  QPS 38k  Bandwidth 95%
Shard B  CPU 17%  Memory 31%  QPS  6k  Bandwidth 15%
Shard C  CPU 12%  Memory 29%  QPS  5k  Bandwidth 13%
Shard D  CPU 10%  Memory 26%  QPS  5k  Bandwidth 12%

Instance average CPU: 32,75%
Instance average memory: 45%
~~~

Kết luận: nguy cơ không nằm ở aggregate capacity mà ở **Shard A**. Kiểm tra hot keys, big keys, hash tags và application source. Nếu “mua thêm shards” nhưng dữ liệu/traffic vẫn ở A, p99 có thể không đổi.

### 5.6. Slow logs không chứng minh key không nóng

Một key có 30.000 GET/s, mỗi GET chỉ mất 200 microseconds, có thể không xuất hiện trong slow log mặc định đặt threshold cao. **Tair slow logs chỉ ghi những lệnh vượt ngưỡng thời gian xử lý**; hot QPS và slow operations là hai trục khác nhau.

Phải kết hợp **Top Key Statistics, data-node CPU/QPS, network và business telemetry**, không chỉ tìm trong SlowLog.

## 6. Phân loại hotspot và cách chọn đối sách

~~~mermaid
flowchart TD
    A["High p99 / throttle / OOM"] --> B{"Phân bố lệch trên shard/partition?"}
    B -->|"Không"| C["Capacity thật hoặc SQL/client/network issue"]
    B -->|"Có"| D{"Một key/row có QPS lớn?"}
    D -->|"Có, chủ yếu GET"| E["L1 cache / coalescing / replicated hot reads"]
    D -->|"Có, chủ yếu WRITE"| F["Atomic update / sharded counters / idempotency"]
    D -->|"Không, key range hẹp"| G["Partition key redesign / salt / hash"]
    D -->|"Big key"| H["Split member sets / offload blob / UNLINK"]
    C --> I["Tune workload, scale instance, benchmark"]
    E --> J["Đo consistency, p99, node skew"]
    F --> J
    G --> J
    H --> J
    I --> J
~~~

**Chẩn đoán theo loại truy cập trước khi xử lý.** Replicate một hot key để đọc có thể hữu ích với dữ liệu bất biến, nhưng có thể gây sai lệch nghiêm trọng với số tồn kho, điểm số hay trạng thái thi đang được cập nhật liên tục.

## 7. Xử lý hot key đọc nhiều trên Tair

### 7.1. Tách mức độ nóng của business object khỏi database key

Giả sử khóa học `course:123` nổi tiếng, được 80% người dùng tìm kiếm. Nếu mọi request đều gọi:

~~~text
GET course:123:summary → một Redis slot → một shard
~~~

thì tăng số **application replicas** từ 10 lên 100 thậm chí có thể **làm Redis nóng hơn**, vì nhiều instance cùng gọi một key.

Đối sách ưu tiên:

1. Cache dữ liệu nhỏ/ít thay đổi tại **L1 cache trong mỗi ứng dụng**.
2. Giảm số request tới Redis bằng **request coalescing** trong một instance.
3. Sử dụng **stale-while-revalidate** khi business chấp nhận dữ liệu cũ ngắn hạn.
4. Cân nhắc **read/write splitting** nếu replica mode hỗ trợ và consistency cho phép.
5. Nếu cần, **replicate hot read-only key** sang các keys nằm trên những shard khác theo mapping đã kiểm chứng.
6. Giới hạn request hoặc bảo vệ backend bằng throttling/backpressure.

Đừng chọn replication cho dữ liệu nhạy cảm với tính nhất quán khi chưa có cơ chế cập nhật đồng bộ và versioning.

### 7.2. L1 Caffeine + L2 Tair + data source

~~~mermaid
flowchart TD
    CLIENT["Client"] --> APP["Spring Boot service"]
    APP --> L1{"L1 Cache Caffeine<br/>per process"}
    L1 -->|"Hit"| RESP["Return response"]
    L1 -->|"Miss"| L2{"L2 Tair"}
    L2 -->|"Hit"| FILL["Populate L1 with short TTL"]
    FILL --> RESP
    L2 -->|"Miss"| LOAD["Coalesce + load from RDS/NoSQL"]
    LOAD --> PUT["Populate L2 with TTL + jitter"]
    PUT --> FILL
~~~

L1 giảm latency và giảm QPS/egress tại Tair, nhưng không có consistency xuyên instances mặc định. Khi dữ liệu khóa học được cập nhật:

- Có thể **invalidate cache** theo event đáng tin cậy.
- Có thể dùng **version** trong key (`course:123:v42`) nếu writer/API biết version mới.
- Có thể giữ L1 TTL rất ngắn cho nội dung stale-tolerant.
- Với dữ liệu bảo mật/giá tiền/điểm số, không đọc stale tùy tiện.

Giả sử mỗi instance nhận 1.000 requests/s tới cùng hot key, có 50 app instances. Nếu L1 hit rate 98%:

~~~text
Without L1:  50 × 1.000 = 50.000 Redis GET/s
With L1:     50 × 1.000 × (1 - 0,98) = 1.000 Redis GET/s
Reduction:   98% Redis GET volume for this workload
~~~

Đây là mô hình kỳ vọng, cần đo warm-up, churn, TTL và cache key distribution. Một L1 cache phân tán không nhất quán vẫn có thể sai nghiệp vụ nếu không quản lý stale data.

### 7.3. Single-flight / request coalescing

Nếu 500 concurrent requests cùng thấy cache miss, thay vì 500 DB reads nên chỉ có một loader trong phạm vi phù hợp.

**Trong một JVM**, Caffeine `Cache.get(key, mappingFunction)` hoặc `AsyncLoadingCache` có thể coalesce loads theo key theo hợp đồng library, giảm thundering herd cục bộ.

**Giữa nhiều JVM/Pods**, local coalescing không đủ; có thể dùng distributed lock, bounded wait, stale return hoặc queue. Lock cần TTL/lease, owner token, timeout, exceptional path và idempotency, không đơn giản `SETNX` rồi quên release.

### 7.4. Phân tán key nóng bằng replicated copies

Giả sử dữ liệu `course:123:description` hầu như bất biến. Có thể tạo N bản sao:

~~~text
course:123:desc:copy:0
course:123:desc:copy:1
course:123:desc:copy:2
course:123:desc:copy:3
~~~

Client chọn một copy qua stable hash của user/request, nhằm phân tán GET đến nhiều hash slots. **Nhưng** 4 tên keys khác nhau không chắc chắn nằm ở 4 shards khác nhau; phải đo slot mapping và node traffic. Không dùng cùng hash tag như `{course:123}` cho tất cả copies vì chúng sẽ cùng slot.

**Rủi ro:**

- Một update phải cập nhật hoặc invalidate mọi copies.
- Trong khoảng đồng bộ, clients đọc khác version.
- Tăng memory và chi phí.
- Cache miss/hot reload ở N copies có thể làm DB bị burst.
- Tenant/authorization phải được giữ nguyên ở từng copy.

Tair docs khuyến nghị replicated hotkeys như **biện pháp khẩn cấp có đánh đổi consistency**, không phải mẫu mặc định cho mọi key. Với dữ liệu write-heavy, ưu tiên đổi data model.

### 7.5. Read replicas và consistency

**Read/write splitting** có thể cải thiện read-heavy throughput khi instance architecture hỗ trợ. Nhưng replication từ primary đến read-only nodes có độ trễ; với business đọc ngay sau ghi (điểm học viên vừa cập nhật) cần **strong-read path** hoặc nguồn authoritative.

Phân biệt:

- **Read-only cache key:** có thể chấp nhận bản stale trong vài giây hoặc phút.
- **Inventory/score/payment state:** phải kiểm tra correctness; không dựa trên một replica chưa đồng bộ.
- **Rate limiting/quota:** thao tác phải atomic tại điểm kiểm soát phù hợp, không “phát tán đọc quota cũ”.

### 7.6. Cách xác nhận hiệu quả

Đo trước/sau thay đổi:

| Chỉ số | Mục tiêu |
| --- | --- |
| Hot key GET/s trên Tair | Giảm, không chỉ chuyển từ shard này sang shard khác |
| Node CPU/bandwidth max | Giảm trên shard cũ và không tạo shard nóng mới |
| L1 hit rate | Tăng theo workload, có đánh giá stale |
| RDS fallback QPS | Không tăng do cache stampede |
| API p95/p99 | Cải thiện trong peak |
| Business freshness | Không vượt stale tolerance |
| Memory per shard | Không vượt budget do replicas |
| Cost/request | Có lợi khi cộng cả App L1 và Tair/DB costs |

## 8. Xử lý hotspot ghi: atomicity và phân đoạn counters

### 8.1. Tại sao hot write khó hơn hot read?

Nếu 20.000 học viên đồng thời tăng bộ đếm lượt xem bằng:

~~~text
INCR course:123:views
~~~

Redis xử lý atomically cho key trên một shard, nhưng **mọi ghi vẫn vào cùng key/slot**. Cache L1 không thể giảm các updates thật mà không ảnh hưởng độ đúng. Nhân bản key rồi cập nhật ngẫu nhiên vào một bản sao sẽ làm mất semantics nếu không aggregate.

### 8.2. Sharded counters cho dữ liệu có thể tổng hợp trễ

Thiết kế counter theo N buckets:

~~~text
course:123:views:bucket:00
course:123:views:bucket:01
...
course:123:views:bucket:15
~~~

Chọn bucket theo hash ổn định của eventId hoặc requesterId sao cho không tập trung vào một key. Với event count chính xác, sự kiện cần **unique event ID/idempotency** để retry không double count.

~~~text
Write path:
  bucket = hash(eventId) mod 16
  INCR course:123:views:bucket:<bucket>

Read path:
  SUM(GET 16 buckets)  -> approximate/live aggregate view
  or background aggregate into durable datastore periodically
~~~

**Đánh đổi:** đọc phải fan-out nhiều buckets, không còn một atomic counter tổng duy nhất nếu dùng thao tác rời. Nếu đọc cần toàn cục chính xác ngay tức thì, phải dùng cơ chế transaction/aggregation/linearization khác, có chi phí và latency. Không dùng thiết kế này cho **quản lý tồn kho, trừ tiền hoặc giới hạn slot thi** khi chỉ cộng tổng trễ.

### 8.3. Phân tán theo dữ liệu nghiệp vụ

Ví dụ leaderboard khóa học có một Sorted Set rất lớn `rank:global`. Thay vì mọi update vào một key:

- Tách leaderboard theo `courseId`, `semesterId` hoặc group nếu nghiệp vụ chấp nhận.
- Nếu vẫn cần global ranking, chạy batch aggregation hoặc dùng hệ thống phù hợp.
- Tránh `ZRANGE` toàn bộ millions members; giới hạn top N/page và sizes.
- Sử dụng `ZCARD`/`HLEN`/top key analysis để xác định big key trước khi thay.
- Dùng OSS cho blobs, không nhồi hàng MB video/PDF vào Redis strings.

### 8.4. Hot row khi nhiều workers ghi một status

Nếu 100.000 event cùng update row `exam:2026-11-29:active-count` trong Tablestore/Lindorm/MongoDB, dù phân bổ nhiều keys khác vẫn có một hot row.

Đổi sang **append-only events với partition key phân tán** và aggregate theo thời gian có thể cải thiện, nhưng phải xử lý:

- Idempotent event ingestion.
- At-least-once delivery từ queue.
- Event ordering và late arrivals.
- Aggregation checkpoints.
- Correctness khi khôi phục dữ liệu.
- Backpressure/throttling theo tenant.

**Không sử dụng sharded counter để bảo vệ điều kiện quan trọng cần atomic compare-and-set toàn cục** nếu không có cơ chế đảm bảo cuối cùng.

## 9. Cache avalanche, penetration và stampede

### 9.1. Ba lỗi thường bị đánh đồng

| Tình huống | Mô tả | Hệ quả |
| --- | --- | --- |
| **Cache penetration** | Hàng loạt request tới keys không tồn tại, luôn miss | Query RDS/NoSQL vô ích |
| **Cache breakdown / stampede** | Một hot key hết hạn, rất nhiều request cùng load lại | DB spike trên cùng object |
| **Cache avalanche** | Nhiều keys cùng hết TTL hoặc Redis instance không khả dụng | Đồng loạt cache miss, backend quá tải |
| **Hot key without miss** | Một key luôn hit nhưng GET/s quá cao | Một Redis shard/proxy nghẽn |
| **Big key** | Một value/collection quá lớn | Latency, bandwidth/memory cao |

### 9.2. TTL jitter cho phân phối thời điểm hết hạn

Nếu 1 triệu keys được nạp lúc 12:00 và TTL đúng 300 giây, chúng có thể cùng hết hạn lúc 12:05.

Thay vì `TTL = 300` cho tất cả, dùng:

~~~text
TTL = baseTTL + uniformRandom(0, jitter)
baseTTL = 300 seconds
jitter  = 0..90 seconds

Expiration spread over ~90 seconds instead of a single instant.
~~~

**Nhược điểm:** dữ liệu stale tolerance phải chấp nhận TTL tối đa 390 giây. Nếu nội dung chỉ được phép cũ tối đa 5 phút, chọn jitter ở biên thấp hơn hoặc giảm base TTL, không để “random TTL” phá quy tắc nghiệp vụ.

### 9.3. Negative caching và Bloom filters

Khi người dùng gõ một course ID không tồn tại, có thể cache **not-found result** với TTL rất ngắn, ví dụ 10–30 giây:

~~~text
GET course:999999 → cache miss
RDS SELECT ... → 0 rows
SET course:999999:summary "<missing>" EX 15
Subsequent GETs → return 404 without hitting RDS
~~~

Một **Bloom filter** có thể giúp từ chối nhanh keys chắc chắn không tồn tại nếu dataset và update policy phù hợp. Nhưng nó có **false positives**, không có false negatives khi được quản lý đúng, và cần cơ chế bổ sung khi dữ liệu mới được tạo.

Không cache 404 quá lâu khi record mới có thể xuất hiện; không dùng negative caching để làm lộ sự tồn tại của dữ liệu nằm ngoài quyền tenant. Phải kiểm tra authorization trước cache lookup khi key hoặc response có dữ liệu riêng tư.

### 9.4. Stale-while-revalidate và soft TTL

Hai mốc có thể tồn tại:

~~~text
hard TTL = 10 minutes  (Redis key expiry)
soft TTL = 2 minutes   (metadata inside cached value)

Before soft TTL: return cached value.
After soft TTL, before hard TTL:
  return stale only if business allows,
  one loader refreshes in background.
After hard TTL: cache miss, bounded refresh / fallback.
~~~

Thiết kế phải có:

- **Không trả stale** với điểm số/credit/authorization cần strict consistency.
- Giới hạn số stale responses khi backend thực sự mất.
- Last successful refresh timestamp/metrics.
- Event-driven invalidation nếu dữ liệu cập nhật quan trọng.
- Versioned serialization để tránh cache objects schema cũ sau release.

### 9.5. Request coalescing và distributed lock

Một cách giảm database stampede khi Redis miss:

~~~text
Request A: cache miss → acquire lock key:load:course:123
Request B: cache miss → lock busy → wait briefly / use stale
Request C: cache miss → lock busy → wait briefly / use stale
Request A: load DB, put Redis, release own lock
B and C: read refreshed cache
~~~

**Lock phải có TTL và owner token** để không bị giữ vĩnh viễn hoặc xóa nhầm lock của loader khác. Khi lock holder chết, request khác cần cơ chế fallback có giới hạn để tránh tất cả cùng đánh DB. Ví dụ Redis semantics:

~~~text
SET lock:course:123 <unique-token> NX PX 5000
~~~

Khi unlock, phải so sánh token atomically, không chỉ `DEL lock:course:123`:

~~~lua
-- EVAL script minh họa, không chạy trên production nếu chưa review.
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
~~~

**Đây là một lock nhẹ để chống stampede cache**, không thay thế hệ thống consensus/transactions cho xử lý nghiệp vụ critical. Nếu loader chạy lâu hơn TTL rồi một loader khác lấy lock, có thể hai loaders chồng lấn; cần version check, fencing hoặc bỏ cập nhật stale theo threat model.

### 9.6. Rate limiting và circuit breaker

Khi Tair/NoSQL backend bị overload:

- Giới hạn request rate ở API gateway/SAE/ACK layers.
- Đặt concurrency caps và backpressure; giảm retry storm.
- Chỉ trả stale response với thông tin được phép cũ.
- Fallback tới RDS **có giới hạn**; cache outage không nên đẩy toàn bộ 50.000 QPS vào một RDS 500 QPS.
- Circuit breaker bảo vệ downstream và trả 429/503 có Retry-After phù hợp.
- Dùng **tenant-specific quotas** để một lớp học/khách hàng không chiếm hết tài nguyên.

**Không coi rate limiting là tăng capacity**. Nó kiểm soát thiệt hại; sau đó vẫn phải sửa key distribution hoặc nâng thiết kế.

## 10. Spring Boot: ví dụ cache-aside với TTL jitter

### 10.1. Kiến trúc Java

Ứng dụng dùng **Spring Data Redis** với `StringRedisTemplate`, RDS với `JdbcTemplate`, không lưu file học viên lớn trong cache.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant API as Spring Boot
    participant C as Tair Redis
    participant DB as RDS
    U->>API: GET /courses/123/summary
    API->>C: GET course:123:summary
    alt Cache hit
       C-->>API: JSON/text summary
       API-->>U: 200 summary
    else Cache miss
       API->>DB: SELECT summary WHERE id=123
       DB-->>API: row or none
       API->>C: SET summary with TTL jitter
       API-->>U: 200 / 404
    end
~~~

### 10.2. Đoạn Java có thể tích hợp

Giả định Java 17+, Spring Boot 3.x, Spring Data Redis và Spring JDBC. Dùng class này với một bảng `course(id, summary)` ở RDS lab:

~~~java
package com.example.learning.cache;

import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class CourseSummaryCacheService {
    // Lab only. In production, use a versioned typed envelope to avoid sentinel collision.
    private static final String NOT_FOUND = "<cache:not-found>";

    private final StringRedisTemplate redis;
    private final JdbcTemplate jdbc;

    public CourseSummaryCacheService(StringRedisTemplate redis, JdbcTemplate jdbc) {
        this.redis = redis;
        this.jdbc = jdbc;
    }

    public Optional<String> getSummary(long courseId) {
        String key = "course:" + courseId + ":summary";
        String cached = redis.opsForValue().get(key);
        if (cached != null) {
            return NOT_FOUND.equals(cached)
                ? Optional.empty()
                : Optional.of(cached);
        }

        String value = jdbc.query(
            "SELECT summary FROM course WHERE id = ?",
            ps -> ps.setLong(1, courseId),
            rs -> rs.next() ? rs.getString(1) : null
        );

        if (value == null) {
            redis.opsForValue().set(
                key, NOT_FOUND, Duration.ofSeconds(15)
            );
            return Optional.empty();
        }

        long ttlSeconds = 300 + ThreadLocalRandom.current().nextLong(91);
        redis.opsForValue().set(
            key, value, Duration.ofSeconds(ttlSeconds)
        );
        return Optional.of(value);
    }
}
~~~

**Ý nghĩa:** cache-aside, negative caching 15 giây và jitter 0–90 giây cho cache data. **Giới hạn cố ý của ví dụ:**

- Chưa có authentication/tenant key, chỉ dùng dữ liệu công khai trong lab.
- Chưa có **single-flight/distributed lock**. Khi hot key hết hạn, nhiều requests vẫn có thể đồng thời query RDS.
- Chưa có **fallback/circuit breaker** khi Tair timeout; production phải xác định có fail-open đến DB với rate limit hay trả lỗi.
- NOT_FOUND sentinel có khả năng trùng nội dung thực tế; production cần dùng **typed envelope**/schema version hoặc metadata phân biệt.
- Chưa có invalidation khi course summary cập nhật. Gắn TTL dài hơn mức stale cho phép là sai nghiệp vụ.
- Query trả String; khi schema có nullable `summary` cần phân biệt “row không tồn tại” và “row tồn tại nhưng summary NULL”.
- Phải kết nối Redis qua private endpoint/TLS nếu có; không hard-code secrets.

### 10.3. Phân tầng thêm local cache

Có thể dùng Caffeine `Cache<String, CachedEnvelope>` trước Tair, với TTL ngắn và maximumSize/maximumWeight được chọn theo memory budget của JVM.

~~~text
Request:
  L1 Caffeine (short TTL, e.g. 1–5s)
  → L2 Tair (TTL 5–6.5 minutes)
  → RDS data source
~~~

**1–5 giây chỉ là ví dụ cho course summary có stale tolerance**, không áp cho permission checks hoặc điểm số thi cần strong consistency. Theo dõi **L1 hit ratio, Redis misses, RDS fallback QPS và stale age** để biết liệu cấu hình có thực sự giảm hotkey load.

### 10.4. Spring Data Redis cluster connection

Với Tair cluster:

- **Proxy mode:** endpoint và driver có thể dùng cách kết nối gần giống standalone nhưng phải tuân thủ hướng dẫn Tair.
- **Direct mode:** dùng cluster-aware client (ví dụ Lettuce/Jedis cluster support), handle slot redirects.
- Không giả định có thể đổi connection mode tại chỗ.
- Redis password/ACL và TLS version phải được cấu hình theo policy.
- Pool limits cần dựa trên số SAE/ACK application instances × connections mỗi instance; không tạo TCP connection mới cho từng API call.

### 10.5. Hành vi khi Tair không sẵn sàng

~~~text
GET cache throws timeout
  → circuit breaker / rate limit evaluates fallback
  → if fallback permitted, query RDS with bounded concurrency
  → else return graceful degraded response / 503
  → do not retry Redis 20 times per HTTP request
~~~

Không “nuốt” lỗi cache rồi tự động đánh thẳng RDS với concurrency không giới hạn. Một outage Tair có thể làm RDS bị quá tải, biến sự cố tạm thời thành outage toàn hệ thống.

## 11. Tablestore: capacity units và thiết kế partition key

### 11.1. Range partitioning và cột đầu tiên

Tablestore wide table dùng **cột primary key đầu tiên làm partition key**. Service tự chia dữ liệu theo partition-key ranges, nhưng các rows có cùng giá trị partition key có thể **không phân tán rộng hơn bằng split ở phần key phía sau**.

Ví dụ dữ liệu bài nộp:

~~~text
BAD first primary key:
  timestamp = 2026-11-29T10:01:00Z
  student_id = 1001
  assignment_id = 31

NEXT:
  timestamp = 2026-11-29T10:01:01Z
  student_id = 1002
  assignment_id = 31

All writes at current time → upper end of sorted key range.
~~~

Tài liệu Tablestore **Table design best practices** cập nhật **22/06/2026** khuyến nghị tránh timestamp tăng dần làm partition key khi workload ghi liên tục; sử dụng trường phân bố hơn như user/device/order ID hoặc hash prefix/bucketing.

### 11.2. Mẫu key phù hợp nghiệp vụ

Giả sử truy vấn phổ biến: “tất cả bài nộp của học viên 1001 trong một học kỳ”.

~~~text
PartitionKey: student_id = 1001
Sort/second key: submission_time = 2026-11-29T10:01:00Z
Third key: assignment_id = 31
~~~

Ưu điểm: dữ liệu mỗi học viên được group, scan theo thời gian trong phạm vi một học viên thuận tiện. Rủi ro: học viên/tenant đặc biệt có rất nhiều writes có thể tạo hot partition-key value. Theo dõi **cardinality, access frequency và bytes per partition key value**, không chọn theo tên trường đẹp.

### 11.3. Tài liệu hướng dẫn giữ một partition-key value dưới ~10 GB

Tablestore đề xuất tránh lưu quá **10 GB dữ liệu cho cùng một giá trị partition key** vì tất cả rows cùng value có thể không được split further theo cách kỳ vọng. Đây là **best-practice threshold**, không phải hard quota universal.

Nếu một tenant trường học có 200 GB dữ liệu, không nên dùng một partition key value `schoolId=abc` cho toàn bộ hồ sơ:

~~~text
BAD:
  partition_key = school_abc

BETTER:
  partition_key = school_abc#bucket_00
  ...
  partition_key = school_abc#bucket_15
~~~

**Bucket phải thực sự phân tán requests**. Chỉ gắn suffix cố định theo school ID thì mọi rows cùng school vẫn nằm trong một bucket; cần hash theo `studentId`, `eventId` hoặc một field có nhiều giá trị. Query theo toàn school phải đọc nhiều buckets rồi hợp nhất kết quả.

### 11.4. Hash prefix, bucketing và trade-off range query

~~~text
Original:
  partitionKey = timestamp (monotonically increasing)

Candidate:
  partitionKey = hash(eventId) % 16
  sortKey      = timestamp + eventId
~~~

Mẫu mới phân phối writes qua 16 buckets, nhưng query “đọc mọi event từ 10:00 đến 10:05” phải **fan-out 16 partitions**, merge/sort kết quả hoặc dùng Search Index/timeseries feature. Cần đo cả **write throughput** và **read amplification**, không chỉ giảm hotspot write.

Nếu cần per-student timeline, có thể dùng **studentId + time** làm compound key hoặc index song song, nhưng tránh tạo quá nhiều secondary indexes không có nhu cầu vì mỗi index làm tăng write/storage cost.

### 11.5. Read/write CU

Theo tài liệu Tablestore **Basic concepts** và **Reserved read/write throughput** cập nhật **2026**:

- **1 read CU** tương ứng đọc một row kích thước tới **4 KiB** trong mô hình tính CU cơ bản; kích thước lớn hơn được làm tròn lên.
- **1 write CU** tương ứng ghi một row tới 4 KiB, làm tròn tương tự.
- Công thức CU thực tế còn phụ thuộc operation, consistency và features; dùng SDK/console measurement để xác minh.
- **Reserved CUs** (với high-performance instances hỗ trợ) là throughput cam kết/giây của bảng và **tính phí ngay cả khi không dùng** nếu >0.
- **On-demand CU** phản ánh usage vượt reserved, có giá và hạn chế khác.

Ví dụ giả định:

~~~text
Incoming rows written per second = 2.000
Serialized row size = 6 KiB
Rounded write CU/row = ceil(6 / 4) = 2 CU

Estimated write throughput = 2.000 × 2 = 4.000 write CU/s.

Peak 3× = 12.000 write CU/s before retry/index/overhead.
~~~

Đây là **ước lượng đơn giản**, chưa tính operation-specific formulas, row versions, secondary indexes và retry amplification. Không dùng nó như hóa đơn đã được xác nhận.

### 11.6. Reserved CU không chữa được hot partition

Tại high-performance instance:

~~~text
Table provisioned reserved write = 20.000 CU/s
Total observed write = 6.000 CU/s

But a single partition key suddenly receives 11.000 CU/s.
=> May see throttling/error although table total is below 20.000 CU/s.
~~~

Tài liệu Tablestore nêu trường hợp **một partition key tiêu thụ vượt 10.000 CU/s** có thể phát sinh `OTSCapacityUnitExhausted` trong mô hình on-demand. **Đó không phải target an toàn cho mọi operation**, cũng không có nghĩa mọi table được đảm bảo 10.000 CU/s cho mỗi key.

Khi xảy ra lỗi:

1. Xem rate và distribution theo partition key.
2. Kiểm tra top tenants/events và key design.
3. Giảm burst/retries bằng exponential backoff có jitter.
4. Dùng bucketing/salting thực sự phân tán writes.
5. Rà soát reserved CU khi tổng throughput cũng thiếu.
6. Kiểm thử read fan-out và chi phí sau đổi.

### 11.7. Lưu ý một table mới

Theo tài liệu Tablestore, **table mới bắt đầu với một partition** rồi được split khi dữ liệu tăng và điều kiện đáp ứng. Nếu import dữ liệu lớn ngay khi table mới tạo, có thể tạo hotspot trước khi hệ thống tự phân tán. Thiết kế partition key và quá trình warm-up/import pacing phải được tính từ đầu.

### 11.8. Retention, secondary indexes và cost

Capacity model cho Tablestore phải cộng:

- Base table size × số versions/retention.
- Secondary index và Search Index sizes.
- Read/write CUs của API operations và indexes.
- On-demand burst và reserved throughput.
- Data transfer/logging/backups theo dịch vụ.
- Scan/fan-out read cost khi phải query N buckets.

Không dùng Tablestore reserved CU như RAM capacity hoặc RDS compute units; đây là hệ thống metering khác.

## 12. Lindorm wide table: region planning và tránh tail hotspot

### 12.1. Range regions và cơ chế split

Theo tài liệu **Lindorm wide table design best practices** cập nhật năm 2026, dữ liệu được chia thành **regions** là những khoảng row-key liên tiếp và phân phối lên các nodes. Khi region lớn (mức tham khảo mặc định khoảng **8 GB**) hoặc xuất hiện hotspot theo chính sách, hệ thống có thể **split region** rồi di chuyển phần mới đến node khác.

~~~mermaid
flowchart TB
    WRITES["Incoming wide-table writes"] --> ROUTE["Row-key range lookup"]
    ROUTE --> RA["Region A: 0000..3fff"]
    ROUTE --> RB["Region B: 4000..7fff"]
    ROUTE --> RC["Region C: 8000..bfff"]
    ROUTE --> RD["Region D: c000..ffff"]
    RA --> N1["Lindorm Node 1"]
    RB --> N2["Lindorm Node 2"]
    RC --> N3["Lindorm Node 3"]
    RD --> N4["Lindorm Node 4"]
    HOT["Sequential timestamps increasing"] -. "tail range" .-> RD
~~~

**Split tự động không chữa mọi loại hotspot**: nếu mọi lần ghi mới luôn rơi vào key lớn nhất, sau khi tách region, những lần ghi tương lai vẫn rơi vào **region ở cuối range**. Thiết kế key kém có thể khiến cluster nhiều nodes nhưng một node nhận gần hết writes.

### 12.2. Single-row, range và incremental hotspots

| Loại | Ví dụ | Vì sao nguy hiểm | Cách đổi thiết kế |
| --- | --- | --- | --- |
| **Single-row** | Một row `global:activeUsers` bị cập nhật 30.000 lần/s | Không thể split một row ra các regions | Sharded counters/event log, aggregate |
| **Range** | Mọi writes cùng thuộc `tenantA#dateToday` | Cùng region hoặc vài adjacent regions | Thêm distributed prefix/buckets |
| **Incremental tail** | `timestamp`/auto-increment ID là thành phần đầu row key | Mọi writes chạy tới cuối key range | Dùng hash/user/device prefix trước time |
| **Large single partition** | Một customer có hàng tỷ events trong một range | Memory/disk/load skew | Composite row key và planned partitioning |
| **Hot scan** | Quét toàn bộ rows mới nhất liên tục | Một range nhận read QPS quá cao | Read cache, indexes, query partitioning |

### 12.3. Thiết kế row key theo cách truy vấn

Ví dụ telemetries từ thiết bị học trực tuyến:

~~~text
BAD:
  rowKey = timestampMillis + "#" + deviceId

GOOD for per-device timeline:
  rowKey = hashPrefix(deviceId) + "#" + deviceId + "#" + timestampMillis
~~~

Với mẫu thứ hai, thiết bị khác nhau phân bố đều hơn, và mỗi thiết bị vẫn có thứ tự thời gian trong một prefix. **Một thiết bị cực nóng vẫn có thể gây hotspot**, vì toàn bộ các events của nó chia sẻ prefix; khi đó cân nhắc phân phối thêm theo eventId/time-bucket và truy vấn fan-out.

**Quy tắc:** key phải đồng thời phục vụ **phân tán writes** và **mẫu truy vấn chủ đạo**, không chỉ chọn một phép hash ngẫu nhiên rồi bắt mọi truy vấn scan toàn cluster.

### 12.4. Pre-splitting và bulk import

Đối với workload tạo table rồi import hàng trăm GiB ngay, region split reactive có thể không theo kịp. Tài liệu Lindorm gợi ý:

- Với SQL/HBase API, số pre-split regions khởi đầu **nodes × 4** như một điểm tham khảo.
- Khi bulkload, có thể ước lượng pre-split theo **data GiB / 8**.
- **Không phải càng nhiều regions càng tốt**: nhiều regions tăng metadata/scheduling cost.
- Split boundaries phải khớp **thực tế phân phối key**; tạo 64 regions nhưng keys đều nằm ở cuối vẫn không giải quyết.
- Theo dõi region count, per-node load và balance actions sau import.

Các công thức là **gợi ý từ tài liệu cho một số workflow**, cần điều chỉnh theo version/edition, data skew và experiment. Không sử dụng chúng như một product guarantee.

### 12.5. Đổi row key có thể cần migration

Không giả định có thể bấm “thay primary key” trên bảng Lindorm đang có hàng tỷ rows mà không ảnh hưởng data:

1. Xác định key mới và các queries cần hỗ trợ.
2. Tạo table/index mới theo schema được duyệt.
3. Backfill old→new có **rate limit**, checksum/count verification.
4. Dùng CDC/dual-write/outbox theo yêu cầu consistency.
5. So sánh readers trong giai đoạn migration, ghi lag.
6. Chuyển readers, rồi writers, có rollback window.
7. Dọn bảng cũ chỉ khi data retention/backup đã bảo đảm.

Một lần migration không kiểm soát có thể gây **hotspot mới** trên data ingestion và tốn nhiều IOPS/network.

## 13. MongoDB: shard key là quyết định năng lực mở rộng

### 13.1. Shard key chọn phân phối dữ liệu

**ApsaraDB for MongoDB** có mô hình replica set và sharded cluster. Với sharded cluster, collection được phân phối theo shard key/chunk tới shards. Tài liệu Alibaba Cloud **Configure sharding to maximize the performance of shards** (04/08/2026) khuyến nghị chọn key có:

- **High cardinality**: nhiều giá trị khác nhau.
- **Low frequency**: không một giá trị duy nhất chiếm hầu hết requests.
- **Non-monotonic**: tránh key cứ tăng dần làm ghi vào một chunk/shard cuối.
- **Query locality hợp lý**: phần lớn queries có filter theo shard key để tránh scatter-gather.

### 13.2. Range sharding và hashed sharding

| Mô hình | Lợi ích | Rủi ro |
| --- | --- | --- |
| Range shard key | Query theo khoảng key có thể target shards tốt | Monotonic key tạo insert hotspot |
| Hashed shard key | Phân tán giá trị keys tăng/giảm đều hơn | Range queries cần scatter-gather |
| Compound shard key | Dùng nhiều chiều tenant/user/time | Ordering các trường và cardinality quyết định skew |
| Shard key thấp cardinality | Dễ thiết kế ban đầu | Hot values/chunks không thể chia hiệu quả |

Một shard key kiểu `createdAt` tăng đều thường không phù hợp writes liên tục theo range strategy. Một key kiểu `studentId` có cardinality cao có thể phân tán hơn, nhưng nếu một “global service user” sở hữu 80% dữ liệu, vẫn xảy ra hot key.

### 13.3. Ví dụ schema document và sự phân phối

~~~json
{
  "_id": "evt_20261129_0001234",
  "schoolId": "school_42",
  "studentId": "student_1001",
  "eventTime": "2026-11-29T09:00:00Z",
  "kind": "COURSE_OPENED"
}
~~~

Các shard key candidates:

- `{ eventTime: 1 }`: thường có nguy cơ hot ở range mới nhất.
- `{ studentId: "hashed" }`: có thể phân đều writes/reads theo student; range scan toàn lịch sử phải xem query plan.
- `{ schoolId: 1, studentId: 1 }`: có thể grouping theo trường học, nhưng hot school vẫn cần phân tích.
- Một hash theo event ID phân đều writes nhưng query theo school/time có thể scatter-gather.

**Cùng một schema có thể tốt hoặc tệ tùy workload**. Phải xem truy vấn phổ biến, multi-tenant distribution, document sizes, indexes, sharding constraints và cost.

### 13.4. Jumbo chunks và unsplittable keys

Tài liệu ApsaraDB for MongoDB về thêm/bớt shards cảnh báo rằng **jumbo chunk** có thể không split được khi nhiều documents dùng cùng shard key value. Thêm shards không tự di chuyển một chunk không thể split.

Hướng xử lý đúng:

1. Kiểm tra chunk distribution/balancer logs và shard utilization.
2. Xác định chunks splittable vs unsplittable.
3. Tối ưu shard key, bổ sung suffix với **refineCollectionShardKey** (theo điều kiện phiên bản), hoặc **reshardCollection** khi version hỗ trợ và đã lập kế hoạch.
4. Chạy trong low-traffic window; migration/balancer tiêu thụ CPU/network/disk.
5. Giữ backup, monitor lag/queries và có fallback.

Theo tài liệu, **MongoDB 4.4+** có lệnh refine shard key (bổ sung suffix), **5.0+** có `reshardCollection`, nhưng availability trên **managed Alibaba Cloud edition/major version** cần kiểm tra riêng. Không chạy resharding trực tiếp trên production chỉ vì upstream có lệnh.

### 13.5. Balancer không thay key model

Balancer cân bằng chunks và data size giữa shards, **không bảo đảm balancing theo QPS** nếu một chunk nhận gần hết requests hoặc một shard key value không thể chia. Khi thấy một shard CPU 95% và shards khác 20%, đo hot collections/key values/query patterns trước khi thêm node.

## 14. Kết hợp cache và nhiều NoSQL stores trong một hệ thống

### 14.1. Phân chia nguồn dữ liệu chính và cache

~~~mermaid
flowchart TD
    USER["Học viên/giảng viên"] --> API["Spring Boot API trên ACK/SAE"]
    API --> L1["L1 Cache Caffeine"]
    L1 --> TAIR["Tair Redis OSS-compatible"]
    TAIR --> RDS[("RDS authoritative courses/grades")]
    API --> TS[("Tablestore learner events")]
    API --> LIND[("Lindorm time-series/wide table")]
    API --> MONGO[("MongoDB flexible documents")]
    API --> OSS[("OSS files/video blobs")]
    EVENTS["EventBridge / RocketMQ / MNS"] --> WORK["Async workers"]
    WORK --> TS
    WORK --> LIND
    WORK --> OSS
~~~

Sơ đồ minh họa lựa chọn, **không phải yêu cầu mọi dự án phải dùng cả Tablestore, Lindorm và MongoDB**. Nhiều stores tăng độ phức tạp vận hành/consistency. Chỉ chọn sản phẩm khi tính chất dữ liệu cần thiết.

### 14.2. Chọn store theo access pattern

| Nhu cầu | Giải pháp thường cân nhắc | Không phù hợp nếu |
| --- | --- | --- |
| Low-latency key lookup / short TTL | Tair/Redis | Dùng làm nguồn duy nhất của dữ liệu học viên quan trọng mà không có persistence/backup |
| Wide table với read/write CU | Tablestore | Primary key thiết kế có hot single value |
| High-ingest wide table/time-series | Lindorm | Ghi tất cả records vào row-key tail duy nhất |
| Flexible documents, nested records | MongoDB | Shard key có cardinality thấp, high-write monotonic range |
| Transactional grades/payment | RDS / transactional engine phù hợp | Dùng eventual/stale cache như authoritative ledger |
| Video/PDF/blob | OSS | Nhồi vào Redis big Strings |

**Không đổi database chỉ vì hot key** nếu root cause nằm trong cache key layout hoặc client retry storm.

### 14.3. Cache-aside và việc invalidation

Khi Spring Boot cập nhật tóm tắt khóa học ở RDS:

~~~text
1. Begin/commit RDS transaction.
2. Publish domain event with courseId/version through reliable outbox.
3. Consumer invalidates or updates Tair key.
4. L1 caches expire quickly or receive invalidation/version event.
5. Clients that need strong consistency read writer/authoritative source.
~~~

**RDS commit và Redis delete không phải một distributed atomic transaction**. Nếu Redis invalidation thất bại, dữ liệu cũ vẫn có thể được đọc; cần outbox retries, TTL bound và monitoring. Với dữ liệu thật sự strict consistency, đừng dựa vào eventual invalidation để bảo đảm policy/grade correctness.

### 14.4. Multitenancy và hotspot fairness

Một tenant/trường học có 100.000 users có thể tạo 80% traffic. Nếu key design chỉ dựa `schoolId`, nó có thể làm cả partition nóng.

Cần:

- Rate limit và concurrency budget **per tenant**.
- Phân phối per student/event khi business cho phép.
- Giám sát top tenants nhưng bảo vệ identifiers/PII trong logs.
- Tenant-aware cache keys khi dữ liệu có phân quyền.
- Cân nhắc isolate tenant lớn ra pool/instance riêng nếu ảnh hưởng SLO người khác.
- Không dùng một global hotspot lock cho toàn bộ tenants.

### 14.5. Event ingestion và queues

Đối với sự kiện click/telemetry:

- Queue/broker có thể hấp thụ burst, nhưng producer backlog vẫn phải có giới hạn.
- Worker concurrency phải cân bằng với write CU / partitions của data store.
- Dùng idempotency keys để at-least-once delivery không nhân dữ liệu.
- Tránh order key/partition key luôn bằng `global`.
- Theo dõi lag, retry, dead-letter queue và data freshness.

Một queue không làm tăng thông lượng ghi cuối của một hot partition; nó chỉ giúp **đệm tải** và điều phối tốc độ ở downstream.

## 15. Capacity test và mô phỏng hot distribution

### 15.1. Ba phân phối tải cần kiểm thử

**Uniform:** mọi keys nhận traffic gần bằng nhau, phù hợp đo baseline upper bound hệ thống khi cân bằng.

**Zipf-like / skewed:** top keys nhận phần lớn traffic; mô phỏng khóa học nổi tiếng, thông báo thi hoặc livestream.

**Temporal burst:** traffic tăng vọt khi chuông thi bắt đầu hoặc job batch phát nổ, kết hợp TTL hết cùng lúc.

~~~text
Total cache GET = 20.000 QPS

Uniform:
  10.000 keys, mỗi key ~2 GET/s

Skewed:
  hot key       = 12.000 GET/s (60%)
  other keys    =  8.000 GET/s (40%)

Even with the same total QPS, shard CPU/p99 can differ greatly.
~~~

### 15.2. Kịch bản test có kiểm soát

| Test | Tác dụng | Dấu hiệu cần đo |
| --- | --- | --- |
| Uniform GET | Đo aggregate throughput theo keyspace bình thường | Node QPS/CPU/latency distribution |
| Single hot GET | Phát hiện một shard nóng | Max shard CPU, p99, timeout |
| Big key read | Đo bytes/network và large value cost | Bandwidth, response bytes, memory |
| TTL synchronized expiry | Mô phỏng avalanche | Miss QPS, RDS fallback, 5xx |
| Jittered TTL | Đo khả năng giảm synchronized misses | Miss spread, DB peak giảm |
| L1 Caffeine on/off | Đo Redis QPS giảm | L1 hit, Redis hot key GET/s |
| Hot counter writes | Đánh giá atomic single-key bottleneck | Command latency, shards |
| Tablestore sequential timestamp | Đo tail hotspot | Partition throttling/`OTSCapacityUnitExhausted` |
| Tablestore hash-bucket keys | Đo spread và fan-out reads | Write CU, read CU, p99 |
| MongoDB shard key skew | Đánh giá mongos/balancer | Per-shard CPU/chunks/migrations |
| Simulated instance restart | Xác minh cache loss/fallback safety | DB spike, warm-up, recovery time |

**Không tạo tải vào production khi chưa có kế hoạch và quota**. Dùng instance lab, dataset giả, giới hạn RPS và tự dừng nếu error budget/chi phí vượt ngưỡng.

### 15.3. Không dựa vào average latency

Với một cache bình thường:

~~~text
p50 = 1 ms
p95 = 4 ms
p99 = 100 ms
mean = 5 ms
~~~

Average 5ms có thể che giấu 1% request bị ảnh hưởng nghiêm trọng. Chọn SLO về **p95/p99**, error rate, freshness và max shard utilization; kiểm tra timestamp granularity khi CloudMonitor chỉ cung cấp dữ liệu aggregate.

### 15.4. Capacity envelope theo nhiều chiều

Giả định một instance Tair có spec reference QPS 100k. Không nên đặt mục tiêu “sử dụng đúng 100k QPS” nếu workload có big values và hot key; cần xác định **measured sustainable envelope**:

~~~text
At p99 <= 10ms and timeout <= 0.1%:
  uniform 1KiB GET      : 70k QPS
  80%-one-key 1KiB GET : 18k QPS
  10KiB GET             : 16k QPS
  writes + persistence  : 22k OPS

All measurements are synthetic examples, NOT Alibaba Cloud guarantees.
~~~

Mỗi workload shape cho capacity khác. Lập kế hoạch dựa trên **kịch bản tệ nhất có xác suất đáng kể**, không một con số brochure.

### 15.5. Kiểm chứng data correctness sau test

Đo performance là chưa đủ:

- Cache stale age <= tolerance?
- Writes có bị mất/trùng khi retry?
- Sharded counters có lệch tổng?
- Tablestore salted keys có thể query đủ các buckets không?
- MongoDB scatter queries có làm p99 xấu đi?
- After failover, clients reconnect đúng?
- PII/tenant separation có còn an toàn?
- Billing có vượt test budget không?

## 16. Scale topology và rủi ro migration

### 16.1. Tair: scale capacity theo đúng bottleneck

Khi memory/shard hoặc QPS/node không đủ:

1. Xác nhận **cloud-native vs classic cluster**.
2. Xác định **hot key/big key** trước khi thêm shards.
3. Với memory pressure đều khắp, tăng instance/shard memory có thể cần.
4. Với reads có thể stale, read/write splitting có thể cải thiện.
5. Với bandwidth bottleneck, cần xem cả **proxy bandwidth, data-node bandwidth, client payload size**.
6. Nếu thêm shards, đo **resharding, latency jitter và failover**.
7. Xem connection-mode compatibility và cost.

Tài liệu **Change the shard count of a cluster instance** ngày 21/07/2026 phân biệt:

- **Cloud-native:** add shards trên instance hiện tại, tự rebalance; có thể có latency fluctuations.
- **Classic:** migrate qua instance mới, switchover, có thể transient disconnections/read-only.
- **Delete shards:** giảm capacity và có rủi ro ngắt connections; phải tính lại per-shard headroom.

Không tự chạy scale ở peak load mà không đo, vì migration itself sử dụng compute/network.

### 16.2. Tablestore: capacity CU và key migration

Tăng reserved read/write CU có ích khi table aggregate throughput thiếu, nhưng **không chia một partition-key value**. Khi phải đổi key:

1. Lập schema mới, giữ query indexes phù hợp.
2. Xác định N buckets và mapping deterministic.
3. Backfill theo rate limit để không chạm throttling.
4. Tạm thời dual-write/idempotent events theo policy.
5. Verify row count/checksum và query result consistency.
6. Chuyển reads sang key mới.
7. Dừng writes schema cũ rồi cleanup sau retention.

Tránh scan toàn bảng liên tục để “đọc tất cả buckets” khi chưa có pagination/parallelism budget.

### 16.3. Lindorm: pre-split và region balancing

- Thêm nodes có thể cải thiện khi load trải đều regions.
- Với tail hotspot, đổi **row key order/prefix** mới là trọng tâm.
- Đừng tự split/move regions hàng loạt trong peak.
- Đo per-region/per-node p99, disk usage, compactions và network.
- Data migration phải giữ khả năng rollback và tính nhất quán.

### 16.4. MongoDB: cân bằng shards

Thêm shard tăng aggregate storage/throughput nếu collection đã được shard tốt. Nếu mọi writes vào một monotonic range hoặc một tenant key, balancer vẫn có thể không giải quyết hotspot.

Trước scale shard count:

1. Xem key cardinality/frequency.
2. Đo per-shard CPU/IO/connection và chunk distribution.
3. Xem jumbo/unsplittable chunks.
4. Kiểm tra balancer window và migration traffic.
5. Lập backup/recovery và test resharding nếu cần.
6. Không giả định cluster config change là zero-impact.

### 16.5. HA replicas không đồng nghĩa extra unique storage

Với Tair Redis cluster có primary+replica:

~~~text
4 primary shards × 8 GiB logical maxmemory = ~32 GiB distributed key space
4 replicas × 8 GiB copy memory             = ~32 GiB HA replica memory

Total deployed memory may be much higher, but
logical unique-data capacity remains about 32 GiB before headroom.
~~~

Số thực còn tùy instance type, memory allocation, headroom và family. Replicas giúp availability/read scaling khi có hỗ trợ, **không nhân đôi dung lượng dữ liệu duy nhất**. Tương tự, MongoDB replica sets và Lindorm replicas là tài nguyên HA/bền vững, phải được đưa vào cost/RPO.

## 17. Monitoring, SLO và alert theo shard/partition

### 17.1. Tair monitoring

Theo **Tair View performance monitoring data** cập nhật **21/07/2026**, có CPU, memory, average latency và QPS; ngoài ra per-data-node views giúp tìm skew.

Bảng giám sát đề xuất:

| Metric | Scope | Cảnh báo gợi ý |
| --- | --- | --- |
| CPU utilization | Per data node/shard | Liên tục tăng gần capacity benchmark |
| Memory used / maxmemory | Per shard | Gần threshold cần eviction/headroom |
| Bandwidth ingress/egress | Per shard + proxy | Gần giới hạn trên workload big key |
| QPS by node | Per shard | Hot node vượt peers nhiều lần |
| Top hot key QPS | Per key | Một key chiếm phần lớn shard throughput |
| Top big key size/members | Per key | Payload/member count tăng ngoài policy |
| Cache hit ratio | App + Redis | Giảm kéo dài, DB fallback tăng |
| Evicted/expired keys rate | Per instance/node | Evictions bất thường, avalanche |
| Connection count | Client, proxy, node | Gần max connections |
| Slow commands/blocked ops | Per node | Command complexity hoặc big key |
| App p95/p99/timeout | API/RPC | SLO bị ảnh hưởng thực sự |

Các ngưỡng như 70%, 80%, 90% là **điểm khởi đầu tùy workload**, không phải SLA. Tair có hướng dẫn điều tra CPU trung bình cao và memory data node; hãy đặt alert theo benchmark và giới hạn spec thực.

### 17.2. Tablestore monitoring

Tablestore kết hợp **CloudMonitor**, hỗ trợ metrics của instance/table/index/timeseries. Tài liệu cập nhật **04/09/2026** cảnh báo **giá trị trung bình trong monitoring window không phản ánh spike tức thời**.

Cần theo dõi:

- Read/write CU consumed và reserved.
- Throttling/`OTSCapacityUnitExhausted`, `OTSFlowControl` và timeouts.
- Per-table/partition-level request concentration khi có công cụ/tracing.
- Top partition keys do app instrument, không log PII raw.
- Query p95/p99, retries, backoff và cache hit.
- Search/secondary index storage/CU cost.
- Age của dữ liệu phục vụ truy vấn quan trọng.

### 17.3. Lindorm và MongoDB

- Lindorm: region count, splitting/compaction, per-node CPU/IO, network, hot row/range, slow queries.
- MongoDB: per-shard CPU/disk/network, chunks, balancer migrations, shard-key distribution, slow operations/scan, query targeted vs scatter.
- Với tất cả: **error rate p99** và business correctness/freshness mới quyết định chấp nhận thiết kế.

### 17.4. SLO minh họa cho nền tảng học tập

~~~text
Public course summary endpoint:
  p99 < 100 ms
  5xx < 0,2% over 15 minutes
  stale course metadata < 5 minutes

Student exam submission:
  No duplicate submission for same idempotency key
  authoritative write confirmed before HTTP success
  cache cannot override authoritative status

Tablestore learner-event ingestion:
  accepted events durable / retriable by eventId
  429/403 throttle rate below agreed alert threshold

Tair per-shard:
  max shard utilization below tested safe envelope
  no unplanned evictions for critical data
~~~

Những mục tiêu là **ví dụ giảng dạy**, không phải Alibaba Cloud product SLAs. Với app thực, chọn p99 theo toàn tuyến frontend/API/cache/DB và ưu tiên dữ liệu quan trọng hơn cache hit rate.

### 17.5. Dashboard nên hiển thị cùng một timeline

Một incident có thể bắt đầu bằng synchronized TTL expiry, làm Tair hit ratio giảm, RDS QPS tăng, Spring Boot timeout, cuối cùng API retries làm Tair và RDS càng nghẽn.

Dashboard nên cùng thời trục:

~~~text
12:00:00 Cache TTL expiry spike
12:00:03 Cache miss ratio increases
12:00:06 RDS QPS and pool wait increase
12:00:08 Spring Boot p99 exceeds SLO
12:00:11 API retries amplify backend traffic
~~~

Nếu chỉ xem CPU trung bình 5 phút, chuỗi sự kiện vài giây có thể bị che lấp. Dùng app metrics/tracing với granularity phù hợp để tìm thứ tự nguyên nhân-hệ quả.

## 18. FinOps: capacity và chi phí thực tế

### 18.1. Bản chất chi phí khác nhau theo sản phẩm

| Dịch vụ | Yếu tố cần định giá | Lưu ý |
| --- | --- | --- |
| Tair/Redis | Instance architecture, instance memory/compute, shard/replica count, bandwidth và billing plan | Tổng GB memory không đủ để chọn cấu hình |
| Tablestore | Reserved/on-demand read/write CUs, data/index storage, feature charges | Reserved CU >0 có phí kể cả không dùng |
| Lindorm | Compute nodes, storage, engine/index và capacity tier | Quá nhiều regions/indexes cũng tốn chi phí |
| MongoDB | Shard/replica nodes, storage, backup, network | Thêm shards/replicas làm tăng hạ tầng |
| Spring Boot + Caffeine L1 | App instance RAM/CPU, operational effort | L1 có thể giảm Redis network QPS nhưng tăng RSS app |
| RDS/OSS downstream | DB queries, storage/requests/egress | Cache miss amplification có thể tăng phí rất nhanh |
| CloudMonitor/SLS/ARMS | Metrics/logs/traces ingestion, retention | Chọn sampling, redaction và thời gian lưu |

Không dùng **SAE Cost Units (CU)** thay cho **Tablestore capacity units**. Cùng ký hiệu CU nhưng **ngữ nghĩa, đơn vị và cách billing hoàn toàn khác nhau**.

### 18.2. Tablestore reserved vs on-demand

Giả sử một bảng high-performance có:

~~~text
Reserved write throughput = 3.000 write CU/s
Actual usage typical      = 2.000 write CU/s
Peak actual usage         = 8.000 write CU/s for 10 minutes

Reserved CUs are billable even during 0 write usage.
On-demand usage above reserved incurs additional usage-based charges.
~~~

Đây là mô tả **khái niệm**, không phải thuật toán tính hóa đơn hoàn chỉnh. Giá và cách tính sampling theo region/instance type cụ thể cần được lấy từ console. Chọn reserved quá thấp có thể tăng on-demand bill; quá cao có thể lãng phí khi workload nhỏ. Giới hạn single-key/partition vẫn có thể áp dụng dù aggregate reserved lớn.

### 18.3. Ví dụ so sánh Tair cluster với L1 cache

Giả định **50 ứng dụng Spring Boot**:

~~~text
Peak GET before L1:       40.000 Redis GET/s
Average response payload: 2 KiB
Raw response traffic:     ~78 MiB/s

After L1 deployed:
  L1 hit rate = 80%
  Redis GET/s = 40.000 × (1 - 0.80) = 8.000
  Raw response traffic ~15,6 MiB/s
  Delta ~62,4 MiB/s from cache → applications
~~~

Đây chỉ là **ước tính traffic**, không bao gồm key metadata, network/proxy overhead, compression, TLS hoặc cache warm-up. Hiệu quả business phải đo thêm memory L1 trên 50 JVMs, GC pause, stale/correctness và phần giảm RDS fallback.

### 18.4. Sizing theo giai đoạn thay vì overprovision

1. Benchmark môi trường test với data và key distribution đại diện.
2. Chọn capacity đủ giờ peak cộng **measured headroom**.
3. Thiết lập cảnh báo theo *max shard* và instance.
4. Mở rộng khi có nhu cầu thực hoặc forecast được kiểm chứng.
5. Giữ buffer cho resharding, failover, node replacement.
6. So sánh chi phí sau cải tiến key model với phương án thêm instance.
7. Có budget owner/approval và cleanup plan.

**Một hot key được sửa gốc có thể giúp tốt hơn nhiều so với nhân đôi số shards**, nhưng phải chứng minh bằng trước/sau p99 và node skew.

## 19. Bảo mật, dữ liệu nhạy cảm và khả năng phục hồi

### 19.1. VPC, endpoint và TLS

- Đặt Tair/Tablestore/Lindorm/MongoDB và compute trong **VPC/private network** hoặc thiết kế endpoint được duyệt.
- Security Group/whitelist chỉ cho phép nguồn truy cập cần thiết.
- Bật TLS/SSL và xác thực hostname theo khả năng sản phẩm/client.
- Đặt IAM/RAM policy theo service/instance/action thay vì full administrator.
- Không sử dụng public endpoints để thử performance nếu không cần.
- Không ghi credential, Redis auth token, MongoDB URI chứa password hoặc dữ liệu PII trong logs.

### 19.2. Phân biệt RAM và quyền dữ liệu

**RAM** kiểm soát cloud API như tạo instance, xem metrics, đổi cấu hình. **Redis ACL/password, MongoDB database users/roles, Tablestore policies** kiểm soát data operations theo khả năng từng dịch vụ. Có quyền xem instance trong console **không đồng nghĩa** nên có quyền đọc mọi dữ liệu học viên.

Với Java applications trên ECS/ACK/SAE:

- Sử dụng credential provider/temporary identity phù hợp dịch vụ và runtime.
- Giới hạn quyền đọc/ghi trong bucket/bảng/instance tenant tương ứng.
- Có rotation/revoke và audit trails.
- Không nhúng AccessKey hoặc connection password vào image/JAR.
- Lưu cache keys có prefix môi trường/tenant/semantic version nếu cần.
- Tránh sử dụng bản ghi cache như chứng cứ identity/authorization duy nhất.

### 19.3. Không làm rò rỉ PII qua thống kê hot key

Tên key kiểu `student:email@example.com:grade` có thể bị hiển thị trong Top Key Statistics hoặc logs. Dùng identifiers opaque và không đưa email/token vào tên Redis key. Với multi-tenant data, app-level authorization phải được kiểm tra **trước khi trả cache hit**.

Nếu tổ chức thu thập “top keys” từ production, chỉ người có quyền phù hợp được xem; scrub identifiers trước khi đẩy về SLS hoặc ticket public.

### 19.4. Persistence, HA và backup

- Cache Tair có thể có HA replicas/AOF/RDB theo instance architecture, nhưng **không coi cache replica là backup chống xóa nhầm**.
- Nếu dữ liệu cache bị mất, ứng dụng phải có **warm-up và rate-limited fallback** tránh đánh RDS đồng loạt.
- Tablestore/Lindorm/MongoDB lưu state quan trọng cần backup/retention, data recovery plan và test restore theo dịch vụ.
- Redis key eviction policy có thể loại dữ liệu **chưa hết TTL** khi memory pressure tùy policy.
- Không dùng cache làm nguồn truth cho khoản thanh toán hoặc điểm thi nếu chưa có persistence/consistency guarantees thích hợp.
- Replication/cross-region recovery có RPO/RTO riêng; DR plan phải xét data-loss window.

### 19.5. Eviction policy khác nhau giữa instance types

Theo Tair docs năm 2026, **DRAM/Redis OSS-compatible memory-based** có default `volatile-lru` ở một số families, trong khi **persistent memory-optimized** có thể mặc định `noeviction`; với **SSD/ESSD-backed** khả năng eviction khác nhau.

Không sửa `maxmemory-policy` bằng kinh nghiệm Redis tự cài trên ECS nếu không đọc hạn chế instance edition. Khi noeviction và memory đầy, write có thể lỗi. Khi eviction active, keys quan trọng có thể biến mất trước TTL, làm cache miss/fallback QPS tăng.

**Dữ liệu phải bền** thì dùng đúng database/storage, không trông cậy eviction để thay retention policy.

## 20. Bài thực hành A: phát hiện hot key trên Tair

### 20.1. Mục tiêu

Trong **Tair/Redis OSS-compatible instance thử nghiệm** đã được cấp quyền:

1. Tạo key “course summary” giả.
2. Tạo tải đều và tải lệch có giới hạn, giữ **cùng tổng OPS**.
3. Quan sát QPS, CPU, network và top keys theo shard.
4. Thử L1 cache hoặc giảm GET lặp tại client.
5. So sánh p95/p99, timeouts và chi phí dự kiến.
6. Dọn keys demo, không chạm dữ liệu production.

### 20.2. Điều kiện và giới hạn an toàn

- Instance lab private VPC, user/ACL chỉ có quyền cần thiết.
- Biết architecture/edition/connection mode, data shard count.
- Có metrics Top Key Statistics nếu instance hỗ trợ; nếu không, đo tại app client.
- Có ngân sách, rate-limit và thời gian test tối đa được duyệt.
- Không chạy `KEYS *`/`MONITOR`, không dùng `FLUSHALL`.
- Không để benchmark gây ảnh hưởng các ứng dụng khác.
- Ghi TTL/retention và chủ sở hữu keys.
- Nếu cần tool tạo tải, chọn công cụ hỗ trợ **request distribution / fixed key** rõ ràng, không giả định benchmark mặc định tạo key nóng.

### 20.3. Bước A1 — Tạo keys demo

~~~bash
# Ví dụ CLI; dùng endpoint test và cơ chế auth/TLS được phê duyệt.
redis-cli -h "<tair-lab-private-endpoint>" -p 6379 \
  SET "lab:course:123:summary" "public-course-summary" EX 300

redis-cli -h "<tair-lab-private-endpoint>" -p 6379 \
  GET "lab:course:123:summary"

redis-cli -h "<tair-lab-private-endpoint>" -p 6379 \
  TTL "lab:course:123:summary"
~~~

**Chỉ chạy lệnh nếu ACL/TLS phù hợp**, không ghi password trên command line. Redis data của bài tập không chứa PII.

### 20.4. Bước A2 — Tải đều

Tạo nhóm **1.000 keys** giả bằng một script trong **hệ thống lab của học viên**; phân đều GET 2.000–5.000 OPS/s **nếu instance và quota cho phép**. Ghi total OPS, p95/p99, per-node CPU/bandwidth và các request failures.

Không dùng snippet command tự động generate hàng trăm nghìn keys khi chưa có quyền và budget; mục tiêu là **đo phân phối**, không cố làm nghẽn instance.

### 20.5. Bước A3 — Tải lệch

Giữ tổng OPS tương đương test A2, nhưng 70–80% GET tới một key `lab:course:123:summary`. Theo dõi:

- Node nào sở hữu hot key.
- Hot key QPS theo CloudDBA (nếu có).
- Max shard CPU và bandwidth.
- Client p99/timeout/error rate.
- RDS fallback QPS nếu test qua Spring Boot.

**Cần giữ đồng nhất** total QPS, payload size, client concurrency và network path, nếu không kết luận “hot key gây xấu” bị nhiễu.

### 20.6. Bước A4 — Giảm hot key

Thử L1 cache ngắn và single-flight trong Spring Boot lab, hoặc mô phỏng giảm 90% Redis GET cùng key từ client:

~~~text
Before mitigation:
  Total GET = 5.000/s, hot-key share = 80%
  Hot-key GET = 4.000/s

After mitigation:
  L1 hit 90% for hot-key requests
  Redis GET for hot-key ≈ 4.000 × 10% = 400/s
~~~

Số trên là **ước lượng lý thuyết**. Phải kiểm tra hit rate thật, JVM memory và stale age.

### 20.7. Bước A5 — Ghi bảng kết quả

| Metric | Uniform | Skewed | Skewed + L1 |
| --- | ---: | ---: | ---: |
| Total application requests/s | Đo | Đo | Đo |
| Redis GET/s | Đo | Đo | Đo |
| Hottest key GET/s | Đo | Đo | Đo |
| Max node CPU | Đo | Đo | Đo |
| Max node bandwidth | Đo | Đo | Đo |
| App p99 | Đo | Đo | Đo |
| 5xx/timeouts | Đo | Đo | Đo |
| Stale age | N/A/đo | N/A/đo | Đo |
| Redis memory | Đo | Đo | Đo |

**Không điền kết quả “PASS” nếu chỉ mới viết bài giảng.** Bảng là mẫu cho người học thực hiện và thu thập bằng chứng.

## 21. Bài thực hành B: đổi partition key Tablestore

### 21.1. Tình huống

Một ứng dụng lưu 10.000 event/s, chủ yếu ghi sự kiện tại thời điểm hiện tại. Thiết kế ban đầu:

~~~text
partitionKey = eventTime (monotonically increasing)
sortKey = studentId
~~~

Mục tiêu: so sánh key tăng dần với key được hash bucket, theo write CU, error rate/throttling và read query overhead.

### 21.2. Mẫu thiết kế hai tables

~~~yaml
# Design worksheet, KHÔNG phải Tablestore API/SDK payload.
tableA:
  name: learner_events_monotonic
  primaryKey:
    - eventTime
    - studentId

tableB:
  name: learner_events_bucketed
  primaryKey:
    - bucket
    - eventTime
    - eventId
  bucketRule: "hash(eventId) mod 16"
  totalBuckets: 16
  reads: "query 16 buckets and merge, or use Search Index"
~~~

**Phân tán dựa eventId**, không lấy `hash(studentId)` khi toàn bộ write spike chỉ đến từ một student/tenant. Tuy vậy, nếu access pattern là “events của một student”, phương án này có thể tăng chi phí truy vấn và cần index riêng.

### 21.3. Thuật toán bucket deterministic bằng Java

~~~java
package com.example.learning.storage;

// Ví dụ hash đơn giản cho dữ liệu giả; không dùng làm cơ chế bảo mật.
public final class EventBucket {
    private EventBucket() { }

    public static int bucketFor(String eventId, int buckets) {
        if (buckets <= 0) {
            throw new IllegalArgumentException("buckets must be positive");
        }
        return Math.floorMod(eventId.hashCode(), buckets);
    }
}
~~~

Lưu ý về migration:

- Java `String.hashCode()` là deterministic với cùng String trong một runtime Java; nhưng nếu một service khác dùng hàm hash khác, key mapping sẽ sai.
- Đổi N từ 16 lên 32 **làm thay đổi mapping**; cần key version hoặc metadata để biết record cũ ở đâu.
- Bucketing không ngăn **duplicate events**; eventId cần unique handling.
- Hash distribution phải đo với dataset thực tế.
- Bucket query fan-out 16 lần có thể tăng read CU/latency.

### 21.4. Bước thử nghiệm

1. Tạo Tablestore instance/table lab theo API/console thực tế.
2. Viết dataset giả với eventId ngẫu nhiên và timestamp tăng.
3. Với Table A, thử import nhỏ tăng dần, đo distribution/errors.
4. Với Table B, dùng 16 buckets và cùng tổng event payload.
5. Giới hạn tốc độ, retry có exponential backoff/jitter cho errors được phép.
6. Ghi `OTSCapacityUnitExhausted` và `OTSFlowControl` nếu có, không cố vượt quota sản phẩm.
7. Thử query khoảng thời gian và so sánh số partitions/buckets phải đọc.
8. Đo write CU, read CU, p99 và chi phí nếu có reserved throughput.
9. Xóa data lab **chỉ sau phê duyệt** theo retention/cost policy.

### 21.5. Bài tập CU và đọc fan-out

Giả sử:

~~~text
2.500 writes/s × 7 KiB/row
= 2 CU/write rounded in simplified model
≈ 5.000 write CU/s before index overhead

A time-window query over all 16 buckets:
  up to 16 partition/range requests and merge
  (do not equate exactly 16 requests to exactly 16 CU;
   CU depends on rows/bytes/operation)
~~~

Kết luận không chỉ dựa giảm throttling: phương án mới cũng phải đáp ứng query patterns và budget.

## 22. Bài thực hành C: Spring Boot cache-aside + TTL jitter + fallback

### 22.1. Mục tiêu

Dùng `CourseSummaryCacheService` ở mục 10 cùng RDS và Tair **lab**. Kiểm chứng:

- Hit/miss semantics.
- Negative cache cho nonexistent course.
- TTL jitter phân tán expirations.
- Cache outage không biến thành RDS overload.
- Không cache dữ liệu cần authorization chung giữa tenants.
- Đồng bộ dữ liệu sau khi summary được cập nhật.
- Fallback p99/5xx có giới hạn và được quan sát.

### 22.2. Bước C1 — Tạo schema/dữ liệu thử

~~~sql
-- Chỉ dùng database test; không chạy trên production.
CREATE TABLE course (
  id BIGINT PRIMARY KEY,
  title VARCHAR(255) NOT NULL,
  summary TEXT
);

INSERT INTO course(id,title,summary)
VALUES (123, 'Alibaba Cloud Foundations', 'Bài học demo về cloud.');
~~~

### 22.3. Bước C2 — Kiểm tra hit/miss

1. Chạy Spring Boot app có datasource RDS test và Redis private endpoint.
2. GET summary 123 lần đầu: cache miss → RDS query → Redis SET.
3. GET lần hai: cache hit → không query RDS.
4. GET ID không tồn tại: negative cache 15 giây.
5. Kiểm tra TTL của key trong Tair lab.
6. Quan sát cache hit ratio và RDS query count bằng metrics, không logging raw student data.
7. Kiểm tra Redis key prefix không thể va chạm giữa staging và production.

### 22.4. Bước C3 — TTL avalanche test

Tạo 100–1000 keys demo với fixed TTL rồi so sánh jittered TTL:

~~~text
Variant A: TTL = 300 seconds for every key
Variant B: TTL = 300 + random(0..90) seconds
~~~

Theo dõi số cache misses/giây sau mốc hết hạn và RDS fallback QPS. Vì test tải nhỏ, sự khác biệt có thể không nổi bật; cần lặp lại và xem peak shape, không cố tăng tải production.

### 22.5. Bước C4 — Stale tolerance và invalidation

Sửa summary trong RDS lab rồi truy vấn cache:

- Nếu business chấp nhận tối đa vài phút stale, tài liệu phải nêu rõ và đo stale age.
- Nếu cần phản ánh ngay, dùng invalidation/version event sau DB commit hoặc bỏ cache cho đường strict.
- Nếu Redis invalidation fail, phải có outbox retry/TTL bound.
- Nếu có Caffeine L1, cần invalidate hoặc chờ L1 TTL riêng.

Không coi dữ liệu cache “đúng” chỉ vì Redis GET trả 200; source of truth đã thay có thể khiến response stale.

### 22.6. Bước C5 — Tair timeout trong lab

Khi thử nghiệm lỗi **có kiểm soát**:

1. Tạm chuyển app lab tới Redis endpoint không khả dụng hoặc dùng fault injection được phê duyệt, không phá instance thật.
2. Xem app logs và circuit-breaker state.
3. Xem số RDS fallback requests; bảo đảm concurrency bị giới hạn.
4. Trả endpoint đúng và xác minh recovery.
5. Đánh giá failed requests, p99 và stale tolerance.
6. Ghi số lần retry và trạng thái cache warm-up.

Nếu app tăng từ 100 RDS queries/s lên 20.000 queries/s khi cache mất, fallback chưa đủ an toàn.

### 22.7. Báo cáo lab

~~~yaml
# Bản mẫu kết quả kiểm chứng, KHÔNG phải config Alibaba Cloud.
experiment:
  environment: "learning-cache-lab"
  dataSource: "RDS test database"
  cache: "Tair lab"
  workload:
    normalReadQps: "<measured>"
    hotReadQps: "<measured>"
  validation:
    cacheHitBehavior: "<pass/fail>"
    negativeCacheBehavior: "<pass/fail>"
    ttlJitterImpact: "<measured>"
    invalidationConsistency: "<pass/fail>"
    outageFallbackBounded: "<pass/fail>"
  metrics:
    maxShardCpuPercent: "<measured>"
    maxShardBandwidth: "<measured>"
    appP99Ms: "<measured>"
    databaseFallbackQps: "<measured>"
  cost:
    testSpend: "<actual-billing>"
  cleanupApproved: false
~~~

Chỉ ghi `PASS` nếu đã thực sự có kết quả đo. Không dùng mẫu với placeholders làm bằng chứng một cấu hình production đã được kiểm chứng.

## 23. Incident runbook: hotspot, throttling, OOM và latency

### 23.1. Bắt đầu từ góc nhìn người dùng

Khi API latency tăng, **đừng lập tức flush cache hoặc scale cluster**. Phải xác định tác động:

1. User-facing 5xx, timeout, p95/p99 tại những endpoints nào?
2. Ảnh hưởng toàn bộ tenants hay chỉ một khóa học/trường học?
3. Bắt đầu lúc nào và có deployment/batch/TTL expiry không?
4. Tair/NoSQL đang quá tải toàn instance hay một node/partition?
5. Có dữ liệu cần giữ consistency/không được trả stale không?
6. Ứng dụng có đang retry làm tăng lưu lượng không?
7. Điểm fallback RDS/OSS có đủ capacity để chịu thêm tải không?
8. Có thể giảm tạm lưu lượng/hoãn batch hoặc serve stale **nếu business cho phép** không?

### 23.2. Sơ đồ chẩn đoán theo tầng

~~~mermaid
flowchart TD
    START["API p99/5xx tăng"] --> API{"App đã retry/scale đột biến?"}
    API -->|"Có"| LIMIT["Backpressure, bound retry, rate limit"]
    API -->|"Không"| STORE{"Cache/NoSQL per-node metrics lệch?"}
    LIMIT --> STORE
    STORE -->|"Không"| GENERAL["Network/TLS/connection/spec/DB bottleneck"]
    STORE -->|"Có"| HOT{"Hot key, big key hay hot partition?"}
    HOT -->|"Hot GET"| READ["L1, single-flight, read replicas nếu cho phép"]
    HOT -->|"Hot write"| WRITE["Key repartition, aggregate, idempotency"]
    HOT -->|"Big key"| BIG["Split/offload, safe incremental cleanup"]
    HOT -->|"Partition range"| PART["Rework partition/shard key, throttle ingest"]
    GENERAL --> VALIDATE["Validate p99, errors, correctness, cost"]
    READ --> VALIDATE
    WRITE --> VALIDATE
    BIG --> VALIDATE
    PART --> VALIDATE
~~~

### 23.3. Ma trận triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra và ứng phó |
| --- | --- | --- |
| Redis CPU một shard 95%, others 20% | Hot key hoặc O(N) command | Tair Top Key, per-node CPU, commandstats |
| Memory alarm nhưng instance average còn 40% | Một data node gần `maxmemory` | Data Node MemoryUsage, big keys, hash tags |
| Redis OOM / write rejected | Eviction policy không cho loại key hoặc shard đầy | Instance family/policy, memory skew, split keys |
| Cache hits cao nhưng API p99 cao | Hot GET trên một shard / big value / client network | Top Key QPS, bytes, TCP/proxy queues |
| Cache misses đồng loạt vào 12:00 | TTL đồng bộ hết hạn / Redis unavailable | Expired keys, hit ratio, RDS fallback |
| RDS CPU spike sau Tair outage | Cache avalanche + retry storm | App fallback concurrency, circuit breaker |
| Redis bandwidth cao nhưng CPU chưa cao | Big payloads hoặc network limit | Key sizes, output bytes, per-shard bandwidth |
| `KEYS *` gây timeout | Blocking scan command | Audit slow logs; bỏ KEYS, dùng công cụ an toàn |
| Tablestore `OTSCapacityUnitExhausted` | Single partition-key CU/s quá cao / thiếu capacity | Key distribution, CU metrics, backoff/buckets |
| Tablestore `OTSFlowControl` | Request rate limit | Reduce concurrency/rate, review quotas |
| Tablestore avg CU thấp nhưng vẫn throttle | Microburst vượt per-second limit | App high-resolution metrics, CloudMonitor aggregation |
| Lindorm một region nóng | Sequential row key, single row/range writes | Row-key access pattern, region/node metrics |
| MongoDB shard skew | Monotonic/low-cardinality shard key | Chunk distribution, hot query filters |
| MongoDB jumbo chunk không migrate | Nhiều docs cùng shard key | Refine/reshard plan, version prerequisites |
| Read replica trả cũ | Async replication lag | Consistency requirement, primary routing |
| Redis client lỗi sau thay connection mode | Proxy vs direct driver không tương thích | Mode, endpoint, client configuration |
| Key replication làm data sai | Copies không đồng bộ | Version/invalidation consistency checks |
| Sharded counter tăng thiếu/trùng | Event retry không idempotent hoặc read fan-out thiếu | EventId, unique constraint, all buckets |
| Chi phí tăng sau giải quyết hotspot | Nhiều replicas/indexes, reserved CU thừa | Billing per service/tenant, capacity re-estimate |

### 23.4. Ưu tiên biện pháp khẩn cấp và root fix

**Trong vài phút đầu**, chỉ nên thực hiện thay đổi đã có runbook/phê duyệt:

- Giảm retry/concurrency từ ứng dụng hoặc gateway.
- Hoãn batch imports và cache warm-up không thiết yếu.
- Trả stale content nếu được phép theo business SLO.
- Tạm tăng instance bandwidth/spec **khi thật sự là bottleneck và budget cho phép**.
- Bật/điều chỉnh QPS throttling được Tair hỗ trợ khi cần bảo vệ hệ thống.
- Kiểm tra một hot key có thể phục vụ từ L1 hoặc precomputed output.

**Sau khi ổn định**, giải quyết nguyên nhân dài hạn:

- Đổi key distribution/row key/shard key.
- Split big key hoặc đưa blobs sang OSS.
- Thêm cache coalescing/negative cache/jitter.
- Di chuyển heavy scan sang batch/async path.
- Điều chỉnh retention/indexes/replica strategy.
- Làm lại load test với skew, failover và cost acceptance.

### 23.5. Khi nào cần scale trước khi sửa root cause?

Nếu mọi data shards đều gần giới hạn CPU/bandwidth/memory, việc scale instance/shards có thể là bước phù hợp. Nếu **chỉ một shard** bị quá tải do một hot key, tăng tổng shards có thể ít hiệu quả; nên xem copy read-only hot data, local cache hoặc thay data model.

**Không trì hoãn mở rộng cần thiết chỉ vì “phải sửa code trước”** khi service đang gần giới hạn vật lý toàn cluster. Chọn thứ tự theo rủi ro SLO và thời gian triển khai của từng phương án.

### 23.6. Sau sự cố

Ghi lại:

~~~yaml
# Incident report worksheet, không phải Alibaba Cloud API.
incident:
  service: "learning-api"
  datastore: "Tair/Tablestore/Lindorm/MongoDB"
  startUtc: "<observed>"
  durationMinutes: "<measured>"
  userImpact: "<5xx/p99/tenants>"
  affectedKeyOrPartition: "<redacted-identifier>"
  rootCause: "<evidence>"
  mitigation: "<actions>"
  dataConsistencyChecked: false
  remainingRisk: "<description>"
  preventativeChange: "<owner-and-deadline>"
  costDelta: "<actual>"
~~~

Không đưa raw credentials, students' personal data hoặc full access tokens vào report.

## 24. Những sai lầm thường gặp

**“Tổng cluster memory thấp thì không có nguy cơ OOM.”** Sai. Một shard có thể đầy trong khi các shards khác rảnh.

**“Redis có 16 shards thì một key có thể nhận throughput của cả 16 shards.”** Sai. Một Redis key thuộc một slot/shard tại một thời điểm, trừ khi bạn chủ động đổi model/replicate read data.

**“Thêm shards tự chữa mọi hot key.”** Sai. Hot key vẫn có thể ở cùng slot.

**“Big key và hot key là một.”** Sai. Một key có thể lớn nhưng ít đọc hoặc nhỏ nhưng rất nóng.

**“Top Key Statistics không hiện key là chắc chắn không có hotspot.”** Sai. Còn version support, sampling, restart reset và những keys chưa được truy cập.

**“Slowlog không có entry tức không có hot key.”** Sai. GET nhanh nhưng cực nhiều vẫn làm node quá tải.

**“Chạy `KEYS *` là cách tốt nhất kiểm kê Redis production.”** Sai. Có thể gây blocking/CPU spike và rủi ro lộ key contents.

**“Dùng `MONITOR` hàng giờ không tốn tài nguyên.”** Sai. Đây là thao tác chẩn đoán tốn CPU/network và có thể lộ dữ liệu.

**“Một MGET chứa cả trăm nghìn keys luôn hiệu quả hơn GET từng key.”** Không. Payload lớn, slot limitations và command execution time có thể làm p99 xấu hơn.

**“Mỗi Spring Boot instance có local cache thì dữ liệu sẽ luôn đồng nhất.”** Không. Cần invalidation, TTL/versioning và consistency policy.

**“L1 local cache phù hợp cả phân quyền/học phí/điểm thi strict consistency.”** Không mặc định. Stale data có thể gây hậu quả nghiệp vụ nghiêm trọng.

**“Redis lock `SETNX` không cần timeout/token.”** Sai. Có thể deadlock cache loading hoặc xóa nhầm lock của worker khác.

**“Replica hot read keys giải quyết cả writes.”** Không. Multi-copy update tạo consistency problems; hot write thường cần data-model change.

**“Bộ đếm chia buckets sẽ lập tức trả đúng số toàn cục và atomic.”** Không nếu chỉ đọc và cộng nhiều keys riêng; cần consistency strategy.

**“TTL jitter luôn an toàn.”** Sai nếu jitter vượt business freshness requirement.

**“Negative caching không có rủi ro.”** Sai. 404 cached quá lâu có thể làm record mới không hiển thị; cache key không tách tenant có thể lộ tồn tại dữ liệu.

**“Redis outage thì fallback mọi request về RDS là tốt nhất.”** Sai nếu RDS không đủ chịu cache-miss storm; cần rate limit/circuit breaker.

**“Tablestore reserved write 50.000 CU/s bảo đảm một partition key ghi được 50.000 CU/s.”** Sai. Single-key/partition throughput vẫn có bottleneck.

**“1 CU của Tablestore tương đương một CU tính tiền của SAE.”** Sai; hai định nghĩa khác nhau.

**“Timestamp luôn là partition key tối ưu vì ghi theo thời gian.”** Sai với range partitions và insert workload tăng dần; tạo tail hotspot.

**“Tăng từ 16 lên 32 buckets không làm thay đổi dữ liệu cũ.”** Sai; mapping hash modulo thay đổi. Cần version/migration strategy.

**“Lindorm tự split region nên có thể dùng one global auto-increment prefix.”** Sai. Tail writes vẫn đi vào một region cuối.

**“Lindorm single-row hotspot sửa được bằng cách thêm nodes.”** Không trực tiếp; row vẫn tập trung tại một node.

**“MongoDB balancer luôn tự phân phối đều requests.”** Không. Balancer quản lý data/chunks, hot shard key value có thể không split/migrate.

**“Hashed shard key luôn tốt hơn range.”** Sai. Hashed tốt cho write distribution nhưng có thể làm range queries scatter-gather.

**“Thêm Redis replica là tăng dung lượng logical keys.”** Sai. Replica sao chép data; cần shard architecture để mở rộng unique keyspace.

**“Redis eviction đồng nghĩa dữ liệu chỉ biến mất khi TTL hết.”** Sai. Policy có thể evict keys trước TTL khi memory pressure.

**“Load test uniform đủ để kiểm chứng peak.”** Sai. Phải test skew, bursts, TTL avalanche và failover.

**“Tăng capacity mà p99 giảm là thành công dù dữ liệu trùng.”** Sai. Correctness và tenant isolation là tiêu chí độc lập.

## 25. Checklist production và câu hỏi ôn tập

### 25.1. Checklist lập capacity

- [ ] Có workload profile peak/API, Redis OPS, Tablestore CU, storage/retention và growth forecast.
- [ ] Phân biệt payload size p50/p95/p99, large keys, number of keys và TTL distribution.
- [ ] Tính **per-shard memory, CPU, QPS, bandwidth, connections**, không chỉ instance averages.
- [ ] Có buffer cho failover, resharding, cache warm-up và traffic burst.
- [ ] Tair client dùng đúng proxy/direct connection mode và driver compatible.
- [ ] Không dùng one hash tag cho phần lớn unrelated keys.
- [ ] Có công cụ Top Key/Offline Analysis phù hợp version và hiểu sampling/limits.
- [ ] Không dùng `KEYS *` hoặc `MONITOR` kéo dài ở production.
- [ ] Dự báo RDS fallback load khi Tair không sẵn sàng.
- [ ] Query/read-write patterns quyết định partition/shard key NoSQL.
- [ ] Tablestore partition key có cardinality đủ cao, không là timestamp tăng dần khi writes tập trung.
- [ ] Key-value có thể lớn trên Tablestore được phân bucket phù hợp; hiểu best-practice 10GB/key value.
- [ ] Read/write CU/s được sizing có headroom; reserved vs on-demand và phí được hiểu.
- [ ] Lindorm row key tránh single-row và tail hotspots; pre-splitting có benchmark.
- [ ] MongoDB shard key tránh monotonic/hot values; balancer/chunk distribution được giám sát.
- [ ] Cách scale shard/nodes có change window, rollback/reconnect và cost approval.
- [ ] Dữ liệu cần strong consistency không dựa vào stale L1/read replica không được kiểm soát.

### 25.2. Checklist giảm hotspot và bảo mật

- [ ] L1/L2 cache chỉ áp dụng khi freshness tolerance đã được định nghĩa.
- [ ] Có TTL jitter để tránh synchronized expiry trong phạm vi business cho phép.
- [ ] Có negative caching/Bloom filter nếu phù hợp, với TTL và quyền truy cập chặt.
- [ ] Có coalescing/distributed lock với owner token + lease và fallback có giới hạn.
- [ ] Có rate limit/backpressure/circuit breaker khi cache miss storm.
- [ ] Write hotspot được xử lý với atomicity/idempotency phù hợp, không nhân bản update tùy tiện.
- [ ] Cache key chứa tenant/version hoặc policy cách ly phù hợp, không để PII trong tên key.
- [ ] RDS/Tablestore/Lindorm/MongoDB có backup/retention/DR plan riêng.
- [ ] RAM, ACL/database user, VPC, SG, TLS và secrets theo least privilege.
- [ ] Dashboard có max per-node load, hot key QPS, throttling, app p99/5xx và data freshness.
- [ ] Có load test uniform + skew + burst + cache outage trong môi trường được cấp quyền.
- [ ] Có budget alarms cho shards/replicas, reserved CU, indexes và observability.
- [ ] Có runbook xử lý hotspot với owner, rollback, user-impact và postmortem.

### 25.3. Câu hỏi tự đánh giá

1. Tại sao CPU Redis trung bình 40% vẫn có thể timeout?
2. Big key khác hot key ở đơn vị đo và hậu quả gì?
3. Vì sao Redis cluster không tự chia một hot key sang 16 shards?
4. Khi nào một Redis hash tag hữu ích? Khi nào gây skew?
5. Tại sao Top Key Statistics có thể không hiển thị key hiếm được truy cập?
6. Vì sao slow log có thể bỏ qua hot key với GET rất nhanh?
7. Công thức dự tính Redis traffic từ HTTP RPS và cache operations là gì?
8. Khi tính memory cache, cần cộng những overhead nào ngoài value bytes?
9. Vì sao replica memory không tăng unique-data capacity?
10. L1 Caffeine giảm hot Redis QPS nhưng có rủi ro consistency nào?
11. Single-flight trong một JVM khác distributed lock ra sao?
12. Vì sao Redis lock cần owner token và TTL?
13. Thế nào là cache penetration, stampede và avalanche?
14. TTL jitter giải quyết loại vấn đề gì? Có tác dụng phụ nào?
15. Negative caching có thể tạo lỗi nghiệp vụ như thế nào?
16. Sharded counters phân tải writes nhưng gây đánh đổi gì khi đọc?
17. Tablestore dùng cột nào làm partition key và partition theo cơ chế nào?
18. Vì sao timestamp tăng dần tạo tail hotspot trong Tablestore?
19. Tablestore read/write CU khác CPU cores ở điểm nào?
20. Vì sao bảng còn reserved CU nhưng vẫn trả `OTSCapacityUnitExhausted`?
21. Tại sao hash bucket khiến time-range queries tốn thêm công?
22. Lindorm region splitting có giải quyết một row bị ghi cực nhiều không?
23. Vì sao Lindorm nên pre-split khi import lớn ngay từ đầu?
24. MongoDB range vs hashed shard key đánh đổi điều gì?
25. Jumbo chunk unsplittable liên quan thế nào đến shard key?
26. Scale số data shards Tair cloud-native và classic khác nhau thế nào?
27. Khi Redis outage, làm sao tránh RDS fallback bị overload?
28. Khi nào nên phục vụ stale summary? Khi nào tuyệt đối tránh?
29. Vì sao load test uniform không chứng minh kiến trúc chịu peak?
30. Chỉ số nào chứng minh đã sửa hotspot và không làm sai dữ liệu?

**Gợi ý:** (1) Một shard nóng. (2) Bytes/members vs QPS/traffic. (3) Key thuộc một slot/shard. (4) Cùng slot multi-key; tag quá rộng tập trung tải. (5) Công cụ thống kê keys được truy cập/giới hạn version. (6) Lệnh dưới threshold không vào slowlog. (7) HTTP RPS × operations/request, tính miss/retry. (8) Key/metadata/allocator/buffers/headroom. (9) Replica chứa bản sao. (10) Invalidation/staleness. (11) Trong process vs giữa processes. (12) Tránh lock treo và xóa nhầm lock. (13) Miss không tồn tại / hot miss đồng thời / nhiều keys miss cùng lúc. (14) Phân tán expiry; có thể vượt stale SLA. (15) 404 còn cache khi record mới xuất hiện hoặc leak tenant. (16) Fan-out reads và không có atomic tổng ngay. (17) First primary key, range partitions. (18) Writes đi vào cuối key range. (19) Read/write throughput accounting, không phải compute CPU. (20) Single partition capacity/instant spike. (21) Quét nhiều buckets rồi merge. (22) Không với một row đơn nhất. (23) Tránh initial single-region bottleneck. (24) Range locality vs write distribution. (25) Nhiều docs cùng shard key không chia được. (26) Rebalance tại chỗ vs migration/switchover; xem edition. (27) Bound retries, circuit breaker, rate limit và stale khi được phép. (28) Chấp nhận stale metadata; tránh grade/quota/payment. (29) Không có key skew/burst. (30) Per-shard CPU/QPS/bandwidth, p99, errors, freshness, correctness và cost.

## 26. Tài liệu chính thức để đối chiếu

**Kiểm tra phiên bản, instance family, region và thay đổi tài liệu trước khi triển khai.** Danh sách nguồn kỹ thuật chính thức liên quan, nhiều mục được cập nhật trong **2026**:

### 26.1. Tair/Redis OSS-compatible

- [Tair: Large keys and hot keys](https://www.alibabacloud.com/help/en/redis/user-guide/identify-and-handle-large-keys-and-hotkeys) — chẩn đoán và cách xử lý hot keys, big keys, lưu ý replicated keys và consistency.
- [Tair: Top key statistics](https://www.alibabacloud.com/help/en/redis/user-guide/use-the-real-time-key-statistics-feature) — QPS, big-key members, phiên bản hỗ trợ và thống kê realtime; cập nhật 25/08/2026.
- [DAS: Real-time key analysis](https://www.alibabacloud.com/help/en/das/user-guide/key-analysis) — định nghĩa/ngưỡng hot-key stats theo phiên bản; cập nhật 2026.
- [Tair: High CPU utilization](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-high-cpu-utilization-on-an-apsaradb-for-redis-instance) — O(N), TTL mass expiry, hot keys và data-node CPU; cập nhật 05/08/2026.
- [Tair: High memory usage](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-the-high-memory-usage-of-an-apsaradb-for-redis-instance) — OOM/eviction, memory skew và capacity; cập nhật 26/08/2026.
- [Tair: Why instance memory alarms differ](https://www.alibabacloud.com/help/en/redis/support/why-the-redis-memory-alert-is-inconsistent-with-the-monitored-memory-usage) — per-data-node vs instance average.
- [Tair: View monitoring data](https://www.alibabacloud.com/help/en/redis/user-guide/view-monitoring-data) — CPU, memory, QPS, latency; cập nhật 21/07/2026.
- [Tair: Troubleshoot high traffic](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-high-traffic-usage-on-an-apsaradb-for-redis-instance) — hot keys, big keys, throughput và QPS throttling.
- [Tair: Change shard count](https://www.alibabacloud.com/help/en/redis/user-guide/adjust-the-number-of-cluster-shards) — cloud-native vs classic scale impact; cập nhật 21/07/2026.
- [Tair: Proxy vs direct connection mode](https://www.alibabacloud.com/help/en/redis/support/why-am-i-unable-to-switch-between-the-proxy-mode-and-the-direct-connection-mode-when-i-use-cloud-disk-based-cluster-instances) — migrate sang instance mới khi đổi mode.
- [Tair: Eviction policies](https://www.alibabacloud.com/help/en/redis/support/how-does-apsaradb-for-redis-evict-data-by-default) — volatile-lru/noeviction theo instance family.

### 26.2. Tablestore

- [Tablestore: Table design best practices](https://www.alibabacloud.com/help/en/tablestore/use-cases/table-design) — partition key, hash prefix, tail hotspots và 10GB/key guideline; cập nhật 22/06/2026.
- [Tablestore: Considerations when creating a table](https://www.alibabacloud.com/help/en/tablestore/support/what-do-i-need-to-specify-when-i-create-a-table) — first primary key column, range splitting, load skew; cập nhật 29/04/2026.
- [Tablestore: Basic concepts and CUs](https://www.alibabacloud.com/help/en/tablestore/table-store-service/product-overview/basic-concepts) — read/write CU tính theo row size và throttling.
- [Tablestore: Reserved read/write throughput](https://www.alibabacloud.com/help/en/tablestore/product-overview/what-is-reserved-read-or-write-throughput) — reserved/on-demand CUs và billing; cập nhật 01/07/2026.
- [Tablestore: Monitoring and alerts](https://www.alibabacloud.com/help/en/tablestore/monitor-and-alert) — CloudMonitor averages và microburst; cập nhật 04/09/2026.
- [Tablestore: Error codes](https://www.alibabacloud.com/help/en/tablestore/developer-reference/error-codes) — OTSCapacityUnitExhausted, OTSFlowControl và retry rules.

### 26.3. Lindorm và MongoDB

- [Lindorm: Wide table design best practices](https://www.alibabacloud.com/help/en/lindorm/user-guide/wide-table-design-best-practices) — regions, splits, pre-splits, row/range/tail hotspots; cập nhật 2026.
- [Lindorm: Partition a search index](https://www.alibabacloud.com/help/en/lindorm/user-guide/partition-index) — hash partitioning, multi-level partitioning theo version.
- [ApsaraDB for MongoDB: Configure sharding](https://www.alibabacloud.com/help/en/mongodb/use-cases/configure-sharding-to-maximize-the-performance-of-shards) — cardinality/frequency/monotonicity, hashed vs range, shard-key changes; cập nhật 04/08/2026.
- [ApsaraDB for MongoDB: Shard add/remove progress](https://www.alibabacloud.com/help/en/mongodb/use-cases/confirm-the-progress-of-adding-or-removing-shard-nodes) — balancer và unsplittable jumbo chunks; cập nhật 2026.

### 26.4. Java/Spring Boot

- [Spring Data Redis reference](https://docs.spring.io/spring-data/redis/reference/redis.html) — RedisTemplate, connection factories và serialization.
- [Spring Boot SQL databases](https://docs.spring.io/spring-boot/reference/data/sql.html) — DataSource/JdbcTemplate và database configuration.
- [Caffeine cache documentation](https://github.com/ben-manes/caffeine/wiki) — local cache eviction/expiration/load semantics.

**Kết luận:** Capacity planning cho **Cache và cơ sở dữ liệu NoSQL** trên Alibaba Cloud phải kết hợp **dung lượng, QPS/CU, bytes/s, latency p99, connections, per-shard load, key distribution, HA và chi phí**. Tair/Redis không tự chia một hot key; Tablestore/Lindorm có thể bị tail hotspot với partition key tăng dần; MongoDB vẫn cần shard key có cardinality và query locality tốt. Kỹ thuật L1/L2 cache, TTL jitter, coalescing, partition bucketing và rate limiting chỉ có giá trị khi được kiểm thử với **data freshness, idempotency, tenant security và business correctness**. Đo lường theo từng shard/partition, diễn tập cache outage và giữ dữ liệu bền vững tại đúng data store là cơ sở để ứng dụng Spring Boot trên ECS, ACK hoặc SAE mở rộng ổn định và kiểm soát chi phí.
