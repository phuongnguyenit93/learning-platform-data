# Dấu vết phân tán qua lớp ứng dụng, adapter và client

## 1. Vì sao cần dấu vết phân tán khi truy cập NoSQL?

Trong một dịch vụ Java, thời gian xử lý một request không chỉ là thời gian MongoDB, Redis, Cassandra hay Neo4j chạy truy vấn. Request còn đi qua controller, lớp nghiệp vụ, adapter dữ liệu, connection pool, serialization, retry, network và có thể gọi nhiều dịch vụ khác. Khi API chậm hoặc xảy ra timeout, một log ghi “database slow” chưa đủ để biết đoạn nào thực sự chiếm thời gian.

**Distributed tracing (dấu vết phân tán)** ghi lại đường đi nhân quả của một công việc qua nhiều thành phần, dưới dạng một **trace** gồm nhiều **span**. Dấu vết giúp trả lời:

- Request đi qua những service, use case, adapter và database client nào?
- Mỗi bước bắt đầu và kết thúc khi nào; bước nào chiếm phần lớn độ trễ?
- Có cache miss, retry, fan-out, truy vấn lặp N+1 hoặc thời gian chờ pool không?
- Khi chuyển từ HTTP sang message queue hoặc executor bất đồng bộ, quan hệ giữa các thao tác có được giữ lại không?
- Lỗi xuất hiện trong service hay ở điểm cuối database, và có trùng với thay đổi topology/triển khai không?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java thực hành kết nối và đọc/ghi các mô hình NoSQL: document bằng MongoDB, key-value bằng Redis, wide-column bằng Cassandra và graph bằng Neo4j. Vì vậy, tracing phải bao phủ **lớp ứng dụng → adapter → driver/client → hệ dữ liệu**, đồng thời tôn trọng giới hạn thông tin quan sát và chi phí vận hành.

**Mục tiêu học:** người học thiết kế được cây span đủ để tìm nguyên nhân chậm/lỗi, truyền trace context qua các ranh giới cần thiết, hiểu trường hợp auto-instrumentation và manual instrumentation, và đọc trace đúng mà không làm lộ dữ liệu nhạy cảm.

## 2. Các khái niệm nền tảng

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Trace** | Toàn bộ đường đi của một công việc liên quan; định danh bằng `trace_id`. | Một HTTP request lấy đơn hàng, rồi cập nhật cache. |
| **Span** | Một hoạt động có thời điểm bắt đầu, kết thúc, tên, thuộc tính, sự kiện và trạng thái. | `GET /orders/{id}`, `orders.load`, `MongoDB find`. |
| **Parent/child** | Quan hệ nhân quả khi hoạt động con xảy ra trong ngữ cảnh hoạt động cha. | `orders.load` chứa `redis.get` và `mongodb.find`. |
| **Span context** | Định danh trace/span, cờ sampling và trạng thái truyền đi. | W3C `traceparent` chứa trace ID và parent span ID. |
| **Span event** | Mốc xảy ra trong span, không nhất thiết là hoạt động dài. | `cache.miss`, `retry.scheduled`. |
| **Span link** | Liên kết tới span context khác, hữu ích khi một công việc bắt nguồn từ nhiều thông điệp hoặc batch. | Consumer xử lý một batch event từ nhiều producer. |
| **Attribute** | Nhãn mô tả span; nên dùng khóa/giá trị ít nhạy cảm và phù hợp quy ước. | `app.operation=orders.get`, `app.cache.outcome=miss`. |
| **Propagation** | Truyền trace context qua HTTP headers, message metadata hoặc executor. | Gateway → API → worker. |
| **Sampling** | Quyết định trace/span nào được ghi và xuất đi. | Chỉ lấy mẫu một phần request thành công; tăng mẫu cho lỗi. |

**Trace ID không phải session ID, user ID, khóa phân quyền hoặc bằng chứng xác thực.** Dữ liệu trace context nhận từ caller ngoài hệ thống chỉ phục vụ liên kết dấu vết, tuyệt đối không cấp quyền dựa vào nó.

### 2.1. Đọc một cây span

Ví dụ truy vấn đơn hàng khi Redis cache miss:

```text
Trace 1 — GET /api/orders/{id}                         248 ms
└── HTTP SERVER: GET /api/orders/{id}                   248 ms
    └── INTERNAL: orders.get                            235 ms
        ├── CLIENT: Redis GET                             8 ms
        ├── INTERNAL: orders.load                         198 ms
        │   └── CLIENT: MongoDB find                      184 ms
        └── CLIENT: Redis SET                             12 ms
```

Các số chỉ minh họa. **Không cộng máy móc thời gian tất cả span con**: span có thể lồng nhau hoặc chạy song song. Span cha kéo dài 235 ms có thể bao gồm mã ứng dụng, chờ pool, mạng và các khoảng trống giữa các span. Client span MongoDB 184 ms không chứng minh bản thân engine MongoDB đã chạy query 184 ms; còn cần đối chiếu metrics driver, server profiler và queue/connection pool.

Đối với cache hit, cây trace có thể chỉ gồm server span, service span và Redis GET. Nếu mọi request đều phát sinh MongoDB span dù Redis hit, đó là manh mối cần kiểm tra luồng xử lý.

## 3. Ranh giới tạo span: ứng dụng, adapter và client

