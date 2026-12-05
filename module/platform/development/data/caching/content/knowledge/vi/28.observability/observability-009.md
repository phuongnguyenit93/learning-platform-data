# Liên kết trace giữa ứng dụng, cache và nguồn

## 1. Vì sao trace phải nối được ứng dụng, cache và nguồn dữ liệu?

Trong chương **Quan sát hệ thống** của **DATA_CACHING**, thiết kế cache nhằm giảm độ trễ và tải nguồn nhưng vẫn bảo đảm **tính đúng đắn, độ mới và dung lượng**. Khi hệ có Caffeine, Redis, Spring Cache, database hoặc dịch vụ bên ngoài, câu hỏi vận hành không dừng ở “cache HIT bao nhiêu phần trăm?” mà là:

- Request nào trả từ cache mà không truy cập nguồn?
- Request nào MISS và phải đợi DB/API đối tác?
- Redis GET chậm, kết nối Redis chậm hay JSON deserialization chậm?
- Một request có gọi nguồn nhiều lần vì retry, fallback hoặc cache stampede không?
- Lần ghi cache có xảy ra sau DB commit hay loader cũ đã ghi đè value mới?
- Một request p99 chậm là do network RTT, connection pool, lock, serialization hay queue wait?
- Những đường fallback có vượt budget và gây quá tải DB khi Redis lỗi không?

**Distributed tracing** giúp nhìn các bước trong cùng một hành trình xử lý thay vì xem các log rời rạc. Nó không tự chứng minh dữ liệu cache còn đúng; vì thế phải phối hợp traces với metrics, logs, revision/freshness checks và kiến thức nghiệp vụ.

### 1.1. Ví dụ hai request cùng URL nhưng có đường đi khác nhau

Ứng dụng Spring Boot nhận `GET /products/42/card`. Một request có cached DTO ở Redis; request sau bị MISS vì TTL hết và phải truy vấn database.

~~~mermaid
flowchart LR
    U["Client"] --> API["HTTP /products/{id}/card"]
    API --> S["ProductCardService"]
    S --> L1{"Caffeine L1"}
    L1 -- HIT --> RESP["HTTP 200"]
    L1 -- MISS --> L2{"Redis L2"}
    L2 -- HIT --> RESP
    L2 -- MISS --> DB[("Product DB")]
    DB --> L2
    L2 --> L1
    L1 --> RESP
~~~

Một trace minh họa:

~~~text
Trace A — cache HIT nhanh:
HTTP GET /products/{id}/card               8 ms
└─ ProductCardService.read                   6 ms
   └─ cache.lookup [tier=l1, outcome=hit]    0.2 ms

Trace B — Redis MISS, đọc nguồn:
HTTP GET /products/{id}/card              112 ms
└─ ProductCardService.read                 109 ms
   ├─ cache.lookup [tier=l1, miss]           0.2 ms
   ├─ cache.lookup [tier=l2, miss]           8 ms
   │  └─ Redis GET                           6 ms
   ├─ source.load [type=database]           88 ms
   │  ├─ JDBC pool wait                     21 ms
   │  └─ SQL SELECT product                 64 ms
   └─ cache.populate                         9 ms
      └─ Redis SET                           7 ms
~~~

Các số trong ví dụ là **giả định minh họa**, không phải benchmark. Tổng thời gian của các span con không nhất thiết bằng span cha: các operations có thể song song, chồng thời gian, hoặc một phần không được instrument.

### 1.2. Tracing khác metrics và logs như thế nào?

| Tín hiệu | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Trace** | Một request cụ thể đi qua những thành phần nào, chậm ở bước nào? | HTTP → Redis GET → SQL → Redis SET |
| **Metric** | Hệ thống có xu hướng gì trên hàng triệu requests? | cache hit rate, API p99, Redis timeout/s |
| **Log** | Đã xảy ra sự kiện gì và có thông tin chẩn đoán nào? | cache decode failure theo region |
| **Business invariant/check** | Kết quả có đúng scope và đủ mới không? | sourceRevision ≥ requiredRevision |
| **Profile** | CPU/heap đã dùng ở nơi nào? | JSON deserializer chiếm CPU trên MISS |

Trace tốt giúp chỉ ra nguyên nhân khả nghi, nhưng không thay profiling, source-of-truth checks hoặc load test. Nếu bạn chỉ lấy trace của các request chậm, phải chú ý sampling bias khi diễn giải tỷ lệ HIT/MISS.

### 1.3. Kết quả học tập

Sau bài này, bạn có thể:

1. Vẽ đường đi **HTTP → service → L1 Caffeine → L2 Redis → DB/HTTP nguồn**, với spans phân biệt HIT, MISS, ERROR, fallback và populate.
2. Hiểu `traceId`, `spanId`, parent-child, links và propagation theo W3C Trace Context.
3. Dùng Spring Boot, Micrometer Observation/Tracing và OpenTelemetry (OTel) đúng phạm vi version để tạo và nối spans.
4. Không nhầm span Redis command với logical cache lookup và không kết luận “không có SQL span” tức cache HIT khi instrumentation thiếu.
5. Gắn attributes có cardinality hữu hạn và bảo vệ tenant/user/PII khỏi telemetry.
6. Giữ trace context qua HTTP, async executors, Reactor và message processing theo topology thực.
7. Chẩn đoán p95/p99, Redis pool, JDBC pool, retry, cache stampede và độ trễ invalidation.
8. Liên kết traces với cache metrics, exemplars và logs có `traceId/spanId`.
9. Thiết kế sampling, retention và overhead budgets không làm hệ production chậm hơn đáng kể.
10. Viết bài kiểm thử/diễn tập chứng minh các spans đúng quan hệ trên cả cache HIT và MISS.

## 2. Mô hình trace, span và các ranh giới ngữ cảnh

### 2.1. Trace là một hành trình, span là một khoảng công việc

Một **trace** biểu diễn hoạt động xuyên nhiều thành phần được nối bằng ngữ cảnh. Mỗi **span** thường có:

- `traceId`: ID chung của trace.
- `spanId`: ID riêng cho span.
- `parentSpanId` hoặc quan hệ parent: span cha khi có.
- Span name và kind (SERVER, CLIENT, INTERNAL, PRODUCER, CONSUMER).
- Start/end timestamps và duration.
- Attributes có cấu trúc, events và status/error details.
- Links tới spans ở traces khác khi có **quan hệ nhân quả nhưng không cùng parent-chain**.

Ví dụ:

~~~text
traceId = 80e1e5a4... (cùng cho trace)
spanId  = 4bb7...     (HTTP server span)
spanId  = c52d...     (Redis client span có parent server/service span)
~~~

Một Redis key **không tự mang trace context** và không trở thành parent của request đã đọc nó. Span liên kết dựa trên **quá trình thực thi được instrument**, không dựa vào việc hai requests cùng đọc `Product#42`.

### 2.2. Span cha/con vs cùng trace vs span links

~~~mermaid
flowchart TD
    HTTP["SERVER HTTP GET /products/{id}"] --> SVC["INTERNAL product.read"]
    SVC --> CACHE["INTERNAL cache.lookup"]
    CACHE --> REDIS["CLIENT Redis GET"]
    SVC --> SOURCE["CLIENT DB SELECT"]
    SOURCE --> DB[("Database")]
    SVC --> WRITE["INTERNAL cache.populate"]
    WRITE --> SET["CLIENT Redis SET"]
~~~

**Parent-child:** Redis GET xảy ra bên trong cache lookup của request nên thường là child span trong cùng trace.

**Link:** Một event invalidation được xử lý **sau đó** bởi worker khác có thể tạo trace riêng và có span link tới trace context của message producer nếu hệ vận chuyển metadata. Không nên ép consumer của một outbox chạy nhiều phút sau thành child span của HTTP request vốn đã kết thúc.

**Không cùng trace:** Hai request độc lập cùng key từ hai users có trace IDs khác nhau. Không gộp chúng thành một trace chỉ vì dùng chung key hoặc Redis.

### 2.3. Span kinds hữu ích khi đọc trace

| Kind | Trường hợp | Ghi chú |
| --- | --- | --- |
| `SERVER` | Spring HTTP server nhận request | Tạo root/tiếp nối trace khi có inbound context |
| `INTERNAL` | `cache.lookup`, `source.load`, serializer, fallback decision | Công việc trong một process |
| `CLIENT` | Redis command, JDBC query, gọi HTTP provider | Outbound operation; DB spans thường do client instrument |
| `PRODUCER` | Publish invalidate event/message | Có thể tạo propagation context |
| `CONSUMER` | Worker nhận invalidate event/message | Parent hoặc link theo messaging semantics/topology |

Các tên/semantics cụ thể phụ thuộc thư viện và version. Đừng tự tạo thêm `SERVER` cho mỗi service method hay tạo `CLIENT` cho một Caffeine in-memory lookup chỉ để dashboard nhìn giống Redis.

### 2.4. W3C Trace Context qua HTTP

Header minh họa:

~~~http
GET /api/products/42 HTTP/1.1
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendorname=opaque
~~~

Theo W3C Trace Context, `traceparent` version `00` mang trace ID 16 bytes, parent ID 8 bytes và flags; các ID ví dụ trên chỉ để minh họa. `tracestate` chứa các entry theo quy tắc chuẩn phục vụ tracing vendors, **không phải nơi ghi token, tên người dùng hay cache key**.

Các service tiếp nhận context, tạo span riêng, và khi gọi HTTP tiếp sẽ **inject traceparent mới** với cùng trace ID và span ID của outbound/current span. Cần tin nguồn inbound context ở mức phù hợp và không coi tracing headers là dữ liệu xác thực.

### 2.5. Baggage khác traceparent và có rủi ro riêng

W3C Baggage có thể truyền key-value thông qua nhiều services nếu được cấu hình. Baggage là metadata cross-boundary dễ lọt ra đối tác HTTP, proxies và logs.

**Không đưa** password, bearer token, email, địa chỉ, customer ID nhạy cảm, raw tenant ID, cache value hoặc financial data vào baggage. Nếu cần routing/debug, dùng **thuộc tính thấp nhạy cảm và được allowlist**, áp giới hạn kích thước/retention và đánh giá khả năng xuất ra bên ngoài. Trace ID không phải một session credential.

### 2.6. Span duration không tự chứng minh nguồn “làm việc” từng ấy thời gian

Một Redis client span 30 ms có thể gồm network RTT, queueing ở client, connection acquisition hoặc server reply wait; nó không đồng nghĩa Redis server dùng 30 ms CPU. Một DB span 100 ms có thể gồm pool wait hoặc transaction locks tùy điểm instrument. Cần xem **span boundaries** của thư viện, metrics bên phía server và runtime.

Tránh đánh giá bằng cách cộng toàn bộ durations của spans con: các span có thể lồng nhau hoặc song song. Để tìm critical path, hãy xem timeline/waterfall, gaps và những bước thực sự nối tiếp.

## 3. Nhận diện chính xác HIT, MISS, populate và fallback trong trace

### 3.1. Cache lookup phải có outcome rõ ràng

Với mỗi logical cache access:

~~~text
cache.lookup:
    cache.name = productCard
    cache.tier = redis
    cache.operation = get
    cache.outcome = hit | miss | error
    cache.result_state = valid | stale | invalid (nếu có validator)
~~~

