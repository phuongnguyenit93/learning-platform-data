# Chọn thư viện Java tương thích InfluxDB 1.x, 2.x hoặc 3

> **Chương:** Java Client. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học giúp chọn đúng Java client theo phiên bản InfluxDB và API/query language đang sử dụng. Trọng tâm là ba thư viện có tên gần giống nhưng mục tiêu khác nhau: ¤influxdb-java¤ cho API v1 và compatibility API; ¤influxdb-client-java¤ cho InfluxDB 2.x, Flux và management API; ¤influxdb3-java¤ cho InfluxDB 3, ghi line protocol qua HTTP và truy vấn SQL/InfluxQL qua Arrow Flight.

**Mốc tham chiếu:** tài liệu và README chính thức được đối chiếu ngày 07-12-2026. Ví dụ dependency dùng các bản được tài liệu/repository tham chiếu tại thời điểm soạn: v1 client 2.25, v2 client 8.0.0, v3 client 1.11.0. Hãy khóa version đã kiểm thử trong Maven/Gradle và kiểm tra release notes trước khi nâng cấp; không dùng dynamic version trong production.

## 1. Mục tiêu và phạm vi

Một ứng dụng Java có thể ghi metric CPU, đọc dữ liệu sensor, tạo báo cáo hoặc gửi sự kiện vào InfluxDB. Thư viện cần chọn phụ thuộc vào:

- InfluxDB server đang chạy là 1.x, 2.x hay 3.x.
- Ứng dụng cần InfluxQL, Flux hay SQL.
- Ứng dụng chỉ ghi, chỉ đọc hay cần cả hai.
- Có cần quản lý bucket, token, task hoặc resource của InfluxDB 2.x không.
- Java runtime là 8, 11, 17 hay 25.
- Kết nối đi qua HTTP/HTTPS, proxy hay gRPC/HTTP/2.

Sau bài này, người học có thể:

1. Nhận diện đúng artifact Maven/Gradle cho từng thế hệ InfluxDB.
2. Phân biệt package và API của ba Java client.
3. Hiểu compatibility API của InfluxDB 1.8 và giới hạn khi dùng client v2.
4. Chọn query language phù hợp với server và client.
5. Tạo kết nối, ghi point, batch write, query và đóng client đúng cách.
6. Quản lý token, quyền đọc/ghi, TLS và cấu hình kết nối an toàn.
7. Tránh các lỗi thường gặp khi đổi server version, Java runtime hoặc đóng gói executable JAR.

## 2. Ma trận tương thích nhanh

| InfluxDB server | Java client nên chọn | API/query chính | Java runtime tham chiếu |
| --- | --- | --- | --- |
| InfluxDB OSS 1.x | org.influxdb:influxdb-java | HTTP API v1, InfluxQL, line protocol | Java 8+ |
| InfluxDB 1.7+ nếu cần Flux | Module com.influxdb:influxdb-client-flux | Flux qua endpoint /api/v2/query nếu Flux được bật | Theo version v2 client; bản 8.x yêu cầu Java 17+ |
| InfluxDB 1.8+ compatibility API | V1 client cho InfluxQL; v2 client/module Flux cho API v2 được bật | /api/v2/write, /api/v2/query | Phụ thuộc client đã chọn |
| InfluxDB OSS/Cloud 2.x | com.influxdb:influxdb-client-java | API v2, Flux, InfluxQL compatibility, management API | Bản 8.x yêu cầu Java 17+; nhánh 6.x dành cho JDK cũ hơn |
| InfluxDB 3 Core/Enterprise | com.influxdb:influxdb3-java | HTTP write API + Flight/gRPC query bằng SQL hoặc InfluxQL | Java 17–25 theo README hiện hành |

Ba lưu ý cần nhớ:

- Tên artifact influxdb-java và influxdb-client-java rất giống nhau nhưng không thay thế hoàn toàn cho nhau.
- InfluxDB 3 có thể nhận write từ API tương thích v1/v2, nhưng client v2 không thể dùng /api/v2/query để query dữ liệu InfluxDB 3.
- Nếu ứng dụng đang chạy JDK 8/11, không thể mặc định nâng lên nhánh mới nhất của client v2 hoặc v3; cần kiểm tra Java baseline trước khi chọn dependency.

## 3. Nhận diện ba thư viện Java

### 3.1. V1 client: org.influxdb:influxdb-java

Đây là Java client truyền thống cho InfluxDB 1.x. Repository chính thức mô tả thư viện này dùng được với InfluxDB 1.x và InfluxDB 2.x compatibility API. Java baseline trong README là Java 8+.

Khả năng chính:

- Kết nối HTTP API v1 bằng URL và thông tin xác thực phù hợp.
- Ghi bằng Point builder, POJO có annotation hoặc line protocol.
- Ghi đồng bộ hoặc bất đồng bộ.
- Batch write với buffer, flush interval và jitter.
- Truy vấn InfluxQL và dùng QueryBuilder/bind parameters.
- Dùng được với InfluxDB 2.x khi ứng dụng chủ động dùng compatibility API phù hợp.

Khi chọn:

- Server là InfluxDB 1.x và ứng dụng dùng InfluxQL.
- Ứng dụng cũ cần tương thích API v1.
- Muốn giữ Java 8 và không cần đầy đủ tính năng quản trị của InfluxDB 2.x.

