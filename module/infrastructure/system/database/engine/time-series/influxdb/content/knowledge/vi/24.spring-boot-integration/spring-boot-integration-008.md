# Ánh xạ lỗi cơ sở dữ liệu thành lỗi ứng dụng có thể xử lý

> **Chương:** Tích hợp Spring Boot  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — tổ chức và truy vấn dữ liệu chuỗi thời gian trong InfluxDB cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp, các thế hệ InfluxDB và ngôn ngữ truy vấn phù hợp; thực hành thu thập dữ liệu bằng Telegraf, lưu giữ dữ liệu, cảnh báo và tối ưu vận hành.

## 1. Vì sao cần một lớp chuyển đổi lỗi?

Trong Spring Boot, service thường gọi InfluxDB qua Java client rồi trả kết quả cho REST controller. Nếu exception từ client đi thẳng lên HTTP layer, API có thể:

- Trả status code không nhất quán giữa các endpoint.
- Để lộ URL, database, câu SQL, line protocol hoặc chi tiết nội bộ của server.
- Biến lỗi token của service thành `401 Unauthorized` khiến người gọi API tưởng token của họ sai.
- Retry cả batch ghi dù InfluxDB đã nhận một phần dữ liệu.
- Trả `500` cho mọi trường hợp, khiến client không biết lỗi nào có thể thử lại.

Giải pháp là chuyển exception hạ tầng thành **lỗi ứng dụng có mã ổn định** tại ranh giới repository/service. REST layer sau đó ánh xạ lỗi ứng dụng thành HTTP Problem Details theo RFC 9457. Nhờ vậy, hợp đồng API không phụ thuộc trực tiếp vào package exception của InfluxDB hoặc Arrow Flight.

```mermaid
flowchart TD
    A["REST Controller"] --> B["Application Service"]
    B --> C["Influx Repository / Adapter"]
    C --> D["influxdb3-java"]
    D --> E["InfluxDB 3"]
    D --> F["HTTP API exception"]
    D --> G["Arrow Flight exception"]
    F --> H["InfluxFailureTranslator"]
    G --> H
    H --> I["Application exception"]
    I --> J["@RestControllerAdvice"]
    J --> K["HTTP ProblemDetail"]
```

Lớp chuyển đổi phải giữ được nguyên nhân gốc cho log và chẩn đoán, nhưng chỉ công bố thông tin an toàn cho người gọi.

## 2. Exception thực tế của InfluxDB 3 Java client

Ví dụ trong bài dùng `influxdb3-java` **1.11.0**. Client này dùng HTTP API cho write và Apache Arrow Flight/gRPC cho query; hai đường có thể phát ra các loại exception khác nhau. <sup>[1], [2]</sup>

### 2.1. Cây exception của client

| Exception | Kế thừa | Thông tin có thể đọc | Ý nghĩa |
| --- | --- | --- | --- |
| `InfluxDBApiException` | `RuntimeException` | `getMessage()`, `getCause()` | Lỗi tổng quát khi tương tác InfluxDB |
| `InfluxDBApiHttpException` | `InfluxDBApiException` | `statusCode()`, `headers()`, `getHeader(name)` | Server trả HTTP status lỗi |
| `InfluxDBPartialWriteException` | `InfluxDBApiHttpException` | `lineErrors()` | Một số line trong write payload bị từ chối |
| `FlightRuntimeException` | `RuntimeException` của Arrow | `status().code()`, `status().description()` | Một Flight RPC thất bại |

`InfluxDBApiHttpException` cung cấp status code và response headers; không cần phân tích chuỗi message để suy ra HTTP status. `FlightRuntimeException` mang `CallStatus`, trong đó `code()` trả về `FlightStatusCode`. <sup>[3], [4], [5]</sup>

### 2.2. Partial write là trường hợp đặc biệt

`InfluxDBPartialWriteException` chứa danh sách `LineError`. Mỗi phần tử có:

- `lineNumber()`: số thứ tự line trong payload, có thể null nếu server không trả.
- `errorMessage()`: nguyên nhân từ chối line.
- `originalLine()`: line protocol gốc, có thể null.

Exception này chỉ được Java client 1.11.0 tạo khi đồng thời thỏa điều kiện: HTTP status 400, response có `data` là array line errors, `accept_partial=true` và write endpoint là `/api/v3/write_lp`. Nếu dùng `/api/v2/write`, hoặc tắt partial writes, không có cùng dạng exception có cấu trúc này. <sup>[3], [6]</sup>

Điều này quan trọng vì HTTP 400 không luôn có nghĩa toàn bộ batch thất bại. Với `/api/v3/write_lp` và `accept_partial=true`, các line hợp lệ đã được ghi, còn line lỗi bị từ chối. Không retry nguyên batch một cách mù quáng.

### 2.3. Flight status cho truy vấn

Query đi qua Flight/gRPC có thể phát `FlightRuntimeException`. Một số status thường gặp:

| `FlightStatusCode` | Ý nghĩa |
| --- | --- |
| `INVALID_ARGUMENT` | Tham số hoặc câu query không hợp lệ |
| `NOT_FOUND` | Resource được yêu cầu không tồn tại |
| `UNAUTHENTICATED` | Client chưa xác thực |
| `UNAUTHORIZED` | Client đã xác thực nhưng không có quyền |
| `TIMED_OUT` | Query vượt deadline |
| `RESOURCE_EXHAUSTED` | Hết quota hoặc tài nguyên |
| `UNAVAILABLE` | Server hiện không thể xử lý |
| `INTERNAL`, `UNKNOWN` | Lỗi nội bộ hoặc không xác định |

Đọc mã qua `exception.status().code()`; `status().description()` chỉ nên dùng cho log nội bộ. Không dựa vào việc tìm từ khóa trong `getMessage()` vì message có thể thay đổi theo phiên bản Arrow hoặc server. <sup>[4], [5]</sup>

## 3. Phân loại lỗi trước khi ánh xạ HTTP

Không ánh xạ máy móc status của InfluxDB thành cùng status cho người gọi REST. Cần xem lỗi phát sinh ở thao tác nào và credential nào bị từ chối.

