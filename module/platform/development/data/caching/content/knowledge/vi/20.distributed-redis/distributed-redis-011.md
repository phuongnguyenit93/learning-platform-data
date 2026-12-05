# Phát hiện hot key, big key và mất cân bằng phân mảnh

> **Học phần:** DATA_CACHING · **Chương:** Redis phân tán

Một Redis Cluster có bốn primary, mỗi node sở hữu khoảng một phần tư trong tổng số 16.384 hash slot. Trên dashboard, số slot chia tương đối đều và tổng hit ratio vẫn cao. Thế nhưng primary A liên tục chạm ngưỡng CPU, p99 tăng, primary C có mức RSS cao bất thường còn các node khác nhàn rỗi. Thêm một node Redis chưa chắc giải quyết được: một **hot key** vẫn có một slot chủ, một **big key** vẫn có thể nằm nguyên trên một node và **memory fragmentation** không tự biến mất chỉ vì chuyển slot.

Ba khái niệm thường bị gọi chung là “mất cân bằng Redis” thực chất có cơ chế rất khác nhau:

- **Hot key:** một key nhận số lượng lệnh/bytes mỗi giây quá lớn so với khả năng của node đang giữ nó.
- **Big key:** một key có giá trị quá lớn theo byte, số phần tử hoặc chi phí đọc/ghi/xóa; nó có thể hiếm khi được truy cập.
- **Mất cân bằng giữa các shard và phân mảnh bộ nhớ:** chênh lệch về số key, bytes, QPS, slot, eviction hoặc overhead bộ cấp phát. **Skew giữa shard** và **allocator fragmentation** là hai hiện tượng cần đo riêng.

Trong module **DATA_CACHING**, mục tiêu là giảm độ trễ và tải nguồn nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Bài này hướng dẫn **phát hiện, phân loại, đo an toàn trên production và khắc phục** hot key, big key, phân phối lệch và memory fragmentation trên Redis phân tán; liên hệ cache key, TTL, eviction, invalidation, cache stampede, Caffeine L1, Redis L2, Spring Cache và hiệu quả vận hành.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **lệch traffic**, **lệch kích thước key**, **lệch slot/shard** và **memory fragmentation** từ số liệu thực.
2. Phát hiện hot key bằng metric tại ứng dụng/proxy, lấy mẫu phù hợp và hiểu giới hạn của `OBJECT FREQ`, `redis-cli --hotkeys` và `SLOWLOG`.
3. Phát hiện big key qua `redis-cli --bigkeys`, `SCAN`, `MEMORY USAGE`, `STRLEN`, `HLEN`, `SCARD`, `ZCARD` và những phép kiểm tra không lấy toàn bộ value về client.
4. Đọc `INFO MEMORY`, `MEMORY STATS` và các tỉ lệ allocator/RSS để nhận diện **mức giữ RAM khác với dữ liệu sống**.
5. Đánh giá Redis Cluster: slot ownership, per-primary bytes/QPS/latency và nguyên nhân hash tag tạo **hot slot**.
6. Thiết kế quy trình điều tra **không dùng `KEYS *` hoặc `MONITOR` tùy tiện trên production**, có sampling, rate limit, stop condition và kiểm soát quyền.
7. Chọn giải pháp: Caffeine local cache, coalescing, tách dữ liệu, giới hạn cardinality, codec phù hợp, UNLINK có kiểm soát, rebalancing hoặc cấu hình memory sau benchmark.
8. Kiểm thử ảnh hưởng tới TTL, sourceVersion, invalidation, read replica lag, authorization, p95/p99 và DB QPS khi thay key layout.

## 2. Một cụm cân bằng slot vẫn có thể rất mất cân bằng

Redis Cluster chia key vào **16.384 hash slot** (0–16.383), thông thường dựa trên CRC16 và hash tag nếu key chứa tag hợp lệ. Một slot được gán cho một primary tại một thời điểm. Redis không tự cân bằng QPS hay bytes trên cơ sở độ nóng của từng key chỉ vì số slot mỗi node ngang nhau.

~~~mermaid
flowchart TD
    Apps["Spring Boot API instances"] --> Router["Redis Cluster-aware client"]
    Router --> A["Primary A: 4096 slots, hot key"]
    Router --> B["Primary B: 4096 slots"]
    Router --> C["Primary C: 4096 slots, big key / RSS cao"]
    Router --> D["Primary D: 4096 slots"]
    A --> RA["Replica A"]
    B --> RB["Replica B"]
    C --> RC["Replica C"]
    D --> RD["Replica D"]
~~~

Số slot trong sơ đồ chỉ là một ví dụ chia đều cho bốn primary. Các replica không phải bốn shard mới của cùng keyspace; chúng giữ bản sao theo topology replication. Không suy từ số slot rằng có bốn lần băng thông/CPU cho **một key đơn lẻ**.

### 2.1. Bốn trục phải đo độc lập

| Trục | Đơn vị gợi ý | Câu hỏi |
| --- | --- | --- |
| **Phân phối logic** | Slot, key count/shard | Key đang nằm ở đâu? |
| **Nhu cầu truy cập** | Commands/s, bytes/s, p99/shard | Node nào đang phục vụ quá nhiều request? |
| **Dung lượng dữ liệu** | Used memory, bytes/key, eviction | Node nào lưu object quá lớn hoặc quá nhiều? |
| **Bộ nhớ cấp phát** | RSS, allocator active/resident, fragmentation | Vì sao OS thấy RAM cao hơn dữ liệu Redis đang dùng? |

Một node có nhiều key nhưng ít QPS có thể vẫn ổn; một node có ít key nhưng một key 30.000 GET/s có thể là bottleneck. Tương tự, RSS lớn không đủ kết luận có **big key**: allocator giữ vùng nhớ sau khi key đã bị xóa cũng có thể làm RSS chậm giảm.

### 2.2. Đừng gộp mọi mất cân bằng vào “fragmentation”

Trong thực tế chữ “phân mảnh” đôi khi được dùng cho **phân mảnh keyspace/slot** và đôi khi chỉ **phân mảnh bộ nhớ**. Bài này phân biệt:

- **Shard skew/placement imbalance:** tải hoặc dữ liệu phân phối không đều giữa Redis primaries.
- **Allocator memory fragmentation:** bộ cấp phát giữ/cấp phát vùng nhớ nhiều hơn dữ liệu Redis thực cần, tạo chênh lệch giữa allocated, active và resident.
- **RSS overhead/OS effects:** chênh lệch RSS còn do page, allocator residency, buffer, fork/COW, lazy freeing hoặc các yếu tố khác tùy phiên bản/hệ điều hành.

Ba vấn đề cần chẩn đoán khác nhau. Chuyển slot có thể xử lý skew; nó **không mặc định sửa allocator fragmentation**. Bật active defrag có thể giảm một phần fragmentation trong điều kiện hỗ trợ; nó **không chia tải cho hot key**.

## 3. Hot key là gì và vì sao nguy hiểm?

**Hot key** là key nhận workload đủ lớn để gây tác động đáng kể tới node, mạng hoặc ứng dụng. Không có một ngưỡng “trên 1.000 GET/s là hot” đúng cho mọi hệ: value 100 bytes và value 1 MiB có chi phí hoàn toàn khác nhau.

Giả sử:

~~~text
Key: course-public:v3:tenant=17:locale=vi:id=735
GET rate: 25.000/s
Giá trị: 1 KiB
Redis owner: primary A
~~~

Lượng dữ liệu payload đọc riêng key này khoảng `25.000 KiB/s ≈ 24,4 MiB/s`, chưa tính protocol/TLS, replication, các key khác và overhead mạng. Nếu key có value 64 KiB thì cùng 25.000 GET/s sẽ tương đương khoảng **1.562,5 MiB/s payload**, dễ trở thành bottleneck mạng dù số lệnh giống nhau.

### 3.1. Cơ chế nghẽn của hot key

~~~mermaid
flowchart LR
    R1["API instance A"] --> K["Hot key K -> Redis primary P"]
    R2["API instance B"] --> K
    R3["API instance C"] --> K
    R4["API instance D"] --> K
    K --> CPU["Redis CPU / network / command latency"]
    CPU --> Tail["p95/p99 tăng cho cả key khác cùng node"]
~~~

Một key nằm tại một slot, slot được một primary phục vụ theo topology. Khi có load lớn, **các key khác cùng primary** cũng có thể bị ảnh hưởng vì dùng chung tài nguyên. Trước khi giải quyết, phân biệt hot key **read-heavy**, **write-heavy** hoặc **hot với payload lớn** — phương án tối ưu không giống nhau.

### 3.2. Hot key có thể có dạng nào?

| Dạng | Biểu hiện | Ví dụ |
| --- | --- | --- |
| Hot read | GET/hit cao, bytes out hoặc CPU cao | Metadata khóa học phổ biến |
| Hot write | SET/HSET/INCR liên tục, replica/AOF chịu tải | Bộ đếm dùng một key |
| Hot miss | Một key hết hạn rồi rất nhiều request cùng load | Cache stampede tới DB |
| Hot delete/refresh | Xóa/ghi đè cấu trúc lớn thường xuyên | Một hash tổng hợp cập nhật từng phần |
| Hot slot | Nhiều key cùng hash tag/slot | Mọi cart dùng tag `{all-users}` |

