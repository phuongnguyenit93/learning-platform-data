# Đo truy cập cơ sở dữ liệu và thao tác bộ nhớ đệm

Truy cập cơ sở dữ liệu và cache thường nằm trên đường xử lý của request, vì vậy độ trễ hoặc lỗi ở hai lớp này có thể ảnh hưởng trực tiếp tới thời gian phản hồi của ứng dụng Java/Spring Boot. OpenTelemetry giúp quan sát từng lần gọi thông qua traces và theo dõi xu hướng tổng thể bằng metrics. Khi kết hợp đúng hai tín hiệu, nhóm vận hành có thể tìm ra request cụ thể bị chậm, đồng thời biết tình trạng đó có xảy ra trên diện rộng hay không.

Nguyên tắc quan trọng là dùng auto instrumentation khi thư viện và phiên bản đang chạy được hỗ trợ; bổ sung instrumentation thủ công cho ngữ nghĩa nghiệp vụ hoặc thư viện chưa được instrument. Với database, JDBC instrumentation thường tạo client span quanh lời gọi truy vấn. Với cache, một số client như Redis có thể được instrument tùy phiên bản agent và thư viện; nếu không có span tự động, có thể bọc thao tác ở adapter/cache client. Metrics nên đo số lần gọi, độ trễ, lỗi và kết quả hit/miss bằng các thuộc tính có miền giá trị hữu hạn.

## Cần quan sát điều gì?

Database và cache có đặc điểm khác nhau, vì vậy nên chọn số đo theo câu hỏi vận hành:

| Thành phần | Traces | Metrics |
| --- | --- | --- |
| Database | Thao tác SELECT/INSERT/UPDATE, thời gian gọi DB, lỗi và quan hệ với request cha. | Số thao tác theo loại, phân bố độ trễ, tỷ lệ lỗi, trạng thái connection pool. |
| Cache | Lệnh GET/SET/DEL hoặc thao tác cache abstraction, thời gian gọi cache từ xa và lỗi. | Số thao tác, hit/miss, độ trễ, lỗi, eviction và kích thước cache nếu client cung cấp. |

Một trace giúp trả lời “request này chờ truy vấn nào?”; histogram giúp trả lời “độ trễ truy vấn tăng ở bao nhiêu phần trăm request?”. Counter hit/miss giúp phát hiện cache hit ratio giảm; span của một lần GET cụ thể giúp xác định cache server có phản hồi chậm hay không.

Không dùng metrics để lưu từng query, cache key hoặc request ID. Những dữ liệu định danh có cardinality cao phù hợp hơn với traces hoặc logs, sau khi đã xem xét chính sách bảo mật.

## Database spans với OpenTelemetry Java Agent

Khi ứng dụng dùng JDBC, Java Agent có thể instrument các lời gọi JDBC được hỗ trợ và tạo span loại `CLIENT`. Span thường được đặt dưới span của request hoặc span nghiệp vụ đang current. Các thuộc tính database tuân theo Semantic Conventions của phiên bản instrumentation, có thể mô tả hệ quản trị, thao tác, namespace/database và máy chủ đích.

Ví dụ một request Spring MVC gọi repository qua `JdbcTemplate`:

```text
SERVER: POST /orders
└── INTERNAL: order.create
    └── CLIENT: SELECT orders
```

Span JDBC do agent tạo cho phép xem thời gian truy vấn bên trong trace đầu cuối. Tên span và attributes chính xác phụ thuộc driver, agent release và cấu hình capture. Hãy kiểm tra span thực tế ở Collector/backend và Semantic Conventions của đúng phiên bản đang dùng.

Ví dụ repository dùng `JdbcTemplate`:

```java
@Repository
public class OrderRepository {
    private final JdbcTemplate jdbcTemplate;

    public OrderRepository(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public Order findById(long orderId) {
        return jdbcTemplate.queryForObject(
                "select id, status from orders where id = ?",
                (rs, rowNum) -> new Order(
                        rs.getLong("id"),
                        rs.getString("status")),
                orderId);
    }
}
```

Khi Java Agent hỗ trợ JDBC driver đang dùng, không cần tạo thêm một span thủ công quanh đúng lời gọi `queryForObject()` chỉ để đo thời gian DB. Span agent đã đại diện cho thao tác kỹ thuật. Nếu cần ngữ nghĩa nghiệp vụ như `order.load-for-checkout`, có thể tạo span `INTERNAL` ở service/repository boundary với mục đích rõ ràng, nhưng không tạo một span `CLIENT` thứ hai mô tả cùng truy vấn.

