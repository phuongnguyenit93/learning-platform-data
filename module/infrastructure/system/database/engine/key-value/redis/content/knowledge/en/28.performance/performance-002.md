# Thiết kế phép đo phản ánh tải nghiệp vụ trên Redis

## 1. Vì sao benchmark nhanh chưa chắc hệ thống đáp ứng được người dùng?

Một nhóm phát triển nền tảng học tập chạy `redis-benchmark` và thấy Redis xử lý được hàng trăm nghìn thao tác đơn giản mỗi giây. Từ kết quả này, nhóm dự đoán hệ thống sẽ chịu được hàng chục nghìn lượt học viên truy cập cùng lúc. Khi mở lớp học trực tuyến, API lại có p99 tăng vọt, cache miss liên tục, một Sorted Set rất lớn bị truy vấn dày đặc, Redis Cluster xuất hiện hot shard và Java connection pool hết chỗ.

Mâu thuẫn chỉ là bề ngoài: benchmark đang đo một **workload** khác workload nghiệp vụ thực. Một phép đo chỉ hữu ích khi trả lời được: *“Với đúng phân bố thao tác, kích thước dữ liệu, mức đồng thời, thời gian sống khóa và điều kiện vận hành dự kiến, trải nghiệm người dùng có còn đạt yêu cầu không?”*

Bài học này thuộc chương **Hiệu năng** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, nơi người học hiểu Redis String, Hash, Set, Sorted Set, Streams, TTL, lưu bền, thiết kế key, cache, giao dịch, replication, clustering, Java client và chẩn đoán hiệu năng. Trọng tâm là **thiết kế phép đo phản ánh tải nghiệp vụ**; không biến một số QPS đơn lẻ thành lời hứa năng lực production.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chuyển hành vi API/user journey thành ma trận thao tác Redis và xác định đâu là *business request* so với *Redis command*.
2. Thu thập phân bố read/write, payload, key cardinality, hot keys, TTL, cache miss và lượng dữ liệu đang có.
3. Chọn mô hình phát tải *open-loop* hoặc *closed-loop* và hiểu coordinated omission.
4. Thiết kế warmup, steady-state, spike, soak và failure scenarios có khả năng so sánh.
5. Đo end-to-end latency, Redis command latency, throughput, errors, p50/p95/p99, queue wait và tail amplification.
6. Tách chi phí app/client/network khỏi chi phí Redis server, persistence, replication và Redis Cluster routing.
7. Lập tiêu chí SLO, capacity headroom và điều kiện chấp nhận/không chấp nhận sau một thử nghiệm.
8. Viết kế hoạch benchmark có thể lặp lại, không làm lộ dữ liệu thật hoặc gây tác động lên production.

## 2. Xuất phát từ nghiệp vụ, không xuất phát từ lệnh SET/GET

Một API học trực tuyến có thể gồm nhiều thao tác:

```text
Student opens course page
    |
    v
GET /api/courses/42
    |
    +--> GET cache:course:42             (Redis)
    |      |
    |      +--> HIT: deserialize -> response
    |      |
    |      +--> MISS: query database
    |                 |
    |                 +--> SET cache:course:42 EX 300 (Redis)
    |
    +--> HINCRBY stats:course:42 views 1 (Redis)
    |
    v
HTTP response
```

Một **HTTP request** không tương đương một Redis GET. Khi cache hit, request có thể gọi GET + HINCRBY; khi miss còn có DB query + SET. Nếu ứng dụng dùng pipelining, request vẫn tạo nhiều lệnh Redis nhưng network round trips khác. Nếu lỗi xảy ra, client có thể retry hoặc fallback và làm thay đổi tỷ lệ command.

### 2.1. Hai đơn vị đếm dễ nhầm

| Đơn vị | Ví dụ | Ý nghĩa |
|---|---|---|
| Business operations/s | 5.000 lượt mở trang khóa học mỗi giây | Tải thực của sản phẩm |
| Redis commands/s | 7.000 GET + 5.000 HINCRBY + 700 SET/s | Tải command thực tác động Redis |

Thứ cần dự báo là **mối quan hệ giữa hai đơn vị**, không phải chọn một để thay thế đơn vị kia.

### 2.2. Mỗi hành trình người dùng có thể có fan-out

Giả sử dashboard hiển thị:

- Thông tin khóa học: 1 `GET`.
- Quyền truy cập: 1 `HGET`.
- Xếp hạng học viên: 1 `ZRANGE ... REV`.
- Điểm tiến độ: 1 `HMGET`.
- Thông báo gần đây: 1 `XREVRANGE`.

Một HTTP request có thể gây **năm lệnh Redis** và nhiều round trips, hoặc ít hơn nếu cache tại ứng dụng đã phục vụ. Benchmark chạy 5.000 GET/s rồi báo “sẵn sàng cho 5.000 dashboard requests/s” là sai nếu dashboard thật sinh 25.000 commands/s với kích thước/độ phức tạp khác.

### 2.3. Phân biệt số lệnh, công việc và số byte

Một `GET` trả 50 byte, một `GET` trả 1 MiB, một `HGETALL` trên Hash lớn, một `ZRANGE` với hàng nghìn phần tử và một `EVAL` chạy vòng lặp dài **không có chi phí giống nhau**. Ngay cả lệnh có độ phức tạp O(1) cũng có chi phí truyền byte, cấp phát bộ nhớ, serialization và network.

Đơn vị workload tối thiểu phải gồm **lệnh + số khóa/phần tử chạm tới + kích thước request/response + phân bố truy cập + concurrency**.

## 3. Định nghĩa SLO trước khi bấm Start

Một phép đo tốt bắt đầu bằng câu hỏi có thể kiểm chứng:

> “Ở peak dự kiến 3.000 requests/s, trang khóa học có p99 dưới 200 ms, lỗi HTTP dưới 0,1%, cache hit ít nhất 90%, và hệ còn đủ tài nguyên khi mất một replica không?”

Các con số chỉ là **giả định học tập**, không phải yêu cầu cố định của mọi Redis deployment.

### 3.1. Tách SLO người dùng và ngân sách Redis

| Mức | Ví dụ tiêu chí | Tại sao cần tách? |
|---|---|---|
| HTTP request | p99 dưới 200 ms, availability ít nhất 99,9% | Điều người dùng quan sát |
| Service processing | p99 dưới 80 ms chưa tính Redis/DB | Serialization, business rules, thread scheduling |
| Redis command | p99 dưới 10 ms cho GET nhỏ trong topology chỉ định | Theo dõi dependency |
| Cache hit ratio | Ít nhất 90% trên nhóm GET xác định | Miss đưa tải sang DB, tăng tail |
| Redis error rate | Dưới ngưỡng cho phép | Timeout/READONLY/MOVED/failover đều ảnh hưởng |
| Resource headroom | CPU/network/memory còn dự phòng | Giúp chịu spike, resync/failover |

Không đặt mục tiêu “Redis GET p99 dưới 1 ms” nếu không nói đo tại **server**, tại **Java client cùng AZ**, hay từ **HTTP gateway qua TLS và mạng liên vùng**. Ba điểm đo có kết quả khác nhau.

### 3.2. Latency budget không phải phép cộng các p99

Một request có nhiều bước:

```text
L_http =
  L_queueing_at_app
  + L_business
  + L_redis
  + L_db_if_miss
  + L_serialize
  + L_network_and_client
```

Đây là biểu diễn thời gian theo đường xử lý, nhưng **không cộng riêng p99 từng thành phần để ra p99 của toàn request**: những phân bố và tương quan giữa các bước làm percentile tổng thể khác tổng percentile. Đo cả **end-to-end** và **span dependency** để xác định tác nhân tail latency.

### 3.3. SLI cần có mẫu số

Định nghĩa:

\[
\text{errorRate}=
\frac{\text{requests lỗi}}{\text{tổng requests được thử}}
\]

Với load test, phải công bố rõ **offered requests**, số requests thực sự bắt đầu, số thành công, timeout, bỏ tại client và những request chưa hoàn tất lúc kết thúc. Chỉ chia `errors / successfulRequests` sẽ đánh giá thấp/nhầm tỷ lệ lỗi khi hệ bão hòa.

## 4. Thu thập một workload profile thực tế

Trước thử nghiệm, thu thập dữ liệu (đã ẩn danh hoặc tổng hợp) trong các khoảng đại diện: giờ bình thường, giờ cao điểm, sau deploy, giờ đồng loạt bắt đầu lớp và thời điểm batch jobs chạy.

### 4.1. Ma trận hành vi nghiệp vụ

Ví dụ workload giả định của hệ học tập:

| Hành vi | Tỷ trọng HTTP | Các lệnh Redis thường gặp | Điều kiện đặc biệt |
|---|---:|---|---|
| Mở trang khóa học | 45% | GET; miss thì SET EX; HINCRBY | Cache key rất nhiều, Zipf |
| Xem hồ sơ học viên | 20% | HMGET/HGET | Hash nhỏ, dữ liệu cần mới |
| Xem leaderboard | 10% | ZRANGE ... REV WITHSCORES | Sorted Set lớn, response khác nhau |
| Cập nhật tiến độ | 15% | HSET; EXPIRE; có thể EVAL | Ghi theo session, có concurrency |
| Tải notification | 5% | XREVRANGE/XREAD | Đọc vài/tới hàng trăm entries |
| Phát event bài học | 5% | XADD; có thể trim | Burst cùng thời điểm |

**Tỷ trọng trong bảng là giả định để học cách thiết kế**. Trên hệ thật phải lấy từ traces, logs đã lọc hoặc APM của chính ứng dụng, không tự suy ra chỉ từ tên endpoint.

### 4.2. Các chiều phân bố cần ghi

1. **Arrival rate:** trung bình, peak phút, peak giây, spike/slope và diurnal pattern.
2. **Concurrency:** số requests đang xử lý, số connection đang dùng, queue length và think time.
3. **Operation mix:** GET/SET/HGET/INCR/ZRANGE/XADD, tỷ lệ command có script/transaction.
4. **Key cardinality:** tổng số key có thể truy cập, tập working set “nóng”, số key mới sinh/s.
5. **Access skew:** key lạnh, key nóng, top 1% key nhận bao nhiêu phần trăm traffic.
6. **Payload:** bytes request và response theo p50/p95/p99, Hash fields, Sorted Set cardinality.
7. **Data state:** dataset size, memory fragmentation, tỷ lệ key expired/evicted, TTL histogram.
8. **Cache dynamics:** hit/miss, stampede, negative caching, TTL expiry burst.
9. **Client topology:** số Java instances, pool/connection, async/sync, TLS, network RTT, Redis Cluster/Sentinel.
10. **Background jobs:** replica sync, AOF rewrite, RDB snapshot, evictions, backups và batch analytics.
11. **Failure states:** steady, mất primary, network jitter, replicas lag, retry storm.

### 4.3. Không dùng payload chứa PII khi mô phỏng

Dữ liệu đo nên là **synthetic/anonymized** nhưng giữ được phân bố:

- Key length và cấu trúc prefix/hashing thực tế.
- Byte size của value, Hash field count, Stream entry count.
- Tỷ lệ người dùng “hot”, số lần cập nhật tiến độ.
- TTL và pattern sinh/xóa keys.

