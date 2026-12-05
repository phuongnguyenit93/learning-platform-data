# Ảnh hưởng của độ trễ mạng và số lượt trao đổi

## 1. Cache hit vẫn có thể chậm: bài toán thật của cache phân tán

Trong chương **Cache phân tán** của module **DATA_CACHING**, mục tiêu là giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Tuy nhiên, không phải mọi cache hit đều nhanh như nhau. Một lần đọc Caffeine trong cùng JVM khác căn bản với một lần đọc Redis qua mạng; một endpoint đọc **mười key Redis tuần tự** cũng khác với đọc chúng qua một lệnh theo lô.

Giả sử API cần hiển thị sản phẩm, giá và nhãn khuyến mại:

~~~http
GET /products/42/overview
~~~

Ứng dụng lần lượt gọi Redis:

~~~text
GET product-summary:t17:42
GET product-price:t17:42
GET promotion-label:t17:42
~~~

Nếu mỗi thao tác yêu cầu một lần gửi yêu cầu và nhận phản hồi qua mạng, cả ba lần đều **hit** nhưng vẫn có thể tạo **ba round trip tuần tự**. Giả sử RTT mỗi lần là 1,5 ms trong một môi trường thử nghiệm, riêng phần chờ mạng xấp xỉ:

~~~text
3 round trips × 1,5 ms/round trip = 4,5 ms
~~~

Còn phải cộng thời gian chờ connection, Redis xử lý lệnh, truyền payload, deserialize và code ứng dụng. Nếu dịch vụ đặt ở vùng mạng xa Redis, chi phí có thể lớn hơn rất nhiều. Đây là lý do một dashboard hiển thị **cache hit rate 99%** vẫn có thể cho API p99 đáng thất vọng.

Bài học này tập trung vào hai câu hỏi:

1. **Độ trễ mạng** làm thay đổi chi phí một cache hit/miss và hành vi khi lỗi như thế nào?
2. **Số lượt trao đổi (network round trips)** tăng lên ở đâu, và có thể giảm an toàn bằng batching, pipelining, thiết kế cache key hoặc cache nhiều tầng như thế nào?

Sau bài học, bạn cần biết xây latency budget, nhận diện Redis N+1, phân biệt `MGET` với pipelining, hiểu chi phí Redis Cluster, chọn nơi đặt Caffeine L1/Redis L2, và đo hiệu năng mà không bỏ qua **TTL, invalidation, cache stampede và consistency**.

## 2. Nắm chắc khái niệm RTT, hop, round trip và fan-out

### 2.1. Một round trip là gì?

**RTT (round-trip time)** là thời gian để tín hiệu/yêu cầu đi từ bên gửi tới bên nhận rồi phản hồi trở lại. Với một lệnh Redis như `GET key` trên kết nối đã tồn tại, client thường gửi lệnh và cần nhận phản hồi trước khi biết kết quả.

~~~mermaid
sequenceDiagram
    participant API as Spring Boot API
    participant Redis as Redis Server
    API->>Redis: GET product:42
    Note over API,Redis: Trễ mạng chiều đi
    Redis-->>API: Giá trị cache
    Note over API,Redis: Trễ mạng chiều về
~~~

Trong đo lường thực tế, **latency của một Redis GET** thường bao gồm nhiều thứ hơn RTT mạng thuần: xếp hàng ở client, chờ connection, serialize command, truyền qua mạng, xếp hàng phía Redis, xử lý lệnh và deserialize kết quả.

**Network hop** là một nút trung gian/đường chuyển tiếp, ví dụ load balancer, service proxy, sidecar hoặc lớp định tuyến. Nhiều hop có thể làm tăng độ trễ và rủi ro lỗi; tuy nhiên, số hop **không luôn bằng số RTT**. Một request/response có thể đi qua nhiều hop trong cùng một round trip.

### 2.2. Serial versus parallel

Nếu endpoint phải chờ kết quả A để tính key B, các lệnh là **phụ thuộc** và phải thực hiện tuần tự:

~~~text
GET user:42              -> lấy regionId
GET region:7:settings    -> cần regionId
GET settings:feature:x   -> cần kết quả trước
~~~

Với ba lệnh phụ thuộc, tổng phần mạng có thể gần ba lần RTT. Ngược lại, ba key đã biết từ đầu có thể lấy theo lô hoặc gửi nhiều request chưa cần chờ từng phản hồi.

| Kiểu gọi | Đường đi | Số lần chờ RTT trên critical path |
| --- | --- | --- |
| Ba `GET` tuần tự | Gửi A → chờ A → gửi B → chờ B → gửi C → chờ C | Khoảng 3 |
| Ba `GET` song song | Gửi A/B/C gần cùng lúc, chờ tất cả | Có thể gần 1 nếu kết nối/server cho phép, nhưng không miễn phí |
| `MGET` ba key | Gửi một lệnh, nhận ba value | Thường 1 |
| Pipeline ba `GET` | Gửi ba lệnh liên tiếp không chờ từng phản hồi | Thường gần 1 lần chờ trên đường đi quan trọng |
| Ba lần gọi ba microservice | API → service A/B/C → cache/DB của từng service | Phụ thuộc topology và fan-out; có thể nhiều RTT xếp tầng |

Các giá trị **xấp xỉ về số lượt chờ**, không phải cam kết latency. Lệnh theo lô có payload lớn, Redis vẫn xử lý công việc, hoặc cụm Redis phải liên hệ nhiều node; đôi khi hiệu quả kém hơn dự đoán.

### 2.3. Vì sao p99 nhạy với round trip?

Mỗi tương tác mạng là một cơ hội gặp:

- Packet loss và retransmission.
- Connection pool đã hết slot, request phải chờ.
- Redis bị block/chậm, CPU hoặc event loop quá tải.
- TLS overhead, network congestion, sidecar/proxy queuing.
- Timeout, retry, redirect do Redis Cluster failover.

