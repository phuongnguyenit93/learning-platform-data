# Phân tích độ trễ đuôi thay vì chỉ nhìn giá trị trung bình

## 1. Vì sao độ trễ trung bình có thể che giấu một hệ thống cache chậm?

Trong chương **Hiệu năng và chi phí** của module **DATA_CACHING**, mục tiêu không chỉ là tăng cache hit rate hay giảm thời gian đáp ứng trung bình. Một hệ thống cache tốt phải **giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**. Điều này đặc biệt quan trọng với **độ trễ đuôi (tail latency)**: những request chậm hơn phần lớn request còn lại.

Giả sử API `GET /products/{id}/overview` được phục vụ bởi **Caffeine L1**, **Redis L2** và database. Một số request hit L1 gần như tức thì, một số hit L2 phải chờ mạng, còn một nhóm nhỏ miss xuống DB hoặc gặp timeout. Nếu chỉ nhìn thời gian trung bình, sự khác biệt này dễ bị che khuất.

Xét **1.000 request** của cấu hình A:

| Nhóm request | Số lượng | Độ trễ mỗi request | Tổng thời gian |
| --- | ---: | ---: | ---: |
| Hit cache rất nhanh | 949 | 2 ms | 1.898 ms |
| Hit chậm hơn / xử lý thêm | 40 | 15 ms | 600 ms |
| Miss hoặc đợi nguồn rất lâu | 11 | 200 ms | 2.200 ms |
| **Tổng** | **1.000** | | **4.698 ms** |

Trung bình của A:

~~~text
mean(A) = 4.698 ms / 1.000 request = 4,698 ms/request
~~~

Với cách lấy percentile **nearest-rank** (sắp tăng dần, lấy phần tử thứ `ceil(p × N)`):

~~~text
p50(A)  = 2 ms
p95(A)  = 15 ms
p99(A)  = 200 ms
p99.9(A)= 200 ms
~~~

Giả sử cấu hình B phục vụ **cả 1.000 request ở 8 ms**:

~~~text
mean(B) = 8 ms
p50(B)  = 8 ms
p95(B)  = 8 ms
p99(B)  = 8 ms
~~~

**A có trung bình tốt hơn B** (4,698 ms so với 8 ms), nhưng **p99 của A kém hơn B 25 lần**. Nếu endpoint là thao tác mà người dùng chờ liên tục, 11 request ở mức 200 ms trên mỗi 1.000 request có thể tạo trải nghiệm chậm đáng kể dù trung bình trông rất đẹp.

Các con số chỉ là **ví dụ có chủ đích để học cách đọc phân bố**, không phải kết quả benchmark Caffeine/Redis thật. Trong môi trường thực, latency thay đổi liên tục thay vì chỉ có ba mức rời rạc.

**Kết luận đầu tiên:** nếu chỉ dùng `average latency` làm tiêu chí thành công, bạn có thể tối ưu cho số đông nhưng bỏ mặc nhóm request chậm nhất — chính nhóm dễ bị ảnh hưởng bởi network jitter, cache miss, contention, retry và các sự cố phân tán.

## 2. Hiểu p50, p95, p99 và p99.9 đúng cách

### 2.1. Percentile là vị trí trong phân bố

Nếu các độ trễ của N request được sắp từ nhỏ đến lớn:

- **p50 (median)** là ngưỡng mà khoảng 50% quan sát nằm ở hoặc dưới ngưỡng đó.
- **p95** tương ứng với khoảng 95%.
- **p99** tương ứng với khoảng 99%.
- **p99.9** tương ứng với khoảng 99,9%.

Những định nghĩa này mô tả **phân vị** chứ không phải “thời gian trung bình của 1% request chậm nhất”. Chúng cũng không phải giá trị lớn nhất: một hệ thống có p99 = 100 ms vẫn có thể có các request 5 giây hoặc timeout.

### 2.2. Các con số phục vụ những câu hỏi khác nhau

| Chỉ số | Câu hỏi giải đáp | Giới hạn |
| --- | --- | --- |
| Mean | Tổng thời gian xử lý tính trung bình cho mỗi request là bao nhiêu? | Dễ bị kéo bởi outlier, che giấu phân bố |
| p50 | Một request điển hình nhanh tới mức nào? | Không thấy nhóm chậm |
| p95 | Nhóm chậm hơn 95% request có xu hướng ra sao? | Có thể bỏ qua 1–5% rất chậm |
| p99 | Ranh giới của khoảng 1% request chậm nhất là gì? | Cần đủ mẫu, nhạy với cách đo |
| p99.9 | Độ trễ rất hiếm nhưng có thể ảnh hưởng hệ lớn ra sao? | Đòi hỏi rất nhiều mẫu |
| Max | Trường hợp chậm nhất quan sát được là bao nhiêu? | Nhạy với một sự kiện bất thường, không ổn định |
| Timeout/error rate | Có bao nhiêu request **không hoàn tất đúng hạn**? | Không thể suy ra chỉ từ percentile của request thành công |

Khi nói “p99 ≤ 150 ms”, cần xác định **trong khoảng thời gian nào**, cho **những request nào**, **đo từ đâu tới đâu** và timeout được tính ra sao. Không thể so sánh p99 từ client HTTP với p99 chỉ đo thời gian Redis server xử lý lệnh rồi coi chúng cùng phạm vi.

### 2.3. Percentile là thống kê theo cửa sổ

Giả sử có hai phút liên tiếp:

~~~text
Phút 1: tải thấp, gần như toàn bộ L1 hit
Phút 2: Redis failover, phần lớn request fallback DB
~~~

p99 tính chung hai phút có thể khác hẳn p99 của riêng phút 2. Khi cần phát hiện sự cố, đo trên **cửa sổ đủ ngắn** để thấy spike, nhưng cũng đủ mẫu để percentile ổn định. Dùng cửa sổ 1–5 phút để điều tra tức thời và cửa sổ dài hơn cho SLO theo cách đã công bố; không áp đặt một cửa sổ duy nhất cho mọi mục tiêu.

Với N = 1.000 mẫu, ngưỡng p99 nearest-rank dựa vào mẫu thứ 990. Với p99.9, đó là mẫu thứ 999: rất ít dữ liệu đại diện phần đuôi. Muốn đánh giá biến động p99.9 có độ tin cậy, cần nhiều lần đo, đủ số request và khoảng tin cậy hoặc so sánh phân bố phù hợp, không đọc một con số p99.9 từ vài trăm request.