Đây là **mô hình attributes đề xuất**, không phải tên OpenTelemetry semantic conventions bắt buộc của mọi Redis/Caffeine/Spring Cache integration. Các attributes `cache.*` có thể là custom low-cardinality keys; chọn convention ổn định và document version. Không gắn raw key hoặc DTO body.

### 3.2. Ba đường đi cần phân biệt

**HIT hợp lệ:**

~~~text
HTTP GET
└─ product.read
   ├─ authorization.check
   └─ cache.lookup [tier=redis, outcome=hit, state=valid]
      └─ Redis GET
(no source load span)
~~~

**MISS → DB → populate:**

~~~text
HTTP GET
└─ product.read
   ├─ authorization.check
   ├─ cache.lookup [tier=redis, outcome=miss]
   │  └─ Redis GET
   ├─ source.load [source=database, outcome=success]
   │  └─ JDBC SELECT
   └─ cache.populate [outcome=success]
      └─ Redis SET
~~~

**Cache I/O error → bounded source fallback:**

~~~text
HTTP GET
└─ product.read
   ├─ authorization.check
   ├─ cache.lookup [tier=redis, outcome=error, error.type=timeout]
   │  └─ Redis GET [status=ERROR]
   ├─ source.fallback [reason=cache_unavailable, admission=accepted]
   │  └─ JDBC SELECT
   └─ cache.populate [outcome=failed]
      └─ Redis SET [status=ERROR]
~~~

**Không có source span** trên một trace có thể do cache HIT, nhưng cũng có thể do **missing instrumentation, sampling, early return, lỗi trước nguồn, request bị chặn quyền hoặc downstream không truyền context**. Luôn đối chiếu code path và metrics.

### 3.3. Cache HIT có thể chưa được phép phục vụ

Một `GET` Redis trả bytes nhưng ứng dụng phát hiện:

- TTL của Redis còn nhưng business `freshUntil` đã hết.
- Product revision thấp hơn `requiredRevision`.
- Tenant hoặc authorization scope không khớp.
- JSON deserialize lỗi hoặc schema/codec version không tương thích.
- Negative-cache marker chỉ hợp lệ một cửa sổ ngắn.
- Value đã được invalidated ở một tầng khác.

Khi đó phân loại **raw cache HIT** khác **usable cache HIT**:

~~~text
Redis GET: bytes_present=true
cache.decode: success
cache.validate: stale_revision
cache.lookup: outcome=invalid
source.load: reason=revision_refresh
~~~

Đếm Redis raw hits là cache success có thể che lỗi correctness. Trace phải làm rõ tại **điểm ra quyết định nghiệp vụ**, không chỉ ở Redis command.

### 3.4. Negative caching và retry không được ghi nhầm làm success

Một kết quả `NOT_FOUND` đã được xác nhận từ nguồn có thể là **negative cache HIT**, khác error của Redis hoặc HTTP `500`. Định nghĩa `cache.outcome=negative_hit` nếu cần và có cache policy riêng. Không lưu timeout/`429`/`5xx` thành cached product value chỉ để sinh spans HIT.

Nếu có retry, mỗi attempt có thể có span client riêng trong một **logical source.load** span; cũng cần metric retry count. Ví dụ:

~~~text
source.load [attempts=2]
  ├─ HTTP GET vendor attempt 1 [503]
  └─ HTTP GET vendor attempt 2 [200]
~~~

Nếu retries kéo dài quá request deadline, cần biết tổng time budget, backoff wait và circuit breaker decisions, không chỉ kết quả HTTP attempt cuối.

### 3.5. Chọn cấp độ span để tránh instrumentation quá dày

| Mức chi tiết | Lợi ích | Tác hại khi lạm dụng |
| --- | --- | --- |
| HTTP server root span | Có đường tổng | Không chỉ rõ cache path |
| Một `cache.lookup` logical span | HIT/MISS và decision | Rẻ, đáng quan sát |
| Redis client command span | RTT và lỗi mỗi command | Có thể rất nhiều với batching/loops |
| Source load span | Quan hệ MISS → nguồn | Dễ phân tích p99 |
| Serialization/decode span | Hữu ích khi payload lớn/bị lỗi | Overhead đáng kể nếu value nhỏ |
| Per-field DTO spans | Thường không đáng | Cardinality/trace bùng nổ |
| Async invalidation span + link | Hiểu event lag và failure | Cần propagation đúng và boundaries rõ |

Một Caffeine HIT chỉ mất vài microseconds có thể không đáng tạo span riêng cho mọi GET ở 100.000 QPS; dùng **metrics/Observation nhẹ hơn, sampling và chọn spans theo mục tiêu**. Nếu trace volume lớn, tập trung logical cache decisions, source calls và slow/error paths.

## 4. Thiết kế topology trace cho Caffeine L1, Redis L2 và nguồn

### 4.1. Hai tầng có đường đi thực khác nhau

~~~mermaid
flowchart TD
    HTTP["SERVER HTTP GET"] --> READ["INTERNAL product.read"]
    READ --> L1{"Caffeine L1 lookup"}
    L1 -- HIT --> RETURN["Respond with DTO"]
    L1 -- MISS --> L2{"Redis L2 lookup"}
    L2 -- HIT --> L1PUT["Caffeine populate"]
    L1PUT --> RETURN
    L2 -- MISS --> DB["Database / upstream API"]
    DB --> L2PUT["Redis populate"]
    L2PUT --> L1PUT
~~~

Dưới cùng một route, nên có hai tập attributes: `cache.tier=l1/l2` và `cache.outcome`. Không suy Redis GET absent là lỗi instrumentation khi Caffeine L1 HIT; một trace đúng là có thể hoàn toàn **không có Redis span** trên L1 HIT.

### 4.2. Bảng quan sát theo đường đi

| Path | L1 outcome | Redis L2 outcome | Source span | Đọc ý nghĩa |
| --- | --- | --- | --- | --- |
| L1 HIT | HIT | Không gọi | Không gọi | Cache nóng trong JVM |
| L1 MISS, L2 HIT | MISS | HIT | Không gọi | Một Redis read |
| L1 MISS, L2 MISS | MISS | MISS | Có | Nạp nguồn và populate |
| L1 error | ERROR | Tùy fallback | Tùy policy | Không nhầm với MISS |
| L2 timeout | MISS | ERROR | Có nếu được phép | Bounded bypass/source admission |
| Stale value | HIT nhưng invalid | Tùy layer | Revalidate/reload | Business freshness decision |
| Cold start | MISS nhiều | MISS nhiều | Nhiều | Cần prewarm/source budget |
| Cache stampede | MISS trùng key | MISS trùng key | Nhiều calls trùng | Cần single-flight/coalescing |

`Source span` trong bảng là **kỳ vọng khi instrument đầy đủ**; nếu JDBC calls không được instrument thì trace có thể thiếu dù DB thực đã chạy.

### 4.3. Một span Redis không nói được cache HIT hay MISS

Một `Redis GET` successful thường chỉ chứng minh client/server hoàn thành command và đo latency. Redis có thể trả `nil` hoặc bytes. Muốn biết logical cache hit:

- Đo kết quả lookup ở **cache abstraction layer**.
- Đo decode/validation thành công nếu bytes tồn tại.
- Gắn outcome vào span logic hoặc event phù hợp.
- Không sửa Redis command span thành HIT chỉ vì command không trả error.

### 4.4. Redis pipelining/MGET có thể là một operation nhiều key

Một `MGET` đọc 100 keys tạo một Redis command span, nhưng có thể có 70 HIT, 30 MISS. Nếu metrics phải đếm per-key outcome thì instrument ở batch decoder, còn trace chỉ nên mô tả **batch size và hit/miss counts** có số liệu tổng hợp:

~~~text
cache.batch_lookup:
    cache.name=productCard
    cache.tier=redis
    cache.batch.size=100
    cache.batch.hit_count=70
    cache.batch.miss_count=30
  └─ Redis MGET [command=GET_BATCH]
~~~

`cache.batch.size` hoặc counts có thể là **span attributes** cho chẩn đoán, không dùng raw keys làm labels metrics. Số attributes/operation phải được giới hạn; không tạo một span con cho mỗi value khi không cần.

### 4.5. Cache key và tenant data không được lộ trong spans

Sai:

~~~text
cache.key = customer:email=an@example.test:token=secret
db.statement = SELECT * FROM orders WHERE email='an@example.test'
span.name = /orders/463882719
~~~

Đúng hơn:

~~~text
cache.name = orderSummary
cache.tier = redis
cache.outcome = hit
http.route = /orders/{id}
db.operation = SELECT
source.name = orders-db
~~~

Nếu điều tra một key cụ thể, có thể ghi **opaque, permission-controlled fingerprint** vào logs/traces theo quy trình bảo mật; không biến nó thành metric label có cardinality vô hạn. Không ghi full SQL với literal parameters chứa PII vào production tracing nếu chưa redact/limit.

## 5. Spring Boot, Micrometer Observation/Tracing và OpenTelemetry

### 5.1. Tạo pipeline tracing có thể kiểm chứng

~~~mermaid
flowchart LR
    APP["Spring Boot API"] --> OBS["Micrometer Observation"]
    OBS --> M["Micrometer Metrics"]
    OBS --> T["Micrometer Tracing + OpenTelemetry bridge"]
    M --> PROM["Prometheus-compatible backend"]
    T --> OTLP["OTLP exporter"]
    OTLP --> COL["OTel Collector"]
    COL --> TRACE["Jaeger/Tempo/trace backend"]
    APP --> LOGS["Structured logs + trace/span IDs"]
~~~

**Micrometer Observation** mô tả một khoảng công việc có thể được xử lý bởi metrics và tracing handlers. **Micrometer Tracing** là abstraction của tracing, có bridge sang OpenTelemetry (OTel). **OpenTelemetry Collector** là thành phần nhận/xử lý/chuyển telemetry; không tự làm Redis/JDBC được instrument nếu ứng dụng thiếu instrumentations.

### 5.2. Gradle dependencies minh họa cho Spring Boot 3.x

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springframework.boot:spring-boot-starter-data-redis'
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'

    implementation 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
~~~

Dự án thực cần dependency management/BOM phù hợp Spring Boot release. Khi dùng OTel Java agent, phải kiểm auto-instrumentations đã bật và tránh **double spans** với native instrumentation. Không khẳng định các dependencies này tự cung cấp logical Spring Cache HIT/MISS.

### 5.3. YAML mẫu export và sampling

~~~yaml
spring:
  application:
    name: product-api

management:
  tracing:
    sampling:
      probability: 0.10
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
~~~

Các property names kiểu Spring Boot 3.x, version/exporter/protocol cần được kiểm ở dự án cụ thể. Endpoint Collector chỉ để minh họa. Sampling 0.10 là xác suất, không phải đúng 10% request và **không phải** “10% request chậm nhất”. Không công khai Actuator endpoints/metrics nhạy cảm không bảo vệ.

### 5.4. Điểm instrument và mức tự động hóa

| Vị trí | Cách thường dùng | Điều phải thử |
| --- | --- | --- |
| HTTP server | Spring MVC/WebFlux Observation | Root/continuation SERVER span |
| HTTP client | Boot-managed `RestClient.Builder`/`WebClient.Builder` | CLIENT span + propagation |
| Service method | Manual `Observation` hoặc AOP | Span scope và error handling |
| Spring Cache | Decorator/adapter tùy chỉnh | Logical HIT/MISS/ERROR có mặt không |
| Caffeine | Cache stats + custom Observation | Local HIT không có network span |
| Redis | Lettuce/agent/client instrumentation | Command span, RTT/retries |
| JDBC/JPA | Instrumented datasource/agent | Có SQL span và pool wait không |
| Async message | Producer/consumer instrumentation | Parent/link context |
| Logs | MDC traceId/spanId | Truy xuất log mà không lộ PII |