Cộng thêm nhiều lượt trao đổi nối tiếp làm tăng các cơ hội gặp tail latency. Không lấy `p99(GET) × số GET` làm “p99 endpoint” một cách máy móc: percentiles của các biến ngẫu nhiên **không cộng tuyến tính**. Cần đo toàn bộ request bằng trace và histogram.

## 3. Lập ngân sách độ trễ của một đường đọc cache

Một cách phân tách latency cho một lần cache hit qua Redis:

~~~text
T_cache_get =
    T_wait_for_connection
  + T_client_encoding
  + T_network_request
  + T_redis_queue_and_execution
  + T_network_response
  + T_client_decoding
~~~

Khi endpoint có nhiều lệnh **tuần tự**, latency đường cache gần bằng tổng thời gian của các lệnh trên critical path, cộng xử lý của ứng dụng. Một mô hình thô:

~~~text
T_endpoint ≈ T_app
           + sum(T_cache_call_i trên critical path)
           + T_downstream_critical_path
           + T_serialize_response
~~~

Không dùng công thức này như phương pháp cộng các **p95/p99**. Nó dùng để nhận diện đoạn đang đóng góp độ trễ lớn và quyết định chỗ cần batch hoặc giảm hop.

### 3.1. Ví dụ định lượng có giả định

Giả sử trong một đợt benchmark thử nghiệm:

- RTT ứng dụng → Redis: **1,5 ms**.
- Redis xử lý + encode/decode nhỏ mỗi key: **0,3 ms**.
- Có ba GET tuần tự, tất cả hit.
- Bỏ qua những thành phần khác để cô lập phép so sánh.

~~~text
Ba GET tuần tự:
  3 × (1,5 + 0,3) ms ≈ 5,4 ms

Một MGET nếu server và serializer xử lý tổng cộng 0,7 ms:
  1,5 + 0,7 ms ≈ 2,2 ms
~~~

Đây là **số giả định để học**, không phải RTT đo được của một vùng cloud hoặc hứa hẹn mọi `MGET` sẽ nhanh hơn 2,45 lần. Khi key lớn, tổng payload hoặc xử lý Redis vẫn tăng; khi client có nhiều connection và gọi GET song song, lợi thế của batching có thể khác.

### 3.2. Cache miss có thêm những đoạn nào?

~~~mermaid
flowchart LR
    Client[API request] --> L1{Caffeine L1?}
    L1 -- Hit --> Return[Trả response]
    L1 -- Miss --> L2{Redis L2?}
    L2 -- Hit --> Populate[Populate L1]
    Populate --> Return
    L2 -- Miss --> DB[Database]
    DB --> WriteCache[Put L2 và L1]
    WriteCache --> Return
~~~

Đường miss có thêm RTT Redis, đọc DB và có thể **lệnh ghi cache**. Nếu ghi Redis đồng bộ trước khi trả response, chi phí RTT ghi nằm trên critical path; nếu ghi bất đồng bộ, latency đọc có thể giảm nhưng cần quản lý thứ tự, lỗi, tải nền và stale-fill.

| Đường đọc | Thành phần bổ sung đáng chú ý |
| --- | --- |
| L1 hit | Truy cập RAM JVM, giải mã/value object, kiểm tra version nếu cần |
| L1 miss → L2 hit | Network RTT Redis, deserialize, populate L1 |
| L1/L2 miss → DB hit | RTT tới DB, thời gian query, serialize, put L2/L1 |
| Cache lỗi → fallback | Timeout, retry, circuit breaker, DB load tăng đột biến |
| Nhiều key cùng miss | Fan-out DB, nguy cơ stampede nếu không gộp loader |

**Một cache phân tán có ích nếu chi phí cache hit thấp hơn đáng kể chi phí đọc nguồn và tỉ lệ hit đủ lớn**, sau khi tính cả payload, consistency và chi phí vận hành. Với query DB rất nhanh và Redis ở vùng xa, chênh lệch có thể nhỏ hoặc âm.

## 4. Độ trễ mạng phụ thuộc vào vị trí triển khai

### 4.1. Cùng process, cùng vùng mạng, khác vùng

| Vị trí cache | Đường đi | Điểm cần cân nhắc |
| --- | --- | --- |
| **Caffeine L1 cùng JVM** | Truy cập bộ nhớ local | Rất nhanh, nhưng dùng heap và khó đồng bộ giữa instance |
| **Redis trong cùng vùng mạng khả dụng** | Một mạng gần ứng dụng | Chi phí RTT thấp hơn kết nối xa; vẫn có queuing và network |
| **Redis ở AZ khác** | Có thể qua mạng giữa các zone | RTT/chi phí chuyển dữ liệu và rủi ro phân vùng có thể tăng |
| **Redis ở region khác** | Kết nối đường dài | RTT có thể lớn hơn nhiều, dễ làm cache hit kém lợi |
| **Redis qua proxy/sidecar** | Client → proxy → Redis | Thêm hop, giới hạn kết nối và nơi quan sát lỗi |

Không gán một con số RTT cố định cho “cùng AZ” hay “khác region” nếu chưa đo ở môi trường cụ thể. Mạng còn chịu ảnh hưởng tải, routing, TLS, failover, cấu hình client và thời điểm khảo sát.

**Gợi ý:** đặt ứng dụng và cache có traffic trao đổi cao gần nhau về mặt mạng, nhưng đừng vì tối ưu RTT mà bỏ qua yêu cầu high availability, cách ly lỗi và chiến lược failover.

### 4.2. Connection setup và keep-alive

Nếu mỗi request tạo connection Redis mới, latency có thể gồm TCP handshake, TLS handshake nếu bật TLS, xác thực và khởi tạo client. Dùng **connection có thể tái sử dụng** và cấu hình client pooling/multiplexing phù hợp thường tốt hơn tạo connection liên tục.

