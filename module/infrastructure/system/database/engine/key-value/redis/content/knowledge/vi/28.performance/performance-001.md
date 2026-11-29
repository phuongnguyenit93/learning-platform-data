# Đo độ trễ trung vị, p95, p99 và thông lượng trong Redis

## 1. Vì sao “Redis rất nhanh” vẫn có thể khiến API chậm?

Redis là cơ sở dữ liệu khóa–giá trị hiệu năng cao, hỗ trợ String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication và Redis Cluster. Trong nền tảng học tập, một request Java có thể đọc metadata khóa học, cập nhật bộ đếm, truy vấn leaderboard hoặc ghi trạng thái hàng đợi. Những thao tác này thường nhỏ, nhưng **hiệu năng thực tế không chỉ là thời gian chạy một lệnh trong Redis**.

Xét hai tình huống:

- API đọc `GET course:42:title` hoàn tất 1 ms ở đa số lần gọi, nhưng một số request mất 200 ms vì GC pause, network retransmission hoặc pool chờ connection.
- Redis đạt 100.000 lệnh/giây trong benchmark dùng pipeline, nhưng ứng dụng thật chỉ gửi từng lệnh tuần tự qua mạng xa, dẫn tới throughput nhỏ hơn và p99 cao hơn.

Một con số “trung bình 2 ms” không chỉ ra người dùng ở **đuôi phân phối độ trễ** đang gặp gì. Ngược lại, một kết quả “500.000 ops/s” cũng không đủ nếu error rate tăng và p99 vượt mục tiêu.

Bài này tập trung vào bốn chỉ số cốt lõi:

1. **Median / p50:** mức độ trễ điển hình của một nửa số request.
2. **p95:** 95% quan sát nằm ở hoặc dưới ngưỡng đã tính theo định nghĩa percentile.
3. **p99:** cho thấy phần đuôi chậm, rất quan trọng với API độ trễ thấp.
4. **Throughput:** số request/operation hoàn tất mỗi giây trong điều kiện tải được xác định.

Để đo có ý nghĩa, phải ghi cả **tập quan sát, cửa sổ thời gian, kiểu tải, tỷ lệ lỗi, dữ liệu và phạm vi đo**. Mọi ví dụ số trong bài mang tính minh họa, không phải cam kết hiệu năng Redis.

## 2. Định nghĩa “latency” trước khi đo

Một thao tác Redis có ít nhất ba góc nhìn:

```text
Java thread
  |
  | A. Đợi lấy connection từ pool
  |
  | B. Encode command/serialize payload
  |
  | C. Network RTT tới Redis
  |          |
  |          v
  |       Redis event loop / queue / command processing
  |          |
  |          v
  |       Tạo reply + gửi qua socket
  |
  | D. Nhận reply, deserialize, callback / scheduling
  |
  v
Java nhận kết quả để tiếp tục nghiệp vụ
```

**Client-observed end-to-end latency** thường được tính từ ngay trước lời gọi client cho tới khi reply được nhận và xử lý ở phạm vi caller. Tùy đặt timer, nó có thể bao gồm đợi pool hoặc không; hãy nêu rõ.

**Server-side command execution latency** chỉ đo thời gian Redis xử lý lệnh ở phía server theo công cụ tương ứng, **không bao gồm toàn bộ đường mạng, pool hoặc Java GC**.

**Business/API latency** còn có thể gồm truy vấn SQL, gọi HTTP, tính toán Java và nhiều lệnh Redis trong một request.

| Mốc đo | Đo từ đâu tới đâu | Dùng khi nào |
| --- | --- | --- |
| Redis command runtime | Thời gian thực thi lệnh trên Redis theo server instrumentation. | Tìm lệnh nặng/slow command. |
| Redis client round-trip | Trước gửi Redis command tới lúc client nhận/giải mã reply. | Đo tác động Redis + mạng + client. |
| Pool wait | Lúc muốn mượn connection tới lúc có connection. | Phát hiện pool thiếu tài nguyên. |
| Cache lookup latency | Local cache hit/miss cho tới khi có kết quả. | So sánh local cache với Redis round-trip. |
| API request latency | Nhận HTTP request tới lúc hoàn tất response. | SLO theo trải nghiệm ứng dụng. |
| Queue/job processing latency | Từ enqueue/receive tới hoàn tất side effect/ACK. | Streams, List reliable queue, async workflows. |

Nếu một dashboard nói “Redis p99 = 15 ms”, phải hỏi **15 ms của đoạn nào?** Không thể so sánh p99 server command với p99 end-to-end request mà bỏ qua khác biệt đo lường.

## 3. Phân phối độ trễ: không chỉ có trung bình

Giả sử đo 1.000 lần gọi Redis thành công, với dữ liệu giả định:

| Số lần | Độ trễ mỗi lần |
| ---: | ---: |
| 500 | 1 ms |
| 450 | 3 ms |
| 40 | 10 ms |
| 9 | 50 ms |
| 1 | 500 ms |
| **Tổng** | **1.000 lần** |

Tổng thời gian các quan sát là:

```text
500 × 1 + 450 × 3 + 40 × 10 + 9 × 50 + 1 × 500
= 3,200 ms

Mean = 3,200 / 1,000 = 3.2 ms
```

Kết quả minh họa:

| Thước đo | Giá trị |
| --- | ---: |
| Mean | 3,2 ms |
| p50 theo nearest-rank | 1 ms |
| p95 | 3 ms |
| p99 | 10 ms |
| p99.9 | 50 ms |
| Maximum | 500 ms |

Trung bình 3,2 ms **không phản ánh** việc 10 request chậm hơn 10 ms, trong đó một request mất 500 ms. Mean vẫn cần thiết để tính nhu cầu tài nguyên và quan sát xu hướng, nhưng **không đủ** làm chỉ số duy nhất cho trải nghiệm ở đuôi.

Với đúng 1.000 mẫu này, vị trí thứ 990 là 10 ms, vị trí 991–999 là 50 ms và vị trí 1.000 là 500 ms. Vì vậy p99 = 10 ms theo quy ước nearest-rank; giá trị lớn nhất không phải p99.

## 4. Median, p50, p95, p99 được tính như thế nào?

### 4.1. Percentile với phương pháp nearest-rank

Với N quan sát độ trễ được sắp xếp tăng dần:

```text
x(1) <= x(2) <= ... <= x(N)

rank(p) = ceil((p / 100) × N)
p-th percentile = x(rank(p))
```

Trong đó p là 50, 95, 99,... và rank sử dụng **chỉ số bắt đầu từ 1**.

Ví dụ 100 quan sát:

- p50 lấy quan sát thứ 50.
- p95 lấy quan sát thứ 95.
- p99 lấy quan sát thứ 99.

Đây là **một quy tắc percentile cụ thể**, dễ kiểm chứng. Các công cụ có thể dùng nội suy, histogram hoặc kỹ thuật streaming/approximation nên p99 giữa hai dashboard có thể lệch nhẹ ngay với cùng dữ liệu. Khi so sánh kết quả, thống nhất thuật toán và precision.

### 4.2. Median của tập chẵn

Trong thống kê truyền thống, **median** của N chẵn thường là trung bình hai giá trị giữa, tức `(x(N/2) + x(N/2+1)) / 2`. Trong khi đó p50 nearest-rank lấy `x(N/2)`. Nếu hai giá trị giữa khác nhau, median truyền thống và p50 nearest-rank **không hoàn toàn trùng nhau**.

Trong monitoring, từ “p50/median” thường được dùng gần nhau, nhưng khi lập test có kiểm chứng, hãy ghi rõ **cách tính**.

### 4.3. Hiểu đúng câu “p99 = 20 ms”

Với định nghĩa nearest-rank, p99 = 20 ms nghĩa là khoảng **99% các quan sát ở hoặc dưới 20 ms**, không phải “mọi request đều dưới 20 ms” và không có nghĩa “1% request chắc chắn đúng 20 ms”.

Nếu dữ liệu chứa hàng triệu request, 1% đuôi có thể là lượng người dùng đáng kể. Với 2 triệu lần đọc/giờ, 1% tương ứng **20.000 lần đọc**, không phải một trường hợp hiếm đến mức có thể bỏ qua.