**Không nhầm hit ratio 99% với không có hot key.** Một node có thể trả lời toàn cache hit mà vẫn quá tải vì 30.000 lệnh/s trên một key.

## 4. Phát hiện hot key: bắt đầu ở ứng dụng, không quét bừa Redis

Redis biết lệnh và key nhưng không phải lúc nào cũng có **metric QPS per-key** sẵn dưới một tên mà exporter cung cấp. Cách vận hành ít rủi ro hơn là kết hợp:

1. **Metric theo Redis shard:** ops/s, CPU, network bytes, p95/p99, connected clients.
2. **Lấy mẫu tại ứng dụng hoặc Redis proxy:** cache operation, key family/hashed key, bytes, latency, hit/miss và source load.
3. **Kiểm tra các key nghi vấn bằng lệnh mục tiêu**, không quét/ghi log mọi request.
4. **Đối chiếu load từ người dùng, batch, warming, cron job, TTL expiry** và thời điểm sự cố.

### 4.1. Số liệu theo cache key cần có giới hạn cardinality

Không đặt trực tiếp từng `tenantId`, `courseId` hoặc full cache key vào Prometheus label. Hàng triệu key sẽ tạo hàng triệu series, chính hệ thống giám sát có thể quá tải hoặc lộ dữ liệu nhạy cảm.

Gợi ý:

~~~text
cache_get_total{cache="coursePublicV3",tier="redis",outcome="hit"}
cache_bytes_out{cache="coursePublicV3",bucket="1-4KiB"}
cache_latency_seconds{cache="coursePublicV3",tier="redis"}
~~~

Để tìm top key, dùng **sampling có kiểm soát**, top-K/space-saving sketch theo một cửa sổ ngắn hoặc trace được masking/hashing với quyền truy cập phù hợp. Một bản hash không luôn bảo đảm ẩn danh; không log raw token, quyền truy cập hoặc thông tin cá nhân trong cache key.

### 4.2. OBJECT FREQ: chỉ báo, không phải QPS chính xác

Khi Redis dùng eviction policy thuộc họ **LFU** và phiên bản phù hợp, có thể kiểm tra:

~~~redis
OBJECT FREQ course-public:v3:tenant=17:locale=vi:id=735
~~~

LFU counter trong Redis là **đếm xấp xỉ với decay**, không tương đương tổng GET/s hoặc số lượt truy cập thực. Một giá trị 180 không có nghĩa key nhận 180 GET/s. Chỉ so tương đối khi hiểu cấu hình LFU, thời gian decay và điều kiện đo.

**Không đổi `maxmemory-policy` sang LFU trực tiếp trên production chỉ để chạy một câu lệnh chẩn đoán.** Việc thay eviction policy có thể ảnh hưởng working set và hit ratio, cần thử nghiệm/approval riêng.

### 4.3. redis-cli --hotkeys

Một số bản Redis CLI hỗ trợ chế độ lấy mẫu hot keys:

~~~bash
redis-cli --hotkeys
~~~

Chế độ này dựa trên thông tin **LFU access counters**, vì vậy cần kiểm tra Redis version và chính sách eviction hỗ trợ LFU. Trên deployment không bật LFU hoặc Redis Cluster nhiều primary, không mặc định đây là phép đo khả dụng hay đã bao phủ mọi shard. Các công cụ dựa trên SCAN vẫn tiêu tốn CPU và round trips; phải dùng trong cửa sổ/nhịp an toàn.

### 4.4. SLOWLOG và commandstats giúp tìm gì?

~~~redis
INFO commandstats
SLOWLOG LEN
SLOWLOG GET 10
~~~

- `INFO commandstats` cho số lần và CPU time của **từng loại lệnh** tại node, không phải per-key QPS.
- `SLOWLOG` ghi những lệnh có thời gian thực thi trên server vượt ngưỡng cấu hình; **không đo đầy đủ thời gian network/queue phía client**.
- Slowlog có thể chứa tên key/tham số nhạy cảm; quyền xem và thời gian lưu cần được kiểm soát.
- Một hot key với các GET cực nhanh có thể **không xuất hiện trong slowlog** dù tổng traffic quá cao.

Đừng dùng `SLOWLOG` làm danh sách “mọi key nóng”. Nó là tín hiệu bổ sung để phát hiện các lệnh đắt, không thay application/proxy sampling.

### 4.5. MONITOR là công cụ dễ gây tác động lớn

`MONITOR` stream các command mà server nhận; trên Redis bận, nó có thể tạo traffic và chi phí CPU/network đáng kể, đồng thời phơi bày tên key và một số argument. **Không bật MONITOR như phương án đầu tiên trên production**, không để chạy lâu để đếm per-key QPS. Nếu thật sự cần, phải được phép, giới hạn thời gian/tải và có phương án hủy; ưu tiên instrumentation ở ứng dụng/proxy hoặc môi trường thử nghiệm.

## 5. Big key: một key quá lớn theo nhiều nghĩa

**Big key** không chỉ là Redis String dài. Một Hash có 2 triệu fields, một List dài hàng triệu phần tử, một Sorted Set với lượng member lớn hoặc một Stream giữ hàng triệu entry cũng có thể là big key.

~~~text
course-public:735            -> String 150 KiB
course-index:t17:category42  -> Set 2.000.000 members
session-history:t17:735     -> List 500.000 elements
leaderboard:t17             -> ZSET 1.200.000 members
~~~

Một big key có thể gây:

- Memory skew: một node giữ phần lớn bytes.
- Network burst: lấy toàn bộ value bằng `GET` hoặc full collection.
- CPU/latency spike: thao tác trên cấu trúc lớn, serialization/decompression nặng.
- Xóa/chuyển slot tốn chi phí hoặc lazy-free backlog.
- Cache stampede/GC pressure khi big value được nạp lại hoặc đi vào Caffeine L1.

### 5.1. Big by bytes khác big by cardinality

| Redis type | Kiểm tra kích thước sơ bộ | Bẫy |
| --- | --- | --- |
| String | `STRLEN key` và `MEMORY USAGE key` | Bytes lớn, GET toàn bộ tốn network |
| Hash | `HLEN key`, `MEMORY USAGE key` | Nhiều field/value, `HGETALL` rất nặng |
| List | `LLEN key`, `MEMORY USAGE key` | `LRANGE 0 -1` có thể kéo toàn collection |
| Set | `SCARD key`, `MEMORY USAGE key` | `SMEMBERS` trả toàn bộ member |
| Sorted set | `ZCARD key`, `MEMORY USAGE key` | `ZRANGE 0 -1` có thể quá lớn |
| Stream | `XLEN key`, `MEMORY USAGE key` | Dữ liệu stream dài cần retention policy |

`HLEN`/`LLEN`/`SCARD`/`ZCARD`/`XLEN` thường là phép truy vấn cardinality rẻ so với lấy tất cả phần tử, nhưng **số phần tử không bằng số bytes**. Một Hash với 100 fields, mỗi field có value 1 MiB, có thể lớn hơn Hash 100.000 fields nhỏ.

### 5.2. Dấu hiệu big key có thể ẩn sau value JSON

Một String 100 KiB chứa JSON trả về trong GET có thể nhìn như “một key bé” theo `DBSIZE`, nhưng đường Redis → API vẫn chuyển 100 KiB và ứng dụng vẫn parse object graph lớn. Với response ít người dùng nhưng rất lớn, vấn đề chính có thể là bytes/GET hơn là số key hay tổng QPS.

## 6. Phát hiện big key an toàn trên Redis

### 6.1. redis-cli --bigkeys: công cụ bắt đầu, không phải bảng memory ranking chính xác

~~~bash
redis-cli --bigkeys
~~~

Chế độ này quét keyspace và báo các key lớn theo phép đo phù hợp với từng Redis type, như độ dài String hoặc số phần tử collection. **Không mặc định kết quả là top 100 key tốn nhiều RAM nhất**; độ dài/cardinality không đo chính xác allocator overhead hay kích thước mỗi phần tử.

Điểm cần kiểm tra trước khi chạy:

- Một invocation có thể chỉ kết nối vào **một Redis node**, không quét đủ toàn bộ Redis Cluster.
- Chương trình vẫn dùng lệnh duyệt/kiểm tra từng key, tiêu tốn tài nguyên; phải có rate/sampling budget.
- Output có thể chứa tên key, nên cần masking, quyền truy cập và retention phù hợp.
- Cú pháp, khả năng throttling và cách báo cáo có thể khác theo phiên bản Redis CLI; kiểm tra phiên bản thực tế.

### 6.2. SCAN theo namespace để lấy mẫu

~~~redis
SCAN 0 MATCH course-public:v3:tenant=17:* COUNT 100 TYPE string
~~~

Redis trả cursor mới và một batch key. Theo cursor đến khi nó về `0`; **batch rỗng không có nghĩa vòng duyệt xong**, `COUNT` chỉ là hint và `SCAN` có thể trả duplicate. Dùng **rate limit** cho SCAN calls/s và tối đa số key sample, không tích lũy mọi key trong RAM.

Trong Redis Cluster, SCAN thường duyệt node đang kết nối; phải tổ chức **per-primary sampling** theo topology/driver thực và xử lý resharding. Không giả định một SCAN tại primary A bao phủ toàn bộ keyspace cluster.

### 6.3. MEMORY USAGE có nghĩa gì?

~~~redis
MEMORY USAGE course-public:v3:tenant=17:locale=vi:id=735
MEMORY USAGE course-index:t17:category42 SAMPLES 5
~~~

