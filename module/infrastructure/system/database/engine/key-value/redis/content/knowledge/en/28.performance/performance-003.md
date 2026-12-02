# redis-benchmark và giới hạn của kết quả đo mẫu

Khi đánh giá Redis, ta thường bắt đầu bằng một câu hỏi ngắn: **“Máy Redis này xử lý được bao nhiêu request mỗi giây?”** Công cụ `redis-benchmark` đi kèm hệ sinh thái Redis giúp tạo tải, đo tốc độ thực thi lệnh và quan sát thời gian phản hồi trong một điều kiện thử cụ thể. Đây là bước khởi đầu hữu ích để tìm giới hạn thô của CPU, network, kết nối hoặc một nhóm Redis commands.

Nhưng một kết quả như **“300.000 requests/second”** không có nghĩa ứng dụng Java đạt 300.000 nghiệp vụ mỗi giây, cũng không chứng minh p99 luôn thấp, Redis Cluster đã cân bằng tải, dữ liệu sẽ không bị mất hoặc hệ thống giữ nguyên hiệu năng khi AOF rewrite/failover. Kết quả của `redis-benchmark` chỉ có ý nghĩa khi ta biết **thử lệnh nào, dữ liệu gì, bao nhiêu client, có pipelining hay không, đo trong bao lâu, đặt tải ở đâu và server đang ở trạng thái nào**.

Bài thuộc chương **Hiệu năng** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, trong bối cảnh sử dụng Redis với String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, Redis Cluster và Java clients. Trọng tâm không phải chạy thật nhiều lệnh rồi chọn con số đẹp nhất, mà là **thiết kế thí nghiệm có thể lặp lại, đọc đúng metric và nhận ra những giới hạn của benchmark tổng hợp (*synthetic benchmark*)**.

**Mục tiêu học tập:**

1. Sử dụng các tham số quan trọng của `redis-benchmark`: `-n`, `-c`, `-P`, `-d`, `-r`, `-t`, `-q` và các chế độ đầu ra được phiên bản công cụ hỗ trợ.
2. Giải thích throughput, request latency, p50/p95/p99, tail latency, concurrency, pipelining và tác động của RTT.
3. Phân biệt **benchmark một lệnh Redis** với **benchmark một nghiệp vụ end-to-end của Java/Spring Boot**.
4. Hiểu tại sao keyspace, hot keys, hit/miss, TTL, eviction, network, persistence, replication và Cluster topology làm thay đổi kết quả.
5. Thiết kế A/B benchmark có warmup, giai đoạn đo rõ ràng, nhiều lần lặp, đo baseline và ghi nhận tài nguyên.
6. Tránh biến một số RPS ở laptop thành SLA hoặc capacity planning cho production.
7. Xây runbook từ benchmark tổng hợp tới load test ứng dụng và chẩn đoán nút thắt.

## 1. redis-benchmark là công cụ gì?

`redis-benchmark` là một chương trình **tạo tải từ phía client** để gửi những Redis commands tới server và đo thời gian nhận phản hồi. Redis cung cấp các bài đo mẫu cho các lệnh phổ biến; người dùng cũng có thể thử câu lệnh tùy chỉnh nếu bản công cụ hỗ trợ.

```text
Benchmark client
    ├─ Tạo nhiều kết nối (concurrency)
    ├─ Gửi Redis command hoặc pipeline
    ├─ Nhận và kiểm tra reply theo cơ chế công cụ
    └─ Tính thống kê throughput/latency
                    |
                    v
                Redis server
```

Mỗi request trong phép đo thường tương ứng với một **Redis command** của kịch bản benchmark. Nó không tự tương đương với HTTP request, một transaction cơ sở dữ liệu hay một operation xử lý đơn hàng.

### 1.1. Redis CLI và redis-benchmark khác nhau

| Công cụ | Mục đích chính | Không tự cung cấp |
| --- | --- | --- |
| `redis-cli` | Gửi lệnh, kiểm tra cấu hình, điều tra Redis | Mô phỏng tải lớn có thống kê benchmark toàn diện chỉ bằng vài lệnh lẻ |
| `redis-benchmark` | Tạo lệnh lặp với nhiều kết nối và đo tải | Đầy đủ logic Java, cache fallback, DB, HTTP, broker |
| Java load test / HTTP load generator | Đo service/application path thực tế | Phân tích chính xác từng nút Redis nếu không có instrumentation |
| `INFO`/`SLOWLOG`/`LATENCY` | Quan sát Redis và chẩn đoán triệu chứng | Tự tạo workload đại diện cho người dùng |

Các công cụ nên **bổ sung** cho nhau, thay vì dùng duy nhất một bảng RPS để kết luận toàn hệ thống.

### 1.2. Kiểm tra phiên bản công cụ trước khi dùng

```bash
redis-benchmark --help
redis-cli INFO server
```

Danh sách cờ, định dạng percentiles, hỗ trợ TLS/Cluster và cách xuất thống kê có thể khác giữa các bản Redis hoặc bản phân phối. Một câu lệnh ví dụ trong bài cần được kiểm tra với `redis-benchmark --help` **trên đúng máy sẽ chạy thử**, không suy từ phiên bản Java client.

## 2. Cách đọc một dòng lệnh redis-benchmark cơ bản

Ví dụ thử `SET` và `GET` trên Redis local riêng:

```bash
redis-benchmark -h 127.0.0.1 -p 16379 \
  -t set,get -n 50000 -c 16 -P 1 -d 128
```

| Thành phần | Ý nghĩa |
| --- | --- |
| `-h 127.0.0.1` | Host Redis đích |
| `-p 16379` | Cổng Redis đích |
| `-t set,get` | Chọn các phép đo dựng sẵn cho SET và GET |
| `-n 50000` | Tổng số request dự kiến **cho mỗi phép thử** |
| `-c 16` | Số kết nối/client đồng thời do benchmark tạo |
| `-P 1` | Độ sâu pipeline một command, gần cách request–response không pipeline |
| `-d 128` | Kích thước payload dữ liệu mẫu, tính theo byte, khi phép thử dùng tham số đó |

Lệnh sẽ phát sinh **tải ghi/đọc thực** trên Redis đích. Chỉ chạy với môi trường lab hoặc endpoint được cho phép; không coi `redis-benchmark` là lệnh quan sát an toàn chỉ đọc.

### 2.1. Vì sao -n không phải số giây?

`-n 50000` quy định **số request**, không phải thời gian chạy 50.000 ms. Thời gian hoàn tất phụ thuộc server, network, concurrency và pipeline.

Nếu dùng `-t set,get`, công cụ có thể chạy từng bài riêng, mỗi bài với số request mục tiêu. Không suy tổng cả hai bài vẫn chỉ là 50.000 thao tác.

### 2.2. Vì sao -c khác -P?

`-c` kiểm soát **bao nhiêu kết nối/client cùng tạo tải**. `-P` kiểm soát **bao nhiêu command có thể được gửi thành pipeline trên một connection** trước khi phải đợi phản hồi.

```text
-c 16 -P 1:
  16 connections, mỗi connection tối đa gần 1 request outstanding

-c 16 -P 8:
  16 connections, mỗi connection có thể pipeline nhiều commands
```

Hai phép thử này **không có cùng mô hình tải**. So sánh RPS mà bỏ qua `-P` có thể gây hiểu nhầm rất lớn.

## 3. Những tùy chọn quan trọng và bẫy khi sử dụng

| Tùy chọn | Tác dụng | Bẫy diễn giải |
| --- | --- | --- |
| `-n N` | Số request trong một test | N quá nhỏ gây kết quả phụ thuộc warmup |
| `-c N` | Số client connections song song | Không có nghĩa N threads Java hay N người dùng thật |
| `-P N` | Pipeline depth | RPS cao lên nhưng request/response pattern đã thay đổi |
| `-d N` | Kích thước data payload cho test thích hợp | Không phản ánh payload JSON/List/Stream lớn của hệ thống |
| `-r N` | Dải random key theo cơ chế test/custom command | Không tự tạo phân bố key giống production |
| `-t set,get` | Lọc test dựng sẵn | Không đại diện toàn bộ command mix |
| `-q` | In báo cáo ngắn | Dễ che mất phân bố latency và ngữ cảnh |
| `--csv` | Xuất dạng CSV nếu bản công cụ hỗ trợ | Chỉ là định dạng, không tạo tính đại diện |
| `-k 1` / `-k 0` | Giữ/không giữ connection alive theo khả năng công cụ | Thay đổi chi phí kết nối, handshake, TLS |
| `--threads N` | Dùng thêm threads ở bản hỗ trợ | Số threads tạo tải khác số kết nối |
| `--cluster` | Chế độ nhận biết Redis Cluster ở bản hỗ trợ | Phải kiểm tra command/key-slot distribution và client routing |

