# INFO theo nhóm chỉ số và vai trò từng nhóm

## 1. Vì sao Redis INFO là điểm bắt đầu của quan sát vận hành?

Ứng dụng Java dùng Redis để cache, quản lý session, xử lý String/Hash/Set/Sorted Set/Streams hay làm thành phần của một hệ thống replication và Redis Cluster. Khi Redis chậm hoặc ứng dụng báo timeout, câu hỏi không chỉ là **Redis còn trả PING hay không**, mà là **đang nghẽn ở lớp nào**:

- Dung lượng dataset, RSS hoặc fragmentation đang tăng?
- Client connection pool có quá nhiều kết nối và lệnh blocking?
- Redis đang chờ RDB BGSAVE, AOF rewrite hoặc gặp lỗi ghi AOF?
- Cache miss, key expiration và eviction có tăng bất thường?
- Một replica có bị mất liên kết hoặc theo sau primary quá xa?
- CPU tăng vì một nhóm lệnh, ứng dụng gửi lệnh lỗi hay vì hoạt động nền?
- Số hash slot của Cluster có được phục vụ đầy đủ?

**INFO** là lệnh cung cấp nhiều thống kê về một **Redis server instance** được phân thành các **section**. Mỗi section trả lời một tập câu hỏi vận hành riêng. Điều quan trọng là **đọc đúng chỉ số, đúng phạm vi node, đúng đơn vị và đúng khoảng thời gian**, chứ không chỉ chụp một bản INFO lớn rồi nhìn vài con số.

~~~mermaid
flowchart TD
    A["Ứng dụng Java: Redis timeout / cache miss / lỗi ghi"] --> B["Xác định endpoint, Redis version, node/role"]
    B --> C["INFO server + clients"]
    C --> D{"Triệu chứng nổi bật?"}
    D --> E["Memory / keyspace / stats"]
    D --> F["Persistence / replication"]
    D --> G["CPU / commandstats / latencystats"]
    D --> H["Cluster / sentinel / module"]
    E --> I["Đối chiếu metrics theo thời gian và lớp OS/Java"]
    F --> I
    G --> I
    H --> I
    I --> J["Khoanh vùng nguyên nhân → thử nghiệm / khắc phục an toàn"]
~~~

Ví dụ một API GET sản phẩm tăng latency p99 từ 8 ms lên 150 ms. **INFO stats** có thể cho thấy keyspace_misses tăng; **INFO memory** cho thấy used_memory sát maxmemory; **INFO stats** cũng báo evicted_keys tăng. Đây là manh mối để kiểm tra cache eviction và database fallback, **chưa phải chứng cứ Redis xử lý chính lệnh GET mất 150 ms**. Cần ghép dữ liệu Java, database, network và latency tại Redis.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Sử dụng **INFO**, **INFO section**, **INFO default/all/everything**, hiểu cách Redis trả dữ liệu và sự khác biệt theo phiên bản.
2. Nêu vai trò của **server, clients, memory, persistence, stats, replication, cpu, commandstats, errorstats, latencystats, cluster, sentinel, keyspace** và các section bổ sung.
3. Đọc chính xác các metric quan trọng và phân biệt **gauge, counter, rate, tỷ lệ và dữ liệu theo node**.
4. Tính **commands/s**, **network throughput**, **cache lookup hit ratio**, **eviction rate** và phân tích **counter reset**.
5. Không nhầm **Redis latency** với **Java request latency**, hoặc **INFO cluster** với **CLUSTER INFO**.
6. Thu thập chỉ số trên standalone, primary/replica, Sentinel và Redis Cluster một cách có kiểm soát.
7. Xây một đoạn Java Lettuce đọc và phân tích INFO robust; thiết kế dashboard, alert và runbook điều tra sự cố.

## 2. Cú pháp INFO, chọn section và định dạng phản hồi

### 2.1. Cú pháp

~~~text
INFO [section [section ...]]
~~~

Ví dụ truy vấn:

~~~bash
# Mặc định: chỉ các section Redis đặt vào nhóm default.
redis-cli -p 6379 INFO

# Một nhóm:
redis-cli -p 6379 INFO memory
redis-cli -p 6379 INFO replication
redis-cli -p 6379 INFO commandstats

# Nhiều nhóm trong một lệnh (server hỗ trợ cú pháp này):
redis-cli -p 6379 INFO server clients stats

# Các lựa chọn phạm vi:
redis-cli -p 6379 INFO default
redis-cli -p 6379 INFO all
redis-cli -p 6379 INFO everything
~~~

**INFO không tham số** tương đương yêu cầu **default**. **INFO all** trả những section tiêu chuẩn rộng hơn, nhưng **không tự bao gồm toàn bộ dữ liệu INFO do module tự sinh**; **INFO everything** có thể gồm thêm thông tin do module cung cấp.

Không giả định **INFO all** đồng nghĩa với việc có tất cả metric mà bạn đã từng thấy trong mọi Redis version: một số section/metric mới hoặc đòi hỏi tính năng theo dõi được bật, còn dữ liệu modules chỉ có khi module xuất thông tin.

### 2.2. Định dạng text và cách parse

INFO trả một text response theo cấu trúc:

~~~text
# Server
redis_version:7.4.0
redis_mode:standalone
uptime_in_seconds:3600

# Clients
connected_clients:21
blocked_clients:2

# Keyspace
db0:keys=12500,expires=11320,avg_ttl=85000
~~~

**Đây là output minh họa**, không phải kết quả đã được đọc từ máy của bạn. Redis đặt tên section ở dòng bắt đầu bằng **#**, sau đó là **field:value**, thường kết thúc bằng CRLF.

Phân tích dữ liệu:

1. Bỏ qua dòng trống và dòng header bắt đầu **#** khi lấy metric.
2. Chia mỗi dòng dữ liệu tại **dấu hai chấm đầu tiên**, không tách mọi dấu hai chấm.
3. Giữ nguyên string thô cho những field có giá trị dạng danh sách, ví dụ **db0:keys=...,expires=...,avg_ttl=...** hoặc **cmdstat_get:calls=...,usec=...**.
4. Convert về **long/double** có kiểm tra định dạng/overflow, không dùng int 32-bit cho counter lớn.
5. Không coi field chưa biết hoặc field không xuất hiện là parse failure.
6. Lưu kèm **node, role, Redis version và thời điểm thu thập**.

### 2.3. INFO là ảnh chụp của một server, không phải transaction snapshot toàn hệ thống

Một lần INFO phản ánh các giá trị của **server được kết nối** ở thời điểm nó xử lý lệnh; các metric có thể được cập nhật trong quá trình vận hành. Nó **không** có nghĩa:

- Có một transaction snapshot đồng bộ với Java, PostgreSQL và tất cả Redis primary.
- Các lần lấy mẫu từ primary và replica cách nhau vài giây cùng thuộc một thời điểm.
- Counter không bao giờ reset, vì process có thể restart hoặc bị **CONFIG RESETSTAT**.
- Số liệu ở một Redis node đại diện cho cả Redis Cluster.

Khi điều tra failover, luôn ghi thời điểm, Redis **run_id**, role và endpoint của từng mẫu. Nếu node đổi hoặc restart, các delta counter trước/sau không thể tính như một chuỗi liên tục.

### 2.4. Bảo mật, ACL và managed Redis

Theo tài liệu Redis Open Source, INFO thuộc nhóm quyền ACL **@slow** và **@dangerous**. Tên nhóm *dangerous* không có nghĩa INFO tự ghi hoặc xóa dữ liệu; đó là phân loại quyền vì lệnh có thể tiết lộ metadata vận hành. Managed Redis có thể giới hạn khả năng INFO theo chính sách riêng.

Không cấp quyền quản trị toàn bộ cho tài khoản ứng dụng chỉ để đọc INFO. Hãy dùng **monitoring principal** có quyền tối thiểu, TLS/ACL khi cần và không để INFO chứa hostname, địa chỉ node, thư mục cấu hình hay thông số nội bộ bị lộ trong log công khai.

Nếu bị **NOPERM**, phân biệt quyền truy cập với lỗi Redis; kiểm tra policy và kênh metric của nhà cung cấp, không tự chỉnh ACL production trái quy trình.

### 2.5. Chọn section có chủ đích để giảm nhiễu

~~~text
GET timeout               -> clients + stats + commandstats + latencystats
OOM / eviction            -> memory + stats + keyspace
Replica disconnected     -> replication + stats + clients
AOF write error          -> persistence + memory + server
Sau Redis restart        -> server + persistence + replication + keyspace
Cluster MOVED/CLUSTERDOWN -> cluster + server + replication; thêm CLUSTER INFO/NODES
~~~

Đây là **bản đồ bắt đầu điều tra**, không phải nguyên nhân chắc chắn. Ví dụ p99 tăng do network dù INFO latencystats bình thường; phải đối chiếu toàn đường request.

## 3. Bản đồ section INFO và vai trò của từng nhóm

| Section | Mục tiêu quan sát | Câu hỏi đầu tiên |
| --- | --- | --- |
| **server** | Phiên bản, mode, uptime, run_id | Redis này là ai, vừa restart không? |
| **clients** | Connections, blocked/tracking/buffers | Pool hoặc blocking có bất thường? |
| **memory** | Dataset/overhead, RSS, maxmemory, fragmentation | Node có thiếu RAM không? |
| **persistence** | RDB/AOF, load/rewrite/fsync, kết quả background task | Dữ liệu được lưu bền đúng chính sách? |
| **stats** | Ops, network, hit/miss, expiry/eviction, full sync | Tải và lỗi thay đổi thế nào? |
| **replication** | Primary/replica role, offsets, link, backlog | Replica có theo kịp không? |
| **cpu** | CPU user/system của process/main thread/child | Thành phần nào tốn CPU? |
| **commandstats** | Calls, usec, rejected/failed theo lệnh | Lệnh nào gây tải/lỗi? |
| **errorstats** | Error replies phân loại prefix | ERR/WRONGTYPE/OOM/READONLY tăng? |
| **latencystats** | Percentiles thời gian thực thi theo lệnh | Lệnh nào có tail latency cao? |
| **cluster** | cluster_enabled | Instance có ở Cluster mode? |
| **sentinel** | Metrics của Sentinel | Sentinel giám sát gì, TILT không? |
| **keyspace** | Key count, expires, avg_ttl theo database | Dữ liệu/TTL phân bố ra sao? |
| **modules** | Module stats/sections | Search/JSON/Vector hoặc module đang dùng tài nguyên gì? |

Redis hiện đại còn có **threads** (Redis 8.0+), **keysizes**, **hotkeys**, **streams** và những section khác theo version/tính năng. Một số field không có nếu cấu hình theo dõi chưa bật.

### 3.1. Những nhóm dễ bị nhầm

| Muốn biết | Xem trước | Cần phân biệt |
| --- | --- | --- |
| Cluster sẵn sàng phục vụ? | **CLUSTER INFO** | **INFO cluster** chủ yếu trả cluster_enabled |
| Cache hit tốt? | **INFO stats: keyspace_hits/misses** | Không thay tỷ lệ cache hit của ứng dụng |
| Node gần hết RAM? | **INFO memory** | Không thay container/OS memory & CoW |
| Replica lag? | **INFO replication** trên primary và replica | Không tự bảo đảm RPO sau failover |
| Lệnh GET chậm tại server? | **INFO latencystats** | Không phải end-to-end Java/HTTP latency |
| Nhiều client chờ? | **INFO clients: blocked_clients** | Không đo thời gian Java đợi pool |
| Có lệnh lỗi? | **INFO errorstats/commandstats** | Không thay Java exception context |
| Cluster có bao nhiêu key? | **INFO keyspace** từng primary | Một node không đại diện toàn Cluster |

### 3.2. Chu kỳ lấy mẫu phải phù hợp

**Server version** ít thay đổi, nhưng **run_id** rất quan trọng khi restart. **connected_clients**, **used_memory** và replica link cần quan sát định kỳ. Các counter như total_commands_processed phải tính delta/rate từ nhiều mẫu. Không nhất thiết gọi **INFO everything** mỗi giây trên hàng nghìn node: chọn section cần thiết, sử dụng exporter được kiểm chứng và tăng tần suất có kiểm soát khi điều tra ngắn hạn.

## 4. INFO server: xác định danh tính và vòng đời Redis

~~~bash
redis-cli -p 6379 INFO server
~~~

| Field | Vai trò |
| --- | --- |
| **redis_version** | Xác định version, tính năng và tập metrics có thể có |
| **redis_mode** | standalone, sentinel hoặc cluster |
| **run_id** | Danh tính của một lần chạy process |
| **uptime_in_seconds** | Thời gian từ lúc process khởi động |
| **process_id** | PID Redis, không thay Cluster node ID |
| **tcp_port** | Cổng server lắng nghe |
| **os**, **arch_bits** | Nền tảng có thể ảnh hưởng memory/allocator |
| **config_file** | Đường dẫn file config khi có; không phải mọi cấu hình runtime |
| **hz**, **configured_hz** | Tần suất công việc định kỳ của event loop |
| **io_threads_active** | Thông tin I/O threads tùy version/config |

