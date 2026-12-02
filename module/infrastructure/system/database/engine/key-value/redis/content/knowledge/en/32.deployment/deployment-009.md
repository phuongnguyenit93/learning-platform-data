# Giới hạn tài nguyên, kế hoạch mở rộng và kiểm thử sức tải Redis

## 1. Bài toán triển khai: Redis nhanh đến đâu là đủ?

Một hệ thống bán hàng sử dụng Redis cho cache thông tin sản phẩm, Hash lưu phiên làm việc, Sorted Set xếp hạng, Set đánh dấu quyền truy cập và Stream chuyển sự kiện giữa các worker. Tải trung bình là 12.000 lệnh/giây, tăng lên 35.000 lệnh/giây trong khung giờ khuyến mãi. Khi dữ liệu còn ít, p99 của lệnh GET là 2 ms; sau vài tháng, p99 tăng lên 25 ms, thỉnh thoảng có lỗi ghi khi hệ thống vừa tạo RDB.

Không thể giải quyết tình huống này chỉ bằng việc tăng số CPU hoặc nâng `maxmemory`. Redis có nhiều giới hạn ảnh hưởng lẫn nhau: bộ nhớ dành cho dataset, buffer, copy-on-write; số lệnh CPU xử lý; băng thông mạng; tệp persistence; kết nối client; và cách phân bố key. Cần xác định **tài nguyên nào đang bão hòa**, **lượng tải phải đáp ứng trong tương lai** và **một phương án mở rộng đã đạt kiểm thử**.

Mục tiêu của bài học:

1. Nhận diện các giới hạn RAM, CPU, disk, network, file descriptor, connection và đặc điểm lệnh của Redis.
2. Ước lượng dung lượng theo số key, kích thước thực tế của String/Hash/Set/Sorted Set/Streams, TTL, tăng trưởng và bộ nhớ ngoài dataset.
3. Chọn giữa tối ưu key, tăng tài nguyên máy, read replica và Redis Cluster; hiểu chi phí nhất quán và vận hành của từng lựa chọn.
4. Thiết kế bài kiểm thử tải phản ánh phân bố lệnh, kích thước dữ liệu, concurrency, pipeline, persistence, failover và ứng dụng Java.
5. Đọc kết quả throughput, độ trễ p95/p99, error/eviction, replica lag để quyết định ngưỡng vận hành và điều kiện mở rộng.

Phạm vi là Redis Open Source ở chế độ standalone, Sentinel hoặc Cluster; khi dùng dịch vụ quản lý, giới hạn quota, cấu hình persistence và API mở rộng phải đối chiếu với nhà cung cấp. Các con số trong bài là **giả định minh họa**, không phải benchmark chính thức hoặc cấu hình mặc định phù hợp mọi môi trường.

## 2. Mô hình nút thắt tài nguyên

```mermaid
flowchart LR
    A[Ứng dụng Java, API, worker] -->|GET/SET/HGET/XADD...| B[Client connections]
    B --> C[Network + TLS + bộ đệm]
    C --> D[Redis xử lý lệnh]
    D --> E[Dataset trên RAM]
    D --> F[AOF và RDB]
    D --> G[Replication]
    G --> H[Replica]
    E --> I[Eviction, TTL, fragmentation]
    F --> J[Disk I/O + fork/COW]
    D --> K[Latency và throughput]
    C --> K
    I --> K
    J --> K
```

| Tài nguyên | Dấu hiệu giới hạn | Chỉ số cần đo | Phản ứng thường gặp |
| --- | --- | --- | --- |
| RAM | Tăng eviction, lỗi OOM của lệnh ghi, tiến trình bị OOMKilled | `used_memory`, `used_memory_rss`, `used_memory_peak`, `mem_not_counted_for_evict`, RSS/container limit | Giảm lượng dữ liệu, chỉnh TTL/policy, tăng RAM hoặc chia shard |
| CPU | Throughput không tăng khi thêm client, p99 cao khi chạy lệnh nặng | CPU của **từng process/core**, `INFO commandstats`, `SLOWLOG`, latency | Tối ưu lệnh và kiểu key; phân tải sang nhiều primary |
| Network | Băng thông đạt giới hạn, latency tăng cùng response lớn hoặc replication | Bytes/s vào/ra, network drops/retransmits, p99 từ client | Giảm payload, nén có cân nhắc, đặt client gần node, tăng băng thông |
| Disk/persistence | `fsync` chậm, AOF rewrite/RDB thất bại, hết disk | `INFO persistence`, disk throughput, latency, free space, fork/COW | Đổi thiết kế lưu bền, bổ sung disk và headroom, sắp lịch rewrite |
| Connection/FD | Không nhận thêm client, timeout, output buffer tăng | `connected_clients`, `rejected_connections`, `blocked_clients`, FD limit | Reuse/pool connection, đặt `maxclients` theo FD, xử lý slow consumers |
| Phân bố key | Một node/shard quá tải còn node khác rảnh; hot key gây nghẽn | CPU/node, slot/key traffic, top keys từ sampling, application metrics | Đổi cách phân vùng, phân tán hot key, cache cục bộ có kiểm soát |
| Hệ thống ngoài Redis | Ứng dụng chậm nhưng Redis xử lý nhanh | Client end-to-end latency, GC JVM, DNS, pool wait, network RTT | Tối ưu client/đường mạng trước khi tăng node Redis |

Một Redis instance chủ yếu thực thi lệnh trên luồng xử lý chính; phiên bản hiện đại có thể dùng các luồng phục vụ I/O hoặc công việc nền, nhưng **tăng số lõi của cùng một instance không làm một lệnh hoặc một hot key tự động chạy song song trên nhiều lõi**. Lệnh có độ phức tạp O(N), Lua script chạy lâu, response rất lớn hoặc thao tác trên key có kích thước bất thường vẫn có thể làm các client khác phải chờ.

## 3. Thu thập đường cơ sở trước khi thiết kế giới hạn

Trong môi trường kiểm thử hoặc trên hệ thống đang được phép quan sát, lấy số liệu trong cả ngày thường, giờ cao điểm và các thời điểm có `BGSAVE`, AOF rewrite, replica resync. Lệnh chỉ đọc:

```bash
# Thay host/port/ACL và kênh xác thực phù hợp môi trường.
redis-cli -h 127.0.0.1 -p 6379 INFO server
redis-cli -h 127.0.0.1 -p 6379 INFO memory
redis-cli -h 127.0.0.1 -p 6379 MEMORY STATS
redis-cli -h 127.0.0.1 -p 6379 INFO stats
redis-cli -h 127.0.0.1 -p 6379 INFO commandstats
redis-cli -h 127.0.0.1 -p 6379 INFO clients
redis-cli -h 127.0.0.1 -p 6379 INFO persistence
redis-cli -h 127.0.0.1 -p 6379 INFO replication
redis-cli -h 127.0.0.1 -p 6379 INFO keyspace
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET maxmemory
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET maxmemory-policy
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET maxclients
```