`MEMORY USAGE key` trả số bytes Redis ước tính dành cho key/value và overhead liên quan theo cách triển khai. Với các collection lớn, tham số `SAMPLES` cho phép điều chỉnh cách lấy mẫu kích thước phần tử; `SAMPLES 0` có thể yêu cầu kiểm tra sâu hơn và **đắt trên collection lớn**, nên không dùng tràn lan production.

Đừng suy:

~~~text
MEMORY USAGE key = 100 KiB
=> Xóa key thì RSS tiến trình lập tức giảm đúng 100 KiB
~~~

Allocator có thể giữ pages để tái sử dụng, lazy freeing có thể chưa xong, và Redis process còn nhiều overhead. `MEMORY USAGE` là metric **per-key** hữu ích, không phải phép đo chính xác toàn bộ RSS.

### 6.4. Tránh những lệnh kéo toàn value về client

Không dùng `HGETALL`, `SMEMBERS`, `LRANGE key 0 -1`, `ZRANGE key 0 -1` hoặc `GET` một String rất lớn **chỉ để đo kích thước**, nếu đã có `MEMORY USAGE`/cardinality. Khi cần xem phần tử:

- Hash: `HSCAN` có giới hạn, không giả định trả snapshot.
- Set: `SSCAN` có giới hạn.
- Sorted set: `ZSCAN` có giới hạn.
- List: `LRANGE` với khoảng index nhỏ đã xác định.
- Stream: `XRANGE`/`XREVRANGE` với `COUNT` phù hợp.

Mọi hoạt động lấy mẫu cũng cần **giới hạn lệnh, số bytes trả về và thời gian**; đối tượng cực lớn vẫn có thể khiến một lần GET/serialization tốn tài nguyên.

## 7. Vì sao big key khiến các thao tác thông thường chậm?

Một số command Redis có chi phí phụ thuộc **số phần tử hoặc kích thước dữ liệu**, không chỉ số lần gọi. Ví dụ `HGETALL` duyệt tất cả fields, `SMEMBERS` trả tất cả members, còn xóa một collection rất lớn có thể tốn thời gian quản lý memory.

~~~mermaid
flowchart LR
    A["Một key Redis rất lớn"] --> B["GET / HGETALL / full collection"]
    B --> C["Response bytes + Redis CPU"]
    C --> D["Network + JVM decode / allocation"]
    D --> E["GC / API p99 tăng"]
    A --> F["DEL / UNLINK / reshard"]
    F --> G["Memory reclaim / migration overhead"]
~~~

### 7.1. Ví dụ 80 MiB qua mạng

Một value raw 80 MiB, nếu effective throughput của đường Redis → API chỉ khoảng 100 MiB/s, riêng payload transfer đã cần **xấp xỉ 0,8 giây** theo phép chia đơn giản:

~~~text
80 MiB / (100 MiB/s) = 0,8 s
~~~

Chưa tính RTT, Redis processing, TLS, client decode, GC, contention và serialization đầu ra HTTP. Vì vậy một big key đọc hiếm vẫn có thể tạo **latency outlier**.

### 7.2. Big key và burst memory

Đọc một value 80 MiB có thể đồng thời tồn tại dưới dạng Redis read buffer, socket buffer, `byte[]` tại client, object Java sau deserialize, response buffer và bản sao dữ liệu cho logging/metrics. Tổng memory tức thời **không bằng 80 MiB**. Với nhiều request cùng tải big key, heap và network có thể chịu đỉnh rất lớn.

### 7.3. Xóa big key: DEL so với UNLINK

~~~redis
UNLINK obsolete:huge:hash
~~~

`UNLINK` tách key khỏi keyspace ngay, rồi chuyển phần thu hồi bộ nhớ nặng sang background trong những trường hợp phù hợp. `DEL` có thể phải làm nhiều việc thu hồi đồng bộ hơn. Nhưng **UNLINK không vô hại**: key bị mất tức thì, cache miss tăng và lazy-free backlog có thể tăng.

Không gửi `UNLINK` cho hàng triệu big keys không giới hạn và kỳ vọng RAM giảm ngay; cần batch, rate limit, source-load budget, quan sát Redis memory và background reclaim.

## 8. Memory fragmentation: phân biệt RAM cấp phát và dữ liệu sống

Redis dùng bộ cấp phát bộ nhớ và có thể giữ lại vùng đã cấp phát để tái sử dụng. Sau khi nhiều key lớn bị xóa, phần dữ liệu sống có thể giảm nhanh nhưng RSS của process giảm chậm, hoặc một số vùng bộ nhớ không thể trả ngay cho hệ điều hành.

### 8.1. Những chỉ số cần đọc

~~~redis
INFO MEMORY
MEMORY STATS
MEMORY DOCTOR
~~~

Trong `INFO MEMORY`, những trường thường quan trọng:

| Trường | Ý nghĩa vận hành | Cần thận trọng |
| --- | --- | --- |
| `used_memory` | Bytes Redis đang dùng theo bộ cấp phát Redis | Không phải toàn bộ RSS |
| `used_memory_rss` | RAM resident OS ghi nhận cho tiến trình | Gồm nhiều khoản overhead |
| `used_memory_peak` | Mức sử dụng bộ nhớ đỉnh gần đây/được theo dõi | Có thể cao hơn nhiều mức hiện tại |
| `used_memory_dataset` | Ước lượng bytes dành cho dataset | Cần phân biệt overhead của Redis |
| `mem_fragmentation_ratio` | Chỉ báo RSS tương đối so với memory do Redis báo | **Không đồng nghĩa thuần allocator fragmentation** |
| `allocator_frag_ratio` | Chênh lệch active/allocated của allocator khi có | Phù hợp hơn để xét allocator fragmentation |
| `allocator_rss_ratio` | Chênh lệch resident/active của allocator khi có | Có thể phản ánh vùng allocator còn giữ |
| `rss_overhead_ratio` | Chênh lệch RSS với allocator resident khi có | Có thể do các thành phần ngoài allocator |
| `lazyfree_pending_objects` | Số object đang chờ thu hồi async khi có | Theo dõi backlog sau UNLINK/expiry |

Trường cụ thể có thể khác theo **Redis version, hệ điều hành, allocator và build**. Đừng hardcode “field thiếu = 0”; hãy ghi **không có số liệu** và chọn phép đo phù hợp.

### 8.2. Tỉ lệ RSS/used memory chỉ để sàng lọc

Ví dụ giả định:

~~~text
used_memory     = 4 GiB
used_memory_rss = 7 GiB
ratio            = 7 / 4 = 1,75
~~~

Tỉ lệ 1,75 cho thấy Redis process đang giữ RAM resident nhiều hơn lượng `used_memory` được báo, nhưng **không đủ kết luận toàn bộ 3 GiB chênh lệch là phân mảnh có thể thu hồi**. Cần xem `allocator_frag_ratio`, `allocator_rss_ratio`, `rss_overhead_ratio`, lịch sử peak, fork/COW/persistence, lazy free và workload.

### 8.3. Tỉ lệ cao khi dataset nhỏ có thể đánh lừa

Nếu `used_memory` = 20 MiB và RSS = 50 MiB, ratio 2,5 trông rất cao nhưng chênh lệch tuyệt đối chỉ 30 MiB. Một node 100 GiB RAM và ratio 1,5 có thể là vấn đề nghiêm trọng hơn. **Luôn xem số bytes tuyệt đối, xu hướng, ngưỡng memory và latency**, không alert theo ratio đơn lẻ.

### 8.4. RSS không giảm sau xóa có thể là bình thường

~~~text
T0: Redis giữ 6 GiB dữ liệu, RSS 7 GiB.
T1: Cleanup UNLINK 2 GiB dữ liệu.
T2: used_memory giảm còn 4 GiB.
T3: RSS vẫn quanh 6,5 GiB do allocator/background reclaim.
~~~

Không chạy cleanup thêm lần nữa chỉ vì RSS chưa giảm tương ứng; cần kiểm tra lazy-free backlog, allocator metrics và memory available. Trong một số hệ, pages được giữ để Redis tái sử dụng nên không gây vấn đề ngay; trong hệ có limit container nghiêm ngặt, RSS vẫn là rủi ro cần quản lý.

## 9. Fragmentation imbalance giữa primary và nguyên nhân khác

Hai primary có `used_memory` gần bằng nhau nhưng RSS và fragmentation indicators rất khác:

| Node | used_memory | RSS | RSS / used_memory | Chẩn đoán sơ bộ |
| --- | ---: | ---: | ---: | --- |
| A | 4 GiB | 4,8 GiB | 1,20 | Chênh lệch tương đối thấp |
| B | 4 GiB | 7,2 GiB | 1,80 | Cần xem allocator/peak/reclaim |
| C | 2 GiB | 3,6 GiB | 1,80 | Cần xem bytes tuyệt đối và memory headroom |
| D | 5 GiB | 5,8 GiB | 1,16 | Dataset nhiều hơn; có thể gần maxmemory |

Không nên “cân bằng fragmentation ratio” bằng cách chuyển ngẫu nhiên hash slots; làm vậy có thể tăng bytes, traffic và miss trong khi RSS chưa thay đổi ngay. Cần hỏi:

1. Node B từng giữ một set/hash cực lớn rồi bị xóa gần đây?
2. Có đợt `UNLINK`, eviction, TTL expiry hoặc migration tạo nhiều allocation/free không?
3. `allocator_frag_ratio` hay `allocator_rss_ratio` thực sự cao, hay `rss_overhead_ratio` mới là nguồn?
4. Có background save/AOF rewrite hoặc fork/COW làm memory pattern phức tạp?
5. Node có CPU headroom cho active defrag nếu Redis build hỗ trợ?

### 9.1. Active defragmentation không là nút “fix”

Redis có cơ chế **active defragmentation** trên các build/allocator/version phù hợp; nó tiêu thụ CPU để sắp xếp lại một số allocation và có thể giảm fragmentation theo thời gian. Không bật hoặc tăng mạnh cấu hình trực tiếp khi cluster đang CPU-bound vì hot key.

Một quy trình an toàn:

- Xác minh Redis build/allocator hỗ trợ và chỉ số nào báo fragmentation thật.
- Benchmark trong môi trường đại diện, kiểm tra CPU và latency p99.
- Thay đổi cấu hình có approval, canary một node và cơ chế rollback.
- Theo dõi bytes thu hồi, CPU spent, RSS và allocator ratios qua nhiều chu kỳ.

### 9.2. MEMORY PURGE không phải phép bảo đảm

Một số build/allocator cung cấp `MEMORY PURGE` để **đề nghị allocator trả lại pages**. Kết quả phụ thuộc allocator và trạng thái bộ nhớ; có thể không làm RSS giảm đáng kể, có chi phí và không sửa nguyên nhân big key/hot key. Không dùng như “chữa cháy fragmentation” lặp tự động vô hạn.

### 9.3. Phân biệt heap JVM và RAM Redis

Caffeine L1 có heap/GC riêng trong mỗi JVM, Redis có allocator và RSS riêng. Nếu Java heap tăng sau khi GET big key, đừng gán hoàn toàn cho Redis fragmentation. Cần đo cả **Redis memory**, **JVM allocated bytes**, **GC pauses**, network và kích thước DTO.

## 10. Redis Cluster: phát hiện shard skew và hot slot

Một key Redis được băm vào một slot rồi slot được gán cho primary. Thêm node/reshard sẽ chuyển **ownership của slot**, không tự chia **một key** cho nhiều primary.

~~~text
key K -> hash slot 8452 -> primary A
Mọi GET/SET của K -> owner của slot 8452 theo topology hiện hành
~~~

### 10.1. Kiểm tra topology và slot

~~~redis
CLUSTER INFO
CLUSTER SHARDS
CLUSTER KEYSLOT course-public:v3:tenant=17:locale=vi:id=735
~~~

`CLUSTER SHARDS` có trên các phiên bản Redis Cluster hỗ trợ; một số môi trường sử dụng `CLUSTER SLOTS`. Cần phân biệt:

- **Số slot theo primary:** cho biết phân phối không gian băm logic.
- **Số key theo slot:** có thể khác nhiều giữa slot.
- **Bytes và QPS theo slot:** không tự suy từ số slot hoặc số key.
- **Latency per shard:** có thể bị hot key, big command, network hoặc CPU khác làm tăng.

Có lệnh `CLUSTER COUNTKEYSINSLOT slot` để kiểm tra số key của slot trên node phù hợp, nhưng không chạy truy vấn tất cả 16.384 slot quá nhanh như một phép khám bệnh vô hại trên production. Cần giới hạn tốc độ và lấy mẫu có chủ đích.

### 10.2. Hash tag tạo tập trung slot

Ví dụ:

~~~text
cart:{user-991}:summary
cart:{user-991}:items
~~~

Hai key cùng tag `user-991` cùng hash slot, có ích khi thao tác đa key cần cùng slot. Nhưng:

~~~text
cart:{all-users}:user-991
cart:{all-users}:user-992
cart:{all-users}:user-993
~~~

Tất cả đều cùng tag `all-users`, khiến nhiều key đổ vào **một slot** và có thể một hot shard. Cần rà soát key naming/hashtag trước khi quyết định tăng node hay chuyển slot.

### 10.3. Slot count cân bằng nhưng bytes/QPS lệch

Giả sử tất cả primary giữ 4.096 slot, nhưng node A nắm những slot chứa key nóng/lớn. Khi đó việc chuyển **một phần slot có chủ đích** có thể giúp giảm skew giữa node, nếu chúng chứa **nhiều key độc lập** có thể phân tán.

Nếu một slot chứa **một hot key áp đảo**, chuyển slot chỉ chuyển điểm nghẽn từ A sang B. Muốn giảm tải thật cần xử lý hot key tại ứng dụng, replication/read fan-out phù hợp hoặc thiết kế key phân tán **có kiểm soát consistency**.

## 11. Quy trình chẩn đoán: từ triệu chứng tới nguyên nhân

Khi Redis p99 tăng hoặc một node báo memory pressure, đừng chạy công cụ quét hàng triệu key trước. Đi theo cây quyết định:

~~~mermaid
flowchart TD
    Start["Redis p99 / CPU / memory bất thường"] --> First["So từng primary: QPS, bytes, CPU, used_memory, RSS"]
    First --> Q{"Lệch QPS / bytes out?"}
    Q -->|"Có"| Hot["Lấy mẫu top key / hot slot / API callsite"]
    Q -->|"Không"| M{"Lệch used_memory / evictions?"}
    M -->|"Có"| Big["Lấy mẫu big key, cardinality, TTL, slot mapping"]
    M -->|"Không"| F{"RSS cao hơn used_memory?"}
    F -->|"Có"| Frag["Kiểm tra allocator ratios, lazyfree, peak, persistence"]
    F -->|"Không"| Other["Kiểm tra network, pool, persistence, commands, source"]
    Hot --> Decision["Chọn can thiệp đúng nguyên nhân"]
    Big --> Decision
    Frag --> Decision
    Other --> Decision
~~~

Một node có thể đồng thời có **hot key + big key + fragmentation**. Cây quyết định là **thứ tự thu hẹp vấn đề**, không phải phép phân loại loại trừ lẫn nhau.

### 11.1. Bước 1: dashboard cluster trước

Thu thập theo từng primary:

~~~text
time_window, primary_id, role, slot_count,
commands_per_second, read_ops, write_ops,
network_in_bytes_per_second, network_out_bytes_per_second,
cpu_user/system, p95/p99,
used_memory, used_memory_rss, used_memory_peak,
mem_fragmentation_ratio, allocator_frag_ratio,
evictions, expired_keys, keyspace_hits, keyspace_misses,
lazyfree_pending_objects, replication_lag
~~~

Không phải mọi metric đều có sẵn trong `INFO` dưới đúng tên. Dùng exporter/driver instrumentation phù hợp, xác nhận ý nghĩa và hướng “delta rate” của counter. Counter tích lũy không phải tức thời commands/s nếu không tính chênh lệch theo thời gian.

### 11.2. Bước 2: chọn câu hỏi chẩn đoán

- **QPS cao, memory bình thường:** tìm hot read/write, command mix, hot slot, client burst.
- **Memory cao, QPS bình thường:** tìm big keys, nhiều entry, TTL quá dài, eviction/config.
- **RSS cao, used_memory giảm:** tìm allocator fragmentation, lazy-free backlog, peak/fork.
- **Số key lệch giữa primary:** tìm phân phối slot, hash tags, tenant/keyspace skew.
- **p99 cao nhưng QPS không đổi:** xem big command, persistence/CPU, network, client pool, GC.

### 11.3. Bước 3: chỉ lấy mẫu key mục tiêu

Đặt ngân sách:

~~~text
scope          = 1 cache namespace hoặc 1 primary nghi vấn
SCAN calls/s   = giới hạn đã đo/duyệt
sample keys    = tối đa theo kế hoạch
per-key checks = MEMORY USAGE / TYPE / cardinality khi cần
time budget    = ngắn, có cancel
output         = thống kê + masked IDs, không full sensitive values
~~~

Không lấy `KEYS *`, `HGETALL` toàn bộ big hash hay `MONITOR` kéo dài làm bước đầu. Nếu một truy vấn giám sát làm Redis chậm, phải dừng chẩn đoán đó và dùng sampling từ phía ứng dụng.

## 12. Công thức và ước lượng capacity

### 12.1. Lệch QPS

Để mô tả chênh lệch:

~~~text
QPS_skew = max(primary_QPS) / mean(primary_QPS)
~~~

Với bốn node có QPS: 45.000, 14.000, 11.000, 10.000:

~~~text
mean = (45.000 + 14.000 + 11.000 + 10.000) / 4 = 20.000/s
QPS_skew = 45.000 / 20.000 = 2,25
~~~

Chỉ số 2,25 cho thấy node nóng nhất nhận gấp 2,25 lần mức trung bình; không tự chứng minh Redis đã quá tải. Cần so **CPU, bytes, p99 và giới hạn năng lực** của node cụ thể.

### 12.2. Lệch memory

~~~text
memory_skew = max(used_memory_primary) / mean(used_memory_primary)
~~~

Ví dụ nếu primary A giữ 5 GiB, các node khác lần lượt 2/2/3 GiB, mean = 3 GiB, skew ≈ 1,67. Nhưng nếu A có RAM lớn gấp đôi B theo thiết kế, **skew có thể là chủ đích**; phải so mức sử dụng với capacity per-node và target weight.

### 12.3. Chi phí một hot key

