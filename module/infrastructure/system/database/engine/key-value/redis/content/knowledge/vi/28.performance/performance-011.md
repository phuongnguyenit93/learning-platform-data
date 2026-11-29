# Đo lại sau thay đổi và tránh tối ưu theo chỉ số đơn lẻ trong Redis

## 1. Vì sao một tối ưu “nhanh hơn” có thể làm hệ thống tệ hơn?

Redis thường nằm trên đường xử lý nóng của ứng dụng Java: đọc cache bài học, cập nhật session, đếm lượt xem, xếp hạng bằng Sorted Set, xử lý Redis Streams và phục vụ nhiều tenant. Các thay đổi có vẻ hợp lý như tăng pipeline depth, gom nhiều key thành Hash, bật client-side cache hoặc thay chính sách persistence đều có thể làm một chỉ số tốt lên nhưng kéo theo hậu quả ở chỉ số khác.

Ba tình huống minh họa:

- Tăng pipeline từ 1 lên 32 lệnh/batch làm **commands/s tăng 60%**, nhưng p99 end-to-end và output buffers phình lên; ứng dụng tương tác thời gian thực có thể chậm hơn.
- Gộp các field thành Hash làm **used_memory giảm 25%**, nhưng key trở nên nóng, TTL theo từng thực thể khó quản lý và p99 của thao tác đọc lớn tăng.
- Chuyển AOF từ `everysec` sang `no` giúp write latency giảm, nhưng có thể làm **cửa sổ mất dữ liệu sau sự cố** lớn hơn mức nghiệp vụ chấp nhận.

Do đó, một thay đổi chỉ đáng gọi là cải thiện khi **đạt mục tiêu được định nghĩa trước, không vi phạm những ràng buộc quan trọng khác và kết quả được xác minh bằng đo lường trước–sau**.

> Quy tắc trọng tâm: không tối ưu mỗi p99, throughput, RAM hay CPU một cách cô lập. Phải đo một **tập chỉ số cân bằng** và xác nhận **tính đúng đắn, an toàn dữ liệu và khả năng phục hồi**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Xây baseline và bộ dữ liệu đo đủ khả năng tái lập trước khi sửa Redis/Java.
2. Chọn các thước đo latency p50/p95/p99, successful throughput, error rate, memory, CPU, I/O, độ trễ replication và tính đúng đắn.
3. Tổ chức thử nghiệm thay một biến, kiểm soát warm-up, thời lượng, workload, noise và thiên lệch chọn mẫu.
4. So sánh hai cấu hình bằng độ chênh tuyệt đối, tỷ lệ thay đổi và ràng buộc SLO.
5. Phát hiện khi cải thiện một chỉ số che giấu timeout, inconsistency, queue backlog hoặc rủi ro RPO/RTO.
6. Đo lại trên Redis CLI, `redis-benchmark` và Java Jedis; quyết định triển khai, canary, rollback dựa trên bằng chứng.
7. Trình bày kết luận khách quan, phân biệt `PASS`, `FAIL` và `INCONCLUSIVE`.

## 2. Bắt đầu bằng mục tiêu nghiệp vụ, không phải một con số benchmark

Hãy coi một Redis deployment phục vụ ba loại lưu lượng: API đọc khóa học, API cập nhật session và Stream xử lý tác vụ email. Mỗi chức năng có ưu tiên khác nhau:

| Chức năng | Mục tiêu quan trọng | Chỉ số phụ phải giữ |
| --- | --- | --- |
| Cache metadata bài học | API p99 và hit rate | Database load, RAM, staleness |
| Session đăng nhập | Độ trễ ghi/đọc và tính nhất quán | TTL đúng, error rate, rủi ro mất session |
| Bảng xếp hạng ZSET | Truy vấn top-N nhanh | Tính đúng điểm/xếp hạng, số key, CPU |
| Stream tác vụ email | Throughput công việc hoàn tất | Pending lag, duplicate, ACK/retry, memory/retention |
| Rate limiting | Deadline và tính chính xác quota | Khả năng failover, atomicity, unknown writes |

Một SLO mẫu cho API đọc (chỉ để minh họa) có thể là: **ít nhất 8.000 request/s thành công**, **p99 HTTP không vượt 120 ms**, **tỷ lệ lỗi không vượt 0,1%** ở workload quy định. Một thay đổi nâng Redis GET throughput nhưng khiến API p99 tăng trên 120 ms **không đạt SLO**, ngay cả khi biểu đồ Redis commands/s rất đẹp.

**Mục tiêu cải thiện** khác **ràng buộc không được vi phạm**. Ví dụ mục tiêu là giảm RAM Redis 15%; ràng buộc là tỷ lệ lỗi không tăng, p99 không quá 25 ms, TTL/tenant isolation giữ đúng và Streams không mất job. Cần công bố cả hai trước khi thử để tránh chọn lại tiêu chí sau khi thấy kết quả.

## 3. Lập bộ chỉ số cân bằng

| Nhóm | Chỉ số nên đo | Câu hỏi được trả lời |
| --- | --- | --- |
| Latency ở client | p50, p95, p99, max, sample count | Người gọi Java chịu độ trễ ra sao? |
| Latency phía Redis | Command execution histogram, slowlog | Lệnh nào làm server bận/chặn? |
| Throughput | Successful Redis ops/s, HTTP rps, processed jobs/s | Hệ thống xử lý được bao nhiêu **công việc đúng**? |
| Availability | Attempts, successes, timeouts, error rate, retry count | Tốc độ cao có đổi bằng thất bại không? |
| Client pressure | Pool wait, in-flight commands, pipeline queues, JVM GC | Bottleneck nằm ở Java hay Redis? |
| Redis CPU | CPU user/sys, command rates, event loop pressure | Có đang bão hòa CPU? |
| Bộ nhớ | used_memory, RSS, buffers, fragmentation, eviction | Có vượt RAM hoặc maxmemory không? |
| Network/disk | RTT, bytes/s, retransmits, AOF fsync, I/O latency | Hạ tầng đang giới hạn ở đâu? |
| Replication/Cluster | Replica lag, reconnect, MOVED/ASK, slot load | HA/Cluster có ổn định không? |
| Queue/Streams | Pending count/age, end-to-end job time, DLQ | Có tồn đọng hoặc xử lý trùng? |
| Correctness | Checksum, TTL, stale reads, operationId, đối soát | Kết quả còn đúng không? |
| Khả năng phục hồi | Observed RPO/RTO, restore test | Thay đổi có làm rủi ro dữ liệu tăng không? |
| Chi phí | vCPU/RAM/disk/network và vận hành | Có tiết kiệm tài nguyên ròng không? |

**Không cộng các số đo chồng lấn:** `used_memory` đã bao gồm nhiều cấu trúc và buffers Redis hạch toán. Để lập capacity, nhìn RSS/OS/container cùng các breakdown tương ứng, không cộng tất cả thành phần từ `MEMORY STATS` như những khoản độc lập.

### Chọn “north-star metric” không có nghĩa bỏ guardrails

Một thử nghiệm có thể lấy “thời gian xử lý xong job” làm chỉ số ưu tiên, nhưng vẫn phải có guardrails về error rate, data loss, duplicate effect và RAM. Không có metric nào tự đại diện cho mọi chiều chất lượng hệ thống.

## 4. Phân biệt “đo Redis” với “đo ứng dụng sử dụng Redis”

Một lệnh đi qua nhiều lớp:

```text
HTTP request
  |
  v
Java thread / event loop
  |
  +-- mượn connection pool
  +-- encode command/serialize
  +-- gửi request qua network/TLS
  |
  v
Redis server: queue / execute command / build reply
  |
  v
network -> Java deserialize/callback
  |
  +-- business logic / SQL / HTTP call khác
  v
HTTP response
```