Với Redis Cluster, thu thập **trên từng primary và replica**, kèm `CLUSTER INFO`, `CLUSTER NODES` (hoặc API topology do nhà cung cấp cho phép). `INFO` của một node không đại diện toàn cluster. Thu thập các bộ đếm theo chu kỳ và tính tốc độ bằng chênh lệch giá trị chia cho số giây đo; chẳng hạn:

\[
QPS_{\text{thuc\ te}} \approx
\frac{\Delta\text{total\_commands\_processed}}{\Delta t}
\]

Tương tự, `total_net_input_bytes` và `total_net_output_bytes` cho phép ước lượng lưu lượng mạng. `instantaneous_ops_per_sec` hữu ích để quan sát nhanh nhưng là chỉ báo tức thời, không thay thế phân vị tải hoặc dữ liệu được lưu theo thời gian. **Một số metric chỉ tồn tại ở phiên bản hoặc cấu hình tương ứng**; nếu thiếu, ghi nhận thay vì tự điền bằng 0.

Cần lập thêm bảng từ ứng dụng: số request/giây theo API, số lệnh Redis/request, tỉ lệ GET/HGET/ZRANGE/XADD/SET, kích thước key/value, tỉ lệ cache hit, TTL, số kết nối, thời gian chờ pool, p50/p95/p99 end-to-end, số lỗi timeout và retry. **Retry** có thể nhân tải thực lên Redis: 20.000 request/giây với trung bình 1,5 lệnh Redis/request là 30.000 ops/giây, chưa kể retry hoặc Stream consumer.

## 4. Quy hoạch bộ nhớ: `maxmemory` không phải giới hạn RSS

### 4.1. Nhiều lớp sử dụng RAM

Các khái niệm thường bị nhầm:

- `used_memory`: bộ nhớ Redis cấp phát thông qua allocator cho cấu trúc dữ liệu và phần nội bộ; không bằng toàn bộ bộ nhớ vật lý tiến trình đang chiếm.
- `used_memory_dataset`: ước lượng phần bộ nhớ dataset, giúp theo dõi phần tăng trưởng thực tế ngoài overhead cố định.
- `used_memory_rss`: resident set size được hệ điều hành báo; có thể lớn hơn `used_memory` do fragmentation, allocator và vùng nhớ liên quan.
- `mem_not_counted_for_evict`: bộ nhớ Redis loại khỏi phép so ngưỡng eviction, đặc biệt các buffer liên quan persistence/replication; nó **vẫn tiêu thụ RAM thực**.
- `maxmemory`: ngưỡng Redis dùng để kích hoạt cơ chế xử lý vượt bộ nhớ theo policy; **không phải một chốt chặn cứng của cgroup/RSS**, và không bao phủ mọi bộ nhớ tăng thêm khi fork hay đẩy dữ liệu qua mạng.
- **Copy-on-write (COW)**: lúc `BGSAVE` hoặc rewrite tạo tiến trình con, các trang nhớ ban đầu được chia sẻ; nếu tiến trình chính tiếp tục ghi, những trang bị thay đổi có thể được sao chép làm tăng RAM đỉnh. Mức tăng phụ thuộc mẫu ghi và thời lượng fork/rewrite.
- Buffer của client, replication, AOF, networking, allocator, module, hệ điều hành và JVM của ứng dụng ở máy khác là các khoản cần tính riêng khi lập ngân sách.

`mem_fragmentation_ratio` là tín hiệu tham khảo, không đủ để kết luận thất thoát bộ nhớ khi dataset còn nhỏ. Xem thêm `allocator_frag_ratio`, `allocator_rss_ratio`, `rss_overhead_ratio` (nếu phiên bản cung cấp), và kiểm tra bộ nhớ ở cấp OS/container.

### 4.2. Chọn eviction policy dựa vào ý nghĩa dữ liệu

| Policy | Hành vi khi đạt giới hạn | Phù hợp khi |
| --- | --- | --- |
| `noeviction` | Lệnh cần cấp phát thêm bộ nhớ có thể trả lỗi, trong khi nhiều lệnh đọc vẫn phục vụ | Dữ liệu không được phép tự mất bởi eviction; ứng dụng phải xử lý lỗi và có kế hoạch capacity |
| `allkeys-lru`, `allkeys-lfu` | Có thể loại key bất kỳ theo heuristic recency/frequency gần đúng | Cache có thể tái tạo và chấp nhận cache miss |
| `allkeys-random` | Loại key ngẫu nhiên | Workload đặc thù không hưởng lợi đáng kể từ LRU/LFU |
| `volatile-lru`, `volatile-lfu`, `volatile-ttl`, `volatile-random` | Chỉ chọn trong các key có expiry | Muốn giữ key không TTL, nhưng phải chấp nhận lỗi ghi nếu không còn key phù hợp để evict |

Ví dụ cấu hình **chỉ dành cho một instance cache có thể tái tạo**, với RAM của container lớn hơn đáng kể ngân sách Redis:

```conf
# redis.conf — giá trị minh họa, phải xác nhận qua bài load test
maxmemory 3gb
maxmemory-policy allkeys-lfu
maxclients 5000
appendonly yes
appendfsync everysec
```

Ví dụ giới hạn container trên Kubernetes (trích phần `resources` của một container, không phải manifest hoàn chỉnh):

```yaml
resources:
  requests:
    cpu: "2"
    memory: "6Gi"
  limits:
    cpu: "4"
    memory: "8Gi"
```

`3gb` trong `redis.conf`, mức RSS thực và `8Gi` giới hạn container là các đại lượng khác nhau. Cần đo peak COW, allocator, replication buffers và chi phí chạy AOF/RDB trước khi triển khai. Giới hạn CPU có thể gây throttling, còn `maxclients 5000` vẫn phụ thuộc file descriptor limit của tiến trình/hệ điều hành.

**Không dùng chính sách cache để quản lý dữ liệu nghiệp vụ không thể tái tạo**. Nếu Stream đại diện sự kiện duy nhất hoặc Sorted Set lưu kết quả chưa có nguồn bù, việc dùng `allkeys-lru` có thể làm mất dữ liệu hợp lệ. Tách workload có cách quản lý mất dữ liệu khác nhau sang các instance/cluster phù hợp thường giúp bảo đảm chính sách rõ hơn.

