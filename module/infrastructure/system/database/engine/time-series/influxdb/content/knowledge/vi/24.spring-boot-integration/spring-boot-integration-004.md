# Thiết kế dịch vụ ghi dữ liệu cảm biến theo lô

> **Chương:** Tích hợp Spring Boot  
> **Phạm vi:** Thiết kế một dịch vụ Spring Boot nhận readings từ nhiều cảm biến và ghi vào InfluxDB 2.x/InfluxDB Cloud (TSM) theo lô. Trọng tâm là Java client asynchronous WriteApi, cấu hình batch/retry, schema measurement-tag-field-time, vòng đời Spring bean, backpressure và bảo đảm dữ liệu khi ứng dụng khởi động lại. Các ví dụ dùng Java 17+ và InfluxDB Java client 2.x.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Thiết kế luồng tiếp nhận, kiểm tra, chuyển đổi và ghi nhiều readings trong một dịch vụ Spring Boot.
2. Phân biệt batch do API của ứng dụng gom với batch nội bộ của InfluxDB Java client.
3. Cấu hình một InfluxDBClient và một WriteApi dùng chung trong Spring application context.
4. Chọn batch size, flush interval, jitter, retry interval, retry buffer và giới hạn batch đầu vào.
5. Chọn measurement, tags, fields và timestamp ổn định cho dữ liệu cảm biến.
6. Hiểu ý nghĩa của asynchronous write: lời gọi trả về trước khi server xác nhận đã lưu.
7. Theo dõi WriteSuccessEvent, WriteRetriableErrorEvent, WriteErrorEvent và BackpressureEvent.
8. Flush và đóng WriteApi đúng thứ tự khi Spring Boot shutdown.
9. Chọn giữa async WriteApi, blocking write và durable message queue theo yêu cầu mất dữ liệu.
10. Kiểm thử batch writer, xử lý retry/idempotency và vận hành dịch vụ an toàn.

## 2. Chọn đúng InfluxDB client và phạm vi ví dụ

Bài này dùng **InfluxDB OSS 2.x hoặc InfluxDB Cloud (TSM)** với Java client `com.influxdb:influxdb-client-java`. Client này cung cấp InfluxDBClient, WriteApi, WriteApiBlocking và WriteOptions cho bucket/organization.

| Server | Client phù hợp | Cấu hình namespace |
|---|---|---|
| InfluxDB 1.x native | `org.influxdb:influxdb-java` | URL, username/password, database, retention policy |
| InfluxDB 2.x / Cloud TSM | `com.influxdb:influxdb-client-java` | URL, token, organization, bucket |
| InfluxDB 3 Core/Enterprise | `com.influxdb:influxdb3-java` | Host, database token, database |

Không dùng API của Java client v2 như thể InfluxDB 3 có bucket và organization. Nếu hệ thống đang dùng InfluxDB 3, chọn v3 client và thiết kế write path theo API của v3.

### 2.1. Phiên bản Java và Spring Boot

Java client 2.x phiên bản `8.0.0` yêu cầu JDK 17 trở lên. Ví dụ trong bài dùng trực tiếp core artifact `influxdb-client-java` và tự khai báo Spring beans; cách này không phụ thuộc module Spring integration tùy chọn.

Nếu sử dụng artifact bổ sung `com.influxdb:influxdb-client-java-spring`:

- Client 8.0.0 chuyển module Spring sang Spring Boot 4.x.
- Các bản 7.x trước đó được xây dựng với Spring Boot 3.x; kiểm tra release notes của đúng phiên bản trước khi ghép dependency.

Không nâng riêng module Spring lên 8.0.0 trong ứng dụng Boot 3.x mà không kiểm tra compatibility. Nếu chỉ cần ghi batch, core Java client và cấu hình bean thủ công là đủ.

### 2.2. Maven dependencies

~~~xml
<dependencies>
    <dependency>
        <groupId>com.influxdb</groupId>
        <artifactId>influxdb-client-java</artifactId>
        <version>8.0.0</version>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
</dependencies>
~~~

Nếu dùng Spring Boot parent/BOM, để BOM quản lý version của các starter Spring. Pin version InfluxDB client ở dependency management của dự án và nâng cấp theo release notes; tránh để nhiều version client cùng xuất hiện trong dependency tree.

Gradle:

~~~kotlin
dependencies {
    implementation("com.influxdb:influxdb-client-java:8.0.0")
    implementation("org.springframework.boot:spring-boot-starter-validation")
}
~~~

## 3. Kiến trúc dịch vụ ghi sensor theo lô

Một dịch vụ ingest điển hình có các bước:

1. Nhận readings từ REST, MQTT consumer hoặc message broker.
2. Kiểm tra sensor identity, timestamp, đơn vị đo và giới hạn giá trị.
3. Chuyển DTO thành InfluxDB Point có measurement, tags, fields và timestamp.
4. Đưa Point vào WriteApi singleton.
5. WriteApi gom nhiều points thành batch và gửi nền theo batch size hoặc flush interval.
6. Theo dõi write events, lỗi, retry và backpressure.

~~~mermaid
flowchart LR
    A["Sensors / Gateway"] --> B["Spring REST or Message Consumer"]
    B --> C["Validate readings"]
    C --> D["Map to InfluxDB Point"]
    D --> E["Singleton WriteApi"]
    E --> F["Client batch buffer"]
    F --> G["HTTP write batch"]
    G --> H["InfluxDB 2.x bucket"]
    E --> I["Write events / metrics"]
    I --> J["Logs and alerts"]
~~~

Điểm quan trọng: batch ở API và batch của client là hai lớp khác nhau. Một request có thể chứa 300 readings, nhưng WriteApi vẫn có thể chờ thêm readings từ request tiếp theo cho tới khi đủ batchSize hoặc hết flushInterval. Ngược lại, một request lớn có thể được chia thành nhiều batch nội bộ.

## 4. Hai cách gom batch

### 4.1. Batch ở tầng ứng dụng

API có thể nhận một danh sách readings:

~~~json
[
  {
    "site": "plant-a",
    "sensorId": "s-17",
    "observedAt": "2026-12-07T08:00:00Z",
    "temperatureC": 28.4,
    "humidityPct": 62.1
  },
  {
    "site": "plant-a",
    "sensorId": "s-18",
    "observedAt": "2026-12-07T08:00:00Z",
    "temperatureC": 27.9,
    "humidityPct": 63.0
  }
]
~~~

Ứng dụng kiểm tra cả danh sách, chuyển thành Point rồi gửi một lần cho WriteApi. Giới hạn kích thước request để tránh một HTTP request quá lớn chiếm heap hoặc làm tăng thời gian validation.

### 4.2. Batch bên trong WriteApi

WriteApi là asynchronous, non-blocking và dùng background threads. Mỗi lần gọi `writePoint()` hoặc `writePoints()` đưa dữ liệu vào pipeline của client; WriteOptions quyết định khi nào buffer được gửi.