Đừng suy Redis/JDBC có spans chỉ vì thêm starters tương ứng. Kiểm trace và metrics thật trên staging, nhận biết instrumentation missing và cấu hình sampling.

### 5.5. Xác minh baseline trước khi tự tạo spans

Gửi request test, tìm HTTP server span trong backend, xác minh `service.name`/env/version. Thử một Redis GET, một JDBC query và một outbound HTTP call; xem có command/query/client spans và đúng trace IDs hay chưa. Kiểm OTel exporter/Collector không block business requests lúc backend telemetry lỗi. Khi cả agent và thư viện cùng instrument một operation, tìm double spans trước khi bật production.

## 6. Instrument tại ranh giới cache, không chỉ trong @Cacheable body

### 6.1. @Cacheable method body không chạy trên HIT

~~~java
@Cacheable(cacheNames = "productCard", key = "#tenant + ':' + #id")
public ProductCard load(String tenant, long id) {
    // Không chạy khi proxy tìm được cache HIT.
    return repository.loadCard(tenant, id);
}
~~~

Nếu tạo span ở body, sẽ thấy source load trên MISS nhưng **không thấy HIT**. Muốn logical `cache.lookup`, instrument trên `Cache.get`, custom Cache decorator hoặc cache-aside adapter. Facade span bên ngoài proxy có thể đo tổng latency nhưng không biết HIT/MISS nếu không có access tới cache outcome.

### 6.2. Ví dụ manual cache-aside + Micrometer Observation

~~~java
@Service
public class ProductCardReader {
    private final CacheManager caches;
    private final ProductRepository source;
    private final AuthorizationService auth;
    private final ObservationRegistry registry;

    public ProductCardReader(
        CacheManager caches, ProductRepository source,
        AuthorizationService auth, ObservationRegistry registry) {
        this.caches = caches;
        this.source = source;
        this.auth = auth;
        this.registry = registry;
    }

    public ProductCard get(AuthenticatedUser user, long id) {
        // Không đặt kiểm quyền trong method body bị @Cacheable bỏ qua.
        String tenant = auth.requireCanViewProduct(user, id);
        String key = "tenant=" + tenant + ":product=" + id;
        Cache cache = Objects.requireNonNull(
            caches.getCache("productCard"));

        ProductCard hit = lookup(cache, key);
        if (hit != null) {
            return hit; // Production phải validate scope/freshness.
        }

        ProductCard fresh = observeSource(
            () -> source.loadCard(tenant, id));
        if (fresh == null) {
            throw new ProductNotFoundException(id);
        }
        observePopulate(() -> cache.put(key, fresh));
        return fresh;
    }

    private ProductCard lookup(Cache cache, String key) {
        Observation o = Observation.start("cache.lookup", registry)
            .lowCardinalityKeyValue("cache.name", "productCard")
            .lowCardinalityKeyValue("cache.tier", "redis");
        try (Observation.Scope ignored = o.openScope()) {
            ProductCard value = cache.get(key, ProductCard.class);
            o.lowCardinalityKeyValue(
                "cache.outcome", value == null ? "miss" : "hit");
            return value;
        } catch (RuntimeException e) {
            o.lowCardinalityKeyValue("cache.outcome", "error");
            o.error(e);
            throw e; // Bounded fallback thuộc policy khác.
        } finally {
            o.stop();
        }
    }

    private ProductCard observeSource(Supplier<ProductCard> load) {
        Observation o = Observation.start("source.load", registry)
            .lowCardinalityKeyValue("source.type", "database");
        try (Observation.Scope ignored = o.openScope()) {
            return load.get();
        } catch (RuntimeException e) {
            o.error(e);
            throw e;
        } finally {
            o.stop();
        }
    }

    private void observePopulate(Runnable put) {
        Observation o = Observation.start("cache.populate", registry)
            .lowCardinalityKeyValue("cache.name", "productCard");
        try (Observation.Scope ignored = o.openScope()) {
            put.run();
        } catch (RuntimeException e) {
            o.error(e);
            throw e;
        } finally {
            o.stop();
        }
    }
}
~~~

Đây là **mẫu ranh giới observability**, chưa phải implementation cache production. Lược imports và các class ứng dụng như `AuthorizationService`, `AuthenticatedUser`, repository. `cache.tier=redis` chỉ đúng khi cache thực là Redis; với hai tầng tạo observations riêng. Bổ sung TTL, negative caching, concurrency budget, source version guard, tenant validation và stale-fill protection theo hợp đồng nghiệp vụ.

### 6.3. Redis GET span không tự cho biết cached value có dùng được không

~~~text
cache.lookup [outcome=hit, tier=redis, 8ms]
  └─ Redis GET [command completed, 6ms]
~~~

Command span cho biết network/operation duration. Logical span ở adapter cho biết bytes được decode/validate và dùng để trả response hay bị từ chối do stale/corrupt/scope mismatch. Một Redis GET thành công **không tương đương usable cache HIT**.

### 6.4. Span names và labels không chứa ID nhạy cảm

Sai:

~~~text
span.name = GET /orders/9923713
cache.key = profile:email=user@example.test:token=secret
~~~

Đúng hơn:

~~~text
span.name = cache.lookup
cache.name = productCard
cache.tier = redis
cache.outcome = hit
http.route = /orders/{id}
~~~

Nếu cần correlate một resource cụ thể, dùng protected trace/log với fingerprint/opaque ID được kiểm soát. Không đưa raw Redis keys, SQL bind values, email, tokens, tenant IDs không được phép hoặc PII vào metric labels/span names.

### 6.5. Cache child ERROR nhưng HTTP root có thể thành công

~~~text
cache.lookup [ERROR, Redis timeout]
source.fallback [admitted=true]
source.load [success]
HTTP GET /products/{id} [200 success]
~~~

Điều này không mâu thuẫn: hệ đã graceful degrade, nhưng sự cố cache vẫn cần được ghi lại. Nếu DB/source fallback cũng thất bại và API trả 5xx, root span phải có outcome/error phù hợp.

### 6.6. @Observed và AOP cần kiểm trong runtime thật

Một số codebase dùng `@Observed`, nhưng method observation có thể đòi `ObservedAspect`/AOP instrumentation; self-invocation và thứ tự advisors với `@Cacheable` có thể ảnh hưởng span xuất hiện trên HIT. **Không suy từ annotation rằng tracing đang chạy**, phải kiểm trace sau khi gọi qua Spring-managed proxy.

## 7. Caffeine L1 và Redis L2: phân tích spans cho từng tầng

### 7.1. Caffeine là local object cache, không có Redis network RTT

~~~java
Cache<ProductKey, ProductCard> local = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();
~~~

Một Caffeine HIT ở JVM không tạo Redis client span, vì không có network call. Nếu ứng dụng vừa bật Caffeine L1 vừa Redis L2, logical tracing nên phân biệt `cache.tier=l1` và `cache.tier=l2`.

| Path | L1 span | Redis span | Source span |
| --- | --- | --- | --- |
| L1 HIT | `cache.lookup hit` | Không có | Không có |
| L1 MISS, L2 HIT | `cache.lookup miss` | `Redis GET` + logical L2 HIT | Không có |
| L1 MISS, L2 MISS | `cache.lookup miss` | `Redis GET MISS` | `source.load` |
| Redis timeout | L1 MISS | `Redis GET ERROR` | Có nếu fallback được cho phép |
| L1 stale, L2 fresh | L1 invalid | `Redis GET` | Có thể không |
| L1/L2 cùng MISS do deploy | MISS hàng loạt | Nhiều GET/SET | Source loads dễ stampede |

Thống kê Caffeine nên dùng metrics của provider khi có thể. Không nhất thiết tạo trace spans cho từng GET chỉ mất microseconds ở 100.000 QPS; overhead có thể lớn hơn lợi ích. Metrics và sampled logical observations thường đủ.

### 7.2. Một lookup logic có thể lồng Redis client span

~~~text
HTTP server GET
└─ product.read
   ├─ cache.lookup [tier=l1, outcome=miss, 0.1ms]
   ├─ cache.lookup [tier=l2, outcome=hit, 14ms]
   │  └─ Redis GET [CLIENT, 11ms]
   └─ cache.populate [tier=l1, 0.1ms]
~~~

Chênh lệch giữa logical `cache.lookup` và Redis `GET` có thể do serializer, validation, scheduling hoặc instrumentation boundaries. Không coi chênh lệch là Redis server CPU; đo client/Redis/heap tương ứng.

### 7.3. Redis MGET/pipelining khác nhiều GET tuần tự

~~~text
100 sequential Redis GET:
    nhiều network round trips, nhiều client command spans.

1 Redis MGET cho 100 keys:
    một command span, nhiều key-level outcomes.
~~~

Một batch lookup có thể đo:

~~~text
cache.batch_lookup:
    cache.name=productCard
    cache.tier=redis
    cache.batch.size=100
    cache.batch.hit_count=70
    cache.batch.miss_count=30
  └─ Redis MGET
~~~

Các attributes là **đề xuất custom**, không phải chuẩn bắt buộc. Không tạo 100 child spans cho từng key chỉ để đạt HIT rate nếu aggregation đủ; nhưng vẫn cần metrics per-key hit/miss được tính đúng. Với Redis Cluster, MGET có thể bị giới hạn/routed theo slots tùy client và topology — kiểm execution plan, không suy một method call luôn là một RTT.

### 7.4. Client timeout, pool wait và server processing khác nhau

Một span `Redis GET 50 ms` có thể bao gồm connection acquisition, reconnect, retry, network RTT, Redis server wait hoặc decode tùy instrumentation. Xem thêm:

- Redis command latency từ server metrics.
- Client connection pool active/idle/wait và timeouts.
- Cluster redirect `MOVED/ASK` và retries.
- Network RTT/tail latency theo availability zone/region.
- CPU/GC và deserializer duration phía JVM.
- Payload size/serialization overhead.

Một Redis GET thành công không nói cache key có value hợp lệ: `nil` là MISS, bytes là raw hit, DTO validated mới là **usable HIT**.

### 7.5. Không để Redis client instrumentation che lỗi decode

~~~text
Redis GET status=OK, bytes_present=true
cache.decode status=error, kind=unsupported_schema
cache.lookup outcome=invalid
source.fallback allowed/denied theo policy
~~~

Redis command span có thể hoàn toàn xanh trong khi Spring RedisCacheManager/Jackson serializer ném exception. Instrument ở decoder/adapter boundary, ghi lỗi theo loại (schema, KMS, invalid payload, scope) và kiểm nguồn fallback có quota. Không auto-evict mọi key chỉ để biến một trace đỏ thành xanh.

### 7.6. Mất invalidation ở L1 có thể không xuất hiện trên lookup span

Caffeine HIT không chạm Redis. Nếu node bỏ lỡ event invalidation và phục vụ rev10 dù Redis đã có rev11, trace chỉ thấy `cache.lookup=hit`. Cần freshness/revision checks và metrics về required revision, invalidation lag, cache age. **Tracing cho biết đường đi đã xảy ra, không tự kiểm tính đúng đắn của dữ liệu.**