TTL làm giảm dữ liệu tích tụ, nhưng hàng triệu key hết hạn cùng một giây có thể tạo tải CPU hoặc cache stampede ở lớp ứng dụng. Với cache, cân nhắc thêm jitter hợp lý vào TTL, giới hạn kích thước bộ sưu tập và cơ chế làm mới có điều tiết; việc này không được làm sai điều kiện hết hạn bắt buộc của nghiệp vụ.

### 4.3. Ví dụ tính dung lượng RAM

Giả sử một hệ thống dự kiến có:

- 4.000.000 key hoạt động; **đo trên dữ liệu đại diện** được mức trung bình 420 byte/key qua mẫu `MEMORY USAGE` cho cả key và value.
- Tăng 25% số key trong kỳ kế hoạch.
- Ngân sách overhead bổ sung 35% cho các cấu trúc toàn cục, sai số lấy mẫu và chi phí tăng trưởng (đây là **giả định cần đo lại**, không phải một hệ số Redis cố định).
- Dự phòng 0,4 GB buffer, 1,2 GB COW khi tải ghi cao và 0,7 GB fragmentation/phần khác.

\[
\begin{aligned}
M_{\text{mau}} &= 4{,}000{,}000 \times 420\ \mathrm{B}
=1.68\ \mathrm{GB}\\
M_{\text{tang truong}}&=1.68\times1.25=2.10\ \mathrm{GB}\\
M_{\text{du kien co overhead}}&=2.10\times1.35=2.835\ \mathrm{GB}\\
M_{\text{tong truoc headroom}}&=2.835+0.4+1.2+0.7=5.135\ \mathrm{GB}
\end{aligned}
\]

Nếu đặt mục tiêu không dùng quá 75% giới hạn RAM trong kịch bản đỉnh dự tính:

\[
M_{\text{han muc}}\ \ge\frac{5.135}{0.75}\approx6.85\ \mathrm{GB}.
\]

Một giới hạn RAM khoảng 8 GiB có thể là **điểm bắt đầu để thử nghiệm**, còn `maxmemory` phải thấp hơn đáng kể giới hạn RSS/container để dành chỗ cho buffer, COW và các khoản ngoài ngưỡng. Không thể lấy thẳng kết quả 6,85 GB làm giá trị `maxmemory`. Kích thước RSS khi `BGSAVE`, việc nhân bản dữ liệu ở replica và đặc điểm allocator cần được đo trong bài kiểm thử thực.

Khi dùng Kubernetes, thiết lập `resources.requests.memory` và `resources.limits.memory` dựa trên dữ liệu đo, và kiểm tra sự kiện OOMKilled. Container bị kernel OOM kill có thể xảy ra **trước khi** cơ chế eviction bảo vệ được mọi loại bộ nhớ phụ trợ.

## 5. Giảm chi phí trên mỗi key trước khi thêm máy

### Đo đúng dữ liệu thật

Sử dụng `MEMORY USAGE` với key mẫu ở các nhóm độ lớn và định dạng:

```bash
redis-cli -p 6379 MEMORY USAGE product:123
redis-cli -p 6379 MEMORY USAGE session:123 SAMPLES 5
redis-cli -p 6379 TYPE session:123
redis-cli -p 6379 TTL session:123
redis-cli -p 6379 INFO keyspace
```

`MEMORY USAGE` của cấu trúc lồng nhau có thể dùng sampling nên chưa chắc phản ánh mọi phần tử; cần lấy mẫu theo phân phối thực tế: key nhỏ/lớn, TTL ngắn/dài, các bảng Hash có số field khác nhau, Set/ZSet lớn, Stream dài. Không quét toàn bộ bằng `KEYS *` trên production để đo kích thước. Dùng sampling hoặc `SCAN` với tốc độ giới hạn khi cần khảo sát; ngay cả `SCAN` cũng tốn CPU nếu quét quá thường xuyên.

### Thiết kế cấu trúc phù hợp

| Workload | Cấu trúc và kiểm soát | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Cache đối tượng nhỏ | String hoặc Hash, giới hạn TTL, dùng `MGET`/pipeline hợp lý | Key quá nhiều gây overhead; value lớn tăng network |
| Session người dùng | Hash, thời hạn truy cập rõ ràng và chính sách gia hạn | Session giữ mãi, vượt RAM dự tính |
| Danh sách thành viên/đánh dấu | Set hoặc Bitmap nếu mô hình dữ liệu phù hợp | Set tăng không giới hạn, lệnh `SMEMBERS` trả hàng triệu phần tử |
| Ranking | Sorted Set, chỉ truy vấn cửa sổ cần thiết; chủ động cắt bớt khi nghiệp vụ cho phép | `ZRANGE` quá rộng, chi phí ghi và trả dữ liệu |
| Stream | `XADD ... MAXLEN ~` hoặc giới hạn retention có tính đến consumer và độ tin cậy | Stream/pending entries tích lũy vô hạn, cắt sự kiện trước khi được tiêu thụ |
| Key chứa dữ liệu lớn | Chia nhỏ theo miền nghiệp vụ; `UNLINK` để giải phóng bất đồng bộ khi thích hợp | `DEL` trên key cực lớn hoặc thao tác O(N) làm tăng độ trễ |

Việc sử dụng mã hóa tiết kiệm bộ nhớ như listpack phụ thuộc kích cỡ và cấu hình Redis; Hash nhỏ và Hash có hàng triệu field có overhead rất khác nhau. Cần thử với dữ liệu thật, không chỉ chọn loại dữ liệu theo tên. Với hot key có số lần đọc cực lớn, một instance vẫn có thể thành nút thắt dù tổng RAM thấp. Có thể áp dụng cache tại client, phân lớp cache, hoặc phân tán đọc bằng các bản sao có chính sách nhất quán phù hợp.

## 6. Giới hạn CPU, độ trễ và chi phí lệnh

**Số lệnh/giây (ops/s) không đồng nghĩa số giao dịch/giây.** Một endpoint API có thể chạy 8 lệnh Redis, một `EVAL` có thể bao gồm nhiều thao tác, và một lần `HGETALL` có thể tạo response lớn hơn hàng nghìn lần so với `GET`.

Các nhóm cần thận trọng:

- Lệnh đọc toàn bộ collection lớn (`KEYS`, `HGETALL`, `SMEMBERS`, `LRANGE` phạm vi lớn, `ZRANGE` phạm vi lớn) có thể chặn luồng xử lý và tiêu tốn băng thông. Chọn truy vấn giới hạn, phân trang hoặc thiết kế chỉ số lại.
- Lua script và Redis Functions có tính nguyên tử ở cấp Redis, nhưng logic chạy lâu khiến các lệnh khác phải chờ; không chạy duyệt toàn bộ keyspace trong script phục vụ đường nóng.
- Pipelining giảm số vòng RTT giữa client và server, cải thiện throughput; pipeline quá sâu làm tăng bộ đệm, độ trễ chờ và khả năng tăng tải đột ngột. So sánh ít nhất `P=1` với độ sâu pipeline ứng dụng thực dùng.
- Lệnh ghi ở mức cao làm tăng dirty pages khi fork, tác động COW và I/O persistence, có thể làm p99 cao dù CPU chưa bão hòa.
- CPU quota/throttling trong container có thể tạo đỉnh độ trễ dù trung bình CPU của host còn rảnh. Đo CPU throttling và giới hạn tiến trình thực tế, không chỉ số lõi quảng cáo.

