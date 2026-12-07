# Kiểm tra đầu vào, múi giờ, đơn vị đo và phạm vi tài nguyên

> **Chương:** Tích hợp Spring Boot. **Phạm vi:** Thiết kế lớp biên của ứng dụng Spring Boot nhận metrics/sensor readings rồi ghi vào InfluxDB OSS 2.x bằng Java Client 2.x. Trọng tâm là kiểm tra dữ liệu trước khi lưu: cấu hình kết nối, payload, timestamp và timezone, đơn vị đo, giới hạn time range, số điểm, concurrency và timeout. Ví dụ dùng Spring Boot 3.x, Jakarta Validation, Java 17+ và `com.influxdb:influxdb-client-java:8.0.0`.

## 1. Vì sao cần kiểm tra trước khi ghi?

InfluxDB là nơi lưu chuỗi thời gian, không phải nơi thay thế mọi quy tắc nghiệp vụ của ứng dụng. Nếu API nhận timestamp sai timezone, trộn Celsius với Fahrenheit trong cùng field, cho phép tag tùy ý hoặc nhận một truy vấn kéo dài nhiều năm, dữ liệu vẫn có thể được ghi nhưng trở nên khó phân tích, hoặc gây tải không cần thiết.

Một tích hợp Spring Boot nên có các lớp kiểm tra rõ ràng:

1. **Cấu hình ứng dụng:** URL, token, organization, bucket, timeout và giới hạn phải hợp lệ ngay khi khởi động.
2. **Cấu trúc request:** trường bắt buộc, kiểu dữ liệu, độ dài và định dạng phải hợp lệ.
3. **Ngữ nghĩa nghiệp vụ:** timestamp nằm trong cửa sổ chấp nhận; đơn vị đo phù hợp loại metric; giá trị nằm trong miền có ý nghĩa.
4. **Tài nguyên:** giới hạn số điểm mỗi request, khoảng thời gian query, số request đồng thời, thời gian chờ và kích thước payload.
5. **Schema lưu trữ:** measurement, field và tag có tên ổn định; không biến dữ liệu tự do thành tag tùy tiện.

Luồng tổng quát:

```mermaid
flowchart TD
    A[HTTP request] --> B[DTO + Bean Validation]
    B --> C[Semantic validation]
    C --> D[Normalize timestamp and unit]
    D --> E[Apply resource budgets]
    E --> F[Build Influx Point]
    F --> G[Write to configured bucket]
    G --> H[Return accepted result]
    B -->|Invalid| X[400 Bad Request]
    C -->|Out of domain| Y[422 Unprocessable Entity]
    E -->|Over budget| Z[429 or 413]
```

Mục tiêu không phải kiểm tra lặp lại mọi thứ ở mọi tầng. Mỗi tầng phải chịu trách nhiệm cho loại lỗi phù hợp và trả lỗi có thể hiểu được cho caller.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Khai báo cấu hình InfluxDB có kiểu và validate khi Spring Boot khởi động.
- Dùng Jakarta Bean Validation để kiểm tra request DTO.
- Nhận timestamp có offset, chuẩn hóa về `Instant` và xử lý UTC đúng cách.
- Chuyển đơn vị đầu vào về đơn vị chuẩn trước khi ghi.
- Phân biệt tag có miền giá trị hữu hạn với dữ liệu thay đổi liên tục.
- Giới hạn tuổi dữ liệu, khoảng truy vấn, số điểm, timeout và concurrency.
- Tạo `Point` với timestamp precision phù hợp nguồn dữ liệu.
- Kiểm thử các trường hợp biên mà không phụ thuộc đồng hồ hệ thống thật.

## 2. Chọn phiên bản và dependency

Ví dụ trong bài dùng:

- Spring Boot 3.x và Jakarta Validation.
- Java 17 trở lên.
- InfluxDB OSS 2.x, query bằng Flux.
- Java client artifact `com.influxdb:influxdb-client-java:8.0.0`.

Java Client 7.x trở lên yêu cầu JDK 17. Java Client 2.x dùng API v2/Flux; không dùng nó để query InfluxDB 3 Core qua `/api/v2/query`. Nếu server đích là InfluxDB 3, phải chọn client và query API tương ứng với v3.

**Maven dependencies**

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>com.influxdb</groupId>
        <artifactId>influxdb-client-java</artifactId>
        <version>8.0.0</version>
    </dependency>