## Semantic attributes cho database

Ưu tiên các thuộc tính theo Database Semantic Conventions được hỗ trợ bởi phiên bản instrumentation. Những thuộc tính thường gặp gồm:

- `db.system.name`: hệ quản trị database, ví dụ PostgreSQL hoặc MySQL.
- `db.namespace`: database/schema được truy cập nếu instrumentation có thể xác định.
- `db.operation.name`: loại thao tác như SELECT, INSERT hoặc UPDATE khi có thể xác định.
- `server.address` và `server.port`: địa chỉ và cổng máy chủ database khi có sẵn.
- `error.type`: loại lỗi theo quy ước của instrumentation khi thao tác thất bại.

Tên và trạng thái ổn định của semantic attributes có thể thay đổi giữa các phiên bản Semantic Conventions. Không tự thêm mọi thuộc tính vào mọi span; kiểm tra output thực tế và tài liệu tương ứng. Không ghi mật khẩu, connection string có credential, dữ liệu bind parameter hoặc kết quả truy vấn nhạy cảm vào attributes.

SQL statement có thể chứa literal, email, số tài khoản hoặc dữ liệu người dùng. Nếu cần ghi statement để chẩn đoán, ưu tiên dạng chuẩn hóa/ẩn dữ liệu và bật capture theo chính sách được phê duyệt. Tránh bật capture query text hoặc bind parameters trên production nếu chưa đánh giá tác động bảo mật và cardinality.

## Metrics cho database operation

Database metrics nên tập trung vào các đại lượng tổng hợp:

- Số thao tác theo nhóm operation (SELECT/INSERT/UPDATE/DELETE).
- Histogram thời gian thao tác.
- Số thao tác thất bại theo nhóm lỗi có miền giá trị hữu hạn.
- Connection pool: số kết nối active, idle, pending và thời gian chờ lấy connection nếu thư viện pool cung cấp.

Một số instrumentation hoặc thư viện pool có thể xuất metrics riêng; khả năng và tên metric phụ thuộc agent/starter, Micrometer bridge và phiên bản thư viện. Không giả định chỉ bật JDBC span là đã có đủ connection pool metrics. Với HikariCP trong Spring Boot, có thể dùng Micrometer instrumentation hiện có và cấu hình bridge/export phù hợp để gửi metrics tới backend OpenTelemetry; cần tránh xuất cùng một metric qua hai pipeline.

Ví dụ ghi metric nghiệp vụ quanh repository call khi cần số liệu tổng hợp riêng:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import org.springframework.stereotype.Component;

@Component
public class DatabaseOperationMetrics {
    private static final AttributeKey<String> SYSTEM =
            AttributeKey.stringKey("db.system.name");
    private static final AttributeKey<String> OPERATION =
            AttributeKey.stringKey("db.operation.name");
    private static final AttributeKey<String> OUTCOME =
            AttributeKey.stringKey("app.db.outcome");

    private final LongCounter operations;
    private final DoubleHistogram duration;

    public DatabaseOperationMetrics(io.opentelemetry.api.metrics.Meter meter) {
        this.operations = meter.counterBuilder("app.db.operations")
                .setUnit("{operation}")
                .setDescription("Database operations performed by the application")
                .build();
        this.duration = meter.histogramBuilder("app.db.operation.duration")
                .setUnit("s")
                .setDescription("Duration of application database operations")
                .build();
    }

    public <T> T record(String operation, java.util.function.Supplier<T> action) {
        long started = System.nanoTime();
        String outcome = "success";
        try {
            return action.get();
        } catch (RuntimeException exception) {
            outcome = "error";
            throw exception;
        } finally {
            Attributes attributes = Attributes.of(
                    SYSTEM, "postgresql",
                    OPERATION, operation,
                    OUTCOME, outcome);
            operations.add(1, attributes);
            duration.record((System.nanoTime() - started) / 1_000_000_000.0,
                    attributes);
        }
    }
}
```

Ví dụ minh họa một metric tùy chỉnh cho lớp nghiệp vụ; nếu instrumentation đã xuất metric tương đương thì không tạo metric trùng. `app.db.outcome` là thuộc tính riêng của ứng dụng, còn `db.system.name` và `db.operation.name` cần dùng đúng theo Semantic Conventions của phiên bản đang triển khai. Nếu hệ thống có nhiều database, lấy giá trị system từ cấu hình đã chuẩn hóa thay vì chuỗi đầu vào tùy ý.

## Cache spans: hit, miss và thao tác từ xa

Cache có thể là cache trong bộ nhớ hoặc cache từ xa như Redis. Với cache từ xa, một lệnh GET/SET là lời gọi tới dependency khác và thường phù hợp với span `CLIENT` nếu không có instrumentation tự động. Với cache cục bộ, thao tác thường là công việc nội bộ và không nhất thiết cần span cho từng lần đọc nếu chi phí rất thấp; metrics tổng hợp có thể đủ.

Một trace có thể biểu diễn luồng cache như sau:

```text
SERVER: GET /products/{id}
└── INTERNAL: product.load
    ├── CLIENT: Redis GET
    └── CLIENT: PostgreSQL SELECT   (chỉ khi cache miss)