Cũng phải tránh pooling quá lớn:

- Nhiều connection làm tăng file descriptor, chi phí bộ nhớ và quản lý ở Redis.
- Pool quá nhỏ gây **wait-for-connection latency**.
- Một connection với pipeline khổng lồ có thể tạo queue/head-of-line waiting, nhất là khi payload lớn.
- Timeout và pool acquire deadline cần nhỏ hơn hoặc phù hợp với **SLO của request**.

Một benchmark chỉ đo một connection đã warm khác hẳn p99 của production khi connection pool cạn hoặc Redis chuyển node.

## 5. Giảm round trip: MGET, pipelining và lựa chọn dữ liệu

### 5.1. Khi nào dùng MGET?

Nếu đã biết nhiều key độc lập và chúng cùng nằm trên một Redis node (hoặc cùng hash slot theo yêu cầu Redis Cluster), có thể đọc bằng `MGET`:

~~~redis
MGET product:t17:42:summary product:t17:42:price product:t17:42:promotion
~~~

Redis trả các value theo **thứ tự key đầu vào**; key không có sẽ trả nil ở vị trí tương ứng. Lợi ích: một command/response thay cho nhiều lượt đợi RTT.

Điều cần lưu ý:

- `MGET` **không tự làm thay đổi TTL** của từng entry và cũng không khiến nhiều key trở thành một snapshot nghiệp vụ đồng nhất.
- Nếu giá và chương trình khuyến mại được cập nhật khác thời điểm, một `MGET` có thể lấy hai value còn hợp lệ theo Redis nhưng không đại diện cho một version nghiệp vụ nhất quán.
- Một lệnh lớn có thể trả payload rất lớn; giới hạn số key và byte trả về.
- Với **Redis Cluster**, `MGET` nhiều key ở các hash slot khác nhau thường trả lỗi `CROSSSLOT` (trừ khi client tự tách lệnh theo node/slot thành nhiều thao tác). Cần xác minh hành vi thư viện client.

### 5.2. Redis pipelining khác gì MGET?

**Pipelining** cho phép client gửi nhiều lệnh liên tiếp mà không phải chờ từng response:

~~~text
SEND GET product:t17:42:summary
SEND GET product:t17:42:price
SEND GET product:t17:42:promotion
RECEIVE response 1
RECEIVE response 2
RECEIVE response 3
~~~

Giảm số lần **đợi đồng bộ** RTT; số command Redis thực thi vẫn là ba. Pipelining thường hữu ích khi:

- Các command không phụ thuộc kết quả trước đó.
- Cần trộn `GET`, `SET`, `EXPIRE` hoặc thao tác khác không có một multi-key command tương đương.
- Có hàng loạt key được xử lý từ một batch với kích thước hợp lý.

**Pipelining không phải transaction nguyên tử.** Nếu giữa các lệnh có writer cập nhật dữ liệu, các response có thể không thuộc cùng một trạng thái nghiệp vụ. Với nhiều node Redis Cluster, client phải định tuyến pipeline thích hợp theo node/slot; không thể giả định một pipeline đơn tự xử lý mọi ràng buộc cross-slot.

| Đặc tính | N GET tuần tự | MGET | Pipeline N GET |
| --- | --- | --- | --- |
| Số Redis command | N | 1 | N |
| Lần đợi phản hồi tuần tự | Gần N | Thường 1 | Có thể gần 1 với batch nhỏ/cùng connection |
| Trộn nhiều loại command | Có | Không | Có |
| Trả nhiều giá trị theo thứ tự key | Client tự ghép | Có | Client theo dõi thứ tự response |
| Transaction nguyên tử | Không | Một command đọc trên node, không phải snapshot DB | Không |
| Redis Cluster nhiều slot | Client định tuyến từng lệnh | Có ràng buộc cross-slot | Phải hỗ trợ định tuyến |
| Rủi ro batch lớn | Nhiều RTT | Payload lớn | Queue/buffer, head-of-line, memory |

### 5.3. Ghép những field thường được đọc cùng nhau

Nếu endpoint hầu như luôn cần summary + nhãn ngôn ngữ + giá, có thể cân nhắc thiết kế **một entry aggregate/projection**:

~~~text
product-overview:v3:tenant=t17:id=42:lang=vi-VN
  -> { summary, localeLabel, displayedPrice }
~~~

Một `GET` thay ba `GET` giảm RTT và overhead metadata. Tuy nhiên:

- Các phần dữ liệu có **tần suất thay đổi/TTL khác nhau**: giá đổi mỗi phút, mô tả đổi mỗi tuần; gộp làm tăng tần suất invalidation toàn entry.
- Payload lớn có thể làm truyền mạng đắt; chỉ gộp field thực sự thường dùng cùng nhau.
- Nếu projection phụ thuộc quyền hoặc tenant/locale, cache key phải mang đủ phạm vi; tránh lộ dữ liệu cá nhân giữa request.
- Một thay đổi cần invalidate mọi biến thể bị ảnh hưởng; group invalidation hoặc generation có thể làm tăng miss.

**Tối ưu số round trip không được đánh đổi tính đúng đắn của dữ liệu**. Đánh giá chi phí tổng: RTT giảm bao nhiêu, tần suất invalidation tăng bao nhiêu, số byte/value lớn hơn bao nhiêu.

## 6. Ví dụ Java/Spring: từ N+1 GET tới batch

Giả sử API `GET /products?ids=42,43,44` cần lấy ba bản summary. Nếu lặp qua từng ID và gọi `redis.opsForValue().get(key)` tuần tự, mỗi request có thể tạo N round trip ở L2. Có thể gom thành một `multiGet` với `StringRedisTemplate`.

~~~java
@Service
public class BatchProductReader {
    private final StringRedisTemplate redis;
    private final ProductRepository repository;
    private final ProductViewCodec codec;
    private final CachePublisher publisher;

