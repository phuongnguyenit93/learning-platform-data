# Truy vấn SQL hoặc InfluxQL với client InfluxDB 3 và Arrow Flight

> **Chương:** Java Client  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp và các thế hệ InfluxDB; thực hành thu thập, lưu giữ và tối ưu vận hành.

## 1. Chọn đúng Java client cho InfluxDB 3

InfluxDB 3 có hai ngôn ngữ truy vấn chính là SQL và InfluxQL. Ứng dụng Java có thể dùng client chính thức `influxdb3-java` để gửi truy vấn qua Apache Arrow Flight và nhận kết quả theo dạng stream hoặc Arrow batches.

Đối với ứng dụng mới:

- Dùng `influxdb3-java` để kết nối, ghi point và query InfluxDB 3.
- Dùng SQL làm lựa chọn mặc định cho truy vấn mới, nhất là khi cần join, union, window function hoặc biểu thức SQL phức tạp.
- Dùng InfluxQL khi cần duy trì truy vấn/time-series syntax từ InfluxDB 1.x hoặc hệ thống đã có sẵn InfluxQL.
- Dùng Arrow Flight trực tiếp khi cần kiểm soát sâu giao thức, metadata, allocator hoặc cách xử lý vector.

Không nhầm Java client v2 `influxdb-client-java` với Java client v3. InfluxDB 3 có các endpoint tương thích v1/v2 cho một số luồng ghi, nhưng endpoint query `/api/v2/query` và công cụ client v2 tương ứng không query được dữ liệu InfluxDB 3 Core. Client v3 là lựa chọn cho query qua Flight. <sup>[1], [2]</sup>

### 1.1. Các thành phần trong một truy vấn Java

```mermaid
flowchart LR
    A["Java application"] --> B["influxdb3-java"]
    B --> C["Apache Arrow Flight client"]
    C --> D["gRPC / HTTP2 / TLS"]
    D --> E["InfluxDB 3 query service"]
    E --> F["SQL hoặc InfluxQL"]
    F --> G["Arrow FlightInfo / Ticket"]
    G --> H["Arrow record batches"]
    H --> I["Java Stream / VectorSchemaRoot"]
```

Client v3 kết hợp hai đường:

- Ghi dữ liệu qua HTTP API của InfluxDB 3, thường bằng line protocol.
- Truy vấn qua Flight/gRPC; dữ liệu trả về dùng Arrow columnar format.

Vì vậy, cùng một client instance có thể ghi point và query dữ liệu, nhưng hai thao tác dùng hai giao thức truyền tải khác nhau. <sup>[1], [3]</sup>

## 2. SQL, InfluxQL và Flight SQL khác nhau thế nào?

Ba khái niệm thường bị gọi lẫn:

| Khái niệm | Vai trò | Ngôn ngữ |
| --- | --- | --- |
| SQL | Ngôn ngữ truy vấn quan hệ và phân tích của InfluxDB 3 | SQL |
| InfluxQL | Ngôn ngữ kiểu SQL được thiết kế cho time-series từ InfluxDB 1.x | InfluxQL |
| Arrow Flight RPC | Giao thức truyền truy vấn và kết quả dạng Arrow | Có thể mang SQL hoặc InfluxQL theo protocol IOx riêng của InfluxDB |
| Apache Arrow Flight SQL | Chuẩn Flight dành cho máy chủ cơ sở dữ liệu SQL | SQL; không mang InfluxQL |

Điểm quyết định:

- Flight RPC theo protocol IOx riêng của InfluxDB 3 có thể gửi SQL hoặc InfluxQL.
- Flight SQL client chuẩn chỉ truy vấn SQL. Không gửi InfluxQL vào `FlightSqlClient.execute()`.
- `influxdb3-java` là wrapper được khuyến nghị; nó cung cấp lựa chọn query type để client dùng đúng cách gửi truy vấn. <sup>[3]</sup>

### 2.1. Khi nào dùng SQL?

SQL là lựa chọn chính cho ứng dụng mới:

```sql
SELECT
    time,
    host,
    usage_user
FROM cpu
WHERE time >= now() - INTERVAL '1 hour'
  AND host = 'app-01'
ORDER BY time DESC
LIMIT 100;
```

SQL phù hợp khi cần:

- Kết hợp dữ liệu từ nhiều table bằng JOIN.
- Dùng CTE, subquery, UNION và window function.
- Tổng hợp dữ liệu với GROUP BY, DATE_BIN và aggregate function.
- Tích hợp với thư viện hoặc công cụ phân tích vốn đã sử dụng SQL.

### 2.2. Khi nào dùng InfluxQL?

InfluxQL giữ cú pháp quen thuộc với người dùng InfluxDB 1.x:

```sql
SELECT
    MEAN("usage_user")
FROM "cpu"
WHERE time > now() - 1h
  AND "host" = 'app-01'
GROUP BY time(5m), "host"
fill(none);
```

InfluxQL phù hợp khi:

- Di chuyển ứng dụng từ InfluxDB 1.x.
- Đang có dashboard hoặc truy vấn sử dụng `GROUP BY time()`, `fill()` và các selector/aggregate của InfluxQL.
- Cần giữ lại một phần code query cũ trong giai đoạn chuyển đổi.

InfluxQL trong InfluxDB 3 đang được hoàn thiện để tương thích storage engine mới; không phải mọi tính năng của InfluxDB 1.x đều đã có. Ví dụ `SLIMIT` và `SOFFSET` hiện chưa được hỗ trợ trong InfluxDB 3 Core. Với truy vấn mới hoặc logic phân tích phức tạp, ưu tiên SQL và kiểm tra feature-support của đúng sản phẩm/version. <sup>[4], [5]</sup>

## 3. Phiên bản Java và dependency

Tại thời điểm tài liệu này được biên soạn, bản phát hành `influxdb3-java` mới nhất được tài liệu InfluxData công bố là **1.11.0**. Từ bản 1.11.0, yêu cầu tối thiểu là **Java 17**; client tương thích tới Java 25 theo README của dự án. <sup>[1], [6]</sup>