## 8. Theo vết từ cache MISS xuống database và dịch vụ bên ngoài

### 8.1. Logical source load và client operation span khác nhau

~~~mermaid
flowchart TD
    S["product.read"] --> LOOK["cache.lookup MISS"]
    S --> LOAD["source.load"]
    LOAD --> DB["JDBC SELECT / R2DBC query"]
    LOAD --> HTTP["HTTP external service"]
    DB --> V["validate source DTO"]
    HTTP --> V
    V --> PUT["cache.populate"]
~~~

`source.load` span có thể bao cả retries, decode, validation và fallback. `CLIENT` spans ở JDBC/HTTP cho biết operation cụ thể. Nếu một HTTP GET trả 200 nhưng business validation thất bại, logical `source.load` phải phản ánh lỗi semantics, không chỉ HTTP status.

### 8.2. JDBC pool wait khác DB query duration

~~~text
source.load [total=140ms]
  ├─ connection.acquire [45ms]  (nếu instrument riêng)
  └─ JDBC SELECT [87ms]
~~~

Một JDBC span 130 ms không đủ kết luận “DB chạy SQL 130 ms”; phải xem nó bắt đầu trước hay sau connection acquisition, có queuing, transaction locks, prepared statement setup hay retries. Kết hợp HikariCP pool metrics (active, idle, pending, acquire time) và SQL/DB server metrics. **Không mặc định Spring Data JPA starter tự tạo JDBC spans**; có thể phải dùng OTel Java agent, instrumented datasource, library tương thích hoặc manual observations.

### 8.3. HTTP client dùng builder đã được instrumentation cấu hình

Ví dụ:

~~~java
@Service
public class PartnerCatalogClient {
    private final RestClient client;

    public PartnerCatalogClient(RestClient.Builder builder) {
        this.client = builder
            .baseUrl("https://partner.example.test")
            .build();
    }

    public PartnerCard fetch(String sku) {
        return client.get()
            .uri("/catalog/items/{sku}", sku)
            .retrieve()
            .body(PartnerCard.class);
    }
}
~~~

`PartnerCard` là DTO do ứng dụng định nghĩa. Đoạn này lược credential handling, timeout, retry policy, schema validation và imports. Với Spring Boot-managed builder và client observation/tracing được cấu hình đúng, outbound spans và `traceparent` **có thể được inject tự động**. Nếu dùng `RestClient.builder()` trực tiếp hoặc HTTP library không instrument, context có thể không được propagate — cần test thực tế.

### 8.4. Downstream không hỗ trợ tracing thì dừng ở client span

~~~text
product-api HTTP SERVER
└─ PartnerCatalogClient HTTP CLIENT
     └─ (outbound HTTP traceparent nếu được inject)
          └─ partner-api SERVER (chỉ thấy khi partner instrument
                               và traces có thể truy cập)
~~~

Với SaaS bên ngoài, thường bạn chỉ có CLIENT span và HTTP status/latency, không có spans nội bộ của provider. Không gửi `baggage` chứa PII hoặc business secrets sang downstream; tracer headers không phải credential, propagation phải theo egress privacy policy.

### 8.5. Một retry có thể tạo nhiều client spans

~~~text
source.load [390ms]
  ├─ HTTP attempt 1 [120ms, timeout]
  ├─ retry.backoff [100ms]
  └─ HTTP attempt 2 [150ms, 200]
~~~

Các số minh họa. Nếu chỉ quan sát attempt 2, sẽ bỏ lỡ phần lớn request latency. Đo retry count, timeout budget, rate limit và backoff. Không retry vô hạn gây cache stampede hoặc vượt upstream quota; cùng trace ID không làm retry trở nên idempotent.

### 8.6. Cache HIT vẫn có thể có DB query hợp lệ

Một API có thể cache ProductCard nhưng vẫn truy vấn DB để xác thực entitlement mới, inventory hoặc transaction state. Vì vậy Redis HIT + DB SELECT trong một trace **không tự chứng minh cache vô dụng**; phải xem **dependency nào đang được cache**. Ngược lại, không có JDBC span có thể do request bị từ chối auth, nguồn ở service khác, sampling hoặc thiếu JDBC instrumentation.

### 8.7. Background refresh có trace riêng

~~~text
cache.refresh.job [scheduler root span]
  ├─ source.load [database]
  ├─ cache.validate_revision
  └─ Redis SET
~~~

Một scheduled refresh không nên bị ép làm child của HTTP request đã kết thúc nhiều phút trước. Nếu một request enqueue refresh event, có thể link producer và consumer spans qua message context hoặc span links; parent-child chỉ phù hợp khi topology/semantics thực sự là tiếp nối cùng operation.

## 9. Truyền trace context qua nhiều JVM và công việc bất đồng bộ

### 9.1. HTTP request context không tự vượt mọi ranh giới

Một luồng phân tán:

~~~mermaid
flowchart LR
    USER["Client"] --> API["Spring API JVM A"]
    API --> HTTP["HTTP CLIENT call"]
    HTTP --> INVENTORY["Inventory JVM B"]
    API --> CACHE["Shared Redis"]
    API --> QUEUE["Invalidate event"]
    QUEUE --> WORKER["Refresh worker JVM C"]
~~~

Qua HTTP A→B, W3C `traceparent` có thể được inject/extract tự động khi cả client/server được instrument đúng. Qua queue, cần message propagation. Với Redis làm **data cache**, việc A ghi value và C đọc cùng key **không tự truyền trace context** từ writer sang reader.

Không xem một cache entry là message của request trước. Hai user cùng đọc Product42 là hai request traces độc lập, dù cùng một key.

### 9.2. Parent-child khi có tiếp nối trực tiếp

Nếu JVM A gọi JVM B trong lúc xử lý HTTP request:

~~~text
Trace X:
  product-api HTTP SERVER (JVM A)
    └─ inventory-client HTTP CLIENT (JVM A)
         └─ inventory-api HTTP SERVER (JVM B)
              └─ inventory-db query
~~~

Ở phía B, server span có thể là child/continuation của remote parent context. Nếu B tạo trace ID mới, kiểm client instrumentation, trusted proxy forwarding, header filters, propagators và sampling. **Một HTTP status 200 không chứng minh trace đã propagate thành công**.

### 9.3. Context trong executor/thread pool có thể bị mất

Ví dụ logic:

~~~java
// Ví dụ THIẾU propagation nếu executor không được instrument.
executor.submit(() -> refreshCache(productId));
~~~

Một `ThreadLocal` trace scope của HTTP thread không mặc định xuất hiện trong worker thread. Có thể dùng:

- Instrumented `TaskExecutor` hoặc context-propagating executor wrapper.
- Micrometer Context Propagation (ví dụ context snapshot/TaskDecorator khi phù hợp).
- OTel `Context` capture/restore được thực hiện đúng vòng đời.
- Reactor Context propagation thay vì chỉ dựa ThreadLocal đối với WebFlux.
- Messaging headers cho công việc vượt process.

Cơ chế và property bật auto propagation phụ thuộc Spring Boot/Reactor/Micrometer versions. **Không truyền security context/tenant authority mù quáng** cùng tracing context; authentication/authorization có ranh giới và trust rules riêng.

### 9.4. Scoped context phải được đóng để không nhiễm trace

Một thread pool tái sử dụng worker threads. Nếu một trace context được đặt vào thread rồi không restore, request sau có thể mang nhầm `traceId` của request trước.

Mẫu nguyên tắc:

~~~text
capture parent context
schedule work
on worker:
    restore captured context in a bounded scope
    start child/linked span
    try:
        execute work
    finally:
        end span
        close scope and restore previous context
~~~

Thư viện instrumentation có thể làm hộ; tự đặt MDC `traceId` mà không dọn có thể khiến log cross-request sai và lộ correlation metadata giữa tenants.

### 9.5. Invalidation qua Redis Pub/Sub hoặc broker

Một writer commit rev11 rồi gửi invalidation:

~~~text
Trace A — write request:
  PATCH /products/{id}
    ├─ DB UPDATE rev11
    └─ event PRODUCER [ProductChanged rev11]

Trace B — background consumer:
  event CONSUMER
    ├─ Redis DEL / guarded revision update
    └─ Caffeine invalidation broadcast
~~~

Nếu message chứa trace context và consumer xử lý trực tiếp, có thể tiếp nối parent/consumer semantics theo instrumentation. Nếu event được lấy từ transactional outbox **sau nhiều phút**, nhiều consumers độc lập hoặc batch, **span link** hoặc trace/correlation metadata là mô hình phù hợp hơn việc kéo dài HTTP span ban đầu.

Không gắn `event.userId`, payload DTO, raw Redis key hoặc token vào baggage/trace attributes. Dùng event type, stable source category, consumer group, outcomes và lag metrics.

### 9.6. Event mất hoặc đến muộn cần observability riêng

~~~text
DB commit rev11 at T0
Outbox event inserted in same transaction
Consumer polls at T1
Redis invalidation completes at T2

commit-to-invalidation lag = T2 - T0
~~~

Một HTTP request đã kết thúc ở T0 có thể không có consumer span cùng trace nếu sampling/retention hoặc async design khác. Đo **lag bằng metric độc lập**, có event ID theo cơ chế audit được bảo vệ và truy vết consumer failures. Một trace có `Redis DEL success` chỉ chứng minh **lệnh được gửi và hoàn thành**, không chứng minh mọi JVM Caffeine L1 đã nhận invalidation.

### 9.7. Redis Pub/Sub không có replay bền vững

Nếu một JVM offline lúc event invalidation phát qua Pub/Sub, node đó có thể không nhận event. Tracing producer/consumer giúp phát hiện thiếu context hoặc lỗi rõ ràng khi có span, nhưng **không tự phát hiện được một event không bao giờ được giao**. Cần reconciliation/checkpoint, node reconnect policy, watermark/version checks hoặc cơ chế bền vững phù hợp.

Nếu dùng Redis Streams consumer group, một group chia work giữa members trong group; không mặc định mỗi JVM đều nhận một event broadcast. Thiết kế fan-out và metrics theo topology thực tế.

### 9.8. Nhiều traces có quan hệ nhân quả nhưng không nên nhập làm một

Cache stampede là ví dụ:

~~~text
Trace A: Redis MISS -> loader Product42 -> DB
Trace B: Redis MISS -> waits for same-key loader
Trace C: Redis MISS -> waits then uses populated entry
~~~

Đây vẫn là **ba request traces**. Nếu có single-flight coordinator, A là loader, B/C là waiters; nên ghi `cache.load.role=loader/waiter` và wait duration, không ép các request độc lập chung trace ID. Có thể dùng structured correlation ID/opaque key fingerprint trong logs có kiểm soát để nghiên cứu nhiều traces cùng một hot key.

## 10. Phân tích latency waterfall và critical path

### 10.1. Trace duration là hình học thời gian, không chỉ phép cộng

~~~text
0ms          20ms          40ms          60ms           80ms
|-------------|-------------|-------------|--------------|

HTTP server         [=====================================]
Service logic           [================================]
Redis GET                 [======]
DB source load                    [======================]
Redis SET                                             [===]
Response serialization                                    [=]
~~~

Khi các bước thật sự nối tiếp, latency gần bằng tổng các đoạn không chồng thời gian cộng overhead. Nhưng nếu hai nguồn được gọi **song song**, end-to-end time thường chịu **max(branch durations)** hơn là tổng. Không lấy tổng duration của mọi spans làm response time; không cộng p99 Redis và p99 DB rồi khẳng định p99 API chính xác.

