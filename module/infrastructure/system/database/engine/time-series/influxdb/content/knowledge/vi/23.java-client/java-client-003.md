# Khởi tạo client bằng URL, database hoặc bucket, organization và token

> **Chương:** Java Client  
> **Phạm vi:** Chọn đúng Java client theo InfluxDB 1.x, 2.x hoặc 3.x; cấu hình địa chỉ server, database/bucket, organization và thông tin xác thực; tạo client bằng factory hoặc options builder; quản lý vòng đời kết nối và tránh các lỗi cấu hình phổ biến. Ví dụ ưu tiên API chính thức của từng thế hệ, không trộn mô hình cấu hình giữa các phiên bản.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chọn đúng artifact Java client theo thế hệ InfluxDB đang kết nối.
2. Phân biệt URL của server với database, bucket và organization.
3. Hiểu token dùng cho InfluxDB 2.x/3.x khác username/password của API InfluxDB 1.x như thế nào.
4. Khởi tạo InfluxDB 2.x client bằng URL, token, organization và bucket.
5. Khởi tạo client qua InfluxDBClientOptions builder để cấu hình tường minh.
6. Khởi tạo InfluxDB 1.x client bằng URL, username/password, database và retention policy.
7. Nhận biết trường hợp InfluxDB 1.8+ dùng API tương thích v2.
8. Khởi tạo InfluxDB 3 client bằng host URL, database token và database.
9. Quản lý client theo vòng đời ứng dụng, đóng tài nguyên đúng cách và bảo vệ credentials.
10. Chẩn đoán lỗi sai URL, sai organization/bucket/database, token thiếu quyền hoặc khác client/server version.

## 2. Trước tiên phải chọn đúng Java client

InfluxData duy trì các Java client khác nhau cho các thế hệ API. Tên lớp có thể giống nhau nhưng package, tham số khởi tạo và giao thức query không giống nhau.

| Server | Java artifact | Tham số khởi tạo cốt lõi | Mô hình dữ liệu |
|---|---|---|---|
| InfluxDB 1.x | `org.influxdb:influxdb-java` | URL, username/password; sau đó chọn database và retention policy | Database, retention policy, InfluxQL |
| InfluxDB 2.x / Cloud TSM | `com.influxdb:influxdb-client-java` | URL, API token, organization, bucket | Organization, bucket, token, Flux và API v2 |
| InfluxDB 1.8+ qua compatibility API v2 | `com.influxdb:influxdb-client-java` hoặc client v1 | URL, token tương thích, organization `-`, bucket dạng `database/retention_policy` | API v2 compatibility trên server 1.8+ |
| InfluxDB 3 Core | `com.influxdb:influxdb3-java` | Host URL, database token, database | Database, token, SQL/InfluxQL; query qua Arrow Flight |

### 2.1. Phiên bản Java và client library

Các phiên bản tài liệu chính thức được đối chiếu tại thời điểm soạn bài:

| Client | Phiên bản tham chiếu | Yêu cầu JDK |
|---|---:|---|
| `influxdb-java` cho v1 | Dùng release ổn định phù hợp dự án từ Maven Central | Java 8+ theo README |
| `influxdb-client-java` cho v2 | 8.0.0 | Java 17+; nhánh 6.x dành cho dự án cần JDK cũ hơn |
| `influxdb3-java` cho v3 | 1.11.0 | Java 17+ |

Không chọn client chỉ dựa trên tên artifact có chữ Java. Client v2 không phải client v3; client v1 không cung cấp đầy đủ các tính năng organization/bucket của InfluxDB 2.x.

## 3. Hiểu đúng các tham số kết nối

### 3.1. URL hoặc host

URL xác định địa chỉ server mà ứng dụng gọi đến. Nó thường gồm scheme, hostname và port:

~~~text
http://localhost:8086
https://influx.example.internal:8086
https://<cloud-region-host>
~~~

Các port mặc định thường gặp:

- InfluxDB 1.x và 2.x: HTTP API thường nghe tại port `8086`.
- InfluxDB 3 Core: mặc định thường dùng port `8181` cho server endpoint.

Với InfluxDB Cloud, lấy đúng URL theo region/cluster trong trang quản trị. Không suy ra URL Cloud bằng cách ghép tên organization hoặc bucket.

URL đưa vào client là base URL của server. Không tự nối `/api/v2/write`, `/api/v2/query` hay `/query` vào tham số URL khi client library đã tự xây endpoint tương ứng.

### 3.2. Database và bucket