~~~text
hot_key_read_bytes_per_s ≈ GET_per_s * average_response_bytes
~~~

Ở 25.000 GET/s và 1 KiB/GET: khoảng 24,4 MiB/s payload. Ở 64 KiB/GET: 1.562,5 MiB/s. Cả hai cùng “25.000 ops/s” nhưng bottleneck có thể rất khác.

### 12.4. Chi phí cache miss sau khi tách/xóa hot key

Nếu một key nhận 20.000 req/s và nguồn mất 80 ms để load:

~~~text
20.000 request/s × 0,080 s = khoảng 1.600 request
~~~

Đây là lượng request có thể rơi vào **cửa sổ miss** theo arrival rate bình quân, không phải “Redis sẽ thực thi 1.600 DB query” mặc định. Nếu ứng dụng có **single-flight**, số load thực giảm; nếu 8 JVM độc lập và Redis L2 cũng miss, vẫn có thể có nhiều loader xuyên JVM.

## 13. Xử lý hot read key: từ ít rủi ro tới phức tạp

### 13.1. Caffeine L1 để hấp thụ lượt đọc

Một key công khai được đọc 20.000 req/s trên 8 JVM. Nếu mỗi instance có Caffeine L1 với hit ratio 95% cho key đó:

~~~text
Tổng request      = 20.000/s
L1 miss           = 5% => 1.000 Redis GET/s
Giảm Redis GET    ≈ 19.000/s so với không có L1
~~~

Đây là mô hình giả định; hit thực phụ thuộc phân bố request, key TTL, restart, eviction, warm-up và invalidation. L1 làm giảm Redis QPS nhưng thêm heap/GC và thách thức **multi-instance freshness**.

Ví dụ Java:

~~~java
Cache<String, CourseView> l1 = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(10))
    .recordStats()
    .build();

CourseView view = l1.get(
    canonicalKey,
    key -> redisOrSourceLoader.load(key));
~~~

`Cache.get(key, mappingFunction)` giúp gộp một phần các lượt load đồng thời **trong một JVM**, không phải distributed lock. Với hot key nhạy cảm, TTL 10 giây **không đủ** để bảo đảm quyền được thu hồi ngay; cần event/version check hoặc đường nguồn có mức nhất quán mạnh hơn.

### 13.2. Giảm số lệnh thừa

Xem ứng dụng có đang gọi:

~~~text
GET K
TTL K
EXISTS K
GET K lần nữa
~~~

cho một request không. Mỗi command thêm tốn CPU/RTT. Có thể gom dữ liệu metadata cần thiết vào envelope, loại bỏ kiểm tra lặp hoặc pipeline phù hợp **không làm thay đổi semantics**. Không dùng GET+TTL riêng rồi coi là snapshot nguyên tử khi writer có thể đổi key giữa hai lệnh.

### 13.3. Read replicas: lợi ích và giới hạn

Một số Redis client/deployment cho phép đọc từ replica theo cấu hình. Việc đó có thể phân tải đọc, nhưng **replication là bất đồng bộ theo topology thông thường** và replica có thể stale. Cần phân loại:

- Metadata công khai eventual consistency: có thể chấp nhận replica read theo freshness budget.
- Read-your-writes, quyền, checkout: phải xác minh sourceVersion/commit watermark hoặc dùng đường đọc có bảo đảm mạnh hơn.
- Hot key có rất nhiều writes: replication còn có thể làm tăng network/CPU; đừng xem replica là phép tăng throughput miễn phí.

### 13.4. Nhân bản hot key theo nhiều key có điều kiện

Một số hệ tự tạo:

~~~text
course-hot:v3:735:copy0
course-hot:v3:735:copy1
course-hot:v3:735:copy2
~~~

để phân đọc ra các slot khác nhau. Cách này **rất phức tạp về consistency**:

1. Mỗi copy phải chứa cùng sourceVersion/tenant/permission scope.
2. Writer cần cập nhật hoặc invalidate **tất cả copy** đúng lúc.
3. Reader không được chọn random copy chưa đủ mới.
4. TTL/refresh/cold-start có thể tạo nhiều tải nguồn hơn.
5. Redis Cluster slot mapping và hash tag có thể vô tình gom mọi copy vào **cùng slot**.

Chỉ dùng khi đo cho thấy L1/read replicas chưa đủ và hệ chấp nhận chi phí đồng bộ/fencing. Không khuyến nghị “thêm hậu tố random” vô điều kiện.

### 13.5. Hot write key

Nếu một key bị `INCR` hàng chục nghìn lần mỗi giây, L1 read cache có thể ít giúp. Các chiến lược như sharded counters, aggregation theo batch hoặc message stream **thay đổi hợp đồng chính xác và độ trễ cập nhật**. Không tự shard một bộ đếm tài chính/điểm số quan trọng nếu nghiệp vụ yêu cầu atomic global total theo thời gian thực.

## 14. Xử lý big key: thay layout và đường truy cập

### 14.1. Chia value quá lớn thành page/chunk có giới hạn

Thay vì cache tất cả 2 triệu course IDs trong một Set lớn:

~~~text
course-index:t17:category42:all -> 2.000.000 IDs
~~~

có thể thiết kế:

~~~text
category-page:v3:t17:c42:filterA:sortLatest:p0:size50
category-page:v3:t17:c42:filterA:sortLatest:p1:size50
category-count:v3:t17:c42:filterA
~~~

Lợi ích: request chỉ tải trang cần thiết, value nhỏ hơn và có thể phân phối key sang nhiều slot. Đánh đổi: **invalidation dependency phức tạp** khi thêm/bớt course làm thay đổi membership/order/count; cần group generation, TTL, after-commit events và versioning đúng.

### 14.2. Giới hạn collection bằng chính sách retention

Nếu một Stream/List liên tục append, phải có giới hạn phần tử/tuổi hoặc cơ chế archiving tùy nghiệp vụ. Một cache không nên trở thành event log vô hạn chỉ vì không ai thiết kế retention.

- `XTRIM` cho stream có thể giới hạn chiều dài theo policy, nhưng phải hiểu approximate/exact trimming và người đọc.
- List/sorted set có thể được cắt theo phạm vi và workflow phù hợp.
- Hash quá rộng có thể tách theo owner/category/page.

Đừng áp một lệnh trim lên dữ liệu nguồn sự thật hoặc queue có consumer chưa đọc hết; bài này nói về **cache có thể tái tạo**, không phải xóa dữ liệu nghiệp vụ.

### 14.3. Nén có lợi khi nào?

Một JSON 200 KiB có chuỗi lặp có thể giảm nhiều bytes với codec phù hợp, đổi lại CPU compress/decompress và schema overhead. Đo riêng:

~~~text
raw_bytes -> compressed_bytes -> Redis bytes
Redis GET -> decompress CPU -> deserialize -> DTO
~~~

Nếu Caffeine L1 giữ DTO, chi phí decode chỉ phát sinh trên L1 miss/L2 hit. Với payload nhỏ hoặc đã nén sẵn, compression có thể làm value lớn hơn. Đừng chỉ tối ưu ratio; nhìn API p95/p99, Redis/network bytes, JVM CPU/GC và source QPS.

### 14.4. Không xóa big key khi chưa dự trù cache miss

`UNLINK bigKey` có thể giải phóng keyspace nhanh, nhưng request sau đó cần load lại giá trị lớn từ DB hoặc một API đắt. Nếu entry vẫn được yêu cầu, xóa để “giảm RAM” có thể chỉ tạo chu kỳ **load → memory spike → evict → load**. Ưu tiên sửa representation, giới hạn admission hoặc tách key trước khi purge.

## 15. Xử lý memory fragmentation và RSS skew

### 15.1. Phân loại nguyên nhân trước khi sửa

| Quan sát | Khả năng | Đường xử lý ưu tiên |
| --- | --- | --- |
| `used_memory` cao, RSS tương ứng | Dataset/overhead thực lớn | Big key, TTL, namespace, memory budget |
| `used_memory` giảm, RSS giữ cao | Allocator retained pages, lazy freeing, COW | Kiểm tra ratios, pending, peak, persistence |
| `allocator_frag_ratio` cao | Allocator active vs allocated chênh | Benchmark defrag/size patterns |
| `rss_overhead_ratio` cao | RSS ngoài allocator resident | Xem OS/process, fork, buffer, build |
| Evictions tăng khi used_memory gần max | Working set lớn hơn capacity | Admission, TTL, scale/reshard |
| CPU cao, fragmentation ratio thấp | Không phải vấn đề fragmentation chính | Tìm hot key/commands, network |

Đây là gợi ý chẩn đoán, không có một tỉ lệ chung bảo đảm “đúng bệnh”. Cần trend theo thời gian, memory tuyệt đối và sự kiện deploy/reshard/cleanup.

### 15.2. Active defrag, memory purge, rolling restart

- **Active defrag:** cân nhắc khi allocator/build hỗ trợ và fragmentation có tác động đo được. Giới hạn CPU sử dụng, canary và theo dõi p99.
- **MEMORY PURGE:** thao tác yêu cầu allocator trả trang có thể hữu ích trong trường hợp phù hợp, không bảo đảm giảm RSS và phải có approval.
- **Rolling restart/failover:** có thể thay đổi RSS state nhưng tạo cold cache, replica/failover risk và DB stampede. Không reboot cluster chỉ để giảm một ratio mà chưa có kế hoạch khôi phục.
- **Sửa nguyên nhân gốc:** nếu ứng dụng liên tục tạo/xóa big value cùng pattern, một lần defrag không ngăn vấn đề lặp lại.

