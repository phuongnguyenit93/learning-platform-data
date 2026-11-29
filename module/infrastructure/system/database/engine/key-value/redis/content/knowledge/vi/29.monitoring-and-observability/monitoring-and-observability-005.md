# Lệnh mỗi giây, lưu lượng mạng và độ trễ ứng dụng

Khi một ứng dụng Java sử dụng Redis để cache, duy trì phiên đăng nhập, xử lý hàng đợi hoặc lưu các cấu trúc String, Hash, Set, Sorted Set và Streams, ba tín hiệu thường được xem đầu tiên là **số lệnh Redis mỗi giây**, **lượng dữ liệu đi qua mạng** và **độ trễ mà ứng dụng thực sự cảm nhận**. Cả ba có liên quan nhưng không thay thế cho nhau: Redis có thể xử lý nhiều lệnh mỗi giây trong khi HTTP API vẫn chậm vì phải chuyển payload lớn, chờ connection pool hoặc giải mã JSON; ngược lại, Redis có thể có ops/s thấp nhưng một lệnh nặng lại kéo P99 của các request khác lên.

Bài học thuộc chương **Quan sát vận hành** của mô-đun Redis, tập trung vào việc biến các số liệu từ `INFO`, `SLOWLOG`, latency monitoring, hệ điều hành và Java client thành **bằng chứng vận hành có thể hành động**. Những ví dụ số là dữ liệu **giả định để minh họa**, không phải kết quả benchmark hay ngưỡng mặc định áp dụng cho mọi hệ thống.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Diễn giải `instantaneous_ops_per_sec` và tính tốc độ lệnh/giây từ `total_commands_processed`.
2. Phân biệt *counter*, *gauge*, *rate*, *histogram* và *percentile*; nhận diện reset counter sau restart/failover.
3. Sử dụng `total_net_input_bytes`, `total_net_output_bytes`, `instantaneous_input_kbps`, `instantaneous_output_kbps` đúng đơn vị.
4. Tách lưu lượng **client traffic** và **replication traffic** khi điều tra network.
5. Đọc `INFO commandstats` để tìm lệnh tăng tải và hiểu `calls`, `usec`, `usec_per_call`, `rejected_calls`.
6. Đọc `INFO latencystats`, `SLOWLOG` và `LATENCY DOCTOR`, biết điều gì **không** nằm trong những metric server này.
7. Thiết kế phép đo Redis **end-to-end command latency** từ Java và API **request latency** của HTTP service.
8. Giải thích P50/P95/P99, sự lệch giữa trung bình và tail latency, cùng bẫy gộp percentiles.
9. Chẩn đoán độ trễ do network RTT, TLS, payload, connection pool, server queuing, big key và JVM GC.
10. Dựng dashboard liên hệ throughput, bytes/s, command mix, error, latency và tài nguyên từng Redis node.
11. Đặt cảnh báo có độ tin cậy dựa trên SLO, thời gian kéo dài và tình trạng mất dữ liệu đo.
12. Thực hành thí nghiệm an toàn để phân biệt network-bound, client-bound và Redis command-bound.

## 2. Quan sát toàn bộ đường đi của một Redis request

```mermaid
flowchart LR
    A["HTTP request"] --> B["Java handler"]
    B --> C["Connection pool / queue"]
    C --> D["Serialization / Redis client"]
    D --> E["TLS + network RTT"]
    E --> F["Redis event loop / command"]
    F --> G["Reply bytes"]
    G --> H["JVM decode / application logic"]
    H --> I["HTTP response"]
    S["INFO / SLOWLOG / LATENCY"] -.-> F
    M["App metrics + tracing"] -.-> B
    M -.-> C
    M -.-> D
    M -.-> H
    N["Host/network metrics"] -.-> E
```

Một HTTP request có thể gọi Redis **nhiều lần**, nên thời gian của một lần `GET` không bằng thời gian của cả API:

\[
T_{\mathrm{HTTP}}\approx T_{\mathrm{app\_before}}
+T_{\mathrm{pool}}+\sum_{i=1}^{k} T_{\mathrm{RedisCall}_i}
+T_{\mathrm{app\_after}}+T_{\mathrm{other\ dependencies}}
\]

Đây là **mô hình tư duy**; khi có asynchronous calls, pipelining hoặc concurrency, không thể cứ cộng tất cả thời gian con vì các khoảng thời gian có thể chồng lấp.

### 2.1. Ba câu hỏi khác nhau

| Câu hỏi | Vị trí đo phù hợp | Không nên nhầm với |
| --- | --- | --- |
| Redis xử lý bao nhiêu lệnh/giây? | `INFO stats`, exporter | HTTP requests/s hoặc số giao dịch nghiệp vụ |
| Redis nhận/gửi bao nhiêu byte/giây? | `INFO stats`, OS NIC | Số byte JSON trả qua HTTP hoặc bytes của RDB trên đĩa |
| Một lệnh chậm bao nhiêu ở Redis? | `INFO latencystats`, `SLOWLOG` | End-to-end client latency |
| Java mất bao lâu để gọi Redis? | Timer client quanh Redis operation | Server execution time thuần túy |
| API mất bao lâu? | HTTP request metric/APM trace | Chỉ Redis latency |

### 2.2. Một Redis command không đồng nghĩa một request

Ứng dụng có thể xử lý một HTTP request bằng `HMGET`, `TTL` và `EXPIRE`, tức **3 Redis commands**. Một batch job có thể gửi 200 Redis commands nhưng chỉ được tính là **một job**. Một pipeline chứa nhiều commands vẫn được Redis thực thi từng lệnh.

Vì vậy, nếu API đạt 2.000 requests/s và mỗi request có trung bình 5 Redis commands, tải Redis khoảng 10.000 commands/s **trước khi tính** background workers, Pub/Sub, replication-related commands, client health checks và các nguồn khác. Đây là ví dụ giả định, không phải mối quan hệ bảo đảm khi có cache phía client/nhánh xử lý khác nhau.

## 3. Phân loại metric: counter, gauge, rate và histogram

| Kiểu | Ví dụ | Cách đọc |
| --- | --- | --- |
| **Counter** | `total_commands_processed`, `total_net_output_bytes` | Tích lũy, chủ yếu dùng chênh lệch theo thời gian |
| **Gauge** | `connected_clients`, `used_memory`, `blocked_clients` | Trạng thái ở thời điểm lấy mẫu |
| **Rate** | Commands/s, bytes/s | Tính từ counter hoặc Redis ước lượng tức thời |
| **Histogram** | Bucket latency Java/Prometheus | Số quan sát theo khoảng độ trễ, có thể gộp đúng cách |
| **Percentile/quantile** | P50, P95, P99 | Phân vị thời gian, không phải tổng/đếm |

Một lỗi phổ biến là lấy `total_commands_processed` hiển thị trực tiếp như “ops/s”. Đây là **tổng tích lũy**, chỉ khi lấy chênh lệch giữa hai mẫu mới có tốc độ trung bình của khoảng đó.

### 3.1. Công thức rate

Với hai mẫu tại thời điểm \(t_1\) và \(t_2\):

\[
\mathrm{OPS}_{[t_1,t_2]}=
\frac{C_2-C_1}{t_2-t_1}
\]

Trong đó \(C\) là `total_commands_processed` và \(t\) đo bằng **giây**.

Ví dụ:

```text
09:00:00  total_commands_processed = 10,000,000
09:00:10  total_commands_processed = 10,080,000
delta = 80,000 commands / 10 sec = 8,000 ops/s
```

Nếu dùng timestamp millisecond, phải chia delta milliseconds cho 1.000 trước khi tính. Không dùng phép trừ đơn vị khác nhau.

### 3.2. Counter reset không có nghĩa tải âm

`total_commands_processed` thường trở về giá trị thấp sau **Redis restart** hoặc counter được reset bằng thao tác quản trị. Nếu:

```text
Mẫu 1 = 15,000,000
Mẫu 2 =    200,000
```

thì `(C2-C1)/dt` sẽ âm. Đây **không phải “-1 triệu ops/s”**. Rate exporter phải phát hiện reset, dùng counter-aware functions như Prometheus `rate()` hoặc `increase()`, đồng thời kiểm tra `uptime_in_seconds`/`run_id`/event restart khi cần.

### 3.3. Mất mẫu và khoảng lấy số liệu

Hai mẫu cách nhau 30 giây cho giá trị **trung bình 30 giây**: có thể bỏ lỡ burst 1 giây rất cao. Redis `instantaneous_ops_per_sec` cũng là ước lượng dựa trên thời gian quan sát nội bộ, không phải phép đo mọi request ở độ phân giải nanosecond.

Khi điều tra burst, tăng độ phân giải **có kiểm soát** và dùng metrics ứng dụng/histograms, không poll Redis hàng nghìn lần/giây từ nhiều exporter.

## 4. INFO stats: bức tranh tổng thể về ops/s và bytes/s

Lệnh:

```redis
INFO stats
```

Một đoạn phản hồi **giả định**:

```text
# Stats
total_commands_processed:50000000
instantaneous_ops_per_sec:7200
total_net_input_bytes:110000000000
total_net_output_bytes:780000000000
instantaneous_input_kbps:950.50
instantaneous_output_kbps:5820.10
total_net_repl_input_bytes:0
total_net_repl_output_bytes:180000000000
instantaneous_input_repl_kbps:0.00
instantaneous_output_repl_kbps:1400.25
total_connections_received:45000
rejected_connections:2
total_error_replies:360
```

Tài liệu Redis định nghĩa các nhóm trường:

| Field | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `total_commands_processed` | Counter | Tổng số lệnh đã được server xử lý |
| `instantaneous_ops_per_sec` | Ước lượng rate | Lệnh Redis xử lý mỗi giây gần thời điểm đo |
| `total_net_input_bytes` | Counter byte | Tổng bytes Redis đọc từ mạng |
| `total_net_output_bytes` | Counter byte | Tổng bytes Redis ghi ra mạng |
| `instantaneous_input_kbps` | Rate KB/s | Tốc độ nhận dữ liệu mạng gần thời điểm đo |
| `instantaneous_output_kbps` | Rate KB/s | Tốc độ gửi dữ liệu mạng gần thời điểm đo |
| `total_net_repl_input_bytes` | Counter byte | Bytes input phục vụ replication |
| `total_net_repl_output_bytes` | Counter byte | Bytes output phục vụ replication |
| `instantaneous_input_repl_kbps` | Rate KB/s | Tốc độ input replication |
| `instantaneous_output_repl_kbps` | Rate KB/s | Tốc độ output replication |
| `total_connections_received` | Counter | Tổng kết nối được chấp nhận |
| `rejected_connections` | Counter | Kết nối từ chối vì `maxclients` |
| `total_error_replies` | Counter | Tổng error replies Redis phát ra |

Một số trường được thêm ở phiên bản mới; chỉ xuất metric khi node đang chạy cung cấp trường đó, không ép Redis cũ phải có mọi trường trong bảng.

### 4.1. instantaneous_ops_per_sec không phải số request HTTP

`instantaneous_ops_per_sec:7200` có nghĩa Redis ước lượng khoảng **7.200 commands mỗi giây** trên instance đang query. Nó không có nghĩa 7.200 người dùng đang hoạt động, 7.200 HTTP request thành công hay 7.200 transaction đã commit.

