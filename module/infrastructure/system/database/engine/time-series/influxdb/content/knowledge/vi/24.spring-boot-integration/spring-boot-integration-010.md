# Thu thập số đo bằng Micrometer và chọn cơ chế xuất phù hợp

> **Chương:** Tích hợp Spring Boot. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học trình bày cách Spring Boot Actuator và Micrometer thu thập số đo trong ứng dụng Java, sau đó chọn đường xuất phù hợp tới InfluxDB: ghi trực tiếp bằng `InfluxMeterRegistry`, gửi qua Telegraf bằng StatsD hoặc để Telegraf scrape Prometheus endpoint. Trọng tâm là semantics của meter, chu kỳ export, tag/cardinality, tương thích API giữa InfluxDB 1.x/2.x/3.x và độ tin cậy của pipeline.

## 1. Mục tiêu và phạm vi

Spring Boot có thể tự thu thập nhiều số đo của JVM, HTTP server, datasource, cache và các thành phần framework. Micrometer cung cấp API thống nhất để ứng dụng tự ghi thêm counter, timer, gauge và distribution summary. Registry quyết định cách chuyển các meter đó sang hệ thống giám sát đích.

Sau bài này, người học có thể:

1. Giải thích vai trò của Actuator, Micrometer, `MeterRegistry` và exporter.
2. Chọn đúng meter cho số lần xảy ra, thời gian xử lý, giá trị hiện tại và phân bố kích thước.
3. Thêm metric tùy chỉnh và tag có cardinality được kiểm soát.
4. Cấu hình `micrometer-registry-influx` để gửi trực tiếp tới InfluxDB 1.x hoặc 2.x.
5. Hiểu giới hạn khi dùng InfluxMeterRegistry với InfluxDB 3 qua compatibility write API.
6. Cấu hình Telegraf nhận StatsD từ Micrometer hoặc scrape endpoint Prometheus của Spring Boot.
7. Chọn giữa push trực tiếp, UDP StatsD, pull Prometheus và pipeline OTLP/collector.
8. Kiểm tra chu kỳ step, batch, lỗi export, timestamp, retention và khả năng quan sát khi ứng dụng mất kết nối.

**Phạm vi:** bài tập trung vào metric ứng dụng Spring Boot và đường xuất tới InfluxDB. Micrometer là facade thu thập metrics; bài không đi sâu vào tracing, log, alert rule hoặc query dashboard. Ví dụ cấu hình phải được điều chỉnh theo Spring Boot, Micrometer, Telegraf và InfluxDB version đang triển khai.

## 2. Kiến trúc thu thập và xuất metric

### 2.1. Bốn thành phần

- **Spring Boot Actuator:** cung cấp endpoint vận hành và tự động instrumentation cho nhiều thành phần như HTTP server, JVM, datasource, cache và executor.
- **Micrometer:** API đo lường thống nhất; code ứng dụng tạo meter và ghi giá trị mà không phụ thuộc backend.
- **MeterRegistry:** nhận meter, quản lý định danh, thống kê theo step và chuyển số đo sang định dạng registry đích.
- **InfluxDB hoặc Telegraf:** lưu dữ liệu chuỗi thời gian; Telegraf có thể nhận dữ liệu từ ứng dụng hoặc scrape endpoint rồi chuyển tới InfluxDB.

### 2.2. Ba luồng xuất phổ biến

~~~mermaid
flowchart TD
    A[Spring Boot application] --> B[Actuator + Micrometer]
    B --> C[InfluxMeterRegistry]
    C --> D[InfluxDB v1/v2 API]
    C --> E[InfluxDB 3 compatibility write]
    B --> F[StatsdMeterRegistry]
    F -->|UDP StatsD| G[Telegraf inputs.statsd]
    B --> H[PrometheusMeterRegistry]
    H -->|HTTP scrape /actuator/prometheus| I[Telegraf inputs.prometheus]
    G --> J[Telegraf processors / outputs]
    I --> J
    J -->|outputs.influxdb_v3| K[InfluxDB 3 native write API]
    J -->|outputs.influxdb_v2| L[InfluxDB 2]
    D --> M[(Time-series storage)]
    E --> M
    K --> M
    L --> M
~~~

Ứng dụng có thể dùng nhiều registry cùng lúc. Spring Boot tạo composite registry và thêm registry tương ứng khi dependency có mặt trên runtime classpath. Vì vậy, thêm cả Influx và Prometheus registry có thể làm metric được gửi tới cả hai nơi; hãy bật/tắt có chủ đích để tránh gửi trùng ngoài dự kiến.

## 3. Actuator và Micrometer trong Spring Boot

### 3.1. Dependency tối thiểu

Với Maven, dùng Spring Boot dependency management/BOM để quản lý version:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-influx</artifactId>
    </dependency>
</dependencies>
~~~

Gradle:

~~~groovy
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-actuator"
    implementation "io.micrometer:micrometer-registry-influx"
}
~~~

Không khai báo version riêng cho Micrometer registry khi Spring Boot BOM đã quản lý version tương thích. Nếu tự quản lý Micrometer, phải giữ đồng bộ các module `micrometer-core`, registry và Spring Boot integration.

### 3.2. Spring Boot tự cấu hình registry

Khi có `micrometer-registry-influx` trên runtime classpath, Spring Boot tự cấu hình `InfluxMeterRegistry` và thêm nó vào composite `MeterRegistry`. Ứng dụng thông thường chỉ cần inject `MeterRegistry`:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {
    private final MeterRegistry registry;

    public OrderMetrics(MeterRegistry registry) {
        this.registry = registry;
    }
}
~~~

Không cần tự tạo `InfluxMeterRegistry` trong mỗi service. Nếu tự tạo thêm registry thủ công trong khi auto-configuration đã tạo registry, cùng một metric có thể được gửi hai lần.