    public BatchProductReader(
            StringRedisTemplate redis,
            ProductRepository repository,
            ProductViewCodec codec,
            CachePublisher publisher) {
        this.redis = redis;
        this.repository = repository;
        this.codec = codec;
        this.publisher = publisher;
    }

    public List<ProductView> findMany(
            String trustedTenantId, List<Long> productIds) {

        if (productIds.isEmpty()) return List.of();
        if (productIds.size() > 100) {
            throw new IllegalArgumentException("Batch too large");
        }

        List<String> keys = productIds.stream()
            .map(id -> "product:v2:" + trustedTenantId + ":" + id)
            .toList();

        List<String> cached = redis.opsForValue().multiGet(keys);
        if (cached == null || cached.size() != keys.size()) {
            throw new IllegalStateException("Unexpected Redis response");
        }

        Map<Long, ProductView> results = new HashMap<>();
        List<Long> missing = new ArrayList<>();

        for (int i = 0; i < productIds.size(); i++) {
            Long id = productIds.get(i);
            String json = cached.get(i);
            if (json == null) {
                missing.add(id);
            } else {
                results.put(id, codec.decodeAndValidate(json));
            }
        }

        if (!missing.isEmpty()) {
            Map<Long, ProductView> loaded =
                repository.findMany(trustedTenantId, missing);

            for (Long id : missing) {
                ProductView value = loaded.get(id);
                if (value != null) {
                    results.put(id, value);
                    publisher.putIfVersionCurrent(
                        keys.get(productIds.indexOf(id)), value);
                }
            }
        }

        return productIds.stream()
            .map(results::get)
            .toList();
    }
}
~~~

**Mục đích của ví dụ:** một lần `multiGet` cho các cache hit; phần miss được **gom thành một DB batch** nếu repository hỗ trợ. Các interface `ProductRepository`, `ProductViewCodec` và `CachePublisher` là thành phần do ứng dụng định nghĩa; các import được lược bỏ. `putIfVersionCurrent` phải kiểm soát revision/generation phù hợp, không đơn thuần `SET` không điều kiện.

**Những chi tiết phải cải tiến trước production:**

1. **Redis Cluster cross-slot:** các key của sản phẩm 42/43/44 có thể khác slot; không thể mặc định `multiGet` chạy một lệnh MGET cho tất cả. Client/adapter phải nhóm theo slot hoặc chọn kỹ thuật đọc thích hợp. Không ép toàn bộ tenant vào **một slot nóng** chỉ để MGET; cân bằng giữa batching và phân phối tải.
2. **Bảo vệ tenant:** `trustedTenantId` phải có nguồn từ security context được xác thực. Repository và codec/DTO phải kiểm tra quyền/projection cần thiết; cache hit cũng không được bỏ qua authorization.
3. **Key trùng:** `productIds` có thể chứa ID trùng; ví dụ chưa deduplicate, và `indexOf` có chi phí tuyến tính. Production nên chuẩn hóa/deduplicate theo thứ tự, dùng map ID→key trước để giảm CPU, rồi tái lập thứ tự cho response.
4. **Missing value:** một sản phẩm đã xóa hoặc không tồn tại trả `null` trong danh sách; API cần hợp đồng rõ về 404/partial results, không âm thầm trả bản ghi của tenant khác.
5. **Serializer và TTL:** `StringRedisTemplate` chỉ phù hợp khi dữ liệu lưu bằng chuỗi tương thích; key prefix, serializer, payload và TTL phải thống nhất với đường đọc bình thường. Không mặc định `CacheManager` dùng cùng key vật lý với template.
6. **Connection/timeout:** một lỗi Redis có thể làm cả `multiGet` thất bại. Fallback cần giới hạn số DB load và có circuit breaker/rate limit.
7. **Race với invalidation:** key vừa được tải có thể bị writer invalidated trước `putIfVersionCurrent`; phải có kiểm tra version nguyên tử.

### 6.1. Vì sao không gọi thẳng cache từ mọi method?

Tách một **batch/cache gateway** giúp các API dùng cùng logic key, version, TTL, tenant và quan sát. Nếu mỗi service tự phát N GET mà không có cấu trúc chung, việc tối ưu batching hoặc phát hiện cross-slot rất khó.

Với Spring Cache `@Cacheable`, mỗi lời gọi method thông thường được xử lý theo key; annotation không tự gom mười lời gọi độc lập thành một lệnh `MGET`. Có thể bổ sung một phương thức batch chuyên dụng hoặc repository/cache adapter. Đồng thời nhớ self-invocation qua cùng object có thể bỏ qua proxy-based caching.

## 7. Redis Cluster: hop bổ sung, chuyển hướng và phân phối slot

Redis Cluster phân bố key theo **hash slot** và client có nhiệm vụ tìm đúng node sở hữu slot. Các tình huống có thể thêm chi phí mạng:

- Client dùng topology cũ, nhận phản hồi `MOVED` rồi gửi lại tới node mới.
- Trong quá trình resharding/migration, có thể gặp `ASK` và cần định tuyến lại theo cơ chế cluster.
- Client refresh topology hoặc tạo connection tới một node chưa warm.
- Một batch nhiều key chia trên nhiều node phải được chia thành các sub-batch; fan-out rồi join kết quả có thể làm critical path phụ thuộc node chậm nhất.

~~~text
API Redis Cluster client
  ├─ slot group A -> Node 1 (batch A)
  ├─ slot group B -> Node 2 (batch B)
  └─ slot group C -> Node 3 (batch C)

Response hoàn chỉnh phải đợi các nhóm cần thiết.
~~~

Một request đến nhiều node có thể tận dụng song song, nhưng **tail latency của node chậm nhất ảnh hưởng cả endpoint**. Số node/slot cũng làm tăng số connection, nơi timeout và chi phí merge.