Không copy token đăng nhập, số điện thoại, nội dung học viên, email hay dữ liệu thanh toán thật sang môi trường benchmark. Nếu buộc dùng thống kê production, xuất **histogram/aggregate** được phê duyệt thay vì raw trace có định danh.

## 5. Chuyển business profile thành chuỗi lệnh có trọng số

Giả sử giờ cao điểm có 2.000 HTTP requests/s:

```text
Course page:        900/s
Profile reads:      400/s
Leaderboard reads:  200/s
Progress updates:   300/s
Notification reads: 100/s
Event publishes:    100/s
Total:             2000/s
```

Giả định mỗi course page có một GET và một HINCRBY, hit rate 90%; 10% miss có thêm SET và một DB query:

```text
900 page/s -> 900 GET/s
            + 900 HINCRBY/s
            + 90 SET EX/s (miss path)
            + 90 DB queries/s
```

Các nhóm còn lại tạo:

```text
400 HMGET/s
200 ZRANGE/s
300 HSET/s + 300 EXPIRE/s (giả định hai command riêng)
100 XREVRANGE/s
100 XADD/s
```

Tổng Redis command rate dự kiến:

\[
900+900+90+400+200+300+300+100+100
=3290\ \text{commands/s}
\]

**2.000 requests/s nhưng 3.290 Redis commands/s**, chưa kể retries, cache refresh jobs và invalidation. Kết quả này là ví dụ minh họa, phải điều chỉnh dựa trên code/tracing thật. Lưu ý `HINCRBY` và `HSET` là writes nên phải được định tuyến tới primary tương ứng trong Cluster.

### 5.1. Trọng số theo điều kiện, không chỉ tỷ lệ lệnh

Nếu miss xảy ra 10% nhưng lại tập trung vào các key có value 300 KiB, phép đo phát ngẫu nhiên 10% SET với value 32 byte sẽ không tái hiện network, serialization, Redis memory và DB fallback thực.

Một workload generator tốt cần mô hình **conditional behavior**:

```text
on course request:
  GET cache key
  if HIT: render
  if MISS:
      DB read
      serialize value with realistic size
      SET key EX ttl
  update view count according to product logic
```

Nếu benchmark chỉ đếm Redis commands, nó sẽ không đo được **giá hệ thống trả cho cache miss tại tầng API/DB**. Đó là lý do nên có cả **microbenchmark lệnh Redis** lẫn **application-level load test**.

### 5.2. Client retries làm offered work tăng

Khi Redis timeout 2%, Java có thể retry một phần lệnh. Ví dụ:

```text
Original requests:       2.000/s
Extra Redis retries:        100/s
Background reconciling:      50/s
```

Trong sự cố, tổng Redis traffic không chỉ là traffic user. Nếu load generator bỏ qua retries, test sẽ đánh giá thiếu tải. Nếu load generator retry vô hạn, test trở thành phép thử khả năng tự DDoS của ứng dụng, không phản ánh chính sách mong muốn.

## 6. Phân bố khóa: uniform khác hot-key và Zipf

Nếu phát ngẫu nhiên đều tới 1 triệu keys, mỗi key có xác suất được truy cập gần như nhau. Nhiều ứng dụng thật lại có phân bố lệch: một khóa học nổi tiếng chiếm 20% lượt xem, top 1% khóa học chiếm 70% traffic.

### 6.1. Uniform workload có thể quá dễ

```text
Keys: course:1 ... course:1000000
Uniform: P(course:i) ~ 1 / 1.000.000
```

Khi keys trải nhiều slots Cluster, workload đều phân tải tốt; điều này có thể che hot shard/hot key.

### 6.2. Zipf / power-law thực tế hơn ở nhiều sản phẩm

Với truy cập theo thứ hạng:

\[
P(k)\propto \frac{1}{k^\alpha}
\]

trong đó `k` là thứ hạng key và `α` điều khiển mức độ tập trung. Không chọn α theo cảm tính; hiệu chỉnh sao cho tỷ lệ traffic top keys giống thống kê ứng dụng.

**Không phải mọi workload đều là Zipf**: một luồng ghi session keys mới có thể gần uniform, còn leaderboard một khóa học lại tập trung cực mạnh. Mô hình từng loại key riêng.

### 6.3. Hot key là đơn vị đúng của bài toán

```text
GET course:popular:42  -> 40.000/s
GET course:rare:*      -> 10.000/s tổng cộng
```

Trên Redis Cluster, một hot key đi vào **một hash slot và một primary**, không được sharding tự chia nhỏ. Nếu hot key nhận quá nhiều read/write, p99 của shard đó có thể tệ trong khi average cluster CPU vẫn thấp.

Giải pháp được xem xét phải dựa workload: local cache, precomputed view, split counters/buckets phù hợp, giảm payload, rate limit hoặc thay đổi mô hình dữ liệu. Thêm node rồi không di chuyển key/slot hoặc không xử lý bản chất hot key chưa chắc cải thiện.

### 6.4. Key cardinality và working set

Một benchmark chỉ tạo 100 keys có thể cho cache CPU/L3 hit và allocator behavior khác production có 50 triệu keys. Cần xác định:

- **Total keyspace** tại steady state.
- **Active working set** trong 1/5/60 phút.
- **New key creation rate**, update/delete/expire rates.
- Key/value encoding: small Hash/List/Set vs large object.
- Tỷ lệ value phân tầng theo bytes và object lifetime.

Không nhất thiết phải tạo toàn bộ dataset production 1:1 nếu tài nguyên lab hạn chế, nhưng phải ghi rõ **scale factor** và tác động tới external validity của kết quả.

## 7. Trạng thái dữ liệu, TTL và cache hit ảnh hưởng kết quả mạnh như thế nào?

Benchmark chạy trên Redis rỗng khác với Redis đã chứa hàng chục GiB dữ liệu, memory gần `maxmemory`, nhiều keys sắp hết hạn và AOF rewrite đang diễn ra.

### 7.1. Cache lạnh, ấm và ổn định

| Trạng thái | Hiện tượng | Ảnh hưởng |
|---|---|---|
| Cold cache | Phần lớn GET miss, DB nhận nhiều truy vấn | API p99 có thể bị chi phối bởi DB |
| Warming | Hit rate tăng dần, SET/EXPIRE xuất hiện nhiều | Thay đổi read/write mix theo thời gian |
| Warm steady state | Working set có phần lớn hot keys đã cache | Throughput Redis/CPU thường khác cold |
| Expiration wave | Nhiều keys hết hạn gần nhau | Miss spike, DB burst, memory/CPU churn |
| Eviction pressure | maxmemory gần ngưỡng, keys bị đẩy ra | Hit rate giảm, churn tăng |

Nếu nhóm thử GET trên toàn bộ key đã preload và công bố một con số throughput, phải ghi rõ đó là **warm-cache hit path**. Không thể dùng trực tiếp để dự báo trải nghiệm người dùng sau failover khiến cache được dựng lại.

### 7.2. TTL distribution phải có mặt trong workload

Ví dụ dataset của nền tảng học:

```text
cache:course:*        TTL 300–900 s (jitter)
cache:catalog:*       TTL 30–120 s
session:*             TTL khoảng 30 phút, cập nhật theo policy
rate-limit:*          TTL theo cửa sổ giới hạn tốc độ
leaderboard:*         TTL rất dài hoặc được refresh định kỳ
```

Đây là **phân loại ví dụ**; TTL thật phụ thuộc nghiệp vụ. Đặc biệt:

- `SET ... EX` có thể làm mới TTL.
- `HSET` trên key hiện có **không tự gia hạn TTL của key**; phải đo xem code thật có `EXPIRE` riêng hay không.
- TTL theo mốc chung (ví dụ tất cả expire lúc 00:00) có thể tạo herd.
- Thời gian sống quyết định steady-state cardinality và memory usage.

### 7.3. Ước tính số key đồng thời

Khi có tốc độ tạo key mới ổn định `λ` key/s, TTL trung bình `T` giây, với giả định keys không bị update/evict sớm và workload gần steady:

\[
N_{\mathrm{active}}\approx \lambda T
\]

Ví dụ 500 session keys mới/s, TTL 1.800 s:

\[
N_{\mathrm{active}}\approx500\times1800=900.000\ \text{keys}
\]

Đây là **xấp xỉ**; nhiều session được gia hạn TTL theo tương tác, nên working set thực có thể cao hơn hoặc biến thiên khác. Benchmark chỉ tạo 10.000 keys không đại diện cho workload có gần 900.000 session keys.

### 7.4. Eviction là một phần workload

Khi dùng Redis làm cache với `maxmemory` và chính sách eviction, phải đo:

```text
used_memory
used_memory_peak
used_memory_rss
mem_fragmentation_ratio
evicted_keys
expired_keys
keyspace_hits
keyspace_misses
```

Những trường trong `INFO memory`/`INFO stats` phản ánh các khía cạnh khác nhau. `evicted_keys` tăng không đồng nghĩa ứng dụng đã thất bại, nhưng nếu tỷ lệ cache miss và tải DB tăng quá SLO thì đó là vấn đề hiệu năng nghiệp vụ. Cần dùng **delta/rate theo khoảng thời gian**, không nhìn cumulative counter đơn lẻ.

## 8. Phân bố kích thước value và độ phức tạp lệnh

Một benchmark đúng phải mô phỏng cả **request và response bytes**. Không chỉ đặt `-d 100` rồi dùng chung cho mọi loại key.

### 8.1. Histogram payload ví dụ

| Loại dữ liệu | p50 response | p95 response | p99 response | Cấu trúc |
|---|---:|---:|---:|---|
| Course cache | 2 KiB | 20 KiB | 150 KiB | String JSON |
| Profile | 300 B | 1 KiB | 3 KiB | Hash fields |
| Leaderboard | 1 KiB | 8 KiB | 60 KiB | Sorted Set range |
| Stream events | 500 B | 4 KiB | 20 KiB | Streams entries |

Số liệu trên là **dữ liệu giả định để hướng dẫn**, không phải benchmark Redis đã đo. Nếu p99 response 150 KiB và cần fan-out qua nhiều Java instances, network/TLS/serialization có thể là nút thắt dù Redis core command nhanh.

### 8.2. Tách input size và output size

```text
GET short-key            request nhỏ, response có thể rất lớn
HGETALL giant-hash       request nhỏ, response rất lớn
ZRANGE rank 0 9          request nhỏ, response nhỏ
ZRANGE rank 0 99999      request nhỏ, response cực lớn
XREAD COUNT 100          response phụ thuộc entries và block behavior
SET large-value          request lớn, response "OK" nhỏ
```

Khi so sánh hai phương án dùng Hash/JSON/Sorted Set, cần giữ đồng nhất **dữ liệu trả về phục vụ cùng business result**. Không so GET cả JSON 100 KiB với HGET một field 100 B rồi nói Redis Hash nhanh hơn trong mọi tác vụ.

### 8.3. Dùng đúng phiên bản command

Các lệnh đọc dữ liệu sắp xếp có thể dùng:

```redis
ZRANGE leaderboard:course:42 0 9 REV WITHSCORES
```

Giả định Sorted Set đã có dữ liệu và môi trường hỗ trợ tham số `REV`. Không dùng `KEYS *` để mô phỏng danh sách khóa của một API bình thường: đây là pattern có thể gây tải scan toàn bộ keyspace. Trong ứng dụng thực, thiết kế index/SCAN cẩn thận và kiểm tra workload theo mẫu truy cập thật.

