# Ảnh hưởng CPU, mạng, swap và thiết lập hệ điều hành tới hiệu năng Redis

## 1. Bối cảnh: Redis nhanh nhưng không nằm ngoài giới hạn hệ thống

Redis phục vụ String, Hash, Set, Sorted Set, Streams và nhiều cấu trúc khác chủ yếu trong RAM, nhưng độ trễ thực tế của một request không chỉ do thời gian chạy lệnh Redis quyết định. Một request `GET` có thể rất rẻ về CPU nhưng vẫn chậm vì Java client chờ connection, mạng có RTT cao, máy chủ bị CPU throttling, dữ liệu bị swap ra đĩa hoặc hệ điều hành đang thực hiện công việc nền.

Ví dụ nền tảng học trực tuyến dùng Redis cho:

| Workload | Lệnh hoặc cơ chế | Đặc điểm |
|---|---|---|
| Cache chi tiết bài học | `GET`/`SET EX` | Nhiều request nhỏ, latency-sensitive |
| Lượt xem và điểm số | `INCR`/`ZINCRBY` | Nhiều lần cập nhật, có hot keys |
| Danh sách học viên | `SADD`/`SMEMBERS` | Dễ trả payload rất lớn khi đọc toàn bộ |
| Trạng thái khóa học | `HGETALL`/`HSET` | Kích thước Hash và serialization ảnh hưởng |
| Luồng sự kiện | `XADD`/`XREADGROUP` | Append, đọc block, retention và client throughput |
| Cache ở nhiều Redis shards | Redis Cluster | Có routing, redirect và kết nối nhiều node |

Một Redis có `PING` mất 0,2 ms từ chính host không có nghĩa API Java ở một vùng mạng khác cũng trả sau 0,2 ms. Cũng không nên gán mọi `p99` cao cho lệnh Redis “chậm”: có thể phần lớn thời gian bị tiêu tốn trước khi lệnh đến Redis.

Bài thuộc chương **Hiệu năng** của dịch vụ `DATABASE_ENGINE_KEY_VALUE_REDIS`, kết hợp phân tích CPU, mạng, swap, thiết lập OS với Java client, thiết kế key, cache, replication, persistence và Redis Cluster.

### Mục tiêu học tập

Sau khi học, bạn có thể:

1. Tách latency thành client/pool, mạng, Redis queueing/execution và serialization.
2. Hiểu phần lớn command execution của Redis truyền thống đi qua **main event loop**, đồng thời nhận biết I/O threads và tác vụ nền.
3. Phân biệt CPU saturation, CPU throttling, noisy neighbor, swap/page fault và disk I/O.
4. Đo RTT, bandwidth, packet loss, số connection và tác động của pipelining.
5. Giải thích vì sao Redis `used_memory`, RSS và container memory limit không giống nhau.
6. Đánh giá tác dụng/rủi ro của Linux `vm.overcommit_memory`, Transparent Huge Pages, `somaxconn` và file-descriptor limits.
7. Xem ảnh hưởng của `BGSAVE`, `BGREWRITEAOF`, copy-on-write và AOF fsync.
8. Dùng `INFO`, `SLOWLOG`, `LATENCY`, `redis-cli --latency` và metrics hệ điều hành để chẩn đoán.
9. Thiết kế benchmark tách hiệu ứng CPU, mạng và swap; đọc p50/p95/p99 một cách có ngữ cảnh.
10. Viết runbook và Java client có connection management, timeout, backpressure và retry phù hợp.

## 2. Phân rã end-to-end latency trước khi tối ưu

### 2.1. Mô hình một lệnh Redis

~~~mermaid
flowchart LR
    A["Java request"] --> B["Chờ connection / encode"]
    B --> C["Network request"]
    C --> D["Redis socket/input queue"]
    D --> E["Command execution"]
    E --> F["Reply serialization / output buffer"]
    F --> G["Network response"]
    G --> H["Java decode / thread scheduling"]
~~~

Một mô hình ước lượng:

\[
T_{\mathrm{end2end}}\approx
T_{\mathrm{pool}}+
T_{\mathrm{encode}}+
T_{\mathrm{request\ network}}+
T_{\mathrm{queue}}+
T_{\mathrm{command}}+
T_{\mathrm{reply\ network}}+
T_{\mathrm{decode}}.
\]

Đây là mô hình **để suy luận**, không phải các thành phần luôn đo tách chính xác được từ Redis. Tương tác giữa chúng còn gây queueing: khi CPU hoặc network gần bão hòa, một lệnh rất ngắn vẫn có thể chờ lâu.

### 2.2. Phân biệt p50, p95 và p99

Giả sử một API đọc cache đo được:

| Chỉ số | Giá trị minh họa |
|---|---:|
| p50 | 1,2 ms |
| p95 | 5 ms |
| p99 | 45 ms |
| Maximum | 280 ms |

p99 = 45 ms nghĩa là khoảng 99% request có latency **không vượt quá** mức đó trong tập đo theo cách tính percentile, không có nghĩa đúng 1% request chắc chắn mất 45 ms.

Khi p50 tốt nhưng p99 rất xấu, hãy kiểm tra sự kiện theo thời gian: garbage collection, CPU throttling, background fork, network jitter, output buffer của client chậm, Redis command dài hoặc thiếu connection.

### 2.3. Năng lực throughput và latency không tương đương

Một hệ thống có throughput 100.000 ops/s có thể vẫn có tail latency tệ nếu một phần request bị chờ đợi. Tổng số operations không cho biết điều kiện concurrency, payload size, số connections, batch size, client location hay phần trăm lỗi.

Theo trực giác queueing, khi tốc độ request `λ` tiến gần năng lực xử lý `μ`, độ trễ hàng chờ có thể tăng rất nhanh. Không cần CPU đạt chính xác 100% để p99 bắt đầu tăng nếu có burst và những lệnh chặn event loop.

### 2.4. Cùng một benchmark không đại diện mọi ứng dụng

`PING` không tương đương `SMEMBERS` trả một triệu phần tử. `SET` payload 16 byte không tương đương `SET` payload 2 MiB. Một connection synchronous không tương đương 100 connections có pipelining. Đo một bài test riêng phải giữ rõ **command mix, key cardinality, payload distribution và concurrency**.

## 3. CPU và kiến trúc xử lý Redis

### 3.1. Main event loop và hậu quả của một lệnh dài

Redis dùng event-driven architecture; với những phiên bản Redis phổ biến, **phần lớn logic thực thi command trên keyspace được tuần tự hóa trong main thread** để bảo đảm semantics đơn giản và hiệu năng cao. Redis cũng có tác vụ nền, I/O threads hoặc triển khai multi-threading tùy version/edition, nên không nói rằng “Redis chỉ có đúng một thread”.

Khi một command giữ main event loop quá lâu, các connection khác phải chờ dù chúng chỉ gửi `GET` nhỏ.

~~~text
Timeline một Redis main event loop (minh họa)

0 ms       GET A:       0,05 ms
0,05 ms    SMEMBERS B:  75,00 ms
75,05 ms   INCR C:      0,02 ms
75,07 ms   GET D:       0,04 ms

GET D rất ngắn nhưng đã chờ sau SMEMBERS.
~~~

### 3.2. Lệnh nào cần cảnh giác?

| Lệnh/mẫu | Rủi ro | Hướng thay thế |
|---|---|---|
| `KEYS *` trên keyspace lớn | Duyệt toàn không gian key gây blocking | `SCAN` incremental với budget |
| `SMEMBERS` Set rất lớn | Tạo response lớn và tốn CPU/network | `SSCAN` hoặc thiết kế phân trang |
| `HGETALL` Hash rất lớn | Serialization & payload lớn | `HSCAN`, chọn `HMGET` field cần thiết |
| `LRANGE 0 -1` List rất lớn | Trả nhiều phần tử, output buffer tăng | Đọc theo phạm vi nhỏ |
| Lua script vòng lặp nặng | Chặn command processing khi script chạy | Đơn giản hóa/giới hạn logic và dữ liệu |
| `SORT` trên tập rất lớn | CPU và RAM tăng, delay các clients | Precompute/index/Sorted Set |
| `DEL` key cấu trúc rất lớn | Có thể tốn giải phóng memory ngay | Cân nhắc `UNLINK` tùy semantics |
| `ZRANGE` trả toàn leaderboard | Response lớn, CPU serialize | Top-N/range giới hạn |
| Gọi nhiều `GET` liên tiếp không batch | Nhiều network RTT | Pipeline/batch theo ràng buộc |

Các ví dụ không có nghĩa những lệnh trên luôn chậm: chi phí phụ thuộc kích thước dữ liệu, encoding, version Redis, pattern truy cập và network.

### 3.3. Thuật toán Big-O không đủ để dự đoán latency

Một thao tác O(1) có thể chậm vì CPU scheduler/RTT, còn một thao tác O(N) nhỏ có thể rất nhanh. Cần kết hợp:

- Command complexity theo N thật.
- Kích thước payload đầu vào và đầu ra.
- Số lệnh/giây và burstiness.
- Serialization, TLS và memory allocation.
- Sự kiện background và contention của host.

Ví dụ `GET` một String 5 MiB có thể không mất nhiều bước tìm key nhưng **tốn truyền 5 MiB qua network**. Vì vậy đo `SLOWLOG` sẽ không thấy toàn bộ latency người dùng.

### 3.4. I/O threads không đồng nghĩa mọi command chạy song song

Một số phiên bản Redis hỗ trợ cấu hình I/O threads để trợ giúp xử lý đọc/ghi socket. Tuy nhiên, **không mặc định tất cả command thực thi song song trên nhiều CPU cores**; hành vi tùy Redis release, configuration và architecture.

Tối ưu hợp lý:

1. Đo main-thread CPU và network before tuning.
2. Nếu bị bottleneck command execution, cải thiện command mix/algorithm/data model trước.
3. Nếu bị bottleneck socket I/O/network parsing, đánh giá tính năng I/O threads được **version hiện dùng** hỗ trợ.
4. Thử trên lab có cùng số CPU/NUMA topology; I/O threads có synchronization overhead.
5. Không tự bật một số thread bằng số vCPU mà chưa có workload evidence.

### 3.5. Kiểm tra CPU theo tiến trình và node

Linux có thể quan sát bằng những lệnh **đọc**:

~~~bash
top -H -p <redis-pid>
pidstat -u -p <redis-pid> 1
mpstat -P ALL 1
uptime
~~~

Dùng PID thật thay placeholder. Công cụ `pidstat`/`mpstat` thuộc gói sysstat, không phải distro nào cũng có sẵn.

Các điều cần phân biệt:

- Một core gần 100% trong khi 7 core rảnh: có thể main-thread command processing đang giới hạn.
- Mọi core quá tải: có thể ứng dụng khác, TLS, kernel/network, persistence hoặc workload host.
- CPU usage trung bình thấp nhưng latency tăng: có thể throttling, scheduler delay hoặc swap; không đủ bằng chứng để kết luận Redis nhàn.
- CPU steal time trên VM: hypervisor có thể làm thread mất thời gian chạy dù guest tưởng có vCPU.

## 4. Hệ điều hành điều phối CPU ra sao?

### 4.1. vCPU và cgroup throttling

Redis trong Docker/Kubernetes thường bị ràng buộc bởi container CPU quota/limits. Khi container sử dụng hết CPU quota trong một kỳ đo, Linux CFS có thể **throttle** task cho tới kỳ tiếp theo.

Điều này có thể làm p99 tăng vọt dù Redis command vẫn ngắn.

~~~text
CPU quota 1 vCPU (khái niệm)

Đầu chu kỳ: Redis xử lý burst nhanh
Đạt quota: container bị throttle một khoảng
Request mới: phải chờ để tiếp tục được CPU
Cuối chu kỳ: latency tail tăng dù command O(1)
~~~

Đừng chỉ xem average CPU usage theo phút; theo dõi CPU throttled periods/time theo cgroup/container metrics. Các file cgroup v1/v2 và metric exporter không giống nhau, cần đối chiếu đúng môi trường.

### 4.2. CPU request/limit trong Kubernetes

- **CPU request** là cơ sở scheduler xét tài nguyên/bảo đảm tương đối theo cơ chế Kubernetes.
- **CPU limit** áp trần sử dụng và có thể gây throttling nếu workload burst.
- Không có CPU limit cũng không đồng nghĩa node không thể bão hòa nếu có noisy neighbors.
- Một Redis primary cần CPU ổn định có thể phù hợp với resource reservations/placement hợp lý; quyết định bỏ/đặt limit cần policy cluster và SRE phê duyệt.

Không áp một cấu hình CPU từ môi trường lab sang tất cả workloads.

### 4.3. Scheduler, noisy neighbor và context switches

Một JVM, một service nén/backup hoặc Redis replica khác cùng host có thể tranh CPU, memory bandwidth, disk và network. Khi `context switches` hoặc scheduler run queue tăng, latency Redis có thể tăng mà không có Redis command dài.

Những dữ kiện có ích:

~~~bash
vmstat 1
pidstat -w -p <redis-pid> 1
mpstat -P ALL 1
~~~

Quan sát các cột run queue, context switches, CPU steal/iowait, nhưng không suy nguyên nhân chỉ từ một snapshot.

### 4.4. NUMA và memory locality

Trên máy nhiều NUMA nodes, CPU lấy dữ liệu từ memory node xa có thể có latency/bandwidth khác so với local memory. Redis có thể chịu ảnh hưởng khi threads, bộ nhớ và các tiến trình cùng host phân bố không phù hợp.

Không tự chạy `numactl --membind` hay CPU pinning trên production chỉ vì server có nhiều socket. Pinning sai có thể gây memory pressure cục bộ và làm Redis tệ hơn. Nếu nghi NUMA bottleneck:

1. Đo CPU affinity và NUMA memory allocation theo khả năng hệ thống.
2. Dùng workload tương đương để so sánh latency.
3. Xem xét host topology, container/cgroup cpuset và khả năng phân bổ bộ nhớ.
4. Thử thay đổi có kiểm soát trên lab, đánh giá p99 và RSS.

### 4.5. CPU frequency và host power management

CPU frequency scaling, power-saving modes và virtualization scheduling có thể ảnh hưởng latency ngắn hạn. Tuy nhiên thay CPU governor là **thay đổi host-level**, thường ảnh hưởng toàn bộ node và tiêu thụ năng lượng; phải được SRE/platform kiểm chứng, không xem là giải pháp đầu tiên khi Redis chậm.

## 5. CPU bottleneck và cách phân biệt với bottleneck khác

### 5.1. Dấu hiệu liên quan CPU

Một giả thuyết Redis CPU bottleneck có thêm cơ sở khi:

- Một thread/core Redis thường xuyên saturate ở peak.
- `INFO commandstats` cho thấy command mix và CPU per command tăng.
- SLOWLOG ghi những command dài đúng lúc p99 tăng.
- Throughput không tăng thêm dù thêm client concurrency.
- Cắt giảm command nặng hoặc giảm payload giúp throughput/latency phục hồi.
- Network throughput và swap không bão hòa tương ứng.

Tuy nhiên, nếu Redis đang chờ disk fsync hoặc bị cgroup throttling, CPU usage quan sát có thể thấp mà p99 vẫn cao.

### 5.2. Thêm CPU có luôn cải thiện Redis?

Không. Nếu main-thread execution đang saturate, tăng số vCPU không nhất thiết làm một luồng command logic chạy nhiều core. Có thể cần:

- Giảm complexity của lệnh và kích thước payload.
- Giới hạn blocking scripts và thao tác trả hàng triệu phần tử.
- Tách workloads hoặc sharding Redis Cluster theo key/slot.
- Giảm calls qua batch/pipeline để giảm protocol overhead.
- Dùng tính năng Redis version phù hợp cho I/O/performance.
- Tăng CPU **chỉ** khi giới hạn thật là CPU quota/bandwidth hoặc background tasks phù hợp.

Nếu vấn đề là swap/page faults, thêm CPU thường không chữa được nguyên nhân.

### 5.3. Một quy tắc chẩn đoán ba chiều

| Triệu chứng | CPU | Network | Memory/swap | Giả thuyết ưu tiên |
|---|---|---|---|---|
| Redis core 100%, SLOWLOG cao | Cao | Bình thường | Bình thường | Command/CPU bottleneck |
| Redis CPU thấp, RTT cao khi ping | Thấp | RTT/loss cao | Bình thường | Network path |
| p99 tăng, major page faults và swap I/O | Biến động | Bình thường | Cao | Swapping |
| Client chờ pool connection | Redis có thể bình thường | Bình thường | Bình thường | Java pool/concurrency |
| Container throttled, low apparent CPU | Bị quota | Bình thường | Bình thường | Cgroup CPU limit |
| P99 spike cùng BGSAVE fork/COW | Biến động | Bình thường | RSS/COW tăng | Persistence/memory pressure |

Bảng là điểm bắt đầu đặt **giả thuyết**, không thay thế thu thập metric đồng thời.


## 6. Mạng: RTT, băng thông, packet loss và payload

### 6.1. RTT có thể lớn hơn thời gian Redis thực thi lệnh

Nếu Redis thực hiện `GET` trong 0,05 ms nhưng client cách server một đường mạng có RTT 3 ms, một lời gọi sync có thể bị chi phối bởi mạng:

~~~text
Redis command execution:      0,05 ms
Network round-trip:           3,00 ms
Encode, decode, pool, queue:  0,20 ms
End-to-end ước lượng:         3,25 ms
~~~

Đây là ví dụ giả định, không phải kết quả đo. CPU Redis mạnh hơn không thể xóa độ trễ lan truyền trên mạng vật lý.

### 6.2. Gửi nhiều lệnh tuần tự khuếch đại RTT

Giả sử cần đọc 50 key bằng 50 lời gọi sync nối tiếp, RTT tới Redis là 2 ms. Bỏ qua execution/encode:

\[
T_{\mathrm{sequential,min}}\approx50\times2\,\text{ms}=100\,\text{ms}.
\]

Với pipeline, client có thể gửi nhiều command mà không đợi reply từng lệnh, giúp giảm phần chờ RTT. Tuy nhiên 50 command vẫn phải được thực thi và reply bytes vẫn phải truyền; **pipelining không tự biến 50 command thành một transaction nguyên tử**.

### 6.3. Băng thông và response lớn

Nếu throughput hữu dụng của link là 100 MiB/s, truyền 10 MiB dữ liệu theo giới hạn lý tưởng cần:

\[
T_{\mathrm{transfer,ideal}}\approx\frac{10\ \mathrm{MiB}}{100\ \mathrm{MiB/s}}=0{,}1\ \mathrm{s}.
\]

Thực tế còn protocol overhead, socket buffers, TCP congestion, TLS và tài nguyên chia sẻ. `SMEMBERS` trả toàn bộ Set cực lớn hoặc `HGETALL` trên một Hash nhiều field có thể khiến tail latency tăng vì **copy/serialize/network**, dù lookup nhanh.

Hướng giảm tải:

- Chỉ đọc field cần thiết bằng `HGET`/`HMGET`.
- Dùng `SSCAN`/`HSCAN` cho bài toán duyệt từng phần; hiểu SCAN không phải snapshot nguyên tử khi keyspace đang thay đổi.
- Đặt giới hạn top-N/range cho `ZRANGE` hoặc response API.
- Không trả JSON/string hàng MiB khi chỉ cần vài thuộc tính.
- Chỉ cân nhắc nén payload nếu CPU tradeoff và tính đúng được kiểm chứng.

### 6.4. Packet loss và retransmission có thể tạo tail spikes

Packet loss nhỏ, retransmission hoặc network queue có thể làm p99 tăng dù latency trung bình chưa tăng tương ứng.

Lệnh quan sát **chỉ đọc**, nếu Linux image có công cụ cần thiết:

~~~bash
ss -tin
ss -s
ip -s link
sar -n DEV 1
~~~

Các dấu hiệu có thể gồm RTT tăng, retransmits, dropped packets, queue depth và interface saturation. `sar` thuộc gói sysstat, không phải Linux image nào cũng cài sẵn. Không kết luận packet loss chỉ từ `redis-cli PING` chậm vì server cũng có thể đang bị block.

### 6.5. Redis PING và ICMP ping là hai phép đo khác

~~~bash
redis-cli -h 10.0.0.10 -p 6379 PING
ping 10.0.0.10
~~~

Lệnh đầu đi qua Redis protocol/TCP/Redis event loop (và TLS/auth nếu cấu hình); lệnh sau thường dùng ICMP ở OS layer và có thể bị firewall chặn. Đối chiếu nhiều phép đo giúp khoanh vùng, không phép nào riêng lẻ chứng minh nguyên nhân.

### 6.6. Vị trí ứng dụng có thể quan trọng hơn sysctl

Nếu Java API nằm xa Redis hàng chục mili giây RTT, nâng `somaxconn` hay tăng vCPU sẽ không loại bỏ propagation delay. Ưu tiên:

- Đặt Redis và application trong vùng mạng phù hợp SLO/HA.
- Giảm số round trips qua pipeline, batch và data model.
- Kiểm tra path client → proxy/sidecar → Redis có thêm hop không.
- Với replica reads, đánh đổi RTT/khả dụng với replication lag và freshness.
- Đo latency từ **đúng pod/host của client**, không chỉ từ Redis host.

### 6.7. Mạng Redis Cluster và Sentinel

