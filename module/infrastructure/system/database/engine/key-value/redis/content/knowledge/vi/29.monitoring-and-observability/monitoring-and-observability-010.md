# Đối chiếu số liệu máy khách, Redis và hệ điều hành

Một API Java dùng Redis có thể báo **p99 120 ms** trong khi Redis SLOWLOG hầu như trống và CPU Redis không cao. Điều đó không mâu thuẫn: thời gian nhìn thấy ở client bao gồm cả chờ connection, serialization, hàng đợi phía ứng dụng, network RTT, Redis server execution, đọc response và deserialization. Ngược lại, Redis có thể báo CPU cao nhưng API chưa chậm vì cache cục bộ hoặc pipeline đang che giấu một phần vấn đề.

Để điều tra hiệu năng Redis đáng tin cậy, phải **đối chiếu cùng thời điểm và cùng đối tượng** giữa ba tầng: **máy khách (Java/Lettuce/Jedis/Spring Data Redis)**, **Redis instance hoặc shard**, và **hệ điều hành/container/hạ tầng mạng**. Đọc một biểu đồ riêng lẻ dễ dẫn đến nhầm nguyên nhân, như tăng timeout Java khi Redis đang thiếu RAM, hoặc nâng CPU máy chủ trong khi nút thắt nằm ở connection pool.

Bài thuộc chương **Quan sát vận hành** của module Redis, nối với kiến thức thiết kế key, TTL/eviction, cache, replication, Redis Cluster, Java client và chẩn đoán hiệu năng. Trọng tâm là xây **bằng chứng có thể kiểm tra**: đo đúng định nghĩa, so cùng khoảng thời gian, nối request/command với node, xem độ lệch timestamp, loại bỏ nhiễu rồi mới thay cấu hình.

## 1. Mục tiêu học tập

Sau bài này, người đọc có thể:

1. Phân biệt **end-to-end client latency**, **server execution time** và **network/queue time**.
2. Đọc các chỉ số Redis qua **INFO**, **LATENCY**, **SLOWLOG**, **CLIENT LIST** và **COMMANDSTATS**.
3. Đối chiếu CPU, RAM/RSS, disk I/O, network throughput và TCP retransmission của host/container.
4. Tính tốc độ từ **delta counter**, không nhầm số tích lũy với số liệu trong một phút.
5. So sánh **p50/p95/p99** đúng cách và tránh phép trừ/cộng percentile sai.
6. Gắn nhãn **node, shard, primary/replica, command, connection và failover** để không ghép sai số liệu.
7. Phân biệt số request HTTP, số Redis commands và lượt lookup cache.
8. Chẩn đoán bottleneck ở connection pool, network, Redis CPU, large key, eviction, fork/fsync hoặc replication.
9. Hiểu vì sao **SLOWLOG rỗng không chứng minh end-to-end latency thấp**.
10. Xây dashboard và cảnh báo phản ánh tác động người dùng cùng các chỉ báo nguyên nhân.
11. Thêm đo lường vào Java/Spring Data Redis mà không tạo label cardinality quá cao.
12. Viết runbook điều tra và bài thực hành có thể lặp lại trên Redis local/staging.

## 2. Ba tầng phải quan sát cùng nhau

~~~mermaid
flowchart LR
    U["HTTP request / job"] --> J["Java client: pool, queue, serializer"]
    J --> N["TCP/TLS/network"]
    N --> R["Redis server: event loop, commands"]
    R --> S["OS/container: CPU, RAM, disk, NIC"]
    R --> N
    N --> J
    J --> U
~~~

| Tầng | Câu hỏi cần trả lời | Ví dụ đo |
| --- | --- | --- |
| **Ứng dụng Java** | Người dùng chờ bao lâu? Chờ ở đâu? | API latency, Redis call timer, pool wait, timeout/retry, in-flight |
| **Redis** | Server xử lý gì, áp lực gì, kết quả ra sao? | INFO, commandstats, SLOWLOG, LATENCY, connected_clients, hit/miss |
| **Hệ điều hành** | Tiến trình có thiếu tài nguyên hay bị mạng/disk giới hạn? | CPU per core, run queue, RSS/cgroup, disk await, NIC drops/retransmits |
| **Điều phối/topology** | Thao tác chạy trên node nào? Có failover hoặc reshard không? | Node ID, role, slot, topology, deployment events |

Một biểu đồ **Redis instantaneous_ops_per_sec** không đại diện toàn bộ API throughput. Ngược lại, API p99 không đủ cho biết Redis bị chậm ở lệnh nào.

### 2.1. Nhận diện đối tượng đo

Redis deployment có thể gồm:

- Nhiều **Java pods** và pools khác nhau.
- Redis primary và replicas phục vụ loại read khác nhau.
- Nhiều **Cluster shards** có mức tải chênh lệch.
- Managed Redis có host telemetry khác Redis local.
- Sidecar/proxy/TLS gateway nằm giữa app và Redis.
- Failover hoặc thay đổi cấu hình trong khoảng điều tra.

Mỗi mẫu số liệu cần ngữ cảnh tối thiểu: **environment, cluster, node, role, availability zone, timestamp, version** và request path.

### 2.2. Trùng thời gian chưa chứng minh nhân quả

Nếu p99 tăng cùng lúc Redis CPU tăng, cần kiểm tra request đó có gọi node CPU cao không, API latency tăng trước hay sau CPU, traffic có thay đổi và có deployment nào vừa diễn ra.

**Correlation gợi ý giả thuyết; tracing, kiểm thử có kiểm soát và nhiều nguồn số liệu độc lập mới giúp xác nhận nguyên nhân.**

## 3. Phân rã độ trễ nhìn từ client

Một Redis call có thể được ước lượng:

\[
T_{\mathrm{client}}\approx
T_{\mathrm{pool}}+
T_{\mathrm{serialization}}+
T_{\mathrm{network\ request}}+
T_{\mathrm{server}}+
T_{\mathrm{network\ response}}+
T_{\mathrm{decode}}+
T_{\mathrm{other}}
\]

Đây là **mô hình chẩn đoán**, không phải phép phân tách tự động của một Redis command. Các giai đoạn có thể chồng lấn với event loop, async API hoặc pipelining.

Ví dụ GET trong Java:

~~~text
Chờ connection pool:          35 ms
Serialize/key building:        2 ms
Network + proxy/TLS:          14 ms
Redis server execution:        0.2 ms
Decode/processing:             1 ms
Scheduling khác:               4 ms
Tổng client thấy:            ~56.2 ms
~~~

Nếu chỉ nhìn server execution **0,2 ms**, dễ kết luận Redis không chậm dù client chờ hơn 50 ms ở những nơi khác.

### 3.1. Đo quanh RedisTemplate chưa đủ phân chia giai đoạn

~~~java
long start = System.nanoTime();
String value = redis.opsForValue().get(key);
long nanos = System.nanoTime() - start;
~~~

Phép đo này bao gồm nhiều thành phần client và mạng. Nó **không chỉ đo thời gian Redis thực thi GET**; muốn chi tiết hơn cần driver metrics, pool wait, network và server metrics.

### 3.2. API latency có thể khác Redis latency rất xa

Một HTTP request có thể xác thực token, gọi Redis GET, cache miss rồi truy vấn SQL, gọi service khác và serialize JSON. Redis GET 2 ms nhưng database fallback 200 ms thì HTTP p99 cao không phải do Redis execution.

Ngược lại, HTTP request gọi Redis 100 lần tuần tự, mỗi call 2 ms, có thể tạo tổng chờ khoảng 200 ms dù không có lệnh nào riêng lẻ chậm.

### 3.3. Không trừ các p99 để suy ra p99 còn lại

Sai:

~~~text
p99(client) = 100 ms
p99(Redis execution) = 5 ms
=> p99(network) = 95 ms
~~~

**Không hợp lệ thống kê:** p99 của tổng không bằng tổng p99 của thành phần; percentile có thể lấy từ **những request khác nhau**. Nếu cần phân rã, dùng spans/timeline của cùng call hoặc ước lượng có điều kiện rõ ràng.

## 4. Chọn bộ metric tối thiểu ở Java

| Nhóm | Metric/đặc tính | Ý nghĩa |
| --- | --- | --- |
| End-to-end | HTTP request duration histogram | Tác động người dùng |
| Redis client | Duration theo command/call | Đường Redis nào chậm |
| Errors | Timeout, reset, MOVED/ASK, protocol/auth errors | Phân biệt thất bại |
| Retries | Retry count và duration | Vấn đề bị che khi cuối cùng thành công |
| Connection | Active/idle/pending, acquire wait | Đánh giá pool |
| Concurrency | In-flight commands, event-loop queue | Áp lực phía client |
| Data | Payload bytes, key group, cache hit/miss | Large value và cache storm |
| Routing | Node, role, AZ, slot group | Xác định shard |
| JVM | GC pauses, heap/off-heap, CPU | Tránh đổ mọi spike cho Redis |

### 4.1. Tag theo command/key group, không theo key

Nhãn tốt:

~~~text
command=GET
key_group=profile-cache
result=hit
node_role=primary
~~~

Nhãn có hại:

~~~text
key=user:549823234:profile
request_id=fa92...
email=person@example.com
~~~