### 8.4. Đo expensive operations dưới tải thường

Một lệnh ít gặp nhưng chiếm nhiều thời gian có thể quyết định p99:

- `HGETALL` trên Hash với hàng nghìn field.
- `SMEMBERS` trên Set khổng lồ.
- `ZRANGE` một phạm vi rộng.
- Lua script/Redis Function với vòng lặp không giới hạn.
- `SUNION` hoặc thao tác nhiều collection lớn.
- `EVAL` xử lý quá nhiều keys/data trên một Redis node.

Benchmark chỉ chạy commands O(1) nhỏ sẽ bỏ qua những long-tail operations này. Trong Redis, một command đắt có thể kéo dài thời gian xử lý của những requests khác trên cùng event loop; tác động này không thể thấy khi chạy từng lệnh nặng một mình.

## 9. Mô hình gửi tải: open-loop và closed-loop

### 9.1. Closed-loop: một user đợi response trước khi gửi tiếp

```text
Virtual user:
  send request
  wait response
  think time 1 second
  send next request
```

Nếu server chậm, user ảo tự gửi ít request hơn vì đang đợi; **offered load giảm theo latency**. Closed-loop phù hợp mô phỏng số user đồng thời và trải nghiệm chuỗi hành vi, nhưng dễ che tải thực khi production có arrivals độc lập.

### 9.2. Open-loop: arrivals được lên lịch độc lập response

```text
Schedule:
  t=0 ms   request A
  t=5 ms   request B
  t=10 ms  request C
  ...
Mỗi request có deadline riêng ngay từ thời điểm scheduled.
```

Nếu Redis chậm, requests tiếp tục đến theo arrival rate đã định, queue/timeout tăng; đây là cách kiểm tra **khả năng hấp thụ traffic** và phát hiện điểm bão hòa.

### 9.3. Cả hai đều có chỗ dùng

| Mục tiêu | Cách phù hợp | Điều phải báo |
|---|---|---|
| Trải nghiệm 500 user đang sử dụng app | Closed-loop với think time thực tế | Active users, throughput thực, latency |
| Peak 4.000 requests/s không phụ thuộc response | Open-loop/timestamp schedule | Offered vs achieved rate, queue, dropped |
| Load vượt capacity tới saturation | Open-loop tăng từng bậc | Điểm error/latency bùng phát |
| Luồng “mở bài → làm quiz → lưu tiến độ” | Virtual user journey | Session state, think time, tỉ lệ nhánh |
| Stress thử phản ứng của circuit breaker | Open-loop hoặc mixed | Retry rate, failure budget |

Đừng dùng một benchmark closed-loop 100 clients gửi request liên tục rồi suy luận hệ chắc chắn chịu được 20.000 user thật nếu think time, network và command mix khác.

## 10. Coordinated omission: bẫy nguy hiểm của p99

**Coordinated omission** xảy ra khi bộ phát tải chỉ đo các request thực sự được gửi, trong khi **không tính đủ những request lẽ ra phải phát nhưng bị chậm lịch do server/driver đang bận**. Kết quả có thể đánh giá thấp tail latency và ảnh hưởng thực tới traffic ngoài đời.

### 10.1. Ví dụ đơn giản

Một generator tuần tự dự kiến gửi 100 requests/s, tức mỗi 10 ms một request. Redis bị stall 1 giây:

```text
Expected arrivals:  100 requests trong 1 giây
Actual generator:     1 request đang chờ + không tạo 99 requests
Recorded sample:      1 lần latency ~1000 ms
Missing:              99 lần phải chờ nhưng không được ghi vào thống kê
```

Nếu sau đó hệ tiếp tục nhanh, p99 đo trên request được gửi có thể trông khá tốt dù traffic dự kiến đã bị trì hoãn nghiêm trọng.

### 10.2. Khắc phục trong thiết kế

- Dùng generator open-loop với **arrival timestamps đã lên lịch**.
- Đo latency từ **scheduled start** đến complete/failure khi mục tiêu là response dưới tải đến.
- Ghi nhận dropped/late arrivals và queue wait, không bỏ silently.
- Nếu dùng công cụ histogram hỗ trợ hiệu chỉnh coordinated omission, cần hiểu giả định của hiệu chỉnh và công bố cấu hình.
- Đo cả p99 **observed requests** và p99/latency của **offered schedule** khi có thể.

**Không thể sửa mọi vấn đề chỉ bằng phần mềm histogram** nếu generator không có CPU/network để phát tải đúng lịch. Load generator saturation phải được đo độc lập.

### 10.3. “Tất cả requests thành công” vẫn có thể là đo sai

Nếu generator đóng vòng không tạo thêm request khi máy chủ chậm, error rate có thể bằng 0 nhưng throughput thấp hơn yêu cầu gấp 10 lần. Kết luận đúng là **hệ chưa chứng minh đáp ứng offered rate**, không phải “đã PASS vì không có lỗi”.

## 11. Arrival patterns: steady, ramp, spike, soak và burst

Một ngày vận hành không có một mức QPS bất biến:

```text
Requests/s
  8000 |                 /\       /\
  6000 |                /  \_____/  \__
  4000 |          _____/
  2000 |_________/
        +---------------------------------> time
        baseline  ramp   class start  burst
```

### 11.1. Các kịch bản cần tách

| Kịch bản | Thiết kế | Câu hỏi |
|---|---|---|
| Baseline | Tải nhỏ, warm cache | Có lỗi cấu hình/latency nền? |
| Steady peak | Offered QPS ổn định trong khoảng đủ dài | SLO p99/errors có đạt? |
| Ramp | Tăng QPS theo bậc nhỏ | Điểm gãy xuất hiện ở mức nào? |
| Spike | Tăng nhanh trong vài giây | Queue/circuit breaker có bảo vệ? |
| Soak | Tải đại diện kéo dài | Memory leak, fragmentation, connection leak? |
| Cold start | Cache/database chưa warm | Miss storm và DB pressure thế nào? |
| TTL wave | Nhiều keys đồng loạt expire | Cache stampede có xảy ra? |
| Failover | Primary lỗi, replica promote | RTO, RPO, routing, retry storm? |
| Background maintenance | AOF rewrite/RDB/resync | p99 bị ảnh hưởng ra sao? |

### 11.2. Ramp để tìm đường cong, không săn một kỷ lục

Ví dụ:

```text
500 -> 1000 -> 1500 -> 2000 -> 2500 -> 3000 req/s
```

Tại mỗi mức, đợi ổn định và ghi metrics cùng cấu hình. Điểm **max sustainable throughput** là mức tải vẫn đạt error/latency/SLO trong điều kiện đã định, chứ không phải QPS lớn nhất chạy được vài giây rồi timeout.

### 11.3. Soak cần đo drift

Soak trong 1–4 giờ (hoặc lâu hơn nếu workload cần) nên theo dõi:

- Java heap, GC pause, event-loop utilization.
- Redis memory RSS, fragmentation, client buffers.
- Số connected clients và reconnect.
- Cache hit/miss drift, expired/evicted rates.
- CPU/network trends, AOF/RDB và replication.
- p99 theo cửa sổ thời gian, không chỉ percentile toàn buổi.

Nếu một bài test p99 tốt trong 2 phút nhưng tăng xấu sau 30 phút vì cache churn hoặc GC, “benchmark nhanh 2 phút” không phản ánh tải vận hành.

## 12. Warmup, steady state và phương pháp lấy mẫu

### 12.1. Cấu trúc một phiên test

```text
1. Sanity check: đúng cluster/DB/permissions, không có prod traffic
2. Preload data: đúng cardinality, sizes, TTL histogram
3. Warmup: kích hoạt JIT, pool, connection/TLS, cache theo mục tiêu
4. Stabilize: rate/memory/cache hit không còn drift lớn
5. Measurement window: ghi timestamps + all success/error metrics
6. Cooldown: kiểm tra background jobs và resource recovery
7. Archive: cấu hình, dataset seed, results, diff, phiên bản
```

Lưu ý **warmup không được làm biến mất kịch bản cold start**: nếu muốn đo cold cache thì đó là một test riêng có trạng thái đầu vào được reset có kiểm soát, không phải gộp vào warm steady-state.

### 12.2. Không lấy một lần chạy duy nhất

Chạy lặp lại theo cùng cấu hình và seed workload (ví dụ 3–5 lần ở mức tải quan trọng), báo sự biến thiên giữa các lần và các đợt môi trường. Khi so A/B tối ưu:

1. Giữ workload mix, key distribution, payload, dataset và offered rate.
2. Giữ instance size, CPU pinning/limits, zone, network, Redis version nếu mục tiêu không phải so version.
3. Không chạy hai benchmark dùng chung Redis cùng lúc trừ khi chủ đích đo contention.
4. Luân phiên thứ tự A/B để giảm tác động cache/thermal/background maintenance.
5. Công bố p50/p95/p99/error/capacity cùng độ phân tán, không chỉ lấy median QPS.

### 12.3. Kiểm tra tải đã được phát đúng

```text
target_offered_rate
actual_scheduled_rate
actual_started_rate
completed_success_rate
completed_error_rate
timeouts
generator_dropped_requests
generator_cpu/network_usage
```

Nếu target 10.000/s nhưng generator chỉ phát được 7.000/s, test không chứng minh Redis chịu 10.000/s. Lỗi có thể ở máy phát tải, kernel sockets, TLS handshake hoặc code generator chứ không phải Redis.

## 13. Concurrency, connection pool, pipelining và batch size

### 13.1. Concurrency không phải throughput

Trong trạng thái ổn định, với giả định các đại lượng được đo cùng phạm vi và hệ không đang tích tụ queue vô hạn, có thể dùng **Little's Law**:

\[
N\approx \lambda W
\]

Trong đó `N` là số request đang ở hệ, `λ` là throughput hoàn tất (requests/s) và `W` là thời gian request trong hệ (giây).

Ví dụ 2.000 requests/s, response time trung bình 40 ms:

\[
N\approx 2000\times0{,}040=80
\]

Điều đó không nghĩa mọi lúc chỉ cần 80 connections Redis: một request có thể chạy song song nhiều lệnh, có think time/queue ở app, còn connection pool là tài nguyên khác. **Đừng thay W bằng p99** trong Little's Law rồi coi kết quả là định lý sizing chính xác.

### 13.2. Pool size là biến thử nghiệm, không phải một bí kíp

Nếu Java dùng Lettuce async có thể multiplex nhiều requests trên một connection tùy API và giao thức; nếu dùng sync/pool/transactions/blocking commands, giới hạn khác. Tăng số connection vô hạn có thể làm:

- thêm overhead TCP/TLS, server client buffers và descriptors;
- tăng context switching/queue ở client;
- che tình trạng xử lý chậm thay vì giảm latency;
- gây reconnect storm khi failover.

Benchmark cần ghi rõ:

```text
Java instances = 8
Connections/instance = theo client behavior
Max pending commands = giới hạn cụ thể
Client timeout = ví dụ 150 ms
Network path = cùng AZ / khác AZ
Serialization = JSON/codec thực
Command execution model = sync / async / reactive
```

Các con số là thông số **cần thu thập**, không phải cấu hình production bắt buộc.

### 13.3. Pipelining làm đổi bài toán

Pipelining giúp gửi nhiều Redis commands mà không đợi response cho từng command; nó có thể tăng throughput và giảm chi phí round trip, nhưng:

- tăng lượng in-flight work và client/server buffers;
- khi batch lớn có thể làm tail latency của từng request tăng;
- nhiều command được gửi tới một shard nóng sẽ làm nghẽn shard đó;
- trong Cluster, commands khác slots có thể đến nhiều connections/nodes;
- lệnh phụ thuộc kết quả command trước có thể không pipeline tùy ngữ nghĩa.

Không so `P=64` với ứng dụng thật dùng `P=1` rồi nhận định hệ thống sẽ đạt QPS benchmark. Hãy đo theo **batch size và request fan-out thực tế**.

### 13.4. Ví dụ bảng thử nghiệm

| Cấu hình | Concurrency | Pipeline depth | p99 | Throughput | Error |
|---|---:|---:|---|---|---|
| A | 16 | 1 | cần đo | cần đo | cần đo |
| B | 64 | 1 | cần đo | cần đo | cần đo |
| C | 64 | 8 | cần đo | cần đo | cần đo |
| D | 256 | 16 | cần đo | cần đo | cần đo |

Chạy ma trận có kiểm soát để tìm **đường cong đổi throughput lấy latency**, thay vì chỉ chọn cấu hình cho một con số QPS lớn nhất. Những lần đo lỗi vì generator không phát đủ tải phải đánh dấu invalid.

## 14. Thu thập latency đúng: p50, p95, p99 và p99.9

Latency là một **phân bố**. Average nhỏ không loại trừ tail lớn:

```text
99 requests hoàn tất trong 2 ms
1 request hoàn tất trong 500 ms
Average = (99*2 + 500)/100 = 6,98 ms
```

Một average khoảng 7 ms có thể che sự cố 500 ms ở một request. Nhưng cũng không đưa một mẫu cực đoan rồi kết luận p99 của hệ luôn 500 ms: percentile ước lượng phụ thuộc định nghĩa và số lượng mẫu.

### 14.1. Ý nghĩa các percentile

| Chỉ số | Giải thích |
|---|---|
| p50 | Khoảng 50% samples có latency không vượt mức này |
| p95 | Khoảng 95% samples có latency không vượt mức này |
| p99 | Khoảng 99% samples có latency không vượt mức này |
| p99.9 | Khoảng 99,9% samples có latency không vượt mức này |
| max | Giá trị lớn nhất quan sát trong khoảng test, rất nhạy với outliers |

Để ước lượng p99.9 đáng tin cậy thường cần số lượng mẫu đủ lớn, độ chính xác histogram và khoảng đo phù hợp; với 1.000 samples, phần tail 0,1% chỉ có khoảng một quan sát, kết luận dễ dao động.

### 14.2. Không dùng trung bình các p99 theo phút làm p99 toàn giờ

Nếu một phút có 1 triệu requests, phút khác chỉ có 1.000 requests, lấy trung bình hai p99 cho cùng trọng số là sai khi mô tả phân bố tất cả requests. Lưu histogram/latency samples có trọng số để tổng hợp đúng, hoặc báo p99 theo từng time window riêng.

### 14.3. Phân loại latency theo đường đi

```text
HTTP end-to-end
 ├── inbound queue
 ├── Java validation, business logic
 ├── Redis client pending queue
 │    ├── encode/serialize
 │    ├── network RTT/TLS
 │    ├── Redis server execute
 │    └── decode/deserialization
 ├── database if cache miss
 └── response encoding/egress
```

Không trừ `Redis SLOWLOG duration` khỏi HTTP latency để suy ra mạng chính xác: SLOWLOG đo **thời gian server thực thi command**, không gồm mọi queue/network/client cost và có threshold/sampling đặc thù.

### 14.4. Timeout phải được tính vào SLO

Nếu request timeout sau 200 ms, không được bỏ nó khỏi latency samples rồi chỉ tính p99 trên requests thành công. Báo riêng success latency distribution **và** timeout/error rate, cùng số requests scheduled/started. Nếu muốn metric “time until failure”, ghi thời gian timeout như một lớp kết quả riêng, tránh gộp tùy tiện vào percentile thành công.

## 15. Phân biệt CPU-limited, network-limited và memory-limited

### 15.1. CPU-limited

Dấu hiệu:

- CPU của một Redis primary/core cao; throughput không tăng khi tăng clients.
- Command latency/tail tăng với các operations tốn CPU.
- `INFO commandstats` cho thấy nhóm lệnh đắt.
- Hot keys/scripts/phạm vi range lớn có thể gây contention.

**Cẩn trọng:** Redis có các cơ chế I/O threads và luồng nền, nhưng nhiều command execution vẫn có chi phí lớn trên luồng xử lý chính; không thể chỉ nhìn tổng CPU thấp trên máy nhiều core rồi suy Redis chưa bão hòa.

### 15.2. Network-limited

Dấu hiệu:

- Byte/s của response tăng nhanh khi thay payload 1 KiB → 100 KiB.
- CPU Redis chưa quá cao nhưng NIC/gateway/TLS saturate.
- Inbound/outbound queue hoặc TCP retransmit tăng.
- Latency tăng khi Java ↔ Redis ở khác AZ/VPC.

Một test chạy client và Redis trên cùng máy qua loopback có thể cho kết quả tốt hơn nhiều so với thực tế cross-AZ với TLS. Cần công bố network topology.

### 15.3. Memory-limited

Dấu hiệu:

- `used_memory` tiến gần `maxmemory`; `evicted_keys` tăng.
- RSS và allocator fragmentation vượt dự tính.
- Full sync/RDB fork làm copy-on-write memory tăng.
- Redis có thể trả lỗi OOM hoặc không chấp nhận một số writes khi memory policy không phù hợp.

Nếu benchmark chỉ đo trong 2 phút trên dataset nhỏ, sẽ khó thấy churn/fragmentation/eviction của steady state nhiều ngày. Thiết kế soak test và scale dataset phù hợp.

### 15.4. Benchmark phải tìm *bottleneck thật*

| Quan sát | Giả thuyết ban đầu | Cách kiểm chứng |
|---|---|---|
| App p99 cao, Redis SLOWLOG yên ắng | Network, queue, GC, connection pool, miss DB | Distributed tracing + Java metrics |
| Một shard Redis CPU cao | Hot key / uneven slot usage | Per-shard key access, traffic distribution |
| Throughput dừng khi response bytes tăng | Network/TLS/serialization | Đo bytes/s, NIC, client CPU |
| Hit rate giảm rồi p99 API tăng | Eviction/TTL wave/DB bottleneck | Cache hit/miss + DB latency |
| p99 tăng lúc AOF rewrite | Persistence resource contention | INFO persistence, disk I/O, fork metrics |
| Tăng clients làm performance tệ | Queue/backpressure/circuit breaker | Concurrency sweep + pending queue |

**Giả thuyết không thay thế chứng cứ**: chỉ tối ưu sau khi có đo riêng từng tầng và lặp lại với workload cố định.

## 16. Redis có những công cụ nào giúp giải thích số liệu?

Không có một lệnh Redis trả “business latency p99 của mọi user”. Phải kết hợp metric Redis với telemetry app.

### 16.1. INFO theo những khía cạnh quan trọng

Trong môi trường lab hoặc tài khoản có quyền quan sát:

```bash
redis-cli -p 16379 INFO stats
redis-cli -p 16379 INFO commandstats
redis-cli -p 16379 INFO memory
redis-cli -p 16379 INFO clients
redis-cli -p 16379 INFO cpu
redis-cli -p 16379 INFO persistence
redis-cli -p 16379 INFO replication
```

Tùy phiên bản Redis sẽ có trường khác nhau. Cần ghi khoảng đo, chuyển **cumulative counters thành rates**, và đo từ từng node khi dùng Cluster:

| Nhóm | Ví dụ field/ý nghĩa | Lưu ý |
|---|---|---|
| stats | `instantaneous_ops_per_sec`, `total_commands_processed` | OPS là commands, không phải HTTP requests |
| stats | `keyspace_hits`, `keyspace_misses` | Cần phân biệt nhóm lệnh/read mode và reset counters |
| stats | `expired_keys`, `evicted_keys` | Cumulative; tính delta và correlate với miss |
| commandstats | `cmdstat_get`, `cmdstat_hgetall` với calls/usec | Redis execution cost, không là end-to-end |
| clients | `connected_clients`, `blocked_clients` | Connection count không phản ánh in-flight demand đầy đủ |
| memory | `used_memory`, `used_memory_rss`, fragmentation | Cân nhắc maxmemory, COW và buffers |
| persistence | Background save/AOF rewrite states/last status | Tìm tail spikes khi maintenance |
| replication | role, replica lag, backlog | Failover/full resync có thể ảnh hưởng |

### 16.2. SLOWLOG đo gì?

```bash
redis-cli -p 16379 SLOWLOG LEN
redis-cli -p 16379 SLOWLOG GET 20
```

SLOWLOG ghi những commands có **thời gian thực thi trên Redis server** vượt ngưỡng cấu hình, không tính toàn bộ network I/O hay thời gian request nằm trong client queue. Không thấy command trong SLOWLOG **không có nghĩa** Redis client latency thấp.

Cần quan tâm:

- Threshold và retention: `slowlog-log-slower-than`, `slowlog-max-len`.
- Commands dài như `HGETALL`/`ZRANGE` rộng/script.
- Các command thường nhanh nhưng bị queue phía client không xuất hiện.
- Không ghi mọi raw key/payload có dữ liệu nhạy cảm vào ticket/log chia sẻ.

### 16.3. LATENCY MONITOR và latency doctor

Redis có latency monitoring subsystem để ghi nhận một số **sự kiện latency bên trong server** (phụ thuộc cấu hình threshold):

```bash
redis-cli -p 16379 LATENCY LATEST
redis-cli -p 16379 LATENCY DOCTOR
redis-cli -p 16379 LATENCY HISTOGRAM
```

Tùy phiên bản Redis, `LATENCY HISTOGRAM` có thể không khả dụng trên bản cũ; đây là command cung cấp histogram latency theo command đã instrument trong Redis, **không thay cho client histogram**. `LATENCY DOCTOR` mô tả sự kiện đã được latency monitor thu thập; nếu threshold chưa bật/có metric, kết quả có thể không đầy đủ.

### 16.4. redis-cli --latency và --intrinsic-latency

Có thể dùng `redis-cli --latency` để đo PING round-trip qua Redis connection trong một thời gian. `--intrinsic-latency` là công cụ đánh giá **độ trễ nội tại scheduling của môi trường máy chạy** (và có thể chiếm CPU); không phải bài test throughput Redis hay p99 của HTTP.

Chạy trên môi trường lab/host được phép, giới hạn thời gian, ghi lại đường network và process placement. **Không** lấy kết quả loopback PING rồi đại diện cho data-heavy HMGET hoặc cross-AZ traffic.

### 16.5. Vì sao không nên dùng MONITOR làm công cụ đo chính?

`MONITOR` xuất luồng commands server nhận được và có thể gây overhead đáng kể, chứa key/payload nhạy cảm, thay đổi chính hệ đang đo. Không dùng thường xuyên trên production để suy traffic mix. Ưu tiên telemetry từ ứng dụng và metrics/commandstats phù hợp; nếu cần MONITOR cho một ca chẩn đoán, phải có phạm vi, quyền, TTL và cơ chế bảo vệ dữ liệu.

