# Tổ chức lớp cấu hình, lớp truy cập dữ liệu và lớp nghiệp vụ

> **Chương:** Tích hợp Spring Boot. **Phạm vi:** thiết kế cấu trúc ứng dụng Spring Boot kết nối InfluxDB; tách cấu hình kết nối và vòng đời client khỏi lớp truy cập dữ liệu; tách SQL/Line Protocol khỏi quy tắc nghiệp vụ; chọn Java client phù hợp với InfluxDB 1.x, 2.x hoặc 3.x. Ví dụ xuyên suốt dùng database **telemetry**, table/measurement **env_sensor**, tags **site** và **device_id**, field **temperature_c**.

Một ứng dụng Spring Boot tích hợp InfluxDB cần có ranh giới rõ giữa ba trách nhiệm. **Lớp cấu hình** đọc endpoint, database và token, tạo client dùng chung và đóng tài nguyên khi ứng dụng dừng. **Lớp truy cập dữ liệu** chuyển đối tượng Java thành point/Line Protocol, thực thi truy vấn và ánh xạ kết quả. **Lớp nghiệp vụ** kiểm tra dữ liệu, áp dụng quy tắc cảm biến, xác định khoảng thời gian và điều phối use case. Controller chỉ tiếp nhận HTTP request và trả response; nó không nên tự tạo client hoặc viết SQL.

Cách chia này giúp thay đổi phiên bản InfluxDB hoặc client thư viện mà ít ảnh hưởng quy tắc nghiệp vụ. Nó cũng làm rõ một điểm quan trọng: InfluxDB là kho time-series, không phải JPA datasource. Không nên giả định Spring Data repository, ORM entity, transaction hay auto-configuration của một thế hệ InfluxDB có thể áp dụng nguyên trạng cho thế hệ khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của lớp cấu hình, adapter truy cập dữ liệu và lớp nghiệp vụ.
2. Chọn đúng Java client cho InfluxDB 1.x, 2.x hoặc 3.x.
3. Cấu hình endpoint, database, token và TLS qua Spring Boot properties.
4. Tạo một client bean dùng chung và đóng client theo lifecycle của Spring.
5. Thiết kế repository/adapter riêng cho thao tác ghi và truy vấn time-series.
6. Chuyển đối tượng Java thành point với measurement/table, tags, fields và timestamp.
7. Truy vấn SQL có tham số và đóng stream kết quả đúng cách.
8. Ánh xạ timestamp nanosecond về Instant mà không làm mất độ chính xác.
9. Đặt validation và quy tắc nghiệp vụ ở đúng lớp.
10. Xử lý lỗi ghi/đọc, retry và batching mà không che giấu lỗi.
11. Phân biệt Spring Boot auto-configuration cũ với cách cấu hình client hiện đại.
12. Kiểm thử riêng lớp nghiệp vụ và adapter InfluxDB.
13. Tránh nhầm lẫn về transaction, Spring Data repository và API query giữa các thế hệ.

## 2. Kiến trúc ba lớp trong ứng dụng Spring Boot

### 2.1 Trách nhiệm của từng lớp

| Lớp | Trách nhiệm | Không nên làm |
|---|---|---|
| **Configuration** | Bind properties, kiểm tra cấu hình, tạo client bean, quản lý lifecycle | Chứa SQL nghiệp vụ hoặc xử lý cảm biến |
| **Data access / adapter** | Ghi point, chạy query, ánh xạ kết quả, xử lý chi tiết client/API | Quyết định ngưỡng cảnh báo hoặc quy tắc sản phẩm |
| **Business service** | Kiểm tra đầu vào, áp dụng quy tắc nghiệp vụ, xác định use case và khoảng thời gian | Tạo client, ghép Line Protocol hoặc xây SQL tùy tiện |
| **Controller/API** | Chuyển HTTP request thành command, trả DTO và status code | Gọi InfluxDB trực tiếp hoặc chứa logic domain |

Đây là cách tổ chức theo hướng ports-and-adapters (hexagonal architecture): lớp nghiệp vụ phụ thuộc vào một interface của ứng dụng; adapter InfluxDB triển khai interface đó. Nhờ vậy, có thể thay adapter bằng fake repository trong unit test hoặc thay client khi nâng cấp InfluxDB mà không phải sửa controller và service.

### 2.2 Cấu trúc package tham khảo

```text
com.example.telemetry
├── api
│   ├── SensorController.java
│   └── TemperatureRequest.java
├── application
│   └── SensorService.java
├── domain
│   ├── TemperatureSample.java
│   └── TemperatureReading.java
├── port
│   └── SensorTimeseriesRepository.java
└── infrastructure
    └── influx
        ├── InfluxDbProperties.java
        ├── InfluxDbConfiguration.java
        └── InfluxSensorRepository.java
```

Không bắt buộc dùng đúng tên package trên. Điều quan trọng là code nghiệp vụ không import Point của client, không giữ InfluxDBClient và không biết câu SQL được thực thi như thế nào.

### 2.3 Luồng xử lý