Không đưa key/user ID cụ thể vào **metric labels** vì tạo cardinality cực cao và có thể lộ dữ liệu. Chỉ dùng log/trace được kiểm soát truy cập, sampling nếu thực sự cần.

### 4.2. Tách Redis GET và database fallback

Đo tối thiểu:

1. Redis GET duration.
2. SQL/database fallback duration khi cache miss.
3. HTTP handler duration.
4. Số lần mỗi branch được gọi.

Nếu chỉ đo Redis timer, cache miss có thể rất nhanh trong Redis trong khi request tổng rất chậm.

### 4.3. Timeout phải có ngữ cảnh

Timeout Java có thể do pool, TCP connect/TLS handshake, Redis reply, packet loss, event loop block, failover hoặc retry. Không gán mọi timeout vào nhãn **redis_server_slow**.

## 5. INFO Redis: nguồn số liệu phía server

~~~bash
redis-cli INFO
redis-cli INFO server
redis-cli INFO clients
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli INFO memory
redis-cli INFO cpu
redis-cli INFO persistence
redis-cli INFO replication
redis-cli INFO keyspace
redis-cli INFO latencystats
~~~

Sections và fields có thể khác theo Redis version và dịch vụ managed. Không giả định mọi server luôn có đầy đủ cùng tập field.

### 5.1. Ghép section với triệu chứng

| Triệu chứng | Redis INFO nên xem | Số liệu ngoài Redis |
| --- | --- | --- |
| GET p99 tăng | stats, commandstats, latencystats, clients | Java timer/pool, RTT, CPU |
| Timeout tăng | clients, stats, replication, cpu | TCP retransmits, JVM event loop |
| Cache miss tăng | stats, keyspace, memory | App hit/miss, SQL QPS, TTL |
| Redis CPU tăng | cpu, commandstats, stats | Host CPU, run queue, traffic |
| RSS cao | memory, clients | cgroup, fragmentation |
| Writes chậm từng đợt | persistence, cpu, memory | Disk await/fsync, fork/COW |
| Replica stale | replication, stats | Network, read routing |
| Một shard lỗi | per-node INFO, Cluster topology | Shard routing/node metrics |

### 5.2. INFO thay đổi theo phiên bản

Monitoring phải parse theo **field name**, không theo số thứ tự dòng. Field không hiện diện cần báo **UNKNOWN**, không được tự gán 0.

### 5.3. Quyền và bảo mật

INFO, LATENCY và SLOWLOG thuộc nhóm lệnh chẩn đoán cần quyền Redis/ACL thích hợp. Không cấp quyền quản trị rộng cho mọi Java service chỉ để thu metric; không để credentials trong script hoặc log công khai.

## 6. Counter, gauge, histogram và đơn vị

| Loại | Ví dụ | Đọc đúng |
| --- | --- | --- |
| **Counter** | total_commands_processed, keyspace_misses, evicted_keys | Lấy delta/rate |
| **Gauge** | connected_clients, used_memory, master_repl_offset | Xem trạng thái/xu hướng |
| **Histogram** | Client duration buckets | Tính percentile/SLO cùng cửa sổ |

### 6.1. Counter thành tốc độ

\[
r\approx\frac{C(t_2)-C(t_1)}{t_2-t_1}
\]

Ví dụ:

~~~text
total_commands_processed tại 10:00 = 5,000,000
total_commands_processed tại 10:01 = 5,180,000
Delta = 180,000 commands / 60 giây
=> 3,000 commands/s
~~~

Không đọc **5.180.000** thành 5 triệu commands/s.

### 6.2. Counter reset sau Redis restart

Sau restart, counter có thể về 0. Không dùng delta âm làm tốc độ âm; đánh dấu restart/role change và dùng hàm rate có khả năng xử lý reset.

### 6.3. Gauge cần gắn với node

Nếu cộng used_memory cả primary và replica, có thể đếm cùng dataset nhiều lần. Con số vẫn hữu ích cho tổng RAM vận hành nhưng không phải dung lượng dữ liệu duy nhất của Cluster.

### 6.4. Kiểm tra đơn vị trước khi ghép

- **aof_current_size**, **total_net_input_bytes**: bytes.
- **instantaneous_input_kbps**: tốc độ kilobytes/s theo cách Redis báo, không tự hiểu là kilobits/s.
- **SLOWLOG execution duration**: microseconds.
- **LATENCY event monitor**: thường milliseconds.
- **Java/Micrometer Timer**: đơn vị tùy API/exporter, metric convention thường seconds.
- **CPU 100%**: có thể tương đương một logical core tùy nguồn, không phải cả host.

## 7. Căn chỉnh thời điểm và cửa sổ

~~~text
10:15:00    Java p99 GET bắt đầu tăng
10:15:02    Redis fork event xuất hiện
10:15:04    OS run queue tăng
10:15:06    Disk await tăng
10:15:20    Java timeout tăng
~~~

Cần biết timezone, clock skew và sampling interval trước khi kết luận chuỗi nguyên nhân.

### 7.1. Đồng bộ đồng hồ

- NTP/chrony hoặc cơ chế đồng bộ thời gian cloud phù hợp.
- Timestamps lưu nhất quán, thường theo UTC.
- Logs có timezone và độ phân giải đủ.
- Traces có request/span IDs và thời điểm hợp lý.
- Ghi annotation triển khai, failover, GC pause, cấu hình thay đổi.

### 7.2. Scrape interval che spike ngắn

Spike 2 giây có thể không xuất hiện trong gauge scrape mỗi 60 giây. SLOWLOG/LATENCY logs có thể giúp bổ sung, nhưng không có công cụ nào tự tái dựng mọi request đã diễn ra.

Chọn scrape interval đủ cho SLO mà không tăng chi phí thu thập vô hạn.

### 7.3. Cùng cửa sổ chưa đủ nếu khác tập mẫu

Java p99 trên 100.000 GET không so trực tiếp với Redis commandstats chung gồm MGET/HGETALL/SET. Khi được, lọc theo **command, node/shard và operation**, rồi so đúng cùng khoảng.

## 8. Một HTTP request không bằng một Redis command

Giả sử một API gọi:

~~~text
1 GET session
1 MGET 20 product keys
1 HGETALL user profile
2 SET cache updates
~~~

Redis nhận **5 commands**, nhưng có thể lookup nhiều hơn 5 keys. Với client-side cache, có request thậm chí không gọi Redis.

| Đại lượng | Tầng đo | Không nên suy ra |
| --- | --- | --- |
| HTTP RPS | Gateway/Java | Bằng Redis ops/s |
| Redis commands/s | INFO stats | Bằng key lookups/s |
| Redis keyspace hits/misses | Redis lookup stats | Bằng HTTP cache hit ratio |
| Java Redis calls/s | Client code | Bằng server commands/s khi có retry |
| Socket packets/s | OS | Bằng commands/s |
| Reply bytes/s | Redis/OS | Bằng requests/s |

### 8.1. Pipeline và batch

Pipelining gửi nhiều commands trước khi chờ từng reply để giảm chi phí RTT. Nó không biến 100 GET thành một server command: Redis vẫn xử lý các commands.

MGET là **một command** trả nhiều values, có thể tăng CPU và reply bytes so với GET một giá trị nhỏ.

### 8.2. Retry storm

Một HTTP request timeout rồi retry GET ba lần tạo nhiều Redis attempts. Redis QPS tăng nhưng không nhất thiết số người dùng tăng. Đo **attempts, retries, success rate và logical request IDs**.

### 8.3. Cache miss có thể làm Redis nhẹ nhưng database nặng

Một key bị evict khiến Redis trả nil nhanh; SQL fallback phải làm việc nhiều. Đó là lý do phải đo Redis miss, application cache miss và database QPS cùng lúc.

## 9. Percentile, histogram và SLO

~~~text
GET p50  = 1.5 ms
GET p95  = 8 ms
GET p99  = 90 ms
GET mean = 4 ms
~~~

Average 4 ms không cho biết 1% đuôi phân phối có thể rất chậm.

### 9.1. p99 không phải request chậm nhất

Với 10.000 calls, p99 xấp xỉ ngưỡng ở vị trí 9.900 khi sắp theo latency; vẫn có khoảng 100 calls có thể chậm hơn.

### 9.2. Sample size thấp làm p99 nhiễu

Nếu shard có 30 calls mỗi phút, p99 gần như một quan sát cực đại. Chọn cửa sổ phù hợp và luôn hiển thị **sample count**.

### 9.3. Redis server percentile khác client percentile

Redis INFO latencystats hoặc SLOWLOG nhìn thời gian ở server; client histogram đo thời gian từ Java. Chúng có **ranh giới đo khác nhau** nên chênh lệch lớn chưa phải lỗi metric.

### 9.4. Không lấy trung bình p99 từ shards

~~~text
Shard A: p99 = 5 ms,   100 calls
Shard B: p99 = 80 ms, 100000 calls
~~~

Không dùng trung bình hai p99 làm p99 toàn Cluster. Muốn tính tổng phải hợp nhất **histograms/raw samples đúng nhãn và cùng định nghĩa**; chỉ có các percentile rời rạc thì không thể dựng lại chính xác p99 tổng.