Database và bucket là hai khái niệm khác nhau:

- InfluxDB 1.x dùng database, bên trong có các retention policies.
- InfluxDB 2.x dùng bucket để chứa time-series data và retention configuration.
- InfluxDB 3.x dùng database; không truyền bucket theo mô hình client v2.

Bucket không chỉ là một tên database khác. Nó là phạm vi lưu dữ liệu và retention trong mô hình v2.

### 3.3. Organization

Organization là ranh giới quản trị trong InfluxDB 2.x/Cloud TSM. Organization chứa buckets, users, authorizations, tasks và các tài nguyên liên quan.

Client v2 có thể đặt organization mặc định để các API ghi/query không phải nhận lại organization trong mọi lần gọi. Organization không thay thế bucket: một organization có thể chứa nhiều buckets.

InfluxDB 1.x không có organization trong mô hình native. InfluxDB 3 client dùng database và database token; không truyền organization vào constructor chuẩn của v3.

### 3.4. Token, username và password

| Thế hệ | Credentials thường dùng | Quyền cần có |
|---|---|---|
| InfluxDB 1.x native API | Username/password | Quyền đọc/ghi trên database phù hợp |
| InfluxDB 2.x | API token | Read và/hoặc write trên bucket cần thao tác; token gắn với organization |
| InfluxDB 3.x | Database token | Quyền read/write trên database được chọn |
| InfluxDB 1.8+ v2 compatibility | Token compatibility, thường biểu diễn username:password | Quyền theo user/database và API compatibility được bật |

Token chỉ xác thực danh tính và phạm vi quyền đã cấp. Có token không có nghĩa ứng dụng được đọc/ghi mọi bucket hoặc database.

## 4. Chuẩn bị trước khi khởi tạo client

Trước khi viết Java code, xác nhận các thông tin sau:

1. Server version và product: InfluxDB OSS/Enterprise/Cloud 1.x, 2.x hay 3.x.
2. Base URL chính xác, gồm scheme http/https và port.
3. Database hoặc bucket đích đã tồn tại, hoặc user/token có quyền tạo nếu ứng dụng sẽ quản trị chúng.
4. Organization chính xác nếu dùng InfluxDB 2.x.
5. Token/username/password đúng loại cho API mà client sử dụng.
6. Token có quyền tối thiểu cần thiết: write-only cho writer, read-only cho reader, read/write khi ứng dụng cần cả hai.
7. TLS certificate và network route hợp lệ nếu kết nối qua HTTPS, proxy hoặc firewall.
8. JDK tương thích với phiên bản client library.

### 4.1. Không đặt credentials trong URL

Không nhúng token, username hoặc password vào URL:

~~~text
https://user:password@influx.example.internal:8086
https://influx.example.internal:8086?token=secret-token
~~~

URL có thể xuất hiện trong logs, exception, metrics hoặc dashboard giám sát. Truyền credentials qua API client theo đúng tham số và dùng secret manager/environment injection của nền tảng triển khai.

## 5. Thêm dependency cho dự án Java

### 5.1. InfluxDB 2.x — Maven

Java client v2 được publish trên Maven Central:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
~~~

Phiên bản 8.0.0 yêu cầu Java 17 trở lên. Nếu dự án vẫn chạy JDK cũ, README của client hướng dẫn dùng nhánh 6.x; hãy kiểm tra compatibility matrix và release notes trước khi pin version.

### 5.2. InfluxDB 2.x — Gradle

~~~kotlin
dependencies {
    implementation("com.influxdb:influxdb-client-java:8.0.0")
}
~~~

### 5.3. InfluxDB 3.x — Maven

Java client v3 có artifact riêng:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
    <version>1.11.0</version>
</dependency>
~~~

Version 1.11.0 nâng yêu cầu tối thiểu lên JDK 17. Query path sử dụng Apache Arrow Flight/gRPC; runtime cần cấu hình JVM phù hợp với Arrow theo tài liệu của release.

### 5.4. InfluxDB 3.x — Gradle

~~~kotlin
dependencies {
    implementation("com.influxdb:influxdb3-java:1.11.0")
}
~~~

### 5.5. InfluxDB 1.x — Maven

Client native v1 có artifact:

~~~xml
<dependency>
    <groupId>org.influxdb</groupId>
    <artifactId>influxdb-java</artifactId>
    <version>2.25</version>
</dependency>
~~~

Version 2.25 là release tham chiếu của artifact v1 trong ví dụ. Khi dự án có BOM hoặc dependency management riêng, pin version tương thích tại một nơi thống nhất. Không lấy version của `influxdb-client-java` hoặc `influxdb3-java` để điền vào artifact v1.