### 4.4. p99 cần đủ mẫu

Với chỉ 50 quan sát, nearest-rank p99 sẽ chọn vị trí `ceil(0.99 × 50)=50` — chính là giá trị lớn nhất. Một p99 được tính từ vài chục mẫu trong mỗi cửa sổ có thể dao động lớn.

Cần xem cả:

- Tổng số mẫu trong cửa sổ.
- Thời gian và phân bố tải.
- Mức phân giải đồng hồ/histogram.
- Khoảng tin cậy hoặc ít nhất nhiều lần benchmark.
- Những request timeout và bị từ chối có được ghi nhận không.

**Không kết luận một bản deploy tốt hơn chỉ vì p99 giảm trong một cửa sổ có rất ít request.**

## 5. Throughput: requests/s, commands/s và work/s là những đơn vị khác nhau

**Throughput** là tốc độ thực hiện công việc trong một khoảng thời gian:

```text
throughput = successfulOperations / elapsedSeconds
```

Ví dụ một test hoàn tất thành công 80.000 lần `GET` trong 4 giây:

```text
successful GET throughput = 80,000 / 4 = 20,000 GET/s
```

Nhưng cần phân biệt:

| Đơn vị | Đếm cái gì? |
| --- | --- |
| Commands/s hoặc ops/s | Số lệnh Redis hoàn tất/giây. |
| API requests/s | Số HTTP requests hoàn tất/giây; mỗi request có thể gửi nhiều lệnh Redis. |
| Transactions/s | Số đơn vị công việc/transaction theo định nghĩa test. |
| Messages/s | Số entry Stream/PubSub/queue message giao hoặc xử lý/giây. |
| Batches/s | Số batch hoàn tất/giây; mỗi batch có thể chứa nhiều commands. |
| Bytes/s | Băng thông dữ liệu gửi/nhận/giây. |

Nếu một HTTP request chạy ba lệnh Redis, 10.000 HTTP rps có thể tạo **30.000 Redis commands/s** (chưa tính retries, cache hits, background jobs). Nếu dùng pipeline 10 commands/batch và thực hiện 5.000 batches/s thì throughput danh nghĩa **50.000 commands/s**, không phải 5.000 Redis commands/s.

### Successful throughput và offered load

- **Offered load:** số request mà workload generator cố gửi/giây.
- **Completed throughput:** số request thực sự hoàn tất/giây.
- **Successful throughput:** số hoàn tất hợp lệ/giây, không tính lỗi.

Nếu generator cố gửi 50.000 request/s nhưng chỉ 35.000 thành công, 10.000 timeout và 5.000 bị từ chối, thì **không báo throughput thành công = 50.000**. Phải báo error rate và backlog/timeout.

## 6. Latency và throughput không phải hai chiều độc lập

Một hệ thống có thể tăng throughput khi thêm concurrency hoặc batching, cho tới điểm CPU, mạng, disk, queue hoặc client pool bão hòa. Sau ngưỡng đó, tăng tải có thể làm **p95/p99 tăng mạnh** trong khi successful throughput tăng rất ít hoặc giảm.

```text
Throughput
  ^
  |                  .___________
  |              .--'
  |           .-'
  |        .-'
  |_____.-'________________________> Offered load
               gần điểm bão hòa

p99 latency
  ^
  |                         /
  |                       /
  |                   .-'
  |_______________.-'___________> Offered load
               gần điểm bão hòa
```

### Little's Law để kiểm tra tính hợp lý

Trong một hệ thống ổn định, theo giả định thích hợp:

```text
L = λ × W
L = số request đang ở trong hệ thống (trung bình)
λ = tốc độ hoàn tất ổn định (requests/second)
W = thời gian một request lưu lại hệ thống (seconds, trung bình)
```

Nếu một ứng dụng giữ trung bình 50 request đang xử lý và hoàn tất 10.000 request/s, thời gian lưu trung bình xấp xỉ:

```text
W = 50 / 10,000 = 0.005 seconds = 5 ms
```

Đây là **quan hệ của giá trị trung bình ở trạng thái ổn định**, **không phải công thức suy p99** và không phải cam kết hiệu năng khi có timeout, backlog tăng mãi hoặc giới hạn workload generator.

### Điểm bão hòa cần đo

Đo nhiều mức concurrent clients hoặc arrival rates rồi vẽ **throughput so với p95/p99**, đồng thời ghi CPU Redis, CPU Java, network bandwidth, pool wait, disk/fsync và tỷ lệ lỗi. Điểm triển khai nên có **headroom** trước khi p99 tăng vọt, không chỉ chọn mức ops/s cao nhất của benchmark.

## 7. Phạm vi của phép đo: Redis server, network hay Java?

Một test đo `SET`/`GET` trong cùng host có thể có RTT rất thấp. Production Java ở zone khác phải đi qua load balancer, TLS, VPC network hoặc NAT; p99 có thể khác đáng kể.

Để tránh nhầm, tách phép đo:

1. **Intrinsic host latency:** hệ điều hành có pause/scheduling chậm không?
2. **Redis command execution:** có lệnh gây block hoặc xử lý lâu không?
3. **Network/client RTT:** kết nối, TLS, request/reply qua mạng mất bao lâu?
4. **Pool wait + Java scheduling:** thread phải chờ connection, GC hoặc callback không?
5. **End-to-end API:** còn database, business logic, serialization và dependency nào?

Không suy đoán nguyên nhân chỉ từ “Redis có p99 cao”. Một ứng dụng dùng `Thread.sleep` hoặc có GC pause ở client có thể tăng p99 client-observed trong khi server execution gần như không đổi.

## 8. Redis benchmark cần định nghĩa workload, không chỉ chạy lệnh mặc định

Các yếu tố phải công bố trước khi so sánh:

| Thành phần | Câu hỏi cần khóa lại |
| --- | --- |
| Redis version/edition | Phiên bản Redis Open Source, Stack/Cloud, modules gì? |
| Topology | Standalone, Sentinel, Cluster, primary/replica, số node? |
| Persistence | RDB, AOF everysec/always, rewrite hoặc BGSAVE đang chạy? |
| Server hardware | CPU, RAM, allocator, disk, hypervisor, network bandwidth/RTT? |
| Client hardware | Load generator có CPU/network đủ sức tạo tải không? |
| Key/value size | Tên key, value bytes, cardinality, distribution có thực tế không? |
| Data structures | String, Hash, ZSET, Stream có chi phí lệnh khác nhau. |
| Read/write ratio | 95% GET/5% SET khác 50%/50% rất nhiều. |
| Key distribution | Uniform random, Zipf/hot keys, một tenant nóng hay nhiều tenant? |
| TTL/eviction | Cache hit/miss, expire, memory pressure, eviction rate? |
| Connections | Concurrency, keepalive, client pool và TLS. |
| Pipelines/batching | Requests/batch và pending inflight. |
| Warm-up | Đã warm keyspace, JIT, connection pool và allocator chưa? |
| Test duration | Dài đủ để quan sát GC, snapshot/rewrite, network jitter không? |
| Errors/timeouts | Có loại bỏ request lỗi khỏi báo cáo latency không? |
| Metrics | p50/p95/p99, throughput, CPU, bytes/sec, errors, pool wait và latency hist? |

Một bộ test chỉ có một key 3 bytes và một connection thường không phản ánh **course metadata, leaderboard hay Stream workload** trong service Java thật.

## 9. redis-benchmark: đo baseline một cách có cấu hình

Redis kèm công cụ `redis-benchmark` để tạo workload. Ví dụ trên **Redis lab** ở localhost:

```bash
redis-benchmark -h 127.0.0.1 -p 6379 \
  -t get,set -n 100000 -c 50 -d 128 -q
```