## 10. LATENCY monitor: bằng chứng về các sự kiện làm Redis bị gián đoạn

Redis có cơ chế **latency monitor** ghi nhận những sự kiện nội bộ vượt ngưỡng, chẳng hạn fork và các tác vụ persistence theo phiên bản.

~~~bash
redis-cli CONFIG GET latency-monitor-threshold
redis-cli LATENCY LATEST
redis-cli LATENCY DOCTOR
redis-cli LATENCY HISTORY fork
~~~

### 10.1. latency-monitor-threshold

Ngưỡng được cấu hình theo **milliseconds**. Giá trị **0** thường tắt latency monitor truyền thống. Một ngưỡng cao có thể bỏ sót spike nhỏ nhưng quan trọng với API p99 SLO thấp.

Trong production, không tự thay ngưỡng bằng CONFIG SET khi chưa có kế hoạch. Ghi lại cấu hình hiện tại, phiên bản và thời gian quan sát.

### 10.2. LATENCY LATEST không phải histogram GET

LATENCY LATEST có thể cho biết loại sự kiện, thời điểm gần nhất và độ trễ ghi nhận; nó **không phải p99 của toàn bộ GET/SET**. Nếu lịch sử rỗng, không suy ra Java calls luôn nhanh.

### 10.3. LATENCY DOCTOR đưa gợi ý

LATENCY DOCTOR phân tích event history và đưa khuyến nghị. Cần xác nhận bằng INFO persistence, host CPU/disk, SLOWLOG và traces; không xem lời khuyên là root cause đã được chứng minh.

### 10.4. Không reset metric trong incident

Các lệnh reset latency history hoặc SLOWLOG có thể xóa bằng chứng. Chỉ sử dụng khi quy trình điều tra/đo kiểm đã cho phép và đã lưu dữ liệu cần thiết.

## 11. SLOWLOG: thời gian thực thi tại server, không phải RTT

SLOWLOG ghi commands có thời gian **execution phía Redis** vượt ngưỡng, không đo network I/O hay thời gian Java chờ pool.

~~~bash
redis-cli CONFIG GET slowlog-log-slower-than
redis-cli CONFIG GET slowlog-max-len
redis-cli SLOWLOG LEN
redis-cli SLOWLOG GET 20
~~~

### 11.1. Ngưỡng dùng microseconds

~~~conf
slowlog-log-slower-than 10000
~~~

Thường có nghĩa **10.000 microseconds = 10 ms**. Không nhầm với 10 giây. Cấu hình **-1** thường tắt ghi; **0** có thể ghi mọi command và gây overhead đáng kể.

### 11.2. Vì sao SLOWLOG trống nhưng Java p99 vẫn 80 ms?

~~~text
Java client duration:      80 ms
Redis command execution: 0.2 ms
Slowlog threshold:         10 ms
Slowlog entry:             không có
~~~

Chậm có thể nằm ở pool, network, proxy, JVM scheduling hoặc decode. SLOWLOG trống chỉ giúp loại trừ **một số server commands vượt ngưỡng**, không loại bỏ bottleneck khác.

### 11.3. SLOWLOG cũng không ghi mọi gián đoạn

Fork, fsync, CPU scheduling, network output buffers và client deserialization có thể gây tail latency mà không thể hiện đúng như một command slowlog dài. Kết hợp LATENCY monitor và OS metrics.

### 11.4. Bảo mật SLOWLOG

Thông tin command arguments có thể chứa key names, tokens hoặc dữ liệu nhạy cảm. Không đăng nguyên log lên ticket công khai; cần ACL, redaction và retention.

### 11.5. MONITOR không nên dùng thường xuyên ở production

**MONITOR** có thể phát dòng lệnh liên tục và tạo tải đáng kể, đặc biệt trên Redis đang bận. Nó không phải hệ thống tracing lâu dài; ưu tiên commandstats, sampling traces và telemetry ứng dụng. Nếu thực sự cần, chỉ dùng trong lab hoặc cửa sổ kiểm tra được phê duyệt.

## 12. COMMANDSTATS và LATENCYSTATS: command nào gây tải?

~~~bash
redis-cli INFO commandstats
redis-cli INFO latencystats
redis-cli CONFIG GET latency-tracking
redis-cli CONFIG GET latency-tracking-info-percentiles
~~~

Một ví dụ INFO commandstats giả định:

~~~text
cmdstat_get:calls=500000,usec=950000,usec_per_call=1.90
cmdstat_hgetall:calls=15000,usec=360000,usec_per_call=24.00
cmdstat_set:calls=300000,usec=810000,usec_per_call=2.70
~~~

Có thể có **calls**, **usec**, **usec_per_call**, **rejected_calls**, **failed_calls** tùy phiên bản.

### 12.1. Microseconds per call là trung bình, không phải p99

Một command average 2 microseconds vẫn có thể đôi lúc tốn 20 ms. Cần histogram, slowlog và timeline để nhìn tail.

### 12.2. Tổng command CPU effort theo cửa sổ

\[
\Delta\mathrm{usec}_{command}=
\mathrm{usec}_{t_2}-\mathrm{usec}_{t_1}
\]

Một lệnh rất chậm nhưng hiếm có thể chiếm tổng CPU ít hơn triệu GET nhỏ. Xem tổng command microseconds và call rate.

Không đồng nhất tổng command microseconds với toàn bộ process CPU time: Redis có background tasks, I/O, expiration và housekeeping.

### 12.3. latencystats có phạm vi riêng

Ở những version hỗ trợ, **INFO latencystats** cho phép đọc percentile server-side theo command khi **latency-tracking** được bật và cấu hình phù hợp. Chúng **không phải** client end-to-end percentiles.

### 12.4. Command bị reject và command failed

Một command có thể bị từ chối trước khi chạy hoặc được chạy và trả lỗi. Java error rate tăng nhưng Redis CPU thấp có thể liên quan ACL/WRONGTYPE/OOM/Cluster state, không phải server execution chậm.

## 13. CLIENT LIST và connection pool

~~~bash
redis-cli INFO clients
redis-cli CLIENT LIST TYPE NORMAL
redis-cli INFO stats
~~~

Một dòng ví dụ giả định:

~~~text
id=101 addr=10.0.1.5:42138 age=100 idle=0
flags=N db=0 qbuf=0 obl=0 oll=4 omem=98304
cmd=get
~~~

| Field | Ý nghĩa |
| --- | --- |
| **id/addr** | Connection ID và endpoint |
| **age/idle** | Tuổi/độ rảnh của connection |
| **flags** | Loại/trạng thái connection |
| **qbuf** | Input query buffer |
| **obl** | Phần output buffer |
| **oll** | Số output list nodes |
| **omem** | Output buffer memory |
| **cmd** | Command gần đây |
| **tot-mem** | Tổng client memory nếu hỗ trợ |

### 13.1. connected_clients cao chưa chắc là leak

Tổng nhiều Java pods với pool của mỗi pod và Redis connections phục vụ replication/monitoring có thể làm số connection lớn. So với thiết kế và giới hạn **maxclients**, không kết luận từ một số tuyệt đối.

### 13.2. Output buffer tăng do client nhận chậm

Nếu một client không đọc reply đủ nhanh, Redis có thể giữ replies. **omem/oll tăng kéo dài** gợi ý network/driver/output bottleneck, ví dụ HGETALL trả giá trị rất lớn.

Cần đo buffer **nhiều thời điểm**, ghép reply bytes, route và network; một snapshot omem cao chỉ là dấu hiệu.

### 13.3. Chờ pool ở Java có thể vô hình đối với Redis

Java giữ chỉ 8 connections nhưng 200 threads đang chờ acquire. Redis vẫn nhìn 8 clients bình thường trong khi acquire wait p99 cao. Chỉ JVM mới đo được active/idle/pending/acquire latency.

### 13.4. Lỗi tạo kết nối mới

Kiểm tra:

~~~bash
redis-cli CONFIG GET maxclients
redis-cli INFO clients
redis-cli INFO stats
~~~

Ghép **rejected_connections**, TCP connect errors, file descriptor limits, listen backlog và TLS handshake errors. Tăng maxclients không tự sửa giới hạn open files hoặc RAM.

## 14. Mạng: RTT, bandwidth, packet drops

Một GET nhỏ thường nhạy với RTT và số vòng khứ hồi. Một MGET trả vài MB nhạy với throughput, TCP buffering, serialization và decode.

~~~bash
redis-cli INFO stats
redis-cli INFO clients
~~~

Các trường điển hình:

| Field | Ý nghĩa |
| --- | --- |
| **total_net_input_bytes** | Tổng bytes Redis nhận |
| **total_net_output_bytes** | Tổng bytes Redis gửi |
| **instantaneous_input_kbps** | Tốc độ inbound theo Redis |
| **instantaneous_output_kbps** | Tốc độ outbound theo Redis |
| **rejected_connections** | Kết nối bị từ chối |
| **total_connections_received** | Tổng số kết nối từng được nhận |

### 14.1. Redis bytes khác NIC bytes

NIC counters còn bao gồm TCP/IP, packet retransmits, traffic ứng dụng khác, proxy và TLS; không nhất thiết cùng phạm vi bytes Redis INFO ghi nhận.