### 3.3. Endpoint Actuator không đồng nghĩa với export

`/actuator/metrics` dùng để kiểm tra meter trong ứng dụng, ví dụ:

~~~text
GET /actuator/metrics/http.server.requests
GET /actuator/metrics/jvm.memory.used
~~~

Endpoint này không phải API push metrics sang InfluxDB. Việc export do registry thực hiện theo chu kỳ. Nếu muốn Telegraf scrape, ứng dụng cần Prometheus registry và endpoint `/actuator/prometheus` được expose riêng.

### 3.4. Tùy biến common tags

Có thể gắn thông tin ổn định vào mọi meter, ví dụ service, environment và region. Cách phổ biến là `MeterRegistryCustomizer`; package import của `MeterRegistryCustomizer` khác nhau giữa các thế hệ Spring Boot, nên lấy import từ đúng version Boot đang dùng.

~~~java
registry.config().commonTags(
    "service", "orders-api",
    "environment", "production",
    "region", "ap-southeast-1"
);
~~~

Gắn common tags trước khi meter được đăng ký. Không đưa user ID, request ID, session ID, email hoặc URL có path parameter vào common tag.

## 4. Chọn đúng meter type

Micrometer hỗ trợ `Counter`, `Timer`, `Gauge`, `DistributionSummary`, `LongTaskTimer`, `FunctionCounter`, `FunctionTimer` và `TimeGauge`. Mỗi meter type có semantics riêng; chọn sai sẽ khiến dashboard khó diễn giải.

| Loại meter | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| Counter | Có bao nhiêu sự kiện đã xảy ra? | Số đơn hàng bị từ chối |
| Timer | Có bao nhiêu lần thực thi và mất bao lâu? | Thời gian xử lý HTTP hoặc tạo báo cáo |
| Gauge | Giá trị hiện tại là bao nhiêu? | Số request đang chờ trong queue |
| DistributionSummary | Phân bố giá trị đo không phải thời lượng? | Kích thước payload, số item mỗi batch |
| LongTaskTimer | Công việc dài đang chạy bao lâu? | Tác vụ đồng bộ dữ liệu kéo dài |
| FunctionCounter | Đọc một bộ đếm tích lũy từ object khác | Tổng số event trong một thư viện |

### 4.1. Counter

Counter chỉ tăng một lượng dương. Khi làm dashboard hoặc alert, thường quan tâm tốc độ tăng theo cửa sổ thời gian hơn là tổng tích lũy kể từ lúc process khởi động. Counter có thể reset khi ứng dụng restart.

~~~java
Counter rejected = Counter.builder("orders.rejected")
    .description("Number of rejected orders")
    .tag("reason", "validation")
    .register(registry);

rejected.increment();
~~~

Không tạo Counter riêng cho sự kiện đã được một Timer hoặc DistributionSummary đếm. Timer và DistributionSummary đã phát count cùng các thống kê liên quan.

### 4.2. Timer

Timer ghi số lần thực thi và thời gian tổng hợp; registry có thể xuất count, total time, max và histogram tùy cấu hình.

~~~java
Timer processing = Timer.builder("orders.processing")
    .description("Order processing duration")
    .tag("operation", "submit")
    .register(registry);

processing.record(() -> orderService.submit(order));
~~~

Khi một method đã được đo bằng Timer, không cần tạo thêm Counter chỉ để đếm số lần method chạy. Nếu cần đo phần trăm thời gian xử lý, hãy dùng Timer và query theo đúng field/đơn vị mà registry xuất.

### 4.3. Gauge

Gauge phản ánh giá trị hiện tại, không phải tổng tích lũy. Micrometer thường giữ tham chiếu yếu tới object được đo; ứng dụng phải giữ object sống đủ lâu, nếu không gauge có thể biến mất.

~~~java
import java.util.concurrent.atomic.AtomicInteger;

private final AtomicInteger queueDepth = new AtomicInteger();

public void registerQueueGauge(MeterRegistry registry) {
    Gauge.builder("worker.queue.depth", queueDepth, AtomicInteger::get)
        .description("Current number of queued jobs")
        .register(registry);
}
~~~

Không dùng Gauge để đếm sự kiện đã xảy ra. Với số lượng request tích lũy, dùng Counter; với số request đang hoạt động, dùng Gauge.

### 4.4. DistributionSummary và histogram

DistributionSummary phù hợp với payload size hoặc số phần tử mỗi batch. Timer phù hợp với duration. Histogram có thể tạo nhiều bucket/series hơn; chỉ bật khi cần phân tích phân bố hoặc SLO. Percentile tính tại từng instance không nhất thiết gộp chính xác giữa nhiều instance; histogram bucket có thể tổng hợp tốt hơn nếu cấu hình bucket giống nhau.

## 5. Thiết kế tên metric và tag

### 5.1. Meter identity

Một meter được định danh bởi tên và tập dimensions/tags. Mỗi giá trị tag mới có thể tạo thêm một time series. Cardinality tăng theo tổ hợp các tag:

\[
\text{Series count} \approx
\text{Metric names} \times
\prod \text{distinct values of each tag}
\]

Đây là ước lượng để hiểu tác động của dimensions; số series thực tế còn phụ thuộc tổ hợp tag có xuất hiện và các field/measurement được lưu.

### 5.2. Tag nên dùng và tag cần tránh

| Tag phù hợp khi số giá trị hữu hạn | Tag nguy hiểm vì cardinality cao |
| --- | --- |
| `service=orders-api` | `user_id=...` |
| `environment=production` | `request_id=...` |
| `region=ap-southeast-1` | `session_id=...` |
| `method=POST` | `email=...` |
| `status=2xx/4xx/5xx` | `full_url=/orders/12345` |
| `operation=checkout` | `exception_message=...` |