Redis Cluster client cần truy cập tới nhiều primary/replica và các endpoint từ `MOVED`/`ASK`. Seed node reachable chưa chứng minh node đích reachable. Redis Sentinel có đường giao tiếp Sentinel-to-Sentinel và tới Redis nodes. Sự cố NAT, hostname, TLS và port announce có thể làm p99 hoặc retry tăng sau failover dù Redis server CPU thấp.

## 7. Java connection pool, pipelining và backpressure

### 7.1. Không mở TCP connection cho từng cache request

Mở connection mới cần TCP handshake và có thể có TLS handshake/authentication, tăng CPU/RTT và số socket. Pool giúp tái sử dụng connection, nhưng pool quá nhỏ có thể làm Java thread chờ **borrow connection**; thời gian này **không được ghi vào Redis SLOWLOG**.

Một `Jedis` instance cổ điển không được chia sẻ đồng thời giữa nhiều threads. Dùng pool/client có hợp đồng thread-safety phù hợp. Lettuce có semantics connection khác tùy API/version; đọc tài liệu phiên bản cụ thể.

### 7.2. Ước lượng in-flight operations bằng Little's Law

Với throughput trung bình `λ` operations/s và thời gian trung bình `W` giây:

\[
L\approx\lambda W.
\]

Ví dụ 5.000 calls/s, mỗi call trung bình 5 ms:

\[
L\approx5000\times0{,}005=25
\]

operations đồng thời đang in-flight, theo giả định ổn định. **25 không tự là pool size đúng** vì có pipelining, blocking calls, threads, burst và backpressure. Dùng phép tính làm baseline để đo, không dùng làm cấu hình bất biến.

### 7.3. Pool quá lớn cũng có hại

| Thiết kế | Rủi ro |
|---|---|
| Pool nhỏ hơn concurrency cần | Borrow timeout, p99 cao |
| Pool khổng lồ, nhiều kết nối idle | Memory buffers, file descriptors tăng |
| Quên trả resource về pool | Pool leak, eventually exhausted |
| Blocking Streams trong cache pool | `XREADGROUP BLOCK` chiếm connection |
| Pub/Sub dùng chung pool request | Subscriber kéo dài connection |
| Nhiều pod reconnect đồng thời | Connection storm khi failover/restart |

Nên tách Redis command pool, connections cho blocking stream reads và Pub/Sub subscriber. Hạn chế số connections/pod và có backoff/jitter khi phục hồi.

### 7.4. Pipeline giảm chờ nhưng không tăng tính nguyên tử

~~~text
Tuần tự:
 SET a → wait reply → SET b → wait reply → SET c

Pipeline:
 SET a
 SET b
 SET c
 wait/read replies theo thứ tự
~~~

Pipeline vẫn gửi từng command; mỗi command có kết quả riêng. Khi timeout giữa batch, client có thể **không biết lệnh nào đã được thực thi**. Không retry mù một batch có `INCR`, `LPUSH` hoặc `XADD` mà không có idempotency.

Redis Cluster cần client hiểu topology và route pipeline theo node/slot; một pipeline của standalone Jedis connection không tự xử lý mọi shard.

### 7.5. Bounded pipeline và client output buffers

Nếu client đẩy hàng trăm nghìn requests mà không đọc replies, Redis có thể tăng output buffer, memory pressure và ngắt slow clients theo cấu hình. Client cũng giữ nhiều futures/results trong RAM.

Cần giới hạn batch size, đo số replies và bytes, backpressure và khả năng Redis xử lý. Batch tối ưu phụ thuộc payload, RTT, command mix và server CPU.

### 7.6. Retry non-idempotent và timeout

~~~text
Java gọi INCR views; Redis đã tăng counter.
Reply bị mất trên đường mạng; Java timeout.
Java retry INCR → có thể tăng lần hai.
~~~

Một `MOVED`/`ASK` reply có semantics khác với network timeout **không có reply**. Khi kết quả commit không rõ, dùng event/request ID và reconciliation ở nguồn có thẩm quyền, không coi mọi lỗi kết nối là “command chưa chạy”.

### 7.7. Tách connections theo mục đích

~~~mermaid
flowchart TD
    A["Java service"] --> B["Redis pool: GET/SET/INCR"]
    A --> C["Dedicated blocking XREADGROUP reader"]
    A --> D["Dedicated Pub/Sub subscriber"]
    B --> E[("Redis")]
    C --> E
    D --> E
~~~

Không để long-blocking reads làm cạn connection pool cho API latency-sensitive. Một app có pool đúng vẫn cần timeout và graceful shutdown.

## 8. TLS, socket buffers và mạng khi tải cao

### 8.1. TLS có overhead thực nhưng cần giữ security contract

Mã hóa/giải mã, handshake và certificate validation tiêu thụ CPU và thời gian. Với QPS cao và payload nhỏ, TLS có thể tạo bottleneck ở crypto hoặc làm tail latency xấu nếu connections thường xuyên được tạo lại.

Không tắt TLS chỉ để benchmark đẹp hơn khi production yêu cầu encryption. Thay vào đó:

- Reuse TLS connections và dùng pool.
- Chọn thuật toán/cipher theo security policy và hỗ trợ client/server.
- Theo dõi CPU breakdown và connection churn.
- Kiểm tra expiry, DNS/hostname và certificate.
- Chạy benchmark với TLS giống production.

### 8.2. Slow clients và Redis output buffer

Client không đọc kịp response hoặc subscriber Pub/Sub chậm khiến Redis phải giữ bytes trong client output buffer. Một command trả data rất lớn có thể làm buffers tăng nhanh.

Quan sát read-only:

~~~redis
INFO clients
CLIENT LIST
INFO memory
~~~

`CLIENT LIST` có thể chứa thông tin endpoint/metadata nhạy cảm; cần ACL/redaction. Các trường buffer và giới hạn khác nhau theo Redis version. Không tăng output buffer vô hạn để “chữa” client đang không xử lý được traffic.

### 8.3. TCP_NODELAY, Nagle, keepalive, socket options

TCP có nhiều cơ chế: Nagle/delayed ACK, congestion control, retransmission, TCP keepalive và socket buffers. Những thay đổi ở kernel hay client chỉ phù hợp nếu **đã đo chứng cứ tương ứng**.

Một bước kiểm tra:

1. Có network RTT/loss/retransmit thật không?
2. Connection pool có đang mở mới quá nhiều không?
3. Có request sync tuần tự quá nhiều không?
4. Payload và response size có quá lớn không?
5. Client Redis library có socket options được hỗ trợ nào?
6. Có sự khác biệt giữa lab và production network path không?

TCP keepalive có thể giúp phát hiện idle broken connections trong điều kiện phù hợp; **không giảm propagation RTT của một GET bình thường**.

### 8.4. Băng thông nội bộ replication cũng cần tính

Redis primary gửi replication stream tới replica, Cluster resharding di chuyển key, AOF/RDB sync có thể chuyển nhiều dữ liệu. Nếu replication cùng chia NIC với application, bandwidth bão hòa làm cả latency người dùng và lag tăng. Đo throughput và retransmits trên **host/node liên quan**, không chỉ tổng metrics của service.


## 9. Swap, page fault và giới hạn bộ nhớ

### 9.1. Redis cần truy cập memory pages liên tục

Redis chủ yếu thao tác trên dữ liệu trong RAM. Nếu OS đã swap một số pages chứa dữ liệu Redis ra thiết bị lưu trữ, một lệnh `GET` chạm vào trang đó có thể bị **major page fault** và đợi page-in I/O.

~~~text
Redis đọc một key
  → địa chỉ memory nằm trên trang bị swap out
  → kernel fault handler tải trang từ swap device
  → Redis thread chờ I/O
  → latency của key đó tăng; các request khác có thể phải chờ
~~~

Vì xử lý Redis nhạy với tail latency, **swap activity của Redis process** là tín hiệu đáng điều tra. Không thể giả định SSD/NVMe “đủ nhanh để swap giống RAM”.

### 9.2. Major faults không phải lúc nào cũng là swap

Major page fault nghĩa là kernel phải làm thao tác I/O để cấp dữ liệu, có thể đến từ **file-backed memory** hoặc swap. Không suy rằng mọi `majflt` tăng đều do Redis keyspace bị swap.

Phải kết hợp:

- `vmstat` swap-in/swap-out counters.
- `VmSwap` của Redis process nếu được kernel hỗ trợ.
- Swap usage của cgroup/container.
- Page fault rate và disk read latency.
- RSS, used_memory, memory pressure của host.
- Thời gian p95/p99 Redis tăng.

### 9.3. Công cụ đọc trạng thái swap

Trên host Linux có quyền phù hợp:

~~~bash
free -h
vmstat 1
cat /proc/<redis-pid>/status
cat /proc/vmstat
~~~

Thay `<redis-pid>` bằng PID thật. Trong `vmstat`, các cột `si`/`so` thường phản ánh swap input/output. `VmSwap` trong `/proc/PID/status` có thể cho biết swapped anonymous pages liên quan process, nhưng độ chi tiết phụ thuộc kernel.

Với cgroup v2, một số hệ thống cung cấp `memory.swap.current` và `memory.events` ở path của cgroup; path không cố định giữa container runtimes. Không đọc một file không tồn tại rồi kết luận “swap = 0” cho toàn host.

### 9.4. Redis OOM reply khác Linux OOMKilled

| Tình huống | Cơ chế | Hệ quả |
|---|---|---|
| Redis trả `OOM command not allowed...` | `maxmemory` + eviction policy không cho giải phóng đủ memory | Một số lệnh ghi thất bại, process vẫn có thể sống |
| Linux/container OOMKilled | Hệ điều hành/cgroup không đủ bộ nhớ theo giới hạn | Redis bị kill, ngắt kết nối, có thể failover |
| Redis latency tăng do swap | Pages bị đọc lại từ storage | p99 tăng dù process chưa crash |
| Redis allocation/fragmentation | RSS cao dù dataset nhỏ hơn | Risk host pressure/OOM |

`maxmemory` **không phải hard cap cho RSS**. Client buffers, allocator fragmentation, replication/AOF buffers và copy-on-write khi fork có thể khiến RSS vượt ngưỡng.

### 9.5. Không đồng nhất vm.swappiness=0 với “không bao giờ swap”

`vm.swappiness` là một kernel policy ảnh hưởng cân bằng reclaim anonymous/file-backed pages, không phải một công tắc ma thuật bảo đảm Redis không swap ở mọi kernel/môi trường. Nếu RAM không đủ hoặc cgroup bị pressure, vẫn có rủi ro OOM và latency.

Trên Redis latency-sensitive host chuyên dụng, mục tiêu thường là **không có swap I/O với Redis**, nhưng cách đạt mục tiêu phụ thuộc kiến trúc host/container và chính sách SRE:

- Cấp đủ RAM và chừa headroom.
- Không colocate workloads tiêu tốn nhiều RAM khi không kiểm soát.
- Theo dõi `si`/`so`, memory pressure và RSS.
- Xem xét swap policy ở host/cgroup đúng phạm vi quản trị.
- Không chạy `swapoff -a` trên production shared host vì có thể gây memory pressure/OOM.
- Không mặc định dùng `mlockall`: memory locking có đặc quyền, hạn chế và có thể làm pressure trên host khác tệ hơn.

### 9.6. Memory fragmentation và defragmentation

Redis allocator có thể giữ memory pages chưa trả lại OS ngay sau khi key được xóa/evict. Do đó `used_memory` giảm nhưng `used_memory_rss` có thể vẫn cao.

Active defragmentation, trong bản Redis hỗ trợ, có thể giảm fragmentation nhưng tiêu thụ CPU. Không bật/tune trực tiếp production chỉ từ một giá trị `mem_fragmentation_ratio`; cần xem kích thước dataset, overhead, RSS history và p99.

## 10. BGSAVE, AOF rewrite và copy-on-write

### 10.1. Fork và COW tạo thêm áp lực RAM

Nhiều Redis deployments thực hiện RDB background save hoặc AOF rewrite thông qua fork process và copy-on-write (*COW*).

~~~text
Parent Redis phục vụ request
  |
  +-- fork --> Child đọc snapshot để ghi RDB/AOF
  |
  +-- Parent tiếp tục cập nhật nhiều pages
      --> COW copies, RAM vật lý tăng
~~~

Ban đầu parent và child có thể chia sẻ nhiều pages. Khi parent ghi vào pages, OS phải cấp thêm pages để tách bản sao; mức tăng memory tùy tần suất ghi, dữ liệu thay đổi, workload và thời gian child sống.

### 10.2. BGSAVE “background” vẫn có chi phí

- Fork một process có thể làm main thread pause trong thời gian ngắn, phụ thuộc kích thước page tables, kernel và môi trường.
- COW page faults và memory allocations tăng trong giai đoạn write churn.
- Child ghi snapshot tạo disk I/O và cạnh tranh với các tác vụ khác.
- Storage chậm khiến child chạy lâu hơn, mở rộng cửa sổ COW.
- Nếu RAM headroom quá ít, có thể xuất hiện pressure hoặc container OOMKilled.

Các hiện tượng này giải thích vì sao Redis p99 có thể tăng vào thời điểm persistence mặc dù application command mix không đổi.

### 10.3. Các metric nên đối chiếu

~~~redis
INFO persistence
INFO stats
INFO memory
LATENCY LATEST
~~~

Tùy Redis version, các field hữu ích có thể gồm `rdb_bgsave_in_progress`, `rdb_last_bgsave_status`, `rdb_last_cow_size`, `aof_rewrite_in_progress`, `aof_last_cow_size` và `latest_fork_usec`.

Không tự suy một giá trị “bgsave ok” nghĩa là fork không gây latency, hay một COW size thấp nghĩa là không có memory fragmentation.

### 10.4. AOF fsync: hiệu năng đánh đổi độ bền

| Policy `appendfsync` | Ý nghĩa thường gặp | Đánh đổi |
|---|---|---|
| `always` | Đồng bộ bền vững thường xuyên theo cơ chế AOF | I/O overhead lớn hơn, ảnh hưởng latency |
| `everysec` | Fsync gần mỗi giây theo cơ chế phiên bản | Thường cân bằng latency và RPO, vẫn có cửa sổ mất ghi |
| `no` | Để OS quyết định thời điểm flush theo cơ chế | Có thể giảm overhead nhưng khó kiểm soát RPO |

Chi tiết xử lý AOF background fsync, các lệnh xác nhận durability và restart behavior phụ thuộc Redis build/config. **Không đổi từ `always` sang `no` trên production chỉ để cải thiện benchmark** vì đó là thay đổi cam kết dữ liệu.

### 10.5. Disk contention khác với swap nhưng có thể cộng dồn

Nếu Redis dùng cùng storage cho AOF, RDB và swap, thì một đợt AOF rewrite cùng swap-in tạo ra contention trên disk. Không thể chữa bằng tăng CPU nếu giới hạn thực là I/O queue và memory pressure.

Đo disk latency/bandwidth theo device hoặc volume với công cụ OS/cloud phù hợp, đối chiếu thời gian Redis fork/rewrite và p99. Không mặc định `iowait` tăng là bằng chứng duy nhất cho storage bottleneck.

### 10.6. Cluster và replica có persistence cost riêng

Mỗi primary/replica có thể phát sinh fork/COW, buffers và disk I/O. Trong failover/resharding, replication/copy data tăng network và CPU, có thể trùng với background saves. Phải quan sát **từng node** thay vì chỉ trung bình trên toàn cluster.

## 11. Linux vm.overcommit_memory: fork và chính sách cấp phát

### 11.1. Tại sao Redis thường nhắc overcommit?

Trên Linux, cơ chế fork của Redis cho RDB/AOF rewrite có thể cần kernel chấp nhận cam kết bộ nhớ ảo của parent/child. Nếu chính sách memory overcommit quá hạn chế, `fork()` có thể thất bại dù COW dự kiến giúp parent/child chia sẻ phần lớn pages.

Redis vận hành trên nhiều bản Linux thường khuyến nghị kiểm tra `vm.overcommit_memory` và dùng giá trị `1` theo yêu cầu vận hành Redis của bản build, đặc biệt khi gặp cảnh báo background save/fork liên quan memory.

### 11.2. Quan sát trước khi điều chỉnh

~~~bash
sysctl vm.overcommit_memory
cat /proc/sys/vm/overcommit_memory
free -h
~~~

Những giá trị Linux truyền thống:

| Giá trị | Ý nghĩa cấp Linux khái quát |
|---:|---|
| 0 | Kernel heuristic overcommit |
| 1 | Cho phép overcommit cấp phát bộ nhớ ảo ở mức rộng hơn |
| 2 | Chính sách strict overcommit dựa trên commit limit |

Điều chỉnh `vm.overcommit_memory=1` thường được đề cập trong hướng dẫn Redis để giảm lỗi fork do commit checks, **nhưng không tạo RAM vật lý**. Hệ thống thiếu RAM vẫn có thể bị OOM killer hoặc swap pressure.

### 11.3. Cách chỉnh trong môi trường thử nghiệm

Ví dụ cú pháp quản trị Linux **chỉ để hiểu cách thay đổi**, cần quyền hệ thống và kế hoạch rollback:

~~~bash
sudo sysctl -w vm.overcommit_memory=1
~~~

Thiết lập persistent tùy distro và hệ thống quản lý cấu hình. **Không tự chạy lệnh này trên production, host dùng chung hoặc Kubernetes node** nếu chưa có đánh giá tác động của toàn bộ workload.

### 11.4. Overcommit và noeviction là hai lớp độc lập

`vm.overcommit_memory` là một chính sách **kernel allocation/commit**, còn `maxmemory-policy noeviction` là một chiến lược **Redis key eviction**. Đổi một cái không sửa cái kia:

- Đổi overcommit không làm `noeviction` bắt đầu xóa key.
- Đổi maxmemory-policy không giải quyết việc kernel từ chối fork theo commit policy.
- Cả hai không thay thế dự trù RAM, COW headroom và kiểm thử restore.

### 11.5. Khi fork thất bại, xem log và RAM thật

Các nguyên nhân có thể khác ngoài overcommit: cgroup memory, process limits, kernel pressure, sự cố OS hoặc thông tin runtime. Cần log lỗi chính xác, Redis INFO persistence, OS metrics và backup RPO trước khi quyết định điều chỉnh.

## 12. Transparent Huge Pages (THP) và độ trễ Redis

### 12.1. THP làm gì?

Transparent Huge Pages cho phép Linux quản lý một số trang bộ nhớ lớn nhằm giảm chi phí page table/TLB trong workload phù hợp. Tuy nhiên với Redis, THP từng được ghi nhận có thể gây **latency spikes và COW overhead** trong một số Linux/Redis deployments, nhất là khi fork và ghi dữ liệu.

Không suy rằng THP luôn xấu cho mọi ứng dụng, kernel và version. Cần dựa vào Redis documentation của build đang dùng cùng kết quả benchmark.

### 12.2. Quan sát THP status

Linux thường có các đường dẫn như:

~~~bash
cat /sys/kernel/mm/transparent_hugepage/enabled
cat /sys/kernel/mm/transparent_hugepage/defrag
~~~

Tùy kernel/distro có thể khác path hoặc thêm chế độ mới. Các output thường cho biết mode được chọn bằng ngoặc vuông. Đọc status chỉ là một bước; cần kiểm tra process actually sử dụng huge pages và latency thực tế.

### 12.3. Ví dụ thay đổi THP trong lab

Một số hướng dẫn vận hành Redis truyền thống khuyên tắt THP cho Redis latency-sensitive. Ví dụ cú pháp trên Linux **chỉ để tham khảo trong lab**:

~~~bash
echo never | sudo tee /sys/kernel/mm/transparent_hugepage/enabled
~~~

Đây là thay đổi host-level, có thể ảnh hưởng các ứng dụng khác, và không nhất thiết tồn tại sau reboot. Đừng áp dụng trực tiếp production hoặc tất cả Kubernetes nodes; phải kiểm tra kernel version, chính sách platform, khả năng rollback và bài benchmark p99.

### 12.4. Vì sao THP liên quan tới fork/COW?

Khi child persistence tồn tại, việc kernel quản lý các pages lớn và tách pages sau write có thể làm tăng overhead trong một số cấu hình, nhưng chi phí cụ thể thay đổi theo kernel và workload. Theo dõi cùng lúc:

- `latest_fork_usec` và persistence child duration nếu có.
- `rdb_last_cow_size`/`aof_last_cow_size` khi được expose.
- Memory RSS, page faults, THP usage theo OS metrics.
- Redis end-to-end p99 trong các đợt write-heavy.

Nếu p99 không cải thiện khi thay THP ở lab, đừng cố giữ thay đổi chỉ vì một hướng dẫn cũ.


## 13. Linux TCP backlog, file descriptors và giới hạn kết nối

### 13.1. Accept backlog là gì?

Redis lắng nghe TCP connections thông qua socket listen. Trong giai đoạn hàng nghìn clients kết nối cùng lúc (restart storm, autoscaling, failover), có thể có các kết nối chờ server accept.

Hai lớp cấu hình thường được quan tâm:

- Redis config `tcp-backlog`: yêu cầu backlog của listening socket.
- Linux `net.core.somaxconn`: giới hạn kernel áp dụng đối với backlog của `listen()`.

Nếu Redis cấu hình backlog cao hơn giới hạn kernel, **giới hạn hiệu lực có thể bị kernel khống chế**. Nhưng tăng `somaxconn` không giải quyết traffic GET chậm khi connection đã mở sẵn.

### 13.2. Đọc cấu hình liên quan