Thêm dependency Maven:

```xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
    <version>1.11.0</version>
</dependency>
```

Gradle:

```groovy
dependencies {
    implementation "com.influxdb:influxdb3-java:1.11.0"
}
```

Client kéo theo Apache Arrow Flight, gRPC và các thư viện cần thiết. Khi dùng wrapper, không cần tự khai báo riêng từng artifact Arrow nếu không có nhu cầu gọi API Arrow cấp thấp.

### 3.1. JVM arguments cho Apache Arrow

Một số phiên bản Arrow cần truy cập một phần JDK internals. Với Java 17–24, nếu runtime báo lỗi truy cập module hoặc reflection liên quan `java.nio`, thêm JVM argument:

```bash
java --add-opens=java.base/java.nio=ALL-UNNAMED \
     -jar target/application.jar
```

Với JDK 25, README client còn hướng dẫn thêm:

```bash
java --add-opens=java.base/java.nio=ALL-UNNAMED \
     --sun-misc-unsafe-memory-access=allow \
     -jar target/application.jar
```

Chỉ thêm các cờ phù hợp với JDK/Arrow thực tế. Không dùng cờ này để che lỗi classpath hoặc dependency conflict; hãy giữ các phiên bản Arrow/gRPC tương thích với bản client đang dùng. <sup>[6]</sup>

## 4. Kết nối bằng influxdb3-java

Package chính của client là `com.influxdb.v3.client`. `InfluxDBClient` là interface `AutoCloseable`; nên dùng try-with-resources để đóng kết nối và các tài nguyên bên dưới khi ứng dụng hoàn tất.

Client có thể được tạo từ host, token và database:

```java
import com.influxdb.v3.client.InfluxDBClient;

public final class InfluxConnection {
    public static void main(String[] args) throws Exception {
        String host = System.getenv("INFLUX_URL");
        String database = System.getenv("INFLUX_DATABASE");
        String tokenValue = System.getenv("INFLUX_TOKEN");

        if (host == null || database == null || tokenValue == null) {
            throw new IllegalStateException(
                "INFLUX_URL, INFLUX_DATABASE and INFLUX_TOKEN are required"
            );
        }

        char[] token = tokenValue.toCharArray();

        try (InfluxDBClient client =
                 InfluxDBClient.getInstance(host, token, database)) {
            System.out.println("Connected to " + client.getServerVersion());
            // Query or write data while client is open.
        }
    }
}
```

`INFLUX_URL` là URL của instance, ví dụ `https://localhost:8181` cho môi trường local có TLS hoặc URL HTTPS của cluster/Cloud. Không gắn cứng token trong source code, Dockerfile hoặc Git repository. Dùng secret manager hoặc environment injection của môi trường chạy.

Token phải có quyền read cho query và quyền write cho thao tác ghi trên database đã chọn. Nếu chỉ query, cấp quyền read tối thiểu thay vì dùng token admin. Client cũng hỗ trợ `ClientConfig` hoặc connection string nếu ứng dụng cần cấu hình timeout, default tags, retry hoặc headers riêng. <sup>[1], [7]</sup>

### 4.1. Database mặc định và QueryOptions

Khi tạo client với database, database đó trở thành context mặc định cho thao tác query/write. Có thể ghi đè database cho một query bằng `QueryOptions`:

```java
import com.influxdb.v3.client.query.QueryOptions;

QueryOptions options = new QueryOptions("telemetry_archive");
```

Nếu không truyền query type, `QueryOptions` mặc định chọn SQL. Với truy vấn SQL thông thường, có thể gọi `client.query(sql)` hoặc `client.queryRows(sql)` mà không cần tạo options.

## 5. Truy vấn SQL với Java client

Ví dụ lấy 100 điểm CPU mới nhất:

```java
import java.util.Map;
import java.util.stream.Stream;

String sql = """
    SELECT time, host, usage_user
    FROM cpu
    WHERE time >= now() - INTERVAL '24 hours'
    ORDER BY time DESC
    LIMIT 100
    """;

try (Stream<Map<String, Object>> rows = client.queryRows(sql)) {
    rows.forEach(row -> {
        Object time = row.get("time");
        Object host = row.get("host");
        Object usage = row.get("usage_user");
        System.out.printf("%s host=%s cpu=%s%n", time, host, usage);
    });
}
```

`queryRows()` trả về `Stream<Map<String,Object>>`. Mỗi map dùng tên cột làm key; cách này dễ bảo trì khi thêm/bớt cột hơn việc đọc `row[0]`, `row[1]` theo vị trí.

Nếu dùng `client.query(sql)`, kết quả là `Stream<Object[]>`; vị trí phần tử khớp với thứ tự cột trong SELECT. Ví dụ SELECT `time, host, usage_user` thì `row[0]` là time, `row[1]` là host và `row[2]` là usage_user. Timestamp trả về qua row array được biểu diễn bằng số nanosecond kể từ Unix epoch. <sup>[8]</sup>

### 5.1. Parameterized query

Không nối trực tiếp giá trị do người dùng nhập vào chuỗi SQL. Dùng named parameters:

```java
String sql = """
    SELECT time, host, usage_user
    FROM cpu
    WHERE host = $host
      AND time >= $start_time
    ORDER BY time DESC
    """;

Map<String, Object> parameters = Map.of(
    "host", "app-01",
    "start_time", "2026-12-07T00:00:00Z"
);

try (Stream<Map<String, Object>> rows =
         client.queryRows(sql, parameters)) {
    rows.forEach(System.out::println);
}
```

Parameter giúp tách query structure khỏi data values, giảm nguy cơ SQL injection và tránh lỗi escape chuỗi. Parameter thay thế giá trị trong biểu thức; không dùng parameter để thay tên table, tên column hoặc từ khóa SQL. Nếu cần chọn table động, dùng allowlist tên table đã được ứng dụng kiểm soát. <sup>[8], [9]</sup>