### 4.1. Phát hiện restart và đổi endpoint

Dashboard thấy **total_commands_processed từ 8 triệu giảm xuống 300**. Có thể process đã restart, collector chuyển từ primary A sang node B hoặc collector đọc sai endpoint. Đọc **run_id**, **uptime** và nhãn **node/role** trước khi tính rate. Counter giảm do reset **không phải** negative commands/s.

PID có thể bị container tái sử dụng, hostname có thể trỏ load balancer. Dùng nhãn ổn định **environment, cluster, node ID/endpoint, role** và dấu restart/run_id để xác định mẫu thuộc process nào. Tránh đưa run_id vào chuỗi time-series label có cardinality không giới hạn nếu không cần.

### 4.2. Giải thích thiếu field sau nâng cấp

Một exporter viết cho Redis 6 có thể không thấy **threads** từ Redis 8.0 hoặc metric mới của Redis 8.x. Trong rolling upgrade, các node có thể tạm có tập field khác nhau. Parser cần **bỏ qua unknown field**, chấp nhận missing field, ghi nhận version. Không tự chuyển mọi giá trị vắng mặt thành **0** vì điều đó có thể che dấu tính năng chưa hỗ trợ.

## 5. INFO clients: kết nối, blocking và bộ đệm

~~~bash
redis-cli -p 6379 INFO clients
~~~

| Field | Kiểu | Diễn giải |
| --- | --- | --- |
| **connected_clients** | Gauge | Client connections hiện tại, không gồm replication links |
| **maxclients** | Cấu hình/gauge | Giới hạn số connection tương ứng |
| **blocked_clients** | Gauge | Client đang chờ các lệnh blocking |
| **client_recent_max_input_buffer** | Gauge | Input buffer lớn nhất hiện quan sát |
| **client_recent_max_output_buffer** | Gauge | Output buffer lớn nhất hiện quan sát |
| **tracking_clients** | Gauge | Client trong cơ chế client-side caching tracking |
| **clients_in_timeout_table** | Gauge | Client trong timeout table |
| **pubsub_clients** | Gauge | Pub/sub clients, tùy version |
| **watching_clients** | Gauge | Client sử dụng WATCH, tùy version |

### 5.1. Kết nối nhiều chưa chắc là người dùng nhiều

**connected_clients** đếm kết nối Redis, không phải HTTP user. Một JVM có pool 50 connection có thể phục vụ hàng nghìn request; ngược lại nhiều pod/reconnect storm có thể làm Redis chạm maxclients dù traffic thấp.

### 5.2. blocked_clients có thể là hành vi đúng

Một consumer dùng **XREADGROUP BLOCK**, **BLPOP** hay lệnh blocking có thể làm blocked_clients lớn hơn 0 dù hệ thống khỏe mạnh. Hãy so sánh với **số worker mong đợi** và metrics Java về pool wait, thread count, pending requests, không mặc định blocked_clients > 0 là lỗi.

### 5.3. Khi client connections tăng đột biến

1. Đối chiếu số pod/JVM và giới hạn connection pool.
2. Kiểm tra reconnect loop hoặc tạo RedisClient mỗi request.
3. Đo **INFO stats: rejected_connections** và giới hạn **maxclients**.
4. Xem output buffer của subscriber/slow consumer khi được phép dùng **CLIENT LIST**.
5. Kiểm tra số connection blocking hoặc pub/sub có phù hợp thiết kế không.

Không tùy tiện tăng maxclients khi file descriptors, RAM và client buffers chưa được đánh giá. Không dùng CLIENT KILL trên production chỉ để làm đẹp dashboard.

### 5.4. Redis không đo thời gian mượn connection tại Java

~~~text
HTTP request
  -> đợi 200 ms mượn connection từ pool
  -> Redis thực thi GET trong 0,1 ms
  -> HTTP latency có thể vượt 200 ms
~~~

**INFO clients** và **INFO latencystats** có thể bình thường, còn **pool wait** của Java rất cao. Phải có metrics ứng dụng để biết toàn bộ thời gian request.

## 6. INFO memory: dataset, overhead, RSS và maxmemory

### 6.1. Những field nên theo dõi

~~~bash
redis-cli -p 6379 INFO memory
~~~

| Field | Ý nghĩa thực tế |
| --- | --- |
| **used_memory** | Byte đã được Redis cấp phát qua allocator |
| **used_memory_human** | Biểu diễn dễ đọc, không dùng để tính toán |
| **used_memory_peak** | Đỉnh memory đã được ghi nhận |
| **used_memory_dataset** | Phần memory Redis phân loại là dataset |
| **used_memory_overhead** | Metadata và các overhead theo cách Redis tính |
| **used_memory_rss** | Resident memory mà OS nhìn thấy cho process |
| **maxmemory** | Ngân sách memory được cấu hình, 0 có ý nghĩa đặc biệt |
| **maxmemory_policy** | Cách xử lý khi vượt ngân sách |
| **mem_fragmentation_ratio** | Tỷ số chênh lệch có phụ thuộc nền tảng và tải |
| **allocator_frag_bytes** | Dấu hiệu fragmentation tại allocator |
| **mem_clients_normal** | Bộ nhớ cấp phát cho client thường |
| **mem_replication_backlog** | Dung lượng replication backlog |
| **lazyfree_pending_objects** | Đối tượng đang chờ giải phóng ở background |

Một số field có thể vắng hoặc đổi tên tùy Redis version/allocator. **Không** coi used_memory_rss trừ used_memory chính xác bằng memory leak.

### 6.2. used_memory, RSS và lượng payload khác nhau

~~~text
Application payload:           2,8 GiB
Redis dataset + overhead:      4,0 GiB used_memory (ví dụ)
Redis process RSS:             5,5 GiB
Child process / CoW:           phát sinh tùy workload
~~~

**Đây là con số minh họa**, không phải báo cáo từ một instance thật. RAM toàn máy/container còn chịu ảnh hưởng allocator fragmentation, client/replication buffers, hoạt động fork/copy-on-write trong BGSAVE hoặc BGREWRITEAOF, và OS page cache.

**maxmemory không phải giới hạn tuyệt đối cho toàn RSS hoặc child process**. Không cấu hình container memory limit sát maxmemory nếu workload cần headroom cho fork, CoW hay module.

### 6.3. Tỷ lệ sử dụng RAM phải có mẫu số đúng

Khi maxmemory > 0:

\[
\text{Redis budget pressure}=\frac{\text{used\_memory}}{\text{maxmemory}}\times100\%.
\]

Chỉ số này **không** bằng RSS/container limit. Nên hiển thị riêng:

- **used_memory/maxmemory**: áp lực trên ngân sách Redis.
- **used_memory_rss/container limit**: rủi ro OOM cấp container (cần cộng những process liên quan nếu có).
- **allocator_frag_bytes**, **used_memory_peak**: fragmentation, peak và bộ nhớ giữ lại.
- **evicted_keys rate** và OOM errors: hậu quả thực tế của chính sách memory.

### 6.4. Các chỉ số bổ sung

~~~bash
redis-cli -p 6379 MEMORY STATS
redis-cli -p 6379 MEMORY USAGE cache:product:42
redis-cli -p 6379 MEMORY DOCTOR
~~~

**MEMORY USAGE key** ước lượng memory của một key, không bao quát toàn node. **MEMORY STATS** cho chi tiết allocator/overhead. Không lạm dụng **MEMORY USAGE ... SAMPLES 0** cho hàng triệu aggregate lớn vì có thể rất tốn CPU.

### 6.5. RSS không giảm ngay sau DEL có thể là bình thường

Khi Redis xóa nhiều key, used_memory giảm nhưng RSS vẫn cao vì allocator có thể giữ pages để tái sử dụng. Cần xem peak, fragmentation, memory churn và nền tảng trước khi kết luận leak. Không tự khởi động lại Redis hoặc gọi MEMORY PURGE chỉ từ một snapshot RSS cao.

### 6.6. Memory phải được nối với CPU, latency và eviction

Một thay đổi encoding Hash có thể giảm RAM nhưng tăng CPU, gây HGET/HSET p99 xấu. Một cache đã đầy có thể tăng eviction và làm database tải hơn. **INFO memory** là điểm bắt đầu, còn lời giải đòi hỏi **INFO stats, cpu, commandstats, latencystats** và metrics Java/database.

## 7. INFO persistence: RDB, AOF và khả năng khôi phục

### 7.1. Vai trò

~~~bash
redis-cli -p 6379 INFO persistence
~~~

**Persistence** trả lời: RDB/AOF có được cấu hình và thực sự hoạt động không; snapshot/rewrite/load có lỗi không; quá trình fork/copy-on-write tạo áp lực bộ nhớ không?

| Field | Ý nghĩa |
| --- | --- |
| **loading** | Đang nạp dataset lúc khởi động hay không |
| **rdb_bgsave_in_progress** | Background RDB save đang chạy |
| **rdb_last_bgsave_status** | Trạng thái lần BGSAVE gần nhất |
| **rdb_last_save_time** | Epoch timestamp của snapshot thành công gần nhất |
| **rdb_changes_since_last_save** | Số thay đổi từ lần snapshot phù hợp |
| **rdb_last_bgsave_time_sec** | Thời gian BGSAVE gần nhất |
| **aof_enabled** | AOF đang bật hay không |
| **aof_rewrite_in_progress** | AOF rewrite đang chạy |
| **aof_last_bgrewrite_status** | Trạng thái AOF rewrite gần nhất |
| **aof_last_write_status** | Trạng thái thao tác ghi AOF gần nhất |
| **aof_current_size**, **aof_base_size** | Dung lượng AOF và mốc base, khi có |
| **aof_pending_bio_fsync**, **aof_delayed_fsync** | Hoạt động/độ trễ fsync, khi có |
| **current_cow_size**, **rdb_last_cow_size** | Áp lực copy-on-write lúc fork và lần snapshot |

Một số trường chỉ xuất hiện khi AOF bật, một job đang diễn ra hoặc version hỗ trợ. Không coi field vắng mặt mặc nhiên là 0 hoặc hoạt động thành công.

### 7.2. BGSAVE trả nhận lệnh không có nghĩa snapshot đã hoàn thành

~~~text
BGSAVE -> Background saving started
INFO persistence: rdb_bgsave_in_progress:1
...
INFO persistence: rdb_bgsave_in_progress:0
INFO persistence: rdb_last_bgsave_status:ok
~~~

Ví dụ này chỉ thể hiện tiến trình lý tưởng. **BGSAVE** khởi động công việc nền; phải đợi và xác nhận kết quả mới có thể nói snapshot thành công. Kể cả có file RDB trên disk, nó có thể là bản **cũ** nếu lần save mới thất bại.

### 7.3. AOF enabled không đồng nghĩa mọi ghi đã fsync

AOF có các chính sách như **appendfsync always/everysec/no**. **aof_enabled:1** chỉ cho biết cơ chế được bật, không chứng minh mọi SET vừa trả OK đã được lưu bền trên đĩa hoặc replica. Khi yêu cầu tăng mức xác nhận, các cơ chế như **WAIT** (replica nhận replication) và **WAITAOF** (node AOF fsync theo điều kiện và phiên bản hỗ trợ) có phạm vi riêng.

Nếu **aof_last_write_status:err**, không tiếp tục báo hệ thống “durable” vì key vẫn đọc được từ RAM. Kiểm tra disk, volume, quota, permission, log Redis, write failure và backup.

### 7.4. Liên hệ RPO/RTO

- **RPO**: khoảng mất dữ liệu tối đa mà nghiệp vụ cho phép.
- **RTO**: khoảng thời gian phục hồi dịch vụ tối đa.
- **INFO persistence** là một nguồn trạng thái, không phải bài thử khôi phục thực tế.

Muốn xác nhận RPO/RTO phải diễn tập crash/failover/restore có kiểm soát, đo dữ liệu còn lại và thời gian end-to-end của ứng dụng. Không suy “everysec bảo đảm mất tối đa đúng một giây trong mọi loại lỗi”.

### 7.5. Bối cảnh fork, CoW và độ trễ

BGSAVE/BGREWRITEAOF có thể dùng tiến trình nền, gây fork latency, copy-on-write memory và disk I/O. Nếu Java p99 tăng đúng lúc persistence hoạt động, hãy ghép **INFO persistence: current_cow_size**, **INFO stats: latest_fork_usec**, **INFO memory: RSS**, metrics disk/OS và thời gian thực thi command.

Đừng tắt persistence của primary production để thử suy luận về latency. Nếu cần thay cấu hình, chuẩn bị backup, runbook, môi trường staging và đánh giá hậu quả mất dữ liệu.