Chẩn đoán:

```bash
redis-cli -p 6379 INFO commandstats
redis-cli -p 6379 SLOWLOG GET 20
redis-cli -p 6379 LATENCY DOCTOR
redis-cli -p 6379 INFO cpu
```

`SLOWLOG` theo thời gian **thực thi lệnh ở server**, thường không tính chi phí truyền dữ liệu và thời gian chờ ngoài Redis; `LATENCY DOCTOR` hữu ích khi cơ chế latency monitor đã được bật và có dữ liệu. Khi thấy p99 ở ứng dụng cao mà slowlog trống, phải kiểm tra đường mạng, client pool, retry, JVM GC và buffer thay vì vội kết luận không có sự cố.

## 7. Kết nối, mạng, persistence và replication

### 7.1. Connection và file descriptor

`maxclients` giới hạn số client kết nối nhưng có thể bị giới hạn thực tế bởi `ulimit -n`, cấu hình hệ điều hành và file descriptor Redis cần cho hoạt động nội bộ. Kết nối mở/đóng theo từng HTTP request gây chi phí xác thực/TLS và tạo nhiều socket ngắn sống; ứng dụng Java nên **tái sử dụng client/connection phù hợp thư viện**, kiểm soát timeout và giới hạn hàng đợi.

Client chậm nhận kết quả có thể làm output buffer tăng; Pub/Sub subscriber, consumer đọc response lớn và replica có kiểu buffer đặc thù. Theo dõi `connected_clients`, `blocked_clients`, `rejected_connections` và các client có output buffer lớn bằng công cụ phù hợp; không tăng `maxclients` vô hạn khi RAM hoặc FD không đủ. Với blocking Stream operations như `XREADGROUP ... BLOCK`, phân biệt kết nối blocking hợp lệ và hiện tượng nghẽn không mong muốn.

### 7.2. Network là phần của capacity

Một hệ thống gửi 30.000 lệnh/giây, trong đó 85% là GET với payload trả về 512 byte, có dữ liệu trả về **ít nhất**:

\[
30{,}000\times 0.85\times512\approx13.1\ \mathrm{MB/s}
\]

Chưa tính protocol RESP, key, TCP/TLS, các lệnh khác và lưu lượng replica. Nếu ứng dụng đặt khác vùng (region), RTT có thể chi phối p99 ngay cả khi Redis có khả năng thực thi lệnh rất nhanh. Đo packet loss, băng thông nội bộ, RTT, tỷ lệ retransmit, TLS cost, traffic replication và traffic backup cùng lúc.

### 7.3. Disk và quy trình lưu bền

RDB và AOF có thể dùng chung RAM nhưng tạo chi phí I/O và COW rất khác nhau. `appendfsync always` tăng yêu cầu đồng bộ đĩa; `everysec` thường là thỏa hiệp về độ trễ/durability; `no` để hệ điều hành quyết định thời điểm flush. Chọn theo mục tiêu mất dữ liệu chấp nhận được, không chỉ theo điểm throughput của benchmark.

Khi `BGSAVE`, AOF rewrite hoặc replication full sync diễn ra, disk cần chỗ cho các tệp tạm và dataset; nếu chỉ đủ chỗ chứa tệp cuối cùng thì vẫn có thể thất bại. Mở rộng bộ nhớ còn kéo theo thời gian fork, thời gian truyền full resync, thời gian tải backup và thời gian restore. Bài kiểm thử phải đo **peak disk usage**, `latest_fork_usec`, các trạng thái `rdb_*`/`aof_*` và độ trễ ghi khi persistence hoạt động.

### 7.4. Replication không làm tăng write capacity của primary

Replica có thể phục vụ một phần đọc nếu ứng dụng chấp nhận dữ liệu trễ, nhưng primary vẫn nhận và truyền mọi thay đổi xuống replica. Mỗi replica tiêu thụ RAM, network và CPU; trong initial sync có thể tạo thêm chi phí lớn. Tăng replica không chia sẻ lưu lượng **ghi** của cùng một key. Phải quan sát replica lag, full resync và failover, đồng thời giải thích cho ứng dụng các trường hợp đọc ngay sau ghi có thể thấy dữ liệu cũ.

## 8. Quyết định mở rộng: sửa workload, tăng cấu hình hay chia shard?

| Cách mở rộng | Giải quyết tốt | Điều kiện và giới hạn |
| --- | --- | --- |
| Giảm dữ liệu/TTL, gọn key, chia collection lớn, sửa lệnh | RAM, CPU, response lớn, hot key | Cần hiểu nghiệp vụ và giữ đúng semantics |
| Tăng RAM và tài nguyên của node (*scale up*) | Dataset lớn, memory pressure, disk/IOPS | RAM tăng không tự động giải quyết một command thread quá tải |
| Tăng read replica | Nhiều truy vấn đọc; có thể phân tải đọc | Chấp nhận replication lag, bổ sung RAM, replication traffic, failover |
| Thêm Redis primary/shard (*scale out*) | Tổng dataset, throughput ghi phân tán qua nhiều key | Cần Redis Cluster hoặc sharding ở ứng dụng; giới hạn multi-key, cân bằng hash slots, overhead vận hành |
| Cache ở ứng dụng/near-cache, phân tán hot key | Read hotspot rất lớn | Cần invalidation, TTL, chính sách chấp nhận stale data |
| Tách workload thành nhiều Redis deployment | Cache, session, Stream có SLO và policy khác nhau | Thêm chi phí quản lý, monitoring, backup và deployment |

### Redis Cluster hoạt động thế nào khi thêm node?

Cluster phân chia key vào **16.384 hash slot**; mỗi primary sở hữu một tập slot. Thêm primary tạo năng lực xử lý và RAM mới **sau khi** phân phối lại slot/dữ liệu. Khi resharding, dữ liệu di chuyển gây tải CPU, network và có thể làm tăng latency; cần đo trong điều kiện có traffic thật.

```mermaid
flowchart LR
    A[Trước: Primary A 50% slot] --> C[Chuyển một phần slot]
    B[Trước: Primary B 50% slot] --> C
    C --> D[Sau: A 33% slot]
    C --> E[Sau: B 33% slot]
    C --> F[Sau: C 34% slot]
```