```mermaid
flowchart TD
    A["HTTP request / scheduler / message"] --> B["Controller hoặc application entry point"]
    B --> C["SensorService"]
    C --> D["Validation và business rules"]
    D --> E["SensorTimeseriesRepository interface"]
    E --> F["InfluxSensorRepository adapter"]
    F --> G["InfluxDBClient bean"]
    G --> H["InfluxDB 3"]
    H --> F
    F --> E
    E --> C
    C --> B
```

Luồng ghi và đọc đều đi qua cùng ranh giới. Controller không cần biết client sử dụng HTTP, Flight SQL, InfluxQL hay Flux.

## 3. Chọn Java client theo thế hệ InfluxDB

Không chọn thư viện chỉ dựa trên tên artifact có chữ InfluxDB. Các client Java thuộc các thế hệ khác nhau và hỗ trợ API khác nhau.

| Server | Java client thường dùng | API truy vấn | Ghi dữ liệu |
|---|---|---|---|
| **InfluxDB 1.x** | org.influxdb:influxdb-java | InfluxQL; một số cấu hình 1.7+ hỗ trợ Flux API tương thích | Line Protocol, Point/BatchPoints |
| **InfluxDB 2.x** | com.influxdb:influxdb-client-java | Flux; có thể dùng InfluxQL qua compatibility API trong trường hợp hỗ trợ | Line Protocol, Point, WriteApi |
| **InfluxDB 3.x** | com.influxdb:influxdb3-java | SQL hoặc InfluxQL qua Arrow Flight/Flight SQL | Line Protocol qua HTTP API |

### 3.1 InfluxDB 1.x

Client influxdb-java là thư viện thế hệ đầu, dùng cho API InfluxDB 1.x và tương thích API 1.7. Nó phù hợp với ứng dụng còn vận hành trên InfluxDB 1.x hoặc dùng endpoint tương thích v1. Không dùng thư viện này làm lựa chọn mặc định cho một dự án mới nhắm đến InfluxDB 3.

### 3.2 InfluxDB 2.x

Client influxdb-client-java là thư viện JVM cho InfluxDB 2.x và Flux. Nó có Java client đồng bộ, reactive client và các module Spring/Kotlin/Scala. WriteApi hỗ trợ ghi bất đồng bộ/batch; phải đóng API/client khi ứng dụng dừng để flush và giải phóng tài nguyên theo hướng dẫn thư viện. WriteApiBlocking phù hợp khi use case cần chờ kết quả ghi ngay trong luồng gọi.

Module Spring của client v2 là tích hợp cho client v2. Ví dụ, release 8.0.0 của influxdb-client-java chuyển module Spring sang Spring Boot 4.x. Điều đó không biến module này thành client truy vấn SQL của InfluxDB 3.

### 3.3 InfluxDB 3.x

Client influxdb3-java là thư viện riêng cho InfluxDB 3. Tài liệu hiện hành công bố phiên bản **1.11.0** ngày 27-08-2026; thư viện yêu cầu Java 17 và tương thích đến Java 25. Nó dùng HTTP API để ghi Line Protocol và dùng Arrow Flight/gRPC để query SQL hoặc InfluxQL.

Một nhầm lẫn thường gặp là dùng Java client v2 để query InfluxDB 3. InfluxDB 3 có một số endpoint tương thích cho thao tác ghi v1/v2, nhưng endpoint /api/v2/query và công cụ dựa trên Flux của InfluxDB 2 không query được dữ liệu InfluxDB 3 Core. Với ứng dụng Java mới kết nối InfluxDB 3, dùng client v3 tương ứng.

### 3.4 Spring Boot auto-configuration qua các phiên bản

Spring Boot 3.3 và 3.4 vẫn mô tả auto-configuration cũ cho influxdb-java nhưng đánh dấu deprecated, khuyến nghị chuyển sang Java client mới. Tài liệu Spring Boot 4.2 không còn mục auto-configuration InfluxDB cũ. Vì vậy, không xây ứng dụng mới dựa trên giả định spring.influx.url luôn tạo sẵn client cho mọi thế hệ InfluxDB.

Với InfluxDB 3 Java client, cách rõ ràng là bind cấu hình riêng bằng ConfigurationProperties, tự khai báo Bean và inject client vào adapter. Tài liệu Java client v3 không yêu cầu dùng spring.influx.*.

## 4. Dependency và cấu hình môi trường

### 4.1 Maven dependency cho InfluxDB 3

Với ứng dụng Spring Boot dùng InfluxDB 3, thêm client v3:

```xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
    <version>1.11.0</version>
</dependency>
```

Ứng dụng web có thể cần thêm spring-boot-starter-web; nếu dùng Bean Validation, thêm spring-boot-starter-validation; nếu cần health/metrics endpoint, thêm spring-boot-starter-actuator. Chọn phiên bản Spring Boot và Java theo baseline của ứng dụng; dependency client InfluxDB không thay thế Spring Boot BOM.

### 4.2 Cấu hình kết nối

Đặt cấu hình kết nối ở một namespace của ứng dụng, ví dụ app.influxdb:

```yaml
app:
  influxdb:
    url: http://localhost:8181
    database: telemetry
    token: ${INFLUXDB_TOKEN}
```

Trong môi trường triển khai, Spring Boot có thể bind các biến môi trường APP_INFLUXDB_URL, APP_INFLUXDB_DATABASE và APP_INFLUXDB_TOKEN thành các thuộc tính tương ứng. Giá trị token trong ví dụ chỉ là biến được inject; không commit secret thật vào Git.

### 4.3 Tách cấu hình theo môi trường

Ví dụ:

- Local: endpoint localhost và database test.
- Integration test: endpoint của InfluxDB test instance và token riêng.
- Staging: endpoint staging, token chỉ có quyền trên database staging.
- Production: secret lấy từ secret manager hoặc biến môi trường được inject bởi nền tảng triển khai.

Không dùng cùng token admin cho Telegraf, dashboard, API và batch job. Cấp token tối thiểu theo quyền đọc/ghi và database mà ứng dụng thực sự cần.

## 5. Lớp cấu hình: bind properties và tạo client bean

### 5.1 Typed configuration properties

Tạo record cấu hình:

```java
package com.example.telemetry.infrastructure.influx;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.influxdb")
public record InfluxDbProperties(
    String url,
    String database,
    String token
) {}
```

Trong dự án production, bật validation cho các trường bắt buộc bằng Jakarta Bean Validation (NotBlank, Validated) và bảo đảm spring-boot-starter-validation có trên classpath. Có thể kiểm tra URL scheme, database name và token không rỗng ngay lúc khởi động để phát hiện lỗi cấu hình sớm.

### 5.2 Khai báo InfluxDBClient bean

```java
package com.example.telemetry.infrastructure.influx;

import com.influxdb.v3.client.InfluxDBClient;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InfluxDbProperties.class)
public class InfluxDbConfiguration {

    @Bean(destroyMethod = "close")
    public InfluxDBClient influxDBClient(InfluxDbProperties properties) {
        return InfluxDBClient.getInstance(
            properties.url(),
            properties.token().toCharArray(),
            properties.database()
        );
    }
}
```

InfluxDBClient triển khai AutoCloseable. Khai báo bean cho phép Spring quản lý vòng đời và gọi close() khi ApplicationContext dừng. Adapter nhận client qua constructor injection.

Không tạo một client mới trong mỗi method repository hoặc mỗi HTTP request. Client quản lý các thành phần HTTP và Flight SQL bên dưới; tạo một bean dùng chung giúp cấu hình nhất quán và tránh bỏ quên việc đóng tài nguyên.

### 5.3 Khi nào cần nhiều client bean?

Ứng dụng có thể cần tách client đọc và client ghi nếu dùng token khác nhau hoặc endpoint khác nhau. Khi đó:

- Đặt hai nhóm properties có tên riêng.
- Khai báo hai bean với Qualifier.
- Inject đúng client vào adapter tương ứng.
- Đóng từng client khi context dừng.

Không tách client chỉ vì có hai repository nếu chúng cùng endpoint, database và quyền. Tách credential theo nguyên tắc least privilege; không tạo thêm connection path nếu không có yêu cầu vận hành.

## 6. Lớp domain và port truy cập dữ liệu

### 6.1 Domain object không phụ thuộc InfluxDB

Ví dụ một mẫu nhiệt độ:

```java
package com.example.telemetry.domain;

import java.time.Instant;

public record TemperatureSample(
    String site,
    String deviceId,
    double temperatureC,
    Instant measuredAt
) {}
```

Kết quả đọc có thể có cùng trường hoặc bổ sung thông tin phục vụ API:

```java
package com.example.telemetry.domain;

import java.time.Instant;

public record TemperatureReading(
    Instant measuredAt,
    String site,
    String deviceId,
    double temperatureC
) {}
```

Domain model dùng kiểu Java rõ nghĩa: Instant cho thời điểm tuyệt đối, double cho nhiệt độ và String cho tag. Không đưa Point, WriteOptions, QueryOptions hoặc Stream<Object[]> vào domain.

### 6.2 Định nghĩa repository port

```java
package com.example.telemetry.port;

import com.example.telemetry.domain.TemperatureReading;
import com.example.telemetry.domain.TemperatureSample;

import java.util.List;

public interface SensorTimeseriesRepository {
    void append(TemperatureSample sample);

    List<TemperatureReading> findRecent(String site, String deviceId);
}
```

Tên interface mô tả khả năng nghiệp vụ cần dùng, không khóa ứng dụng vào tên class của một thư viện. Adapter InfluxDB sẽ triển khai interface này.

### 6.3 Vì sao không dùng JPA Repository?

InfluxDB lưu point time-series theo measurement/table, tags, fields và timestamp. Nó không cung cấp mô hình entity/primary key/foreign key giống một relational database. Spring Data JPA JpaRepository không phải abstraction mặc định cho InfluxDB.

Có thể đặt tên class là repository theo nghĩa pattern truy cập dữ liệu, nhưng phải tự định nghĩa interface và adapter. Không kỳ vọng Entity, Hibernate mapping hoặc Spring transaction tự động áp dụng cho point InfluxDB.