## 6. Lấy credentials từ environment

Ví dụ dùng biến môi trường:

~~~bash
export INFLUX_URL="https://influx.example.internal:8086"
export INFLUX_TOKEN="replace-with-a-scoped-token"
export INFLUX_ORG="factory-ops"
export INFLUX_BUCKET="factory-raw"
~~~

Java:

~~~java
String url = requireEnv("INFLUX_URL");
String tokenValue = requireEnv("INFLUX_TOKEN");
String org = requireEnv("INFLUX_ORG");
String bucket = requireEnv("INFLUX_BUCKET");

char[] token = tokenValue.toCharArray();

static String requireEnv(String name) {
    String value = System.getenv(name);
    if (value == null || value.isBlank()) {
        throw new IllegalStateException(
            "Missing required environment variable: " + name
        );
    }
    return value;
}
~~~

Trong ví dụ production, helper `requireEnv` nên nằm ở class cấu hình riêng. Không ghi token vào log, không commit file .env chứa secret và không truyền token như command-line argument nếu nền tảng có thể hiển thị process arguments.

## 7. Khởi tạo InfluxDB 2.x bằng factory

Đây là cách khởi tạo ngắn gọn nhất khi đã biết URL, token, organization và bucket.

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;

public final class InfluxConnection {

    public static void main(String[] args) {
        String url = requireEnv("INFLUX_URL");
        char[] token = requireEnv("INFLUX_TOKEN").toCharArray();
        String org = requireEnv("INFLUX_ORG");
        String bucket = requireEnv("INFLUX_BUCKET");

        try (InfluxDBClient client =
                 InfluxDBClientFactory.create(url, token, org, bucket)) {
            System.out.println("InfluxDB 2.x client initialized");
            // Inject/reuse client for application operations.
        }
    }

    private static String requireEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + name);
        }
        return value;
    }
}
~~~

Factory overload:

~~~java
InfluxDBClientFactory.create(url, token, org, bucket);
~~~

Ý nghĩa từng tham số:

| Tham số | Giá trị ví dụ | Vai trò |
|---|---|---|
| url | `https://influx.example.internal:8086` | Base URL của InfluxDB 2.x |
| token | `char[]` | API token đã cấp quyền |
| org | `factory-ops` | Organization mặc định |
| bucket | `factory-raw` | Bucket mặc định cho thao tác ghi |

Client tạo ra cung cấp các API con như Write API, Query API và Management APIs. URL/token/org/bucket được cấu hình một lần trên client thay vì truyền thủ công vào mọi thao tác.

### 7.1. Khởi tạo chỉ với URL và token

Nếu ứng dụng cần nhiều buckets hoặc organizations, có thể tạo client ở mức server/token rồi truyền org/bucket vào từng API phù hợp:

~~~java
InfluxDBClient client =
    InfluxDBClientFactory.create(url, token);
~~~

Sau đó, với blocking Write API, truyền organization và bucket trực tiếp vào phương thức ghi:

~~~java
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.write.Point;

WriteApiBlocking writeApi =
    client.getWriteApiBlocking();

// point is a Point instance created by the application.
writeApi.writePoint(otherBucket, org, point);
~~~

Overload `writePoint(bucket, org, point)` nhận rõ đích cho từng lần ghi. Với query, chọn bucket trong Flux source và truyền organization nếu query method yêu cầu. Đừng giả định client tự suy ra bucket từ token.

## 8. Khởi tạo InfluxDB 2.x bằng InfluxDBClientOptions

Khi cần cấu hình rõ ràng hoặc muốn mở rộng thêm HTTP options, dùng options builder.

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.InfluxDBClientOptions;

char[] token = requireEnv("INFLUX_TOKEN").toCharArray();

InfluxDBClientOptions options = InfluxDBClientOptions.builder()
    .url(requireEnv("INFLUX_URL"))
    .authenticateToken(token)
    .org(requireEnv("INFLUX_ORG"))
    .bucket(requireEnv("INFLUX_BUCKET"))
    .build();

try (InfluxDBClient client = InfluxDBClientFactory.create(options)) {
    // Use the configured client.
}
~~~

Hai cách sau tạo client v2 với cùng nhóm thông tin cơ bản:

~~~java
InfluxDBClientFactory.create(url, token, org, bucket);
~~~