### 7.6. Khi Redis khởi động mà chưa sẵn sàng

Trong lúc loading, Redis có thể cung cấp các field như loading_loaded_bytes, loading_loaded_perc và loading_eta_seconds. Một số loại request có thể bị từ chối/chưa phục vụ như bình thường trong quá trình nạp dữ liệu.

Sức khỏe service không đơn giản là một PING: readiness còn phụ thuộc dataset đã load, replication state, Cluster ownership, khả năng truy cập Java và warm-up cache.

## 8. INFO stats: tải lệnh, network, cache lookup, expiration và eviction

### 8.1. Vai trò của stats

~~~bash
redis-cli -p 6379 INFO stats
~~~

Đây là section quan trọng để nhìn **tải tổng thể** và **các sự kiện đã xảy ra** kể từ lúc counter được khởi tạo/reset. Cần phân biệt chỉ số tức thời với counter tích lũy.

| Field | Kiểu | Cách đọc |
| --- | --- | --- |
| **total_commands_processed** | Counter | Tổng số lệnh đã được xử lý kể từ mốc reset |
| **instantaneous_ops_per_sec** | Rate ước lượng tức thời | Số commands/s ở cửa sổ Redis đang tính |
| **total_connections_received** | Counter | Tổng kết nối đã được chấp nhận |
| **rejected_connections** | Counter | Kết nối bị từ chối do maxclients |
| **total_net_input_bytes** | Counter | Byte nhận qua network |
| **total_net_output_bytes** | Counter | Byte gửi qua network |
| **instantaneous_input_kbps** | Rate ước lượng | Tốc độ network đầu vào |
| **instantaneous_output_kbps** | Rate ước lượng | Tốc độ network đầu ra |
| **keyspace_hits** | Counter | Lookup key thành công trong main dictionary |
| **keyspace_misses** | Counter | Lookup key không tìm thấy trong main dictionary |
| **expired_keys** | Counter | Key bị expiration |
| **evicted_keys** | Counter | Key bị eviction do maxmemory |
| **sync_full** | Counter | Full replication resync |
| **sync_partial_ok** | Counter | Partial resync được chấp nhận |
| **sync_partial_err** | Counter | Partial resync không được chấp nhận |
| **latest_fork_usec** | Giá trị thời gian | Thời gian fork gần nhất, microseconds |

Ngoài ra có thể có **evicted_clients**, **active_defrag_hits**, **total_forks** và chỉ số replication network riêng theo phiên bản.

### 8.2. instantaneous_ops_per_sec không phải số API requests/s

Một request HTTP có thể gọi Redis nhiều lần:

~~~text
GET /cart/42
    -> HGETALL cart:42
    -> GET cart:42:version
    -> EXPIRE cart:42 3600
~~~

Một HTTP request có thể tạo **3 Redis commands**, chưa kể metrics exporter/health check, scripts hoặc giao tiếp nội bộ. Vì thế **instantaneous_ops_per_sec=3000** không có nghĩa ứng dụng đang nhận 3000 HTTP requests/s.

Muốn tính load ứng dụng, so sánh với **Java HTTP RPS** và instrumentation số Redis operations per request.

### 8.3. Cache hit ratio từ counter

Công thức thường dùng cho lookup trong Redis:

\[
\operatorname{hitRatio}=
\frac{\Delta \text{keyspace\_hits}}
{\Delta \text{keyspace\_hits}+\Delta \text{keyspace\_misses}}.
\]

Ví dụ hai mẫu cách nhau một phút:

~~~text
T0: keyspace_hits=100000  keyspace_misses=20000
T1: keyspace_hits=109000  keyspace_misses=21000

Delta hits   = 9000
Delta misses = 1000
Lookup hit ratio trong khoảng = 9000 / 10000 = 90%
~~~

Đây là **tỷ lệ tra cứu dictionary của Redis**, không phải chắc chắn 90% request ứng dụng không cần query SQL. Một request có nhiều key lookup, script/command có thể chạm nhiều key, caching layer có thể sử dụng client-side caching, và một key có tồn tại nhưng payload không hợp lệ với nghiệp vụ.

Nếu tổng delta hits+misses bằng 0, **không chia cho 0** và không tự hiển thị 100%.

### 8.4. Expiration khác eviction

**expired_keys** tăng khi key hết hạn theo TTL và Redis loại bỏ theo cơ chế expiration. **evicted_keys** tăng khi Redis loại key vì áp lực maxmemory và policy tương ứng.

~~~text
TTL hết -> expired_keys tăng, không nhất thiết do thiếu RAM.
maxmemory pressure -> evicted_keys tăng, dù TTL chưa đến hạn.
~~~

Nếu cache miss tăng, hãy xem **expired_keys rate**, **evicted_keys rate**, TTL phân phối và pattern traffic. Không khuyên tăng maxmemory khi nguyên nhân chính là TTL quá ngắn; cũng không khuyên tăng TTL khi key đang bị evict vì memory pressure.

### 8.5. Network bytes và throughput

Lấy hai mẫu **total_net_input_bytes**, **total_net_output_bytes** cách nhau 30 giây:

\[
\operatorname{inBytesPerSecond}=
\frac{\text{inputBytes}(t_1)-\text{inputBytes}(t_0)}
{t_1-t_0}.
\]

Đừng trộn byte/s và kbps theo cách ghi của Redis mà không kiểm tra đơn vị (KB ở một số metric có quy ước riêng). Khi so sánh với network interface metrics cần biết Redis counter có bao gồm replication traffic ở version/config đang dùng hay được tách vào **total_net_repl_input_bytes/total_net_repl_output_bytes**.

### 8.6. Full resync là tín hiệu tốn tài nguyên

Nếu **sync_full** tăng thường xuyên:

- Replica có thể reconnect sau khi mất mạng lâu.
- Replication backlog không đủ giữ thay đổi để partial resync.
- Node restart hoặc topology thay đổi.
- Diskless sync/network throughput/memory có thể chịu tải lớn.

Kết hợp với **INFO replication**, persistence, log và network. Chỉ tăng replication backlog không đủ nếu replica thường xuyên down vì bug cấu hình hoặc network.

### 8.7. Không tính delta xuyên reset

Counter tích lũy có thể về 0 sau restart hoặc **CONFIG RESETSTAT**. Nếu T0=20.000 và T1=200 sau khi run_id đổi, giá trị delta thô -19.800 **không phải số lệnh âm**. Cần tách các interval qua reset và đánh dấu missing/unknown rate thay vì âm hoặc spike giả.

## 9. INFO replication: primary, replica, offset và backlog

### 9.1. Vai trò

~~~bash
redis-cli -p 6379 INFO replication
~~~

Replicas dùng để duy trì bản sao và hỗ trợ failover, nhưng replication thường **asynchronous**. INFO replication cho biết trạng thái kết nối/offset/buffer, **không tự chứng minh mọi ghi đã ACK đều nằm trên replica sẽ được promote**.

| Field | Khi nào hữu ích |
| --- | --- |
| **role** | Server đang là master (primary) hay slave (replica theo tên field Redis) |
| **connected_slaves** | Primary có bao nhiêu replica đang kết nối |
| **master_replid** | Danh tính generation của replication stream |
| **master_repl_offset** | Offset replication hiện tại của server |
| **repl_backlog_active**, **repl_backlog_size** | Backlog có hoạt động/đủ lớn không |
| **repl_backlog_histlen** | Lượng dữ liệu hiện được backlog giữ |
| **master_link_status** | Replica có liên kết tới primary up/down |
| **master_last_io_seconds_ago** | Số giây từ tương tác gần nhất trên replica |
| **master_sync_in_progress** | Replica đang full sync hay không |
| **slave_repl_offset** | Offset replication trên replica theo tên field Redis |
| **slaveXXX** | Dòng cho mỗi replica: endpoint, state, offset và lag |
| **master_failover_state** | Trạng thái failover nếu đang diễn ra |

### 9.2. Quan sát ở cả primary và replica

~~~text
Primary A: role=master, master_repl_offset=1000000
Replica B: role=slave, master_link_status=up,
           slave_repl_offset=997000
~~~

Nếu hai con số được lấy gần cùng thời điểm, chênh lệch xấp xỉ **3000 bytes replication stream**, **không phải 3000 Redis commands hay 3000 keys bị thiếu**. Offset tăng theo lượng dữ liệu trong replication stream, không theo số bản ghi nghiệp vụ.

Mẫu từ hai node lệch thời gian, network delay và write rate thay đổi có thể làm chênh lệch khó diễn giải. Cần timestamp, role, node ID và topology hợp lệ.

### 9.3. Lag giây và lag byte không giống nhau

Dòng **slaveXXX** ở primary có thể có thuộc tính **lag** theo quan sát gần đây, trong khi offset giúp ước lượng độ trễ stream. Một replica vừa reconnect có thể báo link up nhưng vẫn đang full synchronization hoặc offset chưa theo kịp. **master_link_status:up không đồng nghĩa dữ liệu đã đồng bộ hoàn toàn**.

Đừng convert 3000 bytes thành “mất tối đa 3 giây” bằng phép chia đoán; write throughput dao động và một lệnh lớn có thể chiếm nhiều byte.

### 9.4. Replication backlog và full sync

Backlog giúp replica reconnect thực hiện **partial resync** khi dữ liệu cần bắt kịp còn nằm trong backlog và replication ID/offset phù hợp. Nếu thiếu, có thể cần full sync, gây network/disk/RAM pressure. Theo dõi:

- **INFO replication**: backlog, connected_slaves, offset/link state.
- **INFO stats**: sync_full, sync_partial_ok, sync_partial_err.
- **INFO persistence**: loading/snapshot và fork.
- OS network, disk, Docker/Kubernetes restart events.

### 9.5. Trong Cluster, INFO replication chỉ nói về một shard/node

~~~text
Primary A (slots 0..5460)   -> Replica A1
Primary B (slots 5461..10922) -> Replica B1
Primary C (slots 10923..16383) -> Replica C1
~~~

INFO replication của A không chứa đầy đủ trạng thái replica của B/C. Muốn quan sát toàn Cluster phải scrape từng primary/replica và gắn nhãn đúng. Khi slot reshard hoặc failover, theo dõi thêm **CLUSTER NODES**, **CLUSTER SHARDS**, **CLUSTER INFO**.

### 9.6. WAIT và WAITAOF không phải metric có sẵn trong INFO replication

**WAIT** có thể chờ replica ACK mức replication offset của các ghi thuộc connection; **WAITAOF** trên Redis hỗ trợ có thể chờ AOF fsync local/replicas. Kết quả của chúng không đồng nghĩa **master_link_status** hay **slaveXXX lag** trong INFO.

Nếu nghiệp vụ yêu cầu xác nhận đặc biệt, instrument **kết quả ứng dụng nhận** từ WAIT/WAITAOF, thay vì suy luận từ INFO rằng những ACK đó chắc chắn đã xảy ra.

### 9.7. Chẩn đoán sau failover

Khi một replica được promote:

1. Xác định role mới, master_replid/master_repl_offset và run_id từng node.
2. Đọc trạng thái Cluster/Sentinel nếu có.
3. Kiểm tra key/transaction theo request ID quan trọng, tránh kết luận dữ liệu đủ từ mỗi **connected_slaves**.
4. Theo dõi replication full sync và memory pressure của node mới.
5. Xem policy ghi, durability và backup/DR để đánh giá RPO thật.

## 10. INFO cpu và threads: phân biệt CPU main thread, background và I/O

### 10.1. Nhóm cpu báo thời gian tích lũy

~~~bash
redis-cli -p 6379 INFO cpu
~~~

| Field | Diễn giải |
| --- | --- |
| **used_cpu_user** | Tổng CPU time ở user space của các thread trong process Redis |
| **used_cpu_sys** | Tổng CPU time ở kernel space của các thread |
| **used_cpu_user_main_thread** | CPU user time của main thread |
| **used_cpu_sys_main_thread** | CPU system time của main thread |
| **used_cpu_user_children** | CPU user time của các background child processes |
| **used_cpu_sys_children** | CPU system time của các background child processes |

Đơn vị thường là **giây CPU**, không phải phần trăm CPU ngay tại thời điểm đọc. Vì vậy **used_cpu_user=500** không có nghĩa CPU hiện đang ở 500%. Cần tính delta giữa hai mẫu và chia cho thời gian thực.

### 10.2. Ví dụ tính CPU utilization

~~~text
T0: used_cpu_user_main_thread=100.0 s
    used_cpu_sys_main_thread=20.0 s

T1: used_cpu_user_main_thread=106.0 s
    used_cpu_sys_main_thread=22.0 s

Khoảng đo: 10 giây
Delta CPU main thread: (106-100)+(22-20)=8 giây CPU
Main-thread utilization trên một core: khoảng 8/10=80%
~~~