## 17. redis-benchmark hữu ích ở đâu và không đủ ở đâu?

`redis-benchmark` là công cụ **microbenchmark Redis commands**. Nó hữu ích để đo đường cơ sở, so sánh connection/TLS/pipeline/payload trên cùng môi trường, nhưng không tự dựng được toàn bộ business journey.

### 17.1. Một lab chỉ kiểm tra command path

**Chỉ trên Redis lab riêng** tại 127.0.0.1:16379, có thể chạy:

```bash
redis-benchmark -h 127.0.0.1 -p 16379 -t get,set -n 20000 -c 50 -d 1024 -q
```

Ý nghĩa điển hình:

- `-h`/`-p`: Redis endpoint.
- `-t get,set`: chọn nhóm command built-in test.
- `-n 20000`: số requests cho mỗi loại test trong bộ benchmark (xem semantics của bản công cụ đang dùng).
- `-c 50`: 50 concurrent clients benchmark.
- `-d 1024`: dữ liệu/payload test cỡ 1024 bytes ở những bài test áp dụng.
- `-q`: định dạng kết quả gọn.

**Không kết luận** kết quả của `GET/SET` kích thước 1 KiB với 50 clients là năng lực HGETALL/ZRANGE/XADD cùng SQL miss path của ứng dụng.

### 17.2. Pipeline depth là biến riêng

```bash
redis-benchmark -h 127.0.0.1 -p 16379 -t get,set -n 20000 -c 50 -d 1024 -P 16 -q
```

`-P 16` bật pipelining depth 16 theo công cụ. Throughput thường có thể tăng so với `-P 1`, nhưng test **khác điều kiện concurrency/in-flight work** và không phản ánh ứng dụng nếu Java code thật không dùng pipeline. Cần đặt cả p99 và memory/queue beside throughput.

### 17.3. Key randomization có thể làm thay hit rate

`redis-benchmark` có các tùy chọn random key (chẳng hạn `-r` với các bài test phù hợp). **Đừng** chạy random GET trên keyspace chưa preload rồi gọi đó là “cache hit test”: phần lớn GET có thể trả nil, ít bytes và nhẹ hơn nhiều so với hit trả JSON thực.

Muốn benchmark cache hit, preload đúng keyspace/payload và xác minh hit ratio trong measurement window. Muốn benchmark miss, phải mô phỏng **DB + SET** và business response, không chỉ Redis GET nil.

### 17.4. redis-benchmark không phải open-loop business generator

Trên nhiều cấu hình, `redis-benchmark` duy trì một tập clients gửi lệnh liên tục, nên offered rate phụ thuộc khả năng hoàn tất; công cụ cũng không biết think time, journey, conditional misses hay source of truth. Dùng nó cho microbench, rồi dùng load tool kịch bản API có hỗ trợ arrival schedule như k6/Gatling/JMeter hoặc harness riêng để kiểm tra end-to-end.

Khi dùng một tool khác, phải xác minh **mode phát tải thực sự** của script: có tool hỗ trợ cả closed-loop và open-loop tùy executor/config, không thể suy ra chỉ từ tên tool.

### 17.5. Bảng phân biệt phép đo

| Câu hỏi | redis-benchmark đơn giản | API/business load test |
|---|---|---|
| GET nhỏ tối đa được bao nhiêu QPS? | Phù hợp đo đường cơ sở | Có thể đo gián tiếp |
| Cache miss làm DB nghẽn không? | Không | **Có**, nếu mô hình đủ thực |
| Java serialization/circuit breaker có bị chậm? | Không | Có |
| Redis Cluster MOVED khi failover? | Phải cấu hình riêng, không tự đủ | Có, với Cluster-aware app thật |
| User journey qua nhiều endpoints? | Không | Có |
| SLO end-to-end HTTP p99? | Không | **Có** |
| Tác động pipeline depth? | Có, nhanh gọn | Có nếu áp dụng đúng client workload |
| Tải chéo AZ với TLS và data sizes thật? | Có thể tùy hạ tầng | Có thể và phản ánh hệ thống hơn |

## 18. Instrument ứng dụng Java để đo end-to-end và Redis spans

Trong nền tảng Java dùng Lettuce/Jedis/Spring Data Redis, latency được nhìn thấy tại service thường gồm **pool/queue wait, encode/decode, event loop, network, Redis processing và callback scheduling**. Không thay metric này bằng số liệu commandstats trên Redis.

### 18.1. Mẫu đo bằng System.nanoTime()

```java
import java.util.concurrent.TimeUnit;

// Ví dụ phương thức giả định bên trong service:
String loadCourse(String courseId) {
    long startedNanos = System.nanoTime();
    boolean success = false;
    try {
        String value = redisCommands.get("cache:course:" + courseId);
        success = true;
        return value;
    } finally {
        long elapsedNanos = System.nanoTime() - startedNanos;
        metrics.recordRedisLatency(
                "GET",
                TimeUnit.NANOSECONDS.toMicros(elapsedNanos),
                success);
    }
}
```

**Đây là đoạn mã ghép vào một class có sẵn**, không phải một file Java standalone biên dịch ngay: `redisCommands` và `metrics` do dự án định nghĩa. Nên dùng clock đơn điệu `System.nanoTime()` để đo duration thay vì lấy chênh lệch wall-clock timestamps. Đoạn mẫu có một giới hạn cố ý: khi timeout/exception, flag `success=false`; hệ đo thực cần phân loại lỗi chi tiết.

Nếu code async/reactive, **đặt end timestamp khi completion/callback cuối cùng hoàn tất**, không chỉ khi command future được tạo. Nếu chỉ đo:

```java
long start = System.nanoTime();
var future = asyncCommands.get(key);
metrics.record(System.nanoTime() - start); // SAI: mới đo thời gian submit.
```

thì con số sẽ rất nhỏ ngay cả khi Redis mất hàng trăm ms mới trả kết quả.

### 18.2. Pseudocode đo async completion

```java
long startNanos = System.nanoTime();
var future = asyncCommands.get(key);

future.whenComplete((value, error) -> {
    long latencyNanos = System.nanoTime() - startNanos;
    redisMetrics.record(
        "GET", latencyNanos, error == null, classify(error));
});
```

Đây cũng là **đoạn minh họa**, không định nghĩa các biến/đối tượng đo. Đảm bảo callback không thực hiện I/O blocking làm nghẽn thread của Redis client. Dùng tracing framework như OpenTelemetry và Micrometer (khi phù hợp) để liên kết HTTP span, Redis span và DB span, có sampling/budget bảo vệ overhead quan sát.

### 18.3. Không gắn key và userId làm metric label

**Không nên**:

```text
redis_latency{key="session:student:real-id-234",user="234"}
```

Vì có thể làm lộ dữ liệu và tăng cardinality vô hạn. Nên dùng label như:

```text
redis_command_latency{command="GET",data_family="course_cache",result="hit"}
redis_command_latency{command="HGET",data_family="profile",result="ok"}
redis_command_latency{command="XADD",data_family="events",result="error"}
```

Nếu cần phân tích hot keys, dùng quy trình diagnostic được phê duyệt, hash/anonymize và tổng hợp top-N; không xuất raw key PII trong dashboard.

### 18.4. Phân loại lỗi theo tầng

| Nhóm | Ví dụ | Cần đo |
|---|---|---|
| Network | TCP reset, connection timeout, DNS/TLS | Duration, reconnect count |
| Redis server | OOM, READONLY, CLUSTERDOWN, TRYAGAIN | Error type, node/shard |
| Application | Serialization, invalid payload, GC stall | Java exception, GC, CPU |
| Pool/backpressure | Queue timeout, pending command rejected | Pending queue length, saturation |
| DB fallback | Cache miss, DB timeout | Miss ratio, DB latency |
| Unknown write result | Lệnh write có thể đã chạy trước disconnect | Count cần đối soát/idempotency |

Một HTTP 500 do DB query sau cache miss **không nên** bị quy hết thành “Redis GET chậm”; đồng thời một Redis GET trả nil cực nhanh không chứng minh toàn bộ HTTP response nhanh.

## 19. Redis Cluster/Sentinel khiến workload phải đo theo node/shard

Trong Cluster, các keys được định tuyến theo hash slot. Tổng 100.000 commands/s có thể không phân bố đều trên ba primaries:

```text
Primary A: 72.000 commands/s   <-- hot shard
Primary B: 18.000 commands/s
Primary C: 10.000 commands/s
```

Nếu report chỉ hiển thị average CPU của ba nodes, có thể không nhìn thấy A đã bão hòa.

### 19.1. Phân nhóm traffic theo shard/slot ownership

Theo dõi:

- command rate, client bytes/sec và CPU của **từng primary**;
- p95/p99 Redis client latency chia theo **key family/shard**;
- hot keys, lớn/khó xử lý và số records/fields;
- `MOVED`/`ASK`, topology refresh trong migration/failover;
- replica read lag và read preferences;
- cluster bus traffic nếu Pub/Sub global hoặc topology changes làm tăng tải.

Không tạo Prometheus label theo **mỗi hash slot cho mọi request** nếu cardinality quá lớn; gom theo shard/slot range và các nhóm được kiểm soát.

### 19.2. Khi shard failover

Một phép đo peak steady-state khác hoàn toàn khi Primary A chết và Replica A được promote:

1. Các lệnh tới A có thể timeout/READONLY/MOVED/CLUSTERDOWN.
2. Client topology cache cần refresh/reconnect.
3. Retry traffic có thể dồn vào new primary.
4. Replica vừa promote có thể đang phục vụ tăng gấp đôi tải so với trước.
5. Cross-AZ path/RTT thay đổi.
6. SLO có thể chỉ vi phạm trên nhóm keys thuộc slots A.

Vì vậy nên có phép đo **steady peak** và **peak + failover** riêng, đo RTO client, unknown writes, replica lag, error budget. Đừng hứa RPO=0 chỉ vì cluster tự bầu primary mới: replication mặc định bất đồng bộ.

### 19.3. Khi benchmark trên Sentinel

Sentinel chủ yếu điều phối primary discovery/failover cho một nhóm primary–replica. Trong bài test, đo thời gian client chuyển sang endpoint primary mới, lỗi `READONLY` và topology refresh, không chỉ tốc độ lệnh GET khi ổn định. Client dùng Sentinel-aware connector khác với Cluster-aware connector.

## 20. Persistence, replication và các nhiệm vụ nền

### 20.1. RDB snapshot và fork/copy-on-write

Tùy phiên bản/config, `BGSAVE` và các quá trình snapshot có thể phát sinh fork, copy-on-write memory, I/O đĩa và áp lực CPU. Với dataset lớn và tỷ lệ write cao, p99 Redis có thể tăng trong giai đoạn này.

**Cần chạy test ở ít nhất hai điều kiện** nếu production sử dụng snapshot:

- Steady workload không đúng vào thời gian snapshot.
- Cùng workload nhưng snapshot/rewrite thực sự diễn ra.

Không tắt persistence để đạt benchmark cao rồi so với production bật AOF/RDB mà không nêu khác biệt.

### 20.2. AOF fsync và rewrite

```text
appendonly yes
appendfsync everysec
```

Đây là ví dụ chính sách AOF thường gặp, **không phải khuyến nghị tuyệt đối**. Tùy nhu cầu durability, `appendfsync always/everysec/no` có đánh đổi chi phí và rủi ro mất dữ liệu. Kết quả thử AOF disabled không đại diện trực tiếp cho deployment bật AOF.