</dependencies>
```

Nếu project dùng Spring Boot dependency management, để parent/BOM quản lý phiên bản Spring Boot starters; chỉ pin phiên bản InfluxDB client theo release đã kiểm thử trong project.

## 3. Quản lý cấu hình InfluxDB bằng ConfigurationProperties

### 3.1. Không rải URL, token và bucket trong code

Không tạo client ở controller hoặc khởi tạo một client cho từng request. Client là tài nguyên dùng chung của ứng dụng; tạo một bean singleton và để Spring đóng client khi application context dừng.

Ví dụ `application.yml`:

```yaml
influx:
  url: ${INFLUX_URL:http://localhost:8086}
  token: ${INFLUX_TOKEN}
  org: ${INFLUX_ORG:operations}
  bucket: ${INFLUX_BUCKET:telemetry}
  connect-timeout: 3s
  read-timeout: 10s
  write-timeout: 10s
  max-past-age: 30d
  max-future-skew: 2m
  max-query-range: 7d
  max-points-per-request: 1000
```

Các con số trên chỉ là cấu hình minh họa cho một API telemetry; cần điều chỉnh theo tần suất cảm biến, SLA, retention của bucket và năng lực server. Không xem `1000`, `7d` hoặc timeout mẫu là giới hạn cứng của InfluxDB.

Spring Boot hỗ trợ bind giá trị dạng duration như `3s`, `10s`, `30m`, `7d` vào `java.time.Duration`. Dùng lower-case kebab-case trong YAML và biến môi trường để cấu hình nhất quán giữa local, container và production.

### 3.2. Kiểu cấu hình có validation

```java
package example.telemetry.config;

import java.net.URI;
import java.time.Duration;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "influx")
@Validated
public record InfluxProperties(
    @NotNull URI url,
    @NotBlank String token,
    @NotBlank String org,
    @NotBlank String bucket,
    @NotNull Duration connectTimeout,
    @NotNull Duration readTimeout,
    @NotNull Duration writeTimeout,
    @NotNull Duration maxPastAge,
    @NotNull Duration maxFutureSkew,
    @NotNull Duration maxQueryRange,
    @Min(1) @Max(1000) int maxPointsPerRequest
) {

    @AssertTrue(message = "influx.url must use http or https and include a host")
    public boolean isUrlValid() {
        if (url == null) {
            return false;
        }
        String scheme = url.getScheme();
        return url.getHost() != null
            && ("http".equalsIgnoreCase(scheme)
                || "https".equalsIgnoreCase(scheme));
    }

    @AssertTrue(message = "InfluxDB timeouts must be positive")
    public boolean isTimeoutConfigurationValid() {
        return positive(connectTimeout)
            && positive(readTimeout)
            && positive(writeTimeout);
    }

    @AssertTrue(message = "InfluxDB time windows must be positive")
    public boolean isTimeWindowConfigurationValid() {
        return positive(maxPastAge)
            && positive(maxFutureSkew)
            && positive(maxQueryRange);
    }

    private static boolean positive(Duration value) {
        return value != null && !value.isZero() && !value.isNegative();
    }
}
```

Đăng ký cấu hình bằng `@ConfigurationPropertiesScan` ở application class:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class TelemetryApplication {
    public static void main(String[] args) {
        SpringApplication.run(TelemetryApplication.class, args);
    }
}
```

Đưa token rỗng hoặc timeout âm vào cấu hình phải làm ứng dụng khởi động thất bại sớm. Không chờ đến request đầu tiên mới phát hiện thiếu URL, token hoặc bucket.

### 3.3. Tạo client singleton và đặt timeout

Java Client cho phép cấu hình HTTP client bằng `InfluxDBClientOptions.Builder.okHttpClient(...)`. Ví dụ:

```java
package example.telemetry.config;

import java.util.concurrent.TimeUnit;

import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.InfluxDBClientOptions;

import okhttp3.OkHttpClient;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class InfluxClientConfiguration {

    @Bean(destroyMethod = "close")
    InfluxDBClient influxDBClient(InfluxProperties properties) {
        OkHttpClient.Builder httpClient = new OkHttpClient.Builder()
            .connectTimeout(
                properties.connectTimeout().toMillis(),
                TimeUnit.MILLISECONDS
            )
            .readTimeout(
                properties.readTimeout().toMillis(),
                TimeUnit.MILLISECONDS
            )
            .writeTimeout(
                properties.writeTimeout().toMillis(),
                TimeUnit.MILLISECONDS
            );

        InfluxDBClientOptions options = new InfluxDBClientOptions.Builder()
            .url(properties.url().toString())
            .authenticateToken(properties.token().toCharArray())
            .org(properties.org())
            .bucket(properties.bucket())
            .okHttpClient(httpClient)
            .build();

        return InfluxDBClientFactory.create(options);
    }
}
```

`readTimeout` là timeout đọc HTTP của client, không phải ngân sách CPU tuyệt đối cho mọi truy vấn phía server. Với endpoint query cần SLA chặt, kết hợp timeout client, giới hạn `range()`, giới hạn concurrency và cơ chế timeout/cancel ở tầng ứng dụng.

`@Bean(destroyMethod = "close")` đảm bảo client được đóng khi Spring context dừng. Không đóng client sau mỗi request vì bean được chia sẻ giữa các service.

## 4. Kiểm tra request bằng Jakarta Bean Validation

### 4.1. DTO phải thể hiện đúng hợp đồng dữ liệu

Ví dụ API nhận nhiệt độ từ cảm biến:

```java
package example.telemetry.api;

import java.math.BigDecimal;
import java.time.OffsetDateTime;

import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record TemperatureRequest(
    @NotBlank
    @Size(max = 64)
    @Pattern(regexp = "[A-Za-z0-9._-]+")
    String sensorId,

    @NotNull
    OffsetDateTime observedAt,

    @NotNull
    @Digits(integer = 8, fraction = 4)
    BigDecimal value,

    @NotNull
    TemperatureUnit unit,

    @Size(max = 32)
    @Pattern(regexp = "[A-Za-z0-9._-]*")
    String site
) {
}
```

Enum đơn vị đầu vào:

```java
package example.telemetry.api;

public enum TemperatureUnit {
    CELSIUS,
    FAHRENHEIT,
    KELVIN
}
```

Lợi ích của DTO có kiểu:

- `OffsetDateTime` buộc caller gửi thời điểm có offset hoặc `Z`; chuỗi local không có timezone không thể được diễn giải âm thầm.
- `BigDecimal` giữ số thập phân đầu vào để chuyển đổi đơn vị trước khi đổi sang kiểu số lưu trữ.
- `TemperatureUnit` chỉ nhận đơn vị đã định nghĩa; giá trị tùy ý như `"degree-ish"` bị từ chối.
- `sensorId` và `site` có giới hạn chiều dài/ký tự, giảm dữ liệu bẩn và tránh dùng chuỗi tự do làm tag.

### 4.2. Kích hoạt validation ở controller