Không nên chọn thư viện này cho dự án mới cần đầy đủ Flux, bucket/task/authorization management của InfluxDB 2.x. Repository của InfluxData hướng người dùng InfluxDB 2.x cần đầy đủ tính năng sang v2 client.

Maven:

~~~xml
<dependency>
    <groupId>org.influxdb</groupId>
    <artifactId>influxdb-java</artifactId>
    <version>2.25</version>
</dependency>
~~~

Gradle:

~~~groovy
dependencies {
    implementation "org.influxdb:influxdb-java:2.25"
}
~~~

### 3.2. V2 client: com.influxdb:influxdb-client-java

Đây là Java client chính cho InfluxDB 2.x và Flux. Repository cung cấp các module Java, Reactive, Kotlin, Scala và OSGi. Module Java tham chiếu hỗ trợ:

- Ghi line protocol, Point hoặc POJO.
- Ghi đồng bộ qua WriteApiBlocking.
- Ghi bất đồng bộ/batch qua WriteApi.
- Truy vấn Flux bằng QueryApi.
- Truy vấn InfluxQL khi server bật compatibility tương ứng.
- Quản lý bucket, task, authorization và các API quản trị khác.
- Health check và các tiện ích của InfluxDB 2.x.

Bản v2 client 8.x hiện hành yêu cầu Java 17+. README ghi nhánh 6.x nếu ứng dụng phải chạy JDK cũ hơn. Khi chọn nhánh 6.x, cần đối chiếu API và dependency của đúng minor version thay vì sao chép ví dụ của 8.x.

Maven:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
~~~

Gradle:

~~~groovy
dependencies {
    implementation "com.influxdb:influxdb-client-java:8.0.0"
}
~~~

Package API khác với v1 client: ví dụ com.influxdb.client.InfluxDBClient, InfluxDBClientFactory, WriteApiBlocking, QueryApi, Point. Không thể chỉ thay group/artifact trong file build rồi giữ nguyên import org.influxdb.*.

### 3.3. V3 client: com.influxdb:influxdb3-java

Đây là thư viện chuyên biệt cho InfluxDB 3 Core và Enterprise. Client kết hợp hai đường giao tiếp:

- **Ghi:** xây dựng point/line protocol và gửi qua HTTP write API; hỗ trợ batch write.
- **Truy vấn:** dùng Apache Arrow Flight qua gRPC để chạy SQL hoặc InfluxQL và nhận dữ liệu theo stream.

Maven:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
    <version>1.11.0</version>
</dependency>
~~~

Gradle:

~~~groovy
dependencies {
    implementation "com.influxdb:influxdb3-java:1.11.0"
}
~~~

V3 client dùng package com.influxdb.v3.client, khác với package com.influxdb.client của v2. Lớp chính là InfluxDBClient, khởi tạo bằng InfluxDBClient.getInstance(host, token, database).

README hiện hành yêu cầu Java 17 và công bố tương thích tới Java 25. Apache Arrow cần mở quyền truy cập một số JDK internals:

~~~text
--add-opens=java.base/java.nio=ALL-UNNAMED
~~~

Với JDK 25 trở lên, README còn yêu cầu:

~~~text
--sun-misc-unsafe-memory-access=allow
~~~

Đây là yêu cầu runtime của client/Arrow theo version, không phải option của InfluxDB server. Khi đóng gói thành executable JAR bằng Maven Shade, phải merge các file META-INF/services; nếu ghi đè chúng, gRPC NameResolver/transport có thể không được phát hiện dù ứng dụng chạy được trong IDE.

### 3.4. Không nhầm với Apache Arrow Flight SQL client

Ứng dụng chỉ cần query SQL có thể dùng Java Flight SQL client trực tiếp. Flight SQL dùng giao thức gRPC/HTTP/2 và Arrow vectors để nhận dữ liệu. Tuy nhiên:

- Flight SQL chỉ truy vấn SQL; nó không thay thế InfluxDB client cho ghi line protocol.
- Flight SQL không cung cấp InfluxQL.
- Khi đi qua HAProxy, nginx hoặc load balancer, phải cho phép HTTP/2/gRPC.
- InfluxData khuyến nghị dùng influxdb3-java cho ứng dụng Java InfluxDB 3 vì thư viện đã bao bọc Flight client và cung cấp cả write/query API tiện dụng.

Chọn Flight SQL trực tiếp khi ứng dụng cần một driver SQL Flight tổng quát hoặc đã có hạ tầng Arrow Flight; chọn influxdb3-java cho tích hợp InfluxDB 3 thông thường.

## 4. Chọn theo server và query language

### 4.1. InfluxDB 1.x

InfluxDB 1.x sử dụng database, retention policy và measurement. Lựa chọn thông thường:

- InfluxQL + influxdb-java cho ứng dụng 1.x truyền thống.
- Flux trên InfluxDB 1.7+ nếu server đã bật Flux và ứng dụng thêm module influxdb-client-flux.
- Với InfluxDB 1.8+, có thể sử dụng forward compatibility endpoints /api/v2/write và /api/v2/query; endpoint query cần cấu hình Flux tương ứng.

Dependency riêng cho Flux client:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-flux</artifactId>
    <version>8.0.0</version>
</dependency>
~~~

Đây là module query Flux tương thích InfluxDB 1.7+, không phải bằng chứng rằng mọi API quản trị v2 đều hoạt động trên InfluxDB 1.x.