Các phép đo có phạm vi khác nhau:

- **Redis execution time:** mức xử lý trong server, ví dụ từ `INFO commandstats` hoặc `LATENCY HISTOGRAM` theo version.
- **Client round-trip time:** thời gian từ lời gọi Java đến khi có reply, phụ thuộc network, client, queue và server.
- **End-to-end API time:** bao gồm logic ứng dụng và những dependency khác.
- **Queue latency:** từ lúc task được enqueue tới lúc worker hoàn tất side effect, khác thời gian `XREADGROUP` nhận một entry.

Một cải tiến giảm Redis execution từ 200 µs xuống 100 µs có thể **không làm API p99 giảm đáng kể** nếu phần lớn thời gian là network/SQL/Java GC. Ngược lại, giảm pool wait có thể cải thiện API dù Redis server execution không thay đổi.

**Khi báo “p99 giảm”, phải ghi p99 của đoạn nào và tính trên những request nào.**

## 5. Baseline: chụp lại hiện trạng trước khi thay đổi

Nếu không có baseline, ta không thể chứng minh sự thay đổi đã tạo cải thiện hay suy giảm.

### Hồ sơ baseline tối thiểu

```text
Run ID             : redis-opt-2026-11-29-baseline
Git commit / config: <commit-and-config-id>
Redis version      : <observed-version>
Topology           : standalone / Sentinel / Cluster
Java client/version: <observed-client-and-version>
Load generator     : <tool-version-and-host>
Dataset            : key cardinality, types, TTL, value sizes, hit ratio
Workload           : read/write ratio, arrival model, concurrency, key hotness
Warm-up            : <duration>
Measurement window : <duration>
Persistence        : RDB/AOF policy and snapshot/rewrite phase
Timeout/retries    : <configured-values>
Metrics            : p50/p95/p99, throughput, errors, CPU, RSS, network
Business guardrails: TTL correctness, job backlog, RPO/RTO as relevant
```

Các placeholder phải được thay bằng thông tin **đo hoặc đọc được thực sự** của môi trường. Không suy phiên bản Redis từ đường dẫn, cũng không lấy số của một máy kiểm thử để gọi là SLO production.

### Lệnh quan sát trong Redis được cấp quyền

```redis
INFO server
INFO stats
INFO commandstats
INFO clients
INFO memory
INFO persistence
INFO replication
SLOWLOG LEN
LATENCY LATEST
```

Trong Redis Cluster, những lệnh `INFO` trả trạng thái **node được hỏi**, không phải tự tổng hợp mọi primary. Cần đo per-node và tổng hợp đúng loại chỉ số.

**Không sửa config hoặc tạo tải bằng những lệnh chỉ đọc.** Khi chạy benchmark, phải dùng instance/staging được phép vì nhiều chế độ của `redis-benchmark` có thể ghi dữ liệu.

## 6. Mô tả workload thật trước khi viết benchmark

Nếu một hệ thống phần lớn dùng `HGET` trên Hash lớn và `XREADGROUP`, một benchmark 100% `GET` key trống không đại diện.

Một profile workload đầy đủ nên có:

1. Tỷ lệ `GET`, `SET`, `HGET`, `HSET`, `ZADD`, `ZRANGE`, `XADD`, `XREADGROUP`... từ telemetry.
2. Phân phối key và tenant: uniform hay tập trung vào hot keys (Zipf-like).
3. Kích thước key/value và tỷ lệ hit/miss, không chỉ số lượng key.
4. TTL, expiration rate, maxmemory/eviction pressure.
5. Request batch size, pipeline depth, multi-key, cluster slot locality.
6. Số connections, pools, threads, pending commands và network RTT/TLS.
7. Concurrency hoặc arrival rate, burst profile, thời gian chạy.
8. Workload nền: replication, persistence, background jobs, Java GC.

```text
Ví dụ minh họa — Ứng dụng học tập:
  65% GET/HGET course metadata
  15% SET/HSET/EXPIRE session
  10% ZADD/ZRANGE leaderboard
  10% XADD/XREADGROUP/XACK events
  Value size: 100 B - 8 KiB
  Key cardinality: 2 triệu
  30% read tới 1% hot keys
  Redis Cluster: 3 primary, 3 replicas
```

Đây chỉ là profile giả định dùng để hướng dẫn thiết kế. Khi có dữ liệu quan sát thực tế, **dùng phân phối thực tế hoặc mô tả rõ độ lệch**.

### Đừng thay workload giữa baseline và candidate

Không so “trước” với 100.000 keys và 10 users với “sau” có 1 triệu keys và 100 users rồi quy toàn bộ khác biệt cho một dòng config. Nếu muốn kiểm tra khả năng scale theo dataset/concurrency, đặt những mức này thành **các cặp thử nghiệm được định nghĩa trước**.

## 7. Thiết kế thực nghiệm có biến kiểm soát

Hình thức đơn giản:

```text
Baseline A: config/code đang dùng
Candidate B: chỉ có thay đổi được đề xuất

Cả hai:
  cùng dataset và key distribution
  cùng hardware/network
  cùng offered load và client configuration
  cùng warm-up, measurement duration
  cùng persistence / snapshot phase
  cùng timeout/retry policy
  cùng metrics và phương pháp tổng hợp
```

**Đổi một biến tại một thời điểm** hữu ích để hiểu quan hệ nhân quả. Nếu thay đồng thời pipelining, Hash schema, TLS và Redis version, kết quả có thể tốt hơn nhưng khó xác định yếu tố nào gây ra; khi buộc phải đổi theo gói, xem đó là **một treatment package** và mô tả không thể quy công cho từng biến.

### A/B, A/A và cặp đối chứng

- **A/A:** chạy hai thử nghiệm cùng cấu hình để ước lượng nhiễu nền và kiểm tra load generator.
- **A/B:** so baseline với candidate dưới điều kiện tương đương.
- **Paired runs:** chạy A và B nhiều lần ở điều kiện gần nhau, tốt nhất luân phiên/randomize thứ tự để giảm thiên lệch theo thời điểm.
- **Canary:** triển khai trên phần nhỏ lưu lượng thật với metrics/guardrails, sau khi đã qua lab benchmark.

Nếu chỉ có một máy shared đang chạy nhiều workload không kiểm soát, kết luận cần ghi **INCONCLUSIVE** khi nhiễu đủ lớn; không biến một quan sát bất thường thành chứng cứ chắc chắn.

## 8. Warm-up, steady state, cold start: cần đo theo đúng mục đích

### Trước khi đo

- Nạp keyspace và các cấu trúc dữ liệu đại diện.
- Warm connection pools, TLS session nếu phù hợp và Java JIT.
- Cho Redis allocator, dictionary và caches đạt trạng thái tương đối ổn định.
- Xác định lúc RDB `BGSAVE` hoặc AOF rewrite có thể xảy ra.
- Đồng bộ thời gian/đơn vị đo giữa load generator và monitoring.

Một kế hoạch ví dụ:

```text
Preload dataset    -> 2 phút
Warm-up            -> 3 phút (không tính vào steady-state report)
Steady-state       -> 10 phút
Controlled burst   -> 2 phút
Recovery/observation -> riêng theo kịch bản
```

**Đây không phải thời lượng chuẩn chung.** Nếu AOF rewrite diễn ra sau 20 phút, một bài test 10 phút sẽ chưa đo được tác động rewrite. Hãy chọn cửa sổ đủ bắt gặp hành vi quan trọng, đồng thời đo riêng lúc cold start và failover khi người dùng thực sự trải nghiệm chúng.

