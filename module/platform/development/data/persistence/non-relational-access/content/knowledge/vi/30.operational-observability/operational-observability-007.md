# Phát hiện độ trễ nhân bản, áp lực bộ nhớ hoặc phân vùng nóng

Ứng dụng Java kết nối NoSQL có thể vẫn trả lời phần lớn request nhanh trong khi một replica đã tụt lại hàng chục giây, một node đang phải đẩy dữ liệu ra khỏi cache hoặc một nhóm khóa nhận nhiều yêu cầu gấp hàng chục lần các nhóm còn lại. Nếu chỉ nhìn latency trung bình và CPU toàn cụm, các vấn đề này dễ bị bỏ sót cho đến khi xảy ra timeout, đọc dữ liệu cũ hoặc mất khả năng phục vụ cao điểm.

Bài học thuộc chương **Quan sát vận hành** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Trong phạm vi module truy cập dữ liệu NoSQL từ Java, ta học cách thu thập, diễn giải và liên hệ ba nhóm tín hiệu: **độ trễ nhân bản (replication lag)**, **áp lực bộ nhớ (memory pressure)** và **phân vùng/khóa nóng (hot partition/hot key)**. Các ví dụ sử dụng MongoDB, Redis, Cassandra và Neo4j; mỗi hệ có kiến trúc nhân bản, quản lý bộ nhớ và phân phối tải khác nhau nên không thể áp một ngưỡng chung cho tất cả.

## 1. Ba triệu chứng khác nhau nhưng có thể tác động lẫn nhau

| Tình huống | Định nghĩa vận hành | Ảnh hưởng có thể thấy từ Java | Tín hiệu kiểm tra đầu tiên |
| --- | --- | --- | --- |
| **Replica chậm** | Một bản sao chưa nhận hoặc chưa áp dụng kịp thay đổi so với nguồn/thành viên khác, theo cơ chế nhân bản cụ thể | Đọc từ replica có thể trả dữ liệu cũ; failover/read consistency có thể chậm; thời gian xác nhận ghi có thể tăng | Tiến độ nhân bản/apply, backlog, tình trạng kết nối replica, read staleness |
| **Áp lực bộ nhớ** | Working set, heap, page cache, buffer hoặc bộ nhớ của tiến trình/container không còn đủ cho tải hiện tại | p95/p99 tăng, GC pause, cache miss, eviction, OOM, truy vấn chuyển sang disk I/O | Bộ nhớ sử dụng so với giới hạn, RSS/heap, GC, cache eviction/miss, disk I/O |
| **Phân vùng/khóa nóng** | Một key, partition, shard hoặc vùng đồ thị tập trung tài nguyên/tải không cân xứng | Một số thao tác chậm dù latency toàn cụm vẫn ổn; retry/timeout tập trung vào nhóm request | Tải theo node/shard/partition, key distribution, queue, CPU, lock/contended resource |

Ba tình huống có thể hình thành chuỗi nhân quả:

~~~text
Hot partition / hot key
          |
          v
Node xử lý nhiều hơn phần còn lại
          |
          +--> CPU, I/O, queue cao --> p99 tăng --> retry --> tải càng tăng
          |
          +--> Cache/heap bị cạnh tranh --> eviction, GC, disk read
          |
          +--> Ghi và áp dụng thay đổi chậm --> một số replica theo không kịp
                                                    |
                                                    v
                                           Đọc cũ / chậm xác nhận
~~~

Sơ đồ này là **một khả năng**, không phải bằng chứng rằng cứ có replication lag thì nguyên nhân là hot partition. Việc thiếu băng thông mạng, mất kết nối, bảo trì, cấu hình replica hoặc công việc nền cũng có thể gây ra cùng triệu chứng. Quy trình điều tra cần bắt đầu từ số đo và kiểm chứng giả thuyết.

## 2. Thu thập số liệu theo đúng ranh giới

Trước khi đặt alert, ghi lại bản đồ hệ thống và các đường đọc/ghi:

1. **Ứng dụng:** phiên bản Java/driver, loại thao tác, pool, retry policy, read/write timeout, read routing và mức consistency.
2. **Database:** phiên bản engine, số node, role, primary/leader/coordinator (nếu có), replica, shard/token range/slot hoặc phân bố database.
3. **Dữ liệu:** số bản ghi, kích cỡ, working set, index, TTL, phân bố khóa, write rate và tỷ lệ đọc/ghi.
4. **Điều kiện tải:** request/s được gửi và hoàn tất, concurrency, thời điểm batch/background job, giờ cao điểm, lượng yêu cầu bị từ chối.
5. **Yêu cầu chất lượng:** SLO cho latency, error rate, độ mới dữ liệu hoặc thời gian xác nhận ghi; xác định thao tác nào thật sự cần đọc mới nhất.

Một bộ số đo cơ bản nên có:

| Lớp | Metric và cách phân loại nên có | Lý do |
| --- | --- | --- |
| HTTP/business | offered/completed requests/s, p50/p95/p99, timeout/error theo endpoint | Đo tác động lên người dùng |
| Java driver | command duration, pool wait, in-flight requests, retries, timeout, read route | Phân biệt app chờ với DB chậm |
| Replication | tiến độ nhận/apply, độ lệch, backlog, trạng thái kết nối, node role | Nhận diện bản sao đi sau và xu hướng tích lũy |
| Memory | heap/RSS, container memory/limit, GC, native/off-heap, cache usage/eviction/miss | Tìm hiện tượng cạn bộ nhớ và cache |
| Phân bố tải | ops/s, CPU, I/O, queue theo node/shard; skew/top nhóm khóa qua phép tổng hợp | Tìm một phần cụm quá tải dù trung bình còn thấp |

**Chỉ số đo ở đâu phải ghi rõ ở đó.** Lag theo thời gian, lag theo số byte và lag theo số phiên bản giao dịch là ba thước đo khác nhau; chúng không thể tự động quy đổi sang nhau. “Memory used” trong Redis khác “heap used” trong JVM và khác page cache của Neo4j. “Partition” của Cassandra cũng không đồng nghĩa với shard của MongoDB.

### Chọn nhãn metric và cửa sổ đo

Những nhãn thường hợp lý: **engine, cluster, database/keyspace, node, role, region/DC, operation, outcome**. Giữ số giá trị mỗi nhãn có giới hạn. Không đưa raw document ID, Redis key, Cassandra partition key, Neo4j node ID, query text hoặc thông tin người dùng vào metric phổ thông vì cardinality tăng rất nhanh và có thể lộ dữ liệu.

Dùng hai cửa sổ:

- **Ngắn (ví dụ 1–5 phút):** nhận ra tăng đột biến, timeout, reconnect, bão hòa một node.
- **Dài (ví dụ 15–60 phút):** phân biệt nhiễu nhất thời với backlog kéo dài, memory leak, phân bố tải mất cân bằng ổn định.

Các khoảng trên chỉ mang tính minh họa. Thu cùng timestamp, zone và metadata triển khai; khi so sánh trước/sau, bảo đảm số liệu cùng đơn vị và cùng cửa sổ. Với giá trị tốc độ từ Counter, lấy delta/rate thay vì so tuyệt đối số đếm tích lũy.

## 3. Phát hiện độ trễ nhân bản

### 3.1. Hiểu thế nào là replica “đi sau”

Trong hệ primary–replica, bản ghi mới thường được chấp nhận tại primary rồi sao chép tới replica; việc **nhận** dữ liệu, **ghi bền** và **áp dụng** dữ liệu có thể là các mốc khác nhau. Một replica đã nhận log nhưng chưa apply vẫn có khả năng phục vụ dữ liệu cũ. Trong một số hệ, metric là thời gian so với timestamp của thao tác mới nhất; hệ khác đo bằng log offset, transaction ID hoặc khoảng cách tiến độ.

Có thể quan sát:

| Thước đo | Diễn giải | Cạm bẫy |
| --- | --- | --- |
| **Apply lag theo thời gian** | Mức chậm của thời điểm/cập nhật đã áp dụng so với nguồn | Khi không có ghi mới, timestamp của cập nhật cuối có thể cũ dù replica đã bắt kịp |
| **Log/byte/operation lag** | Khoảng cách vị trí log/offset hoặc số sự kiện chưa áp dụng | Không quy đổi thành giây một cách cố định; phụ thuộc tốc độ ghi và kích cỡ mỗi thao tác |
| **Backlog / pending apply** | Hàng đợi dữ liệu đã nhận nhưng chờ xử lý | Hàng đợi tăng lâu là dấu hiệu tốc độ xử lý nhỏ hơn tốc độ nhận |
| **Replication connection health** | Replica đang kết nối, đồng bộ hay reconnect | Kết nối “up” không chứng minh dữ liệu đủ mới |
| **Application staleness** | Phiên bản dữ liệu đọc được thấp hơn phiên bản tối thiểu ứng dụng mong đợi | Phụ thuộc semantics của application và đường đọc; không thay thế mọi metric DB |

Với hệ primary–replica, có thể mô tả khái niệm **lag = vị trí cập nhật mới nhất ở nguồn − vị trí cập nhật đã áp dụng ở replica**. Phép trừ này chỉ có ý nghĩa khi hai vị trí cùng thang đo (ví dụ cùng log offset); nếu dùng timestamp của nhiều máy, phải kiểm soát đồng bộ đồng hồ và ý nghĩa timestamp. Không tính trực tiếp “hiện tại trừ timestamp lần ghi cuối” để kết luận replica trễ khi nguồn hoàn toàn không có ghi.

### 3.2. Quan sát theo từng hệ NoSQL

| Hệ thống | Nguồn số liệu cần xem | Cách diễn giải |
| --- | --- | --- |
| **MongoDB replica set** | Replica/member state, thời điểm optime/apply, replication lag tương ứng, replication buffer, health và network | So tiến độ primary với từng secondary; đo đọc có đi vào secondary không, write concern và tình trạng election |
| **Redis replication** | Role, kết nối master–replica, master/replica replication offset, backlog, thời gian giao tiếp gần nhất | Offset chênh lệch phản ánh byte stream chưa bắt kịp; thời gian kể từ I/O gần nhất chỉ là tín hiệu liên lạc, không tự nó là data lag |
| **Cassandra** | Trạng thái node/DC, read/write latency theo replica/coordinator, pending hints, dropped messages, repair/streaming backlog, consistency failures | Cassandra phân tán theo kiểu nhiều replica cùng nhận ghi; không có một giá trị primary-vs-secondary lag chung áp cho mọi partition |
| **Neo4j cluster** | Trạng thái leader/primary và secondary, tiến độ log/transaction apply, catch-up hoặc bookmark/causal-read outcome theo phiên bản/edition | Cần biết topology và bản phát hành: tên metric và cách replica đuổi theo leader có thể thay đổi |