```java
package example.telemetry.api;

import jakarta.validation.Valid;

import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.http.ResponseEntity;

import example.telemetry.service.TemperatureService;

@RestController
@RequestMapping("/api/telemetry")
public class TemperatureController {

    private final TemperatureService service;

    public TemperatureController(TemperatureService service) {
        this.service = service;
    }

    @PostMapping("/temperature")
    public ResponseEntity<Void> ingest(
            @Valid @RequestBody TemperatureRequest request) {
        service.accept(request);
        return ResponseEntity.noContent().build();
    }
}
```

`@Valid` yêu cầu Spring kiểm tra các constraint trên DTO trước khi gọi service. Request thiếu `sensorId`, `observedAt`, `value` hoặc `unit` sẽ bị từ chối ở biên HTTP; service không phải lặp lại các phép kiểm tra cấu trúc này.

Nếu API nhận batch, giới hạn cả kích thước danh sách và từng phần tử:

```java
import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Size;

public record TemperatureBatchRequest(
    @NotEmpty
    @Size(max = 1000)
    List<@Valid TemperatureRequest> readings
) {
}
```

Giới hạn batch phải phù hợp payload size, bộ nhớ, timeout và throughput thực tế. Một danh sách 1000 phần tử là ví dụ chính sách của API, không phải giới hạn InfluxDB.

Nếu muốn giới hạn batch theo cấu hình triển khai (có thể thấp hơn 1000), kiểm tra thêm ở service trước khi xử lý từng phần tử:

```java
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

public void validateBatch(
        TemperatureBatchRequest batch,
        InfluxProperties properties) {
    if (batch.readings().size() > properties.maxPointsPerRequest()) {
        throw new ResponseStatusException(
            HttpStatus.PAYLOAD_TOO_LARGE,
            "Batch exceeds max-points-per-request"
        );
    }
}
```

`@Size(max = 1000)` là trần cấu trúc ở DTO; `maxPointsPerRequest` là ngân sách có thể giảm theo môi trường. Cả hai đều phải được áp dụng trước khi tạo danh sách `Point` hoặc gọi InfluxDB.

## 5. Kiểm tra ngữ nghĩa timestamp và timezone

### 5.1. Dùng OffsetDateTime ở biên, Instant trong domain

Timestamp phải xác định một thời điểm tuyệt đối. Các dạng sau biểu diễn cùng một instant:

```text
2026-12-07T15:15:30.123+07:00
2026-12-07T08:15:30.123Z
```

Khi nhận request, chuyển ngay về `Instant`:

```java
Instant observedAt = request.observedAt().toInstant();
```

Không dùng `LocalDateTime` làm timestamp lưu trữ nếu hợp đồng API không kèm timezone. `2026-12-07T10:15:30` không cho biết đó là UTC, giờ Việt Nam hay giờ của gateway ở một vùng khác.

InfluxDB lưu timestamp theo epoch nanoseconds và biểu diễn thời gian theo UTC. Múi giờ của máy chạy Spring Boot không nên làm thay đổi instant đã nhận. Chỉ chuyển sang múi giờ địa phương ở tầng hiển thị hoặc báo cáo.

### 5.2. Giới hạn timestamp tương lai và dữ liệu cũ

Một sensor có thể gửi dữ liệu trễ, nhưng không nên chấp nhận timestamp bất kỳ. Dùng `Clock` và các giới hạn cấu hình:

```java
package example.telemetry.service;

import java.time.Clock;
import java.time.Instant;

import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

import example.telemetry.config.InfluxProperties;

@Component
public class TimestampPolicy {

    private final Clock clock;
    private final InfluxProperties properties;

    public TimestampPolicy(Clock clock, InfluxProperties properties) {
        this.clock = clock;
        this.properties = properties;
    }

    public Instant validate(Instant observedAt) {
        Instant now = clock.instant();
        Instant earliest = now.minus(properties.maxPastAge());
        Instant latest = now.plus(properties.maxFutureSkew());

        if (observedAt.isBefore(earliest)) {
            throw new ResponseStatusException(
                HttpStatus.UNPROCESSABLE_ENTITY,
                "observedAt is older than the accepted data window"
            );
        }

        if (observedAt.isAfter(latest)) {
            throw new ResponseStatusException(
                HttpStatus.UNPROCESSABLE_ENTITY,
                "observedAt is too far in the future"
            );
        }

        return observedAt;
    }
}
```

Đăng ký đồng hồ UTC:

```java
import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class TimeConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

Không gọi `Instant.now()` rải rác trong service. Inject `Clock` giúp unit test cố định thời điểm và kiểm tra chính xác trường hợp vừa ngoài giới hạn, vừa trong giới hạn.

`maxPastAge` cần tương thích với retention của bucket. Nếu API nhận backfill 90 ngày nhưng bucket chỉ giữ 7 ngày, hợp đồng ingest và vòng đời dữ liệu đang mâu thuẫn; hãy điều chỉnh một trong hai theo yêu cầu nghiệp vụ.

### 5.3. Chọn timestamp precision theo độ chính xác nguồn

InfluxDB hỗ trợ tối đa nanosecond precision, nhưng không có lợi khi giả vờ nguồn đo chính xác đến nanosecond nếu sensor chỉ phát millisecond. Precision phải khớp đơn vị timestamp gửi vào Line Protocol:

| Nguồn timestamp | Precision phù hợp | Ghi chú |
|---|---|---|
| Unix seconds | `WritePrecision.S` | Không gửi số giây dưới dạng nanoseconds |
| Unix milliseconds | `WritePrecision.MS` | Phù hợp thiết bị/gateway chỉ có ms |
| Unix microseconds | `WritePrecision.US` | Chỉ dùng khi nguồn thật sự có độ phân giải µs |
| Unix nanoseconds | `WritePrecision.NS` | Chỉ dùng khi nguồn cung cấp độ phân giải ns |

Nếu dùng `Instant`, Java Client nhận cả instant và precision trong `Point.time(Instant, WritePrecision)`. Chọn precision cố định theo hợp đồng ingest, không đoán từ độ dài một số nguyên chưa được gắn đơn vị.

## 6. Kiểm tra và chuẩn hóa đơn vị đo

### 6.1. Không trộn đơn vị trong cùng một field

Nếu một thiết bị gửi `25.0` độ C và thiết bị khác gửi `77.0` độ F, lưu cả hai vào field `temperature` mà không chuẩn hóa sẽ tạo dữ liệu không thể so sánh đúng.

Thiết kế một đơn vị chuẩn cho mỗi field:

| Đại lượng | Field chuẩn ví dụ | Đơn vị chuẩn |
|---|---|---|
| Nhiệt độ | `temperature_c` | °C |
| Độ ẩm tương đối | `humidity_pct` | % |
| Áp suất | `pressure_pa` | Pa |
| Điện áp | `voltage_v` | V |
| Dòng điện | `current_a` | A |

Tên field có thể thể hiện đơn vị để người đọc schema không cần đoán. Điều quan trọng là cùng một field luôn có cùng ý nghĩa và đơn vị.

### 6.2. Chuyển nhiệt độ về Celsius

Ví dụ chuyển đổi bằng `BigDecimal`:

```java
package example.telemetry.service;