## 3. Phân tầng cache tạo phân bố latency nhiều đỉnh

### 3.1. L1 hit, L2 hit và DB miss tạo ba nhóm khác nhau

Cùng một API có thể đi qua ba nhánh:

~~~mermaid
flowchart TD
    REQ[Request API] --> L1{Caffeine L1}
    L1 -- Hit --> FAST[Đọc local và trả về]
    L1 -- Miss --> L2{Redis L2}
    L2 -- Hit --> MID[Đọc mạng, populate L1, trả về]
    L2 -- Miss --> DB[Database hoặc service nguồn]
    DB --> POP[Populate cache có kiểm soát]
    POP --> SLOW[Trả kết quả sau source load]
~~~

Ví dụ **1.000 request** khác trong một thí nghiệm giả định:

| Đường đọc | Số request | Latency cố định minh họa |
| --- | ---: | ---: |
| Caffeine L1 hit | 930 | 0,2 ms |
| Redis L2 hit | 50 | 3 ms |
| Miss cả hai tầng, phải đọc DB | 20 | 180 ms |

~~~text
Cache hit rate tổng = (930 + 50) / 1.000 = 98%

Mean = (930 × 0,2 + 50 × 3 + 20 × 180) / 1.000
     = 3,936 ms

p50 = 0,2 ms
p95 = 3 ms
p99 = 180 ms
~~~

**Hit rate 98% vẫn có thể đi kèm p99 = 180 ms.** Bởi 2% request chạm đường DB miss, nhóm này đủ lớn để chi phối p99. Muốn tối ưu tail, cần biết **request nào đi nhánh nào** và vì sao.

Không lấy ba latency “cố định” của bảng làm dự đoán cho hệ thật: RTT Redis, thời gian DB và thời gian application đều có phân bố. Bảng chỉ cô lập tác động của **tỷ trọng các nhánh**.

### 3.2. Hit rate cũng có điều kiện

Với L1 và L2:

~~~text
P(DB miss) = P(L1 miss) × P(L2 miss | L1 miss)

P(L2 hit tính trên mọi request)
    = P(L1 miss) × P(L2 hit | L1 miss)
~~~

Ví dụ nếu 95% hit L1 và 90% của phần còn lại hit L2:

~~~text
P(L1 hit) = 95%
P(L2 hit tính trên toàn bộ API) = 5% × 90% = 4,5%
P(DB miss) = 5% × 10% = 0,5%
~~~

Chỉ số “L2 hit rate = 90%” **không** có nghĩa 90% tổng request chạy qua Redis. Cần tách hit ratio theo từng tầng và tỷ lệ nhánh trên **toàn bộ request**.

### 3.3. Vì sao tăng hit rate đôi khi không giảm p99?

Một thay đổi có thể làm tỉ lệ hit tăng từ 98% lên 98,5% nhưng vẫn còn 1,5% request đi DB miss, nên p99 có thể chưa cải thiện đáng kể. Ngược lại, giảm cache stampede khiến những miss còn lại không phải chờ queue quá lâu cũng có thể giảm p99 dù hit rate không đổi nhiều.

**Chọn tối ưu theo nguyên nhân tail**, không chỉ theo chỉ tiêu hit rate.

## 4. Phân tích critical path thay vì cộng các p99 con

Một request thường có nhiều bước:

~~~text
T_api =
    T_route_and_auth
  + T_queue_or_thread_wait
  + T_cache_read_path
  + T_source_fallback_if_miss
  + T_encode_response
  + T_other_sequential_work
~~~

Nếu các bước chạy tuần tự trên **critical path**, thời gian thực của một request là tổng thời gian các bước đó. Nhưng **p99 của tổng không bằng tổng p99 của từng bước**. Các tail có thể xuất hiện ở những request khác nhau và có tương quan do dùng chung tài nguyên.

### 4.1. Ví dụ trace có nhiều lớp

~~~text
GET /products/42/overview                         212 ms
  auth & route                                       3 ms
  Caffeine L1 lookup                               0,1 ms
  Redis GET product-summary                        29 ms
    pool wait                                      24 ms
    network + Redis command                         5 ms
  DB fallback on miss                             165 ms
    connection wait                                82 ms
    SQL execution                                  83 ms
  value mapping and response                        ...
~~~

Một dashboard chỉ đo `Redis command execution` phía server có thể cho thấy 0,5 ms và khiến người vận hành nghĩ Redis rất nhanh. Nhưng **API chờ connection pool**, cộng mạng và fallback DB nên tổng request vẫn chậm.

Cần gắn trace/span với:

- Đường **L1 hit / L1 miss / L2 hit / L2 miss / DB fallback**.
- Thời gian **connection acquisition**, queue, wire/network, serialize/deserialize.
- Retry, timeout, số lần gọi Redis và số round trip.
- Thời điểm invalidation/TTL expiration/refresh nếu liên quan tới request.
- Thời gian xử lý nghiệp vụ và downstream khác.

Trace giúp giải thích **vì sao request đuôi bị chậm**, còn histogram giúp định lượng việc đó phổ biến đến đâu.

### 4.2. Không nhầm server latency với client-observed latency

| Phạm vi đo | Có gì trong phép đo? | Có gì thường bị thiếu? |
| --- | --- | --- |
| Redis server command time | Thời gian Redis xử lý lệnh | RTT, pool wait, client codec |
| Redis client GET duration | Từ lúc ứng dụng gọi client tới khi có kết quả/exception | Các bước API ngoài GET |
| DB SQL execution time | Query ở DB | Chờ lấy connection, network, map object |
| API server request duration | Toàn bộ thời gian xử lý ở server | Có thể không có thời gian mạng từ client tới gateway |
| End-user observed time | Client→gateway→API→client, render theo cách đo | Cần instrumentation phía client |

Khi ưu tiên sửa bottleneck, đo đúng cấp gần trải nghiệm người dùng nhất, rồi drill down bằng trace.

## 5. Round trip Redis và độ trễ mạng khuếch đại tail

### 5.1. N GET tuần tự có thể cộng thêm nhiều RTT

Giả sử endpoint cần ba giá trị và gọi:

~~~redis
GET product:t17:42:summary
GET product:t17:42:price
GET product:t17:42:promotion
~~~

Nếu các lệnh được gửi **tuần tự**, mỗi lần phải đợi phản hồi trước khi gửi lệnh tiếp theo. Với RTT giả định 2 ms, riêng phần mạng trên đường này có thể gần 6 ms; khi mạng bị nghẽn, mỗi lượt chờ là một cơ hội sinh tail.