### Tránh “làm đẹp” bằng loại ngoại lệ

Không tự xóa hết các spike vì cho rằng chúng “do GC” hoặc “do snapshot”. GC và snapshot có thể là **trạng thái production thực tế**. Nếu tách phase để phân tích, báo cả kết quả tổng và kết quả từng phase với lý do tách.

## 9. p50, p95, p99 sau thay đổi: so đúng phân phối

Percentile không phải trung bình. Với N latency observations được sắp tăng:

```text
nearest-rank p-th percentile:
  rank = ceil(N × p / 100)
  value = sorted[rank - 1]
```

Ví dụ trước/sau giả định ở cùng workload:

| Metric Java GET latency | Baseline A | Candidate B |
| --- | ---: | ---: |
| p50 | 1,2 ms | 1,0 ms |
| p95 | 4,0 ms | 5,0 ms |
| p99 | 12,0 ms | 22,0 ms |
| Max | 300 ms | 500 ms |

Từ bảng này, **p50 giảm 16,7%**, nhưng **p95 tăng 25%** và **p99 tăng 83,3%**. Nếu yêu cầu p99 ≤ 15 ms, candidate **không đạt**, dù median tốt hơn.

### Percentiles không cộng/trung bình trực tiếp

Không tính p99 toàn hệ thống bằng trung bình p99 của từng Java instance, cũng không lấy trung bình p99 qua nhiều phút. Để có p99 gộp:

- Gộp raw samples rồi tính lại; hoặc
- Gộp histogram bucket counts có cùng định nghĩa/ranh giới và tính quantile từ phân phối tổng.

Kèm sample count, unit, histogram resolution và cửa sổ thời gian. Khi số mẫu ít, p99 rất nhạy với một vài điểm.

### So sánh có ý nghĩa hơn: khoảng dao động

Một lần p99 A=12 ms và B=11 ms chưa chắc là cải thiện. Chạy lặp/paired runs, xem độ biến thiên và confidence intervals khi phù hợp. Nếu khoảng bất định lớn hơn lợi ích mong đợi, chưa đủ bằng chứng để kết luận.

## 10. Đừng để timeout biến mất khỏi bảng p99

Một trường hợp sai phổ biến:

```text
Baseline A:
  Attempted: 100,000
  Succeeded: 99,950
  Timed out/failed: 50
  p99 successful: 10 ms

Candidate B:
  Attempted: 100,000
  Succeeded: 98,000
  Timed out/failed: 2,000
  p99 successful: 8 ms
```

Candidate B có p99 trong **tập thành công** thấp hơn, nhưng error rate tăng từ **0,05%** lên **2%**. Không được gọi B “nhanh hơn toàn diện” hoặc “đạt SLO” chỉ dựa trên p99 thành công.

Báo ít nhất: `attempted`, `completed`, `successful`, `timeouts`, `errorRate`, `successfulThroughput` và cách tính latency. Với retries, **user-perceived latency** phải tính thời gian của các attempts/backoff liên quan, không chỉ attempt cuối thành công.

### Coordinated omission

Closed-loop load generator gửi request tiếp theo khi request trước đã trả lời; khi Redis pause 500 ms, generator ngừng gửi thêm, có thể **bỏ sót những arrivals đáng lẽ xảy ra**. Open-loop/fixed-rate test với số lượng scheduled/accepted/rejected phù hợp giúp phát hiện tail latency dưới offered load. Không dùng một con số p99 từ closed-loop để chứng minh đáp ứng fixed arrival rate nếu chưa xem sai lệch này.

## 11. Throughput và latency phải được đo cùng mức tải

Throughput nên được định nghĩa rõ:

```text
successful throughput = số công việc thành công / elapsed time
offered load           = số công việc dự kiến/gửi vào / elapsed time
```

Ví dụ một pipeline giúp đạt 60.000 commands/s, nhưng API chỉ cần 15.000 commands/s với p99 nghiêm ngặt. Nếu tại 15.000 commands/s candidate có p99 cao hơn baseline, **peak throughput tăng chưa chắc có giá trị** cho ứng dụng.

Một đường cong tải cần các điểm:

| Offered load | p99 baseline | p99 candidate | Success rate candidate |
| ---: | ---: | ---: | ---: |
| 5.000 ops/s | 3 ms | 3 ms | 100% |
| 15.000 ops/s | 7 ms | 5 ms | 100% |
| 30.000 ops/s | 15 ms | 12 ms | 99,99% |
| 50.000 ops/s | 50 ms | 120 ms | 98% |

Ở 15.000 ops/s candidate có thể tốt hơn; tại 50.000 ops/s candidate xấu hơn, đặc biệt nếu errors tăng. **Một “winner” phụ thuộc mục tiêu tải**, không phải một danh hiệu tuyệt đối.

### Concurrency không phải fixed arrival rate

`redis-benchmark -c 50` dùng 50 concurrent connections trong bài test, không mặc định tạo đúng 50.000 requests/s. Khi hệ thống chậm, throughput của closed-loop test có thể giảm vì client chờ reply. Để kiểm tra SLO tại rate cố định, phải dùng workload generator có mô hình arrival phù hợp và report backlog/rejections.

## 12. Bộ nhớ, CPU, disk, network: chi phí ẩn của tối ưu

Chọn một cấu hình chỉ bởi p99 cũng có thể sai nếu RAM/RSS tăng vượt giới hạn container hoặc disk IOPS bão hòa sau đó.

| Thay đổi | Lợi ích có thể thấy | Mặt trái cần đo |
| --- | --- | --- |
| Pipelining sâu | Commands/s tăng, network RTT được amortize | Pending requests, reply buffers và p99 |
| Gom key vào Hash | Giảm key count và metadata RAM | Hash lớn/hot key, TTL khác nhau, CPU encoding |
| Client-side caching | Giảm Redis GET calls, API median | Memory JVM, stale data, invalidation/reconnect |
| AOF `appendfsync always` | Giảm write loss window ở một số kịch bản | Write latency p99, disk fsync, throughput |
| RDB snapshot dày hơn | Backup point gần hơn | Fork/COW RAM peak, disk I/O, latency |
| Read from replica | Giảm tải primary | Stale reads, consistency và độ trễ replication |
| Tăng maxmemory | Ít eviction hơn ở một ngưỡng | RSS/COW có thể vượt container RAM |
| Lua/Function gom thao tác | Giảm round-trips, xử lý nguyên tử trong phạm vi cho phép | Command execution blocking, CPU, worst-case script time |

### Chỉ số Redis hữu ích để đối chiếu

```redis
INFO commandstats
INFO stats
INFO memory
INFO clients
INFO replication
INFO persistence
LATENCY LATEST
LATENCY HISTOGRAM
SLOWLOG GET 20
```

- `INFO commandstats` có calls và execution time trung bình, **không phải p99 Java**.
- `LATENCY HISTOGRAM` ở phiên bản hỗ trợ phản ánh histogram execution phía server, không bao gồm mọi network/client wait.
- `used_memory_rss` là RSS của Redis process, **không phải tổng RAM của host/container**.
- `INFO persistence` cho bối cảnh BGSAVE/AOF rewrite/fsync và tác động tới đuôi latency.
- `INFO replication` giúp thấy replica lag hoặc full sync có thể xuất hiện khi đổi policy.

## 13. Tính đúng đắn là guardrail, không phải một mục tiêu tùy chọn

Một tối ưu mất correctness không được chấp nhận chỉ vì throughput cao:

- Gộp String keys thành Hash nhưng làm đổi TTL mong đợi của từng mục.
- Bật replica reads để giảm p99 nhưng trả thông tin phân quyền đã bị thu hồi.
- Tăng cache TTL để tăng hit rate nhưng phục vụ bài học đã sửa nhiều giờ trước.
- Dùng `allkeys-lru` trên cùng Redis instance chứa Stream job quan trọng, có thể evict cả queue.
- Thay `XREADGROUP` + `XACK` bằng nhận message rồi ACK ngay để “tăng throughput”, làm mất job nếu worker crash sau ACK.
- Retry `INCR`/`XADD ... *` không có operationId khi timeout, gây đếm trùng hoặc event trùng.
- Thay AOF policy để giảm disk I/O mà không đo observed RPO và kịch bản failover.

**Hàng rào bắt buộc:** key/value checksum, business invariants, TTL, tenant isolation, expected ordering, idempotency, Stream pending/recovery, persistence/replica failover và backup/restore theo độ quan trọng dữ liệu.

Các kiểm tra này phải có kết quả **PASS** hoặc được đánh giá tác động trước khi gọi thay đổi là cải thiện.

## 14. Ví dụ 1: đo lại khi tăng pipeline depth

Trên một Redis **lab riêng được cấp phép**, có thể bắt đầu bằng hai lệnh sau:

```bash
redis-benchmark -h 127.0.0.1 -p 6379 -t get -n 200000 -c 50 -P 1
redis-benchmark -h 127.0.0.1 -p 6379 -t get -n 200000 -c 50 -P 16
```

Khi chạy, cần chú ý:

- Cùng Redis instance, dataset, key distribution và clients.
- Giữ thông số `-n`, `-c`, payload/key size như nhau.
- Báo lệnh nào được benchmark, tốc độ commands/s, p50/p95/p99 theo khả năng output của phiên bản; `-q` có thể ẩn chi tiết.
- Đo `INFO clients`, output buffers, CPU, network và p99 Java caller ngoài benchmark.
- Chạy lặp với warm-up/đổi thứ tự A/B để giảm nhiễu.
- Benchmark tích hợp của Redis có thể truy cập/tạo key test theo kiểu lệnh; **không chạy trên production**.

**Diễn giải:** nếu pipeline 16 giúp commands/s tăng nhưng làm buffer memory/p99 Java vượt guardrail, chọn pipeline depth vừa đủ hoặc điều chỉnh batch/concurrency. Không kết luận 16 luôn tốt hơn 1.

### Công thức so sánh tỷ lệ thay đổi

```text
delta% = (candidate - baseline) / baseline × 100%

Throughput A = 40,000 ops/s
Throughput B = 60,000 ops/s
delta throughput = +50%

p99 A = 8 ms
p99 B = 12 ms
delta p99 = +50% (xấu đi vì latency càng thấp càng tốt)
```

Cùng dấu tăng 50% nhưng **một chỉ số tốt lên, một chỉ số xấu đi**. Cần xác định hướng mong muốn và ngưỡng chấp nhận cho từng metric.

## 15. Ví dụ 2: chuyển nhiều String keys sang Hash

Giả sử mỗi profile có ba String keys:

```text
profile:42:name   -> "An"
profile:42:status -> "active"
profile:42:level  -> "5"
```

Một thiết kế khác:

```text
profile:42 -> Hash {name:"An", status:"active", level:"5"}
```

Mục tiêu thay đổi có thể là giảm số key/dictionary entries và `used_memory`. Nhưng nếu hệ thống đang đặt TTL độc lập cho từng String key, việc chuyển sang **một Hash key** làm thay đổi phạm vi expiration. Không được gọi thay đổi là thành công khi tối ưu bộ nhớ nhưng làm session hoặc profile hết hạn sai.

### Hai nhóm test độc lập trên lab

```redis
SET lab:opt:A:42:name An
SET lab:opt:A:42:status active
SET lab:opt:A:42:level 5

HSET lab:opt:B:42 name An status active level 5

GET lab:opt:A:42:status
HGET lab:opt:B:42 status

MEMORY USAGE lab:opt:A:42:status
MEMORY USAGE lab:opt:B:42
OBJECT ENCODING lab:opt:B:42
```

**Không so trực tiếp memory usage của một String với cả Hash rồi tuyên bố B dùng nhiều RAM hơn.** Phải đo **tổng bytes của tất cả keys/schema**, với số record giống nhau, và trừ baseline allocation trong môi trường test. Đồng thời đo p95/p99 của các operation thật (GET/HGET/HSET, multi-field reads).

### Guardrails ngoài bộ nhớ

- Hợp đồng TTL: được phép gắn TTL trên cả profile hay field-level expiry là bắt buộc?
- Truy cập cập nhật: nhiều threads cùng sửa Hash có tạo điểm nóng không?
- Redis Cluster: key nào cần giữ cùng slot? Hash tag có tạo hot shard không?
- Kiểu dữ liệu: Hash nhỏ có thể dùng listpack, Hash lớn có thể chuyển encoding và thay đổi CPU/memory.
- Độ đúng: fields, serialization, default values và quyền truy cập theo tenant phải giữ nguyên.
- Rollback: có thể quay từ Hash về String schema mà không mất thay đổi được ghi sau migrate không?

Kết luận cần là **memory + latency + correctness + vận hành**, không chỉ “giảm N MB”.

## 16. Ví dụ 3: bật client-side cache và kiểm tra mặt trái

Client-side cache trong ứng dụng Java hoặc Redis client tracking có thể giảm số lần request đến Redis. Khi cache hit tăng, API median thường cải thiện vì tránh network RTT. Nhưng có những rủi ro:

- Cached data bị stale nếu invalidation bỏ lỡ hoặc xử lý chậm.
- Local heap/JVM GC tăng do giữ nhiều objects.
- Kết nối mất tracking/reconnect có thể đòi invalidation hoặc rebuild cục bộ.
- Hot keys và cache stampede khi expire đồng loạt.
- Những GET còn chạy tới Redis thuộc nhóm **cache misses**, khiến p99 Redis client histogram thay đổi thành phần mẫu.

### Tập chỉ số kiểm chứng

| Trước/sau cache | Vì sao cần? |
| --- | --- |
| HTTP p50/p95/p99 | Người dùng thực sự nhanh hơn không? |
| Redis round-trips/request | Có thật sự giảm tải không? |
| Cache hit/miss rate | Có đáng với chi phí cache? |
| Staleness/error correctness tests | Có trả dữ liệu cũ sai hợp đồng không? |
| JVM heap/GC pause | Chi phí bộ nhớ có chuyển từ Redis sang JVM? |
| Redis ops/s/CPU | Redis giảm tải bao nhiêu? |
| Reconnect/invalidation errors | Có lỗi khi mất kết nối không? |
| API p99 khi cache cold | Failover/deploy có bị bão request không? |

Nếu local cache làm API p50 giảm nhưng stale permission data trong 1 giây khi yêu cầu an toàn đòi áp dụng ngay, thay đổi có thể **không chấp nhận được**. Không dùng cache hit rate làm đại diện cho tính đúng đắn.

## 17. Ví dụ 4: thay AOF policy và nhìn cả RPO/RTO

Giả sử một nhóm đề nghị đổi `appendfsync always` sang `everysec` để giảm write p99. Bài test phải bao gồm:

1. Write p50/p95/p99, successful throughput và error rate.
2. Disk fsync latency, AOF backlog/size, rewrite và CPU.
3. Observed **RPO** trong các kịch bản sự cố được phép (clean restart, process crash, OS/power loss mô phỏng trên lab, failover).
4. Observed **RTO** tới khi ứng dụng đọc/ghi và worker hoạt động lại.
5. Tính đúng đắn của các write đã ACK khi restore; backup và recovery plan.
6. Các hợp đồng nghiệp vụ: dữ liệu Redis là cache dựng lại được hay là source duy nhất của jobs/session?