import java.math.BigDecimal;
import java.math.RoundingMode;

import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

import example.telemetry.api.TemperatureRequest;
@Component
public class TemperatureNormalizer {

    private static final BigDecimal THIRTY_TWO = new BigDecimal("32");
    private static final BigDecimal FIVE = new BigDecimal("5");
    private static final BigDecimal NINE = new BigDecimal("9");
    private static final BigDecimal KELVIN_OFFSET = new BigDecimal("273.15");
    private static final BigDecimal MIN_C = new BigDecimal("-80");
    private static final BigDecimal MAX_C = new BigDecimal("150");

    public BigDecimal toCelsius(TemperatureRequest request) {
        BigDecimal celsius = switch (request.unit()) {
            case CELSIUS -> request.value();
            case FAHRENHEIT -> request.value()
                .subtract(THIRTY_TWO)
                .multiply(FIVE)
                .divide(NINE, 6, RoundingMode.HALF_UP);
            case KELVIN -> request.value().subtract(KELVIN_OFFSET);
        };

        if (celsius.compareTo(MIN_C) < 0 || celsius.compareTo(MAX_C) > 0) {
            throw new ResponseStatusException(
                HttpStatus.UNPROCESSABLE_ENTITY,
                "Temperature is outside the accepted Celsius range"
            );
        }

        return celsius.setScale(3, RoundingMode.HALF_UP);
    }
}
```

Khoảng `-80..150 °C` là miền ví dụ cho một hệ thống cảm biến môi trường/thiết bị công nghiệp. Sản phẩm thực tế phải định nghĩa miền hợp lệ theo loại sensor và vị trí lắp đặt; không áp dụng cùng một giới hạn cho kho lạnh, lò nung và cảm biến phòng.

Sau chuẩn hóa, ghi `temperature_c`. Nếu cần audit đơn vị gốc, lưu `source_value` và `source_unit` như metadata có chủ đích; không để mọi dashboard phải tự đoán đơn vị từ thiết bị.

### 6.3. Không dùng tag để thay thế bước chuẩn hóa

Có thể lưu `unit=F` hoặc `unit=C` như tag để phân nhóm dữ liệu nguồn chưa chuẩn hóa, nhưng truy vấn trung bình khi trộn hai đơn vị vẫn sai nếu không chuyển đổi trước. Tag không tự chuyển đổi giá trị số.

Ưu tiên:

1. Validate đơn vị có nằm trong danh sách hỗ trợ.
2. Chuyển giá trị về đơn vị chuẩn trong service.
3. Ghi field có ý nghĩa cố định.
4. Chỉ lưu đơn vị nguồn nếu có nhu cầu audit/đối soát.

## 7. Kiểm tra schema, tag và cardinality

### 7.1. Phân biệt metadata ổn định với dữ liệu sự kiện

Trong InfluxDB 2.x:

- Tag là chuỗi được index, phù hợp metadata ổn định và thường dùng để filter/group.
- Field chứa giá trị đo, số liệu hoặc nội dung thay đổi theo thời gian; field không được index như tag.
- Measurement mô tả loại dữ liệu.
- Timestamp xác định thời điểm quan sát.

Ví dụ schema:

```text
environment,sensor_id=sensor-17,site=warehouse-a temperature_c=24.125 1796631330123000000
```

Trong ví dụ này, `sensor_id` và `site` là dimension để lọc; `temperature_c` là giá trị đo. Nếu mỗi request thêm một tag `request_id` duy nhất, số series có thể tăng nhanh mà không giúp ích cho truy vấn time series thông thường.

### 7.2. Hiểu cardinality trước khi cho phép tag tùy ý

Series được xác định bởi measurement và tổ hợp tag set. Mỗi tổ hợp tag mới có thể tạo series mới. Vì vậy:

- Không dùng timestamp, UUID mỗi request, trace ID, email hoặc nội dung tự do làm tag.
- Chỉ cho phép tag key cố định do schema định nghĩa.
- Tag value phải được validate theo miền dữ liệu đã biết.
- `sensor_id` có thể là tag hữu ích nếu số sensor và cách truy vấn phù hợp; với hàng triệu ID cần đo cardinality và đánh giá thiết kế trước.
- Không nhận danh sách tag key tùy ý từ client rồi đưa thẳng vào `Point`.

Không có một con số cardinality an toàn áp dụng cho mọi instance; phải đánh giá số series, RAM, schema, tốc độ ingest và workload truy vấn trên cấu hình triển khai thực tế.

### 7.3. Whitelist measurement, field và bucket

Không để client gửi tên bucket, measurement hoặc field tùy ý. Những giá trị này quyết định phạm vi tài nguyên và schema.

Trong API ví dụ:

- Bucket lấy từ `InfluxProperties`.
- Measurement là hằng `environment`.
- Field là hằng `temperature_c`.
- Tag keys là `sensor_id` và `site`.

Nếu sản phẩm hỗ trợ nhiều loại metric, ánh xạ một enum/registry đã kiểm duyệt sang schema cố định. Không dùng chuỗi request để ghép tên measurement hoặc field trực tiếp.

## 8. Ghi Point sau khi đã kiểm tra

### 8.1. Service tích hợp hoàn chỉnh

```java
package example.telemetry.service;