Với quyền phù hợp:

~~~redis
CONFIG GET tcp-backlog
CONFIG GET maxclients
CONFIG GET tcp-keepalive
INFO clients
~~~

Trên Linux:

~~~bash
sysctl net.core.somaxconn
ss -ltn
ulimit -n
~~~

`ss -ltn` hiển thị TCP listening sockets, backlog fields theo hệ thống; không tự suy từ một snapshot rằng tất cả connection bursts đều thành công. `ulimit -n` trong shell hiện tại không nhất thiết là limit của **Redis service process** nếu Redis chạy qua systemd/container.

### 13.3. Một ví dụ thay đổi sysctl trong lab

~~~bash
sudo sysctl -w net.core.somaxconn=1024
~~~

Lệnh trên là **minh họa cú pháp thay đổi host**, không phải khuyến nghị đặt 1024 cho mọi hệ thống. Giá trị hợp lý phụ thuộc kernel, Redis `tcp-backlog`, connection burst, networking và host workload. Phải có quyền, kế hoạch rollback, kiểm tra config persistence và policy SRE trước khi chạy ngoài lab.

### 13.4. File descriptor và maxclients

Mỗi Redis client TCP connection tiêu thụ tài nguyên như file descriptor và buffers. Redis còn cần FDs cho files/sockets nội bộ. Các giới hạn có thể đến từ:

- `maxclients` của Redis.
- Per-process open files limit (`RLIMIT_NOFILE`), thường do systemd/container cấu hình.
- Host-wide file descriptor capacity.
- Memory dành cho client buffers và xử lý connection.

Nếu tăng `maxclients` mà không tăng giới hạn process một cách phù hợp, Redis có thể không thực sự phục vụ đủ client. Ngược lại, tăng các giới hạn OS không giải quyết vấn đề **pool leak** hoặc ứng dụng mở quá nhiều connections.

Trên Linux, có thể đọc giới hạn của process:

~~~bash
cat /proc/<redis-pid>/limits
cat /proc/sys/fs/file-max
ss -s
~~~

Không đặt `LimitNOFILE`/`ulimit -n` vô hạn một cách mù quáng. Cần kiểm tra memory/CPU, số connection mỗi pod, traffic bursts và giới hạn platform.

### 13.5. TIME_WAIT và ephemeral port exhaustion

Một Java client mở/đóng connection cho mỗi API call có thể tạo nhiều TCP sockets ở trạng thái TIME_WAIT, tốn tài nguyên network và local ephemeral ports, đặc biệt khi nối qua NAT/sidecar.

Không chữa bằng cách tắt cơ chế TCP an toàn hoặc copy các sysctl `tcp_tw_*` cũ không còn phù hợp với kernel mới. Hướng đúng thường là:

- Connection pooling/reuse.
- Hạn chế reconnect loops.
- Timeout và shutdown đúng vòng đời.
- Đo `ss -s`, socket states và connection creation rate.
- Kiểm tra NAT/conntrack capacity nếu traffic qua gateway.

### 13.6. Bảng phân biệt connection issue với CPU bottleneck

| Triệu chứng | Dữ kiện cần xem | Hướng giả thuyết |
|---|---|---|
| Connect timeout khi nhiều pod khởi động | Listen backlog, SYN retransmits, connection rate | Backlog hoặc network pressure |
| Connection refused ngay cả khi host reachable | Redis not listening, bind/port/firewall | Server state/config |
| Existing GET connections chậm | RTT, CPU, pool wait, swap | Thường **không** do accept backlog |
| maxclients errors | `INFO clients`, FDs, configs | Server connection capacity |
| Java pool borrow timeout | Pool utilization, leaks, blocking calls | Client-side capacity |
| Nhiều TIME_WAIT | Connections created/s, close rates | Thiếu reuse/pooling |
| TCP retransmits tăng | Network interface, drops, RTT | Packet loss/congestion |

## 14. Storage, virtualization, cgroups và thiết lập host bổ sung

### 14.1. Redis data ở RAM không nghĩa disk performance không liên quan

Disk I/O có thể xuất hiện do:

- RDB save và AOF append/fsync/rewrite.
- Swap/page-in hoặc OS reclaim.
- Snapshot/backup ở tầng storage.
- Logs và workloads colocated trên cùng volume.
- Container overlay filesystems hoặc network-attached storage.

Một `GET` bình thường không phải disk read theo kiểu database on-disk, nhưng khi OS đang bị I/O pressure hoặc Redis pages swapped, command latency vẫn bị ảnh hưởng.

### 14.2. Các lệnh quan sát storage

~~~bash
iostat -xz 1
vmstat 1
df -h
df -i
~~~

`iostat` thuộc gói sysstat; format fields tùy version. Cần chú ý device utilization, latency, queued I/O, disk throughput và `await` khi phù hợp. Không kết luận chỉ từ một giá trị `%util` vì NVMe/multi-queue storage có hành vi khác đĩa đơn.

`df` xác minh capacity/inodes; không phải lệnh đo latency. Disk full có thể làm BGSAVE/AOF failure và sau đó Redis ngừng nhận write theo cấu hình, ngay cả khi cache reads vẫn nhanh.

### 14.3. Cgroup memory limit và OOM killer

Trong Kubernetes, một Redis pod có memory limit có thể bị kill khi total memory consumption vượt limit, kể cả khi Redis `used_memory` chưa vượt `maxmemory`.

Những thành phần cần tính:

~~~text
Redis dataset/memory allocator
+ Client input/output buffers
+ Replication & AOF buffers
+ Fragmentation / allocator overhead
+ Persistence fork/COW
+ Process & kernel accounting
--------------------------------
RSS/container memory used (không bằng một metric đơn lẻ)
~~~

Kiểm tra **cgroup/container OOM event** và Redis `INFO memory` theo cùng timeline. Đừng chỉ tăng `maxmemory` vì thấy `used_memory` thấp hơn RAM limit.

### 14.4. CPU steal, hypervisor và noisy neighbors

Trên máy ảo, CPU steal time có thể làm Redis chờ được hypervisor cấp vCPU, tăng tail latency dù service không tăng command complexity. Shared hosts còn tranh CPU/memory bandwidth/network với tiến trình khác.

Khi p99 xấu nhưng Redis SLOWLOG không ghi gì:

1. Quan sát CPU throttling và steal.
2. Quan sát Redis main thread runnable/scheduler wait theo metrics OS.
3. Xem network RTT/retransmits.
4. Xem swap/page faults.
5. Kiểm tra Java pool wait và GC.
6. Đối chiếu thời điểm BGSAVE/rewrite.

### 14.5. Linux readahead và disk tuning không phải tối ưu đầu tiên cho GET

Nếu Redis data nằm trong RAM, đổi `vm.dirty_*`, block device read-ahead, I/O scheduler hay filesystem mount option không tự giúp một lệnh `GET` đang giới hạn bởi CPU hoặc network RTT.

Các thiết lập storage có thể ảnh hưởng AOF/RDB và recovery, nhưng phải đo đúng workload và đảm bảo durability. Không lấy bộ sysctl “Redis tuning” trôi nổi trên mạng rồi áp vào mọi node.

### 14.6. Linux, Docker, WSL2 và managed services

Các lệnh Linux trong bài áp dụng trên môi trường thực có quyền tương ứng. Trong Docker/Kubernetes, nhiều `sysctl` là **host-level** hoặc bị giới hạn vì liên quan toàn node; một số tham số được phép đặt theo namespace, số khác không.

Nếu chạy Redis trên Docker Desktop/WSL2 hoặc Windows development host, các kernel settings và số liệu host/container cần được đo trong **môi trường Linux thực sự đang chạy Redis**, không lấy `ulimit` của một shell Windows rồi coi là Redis process limit.

Managed Redis có thể không cho thay THP, overcommit hay kernel sysctl; trong trường hợp đó cần dùng dịch vụ hỗ trợ, chọn instance size/topology và giám sát các chỉ số provider có cung cấp.

## 15. Công cụ chẩn đoán Redis và cách đọc đúng

### 15.1. INFO: bắt đầu từ góc nhìn server

Trên Redis được phép đọc:

~~~redis
INFO server
INFO stats
INFO memory
INFO clients
INFO cpu
INFO commandstats
INFO persistence
INFO replication
~~~

Ví dụ các nhóm chỉ số quan trọng:

| INFO section | Một số dấu hiệu | Không thể kết luận riêng lẻ |
|---|---|---|
| `cpu` | `used_cpu_sys`, `used_cpu_user` hoặc biến thể theo version | CPU có bão hòa một core không nếu không đo rate |
| `stats` | `instantaneous_ops_per_sec`, input/output kbps, `total_net_*_bytes` | Latency của từng API |
| `memory` | `used_memory`, `used_memory_rss`, fragmentation, buffers | Mọi pages luôn nằm trong RAM |
| `clients` | `connected_clients`, blocked clients và buffers | Pool wait ở phía Java |
| `commandstats` | Per-command calls/time/errors/rejections theo version | Network RTT hay Java serialization |
| `persistence` | RDB/AOF status, fork/COW metrics | Data durability hoàn chỉnh của mọi write |
| `replication` | Role, replica status, lag/offset | Một write đã bền vững ở mọi replica |

Redis counters nên được lấy **delta theo thời gian**. Một số fields có thể không hiện diện trong phiên bản hoặc chế độ server đang dùng; telemetry collector phải xử lý missing fields.

### 15.2. SLOWLOG đo phần nào?

~~~redis
SLOWLOG LEN
SLOWLOG GET 10
CONFIG GET slowlog-log-slower-than
CONFIG GET slowlog-max-len
~~~

SLOWLOG ghi các command **có thời gian thực thi xử lý ở Redis vượt threshold**, không đo toàn bộ thời gian round-trip client/network hoặc chờ pool. Thông số thời gian có ý nghĩa theo đơn vị của Redis version (thông dụng microsecond).

Nếu client đo p99 200 ms nhưng Redis SLOWLOG trống, các giả thuyết vẫn có thể là:

- RTT cao hoặc packet retransmission.
- Java connection pool wait/GC.
- Redis event loop bị scheduler delay/CPU throttling.
- Slow client reads và output buffer pressure.
- Background fork/COW hoặc storage/host events.

**SLOWLOG trống không chứng minh Redis end-to-end nhanh.**

### 15.3. LATENCY subsystem

Redis có một số lệnh hỗ trợ phân tích các latency events đã được cấu hình ghi nhận:

~~~redis
LATENCY LATEST
LATENCY DOCTOR
CONFIG GET latency-monitor-threshold
~~~

Nếu latency monitor chưa được bật (threshold không phù hợp), không thấy event **không chứng minh** không có latency spike. Lệnh và event names phụ thuộc version; theo dõi cùng dashboard OS và client.

Một ví dụ thay threshold trên **lab**, cần bảo đảm policy quan sát và overhead phù hợp:

~~~redis
CONFIG SET latency-monitor-threshold 100
~~~

Giá trị ví dụ là ngưỡng millisecond trong những Redis versions hỗ trợ theo cách này; không áp production chỉ để có log đẹp, vì thay cấu hình có scope vận hành.

### 15.4. redis-cli --latency và --latency-history

Đo từ nơi chạy client:

~~~bash
redis-cli -h 10.0.0.10 -p 6379 --latency
redis-cli -h 10.0.0.10 -p 6379 --latency-history
~~~

Cách này thực hiện nhiều phép đo request-response tới Redis theo khả năng `redis-cli`, hỗ trợ xem min/avg/max hoặc biến động theo thời gian. Kết quả là **latency nhìn từ vị trí đo**, bao gồm mạng và event loop, không phải một phép tách server command time.

Cần giữ test ngắn/phù hợp và giám sát overhead. Một công cụ đo không tự tính SLO ứng dụng có TLS, pool, serialization và batch khác với CLI.

### 15.5. redis-cli --intrinsic-latency

Trên môi trường Linux/hỗ trợ, có thể dùng:

~~~bash
redis-cli --intrinsic-latency 10
~~~

Đây là phép đo **intrinsic scheduling latency** trên host chạy công cụ trong khoảng thời gian chỉ định, không cần truy vấn một Redis endpoint. Nó có thể giúp phát hiện host scheduling jitter/noisy neighbor.

Nên chạy trên **host tương ứng** với nơi Redis đang chạy hoặc trong môi trường được phép, không chạy từ laptop rồi suy server có cùng intrinsic latency. Công cụ tạo một số CPU work, cần đánh giá overhead khi hệ thống đang căng tải.

### 15.6. Không dùng MONITOR làm tracing thường trực trên Redis production

~~~redis
MONITOR
~~~

`MONITOR` có thể gửi luồng các command đang được thực thi tới client, tạo CPU/network overhead và nguy cơ lộ metadata/payload nhạy cảm. Không bật cho production high-QPS chỉ vì cần tìm lệnh chậm.

Ưu tiên `INFO commandstats`, SLOWLOG, application tracing có redaction và sampling. Nếu buộc dùng MONITOR trong lab, giới hạn duration/traffic và bảo vệ dữ liệu.

### 15.7. Công cụ OS cần đối chiếu đúng thời gian

~~~bash
top -H -p <redis-pid>
pidstat -u -p <redis-pid> 1
vmstat 1
iostat -xz 1
ss -tin
~~~

Công cụ nào cũng có giới hạn; không làm một lần rồi kết luận toàn bộ incident. Cần **timestamp** chung giữa app metrics, Redis logs và OS. Đối với managed service, dùng observability/telemetry được provider hỗ trợ.


## 16. Java/Jedis: đo riêng pool wait và Redis round-trip

### 16.1. Một ví dụ phân tách thời gian

Đo request ở Java application rất quan trọng vì Redis server không thấy thời gian thread đợi pool hoặc JSON decode.

Ví dụ sau dùng API JedisPool phổ biến, Redis **lab** ở `127.0.0.1:6379`, và chỉ chạy một số thao tác GET read-only:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class RedisTimingProbe {
    public static void main(String[] args) {
        JedisPool pool = new JedisPool("127.0.0.1", 6379);

        try {
            for (int i = 0; i < 20; i++) {
                long beforeBorrow = System.nanoTime();

                try (Jedis jedis = pool.getResource()) {
                    long afterBorrow = System.nanoTime();

                    String value = jedis.get("lab:perf:lesson:101");

                    long afterGet = System.nanoTime();
                    double borrowMs =
                        (afterBorrow - beforeBorrow) / 1_000_000.0;
                    double redisCallMs =
                        (afterGet - afterBorrow) / 1_000_000.0;

                    // Không log raw payload hoặc thông tin nhạy cảm.
                    System.out.printf(
                        "borrow=%.3fms get=%.3fms hit=%b%n",
                        borrowMs, redisCallMs, value != null);
                }
            }
        } finally {
            pool.close();
        }
    }
}
~~~

Giải thích:

- `borrowMs` là khoảng thời gian có thể gồm chờ pool, khởi tạo resource/connection nếu cần và overhead của thư viện.
- `redisCallMs` bao gồm serialize request, network round-trip, Redis processing, nhận/giải mã reply trong Java; **không chỉ CPU Redis**.
- Ví dụ không đo `JSON parse` hoặc toàn bộ HTTP request; muốn chia tiếp cần timestamp thêm trước/sau các pha.
- 20 samples là **minh họa code**, không phải một benchmark đủ độ tin cậy.

Phiên bản Jedis và cấu hình TLS/ACL/pool có thể khác nhau. Trong production nên dùng một client/pool chuẩn của ứng dụng và framework telemetry thay vì in ra stdout trên từng request.

### 16.2. Không dùng System.nanoTime sai cách

`System.nanoTime()` thích hợp cho đo **elapsed duration** trong cùng process, không phải wall-clock timestamp để đối chiếu trực tiếp với Redis log. Khi phân tích incident, dùng timestamp có clock synchronization và tracing context để liên kết events.

Một số sai lầm:

- Đo `System.currentTimeMillis()` cho mỗi request microsecond-level rồi cho rằng đủ độ phân giải.
- In log đồng bộ trong hot path, khiến chính log I/O làm méo latency.
- Lấy mean của 20 request rồi tuyên bố p99 production.
- Quên warm-up JVM/JIT và kết nối đầu tiên có handshake.
- Đo read timeout nhưng không ghi nhận failed requests.
- Thêm retry mà không tính tổng thời gian và ảnh hưởng idempotency.

### 16.3. Các metric nên xuất từ Java

~~~text
redis_pool_borrow_seconds{client="cache"}
redis_command_duration_seconds{command="GET",node="..."}
redis_command_errors_total{kind="timeout"}
redis_command_errors_total{kind="oom"}
redis_reconnect_total
redis_pool_active_connections
redis_pool_idle_connections
redis_pool_pending_borrows
redis_cache_hit_total{domain="lesson"}
redis_cache_miss_total{domain="lesson"}
api_request_duration_seconds{route="/lessons/{id}"}
~~~

Những tên metric là **đề xuất**, không phải built-in Jedis/Redis fields. Label node/route cần được chuẩn hóa để không tạo cardinality vô hạn; không dùng userId hoặc raw keys làm labels.

### 16.4. Lựa chọn client và topology

- Redis standalone: pool tới đúng server.
- Sentinel: client/pool hiểu master discovery và reconnect khi failover.
- Redis Cluster: `JedisCluster`/Lettuce Cluster-aware client, route theo slot và xử lý `MOVED`/`ASK`.
- Pub/Sub: dedicated subscriber connection, callback ngắn.
- Redis Streams blocking read: connection/worker riêng.
- TLS: cấu hình trên **mọi** connection/node target, không chỉ seed.

Một driver hiểu topology giúp tránh lỗi routing, nhưng không tự xóa network RTT, swap và CPU pressure. Đừng giải quyết mọi timeout bằng cách tăng redirect/retry budget vô hạn.

### 16.5. Connection pool nên có backpressure

Nếu Redis đang quá tải mà Java tiếp tục tạo nhiều request hơn, queueing có thể khiến cả Redis và JVM suy giảm. Dùng:

- Bounded pool và max wait rõ ràng.
- Timeouts theo tổng request budget.
- Rate limits/circuit breakers theo dependency.
- Không retry storm sau failover hoặc disk incidents.
- Ưu tiên giảm backend traffic hoặc degrade cache optional traffic trước.
- Với write critical, trả lỗi minh bạch và có recovery/idempotency theo business contract.

## 17. Benchmark hiệu năng có kiểm soát

### 17.1. Cần tái tạo điều kiện, không benchmark theo cảm tính

Một bài đo có giá trị nên ghi:

| Biến | Cần cố định hoặc đo |
|---|---|
| Redis build/version | Standalone, Cluster hay managed service |
| Dataset | Số key, kiểu String/Hash/Set/Streams, TTL, hot keys |
| Payload | Distribution kích thước request/response |
| Command mix | Tỷ lệ GET/SET/INCR/HGETALL/EVAL/... |
| Client | Jedis/Lettuce version, pool size, pipeline depth |
| Network | RTT, bandwidth, TLS, cross-zone, packet loss |
| CPU | vCPU, quotas, throttling, NUMA/host usage |
| Memory | maxmemory, RSS, swap policy, cgroup limit |
| Persistence | RDB/AOF, appendfsync, background rewrite |
| Concurrency | In-flight requests, connections, request rate |
| Measurement | Duration, warm-up, errors, p50/p95/p99 |

Nếu chỉ thay Redis `maxmemory-policy`, ví dụ benchmark LRU/LFU, đừng đồng thời đổi host CPU, network path và persistence; không còn biết biến nào làm hiệu năng đổi.

### 17.2. redis-benchmark là baseline, không phải toàn bộ SLA

Trên **Redis lab riêng**:

~~~bash
redis-benchmark -h 127.0.0.1 -p 6379 -n 100000 -c 50 -q -t get,set
~~~

Lệnh minh họa tạo tải và có thể ghi các key test; **không chạy trên production**. `redis-benchmark` có các option batch/pipeline, payload size và TLS khác nhau theo build; xem help của phiên bản đang dùng trước khi thêm flags.

Kết quả throughput của tool không tự bằng ứng dụng thật vì:

- Key distribution có thể khác;
- Payload thường nhỏ/đồng nhất;
- Client có thể cùng host với Redis;
- Không phản ánh JVM GC/serialization/HTTP;
- Không phản ánh Redis Streams, Cluster redirects hoặc transaction trong production;
- Có thể thiên lệch nếu chỉ chọn peak throughput mà bỏ qua p99.

### 17.3. Ba bài thử tách CPU, network và swap

**Thử A — CPU/command mix:**

- Đặt client và Redis trong một lab có RTT thấp, đủ RAM, không swap.
- Dùng workload nhỏ nhưng QPS cao.
- Tăng concurrency và command complexity theo kế hoạch.
- Quan sát main-thread CPU, throughput, commandstats, SLOWLOG và p99.

**Thử B — Network RTT/pipeline:**

- Dùng cùng Redis dataset và command mix.
- So sync tuần tự với bounded pipeline.
- Thử network path hoặc môi trường giả lập RTT được phép, giữ CPU/TTL tương đương.
- Đo p95/p99, bytes/s và Redis CPU. Không dùng network shaping trên đường production.

**Thử C — Memory pressure:**

- Chạy Redis/container lab riêng với ngân sách memory có kế hoạch.
- Tăng dataset tới mức gần budget, theo dõi RSS, page faults và memory events.
- Không cố tình gây swap storm/OOM trên host dùng chung.
- Nếu lab cho phép, quan sát tính tương quan của swap I/O và p99; dừng theo safety threshold.