```

Khi cache hit, ứng dụng trả dữ liệu mà không truy vấn database. Khi miss, database span xuất hiện tiếp theo. Nhờ vậy, trace giúp phân biệt request chậm do Redis, do DB hay do logic xử lý sau khi lấy dữ liệu.

## Instrument Redis cache khi chưa có auto instrumentation

Nếu Redis client/version đang dùng chưa được auto instrument hoặc cần thêm ngữ nghĩa riêng, có thể bọc thao tác tại adapter của cache. Ví dụ sau dùng `StringRedisTemplate` và tạo span cho thao tác GET:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.context.Scope;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

@Component
public class RedisCacheAccess {
    private static final AttributeKey<String> SYSTEM =
            AttributeKey.stringKey("app.cache.system");
    private static final AttributeKey<String> OPERATION =
            AttributeKey.stringKey("app.cache.operation");
    private static final AttributeKey<String> RESULT =
            AttributeKey.stringKey("app.cache.result");

    private final StringRedisTemplate redis;
    private final Tracer tracer;
    private final LongCounter operations;
    private final DoubleHistogram duration;

    public RedisCacheAccess(StringRedisTemplate redis,
                            Tracer tracer,
                            io.opentelemetry.api.metrics.Meter meter) {
        this.redis = redis;
        this.tracer = tracer;
        this.operations = meter.counterBuilder("app.cache.operations")
                .setUnit("{operation}")
                .setDescription("Cache operations by outcome")
                .build();
        this.duration = meter.histogramBuilder("app.cache.operation.duration")
                .setUnit("s")
                .setDescription("Duration of cache operations")
                .build();
    }

    public String get(String key) {
        Span span = tracer.spanBuilder("cache.get")
                .setSpanKind(SpanKind.CLIENT)
                .startSpan();
        long started = System.nanoTime();
        String result = "error";

        try (Scope scope = span.makeCurrent()) {
            String value = redis.opsForValue().get(key);
            result = value == null ? "miss" : "hit";
            span.setAttribute("app.cache.result", result);
            return value;
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            Attributes attributes = Attributes.of(
                    SYSTEM, "redis",
                    OPERATION, "get",
                    RESULT, result);
            operations.add(1, attributes);
            duration.record((System.nanoTime() - started) / 1_000_000_000.0,
                    attributes);
            span.end();
        }
    }
}
```

Ví dụ tạo một span `CLIENT` và hai metrics cho mỗi lần GET. `result` có ba giá trị hữu hạn `hit`, `miss`, `error`, giúp phân tích outcome mà không tạo cardinality không giới hạn. `key` không được ghi vào span hoặc metric vì cache key có thể chứa dữ liệu nhạy cảm và mỗi request có thể dùng một giá trị khác nhau.

Trong dự án thật, nếu Java Agent đã tạo Redis client span cho cùng lệnh GET, không giữ thêm span thủ công `cache.get` bao quanh cùng một thao tác kỹ thuật. Khi đó có thể giữ metrics nghiệp vụ nếu cần, hoặc tạo span `product.cache-lookup` ở tầng nghiệp vụ với mục đích khác rõ ràng. Chọn một nguồn sở hữu span cho mỗi ranh giới để tránh duplicate.

## Đặt tên và attributes cho cache

Không phải mọi cache library đều có cùng mức hỗ trợ Semantic Conventions. Hãy dùng convention chuẩn nếu instrumentation của phiên bản hiện tại cung cấp; nếu chưa có, đặt namespace riêng của ứng dụng và ghi rõ ý nghĩa.

Ví dụ attributes riêng có miền giá trị hữu hạn:

| Attribute | Ví dụ | Lưu ý |
| --- | --- | --- |
| `app.cache.system` | `redis`, `caffeine` | Tên implementation đã chuẩn hóa. |
| `app.cache.operation` | `get`, `put`, `evict` | Tên thao tác hữu hạn. |
| `app.cache.result` | `hit`, `miss`, `error` | Kết quả của thao tác. |
| `app.cache.region` | `product`, `session`, `catalog` | Tên vùng cache cấu hình sẵn. |

Tránh các thuộc tính như `cache.key`, `user.id`, `session.id` hoặc raw URL trong metrics. Với span, cũng chỉ ghi key hoặc dữ liệu nghiệp vụ nếu có mục đích điều tra rõ ràng và chính sách bảo mật cho phép; thường nên tránh hoàn toàn.

## Cache hit ratio và cách tính

Có thể tính hit ratio từ counter có cùng tập chiều phân loại:

\[
\text{hit ratio} = \frac{\text{cache hits}}{\text{cache hits} + \text{cache misses}}
\]

Chỉ tính hit và miss cho những thao tác đọc có thể phân loại rõ ràng. Không đưa lỗi kết nối vào mẫu số hit/miss như một miss; lỗi cần được theo dõi riêng. Nếu gộp `error` vào miss, hit ratio có thể giảm giả tạo và làm nhóm khó phân biệt cache không có dữ liệu với cache không truy cập được.

Nên theo dõi đồng thời:

- `app.cache.operations` theo operation và result.
- `app.cache.operation.duration` để xem p50/p95/p99 latency.
- Tỷ lệ hit/miss theo cache region có miền giá trị hữu hạn.
- Lỗi kết nối, timeout và retry.
- Eviction hoặc kích thước cache nếu client cung cấp số đo đáng tin cậy.

Hit ratio cao không luôn có nghĩa cache hoạt động tốt: cache vẫn có thể có latency cao hoặc lỗi tăng. Ngược lại, miss ratio cao có thể là hành vi bình thường khi workload có nhiều dữ liệu mới. Cần đọc hit ratio cùng latency, lỗi và đặc điểm truy cập nghiệp vụ.

## Kết hợp traces, metrics và connection pool

Traces cho thấy một lần gọi DB/cache cụ thể và vị trí của nó trong request. Metrics cho biết vấn đề xảy ra thường xuyên tới mức nào. Connection pool metrics bổ sung tình trạng tài nguyên trước khi request tới DB.

Ví dụ khi p95 request tăng:

1. Dùng metric `db` hoặc `cache` duration để xác định nhóm dependency nào tăng độ trễ.
2. Mở trace đại diện để xem span nào chiếm thời gian và có retry/exception không.
3. Kiểm tra pool active/idle/pending để xác định ứng dụng đang chờ connection hay đang chờ DB xử lý query.
4. So sánh cache hit ratio để biết miss tăng có làm DB chịu tải lớn hơn không.
5. Dùng logs có trace context để đọc chi tiết lỗi tương ứng.

Nếu có Micrometer metrics từ HikariCP hoặc cache client, xác minh chúng chỉ được export qua một pipeline. Cấu hình nhiều registry/bridge có thể khiến cùng một số đo xuất hiện trùng tên hoặc khác đơn vị. Kiểm tra unit, Resource và metric temporality trước khi tạo dashboard.

## Cardinality và dữ liệu nhạy cảm

Metrics nên dùng thuộc tính có miền giá trị nhỏ và ổn định. Các thuộc tính nguy hiểm gồm:

- Database query text hoặc SQL có literal.
- Database connection string, username hoặc schema động không được kiểm soát.
- Cache key, user ID, session ID, order ID.
- Request ID, trace ID hoặc URL chứa định danh.
- Exception message tự do.

Những giá trị này có thể làm tăng số time series, tăng chi phí lưu trữ và làm lộ dữ liệu. Dùng `db.operation.name`, nhóm lỗi, cache region và operation đã chuẩn hóa. Trace ID nên được dùng để liên kết traces/logs, không phải metric dimension.

Head sampling hoặc tail sampling của traces không thay thế metrics. Metrics tổng hợp vẫn cần được ghi ngay cả khi một trace bị sampling drop. Vì vậy, không đặt logic ghi counter/histogram bên trong điều kiện `span.isRecording()`.

## Cấu hình Collector để nhận traces và metrics

OpenTelemetry Collector cần có OTLP receiver và pipeline cho các tín hiệu mà ứng dụng xuất. Ví dụ cấu hình thử nghiệm:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch: {}

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

Debug exporter phù hợp với local/test để xác minh span database/cache và metric data point. Không dùng output chi tiết này trong production nếu attributes có thể chứa thông tin nhạy cảm. Trong môi trường thật, cấu hình exporter tới backend, TLS/xác thực, retry, queue và retention theo yêu cầu vận hành.