### 14.2. RTT khác throughput

~~~text
Network RTT = 15 ms
100 GET tuần tự, mỗi GET cần một round trip
RTT budget lý thuyết ≈ 1,500 ms
~~~

Pipelining có thể giảm chờ tuần tự, nhưng batch quá lớn tạo áp lực memory/output buffers và latency tail. Không chỉ tăng batch cho tới khi throughput tối đa.

### 14.3. Quan sát OS nếu có quyền

Ví dụ Linux read-only:

~~~bash
ss -ti
ip -s link
sar -n DEV,TCP,ETCP 1 5
~~~

Một số container hoặc managed Redis không có công cụ/quyền này. Khi đó sử dụng node exporter, cloud network monitoring hoặc số liệu từ cả hai đầu connection.

### 14.4. Suy luận từ retransmits

Java p99 tăng đồng thời TCP retransmit và RTT tăng, trong khi Redis execution latency ổn định, là bằng chứng hỗ trợ giả thuyết network. Nhưng cần kiểm tra route/proxy/host để định vị hop lỗi, không tự kết luận Redis node gây mất gói.

## 15. CPU: một core nóng trong khi host vẫn còn rảnh

Redis thực thi nhiều commands trên main execution thread. Những phiên bản khác nhau có I/O threads và background tasks/processes, nên không thể nói Redis chỉ dùng một CPU core cho mọi hoạt động.

~~~bash
redis-cli INFO cpu
redis-cli INFO stats
redis-cli INFO commandstats
~~~

### 15.1. CPU counters

Các field thường gặp:

~~~text
used_cpu_sys
used_cpu_user
used_cpu_sys_children
used_cpu_user_children
~~~

Lấy delta theo khoảng đo. **Children counters** phản ánh công việc background như RDB/AOF; không cộng nhầm làm thời gian Redis command execution.

### 15.2. Host 20% CPU vẫn có thể nghẽn main thread

Host 8 cores báo CPU tổng 20% nhưng Redis main thread gần hết một core. Một large command/hot key có thể khiến các requests khác xếp hàng.

Ghép CPU từng thread/process, Redis commandstats và p99. Không chỉ tăng số core rồi kỳ vọng single-thread command throughput tăng tuyến tính.

### 15.3. Công cụ Linux đọc-only nếu có quyền

~~~bash
top -H -p <redis-pid>
pidstat -u -t -p <redis-pid> 1 5
vmstat 1 5
~~~

Các container hoặc managed services có thể không hỗ trợ. Khi đó dùng host/cloud telemetry.

### 15.4. CPU throttling trong container

Pod Redis có CPU quota thấp có thể chịu **CFS throttling** ngay cả khi node còn CPU. Ghép container CPU throttling với Redis command latency, không chỉ CPU tổng host.

### 15.5. Command mix quan trọng hơn ops/s

30.000 GET nhỏ/s và 500 HGETALL rất lớn/s có đặc tính CPU, network, output buffer khác nhau. Cần thống kê command type, payload và latency.

## 16. Memory, RSS, eviction và OOM

~~~bash
redis-cli INFO memory
redis-cli MEMORY STATS
redis-cli INFO stats
redis-cli INFO keyspace
~~~

| Trường | Câu hỏi |
| --- | --- |
| **used_memory** | Allocator Redis giữ bao nhiêu bytes? |
| **used_memory_rss** | Process có bao nhiêu resident RAM? |
| **maxmemory** | Ngưỡng Redis dùng xét eviction? |
| **maxmemory_policy** | Chính sách allkeys/volatile/noeviction? |
| **mem_fragmentation_ratio** | Có chênh RSS/allocator bất thường? |
| **mem_not_counted_for_evict** | Những buffers không được tính vào eviction? |
| **mem_clients_normal** | Client memory có tăng? |
| **mem_total_replication_buffers** | Replication buffer khi được hỗ trợ? |
| **evicted_keys/expired_keys** | Key biến mất vì memory hay TTL? |
| **keyspace_hits/keyspace_misses** | Lookup hit/miss đổi thế nào? |

### 16.1. maxmemory không phải giới hạn RSS

Redis còn buffers, fragmentation, background fork/COW và overhead:

~~~text
maxmemory               = 2 GiB
used_memory             = 1.95 GiB
used_memory_rss         = 2.70 GiB
container memory limit  = 3 GiB
~~~

RAM thực gần cạn dù used_memory có thể chưa vượt maxmemory. Ghép cgroup memory.current, host pressure và OOMKill count.

### 16.2. Eviction tạo hậu quả phía ứng dụng

Nếu **evicted_keys tăng cùng cache miss, database QPS, API p99**, giả thuyết là Redis thiếu memory → evict → SQL refill chậm. Cần xác nhận cùng key group và thời gian.

Nếu misses tăng nhưng eviction không, xem TTL, cold start, key namespace đổi và application logic.

### 16.3. noeviction/volatile có thể gây OOM

~~~text
OOM command not allowed when used memory > 'maxmemory'.
~~~

Policy volatile không có ứng viên nếu phần lớn dữ liệu không có TTL. Java cần đo **Redis OOM errors**, không chỉ timeouts. Không đổi bừa sang allkeys-lru nếu Redis chứa Streams/idempotency markers không thể mất.

### 16.4. Large key gây áp lực nhiều tầng

HGETALL trên một Hash lớn có thể tăng Redis CPU, network bytes, client output buffers và decode time. Dùng MEMORY USAGE/DB key-size sampling có giới hạn, không dùng KEYS * trên production đang bận.

### 16.5. RSS không nhất thiết giảm ngay sau evict

Allocator có thể giữ các trang RAM; fragmentation làm RSS khác used_memory. Đo xu hướng trong thời gian hợp lý thay vì một snapshot.

## 17. Persistence: fork, fsync và disk I/O

Redis chủ yếu thao tác RAM nhưng RDB/AOF có thể tạo fork/COW, CPU và disk contention.

~~~bash
redis-cli INFO persistence
redis-cli INFO cpu
redis-cli LATENCY LATEST
redis-cli LATENCY DOCTOR
~~~

| Trường | Ý nghĩa |
| --- | --- |
| **rdb_bgsave_in_progress** | BGSAVE đang chạy? |
| **aof_rewrite_in_progress** | AOF rewrite đang chạy? |
| **aof_last_bgrewrite_status** | Kết quả rewrite lần trước |
| **aof_delayed_fsync** | Fsync AOF chậm |
| **latest_fork_usec** | Fork time gần nhất nếu field tồn tại |
| **aof_last_cow_size/rdb_last_cow_size** | COW gần đây khi hỗ trợ |

### 17.1. Background không có nghĩa không ảnh hưởng p99

~~~text
T0: aof_rewrite_in_progress = 1
T0: host disk await tăng
T0: aof_delayed_fsync tăng
T0: Java SET p99 tăng
T1: rewrite kết thúc, latency giảm
~~~

Đây là giả thuyết hợp lý về contention, nhưng cần loại trừ process khác cùng dùng disk, network slowdown hoặc CPU throttling.

### 17.2. Quan sát OS disk nếu có quyền

~~~bash
iostat -xz 1 5
pidstat -d -p <redis-pid> 1 5
~~~

Đo disk await, queue, throughput, utilization và những process dùng volume. **iowait** là số liệu OS/CPU với ngữ nghĩa riêng, không đồng nghĩa chính xác thời gian Redis command chờ fsync.

### 17.3. Không vội đổi appendfsync

Các chế độ **always/everysec/no** có trade-off durability. Hạ yêu cầu fsync chỉ để giảm p99 có thể tăng cửa sổ mất dữ liệu; cần RPO, backup, failover và capacity storage.

## 18. Replication/Cluster: ghép đúng node, role, slot

Redis replication thường bất đồng bộ; replica có thể lag hoặc full resync. Redis Cluster chia dữ liệu theo hash slots trên các primary.

~~~bash
redis-cli INFO replication
redis-cli INFO stats
redis-cli CLUSTER INFO
redis-cli CLUSTER SHARDS
~~~

CLUSTER commands chỉ phù hợp trên Redis Cluster và tùy version/quyền; managed Redis có thể cần provider APIs.

### 18.1. Một số field quan trọng

| Field | Ý nghĩa |
| --- | --- |
| **role** | Primary/replica theo Redis |
| **connected_slaves** | Số replicas kết nối theo field tương thích |
| **master_repl_offset** | Byte offset của primary |
| **slave_repl_offset** | Byte offset replica theo version |
| **master_link_status** | Link tới primary up/down? |
| **master_sync_in_progress** | Đang full sync? |
| **repl_backlog_histlen** | Lịch sử còn trong backlog |
| **sync_full/sync_partial_ok/sync_partial_err** | Counters đồng bộ |

### 18.2. Offset gap không trực tiếp bằng giây stale

Offset là **bytes của replication stream**, không phải thời gian. Muốn đánh giá freshness cần thêm ACK, stream rate, client read routing và kiểm tra dữ liệu ứng dụng.

### 18.3. Một shard lỗi có thể bị che

Bảy primary khỏe và một primary có p99 200 ms sẽ bị che bởi average toàn Cluster. Dashboard cần **worst shards**, max p99 per shard, errors và routing metadata.