Khi key đã biết từ đầu và dữ liệu có thể đọc độc lập, có thể giảm các lần chờ bằng:

- `MGET` nếu key nằm đúng phạm vi hỗ trợ của Redis/Redis Cluster.
- **Pipelining** để gửi nhiều command mà không chờ phản hồi của từng command.
- **Một projection/aggregate key** cho các trường thường đọc cùng nhau, nếu không làm sai TTL và invalidation.
- **Caffeine L1** cho hot key nhỏ để bỏ qua Redis GET khi local hit.

Tối ưu round trip khác với việc giảm số Redis command: pipeline có thể giảm các lượt chờ tuần tự nhưng server vẫn thực hiện từng command; `MGET` là một command nhiều key. Redis Cluster có thể trả `CROSSSLOT` cho multi-key command khác slot; thư viện có thể tự chia request nhưng điều đó không còn là một RTT đơn giản.

### 5.2. Băng thông, payload và connection cũng tạo tail

Một value lớn khiến serialization, network transfer và GC ở ứng dụng tăng. Batch quá lớn có thể giữ một connection/buffer lâu, tạo head-of-line waiting cho request khác.

Các chỉ số cần xem:

- Payload bytes cho hit/miss, P95/P99 của kích thước value.
- Thời gian chờ Redis connection, số connection/in-flight command.
- Network RTT, packet loss, retransmission và TLS/proxy overhead.
- Redis node CPU, memory, command queue và eviction.
- Redis Cluster redirect `MOVED` / `ASK`, topology refresh và lệch tải giữa node.

**Không suy luận từ số hop thuần túy ra số RTT**: một round trip có thể qua nhiều proxy. Đo từ chính ứng dụng ở nơi nó được triển khai; không áp một RTT cố định cho mọi AZ/region hoặc mọi giờ cao điểm.

## 6. Fan-out: một request có nhiều cơ hội gặp lệnh chậm

### 6.1. Xác suất đụng ít nhất một lệnh chậm

Giả sử một Redis call có xác suất `q = 1%` vượt ngưỡng chậm 50 ms, và một request cần **10 call độc lập**. Xác suất có ít nhất một call chậm là:

~~~text
P(có ít nhất một call chậm)
    = 1 - (1 - q)^n
    = 1 - 0,99^10
    ≈ 9,56%
~~~

Với cùng giả định, chỉ 1% lệnh đơn lẻ chậm nhưng gần **9,6% request** có thể chứa ít nhất một lệnh chậm. Nếu các call tuần tự, call chậm thường kéo dài request; nếu chạy song song nhưng request phải đợi **tất cả**, call chậm nhất vẫn chi phối thời gian hoàn tất.

**Giả định độc lập rất quan trọng.** Redis call trong thực tế có thể tương quan mạnh vì cùng node/connection pool, packet loss hay failover; công thức trên không phải cách dự đoán p99 chắc chắn. Nó là công cụ giúp nhận diện rủi ro fan-out.

### 6.2. Fan-out vừa ảnh hưởng latency vừa ảnh hưởng chi phí

~~~text
Một API request
  -> 12 cache lookups
  -> 3 service calls
  -> một số cache misses kéo DB
~~~

Khi ứng dụng tăng từ 1.000 lên 3.000 request/giây, số Redis operations có thể tăng nhanh hơn nếu endpoint phát sinh N+1 hoặc gọi cache để lấy từng phần tử danh sách.

Cần đo:

~~~text
cache_operations_per_request
cache_network_round_trips_per_request
redis_commands_per_second
database_queries_per_request
payload_bytes_per_request
~~~

Giảm fan-out giúp **giảm RTT, giảm số điểm lỗi và giảm chi phí Redis/network**, nhưng chỉ khi batching/aggregation không khiến cache key quá rộng hoặc dữ liệu stale sai phạm vi.

## 7. Tắc nghẽn và xếp hàng làm đuôi tăng rất nhanh

### 7.1. Tăng latency sẽ giữ nhiều request đang chờ hơn

Theo **Little's Law** trong điều kiện hệ ổn định:

~~~text
L = λ × W

L: số công việc đang ở trong hệ trung bình
λ: throughput trung bình (request/giây)
W: thời gian công việc nằm trong hệ trung bình (giây)
~~~

Giả sử ứng dụng cần 2.000 thao tác cache/giây:

~~~text
Nếu trung bình 5 ms:
    L ≈ 2.000 × 0,005 = 10 thao tác đang ở trong hệ

Nếu trung bình 50 ms:
    L ≈ 2.000 × 0,050 = 100 thao tác đang ở trong hệ
~~~

Đây là số thao tác đồng thời **trung bình**, không tự bằng số connection cần dùng vì client có thể multiplex, queue hoặc async. Tuy vậy, latency tăng có thể khiến pool/queue phình ra, từ đó làm latency tăng tiếp.

### 7.2. Utilization cao và queueing

Khi Redis, DB hoặc thread pool gần bão hòa:

- Một request chậm giữ connection lâu hơn.
- Các request phía sau phải xếp hàng.
- Retry làm tăng arrival rate tới tài nguyên đã quá tải.
- CPU/GC/serialization có thể tạo thêm biến động.
- p99 tăng mạnh trước khi mean biểu lộ tình trạng rõ rệt.

**CPU 60% không chứng minh không có contention.** Một pool có thể bão hòa khi CPU node còn rảnh; một Redis shard có thể nóng trong khi các shard khác nhàn rỗi. Cần theo dõi queue depth, pool acquire latency, số in-flight, timeouts và per-node metrics.

### 7.3. Cache stampede kéo p99 ra sao?

Một hot key có TTL 120 giây. Khi key hết hạn, 100 request cùng miss, tạo 100 query DB giống nhau:

~~~mermaid
sequenceDiagram
    participant C as 100 API requests
    participant R as Redis
    participant D as Database
    C->>R: GET hot-key
    R-->>C: MISS
    Note over C,D: Nếu không điều phối, nhiều loader cùng chạy
    C->>D: Nhiều SELECT cùng dữ liệu
    Note over D: Pool/query queue tăng đột ngột
    D-->>C: Kết quả trả chậm, p99 spike
~~~

Ngay cả khi **hit rate trung bình theo giờ rất cao**, vài giây stampede quanh TTL có thể làm p99 hoặc timeout xấu đi nghiêm trọng. Cơ chế giảm rủi ro gồm:

- Single-flight cho loader cùng key trong một JVM; `@Cacheable(sync = true)` hỗ trợ tùy cache provider.
- Điều phối phân tán/giới hạn nạp nguồn nếu nhiều JVM cùng miss một Redis key.
- TTL jitter để tránh nhiều key hết hạn cùng giây; **không** tự ngăn stampede trên một key cực nóng.
- Early refresh theo xác suất hoặc hot-key popularity **kèm giới hạn concurrency và backpressure**.
- Stale-while-revalidate chỉ khi dữ liệu cũ được phép phục vụ trong cửa sổ rõ ràng.
- Invalidation đúng sau DB commit, có revision/generation guard để loader cũ không ghi lại bản stale sau evict.

Không dùng chiến lược “cứ tăng TTL” để làm đẹp p99 nếu làm vi phạm freshness SLO.

## 8. Đo p95/p99 đúng: histogram, trace và tỷ trọng các nhánh

### 8.1. Vì sao histogram hữu ích?

Một histogram đếm số observation trong các bucket độ trễ, ví dụ:

~~~text
<= 1 ms      : 90.000 request
<= 5 ms      : 98.000 request
<= 20 ms     : 99.000 request
<= 100 ms    : 99.700 request
<= 500 ms    : 99.990 request
<= +Inf      : 100.000 request
~~~

Các bucket trên là **cumulative counts** minh họa. Histogram cho phép kết hợp số mẫu giữa nhiều JVM rồi ước lượng percentile với cùng bucket boundaries. Đây là lựa chọn thường hợp lý cho dashboard toàn cụm.

**Độ chính xác bị giới hạn bởi khoảng bucket.** Nếu p99 nằm giữa 20 và 100 ms, histogram không tự biết phân bố chính xác bên trong khoảng đó; thuật toán ước lượng dựa trên nội suy. Cần chọn bucket phù hợp với SLO và loại operation. Không nên khẳng định độ chính xác đến 1 ms nếu bucket thưa.

### 8.2. Ví dụ PromQL tính p99 API

Giả sử Spring Boot + Micrometer/Prometheus phát metric histogram `http_server_requests_seconds_bucket` với nhãn route template `uri`. Một truy vấn minh họa:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

Giải thích:

- `rate(...[5m])` tính tốc độ tăng số request trong từng bucket trên cửa sổ 5 phút.
- `sum by (le, uri)` gộp histogram giữa instance nhưng giữ giới hạn bucket `le` và route.
- `histogram_quantile(0.99, ...)` ước lượng p99 theo histogram.

**Đây là ví dụ giả định tên metric và nhãn.** Tên metric thực, nhãn route/status, đơn vị và cấu trúc histogram phụ thuộc cấu hình Micrometer, Prometheus và phiên bản công cụ. Phải xác nhận endpoint metrics đang xuất gì, bật histogram với bucket phù hợp và kiểm chứng label `uri` là **route template** như `/products/{id}`, không phải path có ID cụ thể.

Với native histogram, công thức truy vấn có thể khác; không áp dụng biểu thức bucket cổ điển một cách máy móc.

### 8.3. Không lấy trung bình p99 của các JVM

Ví dụ:

~~~text
JVM A:  100.000 requests, p99 = 10 ms
JVM B:    1.000 requests, p99 = 500 ms
~~~

Lấy `(10 + 500) / 2 = 255 ms` **không phải p99 toàn cụm**, vì mỗi instance có lượng mẫu và phân bố khác nhau. Ngay cả trung bình có trọng số của p99 cũng không tái tạo chính xác percentile của tập gộp.

Để tính p99 toàn cụm, gộp **raw samples hoặc histogram counts** (với bucket tương thích), rồi ước lượng phân vị từ phân bố đã gộp. Nên giữ thêm p99 **theo instance/AZ/route** để phát hiện node lệch tải bị che khuất bởi cụm lớn.

### 8.4. Segment theo đường request, nhưng tránh cardinality cao

Các nhãn hữu ích khi instrument cache:

| Nhãn | Ví dụ giá trị | Mục đích |
| --- | --- | --- |
| `tier` | `l1`, `l2`, `db` | Biết phần trăm request đi nhánh chậm |
| `operation` | `get`, `put`, `evict`, `load` | Phân biệt chi phí |
| `outcome` | `hit`, `miss`, `error`, `timeout` | Không bỏ qua request lỗi |
| `cache_name` | `productSummary`, `categoryList` | Xác định nhóm cache |
| `route` | `/products/{id}` | Đo theo API có tính chất khác nhau |
| `region_or_az` | Nhóm triển khai ít giá trị cố định | Tìm sai lệch mạng/topology |

**Không dùng `productId`, `userId`, `eventId` hoặc toàn bộ cache key làm nhãn metric** vì cardinality có thể gây nổ số series. Giữ thông tin chi tiết điều tra trong trace/log có hạn mức và tránh ghi token/PII.

## 9. Spring Boot, Caffeine và Redis: quan sát đúng điểm

### 9.1. Caffeine stats chưa đủ để biết hit latency

Với Caffeine, có thể bật thống kê:

~~~java
Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(2))
    .recordStats();
~~~

Stats có thể cho biết hit/miss, load success/failure, tổng thời gian load và eviction. Nhưng `recordStats()` **không tự ghi p99 của từng lần local cache hit** hay p99 API. Cần instrument đường đọc thực hoặc request timer nếu đó là mục tiêu.

Với Redis, `INFO stats` có `keyspace_hits` và `keyspace_misses` ở **cấp Redis instance**, không phải riêng endpoint hay cache name. Redis server command time có thể nhỏ hơn nhiều latency mà client thấy vì **network + connection wait + codec**.

### 9.2. Ví dụ Micrometer Timer cho Redis GET

Một wrapper ở tầng truy cập Redis giúp đo latency **từ góc nhìn application**; ví dụ Spring Boot dùng `StringRedisTemplate` và `MeterRegistry`:

~~~java
@Component
public class ObservedRedisLookup {
    private final StringRedisTemplate redis;
    private final MeterRegistry registry;

    public ObservedRedisLookup(
            StringRedisTemplate redis, MeterRegistry registry) {
        this.redis = redis;
        this.registry = registry;
    }

    public String get(String key) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";

        try {
            String value = redis.opsForValue().get(key);
            outcome = (value == null) ? "miss" : "hit";
            return value;
        } finally {
            Timer timer = Timer.builder("data.cache.redis.get")
                .description("Redis GET duration observed by application")
                .tag("tier", "l2")
                .tag("operation", "get")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .register(registry);

            sample.stop(timer);
        }
    }
}
~~~