### 5.2. Tổng hợp time-series bằng SQL

Ví dụ tính nhiệt độ trung bình theo thiết bị trong từng cửa sổ 5 phút:

```sql
SELECT
    DATE_BIN(
        INTERVAL '5 minutes',
        time,
        '1970-01-01T00:00:00Z'
    ) AS window_start,
    device_id,
    AVG(temperature_c) AS mean_temperature_c,
    COUNT(*) AS sample_count
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY
    DATE_BIN(
        INTERVAL '5 minutes',
        time,
        '1970-01-01T00:00:00Z'
    ),
    device_id
ORDER BY window_start, device_id;
```

Database thực hiện group và aggregate trước khi truyền kết quả qua Flight. Đây là cách phù hợp khi ứng dụng chỉ cần thống kê theo cửa sổ, không cần kéo hàng triệu raw points về heap Java.

## 6. Truy vấn InfluxQL với Java client

Mặc định client chọn SQL. Khi gửi InfluxQL, phải truyền query options có `QueryType.InfluxQL`. API hiện hành cung cấp factory `QueryOptions.defaultInfluxQlQueryOptions()`:

```java
import com.influxdb.v3.client.query.QueryOptions;

String influxql = """
    SELECT MEAN("temperature_c")
    FROM "sensor_readings"
    WHERE time > now() - 24h
    GROUP BY time(5m), "device_id"
    fill(none)
    """;

QueryOptions influxQlOptions =
    QueryOptions.defaultInfluxQlQueryOptions();

try (Stream<Map<String, Object>> rows =
         client.queryRows(influxql, influxQlOptions)) {
    rows.forEach(System.out::println);
}
```

Có thể chỉ rõ database và query type trong cùng options:

```java
import com.influxdb.v3.client.query.QueryOptions;
import com.influxdb.v3.client.query.QueryType;

QueryOptions influxQlOptions =
    new QueryOptions("telemetry", QueryType.InfluxQL);
```

Không dùng `QueryOptions.INFLUX_QL` trong code mới. Field này đã được đánh dấu deprecated và có thể bị loại bỏ; dùng `defaultInfluxQlQueryOptions()` hoặc constructor với `QueryType.InfluxQL`. SQL vẫn là mặc định nếu query options không chỉ rõ InfluxQL. <sup>[10], [11]</sup>

### 6.2. Parameterized InfluxQL

Client cũng nhận named parameters khi query InfluxQL:

```java
String influxql = """
    SELECT MEAN("temperature_c")
    FROM "sensor_readings"
    WHERE "device_id" = $device
      AND time > $start_time
    GROUP BY time(5m)
    """;

Map<String, Object> parameters = Map.of(
    "device", "pump-07",
    "start_time", "2026-12-07T00:00:00Z"
);

QueryOptions options = QueryOptions.defaultInfluxQlQueryOptions();

try (Stream<Map<String, Object>> rows =
         client.queryRows(influxql, parameters, options)) {
    rows.forEach(System.out::println);
}
```

Tên parameter trong query phải khớp key của map. Parameter chỉ thay giá trị; không dùng nó để truyền measurement/table name, tag key hoặc cú pháp GROUP BY. <sup>[9], [12]</sup>

### 6.1. Cú pháp SQL và InfluxQL không thể tráo đổi

| Nhu cầu | SQL | InfluxQL |
| --- | --- | --- |
| Khoảng thời gian | `time >= now() - INTERVAL '1 hour'` | `time > now() - 1h` |
| Trung bình | `AVG(value)` | `MEAN(value)` |
| Gom theo thời gian | `DATE_BIN(...)` và `GROUP BY` | `GROUP BY time(5m)` |
| Lấp cửa sổ rỗng | Tùy biểu thức/window và cách tạo series | `fill(none)`, `fill(previous)`, ... |
| JOIN nhiều table | Có hỗ trợ SQL JOIN | Không có phạm vi JOIN tương đương SQL |

Không chỉ đổi tên hàm để chuyển query giữa hai ngôn ngữ. Hãy kiểm tra semantics của window, null, fill, time boundary và kiểu dữ liệu trả về.

## 7. Chọn dạng kết quả: row, map, point hay Arrow batch

Java client cung cấp nhiều kiểu kết quả để cân bằng giữa tính tiện dụng và hiệu năng:

| API | Kiểu trả về | Khi phù hợp |
| --- | --- | --- |
| `query()` | `Stream<Object[]>` | Query nhỏ, biết trước thứ tự cột và muốn truy cập theo index |
| `queryRows()` | `Stream<Map<String,Object>>` | Ứng dụng nghiệp vụ cần đọc theo tên cột |
| `queryPoints()` | `Stream<PointValues>` | Muốn biểu diễn kết quả dưới dạng time-series point |
| `queryBatches()` | `Stream<VectorSchemaRoot>` | Xử lý dữ liệu dạng cột theo batch, giảm overhead tạo object từng row |

Các stream cần được đóng sau khi sử dụng. Dùng try-with-resources để đảm bảo Flight stream được giải phóng kể cả khi xử lý row phát sinh exception. <sup>[8]</sup>

### 7.1. queryRows(): dễ đọc theo tên cột

```java
try (Stream<Map<String, Object>> rows =
         client.queryRows(
             "SELECT time, host, usage_user FROM cpu LIMIT 20")) {

    rows.forEach(row -> {
        String host = (String) row.get("host");
        Number usage = (Number) row.get("usage_user");
        Object time = row.get("time");

        System.out.printf("host=%s usage=%s time=%s%n",
                          host, usage, time);
    });
}
```

Ưu điểm là code không phụ thuộc vị trí cột. Khi query thay đổi thứ tự SELECT, việc đọc theo key vẫn đúng. Đổi lại, map và boxing có overhead so với truy cập vector trực tiếp.

### 7.2. query(): truy cập theo vị trí cột