Một thiết kế tốt có **điểm bắt đầu/đích rõ ràng**, tránh vừa thiếu thông tin vừa tạo nhiều span trùng nhau.

```mermaid
flowchart TD
    A[HTTP request / incoming message] --> B[Controller: server span]
    B --> C[Service / use case: business span]
    C --> D[Repository port / adapter]
    D --> E[MongoDB / Cassandra / Neo4j / Redis client spans]
    E --> F[(NoSQL server hoặc cluster)]
    C --> G[Async worker / outbound HTTP hoặc message]
    G --> H[Service khác: context propagation]
```

| Lớp | Span hoặc signal nên có | Giá trị chẩn đoán | Tránh |
| --- | --- | --- | --- |
| **HTTP/controller** | Server span với route đã chuẩn hóa, mã phản hồi, exception theo quy ước. | Xác định request đầu vào và tổng latency. | Tên span chứa ID thực như `/orders/983732`. |
| **Service/use case** | Span nội bộ cho thao tác nghiệp vụ đáng kể: `orders.get`, `shipment.reconcile`. | Đo thời gian orchestration, so sánh cache hit/miss và nhánh xử lý. | Tạo span cho từng getter hoặc dòng code. |
| **Adapter/repository** | Span thủ công khi adapter thực hiện transformation, batching hoặc chính sách retry đáng kể. | Tách độ trễ xử lý adapter khỏi DB call. | Tạo span “MongoDB find” thủ công khi driver đã tự tạo span tương ứng. |
| **Client/driver** | DB/client span cho Redis command, MongoDB operation, Cassandra query, Neo4j query theo khả năng instrumentation. | Nhìn số lần gọi, đích, lỗi, độ trễ client. | Ghi toàn bộ câu query chứa dữ liệu nhạy cảm. |
| **Remote service/broker** | Producer/client span và consumer/server span hoặc links thích hợp. | Nối công việc qua process/network. | Giả định một `ThreadLocal` tự đi qua mọi queue/executor. |

**Quy tắc phân chia:** để instrumentation của framework/driver ghi span cho thao tác mạng, còn code ứng dụng ghi span cho ý nghĩa nghiệp vụ mà driver không biết. Nếu lớp adapter chỉ gọi một client method mà không thêm logic đáng kể, thường không cần một span bao ngoài nữa.

### 3.1. Khi nào cần span của adapter?

Ví dụ `CustomerTimelineAdapter` thực hiện đồng thời ba truy vấn Cassandra theo bucket, merge và sắp xếp kết quả. Một span `timeline.mergeBuckets` có ích vì không driver nào biết toàn bộ thao tác nghiệp vụ. Các span Cassandra ở bên dưới cho biết thời gian và số lần gọi của từng partition; span adapter cho biết phần tổ hợp, fan-out và kết quả.

Ngược lại, adapter `findByIdAndTenantId` chỉ gọi một `MongoCollection.find` rồi trả về DTO gần như nguyên vẹn. Nếu đã có driver span và service span, thêm một adapter span chỉ để phản ánh tên method có thể làm trace dài mà không tăng khả năng chẩn đoán.

## 4. Kiến trúc quan sát với OpenTelemetry trong Java

**OpenTelemetry (OTel)** cung cấp API/SDK, quy ước telemetry, cơ chế truyền context, instrumentation và cách xuất telemetry qua Collector/back end. Trong Spring Boot, **Micrometer Observation/Tracing** thường được dùng ở tầng ứng dụng và có thể nối với OpenTelemetry qua bridge; trong ứng dụng Java khác có thể dùng OTel SDK và Java agent trực tiếp.

Một pipeline khái niệm:

```text
Java service
  ├── HTTP/framework instrumentation
  ├── OTel/Micrometer span nghiệp vụ
  ├── Driver instrumentation (nếu hỗ trợ phiên bản client)
  └── SDK / exporter
         |
         v
OpenTelemetry Collector (OTLP receiver)
  ├── kiểm soát dữ liệu, batching, filtering/sampling theo chính sách
  └── exporter tới tracing backend
         |
         v
Trace UI: tìm trace theo service, operation, lỗi và thời điểm
```

Tên môi trường, service và phiên bản nên được gắn vào **resource attributes** hoặc cấu hình tương ứng, ví dụ `service.name=order-api`, `service.version=2.4.0`, `deployment.environment.name=production`. Các thuộc tính và tên semantic convention có thể thay đổi theo phiên bản OpenTelemetry; đối chiếu chúng với SDK/instrumentation/back end đang dùng và duy trì nhất quán trong hệ thống.

### 4.1. Tự động và thủ công khác nhau thế nào?

- **Auto-instrumentation:** Java agent hoặc thư viện instrumentation gắn vào HTTP framework, JDBC/NoSQL client, messaging và runtime tùy mức hỗ trợ thực tế. Ưu điểm là dễ bao phủ các thao tác nền tảng mà không sửa nhiều code.
- **Manual instrumentation:** developer đặt span cho quy trình nghiệp vụ, retry loop, merge, quyết định cache hit/miss hoặc batch mà framework không biết.
- **Instrumentation theo framework:** ví dụ Micrometer `ObservationRegistry` trong Spring Boot, nếu ứng dụng đã dùng Observation thì nên giữ một cơ chế tích hợp xuyên suốt.