import java.math.BigDecimal;
import java.time.Instant;

import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;

import org.springframework.stereotype.Service;

import example.telemetry.api.TemperatureRequest;
import example.telemetry.config.InfluxProperties;

@Service
public class TemperatureService {

    private final InfluxDBClient client;
    private final InfluxProperties properties;
    private final TimestampPolicy timestampPolicy;
    private final TemperatureNormalizer normalizer;

    public TemperatureService(
            InfluxDBClient client,
            InfluxProperties properties,
            TimestampPolicy timestampPolicy,
            TemperatureNormalizer normalizer) {
        this.client = client;
        this.properties = properties;
        this.timestampPolicy = timestampPolicy;
        this.normalizer = normalizer;
    }

    public void accept(TemperatureRequest request) {
        Instant observedAt = timestampPolicy.validate(
            request.observedAt().toInstant()
        );
        BigDecimal celsius = normalizer.toCelsius(request);

        Point point = Point.measurement("environment")
            .addTag("sensor_id", request.sensorId())
            .addField("temperature_c", celsius.doubleValue())
            .time(observedAt, WritePrecision.NS);

        if (request.site() != null && !request.site().isBlank()) {
            point.addTag("site", request.site());
        }

        WriteApiBlocking writeApi = client.getWriteApiBlocking();
        writeApi.writePoint(
            properties.bucket(),
            properties.org(),
            point
        );
    }
}
```

Ví dụ dùng `WritePrecision.NS` vì hợp đồng DTO cho phép timestamp có độ phân giải đến nanosecond. Nếu nguồn sensor chỉ cung cấp millisecond, hãy chọn `WritePrecision.MS` để dùng precision thô nhất phù hợp và bảo đảm timestamp được chuyển đúng. Không gửi epoch milliseconds rồi khai báo precision `NS`, vì thời điểm sẽ bị hiểu sai.

`WriteApiBlocking` chờ thao tác ghi hoàn tất trên thread gọi và ghi trực tiếp, không cung cấp batching/backpressure như `WriteApi` bất đồng bộ. Nó phù hợp ví dụ đơn giản hoặc lưu lượng thấp. Với ingest throughput cao, dùng Write API batching có cấu hình batch/flush/retry và giới hạn queue; đừng để một controller thread bị chặn không kiểm soát.

### 8.2. Xử lý lỗi ghi

Phân biệt các lỗi:

| Lỗi | Ý nghĩa | Hướng xử lý |
|---|---|---|
| 400/line protocol hoặc schema error | Payload/Point không hợp lệ | Không retry vô hạn; ghi log có correlation ID không chứa secret |
| 401 | Token không hợp lệ/hết hạn | Kiểm tra secret và rotation |
| 403 | Token thiếu quyền ghi bucket | Cấp quyền write đúng bucket |
| 429 hoặc lỗi quá tải | Server/client đang bị giới hạn | Backoff có giới hạn, giảm concurrency |
| Timeout/network error | Không biết chắc server đã nhận point hay chưa | Retry có kiểm soát và thiết kế idempotency |

InfluxDB nhận diện point theo measurement, tag set và timestamp. Khi retry cùng một point identity, field key trùng có thể được ghi đè/ghép theo quy tắc duplicate point. Vì vậy, chọn timestamp và tag set nhất quán; nếu cần chống trùng theo event, lưu một event identifier như field hoặc quản lý idempotency ở tầng ứng dụng thay vì thêm UUID thành tag cho mọi point.

## 9. Giới hạn phạm vi truy vấn và tài nguyên

### 9.1. Bắt buộc có time range

Flux yêu cầu `range()` khi truy vấn dữ liệu time series. Query không có time range là không bounded và có thể tiêu thụ tài nguyên lớn; InfluxDB bảo vệ query bằng cách yêu cầu chỉ rõ range.

Ví dụ giới hạn một giờ:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
```

Không nhận raw Flux từ request công khai. Ứng dụng nên sở hữu template query, còn caller chỉ cung cấp filter đã validate và time bounds đã giới hạn.

### 9.2. Kiểm tra from/to ở service

Nếu API cho phép caller chọn khoảng thời gian:

```java
public void validateQueryWindow(
        Instant from,
        Instant to,
        InfluxProperties properties,
        Instant now) {

    if (from == null || to == null || !from.isBefore(to)) {
        throw new IllegalArgumentException(
            "from must be before to"
        );
    }

    if (to.isAfter(now.plus(properties.maxFutureSkew()))) {
        throw new IllegalArgumentException(
            "to is too far in the future"
        );
    }

    if (from.isBefore(now.minus(properties.maxPastAge()))) {
        throw new IllegalArgumentException(
            "from is older than the accepted query window"
        );
    }

    if (java.time.Duration.between(from, to)
            .compareTo(properties.maxQueryRange()) > 0) {
        throw new IllegalArgumentException(
            "requested time range exceeds max-query-range"
        );
    }
}
```

Trong controller thực tế, ánh xạ lỗi validation này thành `400 Bad Request` hoặc `422 Unprocessable Entity` theo hợp đồng API; không trả stack trace hoặc Flux query nội bộ cho caller.