| Nguồn lỗi | Ngữ cảnh | Lỗi ứng dụng | HTTP gợi ý |
| --- | --- | --- | --- |
| HTTP 400 khi ghi line protocol | Dữ liệu đầu vào không hợp lệ | `INVALID_DATA` | 400 |
| Partial write | Một số line đã ghi, một số line bị từ chối | `PARTIAL_WRITE` | 422 |
| HTTP 401/403 từ InfluxDB | Token cấu hình ở backend sai hoặc thiếu quyền | `UPSTREAM_CREDENTIALS` | 502 |
| HTTP/Flight NOT_FOUND | Database/table hoặc resource không tồn tại | `RESOURCE_NOT_FOUND` | 404 hoặc 503 tùy cấu hình |
| HTTP 413 | Payload vượt giới hạn | `PAYLOAD_TOO_LARGE` | 413 |
| HTTP 422 | Schema/giới hạn dữ liệu không chấp nhận | `SCHEMA_LIMIT` | 422 |
| HTTP 429 hoặc Flight RESOURCE_EXHAUSTED | Hết quota hoặc bị giới hạn tài nguyên | `RATE_LIMITED` | 503 |
| Flight TIMED_OUT / deadline | Query vượt thời gian cho phép | `TIMEOUT` | 504 |
| Flight UNAVAILABLE / connect timeout | Dịch vụ chưa sẵn sàng | `UNAVAILABLE` | 503 |
| HTTP 5xx / Flight INTERNAL | Lỗi upstream | `UPSTREAM_FAILURE` | 502 |

**Lưu ý về ngữ cảnh:** nếu người dùng API được phép chọn database/table và resource đó thực sự không tồn tại, 404 là hợp lý. Nếu database được cấu hình cố định trong backend nhưng bị xóa hoặc cấu hình sai, đây là lỗi dependency/configuration; cân nhắc 503 thay vì nói người gọi đã yêu cầu sai resource.

Tương tự, HTTP 401/403 từ InfluxDB thường nói về token service-to-service. Không trả 401 cho client REST vì credential của client REST là một lớp xác thực khác. Nếu người dùng REST không có quyền truy cập tài nguyên, kiểm tra authorization của ứng dụng trước khi gọi InfluxDB và trả 403 từ chính ứng dụng.

## 4. Tạo kiểu lỗi ứng dụng độc lập với InfluxDB

Controller không cần biết `FlightRuntimeException` hay `InfluxDBApiHttpException`. Tạo enum mã lỗi và exception riêng của ứng dụng. Mỗi public type Java dưới đây đặt trong file riêng:

```java
import java.util.List;
import org.springframework.http.HttpStatus;

public enum StoreFailure {
    INVALID_DATA,
    QUERY_REJECTED,
    PARTIAL_WRITE,
    UPSTREAM_CREDENTIALS,
    RESOURCE_NOT_FOUND,
    PAYLOAD_TOO_LARGE,
    SCHEMA_LIMIT,
    RATE_LIMITED,
    TIMEOUT,
    UNAVAILABLE,
    UPSTREAM_FAILURE;

    public HttpStatus httpStatus() {
        return switch (this) {
            case INVALID_DATA, QUERY_REJECTED -> HttpStatus.BAD_REQUEST;
            case PARTIAL_WRITE, SCHEMA_LIMIT -> HttpStatus.UNPROCESSABLE_ENTITY;
            case UPSTREAM_CREDENTIALS, UPSTREAM_FAILURE -> HttpStatus.BAD_GATEWAY;
            case RESOURCE_NOT_FOUND -> HttpStatus.NOT_FOUND;
            case PAYLOAD_TOO_LARGE -> HttpStatus.PAYLOAD_TOO_LARGE;
            case RATE_LIMITED, UNAVAILABLE -> HttpStatus.SERVICE_UNAVAILABLE;
            case TIMEOUT -> HttpStatus.GATEWAY_TIMEOUT;
        };
    }

    public boolean retryableFor(InfluxOperation operation) {
        // A timed-out write may already have reached InfluxDB.
        if (operation == InfluxOperation.WRITE) {
            return false;
        }
        return switch (this) {
            case RATE_LIMITED, TIMEOUT, UNAVAILABLE -> true;
            default -> false;
        };
    }

    public String publicDetail() {
        return switch (this) {
            case INVALID_DATA -> "Dữ liệu gửi lên không hợp lệ.";
            case QUERY_REJECTED -> "Yêu cầu truy vấn không hợp lệ.";
            case PARTIAL_WRITE -> "Một phần dữ liệu không được chấp nhận.";
            case UPSTREAM_CREDENTIALS -> "Dịch vụ lưu trữ chưa được cấu hình quyền truy cập hợp lệ.";
            case RESOURCE_NOT_FOUND -> "Không tìm thấy tài nguyên dữ liệu được yêu cầu.";
            case PAYLOAD_TOO_LARGE -> "Khối dữ liệu vượt giới hạn cho phép.";
            case SCHEMA_LIMIT -> "Dữ liệu vượt giới hạn schema của kho lưu trữ.";
            case RATE_LIMITED -> "Kho lưu trữ đang giới hạn tải; hãy thử lại sau.";
            case TIMEOUT -> "Kho lưu trữ không hoàn tất yêu cầu trong thời gian cho phép.";
            case UNAVAILABLE -> "Dịch vụ lưu trữ hiện chưa sẵn sàng.";
            case UPSTREAM_FAILURE -> "Không thể hoàn tất thao tác với kho lưu trữ.";
        };
    }
}

public record RejectedLine(Integer lineNumber, String reason) {}

public final class InfluxStoreException extends RuntimeException {
    private final InfluxOperation operation;
    private final StoreFailure failure;
    private final List<RejectedLine> rejectedLines;

    public InfluxStoreException(
            InfluxOperation operation,
            StoreFailure failure,
            List<RejectedLine> rejectedLines,
            Throwable cause) {
        super(failure.publicDetail(), cause);
        this.operation = operation;
        this.failure = failure;
        this.rejectedLines = List.copyOf(rejectedLines);
    }

    public InfluxOperation operation() {
        return operation;
    }

    public StoreFailure failure() {
        return failure;
    }

    public List<RejectedLine> rejectedLines() {
        return rejectedLines;
    }

    public HttpStatus httpStatus() {
        return failure.httpStatus();
    }

    public boolean retryable() {
        return failure.retryableFor(operation);
    }
}
```

`RejectedLine` chỉ giữ số thứ tự và thông báo đã làm sạch. Không đưa `originalLine()` vào response mặc định: line protocol có thể chứa định danh thiết bị, dữ liệu khách hàng hoặc giá trị nhạy cảm. Exception gốc vẫn được giữ làm cause để log nội bộ có kiểm soát.

## 5. Viết InfluxFailureTranslator

Translator nhận cả thao tác đang thực hiện (`QUERY` hoặc `WRITE`) và exception gốc. Cùng một mã lỗi server có thể cần cách diễn giải khác nhau tùy operation: HTTP 400 khi ghi thường là dữ liệu không hợp lệ, còn HTTP 400 khi query thường là câu query/argument bị từ chối.