Đây là phần trăm tương đương **một CPU core trong khoảng đo**, không phải tổng CPU usage của host nhiều core. Tổng CPU time process có thể vượt thời gian thực khi nhiều I/O threads/background threads chạy song song.

### 10.3. Không suy Redis luôn chỉ sử dụng đúng một thread

Redis có main event loop thực hiện nhiều command, nhưng còn các tác vụ I/O, background frees, persistence child processes và khả năng I/O threads tùy version/config. **INFO threads** trên Redis 8.0+ có thể báo số client/reads/writes theo I/O thread.

~~~bash
# Chỉ có ích trên Redis version có hỗ trợ nhóm này.
redis-cli -p 6379 INFO threads
~~~

Một ví dụ field có dạng **io_thread_XXX:clients=...,reads=...,writes=...**. Những số liệu này giúp phân tích phân bổ công việc I/O, không phải tài liệu đầy đủ về scheduling hay chứng minh mỗi Redis command thực thi song song trên nhiều core.

### 10.4. Khi CPU cao nhưng commandstats không chỉ ra lệnh lớn

Có thể xảy ra vì CPU bị dùng vào:

- Snapshot/rewrite, background defragmentation hoặc giải phóng object.
- Replication/network I/O, TLS và việc quản lý nhiều connection.
- Module/search/indexing background work.
- Container CPU throttling và contention ở host.

Kết hợp **INFO cpu**, **INFO persistence**, **INFO stats**, **INFO memory**, **OS metrics (CPU time/throttling)** và các metric module. Đừng quy mọi CPU tăng cho GET/HSET chỉ vì chúng là lệnh thường gặp.

### 10.5. Latency và CPU không luôn cùng chiều

Một lệnh có thể rất chậm với Java vì **network timeout hoặc connection pool wait** nhưng chỉ tiêu thụ ít CPU server. Ngược lại một script Lua quá nặng có thể làm event loop bận, khiến nhiều client đều bị trễ. Cần ghép CPU với latency phía client/server, không dùng duy nhất used_cpu_user để kết luận.

## 11. INFO commandstats và errorstats: lệnh nào thực thi, lệnh nào lỗi?

### 11.1. Phân tích theo command type

~~~bash
redis-cli -p 6379 INFO commandstats
~~~

Ví dụ output minh họa:

~~~text
# Commandstats
cmdstat_get:calls=25000,usec=85000,usec_per_call=3.40,rejected_calls=4,failed_calls=2
cmdstat_hgetall:calls=800,usec=192000,usec_per_call=240.00,rejected_calls=0,failed_calls=0
~~~

| Field con | Ý nghĩa |
| --- | --- |
| **calls** | Số lần lệnh đến giai đoạn thực thi |
| **usec** | CPU time tích lũy của loại lệnh, tính bằng microseconds |
| **usec_per_call** | Trung bình microseconds CPU cho mỗi lần thực thi |
| **rejected_calls** | Số lệnh bị từ chối, có thể trước giai đoạn thực thi |
| **failed_calls** | Số lần lệnh đã đi đến quá trình thực thi nhưng thất bại |

Trong Redis version mới (ví dụ Redis 8.8+ theo tài liệu hiện hành), một số field về **slowlog_count**, **slowlog_time_ms_sum** và **slowlog_time_ms_max** có thể xuất hiện. Không yêu cầu những field này tồn tại trên Redis 7.x.

### 11.2. Tại sao usec_per_call không phải p99?

Một lệnh GET có **usec_per_call=3** có thể vẫn có một số ít GET mất hàng chục ms. Trung bình che khuất đuôi phân phối. Cần **latencystats** hoặc **LATENCY HISTOGRAM** và metrics Java để phân tích p95/p99.

Hơn nữa commandstats là **CPU time cho thực thi lệnh**, thường không tính thời gian chờ socket, queue trong client, network RTT hay SQL fallback ở ứng dụng.

### 11.3. Phát hiện nhóm lệnh tốn CPU

Giả sử trong 60 giây:

~~~text
GET delta calls=100000, delta usec=300000
HGETALL delta calls=5000, delta usec=1500000
~~~

GET dùng khoảng **3 µs CPU/call** còn HGETALL khoảng **300 µs CPU/call**. Dù HGETALL ít lần hơn, tổng CPU thực thi trong interval vẫn cao hơn. Cần xem kích thước Hash, payload, network và cách ứng dụng lấy dữ liệu.

Đây là **số liệu minh họa**, không phải benchmark của Redis.

### 11.4. errorstats: phân loại Redis error replies

~~~bash
redis-cli -p 6379 INFO errorstats
~~~

Ví dụ:

~~~text
# Errorstats
errorstat_ERR:count=20
errorstat_WRONGTYPE:count=8
errorstat_OOM:count=3
~~~

Redis nhóm theo **error reply prefix** — từ đầu tiên sau dấu gạch trong RESP error. ERRORSTATS giúp tìm xu hướng nhưng không cho bạn **key, user, câu lệnh cụ thể hoặc Java stack trace** gây lỗi.

Một số loại lỗi có thể liên quan tới:

- **WRONGTYPE**: code truy cập key sai logical type hoặc schema race.
- **OOM**: maxmemory policy không cho phép thao tác ghi tăng memory.
- **READONLY**: ứng dụng gửi write tới replica.
- **CROSSSLOT**: multi-key command chạm nhiều hash slot trong Cluster.
- **NOPERM/NOAUTH**: quyền xác thực hoặc ACL.
- **ERR**: lỗi tổng quát với nhiều nguyên nhân khác nhau.

Không lập bảng mapping một-một từ prefix lỗi đến root cause; kiểm tra log và response đầy đủ trong ứng dụng.

### 11.5. rejected_calls và failed_calls khác nhau

Một request có thể bị Redis từ chối do số lượng đối số, permission, giới hạn hoặc trạng thái server **trước khi thực thi logic lệnh**; một request khác đi vào lệnh rồi thất bại trong runtime. **rejected_calls** và **failed_calls** là hai loại dấu hiệu khác nhau.

Để phân tích chi tiết, xem INFO commandstats và INFO errorstats cùng Java exception metrics. Không tính **failed_calls/calls** như “tỷ lệ mọi request lỗi” nếu nhiều lệnh bị rejected không đi vào denominator calls.

### 11.6. ERRORSTATS_DISABLED và counter reset

Redis có thể ngừng tracking errorstats khi bị quá nhiều error cardinality; INFO có thể báo **ERRORSTATS_DISABLED** theo cơ chế bảo vệ. Khi đó không được coi “không còn errorstat_XXX” là lỗi đã biến mất.

**CONFIG RESETSTAT** làm reset một số thống kê, ảnh hưởng rate. Đây là lệnh thay đổi trạng thái thống kê, **không được dùng trên production chỉ để chạy bài thực hành**. Khi gặp reset, đánh dấu interval và xử lý từ mẫu mới.

### 11.7. Mức độ ưu tiên trong điều tra

Nếu latency cao:

1. Xem nhóm lệnh nào có **delta usec/calls** tăng.
2. Kiểm tra **latencystats** cho tail latency của nhóm lệnh đó.
3. Đọc **SLOWLOG** nếu đủ quyền và đã cấu hình phù hợp.
4. Kết hợp kích thước key, mạng, GC của Java và phần còn lại của request.

Nếu lỗi tăng: ưu tiên **INFO errorstats** để phân loại, **commandstats** để thấy lệnh liên quan, sau đó truy vấn tracing/log ứng dụng với bảo vệ dữ liệu nhạy cảm.

## 12. INFO latencystats: latency percentile tại Redis, không phải end-to-end

### 12.1. Truy vấn và prerequisites

~~~bash
redis-cli -p 6379 INFO latencystats
~~~

Redis có cơ chế **latency tracking** mở rộng, được bật mặc định trên nhiều phiên bản Redis hiện đại. Những trường trong latencystats chỉ có khi server hỗ trợ và tính năng phù hợp đang bật.

Ví dụ minh họa:

~~~text
# Latencystats
latency_percentiles_usec_get:p50=2.000,p99=15.000,p99.9=110.000
latency_percentiles_usec_hgetall:p50=15.000,p99=600.000,p99.9=3800.000
~~~

**Tên field dùng latency_percentiles_usec_XXX** và các percentile cấu hình (thường p50/p99/p99.9). Mọi số latency trên ví dụ tính bằng **microseconds**:

~~~text
p99 GET = 15 usec = 0,015 ms
p99.9 HGETALL = 3800 usec = 3,8 ms
~~~

Không đọc 3800 microseconds thành 3800 milliseconds.

### 12.2. Không lấy latency_percentiles_usec làm latency HTTP

~~~text
HTTP request:        80 ms
Java pool wait:      20 ms
Network request RTT: 10 ms
Redis GET compute:   0,1 ms
SQL fallback/logic:  45 ms
Other overhead:      còn lại
~~~

Ví dụ thời gian chỉ mang tính minh họa. INFO latencystats cho góc nhìn **thực thi lệnh trong Redis**, không đo toàn bộ thời gian queue Java, TLS handshake, TCP retransmit, deserialize, gọi API khác hoặc render response.

**Đừng tuyên bố Redis không gây trễ chỉ vì p99 tại server thấp**: network saturation, output buffers và client pool vẫn có thể là nút thắt giữa Java và Redis.

### 12.3. Percentile không được cộng/trừ như counter

Không có công thức đúng nói **delta p99 = p99(t1)-p99(t0)** là mức latency của interval. Percentile là thống kê phân phối; nếu muốn p99 theo cửa sổ, dùng histogram phù hợp hoặc instrument client-side latency histogram theo khoảng thời gian.

Không lấy **trung bình p99** của nhiều shard để tính p99 toàn Redis Cluster. Phải **hợp nhất phân phối/histogram** theo trọng số và phương pháp được hỗ trợ, hoặc báo p99 mỗi shard và p99 end-to-end tại ứng dụng.

### 12.4. LATENCY HISTOGRAM và LATENCY LATEST bổ trợ

~~~bash
redis-cli -p 6379 LATENCY HISTOGRAM GET HGETALL
redis-cli -p 6379 LATENCY LATEST
redis-cli -p 6379 SLOWLOG GET 10
~~~

**LATENCY HISTOGRAM** (Redis 7.0+) cung cấp histogram lũy tích theo command (khi tracking phù hợp được bật), giúp quan sát đuôi phân phối. **LATENCY LATEST** là cơ chế latency events dựa trên ngưỡng monitor, khác với histogram.

**SLOWLOG** ghi nhận thời gian thực thi lệnh ở server theo ngưỡng, không bao gồm mọi chi phí network hoặc Java. Nếu latency monitor threshold=0 (cơ chế events đang tắt), LATENCY LATEST có thể không có events dù INFO latencystats vẫn hoạt động.

### 12.5. Không dùng SLOWLOG như log mọi lệnh

SLOWLOG chỉ chứa mẫu lệnh đủ chậm theo cấu hình và bị giới hạn kích thước; lệnh tốc độ cao nhưng nhiều có thể gây CPU tổng lớn mà không có entry slowlog. Dữ liệu trong slowlog có thể lộ tham số/keys, nên phải quản trị quyền truy cập và retention.

### 12.6. Tối ưu khi p99 một nhóm lệnh tăng

Ví dụ HGETALL p99 tăng:

- Kiểm tra **HLEN, MEMORY USAGE, OBJECT ENCODING** của Hash mẫu được phép kiểm tra.
- Xác định payload lớn khiến response tốn network/deserialize.
- So sánh **INFO commandstats: cmdstat_hgetall usec_per_call** và CPU.
- Kiểm tra BGSAVE/BGREWRITEAOF, eviction, AOF I/O và các hoạt động nền.
- Phân loại một hot key hay nhiều key cùng schema.

Không ngay lập tức tăng Redis timeout từ 100 ms lên 10 giây: điều đó có thể che khuất ngưỡng latency và làm request tích tụ ở Java.

## 13. INFO cluster, sentinel và keyspace: ba phạm vi khác nhau

### 13.1. INFO cluster chỉ cho biết Cluster mode

~~~bash
redis-cli -p 7000 INFO cluster
~~~

Trong Redis Open Source, section **cluster** có trường nổi bật:

~~~text
# Cluster
cluster_enabled:1
~~~

**cluster_enabled:1** cho biết instance bật Redis Cluster mode, **không phải** bằng chứng cluster_state:ok hoặc tất cả 16.384 slot sẵn sàng.

Muốn biết sức khỏe Cluster, dùng các lệnh chuyên biệt:

~~~bash
redis-cli -p 7000 CLUSTER INFO
redis-cli -p 7000 CLUSTER NODES
redis-cli -p 7000 CLUSTER SHARDS
redis-cli -p 7000 CLUSTER SLOTS
~~~

**CLUSTER INFO** có các trường như cluster_state, cluster_slots_assigned, cluster_slots_ok, cluster_slots_pfail, cluster_slots_fail. Không trộn trường của **CLUSTER INFO** vào output **INFO cluster** rồi viết một collector sai schema.