## 7. Adapter InfluxDB: chuyển domain object thành point

### 7.1 Phân loại tag, field và timestamp

Trong ví dụ cảm biến:

| Thành phần | Giá trị ví dụ | Vai trò |
|---|---|---|
| Table/measurement | env_sensor | Nhóm dữ liệu cảm biến |
| Tag site | hcm | Chiều phân nhóm/lọc |
| Tag device_id | sensor-01 | Thiết bị phát dữ liệu |
| Field temperature_c | 28.6 | Giá trị đo |
| Timestamp | 2026-12-07T10:15:00Z | Thời điểm phép đo |

Tag phù hợp với thuộc tính phân loại và thường được dùng trong filter/group. Field chứa giá trị đo hoặc nội dung sự kiện. Timestamp xác định thời điểm dữ liệu xảy ra, không phải thời điểm server nhận request nếu nghiệp vụ đã có event time.

Không đưa UUID request hoặc chuỗi ngẫu nhiên vào tag chỉ để tiện truy vết. Tag cardinality tăng nhanh có thể làm schema và truy vấn kém hiệu quả; chỉ chọn tag dimension có ý nghĩa truy vấn.

### 7.2 Triển khai adapter ghi dữ liệu

```java
package com.example.telemetry.infrastructure.influx;

import com.example.telemetry.domain.TemperatureSample;
import com.example.telemetry.domain.TemperatureReading;
import com.example.telemetry.port.SensorTimeseriesRepository;
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.Point;
import org.springframework.stereotype.Repository;

import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

@Repository
public class InfluxSensorRepository implements SensorTimeseriesRepository {

    private final InfluxDBClient client;

    public InfluxSensorRepository(InfluxDBClient client) {
        this.client = client;
    }

    @Override
    public void append(TemperatureSample sample) {
        Point point = Point.measurement("env_sensor")
            .setTag("site", sample.site())
            .setTag("device_id", sample.deviceId())
            .setField("temperature_c", sample.temperatureC())
            .setTimestamp(sample.measuredAt());

        client.writePoint(point);
    }

    @Override
    public List<TemperatureReading> findRecent(String site, String deviceId) {
        String sql = """
            SELECT time, site, device_id, temperature_c
            FROM env_sensor
            WHERE site = $site
              AND device_id = $deviceId
              AND time >= now() - INTERVAL '1 hour'
            ORDER BY time DESC
            LIMIT 100
            """;

        try (Stream<Object[]> rows = client.query(
                sql,
                Map.of("site", site, "deviceId", deviceId))) {

            return rows.map(row -> new TemperatureReading(
                Instant.ofEpochSecond(0, ((Number) row[0]).longValue()),
                (String) row[1],
                (String) row[2],
                ((Number) row[3]).doubleValue()
            )).toList();
        }
    }
}
```

Ví dụ dùng thứ tự cột cố định trong SELECT để ánh xạ kết quả. Với client v3, timestamp trả về từ query là số nanosecond kể từ Unix epoch; Instant.ofEpochSecond(0, nanos) chuyển giá trị đó về Instant. Đóng Stream bằng try-with-resources để giải phóng tài nguyên Flight SQL ngay cả khi mapping phát sinh exception.

### 7.3 Dùng named parameters cho giá trị truy vấn

Cú pháp $site và $deviceId là named parameters của Java client v3. Truyền giá trị qua map giúp không phải nối trực tiếp dữ liệu người dùng vào SQL.

Tên table và tên column là identifier; không thay chúng bằng input tùy ý từ HTTP request. Nếu cần chọn measurement/table động, dùng allowlist cố định và kiểm tra identifier trước khi tạo câu query.

### 7.4 Không dùng SELECT * trong API thường xuyên

Chỉ lấy các cột mà use case cần. Ví dụ API hiển thị nhiệt độ không cần tải thêm mọi field khác. Giới hạn time range và số dòng (LIMIT) để bảo vệ query node, băng thông và bộ nhớ ứng dụng.

## 8. Lớp nghiệp vụ: validation và use case

### 8.1 Service không biết chi tiết client

```java
package com.example.telemetry.application;

import com.example.telemetry.domain.TemperatureSample;
import com.example.telemetry.domain.TemperatureReading;
import com.example.telemetry.port.SensorTimeseriesRepository;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.List;

@Service
public class SensorService {

    private final SensorTimeseriesRepository repository;

    public SensorService(SensorTimeseriesRepository repository) {
        this.repository = repository;
    }

    public void record(
            String site,
            String deviceId,
            double temperatureC,
            Instant measuredAt) {

        if (site == null || site.isBlank()) {
            throw new IllegalArgumentException("site is required");
        }
        if (deviceId == null || deviceId.isBlank()) {
            throw new IllegalArgumentException("deviceId is required");
        }
        if (!Double.isFinite(temperatureC)) {
            throw new IllegalArgumentException("temperature must be finite");
        }
        if (measuredAt == null) {
            throw new IllegalArgumentException("measuredAt is required");
        }

        repository.append(new TemperatureSample(
            site,
            deviceId,
            temperatureC,
            measuredAt
        ));
    }

    public List<TemperatureReading> recent(String site, String deviceId) {
        return repository.findRecent(site, deviceId);
    }
}
```