**Quy tắc:** ghi lại **nguyên câu lệnh** cùng phiên bản tool/server trong báo cáo. Không chỉ lưu ảnh chụp dòng throughput.

### 3.1. Dùng -q khi nào?

```bash
redis-benchmark -h 127.0.0.1 -p 16379 \
  -t get -n 50000 -c 16 -P 1 -q
```

`-q` hữu ích để xem nhanh throughput, nhưng **không nên là bằng chứng duy nhất** khi đánh giá SLO p95/p99. Chạy lần đo có đầu ra latency chi tiết hoặc dùng hệ thống đo latency riêng trước khi kết luận.

### 3.2. -r và phân bố key ngẫu nhiên

Trong các workload có hỗ trợ random key, `-r` điều chỉnh miền giá trị mà công cụ có thể dùng để thay phần ngẫu nhiên trong tên key. Với custom command, chuỗi placeholder `__rand_int__` thường được dùng cùng `-r`:

```bash
redis-benchmark -h 127.0.0.1 -p 16379 \
  -n 50000 -c 16 -P 1 -r 100000 \
  SET perf:003:object:__rand_int__ payload
```

Ở ví dụ này, dải key có thể được lựa chọn lặp lại. **50.000 lần SET không tự tạo đúng 50.000 key duy nhất**; các lần random có thể trùng key. Hơn nữa random đều không giống hot-key/skew của traffic thực.

### 3.3. Không lộ thông tin xác thực trong benchmark report

Nếu Redis yêu cầu ACL/TLS, dùng các phương thức cấu hình được Redis client và nền tảng hỗ trợ. Không viết password thật vào Markdown, ảnh terminal, shell history, shared CI log hay command-line args có thể xuất hiện trong process list. Cũng không tắt TLS chỉ để tạo một kết quả RPS đẹp rồi dùng số đó đại diện cho production bật TLS.

## 4. Requests per second là gì?

Throughput thường được báo dưới dạng **requests per second (RPS)** hoặc operations/second:

\[
\text{Throughput (ops/s)}
=
\frac{\text{số thao tác hoàn tất trong cửa sổ đo}}
{\text{thời gian đo (giây)}}
\]

Ví dụ toán học **giả định, không phải dữ liệu đo Redis**: hoàn tất 100.000 thao tác trong 2 giây tương ứng trung bình 50.000 ops/s.

Nhưng con số này chưa cho biết:

- Mỗi thao tác là `PING`, `GET`, `SET` hay `XADD`?
- Một key nhỏ hay một Hash rất lớn?
- Có bao nhiêu client và pipeline depth?
- Bao nhiêu request lỗi, timeout hoặc redirect?
- Latency p99 có tăng cùng throughput không?
- Redis server có còn đủ RAM/CPU cho hệ thống khác không?
- Hệ thống có giữ throughput sau vài giờ hay chỉ ở một burst ngắn?

### 4.1. RPS không phải số nghiệp vụ mỗi giây

Một API `POST /orders` có thể gồm:

```text
1. HTTP authentication
2. SELECT database
3. Gọi Redis GET cho cache/config
4. Ghi DB transaction
5. Redis SET hoặc XADD
6. Publish notification
7. Trả JSON HTTP
```

Vậy **một request HTTP có thể tương ứng nhiều Redis commands hoặc không có Redis command nào**. Một benchmark `GET` đơn lẻ không đo transaction DB, ORM, TLS tại ingress, JSON serialization hay error handling.

### 4.2. Benchmark không luôn đạt tốc độ server tối đa

RPS quan sát là kết quả của **cả client tạo tải và server**, bao gồm network. Nếu máy client chỉ dùng một CPU nhỏ, không mở đủ connections hoặc bị giới hạn throughput, điểm bão hòa có thể nằm ở load generator **trước khi Redis server đạt giới hạn thực**.

## 5. Latency trung bình và tail latency

**Latency** là thời gian một request mất từ mốc bắt đầu theo phương pháp đo đến khi hoàn tất. Thống kê thường dùng:

| Chỉ số | Ý nghĩa | Điều dễ bỏ sót |
| --- | --- | --- |
| Mean/average | Trung bình thời gian phản hồi | Vài request rất chậm có thể bị che bởi số lượng lớn request nhanh |
| Median/p50 | 50% request không vượt mức này | Không phản ánh trải nghiệm của nhóm request chậm |
| p95 | 95% request không vượt mức này | 5% request còn lại có thể ảnh hưởng dịch vụ lớn |
| p99 | 99% request không vượt mức này | 1% tail có thể rất nghiêm trọng ở QPS cao |
| Max | Lần chậm nhất được quan sát | Nhạy với số mẫu, sự kiện ngẫu nhiên và thời gian đo |

Ví dụ **phân bố minh họa, không phải số đo**:

```text
10.000 request:
  9.500 request hoàn thành <= 1 ms
    400 request hoàn thành từ 1 đến 10 ms
    100 request hoàn thành từ 10 đến 100 ms
```

Median có thể rất đẹp trong khi tail 1% chịu độ trễ cao. Nếu ứng dụng có 10 Redis calls tuần tự trên một request, xác suất gặp ít nhất một call thuộc vùng tail có thể đáng kể; **không** được suy bằng cách lấy p99 Redis nhân 10 rồi coi đó là p99 HTTP chính xác.

### 5.1. Cần xác định latency được đo ở đâu

`redis-benchmark` thường phản ánh thời gian nhìn từ phía chương trình benchmark, **không đồng nghĩa** với:

- Thời gian xử lý nội bộ Redis server thuần túy.
- Latency của HTTP API ở Java.
- Thời gian chờ connection pool của Lettuce/Jedis.
- Thời gian query DB khi Redis miss.
- Thời gian transaction nghiệp vụ đã commit.

Trong ứng dụng production, hãy đo **client-side Redis command latency** và **application end-to-end latency** riêng.

### 5.2. p99 phải đi kèm khoảng thời gian và số mẫu

Với 100 request, p99 rất dễ chịu ảnh hưởng của một quan sát đơn lẻ. Với triệu request trên nhiều lần chạy, số liệu ổn định hơn, nhưng phải xét sự thay đổi workload và correlation theo thời gian.

Không ghi “p99 = 1 ms” nếu chỉ có một benchmark rất ngắn, không biết mức tải, không kiểm tra lỗi và không lặp lại.

## 6. Mối quan hệ giữa concurrency, latency và throughput

Trong một hệ thống ổn định, định luật Little cho ta trực giác:

\[
L \approx \lambda W
\]

Trong đó `L` là số công việc đang ở trong hệ thống, `λ` là tốc độ hoàn tất trung bình, `W` là thời gian ở trong hệ thống trung bình, khi điều kiện đo phù hợp.

Trong một workload request–response đóng với nhiều client, tăng `-c` có thể giúp server bận hơn thay vì đợi RTT giữa các request. Nhưng tăng concurrency **không tự làm CPU của một Redis primary mạnh hơn**:

```text
Concurrency nhỏ:
    server có thể rảnh vì client đợi network

Concurrency vừa:
    server bận hơn, throughput tăng

Concurrency quá lớn:
    queue, context switching, buffers, contention tăng
    throughput không tăng tương ứng
    p95/p99 có thể xấu đi
```

### 6.1. Đường cong throughput–latency quan trọng hơn một điểm

Thay vì một lần `-c 50`, hãy thử nhiều mức tải trên cùng điều kiện:

```text
-c 1, 8, 16, 32, 64, 128
```

Đối với mỗi mức, ghi throughput, p50/p95/p99, errors, CPU, network, RSS, client utilization. Điểm hữu ích là nơi latency còn nằm trong SLO và server có **headroom**, không nhất thiết nơi RPS đạt cực đại.

### 6.2. Không áp dụng định luật Little bằng p99

Biểu thức `L = λW` liên hệ các **giá trị trung bình** ở điều kiện ổn định. Thay `W` bằng p99 rồi suy một “capacity bảo đảm” là sai về mặt thống kê. Sử dụng p99 để đánh giá tail SLO, và dùng mô hình queueing/capacity riêng nếu cần.

## 7. Pipelining: vì sao RPS tăng mạnh?

Không pipeline, client thường phải gửi command rồi chờ reply trước khi gửi tiếp trên một connection. Mỗi vòng đó có thể chịu network RTT.

Với Redis pipelining, client **gửi nhiều command liên tiếp mà không chờ từng reply**. Redis có thể xử lý chúng theo thứ tự trên connection, giúp giảm round trips và tăng hiệu quả network.