Theo dõi:

```text
aof_enabled
aof_rewrite_in_progress
aof_last_bgrewrite_status
rdb_bgsave_in_progress
rdb_last_bgsave_status
used_memory_rss
disk_io/utilization
```

Field có thể thay đổi theo phiên bản; cần ghi thời gian và correlate với latency spikes.

### 20.3. Full replication resync

Khi replica bị mất kết nối lâu rồi reconnect mà backlog không đủ, primary có thể phải full sync. Việc gửi snapshot lớn/áp dụng writes trong lúc sync làm thay đổi network, memory và CPU. Một benchmark “hai Redis nodes online ổn định” có thể bỏ qua tải đặc trưng này.

Kịch bản performance nên có:

- baseline với replica đã sync;
- network ngắt ngắn rồi partial resync;
- full resync có kiểm soát trong môi trường staging;
- failover/promotion nếu production có Sentinel/Cluster.

**Không gây mất replica hoặc ép full sync trên Redis production chỉ để đo**. Thực hiện theo runbook môi trường thử nghiệm và ngân sách tài nguyên cụ thể.

### 20.4. Redis Streams và pub/sub

Streams `XADD/XREADGROUP/XACK` có chi phí lưu dữ liệu, consumer group state và trimming. Pub/Sub fan-out tạo network traffic theo số subscribers và không có durable backlog. Benchmark chỉ chạy `PUBLISH` không đại diện cho bài toán Streams cần ACK/retry và xử lý business logic.

Khi module có cả Strings, Hash, Set, Sorted Set, Streams, cần **giữ đúng data structure của nghiệp vụ** trong workload thay vì thay tất cả bằng GET/SET chỉ để dễ phát tải.

## 21. Benchmark có hệ đối chứng để biết tối ưu có thực sự hiệu quả

### 21.1. Đặt giả thuyết có thể bác bỏ

Ví dụ:

> Thay `HGETALL profile` bằng `HMGET profile name avatar level` giúp giảm số byte trả về ít nhất 70% và giảm p99 HTTP profile endpoint ít nhất 20% ở peak workload, không thay đổi business response.

Thiết kế:

1. **A (baseline):** API dùng HGETALL; payload/response như production.
2. **B (candidate):** API dùng HMGET; vẫn trả cùng fields cần cho UI.
3. **Cùng workload:** offered QPS, Zipf keys, Hash field cardinality, TLS/zone, cache/data state và duration.
4. **Metrics:** Redis command p99, HTTP p99, bytes/s, CPU, error và DB calls.
5. **Decision:** chỉ công nhận cải thiện nếu latency thực giảm có ý nghĩa ở p99 và không làm tăng errors/tác dụng phụ.

Không so A chạy cold cache với B chạy warm cache rồi ghi cải thiện thuộc về code.

### 21.2. Một tối ưu có thể cải thiện throughput nhưng làm xấu p99

Ví dụ pipeline depth 1 → 64:

```text
Throughput 20k -> 75k commands/s
p99 8 ms -> 45 ms
```

Nếu mục tiêu nghiệp vụ là p99 dưới 20 ms, B **thất bại** dù throughput cao hơn. Đánh giá đa mục tiêu phải căn cứ SLO đã định, không chọn kết quả đẹp nhất theo một chỉ số.

### 21.3. Xác định yếu tố nhiễu

| Yếu tố | Cách kiểm soát |
|---|---|
| JIT/GC, cache warm | Warmup tương đương, đo GC, giữ phân bố dữ liệu |
| Noisy neighbor trong cloud | Nhiều lần chạy, host/instance tương đương |
| AOF rewrite hoặc backup tự động | Ghi nhận trạng thái; lặp kịch bản tương đương |
| Network hop/TLS khác nhau | Giữ topology và cấu hình bảo mật |
| Load generator bị bão hòa | Đo generator CPU, schedule miss, NIC |
| Redis version khác | Chỉ thay version nếu đó là biến cần so |
| Dataset cardinality khác | Preload cùng seed/size, cùng TTL |
| Retry policy khác | Giữ policy hoặc báo riêng chi phí change |

### 21.4. Báo phạm vi kết luận

Một kết quả đúng cần mô tả:

> “Trên Redis 7.x standalone lab, dataset 2 GiB, warm cache, 80% GET và 20% HGET, p99 client-side 4 ms tại 4.000 requests/s, không có AOF rewrite hay failover, trong 30 phút; không suy ra kết quả cho production 3-AZ Cluster có TLS và Streams.”

**Không phải mọi phép đo đều cần mô phỏng toàn bộ production**, nhưng phải nêu được nó đại diện điều gì và chưa đại diện điều gì.

## 22. Mẫu workload specification có thể tái lập

Thay vì gửi cho nhóm kiểm thử một dòng “benchmark Redis 10k QPS”, hãy dùng một bản đặc tả có version:

```yaml
workload_id: learning-course-peak-v1
environment: staging-isolated
entrypoint: http-api
arrival:
  model: open-loop
  rate_per_second: 2000
  duration_minutes: 30
  warmup_minutes: 10
  spike_multiplier: 2
mix:
  course_page: 0.45
  profile_read: 0.20
  leaderboard_read: 0.10
  progress_update: 0.15
  notification_read: 0.05
  event_publish: 0.05
dataset:
  key_cardinality: 1500000
  payload_profile: synthetic-histogram-v1
  access_distribution: zipf-calibrated
  ttl_profile: ttl-with-jitter-v1
  initial_cache_state: warm
  target_cache_hit_ratio: 0.90
topology:
  redis_mode: cluster
  primary_shards: 3
  replica_per_primary: 1
  tls: true
  client_placement: same-region-cross-az
redis_client:
  implementation: lettuce
  routing: cluster-aware
  retry_policy: bounded-classified
measurement:
  report: [http_p50, http_p95, http_p99, http_errors,
           redis_p99_by_family, miss_rate, node_cpu,
           shard_bytes_out, offered_vs_completed]
acceptance:
  http_p99_ms_max: 200
  http_error_rate_max: 0.001
  redis_data_loss_acceptable: false_for_authoritative_workflows
```

Đây là **mẫu đặc tả hướng dẫn**, không phải schema mặc định của k6/JMeter hoặc một file cấu hình Redis. Những trường như `synthetic-histogram-v1`, `false_for_authoritative_workflows` là định danh/policy do nhóm tự xây, không phải keywords được một load tool nào chắc chắn hiểu.

### 22.1. Những trường bắt buộc để tái lập

| Nhóm | Điều cần ghi |
|---|---|
| Công cụ | Phiên bản generator, code/script commit, seed RNG |
| Redis | Phiên bản, modules, standalone/Sentinel/Cluster, persistence |
| Client | Java runtime/JVM flags, Lettuce/Jedis version, pool/codec |
| Hạ tầng | CPU/RAM, NIC, disk class, AZ, TLS, container limits |
| Dataset | Cardinality, payload distribution, TTL, eviction, working set |
| Arrival | Open/closed, rate, think time, ramp/spike, concurrency cap |
| Thời gian | Warmup, measurement duration, clock/timezone, run IDs |
| Quản lý dữ liệu | Synthetic/anonymous; test key prefixes; cleanup |
| SLO | Percentile/error/throughput/headroom cần đạt |
| Failure | Có/không failover, replica resync, persistence background |

Với key cardinality và Zipf, có thể giữ pseudo-random seed cố định để phép đo có tính tái lập. Khi so sánh candidate A/B, không để một bên vô tình nhận nhiều hot keys hơn chỉ vì seed khác.

### 22.2. Mẫu ma trận thử nghiệm

| Run | Load | Cache | Persistence | Topology | Kỳ vọng |
|---|---|---|---|---|---|
| R1 | 0,5 × peak | warm | như prod | healthy | Baseline |
| R2 | 1,0 × peak | warm | như prod | healthy | Đạt SLO |
| R3 | 1,5 × peak | warm | như prod | healthy | Headroom |
| R4 | 1,0 × peak | cold | như prod | healthy | DB fallback |
| R5 | 1,0 × peak | TTL wave | như prod | healthy | Stampede control |
| R6 | 1,0 × peak | warm | AOF rewrite | healthy | Maintenance tail |
| R7 | 1,0 × peak | warm | như prod | một replica resync | Resource budget |
| R8 | 1,0 × peak | warm | như prod | primary failover | Client RTO/RPO |

Không nhất thiết chạy toàn bộ mọi tổ hợp; ưu tiên các kịch bản có xác suất/thiệt hại cao theo nhu cầu sản phẩm.

## 23. Đọc kết quả và đưa ra quyết định capacity có căn cứ

### 23.1. Mẫu bảng báo cáo một workload (số giả định)

Giả sử yêu cầu business: peak 2.000 req/s, HTTP p99 không quá 200 ms, error rate dưới 0,1%; vẫn có headroom khi peak tăng thêm 30%.

| Offered req/s | Completed req/s | HTTP p50 | HTTP p95 | HTTP p99 | Error | Nhận định |
|---:|---:|---:|---:|---:|---:|---|
| 1.000 | 997 | 32 ms | 85 ms | 130 ms | 0,05% | Đạt mục tiêu |
| 1.500 | 1.495 | 36 ms | 95 ms | 158 ms | 0,06% | Đạt mục tiêu |
| 2.000 | 1.989 | 45 ms | 124 ms | 190 ms | 0,09% | Đạt sát ngưỡng |
| 2.400 | 2.350 | 70 ms | 220 ms | 410 ms | 0,8% | Vi phạm p99/errors |
| 3.000 | 2.450 | 115 ms | 600 ms | 1.500 ms | 6% | Hệ bão hòa |

**Dữ liệu trong bảng được dựng để minh họa, không phải kết quả benchmark thực**. Việc offered, completed và error không khớp từng số không phải phép tính tỉ lệ lỗi từ bảng; phải ghi thêm scheduled-but-not-started, in-flight và timeouts, đồng thời định nghĩa rõ mẫu số trước khi phân tích. Nếu bảng chứa hai định nghĩa throughput khác nhau, cần sửa thống nhất trong báo cáo thực.

Kết luận đúng **không** phải “Redis tối đa 2.450 QPS”: completed req/s đo ở HTTP/API, và ở 3.000 offered req/s hệ đang trả error/tail rất lớn. Tại 2.000 req/s hệ vừa đạt p99 nhưng **chưa chứng minh chịu được +30% spike**; cần tăng headroom hoặc điều chỉnh SLO/architecture rồi thử lại.

### 23.2. Xác nhận giới hạn đo nằm ở đâu

Trước khi đổ lỗi cho Redis:

1. Generator có tạo đủ offered arrivals?
2. CPU/NIC của generator có còn headroom không?
3. Java request queue, GC, connection pool, pending commands có bị nghẽn?
4. Redis server execution p99 trên từng node có xấu đi?
5. Network TLS/RTT/retransmits có tăng?
6. Tỷ lệ cache miss, DB latency và TTL expiry có thay đổi?
7. Redis AOF/RDB/replica sync có chạy đúng lúc p99 tăng?
8. Nếu Cluster, một shard có hot key hoặc chuyển slot không?