### 10.2. Nhận diện gaps chưa được instrument

Một trace:

~~~text
HTTP GET [220ms]
  cache.lookup [5ms]
  source.load [100ms]
  cache.populate [5ms]

Unaccounted/overhead/queueing ~= 110ms
~~~

Phần còn lại có thể là thread scheduling, queue, security, JSON serialization, CPU contention, response writing hoặc đơn giản instrumentation không bao phủ đầy đủ. Không gọi nó ngay là “network” hay “Garbage Collection” nếu chưa có profiling/JVM metrics.

### 10.3. Redis RTT và số lượt trao đổi

Giả sử remote Redis round trip trung bình 2 ms:

~~~text
10 Redis GET tuần tự:
    network-only lower-order estimate ~= 10 × 2 ms = 20 ms

1 MGET chứa 10 keys:
    ~ một network round trip + server/bytes cost
~~~

Đây là **ước tính bậc độ lớn**, không phải độ trễ thực. MGET có payload/cross-slot restrictions, pipelining và parallel calls có semantics khác nhau. Trace các Redis commands cùng spans logical lookup có thể chứng minh ứng dụng đang gửi nhiều GET tuần tự hay đã batch.

### 10.4. p95/p99 của path HIT và MISS khác nhau

Giả sử:

~~~text
Cache HIT ~ 8 ms
Cache MISS + DB load ~ 130 ms
HIT rate ~ 98%
~~~

Ngay cả HIT 98%, 2% MISS có thể ảnh hưởng mạnh p99 vì p99 nằm trong phần đuôi MISS nếu mọi HIT đều nhanh hơn mọi MISS. Đây là phân tích trực giác, không đủ để tính chính xác percentile từ hai trung bình; phải dùng histograms/observations thực và xem overlap distributions.

Đo response latency có phân đoạn:

- Route + cache outcome.
- L1 HIT vs Redis HIT vs source MISS.
- Cache failure fallback vs normal MISS.
- Cold start vs warm steady-state.
- Single-flight leader vs waiter.
- Source retries vs no retry.

**Chỉ quan sát traces đã sampling** có thể không đại diện phần trăm path thực tế; dùng metrics đếm mọi lookup.

### 10.5. Pool contention có thể là critical path

Khi Redis chậm, nguồn fallback tăng và DB pool cạn:

~~~text
cache.lookup [Redis timeout]            50ms
source admission / queue wait           80ms
DB pool connection acquisition          90ms
SQL SELECT                              25ms
response serialization                   5ms
TOTAL                                   ~250ms
~~~

Thêm một JDBC span không đủ để tách **admission wait** và **pool wait** nếu instrumentation chỉ bọc SQL. Đo semaphore/queue metrics, HikariCP metrics, trace logical fallback và client timing. Một phương án sửa có thể là giới hạn fallback, không phải nâng DB CPU.

### 10.6. Một cache HIT vẫn có thể chậm vì decode

~~~text
Redis GET                       3ms
JSON deserialize               45ms
Business validation             7ms
Total cache.lookup             55ms
~~~

Tăng Redis RAM hoặc đặt server cùng AZ không giúp phần decode 45ms. Đo payload size distribution, Java allocations/GC, serializer CPU bằng profiler và chỉ tạo decode spans chi tiết khi chúng đủ hữu ích so với overhead.

### 10.7. Concurrency và tail latency sau TTL expiry

Khi 1.000 requests cùng MISS trên một key:

~~~text
Leader:
  cache miss -> load DB -> put cache

Followers:
  cache miss -> wait for leader's result
~~~

Spans của followers cần thể hiện `singleflight.wait` và outcome `coalesced`, không ghi mỗi follower như source load. Nhưng nếu lock/lease hết hạn hoặc mỗi JVM có single-flight riêng, có thể có nhiều leaders. Đo duplicate loads, loader roles và source QPS theo time window để phát hiện cache stampede.

## 11. Sampling: giữ tín hiệu mà không làm telemetry thành bottleneck

### 11.1. Head-based và tail-based sampling

| Phương pháp | Quyết định chọn trace | Lợi ích | Hạn chế |
| --- | --- | --- | --- |
| Head-based/probabilistic | Khi request bắt đầu/nhận parent context | Rẻ, kiểm soát volume | Có thể bỏ lỡ lỗi hiếm, tail latency |
| Parent-based | Tiếp nối sampling decision từ upstream | Trace xuyên services nhất quán hơn | Nếu upstream không sample, downstream có thể thiếu trace |
| Tail-based (Collector) | Sau khi xem spans đã nhận/trace gần hoàn tất | Ưu tiên slow/error traces | Buffer/memory/latency, cần nhận đủ spans |
| Rule-based | Theo route/error/latency/context được phép | Giữ tín hiệu quan trọng | Có nguy cơ selection bias/cardinality/overhead |

**Tail sampling không thể khôi phục những spans đã bị drop trước khi tới Collector.** Nếu ứng dụng head-sample 1%, Collector chỉ có thể tail-select trong 1% đã được gửi (tùy cấu hình), không tự thấy toàn bộ requests. Thiết kế sampling end-to-end phù hợp budget và backend topology.

### 11.2. Dùng metrics toàn bộ để bù khoảng trống trace

Trace sample rate 10% không có nghĩa HIT/MISS metrics phải đo 10%; metrics với sampling/cost riêng có thể đo mọi cache lookup ở dạng counters/histograms aggregation. Ví dụ:

~~~text
cache.lookup attempts/s         50.000
valid HIT/s                     45.000
MISS/s                           4.000
cache IO errors/s                1.000
traces exported/s                budgeted small sample
~~~

Số là ví dụ. Nếu chỉ lấy 100 traces lỗi rồi tính “cache error rate 100%”, bạn đang đo tập **được chọn có chủ đích**, không phải toàn bộ traffic.

### 11.3. Nhạy cảm với lỗi hiếm và cache correctness

Có thể tăng xác suất giữ traces cho:

- Redis timeout/failover.
- Cache decode error/incompatible schema.
- Source fallback rejected/source overload.
- Long `singleflight.wait` và stampede.
- Invalidation lag/error và stale-fill guarded PUT rejected.
- Cache value scope/revision mismatch (nhưng không ghi PII).

Các lỗi bảo mật nghiêm trọng cần alert/log/audit riêng ngay cả khi tracing chưa sample. Không đặt logic quyết định bảo mật lên “trace có được xuất hay không”.

### 11.4. Telemetry có ngân sách tài nguyên

Theo dõi:

- Spans/sec và spans/request.
- Avg/p99 span size, attributes count.
- Collector memory, queue length, dropped spans, exporter retries.
- Tracing CPU/allocations/GC ở JVM.
- Network egress và trace backend storage/retention cost.
- Trace ingest delay và late spans (nhất là async workers).

Không tạo một span cho từng field/element của batch 100.000 values. Span cardinality, labels và raw SQL statements có thể làm backend đắt hơn Redis itself.

### 11.5. Tracer failure không được làm hỏng đường nghiệp vụ

Nếu OTLP endpoint tạm mất, ứng dụng nên ghi metrics/health của telemetry pipeline và xử lý exporter retries theo giới hạn, không chặn mãi `GET /products` chỉ để xuất trace. Trong môi trường yêu cầu audit bền vững cho quyết định bảo mật, **tracing best-effort không thay transactional audit log**.

### 11.6. Không cho caller tùy ý điều khiển sampling/attributes

Inbound `traceparent` có thể do client gửi; trace context không phải giấy phép để đặt labels tùy ý hoặc bật 100% tracing cho mọi request đắt đỏ. Chọn trust boundary, sampling override policy và sanitization. Không đưa inbound baggage tùy ý vào span attributes; whitelist có giới hạn và không chứa secrets.

## 12. Kết nối tracing với metrics, logs và exemplars

### 12.1. Đặt câu hỏi vận hành từ metric, dùng trace để giải thích

~~~text
Alert: API p99 /products tăng từ 80ms lên 450ms.

Metrics:
    Redis GET p99 tăng?        -> kiểm
    Redis timeout rate tăng?   -> kiểm
    Cache MISS rate tăng?      -> kiểm
    DB pool pending tăng?      -> kiểm

Traces:
    Tìm một vài slow/error requests trên cùng route/time.
    Quan sát cache.lookup -> source.load -> pool waits/HTTP retries.
Logs:
    Correlate traceId/spanId và config rollout/version.
~~~

Không lấy một trace bất thường rồi kết luận toàn hệ. Metrics cho xu hướng/rate; traces cho hành trình; logs/DB/provider metrics xác minh nguyên nhân.

### 12.2. Chỉ số cache nên có định nghĩa rõ

Một taxonomy gợi ý:

| Metric logic | Mục đích | Chú ý |
| --- | --- | --- |
| `cache_lookup_total{cache,tier,outcome}` | HIT/MISS/ERROR/INVALID counts | Tên thực phụ thuộc instrumentation |
| `cache_lookup_duration_seconds` | Latency lookup/serialize/validate | Phải định nghĩa span boundary |
| `cache_load_total{source,outcome}` | Nạp DB/vendor, retry/failure | Tránh double counting retries |
| `cache_populate_total{outcome}` | PUT thành công/lỗi | Khác load success |
| `cache_invalidation_lag_seconds` | Commit→invalidation thời gian | Cần clock/source signal đáng tin |
| `cache_singleflight_wait_seconds` | Waiters chờ loader | Hữu ích khi stampede |
| `cache_value_age_seconds` | Age của validated snapshots | FetchedAt khác source last-updated |
| `redis_client_request_duration_seconds` | Redis RTT ở client | Không phải DB latency |
| `jdbc_pool_pending_connections` | Pool contention | Tên khác theo registry/version |
| `http_server_requests_seconds` | Route latency | Hình thức Prometheus tùy version |

Đây là **tên metric minh họa**, không phải cam kết Spring Boot/Micrometer sẽ tự export đúng các names đó. Prometheus naming (dấu chấm thành underscore, histogram suffix) thay đổi theo registry/instrumentation version.

### 12.3. Công thức hit rate cần phân biệt raw và usable

~~~text
usable_hit_rate
  = validated_value_served_from_cache
    / logical_cache_lookup_attempts

raw_redis_hit_rate
  = redis_gets_returning_bytes
    / redis_get_requests

source_load_rate
  = authoritative_source_loads
    / application_requests
~~~

Một entry Redis có bytes nhưng schema stale/invalid là raw hit, không nhất thiết usable hit. Một request có thể tra L1 rồi L2; **đừng cộng denominators hai tiers** thành một “hit rate toàn hệ” không rõ nghĩa.

### 12.4. Exemplars: từ điểm dữ liệu metric tới trace mẫu

Một exemplar có thể gắn trace ID được sample với một observation trong histogram (nếu backend/exporter/registry hỗ trợ). Khi dashboard p99 xấu, người vận hành có thể mở **trace liên quan tới một observation cụ thể**. Điều này có lợi hơn việc copy ngẫu nhiên trace ID từ log.

Nhưng:

- Không phải mọi histogram bucket đều luôn có exemplar.
- Trace được liên kết có thể đã bị sampling/retention drop.
- Exemplar không làm metric thành per-user data store.
- Không thêm raw cache key/user ID vào exemplar labels.
- Percentile của một trace không đại diện toàn bộ p99 distribution.