### 4.2. InfluxDB 2.x

InfluxDB 2.x sử dụng organization, bucket và token. Chọn:

- influxdb-client-java khi dùng Flux và API v2.
- V1 client khi chủ động sử dụng InfluxQL và compatibility API để hỗ trợ lộ trình chuyển đổi.

V2 client có thể ghi bằng WriteApi hoặc WriteApiBlocking; truy vấn Flux bằng QueryApi; quản lý bucket/task/authorization qua management APIs. Với dữ liệu lớn, chọn cách đọc streaming/CSV phù hợp để tránh giữ toàn bộ kết quả trong heap.

### 4.3. InfluxDB 3.x

InfluxDB 3 dùng database, SQL hoặc InfluxQL. Chọn influxdb3-java để:

- Ghi point/line protocol qua HTTP.
- Query SQL/InfluxQL qua Flight/gRPC.
- Dùng token theo quyền database.
- Nhận kết quả dạng stream Arrow-backed.

Không dùng influxdb-client-java v2 để query InfluxDB 3. Server 3 có compatibility endpoints cho write v1/v2, nhưng /api/v2/query và các công cụ phụ thuộc endpoint đó không query được dữ liệu InfluxDB 3. Nếu một ứng dụng chỉ ghi bằng v2 write endpoint, nó có thể vẫn gửi dữ liệu; phần query phải chuyển sang client v3 hoặc Flight client.

### 4.4. Bảng quyết định

| Câu hỏi | Chọn |
| --- | --- |
| Server InfluxDB 1.x, dùng InfluxQL, JDK 8? | influxdb-java |
| Server InfluxDB 1.8, cần Flux qua API v2? | influxdb-client-flux và bật Flux endpoint |
| Server InfluxDB 2.x, dùng Flux, token, bucket/task? | influxdb-client-java |
| Server InfluxDB 2.x nhưng muốn tiếp tục InfluxQL? | V1 client qua compatibility API, kiểm tra endpoint/phiên bản |
| Server InfluxDB 3, cần ghi và query SQL/InfluxQL? | influxdb3-java |
| Server InfluxDB 3, chỉ query SQL qua Flight? | Java Flight SQL client; cần HTTP/2 |
| Ứng dụng chạy Java 8/11? | V1 client hoặc nhánh v2 client cũ tương thích; không dùng v2 8.x/v3 hiện hành |

## 5. Ví dụ kết nối InfluxDB 1.x

### 5.1. Ghi và query InfluxQL

Ví dụ sau dùng v1 client, tạo point CPU và đọc trung bình một giờ gần nhất:

~~~java
import java.util.concurrent.TimeUnit;

import org.influxdb.BatchOptions;
import org.influxdb.InfluxDB;
import org.influxdb.InfluxDBFactory;
import org.influxdb.dto.Point;
import org.influxdb.dto.Query;
import org.influxdb.dto.QueryResult;

public class InfluxV1Example {
    public static void main(String[] args) {
        String url = System.getenv("INFLUX_URL");
        String username = System.getenv("INFLUX_USERNAME");
        String password = System.getenv("INFLUX_PASSWORD");
        String database = System.getenv("INFLUX_DATABASE");

        InfluxDB client = InfluxDBFactory.connect(url, username, password);
        try {
            client.setDatabase(database);

            Point point = Point.measurement("cpu")
                .time(System.currentTimeMillis(), TimeUnit.MILLISECONDS)
                .tag("host", "api-01")
                .tag("region", "hn")
                .addField("usage_user", 12.4d)
                .addField("usage_system", 4.1d)
                .build();

            client.write(point);

            Query query = new Query(
                "SELECT mean(\"usage_user\") " +
                "FROM \"cpu\" WHERE time > now() - 1h"
            );
            QueryResult result = client.query(query);
            System.out.println(result);
        } finally {
            client.close();
        }
    }
}
~~~

InfluxDBFactory.connect() tạo client dùng lại cho các thao tác. Không tạo client mới cho từng point; việc tái sử dụng giúp giảm kết nối và chi phí thiết lập HTTP.

### 5.2. Batch write

V1 client hỗ trợ batch mode với buffer và flush interval:

~~~java
client.enableBatch(BatchOptions.DEFAULTS);
~~~

Khi bật batch:

- Point được gom lại trước khi gửi, giúp giảm số HTTP request.
- Có thể cấu hình số action, buffer size, flush interval và jitter theo workload.
- Cần đóng client khi ứng dụng dừng để flush các điểm còn trong buffer.
- Không coi việc gọi write() trong batch mode là xác nhận server đã lưu point; theo dõi lỗi async và shutdown flush.

Trong ví dụ production, nên cấu hình BatchOptions tường minh theo tốc độ ingest và memory budget, thay vì dùng mặc định không đo đạc.

### 5.3. Xác thực và compatibility

Với InfluxDB 1.x, xác thực có thể được bật/tắt theo cấu hình server; khi bật, client truyền username/password hoặc thông tin xác thực được hỗ trợ bởi server. Nếu dùng reverse proxy, kiểm tra TLS và cách proxy chuyển tiếp header.

Khi dùng v1 client với InfluxDB 2.x compatibility API, phải kiểm tra database/retention policy mapping và token/authorization của v2 server. Compatibility API không tự biến mọi API v1 thành API quản trị v2.

## 6. Ví dụ kết nối InfluxDB 2.x