Các ngưỡng thường gặp:

- Đủ số points theo `batchSize`.
- Đạt `flushInterval` tính bằng milliseconds.
- Ứng dụng chủ động gọi `flush()`.
- Ứng dụng đóng WriteApi khi shutdown.

WriteApi được thiết kế để dùng như singleton trong ứng dụng. Không tạo một WriteApi mới cho mỗi HTTP request hoặc mỗi sensor reading.

### 4.3. Chọn cách nào?

| Tình huống | Thiết kế |
|---|---|
| Gateway gửi 100–500 readings mỗi request | Validate request batch, sau đó gửi points vào WriteApi singleton |
| Mỗi sensor gửi một request nhỏ liên tục | Gửi từng Point vào WriteApi; client tự gom batch nền |
| Consumer đọc Kafka/RabbitMQ theo batch | Đọc một nhóm message, ghi batch đồng bộ hoặc dùng cơ chế xác nhận sau khi có kết quả ghi |
| Dữ liệu không được mất khi process restart | Durable broker/outbox trước InfluxDB; không chỉ dựa vào buffer RAM của WriteApi |
| Lưu lượng thấp, cần nhận lỗi ngay trong luồng gọi | WriteApiBlocking hoặc API đồng bộ phù hợp |

Không cần xây một queue trong RAM thứ hai nếu WriteApi batching đã đáp ứng yêu cầu. Nếu tự tạo queue, phải đặt giới hạn kích thước, chính sách đầy queue, shutdown drain và cách xử lý khi InfluxDB ngừng hoạt động.

## 5. Thiết kế schema cho sensor readings

Ví dụ schema:

| Thành phần | Giá trị | Lý do |
|---|---|---|
| Measurement | `sensor_reading` | Nhóm các readings cùng loại |
| Tag `site` | `plant-a` | Lọc theo nhà máy/khu vực |
| Tag `sensor_id` | `s-17` | Lọc hoặc nhóm theo cảm biến |
| Field `temperature_c` | `28.4` | Giá trị nhiệt độ |
| Field `humidity_pct` | `62.1` | Giá trị độ ẩm |
| Timestamp | Thời điểm sensor quan sát | Phản ánh thời gian đo, không phải thời điểm server nhận |

Line protocol tương ứng:

~~~text
sensor_reading,site=plant-a,sensor_id=s-17 temperature_c=28.4,humidity_pct=62.1 1796630400000
~~~

Ví dụ timestamp cuối dòng dùng millisecond precision. Khi ghi qua API, phải chỉ định precision tương ứng; nếu timestamp được biểu diễn dưới dạng Instant trong Point, chọn WritePrecision phù hợp.

### 5.1. Chọn tags có cardinality kiểm soát được

Tags là dimensions dùng để lọc và nhóm. Các tag phù hợp thường là:

- site, building, line, room hoặc zone.
- sensor_id nếu số thiết bị là tập inventory có giới hạn.
- sensor_type hoặc model nếu có số lượng giá trị hữu hạn.

Tránh dùng request_id, event_uuid, raw timestamp, random value hoặc một giá trị duy nhất cho mỗi reading làm tag. Những tag có giá trị mới liên tục làm tăng series cardinality.

### 5.2. Fields là giá trị đo

Fields chứa dữ liệu đo và trạng thái:

- temperature_c: float.
- humidity_pct: float.
- battery_v: float.
- signal_strength_dbm: integer/float.
- alarm_state: boolean.

Giữ kiểu dữ liệu của một field ổn định trong cùng measurement. Ví dụ `temperature_c` không nên có lúc là float, lúc là chuỗi `"28.4"`; schema conflict có thể khiến write bị từ chối.

### 5.3. Timestamp phải là thời điểm quan sát

Nếu gateway gửi timestamp của sensor, dùng timestamp đó. Không thay bằng thời điểm API nhận request nếu mục tiêu là phân tích thời gian đo. Đồng bộ đồng hồ thiết bị/gateway bằng NTP hoặc cơ chế time sync phù hợp.

Chọn precision thô nhất vẫn giữ được độ chính xác nghiệp vụ:

| Độ chính xác của sensor | WritePrecision gợi ý |
|---|---|
| Một lần đo mỗi giây | S |
| Timestamp đến milliseconds | MS |
| Timestamp đến microseconds | US |
| Timestamp đến nanoseconds | NS |

Không gửi timestamp nanoseconds nếu sensor chỉ có milliseconds. Precision cao hơn không tạo thêm độ chính xác thật và có thể làm tăng payload.

### 5.4. Duplicate point và retry

InfluxDB xác định một point theo measurement, tag set và timestamp. Nếu cùng identity được ghi lại:

- Field keys trùng sẽ nhận giá trị mới.
- Field keys khác được hợp nhất vào field set hiện có.

Do đó, retry cùng reading với measurement/tag/timestamp ổn định có thể idempotent cho các field tương ứng. Nếu sensor có thể phát nhiều readings khác nhau trong cùng millisecond, hãy dùng precision phù hợp hơn hoặc một timestamp thực sự phân biệt được các phép đo; không thêm UUID tag một cách máy móc vì nó làm cardinality tăng.

## 6. Cấu hình Spring Boot bên ngoài source code

Không hard-code URL, token, organization hoặc bucket trong Java class. Dùng application YAML và environment variables để cùng một binary chạy được ở local, staging và production.