### 15.3. Container memory limit là một trục khác

`maxmemory` của Redis điều khiển chính sách eviction dựa trên phép đo bộ nhớ Redis, không đồng nhất với **cgroup/container RSS limit**. Khi RSS cao dù used_memory vừa phải, container vẫn có thể bị OOM-kill nếu limit sát. Theo dõi headroom theo RSS và workload fork/persistence, không chỉ maxmemory.

## 16. Rebalancing slot: khi nào giúp và khi nào không?

Giả sử 4 primary đều có 4.096 slot nhưng:

~~~text
Primary A: 5,4 GiB used_memory, 45.000 ops/s
Primary B: 2,1 GiB used_memory, 14.000 ops/s
Primary C: 2,5 GiB used_memory, 11.000 ops/s
Primary D: 2,8 GiB used_memory, 10.000 ops/s
~~~

A có thể đang chứa nhiều data hoặc hot slots. Muốn chuyển slot:

1. Đo **bytes, ops/s và p99** của các ứng viên slot/key family, không chỉ đếm slot.
2. Xác nhận primary nhận slot có **memory/network/CPU headroom**.
3. Dự trù key migration, redirect `MOVED`/`ASK` và tạm thời tăng traffic.
4. Bật rebalancing/canary trong cửa sổ được duyệt, giám sát source miss và replication.
5. Dừng nếu p99, Redis CPU, memory hoặc DB QPS vượt ngân sách.

### 16.1. Chuyển slot không chia một hot key

Nếu A có một key nhận 25.000 ops/s, chuyển slot chứa key đó sang B **đổi node bị nóng**, không làm key tự chia ra 4 primary. Khi vấn đề là một key, hãy giảm số request tới Redis (L1), phân tán đọc một cách có consistency hoặc thay thiết kế dữ liệu.

### 16.2. Chuyển slot chứa big key có thể đắt

Một slot chứa nhiều big values khiến migration tiêu tốn network/CPU và tăng latency. Trước khi reassign, khảo sát kích thước theo sampling, kế hoạch bandwidth và kiểm tra client cluster-aware. Không chạy resharding đồng thời với full namespace purge hoặc sửa key format nếu chưa kiểm thử tình huống kết hợp.

### 16.3. Không lấy slot count làm mục tiêu duy nhất

Trong cluster không đồng nhất tài nguyên, số slot mỗi primary **không nhất thiết bằng nhau**. Một node RAM/CPU mạnh hơn có thể sở hữu nhiều slot hơn theo chủ đích. Mục tiêu là đáp ứng SLO và capacity budget, không phải biểu đồ slot “trông đối xứng”.

## 17. Cache-aside, invalidation và dữ liệu mới sau sửa layout

Thêm Caffeine L1, chia big key thành nhiều page hoặc thay hash tag sẽ làm **số lượng cache key và các dependency thay đổi**. Nếu không thiết kế invalidation, một tối ưu hiệu năng có thể trở thành lỗi dữ liệu.

### 17.1. Cache key mới phải có contract đủ phạm vi

~~~text
course-public:v4:tenant=17:locale=vi:id=735
category-page:v4:tenant=17:category=42:g20:sort=latest:p0:size=50
~~~

Key cần phản ánh tenant, locale, projection, filter, schema và scope nhạy cảm; không dùng `course:735` chung cho public DTO và quyền học viên. Nếu key nằm trong namespace mới, giá trị cũ ở namespace cũ có thể được để hết TTL, không cần purge ngay.

### 17.2. Race khi source cập nhật và loader hoàn tất muộn

~~~mermaid
sequenceDiagram
    participant R as Cache loader R
    participant DB as Source DB
    participant W as Writer W
    participant Redis
    R->>DB: Đọc v41 từ replica
    DB-->>R: v41
    W->>DB: Commit primary v42
    W->>Redis: Invalidate hoặc bump generation
    R->>Redis: SET cache v41 với TTL mới
    Note over Redis: Stale fill nếu không có fencing
~~~

Hot key mitigation không sửa lỗi này. Cần chọn nguồn đủ mới khi yêu cầu `minSourceVersion`, so version/generation tại điểm publish và điều kiện ghi nguyên tử trên backend có thẩm quyền. Chỉ `SET NX` không đủ: key trống sau invalidation vẫn có thể nhận v41 cũ.

### 17.3. Copy Redis L2 về Caffeine L1

Nếu Redis value đã tồn tại 110 giây trong hard budget 120 giây, một L1 vừa nạp lại không được cấp thêm 60 giây độc lập. Dùng `loadedAt`/`hardExpiresAt` hoặc remaining allowed TTL để không **kéo dài tuổi nguồn** khi chuyển tầng.

### 17.4. Hot key và quyền truy cập

Một bản ghi cache “user may access course” bị thu hồi quyền phải được kiểm tra/invalidate đúng theo security SLO. Không dùng bản sao stale từ read replica hoặc Caffeine L1 chỉ để giảm Redis QPS. Với quyền nhạy cảm, ưu tiên fail closed/nguồn có bảo đảm hơn thay vì ngẫu nhiên đọc từ nhiều replica.

## 18. Cache stampede sau xử lý big key/hot key

Xóa một big key hoặc đổi hash slot có thể gây **cold misses**. Nếu 8 JVM cùng miss L1 và Redis L2 cũng miss, mỗi JVM có thể tạo một loader, nhất là khi key nóng:

~~~text
Redis key K bị UNLINK
  -> nhiều API L1 miss hoặc L1 hết TTL
  -> nhiều concurrent GET ở Redis
  -> nếu Redis miss, đọc DB/service
  -> publish value mới; cần version/freshness check
~~~

Giải pháp phối hợp:

- Caffeine `get(key, loader)` hoặc `AsyncLoadingCache` để single-flight local.
- Giới hạn DB/source concurrency toàn service (bulkhead, bounded queue, timeout).
- Prewarm key nóng/những page mới nếu nguồn đủ khả năng và snapshot đủ mới.
- TTL jitter để nhiều key khác nhau không hết hạn cùng lúc.
- Khi thật sự cần coalescing xuyên JVM, cân nhắc distributed lease với token và **fencing**; không dùng `SET lock NX PX` rồi `DEL` vô điều kiện.
- Giám sát source QPS sau rollout, không suy “Redis đã cân bằng là DB sẽ ổn”.

### 18.1. Negative caching không chữa nguồn lỗi

Một hot key không tồn tại có thể tạo lượng lớn DB SELECT. Chỉ dùng negative cache khi nguồn đã **xác nhận không tồn tại**, TTL ngắn và invalidate khi CREATE. Không chuyển Redis timeout hoặc replica chưa replay CREATE thành một negative entry dài hạn.

## 19. Dashboard chẩn đoán tối thiểu

Nhóm theo **primary/shard, cache namespace, request type và payload bucket**; không dùng full key làm label.

| Metric logic | Vai trò | Câu hỏi |
| --- | --- | --- |
| `redis_commands_per_second` | Throughput/node | Node nào nhận tải lệnh lệch? |
| `redis_network_bytes_out_per_second` | Bandwidth/node | Có hot large-value GET? |
| `redis_cpu_usage` | CPU/node | Lệnh hay background task làm nóng CPU? |
| `redis_command_latency_seconds` | p50/p95/p99 | Tải có ảnh hưởng user traffic? |
| `redis_used_memory_bytes` | Dung lượng node | Dataset lệch giữa shard? |
| `redis_used_memory_rss_bytes` | OS RSS | RAM resident có cao bất thường? |
| `redis_allocator_frag_ratio` | Allocator | Có dấu hiệu fragmentation? |
| `redis_lazyfree_pending_objects` | Background reclaim | UNLINK/expiry có backlog? |
| `redis_evicted_keys_total` | Capacity | Node nào thiếu memory headroom? |
| `redis_expired_keys_total` | TTL | Nhiều key cùng expire lúc nào? |
| `cache_get_total` | L1/L2, hit/miss | Redis hot traffic có bị L1 hấp thụ? |
| `cache_payload_bytes` | Bucket theo size/type | Có big key hoặc size drift? |
| `cache_big_key_candidates_total` | Key vượt threshold đo được | Big key đang tăng? |
| `cache_hot_key_sampled_rate` | Top-K sampling | Có key family cực nóng? |
| `redis_cluster_slot_owner` | Slot→primary | Topology skew hoặc migration? |
| `db_source_reads_total` | Reads/s | Key eviction/rebalance gây stampede? |
| `cache_stale_fill_rejected_total` | Version fencing | Có loader cũ xuất hiện? |
| `api_request_duration_seconds` | p95/p99 | Trải nghiệm có cải thiện? |

Đây là **tên metric gợi ý**, không khẳng định Redis exporter có sẵn tất cả. Một số chỉ số như per-key top-K, payload histograms hay stale-fill rejects phải instrument ở ứng dụng/proxy. Các tỷ lệ/counters cần tính rate theo thời gian, có đánh dấu restart/failover để không so sai.

### 19.1. Không nhìn mỗi giá trị trung bình

Một cụm có p50 Redis 0,5 ms nhưng p99 120 ms do big-key command ngẫu nhiên vẫn làm API bị timeout. Xem **p95/p99 theo node, command type và endpoint**; khi hai tầng L1/L2 tồn tại, cần biết request nào thật sự đã đi Redis.