### 6.1. Ghi bằng WriteApiBlocking và query Flux

V2 client nhận URL, token, organization và bucket:

~~~java
import java.time.Instant;
import java.util.List;

import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.QueryApi;
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;
import com.influxdb.query.FluxRecord;
import com.influxdb.query.FluxTable;

public class InfluxV2Example {
    public static void main(String[] args) {
        String url = System.getenv("INFLUX_URL");
        char[] token = System.getenv("INFLUX_TOKEN").toCharArray();
        String org = System.getenv("INFLUX_ORG");
        String bucket = System.getenv("INFLUX_BUCKET");

        try (InfluxDBClient client =
                 InfluxDBClientFactory.create(url, token, org, bucket)) {

            WriteApiBlocking writeApi = client.getWriteApiBlocking();
            Point point = Point.measurement("temperature")
                .addTag("room", "server-room-1")
                .addField("celsius", 24.7d)
                .time(Instant.now().toEpochMilli(), WritePrecision.MS);

            writeApi.writePoint(point);

            String flux =
                "from(bucket: \"" + bucket + "\") " +
                "|> range(start: -1h) " +
                "|> filter(fn: (r) => " +
                "r._measurement == \"temperature\" and " +
                "r._field == \"celsius\")";

            QueryApi queryApi = client.getQueryApi();
            List<FluxTable> tables = queryApi.query(flux);
            for (FluxTable table : tables) {
                for (FluxRecord record : table.getRecords()) {
                    System.out.println(
                        record.getTime() + " " +
                        record.getValueByKey("_value")
                    );
                }
            }
        }
    }
}
~~~

WriteApiBlocking phù hợp khi ứng dụng cần biết kết quả ghi trong luồng hiện tại và muốn code dễ theo dõi. Với ingest throughput cao, dùng WriteApi bất đồng bộ có batching; đăng ký callback để nhận write success/error và đóng API/client khi shutdown để flush dữ liệu đang chờ.

### 6.2. Token và quyền

Token v2 gắn với organization và quyền trên bucket. Ứng dụng ghi chỉ cần write permission; ứng dụng query chỉ cần read permission. Management API cần quyền riêng. Tránh dùng operator token cho service runtime nếu một token giới hạn theo bucket đã đủ.

### 6.3. InfluxQL compatibility trên InfluxDB 2.x

Nếu ứng dụng chưa chuyển Flux và vẫn dùng InfluxQL:

- Bật và cấu hình InfluxDB 2.x compatibility API theo tài liệu server.
- Dùng v1 client cho InfluxQL qua compatibility endpoint.
- Xác định rõ database/retention policy tương ứng bucket.
- Kiểm tra cách xác thực token và mapping org/bucket trước khi triển khai.

Không giả định QueryApi Flux của v2 client sẽ tự chuyển InfluxQL thành Flux.

## 7. Ví dụ kết nối InfluxDB 3.x

### 7.1. Ghi point và query SQL

V3 client dùng host, database và database token:

~~~java
import java.time.Instant;
import java.util.stream.Stream;

import com.influxdb.v3.client.InfluxDBClient;
import com.influxdb.v3.client.Point;

public class InfluxV3Example {
    public static void main(String[] args) {
        String host = System.getenv("INFLUX_URL");
        char[] token = System.getenv("INFLUX_TOKEN").toCharArray();
        String database = System.getenv("INFLUX_DATABASE");

        try (InfluxDBClient client =
                 InfluxDBClient.getInstance(host, token, database)) {

            Point point = Point.measurement("temperature")
                .setTag("room", "server-room-1")
                .setField("celsius", 24.7d)
                .setTimestamp(Instant.now());

            client.writePoint(point);

            String sql =
                "SELECT time, room, celsius " +
                "FROM temperature " +
                "WHERE time >= now() - INTERVAL '1 hour' " +
                "ORDER BY time DESC LIMIT 100";

            try (Stream<Object[]> rows = client.query(sql)) {
                rows.forEach(row -> System.out.println(
                    "time=" + row[0] +
                    ", room=" + row[1] +
                    ", celsius=" + row[2]
                ));
            }
        }
    }
}
~~~

V3 client query trả Stream<Object[]>; phải đóng stream sau khi đọc để giải phóng Flight/Arrow resources. Dùng try-with-resources cho cả client và stream.

### 7.2. SQL và InfluxQL

V3 client hỗ trợ query bằng SQL hoặc InfluxQL. SQL là lựa chọn phù hợp khi ứng dụng cần join/aggregate theo cú pháp SQL và tích hợp với hệ sinh thái Arrow/Flight. InfluxQL hữu ích khi chuyển ứng dụng cũ và muốn giữ query gần với InfluxDB 1.x.

Không dùng Flux làm query language chính cho InfluxDB 3. V2 /api/v2/query và Flux client không phải đường truy vấn dữ liệu InfluxDB 3.

### 7.3. HTTP write và Flight query là hai đường kết nối

V3 client tạo write client dùng HTTP API và query client dùng Arrow Flight/gRPC. Điều này ảnh hưởng cấu hình mạng:

- HTTP(S) write cần endpoint và quyền ghi database.
- Query Flight cần endpoint gRPC, TLS và HTTP/2.
- Nếu đặt proxy/load balancer trước server, phải bật HTTP/2 end-to-end cho Flight.
- Firewall cần cho phép cổng Flight/query của deployment; không chỉ mở HTTP port.

