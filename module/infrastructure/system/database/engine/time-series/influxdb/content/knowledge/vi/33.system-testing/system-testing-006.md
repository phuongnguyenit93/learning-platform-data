# Dùng Testcontainers hoặc container chuyên biệt theo mức hỗ trợ

> **Chương: Kiểm thử hệ thống.** Bài học thuộc module DATABASE_ENGINE_TIME_SERIES_INFLUXDB, tập trung vào cách tổ chức và truy vấn dữ liệu chuỗi thời gian trong InfluxDB cho metrics, cảm biến và sự kiện. Bài này hướng dẫn dựng InfluxDB thật trong container dùng riêng cho kiểm thử, kết nối ứng dụng qua địa chỉ/port động, xác minh write-query-auth theo từng thế hệ và lựa chọn đúng loại container theo mức hỗ trợ của Testcontainers. Phạm vi chính là Testcontainers for Java, Docker image chính thức của InfluxData và cách mở rộng thành stack có Telegraf hoặc nhiều dịch vụ.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt unit test, integration test và system test khi ứng dụng phụ thuộc InfluxDB.
2. Giải thích lợi ích và giới hạn của container tạm thời trong kiểm thử.
3. Chọn `InfluxDBContainer` chuyên biệt hoặc `GenericContainer` theo phiên bản InfluxDB.
4. Nhận biết phạm vi hỗ trợ của module InfluxDB trong Testcontainers for Java.
5. Cấu hình dependency Testcontainers và InfluxDB client độc lập.
6. Dùng image tag cố định và port mapping động để tránh phụ thuộc môi trường máy chạy.
7. Chờ InfluxDB sẵn sàng bằng health endpoint phù hợp từng thế hệ.
8. Kiểm thử write/read, query language, timestamp, authentication và lỗi dữ liệu.
9. Tích hợp Telegraf hoặc ứng dụng thật vào cùng Docker network.
10. Chọn Docker Compose hoặc môi trường Kubernetes khi cần kiểm thử nhiều container hay cluster.
11. Giữ dữ liệu kiểm thử cô lập, có thể lặp lại và dễ chẩn đoán khi CI thất bại.
12. Phân biệt kiểm thử chức năng với benchmark hiệu năng và kiểm thử HA production.

## 2. Vì sao cần InfluxDB thật trong kiểm thử?

Một repository truy cập InfluxDB có thể vượt qua unit test khi dùng mock, nhưng vẫn thất bại khi kết nối server thật. Mock thường không mô phỏng đầy đủ:

- Khác biệt API và authentication giữa InfluxDB 1.x, 2.x và 3.x.
- Cách server parse line protocol, escape tag/field và xử lý timestamp precision.
- Quy tắc kiểu dữ liệu của field, duplicate point và ghi dữ liệu theo batch.
- Cú pháp, kết quả và giới hạn của InfluxQL, Flux hoặc SQL.
- Cấu hình database/retention policy ở v1, organization/bucket ở v2 và database ở v3.
- Quyền đọc/ghi, token sai, database không tồn tại hoặc lỗi request.
- Hành vi khởi động, health endpoint và cấu hình thực tế của Docker image.

Container InfluxDB giúp bài kiểm thử chạy với một server thực, có phiên bản và cấu hình xác định. Mỗi lần chạy có thể tạo một môi trường mới, nạp dữ liệu fixture, thực thi luồng của ứng dụng rồi loại bỏ môi trường đó.

### 2.1. Phân biệt ba lớp kiểm thử

| Lớp | Thành phần được kiểm tra | Có cần InfluxDB thật? |
|---|---|---|
| Unit test | Chuyển đổi domain object, validation, mapping line protocol, tính toán | Thường không; mock interface ở ranh giới |
| Integration test | Repository/client, write, query, auth và schema trên server thật | Có; một container InfluxDB là đủ |
| System test | Ứng dụng, cấu hình, Telegraf, HTTP/API và các dịch vụ phụ thuộc cùng hoạt động | Có; một hoặc nhiều container, đôi khi cần Compose/Kubernetes |

Không biến mọi unit test thành test khởi động Docker. Container startup và pull image có chi phí; chỉ dùng khi cần xác minh tương tác thật với server hoặc các thành phần hệ thống.

### 2.2. Testcontainers làm gì?

Testcontainers là thư viện kiểm thử điều khiển Docker-compatible container runtime từ code test. Với Java, thư viện cung cấp:

- Container chuyên biệt cho một số sản phẩm phổ biến.
- `GenericContainer` để chạy image bất kỳ có thể đóng gói thành container.
- Dynamic port mapping để tránh cố định cổng trên host.
- Wait strategy để xác định khi nào service sẵn sàng.
- Docker network, volume, copy file và đọc log.
- Tích hợp vòng đời container với JUnit Jupiter.