`PING` từ health checks, `INFO` từ monitoring và các command phục vụ background workloads cũng có thể tạo lưu lượng lệnh. Chỉ dùng ops/s như **tín hiệu khối lượng việc** và cần đối chiếu `INFO commandstats`/metrics ứng dụng để hiểu workload.

### 4.2. Ops/s cao chưa chắc xấu

Redis xử lý 50.000 `GET` nhỏ/s có thể có latency tốt nếu tài nguyên phù hợp, trong khi 200 `HGETALL` trên Hash cực lớn/s có thể gây CPU, network và output buffers cao. Big-O, kích thước trả về, contention và lệnh mix mới quyết định sức tải thực.

### 4.3. Ops/s thấp chưa chắc khỏe

Trong sự cố:

- Redis process bị block bởi một command/script dài.
- TCP connections đang bị treo/timeout.
- Phần lớn ứng dụng chờ connection pool.
- Traffic được load balancer chuyển sang node khác.

`instantaneous_ops_per_sec` có thể **giảm** trong khi user error rate và latency tăng. Cần đọc cùng error/timeout, Redis event loop và network metrics.

## 5. Tốc độ input/output và đơn vị

Với counters:

\[
\text{Input bytes/s}=\frac{\Delta\text{total\_net\_input\_bytes}}{\Delta t}
\]

\[
\text{Output bytes/s}=\frac{\Delta\text{total\_net\_output\_bytes}}{\Delta t}
\]

Ví dụ output counter tăng từ 2.000.000.000 lên 2.050.000.000 trong 10 giây:

\[
\frac{50{,}000{,}000}{10}=5{,}000{,}000\ \mathrm{bytes/s}
\]

Ở hệ SI: 5.000.000 bytes/s ≈ **5 MB/s**. Nếu tính MiB/s dùng \(2^{20}=1{,}048{,}576\), kết quả ≈ **4,77 MiB/s**. Không trộn MB (10⁶) với MiB (2²⁰), kb/s (kilobits) với KB/s (kilobytes).

### 5.1. KB/s và kbit/s

Redis đặt tên `instantaneous_output_kbps` để chỉ tốc độ **KB mỗi giây** theo tài liệu, không phải network **kilobits/s** (mặc dù ký hiệu “kbps” trong các ngành khác thường là kilobits/s). Để chuyển đổi sang bits/s về mặt số học, nhân bytes/s với **8**.

Để dashboard nhất quán, ưu tiên lấy counter byte và tính `bytes/s` theo một hệ đơn vị đã thống nhất, thay vì ngầm định suffix `kbps` của mọi nhà cung cấp cùng một nghĩa.

### 5.2. Tốc độ input thấp, output cao

Một mẫu:

```text
Input:   200 KB/s
Output:  12,000 KB/s
```

Có thể xảy ra khi:

- Nhiều `GET` với key ngắn nhưng value lớn.
- `HGETALL`, `SMEMBERS`, `ZRANGE` hoặc `XRANGE` trả collection lớn.
- Nhiều subscribers nhận Pub/Sub messages.
- Primary đang truyền replication stream hoặc full resync.

Không tự kết luận Redis bị tấn công chỉ vì output/input ratio lớn; phải xem **workload, recipients và replication**.

### 5.3. Input cao, output thấp

Có thể là:

- Nhiều `SET`/`HSET` với payload lớn, reply chỉ `OK`/integer.
- `XADD` ghi nhiều events.
- Load/import dữ liệu.
- Replica nhận stream từ primary.

Đối chiếu `INFO commandstats`, `INFO replication`, `INFO persistence` và bytes per command để phân biệt.

## 6. Lưu lượng replication không đồng nghĩa traffic của ứng dụng

Redis INFO có các trường replication riêng:

```text
total_net_repl_input_bytes
total_net_repl_output_bytes
instantaneous_input_repl_kbps
instantaneous_output_repl_kbps
```

Chúng giúp thấy những byte được Redis ghi nhận là **dành cho replication**. Trên primary có nhiều replica, output replication có thể tăng cao dù lượng request từ Java không đổi. Trên replica, input replication có thể lớn, trong khi server gần như không nhận write trực tiếp từ application.

### 6.1. Đừng tự trừ counters khi chưa hiểu định nghĩa

Các phiên bản Redis có thể cung cấp counters tổng và counters replication; việc muốn tách “client-only bytes/s” cần xác minh **total có bao gồm replication ra sao trong phiên bản/exporter đang dùng**, rồi mới quyết định phép trừ.

Không tự làm:

```text
client_output = total_net_output_bytes - total_net_repl_output_bytes
```

và mặc định đó là số chính xác trong mọi phiên bản. Kiểm tra docs/output phiên bản và so với network measurements ở OS. Tương tự, không cộng mọi counter lưu lượng vào nhau nếu một phần đã nằm trong tổng.

### 6.2. Full resynchronization có thể làm bùng network

Khi replica không thể partial resync, primary có thể phải truyền RDB snapshot rồi tiếp tục truyền replication stream. Những dấu hiệu liên quan:

```redis
INFO replication
INFO stats
INFO persistence
```

Theo dõi:

- `sync_full`, `sync_partial_ok`, `sync_partial_err`.
- Replication link/up/down, offset gap, `master_link_status`.
- `rdb_bgsave_in_progress`/fork/COW.
- Bytes/s network và độ trễ của request ứng dụng.

Nếu output tăng đúng lúc full sync, tăng thêm primary CPU/RAM/bandwidth có thể là triệu chứng quá tải replication, **không phải chỉ do HTTP API đột ngột trả thêm JSON**.

### 6.3. Primary và replica phải quan sát riêng

`INFO stats` trả số liệu **cho Redis process được query**, không cộng toàn Cluster hoặc cả replication topology. Một primary có thể output cao, replica input cao; nếu tổng hợp thiếu nhãn node và role sẽ đếm sai.

Với Cluster, phải dùng nhãn instance/node ID/role/shard và chỉ rõ metric muốn tính **physical network total** (mọi process) hay **logical application workload** (chỉ workload phục vụ API).

## 7. Tính bytes mỗi command, nhưng đừng coi là payload trung bình chính xác

Một phép tính hữu ích trong cùng khoảng:

\[
\mathrm{bytesPerCommand}_{out}
= \frac{\Delta\text{total\_net\_output\_bytes}}
{\Delta\text{total\_commands\_processed}}
\]

Nếu 10 giây có 50.000 Redis commands và 500 MB dữ liệu output, tỷ lệ xấp xỉ **10 KB/command** (theo quy ước đơn vị đang chọn).

Nhưng đây là **tỷ số aggregate để phát hiện thay đổi**:

- Có thể có Pub/Sub fan-out, replication, push messages.
- Client replies rất khác nhau: `PING` vài bytes, `HGETALL` có thể hàng MB.
- Có thể có network traffic mà không tương ứng một “business command” mới.
- Một số lệnh được pipeline, một số client đọc chậm hoặc bị ngắt.

Nếu bytes/command tăng gấp 10 lần, hãy phân tích command mix, response size theo API và traffic replication, không tự kết luận mọi Redis key đã tăng 10 lần.

### 7.1. Tách “thao tác” và “byte” khi báo cáo năng lực

| Thử nghiệm | Ops/s | Output/s | Kết luận có thể |
| --- | ---: | ---: | --- |
| A: GET value 100 B | 30.000 | Thấp | Chủ yếu giới hạn theo execution/network RTT |
| B: GET value 1 MiB | 600 | Cao | Có thể network/serialization-bound |
| C: HGETALL Hash lớn | 100 | Cao, CPU tăng | Có thể command CPU + response-bound |

Các số **chỉ là ví dụ trực quan, không phải benchmark thực tế**. Cần đo latency, CPU, bytes và bản chất từng lệnh mới khẳng định nút thắt.

## 8. INFO commandstats: command mix và thời gian thực thi theo loại lệnh

```redis
INFO commandstats
```

Một ví dụ **minh họa**:

```text
# Commandstats
cmdstat_get:calls=100000,usec=300000,usec_per_call=3.00,rejected_calls=0,failed_calls=0
cmdstat_hgetall:calls=100,usec=250000,usec_per_call=2500.00,rejected_calls=0,failed_calls=0
cmdstat_set:calls=20000,usec=120000,usec_per_call=6.00,rejected_calls=2,failed_calls=1
```

Ý nghĩa:

| Trường | Kiểu | Diễn giải |
| --- | --- | --- |
| `calls` | Counter | Số lệnh loại đó đã đi vào execution |
| `usec` | Counter microseconds | Tổng thời gian Redis ghi nhận xử lý loại command |
| `usec_per_call` | Average (µs) | Trung bình `usec/calls` |
| `rejected_calls` | Counter | Lệnh bị từ chối trước khi execution |
| `failed_calls` | Counter | Lệnh gặp lỗi trong execution |

Một số phiên bản Redis mới bổ sung các trường liên quan slowlog theo command, chẳng hạn `slowlog_count`/`slowlog_time_ms_max`; **không viết parser kỳ vọng một danh sách con cố định**.

### 8.1. Lệnh ít nhưng chiếm nhiều thời gian

Trong ví dụ:

- 100.000 lần `GET` dùng tổng 300.000 µs.
- 100 lần `HGETALL` dùng tổng 250.000 µs.

Số lệnh `HGETALL` chỉ bằng 0,1% số `GET`, nhưng tổng execution time **gần bằng** một workload GET lớn. Nếu chỉ xem tỷ trọng số lần gọi, có thể bỏ sót command đắt.

Để xếp hạng contributors, dùng **delta `usec`** giữa các mẫu, không xếp theo `usec` tích lũy từ đầu process nếu đang điều tra một khoảng sự cố mới.

### 8.2. Tính lệnh/giây theo từng command

\[
\mathrm{GET/s}=\frac{\Delta \mathrm{cmdstat\_get.calls}}{\Delta t}
\]

\[
\mathrm{HGETALL\ CPU\ time/s}
=\frac{\Delta \mathrm{cmdstat\_hgetall.usec}}{\Delta t}
\]

Đơn vị của vế thứ hai là **microseconds of command execution per second**, không phải percent CPU tuyệt đối. Nếu cần quy đổi thành utilization phải tính đúng ngân sách CPU/thread, version và những công việc ngoài command execution; không coi một tỷ số này là “CPU% của Redis server” đầy đủ.

### 8.3. Một lệnh có average thấp vẫn có outlier

`usec_per_call=20` nghĩa là trung bình 20 µs, nhưng **không** chứng minh P99 ≤20 µs. Có thể hàng triệu lệnh rất nhanh và một số cực chậm. Cần `INFO latencystats`, `SLOWLOG` và histogram ứng dụng.

### 8.4. total_commands_processed không luôn bằng tổng calls theo suy đoán

Khi so `total_commands_processed` với tổng `cmdstat_*.calls`:

- Các metric khác nhau có semantics riêng với rejected commands, command subtypes và internal operations.
- Counter có thể được reset tại thời điểm khác.
- Samples đọc từ nhiều `INFO` calls không cùng một thời điểm nguyên tử.