```mermaid
sequenceDiagram
    participant C as Benchmark client
    participant R as Redis
    Note over C,R: P = 1
    C->>R: GET key1
    R-->>C: reply1
    C->>R: GET key2
    R-->>C: reply2
    Note over C,R: P = 4
    C->>R: GET key3
    C->>R: GET key4
    C->>R: GET key5
    C->>R: GET key6
    R-->>C: reply3
    R-->>C: reply4
    R-->>C: reply5
    R-->>C: reply6
```

### 7.1. Hai câu lệnh tạo tải khác nhau

```bash
# Mô hình ít pipelining.
redis-benchmark -h 127.0.0.1 -p 16379 \
  -t get -n 100000 -c 32 -P 1

# Mô hình cho phép pipeline sâu hơn.
redis-benchmark -h 127.0.0.1 -p 16379 \
  -t get -n 100000 -c 32 -P 16
```

Phép thử thứ hai **có thể** đạt RPS cao hơn do giảm thời gian chờ RTT, nhưng không chứng minh một API Java chỉ gọi một `GET` cho mỗi request sẽ đạt RPS tương tự.

### 7.2. Pipeline không phải giao dịch nguyên tử

```text
SET k1 v1
SET k2 v2
INCR counter
```

Gửi ba command bằng pipeline **không** tự tạo `MULTI`/`EXEC`. Nếu command thứ hai trả `WRONGTYPE` hoặc OOM, hai command còn lại có thể vẫn đã chạy theo thứ tự. Mất kết nối trước reply khiến một số command có **UNKNOWN outcome**.

### 7.3. Rủi ro pipeline quá sâu

- Output buffers tăng vì nhiều replies chưa được tiêu thụ.
- Độ trễ hoàn tất một batch có thể lớn dù throughput cao.
- Phạm vi command không biết kết quả tăng khi connection bị ngắt.
- Server và JVM có thể giữ nhiều in-flight payload/bytes hơn.
- Redis Cluster cần xử lý routing và responses từ nhiều primary.

Vì vậy `-P 64` không mặc định tốt hơn `-P 8` cho mọi workload. Phải đo tail latency, memory/buffers và khả năng xử lý lỗi từng command.

## 8. Keep-alive, TLS và connection lifecycle

Các phép đo thường dùng kết nối Redis tồn tại lâu. Nếu trong ứng dụng Java một request phải mở TCP/TLS connection mới, số đo `redis-benchmark` với keep-alive không phản ánh đủ chi phí thực tế.

### 8.1. Connection reuse

```bash
# Ví dụ khi phiên bản redis-benchmark hỗ trợ -k.
redis-benchmark -h 127.0.0.1 -p 16379 \
  -t ping -n 30000 -c 16 -k 1
```

So sánh với chế độ không reuse connection nếu được hỗ trợ trong lab sẽ cho thấy chi phí setup connection có thể chiếm đáng kể, nhất là khi có TLS.

### 8.2. TLS có thể đổi bài toán CPU

Khi production sử dụng TLS, benchmark cũng nên sử dụng TLS/certificate/authentication tương ứng. Chi phí handshake, encryption, record sizes, CPU crypto và đường đi qua proxy/load balancer đều có thể thay đổi kết quả.

**Không công bố một số đo plaintext localhost như capacity của production Redis qua TLS và nhiều network hops.**

### 8.3. Connection pool trong Java

Lettuce có thể multiplex commands trên một connection trong nhiều trường hợp, còn Jedis/client abstraction khác có thể dùng pool theo mô hình khác. Cấu hình connection pool, event-loop threads, bounded in-flight requests và retry đều ảnh hưởng throughput.

Không suy `-c 100` bằng Java có 100 HTTP threads hay 100 Redis TCP connections: kiến trúc I/O có thể rất khác nhau.

## 9. Dung lượng payload và cấu trúc dữ liệu

Một benchmark `SET` với payload 3 bytes không tương đương `SET` một JSON 32 KiB, `HGETALL` Hash 1.000 fields hoặc `ZRANGE` trả 10.000 members.

### 9.1. Test kích thước value

```bash
redis-benchmark -h 127.0.0.1 -p 16379 \
  -t set,get -n 50000 -c 32 -P 1 -d 64

redis-benchmark -h 127.0.0.1 -p 16379 \
  -t set,get -n 50000 -c 32 -P 1 -d 4096
```

Giữ các điều kiện khác tương đương và đo throughput/latency/network bytes. Các test dựng sẵn có thể có cách dùng payload/GET khác nhau theo phiên bản; phải xác minh command/đối tượng thực tế thay vì suy từ `-d` một cách máy móc.

### 9.2. Test custom command gần nghiệp vụ

Ví dụ đã chuẩn bị một Redis key String:

```bash
redis-cli -p 16379 SET perf:003:hot "cached-value"

redis-benchmark -h 127.0.0.1 -p 16379 \
  -n 50000 -c 32 -P 1 GET perf:003:hot
```

Đây là phép đo **hot GET một key cố định**. Nó có thể hữu ích để đo cận trên cho một kiểu truy cập, nhưng không đại diện cho hệ thống có hàng triệu key, hit/miss thay đổi và payload size không đồng đều.

Với Hash/Sorted Set/Streams, cần custom commands đúng dữ liệu/keys đã seed. Ví dụ `HGETALL` một Hash nhỏ **khác bản chất** `ZRANGE` trả tập lớn. Không đánh đồng mọi Redis commands với thao tác `GET` đơn giản có thời gian O(1) thường gặp.

### 9.3. Complexity của lệnh quan trọng

| Lệnh/nhóm | Workload ảnh hưởng mạnh |
| --- | --- |
| `GET` String nhỏ | Key lookup, size reply, network |
| `HGET` | Hash field lookup và cấu trúc Hash |
| `HGETALL` | Số field/value phải trả |
| `SMEMBERS` | Kích thước Set và reply |
| `ZRANGE` | Số members trả và cách truy vấn |
| `LRANGE` | Độ dài phần cần trả |
| `XADD` | Stream storage, indexing, trimming và persistence |
| `XREADGROUP` | Consumer group/pending state, blocking và workload |
| Lua/Functions | Logic, số commands, số key và thời gian server bị chiếm |

Một benchmark tổng hợp nên mô phỏng **đúng các lệnh và kích thước reply**, không chỉ kết quả của test mặc định.

## 10. Keyspace nhỏ và hot key làm benchmark đẹp bất thường

Một GET lặp lại trên một key có thể được hệ thống xử lý với đặc tính rất khác GET trải đều trên một bộ key lớn:

```text
Case A: GET perf:003:hot
        1 key, hit gần như 100%, working set rất nhỏ

Case B: GET user:{userId}:profile
        5.000.000 key, payload khác nhau, hit/miss biến động
```

Case B còn có chi phí network, serializer, expiry, eviction và truy cập DB khi cache miss. Vì vậy kết quả Case A **không tự nói** về Case B.

### 10.1. Random đều và Zipfian khác nhau

Một số workload production có phân phối **Zipfian**: ít key rất hot, rất nhiều key ít được truy cập. `-r` random đều có thể tạo pattern khác, khiến LFU/LRU, hot slot và tỷ lệ hit thay đổi.

Nếu cần benchmark representative, người học có thể xây load generator theo histogram key/payload thực đã được ẩn danh, thay vì cố ép `redis-benchmark` mô phỏng một distribution nó không có sẵn.

### 10.2. Random GET có thể chủ yếu đo cache miss

Nếu chỉ nạp 20.000 key ngẫu nhiên trong một miền 200.000 rồi GET ngẫu nhiên trên toàn miền, nhiều GET có thể trả `nil`. Một request `GET` trả nil có thể có kích thước reply và thời gian khác GET trả JSON thực. Không được gọi đó là benchmark “100% cache hit”.

**Phải ghi rõ hit ratio của dataset trước khi so sánh policy hoặc client.**

## 11. Dataset phải được chuẩn bị có chủ đích

Một benchmark đáng tin thường gồm:

1. **Seed dữ liệu** để tạo working set mong muốn.
2. **Warmup** hệ thống, nhất là JIT/connection pool/cache client nếu benchmark end-to-end.
3. **Ổn định trạng thái** Redis, memory usage, replica sync và background jobs.
4. **Đo cửa sổ riêng** với số request và thời lượng phù hợp.
5. **Ghi counters trước/sau** thay vì đọc tích lũy từ lúc Redis khởi động.
6. **Khôi phục dataset ban đầu** trước khi thử policy/cấu hình khác.

### 11.1. Read-only benchmark không nhất thiết không tác động