### 7.1. Hash tag: tối ưu locality nhưng đừng tạo hotspot

Ví dụ:

~~~text
product:{t17:42}:summary
product:{t17:42}:price
product:{t17:42}:promotion
~~~

Phần `{t17:42}` là Redis Cluster hash tag, làm các key của **cùng một sản phẩm** rơi vào cùng hash slot. Khi ba thành phần thường đọc chung, điều này có thể cho phép một `MGET` trong cluster và Lua script nhiều key cùng slot.

Nhưng nếu mọi key của toàn tenant dùng `{t17}`, một tenant lớn có thể gây **hot slot** và mất lợi ích phân tán. Thiết kế hash tag phải xét workload, giới hạn batch, phân phối key và tính liên quan nghiệp vụ; không dùng hash tag như một “mẹo” áp dụng hàng loạt.

### 7.2. Latency do failover và routing

Khi failover, client cần khám phá primary mới, làm mới kết nối hoặc xử lý redirect; latency có thể tăng dù Redis command vẫn rất nhanh. Đo **redirect count, topology refresh time, connection errors** và độ trễ yêu cầu trong các thử nghiệm failover, không chỉ đo `PING` hay `GET` khi hệ ổn định.

## 8. Caffeine L1: đánh đổi giữa một RTT và việc giữ bản sao local

Một L1 hit thường bỏ qua RTT Redis:

~~~text
Caffeine L1 hit:
  app memory -> response

Caffeine L1 miss / Redis L2 hit:
  app -> Redis -> app -> populate L1 -> response
~~~

Với hot key, L1 có thể tiết kiệm rất nhiều lượt mạng và QPS Redis. Nhưng **càng nhiều bản sao local, càng khó invalidation đồng bộ**. Một writer cập nhật Redis L2 **không tự xóa** Caffeine L1 trên các JVM khác.

| Lợi ích của L1 | Chi phí / rủi ro |
| --- | --- |
| Giảm RTT và giảm Redis GET QPS | Cần invalidation L1 nhiều instance |
| Hấp thụ hot key cục bộ | Heap/GC và cache metadata mỗi JVM |
| Tiếp tục phục vụ một số request khi Redis bị chậm | Có nguy cơ stale hoặc quyết định fail-open sai |
| Có thể giảm bandwidth Redis | TTL/revision coherence cần được thiết kế và giám sát |

Nếu dùng cache nhiều tầng, cần **read-through/propagation logic thực sự**. `CompositeCacheManager` của Spring không tự cài đặt “L1 kiểm trước, rồi L2, rồi DB” hay đồng bộ evict across JVM.

### 8.1. Một phép tính hit rate minh họa

Giả sử độc lập để ước lượng:

- 80% request hit L1 với thời gian 0,05 ms.
- Trong 20% request miss L1, 90% hit L2 với chi phí thêm 1,5 ms.
- 10% của số L1 miss phải đọc DB với chi phí thêm 10 ms.
- Bỏ qua overhead khác, xét trung bình đơn giản.

~~~text
E[T] ≈ 0,8 × 0,05
     + 0,2 × (0,9 × 1,5 + 0,1 × (1,5 + 10))
     = 0,04 + 0,2 × (1,35 + 1,15)
     = 0,54 ms
~~~

Không lấy **0,54 ms** làm dự đoán thực tế: các nhánh có phân bố latency khác nhau, các sự kiện không nhất thiết độc lập, và p95/p99 có thể chủ yếu do miss đắt. Bài tính giúp hiểu tại sao **giảm RTT ở hot path** có thể hữu ích khi hit rate thực sự đủ cao.

### 8.2. Không hy sinh độ mới để bỏ một round trip

Một cơ chế kiểm revision Redis trên **mỗi L1 hit** có thể tăng độ đúng nhưng cũng đưa một network RTT trở lại hot path. Chọn tần suất revision check theo freshness contract; hoặc dùng sự kiện invalidation đáng tin cậy, TTL L1 ngắn có giới hạn, coherence gate khi mất sự kiện.

Khi L1 bỏ lỡ Pub/Sub và tiếp tục trả bản cũ, hit rate có thể rất cao nhưng **không phải thành công**. Đo stale reads và lag từ DB commit đến khi L1 thực sự ngừng phục vụ phiên bản cũ.

## 9. Payload, serialization, compression và băng thông

Không phải mọi latency là RTT cố định. Khi value lớn, thời gian truyền payload và encode/decode trở nên đáng kể.

Một mô hình đơn giản:

~~~text
T_transfer ≈ payloadBytes / effectiveBandwidth
T_cache_call ≈ RTT + T_transfer + T_codec + T_server
~~~

Ví dụ ứng dụng đọc **5.000 cache hits/giây**, mỗi value payload **20 KiB**:

~~~text
5.000 × 20 KiB/s = 100.000 KiB/s
                 ≈ 97,7 MiB/s
                 ≈ 819 Mbit/s payload
~~~

Con số này **chưa tính** headers, TLS, retransmission, replication, request/response ở các tầng khác. Trên link hiệu dụng khoảng 1 Gbit/s, bandwidth có thể sắp thành nút thắt dù mỗi Redis GET trên server xử lý nhanh.

Các biện pháp:

- **Chỉ lưu field cần thiết** cho projection đang phục vụ; tránh cache entity/graph cực lớn khi API chỉ cần vài trường.
- **Giới hạn batch theo cả số key và tổng byte dự kiến**; 100 key × 1 MiB có thể tệ hơn mười lệnh nhỏ.
- **Thử serializer** (JSON, binary định dạng phù hợp) dựa trên độ tương thích, CPU, size và yêu cầu debug; không mặc định binary luôn nhanh hơn trên mọi workload.
- **Compression** có thể giảm bytes qua mạng nhưng tăng CPU và latency nén/giải nén; chỉ bật khi benchmark cho thấy lợi ích thực.
- **L1 cho hot projections nhỏ** có thể giảm tải mạng nhưng cần ngân sách heap/GC và invalidation đúng.