### 18.4. MOVED/ASK/TRYAGAIN làm chậm client

Trong reshard/failover, Cluster-aware driver phải redirect/refresh topology. Server execution của từng GET có thể nhanh nhưng Java phải retry, khiến p99 tăng. Đo redirect count, retry duration, reconnect và topology changes.

### 18.5. Full sync dataset lớn sử dụng nhiều tài nguyên

Nếu sync_full tăng cùng Redis fork, network output và p99 tăng, nghi ngờ full sync cạnh tranh CPU/RAM/I/O. Xác nhận tại **node đó** và đo replica network/loading trước khi đổi cấu hình.

## 19. Quy trình điều tra từ triệu chứng đến nguyên nhân

Các bước:

1. **Định nghĩa triệu chứng:** endpoint nào, command nào, SLO, errors, p99?
2. **Chốt thời gian:** bắt đầu/kết thúc, timezone, scrape interval, clock skew.
3. **Chốt phạm vi:** Java pod, Redis node/shard, role, AZ, proxy, version.
4. **Phân tầng:** HTTP → Java Redis call → Redis server → network/OS.
5. **Tính delta counters:** commands, misses, evictions, sync_full, retries, retransmits.
6. **Tìm sự kiện đồng thời:** deploy, failover, fork, AOF fsync, hot key, JVM GC, OOM.
7. **Nêu giả thuyết có thể bác bỏ:** dự đoán metric nào đổi nếu đúng.
8. **Thử có kiểm soát và đo lại:** success/error latency, downstream load, resource headroom.

### 19.1. Mẫu báo cáo có bằng chứng

~~~text
Incident: profile GET p99 từ 8 -> 90 ms
Window:   10:12–10:20 UTC
Scope:    Java pod profile-7 -> Redis shard-2 primary
Facts:
  - Java pool acquire p99: 2 -> 70 ms
  - Redis cmdstat_get usec_per_call: ~2 usec, gần như không đổi
  - Slowlog: không có GET chậm
  - TCP retransmits: ổn định
Hypothesis: Java connection pool bị tranh chấp
Next checks: pool active/pending, event loop, thread dumps
~~~

Báo cáo này rõ ràng hơn nhận định “Redis chậm”.

### 19.2. Không coi chữa triệu chứng là sửa gốc

Tăng Java timeout từ 100 ms lên 2 giây có thể giảm timeout count nhưng làm người dùng chờ lâu hơn. Đánh giá cả p99, error rate, retries và downstream impact.

## 20. Case A: p99 tăng do Java connection pool

~~~text
HTTP requests/s:              1,000
Redis GET per request:            2
Pool max active:                  8
Java pool acquire p99:          75 ms
Java GET duration p99:         100 ms
Redis execution GET p99:       0.5 ms
TCP retransmits:               ổn định
~~~

### 20.1. Phân tích

Redis GET xử lý nhanh, network không tăng lỗi, nhưng Java chờ lấy connection. Kiểm tra:

- Threads giữ connection quá lâu.
- Pool size quá nhỏ cho concurrency.
- Ứng dụng đồng bộ hóa hoặc GC pause.
- Async/event loop đang bị block.
- Không đóng/hoàn trả connection đúng vòng đời.

### 20.2. Không chữa bằng tăng maxmemory Redis

Tăng RAM Redis không rút ngắn pool wait. Cần cải thiện connection lifecycle, dùng pooling đúng model, giảm synchronous round trips hoặc tăng pool **sau load test**, để tránh mở quá nhiều connections.

### 20.3. Xác minh

Theo dõi pool pending/acquire p99, API p99, Redis connected_clients, timeout rate và memory cho clients.

## 21. Case B: Redis server thực thi command nặng

~~~text
Java HGETALL p99:                 180 ms
Redis HGETALL execution p99:       75 ms
Slowlog: nhiều HGETALL > 50 ms
Redis main execution thread: gần bão hòa
Reply bytes/s: tăng mạnh
Client output buffers: tăng
~~~

### 21.1. Kết luận có giới hạn

Có bằng chứng Redis execution là phần đáng kể của latency, đồng thời reply lớn thêm network/decode cost. Không thể quy toàn bộ 180 ms cho command execution.

### 21.2. Cách giảm tải

- Thay HGETALL bằng HMGET/HGET khi chỉ cần vài fields.
- Chia key hoặc cấu trúc dữ liệu theo pattern truy cập thực tế.
- Giới hạn payload và result size.
- Đánh giá serializer, compression và write amplification.
- Thực nghiệm trên dataset đại diện trước rollout.

### 21.3. Scale shard không tự chia một large key

Một hot key ở một slot vẫn nằm trên một primary. Thêm primary mà không đổi thiết kế dữ liệu không làm lệnh HGETALL trên key đó tự phân tán.

## 22. Case C: mạng chậm dù Redis xử lý nhanh

~~~text
Java GET p99:                95 ms
Redis server GET p99:       0.8 ms
Java pool acquire p99:       2 ms
TCP RTT p95:                45 ms (trước đó 2 ms)
TCP retransmits/min:        tăng 10 lần
Redis CPU và commandstats:  ổn định
~~~

### 22.1. Giả thuyết

Đường mạng app → proxy → Redis có RTT cao hoặc packet loss. Redis xử lý nhanh nhưng không kiểm soát toàn bộ network path.

### 22.2. Bằng chứng cần thu

- RTT và retransmit ở app pod, proxy, Redis host.
- Network quotas, cross-AZ routing, NAT/firewall logs.
- Redis network input/output rate và output buffers.
- TLS handshake duration và connection establishment.
- Client timeouts/retries theo pod và AZ.

### 22.3. Không dùng một PING duy nhất

PING nhanh một lần không loại trừ congestion theo burst hoặc ảnh hưởng reply lớn. Đo phân phối RTT và cùng cửa sổ GET chậm.

### 22.4. Xác minh sau thay đổi

Theo dõi giảm retransmissions/RTT, Java call p99 và retries, cùng Redis execution percentile ổn định. Tăng timeout mà RTT không giảm là chưa sửa gốc.

## 23. Case D: eviction tăng, Redis nhanh nhưng API chậm

~~~text
Redis used_memory gần maxmemory
evicted_keys:               tăng 5,000/phút
Redis GET execution p99:   dưới 1 ms
Redis keyspace_misses:     tăng 4 lần
Java cache miss:           tăng 3 lần
PostgreSQL QPS:            tăng 5 lần
HTTP API p99:              40 -> 350 ms
~~~

### 23.1. Chuỗi nhân quả cần xác minh

Memory pressure → key eviction → Redis trả nil nhanh → SQL refill chậm → SQL overload → HTTP p99 tăng.

Redis server không có command slow vẫn có thể tạo tác động ứng dụng lớn qua **cache miss**.

### 23.2. Eviction khác expiration

Nếu expired_keys tăng nhưng evicted_keys không đổi, có thể TTL hàng loạt đến hạn. Nếu misses tăng mà cả hai gần như không đổi, xem cold start, key builder đổi hoặc workload thay đổi.

### 23.3. Phương án

- Đo memory, policy, TTL và large keys.
- Tách cache tái tạo được khỏi dữ liệu quan trọng.
- Giới hạn refill concurrency (single-flight/bounded queue).
- Cân nhắc TTL jitter trong freshness contract.
- Tăng RAM/reshard hoặc thay policy sau benchmark.
- Xác minh SQL QPS và API p99 sau sửa.

Không mặc định dùng noeviction sẽ tốt hơn: nó có thể chuyển misses thành write OOM.

## 24. Case E: fork/fsync và latency tail

~~~text
10:00:00  BGREWRITEAOF bắt đầu
10:00:01  latest_fork_usec tăng
10:00:02  Disk await tăng
10:00:02  aof_delayed_fsync tăng
10:00:03  Java SET p99 4 -> 80 ms
10:03:00  Rewrite xong, disk latency giảm
~~~

### 24.1. Kiểm tra nguyên nhân

Một backup khác, cloud disk throttle hoặc network spike có thể diễn ra đồng thời. Đo process disk I/O, disk queue, Redis LATENCY events và commandstats trước khi kết luận.

### 24.2. Ghép đúng metric

- **aof_rewrite_in_progress**: gauge tác vụ.
- **aof_delayed_fsync**: counter, dùng delta.
- **latest_fork_usec**: duration fork gần nhất.
- **aof_last_cow_size/rdb_last_cow_size**: COW nếu hỗ trợ.
- **disk await/IOPS/throughput**: host/cloud.
- **Java SET p99/timeouts**: tác động phía ứng dụng.

### 24.3. Không giảm durability không kiểm soát

Hạ appendfsync có thể giảm latency nhưng tăng rủi ro mất dữ liệu khi crash. Cần RPO, storage capacity và restore test trước thay đổi.

## 25. Case F: một shard và một pod bị chậm

Cluster có tám primary, dashboard tổng CPU thấp, nhưng API giỏ hàng của một nhóm người dùng chậm.

~~~text
Redis shard-5 CPU:       cao
Shard 1..4, 6..8:        bình thường
MOVED/ASK rate:         bình thường
Nhóm cart:{promo}:*     nằm trên một slot
Java checkout pod-3:    nhiều requests tới shard-5
~~~