Trong InfluxDB 3 Core/Enterprise self-hosted, cổng HTTP mặc định thường là 8181; cloud endpoint có host/port do dịch vụ cung cấp. Dùng endpoint chính xác của môi trường, không hard-code localhost trong production.

### 7.4. Write API tương thích v2

V3 Java client có tùy chọn gửi write qua v2 API endpoint hoặc v3 API endpoint. Với một số dịch vụ InfluxDB 3 clustered/cloud, write mặc định dùng v2 endpoint. Trên Core/Enterprise, có thể chọn v3 endpoint bằng WriteOptions.useV2Api(false).

noSync chỉ dùng được với v3 write endpoint; nếu bật noSync trong khi vẫn dùng v2 endpoint, client trả lỗi validation. Tùy chọn chấp nhận partial write cũng chỉ áp dụng cho v3 endpoint; khi server chấp nhận một phần batch, cần đọc chi tiết các dòng bị từ chối qua InfluxDBPartialWriteException.

Không chuyển endpoint chỉ để thử nghiệm trong production. Chọn API theo loại server, write options cần dùng và tài liệu deployment.

## 8. Tổ chức dependency và Java runtime

### 8.1. Chọn JDK trước khi chọn version client

| Java runtime | Hướng chọn |
| --- | --- |
| JDK 8 | V1 client; hoặc v2 client nhánh 6.x nếu chức năng cần dùng tương thích |
| JDK 11 | V1 client; hoặc v2 client nhánh 6.x |
| JDK 17 | V1, v2 8.x và v3 hiện hành đều có thể là lựa chọn; kiểm tra dependency tree |
| JDK 21 | V2 8.x và v3 hiện hành; kiểm thử Arrow/gRPC với runtime |
| JDK 25 | V3 client hiện hành hỗ trợ tới JDK 25; bổ sung JVM option mà README yêu cầu |

V1 client công bố Java 8+. V2 client repository ghi 8.x yêu cầu Java 17+, nhánh 6.x dành cho JDK cũ. V3 client README hiện hành yêu cầu Java 17 và tương thích tới Java 25.

### 8.2. Không khai báo đồng thời các client chỉ vì muốn hỗ trợ mọi version

Một service nên có một adapter cho phiên bản server được triển khai. Nếu sản phẩm thật sự cần kết nối nhiều thế hệ, có thể tạo module adapter riêng:

- influx-v1-adapter: phụ thuộc org.influxdb:influxdb-java.
- influx-v2-adapter: phụ thuộc com.influxdb:influxdb-client-java.
- influx-v3-adapter: phụ thuộc com.influxdb:influxdb3-java.

Định nghĩa interface nghiệp vụ chung như writeCpuSample() hoặc queryTemperatureRange(), sau đó cài đặt riêng từng adapter. Không để domain model phụ thuộc trực tiếp vào Point, WriteApiBlocking, FluxTable hoặc Stream<Object[]>.

### 8.3. Quản lý version và dependency conflict

- Pin version rõ ràng trong pom.xml, Gradle version catalog hoặc dependency management.
- Dùng Maven Enforcer/Gradle dependency insight để phát hiện nhiều phiên bản OkHttp, gRPC, Arrow hoặc Jackson.
- Kiểm tra release notes trước khi nâng client; thay đổi JDK baseline là breaking change.
- Không dùng LATEST, RELEASE, latest.release hoặc version range trong production vì build có thể thay đổi mà không sửa source.
- Chạy integration test với đúng InfluxDB server version, không chỉ unit test Point builder.

## 9. Các quy tắc ghi dữ liệu dùng chung

### 9.1. Dùng đúng tag, field và timestamp

- Tag dành cho chiều phân loại/lọc có tập giá trị tương đối ổn định, ví dụ host, region, device_type.
- Field dành cho giá trị đo, ví dụ temperature, usage_user, voltage.
- Timestamp nên xuất phát từ thời điểm đo/sự kiện; nếu không có timestamp, xác định rõ có dùng thời điểm ingest hay không.

Không đưa UUID/request ID thay đổi liên tục vào tag nếu không cần truy vấn theo chiều đó; cardinality cao làm tăng chi phí lưu trữ và index.

### 9.2. Precision phải khớp timestamp

V1 client dùng TimeUnit khi gọi Point.time(). V2 client dùng WritePrecision. V3 client nhận Instant hoặc timestamp theo API. Chọn đúng precision:

| Precision | Ví dụ | Sử dụng |
| --- | --- | --- |
| Seconds | TimeUnit.SECONDS, WritePrecision.S | Thiết bị phát một mẫu mỗi giây hoặc chậm hơn |
| Milliseconds | TimeUnit.MILLISECONDS, WritePrecision.MS | Timestamp từ Java Instant.toEpochMilli() |
| Microseconds | WritePrecision.US | Nguồn có độ phân giải microsecond |
| Nanoseconds | WritePrecision.NS | Nguồn có timestamp nanosecond |

Lỗi phổ biến là truyền epoch milliseconds nhưng khai báo nanoseconds; thời gian sẽ nhảy sai hàng triệu lần. Khi dùng Instant, ưu tiên API nhận Instant trực tiếp hoặc chuyển đổi kèm precision tường minh.

### 9.3. Field type nhất quán