```java
String sql = "SELECT time, host, usage_user FROM cpu LIMIT 20";

try (Stream<Object[]> rows = client.query(sql)) {
    rows.forEach(row -> {
        Object time = row[0];
        String host = (String) row[1];
        Number usage = (Number) row[2];
    });
}
```

Thứ tự index phải trùng với thứ tự cột SELECT. Nếu thêm một cột ở đầu câu query mà code vẫn đọc index cũ, dữ liệu có thể bị gán nhầm mà không báo lỗi biên dịch. Giữ SELECT list rõ ràng và tránh `SELECT *` trong code phụ thuộc vị trí.

### 7.3. Timestamp và nanosecond precision

Javadoc của `query()` và `queryPoints()` nêu timestamp được trả về dưới dạng số nanosecond kể từ Unix epoch. Không tự coi giá trị này là millisecond. Với `queryRows()`, kiểm tra kiểu runtime của giá trị cột `time` trước khi cast vì API trả map theo kiểu dữ liệu của từng cột:

```java
Object rawTime = row.get("time");
if (rawTime instanceof Number number) {
    long timeNs = number.longValue();
    Instant time = Instant.ofEpochSecond(0L, timeNs);
    System.out.println(time);
} else {
    System.out.println("time value type: " +
                       (rawTime == null ? "null" : rawTime.getClass()));
}
```

Nếu dùng `Instant.ofEpochMilli(timeNs)` cho giá trị nanosecond, thời gian sẽ sai lệch rất lớn. Khi chuyển sang Java time, giữ precision nanosecond cho tới lớp hiển thị hoặc storage downstream có quy định precision khác. <sup>[8]</sup>

### 7.4. queryBatches(): xử lý trực tiếp Arrow vectors

`queryBatches()` trả về stream của `VectorSchemaRoot`. Mỗi root đại diện một batch columnar; mỗi cột là một vector có kiểu cụ thể:

```java
import org.apache.arrow.vector.VectorSchemaRoot;
import java.util.stream.Stream;

String sql = """
    SELECT time, host, usage_user
    FROM cpu
    WHERE time >= now() - INTERVAL '1 hour'
    """;

try (Stream<VectorSchemaRoot> batches = client.queryBatches(sql)) {
    batches.forEach(batch -> {
        int rowCount = batch.getRowCount();

        for (int i = 0; i < rowCount; i++) {
            Object time = batch.getVector("time").getObject(i);
            Object host = batch.getVector("host").getObject(i);
            Object usage = batch.getVector("usage_user").getObject(i);
            // Transform or forward the row without building a Map.
        }
    });
}
```

Arrow vector giữ dữ liệu theo cột, phù hợp cho analytics, batch transform và chuyển tiếp sang hệ thống dùng Arrow. Tránh giữ reference tới vector hoặc batch sau khi stream đã đóng; xử lý xong batch trong vòng đời stream. Với workload lớn, đặt giới hạn memory allocator và time range query rõ ràng.

### 7.5. Khi nào chọn từng API?

- Dashboard backend trả JSON nhỏ: `queryRows()` dễ đọc và serialize.
- Query cố định, ít cột, yêu cầu latency thấp: `query()` có thể phù hợp.
- Chuyển kết quả thành điểm time-series: `queryPoints()`.
- ETL, vectorized computation hoặc Arrow interchange: `queryBatches()`.

Không dùng Arrow batches chỉ vì nghe có vẻ nhanh. Nếu kết quả vài chục row, map/row stream thường đơn giản hơn và dễ kiểm tra hơn.

## 8. Arrow Flight và luồng truy vấn

Arrow Flight dùng gRPC để vận chuyển dữ liệu theo Arrow columnar format. Một truy vấn Flight SQL có luồng khái quát:

1. Client mở channel gRPC/TLS tới server.
2. Client gửi credentials và metadata xác định database.
3. Client gửi SQL qua Flight SQL command.
4. Server trả `FlightInfo` chứa schema, endpoint và ticket.
5. Client dùng ticket để lấy `FlightStream`.
6. Mỗi lần `stream.next()` chuyển sang một Arrow record batch mới.
7. Ứng dụng đọc vector trong `VectorSchemaRoot` và đóng stream khi hoàn tất.

`FlightInfo` là metadata mô tả kết quả; `Ticket` là định danh để lấy dữ liệu từ endpoint. Client không cần nhận một JSON array khổng lồ trước khi bắt đầu xử lý; dữ liệu được truyền theo stream và batch. <sup>[3], [12]</sup>

### 8.1. Vì sao Arrow hữu ích?

| Đặc tính | Ý nghĩa |
| --- | --- |
| Columnar layout | Các giá trị cùng cột nằm liền nhau, thuận lợi cho phân tích theo cột |
| Typed vectors | Kiểu dữ liệu được mô tả trong schema, giảm chuyển đổi chuỗi |
| Record batches | Dữ liệu được chia thành lô, hỗ trợ xử lý streaming |
| Zero-copy/low-copy paths | Một số thao tác có thể dùng lại vùng nhớ Arrow thay vì chuyển từng giá trị qua object mới |
| Schema metadata | Client biết tên cột, kiểu và nullability để ánh xạ đúng |

Arrow không có nghĩa toàn bộ query luôn zero-copy. Việc gọi `getObject()` cho từng cell vẫn tạo Java object; để giữ lợi ích columnar, dùng vector API và xử lý theo batch khi volume lớn.

## 9. Kết nối trực tiếp bằng Apache Arrow Flight SQL

Khi cần tự quản lý Flight client, có thể dùng Apache Arrow Java:

- `FlightClient` mở channel gRPC tới Flight server.
- `FlightSqlClient` cung cấp API Flight SQL để gửi lệnh SQL.
- `CredentialCallOption` truyền bearer token.
- `FlightClientMiddleware` thêm metadata database vào request.
- `FlightInfo` và `Ticket` xác định nơi lấy dữ liệu.
- `FlightStream` và `VectorSchemaRoot` cung cấp các record batches.