**Lưu ý triển khai:**

- Ví dụ lược bỏ import và cấu hình exporter. `StringRedisTemplate` yêu cầu định dạng key/value theo serializer tương ứng.
- Nếu Redis GET ném exception, `outcome = "error"` được ghi trong `finally`; có thể bổ sung phân loại timeout nhưng phải giới hạn tập label.
- Code đăng ký timer trong lần gọi; Micrometer tái sử dụng meter cùng tên/tags, nhưng trong hệ tải lớn có thể **khởi tạo và giữ reference timer từ trước** cho các nhãn outcome cố định để giảm overhead.
- Cấu hình histogram/bucket phải được kiểm tra trong môi trường dùng thật. Instrumentation này đo Redis GET client-observed; **không** bao phủ fallback DB, Caffeine L1, request routing hay các bước nghiệp vụ khác.
- Không thêm `key` hoặc ID sản phẩm vào timer tags.
- Khi cần đo p99 của **L1 lookup** và **DB load**, dùng timer tương tự ở từng tầng và span request end-to-end.

### 9.3. Đường đọc có cả Spring Cache

Một method `@Cacheable`:

~~~java
@Cacheable(cacheNames = "productSummary",
           key = "#p0 + ':' + #p1")
public ProductSummary getSummary(String tenantId, long id) {
    return repository.loadSummary(tenantId, id);
}
~~~

Trong mô hình proxy Spring Cache, một cache hit có thể **bỏ qua method body**, nên timer đặt **chỉ bên trong method** sẽ không đo thời gian hit ở cache. Đo ở interceptor/adapter hoặc tầng gọi bên ngoài proxy. Gọi method nội bộ từ chính bean cũng có thể bỏ qua proxy; test instrumentation theo đường request thực.

Với L1 Caffeine + L2 Redis, khai báo hai `CacheManager` không tự thiết lập luồng L1→L2→DB. Muốn đo đúng tỷ trọng các nhánh, hãy dùng cache gateway/adapter có quan sát rõ và xác định đường populate/invalidation.

## 10. Những lỗi đo lường khiến p99 nhìn đẹp giả tạo

### 10.1. Loại timeout và exception khỏi thống kê

Nếu chỉ ghi latency của **request thành công**, một thời kỳ Redis timeout hàng loạt có thể làm p99 trông tốt hơn vì các request thất bại không còn nằm trong mẫu.

Ví dụ:

~~~text
9.900 request thành công: 20 ms
100 request timeout sau 2 giây
~~~

Báo cáo “p99 của request thành công = 20 ms” không nói được trải nghiệm của 100 người dùng bị timeout. Phải đo **error/timeout rate riêng**, ghi latency của các request thất bại theo chính sách và đánh giá SLO trên tổng request hợp lệ.

### 10.2. Coordinated omission trong load test

Một load generator kiểu **closed-loop** chỉ gửi request tiếp theo khi request trước đã hoàn tất. Khi server bị chậm, generator vô tình **gửi ít request hơn**, nên giảm áp lực đúng lúc hệ thống đang nghẽn; thống kê latency không phản ánh các request **đáng lẽ phải đến** theo một arrival rate độc lập.

Đó là một dạng **coordinated omission**. Để đo tail dưới tải dự kiến:

- Dùng workload arrival theo tốc độ độc lập (*open-loop*) khi phù hợp và có công cụ hỗ trợ.
- Theo dõi cả **offered load**, **completed throughput**, backlog, timeout và dropped requests.
- Ghi thời gian chờ end-to-end từ lịch gửi/yêu cầu đầu vào, không chỉ thời gian phần xử lý đã được nhận.
- Nếu client đã tự giảm tốc, đừng kết luận server đã chịu tốt tải mục tiêu chỉ vì p99 nhỏ đi.

Không phải bài test nào cũng cần open-loop; điều quan trọng là mô tả rõ mô hình sinh tải và biết nó có thể làm lệch kết quả ra sao.

### 10.3. Gộp dữ liệu không đồng chất

Các số dễ gây hiểu nhầm:

- p99 **toàn hệ thống** trong khi chỉ một route quan trọng gặp tail.
- p99 trung bình ngày che mất sự cố kéo dài 3 phút vào giờ cao điểm.
- p99 được tính từ rất ít request trên một route hiếm gặp.
- p99 chỉ đo warm cache, bỏ qua cold start, deploy, failover và hàng loạt TTL expiry.
- Mean của các **p99 theo instance** (không phải p99 thật của phân bố gộp).

Luôn đặt **số mẫu, cửa sổ, đơn vị, tỷ lệ lỗi và workload** bên cạnh percentile. Nếu một route không đủ mẫu cho p99 ổn định, tăng cửa sổ hoặc báo rằng thống kê chưa đáng tin thay vì vẽ ra kết luận chắc chắn.

## 11. SLO độ trễ: biến tail thành mục tiêu có thể kiểm chứng

### 11.1. Ví dụ một latency SLO

Một hợp đồng minh họa:

~~~text
Trong 30 ngày liên tiếp:
  ít nhất 99% GET /products/{id}/overview
  phải kết thúc thành công trong <= 150 ms
  đo tại tầng HTTP server;
  timeout/5xx không được loại khỏi mẫu tốt.
~~~

Nếu trong kỳ có **1.000.000 request hợp lệ**, tối đa:

~~~text
1% × 1.000.000 = 10.000 request
~~~

có thể không đạt điều kiện tốt (chậm hơn 150 ms hoặc lỗi) mà vẫn vừa đáp ứng mức 99%. Đây là **error budget** theo định nghĩa của SLO minh họa, không phải cho phép cố ý làm sai 10.000 request.

Lưu ý rằng yêu cầu “p99 dưới 150 ms” nói về latency, còn câu “99% hoàn tất thành công dưới 150 ms” **gộp cả lỗi và độ trễ** thành tỷ lệ request tốt. Hai cách phát biểu không nên dùng thay thế mà không nói rõ.

### 11.2. Freshness SLO là mục tiêu khác

Giảm latency mà trả cache stale quá lâu không phải thành công của DATA_CACHING. Có thể đặt thêm:

~~~text
Freshness: 99,9% GET metadata sản phẩm
  không trả dữ liệu cũ quá giới hạn 30 giây
  kể từ khi DB commit một thay đổi liên quan,
  trong điều kiện đo lường được nêu rõ.
~~~