### 25.1. Điều tra theo slot/key group

Hash tag dùng chung cho mọi giỏ khuyến mại ép tải vào một slot. Thêm primary không tự chia điểm nóng đó.

### 25.2. Ba lớp bằng chứng

1. **Client**: timer theo key group/pod, routing và slot nếu hỗ trợ.
2. **Redis**: CPU, commands, memory, key count và latency riêng shard-5.
3. **OS**: CPU thread saturation, NIC, memory hoặc CPU throttling của node.

### 25.3. Hành động

Xem lại hash tag theo aggregate, giới hạn payload/round trips hoặc migration có kiểm soát. Không sửa key builder production rồi giả định Redis tự chuyển key cũ và TTL.

## 26. Dashboard ba tầng: từ tác động đến root cause

Một dashboard hữu ích cần bắt đầu bằng người dùng, sau đó drill-down vào Java, Redis và OS.

~~~text
Người dùng:
  API RPS / error rate / p50 p95 p99

Java:
  GET/SET/MGET duration histograms
  Connection pool wait / active / pending
  Timeout / retry / redirects
  Cache misses / SQL fallback
  JVM GC, event-loop queue

Redis:
  Commands/s và commandstats/latencystats
  Connected/blocked clients và output buffers
  Memory/RSS/maxmemory/evictions
  SLOWLOG/LATENCY events
  Replication và AOF/RDB

OS/cloud:
  CPU per process/core, cgroup throttling
  RSS, memory pressure, OOMKill
  Disk await/IOPS/fsync
  TCP RTT/retransmits, NIC throughput
~~~

### 26.1. Tổng quan điều hành

- User-facing p99 và error budget.
- Redis client success/error/timeout rates.
- Redis commands/s và worst shards.
- Cache hit/miss và database fallback.
- Deploy/failover/restart/rewrite annotations.
- Top 5 services/pods bị ảnh hưởng.

**Không chỉ hiển thị average CPU của cả Redis Cluster**.

### 26.2. Panel Redis theo node

Hiển thị theo cùng trục thời gian: role, CPU, commands/s, command execution, used_memory/RSS, maxmemory, eviction/expiration, network input/output, fsync delay, replication offset và Redis latency events.

### 26.3. Panel Java theo pod

Call duration histogram, acquire wait, in-flight count, errors/retries, payload bytes, cache misses, SQL fallback, JVM GC và event-loop queue.

Những nhãn nên có: **service, pod, command, key_group, node/shard, role**. Không dùng key cụ thể hoặc user ID làm time-series label.

### 26.4. Annotation hoạt động

~~~text
10:10 UTC  app deploy
10:12 UTC  Redis failover
10:15 UTC  AOF rewrite
10:30 UTC  cache TTL policy changed
~~~

Mốc thời gian chỉ minh họa; annotation chỉ giúp đặt giả thuyết, không tự chứng minh nhân quả.

### 26.5. Không ép cùng độ phân giải

Client histogram scrape 10 giây và cloud disk metrics 1 phút vẫn có thể được xem cùng nhau. Cần chú thích resolution và không suy ra thứ tự nguyên nhân chính xác cấp mili giây từ dữ liệu 1 phút.

## 27. Cảnh báo kết hợp tác động và nguyên nhân

| Tín hiệu | Mức quan trọng | Điều cần kiểm tra |
| --- | --- | --- |
| API Redis-related errors | Ưu tiên khi tác động user | Timeout/OOM/ACL/routing |
| Java Redis call p99 | SLO violation với đủ samples | Pool/Redis/network |
| Pool acquire timeout | Nguy cơ nghẽn ứng dụng | Active/idle/pending |
| Redis write OOM | Nguy cơ lỗi nghiệp vụ | maxmemory, policy, buffers |
| Eviction tăng mạnh | Cache refill pressure | TTL, memory, DB QPS |
| Replica link down/stale | Read correctness và failover | PSYNC, network, backlog |
| AOF write/fsync error | Data durability | Disk, RPO, restore |
| Container memory pressure | OOMKill risk | RSS/COW/cgroup |
| TCP retransmits tăng | Network issue | RTT, route, proxy |

### 27.1. Ngưỡng phụ thuộc SLO

GET p99 20 ms có thể là thảm họa với service yêu cầu 5 ms nhưng chấp nhận được với batch. Disk free 10% cũng có thể không đủ nếu một lần AOF rewrite cần tạo file tạm hàng chục GiB.

### 27.2. Multi-signal alert giảm false positive

Ví dụ nâng độ nghiêm trọng khi:

~~~text
Java Redis call p99 vượt SLO
AND Redis-related HTTP errors tăng
AND request count trong cửa sổ đủ lớn
~~~

CPU cao nhưng không tác động user có thể là capacity warning, không nhất thiết outage.

### 27.3. Gom nhóm alerts

Một Redis restart có thể đồng thời làm link down, retries, p99 và replica full sync tăng. Nên grouping/inhibition để người trực nhận một incident với nhiều tín hiệu chứ không bị alert storm.

## 28. PromQL minh họa: counter, hit ratio, histogram

**Tên metric phụ thuộc exporter và cách ứng dụng cấu hình.** Các ví dụ dưới đây là mẫu phổ biến, không phải Redis tự công bố Prometheus metrics với đúng tên này. Trước khi dùng phải xem metadata HELP/TYPE, label set và unit của exporter hiện có.

### 28.1. Redis commands/s

~~~promql
sum by (cluster, node) (
  rate(redis_commands_processed_total[5m])
)
~~~

Đơn vị là Redis **commands/second**, không phải HTTP RPS. Labels cluster/node cần tồn tại hoặc được gắn qua relabeling.

### 28.2. Evictions/s và expirations/s

~~~promql
sum by (cluster, node) (
  rate(redis_evicted_keys_total[5m])
)
~~~

~~~promql
sum by (cluster, node) (
  rate(redis_expired_keys_total[5m])
)
~~~

Hai counter phản ánh hai cơ chế khác nhau. Ghép với cache misses và maxmemory.

### 28.3. Redis keyspace hit ratio

~~~promql
sum(rate(redis_keyspace_hits_total[5m]))
/
clamp_min(
  sum(rate(redis_keyspace_hits_total[5m]))
  + sum(rate(redis_keyspace_misses_total[5m])),
  1e-9
)
~~~

Lọc đúng cluster/instance. Đây là tỷ lệ lookup Redis theo thống kê server, **không phải HTTP cache hit rate**.

### 28.4. Memory used / maxmemory

~~~promql
redis_memory_used_bytes
/
clamp_min(redis_memory_max_bytes, 1)
~~~

Chỉ có ý nghĩa dạng tỷ lệ khi **maxmemory > 0**. Nếu maxmemory=0 nghĩa là không cấu hình giới hạn theo semantics server, không dùng kết quả clamp làm phần trăm đầy Redis.

### 28.5. Java client p99 từ histogram

Giả sử Java xuất histogram **app_redis_call_seconds_bucket** có nhãn command, key_group:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, command, key_group) (
    rate(app_redis_call_seconds_bucket[5m])
  )
)
~~~

Kết quả đơn vị **seconds**. Nếu Java Timer không được cấu hình xuất buckets, không thể dùng histogram_quantile theo ví dụ này; chỉ có sẵn p99 summaries của từng pod cũng không thể lấy trung bình thành p99 toàn hệ thống.

### 28.6. Network bytes/s từ OS

~~~promql
sum by (instance) (
  rate(node_network_transmit_bytes_total[5m])
)
~~~

Nó đo lưu lượng interface ở OS, có thể bao gồm dịch vụ khác và traffic retransmit; không nhất thiết bằng Redis total_net_output_bytes. Lọc interface/host và hiểu topology trước so sánh.

### 28.7. Giữ cardinality hữu hạn

Nếu label key_group chứa 100.000 ID người dùng, metric storage sẽ phình rất nhanh. Dùng nhóm logic **profile, cart, session, leaderboard**; trace IDs nằm trong tracing thay vì metric labels.

## 29. Đo Redis call Java bằng Micrometer/Spring Data Redis

Mục tiêu là đo thời gian **call từ JVM**, tách khỏi server-only metrics. Ví dụ Java dùng **StringRedisTemplate** và **MeterRegistry**:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class TimedProfileCache {
    private final StringRedisTemplate redis;
    private final MeterRegistry registry;

    public TimedProfileCache(
            StringRedisTemplate redis,
            MeterRegistry registry) {
        this.redis = Objects.requireNonNull(redis);
        this.registry = Objects.requireNonNull(registry);
    }

    public String getProfile(String userId) {
        if (userId == null
                || !userId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid userId");
        }

        String key = "cache:profile:" + userId;
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return redis.opsForValue().get(key);
        } catch (RuntimeException error) {
            outcome = "error";
            throw error;
        } finally {
            Timer timer = Timer.builder("app.redis.call")
                    .description("Redis calls from JVM")
                    .tag("command", "GET")
                    .tag("key_group", "profile")
                    .tag("outcome", outcome)
                    .register(registry);
            sample.stop(timer);
        }
    }
}
~~~

### 29.1. Ranh giới phép đo