### 9.3. Tạo Flux time literals từ Instant đã validate

Nếu query dùng thời điểm tuyệt đối, định dạng `Instant` bằng RFC3339 UTC:

```java
import java.time.Instant;
import java.time.format.DateTimeFormatter;

String start = DateTimeFormatter.ISO_INSTANT.format(from);
String stop = DateTimeFormatter.ISO_INSTANT.format(to);

String flux = """
    from(bucket: "telemetry")
        |> range(start: %s, stop: %s)
        |> filter(fn: (r) =>
            r._measurement == "environment" and
            r._field == "temperature_c"
        )
    """.formatted(start, stop);
```

Trong ví dụ, `from` và `to` đã là `Instant` sau kiểm tra ngữ nghĩa, nên không thể mang cú pháp Flux tùy ý từ người dùng. Bucket và tên field là hằng/schema đã kiểm duyệt. Nếu các giá trị đó đến từ cấu hình, cũng phải validate trước khi khởi động.

### 9.4. Ngân sách tài nguyên nên có nhiều lớp

| Tài nguyên | Cách giới hạn | Lý do |
|---|---|---|
| Độ dài lịch sử ingest | `max-past-age` | Tránh dữ liệu sai timestamp hoặc backfill ngoài chính sách |
| Độ lệch tương lai | `max-future-skew` | Tránh đồng hồ sensor sai làm point nằm ở tương lai |
| Khoảng query | `max-query-range` và `range()` | Hạn chế scan dữ liệu quá rộng |
| Số điểm mỗi request | `@Size(max=...)` | Hạn chế payload và bộ nhớ |
| Kích thước HTTP body | Giới hạn tại gateway/container | Chặn payload lớn trước khi deserialize |
| Thời gian kết nối/đọc/ghi | HTTP client timeout | Giải phóng thread khi server/network chậm |
| Số request đồng thời | Rate limit/bulkhead/bounded executor | Tránh bão request và thread exhaustion |
| Queue ghi bất đồng bộ | Bounded queue và batch size | Tránh tích lũy vô hạn khi InfluxDB chậm |
| Cardinality | Schema/tag allowlist | Tránh tạo series mới không kiểm soát |

Một giới hạn đơn lẻ không đủ. Ví dụ batch có 1000 điểm nhưng mỗi request được gửi đồng thời bởi hàng nghìn client vẫn có thể làm quá tải ứng dụng. Cần phối hợp request rate, concurrency, batch, timeout và capacity của InfluxDB.

## 10. Kiểm tra đơn vị và timezone ở query/report

### 10.1. Giữ UTC trong storage, chuyển timezone khi hiển thị

`Instant` là lựa chọn phù hợp cho domain timestamp. Khi trả dữ liệu cho người dùng ở Việt Nam, chuyển sang `Asia/Ho_Chi_Minh` ở lớp response:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant storedTime = Instant.parse("2026-12-07T03:15:30.123Z");
ZonedDateTime vietnamTime = storedTime.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh")
);
```

Không cộng thủ công `7 giờ` vào timestamp trước khi ghi. UTC offset là quy tắc hiển thị; `Instant` đã biểu diễn thời điểm tuyệt đối.

### 10.2. Đừng suy ra đơn vị từ tên dashboard

Nếu field `temperature_c` được chuẩn hóa Celsius, dashboard phải hiển thị °C. Nếu API response trả `temperature_c`, tên field và metadata phải thống nhất. Đừng đổi nhãn thành °F chỉ ở frontend mà không chuyển giá trị.

Với đại lượng tỷ lệ, quy ước rõ ràng:

- `0.75` hay `75` cho 75%?
- `0.21` hay `21` cho 21% oxygen?
- Pressure lưu Pa hay kPa?

Chọn một quy ước duy nhất và ghi vào schema/API contract. Đơn vị không rõ ràng sẽ gây lỗi gấp 100 lần, 1000 lần hoặc sai dấu mà không nhất thiết làm query thất bại.

### 10.3. Không trộn raw và normalized values

Nếu cần lưu cả giá trị gốc và giá trị chuẩn hóa, đặt field rõ ràng:

```text
environment,sensor_id=sensor-17 temperature_c=24.125,source_value=75.425,source_unit="FAHRENHEIT" 1796631330123000000
```

Đây là ví dụ minh họa; `source_unit` là string field chứ không phải tag. Nếu cần lọc/group theo loại nguồn thường xuyên, có thể cân nhắc tag có miền giá trị nhỏ. Không nhân đôi field chỉ để lưu dữ liệu không có nhu cầu audit.

## 11. Xử lý lỗi validation nhất quán

Một API ingest nên phân biệt lỗi cấu trúc với lỗi nghiệp vụ:

| Loại lỗi | HTTP status gợi ý | Ví dụ |
|---|---:|---|
| JSON sai cú pháp/thiếu trường/kiểu sai | 400 | `observedAt` không parse được |
| Giá trị đúng kiểu nhưng ngoài miền | 422 | Timestamp quá cũ, nhiệt độ ngoài miền sensor |
| Quá giới hạn request/rate | 413 hoặc 429 | Batch quá lớn hoặc caller vượt rate |
| InfluxDB tạm thời không khả dụng | 503 | Timeout/network/server unavailable |
| Cấu hình server sai | 500 lúc startup/health check | Bucket/org/token không hợp lệ |

Không trả HTTP 202 nếu ứng dụng đang ghi đồng bộ và thao tác ghi đã thất bại. Nếu dùng async queue, chỉ trả 202 sau khi đã nhận và lưu an toàn vào queue theo hợp đồng; response cần cho caller biết trạng thái tiếp nhận, không khẳng định point đã persist trong InfluxDB.

Một `@RestControllerAdvice` có thể chuyển `MethodArgumentNotValidException` và `ResponseStatusException` thành response lỗi thống nhất, đồng thời không lộ token, URL nội bộ hay stack trace.

## 12. Kiểm thử các ranh giới dữ liệu

### 12.1. Test chuyển đơn vị

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

class TemperatureNormalizerTest {

    private final TemperatureNormalizer normalizer =
        new TemperatureNormalizer();

    @Test
    void convertsFahrenheitToCelsius() {
        TemperatureRequest request = new TemperatureRequest(
            "sensor-17",
            java.time.OffsetDateTime.parse("2026-12-07T10:00:00+07:00"),
            new BigDecimal("77"),
            TemperatureUnit.FAHRENHEIT,
            "warehouse-a"
        );

        assertEquals(
            new BigDecimal("25.000"),
            normalizer.toCelsius(request)
        );
    }
}
```