Giới hạn 30 giây là **ví dụ**, không phải mặc định của module. Với giá chốt thanh toán, tồn kho quyết định đơn hàng hay quyền truy cập bị thu hồi, yêu cầu đúng đắn có thể mạnh hơn và không nên dựa vào cache bất đồng bộ làm nguồn duy nhất.

Một hệ thống cần nhìn **latency SLO, error rate, freshness/consistency và cost** cùng lúc. Đừng tối ưu p99 bằng cách bỏ version check hoặc giảm invalidation nếu điều đó làm trả dữ liệu sai.

### 11.3. Khi nào cảnh báo?

Ngoài p99 trên dashboard, theo dõi:

- Tỷ lệ request **vượt threshold SLO** theo cửa sổ 5 phút/1 giờ và tốc độ tiêu hao error budget.
- p95/p99 route quan trọng, số mẫu và error/timeout rate.
- Cache miss, Redis client latency, DB fallback QPS, pool wait, retry storm.
- Event invalidation lag và stale reads vượt hợp đồng.

Một p99 tăng đôi chút nhưng tỷ lệ request vượt threshold vẫn thấp có thể khác mức độ nghiêm trọng với p99 vượt threshold và error budget bị tiêu hao nhanh. Dùng cả hai tín hiệu để ưu tiên xử lý.

## 12. Quyết định tối ưu theo nguyên nhân tail, không theo cảm giác

### 12.1. Ma trận nguyên nhân → hành động

| Dấu hiệu quan sát | Nguyên nhân có thể | Cách thử cải thiện | Trade-off |
| --- | --- | --- | --- |
| p99 spike khi TTL hết | Cache stampede, nhiều DB loads cùng key | Single-flight, TTL jitter, refresh sớm có budget | Coordination, refresh overhead |
| L1 hit rate thấp, Redis GET p99 cao | Hot key chưa nằm trong JVM, RTT mạng | Caffeine L1 có giới hạn dung lượng | Heap, coherence/invalidation |
| Nhiều Redis GET tuần tự mỗi API | N+1 / fan-out | `MGET`, pipeline, projection batch | Payload, Redis Cluster slots |
| Redis server nhanh nhưng client p99 cao | Network, pool wait, codec | Đo connection acquisition, tối ưu topology/pool | Connection overhead, complexity |
| Redis p99 cao khi failover | Redirect/topology stale, timeout/retry | Cluster-aware client, bounded retry | Đôi lúc phải fail fast |
| DB fallback qps đột ngột tăng | Miss đồng loạt, eviction, invalidation rộng | Admission, limiter, hot-key prewarm có kiểm soát | Chi phí preload |
| Một số key có payload rất lớn | Serialization, bandwidth, GC | Projection nhỏ, giới hạn value, benchmark compression | CPU, schema |
| Chỉ một node có p99 xấu | Shard hot, pod GC, lệch AZ | Phân tích theo instance/slot/node | Cân bằng lại key/placement |
| p99 thấp nhưng stale nhiều | Invalidation mất/trễ, L1 không đồng bộ | Outbox/replay, TTL, revision guard/coherence gate | RTT/metadata tăng |
| p99 xấu khi Redis timeout | Retry không có deadline, fallback dồn DB | Circuit breaker, retry budget, bulkhead | Giảm availability ở vài chế độ lỗi |

Với những thay đổi dữ liệu đòi hỏi invalidation không bị thất lạc, có thể dùng **transactional outbox** để lưu sự kiện cùng DB transaction rồi phát qua kênh bền vững. Cách này tăng một phần chi phí ghi, phát sự kiện và vận hành, nhưng giúp khôi phục sau crash; vẫn phải đo **commit → invalidation lag**, retry và sự kiện lặp. Không bỏ cơ chế bảo vệ tính mới chỉ để làm p99 của đường ghi trông thấp hơn.

### 12.2. Tối ưu từng giả thuyết

Một cách làm có thể kiểm chứng:

1. **Xác nhận vấn đề:** p99 endpoint nào, trên cửa sổ nào, tỷ lệ chậm, số mẫu.
2. **Phân nhóm:** cache tier/path/outcome, instance/AZ, warm/cold, thời điểm invalidation.
3. **Đọc trace request đuôi:** xác định critical path: Redis RTT, pool wait, DB query, codec, queue, retry.
4. **Chọn một thay đổi:** ví dụ batch Redis GET hoặc giới hạn loader.
5. **Giữ workload tương đương:** traffic, hot-key distribution, payload, TTL, tỷ lệ update.
6. **Đo trước/sau:** p50/p95/p99, lỗi, stale, DB QPS, Redis CPU/memory, cost.
7. **Kiểm tra hồi quy:** thêm failover, miss burst, concurrent updates và cold start.

Một thay đổi giảm p99 ở điều kiện bình thường nhưng khiến Redis timeout làm DB sập cần được xem là **chưa hoàn tất**.

## 13. Phân tích chi phí cùng độ trễ đuôi

### 13.1. Chi phí không chỉ là tiền thuê Redis

Một mô hình chi phí tổng quát:

~~~text
TotalCacheRelatedCost =
    Redis memory/compute/availability cost
  + network traffic / cross-zone transfer cost
  + application CPU and heap/GC cost
  + DB/source reads not avoided
  + invalidation/refresh/prewarm overhead
  + operational complexity and incident cost
~~~

Đây là **khung lập ngân sách**, không phải bảng giá của một nhà cung cấp. Chi phí thực phụ thuộc cloud/on-prem, region, cấu hình replication, dữ liệu, thời gian sử dụng và chính sách billing.

Nếu dùng Caffeine L1, Redis GET giảm nhưng **bộ nhớ mỗi JVM tăng**. Nếu có 20 JVM và mỗi JVM giữ 100 MiB entry, tổng footprint lý thuyết của L1 có thể gần 2 GiB trước overhead/GC; không được nhầm cache local với một vùng RAM chia sẻ duy nhất.

### 13.2. Một phép tính DB load minh họa

Giả sử endpoint có **2.000 request/giây**:

~~~text
Baseline hit rate 95%:
    DB fallbacks ≈ 2.000 × 5% = 100/giây

Sau cải thiện hit rate lên 99%:
    DB fallbacks ≈ 2.000 × 1% = 20/giây

Số lượt đọc nguồn giảm ≈ 80/giây
~~~

Giả định **mỗi request miss phát một lượt DB load**, không có stampede/joins/batch và hệ ổn định. Trong thực tế, một miss có thể tạo nhiều query, và một lần retry có thể nhân tải. Vì vậy phải kiểm chứng bằng **DB QPS thực và chi phí nguồn**, thay vì chỉ suy từ hit rate.