### 17.4. Cần có giai đoạn warm-up và steady state

Đầu bài test có thể gồm DNS/TLS handshake, tạo connections, JVM JIT/GC warm-up và cache chưa nóng. Nên phân biệt:

1. Startup/warm-up.
2. Steady state với traffic chính.
3. Burst/peak hoặc workload chuyển dịch.
4. Background persistence/rewrite đang xảy ra.
5. Recovery sau failover, reconnect hoặc scaling.

Một giá trị p99 duy nhất không cho biết bài test đang ở giai đoạn nào.

### 17.5. Cẩn trọng coordinated omission

Nếu tool chỉ phát request mới sau khi request trước hoàn thành, giai đoạn hệ thống bị stall có thể khiến tool **phát ít request hơn**, làm latency histogram không ghi nhận đầy đủ mức ảnh hưởng theo lịch traffic mong muốn.

Với performance engineering nghiêm túc, cân nhắc bài test **open-loop/constant arrival rate** và ghi nhận queueing/dropped requests, đồng thời theo dõi khả năng hệ thống thực chịu được load. Không dùng một benchmark client bị block để kết luận p99 production vẫn ổn.

### 17.6. Bảng kết quả minh họa

| Thay đổi giả định | Throughput | p99 | Redis CPU | Nhận xét |
|---|---:|---:|---:|---|
| Sync GET, RTT 3 ms | 10k ops/s | 18 ms | 25% | Nhiều thời gian ở network |
| Bounded pipeline | 35k ops/s | 12 ms | 70% | Ít round trips; CPU trở thành giới hạn mới |
| Same pipeline + CPU quota thấp | 26k ops/s | 80 ms | Throttling | Cgroup CPU limit |
| Same pipeline + swap pressure | 12k ops/s | 200 ms | CPU không cao | Major faults/page-in |

**Tất cả con số giả định**; không phải kết quả đo từ công cụ trong phiên làm việc này. Bảng minh họa cách bottleneck **dịch chuyển** khi thay một điều kiện.

## 18. Runbook chẩn đoán và tối ưu theo triệu chứng

### 18.1. Bắt đầu từ điều kiện nào?

Một runbook hữu ích bắt đầu với:

1. Ghi timestamp và **p50/p95/p99 end-to-end** từ phía application.
2. Xác định Redis instance/shard, role, Redis version và deployment.
3. Lấy `INFO stats`, `INFO cpu`, `INFO memory`, `INFO persistence` theo time window.
4. Đọc SLOWLOG/LATENCY nếu được phép và đã cấu hình.
5. Đọc OS CPU throttling, steal, RSS/swap, disk I/O và network retransmission.
6. Đo Java pool wait, connection churn, retries và garbage collection.
7. Phân loại giả thuyết trước khi thay OS/kernel/Redis settings.
8. Thực hiện lab/canary có rollback và so sánh metrics sau thay đổi.

### 18.2. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Xác minh | Hướng ưu tiên |
|---|---|---|---|
| Một core Redis luôn cao | Command complexity, Lua blocking | CPU per thread, SLOWLOG | Giảm lệnh nặng, data modeling, sharding |
| CPU host cao nhưng Redis không cao | Noisy neighbor, TLS, backup khác | mpstat, top, CPU profiles | Isolate workloads/capacity |
| p99 tăng khi pod dùng hết CPU quota | Cgroup throttling | Throttled time/periods | Đánh giá CPU resources |
| Redis CPU thấp, RTT cao | Network path/loss | ss RTT/retransmit, app trace | Placement/reuse/pipeline |
| Java pool wait cao | Pool quá nhỏ/leak/blocking calls | Pool metrics | Sửa pool/lifecycle |
| Có swap-in, page faults và p99 spikes | Swapped pages | vmstat, VmSwap, disk read | Tăng RAM, swap policy |
| RSS vượt container limit | COW, buffers, fragmentation | INFO memory, OOM events | Headroom/capacity |
| Spike đúng lúc BGSAVE | Fork/COW/disk contention | INFO persistence, latest_fork | Tune backup, RAM/disk |
| Spike khi AOF fsync | Durability I/O overhead | Disk latency, AOF metrics | Capacity/storage, không hy sinh RPO tùy tiện |
| Nhiều connection refused lúc startup | Backlog/maxclients | ss, INFO clients, logs | Connection rate, somaxconn/backlog |
| TLS CPU cao | Crypto/handshake churn | CPU profile, TLS connects/s | Reuse connections, tune hợp lệ |
| Cluster MOVED/ASK nhiều | Reshard/failover/topology stale | CLUSTER INFO/NODES, client redirects | Topology refresh, đúng endpoint |
| GET lớn chậm, SLOWLOG ít | Response serialization/network | Payload sizes, output bytes | Giảm response/pagination |
| Redis INFO ổn nhưng API chậm | JVM GC, serialization, thread wait | Java tracing/GC/pool | Sửa client/API |

### 18.3. Thay đổi hệ điều hành phải có giả thuyết cụ thể

| Tham số/nhóm cấu hình | Khi đáng kiểm tra | Không chữa được |
|---|---|---|
| `vm.overcommit_memory` | Fork failures/Redis warning phù hợp | Thiếu RAM thật, network RTT |
| THP | p99 spikes/fork/COW trên build/kernel phù hợp | Pool leaks, sai Redis command |
| `net.core.somaxconn` | Listen backlog saturation lúc connect burst | Existing GET latency do network |
| Process `nofile` / `maxclients` | File descriptor/client connection limits | Slow Lua, huge responses |
| CPU quota/cpuset | Throttling và scheduler pressure | Swap, replication lag logic |
| Swap policy/capacity | Swap I/O trong Redis process | Application retry semantics |
| AOF fsync/storage | Disk write/fsync pressure | TCP RTT; còn rủi ro durability |
| Network placement/RTT | Client-server khác vùng, nhiều round trips | Redis main-thread saturation |

### 18.4. Những thao tác không được áp dụng mù quáng

- Không chạy `swapoff -a` trên host production không có RAM headroom.
- Không tắt THP/chỉnh sysctl trên shared Kubernetes node nếu chưa có thay đổi được duyệt.
- Không tăng `maxmemory` đúng bằng giới hạn container.
- Không chuyển AOF fsync sang chế độ kém bền hơn chỉ để giảm latency.
- Không chạy `MONITOR` lâu dài hoặc `KEYS *` trên keyspace lớn.
- Không bật hàng loạt I/O threads mà không kiểm thử version và CPU benefit.
- Không tăng `maxclients` vô hạn để che connection leak.
- Không retry `INCR`/`XADD` mù khi kết quả timeout không rõ.
- Không lấy một lần `redis-benchmark` làm cam kết p99 của ứng dụng.

### 18.5. Kết thúc incident bằng kiểm chứng sau thay đổi

Sau can thiệp, xác minh:

- p95/p99 API và error rate giảm thật, trong cùng điều kiện tải.
- Redis command mix và CPU bottleneck đã thay đổi theo giả thuyết.
- Connection pool và network RTT ổn định.
- Swap/page faults và OOM events không phát sinh.
- Persistence và replication vẫn đáp ứng RPO/RTO.
- Không có key/session/event quan trọng bị mất do đổi eviction.
- Metrics Cluster per-node không che hotspot còn tồn tại.
- Có đường rollback nếu tái phát, và ghi lại kết luận dựa trên dữ liệu.


## 19. Bài thực hành theo từng lớp bottleneck

**Phạm vi an toàn:** chỉ tạo tải hoặc thay cấu hình trên Redis lab/staging riêng. Không chủ động làm đầy RAM, bật swap, ngắt kết nối hay chạy `redis-benchmark` trên Redis production. Các lệnh Linux bên dưới đọc trạng thái khi có quyền; các thao tác host-level cần SRE phê duyệt và rollback.

### Bài 1 — Phân rã latency API Java

Một request có số liệu giả định:

~~~text
Pool borrow:         3,0 ms
Encode request:      0,1 ms
Network + Redis:     4,0 ms
Decode response:     1,0 ms
HTTP/application:    2,0 ms
~~~

**Yêu cầu:** tính tổng thời gian, giải thích tại sao Redis SLOWLOG không đo được thời gian Java chờ pool, đề xuất spans/metrics để xác minh từng pha.

### Bài 2 — RTT và 50 lệnh GET

Giả sử RTT client–Redis = 2 ms, mỗi lệnh `GET` chạy nhanh. So sánh 50 lời gọi sync tuần tự với pipeline 50 commands.

**Yêu cầu:** ước lượng phần RTT tuần tự (~100 ms trước overhead), mô tả tại sao pipeline có thể giảm chờ nhưng không giảm tổng reply bytes hoặc biến batch thành transaction.

### Bài 3 — Đo redis-cli latency từ hai vị trí

~~~bash
redis-cli -h 127.0.0.1 -p 6379 --latency
redis-cli -h 127.0.0.1 -p 6379 --latency-history
~~~

**Yêu cầu:** chạy trong lab với thời lượng phù hợp rồi so với phép đo từ client host khác. Phân biệt phép đo network+Redis với command execution time.

### Bài 4 — Lệnh lớn và event-loop blocking

Trong Redis lab có Set test vừa phải, so sánh `SMEMBERS` toàn Set với `SSCAN` theo batch. Đồng thời đo GET nhỏ.

**Yêu cầu:** quan sát CPU, SLOWLOG, response bytes và p99; giải thích tác động của payload/serialization và vì sao không nên benchmark trên production keyspace.

### Bài 5 — CPU throttling của container

Trên container Redis lab, so sánh throughput/p99 khi dùng một CPU quota vừa đủ với một quota thấp hơn, giữ nguyên workload.

**Yêu cầu:** quan sát throttled time/periods và apparent CPU; giải thích vì sao CPU usage trung bình có thể không đạt 100% dù p99 tăng.

### Bài 6 — Swap và major faults

Thu metrics được phép mà **không cố tình tạo swap storm**:

~~~bash
free -h
vmstat 1
cat /proc/<redis-pid>/status
~~~

**Yêu cầu:** phân biệt `si`/`so`, `VmSwap`, major page faults và disk I/O; giải thích tại sao major fault không phải lúc nào cũng là swap-in.

### Bài 7 — Fork, THP và copy-on-write

Quan sát một đợt `BGSAVE` trong Redis lab đã thiết lập persistence hợp lệ, đối chiếu `INFO persistence`, `INFO memory` và p99.

**Yêu cầu:** giải thích fork/COW, RAM headroom và vì sao một background save vẫn có thể ảnh hưởng latency; chỉ đề xuất thử THP sau khi có metric.

### Bài 8 — overcommit và giới hạn kernel

~~~bash
sysctl vm.overcommit_memory
cat /sys/kernel/mm/transparent_hugepage/enabled
sysctl net.core.somaxconn
~~~