**MongoDB.** Một phép xem nhanh với quyền đủ phù hợp trong mongosh:

~~~javascript
// Phản ánh trạng thái replica set theo thời điểm thực hiện.
const status = rs.status();
status.members.map(m => ({
  name: m.name,
  state: m.stateStr,
  optimeDate: m.optimeDate,
  health: m.health
}));
~~~

Theo dõi từng secondary so với primary bằng metric mà phiên bản MongoDB/monitoring exporter cung cấp. Nếu secondaries bị chậm trong khi primary ghi cao, kiểm tra oplog, I/O, replication network và CPU trên từng node. Nếu ứng dụng đọc từ secondary, kết hợp staleness với request route và read concern. Nếu dùng write concern chờ nhiều bản sao, replica chậm còn có thể ảnh hưởng thời gian xác nhận ghi.

**Redis.** Kiểm tra các báo cáo sau trên node thích hợp:

~~~bash
redis-cli INFO replication
redis-cli INFO memory
redis-cli INFO stats
~~~

Trên primary, xem master replication offset và offset của các replica được báo; trên replica, xem trạng thái liên kết upstream và offset đã xử lý. Một chênh lệch offset tăng dần phản ánh backlog byte chưa theo kịp. Khi workload ghi đứng yên, phép tính số byte chênh có thể không thay đổi; cần xét cùng write rate và kết nối. Trong Redis Cluster, đo trên **từng primary–replica pair/slot owner**, không chỉ một node ngẫu nhiên.

**Cassandra.** Tính nhất quán phụ thuộc consistency level, số replica đáp ứng và việc sửa chữa đồng bộ bất đồng bộ. Ghi ở mức consistency thấp có thể thành công dù một replica chưa nhận cập nhật; hinted handoff, read repair và anti-entropy repair có vai trò khác nhau. Các lệnh hỗ trợ kiểm tra:

~~~bash
nodetool status
nodetool tpstats
nodetool netstats
nodetool compactionstats
~~~

Những lệnh trên cho tình trạng node/queue/streaming và tác vụ nền, **không** tự động cung cấp một con số “replication lag = N giây” có thể dùng cho toàn cụm Cassandra. Khi cần kiểm tra độ mới, dùng phép đọc có consistency rõ ràng hoặc canary ghi/đọc có phiên bản, kết hợp metric hints/repair và lỗi consistency. Không kết luận dữ liệu chắc chắn đã hội tụ chỉ vì tất cả node hiển thị trạng thái UP/NORMAL.

**Neo4j.** Xác định vai trò thành viên cluster, tiến độ transaction log được nhận/áp dụng (khi phiên bản có metric tương ứng), trạng thái catch-up và độ trễ truy vấn trên đường đọc. Dùng bookmark/causal consistency đúng cách trong session khi thao tác yêu cầu thấy các ghi trước đó. Phân biệt đọc từ primary và secondary; không coi mọi database Neo4j đều có cơ chế sharding theo graph partition.

### 3.3. Điều tra và xác nhận replication lag

1. **Khoanh vùng:** replica nào, khoảng thời gian nào, dữ liệu nào bị cũ? Ảnh hưởng chỉ ở đọc secondary hay cả write confirmation?
2. **So tiến độ:** đo vị trí nhận và áp dụng, queue/backlog và xu hướng theo thời gian; đối chiếu write rate nguồn.
3. **Kiểm tra khả năng theo kịp:** CPU, disk write/flush, memory pressure, network, reconnect, compaction/GC và tác vụ bảo trì của replica.
4. **Xem read routing và consistency:** Java driver đang chọn node nào; retry/failover có đổi đường đọc không; SLA dữ liệu mới đến mức nào?
5. **Kiểm chứng bằng canary:** trên dữ liệu thử nghiệm hoặc dữ liệu canary có kiểm soát, ghi giá trị kèm version và đo thời điểm từng đường đọc quan sát thấy version ấy.

Ví dụ: một replica Redis cách primary 35 MB offset, còn write rate gần đây 10 MB/s. Không thể khẳng định dữ liệu “trễ đúng 3,5 giây” chỉ bằng phép chia vì tốc độ áp dụng, loại lệnh, độ biến thiên write rate và trạng thái stream đều có thể khác. Hãy theo dõi tốc độ thay đổi offset chênh qua nhiều lần đo và kết quả canary đọc.

## 4. Phát hiện áp lực bộ nhớ

### 4.1. “Dùng nhiều bộ nhớ” chưa có nghĩa là “thiếu bộ nhớ”

Cache thường cố dùng RAM để tăng hiệu năng; tỷ lệ sử dụng cao có thể là bình thường. Áp lực bộ nhớ xảy ra khi hệ thống phải **tranh giành, thu hồi hoặc không cấp phát được** bộ nhớ mà workload cần. Tín hiệu thuyết phục hơn một điểm đo đơn lẻ là nhiều hiện tượng xuất hiện cùng lúc:

- Tăng GC pause, GC frequency hoặc thời gian ứng dụng bị đình trệ.
- Eviction/reclaim tăng, cache hit ratio giảm, disk/page faults tăng.
- RSS gần giới hạn memory của container/host; OOM hoặc restart; swapping (nếu có) khiến latency tăng.
- Backend query/command p95–p99 tăng, throughput hoàn tất giảm và queue/in-flight tăng.
- Hệ thống phải spill/sort sang đĩa, hoặc không còn đủ memory để thực hiện thao tác.

Đừng trộn lẫn **JVM heap**, **bộ nhớ native/off-heap**, **database page cache**, **OS page cache** và **Redis used_memory**. Một Java process có heap còn trống vẫn có thể bị container OOM vì direct buffers, thread stacks hoặc bộ nhớ native; phía database có thể cạn cache độc lập với ứng dụng.

### 4.2. Tín hiệu riêng cho mỗi engine

| Hệ thống | Những nhóm số liệu nên xem | Dấu hiệu áp lực quan trọng |
| --- | --- | --- |
| **MongoDB** | WiredTiger cache usage/dirty bytes/evictions, resident memory, OS cache, disk reads/writes, page faults, query latency | Working set vượt cache, đọc đĩa tăng, eviction hoặc checkpoint gây chậm |
| **Redis** | used_memory, used_memory_rss, maxmemory, allocator fragmentation, evicted_keys, keyspace hits/misses, latency, OOM errors | Chạm chính sách maxmemory, eviction hoặc OOM; RSS/fragmentation tăng dù payload không tăng |
| **Cassandra** | Heap/GC, memtables, off-heap, key/row cache, bloom filters, compaction pending, disk I/O | GC lâu, memtable/compaction backlog, cache churn, tombstone-heavy reads |
| **Neo4j** | JVM heap, page cache hit/miss, page faults, query/transaction memory, GC, spill/disk I/O | Graph working set vượt page cache, transaction/query memory căng, GC hoặc page fault tăng |

**MongoDB:** xem server metrics và WiredTiger cache theo phiên bản triển khai. Cache eviction tăng không tự động là lỗi; cần so với page read I/O và độ trễ. Khi secondary chậm và cache miss tăng cùng lúc, kiểm tra replica có đang chạy compaction, snapshot hoặc bị nghẽn disk trước khi thay cache size.

**Redis:** memory policy quyết định hành vi ở ngưỡng maxmemory. Với policy cho phép eviction, expired/evicted key có thể tăng, dẫn đến nhiều cache miss và tải chuyển sang database gốc. Với policy không cho eviction, một số lệnh ghi có thể bị từ chối khi chạm giới hạn. Quan sát used_memory, RSS, maxmemory, evicted_keys **và** lỗi ứng dụng; không coi mem_fragmentation_ratio cao là nguyên nhân chắc chắn khi kích thước process nhỏ hoặc vừa mới thay đổi.

**Cassandra:** heap chỉ là một phần memory footprint; memtable và các cấu trúc cache/off-heap góp vào giới hạn tài nguyên. Khi compaction chậm, dữ liệu rác/tombstone và SSTable có thể tăng, kéo theo disk I/O và read latency. Phải đánh giá chung node memory, GC, pending compactions, partition size và mức tải.

**Neo4j:** page cache nên được cấp đủ cho tập dữ liệu/index thường xuyên truy cập trong giới hạn vật lý. Query traverse graph có fan-out lớn dễ tạo tập kết quả hoặc trạng thái trung gian tiêu tốn heap/transaction memory; nhìn cùng page cache miss, GC và kế hoạch truy vấn để phân biệt hai nguyên nhân.

### 4.3. Phân tích một trường hợp memory pressure

Giả sử sau khi tăng số sản phẩm:

| Tín hiệu | Trước tăng dữ liệu | Sau tăng dữ liệu |
| --- | ---: | ---: |
| Cache hit ratio | 96% | 72% |
| Read p95 | 32 ms | 180 ms |
| Disk read IOPS | 850 | 4.900 |
| CPU node | 50% | 62% |
| Memory usage | 78% | 89% |

Các số chỉ minh họa. Tăng memory usage 78% lên 89% **chưa đủ** để khẳng định cần thêm RAM. Nhưng hit ratio giảm đồng thời disk read và p95 tăng cho thấy working set hoặc mô hình truy vấn có thể gây áp lực cache. Tiếp tục kiểm tra: index có thay đổi không, truy vấn có tăng phạm vi quét không, page faults/eviction có tăng không, dữ liệu mới có kích cỡ lớn hơn không.

Không nên chữa memory pressure bằng cách tăng connection pool hoặc retry. Chúng có thể khiến queue và memory footprint tăng thêm. Cần ưu tiên giảm lượng dữ liệu đọc mỗi request, điều chỉnh index/truy vấn, kích thước batch, memory limit/cấu hình cache và số node sau khi có bằng chứng.

## 5. Phát hiện phân vùng, khóa hoặc vùng đồ thị nóng

### 5.1. Phân biệt mất cân bằng và tải cao toàn cụm