### 13.2. INFO sentinel chỉ áp dụng cho Sentinel instance

~~~bash
# Chỉ gọi trên endpoint Sentinel, ví dụ port 26379 trong môi trường lab.
redis-cli -p 26379 INFO sentinel
~~~

Một số field:

| Field | Ý nghĩa |
| --- | --- |
| **sentinel_masters** | Số primary được Sentinel theo dõi |
| **sentinel_tilt** | Sentinel đang ở TILT mode hay không |
| **sentinel_tilt_since_seconds** | Thời gian ở TILT, theo phiên bản |
| **sentinel_total_tilt** | Số lần đã vào TILT |
| **sentinel_running_scripts** | Script thông báo đang chạy |
| **sentinel_scripts_queue_length** | Script đang chờ |

**Redis Sentinel process** và **Redis data node** là hai vai trò khác nhau. Chạy INFO sentinel trên data node không tạo metric Sentinel mà node đó không có. Khi giám sát hệ dùng Sentinel, cần kiểm tra cả:

- Sentinel instances có nhận thấy primary/replica không.
- Redis primary/replica có liên kết replication tốt không.
- Ứng dụng Java có phát hiện/định tuyến primary mới khi failover không.

**sentinel_tilt:1** là dấu hiệu Sentinel đang thận trọng trong việc thực hiện các quyết định do vấn đề thời gian/tải; cần điều tra event loop scheduling, clock và log, không kết luận mọi Redis data node đều chết.

### 13.3. INFO keyspace cho số key và TTL theo logical database

~~~bash
redis-cli -p 6379 INFO keyspace
~~~

Output minh họa:

~~~text
# Keyspace
db0:keys=120000,expires=85000,avg_ttl=3600000
db1:keys=4500,expires=2000,avg_ttl=600000
~~~

| Thành phần | Ý nghĩa |
| --- | --- |
| **db0**, **db1** | Database index được quan sát |
| **keys** | Số key thuộc database ở thời điểm lấy mẫu |
| **expires** | Số key có expiration |
| **avg_ttl** | TTL trung bình ước lượng theo **milliseconds** |
| **subexpiry** | Chỉ số liên quan expiration ở cấp subkey/field khi phiên bản hỗ trợ |

Redis Cluster chỉ hỗ trợ **database 0**; không được diễn giải db1 xuất hiện trên một Redis standalone thành db1 của Redis Cluster khác. Khi một database không có key, dòng dbN có thể vắng, không nhất thiết hiển thị **keys=0**.

### 13.4. INFO keyspace không cho biết kích thước key lớn nhất

**keys=120000** không có nghĩa node chứa 120.000 byte dữ liệu, cũng không nói key nào nóng. Một Redis node có thể chỉ vài nghìn key nhưng mỗi key là Stream/Hash lớn.

Muốn phân tích thêm:

~~~bash
redis-cli -p 6379 MEMORY USAGE cache:product:42
redis-cli -p 6379 TYPE cache:product:42
redis-cli -p 6379 INFO memory
~~~

Với nhiều key, dùng sampling an toàn hoặc exporter/công cụ thống kê phù hợp. **KEYS \*** trên production có thể gây tải vì scan toàn bộ keyspace; ưu tiên SCAN có giới hạn và kiểm soát.

### 13.5. Tỷ lệ key có TTL không phải cache hit ratio

Ví dụ:

~~~text
db0:keys=100000,expires=80000
=> 80% key hiện tại có expiration.
~~~

Đây **không** phải tỷ lệ hit 80%, cũng không phải “80% key sắp expire”. **avg_ttl** là một thống kê ước lượng TTL, không đưa ra histogram đầy đủ. Với session/cart có TTL rất khác nhau, cần khảo sát phân phối thay vì chỉ nhìn trung bình.

### 13.6. Aggregation keyspace trên Cluster phải tránh double count replica

Một Cluster có ba primary A/B/C; keyspace của A chỉ đại diện cho dataset thuộc slots A quản lý, B và C tương tự. Nếu cộng key count của **cả primary và replica**, bạn có thể double-count dataset theo replication.

Để ước lượng số key toàn Cluster:

1. Xác định các primary đang sở hữu slots tại thời điểm lấy mẫu.
2. Thu **INFO keyspace** từ từng primary.
3. Tổng hợp counts với nhãn primary/slot ownership.
4. Cảnh báo khi reshard/failover xảy ra trong lúc lấy mẫu, vì key đang chuyển có thể làm tổng snapshot không tuyệt đối nhất quán.

Không gắn nhãn instance="cluster" cho metrics từ một seed endpoint load balancer rồi kết luận đó là toàn bộ Redis Cluster.

## 14. Các section bổ sung và metrics thay đổi theo Redis version

### 14.1. INFO modules và modules-generated sections

~~~bash
redis-cli -p 6379 INFO modules
redis-cli -p 6379 INFO everything
~~~

Redis modules có thể xuất các chỉ số chuyên biệt về Search, JSON, indexes, vector memory, time-series hoặc workload khác. Một số metric do module phát sinh phụ thuộc module version, dữ liệu hiện có và role node.

**INFO all** có thể liệt kê modules đã nạp, nhưng **không mặc nhiên trả mọi module-generated INFO field**. Để có dữ liệu do module tự sinh, dùng **INFO modules** hoặc **INFO everything** theo khả năng server.

Không coi **search_used_memory_indexes** và used_memory_dataset là hai tập byte độc lập để cộng bừa; cần hiểu quy tắc memory accounting của module/Redis edition.

### 14.2. INFO threads từ Redis 8.0

Nhóm **threads** báo số client, reads, writes được xử lý theo I/O thread. Nó giúp kiểm tra phân phối xử lý I/O trong các version hỗ trợ, nhưng không thay CPU profile, socket backpressure hoặc command latency histograms.

~~~bash
redis-cli -p 6379 INFO threads
~~~

Nếu Redis version không hỗ trợ hoặc không có I/O thread đang hoạt động, việc thiếu field không có nghĩa server đã lỗi.

### 14.3. INFO keysizes: phân phối quy mô key theo data type

Redis mới hỗ trợ **keysizes** với các histogram phân phối số phần tử/dung lượng theo từng kiểu dữ liệu. Một số histogram memory size chỉ có khi **key-memory-histograms** được bật lúc khởi động (tùy version).

~~~bash
redis-cli -p 6379 INFO keysizes
~~~

Đây là cách nhận diện **dataset skew** hoặc nhiều aggregate có cardinality lớn mà không phải liệt kê tên toàn bộ key. Dữ liệu histogram thường nhóm theo các bucket log2; không đọc giá trị một bucket thành kích thước chính xác từng key.

Theo tài liệu Redis 8.12+, những histogram cho Streams cũng có phần số entry bên cạnh phần bytes khi cấu hình phù hợp. Không tự đưa chúng vào một dashboard Redis 7.4 rồi mặc định giá trị 0.

### 14.4. INFO streams từ Redis 8.12

Theo tài liệu Redis Open Source 8.12, nhóm **streams** giúp thống kê phân phối consumer groups, pending entries và consumer counts trên các Stream key.

~~~bash
redis-cli -p 6379 INFO streams
~~~

Nhiều histogram của nhóm này yêu cầu tính năng **stream-stats** được bật; khi bật giữa chừng, các Stream/consumer group cũ chưa được thao tác có thể chưa được đếm ngay, nên dữ liệu có thể **under-count** cho đến khi chúng được quan sát theo cơ chế tương ứng.

Do đó không coi “không có dòng histogram” là “Stream không có pending entry”. Cần dùng **XINFO GROUPS** và **XPENDING** cho Stream cụ thể khi phải xác minh backlog.

### 14.5. INFO hotkeys và tracking overhead

Những Redis version hỗ trợ tracking hotkeys có thể xuất **INFO hotkeys**: tracking_active, used_memory và cpu_time liên quan tracking.

~~~bash
redis-cli -p 6379 INFO hotkeys
~~~

**INFO hotkeys** cho biết trạng thái/chi phí tính năng tracking, không phải danh sách chính xác mọi hot key trong mọi phiên bản. Các lệnh/hệ thống thu thập hotkey thay đổi theo release (Redis 8.6+ có các công cụ hotkeys mới); phải xác nhận version/tác động trước khi bật tracking production.

Nếu key name chứa thông tin nhạy cảm, không đưa nguyên tên vào public dashboard/traces.

### 14.6. INFO debug chỉ dành cho điều tra có kiểm soát

Một số Redis version có **INFO DEBUG** chứa metric thử nghiệm liên quan event loop, allocator hoặc các hoạt động nội bộ. Section này **không nằm trong INFO mặc định hoặc INFO all** và có thể thay đổi, biến mất không báo trước.

Không viết policy SLO dài hạn chỉ dựa trên một field debug chưa ổn định; cần bổ trợ bằng các metric public/được hỗ trợ, telemetry ứng dụng và quy trình upgrade.

### 14.7. Mốc phiên bản và tính năng là hợp đồng bắt buộc

| Khả năng | Mốc đáng nhớ | Bẫy khi triển khai |
| --- | --- | --- |
| **INFO threads** | Redis 8.0+ | Không có trên Redis 7.x |
| **LATENCY HISTOGRAM** | Redis 7.0+ | Cần latency tracking phù hợp |
| **INFO latencystats** | Theo Redis version và tính năng latency tracking | Field thiếu không tự là p99=0 |
| **INFO hotkeys tracking** | Các Redis mới, có thay đổi từ 8.6 | Không phải mọi edition bật sẵn |
| **INFO streams distribution** | Redis 8.12+ theo tài liệu | Cần stream-stats, có thể under-count sau khi bật |
| **INFO keysizes histograms** | Redis mới, tùy version | Một số histogram bytes cần config lúc startup |
| **Module-generated fields** | Theo module/version/edition | INFO all không tự lấy đầy đủ |

Hãy thiết kế dashboard/collector có **version capability mapping**, thay vì buộc mọi môi trường OSS/managed/Redis Software phải có cùng danh sách metrics.

## 15. Chuyển INFO thành tín hiệu thời gian: counter, gauge, rate và percentile

### 15.1. Phân loại metric trước khi dùng trong biểu đồ

| Loại | Ví dụ | Phép xử lý phù hợp |
| --- | --- | --- |
| **Counter tăng dần** | total_commands_processed, evicted_keys, keyspace_hits | Tính delta/rate theo khoảng và xử lý reset |
| **Gauge tại thời điểm đọc** | connected_clients, used_memory, blocked_clients | Vẽ giá trị trực tiếp, so sánh ngưỡng/xu hướng |
| **Instantaneous rate Redis tính** | instantaneous_ops_per_sec | Đọc như tốc độ ước lượng của Redis |
| **Giá trị tích lũy CPU** | used_cpu_user, used_cpu_sys | Lấy delta giây CPU rồi chia khoảng thời gian |
| **Latency percentiles** | latency_percentiles_usec_get | Không cộng hay tính delta như counter |
| **Enum/status** | role, aof_last_write_status, cluster_state | Kiểm tra trạng thái và transition |
| **Identifier** | redis_version, run_id, master_replid | Dùng để gắn ngữ cảnh, phát hiện restart |

### 15.2. Công thức rate

Với counter \(C\) tăng trong khoảng \(\Delta t\) giây, khi **cùng một node/process** và không reset:

\[
\operatorname{rate}(C)=\frac{C(t_1)-C(t_0)}{t_1-t_0}.
\]

Ví dụ:

~~~text
T0 = 09:00:00, total_commands_processed=500000
T1 = 09:00:20, total_commands_processed=504800
Delta = 4800
Rate = 4800/20 = 240 commands/s
~~~

Kết quả 240 commands/s chỉ cho khoảng này; không nhất thiết bằng **instantaneous_ops_per_sec** tại T1 vì cửa sổ và phương pháp tính khác nhau.

### 15.3. Khi rate âm hoặc denominator không hợp lệ

Nếu:

- \(C(t_1)<C(t_0)\), counter có thể reset/đổi process.
- \(t_1=t_0\), không có interval để tính rate.
- Collector bị timeout và dùng stale sample.
- Redis primary đổi sau failover, series không còn cùng node.

Thì không lấy kết quả thô để hiển thị rate âm hoặc 1.000.000 events/s giả. Gắn trạng thái **unknown/stale/reset**, bắt đầu khoảng mới và kiểm tra **INFO server**.

### 15.4. Tỷ lệ cache hit không chỉ là phép chia

Ví dụ keyspace_hits tăng 9000 và misses tăng 1000 trong cùng cửa sổ: lookup hit ratio là 90%. Nhưng:

- Metrics là lookup dictionary của Redis, không chắc tương đương HTTP cache hit.
- Client-side caching có thể tránh một phần lệnh Redis hoàn toàn.
- Một request có thể có nhiều lookup.
- Lookup tồn tại không có nghĩa payload nghiệp vụ là hợp lệ hoặc chưa stale.