~~~java
InfluxDBClientFactory.create(
    InfluxDBClientOptions.builder()
        .url(url)
        .authenticateToken(token)
        .org(org)
        .bucket(bucket)
        .build()
);
~~~

Options builder phù hợp khi cần thêm cấu hình HTTP client, log level, timeout hoặc TLS theo API của đúng phiên bản thư viện. Chỉ bật body-level logging trong môi trường kiểm thử đã kiểm soát vì request/response có thể chứa dữ liệu nhạy cảm.

## 9. Organization và bucket trong InfluxDB 2.x

### 9.1. Organization là context quản trị

Organization xác định phạm vi tài nguyên của InfluxDB 2.x. Token phải được tạo trong organization phù hợp và có quyền trên bucket cần thao tác.

Nếu tên organization sai hoặc token thuộc organization khác, request có thể trả 401/403 hoặc không tìm thấy tài nguyên dù URL server đúng.

### 9.2. Bucket là nơi chứa dữ liệu

Bucket gồm tên, organization và retention rule. Khi tạo client với bucket mặc định, Write API có thể dùng bucket đó mà không cần truyền lại mỗi lần.

Bucket không phải database trong InfluxDB 1.x. Khi chuyển ứng dụng v1 sang v2, cần ánh xạ database + retention policy sang bucket theo migration plan.

### 9.3. Token scope phải phù hợp

| Tác vụ | Quyền tối thiểu |
|---|---|
| Chỉ ghi metrics | Write trên bucket đích |
| Chỉ đọc dashboard | Read trên bucket nguồn |
| Đọc và ghi | Read + Write trên các bucket tương ứng |
| Tạo bucket/organization/token | Quyền quản trị tương ứng; không dùng token writer thông thường |

Không dùng operator/admin token cho mọi microservice. Tạo token riêng theo workload để có thể thu hồi hoặc rotate mà không làm ảnh hưởng ứng dụng khác.

## 10. Khởi tạo InfluxDB 1.x bằng native Java client

InfluxDB 1.x native API dùng database và retention policy. Client Java chính thức là artifact `org.influxdb:influxdb-java` với package `org.influxdb`.

### 10.1. Kết nối bằng URL và username/password

~~~java
import org.influxdb.InfluxDB;
import org.influxdb.InfluxDBFactory;

public final class InfluxV1Connection {

    public static void main(String[] args) {
        String url = requireEnv("INFLUX_URL");
        String username = requireEnv("INFLUX_USERNAME");
        String password = requireEnv("INFLUX_PASSWORD");
        String database = requireEnv("INFLUX_DATABASE");
        String retentionPolicy = System.getenv("INFLUX_RETENTION_POLICY");

        InfluxDB client =
            InfluxDBFactory.connect(url, username, password);

        try {
            client.setDatabase(database);
            if (retentionPolicy != null && !retentionPolicy.isBlank()) {
                client.setRetentionPolicy(retentionPolicy);
            }
            // Reuse the configured InfluxDB v1 client.
        } finally {
            client.close();
        }
    }

    private static String requireEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + name);
        }
        return value;
    }
}
~~~

`InfluxDBFactory.connect()` tạo kết nối tới server; database và retention policy được chọn sau khi client được tạo. Đây là khác biệt quan trọng so với v2 factory, nơi org/bucket thường được truyền ngay lúc khởi tạo.

### 10.2. Database và retention policy

| Tham số | Ý nghĩa |
|---|---|
| URL | Địa chỉ InfluxDB 1.x, thường port 8086 |
| Username/password | Credentials của user InfluxDB 1.x |
| Database | Database đích của query/write |
| Retention policy | Policy trong database; ví dụ `autogen` hoặc `one_day_only` |

Nếu không gọi `setRetentionPolicy()`, server có thể dùng retention policy mặc định của database. Trong ứng dụng cần kiểm soát retention rõ ràng, hãy đặt policy tường minh và xác minh nó tồn tại.

### 10.3. Kết nối không dùng authentication

Một server InfluxDB 1.x lab có thể tắt authentication:

~~~java
InfluxDB client = InfluxDBFactory.connect("http://localhost:8086");
~~~

Chỉ dùng kiểu kết nối này khi server thực sự không yêu cầu authentication, thường là môi trường local/lab cô lập. Không tắt authentication để khắc phục lỗi 401 trên production.

### 10.4. InfluxDB 1.x không có organization và bucket native

Không truyền org hoặc bucket cho native v1 client. Nếu một đoạn hướng dẫn yêu cầu hai giá trị đó khi server là InfluxDB 1.x, có thể nó đang dùng API compatibility v2 chứ không phải native v1 API.