### 12.2. Test timezone

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Instant;
import java.time.OffsetDateTime;

import org.junit.jupiter.api.Test;

class TimestampParsingTest {

    @Test
    void offsetsRepresentTheSameInstant() {
        Instant local = OffsetDateTime
            .parse("2026-12-07T10:15:30.123+07:00")
            .toInstant();
        Instant utc = OffsetDateTime
            .parse("2026-12-07T03:15:30.123Z")
            .toInstant();

        assertEquals(utc, local);
    }
}
```

### 12.3. Test timestamp policy với Clock cố định

Không chờ thời gian thật trôi qua trong test. Tạo `Clock.fixed(...)` rồi kiểm tra:

- Timestamp nằm đúng ở biên `maxPastAge`.
- Timestamp cũ hơn giới hạn một nanosecond.
- Timestamp đúng `maxFutureSkew`.
- Timestamp vượt giới hạn tương lai.
- Timestamp bằng `now`.

Các test biên giúp phát hiện lỗi dùng `>` thay vì `>=`, hoặc đảo chiều phép so sánh.

### 12.4. Test API và InfluxDB

Kiểm thử theo từng lớp:

1. Unit test DTO validation, converter và time policy.
2. MVC test xác minh payload lỗi bị từ chối trước khi gọi service.
3. Integration test dùng InfluxDB 2.x test instance/container để xác minh point được ghi đúng bucket, timestamp, tag và field.
4. Test tải giới hạn batch, query window, concurrency và timeout.
5. Test retry/duplicate để bảo đảm không tạo dữ liệu sai khi client không nhận được response của lần ghi đầu.

Không chỉ kiểm tra HTTP 200/202. Hãy query lại một khoảng thời gian nhỏ và xác minh timestamp cùng giá trị đã chuẩn hóa.

## 13. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Point lệch 7 giờ | Ghi local time như UTC hoặc cộng offset hai lần | Nhận `OffsetDateTime`, đổi sang `Instant`, lưu UTC |
| Point nằm năm 1970 | Epoch milliseconds bị gửi với precision nanoseconds | Khai báo `WritePrecision.MS` hoặc chuyển đúng đơn vị |
| Nhiệt độ dashboard lệch 32/1.8 lần | Trộn °F và °C trong một field | Chuẩn hóa trước khi ghi, field có đơn vị rõ |
| Giá trị bị nhân 100 | Không thống nhất `0.75` và `75` cho phần trăm | Chốt một quy ước canonical |
| InfluxDB query chậm bất thường | Query time range quá rộng hoặc tag cardinality cao | Giới hạn range, xem schema và tag combinations |
| Token lỗi sau deploy | Secret chưa được inject hoặc token hết hạn/thiếu quyền | Validate cấu hình startup và kiểm tra quyền read/write |
| Request gây tăng bộ nhớ | Không giới hạn batch/body hoặc queue ghi không bounded | Giới hạn DTO, body, queue và concurrency |
| API bị treo khi InfluxDB chậm | Blocking write/query không có timeout phù hợp | Cấu hình HTTP timeout và bulkhead |
| Retry ghi trùng hoặc ghi đè | Client không biết lần ghi đầu đã thành công hay chưa | Thiết kế point identity/idempotency và retry có backoff |
| Tạo nhiều series ngoài dự kiến | Dùng request ID hoặc chuỗi tự do làm tag | Chỉ cho phép tag key/value đã kiểm duyệt |
| Dữ liệu backfill vừa ghi đã hết hạn | `max-past-age` vượt retention bucket | Đồng bộ chính sách ingest với retention |
| Query không có kết quả | Filter sai field/unit hoặc range sai timezone | Kiểm tra schema, chuẩn đơn vị và RFC3339 bounds |

## 14. Lab: API nhận nhiệt độ có kiểm tra đầy đủ

### Bước 1 — Cấu hình

Khai báo URL, token, org, bucket và các giới hạn trong `application.yml`. Đảm bảo bucket `telemetry` tồn tại và token có quyền write.

### Bước 2 — Tạo DTO và validation

Dùng `TemperatureRequest` ở mục 4.1 và gắn `@Valid` tại controller. Thử request thiếu `sensorId`, thiếu `unit`, `sensorId` có ký tự không hợp lệ và `value` có quá nhiều chữ số thập phân.

### Bước 3 — Kiểm tra timestamp

Gửi hai request:

```json
{
  "sensorId": "sensor-17",
  "observedAt": "2026-12-07T15:15:30.123+07:00",
  "value": 77,
  "unit": "FAHRENHEIT",
  "site": "warehouse-a"
}
```

```json
{
  "sensorId": "sensor-17",
  "observedAt": "2026-12-07T15:15:30.123",
  "value": 77,
  "unit": "FAHRENHEIT",
  "site": "warehouse-a"
}
```

Request thứ nhất có offset và có thể chuyển thành `Instant`. Request thứ hai thiếu offset; parser/validation phải từ chối thay vì đoán timezone của server.

Các timestamp ngày 07-12-2026 chỉ là dữ liệu minh họa cho lab. Khi chạy vào ngày khác, thay request hợp lệ bằng thời điểm hiện tại trong cửa sổ ingest đã cấu hình; giữ nguyên request thứ hai thiếu offset để kiểm tra parser.

### Bước 4 — Kiểm tra chuẩn hóa

Gửi `77 FAHRENHEIT`; service phải chuyển thành `25.000 °C` trước khi ghi field `temperature_c`. Gửi giá trị ngoài miền cảm biến và xác minh service trả lỗi nghiệp vụ.

### Bước 5 — Kiểm tra point trong InfluxDB

Query bằng Flux:

```flux
from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r.sensor_id == "sensor-17" and
        r._field == "temperature_c"
    )
    |> last()