### 13.3. Các lựa chọn có thể làm chi phí tăng khi giảm p99

| Thay đổi | Có thể giảm p99 vì | Chi phí/tác động phụ |
| --- | --- | --- |
| Tăng dung lượng Redis | Giảm eviction và miss xuống DB | RAM/node cost tăng |
| Thêm Caffeine L1 | Giảm RTT và Redis QPS | Heap, GC, nhiều bản sao cần invalidation |
| Prewarm hot key | Giảm cold misses sau deploy | Đọc DB trước, thêm refresh/load budget |
| Refresh sớm | Giảm burst miss gần TTL | Extra DB refreshes, coordination |
| Gộp value | Giảm số RTT | Payload amplification, invalidation rộng |
| Replica/cache gần app hơn | RTT thấp, bớt cross-zone hop | Replication/cost, consistency và failover |
| Retry nhiều hơn | Có thể che một số lỗi thoáng qua | Kéo p99, tăng tải khi nguồn chậm |

Quyết định theo **frontier hiệu năng–chi phí–độ mới**: không có một con số tối ưu cho mọi workload. Nếu nâng Redis memory chỉ cải thiện p50 nhưng p99 vẫn do DB query/timeout, đầu tư RAM chưa nhắm đúng nguyên nhân.

### 13.4. Đưa stale và error vào báo cáo chi phí

Không được tuyên bố một cấu hình rẻ nhất chỉ vì nó bỏ hết invalidation, giữ TTL rất dài và có hit rate gần 100%. Cần tính **giá trị nghiệp vụ của tính đúng đắn**, sự cố dữ liệu sai và thời gian vận hành khắc phục. Những chi phí này không phải lúc nào cũng dễ định lượng thành tiền nhưng là ràng buộc thiết kế.

## 14. Tình huống điều tra thực tế: p99 tăng khi làm mới cache

Giả sử sau đợt deploy, dashboard cho thấy:

~~~text
API mean:             12 ms -> 14 ms
API p99:              80 ms -> 900 ms
Caffeine L1 hit rate: 92% -> 65%
Redis L2 hit rate:    90% -> 72% (trên các lượt tới Redis)
DB load QPS:          60 -> 450
Redis timeout rate:   tăng khi batch refill chạy
~~~

Các số **hoàn toàn giả định**, mục đích là luyện lập luận.

### 14.1. Không kết luận vội từ mean

Mean chỉ tăng 2 ms nhưng p99 tăng rất mạnh. Điều này gợi ý rằng **một nhóm nhỏ request** đi vào nhánh chậm hơn, không phải mọi request cùng chậm. Hit rate L1 giảm, DB load QPS tăng là tín hiệu đáng điều tra.

### 14.2. Giả thuyết khả dĩ

- Sau deploy, từng JVM có Caffeine L1 trống, nhiều request đổ xuống Redis.
- Một loạt key Redis cùng hết TTL do được tạo chung thời điểm.
- Preloading quá rộng làm Redis eviction key hot.
- Mỗi JVM có single-flight local, nhưng không có phối hợp loader **toàn cụm**.
- Retry Redis/DB làm nguồn đang chậm càng quá tải.

Không lấy toàn bộ giả thuyết làm sự thật. Phải tìm bằng chứng qua trace và histogram theo request path.

### 14.3. Trình tự xác minh

1. So sánh p99 theo **route, instance, AZ, hit/miss path**.
2. Xem DB pool wait, query p99, Redis client latency và server command time.
3. Tìm spike của `expired_keys`, `evicted_keys`, cache miss và `load_inflight`.
4. Kiểm tra liệu một hot key có nhiều loader đồng thời trên nhiều JVM.
5. Thử giảm tốc prewarm, áp global load budget hoặc single-flight đúng phạm vi.
6. Quan sát lại p99, DB QPS, error rate, stale reads, Redis memory và API throughput.

### 14.4. Xác nhận sau khắc phục

Nếu p99 giảm từ 900 ms về 90 ms và DB QPS giảm, đó là dấu hiệu tốt — **nhưng vẫn phải kiểm tra**: Redis fallback có bị bỏ qua một cách nguy hiểm không, timeout có bị loại khỏi histogram không, cache stale có tăng không, và user traffic có thật sự tương đương không.

## 15. Thiết kế thí nghiệm đo tail latency có ý nghĩa

### 15.1. Thiết lập môi trường và workload

Xây API Spring Boot dùng **Caffeine L1, Redis L2 và DB** với:

~~~http
GET   /products/{id}
GET   /products?ids=42,43,44
PATCH /products/{id}/price
~~~

Tạo phân bố key có **hot key**, warm key và cold key. Dùng cùng phiên bản dữ liệu và serializer khi so sánh phương án.

Bắt đầu với bốn chế độ:

| Cấu hình | Mục tiêu quan sát |
| --- | --- |
| A: Không cache | Đo baseline DB latency/QPS và giới hạn nguồn |
| B: Redis L2 cache-aside | Đo hiệu quả hit, RTT và miss fallback |
| C: Caffeine L1 + Redis L2 | Đo giảm RTT và chi phí heap/invalidation |
| D: C + batching + chống stampede | Đo mức cải thiện fan-out và p99 miss burst |

### 15.2. Các giai đoạn tải cần đo riêng

1. **Warm-up:** cho JVM, JIT, connection pool và Redis/DB ổn định; lưu riêng số liệu warmup, không trộn với steady-state nếu đang muốn đo steady-state.
2. **Steady-state:** giữ QPS và phân bố key ổn định, thu histogram và trace.
3. **Burst:** tăng arrival rate ngắn để kiểm tra queue, headroom và timeout.
4. **TTL boundary:** cho nhiều key hết hạn gần nhau; đo miss burst và stampede.
5. **Deploy/cold start:** khởi động nhiều JVM; đo p99 thời gian đầu khi L1 còn lạnh.
6. **Network impairment:** tăng RTT, thêm jitter/loss trong môi trường test.
7. **Redis failover/timeout:** quan sát retry budget, circuit breaker và DB overload.
8. **Concurrent update:** writer commit/invalidate trong lúc loader đang nạp; bảo vệ stale-fill.
9. **Soak test:** chạy dài để thấy memory growth, GC, eviction và biến động p99.

### 15.3. Đo cả số lượng và độ tin cậy của mẫu