Các tùy chọn chính:

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `-h`, `-p` | Host/port của Redis được kiểm thử. |
| `-t get,set` | Chạy những command test tương ứng; báo cáo từng loại theo công cụ. |
| `-n 100000` | Số requests trong **mỗi bài test** tương ứng của benchmark. |
| `-c 50` | Số connection đồng thời do benchmark tạo. |
| `-d 128` | Kích thước payload data 128 bytes trong các test hỗ trợ. |
| `-q` | In thông tin tóm tắt, có thể thiếu chi tiết percentile cần phân tích. |
| `-P 16` | Số lệnh gửi theo pipeline trên mỗi connection ở mode được chọn. |
| `-r 100000` | Biến thiên key theo keyspace range (theo semantics công cụ/test). |
| `--csv` | Xuất dạng CSV để lưu/so sánh theo khả năng phiên bản. |

**Cẩn trọng về dữ liệu:** built-in tests có thể tạo/ghi các key của benchmark vào Redis. Chỉ chạy trên instance/dataset lab, không dùng Redis production hoặc namespace dùng chung.

### Baseline có độ chi tiết để xem phân phối

```bash
redis-benchmark -h 127.0.0.1 -p 6379 \
  -t get,set -n 100000 -c 50 -d 128
```

Bỏ `-q` để xem output chi tiết được phiên bản công cụ cung cấp, có thể gồm tỷ lệ hoàn tất theo buckets/percentiles. **Định dạng output thay đổi theo phiên bản**, nên không viết parser phụ thuộc một dòng cố định.

### Dữ liệu có tồn tại trước GET hay không?

Tùy kiểu test và key distribution, GET có thể trúng hoặc trượt cache/keyspace. Benchmark GET key chưa tồn tại **không tương đương** GET đối tượng Hash/JSON lớn đã tồn tại. Nếu đo production-like hit ratio, phải chuẩn bị keyspace đại diện trước, hoặc dùng custom command/đúng generator có phase load.

### Chạy nhiều concurrency levels

```bash
redis-benchmark -t get -n 100000 -c 1   -d 128 -q
redis-benchmark -t get -n 100000 -c 10  -d 128 -q
redis-benchmark -t get -n 100000 -c 50  -d 128 -q
redis-benchmark -t get -n 100000 -c 200 -d 128 -q
```

Đo rps và percentiles cho từng mức trên **cùng môi trường được kiểm soát**. Lưu ý `-n` là tổng request trong bài test, nên khi tăng concurrency, thời gian chạy có thể ngắn đến mức kết quả nhiễu; dùng test duration đủ dài và chạy lặp.

## 10. Pipeline: thông lượng tăng nhưng định nghĩa latency có thể đổi

Một pipeline gửi nhiều command trước khi chờ reply:

```text
Không pipeline:
  SEND GET A -> WAIT REPLY
  SEND GET B -> WAIT REPLY
  SEND GET C -> WAIT REPLY

Pipeline:
  SEND GET A; SEND GET B; SEND GET C
                 |
         WAIT FOR REPLIES
```

Giảm thời gian chờ round-trip tuần tự có thể giúp throughput tăng rõ rệt trên network có RTT cao. Nhưng:

- **Redis vẫn phải thực thi các commands.** Pipelining không làm CPU/server work biến mất.
- Client và server phải giữ nhiều requests/replies **in-flight**, tăng buffer memory.
- Độ trễ một command từ lúc nó được enqueue tới lúc callback nhận kết quả có thể khác với cách benchmark tính từng reply.
- Pipeline **không phải transaction**; các command có thể gặp thay đổi xen vào theo semantics của Redis.
- Một pipeline cực lớn có thể làm p99, memory pressure hoặc error rate tăng.

So sánh hai bài test trên Redis lab:

```bash
redis-benchmark -t get -n 100000 -c 50 -P 1  -q
redis-benchmark -t get -n 100000 -c 50 -P 16 -q
```

Báo **commands/s**, request/batch size, p50/p95/p99 và buffer/CPU. Đừng chỉ nói “pipeline nhanh gấp 10” nếu số này chỉ đến từ một điều kiện giả định.

### Pipeline và Redis Cluster

Với Cluster, một pipeline chứa keys thuộc nhiều slot có thể cần tách theo node/slot, xử lý redirects hoặc bị giới hạn bởi client API. Với nhiều key cùng hash tag, cấu trúc phân bố tải có thể thay đổi. Benchmark bằng một Redis standalone connection không đại diện cho cluster routing thực tế.

## 11. redis-cli --latency: đo vòng đi về đơn giản

Trên môi trường được phép, Redis CLI có các chế độ kiểm tra latency:

```bash
redis-cli -h 127.0.0.1 -p 6379 --latency
redis-cli -h 127.0.0.1 -p 6379 --latency-history
redis-cli -h 127.0.0.1 -p 6379 --latency-dist
```

Chúng dùng các phép đo ping/round-trip theo chế độ công cụ, hữu ích để quan sát độ trễ tới Redis endpoint theo thời gian. **Đây không phải percentiles của các truy vấn ứng dụng thực** như `ZRANGE` hoặc Lua có payload lớn.

- `--latency` cho cái nhìn tổng quan RTT/độ trễ của hoạt động thăm dò.
- `--latency-history` giúp quan sát latency theo các khoảng thời gian (cấu hình theo khả năng công cụ).
- `--latency-dist` hiển thị phân bố latency theo dạng ký tự/màu, tùy terminal và version.

Một số chế độ chạy liên tục, dùng Ctrl+C để dừng. Không mở hàng loạt phiên thử trên production chỉ để có thêm số liệu.

### --intrinsic-latency: đo độ trễ nền của hệ điều hành trên máy chạy lệnh

```bash
redis-cli --intrinsic-latency 30
```

Lệnh này đo pause/scheduling latency **cục bộ trên host chạy redis-cli**, trong khoảng thời gian (ở ví dụ là 30 giây). Nó **không gửi GET qua mạng và không đo chính Redis**.

Muốn phát hiện ảnh hưởng OS lên server, chạy trên **host Redis** khi được cấp quyền; nếu chạy trên laptop khác, nó đo OS của laptop. Không lấy intrinsic-latency = 2 ms rồi khẳng định Redis command execution = 2 ms.

## 12. INFO commandstats và LATENCY: server đang tốn thời gian ở đâu?

Redis có nhiều khả năng quan sát nhưng không phải chúng cùng báo một loại latency.

### INFO commandstats

```redis
INFO commandstats
```

Những trường như `cmdstat_get:calls=...,usec=...,usec_per_call=...` (cùng các field khác theo version) cho biết tổng số lần gọi và thời gian thực thi được hạch toán của lệnh.

**`usec_per_call` là trung bình**, không phải p95/p99. Nó hữu ích để thấy một command có xu hướng chậm hoặc bị gọi nhiều, nhưng **không suy ra tail latency từ trung bình**.

### LATENCY LATEST và LATENCY DOCTOR

```redis
LATENCY LATEST
LATENCY DOCTOR
```

Latency monitor ghi lại **những sự kiện có độ trễ** thuộc các event classes của Redis khi được cấu hình phù hợp. Cấu hình liên quan thường là `latency-monitor-threshold` (mili giây); nếu threshold bằng 0 ở một Redis instance, tính năng monitor tương ứng có thể bị tắt.

Kiểm tra trước:

```redis
CONFIG GET latency-monitor-threshold
```

Trong lab được phép có thể điều chỉnh threshold qua configuration; **không tự đổi setting production** để thử một ví dụ. `LATENCY LATEST` không phải truy vấn trực tiếp để lấy p99 của API Java.

### LATENCY HISTOGRAM

Trên Redis 7.0+ có cơ chế **latency tracking/histogram cho từng command**:

```redis
LATENCY HISTOGRAM
LATENCY HISTOGRAM GET SET
```

Output thường thể hiện phân phối **thời gian thực thi command phía Redis**, được ghi nhận dưới dạng cumulative histogram/buckets theo cấu hình hỗ trợ. Có thể suy khoảng percentile nhưng **không coi bucket bound là latency RTT đo tại Java**.

Cần kiểm tra `latency-tracking`/cấu hình phiên bản trước khi giả định các histogram đầy đủ; thống kê có thể được reset hoặc thiếu nếu server restart/config khác.

### SLOWLOG

```redis
SLOWLOG GET 10
SLOWLOG LEN
```

Slow Log ghi nhận các command vượt ngưỡng thực thi trên server theo cấu hình; **không bao gồm thời gian mạng gửi/nhận reply**. Một command không có trong slowlog chưa chứng minh p99 của Java thấp: pool wait, network và runtime ứng dụng vẫn có thể chậm.