Redis AOF `everysec` cố gắng fsync theo nhịp gần một giây, **không phải cam kết RPO cứng ≤ 1 giây** cho mọi môi trường và tình huống lỗi. Redis replication thông thường bất đồng bộ; primary ACK không chứng minh replica được promote có mọi write đó.

### Đo dữ liệu mất bằng chứng độc lập

Lưu một **external ACK ledger** chứa `writeId`, checksum, `ackAt` ở ngoài Redis đang được thử, sau đó đối soát từng write đã ACK trước sự cố. Không lưu số liệu kiểm chứng duy nhất vào cùng Redis rồi dựa vào nó sau crash; nếu marker cũng bị mất, phép đo đánh lừa.

**Không thực hiện fault injection trên production hoặc Redis dùng chung.** Các kiểm thử dừng node, làm mất nguồn hoặc sửa AOF phải theo runbook trong môi trường cách ly.

Nếu một policy cải thiện p99 nhưng vi phạm RPO nghiệp vụ, không được triển khai chỉ vì dashboard latency trông đẹp.

## 18. Java Jedis: tạo phép đo trước–sau có phạm vi rõ ràng

Ví dụ Java sau so sánh hai cách đọc giá trị `status` từ dữ liệu thử nghiệm **đã preload**: String key và Hash field. Chương trình chạy **A → B → B → A** để hạn chế phần nào thiên lệch theo thời điểm. Nó không tạo workload production hoàn chỉnh; mục đích là minh họa đo lại và báo đầy đủ số liệu.

```java
import java.util.Arrays;
import java.util.function.Supplier;
import redis.clients.jedis.Jedis;

public class RedisBeforeAfterMeasure {
    private static final int WARMUP = 2_000;
    private static final int SAMPLES = 20_000;
    private static final String EXPECTED = "active";

    private static double millis(long nanos) {
        return nanos / 1_000_000.0;
    }

    // Percentile theo nearest-rank, với p nằm trong (0, 100].
    private static long percentile(long[] sorted, double p) {
        if (sorted.length == 0) {
            throw new IllegalArgumentException("No successful samples");
        }
        int rank = (int) Math.ceil(p * sorted.length / 100.0);
        int index = Math.max(0, Math.min(sorted.length - 1, rank - 1));
        return sorted[index];
    }

    private static void measure(String label, Supplier<String> readOperation) {
        for (int i = 0; i < WARMUP; i++) {
            String value = readOperation.get();
            if (!EXPECTED.equals(value)) {
                throw new IllegalStateException("Warmup data mismatch");
            }
        }

        long[] samples = new long[SAMPLES];
        int successes = 0;
        int failures = 0;
        long wallStart = System.nanoTime();

        for (int i = 0; i < SAMPLES; i++) {
            long started = System.nanoTime();
            try {
                String value = readOperation.get();
                long elapsed = System.nanoTime() - started;

                if (EXPECTED.equals(value)) {
                    samples[successes++] = elapsed;
                } else {
                    failures++;
                }
            } catch (RuntimeException ex) {
                failures++;
            }
        }

        double totalSec = (System.nanoTime() - wallStart)
                / 1_000_000_000.0;
        double successfulOpsPerSecond = successes / totalSec;
        double errorRate = 100.0 * failures / SAMPLES;

        long[] valid = Arrays.copyOf(samples, successes);
        Arrays.sort(valid);

        System.out.println("=== " + label + " ===");
        System.out.printf(
                "attempted=%d success=%d failed=%d errorRate=%.3f%%%n",
                SAMPLES, successes, failures, errorRate);
        System.out.printf("successful throughput=%.1f ops/s%n",
                successfulOpsPerSecond);
        if (valid.length > 0) {
            System.out.printf(
                    "p50=%.3f ms p95=%.3f ms p99=%.3f ms max=%.3f ms%n",
                    millis(percentile(valid, 50)),
                    millis(percentile(valid, 95)),
                    millis(percentile(valid, 99)),
                    millis(valid[valid.length - 1]));
        }
    }

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // CHỈ dùng key prefix lab trên Redis thử nghiệm được cho phép.
            jedis.set("lab:opt:A:42:status", EXPECTED);
            jedis.hset("lab:opt:B:42", "status", EXPECTED);

            Supplier<String> a =
                    () -> jedis.get("lab:opt:A:42:status");
            Supplier<String> b =
                    () -> jedis.hget("lab:opt:B:42", "status");

            measure("A1 GET String", a);
            measure("B1 HGET Hash", b);
            measure("B2 HGET Hash", b);
            measure("A2 GET String", a);

            // Không xóa key ngoài phạm vi lab của ví dụ.
            jedis.del("lab:opt:A:42:status", "lab:opt:B:42");
        }
    }
}
```

### Diễn giải đúng kết quả Java

- `System.nanoTime()` đo khoảng thời gian, tránh dùng wall clock để tính duration.
- Timer bao trùm lời gọi `get/hget` ở **client**, có network, decode và command execution; không bao gồm thời gian mượn connection pool vì đã tạo connection từ trước.
- Chỉ những lần trả đúng `EXPECTED` đi vào percentile; failures được đếm **riêng**.
- Successful throughput dùng số lần thành công chia cho toàn bộ wall time của giai đoạn đo, không loại bỏ thời gian lệnh lỗi/timeout.
- Một connection chạy tuần tự theo mô hình closed-loop **không đo peak cluster throughput**; không dùng kết quả này để sizing 100 Java workers.
- Khi exception xảy ra do Redis mất kết nối, phép đo không tự reconnect/khôi phục. Chương trình có thể kết thúc nếu warm-up lỗi; đó là kết quả test cần ghi nhận chứ không “ép PASS”.
- A1 và A2 có thể khác nhau do JIT, GC, cache và biến động bên ngoài; chạy lặp nhiều lần trên môi trường kiểm soát.
- Thử nghiệm này **chưa kiểm tra các thay đổi TTL, số key và total memory**; phải có bài correctness/memory benchmark riêng nếu định migration String → Hash.

Không dùng ví dụ để cập nhật schema production. Với Redis Cluster, cần cluster-aware client, nhiều seed nodes, refresh topology và đo per-primary; không dùng một Jedis standalone rồi coi đó là đo toàn cluster.

## 19. Cách so sánh số liệu sau các lượt chạy lặp

Giả sử các lượt paired-run cùng workload có kết quả p99 (ms):

| Run | A (baseline) | B (candidate) | B − A |
| ---: | ---: | ---: | ---: |
| 1 | 9,8 | 9,2 | -0,6 |
| 2 | 10,3 | 9,4 | -0,9 |
| 3 | 9,7 | 9,6 | -0,1 |
| 4 | 10,0 | 9,3 | -0,7 |
| 5 | 10,2 | 9,5 | -0,7 |

Đây là **số liệu giả định**, minh họa rằng nên xem **độ chênh và tính ổn định qua các run**, không chỉ một lần tốt nhất. Trung bình các chênh lệch ở bảng là -0,6 ms; có thể dùng như thống kê tổng hợp của **chênh lệch p99 giữa các lượt**, **không phải p99 gộp của mọi request**.

### Khi cần phân tích nghiêm ngặt hơn