Trong cùng measurement/field, tránh lúc ghi số nguyên, lúc ghi string hoặc boolean nếu server không hỗ trợ thay đổi kiểu theo cách đó. Chuẩn hóa đơn vị và kiểu dữ liệu trước khi gọi client. Nếu ý nghĩa khác nhau, dùng field/measurement khác nhau.

### 9.4. Point identity và ghi lại

Point được nhận diện bởi measurement, tag set và timestamp. Ghi lại cùng identity thường cập nhật field tại point đó theo quy tắc merge của InfluxDB, vì vậy:

- Timestamp phải phản ánh đúng event time.
- Retry nên giữ nguyên timestamp của sự kiện.
- Nếu một batch có thể được gửi lại, thiết kế ghi idempotent.
- Không sinh timestamp mới ở mỗi lần retry nếu đó là cùng một sự kiện.

### 9.5. Dùng builder thay vì tự nối line protocol

Point builder của các client tự xử lý escaping tag/field theo thư viện. Nếu tự tạo line protocol, phải escape đúng dấu phẩy, khoảng trắng, dấu bằng, dấu nháy và kiểu dữ liệu. Dữ liệu đầu vào có ký tự đặc biệt có thể làm hỏng cả batch nếu không escape đúng.

## 10. Batch write, retry và quản lý vòng đời client

### 10.1. Khi nào dùng synchronous write?

Synchronous/blocking write phù hợp khi:

- Lưu lượng thấp hoặc vừa.
- Cần xử lý lỗi ngay tại call site.
- Ứng dụng cần xác nhận request đã hoàn thành trước bước kế tiếp.
- Muốn ví dụ và luồng điều khiển đơn giản.

Không tạo client mới cho mỗi point; giữ client dùng chung theo lifecycle của ứng dụng.

### 10.2. Khi nào dùng asynchronous/batch write?

Batch phù hợp với telemetry agent hoặc service nhận nhiều event:

- Gom nhiều point thành request để giảm overhead HTTP.
- Đặt batch size và flush interval theo throughput.
- Dùng jitter để nhiều agent không flush cùng thời điểm.
- Đăng ký callback/error handler để biết batch nào thất bại.
- Giới hạn buffer để tránh tăng heap khi server mất kết nối.

V1 client có enableBatch() và BatchOptions. V2 client có WriteApi bất đồng bộ và WriteApiBlocking. V3 client có batch write APIs/line protocol records; chọn API theo yêu cầu đồng bộ, partial acceptance và loại endpoint.

### 10.3. Retry không đồng nghĩa exactly-once

Retry giúp phục hồi lỗi mạng tạm thời, nhưng không tự bảo đảm mỗi point chỉ được ghi đúng một lần. Client có thể không nhận được response dù server đã xử lý request. Khi retry:

- Giữ timestamp và tag set ổn định.
- Phân biệt lỗi tạm thời (timeout, 429, 5xx) với lỗi dữ liệu (type conflict, invalid line, unauthorized).
- Dùng backoff có giới hạn và jitter.
- Không retry vô hạn với token sai hoặc line protocol không hợp lệ.
- Với v3 partial write, kiểm tra danh sách line bị lỗi trước khi gửi lại phần lỗi.

### 10.4. Đóng client và flush

- V1: đóng InfluxDB khi ứng dụng dừng; nếu batch đang bật, để client hoàn tất flush trước khi process thoát.
- V2: đóng WriteApi và InfluxDBClient; không bỏ qua callback error của asynchronous writer.
- V3: đóng InfluxDBClient và stream query; Flight/Arrow stream phải được đóng ngay cả khi xử lý row gặp exception.

Dùng lifecycle hook của framework (Spring @PreDestroy, Quarkus shutdown event, Micronaut @PreDestroy) để đóng client. Tránh tạo một client mới trong mỗi request HTTP của ứng dụng.

## 11. Bảo mật kết nối và xác thực

### 11.1. Không nhúng credential vào source code

Lấy URL, token, username/password từ secret manager, environment variable hoặc cấu hình được bảo vệ. Không commit .env, file properties có token thật hoặc log header Authorization.

### 11.2. Quyền tối thiểu

| Server | Credential | Quyền cần có |
| --- | --- | --- |
| InfluxDB 1.x | Username/password hoặc auth theo server | Quyền ghi/query database tương ứng |
| InfluxDB 2.x | API token | Write hoặc Read trên bucket; management API cần quyền riêng |
| InfluxDB 3.x | Database token | Read/Write trên database cần truy cập |

Tách token ghi và token đọc khi service có hai vai trò khác nhau. Thu hồi token khi service bị retire hoặc secret bị lộ.

### 11.3. TLS, proxy và network

- Dùng HTTPS trong production; cài CA/certificate chain hợp lệ.
- Không tắt hostname verification để né lỗi chứng chỉ.
- Với v3 Flight/gRPC, proxy/load balancer phải hỗ trợ HTTP/2.
- Phân biệt HTTP write port và Flight query endpoint.
- Kiểm tra timeout, DNS, keep-alive và connection pool theo latency mạng thực tế.

## 12. Lỗi thường gặp và cách xử lý