Service kiểm tra hợp đồng nghiệp vụ rồi gọi port. Nó không tự tạo Point hoặc gọi client.query(). Nhờ vậy, unit test service chỉ cần một fake SensorTimeseriesRepository.

### 8.2 Đặt validation HTTP ở biên API

Request DTO có thể dùng Jakarta Bean Validation:

```java
public record TemperatureRequest(
    @jakarta.validation.constraints.NotBlank String site,
    @jakarta.validation.constraints.NotBlank String deviceId,
    @jakarta.validation.constraints.NotNull
    java.time.Instant measuredAt,
    double temperatureC
) {}
```

Controller nhận request đã được kiểm tra cú pháp, chuyển thành lời gọi service. Quy tắc nghiệp vụ như thiết bị có thuộc site đó không, nhiệt độ có nằm trong phạm vi sản phẩm chấp nhận không, hoặc timestamp có quá cũ không vẫn thuộc application/domain layer.

### 8.3 Controller chỉ điều phối HTTP

```java
@RestController
@RequestMapping("/api/sensors")
public class SensorController {

    private final SensorService service;

    public SensorController(SensorService service) {
        this.service = service;
    }

    @PostMapping("/temperature")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public void record(@Valid @RequestBody TemperatureRequest request) {
        service.record(
            request.site(),
            request.deviceId(),
            request.temperatureC(),
            request.measuredAt()
        );
    }
}
```

Controller không biết InfluxDB database, token, SQL hoặc measurement. Nếu sau này ingest qua Kafka hoặc MQTT, có thể gọi cùng SensorService mà không sao chép logic ghi.

## 9. Thời gian, precision và schema khi ghi từ Java

### 9.1 Dùng Instant cho thời điểm tuyệt đối

Dùng Instant cho timestamp đo đạc vì nó biểu diễn một thời điểm UTC trên timeline. LocalDateTime không có timezone/offset; nếu lấy nó làm event time mà không có quy ước chuyển đổi, cùng một giá trị có thể bị diễn giải khác nhau ở các server.

Java Instant có độ chính xác nanosecond. Java client v3 chuyển timestamp point sang nanosecond kể từ Unix epoch. Khi query, client cũng trả timestamp nanosecond; cần chuyển đổi đúng đơn vị trước khi đưa vào DTO.

### 9.2 Phân biệt event time và ingest time

- **Event time:** thời điểm cảm biến thực hiện phép đo.
- **Ingest time:** thời điểm ứng dụng hoặc InfluxDB nhận dữ liệu.

Nếu nghiệp vụ cần đo độ trễ ingest, lưu thêm field ingested_at hoặc metric riêng. Đừng ghi đè event time bằng Instant.now() trong repository khi thiết bị đã gửi timestamp hợp lệ.

### 9.3 Giữ kiểu field ổn định

Trong cùng table, temperature_c luôn phải có kiểu số phù hợp; không ghi lúc là chuỗi "28.6" và lúc là số 28.6. Null field không được ghi như một giá trị thông thường; nếu column chưa tồn tại trong schema, query tham chiếu nó có thể lỗi. Với database Enterprise explicit schema, khai báo table và field trước khi ingest.

### 9.4 Tag dimension có chủ đích

site và device_id hữu ích nếu dashboard thường lọc theo vị trí và thiết bị. Các giá trị có cardinality rất cao như request_id, trace_id hoặc email người dùng thường không phù hợp làm tag mặc định. Có thể lưu chúng thành field hoặc trong hệ thống log/tracing chuyên dụng tùy nhu cầu truy vấn.

## 10. Batch write và hiệu năng ở lớp adapter

### 10.1 Tránh một request cho từng point ở tải cao

writePoint() dễ hiểu cho một phép ghi đơn lẻ. Khi ingest nhiều mẫu, gom point thành danh sách rồi dùng writePoints() hoặc cơ chế batch phù hợp của client. Batch giảm overhead mạng và giúp kiểm soát throughput.

Ví dụ adapter có thể nhận một danh sách mẫu:

```java
public void appendBatch(List<TemperatureSample> samples) {
    List<Point> points = samples.stream()
        .map(sample -> Point.measurement("env_sensor")
            .setTag("site", sample.site())
            .setTag("device_id", sample.deviceId())
            .setField("temperature_c", sample.temperatureC())
            .setTimestamp(sample.measuredAt()))
        .toList();

    client.writePoints(points);
}
```

Đặt giới hạn batch theo kích thước và độ trễ chấp nhận được. Không giữ một danh sách không giới hạn trong bộ nhớ nếu producer nhanh hơn InfluxDB.

### 10.2 Batch khác transaction