Nếu cần truy tìm một request cụ thể, dùng trace/log có correlation ID thay vì tag time-series cho từng request.

### 5.3. Tách dimension ổn định khỏi value đo lường

- Tag: service, instance, region, operation, status class, queue name.
- Field: count, duration, payload bytes, queue depth, CPU usage.
- Timestamp: thời điểm ghi nhận mẫu hoặc thời điểm export theo registry.

Đặt tên metric và unit nhất quán, ví dụ `http.server.requests`, `orders.processing`, `worker.queue.depth`, `payload.size`. Không tạo một metric name mới cho mỗi giá trị tag.

## 6. Export trực tiếp bằng InfluxMeterRegistry

### 6.1. Cơ chế hoạt động

`InfluxMeterRegistry` hỗ trợ InfluxDB 1.x API và InfluxDB v2 API. Registry rate-aggregate metrics và push theo chu kỳ `step`; dữ liệu được gom trước khi gửi thay vì tạo một HTTP request cho mỗi lần `increment()` hoặc `record()`.

Các thuộc tính đáng quan tâm:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `uri` | URL InfluxDB |
| `api-version` | Chọn API v1 hoặc v2 |
| `db` | Database đích cho API v1 |
| `org`, `bucket` | Organization và bucket cho API v2 |
| `token` | Token xác thực |
| `step` | Chu kỳ publish metric |
| `batch-size` | Số measurement tối đa trong một request batch |
| `compressed` | GZIP batch trước khi gửi |
| `connect-timeout`, `read-timeout` | Timeout mạng |
| `enabled` | Bật/tắt exporter |

### 6.2. Spring Boot cấu hình cho InfluxDB 2.x

Ví dụ `application.yml`:

~~~yaml
management:
  influx:
    metrics:
      export:
        enabled: true
        api-version: v2
        uri: https://influx.example.net:8086
        org: platform
        bucket: application-metrics
        token: ${INFLUX_TOKEN}
        step: 30s
        batch-size: 10000
        compressed: true
        connect-timeout: 2s
        read-timeout: 10s
~~~

Trong Spring Boot 3.x và 4.x, property namespace là `management.influx.metrics.export`. Một số tài liệu Micrometer cũ hơn còn ví dụ namespace `management.metrics.export.influx`; hãy theo property metadata của đúng Spring Boot version thay vì chép nguyên cấu hình từ tài liệu đời cũ.

### 6.3. Spring Boot cấu hình cho InfluxDB 1.x

~~~yaml
management:
  influx:
    metrics:
      export:
        enabled: true
        api-version: v1
        uri: http://influxdb-v1:8086
        db: application_metrics
        user-name: metrics_writer
        password: ${INFLUX_PASSWORD}
        retention-policy: autogen
        step: 30s
        batch-size: 10000
        compressed: true
~~~

`db`, `user-name`, `password` và `retention-policy` là cấu hình v1. Không dùng `org`/`bucket` cho InfluxDB 1.x. Nếu server bật authentication, tài khoản chỉ cần quyền ghi database đích.

### 6.4. Step không phải khoảng lấy mẫu của mọi meter

`step: 30s` có nghĩa registry publish theo chu kỳ khoảng 30 giây. Nó không làm cho mọi method chỉ được đo một lần mỗi 30 giây. Mỗi lần ứng dụng ghi meter vẫn được Micrometer ghi nhận trong bộ đếm/bộ tích lũy tại process; registry xuất snapshot/aggregate theo step.

Step quá dài làm dashboard phản hồi chậm và che khuất biến động ngắn. Step quá ngắn làm tăng số batch, network request và chi phí lưu trữ. Chọn step theo độ trễ quan sát mong muốn và tải hệ thống; giữ đồng bộ với scrape interval hoặc lịch xử lý phía sau nếu có.

### 6.5. Bật/tắt exporter có chủ đích

Tắt riêng Influx registry:

~~~yaml
management:
  influx:
    metrics:
      export:
        enabled: false
~~~

Tắt tất cả registry mặc định:

~~~yaml
management:
  defaults:
    metrics:
      export:
        enabled: false
~~~

Khi có nhiều registry trên classpath, kiểm tra cấu hình từng registry. Nếu cùng một metric được gửi cả Influx trực tiếp và Telegraf scrape, dashboard có thể thấy hai bản ghi cùng ý nghĩa nhưng khác pipeline/timestamp.

## 7. Dùng InfluxMeterRegistry với InfluxDB 3

### 7.1. Phân biệt registry API với compatibility API

Micrometer `InfluxMeterRegistry` hiện hỗ trợ API v1 và v2. Nó không phải native InfluxDB 3 registry và không gửi trực tiếp tới endpoint `/api/v3/write_lp`.

InfluxDB 3 Core/Enterprise cung cấp write compatibility endpoints:

- `/write`: tương thích v1.
- `/api/v2/write`: tương thích v2.
- `/api/v3/write_lp`: API write native được khuyến nghị cho workload mới.

Vì vậy, có thể thử dùng InfluxMeterRegistry với InfluxDB 3 thông qua v1 hoặc v2 compatibility endpoint. Đây là đường tương thích để đưa workload cũ lên server mới; hãy integration test theo chính version InfluxDB 3 và Micrometer đang chạy.

### 7.2. Ví dụ dùng v1 compatibility write

~~~yaml
management:
  influx:
    metrics:
      export:
        enabled: true
        api-version: v1
        uri: http://influxdb3:8181
        db: application_metrics
        token: ${INFLUX_DATABASE_TOKEN}
        auto-create-db: false
        step: 30s
        batch-size: 5000
        compressed: true
~~~