| Lỗi/triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| NoSuchMethodError hoặc ClassNotFoundException | Trộn version client/dependency hoặc import nhầm package v1/v2/v3 | Xem dependency tree, kiểm tra import và JDK |
| Server trả 401/403 | Token sai, hết hạn hoặc thiếu quyền | Kiểm tra credential và quyền database/bucket |
| InfluxDB 1.x trả lỗi query Flux | Flux chưa bật hoặc server version không hỗ trợ endpoint | Kiểm tra flux-enabled và version; nếu dùng InfluxQL, chuyển v1 client |
| InfluxDB 2.x không nhận query | Sai org/bucket, token hoặc endpoint | Kiểm tra URL, org, bucket và token scope |
| V2 client query InfluxDB 3 trả 404/unsupported | Gọi /api/v2/query không được hỗ trợ trên InfluxDB 3 | Chuyển sang influxdb3-java và SQL/InfluxQL qua Flight |
| Timestamp nằm ở năm rất xa | Milliseconds bị khai báo là nanoseconds hoặc ngược lại | Kiểm tra epoch unit và WritePrecision/TimeUnit |
| Field type conflict | Cùng field có kiểu dữ liệu không nhất quán | Chuẩn hóa type hoặc đổi field name |
| Dữ liệu thiếu khi dùng batch | Buffer chưa flush, agent tắt sớm hoặc async error không được xử lý | Kiểm tra shutdown hook, callbacks và buffer |
| RESOURCE_EXHAUSTED hoặc lỗi Arrow | Query quá lớn, memory limit hoặc Flight stream không được đóng | Giới hạn time range, đọc streaming, đóng stream |
| Flight SQL không kết nối qua proxy | Proxy không hỗ trợ HTTP/2/gRPC | Kiểm tra cấu hình HTTP/2 end-to-end |
| Executable JAR không tìm thấy gRPC transport | Shade plugin ghi đè META-INF/services | Dùng ServicesResourceTransformer |
| Build thất bại trên JDK 8/11 | Dùng v2 8.x hoặc v3 client yêu cầu JDK 17+ | Chọn client/version phù hợp hoặc nâng JDK |
| V3 write trả partial error | Một số line trong batch không hợp lệ | Đọc InfluxDBPartialWriteException và xử lý từng line lỗi |

## 13. Lộ trình chuyển đổi giữa các thế hệ

### 13.1. Từ InfluxDB 1.x lên 2.x

Nếu đang dùng v1 client và InfluxQL:

1. Kiểm tra InfluxDB 2.x compatibility API cho database/retention policy hiện tại.
2. Có thể tiếp tục dùng v1 client trong giai đoạn chuyển đổi.
3. Nếu muốn chuyển sang Flux, dùng v2 client và chuyển query theo từng use case.
4. Đổi xác thực từ username/password sang token và phân quyền theo bucket.
5. Kiểm thử schema, retention, query semantics và timezone trước cutover.

Không đổi thư viện và query language cùng lúc nếu muốn khoanh vùng lỗi dễ hơn.

### 13.2. Từ InfluxDB 2.x lên 3.x

1. Chuyển dependency từ influxdb-client-java sang influxdb3-java.
2. Chuyển cấu hình organization/bucket sang database/token theo mô hình triển khai InfluxDB 3.
3. Chuyển query Flux sang SQL hoặc InfluxQL.
4. Thay WriteApi/QueryApi bằng writePoint/query của v3 client.
5. Kiểm tra gRPC/HTTP2 và Arrow runtime options.
6. Đối chiếu query result, field names, timestamp và retention sau migration.

Không chỉ đổi URL để mong client v2 hoạt động như cũ: InfluxDB 3 có query API khác.

## 14. Lab: chọn và chạy client theo server

### Bước 1. Xác định server và Java runtime

Ghi lại:

- Phiên bản server InfluxDB.
- API/query language đang bật.
- Java runtime (java -version).
- URL/port và loại credential.
- Ứng dụng cần write, query hay management API.

### Bước 2. Chọn dependency

- InfluxDB 1.x + InfluxQL: thêm org.influxdb:influxdb-java.
- InfluxDB 2.x + Flux: thêm com.influxdb:influxdb-client-java.
- InfluxDB 3 + SQL/InfluxQL: thêm com.influxdb:influxdb3-java.

Kiểm tra Java baseline của dependency trước khi build.

### Bước 3. Ghi một point thử nghiệm

Dùng measurement temperature, tag room=lab-01, field celsius=24.5 và timestamp hiện tại. Ghi bằng đúng client tương ứng. Không dùng credential production trong lab.

### Bước 4. Query point vừa ghi

- InfluxDB 1.x: dùng InfluxQL SELECT * FROM temperature WHERE time > now() - 10m.
- InfluxDB 2.x: dùng Flux from(bucket: "...") |> range(start: -10m).
- InfluxDB 3.x: dùng SQL SELECT * FROM temperature WHERE time >= now() - INTERVAL '10 minutes'.

Kiểm tra timestamp, tag, field và kiểu dữ liệu có khớp point đã ghi.

### Bước 5. Kiểm tra lifecycle

Đóng client và stream. Với batch writer, đợi flush và kiểm tra callback. Chạy lại lab để xác nhận ứng dụng không tạo nhiều client cho cùng một vòng đời.

### Bước 6. Tiêu chí hoàn thành

- Chọn đúng artifact theo server version.
- Build thành công trên JDK mục tiêu.
- Ghi được point có tag, field và timestamp chính xác.
- Query được point bằng query language phù hợp.
- Đóng client/stream đúng cách.
- Giải thích được vì sao v2 client không query InfluxDB 3 qua /api/v2/query.

## 15. Checklist trước khi triển khai