## 11. InfluxDB 1.8+ và API compatibility v2

InfluxDB 1.8.0 giới thiệu một số endpoint tương thích API v2. Điều này cho phép client v2 làm việc với InfluxDB 1.8+ trong phạm vi các endpoint được hỗ trợ.

Khi dùng v2 Java client với compatibility API:

- URL vẫn trỏ đến InfluxDB 1.8+ server.
- `org` dùng giá trị `-` theo quy ước compatibility.
- `bucket` biểu diễn database và retention policy theo dạng `database/retention_policy`.
- Token compatibility thường là chuỗi `username:password` chuyển thành char array.
- Query Flux qua `/api/v2/query` cần cấu hình Flux tương ứng trên InfluxDB 1.8+.

Ví dụ cấu hình client v2:

~~~java
String username = requireEnv("INFLUX_USERNAME");
String password = requireEnv("INFLUX_PASSWORD");

char[] compatibilityToken =
    (username + ":" + password).toCharArray();

InfluxDBClient client = InfluxDBClientFactory.create(
    "http://localhost:8086",
    compatibilityToken,
    "-",
    "factory/autogen"
);
~~~

Client v2 cũng cung cấp factory riêng cho server InfluxDB 1.8+:

~~~java
InfluxDBClient client = InfluxDBClientFactory.createV1(
    "http://localhost:8086",
    username,
    password.toCharArray(),
    "factory",
    "autogen"
);
~~~

`createV1()` nhận database và retention policy tường minh, không cần tự ánh xạ chúng thành org/bucket. Với ứng dụng native v1 chỉ dùng InfluxQL, `influxdb-java` thường trực tiếp và dễ hiểu hơn. Với ứng dụng cần chuyển dần sang API v2, kiểm tra chính xác endpoint compatibility, Flux enablement, authentication và giới hạn tính năng của server 1.8 đang chạy.

Không dùng chuỗi `username:password` như token cho InfluxDB 2.x/Cloud TSM thông thường. Token compatibility của v1.8+ là trường hợp riêng.

## 12. Khởi tạo InfluxDB 3 Core bằng Java client v3

InfluxDB 3 có client riêng `influxdb3-java` và package `com.influxdb.v3.client`. Constructor nhận host URL, database token và database.

### 12.1. Khởi tạo với credential parameters

~~~java
import com.influxdb.v3.client.InfluxDBClient;

public final class InfluxV3Connection {

    public static void main(String[] args) {
        String host = requireEnv("INFLUX_URL");
        char[] token =
            requireEnv("INFLUX_DATABASE_TOKEN").toCharArray();
        String database = requireEnv("INFLUX_DATABASE");

        try (InfluxDBClient client =
                 InfluxDBClient.getInstance(host, token, database)) {
            System.out.println("InfluxDB 3 client initialized");
            // Reuse client for write/query operations.
        }
    }

    private static String requireEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + name);
        }
        return value;
    }
}
~~~

Constructor chuẩn:

~~~java
InfluxDBClient.getInstance(host, token, database);
~~~

| Tham số | Ý nghĩa |
|---|---|
| host | Host URL của InfluxDB 3 instance |
| token | Database token có quyền cần thiết |
| database | Database dùng để ghi và query |

Không truyền organization hoặc bucket vào constructor này. Đó là mô hình của client v2.

### 12.2. Maven dependency và JDK

InfluxDB 3 Java client v1.11.0 yêu cầu JDK 17 trở lên. Các bản từ v1.11.0 nâng minimum JDK lên 17; dự án dùng JDK thấp hơn không thể chỉ đổi version dependency mà giữ nguyên runtime.

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
    <version>1.11.0</version>
</dependency>
~~~

### 12.3. Cấu hình JVM cho Apache Arrow

Client v3 dùng Arrow Flight cho query. Tài liệu Java client hiện hành yêu cầu mở package JDK cho Arrow khi chạy trên Java 9+ với Arrow 16+:

~~~bash
java \
  --add-opens=java.base/java.nio=org.apache.arrow.memory.core,ALL-UNNAMED \
  -jar target/application.jar
~~~

Nếu bỏ JVM option này, ứng dụng có thể gặp lỗi truy cập nội bộ JDK/Arrow khi khởi tạo hoặc chạy query. Hãy dùng đúng JVM options được tài liệu release của client yêu cầu; không thêm hàng loạt --add-opens không cần thiết.

### 12.4. Query v3 dùng Arrow Flight/gRPC

