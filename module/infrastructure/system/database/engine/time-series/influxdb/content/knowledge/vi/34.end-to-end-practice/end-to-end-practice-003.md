# Viết ứng dụng Java hoặc Spring Boot để ghi, truy vấn và xử lý lỗi

> **Chương:** Thực hành tổng hợp  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Xây dựng ứng dụng Java/Spring Boot kết nối đúng InfluxDB theo thế hệ, ánh xạ dữ liệu nghiệp vụ thành time-series point, ghi dữ liệu có kiểm soát, truy vấn và chuyển kết quả thành đối tượng Java, xử lý lỗi đồng bộ/bất đồng bộ, quản lý vòng đời client và kiểm thử end-to-end.

## 1. Mục tiêu và kiến trúc của bài thực hành

Một ứng dụng Java tích hợp InfluxDB thường có hai luồng chính:

1. **Write path:** nhận metric/sensor/event từ API, message consumer hoặc job; xác thực dữ liệu; gắn measurement, tags, fields và event timestamp; ghi theo batch hoặc đồng bộ.
2. **Query path:** nhận yêu cầu đọc; giới hạn time range; tạo truy vấn đúng ngôn ngữ và API của phiên bản; đọc kết quả; ánh xạ thành DTO/response.

Ứng dụng nên giữ trách nhiệm nghiệp vụ ở service/repository, còn client InfluxDB là tài nguyên dùng chung do Spring quản lý. Không tạo kết nối mới cho từng HTTP request. Việc tạo client liên tục làm tăng chi phí kết nối, thread, socket và khiến việc đóng/flush tài nguyên khó kiểm soát.

~~~mermaid
flowchart LR
    A["REST API / Message consumer / Scheduler"] --> B["Validation + domain service"]
    B --> C["Telemetry mapper"]
    C --> D["InfluxDB Java client"]
    D --> E["InfluxDB write API"]
    E --> F["Bucket / Database"]
    F --> G["Query API"]
    G --> D
    D --> H["FluxRecord / PointValues / QueryResult"]
    H --> I["DTO / Aggregation / Response"]
    J["Secret manager + configuration"] --> D
    K["Metrics + logs + tracing"] --- B
    K --- D
~~~

Ví dụ xuyên suốt dùng nhà máy có cảm biến nhiệt độ. Ứng dụng nhận:
- `deviceId`: định danh thiết bị.
- `site`: khu vực lắp đặt.
- `celsius`: nhiệt độ đo được.
- `measuredAt`: thời điểm phép đo xảy ra.

Dữ liệu được ghi thành measurement `temperature`, hai tag `device`/`site`, field `celsius` và timestamp `measuredAt`.

## 2. Chọn đúng Java client theo thế hệ InfluxDB

Không có một Java client duy nhất phù hợp với mọi API và query engine.

| Server | Java client phù hợp | Ghi dữ liệu | Truy vấn | Ghi chú |
| --- | --- | --- | --- | --- |
| InfluxDB OSS/Enterprise 1.x | `org.influxdb:influxdb-java` | Line Protocol, Point, BatchPoints | InfluxQL | Client v1 phù hợp nhất với API v1; hỗ trợ Java 8+ |
| InfluxDB 1.8 với compatibility API | Client v1 hoặc client v2 theo endpoint | `/write` hoặc `/api/v2/write` | InfluxQL; Flux nếu endpoint Flux được bật | Phải xác nhận cấu hình compatibility và query language |
| InfluxDB OSS 2.x | `com.influxdb:influxdb-client-java` | `WriteApiBlocking` hoặc `WriteApi` | Flux; InfluxQL compatibility khi được cấu hình | Client v2 dùng API token, organization và bucket |
| InfluxDB 3 Core/Enterprise | `com.influxdb:influxdb3-java` | Native v3 Line Protocol API hoặc compatibility API | SQL hoặc InfluxQL qua Apache Arrow Flight/gRPC | Không dùng v2 client để truy vấn native `/api/v2/query` trên InfluxDB 3 Core |
| InfluxDB 3 Clustered / Cloud offerings | Client v3 với cấu hình endpoint phù hợp | Một số sản phẩm dùng v2 write compatibility mặc định | Theo API được sản phẩm cung cấp | Kiểm tra riêng hỗ trợ Flight, API và quyền trên sản phẩm đích |

Tại thời điểm biên soạn, tài liệu/repository chính thức công bố:
- `influxdb-client-java` phiên bản `8.0.0`, yêu cầu Java 17+.
- `influxdb3-java` phiên bản `1.11.0`, yêu cầu Java 17 và tương thích đến Java 25.
- `influxdb-java` là client v1 dành cho InfluxDB 1.x và API compatibility; InfluxDB 3 dùng client v3.

Các phiên bản này là mốc tham chiếu cho ví dụ, không phải lời khuyên luôn dùng bản số cố định. Trước khi triển khai, kiểm tra release, Java runtime, server edition và API đang bật. Không trộn ví dụ package của v1/v2/v3 trong cùng một service mà không có lớp adapter riêng.

### 2.1. Maven dependencies

**InfluxDB 1.x:**

~~~xml
<dependency>
    <groupId>org.influxdb</groupId>
    <artifactId>influxdb-java</artifactId>
    <version>2.25</version>
</dependency>
~~~

**InfluxDB OSS 2.x:**

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
~~~

**InfluxDB 3 Core/Enterprise:**

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
    <version>1.11.0</version>
</dependency>
~~~

Chọn dependency đúng server. Không thêm cả ba client chỉ để thử gọi endpoint; các package có tên lớp gần giống nhau nhưng contract, authentication, query transport và kiểu kết quả khác nhau.

## 3. Thiết kế data contract trước khi viết code

Client chỉ chuyển dữ liệu. Chất lượng time-series phụ thuộc vào cách ứng dụng thiết kế point.

Ví dụ Line Protocol:

~~~text
temperature,device=sensor-07,site=plant-a celsius=23.7,humidity=51.2 1735689600000000000
~~~

| Thành phần | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| Measurement/table | `temperature` | Loại dữ liệu |
| Tags | `device=sensor-07`, `site=plant-a` | Chiều phân nhóm/lọc |
| Fields | `celsius=23.7`, `humidity=51.2` | Giá trị đo |
| Timestamp | `1735689600000000000` | Thời điểm phép đo, nanosecond trong ví dụ |