```java
public enum InfluxOperation {
    QUERY,
    WRITE
}
```

```java
import com.influxdb.v3.client.InfluxDBApiHttpException;
import com.influxdb.v3.client.InfluxDBPartialWriteException;
import org.apache.arrow.flight.FlightRuntimeException;
import org.apache.arrow.flight.FlightStatusCode;

import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.net.UnknownHostException;
import java.util.List;
import javax.net.ssl.SSLException;

public final class InfluxFailureTranslator {

    public InfluxStoreException translate(
            InfluxOperation operation,
            RuntimeException cause) {

        // Phải bắt subclass trước InfluxDBApiHttpException.
        if (cause instanceof InfluxDBPartialWriteException partial) {
            List<RejectedLine> lines = partial.lineErrors().stream()
                .map(line -> new RejectedLine(
                    line.lineNumber(),
                    "Line bị từ chối bởi validation hoặc schema."
                ))
                .toList();
            return new InfluxStoreException(
                InfluxOperation.WRITE, StoreFailure.PARTIAL_WRITE, lines, cause
            );
        }

        if (cause instanceof InfluxDBApiHttpException http) {
            return translateHttp(operation, http);
        }

        if (hasCause(cause, SocketTimeoutException.class)) {
            return failure(operation, StoreFailure.TIMEOUT, cause);
        }
        if (hasCause(cause, ConnectException.class)) {
            return failure(operation, StoreFailure.UNAVAILABLE, cause);
        }
        if (hasCause(cause, UnknownHostException.class)
                || hasCause(cause, SSLException.class)) {
            return failure(operation, StoreFailure.UPSTREAM_FAILURE, cause);
        }

        if (cause instanceof FlightRuntimeException flight) {
            return translateFlight(operation, flight);
        }

        return failure(operation, StoreFailure.UPSTREAM_FAILURE, cause);
    }

    private InfluxStoreException translateHttp(
            InfluxOperation operation,
            InfluxDBApiHttpException exception) {

        int status = exception.statusCode();
        StoreFailure failure;

        if (status == 400) {
            failure = operation == InfluxOperation.WRITE
                ? StoreFailure.INVALID_DATA
                : StoreFailure.QUERY_REJECTED;
        } else if (status == 401 || status == 403) {
            failure = StoreFailure.UPSTREAM_CREDENTIALS;
        } else if (status == 404) {
            failure = StoreFailure.RESOURCE_NOT_FOUND;
        } else if (status == 408) {
            failure = StoreFailure.TIMEOUT;
        } else if (status == 413) {
            failure = StoreFailure.PAYLOAD_TOO_LARGE;
        } else if (status == 422) {
            failure = StoreFailure.SCHEMA_LIMIT;
        } else if (status == 429) {
            failure = StoreFailure.RATE_LIMITED;
        } else if (status == 503) {
            failure = StoreFailure.UNAVAILABLE;
        } else {
            failure = StoreFailure.UPSTREAM_FAILURE;
        }

        return failure(operation, failure, exception);
    }

    private InfluxStoreException translateFlight(
            InfluxOperation operation,
            FlightRuntimeException exception) {

        FlightStatusCode code = exception.status().code();
        StoreFailure failure = switch (code) {
            case INVALID_ARGUMENT -> operation == InfluxOperation.WRITE
                ? StoreFailure.INVALID_DATA
                : StoreFailure.QUERY_REJECTED;
            case NOT_FOUND -> StoreFailure.RESOURCE_NOT_FOUND;
            case UNAUTHENTICATED, UNAUTHORIZED ->
                StoreFailure.UPSTREAM_CREDENTIALS;
            case TIMED_OUT -> StoreFailure.TIMEOUT;
            case RESOURCE_EXHAUSTED -> StoreFailure.RATE_LIMITED;
            case UNAVAILABLE -> StoreFailure.UNAVAILABLE;
            default -> StoreFailure.UPSTREAM_FAILURE;
        };

        return failure(operation, failure, exception);
    }

    private static InfluxStoreException failure(
            InfluxOperation operation,
            StoreFailure failure,
            Throwable cause) {
        return new InfluxStoreException(operation, failure, List.of(), cause);
    }

    private static boolean hasCause(
            Throwable error,
            Class<? extends Throwable> expectedType) {
        for (Throwable current = error;
                current != null && current.getCause() != current;
                current = current.getCause()) {
            if (expectedType.isInstance(current)) {
                return true;
            }
        }
        return false;
    }
}
```

### 5.1. Những nguyên tắc trong translator

1. Bắt `InfluxDBPartialWriteException` trước `InfluxDBApiHttpException`, vì nó là subclass của HTTP exception.
2. Dùng `statusCode()` cho HTTP write errors và `status().code()` cho Flight errors.
3. Giữ cause gốc để log stack trace, nhưng không trả `getMessage()` cho REST caller.
4. Phân biệt `UNAUTHENTICATED` của token InfluxDB với lỗi xác thực của người dùng ứng dụng.
5. Chỉ đánh dấu retryable cho lỗi có khả năng tạm thời; lỗi schema, query syntax và credentials không tự hết khi retry.

`NOT_FOUND` cần thêm ngữ cảnh nghiệp vụ. Nếu tên database đến từ cấu hình backend, hãy coi database mất tích là lỗi cấu hình/upstream; nếu API cho phép người dùng truy vấn một resource cụ thể thì có thể trả 404.

## 6. Đăng ký InfluxDB client như Spring singleton

Với Spring Boot, tạo một bean dùng chung theo vòng đời ứng dụng. `InfluxDBClient` quản lý HTTP write client và Flight query client; khởi tạo mới cho mỗi HTTP request làm tăng chi phí kết nối, TLS/gRPC setup và tài nguyên Arrow. Đóng client khi Spring context shutdown.

### 6.1. Externalize cấu hình

```yaml
app:
  influx:
    url: ${INFLUX_URL}
    database: ${INFLUX_DATABASE}
    token: ${INFLUX_TOKEN}
    query-timeout: 8s
    write-timeout: 10s

spring:
  mvc:
    problemdetails:
      enabled: true
```

Không lưu token thật vào `application.yml` được commit. Dùng environment variable, secret store của nền tảng hoặc secret manager. Không in toàn bộ configuration object ra log vì nó có thể chứa token.

### 6.2. Bind properties và tạo bean

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

```java
import java.time.Duration;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.influx")
public record InfluxProperties(
    @NotBlank String url,
    @NotBlank String database,
    @NotBlank String token,
    @NotNull Duration queryTimeout,
    @NotNull Duration writeTimeout
) {}
```