Java client v3 kết hợp write client với Flight client để query SQL/InfluxQL. Vì vậy:

- Write path có thể hoạt động qua HTTP nhưng query vẫn lỗi nếu Flight/gRPC route bị chặn.
- Firewall, proxy hoặc load balancer phải cho phép giao thức/port query mà InfluxDB 3 deployment công bố.
- Base URL cần đúng host của InfluxDB 3 cluster, không thay bằng URL port 8086 của InfluxDB 1.x/2.x.

Đừng kết luận token sai nếu write thành công nhưng query Flight thất bại; hãy kiểm tra network path và gRPC trước.

## 13. So sánh ba cách khởi tạo

| Thành phần | InfluxDB 1.x native | InfluxDB 2.x | InfluxDB 3 Core |
|---|---|---|---|
| Java package | `org.influxdb` | `com.influxdb.client` | `com.influxdb.v3.client` |
| Factory/constructor | `InfluxDBFactory.connect()` | `InfluxDBClientFactory.create()` | `InfluxDBClient.getInstance()` |
| URL/host | `http://host:8086` | `http(s)://host:8086` | `http(s)://host:8181` mặc định |
| Auth | Username/password | API token | Database token |
| Namespace chính | Database | Organization + bucket | Database |
| Retention | Retention policy | Bucket retention | Database retention/config theo sản phẩm |
| Query interface | InfluxQL | Flux; một số API/client hỗ trợ InfluxQL | SQL hoặc InfluxQL |
| Query transport | HTTP | HTTP API v2 | Arrow Flight/gRPC qua client v3 |

Một lỗi phổ biến là dùng đúng credentials nhưng sai client family. Ví dụ token của InfluxDB 2.x không biến native v1 client thành client v2; database của InfluxDB 3 cũng không phải bucket của v2.

## 14. Quản lý vòng đời client

### 14.1. Không tạo client cho mỗi point

Client giữ HTTP connections, serializers, buffers và các tài nguyên nội bộ. Trong ứng dụng chạy lâu dài, tạo client ở phạm vi application/service và tái sử dụng theo cấu hình kết nối.

Tránh mẫu sau trong vòng lặp ingest:

~~~java
for (SensorReading reading : readings) {
    try (InfluxDBClient client =
             InfluxDBClientFactory.create(url, token, org, bucket)) {
        // Create and close a client for every reading: avoid this.
    }
}
~~~

Mẫu này lặp lại quá trình tạo/đóng HTTP resources, tăng overhead và có thể làm hệ thống tạo nhiều connection không cần thiết.

### 14.2. Đóng client đúng thời điểm

Với chương trình ngắn, dùng try-with-resources:

~~~java
try (InfluxDBClient client =
         InfluxDBClientFactory.create(url, token, org, bucket)) {
    // Application work.
}
~~~

Với Spring hoặc service chạy lâu:

- Tạo client trong bean/application lifecycle.
- Inject client vào service cần sử dụng.
- Đóng client khi application context dừng.
- Không tạo một client riêng cho từng request nếu cùng endpoint và credentials.

### 14.3. Không nhầm client với Write API

Trong v2, `InfluxDBClient` là client gốc; `makeWriteApi()` tạo asynchronous Write API còn `getWriteApiBlocking()` tạo blocking Write API. Trong client 8.x, `getWriteApi()` đã deprecated; dùng `makeWriteApi()` cho luồng asynchronous mới. Nếu dùng asynchronous WriteApi, cần flush/close WriteApi đúng cách theo hướng dẫn thư viện trước khi đóng client hoặc kết thúc process để tránh mất dữ liệu còn trong buffer.

## 15. Bảo mật credentials và cấu hình mạng

### 15.1. Quyền tối thiểu

- Writer chỉ cần write permission trên bucket/database đích.
- Reader chỉ cần read permission trên bucket/database nguồn.
- Dịch vụ quản trị mới cần quyền tạo bucket, organization hoặc authorization.
- Không dùng root/admin credentials trong ứng dụng ingest thường xuyên.

### 15.2. TLS và certificate

Production nên dùng HTTPS/TLS. Nếu server dùng CA nội bộ, cài CA chain vào trust store phù hợp hoặc cấu hình TLS theo API của client version. Không tắt certificate verification để chữa lỗi trust; sửa trust chain hoặc hostname mismatch.

### 15.3. Rotate token

Khi rotate token:

1. Tạo token mới với cùng phạm vi quyền tối thiểu.
2. Cập nhật secret store/environment của ứng dụng.
3. Restart/reload ứng dụng theo quy trình.
4. Xác nhận kết nối mới thành công.
5. Thu hồi token cũ sau khi toàn bộ instance đã chuyển đổi.

Không in token ra logs khi debug 401/403. Ghi lại token ID/secret reference nếu cần truy vết, không ghi plaintext secret.

## 16. Chẩn đoán lỗi khởi tạo

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Connection refused / timeout | Sai host/port, server chưa chạy, firewall | Kiểm tra base URL, port và health endpoint |
| 401 Unauthorized | Token/password sai hoặc token bị thu hồi | Kiểm tra secret source, token type và server version |
| 403 Forbidden | Credentials hợp lệ nhưng thiếu quyền | Cấp read/write trên đúng bucket/database |
| Bucket not found | Sai bucket hoặc bucket thuộc organization khác | Kiểm tra tên/ID bucket và org |
| Database not found | Sai database v1/v3 hoặc database chưa được tạo | Kiểm tra database name trên đúng server |
| InfluxQL/Flux query không chạy ở v1.8+ | Compatibility endpoint hoặc Flux chưa được bật | Kiểm tra cấu hình v1.8 và API endpoint |
| Java `NoSuchMethodError` | Runtime kéo nhầm nhiều version client/transitive dependencies | Kiểm tra dependency tree và loại bỏ version conflict |
| Compile lỗi với JDK 11 | Dùng client v2 8.x hoặc v3 1.11.x | Dùng JDK 17+ hoặc version client tương thích |
| Arrow/`InaccessibleObjectException` | Thiếu JVM `--add-opens` phù hợp | Thêm JVM option theo tài liệu v3 client |
| v3 write được nhưng query lỗi | Flight/gRPC port hoặc route bị chặn | Kiểm tra network, proxy, TLS và Flight endpoint |
| TLS handshake failed | CA chưa tin cậy, hostname mismatch hoặc protocol policy | Kiểm tra certificate chain và host |
| Kết nối được nhưng dữ liệu ghi vào sai nơi | Default org/bucket/database không đúng | Đối chiếu tham số khởi tạo với bucket/database thực tế |

### 16.1. Phân biệt lỗi URL và lỗi authorization

Không thay token khi lỗi thực chất là URL sai. Chẩn đoán theo thứ tự:

1. Resolve hostname và kết nối TCP tới đúng port.
2. Xác minh TLS handshake nếu dùng HTTPS.
3. Kiểm tra server version/API family.
4. Xác minh credentials được gửi đúng loại.
5. Xác minh quyền và namespace (org/bucket/database).

## 17. Bài thực hành: chọn và khởi tạo client đúng thế hệ

### Bước 1 — Xác định server

Ghi lại server version, URL, product và namespace:

~~~text
Server: InfluxDB OSS 2.x
URL: http://localhost:8086
Organization: factory-ops
Bucket: factory-raw
Token: read/write token for factory-raw
~~~

### Bước 2 — Thêm dependency v2

Thêm `com.influxdb:influxdb-client-java:8.0.0` vào Maven/Gradle project và xác nhận project dùng JDK 17+.

### Bước 3 — Khởi tạo client

~~~java
InfluxDBClient client = InfluxDBClientFactory.create(
    requireEnv("INFLUX_URL"),
    requireEnv("INFLUX_TOKEN").toCharArray(),
    requireEnv("INFLUX_ORG"),
    requireEnv("INFLUX_BUCKET")
);
~~~

Xác nhận các giá trị lấy từ đúng deployment; không ghi token ra console.

### Bước 4 — Thử đổi cấu hình theo thế hệ

Nếu chuyển lab sang InfluxDB 1.x native:

- Đổi artifact sang `org.influxdb:influxdb-java`.
- Dùng URL + username/password.
- Chọn database và retention policy.

Nếu chuyển lab sang InfluxDB 3 Core:

- Đổi artifact sang `com.influxdb:influxdb3-java`.
- Dùng host + database token + database.
- Cấu hình JVM Arrow Flight theo release.

### Bước 5 — Kiểm tra lifecycle

- Client được tạo một lần ở phạm vi ứng dụng.
- Secret không nằm trong source control.
- Token có quyền đúng phạm vi.
- Client đóng khi application dừng.
- Nếu dùng async write, WriteApi được flush/close đúng cách.

## 18. Câu hỏi tự đánh giá

1. InfluxDB 2.x Java client cần những tham số mặc định nào khi khởi tạo?  
   **Đáp án:** URL, API token, organization và bucket.