### 12.5. Structured log correlation

~~~json
{
  "timestamp": "2026-12-05T02:00:00Z",
  "level": "WARN",
  "service": "product-api",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "event": "cache_decode_failure",
  "cache": "productCard",
  "tier": "redis",
  "schema_version": "v4",
  "error_kind": "UNSUPPORTED_SCHEMA"
}
~~~

Đây là log minh họa. Dùng tracing context/MDC khi có; không tự tạo random trace ID khác trong log. Log không chứa raw Redis value, bearer token, email, address, full SQL parameters hoặc tenant secrets. Dùng controlled fingerprint chỉ khi được phép và không biến thành high-cardinality metric label.

### 12.6. Không log theo spanId một cách sai phạm vi

Một HTTP request có một trace ID nhưng **nhiều span IDs**. Khi log trong span cache.lookup, `span_id` có thể là cache span; khi log trong HTTP controller, `span_id` có thể là server span. Để nối log toàn hành trình, `trace_id` hữu ích hơn, còn `span_id` giúp xác định phase cụ thể.

### 12.7. Freshness và source correctness không thể suy chỉ từ duration

~~~text
HTTP status=200
cache.lookup outcome=hit
Redis GET=2ms
ProductCard revision=10
Required revision=11
~~~

Trace rất nhanh nhưng value **không đạt freshness**. Cần validate revision/scope ở read path, ghi metric mismatch và error/fallback decision; không coi latency thấp là bằng chứng đúng. Traces có thể ghi `revision_comparison=behind/ok` theo outcome hữu hạn thay vì raw revision/user ID làm labels.

### 12.8. Dashboard có thể mở theo ba chiều

- **Route/client:** p50/p95/p99, 5xx, timeout, trace exemplars.
- **Cache tier:** usable HIT/MISS/ERROR, Redis latency, Caffeine local hit, evictions/TTL.
- **Source/fallback:** DB QPS/pool, vendor 429/retry, source in-flight, invalidation lag, stale violations.

Một dashboard chỉ có hit rate/Redis memory sẽ không phát hiện đầy đủ **lỗi logic cache, missing event, source overload hoặc tail latency do retries**.

## 13. Liên kết trace với invalidation, freshness và tính đúng đắn

### 13.1. Đừng coi Redis DEL hoàn tất là dữ liệu đã nhất quán

Một writer update Product42:

~~~text
T0: DB COMMIT Product42 rev11
T1: Outbox event ProductChanged(rev11) được dispatch
T2: Redis DEL Product42 thành công
T3: JVM Caffeine L1 tại node khác vẫn giữ rev10 vì bỏ lỡ event
T4: HTTP request tại node đó HIT L1 rev10
~~~

Trace của writer có thể cho biết SQL/producer, trace của consumer cho biết DEL thành công, nhưng **không có gì tự khẳng định toàn bộ local L1 caches đã được invalidated**. Cần thiết kế coherence/version validation/reconnect policy và metrics cho lag.

### 13.2. Hai hành trình quan sát khác nhau

**Write/commit path:**

~~~text
Trace W:
  PATCH /products/{id}
    ├─ authorization.check
    ├─ DB UPDATE Product42 rev11
    ├─ outbox INSERT ProductChanged
    └─ DB COMMIT [success]

Trace E (async):
  outbox.dispatch
    └─ message PRODUCER
       link/context: write trace if available

Trace C (consumer):
  message CONSUMER
    ├─ cache.invalidation [scope=product, revision_checked]
    │  └─ Redis DEL/requiredRevision update
    └─ event.ack
~~~

**Read path sau update:**

~~~text
Trace R:
  GET /products/{id}
    ├─ cache.lookup [tier=l1, hit]
    ├─ cache.validate [requiredRevision=behind, outcome=invalid]
    └─ source.load / L2 fetch / fail according to freshness policy
~~~

Trong production, **không gắn raw product ID, user/tenant identifiers hoặc SQL parameters** vào spans. Các revision values có thể là metadata nhạy cảm và cardinality cao; ghi outcome `behind/ok` làm label, còn revision cụ thể lưu trong audit/protected logs nếu cần.

### 13.3. Transactional outbox và span link

Outbox row được commit cùng transaction DB nên giảm nguy cơ “DB đã commit nhưng event không được lưu”. Consumer có thể đọc row sau vài giây hoặc phút, không phải là child công việc trực tiếp của request.

- Writer trace kết thúc sau commit.
- Dispatcher/consumer tạo spans theo quá trình thực thi riêng.
- Nếu message lưu trace context một cách an toàn và được phép, consumer có thể **link** tới producer span hoặc tiếp nối theo messaging semantics tùy stack.
- Nếu không lưu context, dùng business audit ID/opaque event ID có kiểm soát để correlate logs, không dựng giả parentSpanId.
- **Outbox delivery latency** và commit-to-invalidation SLO phải được đo bằng metrics độc lập; traces có sampling nên không phải log bền vững cho mọi sự kiện.

### 13.4. Cách đo commit-to-invalidation lag

~~~text
committedAt       = T0 (authoritative commit clock)
invalidateApplied = T2 (cache acknowledged correct mutation)
lag               = T2 - T0
~~~

Thận trọng:

- Timestamp từ hai JVM có clock skew; dùng đồng bộ giờ và đo độ chính xác nguồn.
- Redis DEL success chỉ đo **remote cache operation**, không chứng minh Caffeine L1 evict hoàn tất.
- Nếu event bị mất, có thể **không có consumer span**; dùng checkpoint/reconciliation để phát hiện.
- Nếu queue có retries/reordering, đo cả oldest pending event age và required revision lag.
- Một `event.processed=true` trước khi durable work/ack hoàn thành có thể che lỗi.

### 13.5. Stale-fill cần trace guarded PUT và response

Race:

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant DB as Source DB
    participant W as Writer B
    participant C as Shared Cache
    A->>DB: Load Product42 rev10
    DB-->>A: rev10
    Note over A: Waiting before PUT
    W->>DB: Commit rev11
    W->>C: Invalidate + advance generation
    A->>C: Guarded PUT rev10
    C-->>A: REJECT outdated generation
    Note over A: Must not blindly serve rev10 if freshness forbids it
~~~

Instrument logical:

~~~text
cache.populate:
    cache.guard.outcome = rejected
    cache.guard.reason  = generation_changed

product.read:
    response.freshness_decision = retry_authoritative | fail_closed
~~~

Guarded PUT bị từ chối là dấu hiệu tốt, nhưng request A có thể vẫn giữ DTO cũ trong memory. Muốn đúng với use case không cho stale, phải kiểm **kết quả cuối cùng được phục vụ**. Một trace chỉ có `Redis SET skipped` chưa chứng minh HTTP response đúng.

### 13.6. Negative caching cần phân biệt outcome và độ mới

~~~text
cache.lookup:
    result_state = negative_hit
    negative_reason = not_found_verified
    age_bucket = <=5s
~~~

`NOT_FOUND` từ nguồn có thể được cache có điều kiện. Nó không đồng nghĩa Redis timeout, access denied hoặc decode failure. Một `404` về tài nguyên theo quyền có thể là private response; không ghi outcome như global absence rồi shared-cache sai. Metrics và traces nên phân biệt `negative_hit` khỏi `hit_valid`/`miss`.

### 13.7. Scope mismatch là tín hiệu bảo mật, không chỉ cache lỗi

Một cache entry của tenant t18 được phục vụ dưới key t17 là **sai ranh giới truy cập**. Tracing có thể ghi `cache.validation.outcome=scope_mismatch` và alert incident, nhưng không được xuất raw tenant ID/key/value để điều tra thông thường.

Không để audit hoặc authorization chỉ xảy ra trên cache MISS. Spring `@Cacheable` HIT có thể bỏ qua method body; authorization phải ở nơi chạy trước cache interceptor hoặc đã được chứng minh thông qua kiến trúc riêng.

### 13.8. Event mất cần reconciliation, không chỉ “bật tracing”

Một event không được delivery sẽ không tạo consumer span. Không thể chứng minh “không có event mất” chỉ bằng traces đã sample. Cần:

- Event log/stream có checkpoint và retention phù hợp.
- Source revision watermark và periodic reconciliation.
- Reconnect policy của Caffeine/Redis invalidation subscriber.
- Monitoring queue lag và consumer error/retry/dead-letter.
- Test out-of-order, duplicate, lost events và cache version guard.

Tracing cho thấy **những gì đã được quan sát khi thực thi**, không phải bằng chứng mọi sự kiện đáng lẽ xảy ra đều đã xảy ra.

## 14. Quy trình chẩn đoán theo trace: đọc đúng nguyên nhân

### 14.1. Runbook tổng quát từ p99 xấu đi

~~~mermaid
flowchart TD
    ALERT["API p99/5xx tăng"] --> RATE{"Cache HIT/MISS/ERROR thay đổi?"}
    RATE -- "MISS tăng" --> MISS["TTL/eviction/key churn, source load"]
    RATE -- "Redis ERROR tăng" --> REDIS["Pool, network, failover, timeout"]
    RATE -- "HIT ổn" --> HITS["Decode, source dependency khác, queue"]
    MISS --> SRC{"Source QPS/pool wait tăng?"}
    SRC -- Có --> STAMP["Stampede, rate limiter, refresh overload"]
    SRC -- Không --> PATH["Trace source query/HTTP latency"]
    REDIS --> FALL["Trace fallback admission and retries"]
    HITS --> LAT["Check CPU/GC/serialization and noncached calls"]
    STAMP --> GUARD["Single-flight, admission, TTL jitter"]
    PATH --> FIX["Fix query/network/source according to evidence"]
    FALL --> FIX
    LAT --> FIX
~~~

Các nhánh có thể cùng xảy ra. Dùng metrics để xác định **phạm vi và thời điểm**, traces để hiểu một vài hành trình, logs/infrastructure metrics để xác thực nguyên nhân.

### 14.2. Case A — Redis GET chậm

~~~text
HTTP GET                 500ms
  cache.lookup            430ms
    Redis GET             425ms
  response                 20ms
~~~

Đừng lập tức tăng Redis CPU. Xem connection pool pending, DNS/TLS reconnect, cluster redirects, packet loss/cross-AZ RTT, payload size, Redis server slowlog/latency metrics. Nếu Redis server xử lý nhanh nhưng client command span dài, vấn đề có thể ở **client/transport**, không ở data cache hit ratio.

### 14.3. Case B — DB/source quá tải sau TTL expiry

~~~text
At 10:00:00:
    cache MISS/s tăng đột ngột
    source.load spans xuất hiện dày
    JDBC pool wait p99 tăng
    API p99 tăng
~~~

Kiểm hot keys cùng TTL, cache mass evict, deployment đổi key prefix, single-flight per JVM và duplicate loads across JVMs. Một chiến thuật có thể là TTL jitter + bounded refresh/load, không kéo TTL qua freshness contract. Tracing làm rõ source-load path, metrics chứng minh số requests thực.

### 14.4. Case C — HIT vẫn chậm do deserialization/validation

~~~text
cache.lookup total 96ms
  Redis GET        4ms
  decode JSON     60ms
  validate DTO    25ms
~~~

Kiểm object allocation, payload p95/p99, Jackson modules, compression, decryption/KMS round trips và GC. Nếu custom decode span tốn chi phí, dùng profiling trong môi trường được phép và sampling. Đừng tăng Redis memory vì command GET chỉ 4ms.