### 9.1. Đừng gộp mọi giá trị thành một blob lớn

Một blob 200 KiB có thể giảm RTT so với 10 lệnh GET 20 KiB, nhưng nếu endpoint chỉ cần 2 field thì nó buộc tải dư dữ liệu. Lợi ích giảm RTT phải so với **payload amplification** và invalidation amplification. Thiết kế cấu trúc cache dựa trên nhóm field **thường được đọc/cập nhật cùng nhau**.

## 10. Network latency còn làm tăng áp lực concurrency và connection pool

Khi mỗi request chờ Redis lâu hơn, số thao tác đang chờ có thể tăng dù QPS không đổi. Một ước lượng theo **Little's Law**:

~~~text
L ≈ λ × W
~~~

Với 5.000 thao tác Redis/giây và thời gian mỗi thao tác trung bình 4 ms:

~~~text
L ≈ 5.000 × 0,004 = 20 thao tác đồng thời trung bình
~~~

Nếu timeout/retry hoặc latency tăng lên 20 ms:

~~~text
L ≈ 5.000 × 0,020 = 100 thao tác đồng thời trung bình
~~~

Đây là trung bình của số tác vụ đang ở trong hệ, **không tương đương cứng với số Redis connection bắt buộc** vì async/multiplexing, client design và queue khác nhau. Nhưng nó cho thấy vì sao tăng RTT có thể kéo theo memory/queue và nguy cơ saturation ở client.

### 10.1. Backpressure và timeout theo deadline

Một endpoint SLO p99 là 100 ms không nên cho phép:

~~~text
Redis timeout 90 ms
  + retry Redis 90 ms
  + fallback DB 90 ms
  = 270 ms (chưa tính ứng dụng)
~~~

Cần chia **latency budget theo thời gian còn lại** của request:

- Đặt timeout Redis phù hợp và nhỏ hơn deadline tổng, theo loại truy vấn/cache.
- Chỉ retry những lỗi được phép retry; dùng **retry budget**, backoff+jitter và số lần thử giới hạn.
- Khi Redis chậm, có thể bypass cache để DB, nhưng phải có bulkhead/circuit breaker để **không chuyển stampede từ Redis sang DB**.
- Gộp các miss cùng key bằng single-flight, áp dụng limit toàn cụm khi nhiều JVM.
- Giới hạn concurrency và queue, trả lỗi có kiểm soát nếu nguồn không thể chịu tải.

**Không trả dữ liệu stale tùy tiện** chỉ để giữ p99 thấp cho quyền truy cập bị thu hồi, giá chốt thanh toán hay tồn kho quyết định giao dịch. Dùng đường đọc/kiểm tra nguồn đủ tin cậy theo tính chất dữ liệu.

## 11. Chi phí trên đường ghi: xóa và cập nhật cache cũng cần RTT

Một lệnh cập nhật DB có thể yêu cầu:

~~~text
1. BEGIN DB transaction
2. UPDATE Product 42
3. COMMIT DB
4. Redis DEL product:42
5. Publish invalidation tới L1 khác
~~~

Nếu `DEL` và `PUBLISH` nằm **đồng bộ** trong request, các RTT và xử lý của chúng có thể tăng write latency. Nếu làm **bất đồng bộ sau commit**, đường ghi có thể nhanh hơn nhưng dữ liệu cũ tồn tại trong khoảng từ commit đến khi invalidation hoàn tất.

Phân biệt:

- **Write-through / write-behind / cache-aside** có ranh giới consistency và độ trễ khác nhau. Không chọn mô hình chỉ vì giảm một RTT.
- `@CacheEvict(beforeInvocation = false)` **không tự bảo đảm** eviction sau DB commit khi annotation và transaction advice phối hợp theo thứ tự không được xác minh.
- `@TransactionalEventListener(AFTER_COMMIT)` giúp xác định pha sau commit trong Spring, nhưng callback trong JVM **không bền vững qua crash**.
- Khi yêu cầu phát lại sự kiện, dùng **transactional outbox** (ghi event cùng transaction DB) và consumer idempotent, retry có giám sát.
- Caffeine L1 nhiều JVM có thể dùng kênh thông báo; Redis Pub/Sub **không replay** cho subscriber offline. Durable stream/broker hoặc revision check cần thiết nếu mất event là không chấp nhận được.

**Trade-off:** giảm RTT trên write path bằng async invalidation không được biến thành cam kết “read-after-write luôn mới”. Hãy đưa **invalidation lag** và stale read vào SLO.

### 11.1. Stale-fill race sau evict

~~~text
R1: Redis miss, DB.load(rev10), chưa put.
W1: DB COMMIT rev11; evict Redis, tăng generation.
R1: put rev10 sau khi W1 đã evict.
~~~

Nếu không có guard, loader cũ có thể ghi lại bản sai. Với data cần độ mới, sử dụng **generation/versioned key và atomic guarded put** hoặc kiểm tra revision nguồn. Pipelining hay MGET giảm RTT, **không giải quyết race này**.

## 12. Quan sát mạng và cache: cần đo đúng đoạn và đúng percentile

Một bản dashboard tốt không chỉ có một metric `cache_hit_rate`. Nó phải cho thấy kết quả người dùng và nguyên nhân latency.