Trong InfluxDB 3 v1 compatibility API, `db` là database đích; `Bearer` token được hỗ trợ. Micrometer Influx v1 dùng Bearer scheme khi cấu hình `token`. Tạo database và token với quyền ghi trước khi bật exporter; không dựa vào hành vi auto-create của client cũ.

Nếu chọn v2 compatibility API, tham số `bucket` của InfluxDB 3 được dùng làm tên database; `org` bị bỏ qua. Đây vẫn là write compatibility endpoint, không phải native v3 API.

### 7.3. Giới hạn compatibility cần kiểm tra

- API v1/v2 compatibility chấp nhận line protocol nhưng không phải toàn bộ API quản trị của InfluxDB 1.x/2.x.
- Với InfluxDB 3, tag trong table là immutable; một tag và một field không thể dùng trùng tên trong cùng table.
- Các compatibility write endpoint `/write` và `/api/v2/write` xử lý batch theo kiểu all-or-nothing: một line không hợp lệ có thể làm cả batch bị từ chối.
- `accept_partial` không làm compatibility endpoint chuyển thành partial write. Native `/api/v3/write_lp` có cơ chế partial write khác.
- `InfluxMeterRegistry` không cung cấp native v3 write endpoint; nếu cần semantics native hoặc partial-write handling, đặt Telegraf `outputs.influxdb_v3` hoặc bridge riêng làm lớp xuất.

### 7.4. Khi nào không nên dùng đường trực tiếp

Không nên chọn direct InfluxMeterRegistry qua compatibility API nếu:

- Tổ chức yêu cầu mọi write mới dùng native v3 endpoint.
- Cần partial write và xử lý riêng từng line lỗi.
- Cần chuẩn hóa nhiều nguồn metric tại một agent.
- Muốn tập trung retry/buffering/transform tại Telegraf.
- Cần scrape cả metric của ứng dụng lẫn exporter/node/service khác.

Trong các trường hợp đó, dùng Prometheus scrape hoặc StatsD/Telegraf để đưa metric vào agent rồi xuất qua `outputs.influxdb_v3`.

## 8. Xuất qua Telegraf bằng StatsD

### 8.1. Luồng StatsD

Micrometer có `StatsdMeterRegistry`. Để gửi format mà Telegraf hiểu trực tiếp, cấu hình `StatsdFlavor.Telegraf`. Registry gửi metric qua UDP tới StatsD agent; Telegraf `inputs.statsd` mở listener và chuyển message thành metric nội bộ.

Maven dependency:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-statsd</artifactId>
</dependency>
~~~

Spring Boot cấu hình:

~~~yaml
management:
  statsd:
    metrics:
      export:
        enabled: true
        flavor: telegraf
        host: telegraf
        port: 8125
        protocol: udp
        step: 10s
~~~

Micrometer dùng flavor Telegraf để tạo StatsD lines có tags. Nếu gửi flavor Etsy hoặc DogStatsD, phải đảm bảo Telegraf được cấu hình parser tương ứng; không trộn format mà không kiểm tra.

### 8.2. Telegraf nhận StatsD

~~~toml
[[inputs.statsd]]
  protocol = "udp"
  service_address = ":8125"
  delete_gauges = true
  delete_counters = true
  delete_sets = true
  delete_timings = true
  percentiles = [50.0, 90.0, 99.0]

[[outputs.influxdb_v3]]
  urls = ["http://influxdb3:8181"]
  token = "$INFLUX_DATABASE_TOKEN"
  database = "application_metrics"
~~~

`inputs.statsd` là service input: nó lắng nghe liên tục, không giống input plugin chạy theo global interval. Các tùy chọn `delete_*` kiểm soát cache/reset của gauge, counter, set và timing. Hãy chọn theo cách muốn quan sát:

- Counter reset mỗi interval sẽ tạo số đếm theo từng khoảng; nếu giữ cache, giá trị có thể tiếp tục tăng.
- Gauge bị xóa mỗi interval sẽ không còn giá trị sau khoảng không nhận cập nhật; nếu giữ gauge, có thể tồn tại giá trị cũ sau khi ứng dụng ngừng gửi.
- Timing/histogram được Telegraf tổng hợp và tính percentile theo cấu hình.

### 8.3. Ưu điểm và giới hạn của StatsD

Ưu điểm:

- Ứng dụng chỉ gửi datagram nhỏ tới agent gần nó.
- Telegraf tập trung transform, tag, buffering và routing tới nhiều output.
- Không cần mở endpoint HTTP scrape trên từng ứng dụng.
- Có thể dùng local sidecar để giảm latency mạng.

Giới hạn:

- UDP không xác nhận đã nhận; packet có thể mất khi queue đầy, mạng lỗi hoặc Telegraf chưa sẵn sàng.
- Không có backpressure end-to-end; ứng dụng có thể tiếp tục gửi khi agent quá tải.
- Cần kiểm soát packet size, tốc độ gửi và tag cardinality.
- StatsD format có semantics khác nhau giữa counter, gauge, timing và histogram; không giả định mọi meter được chuyển nguyên vẹn.

StatsD phù hợp khi chấp nhận telemetry best-effort và cần một agent cục bộ. Nếu metric có yêu cầu không mất dữ liệu, hãy dùng pipeline có acknowledgement/buffer phù hợp hoặc ghi sự kiện nghiệp vụ vào hệ thống lưu trữ đáng tin cậy riêng; metric không thay thế event ledger.

## 9. Xuất qua Prometheus scrape và Telegraf

### 9.1. Khi nào chọn pull model

Trong pull model, ứng dụng expose `/actuator/prometheus`; Telegraf định kỳ gọi endpoint và chuyển exposition format thành metric nội bộ. Đây là lựa chọn phù hợp khi:

- Muốn agent trung tâm quản lý scrape interval và danh sách target.
- Có nhiều ứng dụng/instance cần thu thập theo service discovery.
- Muốn dùng native `outputs.influxdb_v3` để ghi InfluxDB 3.
- Muốn kiểm tra endpoint metric độc lập với đường write trực tiếp của ứng dụng.

### 9.2. Dependency và endpoint Spring Boot

Thêm Prometheus registry:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

Expose endpoint:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
~~~

Endpoint thường là `/actuator/prometheus` nếu management base path không bị đổi. Chỉ expose endpoint trên network monitoring và áp dụng security/network policy; không mở endpoint metric công khai nếu nó có thể lộ thông tin nội bộ.

### 9.3. Telegraf scrape và ghi InfluxDB 3

~~~toml
[[inputs.prometheus]]
  urls = [
    "http://orders-api-1:8080/actuator/prometheus",
    "http://orders-api-2:8080/actuator/prometheus"
  ]
  metric_version = 2
  url_tag = "scrape_target"

[[outputs.influxdb_v3]]
  urls = ["http://influxdb3:8181"]
  token = "$INFLUX_DATABASE_TOKEN"
  database = "application_metrics"
~~~

`metric_version = 2` là layout được tài liệu Telegraf khuyến nghị trong ví dụ scrape metrics vào InfluxDB 3. Metric version ảnh hưởng cách ánh xạ metric family/label/value thành measurement, tag và field; hãy kiểm tra output mẫu trước khi chốt query/dashboard.

### 9.4. Timestamp và scrape interval

Prometheus exposition có thể chứa timestamp riêng. Telegraf có tùy chọn bỏ qua timestamp nguồn và dùng thời điểm scrape; mặc định plugin giữ timestamp từ payload nếu có. Với endpoint Micrometer, kiểm tra timestamp output và cấu hình precision của Telegraf để không vô tình giảm độ phân giải.

Scrape interval là nhịp Telegraf đọc endpoint. Nó khác `step` của một registry push khác. Không nên bật cả direct Influx registry và Telegraf scrape cùng metric nếu không chủ ý lưu hai luồng.

### 9.5. Ưu điểm và giới hạn

Ưu điểm:

- Telegraf chủ động quản lý target và scrape schedule.
- Không cần ứng dụng tự quản lý retry tới InfluxDB.
- Có thể scrape Prometheus exporters khác cùng pipeline.
- Telegraf có thể gắn tag `url`, service discovery, Kubernetes pod metadata và transform trước khi ghi.

Giới hạn:

- Target phải truy cập được từ Telegraf.
- Cần expose và bảo vệ endpoint.
- Nếu app restart hoặc scrape miss một chu kỳ, điểm có thể không xuất hiện; đây không phải cơ chế replay.
- Metric histogram/summary có thể được chuyển thành nhiều series/field; kiểm tra schema thực tế sau khi đổi `metric_version`.

## 10. So sánh cơ chế xuất

| Tiêu chí | InfluxMeterRegistry trực tiếp | StatsD → Telegraf | Prometheus scrape → Telegraf |
| --- | --- | --- | --- |
| Kiểu truyền | HTTP push theo step | UDP push | HTTP pull |
| Thành phần trung gian | Không | Telegraf StatsD input | Telegraf Prometheus input |
| InfluxDB 1.x/2.x | Hỗ trợ API v1/v2 | Telegraf output tương ứng | Telegraf output tương ứng |
| InfluxDB 3 native write | Không; dùng compatibility v1/v2 | Có qua outputs.influxdb_v3 | Có qua outputs.influxdb_v3 |
| Backpressure/ack | HTTP request có response nhưng registry xử lý theo batch/step | UDP không ack | Scrape có HTTP response; scrape failure được agent quan sát |
| Cấu hình | Đơn giản nhất | Cần StatsD listener và Telegraf | Cần expose endpoint và target discovery |
| Dùng phù hợp | App nhỏ/vừa, target v1/v2, ít lớp vận hành | Sidecar UDP, metric best-effort | Hệ thống nhiều instance, muốn central scrape |
| Rủi ro chính | Batch lỗi hoặc compatibility mismatch | Packet loss, format mismatch | Target không scrape được, endpoint lộ thông tin |

### 10.1. Quy tắc chọn nhanh

- **InfluxDB 1.x hoặc 2.x và muốn ít thành phần nhất:** dùng `micrometer-registry-influx`.
- **InfluxDB 3 và muốn native `/api/v3/write_lp`:** dùng Telegraf làm agent, ưu tiên Prometheus scrape nếu app expose được endpoint.
- **InfluxDB 3, muốn app gửi datagram tới sidecar và chấp nhận best-effort:** dùng StatsD Telegraf flavor.
- **Tổ chức đã chuẩn hóa OpenTelemetry:** dùng Micrometer OTLP registry tới OpenTelemetry Collector; cấu hình collector/exporter hoặc bridge tương thích với InfluxDB đích. Không giả định InfluxMeterRegistry là OTLP exporter.
- **Cần write có semantics native, partial write hoặc custom line protocol:** dùng bridge/client riêng gọi native v3 write API, hoặc để Telegraf xử lý.

## 11. Step, batch và ý nghĩa của dữ liệu

### 11.1. Phân biệt các khoảng thời gian

| Tham số | Thuộc thành phần | Ý nghĩa |
| --- | --- | --- |
| Micrometer `step` | Registry push | Chu kỳ registry publish aggregate |
| Telegraf `interval` | Agent/input định kỳ | Chu kỳ input plugin thu thập |
| Prometheus scrape interval | Scraper | Khoảng giữa hai lần gọi `/metrics` |
| StatsD listener | Telegraf service input | Nhận datagram liên tục; cache/reset theo interval |
| InfluxDB timestamp | Storage | Thời điểm point được gắn trong dữ liệu |