### 14.5. Case D — Cache I/O error được che bởi successful fallback

~~~text
HTTP GET 200 [480ms]
  cache.lookup [RedisTimeout]
  source.fallback [admitted]
    JDBC SELECT [220ms]
  cache.populate [failed]
~~~

API thành công nhưng đường fallback đang gây load và sẽ nguy hiểm khi traffic tăng. Alert cache error, source admission/DB saturation, retry budgets, source fallback success rate. Một successful response không có nghĩa hệ cache vẫn khỏe.

### 14.6. Case E — Trace không thấy DB span

Có thể do:

- Cache HIT và query thực sự bị bỏ qua.
- Spring interceptor trả kết quả trước method body.
- JDBC instrumentation chưa bật.
- Request bị chặn authorization.
- DB call diễn ra trong service khác nhưng context propagation mất.
- Head sampling/partial trace/collector drop.
- Bản thân query không xảy ra vì logic branch khác.

Đối chiếu DB QPS, connection pool, SQL logs có redaction và instrumentation tests. **Không tuyên bố cache HIT chỉ dựa trên absence of SQL span**.

### 14.7. Case F — Nhiều traces cho cùng hot key

Khi 1.000 requests cùng MISS:

~~~text
Trace A: loader, DB SELECT.
Trace B: waiter, coalesced result.
Trace C: waiter, timed out; starts own load.
Trace D: loader trên JVM khác.
~~~

Đo source duplicate load ratio, `singleflight.wait` duration, lock lease expiry và cross-instance coordination. Trace IDs khác nhau là đúng; shared-key correlation nên qua protected logs/aggregate counts, không nhập một trace giả.

### 14.8. Case G — Cache HIT nhưng dữ liệu sai

Một trace:

~~~text
cache.lookup outcome=hit
cache.validate outcome=behind_required_revision
source.load missing
response.success=true
~~~

Có thể source freshness policy bị bỏ qua. Kiểm business validation ở read path, after-commit invalidation, event lag, Caffeine L1 offline và guarded PUT race. **Đây là vấn đề correctness**, không giải quyết bằng cải thiện p99.

### 14.9. Case H — Trace mất sau khi chuyển sang async

Nếu HTTP span dừng trước executor, child spans không cùng trace hoặc logs thiếu trace ID:

- Kiểm instrumented executor/`TaskDecorator`/context propagation.
- Kiểm Reactor context, thread hops và callback boundaries.
- Xác nhận scope close/restore trong worker.
- Với queue, kiểm message headers và consumer extraction/link policy.
- Không gắn bừa context của request trước vào mọi background tasks.

### 14.10. Điều cần có trong một báo cáo điều tra

~~~text
Incident timeframe:
  Start, end, affected service versions/JVMs/regions.

Symptoms:
  API p99/5xx, cache hit/miss/error, source QPS.

Evidence:
  A few representative trace IDs (access controlled).
  Redis client/server metrics, pool waits, logs.

Hypothesis:
  e.g. TTL avalanche + no global loader budget.

Reproduction:
  Staging load, fixed key distribution, same TTL settings.

Mitigation:
  Rate limit fallback, stop prewarm, adjust cache policy.

Correctness:
  No stale/tenant-scope violations.

Verification:
  p99 and source QPS recover, no sampling bias claim.
~~~

Không dùng một trace được chọn sau khi mọi thứ đã bình thường để bác bỏ sự cố cũ. So time window, build version, traffic mix và trace sampling đúng giai đoạn.

## 15. Kiểm thử tracing và kiểm chứng instrumentation trên hệ nhiều tầng

### 15.1. Có span xuất hiện không có nghĩa quan hệ parent-child đúng

Một tracing integration test cần kiểm:

- HTTP server span được tạo hoặc tiếp nối inbound trace context.
- Logical cache lookup span xuất hiện trên **cả HIT và MISS** nếu thiết kế yêu cầu.
- Redis/JDBC/HTTP CLIENT spans là con hoặc được nối đúng scope.
- Khi Redis GET HIT, không chạy source-loader ngoài yêu cầu nghiệp vụ.
- Khi MISS, `source.load`, source CLIENT span và `cache.populate` có outcome phù hợp.
- Khi GET error, cache child span phản ánh lỗi; source fallback bị giới hạn.
- Không duplicate spans do agent + library cùng instrument.
- Async worker/message spans link hoặc tiếp nối context theo architecture.
- Log traceId/spanId tương ứng trên các service.
- Không có raw key/token/PII trong attributes hoặc logs.

Một test chỉ assert số lượng spans là 10 **không đủ**: thêm instrumentation có thể tăng số lượng mà làm topology sai. Nên assert span names/kinds/parent IDs/critical outcomes theo **những spans bạn sở hữu**, còn auto-instrumented spans có thể đổi tên theo version.

### 15.2. Các lớp kiểm thử nên tách

| Lớp test | Công cụ/hướng | Điều được chứng minh |
| --- | --- | --- |
| Unit test custom cache adapter | Fake cache/source + recording Observation handler | HIT/MISS/ERROR logical outcome |
| Spring integration | Spring-managed bean, HTTP test, cache provider | Proxy/advisor và observation scope thực |
| Redis integration | Redis Testcontainers hoặc test instance | GET/SET command spans và lỗi thực |
| JDBC test | Test DB/datasource instrumented | Source spans, SQL calls và pool behavior |
| HTTP propagation | Mock upstream service nhận headers | `traceparent` và remote parent context |
| Async propagation | Executor/reaction/event tests | Context không mất hoặc leak giữa tasks |
| Multi-JVM test | Hai Spring processes, shared Redis | Trace ID xuyên HTTP, không ép traces cùng key |
| Load/fault staging | Controlled traffic, Redis/DB failure injection | Overhead, sampling, source budget, p99 |

Không chạy lệnh destructive Redis/DB trên production hay dùng tài khoản người dùng thật khi thử correlation. Chọn test namespace và credentials giả.

### 15.3. Test A — L1 HIT hoàn toàn không gọi Redis/DB

~~~text
Setup:
    Seed Caffeine L1 với ProductCard valid.
    Reset Redis/DB mock request counters.
    Send HTTP GET /products/42/card.

Expect:
    HTTP root span.
    cache.lookup tier=l1, outcome=hit.
    Redis outbound count = 0.
    DB source load count = 0.
    ProductCard đúng trusted tenant và freshness.
~~~

Nếu trace không có cache.lookup trên HIT nhưng code design yêu cầu, có thể bạn đã instrument **bên trong method @Cacheable** thay vì quanh cache advisor.

### 15.4. Test B — L1 MISS, Redis L2 HIT

~~~text
Setup:
    Caffeine empty.
    Redis contains validated ProductCard rev10.
    DB has same authoritative rev10.

Expect:
    L1 miss, Redis logical hit.
    Redis GET command span present when client instrumentation enabled.
    No DB select for ProductCard data.
    Caffeine may populate after Redis hit.
    Consistent traceId and parent chain.
~~~

Một DB authorization query vẫn có thể xuất hiện; assertions chỉ nên cấm **source load của data được cache**, không cấm mọi DB access mù quáng.

### 15.5. Test C — MISS cả hai tầng và populate

~~~text
Setup:
    Both caches empty.
    DB returns ProductCard rev11.

Expect:
    L1 miss -> Redis miss -> source.load
    JDBC SELECT under source.load if instrumented
    Redis SET / L1 populate according to policy
    HTTP 200 with valid DTO

Follow-up request:
    HIT path with fewer source calls.
~~~

Nếu Spring RedisCacheManager có value serializer nhưng Redis GET/SET command spans không tự có trong test, đó là **missing client instrumentation**, không phải bằng chứng cache không hoạt động.

### 15.6. Test D — Redis timeout nhưng source fallback được phép

~~~text
Setup:
    Redis client simulates timeout.
    DB/source healthy, fallback limiter has capacity.

Expect:
    cache.lookup outcome=error (not miss).
    cache I/O error metric increases.
    source.fallback admitted and source.load succeeds.
    HTTP success only if business contract allows.
    Cache put failure separately recorded if it occurs.
~~~

Case đối chứng khi fallback limiter hết permit: API phải trả lỗi được kiểm soát hoặc stale đã được validate theo policy; không chạy source unlimited.

### 15.7. Test E — Redis có bytes nhưng deserialize lỗi

~~~text
Redis GET: bytes exist; command status=OK.
Decoder: unsupported schema / malformed value.
Logical cache.lookup: outcome=invalid or error.
Source load: policy-dependent, bounded.
HTTP: never returns corrupted DTO.
~~~

Không gọi decoder failure là Redis transport timeout. Tracing status ở client Redis và logic adapter có thể khác nhau mà vẫn đúng.

### 15.8. Test F — Trace context truyền qua HTTP và executor

Với HTTP:

1. Gửi inbound `traceparent` hợp lệ tới service A.
2. Service A gọi B qua instrumented HTTP client.
3. B trả trace context/telemetry cho test collector.
4. Assert trace ID ở B **bằng trace ID** A nếu không có trust-boundary reset có chủ ý.
5. Assert B server span có remote parent relationship phù hợp, không chỉ có một ID giống string do app tự copy.

Với executor:

1. A tạo child task trong scope request.
2. Một worker thực thi task qua executor được instrument/context-wrapped.
3. Assert child span có context/parent hoặc link đúng thiết kế.
4. Gửi một task **không liên quan** trên cùng thread pool.
5. Assert nó không vô tình inherit trace ID của request trước do scope không được restore.

Dùng exporter in-memory/recording tracer phù hợp OTel SDK version trong integration tests. Không dựa vào hệ trace backend đang sampling ở mức 1% để assert từng test trace chắc chắn xuất hiện.

### 15.9. Test G — Outbox consumer, delay và span links

~~~text
1. Writer API updates rev11 + commits outbox record.
2. Dispatcher reads event after a controlled delay.
3. Consumer invalidates Redis and optionally Caffeine.
4. Assert consumer span belongs to async execution.
5. If carrying trace context, assert link/parent per design.
6. Assert commit-to-invalidation lag metric recorded.
7. Drop an event and test reconciliation detects gap.
8. Replay duplicate/out-of-order and verify idempotency.
~~~

Đừng kỳ vọng một trace luôn bao cả API writer lẫn consumer sau nhiều phút trong môi trường có head/tail sampling và retention. **Durable event tracking không thay thế được bằng trace sampling**.

### 15.10. Test H — Race stale-fill có barrier

~~~text
Thread A:
    read Product42 rev10 from DB
    pause before Redis guarded PUT

Thread B:
    commit Product42 rev11
    advance requiredRevision/generation
    release thread A

Thread A:
    PUT rejected (generation changed)
    response must not serve rev10 if policy forbids stale
~~~

Cần assert business correctness **và** observability:

~~~text
cache.populate guard.outcome=rejected
cache.guard.reason=generation_changed
HTTP outcome=retry_authoritative | fail_closed
stale-read violation counter remains 0
~~~

Một test chỉ thấy “PUT rejected” chưa chứng minh response cuối đúng nếu A đã cầm ProductCard rev10 trong memory.

### 15.11. Test I — Load và trace overhead có kiểm soát

So các cấu hình trên cùng workload:

~~~text
A. Tracing disabled, metrics enabled.
B. Sampling 1% with logical cache spans.
C. Sampling 10% with Redis/JDBC client spans.
D. Higher rate in isolated staging for debugging.
~~~