GET làm tăng counters, cập nhật metadata truy cập được LRU/LFU sử dụng và tiêu thụ CPU/network. Một phép thử GET hàng triệu lần có thể **thay đổi heat** của cache, ảnh hưởng eviction về sau.

`redis-benchmark` có thể trở thành một workload gây ảnh hưởng cho hệ thống chia sẻ dù bạn chỉ dùng GET. Không benchmark production giờ cao điểm nếu không có kế hoạch vận hành được phê duyệt.

### 11.2. Write benchmark làm dataset thay đổi

SET với key mới có thể làm:

- Tăng `used_memory` và RSS.
- Gây eviction nếu `maxmemory` đã chạm giới hạn.
- Làm AOF tăng và khiến RDB/AOF rewrite có thể xảy ra.
- Tăng replication backlog/lag.
- Đổi hit/miss của GET test chạy sau.

Vì thế run SET rồi GET **trong một lần benchmark** không tự bảo đảm GET có dữ liệu giống production hoặc trạng thái giống lần benchmark trước.

## 12. TTL, eviction và cache misses làm sai lệch kết quả thế nào?

`maxmemory-policy` ảnh hưởng mạnh đến số liệu benchmark khi working set lớn hơn RAM dataset:

| Trường hợp | Điều có thể thấy |
| --- | --- |
| `allkeys-lru` | SET có thể đẩy key cũ ra, GET tăng miss, backend DB có thể tăng tải |
| `allkeys-lfu` | Key hot có thể được giữ tốt hơn với workload phù hợp, nhưng không có bảo đảm tuyệt đối |
| `volatile-lru` | Chỉ key có TTL eligible; key không TTL chiếm RAM có thể khiến write OOM |
| `noeviction` | Write cần thêm memory có thể trả OOM; GET vẫn có thể chạy |
| TTL ngắn | Cache miss do expiration tăng trong lúc đo |

### 12.1. Không chỉ báo RPS khi có lỗi

Một phép thử đạt RPS cao nhưng 10% ghi bị OOM **không tương đương** một phép thử có RPS thấp hơn nhưng 100% ghi thành công. Cần báo:

```text
offered requests/s
completed-success requests/s
errors/s và phân loại lỗi
timeouts/s
latency distribution cho request thành công và thất bại
cache hit/miss nếu là cache workload
```

Không loại bỏ các request lỗi rồi chỉ lấy latency của nhóm thành công để chứng minh hệ thống đạt SLO.

## 13. RDB/AOF và replication làm thay đổi kết quả

Một Redis lab tắt persistence có thể cho latency rất đẹp. Redis production bật AOF, tạo snapshots và replication có workload I/O/network khác.

### 13.1. AOF

Với AOF:

- Ghi có thêm chi phí append và chính sách `appendfsync`.
- `always`, `everysec` và `no` có đánh đổi về độ bền/chi phí I/O.
- `BGREWRITEAOF` có thể tiêu thụ CPU, I/O và copy-on-write memory.
- Độ trễ có thể có các đỉnh theo thời gian chứ không đều.

Không mặc định “AOF everysec chỉ mất đúng 1 giây dữ liệu” hoặc “tắt AOF ở benchmark vẫn đại diện cho production có AOF”.

### 13.2. RDB

`BGSAVE` có thể tạo fork và copy-on-write, ảnh hưởng RSS và tail latency. Một phép thử chạy đúng lúc không có snapshot có thể bỏ sót chậm đột biến do persistence.

### 13.3. Replication

Một primary có hai replica phải truyền replication stream; mạng/replica yếu có thể gây lag hoặc buffer tăng. Benchmark chỉ trên primary một mình không đánh giá đủ:

- Chi phí replication network.
- Tình trạng replicas online/full sync.
- Hiệu năng khi `WAIT` hoặc `WAITAOF` được dùng.
- Dữ liệu có tồn tại sau failover hay không.

### 13.4. Không nhầm throughput với durability

`redis-benchmark` không chứng minh một `SET` đã được fsync hoặc replicated tới mọi node. RPS/p99 và RPO/RTO là **những loại bằng chứng khác nhau**; phải kiểm thử durability/failover bằng kịch bản phù hợp và có phép đối soát dữ liệu.

## 14. Redis Cluster: benchmark đúng slot và đúng topology

Redis Cluster chia 16.384 slots giữa các primary. Một Redis client có Cluster support sẽ định tuyến command theo key slot; nhưng nếu benchmark chỉ lặp trên một key, toàn bộ phép đo có thể chạy trên **một primary duy nhất**.

```mermaid
flowchart TD
    C["Benchmark generator"] --> K{"Key distribution"}
    K -->|"Một key hoặc cùng hash tag"| A["Primary A hot"]
    K -->|"Nhiều slots phân bố"| B["Primary A/B/C theo slot owners"]
    A --> MA["Số đo chủ yếu của một primary"]
    B --> MB["Số đo có thể phản ánh nhiều primary"]
```

### 14.1. Chế độ Cluster-aware cần xác minh

Một số phiên bản `redis-benchmark` hỗ trợ tùy chọn `--cluster`. Trước khi dùng:

```bash
redis-benchmark --help
```

Nếu có hỗ trợ, thử trên **Cluster lab** với random keyspace đủ rộng, kiểm tra distribution các keys/requests theo slot và thống kê per-primary. Không mặc định thêm `--cluster` sẽ tự khiến workload cân bằng hoàn hảo hay mọi command nhiều key trở thành hợp lệ.

### 14.2. Hot hash tag

```text
user:{tenant42}:cache:1
user:{tenant42}:cache:2
user:{tenant42}:cache:3
```

Tất cả tên trên có cùng hash tag `tenant42` nên cùng slot. Một benchmark chạm hàng triệu key nhưng đều trong một hash tag vẫn có thể chỉ tạo tải cho **một shard**, không phải toàn cluster.

### 14.3. Multi-key commands và CROSSSLOT

`MGET`, `MSET`, transaction và Lua/Functions với nhiều key thường phải tôn trọng ràng buộc cùng slot. Benchmark cross-slot có thể tạo lỗi `CROSSSLOT` thay vì đo hiệu năng lệnh hợp lệ; không được coi error RPS là thông lượng nghiệp vụ.

### 14.4. Reshard và failover

Khi slot chuyển owner, client có thể nhận `MOVED`/`ASK`/`TRYAGAIN`. Benchmark một cụm khỏe ổn định chưa phản ánh:

- Topology refresh.
- Retry và request outcome UNKNOWN khi mất connection.
- Thời gian client reconnect.
- Khả năng mất ghi chưa replicate.

Nếu cần đánh giá availability, phải có chaos/failover test độc lập trên staging, không tự chạy `CLUSTER FAILOVER` hoặc `CLUSTER RESET` trên production.

## 15. Benchmark không đo Redis Lua và business transaction bằng GET

Một Lua script thực hiện kiểm tra tồn kho, cập nhật counter và tạo marker idempotency có thể mất CPU và memory khác `SET` một key.

```lua
-- Minh họa script trong một hash slot:
-- KEYS[1]: stock:{tenant42:sku9}
-- ARGV[1]: quantity
local stock = tonumber(redis.call('GET', KEYS[1]) or '0')
local quantity = tonumber(ARGV[1])
if not stock or not quantity or quantity < 1 then
    return redis.error_reply('ERR invalid input')
end
if stock < quantity then
    return 0
end
redis.call('DECRBY', KEYS[1], quantity)
return 1
```

Đo kịch bản script có ý nghĩa cần chuẩn bị tồn kho, phân bố các SKU, tỷ lệ đủ/không đủ hàng và mức contention, chứ không chỉ phát một triệu script vào cùng key với stock khởi tạo thấp (sau vài request sẽ chỉ chạy nhánh nhanh “hết hàng”).

**Lưu ý:** Redis Lua trên Cluster cần khai báo đúng `KEYS`/`ARGV`, key cùng slot và client routing phù hợp. Script atomic trong một node **không có nghĩa** outcome bền vững qua mọi failover.

## 16. Load test dạng closed-loop và sai lệch coordinated omission

Nhiều công cụ benchmark cổ điển hoạt động theo dạng **closed-loop**: một client phát request, đợi tiến độ hoặc reply rồi mới phát request tiếp theo. Khi Redis đột ngột chậm, load generator cũng chậm phát request, làm **tải được đề nghị giảm xuống ngay trong lúc server đang tắc**.

```text
Tải mong muốn: 10.000 requests/s liên tục

Server ngừng đáp ứng 2 giây:
  closed-loop generator có thể giảm phát request
  -> ít request thực sự được gửi trong 2 giây tắc
  -> số liệu latency có thể bỏ sót phần thời gian chờ
     mà người dùng ở hệ thống tải đến độc lập phải chịu
```