Testcontainers không thay thế InfluxDB client. Container module cung cấp server để kiểm thử; client library vẫn phải được thêm vào dependency riêng. Xem tài liệu [Testcontainers for Java](https://java.testcontainers.org/).

## 3. Chọn container theo thế hệ InfluxDB

Đây là quyết định quan trọng nhất của bài. Không phải mọi thế hệ InfluxDB đều có container class chuyên biệt trong Testcontainers Java.

| Phiên bản đích | Cách dựng container | Cổng mặc định | Kiểu kiểm tra phù hợp |
|---|---|---:|---|
| InfluxDB OSS 1.x | `InfluxDBContainer` chuyên biệt hoặc image chính thức qua `GenericContainer` | 8086 | Database, retention policy, InfluxQL, HTTP v1 |
| InfluxDB OSS 2.x | `InfluxDBContainer` chuyên biệt | 8086 | Organization, bucket, token, Flux, InfluxQL compatibility |
| InfluxDB 3 Core | `GenericContainer` với image `influxdb:3-core` hoặc tag cố định | 8181 | Database, token, SQL, InfluxQL, v1/v2-compatible API |
| InfluxDB 3 Enterprise | Container image/edition Enterprise theo license và cấu hình của tổ chức; thường dùng `GenericContainer` hoặc Compose | 8181 | Tính năng Enterprise, read replica và hành vi node |
| InfluxDB Clustered | Môi trường Kubernetes/cluster theo cấu hình sản phẩm | 8181 | Topology, routing, object store, node failure và HA |

### 3.1. Testcontainers InfluxDB module hỗ trợ đến đâu?

Tài liệu Testcontainers for Java hiện công bố module InfluxDB với ví dụ cho:

- InfluxDB 1.x: tạo container bằng `InfluxDBContainer`, cấu hình database, username và password.
- InfluxDB 2.x: tạo container bằng `InfluxDBContainer`, cấu hình username, password, organization, bucket và admin token.

Trang module hiện hướng dẫn dependency `org.testcontainers:testcontainers-influxdb:2.0.5`. API container chuyên biệt không được tài liệu module liệt kê cho InfluxDB 3. Với InfluxDB 3 Core, dùng `GenericContainer` và cấu hình server/API bằng command, file token và image tag phù hợp. Không gọi container class của v1/v2 rồi giả định nó tự cấu hình database, token hoặc startup flags của v3.

Testcontainers 2.x chuyển các module class sang package theo tên module. Với module InfluxDB, import class theo package `org.testcontainers.influxdb.InfluxDBContainer`. Nếu dự án đang dùng Testcontainers 1.x, kiểm tra package và dependency theo đúng major version trước khi chuyển code.

### 3.2. Image tag phải khớp server thực tế

Không dùng `latest` trong system test. Một tag trôi nổi có thể làm test thay đổi hành vi dù source code không đổi.

Các ví dụ tag cụ thể theo tài liệu InfluxData:

- InfluxDB 1.x: `influxdb:1.13.2`.
- InfluxDB 2.x: chọn patch version mà ứng dụng đang hỗ trợ, ví dụ `influxdb:2.10.1`.
- InfluxDB 3 Core: tag patch cụ thể, ví dụ `influxdb:3.12.3-core`.

Tài liệu InfluxData cho biết tag `influxdb:3-core` luôn trỏ đến release 3.x mới nhất. Dùng tag version cụ thể để kết quả kiểm thử có thể tái lập. Kiểm tra lại tag trong Docker Hub và release notes tại thời điểm cập nhật test matrix.

### 3.3. Chọn đúng product, không chỉ đúng cổng

InfluxDB 1.x/2.x thường nghe ở cổng 8086; InfluxDB 3 Core/Enterprise thường nghe ở cổng 8181. Cổng không phải bằng chứng duy nhất về product. Trong test matrix, ghi lại image, tag, edition và output version/HTTP header. Tránh dùng image InfluxDB 3 để kết luận ứng dụng tương thích với Flux trên InfluxDB 2.x.

## 4. Cấu hình dependency trong dự án Java

Ví dụ Maven cho Testcontainers 2.0.5 và JUnit Jupiter:

```xml
<dependencies>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-influxdb</artifactId>
        <version>2.0.5</version>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>2.0.5</version>
        <scope>test</scope>
    </dependency>

    <!-- Java client cho InfluxDB 2.x -->
    <dependency>
        <groupId>com.influxdb</groupId>
        <artifactId>influxdb-client-java</artifactId>
        <version>${influxdb.client.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Thuộc tính `influxdb.client.version` phải được khai báo bằng phiên bản client mà ứng dụng đang dùng hoặc phiên bản tương thích với server đích. Nếu kiểm thử InfluxDB 1.x, thêm Java client v1 riêng:

```xml
<dependency>
    <groupId>org.influxdb</groupId>
    <artifactId>influxdb-java</artifactId>
        <version>${influxdb.v1.client.version}</version>
    <scope>test</scope>
</dependency>
```

Lưu ý:

- Testcontainers module không tự thêm InfluxDB Java client vào dự án.
- Client v1 `org.influxdb:influxdb-java` và client v2 `com.influxdb:influxdb-client-java` có API khác nhau.
- Không dùng client v2 để giả định mọi hành vi v1 giống nhau; nếu ứng dụng có client v1, hãy kiểm thử đúng client đó.
- Dùng cùng phiên bản Testcontainers cho module InfluxDB và JUnit Jupiter để tránh lệch dependency.
- Nếu dự án đã quản lý phiên bản bằng BOM của Testcontainers, khai báo BOM một lần và bỏ version lặp ở từng dependency.

## 5. Vòng đời container và địa chỉ kết nối

### 5.1. Dùng container tạm thời theo vòng đời test

Với JUnit Jupiter:

- `@Testcontainers` bật tích hợp vòng đời.
- `@Container` đánh dấu container do extension quản lý.
- Container static được khởi động một lần cho test class.
- Container instance được khởi động theo từng test method.

Ví dụ:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.influxdb.InfluxDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class InfluxRepositoryIT {

    @Container
    static final InfluxDBContainer<?> influx =
        new InfluxDBContainer<>(
            DockerImageName.parse("influxdb:2.10.1")
        );

    @Test
    void applicationCanConnect() {
        // Sử dụng influx.getUrl() và thông tin xác thực của container.
    }
}
```

Trong ví dụ thực tế, cấu hình container bằng organization, bucket, username/password hoặc token phù hợp. Test class phải dùng đúng giá trị do container trả về thay vì tự đặt địa chỉ server.

### 5.2. Không hard-code localhost và port

Testcontainers thường ánh xạ cổng container sang một cổng khả dụng trên host. Vì vậy:

- Với module chuyên biệt, lấy URL bằng `getUrl()`.
- Với `GenericContainer`, lấy host bằng `getHost()` và cổng bằng `getMappedPort(8181)` hoặc cổng tương ứng.
- Không giả định server luôn ở `localhost:8086` hoặc `localhost:8181`.
- Nếu ứng dụng chạy trong cùng Docker network với InfluxDB, ứng dụng nên kết nối qua network alias và cổng nội bộ của container, không dùng host-mapped port.

Cách này giúp test chạy đồng thời trên máy developer, CI agent và môi trường Docker khác nhau.

### 5.3. Tách dữ liệu giữa các test

Nếu một container static được dùng cho nhiều test method, các method chia sẻ database/bucket và dữ liệu. Có ba cách:

1. Tạo database/bucket riêng cho từng test.
2. Dùng measurement/table có tên duy nhất và khoảng thời gian cố định.
3. Xóa dữ liệu test sau khi hoàn tất nếu API và quyền cho phép.

Với test cần kiểm tra retention hoặc dữ liệu tồn tại sau restart, dùng volume riêng cho test đó và xóa volume sau khi test kết thúc. Không mount data directory dùng chung giữa nhiều test chạy song song.

## 6. Kiểm thử InfluxDB 1.x bằng container chuyên biệt

InfluxDB 1.x dùng database, retention policy và InfluxQL. HTTP API thường chạy trên cổng 8086; endpoint `/ping` trả 204 khi server hoạt động nếu không bật verbose.

### 6.1. Tạo container

```java
import org.testcontainers.influxdb.InfluxDBContainer;
import org.testcontainers.utility.DockerImageName;

static final InfluxDBContainer<?> influx =
    new InfluxDBContainer<>(
        DockerImageName.parse("influxdb:1.13.2")
    )
    .withDatabase("itdb")
    .withUsername("it-user")
    .withPassword("it-password");
```

Module Testcontainers InfluxDB cho phép cấu hình database, username và password. Khi test authentication, phải cấu hình rõ credentials và xác nhận server đã bật auth; không để test vô tình chạy với chế độ auth tắt.

### 6.2. Kết nối bằng Java client v1

```java
import org.influxdb.InfluxDB;
import org.influxdb.InfluxDBFactory;
import org.influxdb.dto.Point;
import org.influxdb.dto.Query;
import org.influxdb.dto.QueryResult;

import java.util.concurrent.TimeUnit;
import static org.junit.jupiter.api.Assertions.assertFalse;

@Test
void writesAndQueriesInfluxDbV1() {
    InfluxDB client = InfluxDBFactory.connect(
        influx.getUrl(),
        influx.getUsername(),
        influx.getPassword()
    );

    try {
        client.setDatabase(influx.getDatabase());

        Point point = Point.measurement("temperature")
            .addTag("site", "lab")
            .addField("celsius", 22.5)
            .time(1_700_000_000L, TimeUnit.SECONDS)
            .build();

        client.write(point);

        QueryResult result = client.query(
            new Query("SELECT celsius FROM temperature", influx.getDatabase())
        );

        assertFalse(result.hasError());
        assertFalse(result.getResults().isEmpty());
    } finally {
        client.close();
    }
}
```

Đây là kiểm thử một luồng write-query cơ bản. Trong bài test của ứng dụng, thay phần tạo `Point` và `Query` trực tiếp bằng service/repository thực tế để kiểm tra cả cấu hình lẫn mapping của ứng dụng.

### 6.3. Những điểm nên xác minh ở v1

- Database và retention policy có được tạo đúng không?
- User chỉ có quyền cần thiết có ghi/đọc đúng database không?
- InfluxQL query trả đúng series, tag và field không?
- Timestamp precision của client có khớp với precision gửi lên không?
- Khi ghi cùng measurement/tag set/timestamp, kết quả có đúng semantics của point không?
- Request có credentials sai phải bị từ chối khi auth được bật không?
- `GET /ping` trả trạng thái dự kiến; nếu dùng verbose, kiểm tra status code theo cấu hình.

Image InfluxDB v1 hỗ trợ init script `.sh` và `.iql` đặt trong `/docker-entrypoint-initdb.d`. Script chỉ chạy khi data directory còn trống và chạy theo thứ tự tên file. Đây là cách hữu ích để tạo database, user và retention policy cho một container v1 độc lập. Không kỳ vọng script chạy lại khi dùng volume đã có dữ liệu.

## 7. Kiểm thử InfluxDB 2.x bằng container chuyên biệt

InfluxDB 2.x dùng organization, bucket và token; HTTP API thường chạy ở cổng 8086. Query phổ biến là Flux; InfluxQL có thể được dùng qua compatibility API khi cấu hình DBRP mapping phù hợp.

### 7.1. Tạo container với cấu hình xác định

```java
import org.testcontainers.influxdb.InfluxDBContainer;
import org.testcontainers.utility.DockerImageName;

static final String ORG = "it-org";
static final String BUCKET = "it-bucket";

static final InfluxDBContainer<?> influx =
    new InfluxDBContainer<>(
        DockerImageName.parse("influxdb:2.10.1")
    )
    .withUsername("test-user")
    .withPassword("test-password")
    .withOrganization(ORG)
    .withBucket(BUCKET);
```

Module InfluxDB của Testcontainers thiết lập các giá trị mặc định cho user, password, organization, bucket và retention; có thể ghi đè để test khớp cấu hình ứng dụng. Nếu ứng dụng yêu cầu admin token, cấu hình token tường minh bằng `withAdminToken(...)` và giữ token chỉ trong phạm vi test.

### 7.2. Kết nối bằng InfluxDB Java client v2

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.InfluxDBClientOptions;
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;
import com.influxdb.query.FluxTable;

import java.time.Instant;
import java.util.List;
import static org.junit.jupiter.api.Assertions.assertFalse;

@Test
void writesAndQueriesInfluxDbV2() {
    InfluxDBClientOptions options = InfluxDBClientOptions.builder()
        .url(influx.getUrl())
        .authenticate(
            influx.getUsername(),
            influx.getPassword().toCharArray()
        )
        .org(influx.getOrganization())
        .bucket(influx.getBucket())
        .build();

    try (InfluxDBClient client = InfluxDBClientFactory.create(options)) {
        Point point = Point.measurement("temperature")
            .addTag("site", "lab")
            .addField("celsius", 22.5)
            .time(Instant.now(), WritePrecision.NS);

        client.getWriteApiBlocking().writePoint(point);

        String flux = "from(bucket: \"" + BUCKET + "\") "
            + "|> range(start: -1h) "
            + "|> filter(fn: (r) => r._measurement == \"temperature\")";

        List<FluxTable> tables = client.getQueryApi().query(flux);
        assertFalse(tables.isEmpty());
    }
}
```

Ví dụ sử dụng blocking write để test có thứ tự xác định: write hoàn tất trước khi query. Nếu ứng dụng dùng asynchronous `WriteApi`, test cần đóng/flush writer đúng cách trước khi query; nếu không, test có thể query trước khi batch được gửi.

### 7.3. Những điểm nên xác minh ở v2

- Setup mode đã tạo đúng user, organization, bucket và operator token.
- Client gửi đúng header `Authorization: Token`.
- Write vào bucket được phép thành công.
- Flux query lọc đúng measurement, field, tag và time range.
- Token chỉ có quyền read không thể ghi; token chỉ có quyền write không thể query dữ liệu.
- Bucket retention và task được cấu hình đúng nếu là một phần của ứng dụng.
- `GET /health` trả 200 khi instance khỏe; response body có thể bị rút gọn theo quyền.

Docker Compose image v2 hỗ trợ init qua biến `DOCKER_INFLUXDB_INIT_MODE=setup` và có thể lấy username/password/token từ Docker secrets. Cách này phù hợp khi test cần tái hiện gần cấu hình triển khai thay vì chỉ dùng default trong container module.

## 8. Kiểm thử InfluxDB 3 Core bằng GenericContainer

Tài liệu Testcontainers Java hiện liệt kê module InfluxDB cho v1.x và v2.x, không có `InfluxDBContainer` chuyên biệt cho InfluxDB 3. Với Core, dùng `GenericContainer`, image chính thức và startup options của `influxdb3 serve`.

### 8.1. Chọn image và object store

Dùng image tag có version cố định, ví dụ:

```text
influxdb:3.12.3-core
```

Trong test chức năng không cần kiểm tra persistence, có thể dùng object store `memory` để dữ liệu chỉ tồn tại trong vòng đời container. Nếu test cần xác minh restart/persistence, dùng `file` với volume riêng và node ID ổn định. Không dùng object store memory để kết luận dữ liệu đã được lưu bền vững.

### 8.2. Tạo offline admin token

InfluxDB 3 Core bật token authorization mặc định. Với test tự động, cách an toàn là tạo offline admin token file trước khi server khởi động rồi mount file đó vào container.

Ví dụ tạo file token test bằng chính image đích:

```bash
docker run --rm \
  --volume "$PWD/target:/out" \
  --entrypoint influxdb3 \
  influxdb:3.12.3-core \
  create token \
  --admin \
  --name integration-test \
  --expiry 1d \
  --offline \
  --output-file /out/influxdb3-admin-token.json
```

File JSON được tạo chứa token, tên và thời hạn. Đọc token từ file này để dùng trong HTTP Authorization header; mount chính file vào container ở đường dẫn cố định. Token chỉ dành cho môi trường test, có thời hạn ngắn và không được commit như credential production.

Không mở cổng server cho mạng ngoài trong khoảng thời gian chưa có admin token. Khi chưa tồn tại admin token đầu tiên, endpoint tạo admin token có thể nhận request chưa xác thực; trong môi trường tự động nên dùng offline token file ngay từ startup.

### 8.3. Khởi chạy GenericContainer

```java
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.utility.MountableFile;

import java.time.Duration;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

// Đặt field này trong class có @Testcontainers.
@Container
static final GenericContainer<?> influx3 =
    new GenericContainer<>(
        DockerImageName.parse("influxdb:3.12.3-core")
    )
    .withExposedPorts(8181)
    .withCopyFileToContainer(
        MountableFile.forHostPath("target/influxdb3-admin-token.json"),
        "/run/secrets/admin-token.json"
    )
    .withCommand(
        "influxdb3", "serve",
        "--node-id=it-node",
        "--object-store=memory",
        "--admin-token-file=/run/secrets/admin-token.json"
    )
    .waitingFor(
        Wait.forListeningPort()
            .withStartupTimeout(Duration.ofSeconds(90))
    );
```

Container dùng port 8181. Test lấy địa chỉ sau khi container start:

```java
String baseUrl = "http://" + influx3.getHost()
    + ":" + influx3.getMappedPort(8181);
```

Không dùng `localhost:8181` cố định. `getHost()` và `getMappedPort(8181)` phản ánh host/port thực tế do Testcontainers cấp.

### 8.4. Chờ health có xác thực

Wait strategy trên chỉ chờ TCP port lắng nghe. Nó không chứng minh API đã sẵn sàng và không xác minh token.

Sau khi container start, gửi GET `/health` với header `Authorization: Bearer <token>` và chờ HTTP 200 trước khi chạy test. Dùng retry có timeout hữu hạn; khi hết thời gian, in container logs để chẩn đoán. InfluxDB 3 Core yêu cầu auth cho health endpoint theo cấu hình mặc định.

### 8.5. Kiểm tra write và SQL query qua HTTP API v3

Ví dụ luồng kiểm thử:

```java
// httpClient, adminToken và baseUrl được khởi tạo trong @BeforeAll.
String auth = "Bearer " + adminToken;

HttpRequest createDb = HttpRequest.newBuilder()
    .uri(URI.create(baseUrl + "/api/v3/configure/database"))
    .header("Authorization", auth)
    .header("Content-Type", "application/json")
    .POST(HttpRequest.BodyPublishers.ofString("{\"db\":\"itdb\"}"))
    .build();

HttpResponse<String> createResponse = httpClient.send(
    createDb, HttpResponse.BodyHandlers.ofString()
);
assertTrue(createResponse.statusCode() >= 200
    && createResponse.statusCode() < 300);

String lineProtocol =
    "temperature,site=lab celsius=22.5 1767225600000000000";

HttpRequest write = HttpRequest.newBuilder()
    .uri(URI.create(
        baseUrl + "/api/v3/write_lp?db=itdb&precision=nanosecond"
    ))
    .header("Authorization", auth)
    .header("Content-Type", "text/plain; charset=utf-8")
    .POST(HttpRequest.BodyPublishers.ofString(lineProtocol))
    .build();

HttpResponse<String> writeResponse = httpClient.send(
    write, HttpResponse.BodyHandlers.ofString()
);
assertEquals(204, writeResponse.statusCode());

String sql = "SELECT celsius FROM temperature WHERE site = 'lab'";
String encodedSql = URLEncoder.encode(sql, StandardCharsets.UTF_8);

HttpRequest query = HttpRequest.newBuilder()
    .uri(URI.create(
        baseUrl + "/api/v3/query_sql?db=itdb&q=" + encodedSql
    ))
    .header("Authorization", auth)
    .header("Accept", "application/json")
    .GET()
    .build();

HttpResponse<String> queryResponse = httpClient.send(
    query, HttpResponse.BodyHandlers.ofString()
);
assertEquals(200, queryResponse.statusCode());
assertTrue(queryResponse.body().contains("22.5"));
```

Đoạn mã minh họa các bước và cần đặt trong test method có xử lý exception/timeout phù hợp. Nếu dùng timestamp cố định, đảm bảo precision query/write khớp nhau. API v3 hỗ trợ `/api/v3/write_lp` cho line protocol mới và `/api/v3/query_sql` cho SQL. Nếu ứng dụng cũ dùng API v1/v2 compatibility, test đúng endpoint tương ứng thay vì chỉ test endpoint v3.
## 9. Dùng Docker Compose khi cần kiểm thử nhiều container

Một container InfluxDB đủ cho repository integration test. Khi cần kiểm tra cả ứng dụng, Telegraf, network alias và thứ tự khởi động, dùng Compose hoặc nhiều GenericContainer trên cùng Docker network.

### 9.1. Ví dụ stack có InfluxDB và Telegraf

Ví dụ rút gọn cho InfluxDB OSS 2.x:

```yaml
services:
  influxdb:
    image: influxdb:2.10.1
    ports:
      - "8086"
    environment:
      DOCKER_INFLUXDB_INIT_MODE: setup
      DOCKER_INFLUXDB_INIT_USERNAME: test-user
      DOCKER_INFLUXDB_INIT_PASSWORD: test-password
      DOCKER_INFLUXDB_INIT_ORG: it-org
      DOCKER_INFLUXDB_INIT_BUCKET: it-bucket
      DOCKER_INFLUXDB_INIT_ADMIN_TOKEN: test-only-token
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8086/health"]
      interval: 2s
      timeout: 2s
      retries: 30

  telegraf:
    image: telegraf:1.36
    depends_on:
      influxdb:
        condition: service_healthy
    volumes:
      - ./telegraf-test.conf:/etc/telegraf/telegraf.conf:ro
```

Đây là cấu hình minh họa cho test; phải pin phiên bản Telegraf đúng với plugin đang kiểm thử và không tái sử dụng token test trong môi trường khác. Healthcheck phải phù hợp image và quyền thực tế; nếu image không có `curl`, dùng lệnh kiểm tra khác hoặc custom healthcheck image.

Cấu hình Telegraf cần trỏ đến hostname service `influxdb` trong Compose network, không trỏ đến `localhost` bên trong container Telegraf. Sau khi Telegraf chạy, test truy vấn bucket để xác minh metric được thu thập và ghi thành công.

### 9.2. Testcontainers ComposeContainer

Testcontainers có Compose module để quản lý nhiều service theo file Compose. Khi dùng Compose:

- Expose service cần test và lấy endpoint động từ Compose container.
- Chờ health/readiness của service phụ thuộc, không chỉ chờ tiến trình container chạy.
- Đảm bảo ứng dụng và Telegraf dùng cùng network alias.
- Đọc logs của từng service khi test thất bại.
- Giữ fixture config nằm trong test resources.
- Dọn toàn bộ stack sau test để tránh service cũ ảnh hưởng lần chạy tiếp theo.

Nếu chỉ cần một InfluxDB instance, `InfluxDBContainer` hoặc `GenericContainer` thường đơn giản hơn Compose.

### 9.3. Khi nào cần Kubernetes?

Dùng môi trường Kubernetes kiểm thử khi mục tiêu bao gồm:

- InfluxDB Clustered hoặc Enterprise multi-node.
- StatefulSet, service discovery và rolling update.
- Object store bên ngoài như S3-compatible service.
- Network policy, ingress, TLS hoặc secret mount.
- Failover và node replacement.

Một container InfluxDB đơn lẻ không kiểm thử được cluster behavior. Không chạy nhiều InfluxDB 3 Core độc lập rồi gọi đó là test HA; Core là single-node. Cluster test phải dùng đúng edition, topology và object-store semantics mà hệ thống dự định triển khai.

## 10. Readiness: container running chưa có nghĩa database sẵn sàng

Testcontainers phân biệt startup strategy và wait strategy. Startup strategy kiểm tra container có vào trạng thái running hay không. Wait strategy kiểm tra service đã có thể phục vụ request theo điều kiện cụ thể.

Theo mặc định, Testcontainers thường chờ cổng mapped đầu tiên lắng nghe, với timeout mặc định 60 giây. Có thể tăng timeout hoặc dùng HTTP, Docker healthcheck, log message hay custom wait strategy.

### 10.1. Health endpoint theo phiên bản

| Phiên bản | Endpoint | Kết quả thường gặp | Lưu ý |
|---|---|---|---|
| InfluxDB 1.x | `GET /ping` | 204 No Content | `verbose=true` trả 200 |
| InfluxDB 1.x | `GET /health` | 200 hoặc 503 | Kiểm tra trạng thái health, không chỉ process |
| InfluxDB 2.x | `GET /health` | 200 | Response có thể rút gọn theo quyền |
| InfluxDB 3 Core/Enterprise | `GET /health` | 200 | Auth bật mặc định; gửi Bearer token |
| InfluxDB 3 Cloud | `GET /ping` | 200 | Không suy rộng endpoint Core sang Cloud |

Với v1, wait HTTP cần chấp nhận status 204 nếu gọi `/ping` mặc định. Nếu Testcontainers wait chỉ chấp nhận 200, dùng `/ping?verbose=true` hoặc custom status matcher. Với v3, readiness request phải gửi token hợp lệ.

### 10.2. Chờ readiness theo nhiều lớp

Một quy trình ổn định:

1. Container ở trạng thái running.
2. Cổng database lắng nghe.
3. Health endpoint trả status thành công.
4. Authentication hoạt động.
5. Database/bucket đã được tạo.
6. Một write mẫu thành công.
7. Một query mẫu đọc được point vừa ghi.

Không dùng `Thread.sleep(5000)` như điều kiện sẵn sàng. Sleep cố định có thể chậm trên máy nhanh và vẫn không đủ trên CI chậm. Dùng polling có deadline, backoff ngắn và thông báo lỗi cụ thể.

## 11. Bộ test chức năng nên có

### 11.1. Khởi tạo và cấu hình

- Server khởi động bằng đúng image/version.
- Cấu hình database/bucket/organization có hiệu lực.
- Port và base URL được truyền đúng vào ứng dụng.
- Volume và quyền truy cập đúng nếu test persistence.
- Cấu hình TLS hoặc HTTP được áp dụng theo profile test.

### 11.2. Ghi line protocol

Kiểm tra:

- Measurement/table và tag set đúng.
- Field type đúng, không bị chuyển string/float ngoài ý muốn.
- Escape dấu cách, dấu phẩy và dấu bằng trong tag/field.
- Timestamp và precision đúng.
- Batch nhiều line được ghi đúng.
- Dữ liệu out-of-order được xử lý theo yêu cầu.
- Duplicate point có kết quả merge/overwrite đúng semantics của InfluxDB.
- Field type conflict bị phát hiện và được ứng dụng xử lý đúng.

### 11.3. Query và kết quả

- Query lọc theo time range.
- Query lọc theo tag và field.
- Aggregate/window/group-by trả đúng kết quả.
- Query không có dữ liệu trả empty result đúng định dạng.
- Query dùng cú pháp đúng phiên bản: InfluxQL, Flux hoặc SQL.
- Query có timeout được xử lý rõ.
- Pagination/limit/sort không làm mất dữ liệu nếu ứng dụng dùng các khả năng đó.

### 11.4. Authentication và authorization

| Tình huống | Kết quả mong đợi |
|---|---|
| Token hợp lệ, đủ quyền | Write/query thành công |
| Token sai | HTTP 401 hoặc lỗi xác thực tương ứng |
| Token thiếu quyền write | Write bị từ chối |
| Token thiếu quyền read | Query bị từ chối |
| Database/bucket không tồn tại | Lỗi đúng loại; không giả định mọi API tự tạo resource |
| Token hết hạn/thu hồi | Request tiếp theo bị từ chối |

Không dùng admin token để test mọi luồng. Tạo token read-only và write-only nếu ứng dụng cần phân quyền. Đặt token test trong secret/env của CI; không in token ra log khi assertion thất bại.

### 11.5. Retention, restart và persistence

Phân biệt hai loại test:

- **Ephemeral test:** dùng object store memory hoặc container không volume; xác minh API và query trong vòng đời container.
- **Persistence test:** dùng file/object store bền vững và volume riêng; ghi point, dừng/restart container với cùng data path và node identity, sau đó query lại.

Không kết luận persistence từ test chạy với object store memory. Với InfluxDB 3 Core, nếu dùng file object store, giữ node ID khi restart cùng data directory; không mount cùng data directory cho nhiều tiến trình.

## 12. Test tính tương thích theo version matrix

Một dự án có thể hỗ trợ nhiều thế hệ InfluxDB hoặc đang migration. Tạo CI matrix theo các phiên bản mà sản phẩm cam kết hỗ trợ.

| Job | Image | Client/query cần kiểm tra |
|---|---|---|
| v1 compatibility | InfluxDB 1.13.2 | Java client v1, InfluxQL, `/write`, `/query` |
| v2 current | InfluxDB 2.10.1 | Java client v2, Flux, `/api/v2/write`, `/health` |
| v3 Core | InfluxDB 3.12.3 Core | Native v3 write/query SQL, token auth |
| v3 compatibility | InfluxDB 3.12.3 Core | `/write` hoặc `/api/v2/write` nếu ứng dụng dùng client cũ |

Không chạy tất cả phiên bản trong một test method bằng cách thay tag image ngẫu nhiên. Mỗi job nên có version cố định, log riêng và report rõ image tag. Khi nâng version trong CI, chạy matrix trên patch cũ và mới để phát hiện breaking behavior.

### 12.1. Test migration và compatibility API

Nếu chuyển workload từ v1/v2 sang v3:

- Test client v1 với endpoint `/write` nếu ứng dụng vẫn dùng.
- Test client v2 với endpoint `/api/v2/write` nếu ứng dụng vẫn dùng.
- Test native v3 với `/api/v3/write_lp`.
- Chuyển Flux query sang SQL hoặc InfluxQL; không giả định Flux chạy trên v3.
- Kiểm tra mapping database/bucket sang database v3.
- Kiểm tra timestamp precision vì các API compatibility và v3 có quy tắc khác nhau.

Một compatibility endpoint hoạt động không chứng minh toàn bộ tính năng của client cũ đã được hỗ trợ.

## 13. Tích hợp ứng dụng thật vào Docker network

Integration test ở tầng repository có thể chạy ứng dụng bên ngoài Docker và kết nối tới host-mapped port. System test có thể chạy cả ứng dụng trong container để kiểm tra DNS/network/config thực tế.

Khi các container cùng một network:

- InfluxDB nhận network alias như `influxdb`.
- Ứng dụng kết nối `http://influxdb:8086` với v1/v2 hoặc `http://influxdb:8181` với v3.
- Không dùng host-mapped port từ container này sang container khác nếu cả hai cùng network.
- Cấu hình health dependency để app chỉ khởi động sau khi InfluxDB ready.
- Truyền token qua secret mount hoặc environment variable được bảo vệ.

Nếu ứng dụng chạy trực tiếp trên host, dùng host và mapped port từ Testcontainers. Hai kiểu kết nối này không thể thay thế tùy tiện cho nhau.

## 14. Dữ liệu fixture và tính lặp lại

Một test tốt phải xác định trước dữ liệu đầu vào và kết quả mong đợi.

Ví dụ fixture:

```text
temperature,site=lab,device=sensor-01 celsius=22.5,humidity=61.2 1767225600000000000
temperature,site=lab,device=sensor-02 celsius=23.0,humidity=59.8 1767225601000000000
temperature,site=plant,device=sensor-03 celsius=28.1,humidity=52.0 1767225602000000000
```

Dùng timestamp cố định giúp query assertion ổn định hơn so với dùng `now()` trong mọi test. Khi cần kiểm tra thời gian tương đối, inject `Clock` vào ứng dụng để điều khiển thời điểm ghi.

Các nguyên tắc:

- Mỗi test biết rõ database/bucket/measurement/table của mình.
- Không phụ thuộc dữ liệu do test chạy trước tạo ra.
- Không query `last 5m` nếu CI có thể chạy chậm hơn dự kiến; chọn time range có kiểm soát.
- Ghi cùng point nhiều lần để kiểm tra idempotency theo semantics thực tế.
- Assert cả số dòng và giá trị, không chỉ assert HTTP status 2xx.
- Dọn dữ liệu hoặc container sau test; không dùng chung volume giữa build.

## 15. Tích hợp vào CI

### 15.1. Điều kiện chạy

Máy chạy test cần có:

- JDK tương thích với dự án.
- Docker Engine hoặc Docker-compatible runtime được Testcontainers hỗ trợ.
- Quyền truy cập Docker socket/daemon.
- Khả năng pull image hoặc registry mirror/cache.
- Đủ CPU, RAM và disk để chạy database container.

Testcontainers tự điều khiển container; không cần cài InfluxDB server trực tiếp trên CI runner. Tuy nhiên, CI phải cung cấp container runtime thực sự.

### 15.2. Tối ưu thời gian pipeline

- Dùng static container theo test class khi dữ liệu có thể cô lập.
- Cache Docker image theo tag đã pin.
- Chạy unit test trước để thất bại nhanh.
- Chạy integration/system test ở stage riêng.
- Chia test matrix theo version để lỗi có thể định vị.
- Giới hạn parallelism để tránh các container cạnh tranh disk/CPU.
- Đặt startup timeout dựa trên số liệu CI, không đặt quá thấp.
- Chỉ bật reusable container khi nhóm hiểu rõ rủi ro state leakage; mặc định ưu tiên container sạch.

### 15.3. Thu thập bằng chứng khi test thất bại

Khi test fail, lưu:

- Image name và tag.
- Container logs.
- Exit code và trạng thái health.
- Host và mapped port.
- Startup command/flags đã dùng, loại bỏ secret.
- HTTP status và response body đã loại bỏ token.
- Request line protocol hoặc query đã loại bỏ dữ liệu nhạy cảm.
- Thời gian startup và thời gian write/query.

Testcontainers có API đọc container logs. Dùng log output để phân biệt lỗi image startup, config, permission, auth và query. Không chỉ in stack trace của ứng dụng.

## 16. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Kết nối thất bại dù container đang chạy | Server chưa ready hoặc dùng sai mapped port | Chờ health và lấy URL/port từ container |
| Test pass trên máy developer nhưng fail ở CI | Runtime, quyền Docker, tài nguyên hoặc image pull | Kiểm tra Docker runtime, log và startup timeout |
| Port 8086/8181 bị chiếm | Hard-code host port | Dùng dynamic port mapping |
| InfluxDB 3 trả 401 ở `/health` | Health endpoint yêu cầu token | Gửi Bearer token trong readiness check |
| Test v3 fail khi khởi động | Thiếu node ID, object store hoặc admin token file | Kiểm tra serve options và token fixture |
| Dữ liệu biến mất sau restart | Dùng object store memory hoặc không mount volume | Dùng file/object store và volume riêng cho persistence test |
| Query trả empty result | Sai database/bucket, time range hoặc timestamp precision | Kiểm tra fixture, database và precision |
| Test bị ảnh hưởng bởi test khác | Dùng chung bucket/measurement/volume | Tạo namespace dữ liệu riêng hoặc container riêng |
| Test chạy quá lâu | Chờ sleep cố định hoặc container startup liên tục | Dùng wait strategy, static container hợp lý và cache image |
| Flux query fail trên v3 | Flux không được hỗ trợ chính thức trên InfluxDB 3 | Dùng SQL/InfluxQL hoặc chạy test trên v2 |
| Container chuyên biệt không nhận image tag mới | Module chỉ hỗ trợ setup/API theo một phạm vi nhất định | Chuyển sang GenericContainer sau khi xác minh image |
| Compose app không tìm thấy InfluxDB | Dùng localhost trong container app | Dùng service name/network alias và cổng nội bộ |

## 17. Giới hạn của system test bằng container

Container test rất hữu ích nhưng không thay thế mọi loại kiểm thử.

- Một container InfluxDB đơn không kiểm thử được cluster HA.
- Object store memory không kiểm tra durability.
- Dữ liệu fixture nhỏ không đại diện cardinality và throughput production.
- Local Docker network không tái hiện đầy đủ DNS, TLS, latency hoặc packet loss của production.
- Testcontainers module chuyên biệt không đồng nghĩa hỗ trợ mọi version/edition.
- Container Core không thể xác minh tính năng Enterprise/Clustered.
- Test query correctness không phải benchmark hiệu năng.
- Một test green không chứng minh backup, restore, retention dài hạn hoặc failover đã đạt yêu cầu.

Dùng môi trường staging có topology tương đương cho test tải, test chaos, rolling upgrade, failover, backup/restore và HA. Container test tập trung vào tính đúng của tích hợp và hợp đồng API.

## 18. Bài thực hành: kiểm thử luồng ghi và truy vấn nhiệt độ

### 18.1. Mục tiêu

Một service nhận dữ liệu từ cảm biến, ghi vào InfluxDB và cung cấp endpoint truy vấn nhiệt độ trung bình theo site. Cần xác minh:

1. Service kết nối đúng server version.
2. Line protocol giữ tag `site` và field `celsius`.
3. Dữ liệu được ghi với timestamp precision dự kiến.
4. Query trả đúng điểm dữ liệu trong time range.
5. Token không đủ quyền bị từ chối.
6. Test chạy được trên CI mà không cần InfluxDB cài sẵn trên runner.

### 18.2. Chọn phiên bản test

- Nếu service dùng v2 Java client và Flux: dùng Testcontainers InfluxDB module với image v2 đã pin.
- Nếu service dùng InfluxQL client v1: dùng module chuyên biệt và image v1 đã pin.
- Nếu service dùng API v3/SQL: dùng GenericContainer với InfluxDB 3 Core, offline admin token file và image patch cố định.

Không đổi image giữa v1/v2/v3 mà giữ nguyên test query. Mỗi thế hệ cần test contract riêng.

### 18.3. Chạy và xác minh

1. Khởi động container.
2. Chờ readiness endpoint với authentication đúng.
3. Tạo database hoặc bucket.
4. Ghi ba điểm fixture với timestamp cố định.
5. Chạy query từ service/repository thực.
6. Kiểm tra số dòng, tag, field và giá trị trung bình.
7. Thử token read-only với write và xác nhận request bị từ chối.
8. Đóng client và để Testcontainers dọn container.
9. Chạy lại test lần thứ hai để chứng minh không phụ thuộc state cũ.

### 18.4. Tiêu chí hoàn thành

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Container startup | Ready trong timeout |
| Database/bucket setup | Đúng tên và quyền |
| Write fixture | Thành công, không có partial error |
| Query | Đúng site và time range |
| Data assertion | Đúng số điểm và giá trị |
| Authorization | Token thiếu quyền bị từ chối |
| Isolation | Lần chạy mới không đọc dữ liệu lần trước |
| Cleanup | Container/volume test được dọn theo lifecycle |

## 19. Checklist trước khi merge

### Chọn container

- [ ] Đã xác định rõ InfluxDB version và edition.
- [ ] Đã kiểm tra Testcontainers module có hỗ trợ đúng thế hệ không.
- [ ] Dùng GenericContainer nếu không có module chuyên biệt phù hợp.
- [ ] Dùng Compose/Kubernetes nếu cần nhiều dịch vụ hoặc cluster.
- [ ] Image tag được pin theo version cụ thể.

### Kết nối và dữ liệu

- [ ] URL/host/port lấy động từ container.
- [ ] Readiness được kiểm tra bằng endpoint phù hợp.
- [ ] Authentication được bật và kiểm tra bằng token/user test.
- [ ] Database/bucket được tạo rõ ràng.
- [ ] Timestamp precision và fixture có tính xác định.
- [ ] Query dùng đúng ngôn ngữ của server version.

### CI và dọn dẹp

- [ ] CI runner có Docker-compatible runtime.
- [ ] Test có timeout hữu hạn và log chẩn đoán.
- [ ] Test không chia sẻ dữ liệu ngoài ý muốn.
- [ ] Container/volume được dọn sau test.
- [ ] Secret test không bị ghi vào log hoặc commit.
- [ ] Test tải/HA được tách khỏi container integration test đơn node.

## 20. Tài liệu tham khảo chính thức

1. Testcontainers for Java — InfluxDB Module, API và ví dụ cho InfluxDB 1.x/2.x: https://java.testcontainers.org/modules/databases/influxdb/
2. Testcontainers for Java — Waiting for containers to start or be ready: https://java.testcontainers.org/features/startup_and_waits/
3. Testcontainers for Java — Docker Compose Module: https://java.testcontainers.org/modules/docker_compose/
4. Testcontainers for Java — Releases và thay đổi package ở 2.x: https://github.com/testcontainers/testcontainers-java/releases
5. InfluxDB 1 OSS — Install and run InfluxDB using Docker: https://docs.influxdata.com/influxdb/v1/introduction/install/docker/
6. InfluxDB 1 OSS — System Information API và `/ping`: https://docs.influxdata.com/influxdb/v1/api/system-information/
7. InfluxDB 2 OSS — Install using Docker Compose: https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/
8. InfluxDB 2 OSS — Health API: https://docs.influxdata.com/influxdb/v2/api/health/
9. InfluxDB 3 Core — Install and Docker image tags: https://docs.influxdata.com/influxdb3/core/install/
10. InfluxDB 3 Core — Set up, authorization và preconfigured token: https://docs.influxdata.com/influxdb3/core/get-started/setup/
11. InfluxDB 3 Core — Preconfigured admin token file: https://docs.influxdata.com/influxdb3/core/admin/tokens/admin/preconfigured/
12. InfluxDB 3 Core — HTTP API write data: https://docs.influxdata.com/influxdb3/core/write-data/http-api/
13. InfluxDB 3 Core — SQL query API: https://docs.influxdata.com/influxdb3/core/api/query-data/
14. InfluxDB 3 Core — Server information and health: https://docs.influxdata.com/influxdb3/core/api/server-information/