Đo API throughput, p95/p99, heap allocations/GC, exporter queue, dropped spans và CPU. Không kết luận “tracing không overhead” chỉ từ vài requests; test hot cache operations vì per-hit span chi phí có thể đáng kể. Không giữ 100% verbose tracing trong production dài hạn nếu chưa tính capacity/privacy.

### 15.12. Kiểm soát dữ liệu telemetry

Một automated test có thể tạo synthetic keys chứa `test@example.test` và `test-secret-token`, rồi assert:

- Không có strings đó trong span name/attributes/events.
- Không có trong structured logs/metric labels.
- `http.route` dùng path template thay vì ID cụ thể.
- `db.statement` không chứa bind values nhạy cảm.
- Baggage outbound không mang secrets sang vendor.
- Cardinality labels nằm trong allowlist.

Không dùng credential thật để xác minh việc redaction; chỉ dùng sentinel không nhạy cảm và nhìn bản export trước khi đưa production.

## 16. Bài thực hành tổng hợp: dựng một trace end-to-end cho hệ DATA_CACHING

### 16.1. Bối cảnh

Bạn có ứng dụng Spring Boot chạy 3 JVM trong cùng một service, Redis shared và Caffeine local, PostgreSQL làm nguồn dữ liệu chính thức. Một downstream vendor API cung cấp metadata bổ sung. Có event outbox để invalidate cache sau commit.

~~~mermaid
flowchart LR
    USER["Client"] --> A["product-api JVM A"]
    USER --> B["product-api JVM B"]
    A --> L1A{"Caffeine A"}
    B --> L1B{"Caffeine B"}
    L1A --> R[("Redis L2")]
    L1B --> R
    R --> DB[("PostgreSQL")]
    A --> V["Vendor HTTP API"]
    A --> E["Outbox events"]
    E --> W["Refresh/invalidation worker"]
    W --> R
~~~

*Lưu ý:* Mũi tên Redis→DB trong hình là đường logic **cache MISS dẫn ứng dụng truy vấn DB**, không phải Redis server tự gọi PostgreSQL.

Các endpoints:

~~~text
GET   /products/{id}/card
GET   /products/{id}/availability
PATCH /products/{id}/price
GET   /public/catalog?locale=vi-VN
~~~

ProductCard DTO có thể cache với TTL/freshness riêng; availability hoặc price checkout cần authoritative verification theo contract. Tài khoản/tenant phải được xác thực và giữ đúng scope.

### 16.2. Nhiệm vụ 1 — Baseline và lập bản đồ span

1. Bật HTTP server tracing ở staging và cấu hình `service.name`, environment/build version.
2. Chọn Micrometer Tracing/OpenTelemetry pipeline phù hợp bản Spring Boot.
3. Export OTLP tới collector/test backend, không block request khi collector lỗi.
4. Tạo một GET ProductCard trên cache MISS để xác minh root và các spans nguồn.
5. Ghi cụ thể spans nào **tự động** và spans nào phải tự thêm.
6. Dùng cùng trace ID tìm logs được redact của request đó.
7. Kiểm không có token, raw cache key hoặc email trong traces.

### 16.3. Nhiệm vụ 2 — Quan sát từng tier

1. Thêm logical observation `cache.lookup` với `cache.name`, `cache.tier`, `cache.outcome`.
2. Tạo L1 HIT: xem không có Redis/SQL source spans không cần thiết.
3. Tạo L1 MISS + Redis HIT: xem Redis GET và Caffeine put.
4. Tạo L1/L2 MISS: xem source.load, JDBC SELECT, cache.populate.
5. Kiểm Redis raw HIT nhưng serializer fail được ghi **invalid/error**, không thành usable HIT.
6. Đo Caffeine hit/miss metrics riêng Redis hit/miss, không cộng denominators mù quáng.
7. Test `MGET`/batch lookup và thống kê số Redis RTT giảm.

### 16.4. Nhiệm vụ 3 — Downstream HTTP và context propagation

1. Gọi vendor API bằng Boot-managed `RestClient.Builder` hoặc client instrumented.
2. Gửi trace context qua HTTP tới một mock service test.
3. Assert trace ID được nối giữa server A và server B.
4. Cho HTTP client timeout/retry trong deadline, xem mỗi attempt và backoff.
5. Kiểm Baggage không mang dữ liệu nhạy cảm sang vendor.
6. Chạy refresh task qua executor và xác nhận context không mất/leak.

### 16.5. Nhiệm vụ 4 — Theo vết lỗi và tải nguồn

1. Giả lập Redis timeout nhưng DB còn khỏe; đo fallback admitted và source pool wait.
2. Giả lập Redis outage với 100 concurrent requests cùng key và 100 keys khác nhau.
3. So source QPS trước/sau single-flight, bulkhead và rate limit.
4. Cho Redis value invalid schema, kiểm Redis command success nhưng decode failure.
5. Cho một downstream HTTP `429`, đo retry budget và rate-limit response.
6. Xác nhận HTTP 5xx hoặc graceful fallback response đúng nghiệp vụ, không bịa dữ liệu.

### 16.6. Nhiệm vụ 5 — Invalidation và stale-fill

1. Writer commit Product42 rev11 với transactional outbox.
2. Consumer nhận event, invalidate Redis, cập nhật generation/required revision.
3. Truy vết spans của writer/consumer, dùng span links nếu phù hợp.
4. Đo commit-to-invalidation lag và event retry/backlog metrics.
5. Tạm disconnect JVM B để kiểm missed Caffeine invalidation.
6. Dùng barrier cho loader rev10 put sau rev11, xác minh guard reject.
7. Kiểm response path không trả stale rev10 nếu policy yêu cầu.
8. Traces chỉ là bổ trợ; thêm reconciliation và revision validation để bảo đảm correctness.

### 16.7. Nhiệm vụ 6 — Sampling, metrics và dashboard

1. Tạo dashboard API p50/p95/p99 và 5xx theo route.
2. Thêm logical cache HIT/MISS/ERROR metrics, Redis RTT và source QPS.
3. Thêm source pool pending/wait, retry count, invalidation lag, stale violations.
4. Kiểm trace exemplars từ một histogram nếu backend hỗ trợ.
5. Thử head sampling 1%/10% và đo trace volume/overhead.
6. Kiểm collector dropped spans, queue memory, exporter retries và retention.
7. Đảm bảo metrics đủ thông tin kể cả khi request trace bị sampling drop.

### 16.8. Bảng đo trên cùng workload

| Metric | Không cache | Caffeine L1 | Redis L2 + Caffeine | Redis lỗi + source fallback |
| --- | --- | --- | --- | --- |
| API p50/p95/p99 | Đo | Đo | Đo | Đo |
| API errors/timeouts | Đo | Đo | Đo | Đo |
| L1 usable HIT/MISS | Không áp dụng | Đo | Đo | Đo |
| Redis raw HIT/MISS/ERROR | Không áp dụng | Không áp dụng | Đo | Đo |
| Logical invalid/stale decisions | Không áp dụng | Đo | Đo | Đo |
| Redis command p95/p99 | Không áp dụng | Không áp dụng | Đo | Đo |
| JDBC/DB QPS và pool wait | Đo | Đo | Đo | Đo |
| Vendor HTTP calls/retries | Đo | Đo | Đo | Đo |
| Single-flight wait/duplicates | Không áp dụng | Đo | Đo | Đo |
| Commit→invalidation lag | Đo nếu có | Đo | Đo | Đo |
| Stale-read/scope violations | Đo | Đo | Đo | Đo |
| Spans/request & dropped spans | Đo | Đo | Đo | Đo |
| Tracing CPU/heap overhead | Đo | Đo | Đo | Đo |

Đây là **mẫu bảng**, không phải kết quả benchmark. Giữ traffic mix, key distribution, number of JVMs, DB capacity, TTL và sampling policy có thể so sánh. Đo cold-start/warm steady-state, cache expiry burst và outage/fallback riêng; không bỏ các requests lỗi khỏi phân tích availability và latency.

### 16.9. Câu hỏi tự đánh giá

- Trace khác metrics và logs ở mục đích nào?
- `traceId` và `spanId` là gì, parent/child khác span link thế nào?
- Redis key có tự truyền trace context từ writer sang reader không?
- W3C `traceparent`/`tracestate` dùng để làm gì? Có phải credential không?
- Vì sao không nên đặt tenant ID, token hoặc raw cache key vào baggage?
- Cache HIT ở Caffeine có cần một Redis client span không?
- Vì sao Redis GET command success chưa chứng minh usable cache HIT?
- Logical `cache.lookup` nên ghi những outcomes nào?
- `@Cacheable` HIT có chạy method body nơi bạn đặt `Observation` không?
- Một facade span có biết cache HIT/MISS nếu không instrument cache adapter không?
- Vì sao không nên đưa product ID vào span name?
- MGET 100 keys có nhất thiết tạo 100 command spans không?
- Khi Redis GET span chậm, làm sao phân biệt client pool wait với server processing?
- JDBC span có luôn bao gồm thời gian chờ connection pool không?
- Spring Boot Actuator có tự động tạo đủ JDBC/Redis spans trên mọi version không?
- Outbound HTTP client cần gì để tiếp nối `traceparent`?
- Khi partner SaaS không instrument tracing, bạn nhìn thấy những span nào?
- Vì sao một background outbox consumer không nhất thiết làm child của request writer?
- Async ThreadLocal context bị mất/leak do những nguyên nhân gì?
- Nếu invalidation event bị mất hoàn toàn, tracing có tự phát hiện mọi trường hợp không?
- Vì sao Redis DEL success không bảo đảm mọi JVM L1 đã hết stale?
- Guarded PUT bị reject có tự bảo đảm HTTP response không stale không?
- Hai Redis GET tuần tự khác MGET/batching như thế nào trên trace timeline?
- Vì sao không cộng p99 Redis với p99 DB để được p99 API?
- Head sampling khác tail sampling thế nào, và Collector có khôi phục spans đã drop không?
- Exemplars có giúp từ metric histogram tới trace mẫu bằng cách nào?
- Nếu không thấy SQL span, có đủ chứng minh cache HIT không?
- Một child span Redis ERROR nhưng HTTP root 200 có nhất quán không?
- Làm sao thử context propagation qua hai JVM và executor mà không dùng secrets thật?
- Các số đo nào chứng minh cache làm nhanh hơn mà không làm source quá tải, tăng lỗi hoặc phục vụ data stale?

**Kết luận:** Trong **Quan sát hệ thống**, **liên kết trace giữa ứng dụng, cache và nguồn** đòi hỏi quan sát cả **quyết định cache logic** (HIT/MISS/ERROR/INVALID) lẫn **Redis/JDBC/HTTP client operations**, gắn các spans đúng parent/child hoặc links qua HTTP, worker và event boundaries. Micrometer Observation/Tracing và OpenTelemetry giúp xây đường theo dõi đó, nhưng instrumentation, sampling, propagation, schema attributes và privacy phải được kiểm thực tế. Kết hợp **waterfall/critical path, metrics p95/p99, cache usable HIT, source QPS, pool wait, retry, invalidation lag và freshness** mới phân biệt được request nhanh mà đúng với request nhanh nhưng stale hoặc lộ sai scope. Nhờ vậy DATA_CACHING có thể tối ưu **độ trễ, tải nguồn và chi phí** mà vẫn bảo vệ **tính đúng đắn, độ mới và dung lượng**.