Đây là dạng sai lệch thường được thảo luận dưới tên **coordinated omission**. Mức độ xảy ra phụ thuộc cách công cụ lập lịch và tính latency, không phải mọi phép đo `redis-benchmark` đều sai theo cùng mức.

### 16.1. Open-loop giúp đặt câu hỏi khác

Một load generator **open-loop/constant arrival rate** cố gắng phát request theo lịch độc lập với thời gian hoàn tất. Khi server không theo kịp, backlog và thời gian chờ được thể hiện rõ hơn.

Muốn biết ứng dụng chịu một arrival rate cụ thể có giữ SLO không, cần một công cụ/methodology phát tải phù hợp, đo cả **thời gian từ lúc request dự kiến đến lúc hoàn tất**, số request không thể khởi tạo và queueing ở client.

### 16.2. Dùng redis-benchmark để làm gì khi có giới hạn này?

`redis-benchmark` rất hữu ích cho:

- So sánh tương đối một cấu hình Redis khi giữ workload tương đương.
- Thử ảnh hưởng của pipeline/concurrency/payload.
- Phát hiện nút thắt thô về CPU, network, buffers.
- Khảo sát một số command đơn giản.

Nhưng **không nên một mình dùng nó** để cam kết tail latency của API trước một arrival rate và burst distribution của production.

## 17. Cẩn trọng khi đọc p99 trong benchmark pipelined

Khi pipeline nhiều command, **thời điểm gửi** và **thời điểm reply** được đo theo cách công cụ quản lý in-flight requests. Số đo latency không còn hoàn toàn tương đương với một Java request gửi lệnh rồi đợi riêng reply.

### 17.1. Những câu hỏi nên hỏi

- Latency công cụ báo theo mỗi command hay theo batch?
- Đã tính thời gian command chờ trong hàng đợi client chưa?
- Có giữ cùng concurrency/pipeline depth giữa hai lần test không?
- Có bao gồm reconnect/handshake không?
- Có request chưa hoàn tất hoặc lỗi bị loại khỏi báo cáo không?

Nếu không biết cách phiên bản công cụ xử lý các chi tiết này, tránh phát biểu “p99 Redis production là X ms” từ output benchmark.

### 17.2. p99 tại tải tối đa có thể rất khác p99 trong điều kiện bình thường

Khi đạt vùng bão hòa, một thay đổi rất nhỏ của arrival rate hoặc CPU quota có thể gây tăng mạnh queueing delay. Vì vậy báo cáo capacity nên chỉ rõ **điểm tải mà p99 còn trong SLO**, không lấy RPS lớn nhất sau khi p99 đã tăng đột biến.

## 18. Benchmark từ localhost khác benchmark qua mạng thật

Phép thử local:

```bash
redis-benchmark -h 127.0.0.1 -p 16379 \
  -t get -n 50000 -c 32 -P 1
```

có thể bỏ qua:

- Network RTT giữa hai availability zones.
- NAT, proxy, service mesh, TLS termination.
- Packet loss, jitter, MTU, bandwidth cap.
- Container networking và CNI.
- Các subnet/firewall policies.

### 18.1. Không đặt benchmark trên cùng CPU rồi hiểu sai

Khi Redis và load generator chạy trên cùng laptop, cả hai cùng tranh CPU. Một máy khác nhưng kết nối LAN tốt có thể tạo tải khác; một máy cách xa nhiều vùng mạng có RTT cao lại cho kết quả khác nữa.

Nên đo tối thiểu:

1. Client và Redis cùng host (microbenchmark).
2. Client ở đúng network path của ứng dụng (realistic command benchmark).
3. Tải end-to-end qua service/API Java.

Ba lớp này trả lời **ba câu hỏi khác nhau**. Không nên cố ép chúng cho ra cùng một con số.

## 19. Quan sát Redis khi benchmark bằng INFO

Chỉ nhìn console benchmark là chưa đủ. Cần thu thập thông tin server **trước, trong và sau** phép thử, bằng quyền quan sát phù hợp.

```bash
redis-cli -p 16379 INFO stats
redis-cli -p 16379 INFO commandstats
redis-cli -p 16379 INFO cpu
redis-cli -p 16379 INFO memory
redis-cli -p 16379 INFO clients
redis-cli -p 16379 INFO persistence
redis-cli -p 16379 INFO replication
```

| Nguồn | Câu hỏi chính |
| --- | --- |
| `INFO stats` | Commands processed, hits/misses, expired/evicted keys, counters |
| `INFO commandstats` | Lệnh nào chiếm thời gian xử lý theo thống kê Redis? |
| `INFO cpu` | CPU user/system của Redis thay đổi thế nào? |
| `INFO memory` | `used_memory`, RSS, buffers và fragmentation ra sao? |
| `INFO clients` | Số kết nối, blocked clients, client buffers có tăng? |
| `INFO persistence` | RDB/AOF/rewrite/fsync có ảnh hưởng trong lúc test? |
| `INFO replication` | Replica có bắt kịp, backlog/lag và trạng thái link? |

### 19.1. Đọc delta thay vì counters tích lũy

Ví dụ `total_commands_processed` hoặc `evicted_keys` thường là counters tích lũy của tiến trình Redis. Muốn biết trong 60 giây benchmark có bao nhiêu eviction:

```text
evictions_in_window =
    evicted_keys_after - evicted_keys_before
```

Nếu Redis restart giữa hai lần đo, counter có thể reset: chênh lệch âm/khác thường phải được xử lý theo vòng đời process, không trừ máy móc.

### 19.2. Server command time và client latency khác nhau

`INFO commandstats` phản ánh thống kê thực thi lệnh **trên server** theo cách Redis hạch toán. Nó không tự bao gồm RTT mạng, thời gian đợi trong Java connection pool, serialized payload hoặc thời gian callback ứng dụng.

Nếu `commandstats` cho thời gian lệnh trung bình thấp nhưng benchmark latency cao, hãy điều tra network, client, queueing và response size trước khi kết luận Redis command chậm.

## 20. SLOWLOG, LATENCY và vấn đề công cụ quan sát

Các lệnh điều tra hữu ích trên môi trường được phép:

```bash
redis-cli -p 16379 SLOWLOG GET 10
redis-cli -p 16379 LATENCY DOCTOR
redis-cli -p 16379 CONFIG GET latency-monitor-threshold
```

### 20.1. SLOWLOG không đo request end-to-end

`SLOWLOG` ghi nhận những lệnh có thời gian thực thi trên Redis vượt ngưỡng được cấu hình. Nó thường không đo toàn bộ network RTT hoặc thời gian client chờ trong hàng đợi ứng dụng.

Một `GET` không xuất hiện trong SLOWLOG **không chứng minh** người dùng không có p99 cao. Những yếu tố chậm có thể nằm ngoài thời gian thực thi lệnh Redis.

### 20.2. LATENCY DOCTOR phụ thuộc cấu hình

`LATENCY DOCTOR` tổng hợp các sự kiện latency monitor mà Redis đã ghi khi được cấu hình. Nếu monitor không bật hoặc threshold không ghi nhận sự kiện, output trống/ít dữ liệu **không chứng minh** không có spike.

Không bật logging/monitoring quá nặng trên production mà chưa đánh giá overhead.

### 20.3. MONITOR không dùng làm benchmark mặc định

Lệnh `MONITOR` có thể tạo lượng dữ liệu rất lớn, tăng CPU/network và gây lộ payload nhạy cảm. Không chạy `MONITOR` lâu trên Redis production chỉ để quan sát từng lệnh trong một benchmark tải cao.

## 21. Đo latency Java: từ Redis command tới HTTP request

Ứng dụng Java/Spring Data Redis có thêm nhiều lớp:

```mermaid
flowchart LR
    H["HTTP request"] --> J["Java thread/event loop"]
    J --> SER["Serialization + validation"]
    SER --> POOL["Lettuce/Jedis connection/queue"]
    POOL --> NET["Network/TLS"]
    NET --> R["Redis command"]
    R --> NET
    NET --> DEC["Decode response"]
    DEC --> DB["DB fallback khi cache miss"]
    DB --> RESP["Business processing + HTTP response"]
```

Một phép đo `redis-benchmark` gần Redis command không bao gồm mọi đoạn trên. Một API đạt 2.000 RPS vẫn có thể sử dụng Redis đạt 100.000 GET/s trong microbenchmark; **không có mâu thuẫn**.

### 21.1. Phân tách metric Java

Đo riêng:

- HTTP request rate, error rate, p50/p95/p99.
- Redis command rate/latency theo `GET`, `SET`, `HGET`, `XADD`...
- Redis connection acquisition/wait, reconnect, timeouts.
- Serialization/deserialization time và payload bytes.
- Cache hit/miss, fallback DB QPS/latency.
- JVM CPU, GC pauses, threads, in-flight operations.
- Business transaction success/rollback và idempotency/retry.

### 21.2. Ví dụ Java đo một GET đơn giản

```java
import java.util.Optional;
import java.util.concurrent.TimeUnit;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisReadProbe {
    private final StringRedisTemplate redis;

    public RedisReadProbe(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public Optional<String> readOnce(String key) {
        long started = System.nanoTime();
        try {
            return Optional.ofNullable(
                redis.opsForValue().get(key)
            );
        } finally {
            long elapsedNanos = System.nanoTime() - started;
            long elapsedMicros =
                TimeUnit.NANOSECONDS.toMicros(elapsedNanos);
            // Minh họa: phát metric có histogram theo command.
            // Tránh log mỗi request hoặc đưa key chứa PII làm label.
            recordRedisGetLatencyMicros(elapsedMicros);
        }
    }

    private void recordRedisGetLatencyMicros(long micros) {
        // Tích hợp Micrometer/OpenTelemetry tại ứng dụng thực.
    }
}
```

**Giới hạn:** mẫu chỉ minh họa vị trí bắt đầu/kết thúc thời gian call. Nó bao gồm nhiều chi phí phía client nhưng chưa phân biệt các pha nội bộ, chưa bắt lỗi riêng, không có histogram thật và không thể thay thế load test. Trên production, không gán label theo raw Redis key vì **cardinality bùng nổ** và có thể lộ dữ liệu.

### 21.3. Không đo bằng System.currentTimeMillis cho request cực ngắn

`System.nanoTime()` phù hợp hơn để đo **khoảng thời gian trôi qua** trong một JVM. Không dùng wall-clock tuyệt đối để cộng/trừ giữa hai máy trong một phép đo latency nếu đồng hồ chưa được đồng bộ và công cụ chưa thiết kế cho trường hợp đó.

## 22. Tại sao benchmark nhiều lần mới đáng tin?

Một phép thử duy nhất có thể vô tình chạy khi:

- Redis vừa load dataset.
- CPU của host vừa được boost cao tạm thời.
- Docker container chưa bị throttling.
- AOF rewrite chưa xuất hiện.
- Network ít traffic.
- JVM load generator còn cold JIT hoặc đã warm sẵn.
- Page cache của OS ở trạng thái khác.

### 22.1. Quy trình lặp

1. Ghi lại phiên bản, hardware, CPU quota, cgroup, topology và cấu hình persistence.
2. Chuẩn bị dataset tương đương trước mỗi cấu hình.
3. Warmup hợp lý và loại rõ giai đoạn warmup khỏi phép đo chính nếu methodology yêu cầu.
4. Chạy nhiều lần độc lập trên thời lượng đủ để thấy biến động.
5. Ghi median giữa các run, range/variance và p95/p99 của từng run.
6. Đánh dấu mọi sự kiện đặc biệt (fork, failover, CPU throttling, OOM, packet loss).
7. Thử lại ở peak traffic shape hoặc giới hạn tài nguyên tương tự production.

### 22.2. Đừng chọn lần chạy tốt nhất

```text
Run 1: bình thường
Run 2: CPU throttling
Run 3: AOF rewrite
Run 4: bình thường
Run 5: packet loss
```

Chọn duy nhất Run 4 vì RPS cao nhất che giấu chính những vấn đề mà production có thể gặp. Tốt hơn là báo **phân bố nhiều lần chạy và điều kiện sinh ra các outliers**.

## 23. Công bằng khi so sánh hai cấu hình

Khi đánh giá A/B, **chỉ thay đổi một biến quan trọng** hoặc ghi rõ thiết kế thực nghiệm nếu nhiều biến không tránh được.

Ví dụ so sánh `-P 1` với `-P 8` phải giữ:

- Cùng version Redis/tool/client.
- Cùng keyspace, payload, read/write ratio.
- Cùng `-c`, `-n` hoặc cùng measurement window phù hợp.
- Cùng network path, TLS, CPU quota.
- Cùng trạng thái AOF/RDB/replication.
- Cùng Redis maxmemory/eviction và baseline.

### 23.1. Pipeline làm thay đổi workload nên không thể gọi là apples-to-apples tuyệt đối

Giữ mọi thứ khác giống nhau có thể đánh giá **ảnh hưởng của pipeline depth**. Nhưng nó vẫn là **hai workload có in-flight pattern khác nhau**. Kết quả trả lời “khi tăng pipeline, throughput biến đổi thế nào”, không phải “Redis bản B nhanh hơn bản A với cùng cách ứng dụng dùng Redis” nếu ứng dụng B không pipeline.

### 23.2. Sai lệch do thứ tự test

Nếu chạy `allkeys-lru` trước rồi đổi sang `allkeys-lfu` trên cùng dataset đã được làm nóng, lần hai có thể thừa hưởng keyspace/counters khác. Cần reset/seed và warmup theo cùng protocol, hoặc thiết kế randomized/repeated runs để giảm ảnh hưởng thứ tự.

## 24. Lab cô lập: Redis local với giới hạn tài nguyên

Phần này là **hướng dẫn người học thực hành**, không phải yêu cầu chạy Docker/Gradle/Python hoặc tạo thêm tệp trong workspace đang biên soạn. Chỉ thực hiện trên máy lab có quyền và đảm bảo tên container/cổng không trùng môi trường đang phục vụ dữ liệu quan trọng.

### 24.1. Khởi động Redis lab

```bash
docker run -d --name redis-perf-003 \
  --cpus 2 --memory 512m \
  -p 127.0.0.1:16379:6379 \
  redis:7.4 redis-server \
    --save "" \
    --appendonly no \
    --maxmemory 256mb \
    --maxmemory-policy allkeys-lru
```

`redis:7.4` chỉ là ví dụ image Redis 7.x cho lab, không phải tuyên bố đây là bản mới nhất. Lab tắt RDB/AOF, không có replication, dùng `maxmemory 256mb` và container memory 512 MiB để giảm nguy cơ vượt giới hạn khi lưu lượng nhỏ. **Con số headroom này không phải khuyến nghị production**.

Kiểm tra:

```bash
redis-cli -p 16379 PING
redis-cli -p 16379 INFO memory
redis-cli -p 16379 INFO stats
redis-benchmark --help
```

### 24.2. Baseline: GET và SET với pipeline thấp

```bash
redis-benchmark -h 127.0.0.1 -p 16379 \
  -t set,get -n 50000 -c 16 -P 1 -d 128
```

Ghi lại throughput, latency, lỗi và Redis CPU/memory. Bài `SET` thay đổi dữ liệu và có thể ảnh hưởng `GET` tiếp theo; tránh kết luận về hit ratio nếu chưa kiểm tra dataset.

### 24.3. Benchmark hot GET

```bash
redis-cli -p 16379 SET perf:003:hot "cached-value"

redis-benchmark -h 127.0.0.1 -p 16379 \
  -n 100000 -c 16 -P 1 GET perf:003:hot
```

Lặp lại với `-c 1`, `-c 32`, `-c 64`; giữ nguyên payload, key và pipeline. Ghi diễn biến RPS/p99 và server CPU. Đây là **hot-key benchmark**, không phải benchmark keyspace đa dạng.

### 24.4. Đo tác động của pipeline

```bash
redis-benchmark -h 127.0.0.1 -p 16379 \
  -n 100000 -c 32 -P 1 GET perf:003:hot

redis-benchmark -h 127.0.0.1 -p 16379 \
  -n 100000 -c 32 -P 8 GET perf:003:hot

redis-benchmark -h 127.0.0.1 -p 16379 \
  -n 100000 -c 32 -P 32 GET perf:003:hot
```

Mục đích là quan sát **cách pipeline thay đổi in-flight workload**, throughput và tail latency. Không cố chứng minh kết quả một chiều rằng `-P 32` phải nhanh nhất: nó có thể gây overhead/buffer hoặc biến động nếu bottleneck đã bão hòa.

### 24.5. Đo random keys

```bash
redis-benchmark -h 127.0.0.1 -p 16379 \
  -n 100000 -c 32 -P 1 -r 100000 \
  SET perf:003:random:__rand_int__ value
```

Đo thêm `INFO memory`, `INFO stats` và số key nếu cần. Các lần SET có thể cập nhật lại key đã có vì random collisions; **không** suy đây là 100.000 key duy nhất.