Khi chỉ dùng wrapper `influxdb3-java`, dependency Maven của client đã kéo các thư viện Flight cần thiết. Nếu tự dùng `FlightSqlClient`, ứng dụng phải thêm Apache Arrow Flight SQL và các module Arrow tương ứng; quản lý chúng cùng một phiên bản Arrow BOM. Tránh trộn `flight-core`, `flight-sql` và `arrow-vector` từ các release khác nhau.

Ví dụ dưới đây minh họa luồng SQL trực tiếp. Host chỉ là hostname, không kèm `https://`; port phải là Flight/gRPC endpoint do triển khai cung cấp:

```java
import org.apache.arrow.flight.CallHeaders;
import org.apache.arrow.flight.FlightClient;
import org.apache.arrow.flight.FlightClientMiddleware;
import org.apache.arrow.flight.FlightEndpoint;
import org.apache.arrow.flight.FlightInfo;
import org.apache.arrow.flight.FlightStream;
import org.apache.arrow.flight.Location;
import org.apache.arrow.flight.Ticket;
import org.apache.arrow.flight.auth2.BearerCredentialWriter;
import org.apache.arrow.flight.grpc.CredentialCallOption;
import org.apache.arrow.flight.sql.FlightSqlClient;
import org.apache.arrow.memory.BufferAllocator;
import org.apache.arrow.memory.RootAllocator;
import org.apache.arrow.vector.VectorSchemaRoot;

public final class DirectFlightSqlQuery {
    public static void main(String[] args) throws Exception {
        String host = System.getenv("FLIGHT_HOST");
        int port = Integer.parseInt(
            System.getenv().getOrDefault("FLIGHT_PORT", "443")
        );
        String database = System.getenv("INFLUX_DATABASE");
        String token = System.getenv("INFLUX_TOKEN");

        FlightClientMiddleware.Factory databaseHeader = info ->
            new FlightClientMiddleware() {
                @Override
                public void onBeforeSendingHeaders(CallHeaders headers) {
                    headers.insert("database", database);
                }

                @Override
                public void onHeadersReceived(CallHeaders headers) {
                }

                @Override
                public void onCallCompleted(
                    org.apache.arrow.flight.CallStatus status) {
                }
            };

        Location location = Location.forGrpcTls(host, port);

        try (BufferAllocator allocator =
                 new RootAllocator(256L * 1024 * 1024)) {
            FlightClient flightClient = FlightClient.builder(
                allocator,
                location
            ).intercept(databaseHeader).build();

            FlightSqlClient sqlClient = new FlightSqlClient(flightClient);
            CredentialCallOption auth = new CredentialCallOption(
                new BearerCredentialWriter(token)
            );

            try {
                String sql = """
                    SELECT time, device_id, temperature_c
                    FROM sensor_readings
                    WHERE time >= now() - INTERVAL '1 hour'
                    ORDER BY time
                    """;

                FlightInfo info = sqlClient.execute(sql, auth);

                for (FlightEndpoint endpoint : info.getEndpoints()) {
                    Ticket ticket = endpoint.getTicket();

                    try (FlightStream stream =
                             sqlClient.getStream(ticket, auth)) {
                        while (stream.next()) {
                            VectorSchemaRoot batch = stream.getRoot();
                            System.out.println(
                                "rows in batch: " + batch.getRowCount()
                            );
                            // Read typed vectors from this batch.
                        }
                    }
                }
            } finally {
                sqlClient.close();
            }
        }
    }
}
```

Đây là skeleton minh họa các bước Flight SQL. Ứng dụng production cần kiểm tra biến môi trường, cấu hình trust store/certificate, xử lý exception theo mã trạng thái Flight và đóng stream trong mọi nhánh. Với endpoint managed Cloud, tài liệu ví dụ dùng gRPC/TLS port 443; với self-hosted, cấu hình proxy và server phải expose Flight/gRPC trên port thực tế. <sup>[3], [12]</sup>

### 9.1. Vì sao cần database header?

Trong ví dụ Flight SQL cấp thấp, database được truyền qua request metadata header `database`. Bearer token xác thực client; database header xác định database để query. Thiếu một trong hai có thể dẫn tới lỗi authentication, authorization hoặc database not found.

Wrapper `influxdb3-java` đã đóng gói phần lớn chi tiết này trong `InfluxDBClient.getInstance(host, token, database)`. Chỉ tự xây Flight client khi có yêu cầu cụ thể về middleware, headers, allocator hoặc điều khiển giao thức.

### 9.2. Flight SQL không phải đường InfluxQL

`FlightSqlClient.execute()` chỉ gửi SQL theo chuẩn Flight SQL. Nếu ứng dụng cần InfluxQL:

1. Dùng `influxdb3-java`.
2. Đặt `QueryOptions.defaultInfluxQlQueryOptions()` hoặc `new QueryOptions(database, QueryType.InfluxQL)`.
3. Gọi `client.queryRows(influxql, options)` hoặc API stream tương ứng.

Không cố truyền InfluxQL vào `FlightSqlClient.execute()`. Đối với InfluxQL, wrapper dùng query type của InfluxDB và IOx-specific Flight RPC path. <sup>[3], [10], [11]</sup>

## 10. HTTP/2, TLS và cấu hình mạng

Flight SQL dùng gRPC; gRPC yêu cầu HTTP/2. Nếu ứng dụng đi qua HAProxy, nginx, ingress hoặc load balancer, proxy phải hỗ trợ và chuyển tiếp HTTP/2 end-to-end. Proxy chỉ hỗ trợ HTTP/1.1 có thể khiến kết nối Flight thất bại dù HTTP write API vẫn hoạt động.

Kiểm tra các lớp:

| Lớp | Cần xác minh |
| --- | --- |
| DNS/network | Java host resolve đúng và port Flight mở |
| TLS | Certificate chain hợp lệ, hostname khớp SAN, trust store có CA cần thiết |
| HTTP/2 | Proxy không downgrade hoặc strip gRPC |
| Authentication | Bearer token còn hiệu lực và có quyền read database |
| Database routing | Database header/connection config trỏ đúng database |
| Timeout | Deadline query phù hợp với lượng dữ liệu và latency mạng |

