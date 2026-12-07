# Xử lý luồng chặn trong ứng dụng Servlet hoặc Reactive

> **Chương: Tích hợp Spring Boot.** Bài học thuộc module DATABASE_ENGINE_TIME_SERIES_INFLUXDB, giúp người học tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài này hướng dẫn chọn cách gọi InfluxDB Java client trong Spring Boot khi ứng dụng dùng Spring MVC trên Servlet stack hoặc Spring WebFlux trên Reactive stack. Trọng tâm là nhận diện lời gọi blocking, giữ event-loop không bị chặn, chuyển API đồng bộ sang scheduler có giới hạn khi cần, hoặc dùng Reactive Streams client để truyền dữ liệu theo nhu cầu của subscriber.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt mô hình luồng của Spring MVC/Servlet và Spring WebFlux.
2. Nhận diện các API InfluxDB Java client chặn luồng gọi và các API trả kết quả bất đồng bộ.
3. Tích hợp InfluxDB client thành Spring-managed bean với vòng đời đóng/mở rõ ràng.
4. Dùng QueryApi và WriteApiBlocking trong ứng dụng Servlet.
5. Dùng Callable hoặc WebAsyncTask để chuyển công việc blocking sang AsyncTaskExecutor trong Spring MVC.
6. Bọc lời gọi blocking bằng Mono.fromCallable hoặc Mono.fromRunnable và Schedulers.boundedElastic trong WebFlux.
7. Dùng influxdb-client-reactive để chuyển Publisher thành Flux/Mono và giữ backpressure.
8. Tránh các lỗi thường gặp như gọi block() trên event-loop, Mono.just() đánh giá eager hoặc subscribe() bên trong service.
9. Đặt timeout, giới hạn concurrency và queue để bảo vệ ứng dụng khi InfluxDB chậm.
10. Kiểm thử đường đi dữ liệu, cancellation, lỗi và áp lực tải ở cả hai mô hình.

## 2. Chọn đúng mô hình thực thi

Spring MVC và Spring WebFlux đều có thể phục vụ HTTP API trong Spring Boot, nhưng cách sử dụng thread khác nhau.

| Đặc điểm | Spring MVC / Servlet | Spring WebFlux |
|---|---|---|
| Mô hình xử lý | Imperative, request thường gắn với một worker thread | Reactive, event-loop và callback |
| Giả định về I/O | Có thể chặn thread hiện tại | Không chặn event-loop |
| Tài nguyên khi chờ mạng | Worker thread vẫn bị chiếm dụng | Event-loop có thể xử lý request khác |
| Kiểu trả về phổ biến | DTO, List, ResponseEntity | Mono, Flux |
| Thư viện blocking | Dùng trực tiếp được nếu giới hạn tải | Phải offload sang scheduler riêng |
| Thư viện Reactive Streams | Có thể tích hợp | Phù hợp tự nhiên |

Spring MVC giả định ứng dụng có thể chặn request thread khi gọi dịch vụ từ xa. Servlet container dùng thread pool lớn hơn để hấp thụ các thao tác chờ I/O. Spring WebFlux giả định request processing không chặn; event-loop thường có số thread nhỏ, gần với số CPU core. Nếu một request WebFlux gọi InfluxDB đồng bộ và chờ mạng ngay trên event-loop, các request khác dùng chung event-loop có thể bị chậm theo.

**Điểm quan trọng:** WebFlux chạy trên Tomcat hoặc Jetty vẫn là WebFlux. Việc server bên dưới là Servlet container không biến code WebFlux thành Spring MVC. Cần phân biệt programming model của ứng dụng với loại server runtime.

### 2.1. Không đồng nhất Servlet container với Spring MVC

Spring Boot có thể chạy Spring WebFlux trên Netty, Tomcat hoặc Jetty. Khi dùng WebFlux, hợp đồng xử lý vẫn là non-blocking. Không đưa Servlet Filter hoặc thao tác Servlet API blocking vào WebFlux pipeline nếu không có lý do và adapter được hỗ trợ.

Nếu hệ thống đang dùng JDBC, JPA hoặc nhiều thư viện blocking khác, Spring MVC thường là lựa chọn tự nhiên hơn. Có thể kết hợp WebClient hoặc các publisher reactive bên trong MVC mà không cần chuyển toàn bộ ứng dụng sang WebFlux.

### 2.2. Sơ đồ lựa chọn

```mermaid
flowchart TD
    A["Spring Boot nhận request"] --> B{"Ứng dụng dùng mô hình nào?"}
    B -->|Spring MVC / Servlet| C{"API InfluxDB có blocking?"}
    C -->|Có| D["Gọi trong request worker hoặc Callable/WebAsyncTask"]
    C -->|Không| E["Trả Publisher / reactive type nếu phù hợp"]
    B -->|Spring WebFlux| F{"Có reactive InfluxDB client?"}
    F -->|Có| G["Flux.from(Publisher) / Mono"]
    F -->|Không| H["Mono.fromCallable hoặc fromRunnable"]
    H --> I["subscribeOn(boundedElastic)"]
    G --> J["Giữ backpressure và cancellation"]
    I --> K["Worker riêng, có giới hạn"]
```

## 3. API InfluxDB Java nào chặn luồng?

Với InfluxDB 2.x Java client, các API có tên gần nhau nhưng semantics khác nhau.

| API | Kiểu | Hành vi |
|---|---|---|
| QueryApi.query(query) | Đồng bộ | Chờ query hoàn tất và trả List |
| QueryApi.query(query, onNext, onError, onComplete) | Callback bất đồng bộ | Stream record tới callback |
| WriteApiBlocking.writePoint/writePoints | Đồng bộ | Chờ HTTP write hoàn tất, ném exception nếu lỗi |
| WriteApi.writePoint/writePoints | Bất đồng bộ | Đưa point vào background pipeline; kết quả báo qua event |
| QueryReactiveApi.query | Reactive Publisher | Stream kết quả theo Reactive Streams |
| WriteReactiveApi.writeMeasurements/writePoints | Reactive Publisher | Ghi theo publisher và trả kết quả qua publisher |

### 3.1. QueryApi đồng bộ có thể đọc toàn bộ kết quả vào List

Ví dụ:

```java
QueryApi queryApi = influxDBClient.getQueryApi();

List<Temperature> rows =
    queryApi.query(fluxQuery, Temperature.class);
```