## 13. Độ trễ mạng, connection pool và client-side caching

Một Java service thường có ba lớp tác động rất lớn:

1. **Connection management:** pool wait, timeout, reconnect, TLS handshake nếu mở kết nối mới thường xuyên.
2. **Network:** RTT, packet loss, retry, endpoint/zone, phân đoạn payload, load balancer.
3. **Client-side caching:** một cache hit cục bộ có thể tránh hẳn lần đọc Redis; cache miss vẫn có network RTT.

```text
HTTP GET /courses/42
       |
       v
Local cache lookup
       |
       +-- HIT -> response nhanh, không gửi GET Redis
       |
       +-- MISS -> chờ pool -> GET Redis -> parse reply
                       |
                       +-- cache fill -> HTTP response
```

Khi so sánh p99 Redis “trước và sau bật cache”, có thể bạn đang so hai quần thể khác nhau: sau cache, các lần đọc còn đến Redis chủ yếu là **cache misses hoặc key nóng được invalidate**, không phải phân phối workload ban đầu. Đồng thời API end-to-end p99 có thể cải thiện dù p99 của các lần miss tăng nhẹ.

Vì vậy hãy theo dõi **hai cấp**:

- Redis command/round-trip histogram cho tất cả lệnh còn thực sự gửi đến Redis.
- HTTP/API histogram của mọi request thành công và lỗi, cùng cache hit rate.

Không kết luận client-side cache “giảm 90% Redis p99” từ việc 90% request không còn gọi Redis mà không xét mẫu được đo.

## 14. Timeout và lỗi: không được loại khỏi câu chuyện p99

Giả sử request chậm hơn 2 giây bị timeout, và bộ đo chỉ giữ những request thành công:

```text
1000 request attempts
980 successful in 1–20 ms
20 timed out after 2 seconds
```

Nếu report chỉ có latency của 980 thành công, p99 có thể rất thấp nhưng **người dùng vẫn có 2% request lỗi**. Đây là dạng *survivorship bias* trong đo latency.

Cần báo rõ:

- Số request attempted, completed, successful, failed, timed out.
- Percentiles **của tập nào**: successful only, all completed, hay all attempted với timeout được biểu diễn riêng.
- Timeout deadline, retry count/backoff, cancellation.
- Error rate, successful throughput, inflight/backlog.

Không tùy tiện gán request timeout một latency bằng 0 ms. Có thể báo **timeout rate cạnh p99 thành công**, hoặc dùng phương pháp censored samples phù hợp nếu mục tiêu thống kê yêu cầu; ghi rõ phương pháp.

### Retry có thể che lỗi và làm đuôi dài

Một GET retry sau timeout có thể khiến response cuối thành công, nhưng **API user-perceived latency** phải tính tổng thời gian chờ và retry (cùng backoff), không chỉ thời gian của attempt cuối. Với `INCR`/`XADD ... *`, timeout còn tạo unknown outcome; retry mù có thể làm sai dữ liệu, không chỉ làm chậm benchmark.

## 15. Warm-up, steady-state và thời lượng benchmark

Một bài đo chỉ chạy vài giây dễ bị sai lệch bởi các yếu tố chưa ổn định:

- Java JIT chưa tối ưu code nóng.
- Connection pool/TLS chưa được khởi tạo đầy đủ.
- Redis allocator vừa cấp phát lần đầu hoặc dictionary đang rehash.
- Dataset chưa được nạp; GET phần lớn trả nil thay vì value thật.
- RDB/AOF rewrite, GC hay network jitter chưa xảy ra trong khoảng đo.
- Hệ thống OS page cache hoặc module index vẫn đang warm-up.

Một cấu trúc thử nghiệm hợp lý:

```text
Phase A: chuẩn bị dataset representative
        |
Phase B: warm-up không ghi vào số liệu chính
        |
Phase C: steady-state measurement 5–15 phút hoặc theo yêu cầu
        |
Phase D: burst / spike / overload ngắn có kiểm soát
        |
Phase E: recovery/cooldown, ghi metadata
```

**Khoảng thời gian trên là ví dụ, không phải chuẩn bắt buộc.** Với hệ thống có GC chu kỳ dài hoặc RDB chạy mỗi 15 phút, một bài đo 5 phút sẽ **không** quan sát được tác động của snapshot. Hãy lựa chọn thời lượng theo các chu kỳ gây tải đáng kể của hạ tầng.

### Đừng dùng kết quả warm-up để hứa SLO

Ở warm-up, throughput có thể thấp hoặc độ trễ cao hơn steady state; nếu bỏ warm-up trong báo cáo phải nêu rõ. Nhưng nếu **người dùng thật trải nghiệm cold start** sau deploy hoặc failover, vẫn phải đo và công bố **cold-start latency** trong một kịch bản riêng thay vì giấu hoàn toàn.

### Chạy lặp và điều kiện so sánh

Đo ít nhất vài lần ở các điều kiện tương đương; thay đổi mỗi lần **một yếu tố chủ đích** (chẳng hạn pipeline depth). Luôn ghi phiên bản Redis/Java, CPU/RAM, network RTT, dữ liệu, read/write ratio, file config và thời điểm đo. So sánh benchmark khác thời điểm trên shared environment có thể bị nhiễu bởi workload của bên thứ ba.

## 16. Closed-loop và open-loop load: hai mô hình không giống nhau

### Closed-loop

Một client/thread gửi request tiếp theo **sau khi request trước hoàn thành** hoặc theo một số lượng inflight cố định:

```text
Thread 1: SEND -> WAIT -> SEND -> WAIT -> ...
Thread 2: SEND -> WAIT -> SEND -> WAIT -> ...
Concurrency thường được cố định
```

Khi Redis chậm đi, tốc độ request gửi tới thường **tự giảm** vì các thread bị chặn. Điều này giúp đo throughput saturation theo concurrency nhưng có thể **che giấu mức trễ mà một workload đến theo lịch cố định sẽ trải nghiệm**.

### Open-loop

Một generator độc lập tạo arrivals theo lịch hoặc rate đã định, ví dụ 20.000 requests/s:

```text
Arrival schedule: | | | | | | | | | |
Request completion:
                   |  |   |      |         |
```

Khi server chậm, backlog/inflight tăng. Generator phải có giới hạn an toàn; nếu rate vượt khả năng, queue có thể phình và timeout. Open-loop giúp quan sát hệ thống dưới **arrival rate thực tế** và phát hiện queueing/burst.

### Kết luận quan trọng

**`redis-benchmark -c 50` là concurrency-based benchmark**, không tự đồng nghĩa 50.000 request/s arrival schedule. Muốn đo hệ thống ở arrival rate cụ thể, dùng generator hỗ trợ rate control phù hợp, hoặc một harness Java đã được kiểm chứng về load schedule. Nếu generator bị nghẽn CPU, nó sẽ không thể giữ đúng arrival rate và số liệu trở nên khó tin.

## 17. Coordinated omission: sai lệch rất nguy hiểm khi đo p99

**Coordinated omission** xảy ra khi hệ thống bị chậm, nhưng bộ đo **ngừng gửi hoặc ngừng ghi nhận những request đáng lẽ phải đến trong thời gian chậm đó**. Khi đó phân phối latency ghi nhận có thể trông tốt hơn trải nghiệm tại arrival rate mục tiêu.

Ví dụ:

```text
Generator dự định gửi 1 request mỗi 10 ms.

Server pause 1.000 ms.

Closed-loop:
  gửi 1 request -> chờ 1.000 ms -> mới gửi request tiếp
  => chỉ ghi nhận 1 latency dài

Open-loop (nếu đủ tài nguyên và có bounded queue):
  arrival vẫn được lên lịch mỗi 10 ms
  => nhiều request bị chờ, phân phối ghi nhận phần đuôi trễ
```

Không phải cứ dùng open-loop là đã chính xác: nếu generator drop request khi queue đầy rồi **xóa khỏi mẫu**, vẫn có thiên lệch. Cần theo dõi scheduled arrivals, accepted, rejected, timeouts, queue wait và cách bù/ghi nhận những request chưa được phục vụ.