Không tắt TLS verification trong production để chữa lỗi certificate. Sửa certificate chain, hostname hoặc trust store. <sup>[3]</sup>

## 11. Giới hạn ngôn ngữ và khác biệt theo sản phẩm

InfluxDB 3 hỗ trợ SQL và InfluxQL trên các sản phẩm Core, Enterprise, Cloud và Cloud Serverless. SQL là ngôn ngữ chính cho truy vấn mới. Flux của InfluxDB 2 không được hỗ trợ chính thức trong InfluxDB 3; không gửi Flux script qua Java client v3. <sup>[13]</sup>

### 11.1. InfluxQL trong v3 không đồng nghĩa đầy đủ InfluxDB 1.x

InfluxQL đang được tái cấu trúc để chạy trên storage engine InfluxDB 3. Một số tính năng v1 chưa được hỗ trợ hoặc đang triển khai. Trước khi port ứng dụng:

- Kiểm tra danh sách InfluxQL feature support của đúng sản phẩm.
- Không mặc định `SLIMIT` hoặc `SOFFSET` hoạt động trong Core.
- Kiểm tra các SHOW/metaqueries; một số metaquery về cardinality không còn phù hợp với mô hình v3.
- Kiểm tra semantics của `GROUP BY time()`, `fill()`, selector và aggregate trên dữ liệu thực.
- Chạy regression test so sánh kết quả v1 và v3 trên cùng time range.

Trong mô hình v3, tổ hợp database + retention policy của v1 được gộp thành database; measurement tương đương table. Vì vậy, khi chuyển InfluxQL, kiểm tra lại database/table names và DBRP mapping ở lớp tương thích. <sup>[4], [5], [14]</sup>

### 11.2. Giới hạn time range của InfluxDB 3 Core

Tài liệu Core hiện hành nêu giới hạn query time range khoảng **72 giờ**, áp dụng cho cả dữ liệu gần đây và dữ liệu lịch sử, nhằm bảo đảm hiệu năng. Đây là giới hạn sản phẩm Core; không tự áp dụng con số này cho Enterprise hoặc Cloud. Nếu ứng dụng cần báo cáo dài hơn, cân nhắc chia query thành các khoảng nhỏ, tổng hợp trước hoặc chọn sản phẩm có query envelope phù hợp. <sup>[4]</sup>

### 11.3. Ma trận chọn đường truy vấn

| Nhu cầu | Đường phù hợp |
| --- | --- |
| Java application mới, SQL | `influxdb3-java` mặc định SQL |
| Java application cần InfluxQL | `influxdb3-java` + `QueryOptions.defaultInfluxQlQueryOptions()` |
| Cần nhận Arrow batches | `client.queryBatches()` hoặc Flight client trực tiếp |
| Muốn dùng chuẩn Flight SQL | `FlightSqlClient` và SQL |
| Cần InfluxQL qua Arrow Flight | `influxdb3-java` wrapper/IOx Flight RPC, không phải FlightSqlClient chuẩn |
| Ứng dụng đang dùng v2 Java client | Chuyển query sang client v3; endpoint `/api/v2/query` không query InfluxDB 3 Core |

## 12. Tối ưu truy vấn và sử dụng tài nguyên

### 12.1. Giảm dữ liệu ngay tại server

Viết query có predicate và projection rõ ràng:

```sql
SELECT
    time,
    host,
    usage_user
FROM cpu
WHERE time >= now() - INTERVAL '30 minutes'
  AND host IN ('app-01', 'app-02')
ORDER BY time DESC;
```

Thực hành:

- Chọn các cột cần thiết thay vì `SELECT *`.
- Luôn đặt time range hữu hạn phù hợp với use case.
- Lọc theo tag có chọn lọc như host, region hoặc device.
- Dùng aggregate SQL khi ứng dụng không cần raw samples.
- Dùng LIMIT cho trang dữ liệu mới nhất; không dùng LIMIT như cách thay thế time filter.
- Với báo cáo dài, chia khoảng và hợp nhất kết quả có kiểm soát.

### 12.2. Chọn batch size và result API

Nếu kết quả rất lớn:

- Ưu tiên `queryBatches()` để xử lý theo vector và batch.
- Không gom toàn bộ kết quả vào `List` nếu có thể xử lý tuần tự.
- Chỉ chuyển sang Map/DTO ở ranh giới ứng dụng cần object model.
- Đóng stream ngay khi hoàn tất hoặc khi downstream bị hủy.
- Đặt allocator limit phù hợp với memory budget của JVM khi dùng Flight trực tiếp.

### 12.3. Parameter hóa và query plan

Dùng named parameters cho giá trị filter. Không ghép chuỗi user input vào SQL/InfluxQL. Với table/column identifier động, dùng allowlist và quote identifier theo cú pháp của query language.

Không dùng một query text duy nhất cho mọi database nếu database name khác nhau; đặt database bằng client context hoặc QueryOptions. Điều này cũng giúp log truy vấn dễ đọc và hạn chế lỗi nhầm database.

### 12.4. Tái sử dụng client

Tạo một client dùng chung theo lifecycle của application/service thay vì tạo mới cho từng HTTP request:

- Client giữ các thành phần HTTP và Flight/gRPC cần thiết.
- Tái sử dụng giảm chi phí bắt tay TLS, tạo channel và khởi tạo Arrow allocator.
- Đóng client khi service shutdown.
- Nếu cần nhiều database, dùng cấu hình rõ ràng theo database hoặc QueryOptions thay vì thay đổi context dùng chung không đồng bộ.

Không chia sẻ mutable stream hoặc object kết quả giữa các thread. Một query stream nên được tiêu thụ và đóng trong scope của tác vụ sở hữu nó.