Lời gọi trên chặn thread hiện tại cho tới khi query và mapping hoàn tất. Nó phù hợp với ứng dụng MVC hoặc tác vụ nền blocking. Không gọi trực tiếp trên WebFlux event-loop.

API trả List cũng cần thận trọng với query lớn vì toàn bộ kết quả được materialize trong bộ nhớ. Với dữ liệu nhiều điểm, dùng callback streaming hoặc reactive client để xử lý từng record.

### 3.2. WriteApiBlocking chặn tới khi write hoàn tất

```java
WriteApiBlocking writeApi = influxDBClient.getWriteApiBlocking();

writeApi.writePoint(point);
```

WriteApiBlocking ghi trực tiếp, không gom batch nền, không áp dụng jitter và backpressure của WriteApi. Thread gọi sẽ chờ operation hoàn tất và có thể nhận InfluxException.

Đây là lựa chọn rõ ràng khi nghiệp vụ cần biết write đã thành công hay thất bại ngay trong luồng xử lý. Với telemetry liên tục, WriteApi hoặc reactive write API thường phù hợp hơn.

### 3.3. WriteApi bất đồng bộ không đồng nghĩa Publisher

```java
WriteApi writeApi = influxDBClient.makeWriteApi();

writeApi.writePoint(point);
```

Lời gọi trên đưa point vào background write pipeline và thường trả về nhanh. Điều đó không có nghĩa InfluxDB đã xác nhận dữ liệu. Kết quả được theo dõi qua WriteSuccessEvent, WriteRetriableErrorEvent, WriteErrorEvent và BackpressureEvent.

Không viết:

```java
return Mono.fromRunnable(() -> writeApi.writePoint(point));
```

rồi coi Mono hoàn tất là bằng chứng server đã ghi xong. Mono chỉ bao quanh lời gọi enqueue; HTTP request và retry của WriteApi diễn ra sau đó. Nếu cần publisher hoàn tất theo kết quả ghi, dùng reactive client hoặc một cơ chế xác nhận riêng.

## 4. Quản lý InfluxDB client trong Spring Boot

Tạo client một lần ở application context và tái sử dụng. Không tạo client, connection pool và background resources mới cho từng HTTP request.

### 4.1. Cấu hình properties

Ví dụ application.yml:

```yaml
app:
  influx:
    url: http://localhost:8086
    org: telemetry-team
    bucket: telemetry
```

Spring Boot bind biến môi trường APP_INFLUX_TOKEN vào app.influx.token. Hãy cấp biến này từ secret manager hoặc môi trường triển khai; không commit token thật vào source control.

### 4.2. Binding cấu hình có kiểu dữ liệu

```java
@ConfigurationProperties(prefix = "app.influx")
public record InfluxProperties(
    String url,
    String token,
    String org,
    String bucket
) {}
```

Bật configuration properties scanning trong ứng dụng Spring Boot hoặc đăng ký class này bằng @EnableConfigurationProperties.

### 4.3. Bean cho client blocking của Java client 2.x

Dependency:

```xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
```

Ví dụ cấu hình:

```java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxBlockingConfiguration {

    @Bean(destroyMethod = "close")
    InfluxDBClient influxDBClient(InfluxProperties properties) {
        return InfluxDBClientFactory.create(
            properties.url(),
            properties.token().toCharArray(),
            properties.org(),
            properties.bucket()
        );
    }

    @Bean
    QueryApi influxQueryApi(InfluxDBClient client) {
        return client.getQueryApi();
    }

    @Bean
    WriteApiBlocking influxWriteApiBlocking(InfluxDBClient client) {
        return client.getWriteApiBlocking();
    }
}
```

Spring quản lý client bean và gọi close khi application context shutdown. QueryApi và WriteApiBlocking lấy từ cùng client; không cần đóng riêng từng API object. Không gọi close trong mỗi service method.

### 4.4. Cấu hình reactive client

Với WebFlux, có thể dùng artifact reactive riêng:

```xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-reactive</artifactId>
    <version>8.0.0</version>
</dependency>
```

Reactive client cung cấp QueryReactiveApi và WriteReactiveApi. Các API trả Reactive Streams Publisher để Reactor có thể tiêu thụ qua Flux.from hoặc Mono.from.

```java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxReactiveConfiguration {

    @Bean(destroyMethod = "close")
    InfluxDBClientReactive influxDBClientReactive(
            InfluxProperties properties) {

        return InfluxDBClientReactiveFactory.create(
            properties.url(),
            properties.token().toCharArray(),
            properties.org(),
            properties.bucket()
        );
    }
}
```

Dùng một client bean cho application lifecycle. Không đóng client ngay sau khi tạo Publisher, vì Publisher là cold: request tới InfluxDB chỉ bắt đầu khi có subscriber. Nếu client đã bị đóng trước khi subscription diễn ra, pipeline sẽ thất bại.

### 4.5. Không trộn hai loại client tùy tiện

Một ứng dụng có thể có cả blocking và reactive client, nhưng nên xác định rõ use case và quản lý từng client bean. Nếu một ứng dụng chỉ dùng WebFlux và reactive client, không cần tạo thêm blocking client chỉ để dùng trong một controller.

Nếu ứng dụng MVC hiện có dùng QueryApi/WriteApiBlocking ổn định, không cần chuyển toàn bộ sang reactive chỉ vì controller có thể trả Mono. Chọn theo mô hình tải và lợi ích thực tế.

## 5. Spring MVC: gọi API blocking trực tiếp

Trong Spring MVC, controller và service thường chạy trên Servlet request worker. Gọi InfluxDB blocking API trực tiếp là hợp lệ về mô hình thực thi.

Ví dụ service:

```java
@Service
public class TemperatureQueryService {

    private final QueryApi queryApi;

    public TemperatureQueryService(QueryApi queryApi) {
        this.queryApi = queryApi;
    }

    public List<TemperatureRow> findRecent() {
        String flux = """
            from(bucket: "telemetry")
                |> range(start: -1h)
                |> filter(fn: (r) =>
                    r._measurement == "temperature"
                )
            """;

        return queryApi.query(flux, TemperatureRow.class);
    }
}
```

Controller:

```java
@RestController
@RequestMapping("/temperatures")
public class TemperatureController {

    private final TemperatureQueryService service;

    public TemperatureController(TemperatureQueryService service) {
        this.service = service;
    }

    @GetMapping("/recent")
    public List<TemperatureRow> recent() {
        return service.findRecent();
    }
}
```