Trước khi bật cả Java agent, Micrometer bridge và instrumentation riêng của driver, **kiểm tra span có bị ghi trùng**. Đừng bật đồng thời nhiều cách tạo cùng một HTTP/client span chỉ vì từng thư viện đều có tính năng tracing.

Đừng giả định một phiên bản agent tự động bao phủ cả bốn driver. Khả năng instrumentation, tên operation và thuộc tính phụ thuộc phiên bản Java agent, driver MongoDB/Redis (Lettuce/Jedis), Cassandra và Neo4j. Khi một client không có span tự động, có thể dùng instrumentation chính thức phù hợp hoặc span thủ công ở ranh giới client, nhưng phải xác minh hành vi và tránh trùng lặp.

## 5. Ví dụ Java: tạo span cho use case

Giả sử `OrderLookupService` nhận ID đơn hàng và tenant đã được lớp xác thực/ủy quyền quyết định. `OrderReader` là port ứng dụng, implementation có thể dùng MongoDB. SDK/Tracer đã được khởi tạo trong bootstrap hoặc dependency injection.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

import java.util.Optional;

record OrderView(String id, String status) {}

interface OrderReader {
    Optional<OrderView> findForTenant(String orderId, String tenantId);
}

final class OrderLookupService {
    private final Tracer tracer;
    private final OrderReader orders;

    OrderLookupService(Tracer tracer, OrderReader orders) {
        this.tracer = tracer;
        this.orders = orders;
    }

    Optional<OrderView> get(String orderId, String trustedTenantId) {
        Span span = tracer.spanBuilder("orders.get")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        span.setAttribute("app.operation", "orders.get");
        span.setAttribute("app.storage.model", "document");

        try (Scope ignored = span.makeCurrent()) {
            Optional<OrderView> result =
                orders.findForTenant(orderId, trustedTenantId);

            span.setAttribute(
                "app.result", result.isPresent() ? "found" : "not_found");

            return result;
        } catch (RuntimeException ex) {
            span.recordException(ex);
            span.setStatus(StatusCode.ERROR);
            throw ex;
        } finally {
            span.end();
        }
    }
}
```

Điểm quan trọng trong ví dụ:

1. `SpanKind.INTERNAL` thể hiện một use case nội bộ. HTTP server và các NoSQL client span có loại phù hợp do instrumentation ở lớp đó tạo ra.
2. `span.makeCurrent()` đưa context span hiện tại vào phạm vi thread đang chạy; driver instrumentation có thể lấy nó làm parent. `Scope` cần được đóng đúng cả khi có lỗi.
3. `span.end()` chạy trong `finally`; không để span mở vô hạn khi exception.
4. `recordException` và `StatusCode.ERROR` dành cho lỗi xử lý. Trường hợp không tìm thấy tài nguyên theo thiết kế được ghi bằng `app.result=not_found`, không tự động coi mọi kết quả nghiệp vụ `404` là sự cố hệ thống.
5. Không gắn `orderId`, `trustedTenantId`, mật khẩu, cache key, access token hoặc toàn bộ query vào span. Các attribute minh họa là nhóm giá trị giới hạn.
6. Ví dụ chỉ là use case; xác thực, phân quyền theo tenant, retry policy, tracing SDK và actual MongoDB adapter phải được triển khai theo môi trường. Trace context **không thay thế authorization**.

Khi ứng dụng dùng Micrometer Observation, có thể bọc thao tác nghiệp vụ bằng `Observation.createNotStarted("orders.get", observationRegistry)` và ghi low-cardinality key values; nguyên tắc quản lý span, context và dữ liệu nhạy cảm vẫn tương tự. Chọn một phương án tích hợp chủ đạo cho mỗi đường gọi.

## 6. Quan sát cache hit/miss, retry và batch ở adapter

### 6.1. Cache: giải thích nhánh xử lý mà driver không biết

Redis client instrumentation có thể tạo span `GET`/`SET` nhưng **không biết việc GET trả về cache hit hay miss có ý nghĩa gì** với nghiệp vụ. Tại adapter hoặc service đang có active span, có thể ghi một thuộc tính hoặc event:

```java
String cached = redisTemplate.opsForValue().get(cacheKey);

Span active = Span.current();
if (cached != null) {
    active.setAttribute("app.cache.outcome", "hit");
    return decodeCacheValue(cached);
}