| Nhóm metric | Nên đo gì? | Ý nghĩa |
| --- | --- | --- |
| API | p50/p95/p99, error rate | Trải nghiệm thật của người dùng |
| Cache L1 | hit/miss, load duration, eviction, heap/GC | L1 có giảm được Redis trips không? |
| Redis L2 | GET/MGET latency từ **client**, hit/miss, command QPS | L2 hoạt động nhanh từ góc nhìn ứng dụng? |
| Network | RTT, packet loss, retransmission, bandwidth, TLS/proxy latency | Bottleneck có nằm ngoài Redis server? |
| Client | connection acquisition wait, in-flight, queue, timeout/retry | Pool hoặc queue có gây tail latency? |
| Redis server | command execution, CPU, memory, slowlog, eviction | Redis đang làm việc nặng hay chậm từ network/client? |
| Cluster | MOVED/ASK, topology refresh, cross-slot errors, node skew | Redis Cluster gây redirect hoặc hotspot? |
| Batched access | Keys/command, batch bytes, pipeline length | Có thật sự giảm số lượt chờ không? |
| Nguồn | DB QPS, query p95/p99, connection pool | Cache miss và fallback có đè nguồn không? |
| Consistency | stale read vượt SLO, commit→invalidation lag, guarded-put rejected | Tối ưu mạng có giữ đúng dữ liệu không? |

Redis `INFO stats` có các bộ đếm như `keyspace_hits` và `keyspace_misses` ở **cấp Redis instance**, không phải hit rate của riêng một cache name nếu Redis phục vụ nhiều ứng dụng. `INFO commandstats` và slowlog giúp quan sát phía server, nhưng **không thay thế latency từ client**.

### 12.1. Instrument trace theo critical path

Ví dụ một distributed trace có thể hiển thị:

~~~text
GET /products/42/overview                    24.0 ms
  auth & context                              2.0 ms
  product summary GET Redis                   3.1 ms
  price GET Redis                             3.4 ms
  promotion GET Redis                         3.0 ms
  render/format                               1.5 ms
  downstream HTTP request                     9.0 ms
  remaining app and response                   ...
~~~

Nếu ba Redis GET đều tuần tự, chúng cùng góp vào critical path. Batching có thể giảm số lần chờ; nếu ba GET đã song song, lợi ích latency có thể nhỏ hơn, dù số command và overhead có thể giảm.

**Dùng span và timing thực**: một span Redis 3 ms có thể phần lớn là connection wait hoặc network chứ không phải Redis server mất 3 ms xử lý GET. So sánh server-side command latency với client-side RTT để tìm đúng nút thắt.

### 12.2. Không cộng p99 của các thành phần để ra p99 API

Nếu Redis A có p99 5 ms và Redis B có p99 5 ms, p99(A+B) **không tự bằng 10 ms**. Tương quan giữa các tail event và cách chúng xếp trong request quyết định phân bố tổng. Benchmark phải báo cáo **p99 endpoint thực**, và dùng p99 từng dependency để giải thích chứ không thay thế.

## 13. Ma trận lựa chọn tối ưu

| Khi vấn đề chính là... | Hướng ưu tiên | Điều phải đánh đổi |
| --- | --- | --- |
| N GET tuần tự cho key đã biết | `MGET`, pipeline hoặc batch adapter | Payload, cross-slot, mapping kết quả |
| Key thường được đọc cùng nhau | Tạo aggregate/projection | TTL/invalidation của các field khác nhau |
| RTT Redis lớn do vị trí mạng | Đặt cache gần app, tối ưu topology | Availability, chi phí liên vùng và placement |
| Một số key cực nóng | Caffeine L1 hoặc local near-cache | Đồng bộ L1, heap, stale risk |
| Redirect Redis Cluster nhiều | Cluster-aware client, topology refresh | Complexity và client config |
| Connection pool wait p99 cao | Điều chỉnh pool/multiplexing, giảm fan-out | Memory/FD, throughput và fairness |
| Payload lớn, bandwidth đầy | Projection nhỏ, serializer, thử compression | CPU và version compatibility |
| Redis timeout kéo dài API | Deadline/timeout, circuit breaker và bounded fallback | DB overload nếu bypass tràn |
| Cache miss sau xóa diện rộng | Single-flight, preload có giới hạn, TTL jitter | Thêm coordination và chi phí preload |
| Cache hit nhanh nhưng stale | Invalidation/revision/coherence gate | Tốn RTT/metadata hoặc giảm hit rate |

Không nên tối ưu bằng cách **tăng TTL vô hạn** để giảm Redis/DB calls. TTL dài có thể giữ dữ liệu cũ và chiếm RAM; freshness là yêu cầu nghiệp vụ. Cũng không dùng `KEYS pattern` để tìm key liên quan trên Redis lớn chỉ vì “một lệnh là ít round trip”: độ phức tạp và block server quan trọng hơn số lần trao đổi.

## 14. Kiểm thử có điều khiển: chứng minh giảm RTT và không làm sai dữ liệu

### 14.1. Đặt workload và đo baseline

Tạo một service với:

~~~http
GET /products/{id}/overview
GET /products?ids=42,43,44,45
PATCH /products/{id}/price
~~~

Cấu hình Redis L2, DB và tùy chọn Caffeine L1. Thử ít nhất ba đường đọc: N GET tuần tự, `MGET`/pipeline khi hợp lệ, và L1 + L2. Giữ cùng phân bố hot/cold key và payload.

Giới hạn tải trong test:

- Tập key cố định, có cả hit, partial miss và cold start.
- TTL giống nhau khi so sánh; key được invalidate sau update.
- Payload nhỏ và lớn để kiểm tra hiệu ứng băng thông.
- Số instance cố định trước khi kiểm thử scale-out.
- Redis ở vị trí mạng đã biết, không trộn số liệu giữa vùng khác nhau.

### 14.2. Tạo fault injection có mục tiêu