Khi InfluxDB mất 300 ms để trả kết quả, request worker đang xử lý endpoint sẽ chờ khoảng thời gian đó. Đây là hành vi bình thường của MVC, nhưng số request đồng thời có thể bị giới hạn bởi kích thước Servlet thread pool.

### 5.1. Khi nào nên gọi trực tiếp?

Gọi trực tiếp phù hợp khi:

- Query có time range giới hạn.
- Kết quả nhỏ hoặc vừa.
- Tần suất request nằm trong khả năng của Servlet worker pool.
- Timeout của client và server được cấu hình phù hợp.
- Ứng dụng chấp nhận request thread chờ I/O.

Không nên dùng query trả hàng triệu row trong một request HTTP đồng bộ. Hãy giới hạn time range, aggregate phía InfluxDB, phân trang theo thời gian hoặc stream dữ liệu.

### 5.2. Bảo vệ Servlet worker pool

Nếu mọi request đều chờ InfluxDB trong thời gian dài, worker thread có thể bị chiếm hết. Khi đó request mới xếp hàng hoặc timeout trước khi đến controller.

Cần:

- Đặt timeout hợp lý cho kết nối và request tới InfluxDB.
- Giới hạn số query đồng thời ở tầng ứng dụng.
- Kiểm tra time range và kích thước kết quả.
- Đặt timeout cho request HTTP.
- Theo dõi active threads, request queue, p95/p99 latency và lỗi timeout.
- Tránh retry đồng bộ quá nhiều lần trong một request.

Retry nhiều lần ngay trên request thread có thể nhân thời gian chờ và làm thread pool cạn nhanh hơn.

## 6. Spring MVC: offload blocking call bằng Callable hoặc WebAsyncTask

Nếu query blocking mất thời gian và muốn giải phóng Servlet request thread sớm, Spring MVC có thể nhận Callable hoặc WebAsyncTask. Spring chuyển Callable sang AsyncTaskExecutor, trong khi request thread ban đầu được giải phóng và response vẫn mở.

### 6.1. Callable

```java
@GetMapping("/recent-async")
public Callable<List<TemperatureRow>> recentAsync() {
    return service::findRecent;
}
```

Cách này không biến QueryApi thành non-blocking. Một thread trong AsyncTaskExecutor vẫn bị chặn trong lúc chờ InfluxDB. Lợi ích là thread ban đầu của Servlet container được giải phóng, và ứng dụng có thể quản lý riêng capacity của công việc blocking.

### 6.2. Cấu hình executor có giới hạn

Không dùng executor không giới hạn cho query blocking. Ví dụ cấu hình một pool chuyên dụng:

```java
@Configuration(proxyBeanMethods = false)
public class InfluxMvcExecutorConfiguration {

    @Bean("influxMvcExecutor")
    public ThreadPoolTaskExecutor influxMvcExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("influx-mvc-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(10);
        return executor;
    }
}
```

Cấu hình MVC async riêng:

```java
@Configuration(proxyBeanMethods = false)
public class MvcAsyncConfiguration implements WebMvcConfigurer {

    private final AsyncTaskExecutor influxMvcExecutor;

    public MvcAsyncConfiguration(
            @Qualifier("influxMvcExecutor")
            AsyncTaskExecutor influxMvcExecutor) {
        this.influxMvcExecutor = influxMvcExecutor;
    }

    @Override
    public void configureAsyncSupport(
            AsyncSupportConfigurer configurer) {
        configurer.setTaskExecutor(influxMvcExecutor);
        configurer.setDefaultTimeout(5000);
    }
}
```

Đây là ví dụ minh họa. Các giá trị core/max/queue phải dựa trên latency InfluxDB, số request đồng thời và ngân sách thread của JVM. Queue hữu hạn giúp ứng dụng từ chối hoặc backpressure công việc khi quá tải thay vì tích lũy task vô hạn.

### 6.3. WebAsyncTask để đặt timeout riêng

Ví dụ controller độc lập inject executor đã cấu hình:

```java
@RestController
public class AsyncTemperatureController {

    private final TemperatureQueryService service;
    private final AsyncTaskExecutor influxMvcExecutor;

    public AsyncTemperatureController(
            TemperatureQueryService service,
            @Qualifier("influxMvcExecutor")
            AsyncTaskExecutor influxMvcExecutor) {
        this.service = service;
        this.influxMvcExecutor = influxMvcExecutor;
    }

    @GetMapping("/temperatures/recent-task")
    public WebAsyncTask<List<TemperatureRow>> recentTask() {
        return new WebAsyncTask<>(
            5000L,
            influxMvcExecutor,
            service::findRecent
        );
    }
}
```

WebAsyncTask cho phép đặt timeout và executor riêng cho một endpoint. Timeout của request không tự bảo đảm HTTP call bên dưới đã dừng ngay; cần cấu hình timeout ở HTTP transport/client và xử lý cancellation phù hợp.

### 6.4. Async MVC vẫn có blocking worker

Phân biệt:

- Servlet request thread: được giải phóng khi MVC bắt đầu async processing.
- AsyncTaskExecutor worker: thực hiện QueryApi và bị chặn trong lúc đợi.
- InfluxDB server: thực thi query và trả kết quả.
- Servlet container: dispatch lại để hoàn tất response.

Không gọi đây là non-blocking I/O. Đây là offload blocking I/O sang một pool khác có giới hạn.

## 7. Spring WebFlux: không gọi blocking API trực tiếp trên event-loop

Một anti-pattern phổ biến:

```java
@GetMapping("/recent")
public Mono<List<TemperatureRow>> recent() {
    List<TemperatureRow> rows = service.findRecent();
    return Mono.just(rows);
}
```

Lời gọi service.findRecent() được thực hiện ngay khi controller method chạy. Nếu method chạy trên event-loop, event-loop bị chặn trước khi Mono được trả về.

Một biến thể cũng sai:

```java
@GetMapping("/recent")
public Mono<List<TemperatureRow>> recent() {
    return Mono.fromCallable(service::findRecent);
}
```

fromCallable trì hoãn lời gọi tới thời điểm subscription, nhưng nếu không chuyển scheduler thì callable vẫn có thể chạy trên thread thực hiện subscription, thường là WebFlux event-loop.

### 7.1. Cách bọc đúng bằng boundedElastic

```java
@GetMapping("/recent")
public Mono<List<TemperatureRow>> recent() {
    return Mono.fromCallable(service::findRecent)
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(Duration.ofSeconds(5));
}
```