```java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.config.ClientConfig;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxClientConfiguration {

    @Bean(destroyMethod = "close")
    InfluxDBClient influxDBClient(InfluxProperties properties) {
        ClientConfig config = new ClientConfig.Builder()
            .host(properties.url())
            .token(properties.token().toCharArray())
            .database(properties.database())
            .queryTimeout(properties.queryTimeout())
            .writeTimeout(properties.writeTimeout())
            .build();

        return InfluxDBClient.getInstance(config);
    }
}
```

`queryTimeout` đặt gRPC deadline mặc định cho query; nếu để null, query có thể chờ vô hạn. `writeTimeout` áp dụng cho HTTP Write API. Thuộc tính `timeout` cũ đã deprecated trong Java client 1.4.0; cấu hình riêng hai timeout sẽ rõ ràng hơn. <sup>[7]</sup>

### 6.3. Phạm vi vòng đời

- Inject bean vào repository/service bằng constructor injection.
- Không gọi `InfluxDBClient.getInstance()` bên trong controller hoặc từng method service.
- Không đóng client sau mỗi query; đóng stream query sau khi tiêu thụ và để Spring đóng client ở shutdown.
- Nếu ứng dụng cần nhiều database, có thể tạo client bean theo từng cấu hình/database hoặc truyền `WriteOptions`/`QueryOptions` có database phù hợp; không thay đổi mutable global config theo từng request.
- Khi chạy nhiều replica Spring Boot, mỗi replica có client riêng và phải tính tổng số kết nối/đồng thời tới InfluxDB.

## 7. Chuyển lỗi tại repository/service boundary

Không để controller bắt trực tiếp exception của thư viện InfluxDB. Repository/adapter là nơi biết operation nào đang chạy và có thể chuyển exception kỹ thuật sang `InfluxStoreException`.

### 7.1. Query repository

```java
import com.influxdb.v3.client.InfluxDBClient;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;
import org.springframework.stereotype.Repository;

@Repository
public class SensorQueryRepository {
    private final InfluxDBClient client;
    private final InfluxFailureTranslator translator;

    public SensorQueryRepository(
            InfluxDBClient client,
            InfluxFailureTranslator translator) {
        this.client = client;
        this.translator = translator;
    }

    public List<Map<String, Object>> latestByDevice(
            String deviceId,
            String startTime) {

        String sql = """
            SELECT time, device_id, temperature_c
            FROM sensor_readings
            WHERE device_id = $device
              AND time >= $start_time
            ORDER BY time DESC
            LIMIT 200
            """;

        Map<String, Object> parameters = Map.of(
            "device", deviceId,
            "start_time", startTime
        );

        try (Stream<Map<String, Object>> rows =
                 client.queryRows(sql, parameters)) {
            return rows.toList();
        } catch (RuntimeException exception) {
            throw translator.translate(InfluxOperation.QUERY, exception);
        }
    }
}
```

Đặt cả thao tác tiêu thụ stream trong `try` vì lỗi Flight có thể chỉ xuất hiện khi đọc batch tiếp theo, không nhất thiết ngay lúc gọi `queryRows()`. `try-with-resources` đóng stream ngay cả khi iterator phát exception.

### 7.2. Write repository với partial-write support

Java client 1.11.0 mặc định dùng V2 write API (`useV2Api=true`). `acceptPartial` chỉ áp dụng khi write qua V3 endpoint; khi dùng V2 endpoint, tùy chọn này bị bỏ qua. Muốn nhận `InfluxDBPartialWriteException`, cần cấu hình `useV2Api(false)` cho write này. <sup>[3], [6]</sup>

```java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.write.WriteOptions;
import java.util.List;
import org.springframework.stereotype.Repository;

@Repository
public class SensorWriteRepository {
    private final InfluxDBClient client;
    private final InfluxFailureTranslator translator;

    private final WriteOptions partialWriteOptions =
        new WriteOptions.Builder()
            .useV2Api(false)
            .acceptPartial(true)
            .build();

    public SensorWriteRepository(
            InfluxDBClient client,
            InfluxFailureTranslator translator) {
        this.client = client;
        this.translator = translator;
    }

    public void writeBatch(List<String> lineProtocol) {
        try {
            client.writeRecords(lineProtocol, partialWriteOptions);
        } catch (RuntimeException exception) {
            throw translator.translate(InfluxOperation.WRITE, exception);
        }
    }
}
```

Nếu nghiệp vụ yêu cầu batch all-or-nothing, đặt `acceptPartial(false)` trên V3 write endpoint và thiết kế lại response/error handling theo chế độ đó. Khi partial acceptance bật, chỉ retry các line bị từ chối sau khi sửa nguyên nhân; các line thành công không nên được gửi lại một cách mù quáng. Nếu dùng V2 write endpoint, `acceptPartial` bị bỏ qua và endpoint từ chối toàn batch khi có line lỗi. <sup>[6], [8]</sup>

### 7.3. Không làm mất nguyên nhân gốc

Một anti-pattern:

```java
try {
    client.writeRecords(lines);
} catch (Exception exception) {
    throw new RuntimeException("Database error");
}
```

Code này làm mất loại exception, HTTP status, Flight status và cause gốc. Thay bằng translator hoặc wrap với cause:

```java
catch (RuntimeException exception) {
    throw translator.translate(InfluxOperation.WRITE, exception);
}
```

Không bắt `Exception` quá rộng quanh toàn bộ service nếu có thể phân biệt lỗi database với lỗi lập trình, validation hoặc lỗi hệ thống khác.

## 8. Ánh xạ sang HTTP Problem Details trong Spring Boot

Ví dụ này dùng Spring Boot 3+ (Spring Framework 6+) và Java 17+. Spring Framework hỗ trợ `ProblemDetail` theo RFC 9457. `@RestControllerAdvice` có thể trả `ProblemDetail` từ `@ExceptionHandler`; trường `status` quyết định HTTP status, còn `properties` cho phép thêm các trường mở rộng như mã lỗi, retryable và trace ID. <sup>[9]</sup>