Timer đo từ trước GET tới sau response/error ở **StringRedisTemplate**. Nó có thể gồm serialization, client connection/queue, network và deserialization; **không phải Redis server execution time**.

### 29.2. Tách hit/miss cho cache-aside

Ở nơi gọi getProfile, nếu trả null thì tăng metric **cache_miss** và đo riêng database fallback. Không biến null thành exception nếu cache miss là trạng thái bình thường.

### 29.3. Histograms cần cấu hình

Mặc định Timer không nhất thiết xuất histogram buckets cho Prometheus; cần cấu hình histogram/SLO boundaries qua Micrometer/Actuator phù hợp. Không giả định metric app_redis_call_seconds_bucket luôn tồn tại chỉ vì đã dùng Timer.

### 29.4. Low-cardinality labels

Chỉ dùng **command=GET**, **key_group=profile**, **outcome=success/error** trong ví dụ. Không đưa userId vào tag; key name có thể mang thông tin nhạy cảm và làm nổ số time series.

### 29.5. Không giấu retry trong một timer

Nếu retry driver/framework diễn ra bên trong cùng call, timer ghi thời gian cuối nhưng không nhất thiết chỉ ra số attempts. Cần thêm retry metrics hoặc tracing spans của từng attempt để hiểu khi nào logical call thành công sau nhiều thất bại.

### 29.6. Sử dụng client metrics native khi khả dụng

Lettuce/Jedis có thể cung cấp command latency/connection metrics qua cơ chế riêng theo phiên bản. Nên tích hợp native metrics phù hợp thay vì tự bọc mọi call. Nhưng vẫn phải ghi rõ ranh giới đo, percentile histogram và source labels.

## 30. Bảng đối chiếu nhanh: client, Redis, OS và giả thuyết

| Dấu hiệu client | Redis | OS/network | Giả thuyết ưu tiên |
| --- | --- | --- | --- |
| GET p99 cao, acquire wait cao | Server command nhanh | CPU/network ổn | Pool congestion hoặc giữ connection lâu |
| GET p99 cao, SLOWLOG nhiều GET | Command execution cao | CPU main thread cao | Redis server execution bottleneck |
| GET p99 cao, Redis command nhanh | LATENCY ổn | TCP RTT/retransmits tăng | Network/proxy |
| MGET p99 cao, omem tăng | Output bytes lớn | NIC throughput cao | Reply lớn, client đọc chậm |
| HTTP p99 cao, GET rất nhanh | Misses/evictions tăng | SQL CPU tăng | Cache miss/refill |
| SET timeout tăng theo đợt | AOF delayed fsync tăng | Disk await cao | Fsync/storage contention |
| Thỉnh thoảng timeout toàn bộ | LATENCY fork event | COW/RSS tăng | Fork/memory pressure |
| Một pod chậm | Redis các nodes đều ổn | JVM GC/pool pending cao | Client local bottleneck |
| Một shard chậm | Một primary CPU/memory cao | Node đó throttling | Hot key/hot slot |
| Replica read stale | Link/offset gap tăng | Link throughput thấp | Replica lag |
| Errors sau reshard | MOVED/ASK/TRYAGAIN tăng | Network có thể ổn | Topology/driver retry |
| Client connection errors | rejected_connections tăng | File descriptors/TCP backlog | Connection admission pressure |

### 30.1. Không đồng nhất một dấu hiệu với một nguyên nhân

Một triệu chứng có thể có nhiều nguyên nhân cùng lúc. Ví dụ HGETALL reply lớn vừa tăng Redis CPU, vừa bão hòa NIC, vừa làm Java decode chậm. Phải ghi **mức đóng góp** của từng tầng nếu có thể đo.

### 30.2. Kiểm soát thay đổi để biết tác động

Nếu thay 5 cấu hình một lúc (pool, timeout, maxmemory, TCP, eviction), khó kết luận thành phần nào giúp. Nên dùng canary, rollout từng bước và một bộ metric kiểm chứng trước/sau.

### 30.3. Không nhầm causal path với correlation do traffic tăng

Khi traffic tăng gấp đôi, CPU Redis, network bytes, pool wait và p99 cùng tăng. Có thể nguyên nhân gốc là demand vượt capacity, không phải một công cụ đo lỗi. Cần tính tốc độ request và phân phối command trước khi chỉ sửa một cấu hình.

## 31. Runbook sự cố Redis p99 cao

### Bước 1 — Xác nhận impact và ưu tiên

Ghi nhận:

~~~text
Incident start/end
Service / route / environment
HTTP p99, error rate, request count
Redis client command/key group
Phạm vi: một pod, một AZ, một shard hay toàn Cluster
Mức ảnh hưởng: cache-only, write durability, stale reads?
~~~

Không tự chạy benchmark, DEBUG, MONITOR hay FLUSHALL trên production trong lúc chưa hiểu tác động.

### Bước 2 — Cố định cửa sổ thời gian

Chuyển timestamps về UTC, ghi clock skew/scrape interval. Đánh dấu các mốc deploy, failover, reshard, backup, AOF rewrite và JVM GC.

### Bước 3 — Đọc số liệu Redis không gây sửa đổi

~~~bash
redis-cli INFO server
redis-cli INFO clients
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli INFO latencystats
redis-cli INFO memory
redis-cli INFO cpu
redis-cli INFO persistence
redis-cli INFO replication
redis-cli LATENCY LATEST
redis-cli SLOWLOG GET 20
~~~

Lưu ý INFO latencystats có thể không có ở Redis cũ; lệnh SLOWLOG cần quyền, có thể chứa dữ liệu nhạy cảm. Không gửi log raw không được kiểm duyệt lên channel rộng.

### Bước 4 — Thu số liệu client cùng thời gian

- Redis client p50/p95/p99 theo command.
- Pool wait/active/pending.
- TCP connect vs command timeout.
- Retry, redirects, error types.
- Cache hit/miss và database fallback.
- JVM CPU/GC/event-loop metrics.

Nếu chưa có instrumentation, dùng những logs/traces hiện có và ghi rõ giới hạn, không suy ra các field chưa đo bằng 0.

### Bước 5 — Thu OS/cloud data

- Process CPU per thread, host run queue, CPU throttling.
- RSS/cgroup memory, OOMKill.
- Disk await, fsync latency, storage quota.
- NIC throughput, RTT, TCP retransmissions.
- CPU/memory/network của proxies và database fallback.

Không cần quyền shell để lấy thông tin đã được provider exporter công bố; tránh tự can thiệp host khi không có quyền vận hành.

### Bước 6 — Khoanh vùng nơi chờ

| Điều quan sát | Hướng điều tra |
| --- | --- |
| Java acquire wait lớn | Client pool/JVM |
| Java call lớn, Redis execution nhỏ, RTT cao | Network/TLS/proxy |
| Redis execution và SLOWLOG lớn | Command mix/large key/CPU |
| Redis fork + disk await | Persistence/COW/I/O |
| Cache misses + DB load | TTL/eviction/cache stampede |
| Một shard rất nóng | Hot key, hash tag, slot distribution |
| Timeout quanh failover | Topology/replica/redirect |

### Bước 7 — Đặt giả thuyết bác bỏ được

Ví dụ: “Redis server không phải bottleneck chính; Java pool acquire chiếm phần lớn chờ. Nếu tăng pool có kiểm soát và không làm Redis client overhead quá cao, acquire p99 phải giảm cùng GET p99, còn server p99 không đổi.”

### Bước 8 — Thay đổi có giới hạn

- Có người chịu trách nhiệm và quyền thực hiện.
- Có canary hoặc staging phản ánh đúng traffic.
- Không dùng lệnh xóa dữ liệu hoặc sửa persistence để thử.
- Có rollback rõ ràng.
- Không thay chính sách durability/memory chứa dữ liệu quan trọng nếu chưa đánh giá rủi ro.

### Bước 9 — So sánh trước/sau

Theo dõi ít nhất user p99/error, Redis client timeouts/retries, Redis command execution, CPU/RAM/disk/network và các tác động đến SQL/replicas.

### Bước 10 — Ghi postmortem có bằng chứng

Tài liệu nên nêu:

1. Triệu chứng và tác động thực.
2. Timeline theo UTC.
3. Những metric có nguồn và định nghĩa rõ.
4. Giả thuyết đã thử và kết quả.
5. Root cause xác nhận và các yếu tố góp phần.
6. Biện pháp phục hồi/canary.
7. Hành động phòng ngừa và metric còn thiếu.
8. Những phần chưa chắc chắn cần tiếp tục khảo sát.

## 32. Bài thực hành an toàn

Các bài chỉ sử dụng Redis local/staging, ứng dụng Java test và dữ liệu giả. Không thay đổi cấu hình production, không làm full-load benchmark lên production.

### Bài 1 — Baseline ba tầng

Chuẩn bị một Redis standalone và một Java test client. Thu:

~~~bash
redis-cli INFO server
redis-cli INFO stats
redis-cli INFO memory
redis-cli INFO cpu
~~~

Ghi hostname/Redis version, client calls/s, total_commands_processed, RSS và used_memory. Trình bày vì sao những con số này chưa đủ chứng minh hiệu năng.

### Bài 2 — Counter thành rate