Giải thích:

- fromCallable tạo nguồn Mono thực hiện lời gọi đồng bộ khi có subscription.
- subscribeOn chuyển subscription và lời gọi nguồn sang boundedElastic.
- boundedElastic dùng worker dành cho tác vụ I/O blocking và có giới hạn tài nguyên.
- timeout giới hạn thời gian chờ ở tầng reactive pipeline.

subscribeOn nên đặt ngay sau nguồn blocking. publishOn có vai trò chuyển scheduler cho các toán tử downstream; không thay thế đúng vị trí subscribeOn để di chuyển lời gọi blocking tại nguồn.

### 7.2. Ghi dữ liệu blocking

```java
public Mono<Void> writeBlocking(Point point) {
    return Mono.fromRunnable(
            () -> writeApiBlocking.writePoint(point)
        )
        .subscribeOn(Schedulers.boundedElastic());
}
```

Nếu writePoint ném exception, lỗi sẽ đi vào error signal của Mono. Controller có thể trả Mono<Void> và để WebFlux xử lý completion/error.

Không gọi writeApiBlocking.writePoint(point) trước khi tạo Mono. Nếu gọi trước, phần blocking vẫn chạy trên thread hiện tại.

### 7.3. Chuyển List blocking thành Flux

Nếu service trả List:

```java
public Flux<TemperatureRow> recentAsFlux() {
    return Mono.fromCallable(service::findRecent)
        .subscribeOn(Schedulers.boundedElastic())
        .flatMapMany(Flux::fromIterable);
}
```

Cách này không làm query trở thành streaming. QueryApi vẫn materialize toàn bộ List trước; sau khi query hoàn tất, Flux mới phát từng phần tử từ List. Chỉ dùng cho kết quả có kích thước được giới hạn.

Với kết quả lớn, dùng reactive query Publisher để tránh giữ toàn bộ dữ liệu trong RAM.

## 8. Dùng Reactive Streams client trực tiếp trong WebFlux

InfluxDB 2.x cung cấp module influxdb-client-reactive. Module này trả Publisher theo Reactive Streams, hỗ trợ stream query và write, đồng thời có backpressure ở ranh giới publisher/subscriber.

### 8.1. Query bằng QueryReactiveApi

Service:

```java
@Service
public class ReactiveTemperatureService {

    private final InfluxDBClientReactive client;

    public ReactiveTemperatureService(InfluxDBClientReactive client) {
        this.client = client;
    }

    public Flux<FluxRecord> recent() {
        String flux = """
            from(bucket: "telemetry")
                |> range(start: -1h)
                |> filter(fn: (r) =>
                    r._measurement == "temperature"
                )
            """;

        Publisher<FluxRecord> publisher =
            client.getQueryReactiveApi().query(flux);

        return Flux.from(publisher);
    }
}
```

QueryReactiveApi trả Publisher<FluxRecord>. Flux.from chuyển Publisher đó thành Reactor Flux mà không cần tự viết thread bridge.

Controller:

```java
@RestController
@RequestMapping("/reactive/temperatures")
public class ReactiveTemperatureController {

    private final ReactiveTemperatureService service;

    public ReactiveTemperatureController(
            ReactiveTemperatureService service) {
        this.service = service;
    }

    @GetMapping("/recent")
    public Flux<TemperatureDto> recent() {
        return service.recent()
            .map(record -> new TemperatureDto(
                record.getTime(),
                String.valueOf(record.getValueByKey("_value")),
                String.valueOf(record.getValueByKey("device_id"))
            ));
    }
}
```

Ví dụ DTO:

```java
public record TemperatureDto(
    Instant time,
    String value,
    String deviceId
) {}
```

Trong code thực tế, kiểm tra null và kiểu của giá trị tag/field trước khi map. FluxRecord có thể chứa field không tồn tại trong mọi row nếu schema nguồn không đồng nhất.

### 8.2. Reactive Publisher là cold

Publisher của reactive client là cold. Chưa có subscription thì chưa gửi query tới InfluxDB.

Điều này phù hợp với WebFlux vì framework subscribe khi xử lý response. Không gọi subscribe() thủ công trong service:

```java
// Không nên: tự tạo subscription tách khỏi lifecycle HTTP.
service.recent().subscribe();
return Mono.just("accepted");
```

Thay vào đó, trả Publisher cho controller:

```java
@GetMapping("/recent")
public Flux<TemperatureDto> recent() {
    return service.recent().map(this::toDto);
}
```

Khi client HTTP ngắt kết nối, cancellation có thể được truyền ngược qua reactive chain tới publisher nguồn. Hãy giữ query có giới hạn thời gian và theo dõi tài nguyên server cho các request dài.

### 8.3. Ghi dữ liệu bằng WriteReactiveApi

Reactive client có WriteReactiveApi để ghi Line Protocol, Point hoặc POJO.

Ví dụ POJO:

```java
@Measurement(name = "temperature")
public class TemperatureMeasurement {

    @Column(tag = true)
    public String deviceId;

    @Column
    public Double value;

    @Column(timestamp = true)
    public Instant time;
}
```

Service ghi một measurement:

```java
@Service
public class ReactiveTemperatureWriter {

    private final InfluxDBClientReactive client;

    public ReactiveTemperatureWriter(InfluxDBClientReactive client) {
        this.client = client;
    }

    public Mono<Void> write(TemperatureMeasurement measurement) {
        Publisher<WriteReactiveApi.Success> result =
            client.getWriteReactiveApi().writeMeasurements(
                WritePrecision.NS,
                Mono.just(measurement)
            );

        return Flux.from(result).then();
    }
}
```

Controller:

```java
@PostMapping
public Mono<Void> write(
        @RequestBody Mono<TemperatureMeasurement> body) {

    return body.flatMap(writer::write);
}
```

WriteReactiveApi trả Publisher<Success>. Flux.from(result).then() chỉ hoàn tất khi publisher ghi hoàn tất; lỗi được chuyển thành error signal. Đây là điểm khác với WriteApi bất đồng bộ kiểu void, nơi lời gọi enqueue có thể trả về trước khi HTTP write hoàn tất.

### 8.4. Batching trong reactive client

Reactive client có WriteOptionsReactive với các tham số batchSize, flushInterval, jitterInterval, retryInterval, maxRetries, maxRetryDelay và maxRetryTime. Giá trị mặc định phổ biến trong tài liệu client 8.0.0 gồm batchSize 1.000, flushInterval 1.000 ms, retryInterval 5.000 ms và maxRetries 5.