```java
import java.net.URI;
import jakarta.servlet.http.HttpServletRequest;
import org.slf4j.MDC;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(InfluxStoreException.class)
    public ResponseEntity<ProblemDetail> handleInfluxFailure(
            InfluxStoreException exception,
            HttpServletRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            exception.httpStatus(),
            exception.failure().publicDetail()
        );

        problem.setType(URI.create(
            "https://api.example.com/problems/influx/"
                + exception.failure().name().toLowerCase()
        ));
        problem.setTitle(titleFor(exception.failure()));
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("code", exception.failure().name());
        problem.setProperty("retryable", exception.retryable());

        String traceId = MDC.get("traceId");
        if (traceId != null && !traceId.isBlank()) {
            problem.setProperty("traceId", traceId);
        }

        if (!exception.rejectedLines().isEmpty()) {
            problem.setProperty(
                "rejectedLines",
                exception.rejectedLines()
            );
            problem.setProperty("partial", true);
        }

        return ResponseEntity
            .status(exception.httpStatus())
            .body(problem);
    }

    private String titleFor(StoreFailure failure) {
        return switch (failure) {
            case INVALID_DATA -> "Dữ liệu không hợp lệ";
            case QUERY_REJECTED -> "Truy vấn không hợp lệ";
            case PARTIAL_WRITE -> "Dữ liệu chỉ được ghi một phần";
            case UPSTREAM_CREDENTIALS -> "Lỗi cấu hình dịch vụ lưu trữ";
            case RESOURCE_NOT_FOUND -> "Không tìm thấy dữ liệu";
            case PAYLOAD_TOO_LARGE -> "Khối dữ liệu quá lớn";
            case SCHEMA_LIMIT -> "Dữ liệu vượt giới hạn schema";
            case RATE_LIMITED -> "Dịch vụ lưu trữ đang quá tải";
            case TIMEOUT -> "Truy vấn vượt thời gian chờ";
            case UNAVAILABLE -> "Dịch vụ lưu trữ tạm thời không sẵn sàng";
            case UPSTREAM_FAILURE -> "Lỗi dịch vụ lưu trữ";
        };
    }
}
```

### 8.1. Ví dụ response

Khi một batch ghi bị từ chối một số line, API có thể trả:

```json
{
  "type": "https://api.example.com/problems/influx/partial_write",
  "title": "Dữ liệu chỉ được ghi một phần",
  "status": 422,
  "detail": "Một phần dữ liệu không được chấp nhận.",
  "instance": "/api/sensors/batch",
  "code": "PARTIAL_WRITE",
  "retryable": false,
  "partial": true,
  "rejectedLines": [
    {
      "lineNumber": 4,
      "reason": "Line bị từ chối bởi validation hoặc schema."
    }
  ],
  "traceId": "01J..."
}
```

API cho caller biết batch không hoàn toàn thành công và line nào cần sửa, nhưng không trả token, host nội bộ, stack trace hoặc `originalLine`. Nếu muốn trả chi tiết validation, hãy định nghĩa danh sách trường an toàn rõ ràng thay vì forward nguyên response của InfluxDB.

### 8.2. Bật Problem Details cho lỗi Spring mặc định

Với Spring Boot MVC, cấu hình:

```yaml
spring:
  mvc:
    problemdetails:
      enabled: true
```

Thiết lập này bật Problem Details cho các lỗi MVC tích hợp sẵn. `@RestControllerAdvice` ở trên vẫn chịu trách nhiệm ánh xạ exception riêng `InfluxStoreException`. Không cần đưa `ResponseEntityExceptionHandler` vào nếu chỉ xử lý exception nghiệp vụ của ứng dụng. <sup>[9]</sup>

## 9. Retry và idempotency

Retry là quyết định nghiệp vụ, không chỉ là thao tác lặp lại một method. Cần phân biệt lỗi có khả năng tự hết với lỗi chỉ biến mất sau khi sửa dữ liệu hoặc cấu hình.

| Lỗi ứng dụng | Retry? | Hành động |
| --- | --- | --- |
| `INVALID_DATA`, `QUERY_REJECTED` | Không | Sửa input hoặc câu query |
| `UPSTREAM_CREDENTIALS` | Không | Kiểm tra token, quyền và secret |
| `RESOURCE_NOT_FOUND` | Không tự động | Kiểm tra database/table và ngữ cảnh request |
| `PAYLOAD_TOO_LARGE` | Không với cùng payload | Chia batch hoặc giảm payload |
| `SCHEMA_LIMIT` | Không | Điều chỉnh schema hoặc dữ liệu |
| `PARTIAL_WRITE` | Không retry toàn batch | Sửa và gửi lại đúng các line bị từ chối |
| `RATE_LIMITED` | Có điều kiện | Tôn trọng `Retry-After` nếu có; dùng backoff và jitter |
| `TIMEOUT` | Có điều kiện | Xác định operation có thể chạy lại an toàn không |
| `UNAVAILABLE` | Có điều kiện | Retry giới hạn lần, backoff và circuit breaker |
| `UPSTREAM_FAILURE` | Không mặc định | Điều tra trước khi retry |

### 9.1. Timeout không chứng minh write thất bại

Nếu client timeout khi đang ghi, server có thể đã nhận và lưu dữ liệu nhưng response không tới được ứng dụng. Nếu ứng dụng gửi lại một point mới có timestamp hiện tại, nó có thể tạo thêm điểm thay vì khôi phục cùng một điểm.

Trường `retryable` của lỗi ứng dụng vì vậy phụ thuộc operation: timeout/unavailable của query có thể được retry theo policy; timeout của write mặc định không được đánh dấu retryable. Nếu write đã có idempotency key/timestamp ổn định và tầng nghiệp vụ kiểm soát replay, tầng đó có thể quyết định retry riêng.

Để write có thể replay an toàn:

- Dùng timestamp event ổn định do nguồn dữ liệu cung cấp.
- Giữ measurement/table, tag set và field identity ổn định.
- Không tạo timestamp mới cho mỗi lần retry cùng một event.
- Gắn event ID ở lớp ứng dụng nếu cần deduplicate nghiệp vụ.
- Với batch, ghi lại trạng thái từng phần và chỉ gửi lại những record chưa được xác nhận.

Không giả định `writePoint()` hay `writeRecords()` cung cấp giao dịch exactly-once xuyên qua network timeout.

### 9.2. Xử lý partial write đúng cách

Với V3 write endpoint và `acceptPartial=true`:

1. InfluxDB ghi các line hợp lệ.
2. Server trả HTTP 400 kèm các line bị từ chối.
3. Java client 1.11.0 có thể ném `InfluxDBPartialWriteException`.
4. Ứng dụng lấy `lineErrors()` để xác định line number và nguyên nhân.
5. Sửa dữ liệu lỗi, sau đó gửi lại các line đó; không gửi lại các line đã thành công nếu không có chiến lược idempotent.

Nếu nghiệp vụ yêu cầu all-or-nothing, cấu hình `acceptPartial(false)` trên `/api/v3/write_lp`. Khi đó server từ chối cả batch nếu có line sai. V2-compatible write endpoint vốn đã có semantics all-or-nothing; tham số `acceptPartial` không thay đổi hành vi đó. <sup>[6], [8]</sup>