| Kịch bản | Phép thử | Điều phải xác minh |
| --- | --- | --- |
| Tăng RTT 1→10 ms | Dùng network proxy trong môi trường test | N GET tuần tự bị ảnh hưởng ra sao so với pipeline/MGET? |
| Thêm packet loss | Giảm chất lượng kết nối có kiểm soát | Timeout/retry và p99 thay đổi thế nào? |
| Redis L2 không sẵn sàng | Ngắt Redis, giữ DB sống | Circuit breaker/bulkhead bảo vệ DB |
| Redis Cluster redirect | Test failover/reshard có giám sát | Client xử lý MOVED/ASK, không retry vô hạn |
| Cross-slot MGET | Key thuộc các slot khác nhau | Có fallback/router chia slot thay vì giả định một MGET |
| Payload lớn | Batch hàng chục value lớn | Cảnh báo batch bytes/queue/bandwidth |
| Caffeine L1 hit | So cùng workload L1 bật/tắt | Redis round trips giảm nhưng stale vẫn trong SLO |
| Invalidation đến trễ | Delay event sau DB commit | Không tuyên bố read-after-write mạnh khi dùng async |
| Stale-fill | Loader đọc rev10, writer commit rev11 rồi evict, loader put | Guard từ chối snapshot cũ |
| Nhiều miss cùng key | Gửi burst request đồng thời | Single-flight/limit giữ DB load trong ngân sách |
| Chuyển AZ/region giả lập | Thay vị trí Redis trong staging | Đo RTT, cost và failover theo topology mới |

Không dùng sleep ngẫu nhiên để “đo” stale-fill: tạo barrier để ép thứ tự loader đọc cũ → writer commit/evict → loader thử put. Với Spring test dùng transaction, cần có **commit thực**; `@Transactional` trên test thường rollback cuối test, nên listener `AFTER_COMMIT` không chạy.

### 14.3. Kết quả mẫu cần báo cáo

| Phương án | RTT Redis đo | Số lượt chờ Redis/request | API p95 | API p99 | DB QPS | Stale vượt SLO |
| --- | --- | --- | --- | --- | --- | --- |
| 3 GET tuần tự | Đo | Đo | Đo | Đo | Đo | Đo |
| MGET / pipeline | Đo | Đo | Đo | Đo | Đo | Đo |
| Caffeine L1 + Redis L2 | Đo | Đo | Đo | Đo | Đo | Đo |
| Aggregate entry | Đo | Đo | Đo | Đo | Đo | Đo |

Không điền số liệu tưởng tượng như kết quả benchmark thực. Nếu p99 cải thiện nhưng DB QPS/Redis memory tăng ngoài ngân sách hoặc response stale, lựa chọn đó chưa đạt mục tiêu DATA_CACHING.

## 15. Bài thực hành tổng hợp

Hãy thiết kế một API sản phẩm với ba nhóm dữ liệu: summary, giá hiển thị và nhãn khuyến mại. Ban đầu lưu ba key Redis, mỗi lần API đọc tuần tự ba lệnh. Sau đó:

1. **Đo baseline:** ghi nhận RTT Redis từ ứng dụng, cache hit rate, số round trips/request, API p50/p95/p99, DB QPS và payload bytes.
2. **Giảm N+1:** thay GET tuần tự bằng `MGET` hoặc pipeline trong phạm vi Redis Cluster cho phép; kiểm tra mapping nil/missing.
3. **Thử aggregate key:** gộp projection thường đọc cùng nhau; so sánh số byte, invalidation khi chỉ giá thay đổi và tần suất miss.
4. **Thêm Caffeine L1:** đo số lượt mạng tiết kiệm được và dựng event invalidation L1 phù hợp; xử lý trường hợp subscriber bỏ lỡ thông báo.
5. **Giới hạn failover:** mô phỏng RTT tăng, Redis timeout, Cluster MOVED/ASK, retry budget và fallback được rate-limit để bảo vệ DB.
6. **Đảm bảo đúng đắn:** khi giá đổi sau commit, những key/biến thể phụ thuộc phải được invalidated; test loader cũ không put sau evict và không trả stale vượt hợp đồng.
7. **Kết luận bằng số liệu:** chỉ ra thay đổi nào thực sự giảm p95/p99, chi phí CPU/memory/bandwidth và tác động tới tính mới.

### Câu hỏi tự kiểm tra

- Vì sao ba Redis GET đều hit vẫn có thể chậm hơn một lần DB query gần ứng dụng?
- Một network hop có luôn tương đương một RTT không?
- `MGET` và pipelining khác nhau ở số **command** và số **lượt chờ phản hồi** thế nào?
- Trong Redis Cluster, vì sao MGET nhiều key không cùng hash slot có thể không thực hiện được như một lệnh?
- Vì sao ép tất cả key một tenant vào cùng hash tag có thể gây hotspot?
- Một `MGET` có bảo đảm giá và nhãn khuyến mại cùng revision nghiệp vụ không?
- Cache hit rate 99% có đủ chứng minh latency và correctness đạt SLO không?
- Khi thêm Caffeine L1, điều gì giảm RTT và điều gì làm invalidation khó hơn?
- Vì sao không thể cộng trực tiếp p99 của ba Redis call để có p99 endpoint?
- Nếu Redis timeout rồi mọi request cùng fallback DB, tác động sẽ ra sao?
- Pipelining có giải quyết stale-fill race hoặc mất event invalidation không?
- Khi tổng payload 20 KiB × 5.000 request/giây, tại sao băng thông cũng đáng lo dù RTT thấp?

**Kết luận:** Cache phân tán chỉ giảm độ trễ khi **lợi ích đọc từ cache lớn hơn chi phí mạng, serialization, queue và coordination**. Độ trễ mạng và số round trips nối tiếp có thể làm một đường cache hit trở thành nút thắt; batching, pipelining, key locality và Caffeine L1 giúp giảm các chi phí này. Nhưng mọi tối ưu phải giữ key đúng phạm vi, TTL/invalidation hợp lý, chống cache stampede và stale-fill, đồng thời được chứng minh bằng **API p95/p99, DB QPS, Redis RTT, băng thông, RAM và độ mới của dữ liệu**.