## 13. Xử lý lỗi và chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| UNAUTHENTICATED | Token thiếu, sai hoặc hết hạn | Kiểm tra secret injection và token |
| PERMISSION_DENIED | Token không có quyền read database | Cấp quyền read tối thiểu cho database đích |
| Database not found | Sai database header hoặc client context | In/kiểm tra database name, QueryOptions |
| UNAVAILABLE / connection refused | Sai host/port, server chưa chạy hoặc firewall | Kiểm tra endpoint và network route |
| HTTP/2 protocol error | Proxy downgrade gRPC hoặc không hỗ trợ HTTP/2 | Kiểm tra ALPN, HTTP/2 và gRPC pass-through |
| TLS handshake failure | Certificate/hostname/trust store sai | Kiểm tra CA, SAN và trust store JVM |
| INVALID_ARGUMENT | SQL/InfluxQL syntax hoặc query type sai | Kiểm tra QueryOptions và câu query |
| Unsupported feature | InfluxQL feature chưa có trong phiên bản server | Đối chiếu feature-support hoặc chuyển query sang SQL |
| OutOfMemoryError | Query quá rộng, giữ nhiều Arrow batches/rows | Thu hẹp time range, projection và allocator |
| Stream bị treo hoặc không đóng | Không đóng Stream/FlightStream hoặc downstream không tiêu thụ | Dùng try-with-resources và theo dõi timeout |
| Timestamp lệch hàng nghìn lần | Nhầm nanosecond với millisecond | Kiểm tra unit trước khi convert sang Instant |

### 13.1. Kiểm tra server version và database context

`client.getServerVersion()` trả về version server nếu client xác định được; giá trị có thể `null` nếu không lấy được. Ghi version này cùng log ứng dụng khi cần điều tra khác biệt query giữa môi trường dev, staging và production. <sup>[8]</sup>

### 13.2. Phân biệt lỗi query và lỗi transport

- Lỗi parser hoặc feature support: kết nối Flight thành công nhưng server từ chối query.
- Lỗi auth: gRPC channel có thể được thiết lập nhưng server từ chối credentials hoặc database.
- Lỗi HTTP/2/TLS: chưa tới bước parse query; cần kiểm tra proxy/network/certificate trước.
- Lỗi Arrow memory: query có thể đã chạy, nhưng client không đủ memory hoặc không đóng stream/allocator.

Không retry vô hạn lỗi cú pháp hoặc permission. Retry chỉ phù hợp lỗi tạm thời như unavailable/timeout sau khi xác định request có thể chạy lại an toàn.

## 14. Ví dụ tích hợp Java: query SQL và InfluxQL trong cùng ứng dụng

Ví dụ sau dùng một client, đọc SQL theo map và InfluxQL theo cùng kiểu map. Token và database được nạp từ environment:

```java
import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.query.QueryOptions;
import java.util.Map;
import java.util.stream.Stream;

public final class SensorQueryApplication {
    public static void main(String[] args) throws Exception {
        String host = requiredEnv("INFLUX_URL");
        String database = requiredEnv("INFLUX_DATABASE");
        char[] token = requiredEnv("INFLUX_TOKEN").toCharArray();

        try (InfluxDBClient client =
                 InfluxDBClient.getInstance(host, token, database)) {

            String sql = """
                SELECT time, device_id, temperature_c
                FROM sensor_readings
                WHERE time >= now() - INTERVAL '1 hour'
                ORDER BY time DESC
                LIMIT 100
                """;

            try (Stream<Map<String, Object>> rows =
                     client.queryRows(sql)) {
                rows.forEach(System.out::println);
            }

            String influxql = """
                SELECT MEAN("temperature_c")
                FROM "sensor_readings"
                WHERE time > now() - 1h
                GROUP BY time(5m), "device_id"
                fill(none)
                """;

            QueryOptions influxQlOptions =
                QueryOptions.defaultInfluxQlQueryOptions();

            try (Stream<Map<String, Object>> rows =
                     client.queryRows(influxql, influxQlOptions)) {
                rows.forEach(System.out::println);
            }
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing environment variable: " + name
            );
        }
        return value;
    }
}
```

Đây là ví dụ tích hợp để minh họa lựa chọn query type. Câu SQL dùng trong ứng dụng thực tế cần bảo đảm cú pháp GROUP BY tương thích DataFusion và schema của table; không sao chép một query tổng hợp từ InfluxQL rồi chỉ đổi tên hàm sang SQL.

### 14.1. Chạy thử

1. Tạo database InfluxDB 3 và token có quyền read trên database.
2. Đặt `INFLUX_URL`, `INFLUX_DATABASE` và `INFLUX_TOKEN` trong môi trường chạy.
3. Thêm dependency `influxdb3-java:1.11.0`.
4. Build bằng Maven hoặc Gradle.
5. Chạy với JVM arguments tương ứng JDK/Arrow nếu cần.
6. Xác nhận SQL query chạy với default query type.
7. Xác nhận InfluxQL query chạy khi truyền InfluxQL QueryOptions.
8. Kiểm tra run logs và query output trước khi đưa vào service.

## 15. Bài tập tự kiểm tra có đáp án

**Câu 1.** Java client nào được khuyến nghị để query InfluxDB 3?  
**Đáp án:** `influxdb3-java`; client này bọc Arrow Flight và hỗ trợ SQL/InfluxQL qua query type.

**Câu 2.** Phiên bản `influxdb3-java` 1.11.0 yêu cầu Java tối thiểu bao nhiêu?  
**Đáp án:** Java 17.

**Câu 3.** Query type mặc định của `InfluxDBClient.query()` là gì?  
**Đáp án:** SQL.

**Câu 4.** Làm thế nào chọn InfluxQL trong Java client?  
**Đáp án:** Truyền `QueryOptions.defaultInfluxQlQueryOptions()` hoặc `new QueryOptions(database, QueryType.InfluxQL)`.