- [ ] Đã xác định chính xác InfluxDB 1.x, 2.x hay 3.x.
- [ ] Đã chọn đúng Java client và query language.
- [ ] Đã xác nhận JDK baseline tương thích với version client.
- [ ] Đã pin version dependency, không dùng dynamic version.
- [ ] Đã kiểm tra dependency tree và loại trừ xung đột Arrow/gRPC/HTTP libraries.
- [ ] Đã cấu hình URL, TLS, proxy và HTTP/2 nếu dùng Flight.
- [ ] Đã lưu token/password trong secret manager hoặc environment.
- [ ] Token chỉ có quyền cần thiết.
- [ ] Đã chọn precision timestamp và kiểm tra epoch unit.
- [ ] Field type và tag schema nhất quán.
- [ ] Đã chọn blocking hay batch writer theo throughput và yêu cầu latency.
- [ ] Đã cấu hình retry/backoff và xử lý partial write.
- [ ] Đã đóng client, writer và stream trong shutdown path.
- [ ] Đã kiểm tra executable JAR merge META-INF/services nếu dùng v3 client.
- [ ] Đã integration test với đúng server version và query language.

## 16. Câu hỏi tự kiểm tra

1. **Client Java nào dành cho InfluxDB 1.x?** org.influxdb:influxdb-java.
2. **Client Java nào dành cho InfluxDB 2.x và Flux?** com.influxdb:influxdb-client-java.
3. **Client Java nào dành cho InfluxDB 3?** com.influxdb:influxdb3-java.
4. **V1 client có dùng với InfluxDB 2.x không?** Có thể dùng qua compatibility API; không có đầy đủ tính năng v2.
5. **V2 client có query InfluxDB 3 qua /api/v2/query không?** Không.
6. **InfluxDB 3 Java client query bằng giao thức nào?** Arrow Flight qua gRPC, dùng SQL hoặc InfluxQL.
7. **V2 client 8.x cần Java baseline nào?** Java 17+; nhánh 6.x dành cho JDK cũ hơn.
8. **V3 client hiện hành cần Java baseline nào?** Java 17 và README công bố tương thích tới Java 25.
9. **Vì sao cần đóng v3 query Stream?** Để giải phóng Flight/Arrow resources.
10. **Vì sao phải pin version dependency?** Tránh build thay đổi không kiểm soát và breaking changes.
11. **Milliseconds khai báo nanoseconds gây hậu quả gì?** Timestamp bị diễn giải sai, point xuất hiện sai thời điểm.
12. **Batch write có bảo đảm exactly-once không?** Không; retry cần giữ point identity và xử lý lỗi có kiểm soát.
13. **Khi nào dùng WriteApiBlocking?** Khi cần luồng ghi đồng bộ và xử lý lỗi tại call site.
14. **Khi nào cần HTTP/2?** Khi truy vấn InfluxDB 3 qua Flight/gRPC hoặc Flight SQL.
15. **Vì sao executable JAR cần merge META-INF/services?** Để gRPC/Arrow tìm được provider và transport implementation.

## 17. Tài liệu tham khảo chính thức

- [InfluxDB v1 Java client — influxdb-java](https://github.com/influxdata/influxdb-java): tương thích InfluxDB 1.x/2.x compatibility API, Java 8+, InfluxQL, Point, POJO và batch write.
- [InfluxDB 2 JVM clients — influxdb-client-java](https://github.com/influxdata/influxdb-client-java): Java/Reactive/Kotlin/Scala clients, API v2, Flux, InfluxQL compatibility và JDK requirements.
- [InfluxDB OSS 2 — Java client library](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/java/): tài liệu Java client của InfluxDB 2.x.
- [InfluxDB 3 Enterprise — Java client library](https://docs.influxdata.com/influxdb3/enterprise/reference/client-libraries/v3/java/): dependency, writePoint, query SQL/InfluxQL và Flight client.
- [InfluxDB 3 Enterprise — Client libraries](https://docs.influxdata.com/influxdb3/enterprise/reference/client-libraries/v3/): kiến trúc HTTP write và Flight query của client v3.
- [InfluxDB 3 Enterprise — v1 client libraries](https://docs.influxdata.com/influxdb3/enterprise/reference/client-libraries/v1/): compatibility của client v1 với API InfluxDB 1.x.
- [InfluxDB 3 Enterprise — Flight SQL Java](https://docs.influxdata.com/influxdb3/enterprise/reference/client-libraries/flight/java-flightsql/): truy vấn SQL bằng Apache Arrow Flight SQL.
- [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/): API client v3, Maven/Gradle, JDK/Arrow và ví dụ write/query.
- [InfluxDB 1.8 API compatibility](https://docs.influxdata.com/influxdb/v2/reference/api/influxdb-1x/): mapping compatibility API giữa InfluxDB 1.8 và 2.x.

**Kết quả cần nhớ:** chọn client theo API và query language của server, sau đó mới kiểm tra Java runtime. V1 client dành cho InfluxQL/API v1; v2 client dành cho Flux/API v2; v3 client dùng HTTP để ghi và Flight/gRPC để query SQL hoặc InfluxQL. InfluxDB 3 hỗ trợ write compatibility nhưng không hỗ trợ query bằng v2 /api/v2/query. Hãy pin dependency, dùng token quyền tối thiểu, kiểm soát timestamp precision, batch/retry có chủ đích và đóng client/stream đúng lifecycle.