Một hot partition/hot key là điểm tập trung truy cập bất thường so với phần còn lại. Cụm có CPU trung bình 45% vẫn có thể có một node dùng 95% CPU trong khi các node khác rảnh. Tín hiệu quan trọng là **độ lệch phân bố**, không chỉ tổng request/s.

~~~text
Lưu lượng theo node (cùng cửa sổ đo)

Node A:  5.000 ops/s  ██████████████████████████████████████
Node B:    900 ops/s  ███████
Node C:    820 ops/s  ██████
Node D:    880 ops/s  ███████

CPU tổng cụm có thể chưa cao,
nhưng queue, p99 và timeout của Node A đã tăng.
~~~

Một chỉ báo thô có thể tính:

~~~text
skew_ratio = max(ops_per_node) / avg(ops_per_active_node)
~~~

Ví dụ bốn node nhận 5.000, 900, 820 và 880 ops/s có trung bình 1.900 ops/s, nên skew_ratio ≈ 2,63. Chỉ số này chỉ có nghĩa khi các node có **vai trò và khả năng phục vụ tương đương**. Một primary vốn nhận ghi nhiều hơn replica, hoặc một node chứa shard lớn hơn, không nên đem so ngang máy khác mà không chuẩn hóa. Với key/partition, cần đo cùng loại operation và dùng lấy mẫu/tổng hợp để tránh bùng nổ metric cardinality.

### 5.2. “Điểm nóng” khác nhau giữa các hệ

| Hệ thống | Đơn vị có thể nóng | Cách quan sát / kiểm tra |
| --- | --- | --- |
| **MongoDB** | Shard, vùng shard key/chunk, collection hoặc một document bị cập nhật dồn dập | Ops/latency theo shard, phân bố shard key, mongos routing, query shape, lock/contended updates; so với data size và index |
| **Redis** | Một key, nhóm key cùng Redis Cluster hash slot, một primary phục vụ quá nhiều lệnh | Command rate/latency theo node, CPU, keyspace hit/miss, phân bố key được lấy mẫu; kiểm tra slot ownership và hot key |
| **Cassandra** | Một partition key/token range, một coordinator hoặc replica set nhận tải lệch | Partition size, read/write latency theo node, pending tasks, dropped messages, kết quả phân tích partition/trace có giới hạn |
| **Neo4j** | Node/relationship được truy cập hoặc cập nhật liên tục, graph traversal có độ phân nhánh cao; server/leader bị dồn tải | Query plan, DB hits, lock contention, transaction retries, page cache và latency theo query shape |

**MongoDB:** Nếu collection dùng sharding, shard key có phân bố không đều hoặc là trường tăng dần liên tục, vùng key mới có thể dồn ghi vào một shard. Ngay cả với phân bố shard đều, một document bị cập nhật bởi nhiều client vẫn có thể là điểm tranh chấp. Kiểm tra cả phân bố dữ liệu và phân bố lưu lượng thực tế. Nếu collection không sharded, không gán vấn đề là hot shard.

**Redis:** Một key cache “bán chạy nhất” có thể dồn tất cả read vào một node dù Redis Cluster còn nhiều node nhàn rỗi. Với policy LFU phù hợp, công cụ phân tích hot keys có thể hỗ trợ; nếu không, lấy mẫu tần suất key tại ứng dụng hoặc hệ quan sát phù hợp. Tránh chạy lệnh quét/chặn nặng như KEYS hoặc MONITOR tùy tiện trên production vì chúng có thể làm tình hình tệ hơn. Không xuất raw key nhạy cảm thành label Prometheus.

**Cassandra:** Partition quá lớn hoặc nhận ghi quá thường xuyên có thể khiến một số replica gánh CPU, I/O, compaction và tombstone nhiều hơn. Với partition key có tính tập trung cao, thêm node chưa chắc giải quyết điểm nóng bởi một partition logic vẫn phải được phục vụ bởi các replica sở hữu nó. Xem mô hình partition key, giới hạn kích cỡ partition, bucketing theo thời gian/nhóm khi thích hợp, và tác động lên query.

**Neo4j:** “Hot partition” thường phải diễn giải thành **hot node, quan hệ, subgraph hoặc nơi đặt database** tùy kiến trúc; Neo4j không mặc nhiên chia một graph thành các partition có thể quan sát như Cassandra. Một node có rất nhiều quan hệ hoặc bị cập nhật đồng thời có thể gây traversal chậm/lock contention. Query profile và wait/lock metrics giúp kiểm tra giả thuyết này.

### 5.3. Xác nhận hot key mà không phá hệ thống đang chạy

1. Nhận diện node/shard hoặc loại truy vấn có p99, timeout hoặc queue cao nhất.
2. Đối chiếu lưu lượng theo loại thao tác; xác định liệu read, write, scan hay traversal tạo tải lệch.
3. Lấy mẫu truy vấn/trace theo **query shape, khóa đã băm có kiểm soát hoặc nhóm khóa** trong công cụ nội bộ có phân quyền. Không đưa ID thô vào metric toàn hệ thống.
4. So phân bố trước và sau các thời điểm burst, chiến dịch, batch job hoặc thay đổi dữ liệu.
5. Thử can thiệp có thể đảo ngược: sửa partition/shard key ở môi trường thử, thêm cache tầng ứng dụng, phân tán write theo bucket, hoặc giới hạn concurrency; đo p95/p99 và tính đúng dữ liệu.