active.setAttribute("app.cache.outcome", "miss");
OrderView value = mongoOrderReader.load(trustedTenantId, orderId);
redisTemplate.opsForValue().set(cacheKey, encode(value), ttl);
return value;
```

Đây là fragment minh họa: `cacheKey` phải được xây từ dữ liệu đã xác thực, `decodeCacheValue` phải kiểm tra schema và quyền theo chính sách, và các biến/hàm hỗ trợ do ứng dụng cung cấp.

Không gắn toàn bộ `cacheKey` hoặc giá trị cache vào span. Một cache miss là tình huống bình thường, **không phải lỗi**. Khi dữ liệu rỗng/null có thể được cache hợp lệ, cần đánh dấu hit/miss theo hợp đồng cache thực tế.

### 6.2. Retry: đo số lần và nguyên nhân

Nếu adapter tự retry, lưu **một span use case/adapter** bọc toàn bộ retry loop, các client span riêng cho từng attempt nếu instrumentation phát sinh chúng, và ghi:

- `app.retry.count`: số lần retry đã thực hiện.
- Sự kiện `retry.scheduled`, phân loại nguyên nhân theo tập hữu hạn như `timeout` hoặc `unavailable`.
- Timeout budget, backoff/jitter và số attempt tối đa theo chính sách nghiệp vụ.

Không log nguyên exception message nếu có khả năng chứa endpoint, câu truy vấn, ID hoặc bí mật; có thể ghi error type đã chuẩn hóa sau khi đánh giá. Tracing phải thể hiện retry khuếch đại độ trễ hay không, chứ không chỉ nhìn attempt cuối cùng thành công.

### 6.3. Batch và fan-out

Với query timeline đọc nhiều bucket Cassandra hoặc adapter tìm nhiều node Neo4j, dùng span nghiệp vụ `timeline.load`, thêm thuộc tính có giới hạn như `app.fanout.bucket_count=8` hoặc `app.batch.item_count=50`. Mỗi truy vấn thực tế do driver thực hiện có thể hiện ra thành một client span. Nếu nhiều call chạy song song, chúng có thể là các span con giao nhau theo thời gian.

Không gắn danh sách hàng trăm ID, bucket IDs hoặc toàn bộ đường graph vào span. Nếu fan-out lớn, cấu hình sampling và span volume để không làm hệ thống telemetry bị quá tải.

## 7. Truyền trace context qua bất đồng bộ và service khác

### 7.1. HTTP và message broker

Trên HTTP, các thành phần hỗ trợ W3C Trace Context thường truyền `traceparent` và `tracestate`. Với message queue/broker, trace context có thể được đưa vào message headers/metadata để consumer khôi phục quan hệ truy vết.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Order API
    participant Q as Message broker
    participant W as Worker
    participant D as Cassandra
    U->>A: HTTP request + traceparent (nếu có)
    Note over A: Server span + use case span
    A->>Q: Publish order.updated + trace metadata
    Q-->>A: Ack
    Q->>W: Deliver message + trace metadata
    Note over W: Extract context; consumer/process span
    W->>D: Write event
    D-->>W: Result
```

Một trace có thể nối liền producer và consumer nếu exporter, sampling và context propagation được cấu hình tương thích. Tuy nhiên, không phải mọi message đều phù hợp quan hệ parent-child trực tiếp: ví dụ batch nhận nhiều thông điệp từ các trace khác nhau thường hợp lý hơn khi dùng **span links**, để biểu diễn nhiều nguồn thay vì tự chọn một parent sai.

Thông điệp lưu lâu, được replay hoặc chạy lại sau nhiều giờ cũng cần chính sách liên kết phù hợp. Producer span đã kết thúc không có nghĩa trace của consumer buộc phải xuất hiện trong cùng một màn hình/tracing backend; còn phụ thuộc sampling, retention và cách xử lý async.

### 7.2. CompletableFuture và Executor

Context OTel thường được gắn với luồng thực thi hiện tại. Khi giao công việc sang thread pool, không nên giả định `ThreadLocal` được tự động chuyển sang thread khác. Nếu instrumentation/framework chưa xử lý context propagation, chụp context trước khi gửi việc và kích hoạt trong task:

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

Context parentContext = Context.current();

CompletableFuture<OrderView> future =
    CompletableFuture.supplyAsync(() -> {
        try (Scope ignored = parentContext.makeCurrent()) {
            return mongoOrderReader.load(trustedTenantId, orderId);
        }
    }, executor);