Đo total_commands_processed ở T0 và T0+60s. Tính commands/s. Restart Redis test rồi đo tiếp; giải thích vì sao phải xử lý counter reset.

### Bài 3 — Client timer so với Redis commandstats

Dùng TimedProfileCache ở mục 29 hoặc Lettuce command latency metrics. Đo GET call duration và đọc INFO commandstats. So sự chênh giữa hai số, kể cả khi Redis execution nhanh.

### Bài 4 — SLOWLOG rỗng nhưng client chậm

Tạo network RTT nhân tạo **trong môi trường lab được phép** (hoặc dùng proxy test) rồi đo Java GET p99 và SLOWLOG. Giải thích vì sao SLOWLOG không phản ánh toàn bộ network waiting.

Không sửa network namespace hay sysctl production.

### Bài 5 — GET tuần tự và pipeline

Gửi 100 GET tuần tự rồi thử pipelining với batch size nhỏ trên Redis local. Đo tổng duration, Redis commands processed, network bytes và p99. Vì sao Redis server vẫn thực thi khoảng 100 commands?

### Bài 6 — Pool bị tranh chấp

Tạo pool nhỏ và chạy nhiều tasks đọc Redis test. Thu active/pending/acquire wait, client timeouts, connected_clients và Redis execution. Chỉ ra dấu hiệu phân biệt bottleneck pool với Redis CPU.

### Bài 7 — Large HGETALL

Tạo một Hash test với kích thước có kiểm soát. So HGETALL với HMGET vài fields. Thu payload bytes, SLOWLOG nếu ngưỡng lab phù hợp, client duration và Redis CPU.

### Bài 8 — Cache miss sau TTL

Tạo cache keys TTL ngắn rồi cho chúng hết hạn. Thu delta expired_keys, keyspace_misses, databaseLookup count và Java p99. Giải thích vì sao miss tăng mà evicted_keys có thể không tăng.

### Bài 9 — Eviction dưới memory pressure

Trên Redis instance test **có thể xóa dữ liệu**, đặt maxmemory và eviction policy phù hợp với lab; tạo cache entries rồi đo evicted_keys/s, misses, refill QPS và used_memory_rss.

Không ép OS OOM-kill và không đụng Redis dùng chung.

### Bài 10 — AOF rewrite và disk metrics

Trên Redis lab bật AOF, chạy BGREWRITEAOF khi đủ headroom. Thu INFO persistence, LATENCY events, OS disk await và Java SET p99. Phân biệt “correlation” với bằng chứng fork/fsync thật sự gây tail latency.

### Bài 11 — Redis Cluster one-shard hotspot

Trên Cluster staging, tạo keys theo một tag dùng chung và so với tag theo từng aggregate. Thu per-primary CPU/memory/commands/s. Giải thích vì sao average Cluster có thể che shard nóng.

### Bài 12 — Histogram p99 và sample size

Sinh latency mẫu có 990 GET 1 ms và 10 GET 100 ms; tính p50/p95/p99 bằng phương pháp rõ ràng và so average. Thử chia dữ liệu thành hai nhóm pods có số request rất khác nhau, giải thích vì sao không lấy trung bình p99 hai pods.

### Bài 13 — Network OS vs Redis bytes

Trong một cửa sổ đo, lấy total_net_output_bytes và OS NIC bytes. Giải thích phần khác biệt do replication, TLS/proxy, protocol overhead, retransmission hoặc traffic khác.

### Bài 14 — Lập dashboard

Tạo bốn nhóm panel: HTTP, Java Redis, Redis node, OS/cloud. Thêm annotations deploy/failover/backup và label node/shard. Chọn ba multi-signal alerts ưu tiên theo SLO giả định.

### Bài 15 — Viết incident report

Cho:

~~~text
App Redis GET p99:       100 ms
Pool wait p99:            82 ms
Redis GET server p99:    0.6 ms
TCP RTT:                  2 ms
Cache miss ratio:        không đổi
Redis CPU:                bình thường
~~~

Viết báo cáo có STATUS, evidence, hypothesis, next checks, một canary change và xác minh sau canary. Tránh câu kết “Redis server quá tải” nếu bằng chứng chỉ ra pool wait.

## 33. Câu hỏi tự đánh giá

1. Client Redis latency khác server execution time ở ranh giới nào?
2. Vì sao SLOWLOG rỗng mà Java p99 vẫn có thể cao?
3. API p99 có phải tổng p99 từng thành phần không?
4. Vì sao không thể tính network p99 bằng cách trừ Redis p99 khỏi client p99?
5. Nếu Redis CPU thấp nhưng Java acquire wait cao, điều tra đâu trước?
6. Đo timeout từ connection pool khác timeout chờ Redis reply ra sao?
7. INFO commandstats cho biết gì mà instantaneous_ops_per_sec không cho biết?
8. usec_per_call có phải p99 command execution không?
9. LATENCY LATEST có đo mọi GET không?
10. latency-monitor-threshold dùng đơn vị nào?
11. slowlog-log-slower-than dùng đơn vị nào?
12. Tại sao không nên bật MONITOR dài hạn trên Redis bận?
13. Counter và gauge phải xử lý khác nhau như thế nào?
14. Khi Redis restart, delta counter cần xử lý ra sao?
15. Redis commands/s có bằng HTTP RPS không?
16. MGET 20 keys được Redis tính là bao nhiêu command?
17. Retry có thể làm QPS Redis tăng như thế nào?
18. Network RTT khác throughput ở điểm nào?
19. TCP retransmits tăng chứng minh lỗi nằm chính xác ở Redis host không?
20. Host còn nhiều core rảnh có loại trừ Redis main-thread saturation không?
21. Vì sao cgroup CPU throttling quan trọng với Redis Kubernetes?
22. maxmemory có phải trần RSS tuyệt đối không?
23. mem_not_counted_for_evict có thể ảnh hưởng OOMKill ra sao?
24. Keyspace miss tăng có luôn do eviction không?
25. Evicted_keys và expired_keys cần đọc theo delta thế nào?
26. Vì sao Redis GET nhanh mà HTTP API vẫn chậm khi cache misses tăng?
27. AOF delayed fsync cần ghép với OS metric nào?
28. BGREWRITEAOF chạy nền có thể ảnh hưởng latency bằng cách nào?
29. Số liệu primary và replica có được cộng như cùng một dataset duy nhất không?
30. Replication offset gap là số byte hay số giây?
31. Tại sao chỉ một shard nóng có thể bị che bởi average Cluster?
32. MOVED/ASK/TRYAGAIN có thể tăng client latency dù server GET nhanh không?
33. Những label nào nên và không nên đặt vào Prometheus metrics?
34. Histogram phải có điều kiện gì để tính histogram_quantile?
35. Vì sao không lấy trung bình p99 của hai pods làm p99 toàn service?
36. Những tín hiệu nào phân biệt pool bottleneck với Redis server bottleneck?
37. Cách chứng minh một thay đổi timeout chỉ che triệu chứng thay vì sửa nguyên nhân?
38. Khi nào nên đo disk I/O của Redis child process riêng?
39. Vì sao read replica không tự đảm bảo read-your-writes?
40. Một postmortem tốt cần ghi những bằng chứng và điều chưa chắc chắn nào?

## 34. Tổng kết: đối chiếu ba tầng, không đổ lỗi từ một biểu đồ

Có thể giữ một checklist ngắn cho mọi incident Redis:

1. **Client:** người dùng và Java thực sự chờ bao lâu, chờ ở pool, network, Redis command hay fallback?
2. **Redis:** command nào tốn CPU, có slowlog/latency event, memory/eviction, persistence hoặc replication bất thường không?
3. **OS:** Redis process có bị CPU throttling, RSS/COW pressure, disk fsync delay hoặc TCP packet loss không?
4. **Topology:** số liệu đến từ đúng primary/replica, shard, AZ và thời điểm failover/reshard hay chưa?
5. **Thống kê:** cùng cửa sổ, cùng đơn vị, delta counter đúng, sample count đủ và percentile tính từ cùng phân phối?
6. **Giả thuyết:** có dự đoán kiểm chứng được và một cách thử có kiểm soát không?
7. **Kết quả:** sau thay đổi, p99, errors, retries, SQL fallback, RAM/disk/network và độ bền dữ liệu có cùng cải thiện không?

**Điểm cần nhớ:** **Không thể tìm root cause Redis bằng một biểu đồ Redis CPU, một dòng SLOWLOG hoặc một giá trị p99 Java.** Thời gian ở client trải qua nhiều tầng, còn Redis server và OS đo các ranh giới khác nhau. Hãy nối dữ liệu bằng **thời điểm, node/shard, command, connection và outcome**, dùng counters theo delta, histograms đúng cách, quan sát network/CPU/memory/disk đồng thời và chỉ thay cấu hình sau khi đã có bằng chứng đủ mạnh.

Tài liệu tham khảo chính thức: [Redis INFO](https://redis.io/docs/latest/commands/info/), [Redis SLOWLOG](https://redis.io/docs/latest/commands/slowlog/), [Redis LATENCY](https://redis.io/docs/latest/commands/latency/), [Redis CLIENT LIST](https://redis.io/docs/latest/commands/client-list/), [Redis latency troubleshooting](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/).