2. Organization có thay thế bucket không?  
   **Đáp án:** Không. Organization là phạm vi quản trị; bucket là nơi chứa dữ liệu và retention.

3. InfluxDB 1.x native Java client dùng token và organization không?  
   **Đáp án:** Không. Nó dùng URL, username/password, database và retention policy.

4. InfluxDB 3 Java client cần database hay bucket?  
   **Đáp án:** Database cùng host URL và database token.

5. Có thể dùng InfluxDB 2.x client với InfluxDB 1.8+ không?  
   **Đáp án:** Có trong phạm vi API compatibility v2 được hỗ trợ; phải cấu hình organization/bucket compatibility và endpoints đúng.

6. Vì sao không nên tạo client cho mỗi point?  
   **Đáp án:** Tốn chi phí khởi tạo/đóng HTTP resources và connection; nên tái sử dụng client theo lifecycle ứng dụng.

7. 401 và 403 khác nhau thế nào?  
   **Đáp án:** 401 thường là credentials không hợp lệ; 403 thường là đã xác thực nhưng thiếu quyền.

8. Vì sao InfluxDB 3 write thành công nhưng query vẫn lỗi?  
   **Đáp án:** Query dùng Arrow Flight/gRPC; network/proxy có thể cho phép HTTP write nhưng chặn Flight.

9. Client v2 8.0.0 và v3 1.11.0 yêu cầu JDK tối thiểu nào?  
   **Đáp án:** JDK 17.

10. Có nên nhúng token vào URL hoặc commit vào Git không?  
    **Đáp án:** Không. Dùng secret manager hoặc environment injection và giới hạn quyền token.

## 19. Checklist trước khi triển khai

- [ ] Đã xác định đúng server product và major version.
- [ ] Đã chọn đúng artifact/package Java client.
- [ ] JDK tương thích với phiên bản client.
- [ ] URL là base URL đúng scheme/host/port, không nối API path thủ công.
- [ ] Đã xác định database hoặc bucket đúng theo server version.
- [ ] Đã xác định organization nếu dùng InfluxDB 2.x.
- [ ] Token/username/password đúng loại authentication.
- [ ] Credentials có quyền tối thiểu cần thiết trên đúng namespace.
- [ ] Token lấy từ secret store/environment, không hard-code.
- [ ] TLS certificate được xác thực đúng.
- [ ] InfluxDB 3 query path có network route cho Arrow Flight/gRPC.
- [ ] Client được tái sử dụng theo lifecycle ứng dụng.
- [ ] Client và WriteApi được đóng/flush đúng cách khi shutdown.
- [ ] Đã kiểm tra lỗi 401/403, URL và namespace riêng biệt.
- [ ] Đã pin version dependency và kiểm tra dependency conflicts.

## 20. Tài liệu tham khảo chính thức

1. [InfluxDB 2 Java client library — product documentation](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/java/).
2. [InfluxDB 2 Java client — official repository and factory examples](https://github.com/influxdata/influxdb-client-java).
3. [InfluxDB 2 Java client — release notes and JDK compatibility](https://github.com/influxdata/influxdb-client-java/blob/master/CHANGELOG.md).
4. [InfluxDB 1 Java client — official repository and native connection example](https://github.com/influxdata/influxdb-java).
5. [InfluxDB 1 Java client 2.25 release](https://github.com/influxdata/influxdb-java/releases/tag/influxdb-java-2.25).
6. [InfluxDB 1.8+ API compatibility and client libraries](https://docs.influxdata.com/influxdb/v1/tools/api_client_libraries/).
7. [InfluxDB 2 API — token authentication and endpoints](https://docs.influxdata.com/influxdb/v2/api-guide/).
8. [InfluxDB 2 Java client API — WriteApiBlocking](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/WriteApiBlocking.html).
9. [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/).
10. [InfluxDB 3 Java client — release notes](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/release-notes/).
11. [InfluxDB 3 Java client — source and Java runtime requirements](https://github.com/InfluxCommunity/influxdb3-java).

**Điểm chốt:** Chọn client theo server version trước khi điền credentials. InfluxDB 1.x dùng URL + username/password + database/retention policy; InfluxDB 2.x dùng URL + token + organization + bucket; InfluxDB 3.x dùng host + database token + database. Giữ các mô hình này tách biệt, dùng token quyền tối thiểu và quản lý client theo lifecycle ứng dụng để tránh lỗi xác thực, ghi sai namespace và rò rỉ secret.