Số phần trăm là minh họa; phân phối tài nguyên hiệu quả phụ thuộc cả **số key, kích cỡ và độ nóng**, không chỉ số slot. Một slot chứa hot key có thể vẫn quá tải dù chuyển nhiều slot khác.

Trong Redis Cluster, lệnh nhiều key/transaction/Lua liên quan nhiều key thường phải dùng key cùng slot. Hash tag giúp đặt các key cần thao tác chung vào một slot, ví dụ `cart:{u42}:items` và `cart:{u42}:total`. Tuy nhiên, dùng **một** hash tag cho toàn bộ hệ thống (ví dụ `{global}`) dồn tất cả lên một primary, vô hiệu hóa mục tiêu sharding. Chọn tag theo miền nhất quán nhỏ cần thiết, như user/order, rồi kiểm tra độ lệch phân phối.

Khi có HA, mỗi primary thường có replica; tăng từ ba primary lên sáu primary (mỗi primary một replica) có thể phải cấp **12 Redis process**. Dung lượng dataset logic chỉ được chia giữa sáu primary, trong khi tổng RAM dành cho các bản replica và replication cũng tăng theo topology. Kế hoạch capacity cần tính theo **từng role** và cả cụm.

### Kế hoạch triển khai thay đổi an toàn

1. Chốt số liệu và điều kiện mở rộng: tải dự đoán, các ngưỡng đạt SLO và tài nguyên đã tiệm cận giới hạn.
2. Chọn phương án ưu tiên tối ưu workload, tăng dung lượng node hoặc thêm shard/replica theo nút thắt đã xác minh.
3. Tạo môi trường tương đương, phục hồi dataset đại diện và chạy load test đủ nóng; tránh so sánh một hệ thống rỗng với hệ thống production nhiều tháng dữ liệu.
4. Đối với Cluster, xác nhận các thư viện Redis client (kể cả Java Lettuce/Jedis) hỗ trợ redirect/topology và kiểm thử multi-key, `MOVED`, `ASK`, failover, resharding.
5. Chạy thử khi resharding và failover; theo dõi lag, p99, lỗi, tiến độ di chuyển slot, disk và bộ nhớ COW.
6. Chỉ mở traffic khi dữ liệu và routing ổn định; triển khai theo đợt, có mốc quan sát và phương án quay lui đã diễn tập.

## 9. Dự báo capacity: từ lưu lượng nghiệp vụ đến mục tiêu đo được

Giả sử thống kê ba tháng gần đây cho thấy cao điểm 30.000 lệnh Redis/giây; 85% đọc, 15% ghi. Tháng tới dự kiến tải cao điểm tăng 50%, tức:

\[
Q_{\text{peak}}=30{,}000\times1.5=45{,}000\ \text{ops/s}.
\]

Đội vận hành quyết định không đặt tải dự báo vượt quá 70% **throughput bền vững đã kiểm chứng tại SLO** (headroom cho biến động). Vậy sức tải cần chứng minh:

\[
Q_{\text{required}}\ge\frac{45{,}000}{0.7}
\approx64{,}300\ \text{ops/s}.
\]

Đây là yêu cầu kiểm thử, **không phải** lời khẳng định một node bất kỳ có thể xử lý 64.300 ops/giây. Đổi từ request API sang Redis ops cần tính đủ các lệnh, pipeline, retry, background worker và thao tác bảo trì. Nếu dữ liệu tăng 25%/quý, ngoài QPS còn phải dự báo RAM và thời gian full sync/restore theo quý.

Ví dụ bảng ngưỡng chấp nhận (toàn bộ giá trị là minh họa; thực tế chọn theo SLO sản phẩm):

| Hạng mục | Mục tiêu ví dụ |
| --- | --- |
| Tải đỉnh dự báo | 45.000 ops/s; 85% đọc, 15% ghi |
| Capacity cần chứng minh | Ít nhất 64.300 ops/s tại cùng phân phối workload |
| Độ trễ từ ứng dụng | GET p99 ≤ 10 ms; ghi p99 ≤ 20 ms |
| Lỗi | Không có timeout lặp lại; error rate < 0,1% ngoài lỗi được chủ ý tạo trong fault test |
| Bộ nhớ | Không OOMKilled; headroom container ≥ 20% ở kịch bản kiểm thử đã định nghĩa |
| Cache | Eviction trong ngưỡng chính sách chấp nhận; với dữ liệu không được mất thì 0 eviction ngoài dự kiến |
| Persistence | `BGSAVE`/AOF rewrite hoàn tất; không tạo lỗi khi chạy đồng thời tải đỉnh |
| HA | Khi primary failover, dịch vụ phục hồi trong SLO và không vượt ngưỡng mất dữ liệu đã chấp nhận |

Tính headroom cho **mỗi primary**. Nếu tổng 64.300 ops/s chia cho ba primary thì trung bình khoảng 21.433 ops/s/node, nhưng thực tế một primary có thể nhận tới 40% traffic. Với hệ số lệch 1,2 so với trung bình, primary nóng nhất cần khả năng vượt `21.433 × 1,2 ≈ 25.720 ops/s` ở cùng SLO. Cách chính xác hơn là đo phân phối thực tế theo slot, key và endpoint; không dùng cân bằng trung bình làm giả thiết duy nhất.

## 10. Thiết kế kiểm thử sức tải phản ánh thực tế

### 10.1. Phân biệt các bài test

| Bài kiểm thử | Cách chạy | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Baseline** | Tải bình thường, cấu hình hiện tại, dataset đã warm | Hệ thống hiện tại ổn định ở mức nào? |
| **Load/step** | Tăng từng bậc 30% → 50% → 70% → 100% → 120% tải mục tiêu | Ở mức nào p99/error vượt SLO? |
| **Stress** | Tăng cho tới khi chạm nút thắt có kiểm soát | Nút thắt đầu tiên là gì, hệ thống thất bại ra sao? |
| **Spike** | Tăng tải đột ngột rồi trở về bình thường | Queue/retry, cache stampede, client pool phản ứng thế nào? |
| **Soak/endurance** | Giữ tải gần đỉnh nhiều giờ | Có memory leak, tăng fragmentation, AOF/disk, lag tích lũy không? |
| **Persistence under load** | `BGSAVE`, rewrite, full sync trong khi có ghi | Fork/COW, fsync và latency đỉnh biến đổi ra sao? |
| **Failover/reshard** | Ngắt primary có kiểm soát hoặc di chuyển slot trong lab | Client tự khôi phục, tỷ lệ lỗi và thời gian gián đoạn thế nào? |