Một quyết định capacity tốt luôn đi kèm **bottleneck hypothesis và dữ liệu loại trừ các nguyên nhân khác**, không chỉ một biểu đồ Redis OPS.

### 23.3. Xác định vùng vận hành an toàn

Khả năng phục vụ không phải một con số bất biến. Cần chọn **safe operating region**:

```text
0 -> load A: tốt, headroom lớn
     load B: vẫn đạt SLO, còn headroom
     load C: sát ngưỡng p99 / queue tăng
     load D: p99 vượt SLO, retry tăng
     load E: saturation, error lớn
```

Nếu peak kinh doanh dự kiến ở C, cấu hình này **không đủ an toàn** dù ở trạng thái khỏe còn trả 200 OK. Khi một replica bắt đầu resync hoặc AZ giảm capacity, C có thể trở thành D/E. Capacity planning phải tính **failure state**, không chỉ healthy state.

### 23.4. Biên bản thử nghiệm cần những phần nào?

| Phần báo cáo | Nội dung cần có |
|---|---|
| Goal | Business request, peak, SLO và hành vi quan trọng |
| Workload | Tỷ lệ journey, Redis commands, hot keys, payload, TTL, miss |
| Environment | Hạ tầng, phiên bản, client, TLS, persistence, replicas |
| Method | Open/closed, offered rate, warmup, duration, seeds, repeats |
| Evidence | Histograms, error breakdown, bytes/s, CPU/GC, server metrics |
| Anomalies | Generator saturation, failures, noisy neighbor, data drift |
| Conclusion | Đạt/chưa đạt từng SLO; giới hạn áp dụng |
| Next actions | Tối ưu cần làm, cách tái kiểm, người phụ trách |

Không chỉ đưa ảnh dashboard không kèm traffic profile: một biểu đồ p99 5 ms thiếu command mix và dataset không đủ cho người khác tái lập hoặc tin kết luận.

## 24. Bài thực hành và bài tập ứng dụng

Các bài dưới đây dùng **tình huống/giá trị giả định** hoặc Redis lab độc lập. Chúng không yêu cầu chạy stress test trên Redis production. Chỉ thực hiện lệnh gây tải khi có quyền trên môi trường cô lập, với thời gian và ngân sách CPU/memory đã giới hạn.

### Bài 1 — Tính command fan-out

Một API có 1.500 requests/s. Mỗi request gọi 2 GET và 1 HGET. Có 20% request miss và mỗi miss tạo 1 SET.

**Yêu cầu:** tính command rate trước retry.

**Đáp án:** GET=3.000/s, HGET=1.500/s, SET=300/s; tổng **4.800 commands/s**, không phải 1.500. Số lượng DB calls do miss phải tính riêng.

### Bài 2 — Tính số session keys đang sống

Trung bình 200 session keys mới/s, TTL=900 s; giả sử steady-state và không gia hạn TTL.

**Đáp án:** khoảng `200 × 900 = 180.000` keys đang tồn tại. Nếu TTL được reset mỗi request, mô hình cần thay đổi.

### Bài 3 — So sánh hai kịch bản cache

Nhóm A preload đủ keys để GET hit 100%; nhóm B dùng keyspace chưa preload và GET miss 100%.

**Yêu cầu:** có được so throughput của hai nhóm và chọn cách nhanh hơn cho sản phẩm không?

**Đáp án:** không; tải response bytes và miss-path khác nhau. Muốn đại diện nghiệp vụ phải mô phỏng tỷ lệ hit/miss thực cùng DB fallback.

### Bài 4 — Tại sao p99 HTTP cao dù Redis GET nhanh?

Ở peak, Redis client GET p99=5 ms nhưng HTTP p99=350 ms; cache hit rate giảm từ 95% xuống 60%; DB p99 tăng 500 ms.

**Đáp án:** có khả năng miss-path/DB đang chi phối HTTP tail. Kiểm tra cache miss timeline, TTL/evictions, DB query latency; không chỉ tối ưu GET.

### Bài 5 — Nhận diện hot shard

Redis Cluster có 3 primary; commands/s là 50.000, 10.000 và 10.000. Tổng 70.000.

**Yêu cầu:** vì sao average 23.333 commands/s/node có thể đánh lừa?

**Đáp án:** một primary gánh hơn 70% traffic, có thể bão hòa dù hai primary khác rảnh. Đo CPU/p99 và phân bố keys ở từng shard.

### Bài 6 — Phân biệt 100 virtual users với 5.000 arrivals/s

Generator closed-loop với 100 users, mỗi request mất trung bình 200 ms và không think time.

**Yêu cầu:** throughput gần đúng cao nhất theo giả định tuần tự mỗi user?

\[
100/0{,}2=500\ \text{requests/s}
\]

**Đáp án:** khoảng 500/s trong điều kiện lý tưởng, khác hẳn open-loop 5.000 arrivals/s. Với think time, throughput còn giảm.

### Bài 7 — Coordinated omission

Generator dự kiến 200 requests/s nhưng bị blocking một giây và chỉ ghi nhận request đang chạy.

**Yêu cầu:** điều gì bị bỏ khỏi histogram và vì sao?

**Đáp án:** nhiều request **đáng ra đến** trong lúc blocking không được phát/đo. Dùng scheduled timestamps, theo dõi missing arrivals và đo từ thời điểm dự kiến.

### Bài 8 — Percentile không thể cộng tùy ý

Một request gọi Redis và DB. Redis p99=40 ms; DB p99=120 ms.

**Yêu cầu:** HTTP p99 có phải luôn =160 ms không?

**Đáp án:** không. Phân phối tổng và tương quan giữa hai span quyết định p99; đo full request histogram, không cộng percentile độc lập.

### Bài 9 — Pipeline tradeoff

Tại concurrency=64, pipeline=1 được 20.000 commands/s, p99=8 ms. Pipeline=16 đạt 50.000 commands/s, p99=35 ms. SLO Redis p99 phải dưới 20 ms.

**Đáp án:** cấu hình pipeline=16 **không đạt SLO**, dù throughput tăng. Nếu product cho phép batching khác, phải điều chỉnh benchmark cho đúng request semantics.

### Bài 10 — Thử redis-benchmark có kiểm soát

Trên Redis lab riêng, so sánh:

```bash
redis-benchmark -h 127.0.0.1 -p 16379 -t get,set -n 10000 -c 20 -d 512 -q
redis-benchmark -h 127.0.0.1 -p 16379 -t get,set -n 10000 -c 20 -d 512 -P 8 -q
```

**Yêu cầu:** ghi QPS/latency và nêu những yếu tố được giữ cố định.

**Đáp án định hướng:** endpoint, dataset ban đầu, payload, client count, iterations và máy phát tải phải tương đương; biến chủ đích là pipeline depth. Không suy ra API production đạt throughput tương ứng.

### Bài 11 — Đọc Redis INFO

Trong một khoảng 60 giây, `evicted_keys` tăng từ 1.000 lên 4.000; `keyspace_misses` tăng từ 100.000 lên 142.000.

**Yêu cầu:** tính evictions/s và misses/s trung bình trong khoảng.

**Đáp án:** (4.000−1.000)/60=50 evictions/s; (142.000−100.000)/60=700 misses/s. Đối chiếu thêm hits và business QPS trước khi kết luận cause.

### Bài 12 — AOF rewrite gây tail spike

HTTP p99 tăng đồng thời `aof_rewrite_in_progress=1`, disk I/O bão hòa và Redis SLOWLOG có thêm commands chậm.

**Yêu cầu:** đưa giả thuyết và bài test đối chứng.

**Đáp án:** contention do persistence là ứng viên; chạy A/B cùng workload/dataset với/không trong giai đoạn rewrite, đo CPU/disk/Redis latency, không tắt AOF ở production chỉ để tối ưu một biểu đồ.

### Bài 13 — Thử failover

Primary mới đã promote ở T+8 giây, Java ghi thành công ở T+22 giây.

**Yêu cầu:** client recovery time là bao nhiêu? Chẩn đoán phần chênh?

**Đáp án:** 22 giây tính từ lỗi; 14 giây sau promotion có thể thuộc topology refresh, connect/TLS, pool/stale sockets, backoff. Đo actual events thay vì đoán.

### Bài 14 — Chọn một tối ưu có thể chứng minh

Giả thuyết: chuyển trang hồ sơ từ HGETALL 100 fields sang HMGET 5 fields sẽ giảm response bytes và HTTP p99.

**Yêu cầu:** thiết kế biến độc lập, biến giữ cố định và acceptance criteria.

**Đáp án:** thay đúng command/payload selection; giữ key distribution/Hash sizes/offered load/TLS/cache; đo response bytes, command + HTTP p99, error, client CPU. Không chấp nhận nếu business response thiếu thông tin hoặc lỗi tăng.

### Bài 15 — Đọc bảng kết quả bão hòa

Ở offered rate 2.000/s có p99=190 ms, error=0,09%; ở 2.400/s p99=410 ms, error=0,8%; product yêu cầu peak 2.000/s và tăng đột biến 30% (2.600/s) vẫn đạt SLO p99 200 ms.

**Đáp án:** kết quả hiện tại **không đạt yêu cầu headroom**, cần tối ưu hoặc mở rộng rồi benchmark lại ở 2.600/s và các failure states. Không gọi 2.400 completed throughput là capacity an toàn.

### Bài 16 — Xây kịch bản thực tế gồm Redis Streams

Ứng dụng xử lý 500 events/s qua `XADD` và consumer group, mỗi event cần ACK và có retry khi worker crash.

**Yêu cầu:** vì sao benchmark chỉ đo 500 XADD/s không đủ?

**Đáp án:** phải thêm `XREADGROUP`, `XACK`, pending/reclaim, payload sizes, worker processing latency, retry/duplicates và backlog growth; XADD throughput không bằng business events hoàn tất.

### Bài 17 — Kiểm tra workload generator

Target open-loop 8.000 requests/s nhưng generator CPU 100%, thực chỉ tạo 5.000/s. Redis CPU 40%.

**Đáp án:** test **invalid để kết luận Redis chịu 8.000/s**. Tăng capacity generator/chia nhiều load nodes, kiểm tra clock/scheduled starts rồi chạy lại.

### Bài 18 — Load nhiều AZ

Benchmark loopback GET p99 0,5 ms; Java production kết nối TLS xuyên AZ và trả GET p99 8 ms.

**Yêu cầu:** có mâu thuẫn không?

**Đáp án:** không. Khác network RTT/TLS/client codec/queue/placement. Cần mô phỏng topology production trước khi dùng kết quả cho SLO.

### Bài 19 — TTL expiry wave

100.000 cache keys được tạo gần cùng lúc với TTL=300 s, học viên mở trang cùng thời điểm expiry.

**Đáp án:** có thể tạo miss storm/DB load. Thử jitter TTL, refresh ahead, single-flight/cache stampede protection ở app; đo hit ratio, DB p99 và HTTP p99.

### Bài 20 — Viết đề cương test plan

**Yêu cầu:** lập phép đo cho API course page có 70% cache hit, GET value p99 80 KiB, 10% hot keys chiếm 60% traffic, Redis Cluster 3 primaries + replicas, Java Lettuce, AOF on, peak 3.000 req/s, p99 HTTP tối đa 250 ms.