Đặt các khoảng này không phù hợp có thể tạo lỗ hổng, điểm lặp hoặc độ trễ nhìn thấy trên dashboard. Ví dụ Micrometer push mỗi 30 giây trong khi Telegraf scrape một endpoint chỉ mỗi 60 giây là hai mô hình khác nhau; không áp dụng cả hai cho cùng một meter nếu chưa xác định nguồn dữ liệu.

### 11.2. Batch size và compression

Batch lớn giảm số request nhưng tăng memory cần thiết và có thể làm một batch lỗi ảnh hưởng nhiều metric. Batch nhỏ giảm lượng dữ liệu mỗi request nhưng tăng request overhead. GZIP có thể giảm băng thông, đổi lại dùng CPU để nén/giải nén.

Đo lường:

- Số meter và tag combinations mỗi instance.
- Số point/measurement mỗi step.
- Kích thước batch sau serialization.
- Tỷ lệ HTTP 4xx/5xx, timeout và batch retry.
- Thời gian từ lúc ghi meter đến lúc query thấy point.

Không chọn `batch-size` hoặc `step` chỉ dựa vào ví dụ mặc định; thử tải với cardinality gần production.

### 11.3. Counter reset khi process restart

Counter trong Micrometer là bộ đếm trong bộ nhớ process. Sau restart, giá trị bắt đầu lại. Dashboard nên tính rate/delta theo cửa sổ và xử lý reset; không coi tổng counter của một instance là số sự kiện toàn hệ thống kể từ ngày đầu tiên.

### 11.4. Timer và histogram

Timer thường xuất count và total time theo step; histogram/SLO bucket tạo thêm số liệu. Nếu bật percentile, xác định rõ đó là percentile tính tại instance hay bucket có thể tổng hợp giữa nhiều instance. Không cộng percentile p95 của hai instance để suy ra p95 toàn cụm.

## 12. Instrumentation trong Spring Boot

### 12.1. Đo một thao tác nghiệp vụ

Ví dụ dùng Timer cho thời gian submit order và Counter riêng cho một sự kiện không được Timer bao phủ:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final Timer submitTimer;
    private final Counter rejectedCounter;

    public CheckoutMetrics(MeterRegistry registry) {
        this.submitTimer = Timer.builder("checkout.submit")
            .description("Time spent submitting a checkout")
            .tag("operation", "submit")
            .register(registry);

        this.rejectedCounter = Counter.builder("checkout.rejected")
            .description("Checkouts rejected by validation")
            .tag("reason", "validation")
            .register(registry);
    }

    public void submit(Runnable operation) {
        submitTimer.record(operation);
    }

    public void rejected() {
        rejectedCounter.increment();
    }
}
~~~

Tạo meter một lần và tái sử dụng. Không gọi `registry.counter("...")` liên tục với tag thay đổi theo request.

### 12.2. Đo giá trị queue hiện tại

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public class QueueMetrics {
    private final AtomicInteger depth = new AtomicInteger();

    public QueueMetrics(MeterRegistry registry) {
        Gauge.builder("worker.queue.depth", depth, AtomicInteger::get)
            .description("Current queue depth")
            .register(registry);
    }

    public void onEnqueue() {
        depth.incrementAndGet();
    }

    public void onDequeue() {
        depth.updateAndGet(value -> Math.max(0, value - 1));
    }
}
~~~

Giữ `AtomicInteger` làm field của object sống lâu. Nếu chỉ truyền một object tạm vào Gauge builder và không còn strong reference, gauge có thể bị thu gom.

### 12.3. Không đo cùng một sự kiện hai lần

Nếu một HTTP request đã được Spring Boot instrument bằng `http.server.requests`, không tạo thêm Timer trùng tên/chức năng cho cùng một request chỉ để có thêm tag. Thay vào đó, thêm metric nghiệp vụ cho một thao tác cụ thể hoặc thêm tag có kiểm soát qua customization.

## 13. Quản lý tag cardinality và metric volume

### 13.1. Ước lượng trước khi phát hành

Giả sử:

- 10 service instance.
- 5 region.
- 6 HTTP method/status combinations.
- 4 operation.

Một meter có thể có tối đa khoảng `10 × 5 × 6 × 4 = 1.200` tổ hợp tag nếu tất cả kết hợp xuất hiện. Thêm `user_id` với 100.000 giá trị có thể đẩy số series lên rất lớn.

### 13.2. Dùng MeterFilter để giới hạn

Micrometer cho phép filter meter theo ID, đổi tên, thêm tag hoặc từ chối meter. Dùng filter để chặn tên metric không hợp lệ hoặc giới hạn tag set, nhưng hãy thiết kế schema ngay từ đầu thay vì trông chờ filter sửa mọi vấn đề cardinality.

Ví dụ từ chối một meter có tag không mong muốn:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;

registry.config().meterFilter(
    MeterFilter.deny(id ->
        id.getTag("user_id") != null ||
        id.getTag("request_id") != null
    )
);
~~~

Đoạn này minh họa nguyên tắc kiểm soát; cần đặt filter trước khi meter được đăng ký và cân nhắc log/metric cho meter bị từ chối để phát hiện lỗi instrumentation.

### 13.3. Giữ naming convention ổn định

Đặt metric name theo domain và operation, tag theo dimension. Không thêm version build, timestamp, pod UID hoặc request path động vào metric name. Với instance identity, ưu tiên tag ổn định theo môi trường; nếu tag pod/container thay đổi liên tục, cần xem xét số lượng series và retention.

## 14. Bảo mật, lỗi export và vận hành

### 14.1. Bảo vệ credential