Mỗi bài phải ghi bối cảnh: Redis version, OS/kernel, cấu hình, số CPU/RAM, cgroup limits, disk, network, topology primary/replica, TLS, ACL, persistence, policy, benchmark tool, tỷ lệ lệnh, kích thước dữ liệu, key cardinality, TTL, seed và ngày chạy. So sánh hai lần test chỉ có ý nghĩa khi các điều kiện liên quan có thể đối chiếu.

### 10.2. Dataset thử phải đủ lớn và đúng hình dạng

Dùng mẫu gần với production nhưng đã khử dữ liệu nhạy cảm: số key; phân bố giá trị từ vài byte tới vài KB; tỉ lệ cache hit/miss; TTL; số field trong Hash; số member/score trong Sorted Set; độ dài Stream; số consumer group/pending; các hot key chiếm phần lớn traffic; và tỷ lệ read/write thay đổi theo giờ.

Không chỉ gửi lệnh vào một key có sẵn. Thao tác `SET` liên tục trên một key không tạo tăng trưởng bộ nhớ thực tế; còn `GET` trên các key chưa tồn tại đo **miss** nhiều hơn **hit**. Nếu hệ thống cache cần hit rate 90%, phải nạp dữ liệu trước và lập trình bộ sinh tải tạo đúng tỷ lệ 90/10.

Đối với Java, nên kiểm thử từ service hoặc harness dùng đúng thư viện Lettuce/Jedis, cấu hình timeout, connection reuse, TLS, retry/backoff, serialization, async/pipeline và threads. Đo cả thời gian **chờ trước khi gửi lệnh** (pool/queue) lẫn round-trip Redis; JVM GC hoặc thread starvation có thể là điểm nghẽn riêng.

### 10.3. Đặt ngưỡng thoát và lưu dữ liệu

Trước khi chạy, thống nhất giới hạn dừng thử như OOMKilled, throughput sụp, error rate tăng kéo dài, mất dữ liệu hoặc disk đạt ngưỡng an toàn. Hạn chế tác động đến hệ thống dùng chung: môi trường thử riêng, workload đã được chuẩn bị và không chạy `FLUSHALL`, `CONFIG SET`, `DEBUG` hoặc `redis-benchmark` trực tiếp trên production thiếu kế hoạch và quyền phù hợp.

Lưu đồng thời metric client và server theo **cùng mốc thời gian** (UTC/NTP). Đường thời gian gồm tải đầu vào, throughput hoàn tất, p50/p95/p99, lỗi, retry, CPU/quota throttling, memory/RSS/COW, eviction, network, persistence, cluster state, replication lag và sự kiện backup/failover.

## 11. Thực hành `redis-benchmark` để tìm giới hạn ban đầu

`redis-benchmark` cài cùng hệ công cụ Redis, hữu ích để thử nhanh mức throughput của lệnh và ảnh hưởng của concurrency/pipelining. Lệnh dưới đây giả định **Redis thử nghiệm tại localhost:6380** và dữ liệu có thể thay đổi:

```bash
# Trường hợp 1: không pipeline, 50 kết nối, value 512 byte,
# chọn key ngẫu nhiên trong tập 1.000.000 key.
redis-benchmark -h 127.0.0.1 -p 6380 \
  -t set,get -n 1000000 -c 50 -P 1 -d 512 -r 1000000 --csv

# Trường hợp 2: cùng cấu hình nhưng pipeline 8 lệnh;
# so sánh throughput và các phân vị độ trễ.
redis-benchmark -h 127.0.0.1 -p 6380 \
  -t set,get -n 1000000 -c 50 -P 8 -d 512 -r 1000000 --csv
```

Tham số chính:

- `-n`: tổng số request **cho mỗi bài lệnh** được benchmark theo cách công cụ chạy; không phải số người dùng hay số API transaction.
- `-c`: số client connection mô phỏng.
- `-P`: độ sâu pipeline; `-P 8` tăng số lệnh đang chờ kết quả trên mỗi kết nối.
- `-d`: kích thước payload cho `SET`/`GET` của công cụ.
- `-r`: thay đổi ngẫu nhiên key trong một không gian key xác định; không tạo tỷ lệ hit/miss nghiệp vụ chuẩn.
- `--csv`: xuất kết quả dễ lưu để so sánh; cần giữ cả các phân vị và dữ liệu theo thời gian từ hệ giám sát.

Để đo `GET` có hit rate xác định, cần **preload** dataset rồi chạy harness có tỷ lệ hit/miss được kiểm soát. Nếu dùng `redis-benchmark -t set,get`, các pha SET và GET không tự chứng minh rằng tải 85% đọc/15% ghi đã được mô phỏng. Những kiểu lệnh như `HGET`, `ZADD`, `ZREVRANGE`, `XADD` và `XREADGROUP` nên mô phỏng bằng công cụ có script/harness phù hợp như `memtier_benchmark`, YCSB hoặc chương trình Java chuyên dụng.

Đo server trong khi benchmark:

```bash
redis-cli -p 6380 INFO stats
redis-cli -p 6380 INFO memory
redis-cli -p 6380 INFO clients
redis-cli -p 6380 INFO persistence
redis-cli -p 6380 INFO commandstats
redis-cli -p 6380 SLOWLOG GET 10
```

Ví dụ ghi kết quả thử (các số giả lập để minh họa cách kết luận, **không phải kết quả đo**):

| Tải đề nghị | Throughput hoàn tất | GET p99 | Lỗi | Kết luận |
| --- | ---: | ---: | ---: | --- |
| 20.000 ops/s | 19.950 ops/s | 3 ms | 0% | Đạt |
| 40.000 ops/s | 39.800 ops/s | 6 ms | 0% | Đạt |
| 65.000 ops/s | 64.400 ops/s | 9 ms | 0,02% | Cần kiểm tra thêm độ bền tải và persistence |
| 80.000 ops/s | 68.000 ops/s | 40 ms | 3% | Quá điểm bão hòa; không coi 80k là capacity đạt |

Thông thường đường cong throughput tăng theo tải rồi phẳng, trong khi p99 và error tăng mạnh. **Capacity bền vững** là tải cao nhất đáp ứng đồng thời SLO, lỗi, độ ổn định và headroom qua đủ kịch bản; không phải giá trị requests/second lớn nhất được ghi trong một thử nghiệm vài chục giây.

## 12. Công thức phân tích latency và concurrency

Một request qua nhiều lớp có thể có:

\[
T_{\text{client}} =
T_{\text{wait\ pool}}+
T_{\text{network}}+
T_{\text{Redis\ service}}+
T_{\text{response}}+
T_{\text{JVM\ scheduling}}.
\]