### 19.2. Đặt cảnh báo theo ngưỡng đã đo

Ví dụ định hướng:

~~~text
ALERT nếu:
  - một primary p99 Redis vượt SLO liên tục
  - memory headroom xuống thấp và evictions tăng
  - QPS_skew tăng nhanh đồng thời CPU node nóng tăng
  - allocator fragmentation bytes tuyệt đối vượt budget
  - DB source QPS tăng mạnh sau migration/cleanup
  - có stale/authorization failures sau thay cache key
~~~

Không đưa con số threshold duy nhất cho mọi cluster. Một node 2 vCPU và một node 16 vCPU có giới hạn rất khác; ngưỡng phải phù hợp hardware, traffic và mức độ quan trọng của dữ liệu.

## 20. Quy trình điều tra production ít rủi ro

### Pha A — xác nhận triệu chứng

1. Ghi thời gian bắt đầu, Redis topology/role, shard CPU/memory/network và API error/p99.
2. So baseline trước sự cố; kiểm tra deploy, TTL expiry, reshard, restart, big cleanup hoặc thay compression/serializer.
3. Phân biệt Redis primary nóng với DB/network/Java GC đang làm request chậm.

### Pha B — khoanh vùng

1. Chọn **một primary** bất thường, một cache name hoặc key family nghi vấn.
2. Thu `INFO MEMORY`, `INFO commandstats`, `MEMORY STATS` với rate và quyền phù hợp.
3. Lấy mẫu từ ứng dụng/proxy trước; nếu cần, chạy `SCAN` giới hạn để tìm big keys.
4. Kiểm tra hash tags, slot mapping và per-slot concentration theo nhịp nhỏ.

### Pha C — xác nhận bằng thử nghiệm có giới hạn

1. Reproduce trên staging/traffic replay nếu có thể.
2. Đo một value/sample đã được cho phép: `MEMORY USAGE`, `TYPE`, cardinality.
3. Cân nhắc một canary giảm Redis GET bằng L1 hoặc thay layout cho **một cache name**.
4. Đo Redis p99, JVM heap/GC, source QPS, hit ratio, sourceVersion và chi phí mới.

### Pha D — rollout và rollback

- Có **dry-run** trước hành động destructive.
- Dùng scope allowlist, owner approval, rate/CPU/DB budgets, deadline và kill switch.
- Mọi thay đổi key schema có namespace version mới, TTL cũ hữu hạn và kế hoạch migration/rollback.
- Dừng nếu p99, memory headroom, DB QPS hoặc lỗi dữ liệu vượt ngưỡng.

**Không** đồng loạt chạy `KEYS *`, `MONITOR` lâu, `HGETALL` big hash, `MEMORY USAGE ... SAMPLES 0` cho mọi key, `UNLINK` không rate limit hoặc reshard nhiều slot trong giờ cao điểm.

## 21. Lệnh chẩn đoán có phạm vi

Các ví dụ sau là **tham khảo**, phải chạy trên instance/test namespace đã được phép; production cần ngân sách và chính sách vận hành rõ.

### 21.1. Tổng quan một Redis node

~~~bash
redis-cli INFO MEMORY
redis-cli INFO commandstats
redis-cli INFO stats
redis-cli MEMORY STATS
~~~

Ở Redis Cluster, lệnh dạng `INFO` tại một connection phản ánh **node mà connection đó đang tới**, không mặc định tổng hợp toàn bộ primaries. Thu theo đúng topology, phân biệt primary và replica, không đếm bản sao như dataset độc lập.

### 21.2. Lấy mẫu một key được chỉ định

~~~bash
redis-cli TYPE 'demo:course:v3:735'
redis-cli MEMORY USAGE 'demo:course:v3:735'
redis-cli PTTL 'demo:course:v3:735'
redis-cli STRLEN 'demo:course:v3:735'
~~~

`STRLEN` chỉ dùng với key Redis String; với Hash/List/Set dùng `HLEN`/`LLEN`/`SCARD` tương ứng. Một key hết hạn hoặc bị xóa giữa các lệnh có thể làm `TYPE`/`MEMORY USAGE`/`PTTL` không còn nhất quán: **đây không phải snapshot transaction**.

### 21.3. Xác minh hot slot

~~~bash
redis-cli CLUSTER KEYSLOT 'demo:course:v3:735'
redis-cli CLUSTER INFO
~~~

Muốn biết owner node, kết hợp topology bằng client cluster-aware/`CLUSTER SHARDS`. Không suy một slot nóng chỉ từ hash slot number; cần per-key QPS/bytes hoặc sampling từ gateway để xác định.

### 21.4. Lệnh KHÔNG phải công cụ sweep mặc định

~~~text
KEYS *                        # duyệt keyspace lớn trong một lệnh
MONITOR                       # stream toàn bộ lệnh, nhiều dữ liệu/tải
HGETALL very-big-hash          # trả toàn bộ hash
SMEMBERS very-big-set         # trả toàn bộ set
DEL a-huge-collection         # có thể tốn thu hồi đồng bộ
FLUSHDB / FLUSHALL            # xóa quá rộng, không dành cho chẩn đoán
~~~

Các lệnh có công dụng trong bối cảnh phù hợp, nhưng **không dùng làm bước đầu để điều tra sự cố trên Redis production**.

## 22. Ma trận kiểm thử và thí nghiệm

| Ca | Dàn dựng | Điều cần chứng minh |
| --- | --- | --- |
| Hot key đọc nhiều | Một key nhận phần lớn GET | Per-shard QPS/bytes/p99 tăng; tìm được key family |
| Big key ít đọc | Một String lớn nhưng QPS thấp | MEMORY USAGE/STRLEN phát hiện, không gắn nhãn hot |
| Hash nhiều fields | HSET nhiều field, một key | HLEN/cardinality và bytes; không dùng HGETALL không giới hạn |
| Slot hash tag sai | Nhiều key cùng `{all}` | Hot slot được phát hiện dù count slots cân bằng |
| QPS skew vs memory skew | Primary nóng ít bytes | Không chẩn đoán thành fragmentation |
| Fragmentation after delete | UNLINK nhiều big values trong test | used_memory giảm, RSS có thể giảm chậm |
| Huge ratio, small bytes | Used=20MiB, RSS=50MiB | Không báo sự cố chỉ theo ratio |
| Redis replica read | Replica lag nguồn/version | Không phục vụ stale quyền/requiredMinVersion |
| Redis Cluster reshard | Chuyển slot giữa hai primary | Client MOVED/ASK; đo bytes/ops và p99 |
| Hot key slot migration | Chuyển slot chứa một hot key | Chỉ chuyển bottleneck, không chia key |
| Caffeine L1 hot key | Tăng L1 hit cho key công khai | Redis GET/s giảm; heap/GC được đo |
| Caffeine invalidation | Writer commit, L1 ở nhiều JVM | Bản cũ không sống quá SLO |
| Big JSON compression | Raw vs compressed value | So size/CPU/p99; không chỉ ratio |
| Split big collection | All-in-one → page keys | Value nhỏ; invalidation category/count đúng |
| Mass TTL expiry | Key nóng hết hạn đồng thời | Single-flight/bulkhead bảo vệ DB |
| Redis outage | L2 không trả lời | Source concurrency limit và timeout |
| SCAN duplicate/batch rỗng | Cursor test trả duplicate, empty | Tool tiếp tục đúng cursor, không crash |
| SCAN Cluster | Key trên nhiều primaries | Mẫu bao phủ đúng node khi được phép |
| LFU diagnostics unavailable | Policy không LFU | Không dựa vào `OBJECT FREQ`/`--hotkeys` |
| MONITOR disabled | Môi trường prod có traffic | Công cụ vẫn tìm hot key bằng safe sampling |
| SourceVersion race | Loader v41 đến sau commit v42 | Version/generation fencing chặn stale fill |
| Negative cache vs timeout | Source trả 0 rows hoặc timeout | Không cache timeout thành NOT_FOUND |
| Executor/GC stress | L1 reload nhiều big DTO | JVM heap, GC, p99 trong budget |
| Rollback schema | New namespace v4 gặp lỗi | Reader có đường rollback nhất quán |

### 22.1. Thí nghiệm có barrier để bắt stale fill

~~~text
T0: Source primary course K = v41.
T1: Loader A bắt đầu đọc replica v41 rồi dừng trước cache SET.
T2: Writer commit primary v42, invalidate Redis/L1 hoặc tăng generation.
T3: Loader B đọc nguồn đủ mới v42 và publish v42.
T4: Cho A hoàn tất chậm.
ASSERT:
    - Không trả/publish v41 cho request cần minVersion=42.
    - TTL/hardExpiresAt không bị reset vì value cũ đến muộn.
    - Các JVM L1 không phục vụ quyền sai ngoài consistency policy.
    - Redis/DB QPS và API p99 không vượt ngân sách.
~~~

Test này chứng minh **tính đúng đắn khi thay representation và routing**, không chỉ đo hit ratio. Dùng môi trường tích hợp/các cổng phối hợp giả lập thay vì cố tình gây sự cố trên production.

## 23. Bài tập tình huống: một Redis Cluster có ba vấn đề cùng lúc

Một nền tảng học trực tuyến dùng:

- Redis Cluster bốn primary; mỗi primary giữ **4.096 hash slots**.
- 8 JVM Spring Boot, mỗi JVM có Caffeine L1; Redis làm L2.
- 8 triệu cache keys trên toàn cluster, nguồn PostgreSQL primary + read replica.
- Tổng traffic 80.000 Redis ops/s, phân theo primary: **A=45.000**, B=14.000, C=11.000, D=10.000.
- Trước khi bổ sung L1 cho key này, API nhận **25.000 GET/s** tới `course-public:v3:tenant=17:locale=vi:id=735`, các lượt đọc đều tới primary A; value trung bình **1 KiB**.
- C có `category-index:{all-users}:all-courses` là Set rất lớn; các key khác cũng dùng hash tag `{all-users}`.
- B vừa xóa một lượng key lớn; `used_memory` từ 4 GiB giảm còn 2 GiB, RSS chỉ giảm từ 5 GiB về 3,6 GiB.
- Một đợt refresh trước đó làm vài nghìn key hết TTL gần nhau; DB QPS tăng sau đó.
- Read replica đôi khi chậm commit watermark khoảng 2 giây; một số API cần read-your-writes.

Nhóm đề xuất “chữa mọi vấn đề” bằng:

1. Reshard ngẫu nhiên các slot để mọi primary có cùng số slot.
2. Bật `MONITOR` liên tục trên tất cả node để thống kê key.
3. Dùng `HGETALL`/`SMEMBERS` để kéo mọi collection nghi vấn về admin tool.
4. Chạy `MEMORY PURGE` liên tục ở B đến khi RSS bằng used_memory.
5. Xóa hot key và big key ngay để Redis nhẹ hơn.
6. Dùng read replica cho mọi request, kể cả quyền truy cập cần mới nhất.

**Câu hỏi:**

1. Tính `QPS_skew` khi bốn primary có 45k/14k/11k/10k ops/s.
2. Với 25.000 GET/s × 1 KiB, ước lượng payload traffic/s của hot key và nêu giới hạn của phép tính.
3. Vì sao mỗi primary có 4.096 slot vẫn không cân bằng CPU/bytes?
4. Phân biệt vấn đề ở A, C và B. Có thể gọi cả ba là “fragmentation” không?
5. Lệnh nào kiểm tra cardinality/bytes của một Set lớn mà không trả toàn bộ members?
6. Vì sao tag `{all-users}` nguy hiểm và đổi key layout cần xét invalidation gì?
7. Vì sao chuyển slot chứa một hot key không làm QPS của key phân tán?
8. Nếu L1 hit 96% cho key đó, Redis GET/s còn lại khoảng bao nhiêu?
9. Tại sao tỉ lệ RSS/used_memory của B không đủ lý do chạy MEMORY PURGE vô hạn?
10. Nếu xóa key nóng khi nguồn mất 80 ms, có thể có khoảng bao nhiêu request tới trong cửa sổ miss?
11. Đề xuất quy trình điều tra có scope, sampling, rate limit, SLO và kill switch.
12. Đề xuất ít nhất tám metric và sáu ca test trước khi rollout thay đổi.

### 23.1. Gợi ý lời giải

**1.** Mean QPS = `(45.000+14.000+11.000+10.000)/4 = 20.000`. Skew = `45.000/20.000 = 2,25`.

**2.** `25.000 KiB/s ≈ 24,4 MiB/s` payload, chưa tính protocol, TLS, value size variation, hot key write, output response hoặc extra round trips.

**3.** Slot count chỉ cân bằng ownership logic; một key nóng hay nhiều key lớn có thể tập trung ở một slot/primary. QPS/bytes cần đo độc lập.

**4.** A là hot key/traffic skew; C có big key và hash tag tạo hot slot; B có `RSS/used_memory = 3,6/2 = 1,8`, cần xem allocator fragmentation, RSS overhead, peak và lazy-free. Không gọi cả ba là memory fragmentation.

**5.** Dùng `TYPE`, `SCARD` và `MEMORY USAGE` cho key; dùng `SSCAN` nếu cần inspect một phần members có budget. Không dùng `SMEMBERS` cho Set cực lớn chỉ để “đo”.

**6.** Mọi key có cùng hash tag thuộc một slot; thay tag có thể phân phối tốt hơn nhưng phải version key, migration/TTL và dependency invalidation theo tenant/permission/query/page.

**7.** Một slot đổi owner thì key vẫn gắn một owner logic; bottleneck có thể chỉ chuyển node.

**8.** Vì tình huống cho 25.000 GET/s ở tầng ứng dụng **trước khi bổ sung L1**, nếu L1 hit 96% thì Redis GET ≈ `25.000 × (1-0,96) = 1.000/s`. Nếu một số liệu 25.000/s được thu **sau L1 ở Redis**, không được áp phép giảm này lần nữa; luôn xác định tầng của metric.

**9.** Ratio 1,8 không cho biết nguyên nhân nằm ở allocator hay RSS ngoài allocator, cũng không nói có thể thu hồi được bao nhiêu bytes; MEMORY PURGE phụ thuộc allocator, có chi phí và không sửa nguyên nhân gốc.

**10.** `25.000 × 0,08 ≈ 2.000 request` trong cửa sổ miss theo arrival rate giả định. Không mặc định là 2.000 DB queries nếu có coalescing và Redis/L1 hits.

**11.** Bắt đầu bằng dashboard per-primary; lấy mẫu app/proxy top-K, SCAN per-node giới hạn để tìm big key, xác minh source version, canary một cache namespace, theo dõi CPU/RSS/p99/DB QPS; có approval và kill switch, tránh MONITOR full-time.

**12.** Metric: per-primary ops/s, bytes in/out, CPU, command p99, used_memory, RSS, allocator frag ratios, lazyfree pending, evictions, L1/L2 hit, source QPS, invalidation lag, stale-fill rejects. Test: hot read, big Set, LFU unavailable, SCAN duplicate, Caffeine L1, cluster reshard, redis outage, replica lag, version race và allocator cleanup.

## 24. Checklist trước khi xử lý mất cân bằng Redis

~~~text
Đang gặp hot key, big key, shard skew hay allocator fragmentation?
Có đo QPS/bytes/CPU/memory/p95/p99 cho từng Redis primary chưa?
Slot count và key count có bị nhầm với bytes/QPS thực không?
Hot key được xác nhận từ app/proxy sampling hay chỉ phỏng đoán?
Đã tách hot read, hot write, hot miss và hot slot chưa?
Metric per-key có được lấy mẫu, tránh cardinality và lộ thông tin không?
OBJECT FREQ/--hotkeys có yêu cầu LFU policy mà cluster chưa bật không?
SLOWLOG có được hiểu là thời gian server, không phải mọi GET nóng không?
Có tránh MONITOR kéo dài trên production và KEYS * không?
Đã kiểm tra type, STRLEN/HLEN/SCARD/ZCARD/XLEN cho big key chưa?
MEMORY USAGE có dùng sampling vừa phải, không quét SAMPLES 0 tràn lan?
Có tránh HGETALL/SMEMBERS/LRANGE full data chỉ để đo không?
Redis Cluster SCAN có bao phủ từng primary và cursor riêng chưa?
Hash tags có tạo hot slot ngoài ý muốn không?
Lệch số slot có phải thật là nguyên nhân skew hay do một hot key?
RSS/used_memory có được phân rã qua allocator_frag/rss_overhead không?
Used_memory và RSS có được xem theo bytes tuyệt đối và trend không?
Lazyfree pending và peak/persistence/fork có được đối chiếu không?
Active defrag/MEMORY PURGE đã được benchmark và có approval chưa?
Container memory headroom có đủ khi RSS không giảm ngay không?
Caffeine L1 có hấp thụ hot read và còn đúng freshness SLO không?
Đổi big key thành pages/chunks có dependency invalidation chuẩn chưa?
Compression có được đo cùng CPU/GC/p99 thay vì chỉ ratio không?
Reshard có đo slot bytes/QPS, bandwidth và client MOVED/ASK không?
Có tránh kỳ vọng slot migration chia được một hot key đơn lẻ không?
Redis replica reads có đáp ứng sourceVersion/read-your-writes không?
TTL/generation có được giữ đúng khi đổi key layout hoặc prewarm không?
Xóa hot/big key có tạo source miss storm; đã có single-flight/bulkhead chưa?
Đã kiểm thử stale fill sau DB commit và Caffeine L1 invalidation chưa?
Có dry-run, canary, rate budget, stop condition, rollback và audit chưa?
Đã đo hậu quả lên DB QPS, cache hit, JVM GC và API p99 chưa?
~~~

**Ghi nhớ:** **Hot key** là vấn đề cường độ truy cập, **big key** là vấn đề kích thước/chi phí thao tác, **shard skew** là vấn đề phân phối tải/dữ liệu và **memory fragmentation** là vấn đề bộ cấp phát/RSS. Chúng có thể cùng xuất hiện nhưng **không có cùng cách chữa**. Hãy bắt đầu bằng metric theo từng Redis primary, xác nhận key family bằng sampling có kiểm soát, tránh lệnh quét/đọc toàn bộ trên production, rồi chọn giải pháp đúng nguyên nhân: Caffeine L1, tối ưu key/layout/TTL, xử lý hot slot, bounded migration hay kiểm soát allocator. Mọi thay đổi phải giữ **cache key đúng phạm vi, invalidation đúng, sourceVersion đủ mới, DB trong ngân sách và p95/p99 đạt SLO**.