**Yêu cầu:** nói rõ vấn đề mà từng setting có thể tác động; vì sao overcommit=1 không cấp thêm RAM vật lý và vì sao somaxconn không làm RTT giảm?

### Bài 9 — Backlog và số file descriptors

~~~redis
CONFIG GET tcp-backlog
CONFIG GET maxclients
INFO clients
~~~

Đối chiếu với `ss -ltn` và process limits trong lab.

**Yêu cầu:** phân biệt connection accept backlog, Redis maxclients và process nofile; vì sao tăng cả ba không chữa pool leak ở Java?

### Bài 10 — Java pool exhaustion

Thử pool nhỏ trong app test với 20 threads GET liên tục trên Redis lab.

**Yêu cầu:** đo pool borrow p99, active/idle/pending connections, timeout count và Redis SLOWLOG. Trình bày vì sao Java p99 có thể cao khi Redis command execution vẫn nhanh.

### Bài 11 — TLS và connection churn

Trong lab có chứng chỉ hợp lệ, so sánh reuse connections với việc liên tục mở/đóng connections; giữ command mix và payload.

**Yêu cầu:** đo handshake rate, CPU và p99; không đề xuất tắt TLS ở production nếu policy yêu cầu mã hóa.

### Bài 12 — Pipelining và retry non-idempotent

Một pipeline ghi gồm `SET`, `INCR` và `XADD` bị network timeout sau khi gửi.

**Yêu cầu:** giải thích vì sao không được retry toàn bộ batch mà không có checkpoint/idempotency; thiết kế request ID và đối soát.

### Bài 13 — Benchmark với độ trễ network giả lập

Trên mạng **thử nghiệm riêng**, chạy `redis-benchmark` với một workload nhỏ, sau đó mô phỏng RTT lớn hơn theo công cụ của lab.

**Yêu cầu:** phân biệt throughput và p99, ảnh hưởng pipelining, fixed concurrency và giới hạn của benchmark synthetic so với Java API production.

### Bài 14 — Redis Cluster hot shard

Một Cluster có ba primary, CPU của A/B/C lần lượt 95%/30%/35%, trong đó A sở hữu hot hash tag.

**Yêu cầu:** xác định vì sao thêm vCPU ở B không tự tăng throughput trên A. Nêu cách đo key/slot distribution và lựa chọn sharding/load balancing phù hợp với multi-key atomicity.

### Bài 15 — Coordinated omission

So sánh generator closed-loop chỉ gửi request khi request trước hoàn thành với generator open-loop theo arrival rate cố định, trong lab có pause ngắn.

**Yêu cầu:** phân tích vì sao closed-loop có thể ghi thiếu latency của request lẽ ra đến trong khoảng stall; ghi nhận dropped/timeout requests và tránh overload môi trường thử nghiệm.

### Bài 16 — Runbook khi CPU và swap cùng tăng

Kịch bản giả định:

~~~text
Redis main-thread CPU: cao
vmstat swap-in: tăng
RSS: sát container memory limit
AOF rewrite: đang chạy
Java p99: tăng mạnh
~~~

**Yêu cầu:** đưa thứ tự chẩn đoán; ưu tiên bảo vệ RAM/headroom và dữ liệu, không đổi `appendfsync` hoặc `swapoff -a` bừa bãi; có tiêu chí dừng và rollback.

### Bài 17 — SLOWLOG trống, API vẫn chậm

Một API p99=120 ms, Redis SLOWLOG trống, CPU thấp, Java pool borrow p99=85 ms.

**Yêu cầu:** đặt giả thuyết chính, bổ sung phép đo xác nhận, giải thích vì sao bật I/O threads hoặc đổi THP không phải bước đầu phù hợp.

### Bài 18 — Thiết kế dashboard end-to-end

Thiết kế dashboard có:

~~~text
API p50/p95/p99 + errors
Java pool wait + connection churn
Redis commandstats + SLOWLOG + LATENCY
OS CPU throttling, steal, swap-in/out, RSS, disk I/O
Network RTT, retransmits, bytes/s
Persistence fork/COW, replication lag, Cluster per-node load
~~~

**Yêu cầu:** định nghĩa một alert theo nguyên nhân có thể kiểm chứng, không chỉ một “Redis slow” alert; minh họa cách correlation bằng timestamps.

## 20. Tự kiểm tra và checklist vận hành

### 20.1. Câu hỏi tự kiểm tra

1. Latency end-to-end Java–Redis gồm những thành phần nào?
2. Tại sao Redis chạy lệnh nhanh mà API vẫn có p99 cao?
3. p50 và p99 khác nhau thế nào khi hệ thống gặp burst?
4. Vì sao một lệnh O(1) vẫn có thể chậm?
5. Main event loop Redis bị tác động bởi lệnh trả payload lớn ra sao?
6. Vì sao không được kết luận Redis tuyệt đối chỉ chạy một thread?
7. I/O threads có tự động chạy mọi command song song không?
8. Cgroup CPU throttling có thể làm p99 xấu khi apparent CPU thấp không?
9. Thêm vCPU có chữa một main-thread CPU bottleneck không?
10. NUMA locality ảnh hưởng Redis memory access thế nào?
11. Mạng RTT ảnh hưởng 50 lệnh tuần tự so với pipeline ra sao?
12. Pipeline có tự tạo transaction nguyên tử không?
13. Redis PING và ICMP ping khác nhau thế nào?
14. `SMEMBERS` một Set lớn có thể tạo vấn đề CPU/network gì?
15. Tại sao pool borrow wait không xuất hiện trong Redis SLOWLOG?
16. Pool quá lớn có thể làm Redis memory/FD tăng thế nào?
17. Slow client tác động Redis output buffer ra sao?
18. TLS có ảnh hưởng CPU/latency không? Có nên tắt TLS trên production?
19. Swap-in và major page faults có cùng nghĩa không?
20. Redis trả OOM khác với container bị OOMKilled như thế nào?
21. `maxmemory` có phải RSS hard cap không?
22. Vì sao không nên coi `vm.swappiness=0` là cam kết không swap?
23. BGSAVE và AOF rewrite tạo copy-on-write như thế nào?
24. `vm.overcommit_memory=1` giúp điều kiện nào, và không giúp điều gì?
25. THP có thể ảnh hưởng fork/COW và p99 trong tình huống nào?
26. Redis `tcp-backlog` và Linux `net.core.somaxconn` liên quan thế nào?
27. Vì sao tăng backlog không giảm RTT của existing GET connections?
28. `ulimit -n` trong shell có chắc là limit của Redis service không?
29. SLOWLOG đo execution time hay toàn bộ network+client time?
30. `redis-cli --intrinsic-latency` nên chạy ở host nào và đo gì?
31. Redis `INFO commandstats` có đo được Java serialization không?
32. AOF `appendfsync always` và `no` đánh đổi performance/durability ra sao?
33. Vì sao Redis Cluster một shard nóng không tự lấy CPU của shard khác?
34. Benchmark cần warm-up, payload distribution và command mix đúng vì sao?
35. Coordinated omission làm kết quả p99 lạc quan như thế nào?
36. Một network timeout sau `INCR` có thể tạo double increment vì sao?
37. Khi nào cần kiểm tra THP/overcommit thay vì tối ưu code client?
38. Vì sao một lần benchmark throughput cao không chứng minh SLO production đạt?
39. Những metric nào giúp phân biệt CPU, mạng, swap và pool bottlenecks?
40. Trước và sau một thay đổi OS/kernel, cần kiểm chứng các tiêu chí nào?

### 20.2. Ma trận quyết định cuối

| Dấu hiệu | Kiểm tra trước | Không tối ưu sai tầng |
|---|---|---|
| p99 cao, SLOWLOG trống | Pool, RTT, throttling, swap, fork | Không khẳng định Redis hoàn toàn khỏe |
| Một core Redis bão hòa | Command mix, Lua, payload | Không tự tăng vCPU vô hạn |
| RTT hoặc retransmits cao | Network path và connection reuse | Không chỉ tăng somaxconn |
| Pool borrow wait cao | Pool limits/leaks, blocking operations | Không cần đổi Redis policy ngay |
| Swap-in và major faults cùng tăng | Memory pressure, VmSwap, disk | Không vội tăng CPU |
| RSS vượt container limit | COW, buffers, fragmentation | Không đặt maxmemory bằng RSS limit |
| Spike đúng lúc BGSAVE | Fork, THP, COW, disk | Không coi background là zero impact |
| Connection bursts fail | Backlog, FDs, maxclients, reconnect | Không chỉ tăng GET timeout |
| AOF fsync chậm | Storage/RPO, write volume | Không đánh đổi durability tùy tiện |
| Cluster p99 tăng sau failover | Topology, routing, network và clients | Không khẳng định đã có đủ mọi write |

### 20.3. Checklist trước khi tối ưu production

- [ ] Có baseline p50/p95/p99 và error rate từ ứng dụng Java.
- [ ] Đã đo command mix, payload size, hot keys và số lượng in-flight requests.
- [ ] Đã kiểm tra Redis CPU theo thread/core, throttling và steal.
- [ ] Đã kiểm tra pool wait, connection reuse và retry rate ở client.
- [ ] Đã đo RTT, packet retransmission, throughput và network placement.
- [ ] Đã so sánh used_memory, RSS, fragmentation và swap activity.
- [ ] Đã ghi nhận fork/COW, persistence và disk latency đúng thời gian p99 spike.
- [ ] Đã kiểm tra Redis build/version, Linux kernel, cgroup và quyền quản trị.
- [ ] Chỉ xem xét overcommit, THP, backlog và nofile khi có bằng chứng liên quan.
- [ ] Không chạy MONITOR hoặc benchmark tải nặng trên Redis production.
- [ ] Đã thử thay đổi trong lab/canary, có SLO và ngưỡng dừng.
- [ ] Đã đánh giá tác động tới replication, AOF/RDB, RPO/RTO và dữ liệu.
- [ ] Có rollback, người phụ trách và bằng chứng so sánh trước/sau.
- [ ] Phân tích theo đúng Redis node/shard và vị trí ứng dụng, không chỉ trung bình cluster.

**Ghi nhớ:** Redis thao tác chủ yếu trong RAM nhưng hiệu năng end-to-end vẫn phụ thuộc **CPU event loop, cgroup scheduler, mạng/RTT, Java pool, swap/page faults, persistence fork/COW và Linux settings**. `SLOWLOG` không thay được đo latency phía client; `maxmemory` không phải RSS limit; `vm.overcommit_memory`, THP, `somaxconn` và `nofile` không phải các “nút tăng tốc” có thể bật đồng loạt. Quy trình đáng tin cậy là **đo đa tầng → đặt giả thuyết đúng bottleneck → thử có kiểm soát → xác nhận p95/p99, độ bền dữ liệu và khả năng rollback**.