Số đo `SLOWLOG` không chứa toàn bộ các thành phần này. Đối với những mẫu tải ổn định, Little's Law là công cụ kiểm tra tương quan giữa throughput, độ trễ trung bình và số thao tác đang xử lý:

\[
L=\lambda W.
\]

Chẳng hạn throughput 40.000 ops/s và **thời gian trung bình** một thao tác đi từ lúc gửi đến lúc nhận kết quả là 2 ms, số thao tác đang thực thi hoặc chờ phản hồi trung bình xấp xỉ `40.000 × 0,002 = 80`. Không suy ra đúng 80 TCP connection: pipelining cho phép nhiều thao tác in-flight trên một connection, và mỗi connection có thể rảnh giữa các đợt. **Không dùng p99 thay W** trong công thức này; W là giá trị trung bình trên cùng ranh giới đo.

Người học nên so ba đường:

1. **Offered load:** công cụ đề nghị bao nhiêu thao tác/giây.
2. **Completed throughput:** bao nhiêu thao tác được trả kết quả thành công/giây.
3. **Latency distributions và error:** các thao tác có bị queue, timeout hoặc retry hay không.

Một harness “closed loop” chờ response mới gửi request có thể tự giảm offered load khi Redis chậm, che đi hiện tượng quá tải. Nếu mục tiêu là phát hiện queue và tail latency khi traffic thực tế đến theo thời gian, cân nhắc “open loop” với tốc độ đến được điều khiển và báo cáo rõ cách công cụ đo latency để tránh thiên lệch (*coordinated omission*).

## 13. So sánh phương án mở rộng bằng cùng một bộ test

Đặt cùng dataset, tỷ lệ lệnh và ngưỡng tải rồi thử bốn phương án:

| Phương án | Kỳ vọng | Điều bắt buộc phải quan sát |
| --- | --- | --- |
| A. Một primary cũ, tối ưu TTL và key | RAM giảm, ít thao tác O(N) | Tính đúng dữ liệu, hit rate, CPU, p99 |
| B. Một primary RAM lớn hơn | Chứa nhiều dữ liệu hơn, ít eviction | CPU có còn bão hòa không? COW và thời gian restore có tăng? |
| C. Một primary + replica phục vụ đọc | Read throughput có thể tăng khi chấp nhận stale read | Replica lag, read-after-write, full sync, băng thông |
| D. N primary + replica trong Cluster | Phân tán dataset và write/read theo slot | Hot slot, cross-slot, resharding, failover, traffic từng node |

Không so sánh throughput tổng của cluster sáu primary với một instance nếu chỉ ghi vào **một** key. Tạo đủ key phân tán qua slot, đo phân bố tải. Với các operation nhiều key, kết quả benchmark phải phản ánh giới hạn slot thay vì giả định chúng làm việc xuyên shard như standalone.

Khi chọn scale-out, công suất mới không tự xuất hiện ngay sau thao tác thêm node. Phải chờ resharding/migration phù hợp và xác nhận các endpoint của ứng dụng Java làm việc ổn định sau redirect. Với phiên bản hoặc khách hàng yêu cầu Redis Cluster-aware client, dùng đúng kiểu kết nối cluster và cơ chế refresh topology tương ứng.

## 14. Kiểm thử khi có sự cố và thao tác bảo trì

### Persistence dưới tải

Trong lab, chạy workload ghi liên tục với TTL và cấu trúc dữ liệu đại diện, đo baseline rồi cho phép một lần `BGSAVE` hoặc `BGREWRITEAOF`. So sánh:

- p95/p99 và số timeout trước, trong, sau fork và thời gian rewrite.
- `used_memory_rss`, peak memory của container, `rdb_last_cow_size`/`aof_last_cow_size` nếu phiên bản có, `latest_fork_usec`.
- Disk queue, free space, thời gian hoàn tất, log lỗi persistence và khả năng khôi phục bản dữ liệu đã lưu.

Nếu write rate cao làm COW vượt RAM limit, giảm `maxmemory` hoặc tăng RAM có thể cần thiết; cũng phải xem cách ứng dụng ghi và lịch các công việc nền. Không thay cấu hình persistence chỉ để bài test có throughput đẹp hơn rồi dùng con số đó cho một production đang bật AOF.

### Failover và replica resynchronization

Trong cluster/lab có dữ liệu kiểm thử, mô phỏng primary không khả dụng, đo thời gian từ **client bắt đầu gặp lỗi** đến khi throughput và p99 trở lại ngưỡng. Kiểm tra kết nối Java có cập nhật topology, retry giới hạn, idempotency khi thao tác ghi không rõ đã thành công hay chưa, và thứ tự/sự lặp lại của Stream consumer. Theo dõi bộ nhớ/disk/network của node mới làm primary trong giai đoạn phục hồi.

### Resharding và network pressure

Chuyển một nhóm slot khi đang phát tải, so sánh độ trễ theo slot/node, số `MOVED`/`ASK`/retry và lỗi `CROSSSLOT` hoặc `TRYAGAIN` của lệnh nhiều key. Quan sát key nóng có đổi chủ hay vẫn gây nghẽn. Bài thử phải dùng đúng topology và client tương thích, không dùng raw Redis standalone client cho workflow Cluster.

### Cache stampede và TTL đồng loạt

Cho nhiều key phổ biến hết hạn trong một khoảng rất hẹp, đo số request đổ về database nguồn, thời gian tái làm nóng cache, p99 Redis và p99 API. Nếu Redis vẫn khỏe nhưng database nguồn sập, đó cũng là thất bại capacity của hệ thống tổng thể. Kiểm thử TTL jitter, request coalescing, stale-while-revalidate (nếu ứng dụng cho phép) và giới hạn concurrency của việc tái nạp.

## 15. Đọc kết quả và tìm nút thắt thực

| Quan sát | Giả thuyết ưu tiên | Cách xác nhận |
| --- | --- | --- |
| Throughput phẳng, một CPU core gần bão hòa, p99 tăng | Lệnh/command thread giới hạn | `INFO commandstats`, `SLOWLOG`, xác định lệnh nặng; giảm O(N) hoặc chia shard |
| CPU thấp nhưng client p99 cao, network RTT lớn | Client pool, mạng, TLS, cross-region | So server latency với end-to-end, test từ cùng AZ/VPC |
| `used_memory` chưa tới `maxmemory` nhưng container OOM | RSS, COW, fragmentation, buffers ngoài eviction | Ghép `used_memory_rss`, COW, cgroup memory peak và tiến trình con |
| `evicted_keys` tăng, hit rate giảm | Cache vượt ngân sách `maxmemory` | Theo dõi eviction rate và keyspace_hits/misses, phân tích TTL và working set |
| `noeviction` trả OOM cho ghi, đọc vẫn hoạt động | Dataset vượt ngưỡng, chưa có cách mở rộng | Kiểm tra memory, growth, lỗi ghi, tăng capacity có kiểm soát |
| Disk đầy vào lúc rewrite | Thiếu không gian tạm cho persistence | Đo dung lượng đỉnh giữa rewrite, AOF growth, RDB temp |
| Replica lag tăng sau khi thêm read replicas | Primary/network/replication buffer bị tải | So write rate, byte replication, full sync và lag |
| Một primary quá tải dù cluster còn nhiều RAM | Hot slot/hot key hoặc phân bố không đều | So traffic và CPU theo primary, đo top key/slot |
| `SLOWLOG` ít nhưng app timeouts nhiều | Queue/retry/client/GC | Log thời điểm chờ pool, GC, RTT, error và latency histogram |