Một số histogram library hỗ trợ **coordinated omission correction** khi biết expected interval, nhưng phải công bố **giả định về arrival process** và phân biệt số liệu gốc với số đã hiệu chỉnh. Không tự sửa p99 bằng một hệ số tùy ý.

### Hai cách quan sát song song

- Closed-loop benchmark để tìm đường cong throughput theo số client đồng thời.
- Fixed-rate/open-loop test ở mức arrival rate nghiệp vụ, báo p99 end-to-end và error rate.

Sự khác biệt lớn giữa hai phương pháp là tín hiệu cần điều tra, không phải lý do bỏ một trong hai vì kết quả xấu.

## 18. Java Jedis: đo p50, p95, p99 và throughput ở phía client

Ví dụ dưới đây đo **client-observed latency của GET tuần tự** bằng `System.nanoTime()`, lưu từng mẫu thành công rồi tính nearest-rank. Đây là **microbenchmark minh họa**; vì chỉ dùng một Jedis connection, nó không phải phép đo peak throughput của Redis.

```java
import redis.clients.jedis.Jedis;
import java.util.Arrays;

public class RedisLatencyBenchmark {
    private static final int WARMUP = 2_000;
    private static final int REQUESTS = 20_000;

    private static long percentile(long[] sorted, double p) {
        if (sorted.length == 0) {
            throw new IllegalArgumentException("No successful samples");
        }
        // nearest-rank; p nằm trong khoảng [0, 100]
        int rank = Math.max(1,
                (int) Math.ceil((p / 100.0) * sorted.length));
        int index = Math.min(rank - 1, sorted.length - 1);
        return sorted[index];
    }

    private static double nanosToMillis(long nanos) {
        return nanos / 1_000_000.0;
    }

    public static void main(String[] args) {
        String key = "lab:performance:demo";
        long[] elapsedNs = new long[REQUESTS];
        int successes = 0;
        int errors = 0;

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            jedis.set(key, "course-metadata-demo");

            // 1. Warm-up: không tính vào percentiles chính.
            for (int i = 0; i < WARMUP; i++) {
                jedis.get(key);
            }

            // 2. Đo từng lời gọi end-to-end ở phía Java.
            long wallStart = System.nanoTime();
            for (int i = 0; i < REQUESTS; i++) {
                long requestStart = System.nanoTime();
                try {
                    String value = jedis.get(key);
                    long duration = System.nanoTime() - requestStart;

                    if (!"course-metadata-demo".equals(value)) {
                        errors++;
                        continue;
                    }
                    elapsedNs[successes++] = duration;
                } catch (RuntimeException ex) {
                    errors++;
                }
            }
            long wallElapsedNs = System.nanoTime() - wallStart;

            // 3. Sắp xếp chỉ phần mẫu thành công.
            long[] samples = Arrays.copyOf(elapsedNs, successes);
            Arrays.sort(samples);

            double wallSeconds = wallElapsedNs / 1_000_000_000.0;
            double successThroughput = successes / wallSeconds;
            double errorRate = errors / (double) REQUESTS;

            System.out.println("attempted=" + REQUESTS);
            System.out.println("successful=" + successes);
            System.out.println("errors=" + errors);
            System.out.printf("error rate=%.2f%%%n", errorRate * 100);
            System.out.printf("throughput=%.1f successful GET/s%n",
                    successThroughput);

            if (successes > 0) {
                System.out.printf("p50=%.3f ms%n",
                        nanosToMillis(percentile(samples, 50)));
                System.out.printf("p95=%.3f ms%n",
                        nanosToMillis(percentile(samples, 95)));
                System.out.printf("p99=%.3f ms%n",
                        nanosToMillis(percentile(samples, 99)));
                System.out.printf("max=%.3f ms%n",
                        nanosToMillis(samples[samples.length - 1]));
            }

            // 4. Chỉ xóa key test nếu Redis này thuộc quyền lab.
            jedis.del(key);
        }
    }
}
```

### Mã này thực sự đo gì?

- Time source `System.nanoTime()` đo khoảng thời gian tương đối, phù hợp hơn đồng hồ wall-clock cho elapsed duration.
- Timer bắt đầu **ngay trước `jedis.get`** và kết thúc khi lời gọi trả về; có network + server + client decode/Java execution trong phạm vi lời gọi.
- Nó **không bao gồm việc lấy connection từ pool**, vì connection đã được tạo trước vòng đo.
- Percentiles là của **những GET thành công có đúng value**; error rate được báo riêng.
- Successful throughput bằng số GET thành công chia cho tổng wall time của **toàn bộ vòng đo**, có cả thời gian xảy ra lỗi; không tạo throughput ảo bằng cách bỏ thời gian timeout.

### Vì sao chưa đủ cho production benchmark?

1. Một key nóng và một connection là workload quá đơn giản.
2. Nó dùng closed-loop tuần tự, không có fixed arrival rate.
3. Không giới hạn dữ liệu keyspace hay read/write ratio thực tế.
4. Không mô phỏng pool wait, TLS, Cluster redirects, persistence hoặc replica lag.
5. Chưa đo p99 của HTTP API, chỉ đo GET.
6. Lưu mọi sample trong một array; với test hàng triệu request cần bounded histogram để kiểm soát Java heap.
7. Không lấy các trường hợp timeout vào latency histogram; cần báo error rate và deadline riêng.

**Bước phát triển:** chuyển sang nhiều worker threads, mỗi worker sử dụng connection riêng hoặc pool được thiết kế phù hợp; dùng barrier đồng bộ start, đặt rate limit, ghi latency/CPU/GC và merge histogram theo số lượng mẫu. Không dùng một Jedis connection đồng thời không an toàn giữa nhiều threads nếu phiên bản/client không cam kết thread-safety.

## 19. Histogram và cách tổng hợp percentile qua nhiều JVM

Một hệ thống có 20 Java instances, mỗi instance phát metric p99 từng phút. **Không được lấy trung bình cộng 20 giá trị p99** rồi gọi đó là “p99 toàn hệ thống”.

Ví dụ:

```text
Instance A: 100 requests, p99 = 10 ms
Instance B: 100,000 requests, p99 = 30 ms

(10 + 30) / 2 = 20 ms   <-- KHÔNG phải global p99
```

Tương tự, p95 của 10:00–10:01 và p95 của 10:01–10:02 không thể cộng trung bình để tìm p95 trong 2 phút. Percentile **không cộng gộp tuyến tính**.

### Hai phương pháp hợp lệ

1. **Gộp các quan sát gốc** rồi tính percentile một lần.
2. **Gộp histogram buckets/counts** có cùng boundaries/định nghĩa đo, rồi lấy quantile từ histogram tổng.

Với Prometheus-style histogram, quy tắc thường là dùng **cumulative buckets** và lấy quantile trên **tốc độ tăng bucket counts** trong cửa sổ đo theo tooling tương ứng. Cần thống nhất boundaries, không gộp những histogram đơn vị khác nhau (ms và µs) hoặc đo các đoạn latency khác nhau.

Histogram có **độ phân giải giới hạn**; p99 tính từ bucket là xấp xỉ. Nếu bucket quá thưa ở quanh ngưỡng SLO, dashboard có thể gây hiểu sai. Chọn bucket dày gần các latency thresholds nghiệp vụ.

### Tại sao p99 dao động theo cửa sổ?

Một cửa sổ 1 phút có 200 samples và một cửa sổ 1 giờ có 1 triệu samples không có độ ổn định thống kê giống nhau. Khi traffic thấp, percentile và error rate cần được hiển thị cùng sample count/volume và có quy tắc cảnh báo tránh false positive.

## 20. Thiết kế SLO cho trung vị, p95, p99 và throughput

**SLO (Service Level Objective)** mô tả mức chất lượng mà người dùng hoặc dịch vụ phụ thuộc mong đợi trong một khoảng thời gian.

Ví dụ cho API đọc khóa học (tình huống minh họa):