Không ép hai phía phải bằng chính xác từng lệnh ở một hệ đang chạy tải.

## 9. INFO latencystats: phân vị thực thi tại Redis

```redis
INFO latencystats
CONFIG GET latency-tracking
CONFIG GET latency-tracking-info-percentiles
```

Khi được bật, Redis cung cấp percentiles **thời gian thực thi command** theo loại lệnh, ví dụ:

```text
# Latencystats
latency_percentiles_usec_get:p50=2.000,p99=16.000,p99.9=50.000
latency_percentiles_usec_hgetall:p50=200.000,p99=6000.000,p99.9=15000.000
```

Đây là **output giả định**. Tên percentile thường xuất hiện `p50`, `p99`, `p99.9`; giá trị đo trong **microseconds**. Một `p99=6000` tương đương **6 ms**, không phải 6 giây.

### 9.1. Các percentile mặc định và cấu hình

Tài liệu Redis nêu phân vị mặc định **P50, P99, P99.9** trong `INFO latencystats` khi bật latency tracking. Có thể kiểm tra:

```redis
CONFIG GET latency-tracking
CONFIG GET latency-tracking-info-percentiles
```

Ví dụ thay đổi (chỉ thực hiện trên Redis test hoặc qua quy trình được duyệt):

```redis
CONFIG SET latency-tracking yes
CONFIG SET latency-tracking-info-percentiles "50.0 95.0 99.0 99.9"
```

Không coi cấu hình này là khuyến nghị phải đổi trên mọi production. Bản Redis, exporter và hệ thống metric cần được xác minh khi thay.

### 9.2. INFO latencystats không phải HTTP P99

Redis xử lý `HGET` trong 30 µs nhưng application có thể mất 8 ms do network RTT, connection pool, TLS, request scheduling, deserialization hoặc GC. Nếu `INFO latencystats` P99 thấp, còn Java command timer P99 cao, **điều tra trước ở các đoạn nằm ngoài Redis execution**.

### 9.3. Không cộng hay trung bình P99

Giả sử node A có `p99=1 ms` và node B `p99=20 ms`. Lấy `(1+20)/2=10,5 ms` **không phải P99 của toàn cluster**. Phải gộp phân phối/histogram thô có trọng số theo số observation, hoặc đo trực tiếp tất cả request từ ứng dụng.

Tương tự, P99 một HTTP endpoint không bằng tổng P99 của hai Redis calls trong endpoint. Hai đuôi phân phối có thể không xảy ra cùng lúc, lại còn có concurrency.

## 10. SLOWLOG: phát hiện lệnh chậm trên Redis server

```redis
CONFIG GET slowlog-log-slower-than
CONFIG GET slowlog-max-len
SLOWLOG LEN
SLOWLOG GET 10
```

`slowlog-log-slower-than` đo bằng **microseconds**:

```text
10000 µs = 10 ms
1000  µs =  1 ms
-1        = tắt ghi slowlog
0         = ghi mọi command (rất tốn trên production)
```

Giả sử log có entry về `HGETALL` chạy 70.000 µs (70 ms), thời gian đó thuộc **lệnh Redis đang thực thi**, không bao gồm thời gian trao đổi I/O với client. Nếu Java `GET` mất 200 ms vì response lớn hoặc network chậm, `SLOWLOG` không nhất thiết ghi lại toàn bộ 200 ms ấy.

### 10.1. Cần đối chiếu timestamp

Một entry slowlog có timestamp, duration, command/arguments (có thể được rút gọn) và thông tin client tùy phiên bản. Khi điều tra:

1. Chuyển timezone hợp lệ cho incident timeline.
2. So timestamp với P99 spike ở app, CPU, network và persistence.
3. Xác định key/type/cardinality của command được ghi.
4. Đo command trên môi trường test với dataset đại diện trước khi thay code.

### 10.2. Giới hạn SLOWLOG

- Chỉ giữ số lượng entry giới hạn bởi `slowlog-max-len`.
- Ngưỡng quá cao có thể bỏ lỡ nhiều sự kiện 2–5 ms ảnh hưởng SLO.
- Ngưỡng bằng 0 hoặc rất thấp có thể tăng overhead và lượng dữ liệu nhạy cảm thu thập.
- Nhiều lỗi ở tầng client không tạo slowlog entry.
- Không có entry mới **không chứng minh** đường Java → Redis đang nhanh.

### 10.3. Bảo vệ dữ liệu nhạy cảm

`SLOWLOG GET` có thể chứa tham số lệnh, key names, metadata client. Không xuất nguyên slowlog vào HTTP API hay lưu public logs. Hạn chế ACL tới lệnh quản trị, redaction và retention thích hợp.

**Không tự chạy `SLOWLOG RESET` khi chưa lưu evidence**; việc này có thể xóa dữ liệu phục vụ điều tra.

## 11. LATENCY LATEST, HISTORY và DOCTOR

Redis có subsystem theo dõi những sự kiện latency nội bộ:

```redis
CONFIG GET latency-monitor-threshold
LATENCY LATEST
LATENCY DOCTOR
LATENCY HISTORY command
```

Trong đó:

- `latency-monitor-threshold` là ngưỡng theo **millisecond** của latency-monitoring framework; nếu đặt 0, cơ chế này bị tắt.
- `LATENCY LATEST` cung cấp sự kiện và spike gần đây theo event type.
- `LATENCY HISTORY <event>` hiển thị lịch sử latency của **event name** được Redis ghi nhận, ví dụ `command` hoặc `fork` nếu event có tồn tại.
- `LATENCY DOCTOR` tổng hợp thông tin và khuyến nghị chẩn đoán.

### 11.1. Phân biệt hai họ “latency” trong Redis

| Họ metric | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `INFO latencystats` | `latency_percentiles_usec_get` | Phân vị execution latency của command, microseconds |
| `LATENCY LATEST` | Sự kiện `fork`, `command`… | Spike nội bộ theo event types, phụ thuộc threshold |
| `SLOWLOG` | Entry `HGETALL` 50 ms | Command execution vượt ngưỡng slowlog |
| Java timers | Redis GET call P99 8 ms | End-to-end client call |

Một hệ có `latency-monitor-threshold=0` có thể trả ít/không có events từ `LATENCY` nhưng `INFO latencystats` vẫn hoạt động nếu latency tracking được bật. **Không đánh đồng hai config** `latency-tracking` và `latency-monitor-threshold`.

### 11.2. Một số nguyên nhân event spike

- `command`: command execution lâu, thường do big collection/script.
- `fork`: tốn thời gian tạo child phục vụ RDB/AOF/replication.
- `aof-write`/`aof-fsync`: có thể liên quan disk.
- `expire-cycle` hoặc eviction-related work tùy phiên bản.

Không giả định mọi event name đều tồn tại ở mọi Redis version; đọc danh sách event thực từ `LATENCY LATEST`.

### 11.3. Không thay đổi ngưỡng chỉ vì muốn một biểu đồ đẹp

Nếu bật event monitoring ở ngưỡng quá thấp, có thể tạo nhiều dữ liệu chẩn đoán và overhead. Chọn mức theo SLA/phiên bản và có đánh giá tài nguyên. Trong incident, ghi lại ngưỡng đang dùng vì “không ghi sự kiện” có thể đơn giản là threshold cao hơn spike.

## 12. redis-cli --latency và --intrinsic-latency

Các chế độ CLI hữu ích:

```bash
redis-cli --latency -h redis-primary.internal -p 6379
redis-cli --latency-history -h redis-primary.internal -p 6379
```

Chúng kiểm tra thời gian request/reply theo cách của công cụ CLI, thường gần phép đo round-trip đơn giản. Cần auth/TLS phù hợp và test trong phạm vi được cấp quyền.

Để đánh giá độ trễ nội tại do scheduler/hệ điều hành trên **máy đặt Redis**, Redis có chế độ:

```bash
redis-cli --intrinsic-latency 100
```

Giá trị `100` trong ví dụ là **thời gian đo tính bằng giây**. Công cụ này đo ảnh hưởng scheduling của máy nơi nó chạy; nó **không gửi command tới Redis để đo Redis network RTT**.

### 12.1. Chạy trên host phù hợp

- `--latency` chạy từ host ứng dụng có thể phản ánh đường app → Redis.
- `--intrinsic-latency` nên chạy **trên host Redis** để khảo sát event scheduling tại host đó, không chạy trên laptop rồi kết luận host Redis có cùng profile.
- Công cụ liên tục tạo/tính mẫu có thể tiêu thụ tài nguyên; chỉ chạy có kiểm soát.
- Container, hypervisor, CPU throttling, noisy neighbors và TLS có thể làm kết quả khác giữa các host.

### 12.2. Đừng suy ra HTTP P99 từ redis-cli

Một phép đo `PING` với payload tối thiểu không đại diện cho `HGETALL` trên Hash 500.000 field hoặc flow API gồm nhiều commands và JSON parsing. Redis CLI giúp **phân vùng điều tra**, không thay thế instrumentation thực của Java.

## 13. Độ trễ ứng dụng: đo ít nhất ba khoảng thời gian

Trong Java service, nên tách:

1. **HTTP request duration:** từ lúc framework nhận request tới lúc response hoàn tất (định nghĩa rõ tại ingress hay app).
2. **Redis logical operation duration:** bao gồm connection acquisition, send, wait reply, deserialize tùy API instrument.
3. **Connection pool acquisition duration:** thời gian chờ có được connection trước khi gửi command.

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant J as Java service
    participant P as Jedis pool
    participant R as Redis
    U->>J: GET /profile/42
    J->>P: borrow connection
    Note over J,P: pool wait latency
    P-->>J: connection
    J->>R: HMGET user:42 ...
    Note over J,R: network + queue + command + reply
    R-->>J: fields
    J->>P: return connection
    J-->>U: HTTP response
```

### 13.1. Đo ở đâu để không double-count?

Nếu timer `redis_operation_duration` bắt đầu trước `pool.getResource()`, nó **đã chứa pool wait**. Khi vẽ breakdown, đừng cộng giá trị đó với pool wait một lần nữa.

Hai phương án hợp lệ:

- **Tách riêng:** `pool_wait` và `command_roundtrip` là hai khoảng không chồng nhau.
- **Bao trùm:** `redis_logical_operation` chứa cả hai; biểu diễn pool wait như **thành phần** của tổng, không phải cộng thêm.

Nên ghi định nghĩa timer thành tài liệu, vì hai ứng dụng có thể đều xuất metric `redis_latency` nhưng một nơi đo từ trước khi borrow pool, nơi khác đo sau.

### 13.2. Timeout không có nghĩa lệnh chưa chạy

Một request Redis có thể timeout sau khi gửi `INCR` nhưng trước khi nhận reply; trạng thái ghi có thể **không xác định từ góc nhìn client**. Metrics cần phân biệt:

- Redis command server trả lỗi.
- Kết nối/timeout trước khi gửi.
- Timeout hoặc connection reset sau khi đã gửi, không xác định outcome.
- Failover/routing error như `READONLY`/`MOVED`.

Không tự retry vô hạn một write có side effects chỉ để giảm error rate dashboard. Cần idempotency/request ID hoặc nguồn sự thật khác.

## 14. P50, P95, P99 và tail latency

P99 là giá trị mà khoảng **99% mẫu latency không vượt quá**, theo cách tính quantile của công cụ đo. Nó không phải “tối đa” và cũng không phải “thời gian chậm nhất”.

Một ví dụ 100 request:

```text
90 request: 1 ms
 9 request: 10 ms
 1 request: 800 ms