Nên có thêm metric ở ứng dụng: **cache_hit_business**, **cache_miss_business**, **cache_fallback_db_count**, **cache_stale_read_count** theo định nghĩa có thể kiểm chứng.

### 15.5. Tỷ lệ lỗi không nên chỉ dựa trên errorstats

**errorstat_ERR count** có thể gồm nhiều loại lỗi tổng quát. Nếu muốn biết tỷ lệ GET lỗi, cần phân biệt:

- **cmdstat_get rejected_calls/failed_calls**.
- Số GET được client phát và lỗi/timeout ở Java.
- Lỗi server trả trước khi thực thi và lỗi socket không có RESP error.

Tránh công thức **errorstat_ERR / total_commands_processed** làm “HTTP error rate”, vì tử và mẫu khác định nghĩa.

### 15.6. Counter CPU cho phép vượt 100% của một core

Nếu toàn process dùng 15 giây CPU trong 10 giây wall-clock, tỷ lệ tương đương **150% của một core**; bình thường với nhiều thread/background work. Không thể kết luận giá trị >100% là bug exporter.

Muốn so sánh với container 4 vCPU, cần hiểu quy ước CPU percentage của OS/exporter và giới hạn CPU quota/throttling.

### 15.7. Cách chọn nhãn và chiều dữ liệu

Lựa chọn nhãn time-series:

~~~text
environment = staging | production
service     = catalog-cache | order-service
cluster     = redis-catalog
node        = redis-catalog-0
role        = primary | replica
command     = get | hgetall | set | ...
section     = memory | stats | replication | ...
~~~

Không đưa **key name**, user ID, request ID, session token hoặc payload vào metric labels: vừa gây **high cardinality**, vừa rủi ro lộ thông tin. Chỉ giữ category/key schema tổng quát khi được phép.

Với Redis Cluster, **role có thể đổi**, nhưng nhãn **node identity** cần ổn định đủ để phân biệt reset và chuyển owner. Nếu exporter gom nhiều node vào một series, biểu đồ rate/offset có thể vô nghĩa.

### 15.8. Scrape interval không phải càng ngắn càng tốt

Một dashboard 5 giây có thể phù hợp hệ thống latency-sensitive, nhưng trong một cụm lớn, scrape INFO all/everything trên nhiều node có network và CPU overhead. Chọn interval theo SLO, kích thước response, phiên bản và khả năng exporter. Có thể thu stats/memory/replication thường xuyên hơn các section module/debug nặng hoặc cần điều tra ad hoc.

Mọi cảnh báo nên có **duration, evaluation window, ngưỡng theo baseline**, và không tự gửi paging chỉ vì một lần đo tức thời tăng.

## 16. Java Lettuce: đọc INFO và parse an toàn

### 16.1. API INFO của Lettuce

Trong Lettuce, RedisCommands có các phương thức như **info()** và **info(String section)** trả dữ liệu dạng **String**. Ví dụ chạy với Redis standalone lab ở cổng **6387**, không cần ghi dữ liệu:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisInfoReadDemo {
    private RedisInfoReadDemo() {}

    public static void main(String[] args) {
        RedisClient client =
                RedisClient.create("redis://127.0.0.1:6387");
        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String server = redis.info("server");
            String memory = redis.info("memory");
            String stats = redis.info("stats");

            System.out.println(server);
            System.out.println(memory);
            System.out.println(stats);
        } finally {
            client.shutdown();
        }
    }
}
~~~

Trong production, **không in nguyên INFO vào log mỗi request**: có thể chứa metadata nhạy cảm và tăng volume log. Hãy parse những field cần thiết, giới hạn tần suất và xử lý connection/ACL/timeout.

### 16.2. Parser INFO tối giản, chấp nhận field mới

Ví dụ Java 17 đọc cấu trúc section và field:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

public final class RedisInfoParser {
    private RedisInfoParser() {}

    public static Map<String, Map<String, String>> parse(String raw) {
        Map<String, Map<String, String>> sections =
                new LinkedHashMap<>();
        String current = "unknown";
        sections.put(current, new LinkedHashMap<>());

        if (raw == null || raw.isEmpty()) {
            return sections;
        }

        for (String line : raw.split("\\R")) {
            String text = line.trim();
            if (text.isEmpty()) {
                continue;
            }
            if (text.startsWith("#")) {
                current = text.substring(1).trim().toLowerCase();
                sections.putIfAbsent(current, new LinkedHashMap<>());
                continue;
            }

            // INFO field:value: chỉ tách tại dấu ':' đầu tiên.
            int colon = text.indexOf(':');
            if (colon <= 0) {
                continue; // Skip malformed or future format.
            }
            String name = text.substring(0, colon);
            String value = text.substring(colon + 1);
            sections.get(current).put(name, value);
        }
        return sections;
    }

    public static Long parseLongOrNull(String rawValue) {
        if (rawValue == null) {
            return null;
        }
        try {
            return Long.parseLong(rawValue);
        } catch (NumberFormatException invalid) {
            return null; // Unknown/malformed is NOT automatically zero.
        }
    }
}
~~~

**Ý tưởng quan trọng:** INFO dùng nhiều dòng **field:value**. Với trường phức hợp như **cmdstat_get:calls=...,usec=...** và **db0:keys=...,expires=...**, parser cơ sở giữ nguyên phần value. Muốn đưa thành metrics riêng thì phải có parser cấp hai cho danh sách **name=value** và xử lý missing field/unknown extension.

### 16.3. Ví dụ đọc counters và tính rate trong Java

~~~java
import java.util.Map;

public final class RedisInfoRates {
    private RedisInfoRates() {}

    public static Double commandsPerSecond(
            String firstInfo,
            String secondInfo,
            long elapsedMillis,
            boolean sameServerRun) {

        if (!sameServerRun || elapsedMillis <= 0) {
            return null;
        }

        Map<String, String> first = RedisInfoParser
                .parse(firstInfo).getOrDefault("stats", Map.of());
        Map<String, String> second = RedisInfoParser
                .parse(secondInfo).getOrDefault("stats", Map.of());

        Long a = RedisInfoParser.parseLongOrNull(
                first.get("total_commands_processed"));
        Long b = RedisInfoParser.parseLongOrNull(
                second.get("total_commands_processed"));

        if (a == null || b == null || b < a) {
            return null; // Counter reset, missing or malformed.
        }
        return (b - a) * 1000.0 / elapsedMillis;
    }
}
~~~

Caller cần xác minh **run_id/uptime, node/role** từ INFO server và lưu thời điểm monotonic của việc lấy mẫu. Ở production còn cần quản lý exception, timeout, shutdown, clocks, histogram và metrics exporter; ví dụ tập trung vào logic đọc INFO chứ không phải một monitoring service hoàn chỉnh.

### 16.4. Lấy mẫu phải tách khỏi request path

Mẫu kiến trúc:

~~~mermaid
flowchart LR
    A["Metrics scheduler / exporter"] --> B["Dedicated Redis monitoring connection"]
    B --> C["INFO server, memory, stats, replication"]
    C --> D["Version-aware parser"]
    D --> E["Gauges + counters + error states"]
    E --> F["Prometheus / OpenTelemetry"]
    F --> G["Dashboard + alert rules"]
    H["Java request path"] --> I["GET/HSET/XADD + client latency"]
    I --> F
~~~

**Không** gọi INFO all mỗi HTTP request. Thu thập định kỳ ở một thành phần metrics riêng, tránh dùng chung pool có số connection nhỏ với các request latency-sensitive.

### 16.5. Cluster-aware client không biến INFO thành số liệu toàn Cluster

RedisClusterClient có thể route lệnh đến các node; nhưng INFO là lệnh **theo server instance**, không có key để tự chọn mọi slot. Nếu gọi INFO qua một connection bất kỳ của Cluster mà không xác định đích, kết quả **chỉ phản ánh node được thực sự hỏi**.

Muốn dashboard Cluster chính xác, scraper phải:

1. Discover tất cả primary và replica theo topology.
2. Đến **từng node** bằng endpoint/connection phù hợp và quyền giám sát.
3. Gắn nhãn node, role, cluster, version, thời điểm.
4. Tính aggregate theo nghĩa metric: key count trên primary, không cộng các replica; RAM vật lý có thể tổng hợp theo tất cả process tùy câu hỏi.
5. Khi failover/reshard, cập nhật topology, tránh double count hoặc mất series vì node ID/role thay đổi.

Không dùng một kết quả INFO stats từ seed node làm số lượng commands/s của toàn Cluster.

### 16.6. An toàn khi exporter gặp sự cố

Nếu Redis unreachable hoặc NOPERM:

- Đánh dấu scrape failure/metric stale thay vì hiển thị zeros.
- Ghi error class và endpoint (không log secret/URI chứa password).
- Có timeout và backoff giới hạn.
- Không tạo reconnect storm hoặc yêu cầu quyền root.
- Không để monitoring tự tắt eviction/persistence/ACL nhằm làm metrics “xanh”.

## 17. Lab Redis standalone: thu thập INFO theo nhóm và diễn giải

### 17.1. Quy tắc an toàn của lab

Lab dùng Redis 7.4 trên container Docker riêng, cổng host **6387**. Mục tiêu là **quan sát**, không chạy workload nặng, không tắt RDB/AOF của hệ thống có dữ liệu thật và không dùng FLUSHALL trên Redis production.

Những điều cần có: Docker và image Redis đã được cho phép, cổng 6387/tên **redis-info-lab** chưa sử dụng, shell hỗ trợ cú pháp minh họa và container không có dữ liệu nghiệp vụ.

### 17.2. Khởi tạo Redis không persistence cho lab

~~~bash
# Tạo mới chỉ khi chắc chắn tên container/cổng chưa tồn tại.
docker run -d --name redis-info-lab \
  -p 127.0.0.1:6387:6379 \
  redis:7.4 redis-server \
  --save "" --appendonly no

docker exec redis-info-lab redis-cli PING
docker exec redis-info-lab redis-cli INFO server
~~~

Kỳ vọng PING trả **PONG** và INFO server có **redis_mode:standalone**, **redis_version** tương ứng. Vì lab tắt persistence, INFO persistence có thể báo **aof_enabled:0**; đây là cấu hình chủ động của lab, không phải lỗi.

**Không copy câu lệnh tắt persistence này vào Redis đang làm nguồn dữ liệu nghiệp vụ.**

### 17.3. Thu mẫu baseline

~~~bash
docker exec redis-info-lab redis-cli INFO server
docker exec redis-info-lab redis-cli INFO clients
docker exec redis-info-lab redis-cli INFO memory
docker exec redis-info-lab redis-cli INFO persistence
docker exec redis-info-lab redis-cli INFO stats
docker exec redis-info-lab redis-cli INFO commandstats
docker exec redis-info-lab redis-cli INFO errorstats
docker exec redis-info-lab redis-cli INFO latencystats
docker exec redis-info-lab redis-cli INFO replication
docker exec redis-info-lab redis-cli INFO keyspace
~~~

Ghi mốc **T0**, ít nhất:

~~~text
server.run_id, uptime_in_seconds, redis_version, redis_mode
clients.connected_clients, blocked_clients
memory.used_memory, used_memory_rss, maxmemory
stats.total_commands_processed
stats.keyspace_hits, keyspace_misses
stats.expired_keys, evicted_keys
replication.role
~~~

Hãy lưu những giá trị quan sát được theo chính sách của môi trường lab, không tự ghi dữ liệu nhạy cảm vào repo. Mỗi câu INFO cũng tạo command traffic, nên **total_commands_processed có thể tăng vì chính bài lab đang quan sát**.

### 17.4. Tạo một số key có TTL

~~~bash
docker exec redis-info-lab redis-cli SET lab:info:product:1 book EX 60
docker exec redis-info-lab redis-cli SET lab:info:product:2 pen EX 120
docker exec redis-info-lab redis-cli HSET lab:info:user:42 name An city Hue
docker exec redis-info-lab redis-cli SADD lab:info:tags redis java
docker exec redis-info-lab redis-cli INFO keyspace
~~~

Với container sạch, **expires** của db0 thường lớn hơn 0 sau SET EX. **avg_ttl** phụ thuộc thời điểm đo; không cố định đúng 60.000 hoặc 120.000 ms. Nếu container đang có key khác, số key lớn hơn ví dụ.

### 17.5. Quan sát cache hits và misses

~~~bash
docker exec redis-info-lab redis-cli INFO stats
docker exec redis-info-lab redis-cli GET lab:info:product:1
docker exec redis-info-lab redis-cli GET lab:info:unknown:1
docker exec redis-info-lab redis-cli GET lab:info:product:2
docker exec redis-info-lab redis-cli INFO stats
~~~