Không kết luận “hot partition” chỉ vì một truy vấn chậm. Truy vấn thiếu index hoặc đọc quá nhiều bản ghi có thể chậm trên mọi node dù tải phân bố đều. Cần cả **bằng chứng tập trung lưu lượng/tài nguyên** và **mối liên hệ với nhóm request bị ảnh hưởng**.

## 6. Liên kết ba loại dấu hiệu với triệu chứng Java

Một bảng điều tra nhanh giúp chọn hướng kiểm chứng:

| Triệu chứng quan sát | Kiểm tra trước | Phân biệt với nguyên nhân khác |
| --- | --- | --- |
| Đọc từ secondary có lúc trả bản cũ | Replica apply progress, read routing, read concern, canary version | App cache cũ, request đi sai node, consistency policy cho phép đọc cũ |
| Write acknowledgement chậm | Write concern/quorum, RTT replica, pending apply, disk/network | Lock, index write cost, pool wait, client retry |
| p99 tăng khi memory gần giới hạn | Cache hit/miss, eviction, GC, page faults, I/O, OOM | Query plan thay đổi, batch lớn, client memory pressure |
| Một node CPU cao dù cụm còn rảnh | Ops/s và queue theo node/shard, key/token/slot distribution | Vai trò primary/coordinator vốn tải cao, node có hardware khác |
| Timeout và retry tăng sau khi hot key xuất hiện | Per-key aggregated load, in-flight, write contention, pool wait | Retry storm tự phát, failover, throttling, network |
| Lag tăng sau compaction/snapshot | I/O và CPU replica, memory/page cache, backlog theo thời gian | Replica mất mạng, nguồn ghi đột biến, cấu hình replica sai |

### Ví dụ liên hệ bằng dữ liệu

Ứng dụng Java có read timeout tăng trên Redis cache đúng giờ chạy chiến dịch. Dashboard cho thấy:

- Tổng request/s tăng 1,3 lần, nhưng một primary Redis nhận 4 lần mức lưu lượng thường ngày.
- p99 command RTT của primary đó tăng từ 5 ms lên 80 ms, còn các primary khác gần như không đổi.
- Memory eviction tăng; cache hit ratio giảm; MongoDB read/s cũng tăng do nhiều cache miss.
- Một Redis replica cùng cặp có offset gap tăng dần trong đợt cao điểm.

Giả thuyết: một nhóm key nóng tạo tải lệch ở Redis, gây cạnh tranh CPU/memory; miss chuyển tải sang MongoDB, còn replication link/apply không theo kịp. Phải kiểm tra ngược bằng **phân bố key, CPU/event loop của node, eviction/memory policy, network replication và tốc độ thay đổi offset**. Nếu phân bố key thật ra đều mà mạng replica mất kết nối, giả thuyết hot key không đứng vững.

Sau khi sửa một nguyên nhân (ví dụ thay TTL/chính sách cache, phân phối read hoặc xử lý hot key), chạy lại cùng mẫu tải. Chỉ coi là cải thiện khi **latency/error, phân bố tải, eviction và tiến độ nhân bản** cùng trở về ngưỡng chấp nhận được; lưu ý tính đúng và độ mới của dữ liệu.

## 7. Thiết kế cảnh báo có ngữ cảnh

Một alert chỉ dựa trên một gauge thường tạo nhiều báo động giả. Nên kết hợp **mức độ**, **thời gian duy trì**, **xu hướng** và **ảnh hưởng tới người dùng**. Ngưỡng phải phù hợp với SLO, write rate, consistency và tải thông thường của từng engine.

| Rủi ro | Điều kiện cảnh báo ví dụ | Cần biết trước khi hành động |
| --- | --- | --- |
| Replica không theo kịp | Apply lag đã được định nghĩa rõ vượt ngân sách độ mới trong 10 phút, đồng thời backlog tăng hoặc canary stale | Có ghi mới hay không, read route, mạng và I/O replica |
| Redis replication backlog | Offset gap tăng liên tục qua nhiều cửa sổ và kết nối replica gặp lỗi/latency tăng | Số byte gap không tương đương cố định với số giây |
| Memory pressure | Memory tiến gần giới hạn **và** eviction/GC/page fault/timeout tăng liên tục | Cache đầy bình thường khác với memory pressure |
| Hot partition | Skew vượt baseline nhiều lần **và** node có queue/p99/error tăng | Vai trò node, cấu hình shard và sự khác biệt phần cứng |
| Dữ liệu cũ ảnh hưởng nghiệp vụ | Tỷ lệ canary đọc không đạt phiên bản bắt buộc vượt SLO | Đường đọc và mức consistency đã được ứng dụng yêu cầu |

**Ví dụ ngưỡng minh họa:** ứng dụng có yêu cầu đọc dữ liệu mới trong 5 giây. Một alert có thể kích hoạt khi lag đo trên đường đọc phù hợp vượt 5 giây liên tục 10 phút, kèm tăng canary stale. Tuy nhiên, ngưỡng này **không** áp cho hệ được thiết kế chấp nhận dữ liệu cũ trong vài phút hoặc cho workload không có SLA freshness.