### 9.3. Exponential backoff và circuit breaker

Ví dụ lịch retry có giới hạn: 200 ms, 400 ms, 800 ms, 1.6 s, thêm random jitter và dừng sau một số lần thử nhỏ. Nếu server trả `Retry-After`, đọc header từ cause `InfluxDBApiHttpException.getHeader("Retry-After")`, parse theo HTTP semantics và ưu tiên giá trị hợp lệ đó thay vì tự retry dồn dập.

Circuit breaker giúp ngừng gửi request khi dependency liên tục lỗi:

- **Closed:** request đi qua bình thường; đo tỷ lệ lỗi và thời gian chậm.
- **Open:** tạm từ chối request để InfluxDB có thời gian phục hồi.
- **Half-open:** cho một số request kiểm tra trước khi đóng lại.

Không retry đồng thời ở nhiều lớp (controller, service, repository, HTTP client) vì số lần gọi có thể nhân lên ngoài dự kiến. Chọn một lớp sở hữu retry policy và đặt tổng deadline phù hợp với request timeout của API.

Nếu dùng Resilience4j, chỉ đưa `TIMEOUT`, `UNAVAILABLE` và `RATE_LIMITED` vào retry predicate; loại `INVALID_DATA`, `SCHEMA_LIMIT`, `UPSTREAM_CREDENTIALS` và `PARTIAL_WRITE` khỏi retry toàn batch.

## 10. Logging, metrics và health

Ánh xạ lỗi thành một mã ổn định giúp log, dashboard và alert có thể nhóm lỗi mà không phụ thuộc thông báo thay đổi theo phiên bản server.

### 10.1. Structured logging

Khi translator tạo `InfluxStoreException`, log các trường:

- `operation`: QUERY hoặc WRITE.
- `failureCode`: mã `StoreFailure`.
- `retryable`: có nên thử lại theo policy hay không.
- `httpStatus` hoặc `flightStatus`: status upstream nếu có.
- `durationMs`: thời gian thao tác.
- `traceId`: liên kết log với request.
- `lineNumber`: số line lỗi nếu là partial write.

Không log token, authorization header, query text có dữ liệu nhạy cảm, `originalLine` hoặc toàn bộ payload. Nếu cần lưu nguyên nhân gốc để điều tra, dùng log có quyền truy cập hạn chế và chính sách redaction.

Ví dụ:

```java
private static final Logger log =
    LoggerFactory.getLogger(SensorQueryRepository.class);

try {
    return repositoryCall();
} catch (InfluxStoreException exception) {
    log.error(
        "InfluxDB operation failed operation={} failureCode={} retryable={} traceId={}",
        "QUERY",
        exception.failure(),
        exception.retryable(),
        MDC.get("traceId"),
        exception
    );
    throw exception;
}
```

### 10.2. Micrometer metrics

Spring Boot Actuator tự cấu hình Micrometer `MeterRegistry` khi dependency phù hợp có trên classpath. Có thể ghi counter cho lỗi database:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class InfluxFailureMetrics {
    private final MeterRegistry registry;

    public InfluxFailureMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(
            InfluxOperation operation,
            InfluxStoreException exception) {
        registry.counter(
            "influx.client.failures",
            "operation", operation.name().toLowerCase(),
            "failure", exception.failure().name().toLowerCase()
        ).increment();
    }
}
```

Nên theo dõi thêm số operation thành công/thất bại, latency query/write, số timeout, partial-write line count và circuit-breaker state. Giữ tag có cardinality thấp như operation, failure code, outcome. Không gắn query string, exception message, device ID, request ID hoặc line protocol vào metric tag.

Spring Boot Actuator cung cấp endpoint metrics để xem các meter đã đăng ký; bảo vệ endpoint này bằng security policy của môi trường, không expose toàn bộ actuator ra Internet. <sup>[10]</sup>

### 10.3. Readiness khác liveness

Nếu InfluxDB tạm unavailable:

- Readiness có thể chuyển DOWN để load balancer ngừng gửi traffic tới instance không thể đáp ứng request cần database.
- Liveness nên tiếp tục UP nếu process Spring Boot vẫn khỏe và có thể phục hồi khi dependency trở lại.
- Không để lỗi InfluxDB làm Kubernetes restart liên tục ứng dụng; điều đó có thể tạo thêm kết nối và làm dependency quá tải.

Health check nên dùng thao tác metadata/nhẹ với timeout ngắn, không chạy query quét dữ liệu lớn. Khi báo DOWN, chỉ công bố tên dependency và trạng thái; không trả endpoint nội bộ hoặc token.

## 11. Kiểm thử ánh xạ lỗi

Nên kiểm thử translator độc lập với server để bảo đảm cùng exception luôn cho cùng application error. Sau đó dùng integration test với InfluxDB 3 Core/Enterprise phù hợp để xác nhận server/client thực sự phát ra exception như mong đợi.

### 11.1. Test HTTP status và Flight status

```java
import com.influxdb.v3.client.InfluxDBApiHttpException;
import org.apache.arrow.flight.FlightStatusCode;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class InfluxFailureTranslatorTest {
    private final InfluxFailureTranslator translator =
        new InfluxFailureTranslator();

    @Test
    void mapsBackendCredentialsToGatewayFailure() {
        var source = new InfluxDBApiHttpException(
            "token rejected",
            new HttpHeaders(),
            401
        );

        InfluxStoreException result =
            translator.translate(InfluxOperation.QUERY, source);

        assertThat(result.failure())
            .isEqualTo(StoreFailure.UPSTREAM_CREDENTIALS);
        assertThat(result.httpStatus()).isEqualTo(HttpStatus.BAD_GATEWAY);
        assertThat(result.retryable()).isFalse();
        assertThat(result.getCause()).isSameAs(source);
    }

    @Test
    void mapsFlightUnavailableToRetryableServiceFailure() {
        var source = FlightStatusCode.UNAVAILABLE
            .toStatus()
            .toRuntimeException();

        InfluxStoreException result =
            translator.translate(InfluxOperation.QUERY, source);

        assertThat(result.failure()).isEqualTo(StoreFailure.UNAVAILABLE);
        assertThat(result.httpStatus())
            .isEqualTo(HttpStatus.SERVICE_UNAVAILABLE);
        assertThat(result.retryable()).isTrue();
    }

    @Test
    void doesNotMarkTimedOutWriteAsAutomaticallyRetryable() {
        var source = FlightStatusCode.TIMED_OUT
            .toStatus()
            .toRuntimeException();

        InfluxStoreException result =
            translator.translate(InfluxOperation.WRITE, source);

        assertThat(result.failure()).isEqualTo(StoreFailure.TIMEOUT);
        assertThat(result.operation()).isEqualTo(InfluxOperation.WRITE);
        assertThat(result.retryable()).isFalse();
    }
}
```

### 11.2. Test partial write giữ line number

```java
import com.influxdb.v3.client.InfluxDBPartialWriteException;
import com.influxdb.v3.client.InfluxDBPartialWriteException.LineError;
import org.springframework.http.HttpHeaders;