- Lưu Influx token trong secret manager hoặc environment injection, không commit vào `application.yml`.
- Token chỉ có quyền ghi database/bucket đích.
- Dùng HTTPS/TLS khi traffic đi qua network không tin cậy.
- Không log authorization header hoặc secret khi bật debug HTTP.
- Với Prometheus scrape, bảo vệ `/actuator/prometheus` bằng network policy, authentication hoặc private management port.

### 14.2. Quan sát chính exporter

Kiểm tra:

- Registry có được Spring Boot auto-configure hay không.
- Exporter có bị `enabled=false` hoặc `management.defaults.metrics.export.enabled=false` hay không.
- URL, API version, database/bucket, org và token có khớp server không.
- Log có 401/403, 404, 413, 429, 5xx hoặc timeout không.
- Batch size và request body có vượt giới hạn server/proxy không.
- Telegraf StatsD listener có đang lắng nghe đúng interface/port không.
- Prometheus scrape target có up và response code 200 không.
- Telegraf output có buffer/dropped metrics/error không.

### 14.3. Registry export không phải durable queue

Micrometer registry là lớp telemetry, không phải message broker hoặc event store. Khi process dừng đột ngột hoặc backend không truy cập được, không mặc định rằng mọi meter đã được ghi sẽ được replay đầy đủ sau khi khởi động lại. Nếu cần bảo đảm lưu sự kiện nghiệp vụ, hãy dùng database/queue phù hợp và tạo metric quan sát trạng thái xử lý riêng.

### 14.4. Thử lỗi có kiểm soát

Trong môi trường staging:

1. Dừng InfluxDB hoặc chặn kết nối exporter trong thời gian ngắn.
2. Tạo traffic để phát sinh metric.
3. Khôi phục kết nối.
4. Quan sát log, batch retry, khoảng trống và timestamp.
5. Với StatsD, kiểm tra packet loss và Telegraf queue.
6. Với Prometheus, kiểm tra scrape gap và target status.

Không giả định ba đường xuất có cùng semantics khi backend mất kết nối.

## 15. Lab: Spring Boot → Telegraf → InfluxDB 3

### 15.1. Mục tiêu

Tạo một ứng dụng Spring Boot có Actuator, expose Prometheus metrics, để Telegraf scrape và ghi qua native InfluxDB 3 output.

### 15.2. Thêm dependency

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

### 15.3. Cấu hình Actuator

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
~~~

Khởi chạy ứng dụng và kiểm tra `/actuator/prometheus` trả exposition text. Chỉ expose endpoint trên mạng monitoring.

### 15.4. Cấu hình Telegraf

~~~toml
[[inputs.prometheus]]
  urls = ["http://spring-app:8080/actuator/prometheus"]
  metric_version = 2

[[outputs.influxdb_v3]]
  urls = ["http://influxdb3:8181"]
  token = "$INFLUX_DATABASE_TOKEN"
  database = "application_metrics"
~~~

Thay host/port theo network lab. Cấp token chỉ có quyền ghi database `application_metrics`.

### 15.5. Tạo metric tùy chỉnh

Inject `MeterRegistry`, tạo Timer cho thao tác `checkout.submit` và Counter cho `checkout.rejected`. Gửi một số request để có mẫu.

### 15.6. Kiểm tra kết quả

1. Xác nhận Telegraf scrape thành công trong log.
2. Xác nhận output plugin ghi thành công.
3. Query database `application_metrics` trong InfluxDB 3 bằng SQL.
4. Kiểm tra measurement, tag, field, timestamp và giá trị.
5. Thay đổi `metric_version` trong môi trường lab và so sánh layout; khôi phục version đã chọn sau thử nghiệm.

### 15.7. Thử direct Influx registry

Nếu muốn so sánh, thay Prometheus dependency bằng `micrometer-registry-influx`, cấu hình `api-version: v1` hoặc `v2` theo server. Với InfluxDB 3, thử compatibility endpoint trên database test và xác nhận log/write semantics. Không chạy cả direct registry và Telegraf scrape cho cùng meter khi chưa chủ ý kiểm tra duplicate.

### 15.8. Tiêu chí hoàn thành

- Ứng dụng expose metric endpoint hoặc gửi metric tới registry.
- Telegraf nhận/scrape được metric.
- InfluxDB nhận được point.
- Có thể phân biệt tag và field trong kết quả.
- Biết đường xuất nào dùng native v3 API và đường nào dùng compatibility API.
- Quan sát được lỗi khi backend/agent ngắt kết nối.

## 16. Bảng quyết định theo bối cảnh triển khai

| Bối cảnh | Cơ chế phù hợp | Lý do |
| --- | --- | --- |
| Một Spring Boot service, InfluxDB 1.x | InfluxMeterRegistry v1 | Ít thành phần, API v1 |
| Spring Boot, InfluxDB 2.x | InfluxMeterRegistry v2 | Org/bucket/token và push theo step |
| Spring Boot, InfluxDB 3, workload legacy | InfluxMeterRegistry qua v1/v2 compatibility | Giữ code cũ trong thời gian migration; phải test |
| Spring Boot, InfluxDB 3, cần native write | Prometheus scrape → Telegraf → outputs.influxdb_v3 | Telegraf dùng native v3 endpoint |
| Nhiều service và agent sidecar | StatsD Telegraf flavor | Gửi UDP cục bộ, tập trung routing ở agent |
| Nhiều exporter Prometheus | Telegraf Prometheus input | Scrape target tập trung và service discovery |
| Hệ thống đã dùng OpenTelemetry Collector | Micrometer OTLP → Collector → Influx bridge/exporter phù hợp | Giữ pipeline telemetry chung |
| Metric cần tính toàn vẹn như nghiệp vụ | Event/queue/database riêng; metrics chỉ quan sát | Registry không phải durable event log |

## 17. Câu hỏi tự kiểm tra