Mỗi giả thuyết cần phép thử thay đổi **một nhóm biến chính** và so kết quả với baseline. Đừng tăng đồng thời `maxmemory`, số replica, số client và pipeline rồi kết luận không rõ thay đổi nào thực sự giải quyết vấn đề.

### Mẫu biên bản nghiệm thu hiệu năng

```yaml
test_id: redis-deployment-load-20261129-a
redis_mode: cluster
redis_version: "ghi-chinh-xac-tu-INFO-server"
topology: "3-primary-3-replica"
dataset_keys: 4000000
workload:
  read_percent: 85
  write_percent: 15
  value_bytes_p50: 512
  peak_offered_ops_per_sec: 45000
  pipeline_depth: 4
  java_client: "Lettuce-hoac-Jedis-va-phien-ban-thuc-te"
slos:
  get_p99_ms_max: 10
  write_p99_ms_max: 20
  error_rate_percent_max: 0.1
observations:
  sustained_completed_ops_per_sec: null
  measured_get_p99_ms: null
  measured_write_p99_ms: null
  peak_container_rss_bytes: null
  errors_total: null
  evictions_total: null
  persistence_test: "not-run"
  failover_test: "not-run"
decision: "pending"
```

Các giá trị `null` có nghĩa **chưa đo**; không điền số dự kiến thành kết quả thực. Biên bản cần kèm đồ thị thời gian, log lỗi, thay đổi cấu hình đã áp dụng và cách tái tạo bài test.

## 16. Checklist triển khai trước khi nhận traffic production

- [ ] Có số liệu workload của ứng dụng: Redis ops/API request, peak QPS, cơ cấu lệnh, key cardinality, payload, TTL, hit/miss, hot keys và dự báo tăng trưởng.
- [ ] Đã đo RAM theo key mẫu, `used_memory`, RSS, `mem_not_counted_for_evict`, COW và giới hạn container; lựa chọn `maxmemory-policy` đúng mức chấp nhận mất dữ liệu.
- [ ] Có ngân sách cho disk persistence, rewrite, full resync, network và backup/restore; đã kiểm thử khi các hoạt động này trùng tải cao.
- [ ] Đã chọn scale-up, replica hoặc Cluster dựa trên nút thắt; ước lượng riêng primary/replica, số node và vùng lỗi.
- [ ] Các lệnh nhiều key/Lua/transaction, key tag và client Java đã được kiểm tra trên topology sẽ triển khai.
- [ ] Load test đủ dữ liệu, có baseline/step/spike/soak/persistence; đo p95/p99, throughput thành công, lỗi, tài nguyên và giới hạn dừng.
- [ ] Có thử nghiệm failover/reshard, retry/idempotency và cache stampede phù hợp phạm vi dịch vụ.
- [ ] Xác định ngưỡng cảnh báo: p99, error, headroom, eviction, lag, disk, fork/COW, hot shard và tuổi backup.
- [ ] Kết quả sức tải bền vững lớn hơn đỉnh dự báo sau khi áp dụng hệ số headroom; có bằng chứng đã đạt SLO trong kịch bản xấu được chọn.
- [ ] Có người chịu trách nhiệm ra quyết định mở rộng, lịch kiểm tra tăng trưởng và runbook rollback/restore đã được diễn tập.

## 17. Bài tập vận dụng

**Bài 1 — Tính capacity memory.** Một instance chứa 2,5 triệu session, trung bình 900 byte/session đo bằng `MEMORY USAGE`, tăng 40% trong 6 tháng. Ước lượng bộ nhớ dùng cho key, sau đó đưa thêm các giả định về overhead, COW, buffer, headroom. Giải thích vì sao cấu hình `maxmemory` không nên bằng memory limit của container.

**Bài 2 — Phân biệt read scale và write scale.** Service có 90% lệnh GET và 10% SET. Đề xuất phương án dùng replica; nêu những trường hợp không thể đọc từ replica vì ứng dụng cần read-after-write. Nếu write throughput mới là nút thắt, đề xuất cách phân vùng key thay vì thêm replica.

**Bài 3 — Tìm capacity thật.** Bài kiểm thử cho thấy tại 70.000 offered ops/s chỉ hoàn thành 58.000 ops/s, GET p99 là 55 ms và 2% request timeout; tại 45.000 offered ops/s hoàn thành 44.900 ops/s, GET p99 7 ms và không timeout. Với SLO p99 ≤ 10 ms, hãy giải thích vì sao công bố “Redis đạt 70.000 ops/s” là sai và cần thử thêm tải ở khoảng nào.

**Bài 4 — Redis Cluster.** Ba primary có CPU lần lượt 95%, 40%, 35% dù số hash slot tương đương. Thiết kế cách đo hot key/hot slot, phân tích tác động của `{global}` hash tag và đề xuất các lựa chọn resharding hoặc thay đổi mô hình key.

**Bài 5 — Runbook.** Viết kế hoạch một ngày thử tải trước nâng cấp: tạo dataset; warmup; tăng tải; chạy `BGSAVE`; mô phỏng failover trong lab; thu thập chỉ số; đưa ra tiêu chí “đạt/chưa đạt”. Trình bày cách kết quả này hỗ trợ lựa chọn giữ nguyên node, tăng RAM hoặc mở rộng Cluster.

## Tài liệu tham khảo

- [Redis — Key eviction, `maxmemory` và memory ngoài ngưỡng eviction](https://redis.io/docs/latest/reference/eviction/)
- [Redis — Redis benchmark, concurrency, pipelining và những sai lầm khi đo](https://redis.io/docs/latest/management/optimization/benchmarks/)
- [Redis — Scaling Redis Cluster và hash slot](https://redis.io/docs/latest/management/scaling/)
- [Redis — Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis — INFO command](https://redis.io/docs/latest/commands/info/)
- [Redis — MEMORY USAGE command](https://redis.io/docs/latest/commands/memory-usage/)
- [Redis — Redis latency monitoring](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)