Một batch là cách nhóm dữ liệu để gửi hiệu quả; nó không tạo transaction phân tán với database quan hệ, broker hoặc HTTP service. Nếu một nghiệp vụ vừa ghi đơn hàng vào PostgreSQL vừa ghi telemetry vào InfluxDB, @Transactional của Spring không tự rollback cả hai hệ thống.

Nếu cần đảm bảo phối hợp giữa hệ thống, dùng outbox/event-driven pattern hoặc quy trình bù trừ phù hợp. Không tuyên bố một thao tác ghi InfluxDB đã nằm trong transaction của JPA.

### 10.3 Client v2 có WriteApi riêng

Với InfluxDB 2.x, WriteApi có chế độ batch/asynchronous và callback; phải đóng API/client khi ứng dụng dừng để flush và giải phóng tài nguyên theo hướng dẫn thư viện. WriteApiBlocking dùng khi caller cần kết quả ghi đồng bộ. Không bê cách quản lý WriteApi của client v2 sang client v3 vì API và lifecycle khác nhau.

## 11. Xử lý lỗi và phân loại trách nhiệm

### 11.1 Adapter chuyển lỗi kỹ thuật thành lỗi hạ tầng

Adapter biết thao tác nào lỗi: write point, query, parse result hoặc timeout. Có thể bọc exception thư viện bằng exception của ứng dụng:

```java
public class TimeseriesStoreException extends RuntimeException {
    public TimeseriesStoreException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Ví dụ:

```java
@Override
public void append(TemperatureSample sample) {
    Point point = Point.measurement("env_sensor")
        .setTag("site", sample.site())
        .setTag("device_id", sample.deviceId())
        .setField("temperature_c", sample.temperatureC())
        .setTimestamp(sample.measuredAt());

    try {
        client.writePoint(point);
    } catch (RuntimeException ex) {
        throw new TimeseriesStoreException(
            "Unable to write temperature sample",
            ex
        );
    }
}
```

Không nuốt exception rồi trả về thành công. Nếu write thất bại, service/controller cần nhận được tín hiệu lỗi để retry có kiểm soát hoặc trả trạng thái phù hợp.

### 11.2 Không retry mọi lỗi như nhau

| Lỗi | Cách xử lý |
|---|---|
| Timeout hoặc kết nối tạm thời | Retry có giới hạn, backoff và jitter |
| Token hết hạn/401/403 | Sửa credential hoặc permission; retry lặp không giúp |
| Database/table sai | Sửa cấu hình hoặc schema |
| Kiểu field xung đột | Sửa mapping và schema trước khi gửi lại |
| SQL sai hoặc column không tồn tại | Sửa query/schema; không retry vô hạn |
| Server quá tải/429/503 | Backoff, giới hạn concurrency và theo dõi queue |

Nếu request ghi có thể được server nhận nhưng client mất response, retry có thể ghi lại point. Dùng cùng measurement, tag set và timestamp ổn định khi ghi lại cùng một phép đo; thiết kế thêm event ID nếu nghiệp vụ cần phân biệt hai event có cùng thời gian và tag.

### 11.3 Ánh xạ lỗi ở controller

Dùng ControllerAdvice để chuyển lỗi nghiệp vụ thành 4xx và lỗi hạ tầng thành 5xx/503 theo chính sách API. Không trả stack trace, token hoặc chi tiết endpoint nội bộ cho client HTTP.

## 12. Bảo mật và quản lý secret

- Lấy token từ secret manager hoặc biến môi trường.
- Không hardcode token trong Java source, application.yml được commit hoặc Docker image.
- Dùng token có quyền đọc/ghi đúng database cần thiết; tránh admin token.
- Bật TLS khi kết nối qua mạng không tin cậy và cấu hình CA/truststore đúng.
- Không ghi Authorization header, token hoặc toàn bộ Line Protocol vào log.
- Phân tách token theo môi trường và rotate khi nghi ngờ lộ.
- Giới hạn network access từ ứng dụng đến endpoint InfluxDB.

Một ứng dụng chỉ query dashboard không cần token write. Một ingest worker chỉ ghi telemetry có thể không cần quyền query. Tách credential theo workload giúp giảm tác động khi secret bị lộ.

## 13. Kiểm thử từng lớp

### 13.1 Unit test lớp nghiệp vụ

Dùng fake/mock SensorTimeseriesRepository để kiểm tra:

- Từ chối site/device rỗng.
- Từ chối nhiệt độ NaN hoặc vô cực.
- Không chấp nhận timestamp null.
- Gọi repository với đúng sample sau khi validation thành công.
- Trả kết quả đọc từ repository theo use case.

Unit test service không cần khởi động InfluxDB.

### 13.2 Unit test adapter

Mock InfluxDBClient để xác minh adapter gọi writePoint, writePoints và query với dữ liệu phù hợp. Kiểm tra query sử dụng named parameters và adapter chuyển timestamp nanosecond chính xác.

### 13.3 Integration test với InfluxDB thật

Dùng InfluxDB instance riêng cho integration test, cùng thế hệ và edition với môi trường triển khai. Tạo database test, ghi một sample, query lại theo tag/time range và xác minh field cùng timestamp. Không chạy integration test xóa dữ liệu trên database production.

### 13.4 Kiểm tra cấu hình khi khởi động

Test ứng dụng khi thiếu URL, database hoặc token. Ứng dụng nên fail fast với lỗi cấu hình dễ hiểu thay vì khởi động rồi chỉ lỗi khi request đầu tiên được gửi đến.

## 14. Quan sát và vận hành

### 14.1 Log có ngữ cảnh nhưng không lộ dữ liệu nhạy cảm

Log nên có operation name, database alias, measurement, thời gian xử lý, số point trong batch và correlation ID của ứng dụng. Không ghi token, header Authorization hoặc payload đầy đủ nếu chứa dữ liệu nhạy cảm.

### 14.2 Metrics ứng dụng

Có thể xuất metric qua Micrometer/Actuator:

- Số lần ghi thành công/thất bại.
- Độ trễ write/query.
- Số point mỗi batch.
- Số lần retry và số retry đã hết giới hạn.
- Kích thước hàng đợi ingest trong ứng dụng.
- Số kết quả query và thời gian mapping.

Không chỉ theo dõi trạng thái TCP/health. Một client có thể kết nối được nhưng query bị từ chối do token, database hoặc schema sai.

### 14.3 Health check và readiness

Health check nên kiểm tra khả năng kết nối theo timeout ngắn và không query một tập dữ liệu lớn. Không gọi health endpoint InfluxDB trên mọi request nghiệp vụ. Nếu InfluxDB tạm mất kết nối, xác định API nào có thể trả 503, API nào có thể xếp hàng có giới hạn và API nào phải từ chối để tránh mất dữ liệu.

## 15. Những cách tổ chức dễ gây lỗi

| Cách làm | Vấn đề | Cách tổ chức tốt hơn |
|---|---|---|
| Controller tự gọi InfluxDBClient | HTTP layer phụ thuộc thư viện và SQL | Controller gọi application service |
| Mỗi request tạo client mới | Lặp tài nguyên và khó quản lý close | Đăng ký một client bean theo lifecycle |
| Service ghép Line Protocol | Quy tắc nghiệp vụ lẫn chi tiết storage | Repository adapter tạo Point/Line Protocol |
| Dùng JpaRepository cho measurement | Sai abstraction và kỳ vọng transaction | Tạo repository port riêng |
| Dùng @Transactional để bao cả JPA và InfluxDB | Không có transaction nguyên tử chung | Outbox hoặc saga/compensation |
| Nối user input vào SQL | Rủi ro injection và lỗi identifier | Named parameters cho value, allowlist cho identifier |
| Dùng LocalDateTime không timezone | Timestamp có thể bị lệch | Dùng Instant hoặc offset-aware type |
| Query SELECT * không giới hạn | Tải quá nhiều dữ liệu | Chọn column, time range và LIMIT |
| Dùng client v2 để query InfluxDB 3 | API /api/v2/query không tương thích cho query InfluxDB 3 | Dùng influxdb3-java |
| Dùng auto-config spring.influx.* cho InfluxDB 3 | Cấu hình thuộc client cũ | Tạo bean v3 rõ ràng |

## 16. Ví dụ luồng hoàn chỉnh

Một yêu cầu POST nhận mẫu cảm biến:

1. SensorController nhận TemperatureRequest.
2. Bean Validation kiểm tra field bắt buộc và định dạng.
3. SensorService kiểm tra quy tắc domain và tạo TemperatureSample.
4. SensorTimeseriesRepository xác định thao tác append.
5. InfluxSensorRepository chuyển sample thành Point.
6. InfluxDBClient ghi Line Protocol vào database telemetry.
7. Lỗi kỹ thuật được chuyển thành TimeseriesStoreException.
8. Controller trả response phù hợp, còn log/metrics ghi nhận thời gian và kết quả thao tác.

Khi đọc dữ liệu, service gọi findRecent; adapter query SQL với named parameters, đóng stream, chuyển timestamp nanosecond thành Instant và trả danh sách domain reading. Controller chuyển reading thành response DTO. Mỗi lớp chỉ biết hợp đồng của lớp ngay bên dưới nó.

## 17. Bài tập tự kiểm tra

### Bài A — Chọn Java client

Ứng dụng kết nối InfluxDB 3 và cần query bằng SQL. Nên chọn client nào?

**Đáp án:** com.influxdb:influxdb3-java. Client v3 ghi qua HTTP Line Protocol và query SQL/InfluxQL qua Arrow Flight; client v2 không query được dữ liệu InfluxDB 3 qua /api/v2/query.

### Bài B — Client lifecycle

Vì sao không tạo InfluxDBClient trong từng method của repository?

**Đáp án:** Client quản lý tài nguyên HTTP/Flight và triển khai AutoCloseable. Tạo bean dùng chung giúp Spring quản lý lifecycle và đóng client khi context dừng.

### Bài C — Ranh giới nghiệp vụ

Quy tắc “nhiệt độ phải nằm trong dải cho phép của loại thiết bị” nên nằm ở đâu?

**Đáp án:** Application/domain service. Adapter chỉ chuyển sample thành point và thực hiện truy vấn/ghi.

### Bài D — Timestamp

Query v3 trả timestamp dưới dạng số nanosecond kể từ Unix epoch. Có thể coi số đó là milliseconds không?

**Đáp án:** Không. Phải chuyển theo nanosecond; dùng nhầm milliseconds sẽ làm thời điểm sai nhiều bậc độ lớn.

### Bài E — Spring transaction

Một service có @Transactional ghi PostgreSQL rồi ghi InfluxDB. Nếu write InfluxDB thất bại, PostgreSQL có tự rollback theo transaction đó không?

**Đáp án:** Không. Spring transaction manager của PostgreSQL không bao trùm InfluxDB client. Cần outbox hoặc cơ chế bù trừ nếu hai thao tác phải được phối hợp.

### Bài F — Query parameters

Vì sao nên dùng client.query(sql, Map.of(...)) thay vì nối site từ request vào chuỗi SQL?

**Đáp án:** Named parameters tách giá trị khỏi câu query và giảm nguy cơ SQL injection. Identifier động vẫn phải kiểm tra bằng allowlist.

### Bài G — Spring Boot auto-configuration

Có thể dùng spring.influx.url để cấu hình client v3 không?

**Đáp án:** Không nên giả định như vậy. Namespace auto-configuration cũ gắn với client InfluxDB thế hệ trước và đã bị deprecated; với client v3, bind properties riêng và tạo bean rõ ràng.

## 18. Checklist triển khai

- [ ] Đã xác định InfluxDB 1.x, 2.x hay 3.x và chọn đúng Java client.
- [ ] Đã kiểm tra Java/Spring Boot baseline tương thích với client.
- [ ] URL, database và token được bind qua cấu hình riêng.
- [ ] Secret lấy từ environment/secret manager, không commit vào Git.
- [ ] Client được tạo thành Spring bean và đóng khi context dừng.
- [ ] Controller không gọi trực tiếp InfluxDB client.
- [ ] Business service không phụ thuộc Point, Line Protocol hoặc SQL.
- [ ] Repository adapter quản lý write/query và ánh xạ dữ liệu.
- [ ] Tags, fields và timestamp có kiểu dữ liệu nhất quán.
- [ ] Dùng Instant hoặc kiểu thời gian có timezone rõ ràng.
- [ ] Query có time range, column projection và giới hạn kết quả.
- [ ] Query value dùng named parameters.
- [ ] Query stream được đóng đúng cách.
- [ ] Write batch được giới hạn theo kích thước và độ trễ.
- [ ] Retry phân biệt lỗi tạm thời và lỗi cấu hình/schema/permission.
- [ ] Không giả định @Transactional bao trùm InfluxDB.
- [ ] Có unit test service, test adapter và integration test với server phù hợp.
- [ ] Log/metrics có ngữ cảnh nhưng không chứa token hoặc payload nhạy cảm.
- [ ] Health check có timeout và không tạo tải query lớn.
- [ ] Đã kiểm tra runtime flags cần thiết cho Java/Apache Arrow theo phiên bản client.

## 19. Kết luận

Tổ chức ứng dụng Spring Boot quanh InfluxDB hiệu quả nhất khi tách rõ cấu hình, truy cập dữ liệu và nghiệp vụ. Configuration bind endpoint/database/token và quản lý một client bean; repository adapter chuyển domain object thành point, thực thi SQL và ánh xạ kết quả; service giữ validation và quy tắc nghiệp vụ; controller chỉ làm nhiệm vụ HTTP.

Phải chọn đúng client theo thế hệ server. InfluxDB 1.x dùng client v1; InfluxDB 2.x dùng client v2/Flux; InfluxDB 3 dùng influxdb3-java với HTTP Line Protocol và Arrow Flight SQL. Không dùng spring.influx.* hoặc Spring Data/JPA như một abstraction chung cho mọi thế hệ. Quản lý timestamp bằng Instant, query có giới hạn và tham số hóa, đóng stream/client đúng lifecycle, xử lý lỗi có phân loại và không giả định transaction Spring bao trùm InfluxDB. Những ranh giới này giúp ứng dụng dễ kiểm thử, dễ nâng cấp và giảm rủi ro khi tích hợp telemetry vào nghiệp vụ.

### Tài liệu chính thức

- [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/).
- [InfluxDB 3 Core — Client libraries and API compatibility](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/).
- [InfluxDB 3 Core — Java client API reference](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBClient.html).
- [InfluxDB 1.x — Java client](https://github.com/influxdata/influxdb-java).
- [InfluxDB 2.x — Java client](https://github.com/influxdata/influxdb-client-java).
- [InfluxDB 2.x — Java client releases and Spring module compatibility](https://github.com/influxdata/influxdb-client-java/releases).
- [Spring Boot 3.3 — NoSQL technologies and InfluxDB auto-configuration](https://docs.spring.io/spring-boot/3.3/reference/data/nosql.html).
- [Spring Boot 4.2 — Reference documentation](https://docs.spring.io/spring-boot/reference/data/nosql.html).