```

`executor`, `mongoOrderReader` và các biến khác là phụ thuộc giả định. `Context.current()` cần được lấy **trong phạm vi span cha trước khi lập lịch**. Scope phải được đóng trong chính thread chạy task để không làm rò context sang tác vụ kế tiếp trong pool.

Nếu công việc tạo ra span riêng, start/end span trong task và đảm bảo nó có đúng context cha. Khi dùng Java agent hoặc thư viện executor đã tự propagate context, nên kiểm tra trước để tránh bọc lặp. Không dùng cơ chế gắn parent bằng cách tự gán trace ID vào một biến toàn cục.

### 7.3. Reactor và reactive drivers

Trong WebFlux/Reactor và các driver bất đồng bộ, context có thể truyền qua Reactor Context hoặc cơ chế context propagation của framework, không đơn thuần dựa vào `ThreadLocal` xuyên các lần đổi scheduler. Tránh mở `Scope` ở thread tạo publisher rồi đóng khi pipeline ở thread khác.

Một phép đo đúng cần đặt span/observation theo **vòng đời subscription và thực thi thực tế**, bảo đảm kết thúc ở success, error hoặc cancellation, kể cả khi có retry/resubscribe. Ưu tiên cơ chế tích hợp Reactor/Micrometer/OTel đã kiểm thử với phiên bản Spring/driver đang dùng. Kiểm tra trace thực tế sau `publishOn`, `subscribeOn`, `flatMap` và các callback bất đồng bộ.

## 8. Quan sát cụ thể từng driver NoSQL

### 8.1. MongoDB: document query và connection pool

Với MongoDB Java Driver, trace hữu ích khi cho biết request đã thực hiện những operation nào như `find`, `aggregate`, `update` hoặc `insert`, và mất bao lâu từ góc nhìn client. Dùng OpenTelemetry instrumentation phù hợp phiên bản; MongoDB driver còn cung cấp các listener/metrics như command monitoring và connection-pool monitoring để đối chiếu.

Các câu hỏi cần trả lời:

- Một HTTP request có gây **N+1** truy vấn MongoDB thay vì một query theo lô không?
- Query bị chậm khi mở kết nối, chờ pool, gửi lệnh qua mạng hay chậm ở server?
- Có nhiều attempt vì retryable writes/reads, failover hoặc timeout không?
- Truy vấn chạm một shard hay nhiều shard? Điều này cần dữ liệu explain/diagnostic ở MongoDB, không thể suy từ trace chung nếu instrumentation không cung cấp thông tin shard.

**Không suy từ client span rằng MongoDB server execution time bằng đúng duration của span.** Đối chiếu `explain("executionStats")`, profiler/số liệu server và metrics pool khi có bằng chứng cần đào sâu. Tạo span adapter cho việc merge hoặc xây read model nếu thực sự có logic đáng kể.

### 8.2. Redis: cache latency, command volume và hit/miss

Redis client span giúp phát hiện thao tác `GET`, `SET`, `MGET`, `EVAL` hoặc chuỗi command tùy instrumentation. Nhưng hit/miss phải được quan sát ở tầng nghiệp vụ, và queue/pool/network có thể chi phối client duration.

Kiểm tra một trace có quá nhiều `GET` tuần tự, có gọi Redis lặp cho cùng dữ liệu, hoặc rơi vào cache stampede khi nhiều request cùng miss. Đối chiếu Redis `SLOWLOG`, `INFO commandstats` và metrics từ Lettuce/Jedis. `SLOWLOG` không đo round-trip từ Java, nên khi slowlog rỗng nhưng client span dài, xem network, pool và event loop.

Trong Redis Cluster, một workflow có thể truy cập nhiều slot/node; trace giúp nhìn số command và round-trip, nhưng việc xác định node/slot cụ thể nên dùng telemetry có kiểm soát. Đừng thêm raw cache key thành attribute để tìm hot key; dùng phương án sampling riêng có chính sách bảo mật.

### 8.3. Cassandra: partition, coordinator và consistency

Trace của Java Driver có thể thể hiện các request CQL, retry và độ trễ client nếu thư viện instrumentation hỗ trợ. Các điểm cần đối chiếu:

- Một use case chạm bao nhiêu partition/bucket và có phát request song song không?
- Driver có chọn coordinator gần partition (token-aware routing) và có thử thêm node vì timeout không?
- Consistency level, timeout, speculative execution và retry policy có làm tăng số request không?
- Một vài partition lớn/tombstone scan có gây đuôi độ trễ cao không?

Để biết chính xác coordinator, replica tham gia và thời gian phía Cassandra, có thể cần metrics/tracing riêng của Cassandra và thông tin của driver. **Không đánh đồng OTel trace của Java với distributed tracing nội bộ của Cassandra**: đó là hai nguồn dữ liệu có phạm vi quan sát khác nhau, cần liên hệ bằng thời điểm, operation và thông tin chẩn đoán phù hợp.

Nếu một timeline đọc 8 bucket song song, chú ý khả năng nhiều child span **chồng thời gian**; muốn tối ưu cần đo cả fan-out, số partition, giới hạn concurrency và chi phí merge trong application span.

### 8.4. Neo4j: session, transaction và graph query

Neo4j Java Driver có routing, session, transaction, retries và query execution. Khi quan sát, tách:

- Span use case `recommendation.build` hoặc `graph.relationships.lookup`.
- Span client cho query Cypher nếu instrumentation phiên bản hỗ trợ; hoặc manual span hạn chế tại adapter khi không có instrumentation.
- Thời gian xử lý ở client và số lần chạy lại transaction khi dùng retryable transaction APIs.

Một Cypher query có `MATCH` duyệt nhiều nhánh có thể chiếm thời gian lớn nhưng trace chỉ thấy tổng thời gian của client call. Để biết operator nào mở rộng hàng triệu relationships, dùng `EXPLAIN`/`PROFILE` và Neo4j query metrics, kết hợp với trace ID/operation để xác định truy vấn cần phân tích. `PROFILE` thực thi query nên không chạy tùy tiện với thao tác ghi hoặc tải lớn.

### 8.5. Bảng tóm tắt đường chẩn đoán

| Hệ NoSQL | Tracing ở client giúp biết | Cần kết hợp thêm |
| --- | --- | --- |
| MongoDB | Số operation/attempt, thời gian client, lỗi và quan hệ với request. | Driver pool metrics, profiler, explain, thông tin shard/node. |
| Redis | Chuỗi command, round-trip, cache hit/miss do service bổ sung. | `SLOWLOG`, latency metrics, hot-key sampling, pool/event-loop metrics. |
| Cassandra | Số request/bucket, latency và retry khi instrumentation cung cấp. | Driver metrics, Cassandra table/partition/replica metrics và tracing nội bộ nếu cần. |
| Neo4j | Số query, latency, retry và ranh giới transaction/client. | Cypher `EXPLAIN`/`PROFILE`, DB hits/row counts, driver routing/session metrics. |

## 9. Đặt tên span và thuộc tính để trace dễ đọc

Đặt tên theo ý nghĩa thao tác, **ổn định giữa các request**:

- Nên: `orders.get`, `inventory.reserve`, `timeline.mergeBuckets`, `payment.persistStatus`.
- Không nên: `getOrder-925873`, `tenant-A lookup 2026-11-29`, tên chứa toàn bộ cache key hoặc câu Cypher/JSON cụ thể.
- HTTP server span nên theo route template như `GET /orders/{id}`; do instrumentation tự gắn route khi framework hỗ trợ.
- Database client span nên tuân thủ semantic convention của phiên bản instrumentation, tránh đặt tên thủ công gây hiểu nhầm về giao thức hoặc operation.

Các thuộc tính hữu ích và có giới hạn:

| Nhóm thuộc tính | Ví dụ giá trị ít biến thiên | Cần tránh |
| --- | --- | --- |
| Service và môi trường | `service.name=order-api`, `deployment.environment.name=production`. | User email, customer name. |
| Use case | `app.operation=orders.get`. | Request path với ID thật. |
| Kết quả nghiệp vụ | `app.result=found / not_found`. | Dữ liệu trả về hoặc thông tin định danh cá nhân. |
| Cache | `app.cache.outcome=hit / miss`. | Toàn bộ Redis key/value. |
| Fan-out/batch | `app.fanout.bucket_count=8`, `app.batch.item_count=50`. | Danh sách ID thuộc từng bucket. |
| Database | Tên hệ thống, operation, namespace ở mức phù hợp với chính sách. | Mật khẩu, credential, token, query chứa dữ liệu nhạy cảm. |

OpenTelemetry semantic conventions dùng các tên chuẩn như `db.system.name`, `db.operation.name` hoặc các trường truy vấn trong một số phiên bản. **Cách đặt tên, trạng thái ổn định và độ chi tiết phụ thuộc phiên bản**; thống nhất chuẩn đang triển khai trước khi xây dashboard hoặc query trace. Không ép tất cả driver phát ra cùng tập thuộc tính khi khả năng instrumentation khác nhau.

Khi cần gắn tenant hoặc customer vào telemetry để điều tra sự cố, ưu tiên nguồn chẩn đoán có phân quyền, băm/token hóa theo chính sách và giới hạn thời hạn lưu. Ngay cả identifier đã băm cũng có thể là dữ liệu có thể liên kết; không mặc nhiên coi băm là ẩn danh tuyệt đối.

## 10. Truyền context, bảo mật và tính riêng tư

Tracing đi qua nhiều service nên metadata có thể lan rộng hơn log nội bộ một dịch vụ. Thiết kế cần các ràng buộc sau:

1. **Phân biệt correlation và authentication:** `traceparent`/`tracestate` là metadata quan sát, không chứng minh người gọi có quyền truy cập dữ liệu; không dùng trace ID làm khóa session hoặc căn cứ cho authorization.
2. **Giới hạn baggage:** W3C Baggage có thể được truyền qua nhiều dịch vụ. Chỉ chấp nhận khóa đã duyệt và có nhu cầu thật; không chứa JWT, mật khẩu, user ID, email, nội dung truy vấn hay thông tin thanh toán.
3. **Không ghi query thô mặc định:** MongoDB filter, Redis key, CQL value và Cypher parameter có thể chứa dữ liệu nhạy cảm. Ưu tiên operation/statement được chuẩn hóa hoặc fingerprint đã kiểm duyệt.
4. **Giới hạn cardinality và dung lượng:** attributes, events và links phải có ngân sách. Một trace có quá nhiều span, error stacks hoặc payload sẽ tăng chi phí thu thập và truy vấn.
5. **Bảo vệ đường vận chuyển telemetry:** dùng TLS cho OTLP theo chính sách, xác thực exporter/collector nếu cần, phân quyền truy cập trace backend và giới hạn retention.
6. **Kiểm tra lỗi trước khi xuất:** stack trace và exception message có thể chứa query hoặc secret. Cấu hình scrub/filter thích hợp và không phát event/log chứa dữ liệu thô.
7. **Quản lý nguồn context ngoài hệ thống:** caller có thể gửi trace headers giả hoặc rất bất thường; propagator/collector cần kiểm soát kích thước, định dạng, quotas và trust boundary. Chỉ tạo quan hệ trace; không tin mọi baggage từ Internet.
8. **Đánh giá chi phí instrumentation:** bật đầy đủ query text, per-row spans hoặc debug logging toàn môi trường có thể gây quá tải và tự tạo độ trễ.

Traces và metrics/logs đều có thể có chính sách dữ liệu khác nhau. Không mặc nhiên cho rằng vì request body bị ẩn trong log thì nó cũng bị ẩn trong span attributes hoặc instrumentation tự động.

## 11. Sampling, mất dữ liệu và cách đọc dấu vết đúng

Nếu ghi 100% trace ở hệ thống có lưu lượng lớn, chi phí thu thập, truyền, lưu và truy vấn có thể vượt ngân sách. **Head sampling** quyết định lấy mẫu sớm, thường trước khi biết request sẽ thành công hay lỗi; **tail sampling** có thể chọn trace sau khi thu đủ một khoảng hoạt động, ví dụ ưu tiên lỗi/độ trễ cao, nhưng yêu cầu hạ tầng thu thập phù hợp và chi phí buffer.

| Chiến lược | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Parent-based + tỷ lệ cố định | Đơn giản, giảm khối lượng ngay từ nguồn. | Có thể bỏ sót lỗi hiếm hoặc request rất chậm. |
| Tail sampling tại Collector/back end | Có thể giữ nhiều trace lỗi hoặc latency cao. | Tăng chi phí bộ nhớ, độ trễ đưa trace vào backend và phức tạp khi phân mảnh collector. |
| Sampling theo use case hoặc môi trường | Tập trung telemetry vào luồng quan trọng. | Dễ tạo thiên lệch; so sánh tỉ lệ lỗi từ tập mẫu cần thận trọng. |
| Luồng debug/đo ngắn hạn có kiểm soát | Điều tra sự cố chuyên biệt. | Dễ tăng tải và nguy cơ lộ dữ liệu nếu mở rộng quá mức. |

**Một trace thiếu child span không nhất thiết chứng minh code không chạy**. Có thể do instrumentation thiếu, sampling, propagation đứt, exporter lỗi, collector drop, retention, một số span chưa được export, hoặc hệ thống quan sát xử lý không đồng bộ. Đối chiếu log, metrics và dữ liệu ở phía NoSQL trước khi kết luận.

Với sampling xác suất, không lấy trực tiếp số trace lỗi đã lưu chia cho số trace đã lưu để coi là error rate toàn hệ thống nếu chính sách sampling khác nhau theo loại request. Hãy dùng metrics từ toàn bộ request cho SLO; traces chủ yếu giải thích **vì sao** các mẫu request chậm/lỗi.

## 12. Liên kết metrics, logs và traces khi điều tra lỗi

Một mô hình chẩn đoán hiệu quả kết hợp ba loại tín hiệu:

- **Metrics:** phát hiện xu hướng, thay đổi p95/p99, số request, error rate, pool saturation, cache hit ratio, read/write latency, fan-out.
- **Traces:** chọn một số request cụ thể để xem đường đi giữa các lớp và mối quan hệ của các thao tác.
- **Logs:** chi tiết lỗi và diễn biến nghiệp vụ đã được kiểm duyệt, có thể gắn `trace_id`/`span_id` nếu framework và MDC integration hỗ trợ.

Ví dụ một sự cố lúc 14:05:

1. Dashboard cho thấy `GET /orders/{id}` p99 tăng mạnh cùng với timeout MongoDB; Redis cache hit ratio giảm.
2. Mở trace chậm từ khoảng thời gian ấy: thấy `redis.get` kết thúc nhanh nhưng cache miss; `mongodb.find` kéo dài bất thường.
3. Dùng metrics MongoDB client pool, server và profiler/explain để phân biệt queue wait, network, query plan hoặc shard fan-out.
4. Xem log đã liên kết trace ID để biết retry/circuit breaker có kích hoạt không; nếu log chứa loại lỗi cụ thể, đối chiếu với child span có `ERROR`.
5. Kiểm tra sự cải thiện sau khi xử lý: p95/p99 và timeout giảm, trace không còn cùng mẫu chậm, chi phí DB không tăng ở nơi khác.

Chú ý khi một span trông như “độ trễ MongoDB cao”, thời gian bao gồm nhiều yếu tố từ client. Chỉ sau khi có evidence phía driver/server mới có thể xác định chắc nút thắt thực sự là engine query, pool hay kết nối.

## 13. Kế hoạch kiểm thử và xác minh tracing

Không kết luận “đã có tracing” chỉ vì exporter khởi động không lỗi. Hãy chạy các luồng được thiết kế có thể kiểm chứng.

| Kịch bản | Dấu vết mong đợi |
| --- | --- |
| Request HTTP đọc từ Redis **hit** | Server span → `orders.get` → Redis GET; có outcome `hit`; không phát sinh MongoDB call không cần thiết. |
| Redis **miss**, fallback MongoDB rồi ghi cache | Một trace với service span, Redis GET, MongoDB find, Redis SET; outcome `miss`. |
| MongoDB query timeout | Child span bị lỗi theo instrumentation; use case ghi exception/status thích hợp; HTTP trả mã lỗi theo hợp đồng. |
| Cassandra timeline đọc 8 bucket song song | Span use case và các client spans song song; thuộc tính fan-out thể hiện số bucket, không có raw ID. |
| Neo4j retry transaction | Có thông tin retry/attempt khi instrumentation hỗ trợ; biết tổng latency của workflow, không chỉ attempt cuối. |
| Gửi message rồi consumer xử lý | Consumer khôi phục trace context hoặc dùng links phù hợp; có thể điều hướng quan hệ producer/consumer. |
| `CompletableFuture` chuyển thread pool | Child span xuất hiện dưới đúng context cha; không bị tách thành trace độc lập vì rò context. |
| Reactor `publishOn` hoặc `flatMap` | Context vẫn đúng qua scheduler và span đóng ở terminal/cancellation. |
| Sampling thấp hoặc exporter tạm thời lỗi | Metric SLO vẫn tồn tại; ứng dụng không phụ thuộc khả năng export trace để xử lý nghiệp vụ. |
| Input chứa token, email, câu query có dữ liệu nhạy cảm | Span, events, baggage và log không chứa các giá trị này theo chính sách. |

Khi kiểm thử tích hợp, dùng collector/back end test hoặc exporter quan sát phù hợp, xác minh **cấu trúc parent-child, số lần client call, attributes và trạng thái**. Cần tạo cả ca lỗi, retry, async, cache hit/miss và fan-out. Kiểm tra chi phí CPU/bộ nhớ và lượng span khi bật instrumentation trên một workload đại diện.

### 13.1. Những phép đo hữu ích trước và sau

Ví dụ **số liệu minh họa** một trace request chậm, chưa phải benchmark:

| Phần việc | Thời gian quan sát | Điều cần xác minh tiếp |
| --- | ---: | --- |
| HTTP server span | 310 ms | So với tổng thời gian service và các khoảng trống. |
| Redis GET | 5 ms | Cache miss có kỳ vọng hay không? |
| MongoDB client find | 230 ms | Chờ pool, RTT, profiler, query plan hoặc shard fan-out? |
| DTO mapping và xử lý nghiệp vụ | Khoảng 40 ms | Có map quá nhiều field hoặc khối lượng dữ liệu lớn? |
| Phần còn lại (xấp xỉ) | Khoảng 35 ms | Pool/serialization/network/overhead khác; không suy ra khi span chồng thời gian. |

Chỉ tính phần “còn lại” bằng hiệu số khi các khoảng được đo theo cùng một mốc và không có overlap làm sai diễn giải. Trace timeline thực tế mới cho biết hoạt động nào giao nhau; bảng trên chỉ giúp hình dung quy trình điều tra.

## 14. Lỗi thiết kế tracing thường gặp

1. **Chỉ đo thời gian ở controller:** request 500 ms nhưng không biết do Redis, MongoDB, adapter hay service. Bổ sung span theo ranh giới hữu ích.
2. **Tạo span cho mỗi hàm nhỏ:** trace phình to, khó đọc, exporter tăng tải; ưu tiên use case và client operation thực sự có giá trị.
3. **Bật trùng auto và manual client instrumentation:** một DB call tạo hai span tương tự; cần chọn một cơ chế cho mỗi ranh giới.
4. **Không truyền context qua async:** child span trở thành root mới; xác minh propagation qua executor, Reactor và message.
5. **Dùng trace ID làm authorization:** caller có thể kiểm soát tracing headers; quyền dữ liệu phải lấy từ authentication/authorization độc lập.
6. **Lưu raw query, cache key, payload hoặc PII:** trace đi nhiều nơi, tăng rủi ro rò rỉ; thay bằng tên operation đã chuẩn hóa.
7. **Hiểu client span là server execution time:** bỏ qua pool, network, retry và serialization; phối hợp DB diagnostics.
8. **Dùng traces sampled để tính chính xác request count/error rate:** sampling tạo thiên lệch; dùng metrics thích hợp cho SLO.
9. **Dựa vào một trace và kết luận mọi request đều giống nhau:** cần xem phân phối latencies và nhiều mẫu theo route, thời điểm và kết quả.
10. **Coi 404 hoặc cache miss luôn là ERROR:** phải phân loại theo hợp đồng nghiệp vụ và chính sách cảnh báo.
11. **Không thử failover/reconnect:** instrumentation có thể thay đổi khi client chuyển node hoặc retry; cần các ca tương ứng.
12. **Không quản lý vòng đời exporter:** queue quá lớn, collector overload hoặc exporter chậm có thể tăng chi phí vận hành; phải giám sát chính hệ thống quan sát.

## 15. Bài tập thực hành theo module

**Bối cảnh:** một service Spring Boot Java dùng MongoDB lưu đơn hàng, Redis cache danh sách đơn gần đây, Cassandra ghi sự kiện và Neo4j tìm quan hệ khách hàng. Endpoint `GET /orders/{id}` thỉnh thoảng có p99 vượt ngân sách; tác vụ ghi sự kiện chạy bất đồng bộ sau khi trả HTTP response.

Hãy xây dựng một luồng tracing có thể kiểm chứng:

1. Vẽ cây span gồm server span, `orders.get`, Redis GET, MongoDB find, Redis SET và nghiệp vụ ghi sự kiện Cassandra. Giải thích nhánh cache hit và miss; xác định ranh giới nào auto-instrumentation có thể tạo và ranh giới nào phải có span nghiệp vụ.
2. Dùng OpenTelemetry API hoặc Micrometer Observation để tạo một span use case; bảo đảm đóng scope và span khi success/exception; không ghi order ID/tenant ID thô vào span.
3. Cấu hình Java instrumentation tương thích driver Redis/MongoDB/Cassandra/Neo4j của ứng dụng thực tế. Nếu thiếu client span tự động, thêm instrumentation tại ranh giới thích hợp mà không tạo span trùng.
4. Truyền trace context qua một `Executor` hoặc message queue sang worker ghi Cassandra; xác minh quan hệ parent-child hoặc span link phù hợp với kiểu workflow.
5. Tạo ca test cache hit, miss, MongoDB timeout, retry, task bất đồng bộ và một query timeline Cassandra fan-out nhiều bucket. Đối chiếu trace, metrics pool và log có trace ID.
6. Đề xuất sampling, hạn mức attribute/span, bộ lọc dữ liệu nhạy cảm và kiểm soát truy cập trace backend; đo thêm overhead sau khi bật instrumentation.

**Tiêu chí hoàn thành:** một yêu cầu người dùng có thể được theo dõi xuyên các lớp ứng dụng, adapter và client; các thao tác quan trọng có quan hệ nhân quả rõ ràng; lỗi và độ trễ được đối chiếu với metrics/logs và thông tin database; tracing vẫn đúng khi có cache, retry, async hoặc fan-out; telemetry không chứa dữ liệu nhạy cảm và không trở thành điều kiện bắt buộc để xử lý request.