GET key tồn tại thường làm tăng **keyspace_hits**, còn GET key không tồn tại tăng **keyspace_misses**. Nếu TTL đã hết hoặc có client khác, delta có thể không đúng chính xác 2 hits và 1 miss. Tính hit ratio bằng **delta hits/(delta hits + delta misses)** cho khoảng đo, không dựa vào tổng tích lũy nếu muốn chỉ số của một interval.

### 17.6. Quan sát commandstats và errorstats

~~~bash
docker exec redis-info-lab redis-cli INFO commandstats
docker exec redis-info-lab redis-cli INFO errorstats

# Cố ý chạy sai logical type CHỈ trên key String thuộc lab.
docker exec redis-info-lab redis-cli HGET lab:info:product:1 name

docker exec redis-info-lab redis-cli INFO errorstats
docker exec redis-info-lab redis-cli INFO commandstats
~~~

HGET lên String thường trả **WRONGTYPE**. Nếu key đã hết TTL, lệnh có thể trả nil thay vì WRONGTYPE; thử với key mới chưa hết hạn nếu cần. Không cố tạo lỗi OOM, DISK FULL hoặc replica fail trên Redis production để làm dashboard hiện tín hiệu.

### 17.7. Quan sát memory và expiration

~~~bash
docker exec redis-info-lab redis-cli MEMORY USAGE lab:info:user:42
docker exec redis-info-lab redis-cli INFO memory
docker exec redis-info-lab redis-cli INFO keyspace
docker exec redis-info-lab redis-cli INFO stats
~~~

Khi key TTL hết và Redis thực sự loại key qua active/passive expiration, **expired_keys** có thể tăng. Thời điểm expiration không nhất thiết trùng chính xác millisecond TTL bằng 0. Lab không đặt một maxmemory cap cụ thể nên **không kỳ vọng eviction tự xảy ra**.

### 17.8. Java và parse trên Redis lab

Chạy đoạn **RedisInfoReadDemo** ở mục 16 với port 6387 trong môi trường Java được phép:

- INFO server có redis_version/redis_mode/run_id.
- INFO stats có total_commands_processed và hits/misses.
- Parser bỏ qua field mới và không coi thiếu field là zero.
- Không gọi INFO all trong mọi HTTP request.

Trong production, thu INFO định kỳ qua monitoring connection riêng và quan sát chi phí.

### 17.9. Dọn đúng container lab

~~~bash
# CHỈ xóa container redis-info-lab thuộc sở hữu của bài lab.
# Dữ liệu trong writable layer của container này sẽ mất.
docker rm -f redis-info-lab
~~~

Không xóa volume, network hoặc container khác khi chưa xác nhận quyền sở hữu.

### 17.10. Bảng đối chiếu

| Thử nghiệm | INFO nên kiểm tra | Kết luận đúng |
| --- | --- | --- |
| PING, INFO server | server | Server/version/uptime |
| Mở thêm redis-cli sessions | clients | connected_clients phản ánh connection |
| SET EX và keyspace | keyspace | db0 có key và expiration |
| GET hit/miss | stats | keyspace_hits/misses thay đổi |
| HGET key String | errorstats, commandstats | WRONGTYPE và failed calls |
| HSET vài field | memory | Footprint có thay đổi, không có số byte cố định |
| Chờ TTL hết | stats, keyspace | expired_keys tăng khi key bị loại |
| Không bật AOF | persistence | aof_enabled=0 theo lab |
| INFO replication | replication | role=master trên standalone |

**Giới hạn bài lab:** dataset nhỏ không thay thế được load test, failover drill, persistence restore hoặc quan sát Redis Cluster thật.

## 18. Từ metrics đến dashboard, cảnh báo và runbook

### 18.1. Dashboard cần trả lời câu hỏi vận hành

Một dashboard Redis có thể chia thành các hàng:

~~~text
1. Availability: up, scrape_success, run_id change, role changes
2. Client pressure: connected_clients, blocked_clients, Java pool wait
3. Throughput: commands/s, network input/output bytes/s
4. Cache behavior: hit ratio, misses/s, evictions/s, expirations/s
5. Memory: used_memory/maxmemory, RSS/container limit, fragmentation
6. Persistence: RDB/AOF status, fsync delays, fork/CoW
7. Replication: link, offsets, full resyncs, replica lag
8. Latency: per-command p99, Java p99, slowlog/latency events
9. Cluster: slot coverage, MOVED/ASK, per-shard load
10. Business: DB fallback, queue lag, request failure rate
~~~

**Redis Cluster cần hiển thị cả tổng hợp và từng node**, đặc biệt top N primary có RAM, CPU, network, latency và eviction cao. Trung bình toàn Cluster có thể che khuất một hot shard.

### 18.2. Cảnh báo theo failure mode, không dựa một metric đơn lẻ

| Tình huống | Kết hợp tín hiệu | Hành động ưu tiên |
| --- | --- | --- |
| Client không kết nối được | up, rejected_connections rate, connected_clients/maxclients, Java connect errors | Kiểm tra pool/reconnect storm/FDs |
| Cache hit giảm | hit ratio, miss rate, evicted_keys rate, DB fallback latency | Phân biệt TTL, eviction và workload |
| Node gần OOM | used_memory/maxmemory, RSS/container limit, OOM errors | Tìm key lớn, buffers, fragmentation |
| Persistence thất bại | rdb_last_bgsave_status, aof_last_write_status, disk alerts | Khắc phục I/O và bảo vệ dữ liệu |
| Replica không theo kịp | master_link_status, offsets, sync_full/partial_err | Điều tra network/backlog/full sync |
| Tail latency tăng | latencystats p99, commandstats usec, Java p99, CPU/IO | Tách Redis execution với client/network |
| Cluster thiếu slot | CLUSTER INFO slots_ok/fail, node role, health | Theo runbook Cluster/failover |
| Consumer Streams tồn đọng | Stream lag, PEL, Java consumer failures | Kiểm tra consumer, retry, retention |

Ngưỡng alert phải dựa vào **SLO, môi trường, baseline, thời gian kéo dài và tác động nghiệp vụ**. Ví dụ memory >80% có thể là cảnh báo sớm ở một hệ thống nhưng không phải quy tắc chung; cache dùng allkeys-lru có thể hoạt động gần maxmemory theo thiết kế khi hit ratio và eviction rate còn phù hợp.

### 18.3. Runbook A — Java timeout tăng, latencystats vẫn thấp

1. Xem **Java Redis command duration, pool borrow wait, timeouts**.
2. Xác định Redis node/connection/slot cụ thể, không chỉ hostname seed.
3. Đọc **INFO clients**: connected_clients, blocked_clients, output buffers.
4. Đọc **INFO stats**: throughput, rejected_connections và network.
5. Kiểm tra network RTT/retransmits, TLS, JVM GC/CPU throttling.
6. So sánh **INFO latencystats** để xem lệnh có thực sự chậm tại Redis không.
7. Nếu server-side latency thấp nhưng pool wait cao, ưu tiên sửa pool, backpressure và độ dài request queue trước khi tăng timeout.

**Phân loại đúng:** Redis không thực thi GET chậm có thể vì lệnh **chưa được gửi** do Java đang đợi connection, không phải vì hệ thống hoàn toàn không có lỗi.

### 18.4. Runbook B — Redis OOM hoặc eviction tăng

1. **INFO memory**: used_memory, maxmemory, maxmemory_policy, RSS.
2. **INFO stats**: evicted_keys rate, keyspace_hits/misses, expired_keys.
3. **INFO keyspace**: key count và tỷ lệ có TTL.
4. Dùng sampling key size có kiểm soát, tìm key schema phình to.
5. Xem replication buffers, pub/sub slow clients, fork CoW.
6. Nếu Redis là cache, cân nhắc TTL/eviction/capacity; nếu Redis giữ state quan trọng, không tự chuyển sang allkeys eviction mà thiếu kế hoạch bảo toàn dữ liệu.
7. So sánh Java cache hit ratio, DB fallback và error rate sau khắc phục.

### 18.5. Runbook C — AOF/BGSAVE thất bại

1. Đọc **INFO persistence**: aof_last_write_status, rdb_last_bgsave_status, current job.
2. Kiểm tra disk quota, inode, permission, volume và log Redis.
3. Đối chiếu last successful snapshot, backup độc lập và RPO đã thỏa thuận.
4. Kiểm tra memory/fork/CoW và tình trạng process/container.
5. Khắc phục nguyên nhân, xác minh persistence thành công trên server.
6. Diễn tập restore trong môi trường cô lập trước khi khẳng định khả năng khôi phục.

Không tắt **stop-writes-on-bgsave-error** trên production chỉ để che dấu lỗi disk hoặc cho ứng dụng ghi tiếp mà không có phương án dữ liệu.

### 18.6. Runbook D — Replica lag hoặc failover

1. Thu **INFO server/replication** trên cả primary và replica, ghi timestamp/role.
2. Kiểm tra **master_link_status**, offsets, backlog, sync_full/partial_err.
3. Xác định full resync, network degradation, disk/CPU và write rate.
4. Kiểm tra **CLUSTER NODES/SHARDS** hoặc Sentinel khi phù hợp.
5. Đánh giá request ID đã được ACK với nguồn sự thật và khả năng mất ghi sau failover.
6. Bổ sung idempotency, giám sát RPO và backup/DR nếu còn khoảng trống.

### 18.7. Runbook E — Lệnh GET/HGETALL tăng p99 tại server

1. **INFO commandstats** để xác định lệnh có delta CPU lớn.
2. **INFO latencystats** và **LATENCY HISTOGRAM** để thấy tail.
3. **SLOWLOG GET** xem lệnh nặng nếu đã có dữ liệu phù hợp.
4. Lấy mẫu **TYPE, OBJECT ENCODING, MEMORY USAGE**, cardinality theo key schema.
5. Kiểm tra hot key, Redis Cluster slot, network payload và kích thước response.
6. Đối chiếu INFO cpu, persistence, background fork/CoW và OS metrics.
7. Benchmark giải pháp schema/partition/pagination/serialization trước khi triển khai.

### 18.8. Monitoring cũng cần được giám sát

Nếu exporter dừng scrape, biểu đồ có thể đóng băng dù Redis đang lỗi. Cần:

- **scrape_success / up**, thời điểm mẫu cuối.
- Alert khi metrics stale/missing quá lâu.
- Phân biệt NOPERM, timeout, version mismatch và parse error.
- Không biến metric thiếu thành 0.
- Đảm bảo collector/Prometheus/OpenTelemetry có retention phù hợp.

Một biểu đồ luôn bằng 0 không phải bằng chứng Redis không có vấn đề, nếu exporter bị lỗi parse hoặc đang hỏi sai endpoint.

### 18.9. An toàn với metrics có độ nhạy cao

INFO có thể cung cấp cấu hình, đường dẫn, IP/port, thông tin module; CLUSTER NODES/SENTINEL cũng chứa topology. Metrics collection phải tuân thủ ACL, encryption, data access và retention. Không ghi password Redis, token, key chứa PII hoặc payload vào logs/traces để làm ví dụ lỗi.

## 19. Checklist, những hiểu lầm phổ biến và bài tập

### 19.1. Checklist triển khai quan sát INFO

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Endpoint này thuộc Redis nào? | INFO server redis_mode, redis_version, run_id |
| Có quyền đọc các section cần thiết? | ACL tối thiểu, scrape error rõ ràng |
| Có tách primary/replica/Sentinel? | INFO replication, INFO sentinel và discovery |
| Nếu Cluster, đã scrape từng node? | CLUSTER SHARDS/NODES + danh sách targets |
| Mỗi metric có đúng đơn vị? | usec, seconds, bytes, milliseconds, rates |
| Có tách gauge và counter? | Conversion/rate rules |
| Counter reset được xử lý? | run_id/uptime/reset detection |
| Metric vắng được xử lý đúng? | Missing/unsupported/stale khác với 0 |
| INFO all có chứa module metrics cần thiết? | INFO modules/everything khi phù hợp |
| Redis version mới có field đổi? | Version capability map, schema-tolerant parser |
| Client pool của Java được quan sát? | Pool wait, active/idle, timeout, reconnect |
| Memory được đo đủ hai lớp? | Redis used_memory và RSS/container limit |
| Số eviction, expiration được phân biệt? | INFO stats evicted_keys và expired_keys |
| Có kiểm thử persistence? | INFO persistence và restore drill |
| Có theo dõi replica lag/failover? | INFO replication, topology, offsets |
| Có command p99 và HTTP p99? | INFO latencystats cùng application latency |
| Có error replies theo loại? | INFO errorstats + Java exception |
| Có đầy đủ slot coverage? | CLUSTER INFO, không chỉ INFO cluster |
| Có phát hiện monitoring mất tín hiệu? | scrape_success/up/last_sample_age |
| Có tránh leak dữ liệu nhạy cảm? | ACL/TLS, redaction, label policy |
| Có dashboard theo node và toàn cụm? | Aggregation rules phân biệt primary/replica |
| Alert có bám vào SLO? | Window, threshold, duration và hành động xử lý |