Backpressure được quyết định bởi upstream Publisher. Nếu producer là Flux phát dữ liệu liên tục, hãy thiết kế tốc độ phát và batch phù hợp; nếu upstream không thể giảm tốc, ứng dụng phải chọn buffer, drop hoặc fail theo yêu cầu nghiệp vụ.

Không nhầm batching của WriteReactiveApi với việc tự tạo List khổng lồ trong RAM rồi gửi một lần. Hãy để upstream phát theo demand và giới hạn buffer.

## 9. QueryApi callback bất đồng bộ: phương án trung gian

Nếu ứng dụng đã dùng Java client 2.x chuẩn nhưng chưa muốn thêm reactive artifact, QueryApi có các overload callback để stream FluxRecord bất đồng bộ:

```java
queryApi.query(
    fluxQuery,
    org,
    (cancellable, record) -> {
        // Nhận từng record.
    },
    error -> {
        // Xử lý lỗi query.
    },
    () -> {
        // Query hoàn tất.
    }
);
```

API này không chặn thread gọi theo kiểu query() trả List. Tuy nhiên, callback API không trực tiếp trả Reactor Publisher và việc điều phối demand/backpressure không tự nhiên như reactive client. Nếu cần tích hợp WebFlux xuyên suốt, ưu tiên QueryReactiveApi. Nếu tự bọc callback thành Flux.create, phải quản lý cancellation, lỗi, complete, buffer và race condition cẩn thận.

Đừng phát dữ liệu callback vào unbounded queue. Một query trả hàng triệu row có thể làm heap tăng nếu consumer chậm hơn producer.

## 10. MVC có thể trả reactive type không?

Spring MVC hỗ trợ một số reactive return types như Mono và Flux. Điều đó hữu ích khi controller gọi một dịch vụ reactive hoặc WebClient.

Tuy nhiên, Spring MVC vẫn có semantics Servlet. Việc ghi từng phần tử vào HTTP response có thể được thực hiện bằng thread riêng và blocking write; điều này không giống mô hình non-blocking response của WebFlux.

Nếu ứng dụng đã là MVC và dùng InfluxDB blocking client, giữ mô hình imperative thường đơn giản hơn. Chỉ trả reactive type khi nó giúp compose remote calls hoặc stream dữ liệu thực sự, không chỉ để đổi kiểu trả về.

## 11. Không dùng block() hoặc subscribe() bên trong WebFlux service

### 11.1. block() phá vỡ mô hình reactive

```java
public Mono<List<TemperatureDto>> recent() {
    List<TemperatureDto> rows =
        reactiveService.recent().collectList().block();

    return Mono.just(rows);
}
```

Đoạn code chờ publisher hoàn tất ngay trong thread hiện tại. Nếu thread đó là WebFlux event-loop, event-loop bị chặn. Trong môi trường Reactor, block() trên non-blocking thread có thể bị phát hiện và ném lỗi.

Hãy compose publisher bằng map, flatMap, collectList, zip hoặc các operator phù hợp thay vì block.

### 11.2. subscribe() bên trong service làm mất quyền điều khiển của caller

Khi service tự subscribe:

- Controller không còn kiểm soát completion của operation.
- Lỗi có thể không đi qua exception handling của request.
- HTTP response có thể hoàn tất trước khi write/query xong.
- Cancellation từ client không còn được liên kết rõ với operation.
- Test khó xác định thời điểm xử lý kết thúc.

Service nên trả Mono/Flux hoặc Publisher để controller/application layer quyết định subscription thông qua framework.

### 11.3. Không dùng parallel() để chữa blocking

Schedulers.parallel() dành cho tác vụ CPU-bound ngắn, không phải nơi chờ HTTP hoặc I/O blocking. Dùng parallel cho QueryApi đồng bộ có thể chiếm hết worker dành cho tính toán.

Với lời gọi blocking, dùng boundedElastic. Với API reactive, giữ publisher trên reactive chain và chỉ chuyển scheduler khi có đoạn CPU-bound cần xử lý riêng.

## 12. Timeout, cancellation và giới hạn tài nguyên

Một hệ thống tích hợp InfluxDB cần nhiều lớp timeout:

| Lớp | Mục đích |
|---|---|
| HTTP client connect timeout | Giới hạn thời gian thiết lập kết nối |
| HTTP client read/call timeout | Giới hạn thời gian chờ response |
| InfluxDB query time range | Giới hạn lượng dữ liệu server phải xử lý |
| Reactor timeout | Giới hạn thời gian pipeline được phép chờ |
| MVC async request timeout | Giới hạn thời gian request async mở |
| Application executor queue | Giới hạn số tác vụ blocking đang đợi |
| Server-side query/write limits | Bảo vệ InfluxDB trước truy vấn hoặc payload quá lớn |

### 12.1. Reactor timeout không thay thế transport timeout

Ví dụ:

```java
return Mono.fromCallable(service::findRecent)
    .subscribeOn(Schedulers.boundedElastic())
    .timeout(Duration.ofSeconds(3));
```

Nếu Mono timeout, subscriber nhận TimeoutException và upstream bị cancel. Nhưng một lời gọi blocking đã bắt đầu không nhất thiết bị ngắt ngay chỉ vì subscription bị cancel. Thread có thể tiếp tục chờ HTTP cho đến khi transport timeout hoặc call kết thúc.

Vì vậy, cấu hình timeout ở HTTP client và server vẫn cần thiết. Không tạo nhiều lần retry ở cả Reactor, Java client và tầng HTTP mà không có ngân sách tổng; các retry lồng nhau có thể làm request kéo dài hơn dự kiến.

### 12.2. Giới hạn concurrency

Với bridge blocking, boundedElastic có giới hạn worker nhưng không nên xem đó là giới hạn nghiệp vụ duy nhất. Có thể dùng semaphore hoặc bulkhead riêng để giới hạn số query tới InfluxDB.

Ví dụ khái niệm:

```java
return Mono.fromCallable(() -> {
        if (!querySemaphore.tryAcquire()) {
            throw new RejectedExecutionException(
                "InfluxDB query capacity is full"
            );
        }

        try {
            return service.findRecent();
        } finally {
            querySemaphore.release();
        }
    })
    .subscribeOn(Schedulers.boundedElastic());
```