## Kiểm thử instrumentation database và cache

Một quy trình kiểm tra thực tế:

1. Khởi động ứng dụng với Java Agent hoặc Spring Boot integration và OTLP endpoint tới Collector thử nghiệm.
2. Gửi request khiến ứng dụng đọc dữ liệu qua cache.
3. Chạy lần đầu với cache miss để quan sát cache span/metric và DB span.
4. Chạy lại cùng dữ liệu để tạo cache hit; xác minh DB call không xuất hiện nếu cache hoạt động đúng.
5. Tạo tình huống Redis timeout hoặc DB query lỗi trong môi trường test; xác minh span status, exception và metric outcome.
6. Kiểm tra Resource, span parent-child, operation name, latency và thuộc tính đã chuẩn hóa.
7. Kiểm tra metric attributes không chứa key/ID/query nhạy cảm và số tổ hợp không tăng bất thường.
8. Xác minh chỉ có một span cho mỗi lời gọi kỹ thuật; nếu có span thủ công, kiểm tra nó bổ sung ngữ nghĩa khác với auto instrumentation.

Nếu không thấy database span, kiểm tra JDBC driver và phiên bản agent có được hỗ trợ, thao tác có thực sự đi qua JDBC và instrumentation có bị disable không. Nếu không thấy cache span, kiểm tra cache client/version, auto instrumentation tương ứng hoặc wrapper thủ công đã được gọi. Nếu có span nhưng không có metrics, kiểm tra meter/provider, reader/exporter và Collector metrics pipeline.

## Lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Tạo span JDBC thủ công trùng với Java Agent | Trace có hai span cho cùng một query. | Dùng span tự động hoặc manual instrumentation có ranh giới nghiệp vụ riêng. |
| Instrument mọi cache key thành attribute | Cardinality tăng và có thể lộ dữ liệu. | Chỉ ghi cache region/operation/result đã chuẩn hóa. |
| Xem cache miss như lỗi | Tỷ lệ lỗi tăng sai và khó phân tích cache. | Phân biệt `miss` với `error`. |
| Chỉ dùng hit ratio | Bỏ qua latency, timeout và lỗi kết nối. | Theo dõi hit/miss cùng histogram và error counter. |
| Ghi SQL/bind parameter nguyên văn | Rủi ro dữ liệu nhạy cảm và cardinality. | Chuẩn hóa query, giới hạn capture và tuân thủ chính sách. |
| Chỉ bật traces rồi kỳ vọng có connection pool metrics | Thiếu dữ liệu về pool saturation. | Cấu hình instrumentation/bridge cho pool riêng. |
| Ghi metric chỉ khi span recording | Metrics mất theo sampling. | Ghi metrics độc lập với quyết định sampling. |

## Nguyên tắc triển khai cho Java/Spring Boot

- Dùng Java Agent hoặc instrumentation thư viện được hỗ trợ cho JDBC và cache client trước khi viết span thủ công.
- Kiểm tra đúng phiên bản driver/client và release agent đang triển khai.
- Dùng `CLIENT` span cho lời gọi database/cache từ xa; thao tác cache cục bộ có thể chỉ cần metric hoặc span `INTERNAL` khi có ý nghĩa.
- Dùng Semantic Conventions cho database attributes khi phiên bản instrumentation hỗ trợ; đặt namespace riêng cho cache khi chưa có convention phù hợp.
- Ghi counter và histogram cho operation count, latency, error và hit/miss.
- Dùng attributes hữu hạn; không ghi query text, cache key hoặc ID riêng vào metric dimensions.
- Theo dõi connection pool riêng với DB client span.
- Tránh duplicate instrumentation giữa Java Agent, starter và mã thủ công.
- Kiểm tra traces và metrics tại Collector/backend bằng kịch bản cache hit, miss và dependency error.

Quan sát database và cache hiệu quả cần cả góc nhìn từng thao tác lẫn xu hướng tổng thể. Auto instrumentation giúp tạo client span cho các thư viện được hỗ trợ; metrics bổ sung số lượng, latency, error và hit/miss; instrumentation thủ công chỉ nên được thêm khi nó cung cấp ngữ nghĩa chưa có. Với Java/Spring Boot, hãy chuẩn hóa attributes, bảo vệ dữ liệu truy vấn/cache và kiểm tra trace cùng metric ở Collector để xác định đúng dependency gây chậm hoặc lỗi.