| Mục tiêu | Ví dụ |
| --- | --- |
| Availability | Ít nhất 99,9% requests hợp lệ thành công mỗi 30 ngày. |
| p50 | Dưới hoặc bằng 20 ms tại HTTP API. |
| p95 | Dưới hoặc bằng 75 ms tại HTTP API. |
| p99 | Dưới hoặc bằng 150 ms tại HTTP API. |
| Successful throughput | Hỗ trợ ít nhất 8.000 HTTP rps ở profile traffic đã định. |
| Redis GET p99 | Dưới hoặc bằng 8 ms tại Java Redis client trong cùng zone (giả định). |
| Recovery | Các lần failover/restart không vượt error budget/DR mục tiêu. |

Các con số là **ví dụ để thiết kế bài tập**, không phải SLO Redis mặc định. Tùy endpoint, p99 150 ms có thể là rất tốt hoặc rất kém; người phụ trách sản phẩm phải quyết định theo tác động thực tế.

### “p99 dưới 150 ms” chưa đủ là đặc tả hoàn chỉnh

Cần ghi rõ:

- Đo ở service boundary nào, từ client hay server?
- Đơn vị và thuật toán quantile.
- Tập request nào được đưa vào (successful/all/canceled)?
- Cửa sổ đánh giá: 5 phút, 1 giờ, 30 ngày?
- Tối thiểu bao nhiêu samples để xét?
- Có mức arrival rate/throughput và tỷ lệ lỗi đi kèm?
- Điều kiện cold-start/failover có nằm trong SLO không?

**Không lấy trung vị thấp để biện minh p99 vượt ngưỡng** nếu nhiều request quan trọng bị chậm; ngược lại đừng tối ưu đuôi vô hạn bằng cách làm throughput giảm dưới nhu cầu thật.

## 21. Benchmark dưới tải hỗn hợp, không chỉ GET/SET

Một nền tảng học tập có thể đồng thời:

- 70% GET hoặc HGET để lấy metadata.
- 10% MGET/Hash multi-field reads.
- 10% INCR/EXPIRE cho metrics/session.
- 5% ZADD/ZRANGE cho bảng xếp hạng.
- 5% XADD/XREADGROUP/XACK cho event queue.

Các tỷ lệ trên chỉ minh họa; **đếm từ telemetry production** nếu có trước khi thiết kế workload.

### Mẫu kịch bản

```text
Dataset:
  2,000,000 course metadata keys
  300,000 session Hashes with TTL
  20 leaderboards / Sorted Sets
  10 active Stream queues

Load:
  80% read, 20% write
  25% read vào 1% hot keys
  Random key length: 16-80 bytes
  Value size: 100 bytes - 8 KiB
  Concurrency: 10, 50, 100, 200
  Network: same zone và cross zone (hai kịch bản riêng)
```

Đo:

1. p50/p95/p99 theo **command và endpoint**.
2. Redis commands/s và successful API rps.
3. Error/timeouts và retries.
4. Hit/miss/expired/evicted keys nếu Redis là cache.
5. Heap/GC Java, Redis CPU/memory/RSS, network throughput, disk I/O.
6. Stream lag và consumer processing latency khi có worker.
7. Key distribution, slot hotness và MOVED/ASK trong Redis Cluster.

**Không trộn kết quả GET và Lua/Streams thành một percentile rồi kết luận tất cả lệnh Redis đều nhanh**. Một tổng hợp theo service có thể hữu ích cho SLO, nhưng khi chẩn đoán phải phân loại theo operation và workload.

## 22. RDB, AOF và eviction ảnh hưởng tail latency

Redis chạy workload thực còn có background work:

- **RDB BGSAVE**: fork, copy-on-write, disk I/O; có thể gây pause/CPU/RAM pressure.
- **AOF fsync**: đặc biệt với policy `always` hoặc disk chậm, write latency có thể tăng.
- **AOF rewrite**: dùng CPU, I/O, RAM/COW, ảnh hưởng p99.
- **Expiration/eviction**: xóa nhiều key/giải phóng object lớn có thể tác động độ trễ.
- **Replication/full resync**: network và snapshot load có thể ảnh hưởng ổn định.
- **Lazy free/defragmentation**: chuyển bớt công việc nền nhưng vẫn tiêu tài nguyên CPU/memory.

### Đo theo phase

| Phase | Điều cần báo |
| --- | --- |
| Bình thường, chưa snapshot/rewrite | Baseline p50/p95/p99 và throughput. |
| RDB BGSAVE | p99 spike, fork time, memory COW, disk I/O. |
| AOF fsync/rewrite | Write p99, fsync backlog/delay, CPU/disk. |
| Gần maxmemory | Eviction rate, noeviction errors, p99, hit rate. |
| Replica reconnect/full sync | Replication lag, bus/network saturation và latency. |
| Failover | Error rate, reconnect time, API business RTO và dữ liệu đã ACK bị mất. |

Một benchmark chỉ chạy trong trạng thái lý tưởng chưa đủ để chọn policy persistence/eviction. Ngược lại, khi đo p99 đang diễn ra BGSAVE phải ghi sự kiện đó để hiểu nguyên nhân, không tự xóa dữ liệu “ngoại lệ” rồi báo latency thấp.

## 23. Redis Cluster và độ trễ theo từng primary/slot

Redis Cluster phân chia keys theo 16.384 hash slots trên nhiều primary. Một key được định tuyến tới primary giữ slot đó, nên latency chịu ảnh hưởng của:

1. Client cache slot map có mới không?
2. Network đến node đích (có nằm khác zone không)?
3. Primary đó có hot keys, CPU/memory hoặc AOF pressure không?
4. Có resharding, MOVED/ASK, replica failover hoặc reconnect không?
5. Read from replica có thêm replication lag hoặc consistency tradeoff không?

Ví dụ:

```text
Primary A: GET p99 = 2 ms, 20k ops/s
Primary B: GET p99 = 80 ms, 35k ops/s (hot shard)
Primary C: GET p99 = 3 ms, 22k ops/s

Cluster-wide ops/s không nói rõ users trên shard B đang chịu p99 xấu.
```

Cần phân tích **per-node, per-command, per-key-class** và API SLO. Không kết luận cluster còn nhiều RAM nên shard nóng không thể bị nghẽn; memory, CPU và network có thể lệch nhau rõ rệt.

### MOVED và ASK

Redirect khi client chưa cập nhật topology hoặc khi resharding có thể tăng round-trip. Một client cluster-aware nên refresh slot map phù hợp; không viết retry vòng lặp vô hạn hoặc chuyển cùng một request không idempotent qua nhiều node mà thiếu kiểm soát outcome.

### Replica reads

Lấy dữ liệu từ replica có thể giảm tải primary nhưng dữ liệu có thể stale vì replication bất đồng bộ. Một p99 thấp không đủ nếu kết quả không còn đúng theo nghiệp vụ; cần đo **correctness/lag** song song với latency.

## 24. Lua, Redis Functions và lệnh nặng làm tăng p99

Một số lệnh có chi phí tăng theo số phần tử hoặc dữ liệu được xử lý, ví dụ:

- `KEYS *` trên keyspace lớn, thay vì `SCAN` có rate limit phù hợp.
- `LRANGE list 0 -1` hoặc `ZRANGE` lấy toàn bộ collection rất lớn.
- `HGETALL` với Hash lớn, trả payload rất nhiều bytes.
- Script Lua/Function chạy lâu, vòng lặp lớn hoặc gọi nhiều lệnh nội bộ.
- Một số thao tác xóa key chứa cấu trúc rất lớn nếu giải phóng đồng bộ.
- Commands/transactions có độ phức tạp theo cardinality/element size.

Redis xử lý phần lớn command execution trong luồng chính, nên một lệnh nặng có thể trì hoãn các lệnh nhẹ khác. Redis có các cơ chế background/IO threading ở các phiên bản cụ thể, nhưng **không thể suy rằng CPU nhiều core sẽ tự giải quyết lệnh Lua chạy quá lâu**.

### Cách chẩn đoán

```redis
SLOWLOG GET 20
INFO commandstats
LATENCY LATEST
LATENCY HISTOGRAM
```

Khi nhìn thấy một spike p99, tương quan timestamp với slowlog, CPU, disk I/O, GC, network và deploy mới. **Không tự chạy `KEYS *` trên production để xem lượng key**; dùng telemetry/SCAN được giới hạn, hoặc đo trong lab.