**Đáp án định hướng:** xác định HTTP→Redis command fan-out, preload key cardinality & Zipf, payload histogram, TTL/miss/DB fallback, open-loop rate và warmup, baseline/peak/spike/failover, metrics HTTP/Redis/DB/Cluster, repeats và SLO gate. Không thể dùng duy nhất `redis-benchmark -t get` để xác nhận.

## 25. Câu hỏi tự kiểm tra

1. Vì sao kết quả GET nhỏ 200.000 ops/s không chứng minh API học tập chịu 200.000 requests/s?
2. Business request rate và Redis command rate khác nhau thế nào?
3. Hãy nêu ba trường hợp HTTP request tạo nhiều hơn một Redis command.
4. Cache miss làm thay đổi command mix và DB workload như thế nào?
5. Tại sao phải đo cả request size lẫn response size?
6. Hai GET có cùng độ phức tạp O(1) có luôn có latency giống nhau không?
7. SLO người dùng và Redis command SLO khác nhau ra sao?
8. Vì sao không cộng p99 Redis và p99 DB để kết luận p99 HTTP?
9. Offered rate khác achieved/completed rate ở điểm nào?
10. Khi load generator không gửi đủ arrival schedule, có thể công bố Redis đạt target rate không?
11. Closed-loop model phù hợp khi nào?
12. Open-loop model phù hợp khi nào?
13. Coordinated omission xảy ra vì cơ chế gì?
14. Vì sao chỉ đo requests đã hoàn thành thành công có thể làm p99 quá đẹp?
15. p99.9 cần chú ý điều gì về số lượng mẫu?
16. Vì sao không lấy trung bình số học p99 từng phút để ra p99 của toàn ngày?
17. Warm cache và cold cache khác nhau về chi phí gì?
18. TTL expiry wave là gì, tác động tới Redis/DB/HTTP ra sao?
19. Khi `HSET` một field của Hash đã có TTL, TTL của key có tự gia hạn không?
20. Little's Law áp dụng trong điều kiện nào và vì sao không dùng p99 thay mean W?
21. Khi tỷ lệ key hot rất cao, benchmark uniform có thể che nút thắt nào?
22. Vì sao thay Zipf alpha tùy ý làm mất tính đại diện?
23. Key cardinality, working set và key creation rate có thể ảnh hưởng memory thế nào?
24. Một Sorted Set có hàng triệu members khác một Sorted Set có 100 members ra sao khi `ZRANGE`?
25. Vì sao chỉ dùng `HGETALL` với Hash nhỏ có thể bỏ qua chi phí Hash production lớn?
26. Pipelining có thể tăng throughput và đồng thời làm p99 xấu đi không?
27. Tăng số Java Redis connections vô hạn có thể gây vấn đề gì?
28. Những điểm đo latency nào nằm trong Java client mà `SLOWLOG` Redis không thấy?
29. `INFO stats instantaneous_ops_per_sec` đo Redis commands hay HTTP requests?
30. Khi tính rate của `evicted_keys` cần làm gì với cumulative counter?
31. `LATENCY DOCTOR` có thay distributed tracing end-to-end không?
32. Tại sao MONITOR trên production có thể làm sai phép đo hoặc lộ dữ liệu?
33. Tùy chọn `-P` của `redis-benchmark` thay đổi đại lượng nào?
34. Tại sao GET random keys chưa preload thường không đại diện cache hit path?
35. Nếu Redis server p99 tốt, nhưng Java HTTP p99 tệ, nên điều tra những lớp nào?
36. Vì sao app cần record latency của Future tại completion thay vì lúc submit?
37. Vì sao không để raw userId/key làm Prometheus label?
38. Khi benchmark Redis Cluster, vì sao phải chia metrics theo primary/shard?
39. Một hot key có tự chia qua nhiều primary chỉ vì thêm Redis Cluster node không?
40. Khi Replica được promote, các loại error/redirect nào Java client có thể thấy?
41. Replication bất đồng bộ có bảo đảm mọi write đã ACK trước failover sẽ tồn tại không?
42. Nếu production bật AOF nhưng benchmark tắt AOF, kết luận nào không hợp lệ?
43. Khi có full replica sync, nguồn tài nguyên nào bị tiêu thụ thêm?
44. Vì sao benchmark PUBLISH không thay được benchmark Streams consumer groups?
45. Một phép thử A/B có thể bị nhiễu bởi cache warm khác nhau thế nào?
46. Khi nào nên dùng nhiều lần chạy/luân phiên thứ tự A-B?
47. “Max throughput” khác “max sustainable throughput thỏa SLO” như thế nào?
48. Tại sao cần capacity headroom cho một AZ/primary lỗi?
49. Khi nào một cache system có thể chấp nhận partial availability mà đơn hàng không thể?
50. Một báo cáo benchmark cần công bố những hạn chế gì để người đọc không suy diễn quá mức?

## 26. Checklist triển khai phép đo theo tải nghiệp vụ

### 26.1. Checklist trước khi chạy

| Nhóm | Điều cần xác nhận |
|---|---|
| **Mục tiêu** | Bài toán business và SLO end-to-end đã viết rõ |
| **Traffic** | Peak/average/burst rates có nguồn chứng cứ |
| **Journey mix** | Tỷ lệ API và Redis command fan-out đúng với code |
| **Distribution** | Uniform/Zipf/hot keys/working set được hiệu chỉnh |
| **Payload** | Request/response sizes p50/p95/p99 đại diện |
| **Dataset** | Cardinality, TTL, eviction policy, key lifetime và initial state |
| **Cache** | Hit/miss ratio; cold vs warm được tách riêng |
| **Client** | Java/Jedis/Lettuce version, codec, pool, async, timeout |
| **Network** | AZ, TLS, DNS, RTT, firewall, Redis ports rõ ràng |
| **Redis topology** | Standalone/Sentinel/Cluster, primary/replica placement |
| **Persistence** | AOF/RDB/snapshot/rewrite giống sản xuất khi cần |
| **Load generation** | Open/closed loop, think time, jitter, offered schedule |
| **Safety** | Lab/staging riêng, dữ liệu synthetic, TTL và cleanup |
| **Observability** | HTTP+Redis+DB metrics, resource snapshots, timestamps |
| **Generator headroom** | CPU/NIC/memory của máy phát tải chưa bão hòa |
| **Run metadata** | Script version, seed, run ID, start/end, owner |

### 26.2. Checklist trong measurement window

```text
[ ] Offered rate khớp target trong khoảng cho phép
[ ] Thống kê cả scheduled, started, completed, failed, dropped requests
[ ] HTTP p50/p95/p99 và Redis command p50/p95/p99 được đo riêng
[ ] Timeout/unknown-result writes được ghi nhận, không loại khỏi báo cáo
[ ] Command mix thực đo gần workload đã định
[ ] Cache hit/miss và TTL churn nằm trong khoảng mục tiêu
[ ] Redis CPU, memory/RSS, network, evictions, slowlog được theo dõi
[ ] Java GC, pool queue, pending commands, codec CPU được quan sát
[ ] Redis Cluster được tách theo primary/shard khi có
[ ] AOF/RDB/replication state được ghi nhận
[ ] Không dùng lệnh quan sát gây tải lớn hoặc làm lộ PII
[ ] Có trace/histogram theo time window để phát hiện spike
```

### 26.3. Checklist sau khi chạy

```text
[ ] Đã lưu workload spec, environment, tool versions và dataset seed
[ ] Không có generator saturation làm mất hiệu lực phép đo
[ ] Đã kiểm tra errors theo loại, không chỉ tỷ lệ tổng
[ ] Đã xác định được p99 và sustained throughput tại peak
[ ] Đã so với SLO và headroom, không chỉ công bố QPS lớn nhất
[ ] Đã xem variation giữa các lần lặp A/B
[ ] Đã kiểm tra effects khi cold cache, maintenance hoặc failover (nếu yêu cầu)
[ ] Đã có giả thuyết bottleneck được chứng minh/bác bỏ
[ ] Đã ghi kết luận PASS/FAIL theo từng tiêu chí và phạm vi áp dụng
[ ] Đã dọn keys/process test chỉ trong phạm vi lab cho phép
```

### 26.4. Bảng lựa chọn đúng công cụ

| Bạn muốn biết | Phương pháp nên dùng |
|---|---|
| GET/SET command path có vấn đề cơ bản không? | `redis-benchmark`/latency microbenchmark trong lab |
| API mở khóa học có chịu giờ cao điểm? | HTTP journey load test + Redis/DB tracing |
| Cache miss gây dồn tải DB? | Cold/mixed cache scenario và DB metrics |
| Hot key/hot shard làm p99 tăng? | Key-distribution workload + per-shard telemetry |
| Tối ưu pipeline depth hữu ích không? | Controlled concurrency/pipeline sweep |
| AOF rewrite làm p99 tăng bao nhiêu? | So cùng workload ở maintenance vs non-maintenance |
| Replica failover kéo dài downtime bao nhiêu? | Fault-injection staging + Java first-success metric |
| Một thay đổi code có thực sự cải thiện không? | A/B repeat runs, seed cố định, SLO gates |
| 10.000 req/s có được đáp ứng thật không? | Open-loop offered schedule, generator validation |
| Hệ chịu được một AZ mất không? | Capacity N-1 + chaos test trong môi trường phê duyệt |

**Kết luận:** Thiết kế phép đo hiệu năng Redis bắt đầu từ **hành trình nghiệp vụ, phân bố thao tác và SLO**, không bắt đầu từ một con số `redis-benchmark`. Phải mô phỏng đúng command fan-out, key cardinality/hot-key, payload, TTL, miss path, arrival schedule, concurrency và điều kiện Redis persistence/replication/Cluster. Đo **end-to-end HTTP**, **Redis client**, **Redis server** và **resource usage** cùng lúc; kiểm tra offered load thực sự được phát, tránh coordinated omission và kết luận theo p99/errors/headroom. Như vậy phép đo mới giúp quyết định tối ưu, mở rộng và triển khai thay vì chỉ tạo kỷ lục QPS thiếu ngữ cảnh.

### Tài liệu tham khảo chính thức và kiến thức nền

- [Redis benchmarking](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/benchmarks/) — lưu ý thiết kế benchmark và dùng redis-benchmark.
- [Redis latency monitoring](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/) — phát hiện sự kiện latency trong Redis.
- [Redis latency troubleshooting](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/) — phân biệt CPU, hệ điều hành, persistence và các nguồn jitter.
- [Redis SLOWLOG](https://redis.io/docs/latest/commands/slowlog/) — thời gian thực thi command bên trong Redis.
- [Redis INFO](https://redis.io/docs/latest/commands/info/) — thống kê client, memory, stats, commandstats, persistence.
- [Redis LATENCY HISTOGRAM](https://redis.io/docs/latest/commands/latency-histogram/) — histogram latency Redis server.
- [Redis MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/) — quan sát memory theo key.
- [Redis performance tuning](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/) — nhóm tài liệu vận hành/hiệu năng.
- [Redis data types](https://redis.io/docs/latest/develop/data-types/) — lựa chọn String, Hash, Set, Sorted Set, Streams.
- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — slots, routing, failover và giới hạn bất đồng bộ.
- [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) và [persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — tài nguyên phục vụ nhân bản và lưu bền.
- [Lettuce](https://redis.io/docs/latest/develop/clients/lettuce/) và [Jedis](https://redis.io/docs/latest/develop/clients/jedis/) — client Java phục vụ thử nghiệm với routing/connection thực tế.