- Thu histogram/raw samples của từng run; gắn run ID và window.
- Tính độ biến thiên/interval của **hiệu ứng A–B** bằng phương pháp thống kê phù hợp (paired bootstrap hoặc phân tích lặp tương ứng).
- Xem sample size và nhiều mức offered load, không chỉ một điểm.
- Đảm bảo khác biệt có ý nghĩa **thực tế** (ví dụ giảm 0,1 ms nhưng tăng 20% RAM có đáng không?).
- Không chọn lượt chạy tốt nhất của B rồi so với lượt tệ nhất của A.

**Cẩn thận tương quan:** các request trong một run có thể không độc lập vì queueing, shared GC hoặc cùng network event. Không tự coi hàng triệu samples liên tiếp là hàng triệu thí nghiệm độc lập để tạo confidence interval “siêu hẹp”.

## 20. Khi load generator hoặc môi trường làm sai phép đo

Một benchmark có thể đo giới hạn **máy tạo tải**, không phải Redis:

- Load generator CPU gần 100%, không phát được offered load.
- Java GC của generator tăng khi histogram/log giữ quá nhiều samples.
- Network link của generator đầy vì payload lớn.
- Tài nguyên CPU chung trên cùng host khiến generator và Redis tranh nhau.
- Container throttling, noisy neighbors, VMs khác cướp tài nguyên.
- Disk snapshot/rewrite hoặc OS page cache gây nhiễu không được ghi lại.
- DNS/TLS handshake được tính trong một cấu hình nhưng không tính trong cấu hình khác.

### Kiểm tra trước khi kết luận

1. So planned arrival rate với thực tế sent/accepted/completed.
2. Theo dõi CPU, GC, network, pending requests của generator.
3. Xác nhận cùng TTL/schema/key distributions và request sizes.
4. Khi throughput không tăng mà load generator CPU đã bão hòa, **chưa chứng minh Redis đã chạm trần**.
5. Nếu chạy hai cấu hình ở hai thời điểm khác nhau trong môi trường shared, lặp/đổi thứ tự hoặc báo kết quả chưa kết luận.
6. Ghi tất cả canary/deploy/maintenance events xuất hiện trong cửa sổ.

Một kết quả **INCONCLUSIVE** có giá trị hơn một kết luận sai tạo bởi công cụ đo không đủ năng lực.

## 21. Redis Cluster: tối ưu một shard có thể làm shard khác tệ hơn

Redis Cluster phân key theo 16.384 hash slot. Nếu một candidate dùng hash tag `{all}` để gom keys cùng slot cho phép multi-key operation, **một primary có thể thành hot shard** dù tổng RAM Cluster vẫn dư.

```text
Baseline:
  Primary A: 20k ops/s, p99=4 ms
  Primary B: 22k ops/s, p99=5 ms
  Primary C: 18k ops/s, p99=4 ms

Candidate (key tagging lệch):
  Primary A: 45k ops/s, p99=75 ms
  Primary B:  8k ops/s, p99=2 ms
  Primary C:  7k ops/s, p99=2 ms
```

Candidate có thể làm hai node bớt tải, nhưng người dùng đi qua A chậm nghiêm trọng. Không dùng **cluster-wide average CPU hoặc throughput** làm bằng chứng tất cả shards đều cải thiện.

### Bộ đo theo shard/node

```redis
CLUSTER INFO
CLUSTER NODES
CLUSTER SHARDS
INFO commandstats
INFO memory
INFO replication
```

Các lệnh `INFO` được gửi tới **node cụ thể**, không phải phép tổng hợp toàn Cluster. Dùng công cụ/Java cluster-aware để đo các primary theo role, key class và slot mapping.

### Phép thử failover/resharding

Thay đổi key pattern hoặc shard count có thể tăng `MOVED`/`ASK`, reconnect và latency trong giai đoạn resharding. Benchmark cả:

- Stable topology trước/sau thay đổi.
- Migration/reshard window với tải đại diện.
- Failover của primary và data consistency trên replica.
- API p99, error rate, operationId và observed RPO/RTO nếu nghiệp vụ yêu cầu.

Không đánh đổi độ sẵn sàng của Cluster chỉ để tăng một chỉ số ops/s.

## 22. Kiểm tra tính đúng khi tối ưu Streams và job queues

Một worker đọc 100 entries/giây có thể được “tối ưu” thành 1.000 entries/giây bằng cách ACK ngay khi nhận; nhưng khi worker chết trước side effect, công việc có thể mất ở mức nghiệp vụ. Do đó **processed jobs/s** phải đếm những job **đã hoàn thành hợp lệ**, không chỉ `XREADGROUP` đã giao.

### Các chỉ số cân bằng cho queue

| Metric | Bẫy nếu chỉ tối ưu riêng |
| --- | --- |
| Delivered messages/s | Có thể tăng dù handler chưa xử lý gì. |
| ACKs/s | Có thể tăng nếu ACK quá sớm hoặc bỏ validation. |
| Processed jobs/s | Cần định nghĩa side effect đã commit và idempotency. |
| Pending count/age | Có thể tăng dù throughput giao message cao. |
| Retry/DLQ counts | Chứa dấu hiệu poison messages và lỗi lặp. |
| Duplicate effect rate | Retry có thể tạo tác dụng ngoài ý muốn. |
| RPO/data retention | Trim/xóa sớm có thể làm mất payload chưa xử lý. |
| p99 end-to-end job time | Có thể xấu dù từng `XREADGROUP` rất nhanh. |

Sau thay đổi `COUNT`, `BLOCK`, batch ACK hoặc concurrency, phải đo backlog, idle pending, DLQ, CPU, RAM và độ trễ thực hiện tác vụ. Nếu mục tiêu là **thời gian đến khi email gửi thành công**, chỉ đo latency đọc Stream là sai phạm vi.

## 23. Canary, triển khai theo bậc và rollback

Một thay đổi đã PASS lab benchmark chưa đủ để kết luận an toàn trên traffic thật. Quy trình triển khai nên có các tầng bảo vệ:

```text
Design & SLO/guardrails
        |
        v
Lab baseline A/A và A/B
        |
        v
Staging representative load + correctness
        |
        v
Canary một phần traffic, có đối chứng tương đương
        |
        v
Rà p50/p95/p99, throughput, errors, RSS, consistency
        |
        +-- Guardrail FAIL -> Rollback theo runbook
        |
        v
Tăng rollout có kiểm soát
        |
        v
Đo lại toàn bộ, lưu report và mốc cấu hình
```

### Lưu ý khi canary có shared Redis

Nếu nhiều Java canary và control dùng **cùng Redis instance**, thay đổi Redis server-wide như `appendfsync` hoặc `maxmemory-policy` ảnh hưởng cả control; đây **không phải A/B độc lập ở cấp server**. Muốn đo causal impact, cần cluster/instances tách hoặc phương pháp experiment phù hợp.

Một canary ở tầng Java (ví dụ client-side caching chỉ bật cho 5% users) cũng cần phân phối users/tenants và request mix hợp lý, tránh canary chỉ nhận traffic nhẹ.

### Rollback phải được thiết kế trước

- **Code-only**: có thể revert binary/config nếu schema/contract không đổi.
- **Key schema migration**: rollback có thể cần dual-read/dual-write, data backfill và đảm bảo không mất cập nhật mới.
- **Redis persistence policy**: quay lại config không tự khôi phục những write đã mất trong thử nghiệm.
- **Eviction policy**: key đã bị evict không tự quay lại khi rollback; cần source of truth/rebuild.
- **Cluster resharding**: di chuyển slot ngược cần runbook, không chỉ sửa một file YAML.
- **Streams**: đã ACK/trim nhầm không tự hồi phục khi đổi code về phiên bản cũ.