import java.util.List;

@Test
void mapsPartialWriteWithoutExposingOriginalLine() {
    var source = new InfluxDBPartialWriteException(
        "partial write of line protocol occurred",
        new HttpHeaders(),
        400,
        List.of(new LineError(
            3,
            "invalid column type",
            "sensor,device=pump-07 temperature_c=\"bad\""
        ))
    );

    InfluxStoreException result =
        translator.translate(InfluxOperation.WRITE, source);

    assertThat(result.failure()).isEqualTo(StoreFailure.PARTIAL_WRITE);
    assertThat(result.rejectedLines())
        .containsExactly(new RejectedLine(
            3,
            "Line bị từ chối bởi validation hoặc schema."
        ));
    assertThat(result.getMessage())
        .doesNotContain("pump-07")
        .doesNotContain("temperature_c");
}
```

Test này xác nhận line number được giữ lại nhưng payload gốc không lọt vào thông báo public của exception. Nếu thay đổi chính sách redaction, cập nhật test cùng với response contract.

### 11.3. Test HTTP contract

Với `MockMvc` hoặc `WebTestClient`, kiểm tra:

- `status` khớp `StoreFailure.httpStatus()`.
- `code` là mã ổn định, không phải tên exception thư viện.
- `detail` không chứa host, token, query text hoặc stack trace.
- `retryable` phản ánh đúng policy.
- `partial=true` chỉ xuất hiện khi có line errors.
- `traceId` có thể liên kết tới log của request.

### 11.4. Integration test với InfluxDB thật

Chạy các tình huống tối thiểu trên database test riêng:

1. Query bằng token không có quyền read để xác nhận đường Flight/auth error.
2. Gửi line protocol sai kiểu field qua V3 endpoint với `acceptPartial=true`.
3. Gửi cùng payload với `acceptPartial=false` để xác nhận semantics all-or-nothing.
4. Gửi query sai cú pháp để kiểm tra `INVALID_ARGUMENT`/query rejection.
5. Dừng hoặc chặn kết nối tới server để kiểm tra timeout/UNAVAILABLE.
6. Kiểm tra API response không lộ token, line protocol gốc hoặc stack trace.

Không dùng database production để chạy các test ghi lỗi hoặc test partial write.

## 12. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| InfluxDB trả 401/403 nhưng REST API cũng trả 401 | Backend map thẳng lỗi token service thành lỗi xác thực caller | Map thành `UPSTREAM_CREDENTIALS` và 502; kiểm tra token service và quyền database |
| Ghi batch có HTTP 400 nhưng không nhận `InfluxDBPartialWriteException` | Client đang dùng V2 write endpoint, `acceptPartial=false`, hoặc response không đúng cấu trúc partial | Kiểm tra `useV2Api(false)`, `acceptPartial(true)`, endpoint `/api/v3/write_lp` và phiên bản client |
| Một phần dữ liệu đã có nhưng ứng dụng retry cả batch | Không nhận biết semantics partial write | Đọc `lineErrors()` và chỉ sửa/gửi lại các line lỗi |
| Query báo `TIMED_OUT` | Query quá rộng hoặc `queryTimeout` quá ngắn | Giới hạn time range, projection, aggregate phía server; điều chỉnh deadline có kiểm soát |
| Query báo `UNAVAILABLE` | Server dừng, DNS/network, proxy hoặc TLS có vấn đề | Kiểm tra endpoint, gRPC/HTTP2, certificate và trạng thái server; retry có backoff |
| Query báo `RESOURCE_EXHAUSTED` | Hết memory/quota hoặc quá nhiều query đồng thời | Giảm concurrency, thu hẹp query, dùng bulkhead và backoff |
| REST API trả 404 dù database tồn tại | Client trỏ nhầm database hoặc query resource không đúng | Kiểm tra database context và quyền; phân biệt database cấu hình sai với resource do caller chọn |
| Schema conflict lặp lại | Field type thay đổi giữa các batch | Giữ kiểu field ổn định; sửa dữ liệu nguồn hoặc quản lý schema migration |
| ProblemDetail lộ SQL hoặc token | Dùng `exception.getMessage()` làm `detail` | Chỉ dùng public message cố định; giữ cause trong log nội bộ |
| Retry làm tăng gấp nhiều lần request | Retry được cấu hình ở nhiều tầng | Chọn một tầng retry; giới hạn số lần, thêm jitter và circuit breaker |
| Query treo không giới hạn | `queryTimeout` null hoặc deadline không được cấu hình | Đặt timeout hữu hạn trong `ClientConfig` và tổng request deadline |
| Write timeout nhưng dữ liệu đã xuất hiện | Server đã nhận write trước khi client timeout | Dùng timestamp/event ID ổn định và cơ chế idempotency trước khi replay |

### 12.1. Phân biệt timeout write và timeout query

Trong Java client:

- `writeTimeout` áp dụng cho HTTP Write API.
- `queryTimeout` đặt gRPC deadline cho Query API.
- `queryTimeout=null` có thể khiến query chờ hoặc chạy vô hạn.

Đặt hai timeout theo đặc tính tải khác nhau. Query phân tích dài có thể cần deadline lớn hơn một lần write; không dùng một timeout chung cho mọi thao tác. <sup>[7]</sup>

### 12.2. Khi nào trả 502, 503 hay 504?

- **502 Bad Gateway:** backend nhận phản hồi upstream lỗi hoặc cấu hình credential của InfluxDB không hợp lệ.
- **503 Service Unavailable:** InfluxDB đang unavailable, bị rate limit hoặc circuit breaker đang mở.
- **504 Gateway Timeout:** query vượt deadline hoặc dependency không phản hồi trong thời gian gateway cho phép.

Đây là cách biểu diễn lỗi dependency trong API của ứng dụng; không nhất thiết sao chép nguyên status code nội bộ của InfluxDB.

## 13. Bài tập tự kiểm tra có đáp án

**Câu 1.** `InfluxDBApiHttpException` khác `InfluxDBApiException` ở điểm nào?  
**Đáp án:** Đây là subclass dành cho HTTP error response và có `statusCode()` cùng `headers()`; lớp cha là runtime exception tổng quát khi tương tác InfluxDB.

**Câu 2.** Query qua Arrow Flight có thể phát exception nào?  
**Đáp án:** `FlightRuntimeException`; đọc `status().code()` để phân loại Flight status.

**Câu 3.** Vì sao phải bắt `InfluxDBPartialWriteException` trước `InfluxDBApiHttpException`?  
**Đáp án:** Vì partial-write exception kế thừa HTTP exception; bắt lớp cha trước sẽ làm mất danh sách `lineErrors()`.

**Câu 4.** Điều kiện để Java client 1.11.0 phát `InfluxDBPartialWriteException` là gì?  
**Đáp án:** V3 write endpoint, `accept_partial=true`, HTTP 400 và response chứa mảng `data` với line errors có cấu trúc.

**Câu 5.** Vì sao không map HTTP 401 từ InfluxDB thành 401 của REST API?  
**Đáp án:** 401 đó thường nói token backend-to-database sai; credential của người gọi REST là lớp riêng. Có thể trả 502 và ghi log cấu hình dependency.

**Câu 6.** `queryTimeout` và `writeTimeout` áp dụng cho những đường nào?  
**Đáp án:** `queryTimeout` đặt gRPC deadline cho Query API; `writeTimeout` áp dụng HTTP Write API.

**Câu 7.** Vì sao một query stream phải được tiêu thụ trong `try-with-resources`?  
**Đáp án:** Lỗi Flight có thể xuất hiện khi stream được tiêu thụ; đóng stream đảm bảo giải phóng tài nguyên kể cả khi lỗi.

**Câu 8.** Khi partial write xảy ra, có nên gửi lại toàn bộ batch không?  
**Đáp án:** Không. Các line hợp lệ có thể đã được ghi; sửa và gửi lại đúng line bị từ chối, hoặc cấu hình all-or-nothing nếu nghiệp vụ yêu cầu.

**Câu 9.** Nên đưa những gì vào ProblemDetail?  
**Đáp án:** Mã lỗi ổn định, status, public detail an toàn, retryable, trace ID và line number đã làm sạch nếu cần; không đưa token, stack trace hoặc original line.

**Câu 10.** Lỗi InfluxDB có nên làm liveness probe chuyển DOWN không?  
**Đáp án:** Thường không. Dùng readiness để ngừng nhận traffic cần dependency; liveness phản ánh sức khỏe process Spring Boot.

## 14. Checklist triển khai

- [ ] Dùng Java client InfluxDB 3 phù hợp version server; xác nhận `influxdb3-java` version được pin rõ trong dependency management.
- [ ] Đăng ký `InfluxDBClient` singleton bằng Spring bean và đóng khi ApplicationContext shutdown.
- [ ] Lấy host, database, token từ environment/secret manager; không commit hoặc log token.
- [ ] Đặt `queryTimeout` và `writeTimeout` riêng; không để query timeout null nếu request cần deadline hữu hạn.
- [ ] Tách lỗi HTTP write (`InfluxDBApiHttpException`) khỏi lỗi Flight query (`FlightRuntimeException`).
- [ ] Bắt `InfluxDBPartialWriteException` trước lớp HTTP exception cha.
- [ ] Chỉ kỳ vọng partial-write details khi dùng V3 write endpoint và `acceptPartial=true`.
- [ ] Đặt translator ở repository/adapter boundary và giữ cause gốc.
- [ ] Dùng mã lỗi ứng dụng ổn định, không dùng exception message làm API contract.
- [ ] Map lỗi token backend thành lỗi upstream, không nhầm với authentication của caller.
- [ ] Trả ProblemDetail theo RFC 9457; không expose stack trace, query text, token hoặc original line.
- [ ] Đóng query Stream/Arrow resources trong `try-with-resources`.
- [ ] Retry có điều kiện, backoff/jitter và một tầng retry duy nhất.
- [ ] Thiết kế write idempotent trước khi retry timeout; xử lý riêng partial writes.
- [ ] Ghi metrics theo operation/failure code với low-cardinality tags.
- [ ] Tách readiness và liveness; lỗi dependency không tự động làm process restart.
- [ ] Unit test translator và HTTP contract; integration test partial write trên database test riêng.

### Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/): client Java, write/query và dependency.
2. [InfluxDB 3 Java client API — InfluxDBApiException](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBApiException.html): runtime exception base.
3. [InfluxDB 3 Java client API — InfluxDBApiHttpException](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBApiHttpException.html): HTTP status, headers và accessors.
4. [InfluxDB 3 Java client API — InfluxDBPartialWriteException](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBPartialWriteException.html): line errors và API accessors.
5. [Apache Arrow Java — FlightRuntimeException](https://arrow.apache.org/java/current/reference/org.apache.arrow.flight.core/org/apache/arrow/flight/FlightRuntimeException.html): Flight status accessor.
6. [influxdb3-java release notes](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/release-notes/): partial write support và điều kiện của client 1.11.0.
7. [InfluxDB 3 Java client API — ClientConfig.Builder](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/config/ClientConfig.Builder.html): `queryTimeout`, `writeTimeout` và client configuration.
8. [InfluxDB 3 Core — Write data / partial writes](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/): `accept_partial`, V3 write endpoint và semantics batch.
9. [Spring Framework — Error Responses and Problem Details](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): `ProblemDetail`, RFC 9457 và `@ControllerAdvice`.
10. [Spring Boot Actuator — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer registry và metrics endpoint.
11. [Apache Arrow Java — FlightStatusCode and CallStatus](https://arrow.apache.org/java/current/reference/org.apache.arrow.flight.core/org/apache/arrow/flight/CallStatus.html): Flight RPC status và code.
12. [Apache Arrow Java — FlightStatusCode](https://arrow.apache.org/java/current/reference/org.apache.arrow.flight.core/org/apache/arrow/flight/FlightStatusCode.html): các status code như UNAVAILABLE, TIMED_OUT, UNAUTHENTICATED và RESOURCE_EXHAUSTED.
13. [InfluxDB 3 Java client API — LineError](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBPartialWriteException.LineError.html): line number, error message và original line.

**Ghi nhớ:** Chuyển exception ở adapter/repository boundary để API không phụ thuộc trực tiếp vào InfluxDB hoặc Arrow. HTTP write errors và Flight query errors có taxonomy riêng; partial write có thể đã lưu một phần batch. Giữ cause cho log, chỉ trả ProblemDetail an toàn, và retry theo idempotency cùng loại lỗi thay vì retry mọi exception.