### Tối ưu theo cách sử dụng

- Giới hạn range, batch và reply size.
- Tách các công việc scan toàn bộ lớn thành các bước có kiểm soát.
- Dùng đúng data structure thay vì encode mọi thứ vào String rồi deserialize trong Java.
- Kiểm tra key/slot distribution và hot keys.
- Với script/function, xác định complexity, worst-case và timeout policy trước khi triển khai.

## 25. Một quy trình điều tra khi p99 tăng đột biến

Giả sử API tăng p99 từ 80 ms lên 900 ms nhưng p50 không đổi.

### Bước 1 — Xác định metric và phạm vi

- p99 của API hay Redis client?
- Một endpoint hay nhiều endpoint?
- Bao nhiêu samples trong cửa sổ, error rate/timeout bao nhiêu?
- Có thay đổi traffic, deploy, GC hoặc failover không?

### Bước 2 — Phân rã thời gian

```text
HTTP latency
   |-- Java filter/auth/serialization
   |-- connection pool wait
   |-- Redis client RTT
   |-- DB/other service latency
   |-- retries/backoff
```

Dùng distributed tracing/metrics đủ độ phân giải, không dựa trên một request may mắn.

### Bước 3 — Đối chiếu Redis và OS

```redis
INFO commandstats
INFO stats
INFO clients
INFO memory
INFO persistence
INFO replication
LATENCY LATEST
LATENCY HISTOGRAM
SLOWLOG GET 10
```

Tìm dấu hiệu fork, AOF rewrite, replication lag, eviction/noeviction errors, client buffers, blocked operations hoặc slow commands. Với Redis Cluster, so sánh từng primary.

### Bước 4 — Phân biệt server chậm với client/network chậm

- Server execution p99 nhỏ nhưng Java RTT p99 lớn: xem network, pool wait, GC và scheduling.
- Slowlog có lệnh lớn tương quan spike: tối ưu lệnh/command complexity.
- RTT tăng cùng packet loss hoặc cross-zone route: điều tra hạ tầng network.
- Pool wait tăng khi throughput cao: đánh giá pool sizing, inflight và client call patterns.

### Bước 5 — Kiểm chứng bằng benchmark có đối chứng

Tái tạo tải đại diện trên staging với version và dữ liệu phù hợp. Thay đổi từng yếu tố: batch/pipeline, key size, data structure, AOF policy, concurrency, locality. So sánh cả p95/p99, successful throughput, errors và CPU/memory, không chỉ mean.

### Bước 6 — Xác nhận không đổi tính đúng

Nếu tối ưu bằng replica read hoặc cache TTL dài, cần đánh giá staleness/consistency. Nếu tối ưu bằng bỏ ACK hay tăng timeout, có thể chỉ **che lỗi** hoặc gây trùng dữ liệu. Không đánh đổi correctness để có p99 đẹp trên dashboard.

## 26. Dashboard tối thiểu cho Redis + Java

| Dashboard panel | Những gì nên có |
| --- | --- |
| API latency | p50/p95/p99 theo endpoint và instance, sample counts. |
| Redis client latency | p50/p95/p99 theo command, instance, primary/slot class. |
| Throughput | Successful API rps, Redis commands/s, batch/pipe sizes. |
| Errors | Timeout, connection errors, redirects/reconnect, OOM errors, retry count. |
| Queuing | Pool wait histogram, inflight requests, pending requests/batch queue. |
| Redis CPU | Command processing pressure, event loop utilization theo metrics hỗ trợ. |
| Memory | used_memory, RSS, maxmemory, eviction/expired keys. |
| Persistence | BGSAVE/rewrite, AOF fsync delays, fork/COW memory. |
| Replication | Replica lag, link state, full resync. |
| Cluster | Slot coverage, per-node command load, MOVED/ASK/failovers. |
| JVM | GC pause duration, heap allocation, thread pool backlog. |
| Cache | Local/Redis cache hit rate, miss latency, key invalidation rate. |

**Hai thứ bắt buộc đi cùng percentile:** **sample count** và **error rate**. Một p99 rất thấp trên 5 mẫu không đáng tin như p99 trên 500.000 mẫu; một p99 thấp khi 5% request timeout cũng không chứng minh đáp ứng SLO.

### Gợi ý alert

- Error rate vượt error budget trong cửa sổ ngắn/lâu.
- p99 API/Redis client vượt ngưỡng và có đủ samples.
- Pool wait p95 tăng hoặc pending requests tăng dài hạn.
- Redis successful throughput không theo kịp offered load.
- Reconnect, moved/ask, replica lag, fsync delay, memory/eviction spike.

Không cảnh báo p99 ở mọi key với sample count quá thấp; dùng grouping theo endpoint/command và các ngưỡng tin cậy để tránh alert fatigue.

## 27. Báo cáo benchmark có thể tái lập

Một báo cáo chuẩn nên chứa:

```text
Run ID: redis-perf-lab-20261129-01
Redis version: 7.x/8.x (ghi đúng bản thực tế)
Java/Jedis/Lettuce version: ...
Topology: standalone | Sentinel | Cluster (...)
Hardware: CPU, RAM, disk, network
Payload/key schema: ...
Dataset/cardinality/TTL: ...
Load model: closed-loop c=50 hoặc fixed-rate=.../s
Read/write ratio: ...
Warm-up: ...
Measurement interval: ...
Timeout/retries: ...
Success/error/timeouts: ...
Throughput: ...
Latency p50/p95/p99/max (unit, algorithm, scope): ...
CPU/memory/network/GC/pool wait: ...
Persistence/failover events: ...
Result vs SLO: PASS | FAIL | INCONCLUSIVE
```

Phân loại **INCONCLUSIVE** khi load generator thiếu CPU, thiếu samples hoặc có nhiễu ngoài kiểm soát. Không cố báo PASS khi không thể tạo đúng offered load.

### Một ví dụ bảng **giả định**

| Concurrency | Successful GET/s | p50 | p95 | p99 | Error |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 8.000 | 0,9 ms | 1,5 ms | 2,5 ms | 0% |
| 50 | 35.000 | 1,1 ms | 2,4 ms | 5,0 ms | 0% |
| 100 | 55.000 | 1,5 ms | 5,5 ms | 18,0 ms | 0,1% |
| 200 | 58.000 | 3,2 ms | 22,0 ms | 110,0 ms | 2,0% |

Ví dụ trên cho thấy tăng concurrency từ 100 lên 200 cải thiện throughput ít nhưng p99/error rate xấu đi rất nhiều. **Đây là dữ liệu giả định**, không phải benchmark chính thức của Redis hay số đo thực trong workspace.

Nếu SLO yêu cầu p99 ≤ 20 ms và error rate ≤ 0,5%, mức concurrency 200 không đạt, mặc dù có ops/s lớn nhất. Sizing còn cần headroom với workload burst và các phase persistence.

## 28. Bài thực hành có kiểm chứng

**Chỉ chạy trên Redis lab/staging được cho phép.** Không tạo lượng request lớn, chạy `redis-benchmark` hoặc bật `MONITOR` trên production/shared Redis nếu chưa có runbook rõ ràng. Những bài sau dùng key prefix `lab:performance:` và có thể cần môi trường cách ly.

### Bài A — Tính percentile bằng tay

Một tập gồm 1.000 request giống bảng mục 3. Hãy:

1. Tính tổng và mean.
2. Tính p50/p95/p99/p99.9 theo nearest-rank.
3. Giải thích tại sao maximum = 500 ms không làm p99 bằng 500 ms.
4. Nếu thêm 100 request timeout sau 2 giây và chỉ giữ 1.000 request thành công, báo cáo cần những chỉ số nào nữa?

**Kết quả định hướng:** mean 3,2 ms; p50=1 ms; p95=3 ms; p99=10 ms; p99.9=50 ms; 100 timeouts phải được đưa vào attempted/error rate.

### Bài B — So sánh concurrency

Trên Redis lab, chạy:

```bash
redis-benchmark -t get -n 100000 -c 1 -q
redis-benchmark -t get -n 100000 -c 10 -q
redis-benchmark -t get -n 100000 -c 50 -q
redis-benchmark -t get -n 100000 -c 100 -q
```