Trong code production, cần bảo đảm semaphore được release khi exception hoặc cancellation và chọn số permit dựa trên capacity server. Với thao tác blocking không thể hủy ngay, permit chỉ nên được giải phóng khi lời gọi thực sự kết thúc.

### 12.3. Query có giới hạn

Không cho API công khai nhận time range tùy ý không giới hạn. Thiết kế endpoint có:

- Mốc start/stop hợp lệ.
- Giới hạn tối đa của time range.
- Giới hạn số series/tag combinations.
- Aggregation phía server khi có thể.
- Giới hạn row count hoặc stream response có kiểm soát.
- Timeout và rate limit.

Điều này vừa bảo vệ InfluxDB vừa tránh một request chiếm worker trong thời gian dài.

## 13. Lỗi và ánh xạ HTTP response

Trong MVC, exception từ QueryApi hoặc WriteApiBlocking được ném trực tiếp trong call stack. Trong WebFlux, exception của blocking bridge hoặc reactive publisher trở thành error signal.

Một cách xử lý ở service:

```java
public Mono<List<TemperatureRow>> recent() {
    return Mono.fromCallable(service::findRecent)
        .subscribeOn(Schedulers.boundedElastic())
        .onErrorMap(
            InfluxException.class,
            ex -> new InfluxUnavailableException(
                "Cannot query telemetry",
                ex
            )
        );
}
```

Với reactive client:

```java
public Flux<FluxRecord> recent() {
    return Flux.from(
        client.getQueryReactiveApi().query(FLUX_QUERY)
    ).onErrorMap(
        InfluxException.class,
        ex -> new InfluxUnavailableException(
            "Cannot query telemetry",
            ex
        )
    );
}
```

Dùng @RestControllerAdvice để ánh xạ lỗi domain sang HTTP status nhất quán:

| Lỗi | HTTP gợi ý | Ghi chú |
|---|---:|---|
| InfluxDB tạm thời không sẵn sàng | 503 | Có thể retry theo chính sách client |
| Query timeout | 504 | Xem lại time range và timeout |
| Request filter/time range không hợp lệ | 400 | Không retry |
| Token/service configuration sai | 500 hoặc 503 tùy lỗi nội bộ | Cần cảnh báo vận hành |
| Quá tải executor hoặc bulkhead | 429 hoặc 503 | Có thể kèm Retry-After |
| Client hủy request | Không nhất thiết ghi như lỗi server | Ghi nhận cancellation riêng |

Không trả nguyên văn token, URL nội bộ hoặc response body nhạy cảm của InfluxDB cho client HTTP. Log nên có correlation ID, query duration, bucket, loại lỗi và thông tin đã làm sạch.

## 14. Chọn mô hình theo use case

| Use case | Spring MVC | Spring WebFlux |
|---|---|---|
| API đọc vài trăm row, latency vừa phải | QueryApi.query() trực tiếp | Bọc bằng boundedElastic hoặc dùng reactive client |
| API đọc dữ liệu lớn | QueryApi callback streaming hoặc export job | QueryReactiveApi và Flux |
| Ghi một point cần biết kết quả ngay | WriteApiBlocking | Mono.fromRunnable + boundedElastic hoặc reactive write |
| Telemetry ghi liên tục | WriteApi với event listeners | WriteReactiveApi |
| Stream SSE/WebSocket từ InfluxDB | Có thể trả reactive type qua MVC async support | Flux tự nhiên hơn |
| Dự án có nhiều JDBC/JPA blocking | MVC thường phù hợp | Cần offload từng call, lợi ích reactive có thể giảm |
| Pipeline nhiều dịch vụ non-blocking | Có thể dùng WebClient/Publisher | WebFlux phù hợp |

Không chọn WebFlux chỉ vì API có chữ Mono hoặc Flux. Giá trị của WebFlux đến từ việc giữ toàn bộ đường đi I/O ở dạng non-blocking và có backpressure.

## 15. Java client 1.x và 3.x trong ứng dụng Spring

Bài này lấy Java client 2.x làm ví dụ vì có cả blocking API và reactive module được InfluxData công bố.

| Thế hệ | Client | Đặc điểm liên quan tới blocking |
|---|---|---|
| InfluxDB 1.x | influxdb-java | API đồng bộ và batch; có callback/background batching theo cấu hình |
| InfluxDB 2.x | influxdb-client-java | QueryApi đồng bộ/callback, WriteApiBlocking và WriteApi |
| InfluxDB 2.x Reactive | influxdb-client-reactive | Publisher cho query/write, phù hợp tích hợp Reactor |
| InfluxDB 3.x | influxdb3-java | Client riêng; không dùng nguyên API QueryApi/WriteReactiveApi 2.x |

Với Java client 3.x, nếu method đang dùng là synchronous hoặc trả Stream cần được tiêu thụ blocking, hãy xác minh semantics của đúng method/version. Trong WebFlux, bọc phần gọi và phần tiêu thụ blocking trong boundedElastic. Không giả định client 3.x có cùng reactive module với Java client 2.x.

Không trộn package/import của client 1.x, 2.x và 3.x trong cùng ví dụ. Chốt dependency version và đọc Javadoc tương ứng trước khi viết cấu hình Spring.

## 16. Micrometer và Actuator không thay thế data client

Spring Boot Actuator có thể xuất application metrics qua Micrometer Influx registry. Đây là đường telemetry phục vụ monitoring của ứng dụng.

Nó khác với InfluxDB Java client dùng để:

- Query dữ liệu nghiệp vụ.
- Ghi event hoặc sensor point.
- Thực hiện batch ingest tùy chỉnh.
- Kiểm soát write/query error và retry ở tầng ứng dụng.

Nếu chỉ cần xuất JVM metrics, HTTP request metrics hoặc application counters sang InfluxDB, hãy xem xét Micrometer registry và cấu hình Actuator. Nếu cần query dữ liệu cảm biến hoặc ghi point nghiệp vụ, dùng Java client phù hợp.

Không cấu hình hai đường xuất metrics cùng ghi một tập dữ liệu với measurement/tag naming không nhất quán; điều đó có thể tạo series trùng hoặc dashboard khó phân biệt nguồn.

## 17. Kiểm thử tích hợp và phát hiện blocking

### 17.1. Kiểm thử reactive service với StepVerifier

Ví dụ kiểm thử service trả Flux:

```java
StepVerifier.create(service.recent())
    .expectNextCount(2)
    .verifyComplete();
```