```

Xác minh `_time` tương ứng instant của request và `_value` gần bằng `25.0`. Nếu query hiển thị local time, đổi timezone ở UI/report; không sửa timestamp đã lưu.

### Bước 6 — Kiểm tra giới hạn tài nguyên

Thử:

- Batch vượt `max-points-per-request`.
- Query range lớn hơn `max-query-range`.
- Timestamp cũ hơn `max-past-age`.
- Timestamp tương lai vượt `max-future-skew`.
- Nhiều request đồng thời vượt rate limit.

Xác minh request bị từ chối trước khi tạo query/write không cần thiết.

## 15. Checklist production

- [ ] Đã chốt InfluxDB OSS 2.x và Java Client tương thích.
- [ ] Spring Boot 3.x dùng Jakarta Validation và cấu hình được scan.
- [ ] URL, token, org, bucket và timeout được bind qua `@ConfigurationProperties`.
- [ ] Cấu hình sai làm ứng dụng fail-fast.
- [ ] InfluxDB client là singleton bean và được đóng khi shutdown.
- [ ] Token không nằm trong source code, log hoặc query string.
- [ ] DTO có constraint về trường bắt buộc, độ dài, ký tự và kiểu.
- [ ] Timestamp đầu vào có offset/zone; domain dùng `Instant`.
- [ ] Có giới hạn timestamp quá khứ và tương lai theo `Clock`.
- [ ] Đơn vị đo được validate và chuẩn hóa về một đơn vị canonical.
- [ ] Miền giá trị được định nghĩa theo loại sensor/metric.
- [ ] Timestamp precision khớp độ phân giải nguồn.
- [ ] Measurement/field/tag keys được whitelist.
- [ ] Tag values không chứa request ID hoặc dữ liệu tự do có cardinality không kiểm soát.
- [ ] Batch size, HTTP body size, query range, timeout và concurrency đều có ngân sách.
- [ ] Query Flux luôn có `range()` và không nhận raw query từ client.
- [ ] Chính sách backfill tương thích retention bucket.
- [ ] Retry có backoff và không tạo side effect không idempotent.
- [ ] Có unit test cho conversion/timezone/time-window và integration test ghi/đọc.

## 16. Ghi nhớ và tài liệu tham khảo

- Kiểm tra cấu trúc bằng Bean Validation, kiểm tra ngữ nghĩa trong service và kiểm tra tài nguyên trước khi query/write.
- Dùng `@ConfigurationProperties` để bind cấu hình có kiểu; `@Validated` kích hoạt Jakarta Validation. Spring Boot hỗ trợ `Duration` dạng `10s`, `2m`, `1d`.
- Nhận thời điểm có offset bằng `OffsetDateTime`, chuyển về `Instant` và giữ UTC trong storage.
- InfluxDB lưu timestamp ở epoch nanoseconds; Line Protocol cần precision đúng với timestamp thực tế.
- Dùng đơn vị chuẩn cho mỗi field; không trộn Celsius/Fahrenheit hoặc phần trăm dạng `0..1` và `0..100`.
- Tag được index và phù hợp dimension dùng filter/group; tag không giới hạn có thể làm cardinality tăng mạnh.
- Flux cần `range()`; query unbounded tốn tài nguyên và bị InfluxDB chặn.
- `WriteApiBlocking` là đồng bộ, không batching/backpressure; lưu lượng lớn cần Write API batching và queue có giới hạn.
- Giới hạn ingest age, future skew, query range, batch, timeout, concurrency và retention phải nhất quán.
- Java Client 2.x dùng API v2/Flux; InfluxDB 3 Core cần client/query API v3.

Tài liệu chính thức:

1. [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — `@ConfigurationProperties`, relaxed binding, Duration conversion và validation.
2. [InfluxDB Java Client — GitHub](https://github.com/influxdata/influxdb-client-java) — Java client 2.x, setup và cách dùng.
3. [InfluxDBClientOptions.Builder Javadoc](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/InfluxDBClientOptions.Builder.html) — URL, token, org, bucket và cấu hình OkHttp.
4. [Point Javadoc](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/write/Point.html) — `Point.time(Instant, WritePrecision)` và fields/tags.
5. [WriteApiBlocking Javadoc](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteApiBlocking.html) — hành vi ghi đồng bộ và khác biệt với API batching.
6. [InfluxDB OSS 2 — Line Protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — timestamp, precision và cấu trúc measurement/tag/field.
7. [InfluxDB OSS 2 — Optimize writes](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/) — batch, precision và gzip.
8. [InfluxDB OSS 2 — Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/) — chọn tag/field và hạn chế cardinality.
9. [InfluxDB OSS 2 — Query with Flux](https://docs.influxdata.com/influxdb/v2/query-data/get-started/query-influxdb/) — yêu cầu `range()` và giới hạn query không bounded.
10. [InfluxDB OSS 2 — Time and timezone queries](https://docs.influxdata.com/influxdb/v2/query-data/influxql/explore-data/time-and-timezone/) — timestamp UTC và timezone presentation.