Để thử GET trên random keys, cần biết dải key thực sự được seed, phân bố truy cập và tỷ lệ miss. Đừng so sánh `GET perf:003:hot` 100% hit với `GET random` nhiều miss rồi kết luận chính sách cache A chậm hơn.

### 24.6. Quan sát server trước/sau

```bash
redis-cli -p 16379 INFO commandstats
redis-cli -p 16379 INFO cpu
redis-cli -p 16379 INFO memory
redis-cli -p 16379 INFO stats
redis-cli -p 16379 SLOWLOG GET 10
```

Ghi các counter **delta** trong một cửa sổ và chú thích nếu server restart. Đặc biệt đừng dùng bản `used_memory_peak` của lần trước để đánh giá ngay một test mới mà không hiểu vòng đời process.

### 24.7. Dọn lab

```bash
docker stop redis-perf-003
docker rm redis-perf-003
```

Chỉ dừng/xóa **container lab do bạn sở hữu**. Không chạy `FLUSHALL`/`FLUSHDB`, không đổi policy Redis production để “đặt lại” dataset cho benchmark.

## 25. Mẫu bảng báo cáo benchmark đúng nghĩa

Không chỉ ghi:

```text
Redis: 300,000 RPS
```

Một báo cáo có thể dùng cấu trúc:

| Nhóm | Thông tin cần lưu |
| --- | --- |
| Hệ thống | Redis version, mode standalone/Cluster, primary count, replicas |
| Môi trường | CPU/vCPU, quota, RAM/cgroup, network RTT, TLS, client host |
| Cấu hình | maxmemory, eviction, RDB/AOF, appendfsync, replication |
| Workload | Commands, key distribution, payload sizes, read/write ratio, TTL/hit rate |
| Generator | redis-benchmark version, câu lệnh, `-n`, `-c`, `-P`, `-r`, threads |
| Thời gian | Warmup, measurement duration, số runs, thời điểm và các sự kiện |
| Thông lượng | Offered/completed-success ops/s, failed ops/s |
| Latency | Mean, p50/p95/p99/max, histogram nếu có |
| Server | CPU, RSS, used_memory, commandstats, eviction/expiration, replication lag |
| Application | HTTP p99, fallback DB, JVM GC, error rate nếu có |
| Kết luận | Workload nào đạt SLO ở mức tải nào, còn headroom bao nhiêu, điều gì chưa kiểm thử |

### 25.1. Bảng kết quả điền sau khi đo

| Test | Clients | Pipeline | Successful ops/s | p95 | p99 | Errors/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Hot GET | 16 | 1 | *Đo thực tế* | *Đo* | *Đo* | *Đo* |
| Hot GET | 32 | 1 | *Đo thực tế* | *Đo* | *Đo* | *Đo* |
| Hot GET | 32 | 8 | *Đo thực tế* | *Đo* | *Đo* | *Đo* |
| Random SET | 32 | 1 | *Đo thực tế* | *Đo* | *Đo* | *Đo* |

Các ô cố tình để **“Đo thực tế”**: không bịa RPS/p99 rồi trình bày như kết quả đo trên hệ thống của người học.

### 25.2. Kết luận mẫu có trách nhiệm

> Trong điều kiện Redis 7.x standalone trên lab với 32 connections, pipeline depth 8, GET một key cố định và dataset đã warm, phép thử đạt throughput và latency như bảng. Kết quả chỉ đại diện cho **hot GET nhỏ trong môi trường này**; chưa bao gồm Redis Cluster routing, AOF, replica sync, TLS production, lỗi mạng, cache misses hoặc HTTP/Java business logic. Cần load test end-to-end trước khi đặt SLO.

## 26. Tiêu chí chọn một benchmark đủ “đại diện”

Một benchmark có tính đại diện không có nghĩa nó chứa mọi kịch bản có thể xảy ra. Nó nên thể hiện **những yếu tố quyết định** hiệu năng ứng dụng:

1. Tập commands đúng tỷ lệ, ví dụ `GET`/`SET`/`HGETALL`/`XADD` và Lua.
2. Keyspace distribution, hot keys và tỷ lệ hit/miss gần workload quan sát được.
3. Payload/response sizes thực tế (p50/p95/max).
4. TTL/eviction, memory pressure và thời gian warming.
5. Redis Cluster slot topology, replica count, AOF/RDB.
6. Network/TLS và Java client connection reuse/pool.
7. Arrival rate, burst pattern, concurrency và thời gian test.
8. Error/retry/fallback path.
9. SLO HTTP và Redis command p99, không chỉ max RPS.

### 26.1. Tách ba loại phép thử

| Loại | Câu hỏi | Công cụ |
| --- | --- | --- |
| **Microbenchmark Redis** | Một nhóm Redis commands chạy đến đâu trong điều kiện có kiểm soát? | `redis-benchmark` |
| **Component benchmark** | Client Java + Redis + serializer/connection pool đạt mức nào? | Java test harness/instrumentation |
| **End-to-end load test** | Người dùng/API/business workflow có đạt SLO khi có DB, cache và network không? | HTTP/load generator + tracing/metrics |

Ba loại phải **liên kết bằng bằng chứng** chứ không thay thế nhau. Nếu E2E chậm hơn microbenchmark, đây là tín hiệu để phân rã latency, không phải bằng chứng Redis “bị lỗi” ngay lập tức.

## 27. Runbook khi benchmark nhanh nhưng production chậm

**Bước 1 — Xác định metric:** production chậm là Redis command p99, HTTP p99, cache miss rate hay error/timeout rate? Không so sánh nhầm RPS với latency.

**Bước 2 — Kiểm tra workload:** production có payload/keyspace/ratio lệnh khác benchmark không? Có hot key, `HGETALL` lớn hoặc Lua chặn server không?

**Bước 3 — Kiểm tra đường mạng và client:** Redis endpoint qua TLS/proxy/zone khác, connection pool cạn, event loop bị chặn hoặc Java GC pause?

**Bước 4 — Đọc Redis INFO:** CPU, commandstats, clients, memory, keyspace hits/misses, expired/evicted keys, OOM, persistence/replication.

**Bước 5 — Kiểm tra background activity:** AOF rewrite, RDB snapshot, fork copy-on-write, replica full sync, failover/reshard.

**Bước 6 — So sánh cấu hình:** Redis version, maxmemory, eviction policy, pipelines, `-c`, `-P`, keyspace, TTL và TLS.

**Bước 7 — Đo tail latency:** p95/p99 theo phút, request failures và offered load; không dùng duy nhất average.

**Bước 8 — Cô lập nút thắt:** giảm một lớp overhead trong staging khi được phép, ví dụ test localhost để ước tính RTT, sau đó thử lại đường mạng thực.

**Bước 9 — Điều chỉnh có kiểm soát:** thay một biến và benchmark lặp, có rollback plan, không chỉnh production bừa.

**Bước 10 — Kiểm chứng người dùng:** sau khi cải thiện Redis microbenchmark, phải đo lại API/Java load test và quan sát DB fallback cùng cost.

### 27.1. Một số dấu hiệu và nguyên nhân

| Triệu chứng | Khả năng đáng kiểm tra |
| --- | --- |
| RPS tăng mạnh khi `-P` tăng | RTT/pipelining chi phối bài đo cũ |
| RPS không tăng dù tăng `-c` | Server CPU, network, client load generator hoặc contention đã bão hòa |
| CPU server thấp nhưng latency cao | Network RTT, pool waits, client throttling, blocked replies |
| Redis GET nhanh nhưng HTTP chậm | DB fallback, serialization, authentication, downstream services |
| p99 tăng theo chu kỳ | RDB/AOF, GC, host scheduling, network interference |
| Cache misses tăng kèm DB QPS | TTL/eviction, working set lớn hơn RAM, phân bố truy cập đổi |
| Redis Cluster có một primary nóng | Hash tags/hot slot, routing mất cân bằng |
| Nhiều `MOVED`/`ASK` | Reshard/failover/topology cache |
| SET lỗi OOM khi RPS vẫn cao | maxmemory-policy/eligible keys; phải xem successful ops/s |
| Benchmark khác nhau giữa runs | Warmup, dataset, CPU quota, thời điểm background jobs, noise |