### 19.2. Những nhận định sai cần tránh

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “INFO là một JSON response.” | Truyền thống là text theo section và field:value. |
| “INFO all đã bao gồm mọi module metrics.” | Dữ liệu module-generated thường cần INFO modules/everything. |
| “INFO không có field nghĩa là giá trị 0.” | Có thể chưa hỗ trợ, tắt tracking, khác version/edition. |
| “INFO của seed Redis Cluster đại diện toàn Cluster.” | INFO chỉ thuộc node được kết nối. |
| “INFO cluster có cluster_slots_ok.” | Trường slot health thuộc CLUSTER INFO. |
| “connected_clients là số người dùng HTTP.” | Đó là số client connections Redis. |
| “blocked_clients > 0 chắc chắn Redis bị treo.” | Có thể là blocking operation được thiết kế chủ động. |
| “used_memory là RAM toàn container.” | RSS, overhead, child CoW còn có thể khác. |
| “RSS không giảm sau DEL là memory leak.” | Allocator có thể giữ pages để tái sử dụng. |
| “aof_enabled:1 là mọi SET đã fsync.” | Phụ thuộc appendfsync và trạng thái thực. |
| “BGSAVE trả OK/bắt đầu tức snapshot đã xong.” | Phải xem rdb_bgsave_in_progress và last status. |
| “instantaneous_ops_per_sec là HTTP requests/s.” | Redis có nhiều commands cho một HTTP request. |
| “keyspace_hits/(hits+misses) là business cache hit ratio.” | Chỉ đo dictionary lookups của Redis theo ngữ nghĩa riêng. |
| “expired_keys và evicted_keys là một.” | TTL expiration khác maxmemory eviction. |
| “master_repl_offset trừ slave_repl_offset là số key thiếu.” | Chênh lệch là đơn vị bytes của replication stream. |
| “Replica link up nghĩa là chắc chắn không mất ghi sau failover.” | Replication thường asynchronous, cần RPO/idempotency. |
| “used_cpu_user=80 nghĩa Redis dùng CPU 80%.” | CPU time tích lũy, phải tính delta/wall time. |
| “cmdstat_get usec_per_call là p99 GET.” | Là trung bình CPU time thực thi. |
| “latency_percentiles_usec là milliseconds.” | Đơn vị **microseconds**. |
| “Redis GET p99 thấp thì HTTP p99 cũng thấp.” | Java pool/network/DB fallback có thể chi phối. |
| “Có SLOWLOG nghĩa đã thu tất cả lệnh.” | Chỉ có những lệnh đủ điều kiện ngưỡng và retention. |
| “Không có latency event tức không có latency.” | Latency event monitor có ngưỡng/có thể tắt. |
| “DBSIZE tại một Cluster node là tổng key Cluster.” | Cần tổng hợp các primary đúng thời điểm. |
| “Tính rate bằng counter t1-t0 kể cả khi restart.” | Counter reset phải tách interval. |
| “Thiếu exporter metrics = Redis khỏe.” | Phải alert monitoring failure/stale data. |
| “INFO streams luôn có sẵn trên Redis 7.4.” | Metrics mới phụ thuộc version/tính năng như Redis 8.12+. |

### 19.3. Câu hỏi tự kiểm tra

1. Tại sao PING trả PONG chưa đủ chứng minh Redis phục vụ ứng dụng ổn định?
2. INFO không tham số tương đương lựa chọn nào?
3. INFO all và INFO everything khác nhau như thế nào?
4. Parser INFO phải tách một field:value theo dấu hai chấm đầu tiên vì sao?
5. Vì sao không được tự coi INFO metric vắng là 0?
6. run_id và uptime_in_seconds giúp phát hiện vấn đề gì?
7. connected_clients khác số HTTP users ra sao?
8. blocked_clients tăng có phải lúc nào cũng là lỗi không?
9. used_memory và used_memory_rss khác nhau thế nào?
10. Vì sao container OOM dù maxmemory chưa chạm cấu hình có thể xảy ra?
11. Cần đọc những field nào để kiểm tra BGSAVE đã hoàn thành?
12. Tại sao aof_enabled:1 không chứng minh SET vừa trả OK đã fsync?
13. instantaneous_ops_per_sec có bằng application requests/s không?
14. Nếu hits tăng 800 và misses tăng 200 trong một interval, hit ratio Redis là bao nhiêu?
15. expired_keys khác evicted_keys như thế nào?
16. Replica đang link up nhưng offset thấp hơn primary nói lên điều gì?
17. Replication lag tính bằng bytes có thể chuyển thẳng thành số transaction bị thiếu không?
18. used_cpu_user dùng đơn vị gì? Vì sao không diễn giải trực tiếp thành CPU%?
19. commandstats usec_per_call và latencystats p99 có cùng nghĩa không?
20. Redis command p99=1500 microseconds tương đương bao nhiêu milliseconds?
21. INFO cluster và CLUSTER INFO khác nhau điều gì quan trọng?
22. INFO keyspace có trả số key từng logical DB và TTL histogram đầy đủ không?
23. Vì sao cộng INFO keyspace của cả primary và replica gây double-count?
24. Những nhóm INFO mới theo version Redis 8.x có rủi ro gì cho exporter cũ?
25. Khi Redis exporter ngừng hoạt động, alert nào giúp phát hiện ngay cả khi Redis dashboard trông bình thường?
26. Java application cần thêm metrics nào để phân biệt Redis server chậm với pool wait cao?
27. Nếu errorstats báo nhiều WRONGTYPE, bạn dùng những nguồn dữ liệu nào tiếp theo?
28. Khi used_memory giảm nhưng RSS còn cao, bước điều tra đúng là gì?
29. Vì sao không lấy trung bình p99 của nhiều primary làm p99 của toàn Cluster?
30. Hãy tạo một bảng dashboard 5 hàng chỉ dùng nhóm INFO tối thiểu và nêu mục tiêu mỗi hàng.

### 19.4. Gợi ý trả lời

1. PING chỉ cho thấy một lệnh đơn giản được xử lý; chưa biết latency, memory, persistence, replication và client pool.
2. **INFO default**.
3. **everything** có thể bao gồm thông tin INFO do module tự sinh; **all** không mặc nhiên có.
4. Vì value có thể chứa dấu hai chấm hoặc danh sách name=value; cần giữ nguyên phần bên phải.
5. Field có thể vắng do version, module, mode hoặc setting, không phải metric đo được bằng 0.
6. Phát hiện restart/process change và xác định mốc reset counter.
7. Một HTTP user không tương đương một Redis connection.
8. Không; BLPOP/XREAD BLOCK có thể chủ động chờ.
9. Redis allocator allocation khác resident memory OS báo.
10. Có RSS, fork/CoW, buffers, allocator fragmentation và các giới hạn ngoài maxmemory.
11. **rdb_bgsave_in_progress=0**, **rdb_last_bgsave_status=ok** và mốc last save phù hợp.
12. Vì fsync phụ thuộc appendfsync, I/O và quy trình thực tế.
13. Không; mỗi request ứng dụng có thể phát nhiều Redis command.
14. \(800/(800+200)=80\%\).
15. TTL expiration khác eviction do memory pressure.
16. Có thể replica chưa theo kịp; cần xét timestamp và link/full sync.
17. Không; offset là byte replication stream, không phải số transaction.
18. Giây CPU tích lũy; phải lấy delta chia wall time.
19. Không; trung bình CPU/call khác percentile của phân phối latency.
20. **1,5 ms**.
21. INFO cluster chủ yếu có cluster_enabled; CLUSTER INFO có cluster_state/slot coverage.
22. INFO keyspace có key count/expires/avg_ttl theo DB, không phải histogram TTL đầy đủ.
23. Replica sao chép dataset primary, cộng lại thường đếm cùng dữ liệu nhiều lần.
24. Field mới/thiếu, schema thay đổi, version/edition khác gây lỗi parser hoặc alert giả.
25. **scrape_success/up/last_sample_age** hoặc kiểm tra metric stale.
26. Connection borrow wait, active/idle pool, command RTT, retries, GC, network.
27. commandstats, Java exceptions, key schema/TYPE và traces/log có kiểm soát.
28. Xem allocator_frag_bytes, used_memory_peak, RSS, memory churn, OS/container metrics.
29. Percentile không cộng/trung bình trực tiếp thành percentile của phân phối hợp nhất.
30. Ví dụ: server/availability; clients; memory/stats; persistence/replication; commandstats/latencystats.

### 19.5. Bài tập tình huống tổng hợp

Một nền tảng Java thương mại điện tử có Redis Cluster 3 primary + 3 replica, cache sản phẩm, giỏ hàng và Streams xử lý cập nhật đơn hàng. Trong 15 phút gần đây:

~~~text
HTTP catalog p99: 25 ms -> 260 ms
Redis node B used_memory/maxmemory: 88% -> 98%
Redis node B evicted_keys: 1000 -> 12000
Redis node B keyspace_misses: tăng nhanh
Redis node B HGETALL p99 tại server: vẫn < 1 ms
Java catalog DB fallback p99: 180 ms
Replica B1 master_link_status: up, offset lag tăng
Một Redis exporter node C ngừng scrape
~~~

Các con số chỉ là **dữ liệu bài tập**, không phải sự cố đã quan sát thật.

Hãy trả lời:

1. Những section INFO nào cần lấy trước trên B, B1, C?
2. Đâu là cơ chế có khả năng làm HTTP latency tăng, dù Redis HGETALL tại server vẫn nhanh?
3. Phân biệt eviction vì memory pressure với expiration vì TTL như thế nào?
4. Cần kiểm tra thêm những metric nào ở Java pool và PostgreSQL?
5. Offset lag của B1 cho biết điều gì và **không** bảo đảm điều gì về failover?
6. Redis exporter C ngừng scrape cần xử lý như thế nào, tránh kết luận node C có 0 requests/s?
7. Đề xuất alert theo SLO và runbook rollback/canary cho một thay đổi maxmemory/TTL.
8. Nếu muốn thống kê tổng key và tổng QPS Cluster, cần xử lý primary/replica và thời gian lấy mẫu ra sao?
9. Với Streams đang có backlog, INFO streams mới có thể bổ sung gì và vì sao không thể giả định Redis 7.4 hỗ trợ cùng metrics Redis 8.12?
10. Viết một bản tóm tắt sự cố phân biệt **triệu chứng, dữ liệu đo, giả thuyết, phép thử và quyết định khắc phục**.

**Tiêu chí hoàn thành:** không lấy một con số INFO đơn lẻ làm nguyên nhân chắc chắn; phải gắn đúng node, role, phiên bản, đơn vị, cửa sổ thời gian và kiểm chứng bằng chỉ số ứng dụng/OS thích hợp.

### 19.6. Tài liệu tham khảo chính thức

Các liên kết cần được đọc theo **phiên bản Redis/managed provider đang triển khai**:

- [Redis INFO — sections, metric definitions và output](https://redis.io/docs/latest/commands/info/)
- [Redis MEMORY STATS — chi phí dataset/overhead/allocator](https://redis.io/docs/latest/commands/memory-stats/)
- [Redis LATENCY HISTOGRAM — cumulative latency distribution](https://redis.io/docs/latest/commands/latency-histogram/)
- [Redis Latency Monitoring — event monitor, thresholds và LATENCY commands](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/)
- [Redis CLI — latency tools và quan sát từ command line](https://redis.io/docs/latest/develop/tools/cli/)
- [Redis CLUSTER INFO — sức khỏe và hash slot](https://redis.io/docs/latest/commands/cluster-info/)
- [Redis CLUSTER SHARDS — topology của từng shard](https://redis.io/docs/latest/commands/cluster-shards/)
- [Redis SLOWLOG GET — các lệnh tốn thời gian thực thi](https://redis.io/docs/latest/commands/slowlog-get/)
- [Redis Lettuce Java client — tài liệu phát triển ứng dụng](https://redis.io/docs/latest/develop/clients/lettuce/)

**Kết luận:** **INFO được chia thành các nhóm để phục vụ những câu hỏi khác nhau**: server cho danh tính và phiên bản; clients cho áp lực kết nối; memory cho RAM và fragmentation; persistence cho RDB/AOF; stats cho tải, cache lookup, expiration và eviction; replication cho trạng thái bản sao; cpu/commandstats/latencystats/errorstats cho chi phí và lỗi thực thi; cluster/sentinel/keyspace/modules và các nhóm mới cho topology, key distribution và chức năng chuyên biệt. Trong production, phải ghép đúng **node, Redis version, thời điểm, metric type và đơn vị**, tính rate từ counter an toàn qua reset, phân biệt server-side latency với Java end-to-end latency và điều tra bằng dashboard/runbook. **INFO giúp định hướng chẩn đoán, nhưng không thay thế tracing, OS metrics, backup restore drill hay kiểm chứng nghiệp vụ thực tế.**