**Câu 5.** Có thể gửi InfluxQL vào `FlightSqlClient.execute()` không?  
**Đáp án:** Không. Flight SQL chuẩn chỉ nhận SQL; InfluxQL đi qua query type của InfluxDB/IOx Flight RPC trong wrapper v3.

**Câu 6.** Vì sao cần đóng `Stream` kết quả query?  
**Đáp án:** Stream giữ tài nguyên truy vấn/Flight; đóng đúng lifecycle giúp giải phóng network và Arrow resources.

**Câu 7.** `queryRows()` khác `query()` ở kiểu dữ liệu nào?  
**Đáp án:** `queryRows()` trả map theo tên cột; `query()` trả Object array theo thứ tự SELECT.

**Câu 8.** `queryBatches()` trả về kiểu gì?  
**Đáp án:** Stream của `VectorSchemaRoot`, mỗi root là một Arrow record batch.

**Câu 9.** Timestamp từ query row có thể là nanosecond epoch không?  
**Đáp án:** Có. Phải phân biệt nanosecond với millisecond trước khi chuyển sang Java Instant.

**Câu 10.** Flight SQL qua proxy cần điều kiện mạng nào?  
**Đáp án:** Proxy phải hỗ trợ HTTP/2 và chuyển tiếp gRPC; TLS certificate và hostname phải hợp lệ.

**Câu 11.** Vì sao InfluxQL query cũ có thể lỗi khi chuyển sang InfluxDB 3?  
**Đáp án:** Một số tính năng InfluxQL v1 chưa được hỗ trợ hoặc đang được triển khai lại trên storage engine v3.

**Câu 12.** InfluxDB 3 Core có giới hạn query time range nào theo tài liệu hiện hành?  
**Đáp án:** Khoảng 72 giờ cho cả dữ liệu gần đây và lịch sử; đây là giới hạn riêng của Core.

## 16. Checklist triển khai Java client và Arrow Flight

- [ ] Chọn đúng artifact `com.influxdb:influxdb3-java`, không dùng nhầm client v2 để query v3.
- [ ] Dùng Java 17+ cho client v1.11.0.
- [ ] Giữ Arrow/gRPC dependencies tương thích; không override phiên bản transitive tùy tiện.
- [ ] Lấy host, database và token từ cấu hình/secret manager.
- [ ] Cấp quyền read tối thiểu cho query; không dùng admin token nếu không cần.
- [ ] Dùng SQL mặc định cho query mới; chỉ chọn InfluxQL khi cần compatibility.
- [ ] Dùng `QueryOptions.defaultInfluxQlQueryOptions()` thay cho constant deprecated.
- [ ] Phân biệt Flight RPC InfluxDB với Flight SQL chuẩn; FlightSqlClient chỉ nhận SQL.
- [ ] Đặt time predicate và chọn cột rõ ràng; tránh query không giới hạn hoặc SELECT *.
- [ ] Dùng named parameters cho data values; allowlist identifier động.
- [ ] Chọn queryRows/query/queryPoints/queryBatches theo cách xử lý kết quả.
- [ ] Đóng Stream, FlightStream, client và allocator đúng lifecycle.
- [ ] Chuyển timestamp nanosecond đúng cách khi tạo Instant.
- [ ] Xác minh HTTP/2, gRPC, TLS và database metadata khi dùng Flight trực tiếp.
- [ ] Kiểm tra InfluxQL feature support và giới hạn query của đúng sản phẩm/version.
- [ ] Log server version, query type, database, thời gian chạy và mã lỗi; không log token.
- [ ] Kiểm thử SQL/InfluxQL trên cùng dữ liệu trước khi cutover ứng dụng.

### Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/): dependency, Java client, write/query và phiên bản client.
2. [InfluxDB 3 Core — InfluxDB v2 Java client limitations](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v2/java/): giới hạn `/api/v2/query` và lý do dùng client v3.
3. [InfluxDB 3 Core — Apache Arrow Flight RPC clients](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/): Flight RPC, Flight SQL, SQL/InfluxQL và yêu cầu HTTP/2.
4. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/): SQL/InfluxQL, lựa chọn ngôn ngữ và giới hạn query time range của Core.
5. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/): các tính năng InfluxQL chưa được hỗ trợ.
6. [influxdb3-java release notes](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/release-notes/): mốc Java 17 tối thiểu từ client 1.11.0 và thay đổi API.
7. [InfluxDB 3 Java client API — InfluxDBClient](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBClient.html): getInstance, query, queryRows, queryPoints, queryBatches và close.
8. [InfluxDB 3 Java client API — Query methods](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/InfluxDBClient.html): stream lifecycle, query parameters và timestamp nanosecond.
9. [InfluxDB 3 Java client API — QueryOptions](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/query/QueryOptions.html): query type, database, headers và factory SQL/InfluxQL.
10. [InfluxDB 3 Java client API — QueryType](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/query/QueryType.html): enum SQL và InfluxQL.
11. [InfluxDB 3 Core — Java Flight SQL package](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/java-flightsql/): FlightClient, FlightSqlClient, bearer auth, FlightInfo, Ticket và Arrow stream.
12. [InfluxDB 3 Core — Parameterized SQL queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/parameterized-queries/): named parameters và cách truyền giá trị.
13. [Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/): phạm vi SQL/InfluxQL và sản phẩm InfluxDB 3.
14. [InfluxDB 3 Core — Basic InfluxQL query](https://docs.influxdata.com/influxdb3/core/query-data/influxql/basic-query/): ánh xạ data model v1 sang v3 và cú pháp InfluxQL.

**Ghi nhớ:** `influxdb3-java` là lựa chọn cho Java application mới. SQL là mặc định; InfluxQL cần `QueryOptions` chỉ định rõ query type. Arrow Flight truyền kết quả dạng record batches; Flight SQL chuẩn chỉ nhận SQL, còn InfluxQL dùng IOx-specific Flight RPC qua wrapper v3. Giữ time range hữu hạn, dùng parameterized query, đóng stream và kiểm tra feature/version trước khi chuyển truy vấn v1 sang v3.