Một cải tiến không thể rollback an toàn mà không có kế hoạch đối soát phải được đánh giá rủi ro trước khi rollout.

## 24. Tránh những tối ưu cục bộ gây hại toàn hệ thống

Một tối ưu tại Redis có thể chỉ **chuyển chi phí** sang thành phần khác:

| “Cải thiện” cục bộ | Chi phí bị chuyển đi | Cần đo lại |
| --- | --- | --- |
| Cache nhiều hơn | JVM RAM, stale data và invalidation | API correctness, GC, cache hit/miss |
| Đẩy batch lớn | Network/reply buffers, thời gian chờ người dùng | p99, client memory, backpressure |
| Giảm Redis TTL để tiết kiệm RAM | More cache misses, tải SQL | Database p99, API rps, CPU |
| Đọc replica để giảm primary CPU | Data staleness, read-your-writes | Replica lag, consistency violations |
| Nén payload | CPU encode/decode | End-to-end p99, throughput, RSS cả hai phía |
| Tăng worker song song | DB/API downstream overload | Overall throughput, retry storm, queue age |
| Chuyển logic sang Lua | Redis main-thread CPU, blocking | Server execution histogram, p99 các lệnh khác |
| Giảm AOF fsync | Durability / observed RPO | Crash/restore test, business data loss |

Vì vậy cần đặt **service boundary** đúng: hệ thống học tập muốn giảm thời gian tải bài học thì API latency, DB stability, Redis correctness và memory headroom đều có vai trò, không chỉ GET latency.

## 25. Scorecard quyết định: PASS, FAIL hay INCONCLUSIVE?

Định nghĩa ngưỡng **trước khi chạy**. Ví dụ giả định:

- Mục tiêu: successful throughput ở offered load 20.000 ops/s tăng ≥ 10%.
- Guardrail 1: client GET p99 không quá 15 ms.
- Guardrail 2: error rate ≤ 0,1%.
- Guardrail 3: Redis peak RSS không tăng quá 10%.
- Guardrail 4: tất cả correctness tests/TTL/tenant isolation PASS.
- Guardrail 5: không giảm durability vượt RPO được phê duyệt.

Sau khi đo:

| Tiêu chí | Baseline | Candidate | Đánh giá |
| --- | ---: | ---: | --- |
| Successful throughput | 18.000 ops/s | 21.000 ops/s | +16,7%, đạt mục tiêu |
| Client p99 | 9 ms | 14 ms | Đạt ngưỡng nhưng tăng rõ |
| Error rate | 0,02% | 0,06% | Đạt ngưỡng |
| Peak RSS | 2,0 GiB | 2,4 GiB | +20%, **vi phạm** |
| Correctness | PASS | PASS | Đạt |
| Durability | Không đổi | Không đổi | Đạt |

**Kết luận: FAIL**, vì một guardrail RAM bị vi phạm, dù throughput tăng và p99 còn dưới ngưỡng. Không sửa lại guardrail thành 25% sau khi nhìn thấy kết quả chỉ để được PASS.

### Khi nào là INCONCLUSIVE?

- Không tạo được đúng offered load.
- Dataset/cấu hình giữa hai lần đo không tương đương.
- Sample count của p99 quá ít.
- Khác biệt nhỏ hơn mức nhiễu có thể quan sát.
- Có GC/maintenance/network event không phân loại được.
- Không có đo đúng quan trọng như error rate, memory hoặc correctness.

**INCONCLUSIVE không phải FAIL của candidate**, nhưng cũng không cho phép tuyên bố đã chứng minh cải thiện. Cần bổ sung phép đo/điều kiện rồi thử lại.

## 26. Checklist chẩn đoán sau một thay đổi làm p99 xấu đi

Nếu p50 giảm nhưng p99 tăng:

1. **Kiểm tra sample definition:** p99 của cùng endpoint/command, cùng success/error population chưa?
2. **Xem error/timeout:** những request chậm có bị timeout và biến mất khỏi histogram không?
3. **Tách client vs server:** `LATENCY HISTOGRAM`/`SLOWLOG`/`INFO commandstats` so với Java client RTT.
4. **Xem pool/inflight:** pipeline depth hoặc concurrency có tạo queue/pool wait cao hơn không?
5. **Xem Java heap/GC:** client-side cache hoặc serialization có tăng allocation/GC pauses không?
6. **Xem Redis memory/CPU:** RSS, fragmentation, `maxmemory`, evictions, command mix, hot keys.
7. **Xem persistence/network:** BGSAVE, AOF rewrite/fsync, replica sync, packet loss, cross-zone RTT.
8. **Xem Cluster:** một primary quá nóng, MOVED/ASK hoặc topology refresh liên tục?
9. **Thử revert có kiểm soát:** nếu quay về baseline cùng điều kiện làm p99 bình thường, đó là dấu hiệu hỗ trợ giả thuyết, chưa phải chứng minh duy nhất.
10. **Ghi nhận root cause và kết quả đo lại** trước khi rollout lần nữa.

Không dùng một lệnh như `KEYS *` trên production để “tìm nguyên nhân”; lệnh có thể làm workload tệ thêm. Dùng `SCAN` có rate limit, telemetry, slowlog và dữ liệu test khi cần.

## 27. Mẫu báo cáo before/after có thể kiểm toán

Một bản báo cáo ngắn nhưng đủ chứng cứ:

```text
CHANGE_ID: perf-redis-011
GOAL: giảm API p99 / giảm memory / tăng successful throughput
GUARDRAILS: p99, error rate, RSS, correctness, durability
BASELINE_VERSION: <git-sha-or-config-id>
CANDIDATE_VERSION: <git-sha-or-config-id>
REDIS_VERSION: <observed-server-version>
CLIENT_VERSION: <observed-client-version>
TOPOLOGY: standalone / Sentinel / Cluster + node count
HARDWARE: CPU/RAM/disk/network/zone
DATASET: key types/cardinality/value bytes/TTL/key distribution
WORKLOAD: read/write, concurrency, arrival rate, pipeline depth
TEST_PHASES: preload, warm-up, steady, burst, failover (if relevant)
TIMEOUTS_RETRIES: <values>
ATTEMPTED_SUCCESS_FAILED: <counts>
LATENCY: p50/p95/p99, scope, units, histogram method, samples
THROUGHPUT: successful operations/s, API requests/s
RESOURCES: CPU/RSS/buffers/network/disk/GC
CORRECTNESS: tests, stale reads, pending, duplicates, TTL
DURABILITY: observed RPO/RTO if relevant
RUNS: A/A, A/B repetitions, timestamps and variation
DECISION: PASS | FAIL | INCONCLUSIVE
ROLLBACK: exact conditions and owner/runbook
```

Giữ report gắn **run ID** và artifact của benchmark/metrics trong hệ thống được phép, để Prime/đội vận hành có thể xem lại lý do chọn cấu hình. Không dùng report của một Redis host khác nhau về version/hardware như phép đối chứng hoàn hảo.

## 28. Bài thực hành: đo lại và chọn cấu hình

### Bài A — Đọc bảng số liệu đa chiều

Một candidate có successful throughput tăng từ 30.000 lên 45.000 ops/s, p50 giảm từ 2 ms xuống 1,5 ms, p99 tăng từ 12 lên 28 ms, error rate tăng từ 0,05% lên 1%.

1. Tính throughput tăng bao nhiêu phần trăm (**50%**).
2. Tính p99 tăng bao nhiêu phần trăm (**133,3% xấp xỉ**).
3. Nếu guardrail p99 ≤ 20 ms, error rate ≤ 0,1%, kết luận **FAIL**.
4. Có thể báo candidate “cải thiện hiệu năng” nếu chỉ trình bày throughput không? Vì sao?