~~~yaml
app:
  influx:
    url: ${INFLUX_URL:http://localhost:8086}
    token: ${INFLUX_TOKEN}
    org: ${INFLUX_ORG}
    bucket: ${INFLUX_BUCKET}
    batch-size: 1000
    flush-interval: 1s
    jitter-interval: 250ms
    retry-interval: 5s
    max-retries: 5
    max-retry-delay: 125s
    max-retry-time: 180s
    buffer-limit: 10000
    max-request-points: 500
~~~

Các giá trị ví dụ:

| Property | Giá trị | Ý nghĩa |
|---|---:|---|
| url | localhost:8086 | Base URL InfluxDB 2.x |
| token | từ secret store | API token có quyền ghi vào bucket |
| org | factory-ops | Organization |
| bucket | factory-raw | Bucket đích |
| batch-size | 1000 | Số points tối đa trong một batch client trước khi flush |
| flush-interval | 1s | Thời gian tối đa chờ batch được gửi |
| jitter-interval | 250ms | Random hóa thời điểm flush để tránh nhiều instance flush đồng thời |
| retry-interval | 5s | Khoảng retry cơ sở nếu server không gửi Retry-After |
| max-retries | 5 | Số lần retry tối đa theo cấu hình client |
| max-retry-delay | 125s | Trần delay giữa các lần retry |
| max-retry-time | 180s | Thời gian retry tối đa |
| buffer-limit | 10000 | Giới hạn retry buffer của client |
| max-request-points | 500 | Giới hạn batch đầu vào của API ứng dụng |

Các giá trị trên là điểm khởi đầu cho lab và cần benchmark theo kích thước point, throughput, network và latency server. Không coi batchSize 1000 là tối ưu cho mọi hệ thống.

### 6.1. Environment variables cho production

Ví dụ shell:

~~~bash
export INFLUX_URL="https://influx.example.internal:8086"
export INFLUX_TOKEN="token-from-secret-manager"
export INFLUX_ORG="factory-ops"
export INFLUX_BUCKET="factory-raw"
~~~

Trong Kubernetes, Docker Compose hoặc nền tảng cloud, lấy token từ secret mechanism của nền tảng. Không commit token vào Git, không đưa vào image build arguments và không ghi token vào application logs.

## 7. Bind cấu hình và tạo InfluxDB beans

Spring Boot nên bind nhóm cấu hình InfluxDB vào một type có kiểm tra hợp lệ. Điều này giúp phát hiện thiếu URL, token, organization, bucket hoặc batch size sai ngay lúc startup thay vì đợi tới khi có sensor gửi dữ liệu.

### 7.1. Configuration properties

~~~java
import java.time.Duration;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.influx")
public record InfluxProperties(
    @NotBlank String url,
    @NotBlank String token,
    @NotBlank String org,
    @NotBlank String bucket,
    @Min(1) int batchSize,
    @NotNull Duration flushInterval,
    @NotNull Duration jitterInterval,
    @NotNull Duration retryInterval,
    @Min(0) int maxRetries,
    @NotNull Duration maxRetryDelay,
    @NotNull Duration maxRetryTime,
    @Min(1) int bufferLimit,
    @Min(1) int maxRequestPoints
) {
    public InfluxProperties {
        if (flushInterval != null
            && (flushInterval.isZero() || flushInterval.isNegative())) {
            throw new IllegalArgumentException("flushInterval must be positive");
        }
        if (jitterInterval != null && jitterInterval.isNegative()) {
            throw new IllegalArgumentException("jitterInterval must not be negative");
        }
        if (retryInterval != null
            && (retryInterval.isZero() || retryInterval.isNegative())) {
            throw new IllegalArgumentException("retryInterval must be positive");
        }
        if (maxRetryDelay != null
            && (maxRetryDelay.isZero() || maxRetryDelay.isNegative())) {
            throw new IllegalArgumentException("maxRetryDelay must be positive");
        }
        if (maxRetryTime != null
            && (maxRetryTime.isZero() || maxRetryTime.isNegative())) {
            throw new IllegalArgumentException("maxRetryTime must be positive");
        }
    }

    public int flushIntervalMillis() {
        return Math.toIntExact(flushInterval.toMillis());
    }

    public int jitterIntervalMillis() {
        return Math.toIntExact(jitterInterval.toMillis());
    }

    public int retryIntervalMillis() {
        return Math.toIntExact(retryInterval.toMillis());
    }

    public int maxRetryDelayMillis() {
        return Math.toIntExact(maxRetryDelay.toMillis());
    }

    public int maxRetryTimeMillis() {
        return Math.toIntExact(maxRetryTime.toMillis());
    }
}
~~~

Spring Boot hỗ trợ bind `Duration` từ YAML như `1s`, `250ms` và `5s`. Dùng `Math.toIntExact()` để phát hiện giá trị milliseconds vượt miền int mà WriteOptions nhận, thay vì âm thầm tràn số.

### 7.2. Tạo client và WriteApi một lần

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.InfluxDBClientOptions;
import com.influxdb.client.WriteOptions;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxConfiguration {

    @Bean(destroyMethod = "close")
    InfluxDBClient influxDBClient(InfluxProperties properties) {
        InfluxDBClientOptions options = InfluxDBClientOptions.builder()
            .url(properties.url())
            .authenticateToken(properties.token().toCharArray())
            .org(properties.org())
            .bucket(properties.bucket())
            .build();

        return InfluxDBClientFactory.create(options);
    }

    @Bean
    WriteOptions sensorWriteOptions(InfluxProperties properties) {
        return WriteOptions.builder()
            .batchSize(properties.batchSize())
            .flushInterval(properties.flushIntervalMillis())
            .jitterInterval(properties.jitterIntervalMillis())
            .retryInterval(properties.retryIntervalMillis())
            .maxRetries(properties.maxRetries())
            .maxRetryDelay(properties.maxRetryDelayMillis())
            .maxRetryTime(properties.maxRetryTimeMillis())
            .bufferLimit(properties.bufferLimit())
            .build();
    }

    @Bean(destroyMethod = "close")
    SensorWriteChannel sensorWriteChannel(
        InfluxDBClient client,
        WriteOptions sensorWriteOptions
    ) {
        return new SensorWriteChannel(client.makeWriteApi(sensorWriteOptions));
    }
}
~~~

Client được cấu hình một lần với URL, token, organization và bucket mặc định. `makeWriteApi(WriteOptions)` tạo asynchronous WriteApi; không gọi factory trong controller hoặc service cho từng request.

Spring quản lý hai bean có quan hệ phụ thuộc: SensorWriteChannel được tạo từ InfluxDBClient. Khi context shutdown, channel được đóng trước client mà nó sử dụng. Channel sẽ flush buffer trước rồi đóng background threads.

### 7.3. Vì sao không dùng @Value cho từng trường?

`@Value` phù hợp với một vài property đơn lẻ. Với một nhóm cấu hình gồm URL, token, bucket, batch size, flush interval và retry policy, `@ConfigurationProperties` có lợi thế:

- Bind cấu hình có cấu trúc vào một type.
- Dùng validation annotations để fail fast.
- Dùng Duration thay cho tự parse chuỗi milliseconds.
- Dễ override theo profile hoặc environment variables.

## 8. Quản lý WriteApi và write events

WriteApi chạy background threads và trả về trước khi InfluxDB xác nhận batch đã được ghi. Vì vậy, service cần quan sát các event thay vì chỉ kiểm tra exception ngay tại dòng `writePoint()`.

### 8.1. Wrapper có lifecycle rõ ràng

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;

import com.influxdb.client.WriteApi;
import com.influxdb.client.write.Point;
import com.influxdb.client.write.events.BackpressureEvent;
import com.influxdb.client.write.events.WriteErrorEvent;
import com.influxdb.client.write.events.WriteRetriableErrorEvent;
import com.influxdb.client.write.events.WriteSuccessEvent;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SensorWriteChannel implements AutoCloseable {

    private static final Logger log =
        LoggerFactory.getLogger(SensorWriteChannel.class);

    private final WriteApi writeApi;
    private final AtomicBoolean closed = new AtomicBoolean(false);

    public SensorWriteChannel(WriteApi writeApi) {
        this.writeApi = writeApi;

        writeApi.listenEvents(WriteSuccessEvent.class, event ->
            log.debug("InfluxDB sensor batch write succeeded"));

        writeApi.listenEvents(WriteRetriableErrorEvent.class, event ->
            log.warn(
                "InfluxDB write will retry after {} ms",
                event.getRetryInterval(),
                event.getThrowable()
            ));

        writeApi.listenEvents(WriteErrorEvent.class, event ->
            log.error("InfluxDB write failed permanently", event.getThrowable()));

        writeApi.listenEvents(BackpressureEvent.class, event ->
            log.error(
                "InfluxDB write backpressure: {}",
                event.getReason()
            ));
    }

    public void writePoints(List<Point> points) {
        if (closed.get()) {
            throw new IllegalStateException("SensorWriteChannel is closed");
        }
        if (points == null || points.isEmpty()) {
            return;
        }
        writeApi.writePoints(points);
    }

    public void flush() {
        if (!closed.get()) {
            writeApi.flush();
        }
    }

    @Override
    public void close() {
        if (!closed.compareAndSet(false, true)) {
            return;
        }

        try {
            writeApi.flush();
        } finally {
            writeApi.close();
        }
    }
}
~~~

Các event có ý nghĩa khác nhau:

| Event | Ý nghĩa vận hành |
|---|---|
| WriteSuccessEvent | Server đã trả response thành công cho một write operation/batch |
| WriteRetriableErrorEvent | Lỗi có thể retry; event chứa exception và retry interval |
| WriteErrorEvent | Lỗi ghi không được xử lý bằng retry strategy hiện tại |
| BackpressureEvent | Producer phát dữ liệu nhanh hơn khả năng xử lý hoặc client có quá nhiều batches |

Không ghi token, authorization header hoặc toàn bộ payload cảm biến vào logs. Log batch ID nội bộ, số points, bucket và exception metadata cần thiết để điều tra.

### 8.2. Flush khác close

- `flush()` yêu cầu client gửi các writes còn đang chờ trong buffer.
- `close()` đóng các background threads của asynchronous WriteApi.

Khi shutdown, gọi flush trước close. Flush yêu cầu client gửi dữ liệu đang chờ nhưng không cung cấp synchronous acknowledgement riêng cho từng reading; tiếp tục theo dõi WriteSuccessEvent nếu cần biết server đã trả thành công. Đóng WriteApi mà không có bước flush tường minh không nên được coi là bằng chứng mọi reading đang chờ đã được gửi.

## 9. Chuyển SensorReading thành Point

DTO nên giữ timestamp gốc và giá trị đo có kiểu rõ ràng:

~~~java
import java.time.Instant;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record SensorReading(
    @NotBlank String site,
    @NotBlank String sensorId,
    @NotNull Instant observedAt,
    @NotNull Double temperatureC,
    @NotNull Double humidityPct
) {}
~~~

Mapper:

~~~java
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;

import org.springframework.stereotype.Component;

@Component
public final class SensorPointMapper {

    public Point toPoint(SensorReading reading) {
        if (reading == null) {
            throw new IllegalArgumentException("reading must not be null");
        }
        if (reading.site() == null || reading.site().isBlank()
            || reading.sensorId() == null || reading.sensorId().isBlank()) {
            throw new IllegalArgumentException("site and sensorId are required");
        }
        if (reading.observedAt() == null) {
            throw new IllegalArgumentException("observedAt is required");
        }
        if (reading.temperatureC() == null
            || !Double.isFinite(reading.temperatureC())) {
            throw new IllegalArgumentException("temperatureC must be finite");
        }
        if (reading.humidityPct() == null
            || !Double.isFinite(reading.humidityPct())) {
            throw new IllegalArgumentException("humidityPct must be finite");
        }

        return Point.measurement("sensor_reading")
            .addTag("site", reading.site())
            .addTag("sensor_id", reading.sensorId())
            .addField("temperature_c", reading.temperatureC())
            .addField("humidity_pct", reading.humidityPct())
            .time(reading.observedAt(), WritePrecision.MS)
            .build();
    }
}
~~~

Ví dụ chọn `WritePrecision.MS` vì gateway phát timestamp đến milliseconds. Nếu dữ liệu nguồn thực sự có microseconds/nanoseconds, chọn precision tương ứng. Giữ precision nhất quán giữa các writer cùng measurement.

Point builder xử lý việc mã hóa line protocol. Tránh tự nối chuỗi tags/fields từ dữ liệu người dùng; ký tự dấu phẩy, dấu cách, dấu bằng và dấu nháy cần được escape đúng quy tắc line protocol.

## 10. Dịch vụ nhận và gửi một batch

~~~java
import java.util.List;

import com.influxdb.client.write.Point;

import org.springframework.stereotype.Service;

@Service
public class SensorBatchWriter {

    private final SensorWriteChannel channel;
    private final SensorPointMapper mapper;
    private final InfluxProperties properties;

    public SensorBatchWriter(
        SensorWriteChannel channel,
        SensorPointMapper mapper,
        InfluxProperties properties
    ) {
        this.channel = channel;
        this.mapper = mapper;
        this.properties = properties;
    }

    public void writeBatch(List<SensorReading> readings) {
        if (readings == null || readings.isEmpty()) {
            return;
        }

        if (readings.size() > properties.maxRequestPoints()) {
            throw new IllegalArgumentException(
                "Batch exceeds max-request-points: "
                    + properties.maxRequestPoints()
            );
        }

        List<Point> points = readings.stream()
            .map(mapper::toPoint)
            .toList();

        channel.writePoints(points);
    }
}
~~~

`writePoints(points)` đưa danh sách vào asynchronous WriteApi. Phương thức có thể trả về trước khi batch được gửi hoặc được server xác nhận. Nếu mapping một reading thất bại, ví dụ NaN hoặc thiếu timestamp, cả batch có thể bị từ chối trước khi được gửi; với yêu cầu xử lý partial success, cần tách validation từng record và báo lại các record không hợp lệ.

### 10.1. Controller nhận batch

~~~java
import java.util.List;

import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/sensor-readings")
public class SensorReadingController {

    private final SensorBatchWriter writer;

    public SensorReadingController(SensorBatchWriter writer) {
        this.writer = writer;
    }

    @PostMapping("/batch")
    public ResponseEntity<Void> ingest(
        @RequestBody
        @Valid
        List<@Valid SensorReading> readings
    ) {
        writer.writeBatch(readings);
        return ResponseEntity.accepted().build();
    }
}
~~~

HTTP 202 ở ví dụ này chỉ có nghĩa ứng dụng đã nhận và đưa dữ liệu vào write pipeline trong bộ nhớ. Nó **không** có nghĩa InfluxDB đã xác nhận lưu thành công. Nếu hợp đồng API hứa rằng dữ liệu đã được lưu bền vững ngay khi trả response, dùng blocking write hoặc ghi vào durable queue/outbox trước khi xác nhận.

## 11. Chọn batch size, flush interval và retry policy

### 11.1. Default của Java client

Tài liệu Java client 2.x 8.0.0 mô tả WriteOptions mặc định:

| Option | Default | Vai trò |
|---|---:|---|
| batchSize | 1000 points | Số points gom trước khi gửi |
| flushInterval | 1000 ms | Thời gian tối đa chờ batch flush |
| retryInterval | 5000 ms | Khoảng retry nếu server không trả Retry-After |
| jitterInterval | 0 ms | Độ lệch ngẫu nhiên của flush interval |
| bufferLimit | 10000 points | Số points trong retry buffer |
| maxRetries | 5 | Số lần retry tối đa |
| maxRetryDelay | 125000 ms | Delay retry tối đa |
| maxRetryTime | 180000 ms | Tổng thời gian retry tối đa |
| exponentialBase | 2 | Cơ số tăng thời gian chờ giữa các lần retry |
| backpressure strategy | DROP_OLDEST | Chính sách khi buffer bị tràn |
| captureBackpressureData | false | Mặc định không đính kèm các line bị ảnh hưởng vào event |
| concatMapPrefetch | 2 | Số batch upstream được prefetch |

Default phù hợp để bắt đầu thử nghiệm và tương thích với cấu hình batching phổ biến của Telegraf. Nó không phải giá trị tối ưu cho mọi tốc độ ingest.

### 11.2. Batch size ảnh hưởng gì?

Batch lớn hơn:

- Giảm số HTTP requests trên cùng số points.
- Giảm overhead kết nối, request headers và xử lý mỗi request.
- Tăng bộ nhớ cần giữ cho batch.
- Có thể làm tăng thời gian chờ trước khi một batch đủ số lượng.
- Khi một batch lỗi, phạm vi dữ liệu cần retry lớn hơn.

Batch nhỏ hơn:

- Dữ liệu có thể được gửi sớm hơn khi lưu lượng thấp.
- Tăng số requests và overhead mạng.
- Có thể làm giảm throughput ở tải cao.

Tài liệu tối ưu write cho InfluxDB OSS 2.x khuyến nghị khoảng **5000 dòng line protocol mỗi request** như một điểm tham chiếu. Java client mặc định batch 1000 points. Hãy benchmark 1000, 2000 và 5000 trên kích thước point, network và server thực tế; đo throughput, p95 latency, heap và retry rate.

### 11.3. Flush interval và jitter

Nếu batch chưa đạt batchSize, flushInterval vẫn giúp dữ liệu không nằm mãi trong buffer. Ví dụ flushInterval 1000 ms cho phép batch nhỏ được gửi sau khoảng chờ tối đa tương ứng.

jitterInterval thêm độ lệch ngẫu nhiên vào thời điểm flush. Khi hàng chục service instance cùng khởi động và cùng nhận dữ liệu, jitter giảm khả năng tất cả cùng flush tại một thời điểm, tránh tạo write spike đồng bộ.

### 11.4. Retry không phải durable queue

Retry buffer của Java client là bộ đệm trong tiến trình. Nó hỗ trợ khôi phục lỗi mạng tạm thời hoặc server quá tải, nhưng:

- Không phải persistent disk queue.
- Không bảo đảm dữ liệu còn lại sau process crash hoặc container bị xóa.
- Có giới hạn bufferLimit.
- Khi buffer tràn, chính sách backpressure quyết định điểm nào bị loại hoặc báo lỗi.

Với default DROP_OLDEST, dữ liệu cũ nhất trong buffer có thể bị loại khi quá tải. Nếu sensor readings là dữ liệu không được mất, phải theo dõi BackpressureEvent và dùng durable queue/outbox ở phía trước.

### 11.5. Retry-After và exponential backoff

Client tôn trọng header Retry-After nếu server cung cấp. Khi không có header đó, retryInterval, maxRetryDelay, maxRetryTime, maxRetries và exponentialBase điều khiển retry strategy. Exponential backoff tránh gửi lại liên tục trong lúc server đang quá tải.

Không tự thêm vòng lặp retry vô hạn bên ngoài WriteApi mà không có giới hạn. Hai lớp retry độc lập có thể nhân số request, làm tăng tải và khiến cùng một batch bị gửi lặp nhiều lần.

## 12. Chọn mức bảo đảm giao nhận

### 12.1. Asynchronous WriteApi

Phù hợp khi:

- Throughput cao.
- Chấp nhận ghi nền và quan sát kết quả qua events.
- Có thể chấp nhận rủi ro mất dữ liệu đang ở RAM khi process dừng đột ngột, hoặc có durable queue ở phía trước.

Gọi `writePoints()` chỉ đưa dữ liệu vào pipeline client; không phải synchronous acknowledgement từ InfluxDB.

### 12.2. Blocking WriteApi

Khi cần biết kết quả ghi trong luồng gọi, dùng `WriteApiBlocking`:

~~~java
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.write.Point;

public void writeBatchAndWait(
    InfluxDBClient client,
    List<Point> points
) {
    WriteApiBlocking writeApi = client.getWriteApiBlocking();
    writeApi.writePoints(points);
}
~~~

`writePoints(points)` của blocking API chờ request hoàn tất và ném exception nếu server trả lỗi. Client gốc vẫn được Spring quản lý; không tạo client mới cho mỗi batch.

Khác với asynchronous WriteApi, blocking API gửi danh sách points trực tiếp trong request và không dùng batch buffer, flush jitter hoặc backpressure pipeline của WriteApi. Ứng dụng/consumer phải tự giới hạn kích thước danh sách, concurrency và retry ở tầng gọi.

Blocking write phù hợp với worker thread đọc message broker theo batch, vì consumer có thể chỉ xác nhận/commit message sau khi write thành công. Không gọi blocking write trên event loop hoặc request thread có yêu cầu latency thấp nếu tải có thể kéo dài.

### 12.3. Durable queue hoặc outbox

Với dữ liệu cảm biến quan trọng, kiến trúc nên là:

~~~mermaid
flowchart LR
    A["Sensor gateway"] --> B["Spring ingest API"]
    B --> C["Durable broker / outbox"]
    C --> D["Batch consumer"]
    D --> E["WriteApiBlocking"]
    E --> F["InfluxDB bucket"]
    E -->|success| G["Commit broker offset"]
    E -->|failure| H["Retry / dead-letter"]
~~~

Consumer lấy một nhóm message, chuyển thành Points, gọi blocking write và chỉ commit offset sau khi server xác nhận thành công. Nếu ghi thành công nhưng commit offset thất bại, message có thể được xử lý lại; stable point identity giúp hạn chế tác động của duplicate writes.

InfluxDB và broker không tham gia cùng một distributed transaction trong mô hình này. Thiết kế phải chấp nhận at-least-once delivery, retry có giới hạn và xử lý duplicate. Nếu cần exactly-once end-to-end, phải có cơ chế idempotency/transaction ở tầng nghiệp vụ; không thể suy ra exactly-once chỉ từ WriteApi.

## 13. Backpressure và kiểm soát quá tải

Backpressure xảy ra khi ứng dụng tạo points nhanh hơn client hoặc server có thể xử lý. Java client phát BackpressureEvent với các reason như:

- FAST_EMITTING: points được đưa vào nhanh hơn tốc độ downstream tiêu thụ.
- TOO_MUCH_BATCHES: server không xử lý kịp số batches được gửi.

Khi thấy backpressure tăng:

1. Kiểm tra tốc độ ingest và tốc độ flush thực tế.
2. Kiểm tra latency, HTTP status, retry count và server load.
3. Kiểm tra batchSize, flushInterval và bufferLimit.
4. Giới hạn concurrency hoặc tốc độ consumer.
5. Tăng capacity của InfluxDB/network nếu bottleneck nằm ở server.
6. Dùng durable broker để giữ message khi writer phải tạm dừng.

Không giải quyết backpressure bằng cách tăng bufferLimit vô hạn. Buffer lớn chỉ trì hoãn thời điểm quá tải biểu hiện; nó không làm server xử lý nhanh hơn và có thể làm heap tăng mạnh.

### 13.1. Tách giới hạn API và giới hạn client

`max-request-points` giới hạn số readings trong một request ứng dụng. `batchSize` điều khiển số points trong một batch nội bộ của WriteApi. Hai giá trị không cần bằng nhau:

- Request tối đa 500 readings có thể được nhận thường xuyên.
- WriteApi batchSize 1000 có thể gom readings từ nhiều requests trước khi gửi.
- Nếu một request có 3000 readings, API nên chia nhỏ hoặc từ chối theo giới hạn thay vì tạo một object graph quá lớn.

### 13.2. Chọn chính sách overflow theo yêu cầu dữ liệu

Default Java client dùng DROP_OLDEST. Chính sách này có thể hợp với dashboard metrics chỉ cần dữ liệu mới nhất, nhưng không phù hợp với telemetry cần lưu đầy đủ.

Nếu cần giữ mọi reading:

- Đưa readings vào broker hoặc persistent spool trước.
- Dùng consumer có thể pause khi InfluxDB quá tải.
- Theo dõi lag/oldest message age.
- Retry có backoff và dead-letter các record không hợp lệ.
- Chỉ xóa/commit message sau khi có xác nhận ghi phù hợp với hợp đồng.

Không xem retry buffer RAM của client như một queue bền vững.

## 14. Idempotency, ordering và dữ liệu đến trễ

### 14.1. Stable point identity

Với schema `sensor_reading`, identity của một reading gồm:

- Measurement `sensor_reading`.
- Tag set `site` và `sensor_id`.
- Timestamp `observedAt`.

Khi retry cùng reading, giữ nguyên ba phần này. InfluxDB sẽ cập nhật field keys trùng và hợp nhất field keys khác. Điều này hữu ích khi broker gửi lại message sau khi consumer chưa kịp commit offset.

### 14.2. Nhiều readings cùng timestamp

Nếu một sensor có thể phát hai readings trong cùng millisecond:

- Dùng timestamp precision cao hơn nếu nguồn có precision đó.
- Hoặc xác định quy tắc gom/aggregate tại gateway trước khi ghi.
- Chỉ thêm tag phân biệt nếu đó là dimension có cardinality kiểm soát và cần thiết cho truy vấn.

Không thêm một UUID ngẫu nhiên vào tag set cho mỗi reading chỉ để tránh duplicate. Điều đó làm mỗi reading thành một series mới và gây tăng cardinality.

### 14.3. Ordering không được bảo đảm bởi nhiều producer

Khi nhiều request hoặc nhiều consumer đồng thời ghi cho cùng sensor, thứ tự đến server có thể khác thứ tự quan sát. Dùng timestamp từ sensor làm mốc thời gian nghiệp vụ và không dựa vào thứ tự HTTP arrival để dựng lại timeline.

Nếu có quy tắc nghiệp vụ cần tuần tự hóa theo sensor, partition message broker theo sensor_id hoặc dùng keyed worker để giữ ordering ở tầng ứng dụng.

## 15. Retention, bucket và quyền ghi

Bucket đích cần được tạo trước hoặc được provision bởi quy trình quản trị. Ứng dụng ingest thông thường không cần quyền tạo bucket hoặc organization.

### 15.1. Chọn retention cho raw sensor data

Ví dụ:

| Bucket | Nội dung | Retention ví dụ |
|---|---|---:|
| factory-raw | Readings cảm biến độ phân giải gốc | 30 ngày |
| factory-rollup | Dữ liệu tổng hợp theo 5 phút/1 giờ | 1 năm |

Retention phải đáp ứng yêu cầu nghiệp vụ, điều tra sự cố và thời gian outage tối đa dự kiến. Nếu broker có thể giữ message 7 ngày khi InfluxDB gián đoạn, raw bucket cần retention đủ dài để vẫn còn dữ liệu tham chiếu và backfill sau khi hệ thống phục hồi.

Downsampling/rollup là một pipeline riêng. Không giảm retention raw trước khi xác minh dữ liệu tổng hợp đã được ghi và kiểm tra được.

### 15.2. Token chỉ có quyền cần thiết

Tạo token write-only trên bucket đích cho service ingest. Nếu ứng dụng không query, không cấp read permission. Tách token giữa development, staging và production để có thể rotate hoặc thu hồi độc lập.

Đặt token trong secret manager, Kubernetes Secret hoặc environment injection. Không đưa token vào source code, Docker image, request logs hay exception messages.

### 15.3. TLS và network

Production nên dùng HTTPS/TLS và xác minh certificate chain. Mở outbound route từ Spring Boot tới InfluxDB endpoint; nếu dùng proxy, kiểm tra timeout và connection policy. Không tắt certificate validation để xử lý hostname mismatch hoặc CA chưa tin cậy.

## 16. Quan sát và vận hành dịch vụ

Không chỉ đo số lần gọi controller thành công. Với async WriteApi, cần quan sát cả write events và tuổi của dữ liệu đang chờ.

Các metric nên theo dõi:

| Metric | Mục đích |
|---|---|
| sensor_readings_received_total | Số readings ứng dụng nhận |
| sensor_readings_rejected_total | Số readings bị validation từ chối |
| influx_write_success_events_total | Số write success events |
| influx_write_retriable_errors_total | Số lỗi được retry |
| influx_write_errors_total | Số lỗi ghi không retry được |
| influx_write_backpressure_total | Số backpressure events |
| sensor_batch_points | Số points trong mỗi request batch |
| sensor_queue_depth | Số messages còn trong durable queue |
| sensor_oldest_pending_age | Tuổi của message cũ nhất chưa ghi |
| sensor_write_latency | Thời gian từ lúc nhận reading tới lúc xác nhận ghi |

Với WriteApi asynchronous, WriteSuccessEvent là tín hiệu server đã xác nhận batch thành công. Không dùng thời điểm writePoints() trả về làm thời điểm ghi thành công.

### 16.1. Cảnh báo gợi ý

- BackpressureEvent tăng liên tục.
- Retry rate tăng hoặc có nhiều WriteErrorEvent.
- Durable queue lag tăng nhanh hoặc oldest pending age vượt SLA.
- Tốc độ readings nhận vào cao hơn tốc độ write thành công trong một khoảng dài.
- Batch flush latency tăng hoặc service heap tiến gần giới hạn.
- Bucket gần hết retention/dung lượng theo chính sách vận hành.

### 16.2. Shutdown và rolling deployment

Trong rolling deployment:

1. Ngừng nhận request mới hoặc tạm dừng consumer.
2. Chờ các request/worker đang xử lý hoàn tất.
3. Gọi flush trên WriteApi.
4. Đóng WriteApi để dừng background threads.
5. Để Spring đóng InfluxDBClient sau khi channel đã đóng.
6. Với durable broker, chỉ commit những message đã được ghi theo hợp đồng.

Spring gọi destroy method của bean phụ thuộc trước bean mà nó phụ thuộc. Vì SensorWriteChannel được tạo từ InfluxDBClient, destroyMethod của channel có thể flush/close WriteApi trước khi client đóng.

Không giả định shutdown hook luôn có đủ thời gian chạy: orchestrator có thể kill process khi hết termination grace period. Durable queue/outbox là lớp bảo vệ khi process dừng đột ngột.

## 17. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| 401 Unauthorized | Token sai, hết hạn hoặc bị thu hồi | Kiểm tra secret source và rotate token |
| 403 Forbidden | Token hợp lệ nhưng thiếu write permission | Cấp quyền write đúng bucket |
| 404 bucket/org not found | Sai tên bucket hoặc organization | Đối chiếu config với InfluxDB |
| 400/422 write rejected | Line protocol sai, field type conflict hoặc timestamp không hợp lệ | Kiểm tra schema, kiểu field và payload |
| 429 Too Many Requests | Rate limit hoặc server quá tải | Giảm tốc độ, tôn trọng Retry-After và tăng capacity phù hợp |
| 5xx / timeout | Server, network hoặc proxy gặp lỗi | Dùng retry có giới hạn, kiểm tra health và network |
| BackpressureEvent tăng | Producer nhanh hơn consumer/server | Giảm concurrency, điều chỉnh batch hoặc thêm durable queue |
| Mất readings sau restart | Dữ liệu còn trong WriteApi RAM buffer | Dùng broker/outbox persistent; không dựa vào buffer client |
| Heap tăng khi ingest | Batch/request quá lớn hoặc bufferLimit quá cao | Giới hạn request, batch, queue và concurrency |
| Timestamp lệch | Đồng hồ gateway không đồng bộ | Dùng NTP và ghi timestamp quan sát từ sensor |
| Duplicate hoặc overwrite | Cùng measurement/tag set/timestamp | Xác định point identity và retry semantics |

### 17.1. Phân biệt lỗi retry được và lỗi dữ liệu

Lỗi mạng tạm thời, 429 hoặc một số 5xx thường có thể retry. Lỗi authentication, bucket sai, schema/type conflict hoặc line protocol không hợp lệ cần sửa cấu hình/dữ liệu; retry lặp lại không giải quyết được nguyên nhân.

Không chuyển mọi WriteErrorEvent vào vòng retry vô hạn. Ghi log có correlation ID, đưa record lỗi dữ liệu vào dead-letter path nếu cần và cảnh báo khi lỗi cấu hình làm hỏng cả batch.

## 18. Bài thực hành: dựng batch sensor writer

### Bước 1 — Tạo bucket và token

Trong InfluxDB 2.x:

- Tạo organization `factory-ops`.
- Tạo bucket `factory-raw` với retention phù hợp cho lab.
- Tạo API token có write permission trên bucket này.

### Bước 2 — Cấu hình Spring

Đặt environment variables:

~~~bash
export INFLUX_URL="http://localhost:8086"
export INFLUX_TOKEN="lab-write-token"
export INFLUX_ORG="factory-ops"
export INFLUX_BUCKET="factory-raw"
~~~

Điền các giá trị batch/retry trong application.yml như mục 6. Chạy ứng dụng và xác nhận context tạo được InfluxDBClient cùng SensorWriteChannel.

### Bước 3 — Gửi batch

Gửi POST tới `/api/sensor-readings/batch` với danh sách readings:

~~~json
[
  {
    "site": "plant-a",
    "sensorId": "s-17",
    "observedAt": "2026-12-07T08:00:00Z",
    "temperatureC": 28.4,
    "humidityPct": 62.1
  },
  {
    "site": "plant-a",
    "sensorId": "s-18",
    "observedAt": "2026-12-07T08:00:00Z",
    "temperatureC": 27.9,
    "humidityPct": 63.0
  }
]
~~~

Ứng dụng trả 202 khi batch được chấp nhận vào write pipeline. Kiểm tra WriteSuccessEvent để xác nhận server đã nhận batch.

### Bước 4 — Query dữ liệu trong bucket

Trong Data Explorer hoặc Flux query:

~~~flux
from(bucket: "factory-raw")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_reading")
    |> filter(fn: (r) => r.site == "plant-a")
    |> sort(columns: ["_time"])
~~~

Kiểm tra tags site/sensor_id, fields temperature_c/humidity_pct và timestamp khớp với observedAt.

### Bước 5 — Thử flush và shutdown

- Gửi một batch nhỏ hơn batchSize.
- Chờ flushInterval hoặc gọi flush trong môi trường lab.
- Dừng Spring context một cách graceful.
- Xác nhận WriteApi flush trước khi đóng và không còn background thread của writer.

### Bước 6 — Thử backpressure/retry

Trong môi trường lab:

- Tăng tốc độ phát readings để quan sát BackpressureEvent.
- Tạm ngắt kết nối InfluxDB để quan sát WriteRetriableErrorEvent.
- Khôi phục server và kiểm tra WriteSuccessEvent.
- Thử token thiếu quyền để quan sát WriteErrorEvent.

Không thực hiện các thử nghiệm gây quá tải hoặc làm gián đoạn InfluxDB production.

## 19. Kiểm thử dịch vụ ghi theo lô

Kiểm thử nên tách ba lớp:

1. **Unit test mapper:** kiểm tra measurement, tags, fields, timestamp và precision.
2. **Unit test service:** kiểm tra batch rỗng, batch vượt giới hạn, record không hợp lệ và số points gửi tới channel.
3. **Integration test:** chạy InfluxDB 2.x thật trong môi trường test, ghi một batch rồi query lại để xác nhận schema và giá trị.

### 19.1. Các trường hợp cần có

| Test case | Kỳ vọng |
|---|---|
| Danh sách rỗng | Không gọi WriteApi |
| Batch trong giới hạn | Mỗi reading tạo một Point |
| Batch vượt max-request-points | Từ chối trước khi ghi |
| NaN hoặc Infinity | Từ chối dữ liệu trước khi gửi |
| Timestamp không null | Point dùng đúng observedAt và precision |
| Sensor cùng site, khác sensor_id | Hai series phân biệt theo tag set |
| Retry cùng measurement/tag/time | Point identity ổn định, field trùng được cập nhật |
| WriteApi trả retriable error | Có event/log retry, không báo ghi thành công sớm |
| Backpressure | Có metric/cảnh báo và chính sách xử lý phù hợp |
| Spring context shutdown | Channel flush/close trước InfluxDBClient |

### 19.2. Không chỉ kiểm tra HTTP 202

Với async WriteApi, controller có thể trả 202 ngay khi points đã được đưa vào client buffer. Integration test phải đợi write success event hoặc query dữ liệu sau khi flush, không dùng response 202 làm assertion rằng server đã persist.

Với blocking writer, kiểm tra exception và chỉ xác nhận message broker sau khi lệnh write hoàn tất thành công.

### 19.3. Benchmark

Chạy cùng một tập readings với các batch size 1000, 2000 và 5000; thay đổi một biến mỗi lần. Ghi nhận:

- Points/second và requests/second.
- p50/p95 write latency.
- Heap peak và garbage collection.
- Retry rate và BackpressureEvent count.
- Số points nhận vào so với số write success events.
- Độ trễ từ observedAt tới thời điểm query thấy point.

Chạy benchmark với kích thước field/tag gần production. Một point có 2 fields và 2 tags khác đáng kể so với point có hàng chục fields/tags.

## 20. Câu hỏi tự đánh giá

1. WriteApi asynchronous trả về điều gì khi gọi writePoint?  
   **Đáp án:** Nó đưa point vào pipeline nền của client; không chờ server xác nhận đã ghi.

2. batchSize và flushInterval khác nhau thế nào?  
   **Đáp án:** batchSize là ngưỡng số points; flushInterval là giới hạn thời gian chờ trước khi gửi batch chưa đủ số lượng.

3. Vì sao chỉ tạo một WriteApi cho ứng dụng?  
   **Đáp án:** WriteApi dùng background threads và được thiết kế chạy như singleton; tạo mới cho mỗi request làm tăng overhead và phân mảnh buffer.

4. Backpressure strategy mặc định của WriteOptions là gì?  
   **Đáp án:** DROP_OLDEST; points cũ nhất có thể bị loại khi buffer overflow.

5. Retry buffer có thay thế Kafka hoặc durable queue không?  
   **Đáp án:** Không. Retry buffer nằm trong memory của process và không bảo đảm tồn tại sau restart/crash.

6. Vì sao cần quan sát WriteSuccessEvent?  
   **Đáp án:** Vì lời gọi asynchronous trả về trước khi server xác nhận; success event mới là tín hiệu batch đã được server chấp nhận.

7. Vì sao timestamp phải là thời điểm sensor quan sát?  
   **Đáp án:** Để timeline phản ánh thời điểm đo, không bị thay đổi theo network delay hoặc thời gian xử lý request.

8. InfluxDB xác định duplicate point theo những thành phần nào?  
   **Đáp án:** Measurement, tag set và timestamp.

9. Vì sao không nên dùng UUID của mỗi reading làm tag?  
   **Đáp án:** Mỗi UUID tạo tag value mới và có thể làm series cardinality tăng mạnh.

10. Khi nào nên dùng WriteApiBlocking hoặc durable queue?  
    **Đáp án:** Khi consumer cần nhận kết quả ghi đồng bộ hoặc dữ liệu không được mất khi process restart; durable queue giữ message và chỉ commit sau khi write thành công.

## 21. Checklist trước khi đưa dịch vụ vào production

- [ ] Đã xác định InfluxDB 2.x/Cloud TSM và dùng đúng Java client 2.x.
- [ ] JDK tương thích với phiên bản client.
- [ ] URL, token, organization và bucket được bind từ external configuration.
- [ ] Token chỉ có write permission trên bucket cần thiết.
- [ ] InfluxDBClient và WriteApi được tạo một lần trong Spring context.
- [ ] WriteOptions có batchSize, flushInterval, retry và bufferLimit rõ ràng.
- [ ] Đã hiểu backpressure default DROP_OLDEST và tác động khi buffer tràn.
- [ ] Đã giới hạn số readings mỗi request.
- [ ] DTO được validate; số đo không phải NaN/Infinity.
- [ ] Measurement/tags/fields có schema ổn định và cardinality kiểm soát được.
- [ ] Timestamp lấy từ thời điểm sensor quan sát và precision phù hợp.
- [ ] Retry giữ nguyên measurement/tag set/timestamp để idempotency.
- [ ] WriteSuccessEvent, WriteErrorEvent, WriteRetriableErrorEvent và BackpressureEvent được quan sát.
- [ ] Có durable broker/outbox nếu không thể mất readings khi process restart.
- [ ] Nếu dùng broker, commit offset sau khi batch ghi thành công.
- [ ] Shutdown flush WriteApi trước close và đóng InfluxDBClient sau cùng.
- [ ] Bucket retention đủ dài cho outage, retry và backfill.
- [ ] Đã benchmark throughput, latency, heap, retry và backpressure.
- [ ] Đã kiểm thử cả 401/403, 422, 429, 5xx và network timeout.

## 22. Tài liệu tham khảo chính thức

1. [InfluxDB 2 Java client library](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/java/).
2. [InfluxDB Java client — WriteApi](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteApi.html).
3. [InfluxDB Java client — WriteOptions defaults](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteOptions.html).
4. [InfluxDB Java client — WriteOptions.Builder](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteOptions.Builder.html).
5. [InfluxDB Java client — constant values for WriteOptions defaults](https://influxdata.github.io/influxdb-client-java/apidocs/constant-values.html).
6. [Optimize writes to InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/).
7. [InfluxDB 2 line protocol reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
8. [Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
9. [Spring Boot externalized configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).
10. [Spring bean lifecycle and destruction callbacks](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html).
11. [InfluxDB Java client release notes and Spring module compatibility](https://github.com/influxdata/influxdb-client-java/blob/master/CHANGELOG.md).
12. [InfluxDB Java client source and examples](https://github.com/influxdata/influxdb-client-java).

**Điểm chốt:** Dịch vụ Spring Boot nên tạo một InfluxDBClient và một asynchronous WriteApi dùng chung, validate readings trước khi map thành Point, rồi để WriteOptions điều khiển batch, flush và retry. Asynchronous write không phải durable acknowledgement; nếu dữ liệu cảm biến không được mất, đặt broker/outbox bền vững trước writer, commit message sau khi ghi thành công và giữ point identity ổn định để xử lý retry an toàn.