## 28. Những hiểu nhầm phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “redis-benchmark đo performance ứng dụng Java.” | Chủ yếu đo Redis command path theo workload synthetic |
| “RPS cao nhất là cấu hình tốt nhất.” | Phải xét p99, error rate, headroom và SLO |
| “-n 100000 là chạy 100 giây.” | `-n` là số request |
| “-c 100 có nghĩa 100 business transactions.” | Là mức kết nối/concurrency tạo tải |
| “-P 16 giữ nguyên workload như -P 1.” | Pipeline thay đổi số in-flight commands/RTT |
| “Pipeline là transaction nguyên tử.” | Không, mỗi command vẫn có reply/lỗi riêng |
| “GET một key giống GET hàng triệu key.” | Hit distribution, memory/eviction/slot có thể khác |
| “-r tạo đúng N key duy nhất.” | Random có collision; N không phải distinct key count |
| “Dùng -q là đủ đánh giá latency.” | Cần xem phân bố p95/p99/errors |
| “Average 1 ms nghĩa mọi request dưới 1 ms.” | Tail latency có thể cao |
| “p99 của 100 request là SLA đáng tin.” | Số mẫu/thời gian quan sát có thể không đủ |
| “RPS của PING bằng RPS của XADD.” | Commands và payload/complexity khác |
| “Benchmark local plaintext đại diện production TLS.” | Thiếu crypto/network/proxy overhead |
| “Benchmark client không thể là nút thắt.” | Load generator có giới hạn CPU, mạng, threads |
| “Redis có 10 primary thì một hot key scale gấp 10.” | Một key/slot vẫn do một primary xử lý |
| “--cluster tự chia đều mọi request.” | Phải kiểm tra key distribution và topology |
| “Benchmark không thay đổi dữ liệu vì chỉ là test.” | SET tạo/ghi đè key, GET cũng thay metadata recency |
| “RPS cao kể cả khi write OOM là kết quả tốt.” | Phải đo successful throughput và error rate |
| “Evictions cao luôn là Redis lỗi.” | Với cache có giới hạn RAM, eviction có thể là thiết kế |
| “Tắt AOF lúc test vẫn đo đúng production bật AOF.” | Thay đổi I/O/durability/copy-on-write |
| “SLOWLOG không có lệnh nghĩa không có latency.” | Network/client queueing không nằm trong SLOWLOG |
| “LATENCY DOCTOR trống nghĩa p99 luôn tốt.” | Monitor có thể chưa được cấu hình/không có sự kiện ghi nhận |
| “Một run đẹp là đủ kết luận.” | Cần warmup, lặp lại, ghi biến động |
| “Mỗi benchmark phải làm RPS tăng khi tăng concurrency.” | Có thể bão hòa và p99 xấu đi |
| “Không cần ghi số lỗi nếu đã có p99.” | Tail đo trên thành công không thay thế error budget |
| “WAIT đạt ACK làm throughput cao hơn.” | Chờ replica có thể tăng độ trễ, thay đổi durability tradeoff |
| “Benchmark throughput chứng minh zero data loss.” | Phải kiểm thử persistence/failover riêng |
| “Cứ tăng -P là Java API nhanh tương ứng.” | Phải kiểm tra Java có pipeline/batching thực sự không |
| “Tăng timeout để benchmark hết lỗi là sửa server.” | Có thể chỉ che overload và tăng time-to-fail |
| “Tất cả số đo ở các môi trường có thể so trực tiếp.” | Phải chuẩn hóa hardware, workload, network, config |

## 29. Câu hỏi tự kiểm tra và bài tập

1. `redis-benchmark` đo điều gì và không đo những thành phần nào của Java/Spring Boot API?
2. Viết lệnh benchmark `GET` với 50.000 requests, 16 clients và pipeline depth 1.
3. `-n`, `-c` và `-P` khác nhau thế nào?
4. Vì sao `-t set,get -n 50000` không có nghĩa tổng cộng chỉ 50.000 Redis commands?
5. `-d 64` và `-d 4096` giúp kiểm tra ảnh hưởng nào?
6. `-r` và `__rand_int__` có bảo đảm tạo đúng số lượng key duy nhất không?
7. Vì sao một phép đo hot GET của một key không đại diện một hệ thống cache nhiều triệu key?
8. RPS/ops/s được tính như thế nào? Tại sao cần loại trừ hoặc phân loại lỗi?
9. Mean, p50, p95 và p99 phản ánh các khía cạnh nào?
10. Tại sao p99 của Redis không thể suy trực tiếp thành p99 của HTTP API?
11. Trong trường hợp nào tăng `-c` cải thiện throughput? Khi nào làm p99 xấu đi?
12. Pipelining giúp giảm overhead gì? Những rủi ro về memory/in-flight và error handling nào tăng?
13. Tại sao pipeline không thay thế `MULTI`/`EXEC`?
14. Giải thích sai lệch coordinated omission trong closed-loop benchmark.
15. Khi nào cần load generator với constant arrival rate thay vì chỉ dùng benchmark đóng?
16. Redis command latency và commandstats time khác nhau ở đâu?
17. Vì sao `redis-cli SLOWLOG GET` không phản ánh toàn bộ network RTT?
18. `INFO stats`, `INFO cpu` và `INFO memory` giúp chẩn đoán những vấn đề nào?
19. Một benchmark GET trả chủ yếu nil có đại diện cache hit workload 99% không?
20. Những đặc điểm workload nào cần cố định khi so sánh `allkeys-lru` và `allkeys-lfu`?
21. Tại sao RDB snapshot và AOF rewrite có thể làm kết quả benchmark dao động?
22. Kết quả benchmark Redis tắt AOF có đủ để kết luận tốc độ của production bật AOF `always` không?
23. Redis Cluster nhiều primary nhưng benchmark dùng một hash tag duy nhất: điều gì xảy ra?
24. Lỗi `CROSSSLOT`, `MOVED` và `ASK` nên được diễn giải khác nhau ra sao khi đo?
25. Vì sao `redis-benchmark --cluster` vẫn cần kiểm tra per-primary distribution?
26. Java Lettuce connection reuse khác mô hình mỗi request mở connection thế nào?
27. Vì sao TLS, service mesh và khác availability zone có thể tăng latency dù Redis server CPU thấp?
28. Khi nào `evicted_keys` tăng là chấp nhận được? Khi nào đó là triệu chứng SLO bị ảnh hưởng?
29. Trường hợp Redis trả OOM nhưng throughput tổng vẫn cao, báo cáo nên nêu thêm thông số gì?
30. Thiết kế thí nghiệm A/B so sánh `-P 1` và `-P 8` với các biến còn lại được kiểm soát.
31. Hãy xây bộ metric Java đo Redis command histogram và HTTP p99, tránh dùng raw Redis key làm label.
32. Với một Redis Stream có consumer groups, tại sao benchmark `GET` không cho thấy hiệu năng `XREADGROUP` và pending recovery?
33. Thiết kế lab để so sánh hot key và random keyspace; ghi rõ phương pháp seed và hit ratio.
34. Một kết quả GET đạt RPS rất cao nhưng CPU client đạt 100%, server còn rảnh: nút thắt ở đâu?
35. Đặt một tiêu chí chọn **capacity point** dựa vào throughput, error budget, p99 và headroom thay vì max RPS.
36. Vì sao benchmark nhiều lần, warmup và reset dataset giúp tăng độ tin cậy của kết luận?
37. Lập báo cáo có Redis version, command mix, payload, `-c`, `-P`, p50/p95/p99, errors và CPU/RSS.
38. Viết runbook cho trường hợp production chậm nhưng Redis GET trên laptop benchmark rất nhanh.
39. Phân biệt kiểm thử performance và kiểm thử durability/failover: mỗi loại cần bằng chứng gì?
40. Với hệ thống Redis cache + DB + Java HTTP API, đề xuất ba lớp test từ microbenchmark tới end-to-end.

**Ghi nhớ:** `redis-benchmark` là công cụ **đo tải tổng hợp ở mức Redis commands**, không phải phép đo tự động của toàn bộ ứng dụng Java. RPS và latency chỉ có ý nghĩa khi đi kèm **command mix, `-n`/`-c`/`-P`, payload, keyspace/hit rate, network/TLS, Redis version, persistence, replication, memory/eviction và lỗi**. Pipeline làm tăng in-flight commands và có thể nâng throughput nhưng **không** tạo transaction hay bảo đảm latency của request đơn. Một kết quả “GET cực nhanh” trên localhost/hot key không đại diện cho Cluster nhiều shard, API có DB fallback hoặc workload chịu AOF/failover. Hãy đọc **p95/p99, successful throughput, errors, CPU/RSS, INFO commandstats và kết quả nhiều runs**, kiểm soát warmup/dataset, và dùng **Java component test + HTTP end-to-end load test** để kết luận về SLO thực sự. Benchmark là **bằng chứng trong một điều kiện thử**, không phải lời hứa hiệu năng cho mọi điều kiện vận hành.