Dùng fixture hoặc InfluxDB test instance để xác nhận dữ liệu, mapping, error signal và cancellation. Không chỉ kiểm tra controller trả 200; cần kiểm tra publisher thực sự được subscribe và query được thực thi.

### 17.2. Kiểm thử bridge blocking

Kiểm tra blocking bridge chạy trên boundedElastic thay vì event-loop. Có thể log thread name trong callable ở môi trường test:

```java
Mono.fromCallable(() -> {
    log.info("Influx call thread={}",
        Thread.currentThread().getName());
    return service.findRecent();
})
.subscribeOn(Schedulers.boundedElastic());
```

Trong WebFlux, thread name thường chứa boundedElastic khi call được offload đúng. Không phụ thuộc cứng vào tên thread trong business logic; dùng nó như tín hiệu chẩn đoán.

BlockHound có thể giúp phát hiện một số blocking call chạy trên thread được đánh dấu non-blocking trong test. Đây là công cụ bổ sung, không thay thế kiểm tra load, timeout và executor capacity.

### 17.3. Kiểm thử khi InfluxDB chậm hoặc mất kết nối

Tạo các tình huống:

1. InfluxDB trả query bình thường.
2. InfluxDB không thể kết nối.
3. Query time range quá lớn.
4. HTTP request timeout.
5. Reactive client bị cancel giữa chừng.
6. Blocking bridge bị timeout trong lúc HTTP call vẫn đang chạy.
7. Executor queue đầy.
8. Token sai hoặc bucket không tồn tại.
9. Write bị từ chối do Line Protocol hoặc schema.
10. Spring context shutdown khi client còn request đang chạy.

Quan sát response HTTP, log, active threads, queue depth và thời gian giải phóng tài nguyên.

## 18. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| WebFlux phản hồi chậm đồng loạt | Blocking query chạy trên event-loop | Dùng reactive client hoặc boundedElastic |
| Mono trả ngay nhưng query đã chạy trước đó | Gọi service trước Mono.just | Đưa call vào fromCallable |
| fromCallable vẫn chặn event-loop | Không đặt subscribeOn | Dùng subscribeOn(boundedElastic) |
| Dùng publishOn nhưng nguồn vẫn blocking | Chuyển scheduler sau nguồn | Đặt subscribeOn ngay sau nguồn blocking |
| WebFlux báo lỗi khi gọi block() | Block trên non-blocking thread | Compose bằng map/flatMap/Flux |
| MVC cạn Servlet threads | Query blocking quá lâu hoặc quá nhiều request | Giới hạn query, timeout, executor và concurrency |
| MVC Callable vẫn quá tải | Async executor không giới hạn hoặc queue quá lớn | Cấu hình pool và queue hữu hạn |
| Flux không chạy query | Publisher cold chưa subscribe | Trả Publisher cho framework hoặc subscribe ở tầng composition |
| Write response thành công quá sớm | Dùng WriteApi enqueue rồi trả Mono complete | Dùng reactive write Publisher hoặc blocking bridge có completion |
| Kết quả query chiếm nhiều heap | QueryApi.query() materialize List lớn | Dùng callback/reactive streaming |
| Cancel request nhưng thread vẫn bận | Blocking HTTP call chưa kết thúc | Cấu hình transport timeout và giới hạn concurrency |
| Client bị đóng khi query bắt đầu | Đóng client trước subscription | Quản lý client bằng Spring bean lifecycle |
| Ghi nhiều request chờ mãi | Retry hoặc server chậm | Giám sát timeout, Retry-After và retry budget |
| Dữ liệu không ghi nhưng không thấy exception | WriteApi background error chưa được quan sát | Đăng ký event listeners hoặc dùng reactive/blocking API |
| Request queue tăng liên tục | Producer nhanh hơn InfluxDB | Giảm concurrency, backpressure hoặc durable queue |

## 19. Bài tập thực hành có lời giải

### Bài tập 1 — QueryApi trong Spring MVC

Một controller MVC gọi QueryApi.query() và mất 200 ms. Có cần chuyển sang boundedElastic không?

**Đáp án:** không bắt buộc. MVC cho phép request thread chờ I/O. Cần kiểm tra thread pool, request concurrency, timeout và query size. Có thể dùng Callable/WebAsyncTask nếu muốn tách blocking work sang executor riêng.

### Bài tập 2 — QueryApi trong WebFlux

Một controller WebFlux gọi QueryApi.query() trước khi trả Mono.just(result). Vấn đề là gì?

**Đáp án:** query chạy ngay trên thread hiện tại, có thể là event-loop. Hãy dùng reactive client hoặc Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic()).

### Bài tập 3 — fromCallable không có subscribeOn

Vì sao vẫn có thể block event-loop?

**Đáp án:** fromCallable trì hoãn lời gọi tới lúc subscription, nhưng không tự chọn worker thread. Subscription có thể chạy trên event-loop. Cần subscribeOn(boundedElastic).

### Bài tập 4 — Dùng publishOn hay subscribeOn?

**Đáp án:** để di chuyển lời gọi blocking ở nguồn, dùng subscribeOn ngay sau fromCallable/fromRunnable. publishOn chủ yếu chuyển scheduler cho các toán tử downstream.

### Bài tập 5 — Chọn client cho WebFlux

Ứng dụng dùng WebFlux, cần stream hàng nghìn record từ InfluxDB 2.x. Nên chọn gì?

**Đáp án:** influxdb-client-reactive và QueryReactiveApi. Chuyển Publisher thành Flux bằng Flux.from để giữ streaming và backpressure. Không query thành List lớn rồi mới chuyển sang Flux.

### Bài tập 6 — WriteApi trả về void

Có thể trả Mono<Void> hoàn tất ngay sau writeApi.writePoint() không?

**Đáp án:** không nếu response phải phản ánh server write completion. writePoint() chỉ enqueue vào background pipeline. Dùng WriteReactiveApi hoặc WriteApiBlocking được offload và chờ kết quả.

### Bài tập 7 — MVC Callable

Callable giúp gì khi gọi QueryApi đồng bộ?

**Đáp án:** Spring MVC giải phóng Servlet request thread và chạy Callable trên AsyncTaskExecutor. Worker executor vẫn bị block, vì vậy cần pool và queue có giới hạn.

### Bài tập 8 — Mono timeout

Mono timeout sau 3 giây có chắc chắn dừng HTTP call blocking không?