Một bảng kết quả nên có:

| Metric | A | B | C | D |
| --- | --- | --- | --- | --- |
| Offered requests/s | Đo | Đo | Đo | Đo |
| Completed requests/s | Đo | Đo | Đo | Đo |
| Samples, error/timeout rate | Đo | Đo | Đo | Đo |
| API p50/p95/p99/p99.9 | Đo | Đo | Đo | Đo |
| Tỷ lệ request chậm hơn 150 ms | Đo | Đo | Đo | Đo |
| L1/L2 hit/miss by path | Đo | Đo | Đo | Đo |
| Redis client GET RTT, pool wait | Đo | Đo | Đo | Đo |
| DB QPS, query p99, pool saturation | Đo | Đo | Đo | Đo |
| Cache memory, eviction, CPU/GC | Đo | Đo | Đo | Đo |
| Stale read vượt SLO | Đo | Đo | Đo | Đo |
| Số Redis round trips/API | Đo | Đo | Đo | Đo |

Các ô “Đo” cố ý để trống; không coi con số giả định từ phần trước là benchmark thật. Nếu p99.9 trên một route không đủ mẫu, ghi **không đủ dữ liệu** thay vì suy từ vài request.

### 15.4. Kịch bản lỗi phải kiểm tra

| Lỗi được mô phỏng | Cần kiểm chứng |
| --- | --- |
| Redis GET đôi khi chậm 100 ms | p99 endpoint, timeout và pool wait phản ánh đúng |
| Redis down | Fallback không gây cache stampede/DB overload |
| 10 GET tuần tự thay bằng MGET | Số round trips giảm trong phạm vi Cluster cho phép |
| One hot key hết TTL với 200 request đồng thời | Single-flight/limit giảm DB duplicate loads |
| L1 bỏ lỡ invalidation | Không phục vụ stale vượt freshness contract |
| Reader nạp rev10, writer commit rev11 rồi evict | Guard từ chối put rev10 sau invalidation |
| DB replica lag | Không populate snapshot thấp hơn required revision |
| Network loss và retry | Retry không kéo dài quá request deadline |
| Một Redis shard nóng, các shard khác bình thường | Metrics theo node/slot phát hiện lệch tải |
| Nhiều JVM prewarm cùng lúc | Global load budget giữ DB QPS trong giới hạn |

Test race cần điều khiển thứ tự bằng latch/barrier, không dựa vào `Thread.sleep` ngẫu nhiên. Với Spring integration test, lưu ý test method có `@Transactional` thường rollback cuối test; listener `AFTER_COMMIT` sẽ không chạy nếu không có **commit thật**.

## 16. Bài thực hành và câu hỏi tự đánh giá

### Bài thực hành: giải thích một p99 xấu bằng bằng chứng

Giả sử một API có:

~~~text
Mean = 5 ms
p50  = 1 ms
p95  = 7 ms
p99  = 250 ms
Timeout rate = 0,3%
Caffeine L1 hit rate = 95%
Redis L2 hit rate trên lượt miss L1 = 70%
~~~

Hãy xây bảng tỷ trọng nhánh theo 100.000 request, ước tính số lượt chạm Redis và số lượt fallback DB **trước khi có retry/stampede**, rồi đề xuất một trace/histogram để xác định nhóm gây tail.

Gợi ý tính nhánh:

~~~text
P(L1 hit) = 95%
P(L1 miss) = 5%

P(L2 hit tính trên tổng) = 5% × 70% = 3,5%
P(DB fallback trước retry) = 5% × 30% = 1,5%

Với 100.000 request:
  95.000 L1 hits
   3.500 L2 hits
   1.500 DB fallbacks
~~~

Những số này là **ước tính dựa trên tỷ lệ đã cho**, không đủ để kết luận mọi timeout hoặc mọi request p99 là DB miss. Phải đo thực tế vì còn lỗi mạng, queue, retry, nhiều DB query trên một miss và các dependency khác.

**Báo cáo thực hành cần có:** phạm vi đo end-to-end; số mẫu/timeout; histogram API và Redis/DB; tỷ trọng hit/miss; trace của request p99; thay đổi đề xuất; benchmark trước/sau; chi phí Redis/DB/L1; và cách chứng minh không tăng stale reads.

### Câu hỏi tự kiểm tra

- Vì sao cấu hình A với mean 4,698 ms có thể tệ hơn cấu hình B mean 8 ms với người dùng gặp p99?
- p99 có phải trung bình của 1% request chậm nhất không?
- Vì sao hit rate 98% vẫn có thể đi kèm p99 180 ms?
- `p99(Redis GET) + p99(DB query)` có bằng p99 API không?
- Vì sao một API gọi 10 dependency có thể có tail risk lớn hơn một API gọi một dependency?
- Khi Redis server xử lý GET trong 0,5 ms nhưng client đo 15 ms, cần kiểm tra những phần nào?
- Vì sao `MGET` khác pipelining, và Redis Cluster làm việc gom key khó hơn thế nào?
- Tăng Caffeine L1 giúp giảm RTT nào, đồng thời gây thêm rủi ro nhất quán nào?
- Tại sao không thể lấy trung bình p99 của các JVM để tính p99 toàn cụm?
- Nếu chỉ đo latency của request thành công, chuyện gì xảy ra khi timeout tăng?
- Coordinated omission là gì và vì sao closed-loop benchmark có thể nhìn đẹp khi server nghẽn?
- Cache stampede có thể làm p99 tăng mạnh dù mean theo giờ và hit rate vẫn tốt không?
- Vì sao tăng TTL để giảm miss có thể làm freshness SLO thất bại?
- Những chỉ số nào cho thấy tối ưu giảm p99 **thực sự** đáng chi phí RAM/Redis/network tăng thêm?

**Kết luận:** Với **DATA_CACHING**, tối ưu theo **trung bình** không đủ để bảo vệ trải nghiệm của nhóm request chậm nhất. Độ trễ đuôi xuất hiện từ nhánh miss DB, mạng và round trips, fan-out, queue, retry, cache stampede và phân tán nhiều tầng. Hãy đo p95/p99/p99.9 bằng histogram đúng phạm vi, dùng trace tìm critical path, giữ timeout/error và freshness trong đánh giá, rồi so sánh thay đổi bằng **latency SLO, DB QPS, Redis/network cost, RAM và tính đúng đắn**. Một cache thành công là cache có tail latency, tải nguồn và chi phí nằm trong ngân sách **mà không trả dữ liệu sai hoặc quá cũ**.