Ghi successful throughput, CPU, error rate và độ trễ chi tiết bằng chế độ output phù hợp. Giải thích tại sao tốc độ không tăng tuyến tính khi c tăng.

### Bài C — Pipeline tăng throughput đến đâu?

```bash
redis-benchmark -t get -n 100000 -c 50 -P 1
redis-benchmark -t get -n 100000 -c 50 -P 16
```

Đo trong cùng điều kiện, so sánh throughput/p95/p99. Giải thích vì sao tăng pipeline depth có thể tăng output buffer và vì sao một lệnh GET vẫn cần server xử lý.

### Bài D — Phân biệt server với network

1. Chạy `redis-cli --latency` từ một host gần Redis (lab).
2. Chạy `redis-cli --intrinsic-latency 30` trên host đó.
3. Đọc `INFO commandstats`, `LATENCY HISTOGRAM GET` và `SLOWLOG GET 10` từ Redis.
4. Giải thích vì sao bốn số đo có thể khác nhau mà không mâu thuẫn.

### Bài E — Java Jedis end-to-end

Chạy lớp `RedisLatencyBenchmark` ở mục 18 với Redis localhost; sau đó thử từ một VM ở cùng zone, và một mạng RTT khác (chỉ nếu được phép).

- So sánh p50/p95/p99, successful GET/s và error rate.
- Giải thích vì sao kết quả một connection không đại diện throughput 50 concurrent clients.
- Thêm 10 key lớn và nhiều `GET` ngẫu nhiên rồi đo lại.
- Phân biệt thời gian Java decode với server command execution nếu có telemetry.

### Bài F — Thiết kế SLO

Một API cần ít nhất 5.000 rps, p99 dưới 80 ms và error rate không quá 0,1% trong một khoảng đo đã định. Benchmark có hai cấu hình:

| Cấu hình | Throughput | p99 | Error |
| --- | ---: | ---: | ---: |
| X | 8.000 rps | 120 ms | 0,01% |
| Y | 6.000 rps | 65 ms | 0,05% |

Cấu hình nào đạt **đồng thời** ba yêu cầu? **Y** đạt theo các số liệu này. Thảo luận thêm vì sao cần thời gian đo, sample count, headroom và kịch bản failover trước khi quyết định production.

### Bài G — Chống coordinated omission

Một generator gửi request kế tiếp chỉ sau reply và gặp pause 500 ms. Hãy vẽ timeline closed-loop. Sau đó thiết kế một fixed-rate generator mong muốn 1.000 rps, có bounded queue, báo số scheduled/accepted/rejected/completed/timeouts.

**Câu hỏi:** tại sao chỉ ghi nhận 1 latency = 500 ms trong thời gian pause có thể đánh giá thấp tổng số request người dùng bị ảnh hưởng?

### Bài H — Cluster hot primary

Một Cluster ba primary có load:

```text
Primary A: 20k ops/s, p99=3ms
Primary B: 55k ops/s, p99=80ms
Primary C: 18k ops/s, p99=4ms
```

1. Tại sao tổng Cluster throughput không đại diện trải nghiệm user trên B?
2. Cần kiểm tra hash tag, hot keys, slot distribution và network như thế nào?
3. Đề xuất benchmark trước/sau reshard và giải thích vì sao chuyển slot có MOVED/ASK.
4. Đảm bảo không làm mất tính nguyên tử của các multi-key workflow phải cùng slot.

## 29. Câu hỏi tự kiểm tra

1. Vì sao average latency không đủ đánh giá một API có SLA nghiêm ngặt?
2. p95, p99 và maximum khác nhau ở điểm nào?
3. Với nearest-rank, p99 của 100 quan sát là giá trị ở vị trí nào?
4. Median truyền thống của N chẵn có thể khác p50 nearest-rank ra sao?
5. Vì sao p99 trên 50 samples dễ dao động?
6. Commands/s và API requests/s có luôn bằng nhau không?
7. Successful throughput khác offered load như thế nào?
8. 50 concurrent clients có tương đương arrival rate 50.000 rps không?
9. Trong điều kiện nào Little's Law có ý nghĩa?
10. Vì sao không suy p99 từ average/throughput bằng Little's Law?
11. Redis command execution latency khác Java client RTT ra sao?
12. `INFO commandstats usec_per_call` có phải p99 không?
13. `LATENCY HISTOGRAM` đo phía Redis hay ở Java caller?
14. Vì sao SLOWLOG không phát hiện mọi nguyên nhân p99 API cao?
15. `redis-cli --intrinsic-latency` đo host nào?
16. Vì sao pipeline tăng throughput mà có thể làm buffer pressure tăng?
17. Vì sao warm-up cần được tách khỏi steady-state measurements?
18. Closed-loop có thể tạo coordinated omission như thế nào?
19. Vì sao một request timeout phải được báo trong error rate?
20. Retry có thể làm p99 API tăng ngay cả khi retry attempt cuối nhanh không?
21. Tại sao không trung bình p99 của 20 JVM để tính global p99?
22. Làm sao gộp histogram buckets đúng cách?
23. p99 của một cache hit/miss workload có thể thay đổi do composition như thế nào?
24. Khi Redis làm BGSAVE/AOF rewrite, cần đo các chỉ số nào cùng p99?
25. Trong Cluster, vì sao cần quan sát latency theo primary?
26. Khi nào replica read có thể giảm latency nhưng làm sai kết quả nghiệp vụ?
27. Một benchmark Redis chỉ có GET nil có đại diện GET Hash lớn không?
28. Vì sao benchmark có peak ops/s cao nhưng 2% timeouts có thể không đạt SLO?
29. Muốn phân biệt network với server slowness, dùng các nhóm công cụ nào?
30. Một báo cáo hiệu năng cần thông tin gì để người khác tái lập?

## 30. Kết luận

**Đo hiệu năng Redis có ý nghĩa khi cùng nhìn cả phân phối độ trễ và khả năng xử lý tải.** Trung vị/p50 mô tả request điển hình; p95/p99 mô tả đuôi chậm; throughput mô tả lượng công việc thành công trong một giây. Các chỉ số phải được ghi rõ **đơn vị, tập mẫu, thuật toán percentile, cửa sổ thời gian, error rate và offered load**.

Dùng `redis-benchmark` để có baseline theo số client và pipeline depth, `redis-cli --latency` để quan sát RTT, `--intrinsic-latency` để kiểm tra pause của hệ điều hành, `INFO commandstats`/`SLOWLOG` và `LATENCY HISTOGRAM` để nghiên cứu thời gian xử lý ở Redis. Với Java Jedis/Lettuce, đo **client-observed latency** bằng timer phù hợp và phân biệt thêm pool wait, network, GC và API response.

Benchmark phải có **warm-up, dataset thực tế, nhiều mức tải và thử nghiệm dưới persistence/eviction/failover**. Tránh coordinated omission, không bỏ qua timeout, không lấy trung bình các p99 từ nhiều JVM. Chọn cấu hình Redis theo **p99 và error rate tại throughput cần phục vụ**, có headroom và giữ nguyên tính đúng đắn của dữ liệu — không chạy theo con số ops/s cao nhất bằng mọi giá.

### Tài liệu tham khảo

- Redis Docs — [Redis latency monitoring](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/): latency monitor, `LATENCY` và chẩn đoán.
- Redis Docs — [Redis latency diagnosis](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/): nguyên nhân latency server, network và operating system.
- Redis Docs — [Benchmark Redis](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/benchmarks/): cấu hình workload, pipeline và concurrency.
- Redis command reference — [LATENCY HISTOGRAM](https://redis.io/docs/latest/commands/latency-histogram/), [INFO](https://redis.io/docs/latest/commands/info/), [SLOWLOG](https://redis.io/docs/latest/commands/slowlog/).
- Redis command reference — [LATENCY LATEST](https://redis.io/docs/latest/commands/latency-latest/), [LATENCY DOCTOR](https://redis.io/docs/latest/commands/latency-doctor/).
- Redis Docs — [Pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/), [Client-side caching](https://redis.io/docs/latest/develop/reference/client-side-caching/).