**Đáp án:** không. Cancellation của reactive chain không đảm bảo interrupt được blocking call đã chạy. Cần transport timeout và giới hạn worker/concurrency.

### Bài tập 9 — Publisher không thực thi

Service trả Publisher nhưng không thấy request tới InfluxDB. Nguyên nhân có thể là gì?

**Đáp án:** Publisher là cold; chưa có subscription nên chưa gửi request. Hãy trả Publisher cho WebFlux hoặc compose nó vào pipeline được framework subscribe.

### Bài tập 10 — WebFlux chạy trên Tomcat

Có thể gọi blocking QueryApi trực tiếp vì server là Tomcat không?

**Đáp án:** không. Nếu ứng dụng dùng Spring WebFlux, phải tuân theo non-blocking execution model dù runtime bên dưới là Tomcat hoặc Jetty.

## 20. Checklist triển khai

- [ ] Đã xác định ứng dụng dùng Spring MVC hay Spring WebFlux.
- [ ] Đã phân biệt Servlet container với programming model.
- [ ] Đã xác định API InfluxDB nào blocking, callback hoặc Reactive Streams.
- [ ] Client được tạo một lần và quản lý bằng Spring bean.
- [ ] Token lấy từ secret/environment, không commit vào repository.
- [ ] MVC dùng blocking API với query size và timeout phù hợp.
- [ ] MVC async dùng AsyncTaskExecutor có giới hạn.
- [ ] WebFlux không gọi QueryApi/WriteApiBlocking trực tiếp trên event-loop.
- [ ] Blocking bridge dùng fromCallable/fromRunnable và subscribeOn(boundedElastic).
- [ ] Không dùng block() trong WebFlux pipeline.
- [ ] Không gọi subscribe() bên trong service chỉ để chạy nền.
- [ ] Reactive client Publisher được trả về framework để subscription diễn ra đúng lifecycle.
- [ ] Query lớn được stream thay vì materialize List.
- [ ] Write response chỉ báo thành công sau completion phù hợp với semantics API.
- [ ] Đã đặt timeout ở HTTP transport, request và pipeline.
- [ ] Đã giới hạn concurrency, executor queue và query time range.
- [ ] Đã xử lý cancellation và client shutdown.
- [ ] Đã giám sát event/error của WriteApi nếu dùng background write.
- [ ] Đã kiểm thử InfluxDB chậm, mất kết nối và queue đầy.
- [ ] Đã xác nhận JDK và Java client version tương thích.

## 21. Phạm vi phiên bản và lưu ý tương thích

| Thành phần | Phạm vi | Cách xử lý blocking |
|---|---|---|
| Spring MVC / Servlet | Spring Boot ứng dụng Servlet | Blocking API có thể chạy trên request worker hoặc AsyncTaskExecutor |
| Spring WebFlux | Spring Boot reactive stack | Không block event-loop; dùng Publisher hoặc boundedElastic bridge |
| influxdb-client-java 8.0.0 | InfluxDB 2.x, Java 17+ | QueryApi/WriteApiBlocking đồng bộ; WriteApi background async |
| influxdb-client-reactive 8.0.0 | InfluxDB 2.x, Java 17+ | QueryReactiveApi/WriteReactiveApi trả Reactive Streams Publisher |
| influxdb-java | InfluxDB 1.x và API tương thích | Kiểm tra từng method; nhiều thao tác là synchronous hoặc background batch |
| influxdb3-java | InfluxDB 3.x | Client riêng; không giả định có cùng reactive module 2.x |

Các version minh họa trong bài cần được khóa và kiểm tra lại khi nâng Spring Boot, JDK hoặc InfluxDB client. Reactive client 2.x sử dụng Reactive Streams Publisher và có thể được Reactor tiêu thụ mà không cần chuyển toàn bộ ứng dụng sang RxJava. Tuy nhiên, không trộn các lớp client 1.x/2.x/3.x trong cùng một cấu hình.

## 22. Kết luận

Khi tích hợp InfluxDB vào Spring Boot, cách xử lý blocking phụ thuộc vào mô hình thực thi của ứng dụng. Spring MVC/Servlet cho phép request thread chờ I/O, nhưng cần giới hạn query, timeout và thread pool. Nếu muốn giải phóng request thread sớm, dùng Callable hoặc WebAsyncTask với AsyncTaskExecutor có giới hạn; đây vẫn là blocking worker, không phải non-blocking I/O.

Spring WebFlux cần giữ event-loop không bị chặn. Ưu tiên influxdb-client-reactive với QueryReactiveApi và WriteReactiveApi, chuyển Publisher thành Flux/Mono và để Spring quản lý subscription. Nếu buộc phải dùng API blocking, bọc nguồn bằng Mono.fromCallable hoặc fromRunnable và subscribeOn(Schedulers.boundedElastic()). Không dùng block(), không tự subscribe trong service và không nhầm thao tác enqueue của WriteApi với xác nhận ghi thành công.

Cấu hình client như Spring bean dùng chung, quản lý lifecycle, timeout, concurrency và queue. Với query lớn, stream kết quả thay vì materialize List. Với write quan trọng, chọn API có completion/error semantics phù hợp và kiểm thử cancellation, retry, shutdown cùng tình huống InfluxDB quá tải.

## Tài liệu tham khảo chính thức

1. Spring Framework — WebFlux concurrency model, Servlet versus Reactive, blocking API và event-loop: https://docs.spring.io/spring-framework/reference/web/webflux/new-framework.html
2. Spring Framework — Spring MVC asynchronous requests, Callable, WebAsyncTask, DeferredResult và AsyncTaskExecutor: https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-async.html
3. Project Reactor — How to wrap a synchronous blocking call with Mono.fromCallable and Schedulers.boundedElastic: https://projectreactor.io/docs/core/release/reference/faq.html
4. InfluxData — influxdb-client-reactive, QueryReactiveApi, WriteReactiveApi, Publisher cold semantics và backpressure: https://github.com/influxdata/influxdb-client-java/tree/master/client-reactive
5. InfluxData — QueryApi, synchronous query and asynchronous callback streaming: https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/QueryApi.html
6. InfluxData — WriteApiBlocking, synchronous write behavior and non-blocking alternatives: https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteApiBlocking.html
7. InfluxData — InfluxDB Java client repository, version 8.0.0 and client modules: https://github.com/influxdata/influxdb-client-java
8. Spring Boot — Actuator and Micrometer metrics export to InfluxDB: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