Trong hệ Prometheus, có thể chuẩn hóa metric ở lớp exporter/adapter, chẳng hạn:

~~~text
nosql_replica_lag_seconds{engine,cluster,node,role}        # Gauge; chỉ khi có cách đo hợp lệ
nosql_replica_backlog_bytes{engine,cluster,node}           # Gauge; nếu engine cung cấp
nosql_memory_pressure_events_total{engine,cluster,node,type} # Counter
nosql_hotspot_skew_ratio{engine,cluster,scope}             # Gauge đã tổng hợp, không gắn raw key
nosql_read_stale_total{engine,operation,route}             # Counter từ phép kiểm tra ứng dụng
~~~

Đây là **tên metric đề xuất của hệ quan sát nội bộ**, không phải tên metric mặc định của MongoDB/Redis/Cassandra/Neo4j. Đặc biệt không tạo metric replication lag theo giây cho Cassandra bằng phép ước lượng võ đoán. Với các hệ có cơ chế đo khác nhau, giữ metric gốc kèm mô tả semantics và chỉ chuẩn hóa khi thực sự cùng ý nghĩa.

Ví dụ truy vấn PromQL khi đã có các metric đề xuất:

~~~promql
# Mức lag lớn nhất trong từng cluster; chỉ với engine có gauge seconds hợp lệ.
max by (engine, cluster) (
  nosql_replica_lag_seconds
)

# Tốc độ sự kiện áp lực bộ nhớ theo node.
sum by (engine, cluster, node, type) (
  rate(nosql_memory_pressure_events_total[5m])
)

# Độ lệch phân phối do collector đã tổng hợp theo node/shard/slot.
max by (engine, cluster, scope) (
  nosql_hotspot_skew_ratio
)
~~~

Nếu dựa vào exporter hiện có, phải kiểm tra lại tên metric, đơn vị và label với phiên bản đang chạy. Với alert kiểu kết hợp, dùng cùng cửa sổ thời gian, định nghĩa rõ khi thiếu metric và không mặc định xem dữ liệu missing là “0 lag”.

## 8. Runbook ứng phó và thứ tự kiểm tra

Khi cảnh báo xuất hiện, thực hiện một quy trình có thể tái lập:

1. **Đánh giá tác động:** tỷ lệ lỗi, p95/p99, số request đang chờ, khách hàng/endpoint bị ảnh hưởng, mức độ stale so với SLO. Ghi thời gian bắt đầu sự cố.
2. **Khoanh phạm vi:** cluster, node/shard/slot/partition, datacenter và vai trò; vấn đề toàn cụm hay chỉ một nhóm khóa/đường đọc?
3. **Chọn tín hiệu chủ đạo:** replication lag/backlog, memory/eviction/GC hay skew/hot key; kiểm tra các tín hiệu còn lại để tìm quan hệ nhân quả.
4. **Đối chiếu thay đổi:** deploy, cấu hình pool, read/write concern, retry, index, TTL, khối lượng dữ liệu, batch job, node restart, failover, backup/compaction.
5. **Hành động có kiểm soát:** giảm nguồn tải hoặc retry không cần thiết; sửa truy vấn/index; điều chỉnh dữ liệu/partition key; thay đổi memory/cache hoặc mở rộng tài nguyên **sau khi** xác định bottleneck. Xem xét yêu cầu nhất quán trước khi đổi đường đọc.
6. **Xác minh:** cùng workload, cùng cửa sổ và cùng metric; quan sát queue giảm, replica bắt kịp, eviction/GC giảm, p99 và tỷ lệ lỗi hồi phục.
7. **Lưu bằng chứng:** run ID, đồ thị trước/sau, trace/query shape (đã ẩn dữ liệu nhạy cảm), cấu hình, nguyên nhân kết luận và điều kiện khiến sự cố có thể tái diễn.

Những hành động dễ làm mất giá trị phép đo hoặc tăng rủi ro cần được tránh: restart toàn cụm chỉ vì một metric tăng; thêm kết nối/trình retry khi server đã nghẽn; đổi consistency để làm “lag hết” nhưng nghiệp vụ không còn đủ độ mới; chạy full scan hay profiler nặng đúng lúc production đã quá tải.

### Dùng công cụ nào để tra số liệu?

| Hệ | Nguồn thực hành | Lưu ý |
| --- | --- | --- |
| MongoDB | Metric driver Java, replica set status, serverStatus, explain/query profiler có chọn lọc | Quyền truy cập và chi phí profiler; đối chiếu primary/secondary, sharded hoặc standalone |
| Redis | INFO replication/memory/stats/commandstats, latency observations, client metrics và slot mapping | Đọc trên từng node; không quét key toàn bộ production khi đang nghẽn |
| Cassandra | Driver metrics, JMX/Prometheus exporter, nodetool status/tpstats/netstats/compactionstats/tablestats | Tách coordinator/replica, keyspace/table, DC và consistency; không suy “lag giây” từ node UP |
| Neo4j | Driver/connection metrics, query log, cluster state/transaction apply metrics (nếu hỗ trợ), PROFILE/EXPLAIN | Tên công cụ/metric tùy edition/version; cân nhắc chi phí PROFILE trên query lớn |

## 9. Bài thực hành có kiểm chứng