```

Kết quả:

- Trung bình \( (90\times1 +9\times10 +1\times800)/100=9.8\ \mathrm{ms}\).
- P50 gần 1 ms.
- P95 gần 10 ms, tùy phương pháp quantile.
- P99 có thể gần 10 ms hoặc nằm giữa 10 và 800 ms tùy thuật toán; **max = 800 ms**.

Đây là lý do phải ghi rõ phương pháp percentile/histogram và số mẫu: với vài chục request, **P99 rất nhiễu**.

### 14.1. Vì sao trung bình không đủ?

Một API có trung bình 3 ms vẫn có thể có tail latency 300 ms khiến 1% người dùng bị chậm. Trong hệ thống lớn, 1% của 1 triệu requests/ngày là **10.000 requests** có độ trễ ở phần đuôi.

### 14.2. Vì sao không tính trung bình các P99 của nhiều instance?

Hai Java pods có thể phục vụ số request rất khác nhau. P99 của pod A và pod B không thể cộng hoặc average để lấy P99 toàn service. Cần histogram buckets có thể gộp (ví dụ Prometheus histogram) hoặc centralized raw samples nếu phù hợp và đảm bảo cardinality/security.

### 14.3. Gộp histogram đúng mức

Với Prometheus classic histogram `http_request_duration_seconds_bucket`, để lấy P99 toàn service từ các pod:

```promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Đây là **ví dụ metric do ứng dụng instrument**, không phải Redis phát ra mặc định. Với Prometheus native histogram, cú pháp và khả năng tổng hợp có thể khác; dùng đúng kiểu histogram đã cấu hình.

Không tổng hợp `quantile="0.99"` từ client-summary mỗi pod bằng `avg()` rồi coi đó là P99 toàn service.

## 15. Phân rã độ trễ: queueing, CPU, RTT, decode

Một mô hình thực hành:

```text
Total Redis operation = pool_wait + client_encode +
  network_send + Redis_queue + Redis_execute +
  network_receive + client_decode
```

| Thành phần | Dấu hiệu | Hướng kiểm chứng |
| --- | --- | --- |
| Pool wait | Pool busy, active=max, wait tăng | Pool metrics, threads, leak/long borrow |
| Client encode/decode | JVM CPU/GC tăng, payload lớn | Allocations, profiler, response bytes |
| Network RTT | CLI/client RTT cao, Redis execution thấp | RTT từ cùng host/AZ, packet loss, TLS |
| Server queue | P99 tăng khi load cao, CPU bottleneck | QPS, Redis event loop, commandstats |
| Execution | `SLOWLOG`, `latencystats` tăng | Big key, Lua/Function, key encoding |
| Background I/O | Spike trùng fork/AOF | `INFO persistence`, OS I/O và CPU |

### 15.1. “SLOWLOG rỗng nhưng API chậm” không mâu thuẫn

Nếu một `GET` mất 3 µs trong Redis nhưng client chờ 20 ms vì TLS/network, SLOWLOG không ghi gì là hoàn toàn có thể. Tương tự nếu Java mất 100 ms chờ pool trước khi command được gửi, Redis không thể thấy khoảng chờ đó.

### 15.2. Mạng nội vùng cũng có jitter

Ngay cả trong một VPC/AZ, mạng có thể chịu packet retransmission, proxy sidecar, LB, CPU throttling và TLS handshake. Không dùng giá trị RTT “trung bình 0,5 ms” để bảo đảm P99 của mọi Redis request là 0,5 ms.

### 15.3. Little's Law để kiểm tra tính hợp lý

Trong một hệ thống ổn định, Little's Law:

\[
L = \lambda W
\]

với \(L\) là số công việc đồng thời trung bình, \(\lambda\) là thông lượng/giây và \(W\) là thời gian trung bình mỗi công việc.

Ví dụ application đạt 2.000 Redis operations/s với trung bình 5 ms/operation thì số operations *in flight* trung bình khoảng:

\[
2000\times0.005 = 10
\]

Đây là phép kiểm tra kế hoạch connection pool đơn giản **khi điều kiện áp dụng phù hợp**, không phải quy tắc đặt pool size đúng bằng 10. Bursts, P99, long-blocking operations và connection ownership có thể đòi hỏi dự phòng hoặc pool riêng.

## 16. Khi ops/s tăng nhưng latency tăng nhanh hơn

Tại mức tải nhẹ, tăng QPS có thể gần như không làm tăng latency. Khi Redis CPU, network, output buffers hoặc connection pool gần đạt giới hạn, **thời gian chờ** tăng nhanh; throughput có thể chững lại nhưng P99 vẫn tăng.

```mermaid
flowchart LR
    A["Traffic tăng"] --> B["Redis CPU / NIC / pool gần ngưỡng"]
    B --> C["Queueing tăng"]
    C --> D["P95 / P99 tăng"]
    D --> E["Timeout + retry"]
    E --> F["Tải tăng thêm"]
    F --> B
```

Đây là vòng lặp tích cực cần tránh: **retry không giới hạn** khi Redis chậm có thể làm Redis chậm hơn. Ngay cả khi từng retry hợp lệ, tải cộng dồn vẫn có thể vượt năng lực server.

### 16.1. Phân biệt throughput và capacity

- **Throughput thực tế:** số operations/s được Redis/ứng dụng xử lý thành công trong một khoảng.
- **Offered load:** số requests/s client muốn gửi, có thể lớn hơn throughput thành công.
- **Capacity:** khối lượng tối đa có thể đáp ứng dưới ràng buộc P99/error/SLO cụ thể.

Nếu công cụ benchmark báo 120.000 ops/s nhưng P99=2 giây và 10% timeout, không nên công bố Redis “đủ capacity 120.000 ops/s” cho một API có yêu cầu P99 dưới 50 ms.

### 16.2. Vì sao percentile xấu trước khi ops/s giảm?

Khi load tăng, server vẫn nhận nhiều lệnh. Nhưng command queueing, I/O và JVM pools bắt đầu tạo đuôi latency. Counter lệnh có thể tiếp tục tăng cao trong khi người dùng cảm thấy hệ thống chậm. Vì vậy dashboard cần đặt **OPS/s, P99, error rate trên cùng timeline**.

### 16.3. Dùng Little's Law để phát hiện nghẽn pool

Nếu Java xử lý 4.000 Redis operations/s và thời gian operation trung bình tăng từ 2 ms lên 40 ms:

```text
Trước: L ≈ 4000 × 0.002 = 8 operations in flight
Sau:   L ≈ 4000 × 0.040 = 160 operations in flight
```

Nếu pool chỉ cho tối đa 50 connections và operations giữ connection suốt thời gian đó, application có thể tích tụ pool wait/timeout. **Không lập tức tăng pool lên 160**; cần tìm nguyên nhân latency tăng và cân nhắc backpressure, request coalescing, batching và giới hạn concurrent calls.

## 17. Pipelining và batching thay đổi đường cong RTT

Ví dụ 100 `GET` liên tiếp qua đường mạng có round-trip gần 1 ms:

```text
100 GET tuần tự: ~100 lần chờ RTT
Pipeline 100 GET: có thể giảm đáng kể các lượt chờ
```

Pipelining giảm round-trip và overhead protocol ở client, nhưng Redis vẫn thực thi **100 commands**; `total_commands_processed` không trở thành 1 chỉ vì một pipeline được flush một lượt.

### 17.1. Tại sao OPS/s có thể tăng?

Nếu ứng dụng bị giới hạn bởi network RTT, pipelining giúp giữ Redis bận xử lý thay vì chờ từng phản hồi. Throughput có thể tăng, trong khi:

- CPU Redis tăng do làm nhiều việc hơn.
- Output buffers tăng nếu client đọc chậm.
- Client JVM giữ nhiều pending replies.
- Tail latency của batch lớn có thể tăng.

Đo đồng thời batch size, payload bytes, completed operations/s và P99 per-command/per-batch. Đừng tối ưu chỉ bằng cách tăng `pipelineSize` vô hạn.

### 17.2. Batch latency và command latency không giống nhau

Một batch 100 commands có thể mất 10 ms, nhưng con số đó **không chứng minh mỗi command mất 0,1 ms theo góc nhìn ứng dụng**. Các lệnh có thể chờ trong pipeline, bị head-of-line blocking và trả về cùng lúc.

Khi benchmark:

- Đo thời gian từ trước flush tới khi đọc xong tất cả replies (**batch latency**).
- Nếu cần per-command end-to-end latency, phải instrument thời điểm gửi/nhận riêng theo contract client.
- Không dùng `batch_duration/num_commands` làm P99 command.

### 17.3. Batching cũng phải có byte budget

100 GET với value 100 B khác 100 GET với value 1 MiB. Trong ví dụ thứ hai, response khoảng 100 MiB trước protocol overhead. Một pipeline “100 commands” không còn nhỏ chỉ vì con số 100.

Sử dụng **giới hạn cả số lệnh và tổng bytes dự kiến**, cùng timeout và khả năng hủy batch phù hợp.

## 18. Độ trễ mạng: RTT, bandwidth, TLS và output buffer

Redis sử dụng giao thức RESP qua network; tổng latency ngoài phần thực thi có thể do đường truyền và client handling.

### 18.1. RTT khi nhiều lệnh tuần tự

Nếu một API gọi Redis 8 lần tuần tự, mỗi lần có RTT 2 ms, thì chỉ phần network waiting có thể tới khoảng 16 ms, chưa tính execution. Một pipeline hoặc lệnh gộp như `HMGET` thay nhiều `HGET` có thể giảm round-trip nếu semantics và giới hạn payload phù hợp.

### 18.2. Bandwidth khi payload lớn

Một API trả 8 MiB dữ liệu Redis trên đường mạng hiệu dụng 100 Mbit/s có thời gian truyền lý tưởng tối thiểu xấp xỉ:

\[
\frac{8\times 2^{20}\ \mathrm{bytes}\times8\ \mathrm{bits/byte}}
{100\times10^6\ \mathrm{bits/s}}\approx0.67\ \mathrm{s}
\]

Đây là **lower bound lý tưởng**, chưa gồm protocol/TLS, network congestion, retransmission, processing và giới hạn thực tế của đường truyền. Nó cho thấy vì sao một `GET` với độ phức tạp lookup nhỏ vẫn có thể mất hàng trăm ms hoặc hơn.

### 18.3. TLS overhead

TLS bảo vệ dữ liệu và credential khi ứng dụng kết nối Redis, đặc biệt qua network không hoàn toàn tin cậy. TLS handshake có thể đắt nếu ứng dụng mở **một connection mới cho mỗi API request**, trong khi reuse connections qua pool giúp giảm số lần handshake.

Không tắt TLS chỉ để giảm latency trước khi đo:

- Connections created/s.
- Handshake time và certificate validation.
- Session reuse/connection keep-alive.
- CPU của app và Redis.
- Network packet loss, DNS và proxy.