### Bài B — Thiết kế lại pipeline benchmark

Trên Redis lab, thử pipeline depth 1, 4, 16, 64 tại cùng concurrency và dataset. Thu:

- Commands/s, p50/p95/p99 client.
- Pending requests, output buffer bytes, Redis CPU, memory RSS.
- Tỷ lệ lỗi và timeout, độ dài batch.
- Mức offered load ứng dụng cần phục vụ.

Chọn **pipeline depth nhỏ nhất đáp ứng mục tiêu** mà không vượt các guardrail, thay vì depth có commands/s tối đa.

### Bài C — Hash memory optimization

Trên Redis lab riêng, lưu cùng 100.000 hồ sơ theo nhiều String keys và theo Hash. Đo total allocation với baseline subtraction, p95/p99 GET/HGET/HSET, TTL correctness, Redis Cluster slot distribution.

**Câu hỏi:** vì sao một Hash encoding nhỏ cho RAM tốt hơn có thể không còn đúng khi field/value tăng và encoding chuyển dạng?

### Bài D — Cache cục bộ

Giả định bật local cache giảm Redis GET/s 80% nhưng JVM GC pause p99 tăng từ 20 lên 70 ms; trong lúc disconnect có 3 lần trả quyền truy cập cũ.

1. Nêu những metric đã cải thiện và xấu đi.
2. Correctness của quyền truy cập có thể bị vi phạm như thế nào?
3. Thiết kế test reconnect/invalidation và cách khôi phục bằng source of truth.
4. Chỉ số nào quyết định có cho phép rollout?

### Bài E — Persistence và dữ liệu mất

Tạo hai cấu hình AOF trong lab (theo quyền đã được cấp), đo write p99 và fsync pressure. Với kịch bản crash/restore có controller riêng:

1. Lưu writeId/checksum/ackAt vào hệ thống độc lập.
2. Kiểm tra tất cả write đã ACK sau phục hồi.
3. Tính observed loss count và observed RPO time.
4. So sánh với mục tiêu nghiệp vụ, không chỉ so write latency.
5. Không thực hiện giả lập power failure trên node production.

### Bài F — Canary và rollback

Một thay đổi Redis key schema tạo dual-read/dual-write; canary 5% traffic. Lập kế hoạch:

- Cách phân nhóm canary/control theo tenant và endpoint.
- Ngưỡng p99, error rate, memory, stale data, duplicate effects.
- Phương pháp phát hiện thay đổi workload/seasonality.
- Khi guardrail FAIL, rollback cần bảo toàn dữ liệu mới ra sao?
- Điều kiện nào khiến test INCONCLUSIVE thay vì PASS?

### Bài G — Redis Cluster hot shard

Sau đổi hash tag, tổng Cluster commands/s tăng 10%, nhưng primary A p99 tăng từ 8 lên 100 ms. Hãy phân tích slot distribution, hot keys, pipeline routing và API latency theo tenant; đề xuất phương án đổi key design và benchmark lại.

### Bài H — Thực hiện A/A trước A/B

Chạy hai lượt baseline giống nhau, cùng workload, cùng host và phiên bản. Nếu p99 lệch 40% hoặc throughput lệch 25%, hãy đề xuất nguyên nhân từ load generator, GC, noisy neighbor, snapshot, network và sample count trước khi kết luận candidate.

## 29. Câu hỏi tự đánh giá

1. Vì sao cải thiện một chỉ số đơn lẻ có thể làm hệ thống kém đi?
2. Phân biệt mục tiêu tối ưu và guardrail không được vi phạm.
3. Tại sao đo p99 từ Redis server và từ Java client lại khác?
4. Khi so A/B, những biến nào cần giữ cố định?
5. Vì sao cần A/A experiment trước khi tin chênh lệch A/B nhỏ?
6. Có được lấy trung bình p99 của từng JVM để ra p99 toàn hệ thống không?
7. Khi nào một thử nghiệm cần báo INCONCLUSIVE?
8. Vì sao p99 thành công giảm nhưng error rate tăng có thể là suy giảm nghiêm trọng?
9. Concurrency-based benchmark khác fixed-arrival-rate ở điểm nào?
10. Coordinated omission có thể che giấu request chậm thế nào?
11. Redis throughput commands/s và successful API rps khác nhau ra sao?
12. Vì sao pipeline sâu có thể tăng output buffers và p99?
13. Đổi nhiều String keys sang Hash cần kiểm tra điều gì ngoài memory?
14. Client-side caching cải thiện p50 nhưng có thể gây lỗi correctness nào?
15. Vì sao replica read nhanh hơn có thể không phù hợp với nghiệp vụ nhạy cảm?
16. AOF fsync policy ảnh hưởng cả latency và RPO như thế nào?
17. Vì sao maxmemory không phải trần tuyệt đối cho RSS/COW?
18. Trong Redis Cluster, tại sao cluster-wide avg che giấu hot shard?
19. Tại sao ACKs/s không đủ đo hiệu quả của Stream workers?
20. Canary Java dùng chung một Redis instance có kiểm chứng độc lập một thay đổi config server-wide không?
21. Vì sao rollback code không tự hoàn tác dữ liệu đã bị evict/trim?
22. Khi nào nên đánh đổi một chút p50 để giữ p99 và error rate?
23. Làm sao tính phần trăm thay đổi của một metric mà “càng thấp càng tốt”?
24. Vì sao benchmark cần nhiều lượt và theo dõi độ biến thiên?
25. Những trường nào phải có trong report trước–sau có thể tái lập?

## 30. Kết luận

**Tối ưu hiệu năng Redis không kết thúc ở thời điểm sửa code hoặc đổi cấu hình.** Phần quyết định là **đo lại theo cùng điều kiện**, đánh giá kết quả so với baseline, giải thích khác biệt và xác nhận rằng thay đổi **không làm suy giảm các ràng buộc nghiệp vụ**.

Hãy đo đồng thời **p50/p95/p99, successful throughput, attempts/errors/timeouts, CPU/RSS/buffers, disk/network, replication/queue backlog và correctness**. Với thay đổi persistence, replication hoặc Cluster, đo thêm **RPO/RTO** và dữ liệu đã ACK còn sau sự cố. Phải nêu rõ tập mẫu, cửa sổ đo, warm-up, arrival model, concurrency, key/value distribution và mức độ bất định.

Một cải tiến đáng triển khai là cải tiến **đạt mục tiêu ở đúng workload người dùng thực sự tạo ra**, được lặp lại trong điều kiện có kiểm soát, PASS guardrails, có canary và rollback phù hợp. Khi thiếu chứng cứ, chọn **INCONCLUSIVE và đo lại** thay vì tối ưu theo biểu đồ đẹp nhất.

### Tài liệu tham khảo

- Redis Docs — [Benchmark Redis](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/benchmarks/): phương pháp benchmark, concurrency và pipeline.
- Redis Docs — [Latency diagnosis](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/): Redis server, network, operating system và phân tích latency.
- Redis Docs — [Latency monitoring](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/): chẩn đoán latency spikes.
- Redis command reference — [INFO](https://redis.io/docs/latest/commands/info/), [LATENCY HISTOGRAM](https://redis.io/docs/latest/commands/latency-histogram/), [SLOWLOG](https://redis.io/docs/latest/commands/slowlog/).
- Redis Docs — [Pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/), [Client-side caching](https://redis.io/docs/latest/develop/reference/client-side-caching/).
- Redis Docs — [Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/), [Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/), [Key eviction](https://redis.io/docs/latest/develop/reference/eviction/).