Các quy tắc cần áp dụng ở tầng domain mapper:
- Tag là chiều truy vấn có tập giá trị hữu hạn và được dùng để filter/group; không đưa UUID hoặc event ID tăng liên tục vào tag nếu không cần thiết.
- Field lưu giá trị đo, counter, trạng thái hoặc payload có kiểu.
- Đơn vị đo phải nằm trong tên field hoặc schema contract, ví dụ `celsius`, `bytes`, `requests_total`.
- Timestamp phải phản ánh event time/measurement time của nguồn. Không tự thay bằng thời điểm request đến nếu nguồn đã cung cấp event time đáng tin cậy.
- Dùng `Instant` trong Java để biểu diễn một instant UTC; không dùng chuỗi ngày giờ địa phương không có offset.
- Kiểu field phải ổn định. Một field `celsius` không nên lúc là số, lúc là chuỗi.
- Nếu cần biết thời điểm collector nhận, lưu riêng `received_at` hoặc đo ingest delay; không ghi đè event time.

Không dùng `deviceId` làm measurement name. Measurement nên ổn định, còn thiết bị là tag. Không thêm tag `requestId` ngẫu nhiên vào mọi point vì cardinality sẽ tăng rất nhanh.

## 4. Xây dựng Spring Boot 3 với InfluxDB OSS 2.x

Đây là luồng chính của bài. Spring Boot quản lý cấu hình và vòng đời client; service dùng client để ghi và truy vấn.

### 4.1. Khai báo cấu hình ngoài source code

Ví dụ `application.yml`:

~~~yaml
app:
  influx:
    url: ${INFLUX_URL:http://localhost:8086}
    token: ${INFLUX_TOKEN}
    org: ${INFLUX_ORG}
    bucket: ${INFLUX_BUCKET:sensors}
~~~

Token phải được cung cấp qua environment variable, secret manager hoặc secret mount. Không commit token thật vào Git, không in token ra log và không đưa token vào URL.

Tạo record cấu hình:

~~~java
package com.example.telemetry.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.influx")
public record InfluxProperties(
        String url,
        String token,
        String org,
        String bucket
) {
}
~~~

### 4.2. Tạo singleton client bean và đóng đúng vòng đời

~~~java
package com.example.telemetry.config;

import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxConfiguration {

    @Bean(destroyMethod = "close")
    public InfluxDBClient influxDBClient(InfluxProperties properties) {
        return InfluxDBClientFactory.create(
                properties.url(),
                properties.token().toCharArray(),
                properties.org(),
                properties.bucket()
        );
    }
}
~~~

Các điểm quan trọng:
- Tạo một client dùng chung trong application context.
- Không tạo client trong controller hoặc trong mỗi lần gọi repository.
- `destroyMethod = "close"` để Spring đóng client khi application shutdown.
- Đóng client giúp giải phóng connection/resource và xử lý các tài nguyên ghi bất đồng bộ theo lifecycle của client.
- Nếu dùng nhiều bucket trong cùng organization, có thể dùng cùng client và chỉ định bucket/org khi gọi write API; không cần tạo client riêng cho từng bucket.
- Nếu cần đổi token/endpoint khi rotate secret, thực hiện bằng quy trình reload/restart được kiểm soát.

### 4.3. Viết service ghi point bằng API đồng bộ

Ví dụ model trả về:

~~~java
package com.example.telemetry.model;

import java.time.Instant;

public record TemperatureReading(
        Instant measuredAt,
        String deviceId,
        String site,
        double celsius
) {
}
~~~

Service:

~~~java
package com.example.telemetry.service;

import com.example.telemetry.config.InfluxProperties;
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;
import org.springframework.stereotype.Service;

import java.time.Instant;

@Service
public class TemperatureService {

    private final InfluxDBClient client;
    private final InfluxProperties properties;

    public TemperatureService(
            InfluxDBClient client,
            InfluxProperties properties
    ) {
        this.client = client;
        this.properties = properties;
    }

    public void record(
            String deviceId,
            String site,
            double celsius,
            Instant measuredAt
    ) {
        if (deviceId == null || deviceId.isBlank()) {
            throw new IllegalArgumentException("deviceId is required");
        }
        if (site == null || site.isBlank()) {
            throw new IllegalArgumentException("site is required");
        }
        if (!Double.isFinite(celsius)) {
            throw new IllegalArgumentException("celsius must be finite");
        }
        if (measuredAt == null) {
            throw new IllegalArgumentException("measuredAt is required");
        }

        Point point = Point.measurement("temperature")
                .addTag("device", deviceId)
                .addTag("site", site)
                .addField("celsius", celsius)
                .time(measuredAt, WritePrecision.NS);

        WriteApiBlocking writeApi = client.getWriteApiBlocking();
        writeApi.writePoint(
                properties.bucket(),
                properties.org(),
                point
        );
    }
}
~~~

`WriteApiBlocking` chờ kết quả request và cho phép tầng gọi xử lý exception ngay tại điểm ghi. Cách này phù hợp với thao tác cần biết server đã chấp nhận write trước khi trả response cho caller, nhưng nó chiếm thời gian của request thread trong lúc mạng/server xử lý.

Nếu dùng timestamp milliseconds, phải truyền `WritePrecision.MS` và timestamp đúng đơn vị. Không lấy `Instant.toEpochMilli()` rồi khai báo `NS`; sai precision có thể đẩy point sang thời điểm không mong muốn.

### 4.4. Truy vấn Flux và ánh xạ kết quả

Ví dụ lấy tối đa 100 phép đo nhiệt độ trong một giờ gần nhất:

~~~java
package com.example.telemetry.service;

import com.example.telemetry.model.TemperatureReading;
import com.influxdb.client.InfluxDBClient;
import com.influxdb.query.FluxRecord;
import com.influxdb.query.FluxTable;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Service
public class TemperatureQueryService {

    private final InfluxDBClient client;

    public TemperatureQueryService(InfluxDBClient client) {
        this.client = client;
    }

    public List<TemperatureReading> latest() {
        String flux = """
                from(bucket: "sensors")
                  |> range(start: -1h)
                  |> filter(fn: (r) =>
                      r._measurement == "temperature" and
                      r._field == "celsius"
                  )
                  |> keep(columns: ["_time", "_value", "device", "site"])
                  |> sort(columns: ["_time"], desc: true)
                  |> limit(n: 100)
                """;

        List<TemperatureReading> readings = new ArrayList<>();

        List<FluxTable> tables = client.getQueryApi().query(flux);
        for (FluxTable table : tables) {
            for (FluxRecord record : table.getRecords()) {
                Object rawValue = record.getValueByKey("_value");
                if (!(rawValue instanceof Number number)) {
                    continue;
                }

                Instant time = record.getTime();
                String device = (String) record.getValueByKey("device");
                String site = (String) record.getValueByKey("site");

                readings.add(new TemperatureReading(
                        time,
                        device,
                        site,
                        number.doubleValue()
                ));
            }
        }

        return List.copyOf(readings);
    }
}
~~~

Trong ví dụ, tên bucket là `sensors` để query khớp cấu hình. Trong ứng dụng thực tế, hãy đồng bộ tên bucket giữa cấu hình và query. Nếu phải đưa giá trị động vào Flux, dùng cơ chế parameterized query khi server/edition hỗ trợ; nếu không, chỉ đưa giá trị đã validate/escape đúng cú pháp vào query. Không nối chuỗi trực tiếp từ input HTTP chưa tin cậy.

Với kết quả rất lớn, không tải toàn bộ vào `List`. Dùng API query bất đồng bộ/callback để xử lý record theo luồng, đặt time range, giới hạn và pagination phù hợp. Query đồng bộ trong bộ nhớ chỉ thích hợp với tập kết quả có giới hạn.

## 5. Ghi bất đồng bộ và batch trong client OSS 2.x

Client Java v2 có hai cách ghi chính:

| API | Đặc điểm | Khi nên dùng |
| --- | --- | --- |
| `WriteApiBlocking` | Ghi đồng bộ, caller nhận lỗi tại lần gọi | Request cần kết quả write rõ ràng, test hoặc lưu lượng thấp/vừa |
| `WriteApi` | Non-blocking, gom point thành batch, có cơ chế retry và jitter | Telemetry throughput cao, producer không cần chờ từng request HTTP |

Ví dụ sử dụng API bất đồng bộ:

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.WriteApi;
import com.influxdb.client.write.Point;

public final class AsyncTemperatureWriter {

    private final WriteApi writeApi;
    private final String bucket;
    private final String org;

    public AsyncTemperatureWriter(
            InfluxDBClient client,
            String bucket,
            String org
    ) {
        this.writeApi = client.getWriteApi();
        this.bucket = bucket;
        this.org = org;
    }

    public void enqueue(Point point) {
        writeApi.writePoint(bucket, org, point);
    }
}
~~~

Trong chế độ bất đồng bộ, lời gọi `writePoint` chỉ đưa point vào pipeline của client; nó không chứng minh server đã ghi xong. Cần cấu hình batch size, flush interval, retry/backoff và quan sát callback/event lỗi theo API của phiên bản client. Khi application shutdown, đóng client theo lifecycle Spring để xử lý phần ghi còn trong buffer.

Không coi buffer trong RAM của client là durable queue. Nếu yêu cầu không mất telemetry khi JVM crash hoặc node bị tắt đột ngột, hãy dùng hàng đợi bền vững/outbox (ví dụ Kafka hoặc message broker), rồi consumer ghi vào InfluxDB và xác nhận offset sau khi write thành công theo chính sách đã chọn.

Không chồng nhiều lớp retry vô hạn. Nếu SDK đã retry một batch, application retry toàn bộ request cùng lúc có thể tạo tải dồn. Dùng retry có giới hạn, exponential backoff và jitter; phân biệt lỗi tạm thời với lỗi payload/quyền.

## 6. Biến thể Spring Boot cho InfluxDB 3 Core/Enterprise

InfluxDB 3 dùng client khác package và transport khác. Native client `influxdb3-java` ghi Line Protocol qua HTTP API; truy vấn SQL/InfluxQL dùng Apache Arrow Flight qua gRPC.

Vì vậy, kiểm thử mạng chỉ mở HTTP port chưa đủ để chứng minh query path hoạt động. Reverse proxy, firewall, service mesh và TLS termination phải hỗ trợ đường Flight/gRPC mà client sử dụng.

### 6.1. Dependency và yêu cầu runtime

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
    <version>1.11.0</version>
</dependency>
~~~

Client v3 yêu cầu Java 17 và tương thích đến Java 25 theo tài liệu tại thời điểm biên soạn. Một số JDK internals cần được mở cho Apache Arrow:

~~~bash
java --add-opens=java.base/java.nio=ALL-UNNAMED -jar target/telemetry-service.jar
~~~

Với JDK 25 trở lên, repository client còn yêu cầu:

~~~bash
--sun-misc-unsafe-memory-access=allow
~~~

Nếu đóng gói executable JAR bằng Maven Shade Plugin, phải merge các file `META-INF/services` của dependency; tài liệu client hướng dẫn dùng `ServicesResourceTransformer`. Với Spring Boot executable JAR, kiểm tra artifact cuối có giữ service-provider metadata và chạy thử bằng `java -jar`, không chỉ chạy trong IDE.

### 6.2. Cấu hình bean v3

Ví dụ cấu hình:

~~~yaml
app:
  influx3:
    url: ${INFLUX3_URL:http://localhost:8181}
    token: ${INFLUX3_DATABASE_TOKEN}
    database: ${INFLUX3_DATABASE}
~~~

Record:

~~~java
@ConfigurationProperties(prefix = "app.influx3")
public record Influx3Properties(
        String url,
        String token,
        String database
) {
}
~~~

Bean:

~~~java
@Configuration
@EnableConfigurationProperties(Influx3Properties.class)
public class Influx3Configuration {

    @Bean(destroyMethod = "close")
    public com.influxdb.v3.client.InfluxDBClient influxDB3Client(
            Influx3Properties properties
    ) {
        return com.influxdb.v3.client.InfluxDBClient.getInstance(
                properties.url(),
                properties.token().toCharArray(),
                properties.database()
        );
    }
}
~~~

Token cần quyền đọc/ghi trên database được cấu hình. Trong Enterprise, database resource token không mặc nhiên có quyền gọi system endpoint; không dùng database token cho health probe nếu nó không có system permission tương ứng.

### 6.3. Ghi point bằng v3 client

~~~java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.Point;
import org.springframework.stereotype.Service;

import java.time.Instant;

@Service
public class TemperatureV3Writer {

    private final InfluxDBClient client;

    public TemperatureV3Writer(InfluxDBClient client) {
        this.client = client;
    }

    public void record(
            String deviceId,
            String site,
            double celsius,
            Instant measuredAt
    ) {
        if (!Double.isFinite(celsius)) {
            throw new IllegalArgumentException("celsius must be finite");
        }

        Point point = Point.measurement("temperature")
                .setTag("device", deviceId)
                .setTag("site", site)
                .setField("celsius", celsius)
                .setTimestamp(measuredAt);

        client.writePoint(point);
    }
}
~~~

`writePoint` gửi một point qua client v3. Với batch Line Protocol, có thể dùng `writeRecords` để gửi nhiều record trong một request. Cần quyết định rõ có cho phép partial write hay không.

### 6.4. Truy vấn SQL và quản lý Stream

Ví dụ query bằng SQL, ánh xạ `PointValues`:

~~~java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.PointValues;
import com.influxdb.v3.client.query.QueryOptions;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;

@Service
public class TemperatureV3QueryService {

    private final InfluxDBClient client;

    public TemperatureV3QueryService(InfluxDBClient client) {
        this.client = client;
    }

    public List<String> latestRows() {
        String sql = """
                SELECT time, device, site, celsius
                FROM temperature
                WHERE time >= now() - INTERVAL '1 hour'
                ORDER BY time DESC
                LIMIT 100
                """;

        List<String> rows = new ArrayList<>();

        try (Stream<PointValues> stream =
                     client.queryPoints(sql, QueryOptions.DEFAULTS)) {
            stream.forEach(point -> {
                rows.add(
                        point.getTimestamp()
                                + " device=" + point.getTag("device")
                                + " site=" + point.getTag("site")
                                + " celsius=" + point.getField("celsius", Double.class)
                );
            });
        }

        return List.copyOf(rows);
    }
}
~~~

Query stream cần được đóng. Dùng `try-with-resources` để giải phóng Arrow Flight/gRPC resources ngay cả khi mapper hoặc downstream ném exception. Không giữ stream mở sau khi HTTP response đã hoàn tất nếu không có thiết kế streaming rõ ràng.

### 6.5. Parameterized SQL

Khi lọc theo giá trị do caller cung cấp, dùng parameterized query thay vì ghép trực tiếp vào SQL:

~~~java
String sql = """
        SELECT time, device, celsius
        FROM temperature
        WHERE device = $device
          AND time >= now() - INTERVAL '1 hour'
        ORDER BY time DESC
        LIMIT 100
        """;

try (Stream<Object[]> rows = client.query(
        sql,
        java.util.Map.of("device", deviceId)
)) {
    rows.forEach(row -> {
        // Ánh xạ theo thứ tự cột đã chọn trong SELECT.
        // Kiểm tra kiểu runtime của timestamp/number theo phiên bản driver.
        processRow(row);
    });
}
~~~

Tên tham số `$device` được bind qua map. Parameterized query giúp tái sử dụng SQL và giảm nguy cơ injection. Tên bảng, cột, sort direction hoặc SQL fragment thường không phải giá trị bind; các identifier này phải được cố định hoặc chọn từ allowlist.

### 6.6. Partial write và lỗi từng dòng trong v3

Native v3 write API có thể chấp nhận một phần batch theo mặc định. Nếu một số dòng sai schema/type, các dòng hợp lệ có thể đã được ingest trong khi client vẫn nhận thông tin lỗi cho các dòng bị từ chối. Không được coi exception partial write là bằng chứng toàn bộ batch chưa ghi.

Ví dụ xử lý:

~~~java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.InfluxDBPartialWriteException;
import com.influxdb.v3.client.write.WriteOptions;

import java.util.List;

public void writeBatch(InfluxDBClient client, List<String> lineProtocol) {
    try {
        client.writeRecords(lineProtocol);
    } catch (InfluxDBPartialWriteException exception) {
        exception.lineErrors().forEach(error -> {
            // Ghi line number và thông báo đã redact.
            // Đưa dòng lỗi vào dead-letter queue nếu nghiệp vụ cần sửa/gửi lại.
            System.err.println(
                    "line=" + error.lineNumber()
                            + " message=" + error.errorMessage()
            );
        });
        throw exception;
    }
}
~~~

Nếu batch cần all-or-nothing, tạo `WriteOptions` với `acceptPartial(false)` và truyền options vào lệnh ghi:

~~~java
WriteOptions strictOptions = new WriteOptions.Builder()
        .acceptPartial(false)
        .build();

client.writeRecords(lineProtocol, strictOptions);
~~~

Khi tắt partial acceptance, một dòng bị từ chối có thể khiến toàn bộ batch bị từ chối. Chỉ bật chế độ này khi nghiệp vụ cần tính nguyên tử của batch; nếu không, xử lý rõ các line errors để không bỏ mất những dòng hợp lệ.

`acceptPartial` chỉ áp dụng cho native v3 write endpoint; khi dùng v2 compatibility write endpoint, option này bị bỏ qua. `noSync` cũng chỉ dùng được với native v3 endpoint trên Core/Enterprise, không kết hợp với v2 write endpoint.

## 7. InfluxDB 1.x: Spring bean và InfluxQL

Với ứng dụng cũ dùng InfluxDB 1.x, dùng client v1 `org.influxdb:influxdb-java`. API này làm việc với database/retention policy và thường xác thực bằng username/password.

### 7.1. Bean kết nối

~~~java
import org.influxdb.InfluxDB;
import org.influxdb.InfluxDBFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InfluxV1Configuration {

    @Bean(destroyMethod = "close")
    public InfluxDB influxDB(
            InfluxV1Properties properties
    ) {
        InfluxDB client = InfluxDBFactory.connect(
                properties.url(),
                properties.username(),
                properties.password()
        );
        client.setDatabase(properties.database());
        return client;
    }
}
~~~

Không dùng ví dụ này cho InfluxDB OSS 2.x token API hoặc native InfluxDB 3. Các phiên bản đó có mô hình authentication và resource khác.

### 7.2. Ghi BatchPoints và truy vấn InfluxQL

~~~java
import org.influxdb.InfluxDB;
import org.influxdb.dto.BatchPoints;
import org.influxdb.dto.Point;
import org.influxdb.dto.Query;
import org.influxdb.dto.QueryResult;

import java.time.Instant;
import java.util.concurrent.TimeUnit;

public class LegacyTemperatureRepository {

    private final InfluxDB client;
    private final String database;

    public LegacyTemperatureRepository(
            InfluxDB client,
            String database
    ) {
        this.client = client;
        this.database = database;
    }

    public void write(
            String device,
            double celsius,
            Instant measuredAt
    ) {
        Point point = Point.measurement("temperature")
                .time(measuredAt.toEpochMilli(), TimeUnit.MILLISECONDS)
                .tag("device", device)
                .addField("celsius", celsius)
                .build();

        BatchPoints batch = BatchPoints.database(database).build();
        batch.point(point);
        client.write(batch);
    }

    public QueryResult latest() {
        Query query = new Query(
                "SELECT MEAN(\"celsius\") FROM \"temperature\" "
                        + "WHERE time > now() - 1h GROUP BY time(1m)",
                database
        );

        QueryResult result = client.query(query);
        if (result.getError() != null) {
            throw new IllegalStateException(
                    "InfluxQL query failed: " + result.getError()
            );
        }
        return result;
    }
}
~~~

Với client v1, `QueryResult` có thể mang lỗi trong kết quả query; kiểm tra error thay vì chỉ giả định mọi lần gọi trả dữ liệu hợp lệ. Khi bật batch mode bất đồng bộ, lỗi flush không nhất thiết ném vào chính lời gọi `write`; phải đăng ký error handler theo API client và đóng client khi shutdown để flush buffer.

InfluxDB 1.8 có API compatibility cho `/api/v2/write` và `/api/v2/query` khi cấu hình tương ứng được bật. Client v2 có thể dùng một số compatibility endpoints này, nhưng không có nghĩa toàn bộ tính năng organization/bucket của InfluxDB 2 được tự động tạo ra trên server 1.x.

## 8. Viết REST endpoint trong Spring Boot

Controller nên làm nhiệm vụ nhận request, validate và gọi service. Không đặt logic tạo Line Protocol, retry hoặc query string trực tiếp trong controller.

Ví dụ request:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import java.time.Instant;

public record TemperatureRequest(
        @NotBlank String deviceId,
        @NotBlank String site,
        @NotNull Double celsius,
        @NotNull Instant measuredAt
) {
}
~~~

Controller:

~~~java
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/telemetry")
public class TelemetryController {

    private final TemperatureService service;

    public TelemetryController(TemperatureService service) {
        this.service = service;
    }

    @PostMapping("/temperature")
    public ResponseEntity<Void> record(
            @Valid @RequestBody TemperatureRequest request
    ) {
        service.record(
                request.deviceId(),
                request.site(),
                request.celsius(),
                request.measuredAt()
        );
        return ResponseEntity.noContent().build();
    }
}
~~~

Thêm `spring-boot-starter-validation` nếu project chưa có validation provider. Trong ví dụ trên, service vẫn kiểm tra `Double.isFinite` vì `NaN` và infinity không phải số đo hợp lệ.

Với write đồng bộ, chỉ trả `204 No Content` sau khi client nhận kết quả thành công. Nếu service chỉ enqueue vào một buffer bất đồng bộ trong RAM, response không có nghĩa dữ liệu đã được lưu bền vững. Nếu API trả `202 Accepted`, phải định nghĩa rõ request đã được nhận vào durable queue hay chỉ buffer trong tiến trình.

## 9. Xử lý lỗi theo nguồn phát sinh

Không nên bắt mọi exception rồi log một dòng “InfluxDB error”. Cần phân biệt lỗi dữ liệu, lỗi quyền, lỗi resource, lỗi tạm thời và lỗi query.

| Triệu chứng/status | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| 400 Bad Request | Line Protocol sai, field type conflict, query syntax sai, tham số thiếu | Kiểm tra payload/schema/query; không retry y nguyên |
| 401 Unauthorized | Token/password sai, token hết hạn, sai auth scheme | Kiểm tra secret và endpoint |
| 403 Forbidden | Credential hợp lệ nhưng thiếu quyền database/bucket/system | Cấp đúng READ/WRITE scope; không cấp admin token bừa bãi |
| 404 Not Found | Sai path, database/bucket/org không tồn tại hoặc sai server | Kiểm tra URL, API version và resource |
| 413 Payload Too Large | Batch lớn hơn giới hạn proxy/server | Chia batch và điều chỉnh body limit có kiểm soát |
| 429 Too Many Requests | Rate limit, WAL/write buffer hoặc server quá tải | Backoff có jitter, giảm concurrency, quan sát queue |
| 500/502/503/504 | Lỗi server, gateway, upstream hoặc timeout | Retry có giới hạn nếu operation an toàn; kiểm tra backend |
| Timeout không rõ write đã thành công chưa | Server có thể đã ghi nhưng response bị mất | Retry cùng point identity/timestamp, không tự tạo timestamp mới |
| Partial write v3 | Một số dòng hợp lệ, một số dòng bị từ chối | Đọc line errors; xử lý từng dòng và dead-letter nếu cần |

### 9.1. Lỗi khi ghi đồng bộ trong client v2

`WriteApiBlocking` cho phép bắt lỗi ở đúng thao tác:

~~~java
import com.influxdb.exceptions.InfluxException;

try {
    client.getWriteApiBlocking().writePoint(point);
} catch (InfluxException exception) {
    // Ghi status/message đã làm sạch, kèm request/correlation ID.
    // Chuyển lỗi sang exception nghiệp vụ để controller xử lý.
    throw new TelemetryStoreException(
            "Cannot persist temperature point",
            exception
    );
}
~~~

Không trả stack trace hoặc nội dung response nội bộ cho người dùng API. Log phải có bucket, operation, server alias, request ID và status nếu có; tuyệt đối không log token.

### 9.2. Lỗi khi ghi bất đồng bộ

Với `WriteApi`, lời gọi enqueue thường không chờ HTTP flush. Vì vậy `try/catch` quanh `writeApi.writePoint(...)` không bắt được mọi lỗi server xảy ra sau đó. Phải theo dõi callback/event error theo phiên bản client, đếm retry, batch failure và dropped point. Nếu cần xác nhận write trước khi trả response, dùng blocking API hoặc chờ một cơ chế acknowledgement có định nghĩa rõ.

### 9.3. Lỗi query

Query có thể lỗi do syntax, time range quá rộng, token chỉ có WRITE, timeout hoặc Flight/gRPC không kết nối được trên InfluxDB 3. Với query đồng bộ, xử lý exception tại service; với query bất đồng bộ, phải cung cấp error callback và completion callback.

Không coi query trả 0 row là lỗi kết nối. 0 row có thể là kết quả hợp lệ khi time range không có point hoặc filter/tag sai.

## 10. Retry, idempotency và chống mất dữ liệu

Retry là cần thiết cho lỗi mạng và tải tạm thời, nhưng retry sai có thể tạo duplicate hoặc làm tăng tải.

### 10.1. Chính sách retry

| Nhóm lỗi | Retry? | Quy tắc |
| --- | --- | --- |
| 400/401/403/404 | Không retry tự động | Sửa payload, credential, quyền hoặc resource |
| 413 | Có điều kiện | Chia batch nhỏ hơn rồi gửi lại |
| 429 | Có | Exponential backoff + jitter; giảm tốc độ gửi |
| 500/502/503/504 | Có giới hạn | Retry nếu server/client operation có thể phục hồi |
| Network timeout/reset | Có điều kiện | Xem như trạng thái write chưa rõ; giữ identity point |
| Partial write | Không gửi lại nguyên batch mù quáng | Chỉ xử lý dòng lỗi hoặc dùng all-or-nothing |

Không retry vô hạn. Đặt số lần tối đa, tổng thời gian retry và dead-letter path cho dữ liệu không thể ghi.

### 10.2. Giữ point identity ổn định

InfluxDB xác định point theo measurement/table, tag set và timestamp. Nếu write timeout sau khi server đã nhận dữ liệu:
- Retry cùng measurement, tag set, timestamp và field value thường ghi lại cùng point identity.
- Nếu mỗi lần retry tạo timestamp mới, dữ liệu có thể trở thành point mới và bị đếm hai lần.
- Nếu hai producer ghi cùng point identity với field khác nhau, giá trị có thể được merge/ghi đè theo semantics engine.

Với event cần dedup chính xác, dùng event ID/sequence trong thiết kế nghiệp vụ và cơ chế xử lý trùng ở upstream. Không kỳ vọng timestamp tự giải quyết mọi duplicate event.

### 10.3. Durable queue và backpressure

Batch buffer của client hữu ích để giảm số HTTP request nhưng thường nằm trong bộ nhớ tiến trình. Với yêu cầu không mất dữ liệu:
1. Nhận event và ghi vào durable queue/outbox.
2. Consumer lấy event theo thứ tự cần thiết.
3. Map event thành point với event timestamp ổn định.
4. Gửi batch tới InfluxDB.
5. Chỉ acknowledge queue khi write thành công hoặc lỗi đã được đưa vào dead-letter queue.
6. Theo dõi lag, retry count và queue depth.

Đặt giới hạn queue và backpressure để tránh hết RAM khi InfluxDB ngừng hoạt động. Không âm thầm drop telemetry khi buffer đầy.

## 11. Kiểm soát query và dữ liệu trả về

Một API query an toàn cần giới hạn:
- Time range tối đa.
- Số series hoặc device được truy vấn.
- Số row/limit.
- Field được phép trả về.
- Concurrency và query timeout.
- Quyền read của token.

Đối với OSS 2.x, Flux query nên luôn có `range()` hữu hạn và filter measurement/field/tag sớm. Với InfluxDB 3, SQL nên lọc theo `time`, chọn cột cần thiết, giới hạn row và dùng parameterized SQL cho giá trị đầu vào.

Không nối `deviceId`, sort expression hoặc SQL fragment từ HTTP input vào query text. Parameter binding chỉ áp dụng cho value; tên bảng/cột phải lấy từ allowlist hoặc cấu hình tin cậy.

Nếu query trả lượng dữ liệu lớn:
- Dùng asynchronous/streaming API.
- Xử lý record tuần tự hoặc theo batch nhỏ.
- Đóng stream/cancellable khi client ngắt kết nối.
- Tránh `List` giữ hàng triệu row trong heap.
- Đặt timeout và giới hạn time range.

## 12. Bảo mật ứng dụng và quyền InfluxDB

Dùng token riêng cho mỗi workload:
- Telegraf writer: chỉ WRITE vào bucket/database cần thiết.
- Spring Boot writer: chỉ WRITE vào dữ liệu ứng dụng cần ghi.
- Dashboard/query service: chỉ READ.
- Health monitor: quyền system phù hợp nếu gọi endpoint hệ thống của InfluxDB 3 Enterprise.

Trong InfluxDB 2.x, token gắn organization và quyền trên bucket. Trong InfluxDB 3 Enterprise, database resource token và system resource token là hai loại scope khác nhau. Trong InfluxDB 1.x, dùng user có quyền READ/WRITE theo database.

Các yêu cầu:
- Chỉ dùng HTTPS trong môi trường production.
- Xác minh TLS certificate; không tắt kiểm tra certificate để né lỗi.
- Đưa token/password vào secret manager.
- Rotate token theo quy trình; cập nhật app trước khi revoke credential cũ.
- Không log Authorization header, token, password hoặc query string nhạy cảm.
- Không cấp Operator/Admin token cho service chỉ cần ghi/đọc telemetry.
- Giới hạn outbound network của ứng dụng tới đúng InfluxDB endpoint.

## 13. Vận hành client trong Spring Boot

### 13.1. Vòng đời

Client là resource cấp ứng dụng:
- Khởi tạo khi Spring context tạo bean.
- Tái sử dụng trong service.
- Đóng khi Spring context shutdown.
- Không gọi `close()` sau mỗi lần query/write.
- Không để client stream hoặc async writer sống sau khi bean bị đóng.

Nếu dùng async writer, cần xác định ai chịu trách nhiệm flush/close. Khi Spring dừng, phải đóng client trước khi process thoát để xử lý pending batch theo semantics của client.

### 13.2. Timeout và connection behavior

Đặt timeout theo SLA của ứng dụng. Query báo cáo dài và write batch ngắn có thể cần timeout khác nhau. Với InfluxDB 3, query đi qua gRPC/Arrow Flight nên phải kiểm tra cả timeout, TLS và routing của gRPC; timeout HTTP write không đại diện cho query timeout.

Không tăng timeout vô hạn để che query không có time range. Hãy sửa query trước, sau đó mới điều chỉnh timeout theo số liệu đo.

### 13.3. Observability

Ứng dụng nên xuất các metric riêng, không giả định Java client tự cung cấp toàn bộ metric nghiệp vụ:

| Metric ứng dụng | Ý nghĩa |
| --- | --- |
| `influx_write_attempt_total` | Số lần thử ghi |
| `influx_write_success_total` | Số lần ghi thành công |
| `influx_write_failure_total` | Số lần ghi lỗi |
| `influx_write_retry_total` | Số lần retry |
| `influx_write_partial_total` | Batch có partial write |
| `influx_write_latency` | Độ trễ ghi |
| `influx_query_latency` | Độ trễ truy vấn |
| `influx_query_rows` | Số row trả về |
| `telemetry_queue_depth` | Số event đang chờ |
| `telemetry_oldest_event_age` | Tuổi event cũ nhất trong queue |
| `telemetry_dropped_total` | Số event bị loại bỏ |

Log theo structured fields: operation, server alias, database/bucket, measurement, request ID, duration, status và retry attempt. Không log raw point chứa dữ liệu nhạy cảm hoặc token.

## 14. Kiểm thử end-to-end

Dùng InfluxDB test instance riêng, bucket/database riêng và token test. Không ghi fixture vào production. Test phải chứng minh cả write path, query path và lifecycle.

### 14.1. Kiểm thử kết nối khi khởi động

- Đọc URL, org, bucket/database và token từ environment/secret.
- Xác minh URL và TLS.
- Thực hiện health/readiness check bằng endpoint phù hợp với server version.
- Không in token trong log startup.
- Với InfluxDB 3, kiểm tra cả HTTP write path và Flight/gRPC query path.

### 14.2. Kiểm thử write-read round trip

1. Tạo point có tag `device=test-sensor`, field `celsius` và timestamp cố định.
2. Ghi bằng client đã chọn.
3. Query một time range bao quanh timestamp đó.
4. Xác minh measurement/table, tag, field type và timestamp.
5. Xác minh point nằm đúng bucket/database.
6. Xác minh token chỉ có quyền trên resource dự kiến.

Không chỉ assert HTTP response thành công; phải query lại để kiểm chứng dữ liệu thực sự đọc được.

### 14.3. Kiểm thử lỗi

| Test | Cách tạo tình huống | Kết quả cần xác minh |
| --- | --- | --- |
| Token sai | Dùng token không hợp lệ trong test | Lỗi auth được nhận diện, secret không bị log |
| Thiếu quyền | Token chỉ READ nhưng thực hiện write | Permission error được chuyển thành lỗi vận hành rõ |
| Resource sai | Đổi bucket/database sang tên không tồn tại | Phân biệt lỗi resource với lỗi mạng |
| Payload sai | Field type không phù hợp schema | Ứng dụng không retry vô hạn |
| Partial write v3 | Gửi batch có một line sai | Đọc được lineErrors và biết line hợp lệ đã được ingest |
| Timeout | Ngắt mạng test hoặc dùng proxy fault | Retry có giới hạn và giữ timestamp |
| Server unavailable | Dừng test server | Queue/backpressure và alert hoạt động |
| Query quá rộng | Bỏ time range trong test có kiểm soát | Guardrail từ chối hoặc giới hạn query |
| Shutdown | Dừng Spring context khi có pending writes | Client đóng đúng lifecycle; pending behavior được xác minh |

### 14.4. Kiểm thử schema và timestamp

- Field số phải được query lại thành kiểu số.
- Tag phải xuất hiện đúng tên và giá trị.
- Timestamp được gửi bằng `Instant` phải khớp instant kỳ vọng.
- Thử precision milliseconds/nanoseconds và kiểm tra không lệch đơn vị.
- Gửi lại cùng point identity để xác minh semantics merge/overwrite.
- Không để tag cardinality tăng không giới hạn từ test ID ngẫu nhiên.

## 15. Quy trình triển khai end-to-end

Một lộ trình triển khai có thể lặp lại:

**Bước 1 — Chốt server contract**
- Xác định InfluxDB 1.x, OSS 2.x, 3 Core/Enterprise hay sản phẩm Cloud/Clustered.
- Xác định API endpoint, query language, auth scheme và Java runtime.
- Chọn đúng client artifact.

**Bước 2 — Chốt schema**
- Chọn measurement/table.
- Chọn tags có cardinality hợp lý.
- Chọn fields và kiểu dữ liệu ổn định.
- Chọn timestamp/event-time contract và precision.

**Bước 3 — Tạo cấu hình và token**
- Tạo database/bucket trước khi chạy app.
- Cấp token theo quyền tối thiểu.
- Đưa URL/token/org/bucket vào environment/secret manager.
- Cấu hình TLS và network route.

**Bước 4 — Tạo Spring bean**
- Bind configuration bằng `@ConfigurationProperties`.
- Tạo một client bean.
- Khai báo destroy method `close`.
- Không tạo client trong request handler.

**Bước 5 — Viết service/repository**
- Validate DTO/domain.
- Map point bằng Point builder hoặc Line Protocol.
- Dùng event timestamp.
- Chọn blocking hay async writer theo SLA.
- Ghi nhận lỗi và metric.

**Bước 6 — Tạo query service**
- Dùng Flux cho OSS 2.x; SQL/InfluxQL qua v3 client cho InfluxDB 3.
- Filter time range và tag sớm.
- Parameterize value khi được hỗ trợ.
- Giới hạn row và đóng stream.

**Bước 7 — Kiểm thử**
- Write-read round trip.
- Kiểm tra permission, payload lỗi và timeout.
- Kiểm tra retry/idempotency.
- Kiểm tra partial write nếu dùng native v3.
- Kiểm tra shutdown và pending batch.

**Bước 8 — Triển khai**
- Kiểm tra executable JAR, Java flags và service metadata nếu dùng v3 client.
- Kiểm tra HTTP và gRPC/Flight route.
- Theo dõi latency, retry, queue depth và dropped data.
- Diễn tập token rotation, server restart và network outage.

## 16. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| `NoClassDefFoundError` | Thiếu client artifact hoặc dependency conflict | Kiểm tra dependency tree và package client đúng version |
| `401 Unauthorized` | Token/password sai hoặc auth scheme sai | Kiểm tra token của đúng instance và header/API |
| `403 Forbidden` | Token không có quyền trên bucket/database/system endpoint | Cấp đúng READ/WRITE scope |
| `404 Not Found` | URL/path hoặc resource sai | Kiểm tra API version, database/bucket/org và endpoint |
| Write thành công nhưng query không thấy | Query sai bucket/org/database, time range hoặc measurement | Kiểm tra raw point và query scope |
| Timestamp nằm gần năm 1970 | Seconds bị hiểu là nanoseconds hoặc ngược lại | Khai báo WritePrecision đúng |
| Một số line không xuất hiện trong v3 | Partial write đã từ chối một phần batch | Kiểm tra `InfluxDBPartialWriteException.lineErrors()` |
| Request API treo lâu | Dùng blocking write/query trong request thread hoặc timeout quá lớn | Đặt timeout và tách async/background worker |
| Async write không thấy exception tại caller | Lỗi xảy ra lúc batch flush sau khi enqueue | Theo dõi listener/event, retry và queue metrics |
| Mất point khi JVM dừng | Chỉ dùng in-memory batch buffer | Đóng client đúng lifecycle; dùng durable queue nếu cần bảo đảm |
| Query v3 lỗi nhưng write v3 hoạt động | HTTP write được, Flight/gRPC query route/TLS bị chặn | Kiểm tra HTTP và gRPC/Flight riêng |
| IDE chạy nhưng `java -jar` lỗi Arrow/Flight | Service metadata bị ghi đè khi đóng gói | Merge `META-INF/services`; kiểm tra JDK flags |
| Heap tăng khi query | Đọc toàn bộ kết quả lớn vào List | Dùng streaming query, time range và limit |
| Duplicate telemetry | Retry với timestamp mới | Giữ event timestamp/point identity ổn định |

## 17. Bài thực hành có đáp án

**Bài 1 — Chọn client.** Một Spring Boot 3 chạy Java 17 cần ghi và query Flux trên InfluxDB OSS 2.x. Dependency nào phù hợp?

**Đáp án:** `com.influxdb:influxdb-client-java`. Dùng `InfluxDBClientFactory`, `WriteApiBlocking` hoặc `WriteApi`, và `QueryApi`.

**Bài 2 — InfluxDB 3.** Ứng dụng ghi qua HTTP thành công nhưng query bằng Java lỗi timeout. Cần kiểm tra gì?

**Đáp án:** Native v3 Java client truy vấn bằng Apache Arrow Flight/gRPC. Kiểm tra gRPC/Flight route, TLS, firewall và timeout riêng với HTTP write path.

**Bài 3 — Vòng đời.** Có nên gọi `InfluxDBClientFactory.create()` trong mỗi lần controller nhận request?

**Đáp án:** Không. Tạo client singleton bean, tái sử dụng và đóng bằng Spring lifecycle.

**Bài 4 — Timestamp.** DTO nhận `Instant`, nhưng code chuyển sang milliseconds rồi ghi với `WritePrecision.NS`. Kết quả?

**Đáp án:** Timestamp bị diễn giải sai đơn vị. Dùng `Instant` cùng precision tương ứng hoặc chuyển số epoch và khai báo đúng precision.

**Bài 5 — Async write.** `WriteApi.writePoint()` không ném lỗi nhưng server từ chối batch sau đó. Vì sao?

**Đáp án:** Lệnh write bất đồng bộ chỉ enqueue point. Lỗi xuất hiện khi flush; phải theo dõi callback/event và batch failure.

**Bài 6 — Partial write.** Một batch v3 có 100 dòng, 2 dòng sai kiểu field. Vì sao không được giả định cả 100 dòng đều thất bại?

**Đáp án:** Native v3 endpoint cho phép partial write mặc định. 98 dòng hợp lệ có thể đã được ingest; cần kiểm tra `InfluxDBPartialWriteException.lineErrors()`.

**Bài 7 — Retry.** Request timeout sau khi server có thể đã ghi point. Có nên tạo timestamp mới khi retry?

**Đáp án:** Không. Giữ cùng measurement, tag set và timestamp để retry cùng point identity; tránh tạo thêm point trùng logic.

**Bài 8 — Quyền.** Grafana chỉ đọc nhưng token có quyền WRITE toàn bộ organization. Cần thay đổi gì?

**Đáp án:** Tạo token chỉ READ trên bucket/database cần truy vấn. Áp dụng least privilege cho từng workload.

**Bài 9 — Query lớn.** Một endpoint tải hàng triệu row vào `List` làm heap tăng. Hướng sửa?

**Đáp án:** Giới hạn time range, filter sớm, thêm limit hoặc dùng asynchronous/streaming query; không giữ toàn bộ kết quả trong heap.

**Bài 10 — Shutdown.** Spring Boot dừng khi client đang buffer write. Cần bảo đảm gì?

**Đáp án:** Client bean phải được đóng đúng lifecycle để flush/giải phóng theo semantics SDK. Nếu không được phép mất dữ liệu khi process crash, dùng durable queue/outbox thay vì chỉ dựa vào buffer RAM.

## 18. Checklist nghiệm thu production

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Server version | Đã xác định đúng edition/API? | Client và query language tương thích |
| Java runtime | JDK có đáp ứng client không? | v2/v3 client hiện hành dùng Java 17+ |
| Dependency | Có đúng artifact và phiên bản? | Không trộn nhầm package v1/v2/v3 |
| Schema | Measurement, tags, fields và types ổn định? | Query và cardinality phù hợp |
| Timestamp | Event time và precision đúng? | Không lệch đơn vị hoặc timezone |
| Config | URL/org/bucket/database được inject? | Không hardcode môi trường |
| Secret | Token/password được bảo vệ? | Không log hoặc commit secret |
| Permissions | Token có quyền tối thiểu? | Writer/reader/system token tách biệt |
| Lifecycle | Client là singleton bean và được close? | Không leak connection/thread |
| Write mode | Blocking/async được chọn theo SLA? | Acknowledgement semantics rõ |
| Batch | Có batch limit, flush, retry và backpressure? | Không âm thầm drop data |
| Partial write | Có xử lý line errors? | Không giả định batch all-or-nothing |
| Retry | Có giới hạn và idempotency? | Không nhân đôi dữ liệu |
| Query | Có time range, filter, limit? | Không scan không giới hạn |
| Parameterization | Input query được bind/validate? | Không SQL/Flux injection |
| Streaming | Query lớn được stream và đóng? | Không giữ heap/connection quá lâu |
| Error mapping | 4xx/429/5xx được phân loại? | Lỗi vĩnh viễn không retry vô hạn |
| Observability | Có latency, retry, failure và queue metrics? | Phát hiện mất dữ liệu |
| Network | HTTP và Flight/gRPC được kiểm tra nếu dùng v3? | Cả write/query path hoạt động |
| Packaging | Executable JAR giữ Arrow service metadata? | `java -jar` chạy được |
| Integration test | Có write-read round trip và fault tests? | Có bằng chứng end-to-end |
| Shutdown | Có kiểm thử đóng context khi pending write? | Lifecycle được xác minh |

## 19. Tài liệu chính thức để tra cứu

1. [InfluxDB 1.x Java client — influxdb-java](https://github.com/influxdata/influxdb-java) — `InfluxDBFactory`, `BatchPoints`, InfluxQL, batch, retry và lifecycle.
2. [InfluxDB 2.x Java client — influxdb-client-java](https://github.com/influxdata/influxdb-client-java) — `InfluxDBClientFactory`, `WriteApiBlocking`, `WriteApi`, `QueryApi`, Flux và InfluxQL compatibility.
3. [InfluxDB OSS 2.x — Java client library](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/java/) — client Java cho API v2.
4. [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/) — cài đặt, tạo client, write point và query SQL/InfluxQL.
5. [InfluxDB 3 Java client — influxdb3-java](https://github.com/InfluxCommunity/influxdb3-java) — Java 17+, Flight SQL, partial writes, parameterized SQL và đóng gói executable JAR.
6. [InfluxDB 3 Core — Client libraries](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/) — vai trò client libraries và Flight query.
7. [InfluxDB 3 Core — Troubleshoot write errors](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/) — HTTP response, rejected points và write errors.
8. [InfluxDB 3 Enterprise — Authentication and authorization](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/authentication/) — database token, system token và resource permissions.
9. [InfluxDB 1.x — Client libraries](https://docs.influxdata.com/influxdb/v1/tools/api_client_libraries/) — lựa chọn client theo thế hệ server.

> **Nguyên tắc triển khai:** chọn client theo đúng server/API; quản lý client như một tài nguyên dùng chung của Spring; giữ event timestamp và precision nhất quán; xác định rõ write đồng bộ hay bất đồng bộ; xử lý partial write, retry và shutdown có chủ đích; kiểm thử cả write path lẫn query path. Với InfluxDB 3, đừng quên kiểm tra Arrow Flight/gRPC bên cạnh HTTP.