### 18.4. Output buffer growth

Khi Redis sản xuất reply nhanh hơn client tiêu thụ, output buffers có thể tăng và dẫn đến disconnection theo `client-output-buffer-limit`.

Quan sát:

```redis
INFO clients
CLIENT LIST
INFO stats
```

Redis có metric như `client_output_buffer_limit_disconnections` trong `INFO stats` trên phiên bản hỗ trợ. Đối chiếu với `connected_clients`, `mem_clients_normal`, request sizes và loại lệnh lớn.

**Không mặc định tăng buffer limit để chữa nguyên nhân**; cần sửa response size hoặc client slow consumer. `CLIENT LIST` là thông tin nhạy cảm về địa chỉ/kết nối, chỉ lấy khi có quyền và xử lý logs bảo mật.

### 18.5. Kết nối mới liên tục

Nếu `total_connections_received` tăng nhanh đồng thời application latency tăng, có thể do:

- Java không reuse pool/connection.
- Load balancer đóng idle connections.
- TLS/auth handshake lặp lại.
- Redis bị chạm `maxclients`/`rejected_connections`.

Giải pháp cần đo pool utilization, reconnects/s và handshake, không chỉ tăng `maxclients` một cách mù quáng vì RAM/file descriptors cũng có giới hạn.

## 19. Java Jedis: thu hai mẫu Redis INFO và tính rate an toàn

Ví dụ Java 17, Jedis phiên bản hỗ trợ `Jedis.info(String section)`. Chương trình đọc hai mẫu cách nhau khoảng 10 giây từ **cùng Redis instance**, tính commands/s và bytes/s bằng đồng hồ monotonic. Đây là công cụ học/thử nghiệm; production nên dùng Redis exporter/monitoring tập trung thay vì hàng trăm service cùng tự polling.

```java
import java.util.HashMap;
import java.util.Map;
import redis.clients.jedis.Jedis;

public final class RedisRateProbe {

    record Snapshot(
        String runId,
        long atNano,
        long commands,
        long inputBytes,
        long outputBytes,
        long replicationOutputBytes
    ) {}

    static Map<String, String> parseInfo(String info) {
        Map<String, String> values = new HashMap<>();
        for (String line : info.split("\\r?\\n")) {
            if (line.isBlank() || line.startsWith("#")) continue;
            int idx = line.indexOf(':');
            if (idx <= 0) continue;
            values.put(
                line.substring(0, idx),
                line.substring(idx + 1)
            );
        }
        return values;
    }

    static long number(Map<String, String> data, String key) {
        String value = data.get(key);
        if (value == null) {
            throw new IllegalStateException("Missing INFO field: " + key);
        }
        return Long.parseLong(value);
    }

    static Snapshot sample(Jedis jedis) {
        Map<String, String> stats = parseInfo(jedis.info("stats"));
        Map<String, String> server = parseInfo(jedis.info("server"));
        String runId = server.get("run_id");
        if (runId == null) {
            throw new IllegalStateException("Missing Redis run_id");
        }

        return new Snapshot(
            runId,
            System.nanoTime(),
            number(stats, "total_commands_processed"),
            number(stats, "total_net_input_bytes"),
            number(stats, "total_net_output_bytes"),
            number(stats, "total_net_repl_output_bytes")
        );
    }

    static void printRates(Snapshot before, Snapshot after) {
        if (!before.runId().equals(after.runId())) {
            System.out.println("Redis instance restarted or changed; skip");
            return;
        }

        double sec = (after.atNano() - before.atNano()) / 1e9;
        long commands = after.commands() - before.commands();
        long input = after.inputBytes() - before.inputBytes();
        long output = after.outputBytes() - before.outputBytes();
        long repl = after.replicationOutputBytes()
                    - before.replicationOutputBytes();

        // Counter reset/clock anomalies: do not report negative rates.
        if (sec <= 0 || commands < 0 || input < 0 ||
                output < 0 || repl < 0) {
            System.out.println("Unusable sample/counter reset; skip");
            return;
        }

        System.out.printf("commands/s: %.1f%n", commands / sec);
        System.out.printf("input bytes/s: %.1f%n", input / sec);
        System.out.printf("output bytes/s: %.1f%n", output / sec);
        System.out.printf("repl output bytes/s: %.1f%n", repl / sec);
    }

    public static void main(String[] args) throws InterruptedException {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            Snapshot first = sample(jedis);
            Thread.sleep(10_000L);
            Snapshot second = sample(jedis);
            printRates(first, second);
        }
    }
}
```

### 19.1. Giải thích những lựa chọn trong mã

- `run_id` giúp nhận ra Redis instance khác hoặc process restart; một pool/reconnect có thể chuyển node giữa hai samples.
- `System.nanoTime()` đo **khoảng thời gian** monotonic, không dùng timestamp wall clock để trừ khi hệ thống NTP điều chỉnh giờ.
- Kiểm tra counter giảm để tránh báo tốc độ âm hoặc sai sau `CONFIG RESETSTAT`.
- Không đoán field không tồn tại là `0`. Ở Redis cũ, công cụ có thể phải **bỏ metric không được hỗ trợ** thay vì bắt buộc nó.
- `INFO stats` và `INFO server` là **hai command riêng**, không chụp snapshot nguyên tử. Các số rate chỉ xấp xỉ.
- Khi Redis/Cluster failover, cần route đúng node và dùng nhãn `run_id`/node ID/role.

### 19.2. Chú ý công cụ quan sát cũng tạo tải

`jedis.info("stats")` chính là một Redis command, nên công cụ đo có thể góp phần vào `total_commands_processed`. Với tần suất thưa, overhead thường nhỏ so với tải ứng dụng lớn nhưng có thể đáng kể trên môi trường idle/test.

### 19.3. Java code chưa đại diện đầy đủ production

Ví dụ dùng localhost và không có auth/TLS để tập trung vào công thức. Trong production cần:

- Connection pool/ACL/TLS/truststore.
- Timeouts và retry policy được định nghĩa.
- Không lặp `INFO` quá thường xuyên từ mỗi pod.
- Bắt exception khi Redis inaccessible và export **scrape failure**, không hiển thị một giá trị cũ như metric mới.
- Dùng client/exporter phiên bản tương thích các trường Redis đang chạy.

## 20. Instrument độ trễ Java bằng timer và metrics