**Bối cảnh:** một ứng dụng Java dùng Redis làm cache và MongoDB lưu dữ liệu sản phẩm. Tải đọc tăng trong giờ cao điểm; có một nhóm sản phẩm phổ biến và một Redis replica dùng để phục vụ một số đường đọc. Mục tiêu là **phân biệt hot key, áp lực bộ nhớ và replication lag**, đồng thời xác nhận ảnh hưởng thực tế đến API.

**Chuẩn bị:** môi trường thử nghiệm cô lập, bộ dữ liệu tổng hợp, phân bố hot/cold key biết trước, dashboard cho API/driver/Redis/MongoDB và cách đánh dấu phiên bản ghi để thử read freshness. Ghi rõ cấu hình Redis maxmemory/eviction policy, replica topology, MongoDB read preference/concern, connection pool và retry.

**Các bước:**

1. **Baseline:** tạo 15 phút tải ổn định; ghi API p50/p95/p99, error, cache hit, Redis per-node ops, memory, eviction, replication offset và MongoDB read/s.
2. **Tạo điểm nóng:** tăng tỷ lệ đọc một nhóm key nhưng giữ tổng request/s gần như cũ; kiểm tra node nào nhận tải dồn, queue/CPU/p99 thay đổi ra sao. Nếu không có skew, điều chỉnh giả định và kiểm tra lại cách định tuyến key.
3. **Tạo áp lực cache có kiểm soát:** tăng working set hoặc thay TTL trong môi trường thử; theo dõi used_memory/maxmemory, evictions, hits/misses, read I/O và latency. Không cho workload làm OOM hệ thống dùng chung.
4. **Đo nhân bản:** thực hiện các lần ghi canary có version; đọc qua đường primary/replica theo cấu hình rõ ràng; ghi thời gian replica thấy version và đối chiếu offset gap, trạng thái kết nối. Không dùng thời gian kể từ lần ghi cuối làm lag nếu không phát sinh ghi mới.
5. **Tổng hợp và sửa:** tạo bảng quan sát ba loại tín hiệu, chọn một bottleneck có bằng chứng, thử một thay đổi kỹ thuật và đo lại cùng workload. Ghi tác động tới consistency và tính đúng dữ liệu.

Ví dụ bảng báo cáo kết quả:

| Lượt đo | API p99 | Redis hot node ops/s | Eviction/s | Offset gap | Nhận định bước đầu |
| --- | ---: | ---: | ---: | ---: | --- |
| Baseline | 50 ms | 1.000 | 0 | 0 B | Chưa thấy áp lực |
| Nhóm key nóng | 170 ms | 4.500 | 0 | 2 MB | Kiểm tra skew và CPU node |
| Working set lớn | 290 ms | 4.500 | 500 | 12 MB | Có thêm memory/cache pressure; cần kiểm tra replication |

Các số **chỉ là ví dụ minh họa**, không xác nhận quan hệ nhân quả. Offset gap 12 MB không đồng nghĩa một độ trễ thời gian cố định; eviction/s tăng cũng không tự chứng minh OOM. Cần thêm trace/driver latency, cache hit, CPU/I/O, progression của offset và canary data freshness để xác minh.

**Đầu ra yêu cầu:** sơ đồ topology và đường đọc/ghi, bảng metric có nguồn/đơn vị/ngưỡng, biểu đồ theo thời gian, phân bố tải giữa node, kết quả đọc canary, một giả thuyết được kiểm tra và báo cáo trước/sau. Với Cassandra hoặc Neo4j, điều chỉnh phép thử đúng kiến trúc tương ứng; không sao chép logic offset của Redis cho những hệ không có cùng semantics.

### Câu hỏi tự kiểm tra

1. Vì sao chỉ nhìn “thời gian từ lần giao tiếp cuối của Redis replica” chưa thể xác nhận dữ liệu bị trễ bao nhiêu giây?
2. Vì sao Cassandra cần kiểm tra consistency, hints/repair và kết quả canary thay vì một metric primary–secondary lag chung?
3. Khi Redis used_memory gần maxmemory nhưng không có eviction hay lỗi và latency ổn định, có đủ bằng chứng để kết luận memory pressure không?
4. CPU toàn cluster dưới 50% có loại trừ khả năng hot shard/partition không? Cần metric nào để kiểm chứng?
5. Vì sao việc thêm connection pool hoặc retry có thể làm tình trạng hot partition trở nên nặng hơn?
6. Khi Neo4j traversal chậm ở một loại truy vấn, điều gì giúp phân biệt node/relationship nóng với query plan thiếu index?
7. Làm thế nào đo đọc cũ ở cấp ứng dụng mà không phụ thuộc vào đồng hồ không đồng bộ giữa các máy?

Để phát hiện và xử lý ba vấn đề này, hãy gắn mỗi tín hiệu với **một định nghĩa đo được, một đối tượng cụ thể (node/replica/partition), một khoảng thời gian và một tác động tới SLO**. Khi kết hợp số liệu từ ứng dụng Java, driver và engine đúng cách, nhóm vận hành có thể xác định nguyên nhân nghẽn, tránh thay đổi cấu hình theo suy đoán và kiểm chứng hiệu quả sửa chữa trên MongoDB, Redis, Cassandra và Neo4j.