1. **Actuator và Micrometer khác nhau thế nào?** Actuator cung cấp instrumentation/endpoint vận hành của Spring Boot; Micrometer cung cấp facade và registry cho metrics.
2. **MeterRegistry làm gì?** Nhận meter và chuyển số đo tới backend theo registry implementation.
3. **Khi nào dùng Counter?** Khi đếm sự kiện tăng đơn điệu; dashboard thường quan tâm rate theo cửa sổ.
4. **Timer đã có count chưa?** Có; không cần Counter thứ hai cho cùng các sự kiện được đo thời gian.
5. **Gauge dùng cho gì?** Giá trị hiện tại như queue depth hoặc active connection count.
6. **`step` của Influx registry có nghĩa gì?** Chu kỳ publish aggregate, không phải sampling frequency của từng method.
7. **InfluxMeterRegistry hỗ trợ API nào?** API InfluxDB v1 và v2.
8. **InfluxMeterRegistry có native v3 write không?** Không; có thể dùng compatibility v1/v2 endpoint của InfluxDB 3.
9. **API write native của InfluxDB 3 là gì?** `/api/v3/write_lp`.
10. **StatsD truyền theo cách nào?** Thông thường qua UDP tới Telegraf `inputs.statsd`.
11. **Hạn chế lớn của UDP StatsD?** Không có acknowledgement/backpressure end-to-end nên datagram có thể mất.
12. **Telegraf Prometheus input làm gì?** Scrape endpoint exposition như `/actuator/prometheus` và chuyển thành metric nội bộ.
13. **Vì sao tránh user ID trong tag?** Mỗi giá trị mới có thể tạo series mới, làm cardinality tăng rất nhanh.
14. **Vì sao Timer và Counter có thể bị đếm trùng?** Timer đã xuất count của các lần timed event.
15. **Micrometer registry có phải durable queue không?** Không; không đảm bảo replay đầy đủ như message broker.
16. **Tại sao không mở `/actuator/prometheus` công khai?** Endpoint có thể tiết lộ cấu trúc, trạng thái và chi tiết nội bộ của ứng dụng.

## 18. Checklist trước khi triển khai

- [ ] Đã xác định InfluxDB 1.x, 2.x hay 3.x và API write sẽ dùng.
- [ ] Đã chọn direct Influx registry, StatsD hay Prometheus scrape.
- [ ] Đã kiểm tra property namespace theo Spring Boot version.
- [ ] Đã dùng BOM để khóa version Spring Boot/Micrometer tương thích.
- [ ] Đã chọn đúng Counter, Timer, Gauge hoặc DistributionSummary.
- [ ] Không đếm cùng một timed event bằng cả Timer và Counter.
- [ ] Tag chỉ chứa dimensions có cardinality được kiểm soát.
- [ ] Common tags được gắn trước khi meter đăng ký.
- [ ] Đã chọn step/scrape interval theo latency và tải.
- [ ] Đã cấu hình batch-size, compression và timeout phù hợp.
- [ ] Token chỉ có quyền ghi đúng database/bucket.
- [ ] TLS và management endpoint được bảo vệ.
- [ ] Nếu dùng StatsD, đã đánh giá UDP packet loss và Telegraf cache/reset.
- [ ] Nếu dùng Prometheus scrape, target/endpoint và service discovery đã được kiểm tra.
- [ ] Nếu dùng InfluxDB 3 compatibility API, đã thử batch failure/all-or-nothing.
- [ ] Nếu cần native v3 write, pipeline có Telegraf `outputs.influxdb_v3` hoặc bridge phù hợp.
- [ ] Có kiểm tra log exporter, Telegraf input/output và khoảng trống dữ liệu.
- [ ] Đã thử backend outage và xác định hành vi retry/loss.

## 19. Tài liệu tham khảo chính thức

- [Spring Boot Actuator — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): registry auto-configuration, common tags, exporter và Prometheus endpoint.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `management.influx.metrics.export.*`, `management.statsd.metrics.export.*`, `management.otlp.metrics.export.*`.
- [Micrometer — Influx](https://docs.micrometer.io/micrometer/reference/implementations/influx): InfluxMeterRegistry v1/v2, step, batch, compression và StatsD/Telegraf.
- [Micrometer — Meters](https://docs.micrometer.io/micrometer/reference/concepts/meters.html): meter primitives, identity và dimensions/tags.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): counter increment, rate và tránh đếm trùng với Timer/DistributionSummary.
- [Micrometer — StatsD](https://docs.micrometer.io/micrometer/reference/implementations/statsD): Telegraf flavor, UDP và StatsD registry.
- [Telegraf — StatsD Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/statsd/): service input, listener, gauge/counter/timing và cache/reset.
- [Telegraf — Prometheus Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/prometheus/): scrape endpoint, metric_version, labels/tags và service discovery.
- [Telegraf — Scrape Prometheus endpoints into InfluxDB 3](https://docs.influxdata.com/telegraf/v1/examples/scrape-prometheus/): cấu hình inputs.prometheus và outputs.influxdb_v3.
- [InfluxDB 3 Core — Compatibility APIs](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/): v1/v2 compatibility write, native v3 endpoint, authentication và all-or-nothing behavior.
- [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/write-data/): native write API và timestamp precision.

**Kết quả cần nhớ:** Micrometer định nghĩa cách đo; registry hoặc agent quyết định cách xuất. Direct InfluxMeterRegistry đơn giản cho API v1/v2; StatsD thuận tiện cho sidecar nhưng UDP có thể mất packet; Prometheus scrape cho phép Telegraf quản lý tập trung và ghi bằng native InfluxDB 3 output. Chọn meter đúng semantics, giữ tag cardinality thấp, đồng bộ step/scrape interval và kiểm thử lỗi export trước khi đưa vào production.