Giả sử ứng dụng dùng Jedis pool. Một phép đo cơ bản có thể tách **pool wait** và **thời gian GET sau khi mượn connection**:

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class RedisLatencyProbe {

    public static void readWithTimings(JedisPool pool, String key) {
        long startBorrow = System.nanoTime();

        try (Jedis jedis = pool.getResource()) {
            long borrowed = System.nanoTime();

            try {
                String value = jedis.get(key);
                long finished = System.nanoTime();

                double poolMs = (borrowed - startBorrow) / 1e6;
                double cmdMs = (finished - borrowed) / 1e6;

                // Demo only: production uses a histogram, not logs for every call.
                System.out.printf(
                    "pool_wait_ms=%.3f redis_call_ms=%.3f present=%b%n",
                    poolMs, cmdMs, value != null);
            } catch (RuntimeException e) {
                // Timers and error labels must also be recorded on failures.
                throw e;
            }
        }
    }
}
```

### 20.1. Đo cả nhánh lỗi

Trong ví dụ trên, in timer chỉ ở nhánh success để dễ đọc. **Không đưa nguyên mã làm observability production**: production phải dùng `try/finally`/instrumentation tự động để ghi thời gian cả khi `getResource()` hoặc `get()` ném exception, đồng thời gắn outcome classification.

### 20.2. Micrometer/Prometheus

Trong Spring Boot, có thể dùng Micrometer `Timer` hoặc OpenTelemetry instrumentation cho Redis/HTTP. Cần thống nhất:

- Unit (thường **seconds** cho Prometheus histogram).
- Tags ít cardinality: `command`, `outcome`, `service`, `redis_node_role`.
- Buckets theo SLO, không quá thô quanh P99 mục tiêu.
- Có error/timeout counts riêng.
- Không dùng giá trị key hoặc user ID làm tag.

Ví dụ ý tưởng (pseudocode, cần registry thực):

```java
// Pseudocode:
// Timer.Sample sample = Timer.start(meterRegistry);
// try {
//     redisOperation.run();
//     sample.stop(successTimer);
// } catch (Exception e) {
//     sample.stop(errorTimer);
//     throw e;
// }
```

Nếu metrics chỉ ghi success durations, dashboard P99 có thể **đẹp giả** trong incident khi các request chậm nhất đều timeout và bị bỏ qua.

### 20.3. Tách HTTP và Redis timer theo semantics

Một API có thể gồm:

```text
pool_wait_ms            = 5
redis_get_call_ms       = 3
json_parse_ms           = 7
other_service_wait_ms   = 20
http_total_ms           = 38 (minh hoa)
```

Không kết luận “Redis chiếm 38 ms” khi chính Redis call được đo là 3 ms. Ngược lại, nếu HTTP total 38 ms nhưng client Redis call 25 ms, Redis path đáng điều tra hơn.

Các khoảng có thể overlap nếu async; phải dựa vào trace waterfall thực.

## 21. Metrics, logs và traces: ba loại bằng chứng bổ sung

Không một nguồn telemetry nào đủ để trả lời mọi câu hỏi:

| Nguồn | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| **Metrics** | Theo dõi xu hướng, rate, P99, alert, capacity | Ít ngữ cảnh từng request |
| **Logs** | Chi tiết lỗi, client timeout, failover, exception | Khó tổng hợp phân phối nếu không có cấu trúc |
| **Distributed traces** | Thấy HTTP → Java → Redis và các dependency | Chi phí thu thập và sampling |

Ví dụ timeline **giả định**:

```text
09:10:01 Redis OPS tăng 15k -> 22k/s
09:10:02 HTTP P99 tăng 40 -> 400 ms
09:10:02 Redis GET P99 server vẫn ~40 us
09:10:02 Jedis pool wait P99 tăng 300 ms
09:10:03 Logs: connection pool exhausted
```

Giả thuyết có cơ sở: **command execution của Redis không phải phần tăng chính**; connection pool, leak hoặc retry storm mới là hướng cần điều tra.

### 21.1. Trace span Redis

Một span có thể gắn command name, service, route đã chuẩn hóa, Redis node/shard, outcome, elapsed time và trace ID. Với các lỗi `MOVED`, `READONLY`, `NOREPLICAS` và timeout, nên phân biệt loại lỗi và client retry.

**Không gắn nguyên Redis key/value, username, password hoặc dữ liệu người dùng** vào span attributes hay metric labels. Dùng namespace/tên operation đã chuẩn hóa.

### 21.2. Trace sampling

Nếu chỉ lấy 1% request ngẫu nhiên, những sự cố hiếm có thể không nằm trong mẫu. Có thể cân nhắc tail-based sampling cho request chậm/lỗi nếu tracing platform hỗ trợ, nhưng cần budget, retention và kiểm soát dữ liệu nhạy cảm.

Metrics histogram đầy đủ vẫn là nền tảng để đánh giá SLO; traces giải thích **vì sao** một nhóm request chậm.

### 21.3. Log có correlation ID

```text
traceId=abc... route=GET_/profile/{id}
redisCommand=HMGET redisNode=redis-primary-a
outcome=timeout elapsedMs=120 retryCount=1
```

Hữu ích hơn log “Redis failed” không có context, nhưng phải ẩn ID cá nhân, token, raw command arguments và secrets.

## 22. Dashboard tối thiểu cho Redis + Java service

Một dashboard hữu ích nên chia thành **năm vùng**.

### 22.1. Vùng A — Khối lượng và command mix

| Panel | Metric gợi ý | Câu hỏi |
| --- | --- | --- |
| Redis ops/s | `instantaneous_ops_per_sec` hoặc rate `total_commands_processed` | Workload tăng hay giảm? |
| Commands/s theo loại | Rate `cmdstat_*.calls` | Command nào tăng? |
| Server execution time/s | Rate `cmdstat_*.usec` | Command nào tiêu thụ nhiều thời gian? |
| HTTP requests/s | Request counter ứng dụng | Có tương quan với Redis ops không? |
| Commands/HTTP request | Hai rates cùng phân vùng service | Có N+1 Redis commands không? |

Không dùng `redis_commands/http_requests` trên một Redis **dùng chung nhiều ứng dụng** để kết luận chắc chắn application A gọi N Redis commands mỗi request. Workers, health checks, Pub/Sub và service khác cũng tạo commands. Muốn phân bổ theo app cần client instrumentation hoặc topology tách biệt.

### 22.2. Vùng B — Lưu lượng mạng

| Panel | Metric | Diễn giải |
| --- | --- | --- |
| Input bytes/s | Rate `total_net_input_bytes` | Ingestion/write/query volume |
| Output bytes/s | Rate `total_net_output_bytes` | Read payload và các luồng outgoing |
| Replication in/out bytes/s | Rate `total_net_repl_*_bytes` | Replica sync/replication traffic |
| Network utilization | OS NIC metrics | Gần bão hòa network không? |
| Output buffer/disconnections | `INFO clients`, `INFO stats` | Client có đọc kịp không? |

### 22.3. Vùng C — Latency

- HTTP P50/P95/P99 theo route đã chuẩn hóa.
- Redis client operation P50/P95/P99 theo command/outcome.
- Pool acquire time P95/P99, active/idle/waiting connections.
- Redis `INFO latencystats` theo command.
- SLOWLOG spikes và `LATENCY LATEST` events.
- Network RTT, TLS handshake/reconnects.

Đặt time series trên cùng timeline với event/deploy annotations để biết tín hiệu nào bắt đầu tăng trước.

### 22.4. Vùng D — Độ tin cậy

- Redis command errors, auth failures, rejected connections.
- Application Redis timeout rate, retry rate, circuit breaker state.
- Replica lag, full/partial resync.
- Role changes, failover, cluster state.
- RDB/AOF status và fork time khi persistence bật.

### 22.5. Vùng E — Tài nguyên

- Redis CPU per node, disk I/O, memory/RSS, cgroup limit.
- JVM CPU/heap/GC pauses và thread pools.
- Network bandwidth, retransmissions.
- Disk IOPS/latency khi AOF/RDB.
- Số clients, blocked clients và output buffers.

**Redis Cluster phải được quan sát theo từng primary/shard.** Tổng OPS toàn cluster có thể bình thường trong khi một shard bão hòa.

## 23. Ví dụ Prometheus: counters và histogram

Nhiều hệ thống dùng Redis exporter và Micrometer/OpenTelemetry đưa metrics về Prometheus. **Tên metric thực tế phụ thuộc exporter, version và mapping; các câu dưới đây minh họa cấu trúc truy vấn**, không khẳng định mọi deployment có đúng tên đó.

### 23.1. Rate từ counter

Nếu exporter có `redis_commands_processed_total`:

```promql
rate(redis_commands_processed_total[5m])
```

Nếu exporter có `redis_net_output_bytes_total`:

```promql
rate(redis_net_output_bytes_total[5m])
```

Kiểm tra tên metric thực qua endpoint `/metrics` của exporter và tài liệu của phiên bản đã triển khai.

### 23.2. Tổng theo instance

```promql
sum by (instance) (
  rate(redis_commands_processed_total[5m])
)
```

Nếu muốn tổng số Redis commands/s của topology, cần tổng hợp đúng các node/role. Phân biệt **physical commands across nodes** với số **business operations unique**.

### 23.3. Không dùng rate trên gauge như throughput

```promql
# Anti-pattern neu muon do luong bo nho hien tai:
rate(redis_memory_used_bytes[5m])
```

`used_memory` là gauge. Panel RAM hiện tại nên dùng giá trị gauge hoặc percent of limit; nếu muốn nghiên cứu xu hướng tăng, có thể dùng hàm độ dốc phù hợp, nhưng không gọi đó là ops/s.

### 23.4. Histogram HTTP P99

Nếu ứng dụng có `http_server_requests_seconds_bucket` và label `uri`:

```promql
histogram_quantile(
  0.99,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

Đây là **application metric**, không phải Redis phát ra mặc định. Tên histogram khác nhau theo Micrometer/Spring version, và native histograms cần cú pháp aggregation phù hợp. Không dùng `avg()` các client-calculated P99 để lấy P99 service.

### 23.5. Buckets theo SLO

Giả sử SLO yêu cầu 99% API `GET /profile` dưới **100 ms**. Histogram buckets nên có ranh giới gần 0,1 giây để tính tỷ lệ đạt SLO. Nếu chỉ có buckets 0,01 và 1 giây, ước lượng percentile gần ngưỡng này sẽ kém tin cậy.

Thêm error rate, số lượng mẫu và SLO burn-rate; không chỉ alert mỗi con số P99.

## 24. Thiết kế cảnh báo hữu ích

Thay vì chỉ “Redis OPS > 20.000”, cần cảnh báo theo mục tiêu và nguy cơ:

| Tín hiệu | Cảnh báo có ích | Hành động đầu |
| --- | --- | --- |
| HTTP P99 vượt SLO | Kéo dài qua vài cửa sổ đủ mẫu | Kiểm tra pool/Redis/network |
| Redis client timeouts tăng | Rate vượt baseline | Tách failover, network, pool |
| Redis `latencystats` P99 command tăng | Cùng command và node | Xem big key/SLOWLOG |
| Output bytes/s tăng | Kèm network utilization hoặc buffer growth | Tìm large replies/replication |
| `rejected_connections` tăng | Chạm maxclients | Kiểm tra connection churn/leaks |
| `total_error_replies` rate tăng | Kèm error class và route | Xác định `OOM`, `READONLY`, `NOREPLICAS` |
| Throughput giảm trong khi offered load tăng | Kèm P99/error/queueing | Nút thắt capacity, backpressure |
| Scrape failed | Exporter không truy cập Redis | Xác minh monitoring gap |

### 24.1. Ngưỡng theo SLO

Ví dụ policy **minh họa, không phải Redis defaults**:

```text
Service: profile-api
SLO: 99.9% HTTP requests < 150 ms (window do to chuc dinh nghia)
Warning: P99 > 120 ms trong 10 phut khi so mau du
Critical: P99 > 150 ms va error/timeout rate tang
```

Không áp ngưỡng này cho mọi route: endpoint batch import và checkout có latency budgets khác nhau. Với sự cố lượng request ít, percentile có thể không ổn định, nên cần một điều kiện tối thiểu về số mẫu hoặc dùng alert dựa trên lỗi cụ thể.

### 24.2. Alert fatigue và flapping

Một burst OPS/s ngắn có thể là job định kỳ hợp lệ. Nếu không vi phạm SLO hoặc gần giới hạn capacity, thường nên ghi nhận xu hướng thay vì đánh thức on-call. Dùng baseline, thời gian kéo dài, hysteresis, error/latency phối hợp và runbook.

### 24.3. Missing data không phải zero

Nếu exporter mất kết nối 10 phút, dashboard hiển thị “0 ops/s” do gán missing thành 0 sẽ **đánh lừa** người vận hành. Phân biệt:

```text
OPS thuc = 0
vs
Khong lay duoc metric tu Redis
```

Theo dõi `up`/scrape status và không đánh dấu service khỏe chỉ vì thiếu số liệu lỗi.

## 25. Runbook chẩn đoán theo triệu chứng

### Tình huống A — OPS/s tăng, HTTP P99 tăng

**Giả thuyết:** Redis CPU bão hòa, pool chờ, hoặc payload lớn hơn.

1. So HTTP offered RPS và Redis ops/s.
2. Đọc `INFO commandstats`: GET/SET hay HGETALL/SMEMBERS tăng?
3. Xem `INFO latencystats`, `SLOWLOG GET 20`.
4. Xem pool wait, JVM GC, app Redis timer.
5. Xem CPU per Redis node, network in/out và client buffers.
6. Kiểm tra retry storm khiến commands/request tăng.

Nếu pool wait cao mà Redis execution thấp → điều tra pool/leaks/concurrency. Nếu HGETALL execution cao → giới hạn dữ liệu/trả đúng fields. Nếu output saturates NIC → giảm reply, xem network.

### Tình huống B — OPS/s giảm nhưng HTTP P99, timeout tăng

Khả năng:

- Redis bị một lệnh/script dài chặn execution.
- Network partition, TLS/connection errors.
- Pool cạn connection.
- Redis failover, client reconnect.
- Upstream không gửi request tới Redis được.

Kiểm tra trace waterfall, pool wait, `INFO replication`, Redis role, Sentinel/Cluster events, SLOWLOG, `LATENCY DOCTOR`, network telemetry.

**Ops/s thấp không đồng nghĩa Redis rảnh hoặc hệ thống khỏe.**

### Tình huống C — Output bytes/s tăng, input ổn

Khả năng:

- Deploy thay `HGET` thành `HGETALL`.
- API mới trả toàn Set/Sorted Set/Stream.
- Pub/Sub fan-out tăng.
- Replica full sync, replication output tăng.

So command mix, slowlog, response bytes mỗi API, replication counters, replica events và client output buffers. Nếu là full sync, tối ưu query Java có thể không giải quyết vấn đề.

### Tình huống D — Redis execution P99 thấp, Java Redis P99 cao

Ưu tiên:

- Connection pool wait.
- RTT/packet loss/proxy/TLS.
- Payload size và Java deserialization.
- JVM CPU/GC pauses.
- Client retry/discovery logic.

Đo Redis command RTT **từ cùng network path như app** bằng công cụ hợp lệ, không chỉ từ laptop của kỹ sư.

### Tình huống E — Redis execution P99 và Java P99 cùng cao

Khả năng:

- `HGETALL`, `SMEMBERS`, `KEYS` trên dữ liệu lớn.
- Lua/Function loop lâu.
- `DEL` key có nhiều nested elements.
- Event loop CPU pressure.
- Fork, AOF fsync, eviction/expiry hoặc OS scheduling.

Đối chiếu SLOWLOG, LATENCY events, persistence, command mix, big keys và OS. Giảm cardinality/response, chọn lệnh khác hoặc điều chỉnh background work theo SLA **sau khi có bằng chứng**.

### Tình huống F — Throughput trung bình ổn nhưng có request 2 giây

Đây là *tail-only incident*:

- Dùng histogram thay average.
- Lấy traces các request chậm.
- Instrument cả failed/timeout requests.
- Đối chiếu GC, fork, network và large replies.

Chỉ xem `usec_per_call` trung bình rất dễ bỏ sót.

### Tình huống G — Metrics về 0 sau deploy hoặc failover

Đặt giả thuyết:

1. Exporter scrape lỗi hoặc credentials sai.
2. Redis process restart/counters reset.
3. Role chuyển primary ↔ replica hoặc client routing thay node.
4. Workload thực sự giảm.

Kiểm tra exporter health, `run_id`, `uptime_in_seconds`, topology và application RPS trước khi kết luận Redis mất traffic.

## 26. Redis Cluster, Sentinel và số liệu per-node

Trong Redis Cluster có nhiều primary, mỗi primary có thể sở hữu lượng key và traffic khác nhau.

```mermaid
flowchart TD
    C["Java Cluster client"] --> P1["Primary A: 15k ops/s"]
    C --> P2["Primary B: 3k ops/s"]
    C --> P3["Primary C: 2k ops/s"]
    P1 --> R1["Replica A"]
    P2 --> R2["Replica B"]
    P3 --> R3["Replica C"]
```

Tổng khoảng 20.000 ops/s nhưng Primary A phục vụ **75%** số lệnh. Nếu A bão hòa, tăng tài nguyên B/C mà không thay phân bố key/hotspot có thể không cải thiện P99.

### 26.1. Label cho monitoring

Tối thiểu:

- `environment`, `redis_instance`/node ID.
- `role` (primary/replica).
- `cluster`, `shard`/slot group nếu có.
- `region`/AZ và `command` cho commandstats.

Không dùng tên từng Redis key làm Prometheus label.

### 26.2. Failover làm thay đổi chuỗi

Khi Sentinel/Cluster promote replica:

- `run_id` Redis process không nhất thiết đổi chỉ vì role đổi.
- Client chuyển endpoint, làm traffic per-node thay đổi.
- Replication input/output có thể đảo chiều.
- Counter gắn với **process/node**, không phải “primary logic” chung bất biến.

Không ghép counters hai node thành một counter đơn thuần vì chúng lần lượt giữ role primary. Theo dõi role changes và annotations để hiểu timeline.

### 26.3. Replica reads và yêu cầu dữ liệu

Ứng dụng đọc từ replicas có thể thấy P99 khác primary do RTT, CPU, replica lag và routing. Ngoài latency phải theo dõi **staleness** và semantics nghiệp vụ; không coi chuyển read sang replica là tối ưu vô hại cho quota/thanh toán.

### 26.4. Sentinel và Cluster discovery khác nhau

Sentinel-aware client hỏi primary theo master group; Cluster-aware client định tuyến theo hash slots. Khi instrument, gắn node, redirect, role và retry theo đúng loại client dùng; không trộn topology và key routing.

## 27. Phòng thí nghiệm: đo tải và latency theo hai góc nhìn

**Chỉ thực hiện trên Redis test cô lập.** Không tạo tải benchmark hoặc cố tình làm network chậm trên production, không tắt TLS và không thay đổi Redis cấu hình giám sát khi chưa có quyền.

### 27.1. Mục tiêu và giả thuyết

Mục tiêu: so sánh ba workload có cùng khoảng thời gian test nhưng khác số lệnh và kích thước value:

1. `GET` trên String nhỏ (100–500 bytes).
2. `GET` trên String lớn (vài trăm KiB hoặc 1 MiB).
3. `HGETALL` trên Hash nhiều field, sau đó thay bằng `HMGET` vài field.

Giả thuyết:

- Workload 1: ops/s cao, output bytes/operation thấp.
- Workload 2: ops/s có thể giảm hoặc network bytes/s tăng do payload.
- Workload 3: `HGETALL` tăng server execution/response; `HMGET` thường giảm bytes và công việc khi chỉ cần vài field.

**Không xem ba giả thuyết là kết quả benchmark đã đo.** Phải quan sát dữ liệu và biết loại Redis đang chạy.

### 27.2. Chuẩn bị Redis test

Chọn dataset phù hợp RAM và network. Không tạo key quá lớn gây OOM hoặc ảnh hưởng process khác.

Ví dụ test chức năng:

```redis
SET demo:obs:small "hello"
HSET demo:obs:user:1 name "An" city "Hue" status "active"
GET demo:obs:small
HMGET demo:obs:user:1 name status
HGETALL demo:obs:user:1
```

Muốn test payload lớn phải tạo qua tool load test phù hợp với giới hạn đã định, thay vì chép một chuỗi 1 MiB trực tiếp vào log hoặc mã nguồn.

### 27.3. Thu baseline

```redis
INFO server
INFO stats
INFO commandstats
INFO latencystats
INFO clients
INFO memory
CONFIG GET slowlog-log-slower-than
```

Ghi:

- Redis version, `run_id`, role và uptime.
- Ops/s, input/output bytes/s.
- `cmdstat_get.calls`/`usec` và các lệnh đang test.
- P50/P99 server execution theo `latencystats`.
- JVM timer P50/P95/P99 và pool wait nếu dùng Java.

### 27.4. Tải A — String nhỏ

Chạy một workload có giới hạn concurrency, chẳng hạn 2–10 client test và số lệnh/giây đã được chọn. Lấy baseline và hai mẫu `INFO stats` cách nhau 10–30 giây; tính rate bằng counter deltas.

Quan sát:

```text
redis_commands/s
redis_output_bytes/s
java_get_p99_ms
redis_get_exec_p99_us
jvm_gc_pause
```

### 27.5. Tải B — Payload lớn

Giữ cùng request pattern, thay value size. So bytes/output với network capacity; theo dõi JVM memory/GC, output buffers và Redis CPU. Nếu ops/s giảm nhưng `INFO latencystats get` không tăng nhiều, khả năng **network/client transfer** đáng xem.

### 27.6. Tải C — HGETALL và HMGET

Tạo Hash đủ nhiều fields trong Redis test. So:

```redis
HGETALL demo:obs:user:big
HMGET demo:obs:user:big name status
```

Nếu only two fields needed, kiểm tra HMGET còn trả đủ dữ liệu nghiệp vụ không. Đo P99 Redis command, Java call duration và response bytes, đừng chỉ đo số lệnh/giây.

### 27.7. Tải D — Pipelining

Trên dữ liệu tương tự, so:

- 100 GET tuần tự.
- GET theo pipeline có giới hạn batch size, đủ response reader capacity.

Kỳ vọng giảm round-trips nhưng Redis `total_commands_processed` vẫn phản ánh các GET riêng. Nếu P99 hoặc output buffers tăng khi batch quá lớn, cần giảm batch size.

### 27.8. Tải E — Pool saturation

Trong một Java test app, cố tình giới hạn pool ở mức nhỏ **với load thấp được kiểm soát**, tăng concurrency dần. Đo pool wait và Redis server command P99.

Khi Java pool wait tăng mà Redis execution percentile vẫn thấp, kết luận cần điều tra **application concurrency/pool config** thay vì mặc định Redis slow.

### 27.9. Phiếu thu số liệu

| Trường | A: GET nhỏ | B: GET lớn | C: HGETALL | C2: HMGET | D: Pipeline |
| --- | --- | --- | --- | --- | --- |
| Redis commands/s | … | … | … | … | … |
| Output bytes/s | … | … | … | … | … |
| Avg bytes/command (xấp xỉ) | … | … | … | … | … |
| Redis exec P99 (µs) | … | … | … | … | … |
| Java call P99 (ms) | … | … | … | … | … |
| HTTP P99 (ms) | … | … | … | … | … |
| Pool acquire P99 (ms) | … | … | … | … | … |
| Timeouts/errors | … | … | … | … | … |

Dấu `…` là **ô cần điền bằng kết quả thực nghiệm**, không phải các số đã đo sẵn.

### 27.10. Tiêu chí bài lab hoàn thành

- Có input sizes và version cụ thể.
- Có ít nhất hai khoảng đo counters đủ dài để tính rate.
- Có tách microseconds và milliseconds.
- Có phân biệt Redis execution P99 với Java P99.
- Có mô tả nguồn khác biệt (network, payload, pool, server).
- Không dùng kết quả từ Redis test để tuyên bố “production chịu được N ops/s” nếu chưa kiểm tra workload production.

## 28. Những hiểu lầm thường gặp

| Ngộ nhận | Giải thích đúng |
| --- | --- |
| “`total_commands_processed` là OPS/s” | Đây là counter tích lũy, phải tính rate |
| “`instantaneous_ops_per_sec` là số request HTTP” | Đây là Redis commands/s được xử lý |
| “Redis ít lệnh nghĩa hệ thống ít người dùng” | Một lệnh có thể phục vụ nhiều request; timeout có thể làm OPS giảm |
| “OPS/s cao nghĩa Redis đang lỗi” | Phải xem latency, errors và resource saturation |
| “OPS/s thấp chứng minh Redis khỏe” | Có thể đang block, mạng lỗi, client không gửi được |
| “`total_net_output_bytes` là MB/s” | Counter bytes tích lũy, phải lấy delta theo thời gian |
| “KB/s giống kilobits/s” | Byte và bit khác nhau hệ số 8 |
| “Output tăng nghĩa ứng dụng đọc nhiều hơn” | Có thể replication full sync hoặc Pub/Sub fan-out |
| “`usec_per_call` là P99” | Là trung bình execution time |
| “Redis latencystats P99 = Java HTTP P99” | Server command execution không gồm app/network/pool |
| “SLOWLOG đo cả thời gian gửi reply” | SLOWLOG không bao gồm I/O giao tiếp với client |
| “LATENCY LATEST rỗng nghĩa Redis không có latency” | Có thể monitoring threshold bị tắt/quá cao |
| “P99 trên hai pods cộng lại ra P99 service” | Cần raw samples hoặc histogram aggregation |
| “P99 bằng request chậm nhất” | P99 là phân vị, max là giá trị lớn nhất |
| “Chỉ log request thành công là đủ để tính latency” | Timeout/lỗi bị bỏ qua làm P99 đẹp giả |
| “Pipeline 100 lệnh làm Redis xử lý một lệnh” | Redis vẫn xử lý từng command, chỉ giảm round-trip |
| “Pipeline lớn luôn tốt hơn pipeline nhỏ” | Có thể tăng output buffers và client memory |
| “HTTP P99 cao thì Redis chắc chắn chậm” | Có thể pool wait, RTT, JVM GC, serialization |
| “Redis restart thì rate âm là traffic âm” | Counter reset phải được xử lý |
| “Không lấy được metrics thì ghi zero” | Missing data phải được gắn trạng thái scrape failure |
| “Có Redis Cluster thì ops/s chia đều giữa primary” | Hot shard có thể tập trung phần lớn traffic |
| “Tăng maxclients luôn sửa được timeout” | Cần kiểm tra pool/leaks, file descriptors và network |
| “Có nhiều metrics labels càng tốt” | Raw key labels gây cardinality explosion và lộ dữ liệu |
| “redis-cli PING nhanh chứng minh mọi API nhanh” | PING payload nhỏ, không đo big replies/Java parsing |

## 29. Bài tập tự kiểm tra

### Bài 1 — Tính OPS/s

`total_commands_processed` tăng từ 2.000.000 lên 2.090.000 trong 15 giây. OPS/s trung bình?

**Đáp án:** `90.000/15=6.000 commands/s`.

### Bài 2 — HTTP vs Redis operations

API có 1.000 HTTP requests/s và mỗi request gửi trung bình 4 Redis commands. Xấp xỉ ops/s do API này?

**Đáp án:** `4.000 commands/s` trước khi tính các nguồn tải khác.

### Bài 3 — Counter reset

`total_net_input_bytes` giảm từ 10 GB xuống 100 MB giữa hai mẫu. Có thể dùng phép chia delta âm để báo bandwidth không?

**Đáp án:** Không. Kiểm tra restart/counter reset/đổi node, bỏ hoặc điều chỉnh cửa sổ theo semantics counter.

### Bài 4 — Bytes/s

`total_net_output_bytes` tăng 40.000.000 byte trong 10 giây. Tốc độ trung bình?

**Đáp án:** `4.000.000 bytes/s` ≈ 4 MB/s theo SI (≈ 3,81 MiB/s).

### Bài 5 — Byte và bit

5 MB/s tương ứng bao nhiêu Mbit/s theo SI?

**Đáp án:** Khoảng **40 Mbit/s**.

### Bài 6 — instantaneous_ops_per_sec

`instantaneous_ops_per_sec=5000` có nghĩa 5.000 user mỗi giây không?

**Đáp án:** Không. Là số Redis commands được xử lý mỗi giây, không phải user hoặc HTTP request.

### Bài 7 — Phân loại gauge

`connected_clients` và `used_memory` thuộc counter hay gauge?

**Đáp án:** Gauge — số hiện tại tại thời điểm lấy mẫu.

### Bài 8 — Server command execution

`cmdstat_hgetall.usec=500000` trên 100 calls. Average time/call?

**Đáp án:** `5.000 µs = 5 ms`.

### Bài 9 — Lệnh nào đáng điều tra?

`GET` 1.000.000 calls tổng 1 giây CPU; `HGETALL` 100 calls tổng 2 giây CPU. Lệnh nào có chi phí tương đối cao?

**Đáp án:** `HGETALL`, dù số calls thấp; cần xem input size, output và P99.

### Bài 10 — SLOWLOG

`slowlog-log-slower-than 10000` có nghĩa bao nhiêu ms?

**Đáp án:** **10 ms**.

### Bài 11 — Tại sao API chậm nhưng SLOWLOG rỗng?

Java `GET` mất 100 ms, Redis thực thi 10 µs. Có mâu thuẫn không?

**Đáp án:** Không. Network, pool, decode, GC hoặc I/O reply có thể chiếm phần lớn.

### Bài 12 — Đọc latencystats

`latency_percentiles_usec_get:p99=1200` nghĩa là bao nhiêu ms?

**Đáp án:** **1,2 ms** command execution P99.

### Bài 13 — P99 của hai pods

Pod A P99=10 ms, pod B P99=100 ms. Có được tính tổng P99=(10+100)/2=55 ms không?

**Đáp án:** Không. Cần gộp histogram/raw distribution theo trọng số request.

### Bài 14 — Pool wait

Redis execution P99 thấp nhưng pool acquire P99 tăng từ 1 ms lên 200 ms. Điều tra ở đâu trước?

**Đáp án:** Java connection pool, concurrency, long borrows, leaks, retry và blocking calls.

### Bài 15 — Network output

Primary output bytes/s tăng gấp 5 lần trong khi HTTP RPS không đổi. Một giả thuyết ngoài API payload?

**Đáp án:** Full resync/replication output hoặc Pub/Sub fan-out, cần xem replication counters và events.

### Bài 16 — Pipeline

Pipelining 100 GET có làm `total_commands_processed` chỉ tăng 1 không?

**Đáp án:** Không. Redis vẫn xử lý 100 commands, trừ trường hợp test/client có behavior khác thực tế gửi lệnh.

### Bài 17 — Buffer

Client không đọc reply kịp, Redis output buffer tăng. Có phải cứ tăng `client-output-buffer-limit` là xong?

**Đáp án:** Không. Cần xử lý slow consumer/response size và đánh giá memory.

### Bài 18 — Histogram

Vì sao ghi P99 mỗi pod rồi lấy `avg()` là sai?

**Đáp án:** Percentiles không có tính cộng; phải gộp histogram buckets hoặc raw samples.

### Bài 19 — Client timeout

Sau `INCR` client bị timeout, metrics nên đánh dấu operation đã thất bại và chắc chắn không tăng counter?

**Đáp án:** Không. Outcome có thể chưa xác định; cần idempotency/đối soát.

### Bài 20 — Alert thiếu dữ liệu

Exporter không scrape được Redis nhưng dashboard hiển thị OPS=0. Vấn đề?

**Đáp án:** Đang nhầm missing data với 0; cần theo dõi scrape health.

### Bài 21 — Cluster

Cluster có ba primaries với 12k, 2k, 2k OPS/s. Tổng 16k có nghĩa ba node cân tải không?

**Đáp án:** Không. Node 12k phục vụ 75% tổng và có thể bão hòa trước.

### Bài 22 — Little's Law

Ứng dụng 1.000 operations/s, thời gian trung bình mỗi operation 20 ms. Số in-flight trung bình gần bao nhiêu?

**Đáp án:** `1000×0,020=20`, nếu điều kiện ổn định của mô hình áp dụng.

### Bài 23 — Network bandwidth

Một GET trả 10 MiB qua đường truyền hiệu dụng 100 Mbit/s. Có thể cam kết client sẽ nhận kết quả dưới 20 ms không?

**Đáp án:** Không. Thời gian truyền lý tưởng đã khoảng 0,84 giây trước các overhead khác.

### Bài 24 — Chọn hành động

HTTP P99 cao, Redis SLOWLOG rỗng, pool wait 180 ms, Redis ops/s thấp. Nên tăng maxmemory Redis hay điều tra pool trước?

**Đáp án:** Điều tra pool/connection lifecycle và upstream trước; chưa có bằng chứng Redis thiếu memory.

## 30. Checklist vận hành

- [ ] Đã xác định Redis node, role, version, topology và phạm vi đo.
- [ ] Hiểu `instantaneous_ops_per_sec` khác HTTP requests/s.
- [ ] Theo dõi counter `total_commands_processed` và tính rate theo khoảng thời gian.
- [ ] Phát hiện counter reset khi Redis restart hoặc thay node.
- [ ] Dùng đồng hồ phù hợp/Prometheus counter-aware functions để tính rates.
- [ ] Theo dõi input/output bytes/s theo đơn vị thống nhất; không trộn KB với kbit.
- [ ] Theo dõi replication input/output để không nhầm toàn bộ traffic là client payload.
- [ ] Đã xác minh semantics counters trước khi cộng/trừ traffic.
- [ ] Theo dõi `INFO commandstats` calls/s và delta `usec` theo lệnh.
- [ ] Đã tách average `usec_per_call` với Redis P99.
- [ ] Có `INFO latencystats` hoặc server-side latency measurement phù hợp.
- [ ] Đã hiểu `SLOWLOG` không đo network/client I/O.
- [ ] Đã ghi ngưỡng microseconds cho SLOWLOG và milliseconds cho latency monitoring.
- [ ] Không coi `LATENCY LATEST` rỗng là bằng chứng không có latency.
- [ ] Thu app Redis call duration, HTTP latency và pool acquire time riêng.
- [ ] Instrument cả success, timeout và failure vào histogram/error metrics.
- [ ] Dùng histogram buckets theo SLO; không trung bình P99 các pods.
- [ ] Có phân loại Redis errors, transport outcome unknown và client retry.
- [ ] Đo connection churn, maxclients, output buffers và TLS/RTT khi cần.
- [ ] Tránh pipeline không giới hạn về command count và response bytes.
- [ ] Có dashboard OPS/s + bytes/s + P99 + error rate trên cùng timeline.
- [ ] Có metrics Redis CPU/memory/cgroup/I/O và JVM GC/CPU.
- [ ] Theo dõi từng Redis Cluster primary/replica và role changes.
- [ ] Có alert khi scrape failed, không thay missing metrics bằng 0.
- [ ] Gắn correlation ID/traces nhưng không lưu raw key/value/password.
- [ ] Không gắn user IDs/Redis key names vào Prometheus labels.
- [ ] Có cảnh báo SLO/P99 đi kèm số mẫu và error/timeout rates.
- [ ] Có runbook phân biệt server execution, pool wait, RTT và serialization.
- [ ] Đã benchmark với payload, concurrency và replication phù hợp thực tế.
- [ ] Đã kiểm thử failover/reconnect và counter reset trong pipeline monitoring.
- [ ] Có cơ chế rollback/change review khi cần điều chỉnh Redis/Java configs.

**Ghi nhớ:** **OPS/s** cho biết Redis đang xử lý bao nhiêu *commands*, **bytes/s** cho biết dữ liệu đang đi qua mạng bao nhiêu, còn **P95/P99 ứng dụng** cho biết người dùng chờ bao lâu. Ba đại lượng phải được xem **cùng nhau** và so với command mix, network, connection pools, JVM, Redis execution latency và sự kiện failover. Sử dụng counters đúng đơn vị và đúng thời gian; không suy P99 ứng dụng từ SLOWLOG hoặc trung bình P99 từng node. Khi có sự cố, tìm tầng phát sinh độ trễ trước khi đổi kiến trúc hoặc tăng tài nguyên.

## Tài liệu tham khảo

- [Redis — INFO: stats, commandstats, latencystats và network metrics](https://redis.io/docs/latest/commands/info/)
- [Redis — SLOWLOG: đo thời gian thực thi command, không gồm client I/O](https://redis.io/docs/latest/commands/slowlog/)
- [Redis — SLOWLOG GET: nội dung và định dạng entry](https://redis.io/docs/latest/commands/slowlog-get/)
- [Redis — LATENCY DOCTOR: phân tích latency events](https://redis.io/docs/latest/commands/latency-doctor/)
- [Redis — LATENCY LATEST: sự kiện latency gần nhất](https://redis.io/docs/latest/commands/latency-latest/)
- [Redis — LATENCY HISTORY: lịch sử theo event](https://redis.io/docs/latest/commands/latency-history/)
- [Redis — Diagnosing latency issues: command, host, network và đo đạc](https://redis.io/docs/latest/management/optimization/latency/)
- [Redis — Pipelining: hiệu quả round-trip và giới hạn memory](https://redis.io/docs/latest/develop/using-commands/pipelining/)
- [Redis — CLIENT LIST: chẩn đoán buffers, connection states](https://redis.io/docs/latest/commands/client-list/)
- [Redis — CONFIG GET: xem ngưỡng SLOWLOG/latency](https://redis.io/docs/latest/commands/config-get/)
- [Redis — Redis replication: full resync, partial resync và lag](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Prometheus — Query functions: rate, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Histograms and summaries: phân vị, buckets, aggregation](https://prometheus.io/docs/practices/histograms/)
