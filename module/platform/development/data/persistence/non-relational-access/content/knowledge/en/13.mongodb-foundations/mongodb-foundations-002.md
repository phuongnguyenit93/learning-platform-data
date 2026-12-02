# Khởi tạo MongoClient, lấy MongoDatabase và MongoCollection

## 1. Bối cảnh: ba đối tượng Java, ba vai trò khác nhau

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java học cách truy cập các mô hình lưu trữ NoSQL như document, key-value, wide-column và graph; trong đó **MongoDB** đại diện cho document database. Chương **MongoDB căn bản** bắt đầu từ thao tác tưởng như đơn giản: **khởi tạo <code>MongoClient</code>, lấy <code>MongoDatabase</code> và <code>MongoCollection</code>**.

Đây là đoạn code cơ bản nhất với **MongoDB Java Sync Driver**:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;

try (MongoClient client =
        MongoClients.create("mongodb://localhost:27017")) {

    MongoDatabase database = client.getDatabase("shop");
    MongoCollection<Document> orders =
            database.getCollection("orders");

    Document pong = database.runCommand(new Document("ping", 1));
    System.out.println(pong.toJson());
    System.out.println(orders.getNamespace().getFullName());
}
~~~

Chương trình này có ba đối tượng quan trọng:

| Đối tượng | Vai trò | Có nên tạo lại cho từng request HTTP? |
|---|---|---|
| <code>MongoClient</code> | Điểm vào tới MongoDB deployment, quản lý cấu hình, topology monitoring và connection pool | **Không**; thường tạo một lần cho vòng đời ứng dụng |
| <code>MongoDatabase</code> | Handle đại diện cho database theo tên, dùng để lấy collection hoặc thực hiện database command | Thường tái sử dụng hoặc lấy từ client; không phải connection mới |
| <code>MongoCollection&lt;T&gt;</code> | Handle đại diện cho collection, kiểu document và các tùy chọn truy cập | Thường tái sử dụng; không tạo một pool riêng |

Đoạn code dùng <code>try-with-resources</code> để đóng client trong một chương trình ngắn. Trong HTTP server, thay vì đóng client sau mỗi thao tác, ứng dụng thường **giữ một client duy nhất và đóng khi shutdown**.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Cài và import đúng Java Sync Driver thay vì trộn sync, reactive hoặc API phiên bản cũ.
2. Hiểu URI MongoDB, tài khoản xác thực, TLS, tên database và việc tạo client.
3. Phân biệt **handle** với **kết nối mạng đã thiết lập**.
4. Tổ chức vòng đời client và connection pool cho ứng dụng nhiều request.
5. Lấy <code>MongoDatabase</code> và <code>MongoCollection&lt;Document&gt;</code> đúng kiểu.
6. Biết khi nào nên dùng <code>Document</code> và khi nào nên đăng ký POJO codec.
7. Kiểm tra kết nối bằng thao tác thực sự như <code>ping</code>, không dùng việc gọi <code>getDatabase()</code> như health check.
8. Thiết lập timeout, quyền truy cập và xử lý lỗi cơ bản.
9. Viết integration test kiểm chứng đọc/ghi thật với MongoDB.

## 2. Mô hình quan hệ giữa client, database và collection

~~~mermaid
flowchart TD
    A["Java application"] --> B["MongoClient<br/>thread-safe, connection pools"]
    B --> C["MongoDatabase: shop"]
    C --> D["MongoCollection<Document>: orders"]
    C --> E["MongoCollection<Document>: customers"]
    B --> F["MongoDatabase: audit"]
    F --> G["MongoCollection<Document>: events"]
    B -.-> H["MongoDB deployment<br/>standalone / replica set / sharded cluster"]
~~~

<code>MongoClient</code> đại diện cho một **MongoDB deployment**, không phải một TCP socket duy nhất. Trong triển khai thực, driver có thể duy trì kết nối theo server/topology để đáp ứng lệnh, đồng thời quản lý một hoặc nhiều connection pool tùy cấu hình.

Một client có thể cung cấp nhiều database handle. Mỗi database lại cung cấp nhiều collection handle. Những handle này lưu **ngữ cảnh cấu hình và tên đích** chứ không tương đương với việc đã mở một database trên server.

### 2.1. Một mô hình tư duy hữu ích

~~~text
MongoClient
  ├── Connection settings
  ├── Authentication / TLS / topology
  ├── Monitoring và connection pools
  ├── MongoDatabase("shop")
  │     ├── MongoCollection<Document>("orders")
  │     └── MongoCollection<Document>("customers")
  └── MongoDatabase("audit")
        └── MongoCollection<Document>("events")
~~~

Lỗi thiết kế thường gặp là tạo mỗi đối tượng như một kết nối vật lý:

~~~java
// Sai về tư duy: gọi getDatabase không phải "mở socket mới".
MongoDatabase shop = client.getDatabase("shop");
MongoCollection<Document> orders = shop.getCollection("orders");
~~~

Đây chỉ là thao tác lấy handle. Connection thực được driver quản lý khi một operation cần giao tiếp với server.

### 2.2. Client không phải phiên giao dịch

Một <code>MongoClient</code> dùng chung **không làm mọi truy vấn tự trở thành một transaction**. Nếu cần transaction, phải tạo <code>ClientSession</code> và sử dụng session đó đúng cách trong các lệnh thuộc transaction. Bài này tập trung xây dựng đường truy cập ban đầu; transaction là cơ chế bổ sung với điều kiện deployment riêng.

## 3. Chọn đúng MongoDB Java driver và dependency

MongoDB có nhiều lựa chọn Java API. Trong bài này, các ví dụ dùng **MongoDB Java Sync Driver dòng 5.x**, với package <code>com.mongodb.client</code>.

| Lựa chọn | Đặc tính | Khi dùng |
|---|---|---|
| **Sync Driver** | Các lệnh như <code>find()</code>, <code>insertOne()</code> chờ kết quả theo API đồng bộ | Service Java đồng bộ, batch, công cụ CLI, luồng worker truyền thống |
| Reactive Streams Driver | Publisher và execution phi đồng bộ theo Reactive Streams | Ứng dụng dùng pipeline/reactive với backpressure |
| Spring Data MongoDB | Abstraction repository/template, quản lý bean và nhiều tiện ích tích hợp | Dự án Spring chọn abstraction này |
| Driver MongoDB API đời cũ | Tên class/method có thể khác | Chỉ dùng khi bảo trì hệ thống legacy có kế hoạch nâng cấp |

Không trộn một <code>com.mongodb.client.MongoClient</code> với <code>com.mongodb.reactivestreams.client.MongoCollection</code>. Hai API có kiểu kết quả và mô hình thực thi khác nhau.

### 3.1. Maven

~~~xml
<dependencies>
    <dependency>
        <groupId>org.mongodb</groupId>
        <artifactId>mongodb-driver-sync</artifactId>
        <version>5.3.1</version>
    </dependency>
</dependencies>
~~~

Phiên bản trên là **ví dụ minh họa một phiên bản thuộc dòng 5.x**, không phải khẳng định phiên bản mới nhất. Trong dự án thật, chọn phiên bản còn được hỗ trợ, đồng bộ với dependency management/BOM của dự án và kiểm tra compatibility với MongoDB server/JDK đang triển khai.

Nếu dùng Spring Boot, kiểm tra dependency transitively managed trước khi tự pin version để tránh nhiều phiên bản BSON/driver xung đột.

### 3.2. Gradle

~~~groovy
dependencies {
    implementation 'org.mongodb:mongodb-driver-sync:5.3.1'
}
~~~

Chỉ cần một trong hai công cụ build. Một số project dùng dependency catalog hoặc dependency management thay vì khai báo trực tiếp version.

### 3.3. Các import chuẩn

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
~~~

Đặc biệt, <code>MongoClients</code> (số nhiều) là **factory** với phương thức <code>create(...)</code>; <code>MongoClient</code> (số ít) là interface/handle ứng dụng giữ để dùng và đóng.

## 4. Chuẩn bị MongoDB trước khi chạy Java

Cần một MongoDB deployment có thể truy cập được, ví dụ:

- MongoDB trên máy phát triển, listen tại <code>localhost:27017</code>.
- MongoDB trong Docker hoặc Kubernetes, với địa chỉ phù hợp mạng của ứng dụng.
- MongoDB replica set/sharded deployment.
- MongoDB Atlas hoặc dịch vụ quản lý tương thích driver.

Không giả định mọi deployment đều dùng cùng host, port, authentication database hoặc TLS. Một URI chạy được từ terminal trên host có thể **không chạy được từ container ứng dụng** vì <code>localhost</code> trong container trỏ tới chính container đó.

### 4.1. Connection string cơ bản

~~~text
mongodb://localhost:27017
~~~

URI này phù hợp với **môi trường học tập** có MongoDB chạy local và cho phép kết nối tương ứng. Nó không tự bật xác thực, TLS hoặc kết nối tới một cluster từ xa.

Ví dụ URI với thông tin kết nối đầy đủ hơn:

~~~text
mongodb://app_reader:REDACTED@mongo.example.internal:27017/shop?authSource=admin&tls=true
~~~

Trong ví dụ, <code>REDACTED</code> chỉ là placeholder; không dùng làm mật khẩu thật. <code>shop</code> trong đường dẫn URI có vai trò trong database mặc định/thiết lập xác thực theo ngữ nghĩa connection string; <code>authSource=admin</code> chỉ rõ database lưu credential, **không bắt buộc truy vấn dữ liệu ở admin**.

Với triển khai dùng DNS SRV:

~~~text
mongodb+srv://app_user:REDACTED@cluster.example.mongodb.net/shop
~~~

Cú pháp <code>mongodb+srv</code> dùng tra cứu DNS SRV/TXT và có mặc định TLS phù hợp với loại URI, trừ khi bị ghi đè hợp lệ. Cần kiểm tra DNS, network allowlist, CA trust, xác thực và bảo mật phù hợp hạ tầng.

### 4.2. Đừng đưa mật khẩu vào mã nguồn

Một cách thiết kế là đọc URI từ biến môi trường:

~~~java
String uri = System.getenv("MONGODB_URI");

if (uri == null || uri.isBlank()) {
    throw new IllegalStateException("MONGODB_URI is required");
}

MongoClient client = MongoClients.create(uri);
~~~

Trong production, có thể dùng secret manager hoặc cơ chế cấu hình an toàn tương đương; tuyệt đối không in nguyên connection string chứa credentials trong log/exception không được kiểm soát. Nếu username/password có ký tự đặc biệt trong URI, cần percent-encode đúng theo quy tắc URI. Không thử nối chuỗi username/password thủ công khi không rõ escaping.

## 5. Cách đơn giản nhất để tạo MongoClient

API factory cơ bản:

~~~java
MongoClient client = MongoClients.create(
        "mongodb://localhost:27017");
~~~

Với connection string, driver phân tích seed hosts, phương thức xác thực, tùy chọn TLS, replica-set discovery và các cấu hình liên quan để tạo client phù hợp. Việc khởi tạo object không đồng nghĩa driver đã có một cuộc trao đổi command thành công với server.

### 5.1. Dùng MongoClientSettings khi cần kiểm soát cấu hình

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

ConnectionString connectionString =
        new ConnectionString(System.getenv("MONGODB_URI"));

MongoClientSettings settings = MongoClientSettings.builder()
        .applyConnectionString(connectionString)
        .build();

MongoClient client = MongoClients.create(settings);
~~~

<code>MongoClientSettings</code> thích hợp khi cần tùy chỉnh timeout, pool, codec registry, retry policy hoặc listener một cách có kiểm soát.

### 5.2. Không tạo client cho mỗi request

Phản ví dụ:

~~~java
// ANTI-PATTERN: kết nối mới/pool mới theo từng request.
OrderView findOrder(String id) {
    try (MongoClient client =
            MongoClients.create(System.getenv("MONGODB_URI"))) {
        MongoDatabase db = client.getDatabase("shop");
        // Đọc dữ liệu rồi trả.
        // ...
    }
}
~~~

Cách này gây chi phí khám phá topology, xác thực, tạo pool và socket lặp lại khi tải tăng. Nhiều request đồng thời cũng dễ tạo số lượng kết nối vượt khả năng server.

Thiết kế đúng hơn là dùng client **singleton theo lifecycle của ứng dụng**, inject vào repository và đóng khi application shutdown.

## 6. Khởi tạo MongoDatabase

Sau khi có <code>MongoClient</code>:

~~~java
MongoDatabase shopDb = client.getDatabase("shop");
~~~

Đây là một handle có tên database. Có thể gọi:

~~~java
String databaseName = shopDb.getName();
System.out.println(databaseName); // shop
~~~

### 6.1. getDatabase không phải CREATE DATABASE

Trong MongoDB, database/collection thường được tạo vật lý khi có thao tác ghi thích hợp hoặc khi gọi lệnh tạo tương ứng. <code>client.getDatabase("shop")</code> **không khẳng định database shop đã tồn tại trên server**.

Cũng vậy, MongoDB sẽ không yêu cầu driver Java giữ một “connection chuyên dụng cho shop”. Client dùng topology/pool chung để chạy các operation trên database handle.

### 6.2. Không tự coi URI path và getDatabase là cùng một thao tác

Có thể đọc database được khai báo trong connection string:

~~~java
ConnectionString cs =
        new ConnectionString(System.getenv("MONGODB_URI"));

String databaseFromUri = cs.getDatabase();
// Giá trị có thể null nếu URI không chỉ rõ database.
~~~

Ứng dụng vẫn thường cấu hình **database dữ liệu đích** tường minh bằng <code>getDatabase("shop")</code> hoặc một giá trị cấu hình <code>MONGODB_DATABASE</code>. Việc chỉ rõ <code>authSource</code> không tự làm thay đổi đối tượng <code>MongoDatabase</code> đã chọn.

### 6.3. Tên database là dữ liệu cấu hình

Không nhận tên database tùy ý từ HTTP request rồi gọi <code>getDatabase(requestParameter)</code> nếu kiến trúc không có cơ chế multi-tenant và authorization phù hợp. Việc tạo handle theo tên là dễ, nhưng kiểm soát quyền, cách ly tenant, quota, dữ liệu backup và metadata là các trách nhiệm khác.

## 7. Khởi tạo MongoCollection<Document>

~~~java
MongoCollection<Document> orders =
        shopDb.getCollection("orders");
~~~

Khi dùng <code>Document</code>, một document là cấu trúc BSON/JSON-like với các field có kiểu. Ví dụ:

~~~java
Document order = new Document("_id", "ord-1001")
        .append("customerId", "cust-01")
        .append("status", "CREATED")
        .append("totalCents", 259000L);
~~~

<code>MongoCollection&lt;Document&gt;</code> cho phép những thao tác như <code>insertOne</code>, <code>find</code>, <code>updateOne</code>, <code>deleteOne</code> trên collection đích.

### 7.1. getCollection cũng không tự tạo collection trên server

~~~java
MongoCollection<Document> events =
        shopDb.getCollection("events");

System.out.println(events.getNamespace().getFullName());
// shop.events
~~~

<code>getNamespace()</code> hiển thị tên đích trong handle. Không có thao tác network cần thiết để kết luận collection có tồn tại hoặc quyền user có cho phép truy cập không. Muốn chắc chắn database đang phục vụ đúng hoạt động, phải gửi command hoặc query.

### 7.2. Collection handle mang cấu hình riêng của operation

Có thể tạo một biến thể handle:

~~~java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;

MongoCollection<Document> importantOrders = shopDb
        .getCollection("orders")
        .withReadPreference(ReadPreference.primary())
        .withReadConcern(ReadConcern.MAJORITY)
        .withWriteConcern(WriteConcern.MAJORITY);
~~~

Các phương thức <code>withReadPreference</code>, <code>withReadConcern</code>, <code>withWriteConcern</code> trả **handle được cấu hình lại**; không phải lệnh mở transaction hay thay đổi write concern trên server cho mọi người dùng.

Không chọn những mức consistency cao hoặc thấp chỉ vì ví dụ trên: hãy phân tích khả năng chịu lỗi, latency, replication và yêu cầu nghiệp vụ của từng use case.

## 8. Khi nào driver thực sự mở kết nối và gửi command?

Sự khác biệt then chốt:

~~~text
MongoClients.create(uri)
        |
        v
    MongoClient handle
        |
        +-- getDatabase("shop")  -> MongoDatabase handle
                                  |
                                  +-- getCollection("orders")
                                        -> MongoCollection handle
        |
        +-- runCommand({"ping": 1})
              -> chọn server, lấy connection,
                 giao tiếp mạng, nhận kết quả hoặc lỗi
~~~

Driver có thể khởi động topology monitoring và thiết lập một số connection nền sau khi client được tạo, nhưng **không được coi việc tạo client/handle là kết nối thành công**. Khi một operation thực tế chạy, driver phải chọn server phù hợp và trao đổi dữ liệu qua connection.

### 8.1. Kiểm tra với ping

~~~java
import org.bson.Document;

Document result = shopDb.runCommand(
        new Document("ping", 1));

System.out.println(result.toJson());
~~~

<code>ping</code> là bước kiểm tra kết nối/authentication/server availability cơ bản. Nó không chứng minh user có quyền ghi collection <code>orders</code>, index đã tồn tại, write concern mong muốn có thể được đáp ứng hay mọi replica đều khỏe.

### 8.2. Lỗi có thể chỉ xuất hiện ở operation

Ví dụ lỗi thực tế:

- DNS/seed host sai, server không reachable.
- TLS handshake thất bại hoặc CA không đáng tin.
- Authentication sai hoặc thiếu quyền đọc/ghi.
- Replica set name/topology không khớp.
- Server selection timeout vì driver không chọn được server phù hợp.
- Pool hết connection hoặc có quá nhiều request đồng thời.
- Operation chậm do server, network, index hoặc lock/resource contention.

Do đó, preflight bằng <code>ping</code> có ích nhưng không thay thế **functional health check** phù hợp với operation quan trọng.

## 9. Cấu hình connection pool và timeout ở MongoClientSettings

MongoDB Java Driver quản lý connection pool; ứng dụng **không nên tự quản lý danh sách socket cho từng collection**. Những tham số phổ biến:

| Nhóm | Tham số | Ý nghĩa |
|---|---|---|
| Pool | <code>maxSize</code> | Số connection tối đa trong pool của mỗi server theo cơ chế driver |
| Pool | <code>minSize</code> | Mục tiêu số connection tối thiểu duy trì theo chính sách pool |
| Pool | <code>maxWaitTime</code> | Khoảng đợi tối đa khi cần checkout connection nhưng pool chưa có connection sẵn |
| Cluster | <code>serverSelectionTimeout</code> | Khoảng chờ tìm server thỏa điều kiện read/write |
| Socket | <code>connectTimeout</code> | Giới hạn thiết lập kết nối mạng tới server |
| Socket | <code>readTimeout</code> | Giới hạn chờ đọc dữ liệu ở socket trong các trường hợp áp dụng |
| Operation | <code>maxTimeMS</code> | Giới hạn thời gian thực thi phía server cho operation hỗ trợ |
| Request | End-to-end deadline | Ngân sách tổng do service tự thiết kế, không mặc nhiên bằng một tham số driver |

Các tham số có quan hệ nhưng **khác pha**. Ví dụ, server selection timeout không đồng nghĩa query phải trả kết quả trong ngần ấy thời gian; pool wait không phải thời gian TCP connect; server-side <code>maxTimeMS</code> không bao phủ toàn bộ công việc serialize HTTP của Java.

### 9.1. Ví dụ cấu hình có giới hạn

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

import java.util.concurrent.TimeUnit;

ConnectionString cs =
        new ConnectionString(System.getenv("MONGODB_URI"));

MongoClientSettings settings = MongoClientSettings.builder()
        .applyConnectionString(cs)
        .applyToConnectionPoolSettings(pool -> pool
                .maxSize(50)
                .minSize(0)
                .maxWaitTime(2, TimeUnit.SECONDS))
        .applyToClusterSettings(cluster -> cluster
                .serverSelectionTimeout(5, TimeUnit.SECONDS))
        .applyToSocketSettings(socket -> socket
                .connectTimeout(3, TimeUnit.SECONDS))
        .build();

MongoClient client = MongoClients.create(settings);
~~~

Đây là **giá trị minh họa**, không phải khuyến nghị chung cho production. Cần đo load, latency, số thread đồng thời, giới hạn connection ở MongoDB server, workload và số instance Java.

Các setting được gọi **sau** <code>applyConnectionString</code> có thể ghi đè những giá trị cùng phạm vi được khai báo trong URI, theo builder semantics của driver. Nên có **một nguồn cấu hình có chủ đích**, tránh vừa nhét thông số vào URI vừa thay đổi chúng rải rác trong mã.

### 9.2. Vì sao không nên maxSize cực lớn?

Nếu có 20 instance service, mỗi client tạo pool tối đa 100 connection cho mỗi server trong topology, tổng khả năng dùng connection rất lớn. Pool lớn làm tăng khả năng concurrency nhưng cũng có thể làm server nghẹt CPU/I/O, tăng queue phía database và giảm tail latency.

Bài toán là **công suất tổng thể**, không phải mỗi client càng nhiều connection càng tốt. Dùng metric checkout wait, pool saturation, query latency, server connection count và áp lực JVM để chọn giá trị.

### 9.3. Một MongoClient có thể có nhiều pool

Ở replica set hoặc sharded deployment, driver quản lý kết nối tới nhiều server thích hợp. Do đó không diễn giải <code>maxSize(50)</code> là “toàn ứng dụng tuyệt đối tối đa 50 socket bất kể topology”. Cần xét số server, monitor connections, số client process và các loại connection khác.

## 10. Thiết kế vòng đời MongoClient chuẩn cho ứng dụng Java

Một nguyên tắc quan trọng: <code>MongoClient</code> được thiết kế để chia sẻ an toàn giữa nhiều thread. Tạo một lần, inject nhiều repository, đóng một lần khi ứng dụng dừng.

### 10.1. Composition root với AutoCloseable

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;

import java.util.Objects;
import java.util.concurrent.TimeUnit;

public final class MongoRuntime implements AutoCloseable {
    private final MongoClient client;
    private final MongoDatabase database;
    private final MongoCollection<Document> orders;

    private MongoRuntime(
            MongoClient client,
            MongoDatabase database,
            MongoCollection<Document> orders) {
        this.client = client;
        this.database = database;
        this.orders = orders;
    }

    public static MongoRuntime fromEnvironment() {
        String uri = requireEnv("MONGODB_URI");
        String databaseName = requireEnv("MONGODB_DATABASE");

        MongoClientSettings settings = MongoClientSettings.builder()
                .applyConnectionString(new ConnectionString(uri))
                .applyToConnectionPoolSettings(pool ->
                        pool.maxSize(50)
                            .maxWaitTime(2, TimeUnit.SECONDS))
                .applyToClusterSettings(cluster ->
                        cluster.serverSelectionTimeout(
                                5, TimeUnit.SECONDS))
                .build();

        MongoClient client = MongoClients.create(settings);
        try {
            MongoDatabase database =
                    client.getDatabase(databaseName);

            // Operation mạng thật: fail fast ở startup.
            database.runCommand(new Document("ping", 1));

            return new MongoRuntime(
                    client,
                    database,
                    database.getCollection("orders"));
        } catch (RuntimeException failure) {
            client.close();
            throw failure;
        }
    }

    private static String requireEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(name + " is required");
        }
        return value;
    }

    public MongoDatabase database() {
        return database;
    }

    public MongoCollection<Document> orders() {
        return orders;
    }

    @Override
    public void close() {
        client.close();
    }
}
~~~

Trong ví dụ, <code>MongoRuntime</code> sở hữu client và được đóng ở **shutdown hook hoặc lifecycle của application**. Không tạo <code>MongoRuntime.fromEnvironment()</code> trong mỗi request. Trong Spring, có thể đăng ký <code>MongoClient</code> làm singleton bean và khai báo lifecycle/close thích hợp.

Một chương trình CLI ngắn có thể:

~~~java
public class MongoCli {
    public static void main(String[] args) {
        try (MongoRuntime mongo = MongoRuntime.fromEnvironment()) {
            System.out.println(
                    mongo.orders().getNamespace().getFullName());
        }
    }
}
~~~

Việc <code>getNamespace()</code> in ra đúng tên chưa thay thế <code>ping</code>; ở đây <code>MongoRuntime.fromEnvironment()</code> đã thực hiện ping trước khi trả về.

### 10.2. Tách cấu hình và repository

~~~mermaid
flowchart TD
    C["App startup / DI container"] --> M["MongoClient singleton"]
    M --> D["MongoDatabase: shop"]
    D --> O["OrdersRepository"]
    D --> U["CustomersRepository"]
    O --> S["OrdersService"]
    U --> S
    S --> H["HTTP handlers / jobs"]
~~~

Repository chỉ nhận collection/database handle đã được cấu hình; không tự mở client, không đọc secret trực tiếp và không chịu trách nhiệm đóng pool. Cách tách này đơn giản hóa kiểm thử và quản lý connection.

### 10.3. Khởi tạo lazy hay ping ngay lúc startup?

Có hai chính sách:

| Chính sách | Lợi ích | Rủi ro / cần quyết định |
|---|---|---|
| **Fail fast**: ping ở startup | Phát hiện URI/auth/network sai trước khi nhận traffic | Nếu database tạm thời không sẵn sàng, service có thể không khởi động |
| **Lazy operation**: không ping | Startup ít phụ thuộc vào trạng thái database tức thời | Lỗi đầu tiên xuất hiện khi người dùng gửi request |

Trong Kubernetes hoặc hệ thống có readiness probe, có thể tách liveness với readiness. Không nên để một database lỗi tạm thời gây vòng lặp restart liveness không cần thiết; readiness có thể báo chưa phục vụ được truy vấn phụ thuộc MongoDB. Hãy định nghĩa rõ behavior khi mất MongoDB sau startup, thay vì chỉ kiểm tra một lần.

## 11. Đọc/ghi tối thiểu để chứng minh collection handle dùng được

Sau khi có collection:

~~~java
MongoCollection<Document> orders =
        mongoRuntime.orders();
~~~

### 11.1. Insert một document

~~~java
import org.bson.Document;
import java.util.Date;

Document order = new Document("_id", "ord-1001")
        .append("customerId", "cust-01")
        .append("status", "CREATED")
        .append("totalCents", 259000L)
        .append("createdAt", new Date());

orders.insertOne(order);
~~~

Trong MongoDB, <code>_id</code> phải duy nhất trong collection; chạy lại lệnh insert cùng ID không tự trở thành idempotent. Có thể nhận duplicate-key error. Khi API có retry, cần thiết kế operation ID hoặc upsert/update condition thích hợp thay vì nuốt exception rồi khẳng định đã hoàn thành.

### 11.2. Find theo _id

~~~java
import com.mongodb.client.model.Filters;
import org.bson.Document;

Document found = orders.find(
        Filters.eq("_id", "ord-1001")).first();

if (found == null) {
    System.out.println("Order does not exist");
} else {
    System.out.println(found.getString("status"));
}
~~~

<code>first()</code> trả <code>null</code> khi không có kết quả. Không nên xem <code>null</code> là lỗi network: nếu query thất bại, driver thường báo exception. Adapter cần phân biệt “không tìm thấy” với “đọc thất bại”, nhất là khi service quyết định retry.

### 11.3. Update có điều kiện

~~~java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.set;

var result = orders.updateOne(
        and(
            eq("_id", "ord-1001"),
            eq("status", "CREATED")),
        set("status", "CONFIRMED"));

if (result.getMatchedCount() == 0) {
    System.out.println("Order missing or status already changed");
}
~~~

Điều kiện nằm trong update trên một document thay vì “đọc trạng thái → kiểm tra Java → cập nhật không điều kiện”, nên giúp giảm rủi ro hai writer cùng ghi đè dựa trên dữ liệu cũ. Để ngăn lost update tổng quát hơn, có thể thêm field <code>version</code> và điều kiện expected version.

### 11.4. Projection để giảm dữ liệu đọc

~~~java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;

Document view = orders
        .find(Filters.eq("_id", "ord-1001"))
        .projection(Projections.include(
                "_id", "status", "totalCents"))
        .first();
~~~

Projection chỉ trả những field cần cho use case, giảm chi phí truyền và deserialize. Nó không thay cho authorization: ứng dụng vẫn cần kiểm tra người dùng có quyền truy cập document hay không.

### 11.5. Phân biệt query và collection handle

~~~java
MongoCollection<Document> orders =
        db.getCollection("orders"); // Không thực thi truy vấn.

Document result =
        orders.find(Filters.eq("_id", "ord-1001")).first();
// Lệnh này mới cần server thực thi.
~~~

Các lệnh khác có thể trả cursor/iterable lazy; cần hiểu thời điểm iteration và resource được cấp phát. Không tạo toàn bộ danh sách document lớn chỉ để đếm/lọc trong Java.

## 12. BSON Document và POJO: lựa chọn lớp biểu diễn

<code>MongoCollection&lt;Document&gt;</code> dễ học vì field linh hoạt. Tuy nhiên, khi hệ thống có schema nghiệp vụ rõ, POJO giúp tăng tính an toàn kiểu dữ liệu và tập trung mapping tại adapter.

### 12.1. Khi dùng Document

~~~java
Document raw = new Document("status", "CONFIRMED")
        .append("totalCents", 259000L);

String status = raw.getString("status");
Long total = raw.getLong("totalCents");
~~~

Mặt trái là lỗi sai tên field, sai BSON type có thể chỉ xuất hiện ở runtime. MongoDB có sự phân biệt giữa <code>Integer</code>, <code>Long</code>, <code>Decimal128</code>, <code>Double</code>, <code>Date</code> và các kiểu BSON khác. Cần tài liệu hóa schema, validation và kiểm thử round-trip.

### 12.2. Đăng ký POJO codec

Ví dụ class kiểu Java Bean:

~~~java
import org.bson.codecs.pojo.annotations.BsonId;

public class OrderRecord {
    @BsonId
    private String id;
    private String status;
    private Long totalCents;

    public OrderRecord() {}

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public Long getTotalCents() {
        return totalCents;
    }

    public void setTotalCents(Long totalCents) {
        this.totalCents = totalCents;
    }
}
~~~

Trong file Java thực tế, public class đặt trong file đúng tên, ví dụ <code>OrderRecord.java</code>.

Đăng ký codec registry:

~~~java
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.codecs.configuration.CodecRegistry;
import org.bson.codecs.pojo.PojoCodecProvider;

import static org.bson.codecs.configuration.CodecRegistries.*;
import static org.bson.codecs.pojo.PojoCodecProvider.builder;

CodecRegistry pojoCodecRegistry = fromRegistries(
        MongoClientSettings.getDefaultCodecRegistry(),
        fromProviders(
                PojoCodecProvider.builder()
                        .automatic(true)
                        .build()));

MongoDatabase typedDb = client
        .getDatabase("shop")
        .withCodecRegistry(pojoCodecRegistry);

MongoCollection<OrderRecord> typedOrders =
        typedDb.getCollection("orders", OrderRecord.class);
~~~

Đoạn code dùng cấu hình POJO codec tự động của dòng driver 5.x. Các quy tắc mapping class, constructor, getter/setter, annotation, generic type và các record Java cần kiểm tra theo phiên bản driver, vì không phải mọi dạng class Java đều được map tự động theo cách giống nhau.

Một POJO có field <code>id</code> không tự nhiên tương đương <code>_id</code> nếu không có cấu hình/annotation mapping phù hợp; trong ví dụ dùng <code>@BsonId</code> để chỉ định rõ.

### 12.3. MongoDatabase có codec registry và MongoCollection dùng class tùy chọn

~~~java
MongoCollection<OrderRecord> typed =
        typedDb.getCollection("orders", OrderRecord.class);

MongoCollection<Document> dynamic =
        typedDb.getCollection("orders", Document.class);
~~~

Đó là hai handle khác kiểu nhìn vào **cùng collection name**, không phải hai collection riêng. Kiểu được dùng quyết định cách codec serialize/deserialize. Cần tránh để POJO mapping và Document mapping bất đồng về kiểu tiền, ngày giờ, ID hoặc null.

### 12.4. Một số điểm BSON cần lưu ý

| Kiểu nghiệp vụ | Cách biểu diễn cần cân nhắc | Rủi ro |
|---|---|---|
| Định danh | <code>ObjectId</code>, <code>String</code>, UUID theo codec rõ | Không nhất quán loại <code>_id</code> giữa bản ghi |
| Tiền tệ | Integer cents hoặc <code>Decimal128</code> | Sai số với floating point |
| Timestamp | BSON Date / Java <code>Date</code>, hoặc codec time phù hợp | BSON Date chỉ giữ độ chính xác milli giây, không giữ zone |
| Trạng thái | String enum chuẩn hóa | Giá trị legacy/khác chữ hoa |
| Trường tùy chọn | Missing/null theo schema | <code>getString()</code> có thể null, mapper lỗi |
| Danh sách | BSON array | Document lớn, update và index multikey |

MongoDB là schemaless ở góc lưu trữ, nhưng ứng dụng nghiệp vụ **không nên không có schema**. Có thể áp dụng validator/schema validation và các test mapping rõ ràng.

## 13. Cấu hình an toàn: credentials, TLS, quyền và bí mật

### 13.1. URI môi trường phát triển không phải production config

Ví dụ đơn giản <code>mongodb://localhost:27017</code> hợp với thử nghiệm local, nhưng production cần cân nhắc:

- User/service identity riêng.
- Least privilege cho đúng database/collection/operation.
- TLS và xác minh chứng chỉ server.
- Quản lý bí mật, rotation, audit log.
- Hạn chế network egress và danh sách IP được phép.
- Quy tắc truy cập qua DNS SRV, replica set và failover.
- Tách quyền tài khoản ứng dụng khỏi quyền quản trị tạo index/drop database.

Không dùng <code>tls=false</code> hay cho phép chứng chỉ không hợp lệ để “sửa nhanh” lỗi kết nối ở production. Nếu TLS handshake thất bại, xử lý CA, DNS hostname và cấu hình mạng đúng nguyên nhân.

### 13.2. Lưu ý về authSource

Một URI có thể chứa:

~~~text
mongodb://app_user:REDACTED@db.internal:27017/shop?authSource=admin
~~~

<code>authSource=admin</code> cho biết database nơi credential được xác thực; <code>shop</code> là database dữ liệu dự định truy cập. Không nhầm rằng người dùng đã được cấp quyền ghi vào <code>shop</code> chỉ vì xác thực thành công ở <code>admin</code>. Authentication và authorization là hai bước khác nhau.

### 13.3. Tên collection không nên là đầu vào không được kiểm soát

Khi dùng multi-tenant hoặc collection-per-tenant, cần có mapping tenant → database/collection an toàn, kiểm soát quota và quyền truy cập. Không lấy tham số người dùng làm tên collection tùy ý để tránh truy cập nhầm dữ liệu hoặc làm phình số collection/index không kiểm soát.

## 14. Xử lý lỗi khi kết nối và khi thao tác

### 14.1. Những lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Điều cần xác minh |
|---|---|---|
| <code>MongoTimeoutException</code> khi chọn server | Server không reachable, topology hoặc replica set không phù hợp | URI, DNS, port, network, logs, server selection |
| Authentication failed | Credential, authSource hoặc cơ chế auth sai | Account, secret, quyền; không log password |
| TLS handshake failure | CA trust, chứng chỉ, hostname hoặc TLS config | Chuỗi chứng chỉ, DNS, config |
| Authorization error | Đã xác thực nhưng không có quyền chạy command | Role trên database/collection |
| Duplicate key | <code>_id</code> hoặc unique index đã tồn tại | Idempotency key, query trước/sau retry |
| Pool checkout wait cao | Pool bão hòa, query chậm giữ connection lâu | Pool metrics, query latency, concurrency |
| Write concern timeout | Không đạt mức xác nhận trong deadline | Replication health, write concern và trạng thái kết quả |
| Codec error | Không có codec hoặc schema BSON không phù hợp | CodecRegistry, POJO mapping, field type |
| Truy vấn trả null | Không có document phù hợp (nếu operation thành công) | Filter, database name, collection name, read preference |

Các tên exception và thời điểm phát sinh tùy driver/version và phương thức được gọi. Đừng phân loại mọi <code>RuntimeException</code> là “MongoDB offline”.

### 14.2. Kết quả ghi timeout có thể chưa xác định

Giả sử:

~~~text
Client gửi INSERT
  -> Server áp dụng ghi
  -> Phản hồi server không đến client
  -> Java thấy timeout
~~~

Từ timeout, caller không thể mặc định rằng insert **chưa từng xảy ra**. Nếu tự tạo ID mới mỗi lần retry, có thể tạo document duplicate về mặt nghiệp vụ dù <code>_id</code> khác nhau.

Giải pháp: stable operation/document ID, unique index, conditional update, retry policy phù hợp và đối soát kết quả khi chưa rõ. Không mặc nhiên thực thi lại bất cứ write nào vì exception.

### 14.3. Nên retry ở tầng nào?

MongoDB driver có các cơ chế retry reads/writes cho những thao tác đủ điều kiện trên deployment hỗ trợ. Ứng dụng không nên thêm một lớp retry vô hạn phía ngoài. Nếu cần retry ở service:

1. Xác định thao tác có idempotent không.
2. Tôn trọng deadline tổng và số lần thử giới hạn.
3. Dùng exponential backoff có jitter khi phù hợp.
4. Phân biệt transient error và validation/authorization/duplicate-key conflict.
5. Theo dõi retry attempts và unknown outcome.
6. Không thực hiện external side effect trong callback được driver/transaction manager tự retry.

## 15. Chọn MongoDB database/collection theo kiến trúc module

Việc dùng MongoDB trong **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** phải phản ánh access pattern của document database, không chỉ là biết cú pháp <code>getCollection()</code>.

### 15.1. Ranh giới collection theo aggregate

Ví dụ hệ thống đặt hàng:

~~~text
MongoDB database: shop

collections:
  orders            -> trạng thái và chi tiết Order aggregate
  customers         -> thông tin khách hàng cần quản lý riêng
  outbox_events     -> sự kiện cùng Mongo transaction với Order
  product_catalog   -> document sản phẩm cho truy vấn theo category
~~~

Không phải mọi tên table trong hệ quan hệ cần biến thành một collection MongoDB. Quyết định embedding vs referencing phụ thuộc đường đọc/ghi, kích thước document, đồng thời và các bất biến cần giữ.

Nếu một dữ liệu thường được cập nhật nguyên tử cùng nhau và quy mô phù hợp, embedding vào cùng document có thể giúp giảm nhu cầu transaction đa document. Nếu dữ liệu phát triển không giới hạn hoặc có vòng đời độc lập, cần cân nhắc tách collection.

### 15.2. Không dùng một MongoClient cho cả bốn công nghệ

<code>MongoClient</code> chỉ quản lý kết nối MongoDB. Redis có driver như Lettuce, Cassandra có <code>CqlSession</code>, Neo4j có <code>Driver</code> riêng. Những đối tượng này có lifecycle và connection pool khác nhau.

~~~text
Java Service
  ├── MongoClient ── MongoDatabase ── MongoCollection
  ├── RedisClient / StatefulRedisConnection
  ├── CqlSession
  └── Neo4j Driver / Session
~~~

Mặc dù có thể đóng gói các adapter dưới một repository interface hoặc application service, điều này không tạo transaction chung xuyên bốn kho. Những dữ liệu ở Redis/Cassandra/Neo4j nếu là projection cần chiến lược đồng bộ, retry và reconciliation riêng.

## 16. Java repository mẫu với collection được inject

Một repository đơn giản không tạo client mới:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.result.InsertOneResult;
import org.bson.Document;

import java.util.Optional;

public final class MongoOrderRepository {
    private final MongoCollection<Document> orders;

    public MongoOrderRepository(
            MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public void create(String id, String customerId) {
        Document document = new Document("_id", id)
                .append("customerId", customerId)
                .append("status", "CREATED");
        orders.insertOne(document);
    }

    public Optional<Document> findById(String id) {
        Document found = orders
                .find(Filters.eq("_id", id))
                .first();
        return Optional.ofNullable(found);
    }
}
~~~

Ví dụ trả <code>Optional&lt;Document&gt;</code> cho ngắn gọn. Với clean architecture, adapter có thể map <code>Document</code> sang <code>Order</code> hoặc DTO riêng để domain không phụ thuộc lớp BSON.

### 16.1. Composition root tạo repository

~~~java
try (MongoRuntime mongo = MongoRuntime.fromEnvironment()) {
    MongoOrderRepository repository =
            new MongoOrderRepository(mongo.orders());

    repository.create("ord-1002", "cust-01");
    repository.findById("ord-1002")
            .ifPresent(doc -> System.out.println(doc.toJson()));
}
~~~

Trong ứng dụng web, <code>MongoRuntime</code> phải sống xuyên các request; snippet ở đây chỉ minh họa app CLI.

### 16.2. Vì sao inject handle tốt hơn inject connection string?

Nếu repository tự đọc URI và tự tạo client, khó quản lý secrets, pool và lifecycle. Khi inject handle:

- Unit test có thể tách logic mapping ra khỏi việc tạo connection.
- Integration test có thể đưa collection từ MongoDB test deployment.
- Có thể cấu hình read/write concern cho nhóm thao tác tại composition root.
- Nhiều repository dùng chung client, giảm số pool và hạn chế rò rỉ tài nguyên.
- Shutdown gọi <code>MongoClient.close()</code> đúng một nơi.

Không biến một <code>MongoCollection</code> handle thành một global mutable object chứa state của request; các tham số filter/DTO nên thuộc từng lời gọi repository.

## 17. Kiểm thử tích hợp với MongoDB thật

### 17.1. Vì sao mock client là chưa đủ?

Mock <code>MongoDatabase.getCollection()</code> có thể chứng minh repository gọi đúng method, nhưng không chứng minh:

- URI có hoạt động không.
- Codec chuyển đổi đúng BSON type hay không.
- User có quyền đọc/ghi không.
- Write concern có được server hỗ trợ không.
- Document thật có được insert/đọc lại đúng không.
- Collection/database thực tế có tồn tại sau operation hay không.

Do đó, cần một integration test chạy MongoDB thật. Có thể dùng Testcontainers trong dự án có Docker test environment hoặc một MongoDB instance được quản lý riêng cho CI.

### 17.2. Ví dụ JUnit 5 + Testcontainers

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.Filters;

import org.bson.Document;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;

import static org.junit.jupiter.api.Assertions.*;

class MongoClientIntegrationTest {
    @Test
    void createsClientGetsHandlesAndPersistsDocument() {
        try (MongoDBContainer mongo =
                new MongoDBContainer("mongo:7.0")) {

            mongo.start();

            try (MongoClient client =
                    MongoClients.create(mongo.getReplicaSetUrl())) {

                MongoDatabase db = client.getDatabase("test_shop");
                MongoCollection<Document> orders =
                        db.getCollection("orders");

                // getDatabase/getCollection chỉ tạo handle.
                assertEquals("test_shop", db.getName());
                assertEquals(
                        "test_shop.orders",
                        orders.getNamespace().getFullName());

                // Các lệnh sau giao tiếp với MongoDB thật.
                db.runCommand(new Document("ping", 1));

                orders.insertOne(
                        new Document("_id", "ord-test-1")
                            .append("status", "CREATED"));

                Document loaded = orders.find(
                        Filters.eq("_id", "ord-test-1")).first();

                assertNotNull(loaded);
                assertEquals(
                        "CREATED",
                        loaded.getString("status"));
            }
        }
    }
}
~~~

Ví dụ yêu cầu các dependency JUnit 5, Testcontainers MongoDB và Docker runtime phù hợp; image tag nên được pin theo chính sách CI/security. Testcontainers tạo môi trường cô lập để tránh phụ thuộc database production, nhưng vẫn cần kiểm tra compatibility của version MongoDB với driver/JDK.

### 17.3. Không để test sửa nhầm production

Một số nguyên tắc:

- Test URI và database name phải tách biệt production.
- Dùng dữ liệu định danh rõ theo test hoặc database tự tạo.
- Không viết test với lệnh <code>dropDatabase()</code> trên client lấy từ URI người dùng đang cấu hình trong môi trường thật.
- Test quyền/role, TLS và replica-set behavior cần môi trường riêng với topology tương ứng.
- Tắt/đóng client, container và cursor đúng lifecycle.

## 18. Kiểm tra cấu hình và tình huống khởi tạo lỗi

| Case | Thiết lập | Kỳ vọng |
|---|---|---|
| Thiếu <code>MONGODB_URI</code> | Biến môi trường rỗng | Fail fast với thông báo cấu hình, không log secret |
| Thiếu <code>MONGODB_DATABASE</code> | Không chỉ định DB | Fail fast, không âm thầm chọn database sai |
| URI sai cú pháp | ConnectionString invalid | Lỗi cấu hình có thể xảy ra khi tạo settings/client |
| Host không reachable | URI trỏ vào địa chỉ không truy cập được | <code>ping</code> thất bại do server selection/connection |
| Credential sai | Bật authentication, truyền secret sai | Operation báo lỗi xác thực, không xem như "không có đơn" |
| User thiếu quyền ghi | User chỉ read collection | <code>ping</code> có thể pass nhưng <code>insertOne</code> thất bại |
| Không có collection | Gọi <code>getCollection()</code> cho tên mới | Handle vẫn có thể lấy; lệnh ghi có thể tạo collection nếu đủ quyền |
| BSON type khác schema | <code>totalCents</code> là string thay Long | Mapping/validation phát hiện sai |
| Quá nhiều request đồng thời | Concurrency cao, pool nhỏ | Pool wait và latency tăng; không tạo client per request |
| Shutdown | App dừng, gọi <code>client.close()</code> | Pool và resource driver được giải phóng |
| Retry insert cùng ID | Insert đã thành công, client retry | Duplicate key được phân loại đúng |
| Mất server sau startup | Ping startup pass, MongoDB mất sau đó | Runtime operation báo lỗi; readiness/monitoring phản ánh đúng |

Có thể viết unit test cho <code>requireEnv()</code>/config parser bằng cách tách cấu hình thành đối tượng inject được; không buộc phải sửa biến môi trường process trong mỗi unit test.

## 19. Troubleshooting: từ symptom đến lớp nguyên nhân

### 19.1. “Tạo MongoClient thành công, nhưng query treo vài giây”

Thường là do client khởi tạo được object Java nhưng không chọn được server hoặc chưa kết nối được khi query bắt đầu. Kiểm tra URI, DNS, firewall, replica set discovery, TLS, credentials và <code>serverSelectionTimeout</code>. Đừng sửa bằng cách mở nhiều MongoClient vì sẽ tạo thêm pool và áp lực connection.

### 19.2. “Ping thành công nhưng insert lỗi unauthorized”

Ping chỉ xác minh được thao tác ping và những điều kiện tối thiểu tương ứng; nó không chứng minh user có quyền <code>insert</code> vào collection. Kiểm tra role của user, database thực sự đang được chọn và policy least privilege.

### 19.3. “Document đọc ra không có field mong muốn”

Kiểm tra database/collection name, field path, projection, BSON type, POJO codec, mapping của <code>_id</code>, read concern/read preference và dữ liệu legacy. Không mặc nhiên kết luận dữ liệu bị mất khi query trên sai collection.

### 19.4. “Đóng client sau request thì request khác lỗi”

Đảm bảo owner của <code>MongoClient</code> là application lifecycle. Repository và từng request không gọi <code>close()</code> trên client chia sẻ. Trong Spring/container, để framework đóng bean đúng lúc application shutdown.

### 19.5. “Pool size tăng nhưng latency không giảm”

Đo timeouts, queueing, CPU, index/query plan, connection checkout wait và server overload. Nếu query đang collection scan, tăng connection có thể làm nhiều truy vấn scan đồng thời và khiến hệ thống chậm hơn.

### 19.6. “Local chạy được, Docker/Kubernetes lỗi”

<code>localhost</code> trong container không phải host MongoDB. Dùng service DNS, network policy, hostname được chứng chỉ TLS xác nhận và URI do môi trường cấp. Với replica set, các hostname được driver khám phá cũng phải reachable từ ứng dụng, không chỉ seed host.

## 20. Checklist chuẩn bị trước production

### 20.1. Lifecycle và cấu hình

- [ ] Chọn chính xác MongoDB Java Sync Driver và pin version tương thích.
- [ ] Một <code>MongoClient</code> dùng chung theo lifecycle ứng dụng; đóng khi shutdown.
- [ ] URI/secret lấy từ cấu hình an toàn; không hard-code credential.
- [ ] TLS và server identity được xác minh theo chính sách.
- [ ] Database name được cấu hình rõ, không phụ thuộc giá trị mơ hồ.
- [ ] <code>MongoDatabase</code>/<code>MongoCollection</code> được inject vào adapter/repository.
- [ ] Pool sizing và các timeout có ngân sách theo SLA.
- [ ] Retry policy, duplicate key và unknown write outcome được phân loại.

### 20.2. Tính đúng đắn và vận hành

- [ ] Schema BSON/POJO, mapping của <code>_id</code> và field type có contract test.
- [ ] Chỉ mục cơ bản dựa trên access pattern; có query plan cho endpoint quan trọng.
- [ ] Read/write concern phù hợp dữ liệu nghiệp vụ.
- [ ] Health check phân biệt liveness/readiness; ping không được coi là bài thử mọi quyền.
- [ ] Metric cho pool checkout, server selection, query latency, retry và error.
- [ ] Integration test dùng database thật, không sửa nhầm production.
- [ ] Có runbook cho server unavailable, TLS/auth error, failover và write timeout.
- [ ] Có backup/restore và retention tương ứng giá trị dữ liệu.

Checklist này không thay thế kiểm tra bảo mật, khả năng chịu lỗi hay kiến trúc phân tán chuyên sâu, nhưng giúp ngăn các lỗi khởi tạo MongoDB thường gặp nhất.

## 21. Bài thực hành tổng hợp: MongoDB Order Repository

**Bối cảnh:** một service Java quản lý đơn hàng. MongoDB là nguồn lưu document; những tính năng đọc nhanh ở Redis, lịch sử trong Cassandra hoặc graph ở Neo4j sẽ được xây dựng ở các chủ đề tiếp theo. Ở đây, nhiệm vụ là tạo và quản lý đường truy cập MongoDB ổn định.

### Phần A — Khởi tạo

1. Cài <code>mongodb-driver-sync</code> theo dependency management của dự án.
2. Tạo MongoDB test deployment, cấu hình <code>MONGODB_URI</code> và <code>MONGODB_DATABASE=shop</code>.
3. Viết <code>MongoRuntime</code> giữ một <code>MongoClient</code>, lấy <code>MongoDatabase</code> và <code>MongoCollection&lt;Document&gt;</code>.
4. Chạy <code>ping</code> lúc startup, xử lý rõ trường hợp sai URI/auth.
5. Đóng client một lần khi ứng dụng kết thúc.

### Phần B — Repository

1. Tạo <code>MongoOrderRepository</code> inject collection <code>orders</code>.
2. Implement <code>create</code> với một ID ổn định, <code>findById</code>, <code>confirmIfCreated</code> và <code>findRecentByCustomer</code>.
3. Thử lọc <code>customerId</code>/<code>status</code> tại server và projection các field cần thiết.
4. Tạo index phù hợp với truy vấn thường dùng và dùng <code>explain</code> để đánh giá.
5. Thêm contract test mapping BSON String/Long/Date và kiểm tra duplicate key.

### Phần C — Cấu hình và lỗi

1. Đo latency/pool behavior với một client dùng chung.
2. Viết một phiên bản cố ý tạo client mỗi request trong môi trường test để so sánh; không dùng ở production.
3. Giới hạn thời gian server selection, connect và pool wait; mô phỏng MongoDB không reachable.
4. Kiểm tra ping thành công nhưng insert unauthorized bằng user chỉ có quyền đọc.
5. Gây timeout ghi và xác minh logic không tự retry nghiệp vụ không idempotent.
6. Xác minh <code>getDatabase</code>/<code>getCollection</code> không thay thế việc kiểm tra server.

### Phần D — Bằng chứng cần nộp

| Bằng chứng | Tiêu chí |
|---|---|
| Dependency | Đúng driver và import, không lẫn reactive API |
| Cấu hình | URI/TLS/auth/database name được quản lý đúng |
| Lifecycle | Một client dùng chung, đóng đúng thời điểm |
| Handle | Lấy đúng <code>MongoDatabase</code>, <code>MongoCollection</code> |
| Chạy thật | Ping, insert, find, conditional update thành công |
| Mapping | Round-trip BSON/POJO và ID đúng kiểu |
| Lỗi | Authentication/authorization/timeout/duplicate được phân loại |
| Hiệu năng | Chứng minh server-side filter và connection reuse |
| An toàn | Không hard-code secret hoặc chạy test phá dữ liệu production |

**Tiêu chí đạt:** chương trình Java tạo và sử dụng một MongoDB client đúng lifecycle, xử lý tên database/collection tường minh, không nhầm handle với kết nối vật lý, biết thời điểm command thực sự tới server và có integration test chứng minh hoạt động đọc/ghi cơ bản.

## 22. Câu hỏi tự đánh giá

1. <code>MongoClients</code> khác <code>MongoClient</code> thế nào?
2. Vì sao tạo <code>MongoClient</code> thành công chưa chứng minh host và credentials hoạt động?
3. <code>MongoDatabase</code> và <code>MongoCollection</code> có sở hữu pool riêng không?
4. Gọi <code>client.getDatabase("shop")</code> có tạo database trên server không?
5. Gọi <code>database.getCollection("orders")</code> có tạo collection hay thực hiện query không?
6. Khi nào nên dùng <code>try-with-resources</code> cho client, và vì sao khác giữa CLI và HTTP server?
7. <code>MongoClientSettings</code> dùng làm gì so với <code>MongoClients.create(uri)</code>?
8. Phân biệt <code>connectTimeout</code>, <code>serverSelectionTimeout</code> và <code>maxWaitTime</code>.
9. Tại sao tăng pool <code>maxSize</code> vô hạn có thể làm server chậm hơn?
10. <code>authSource=admin</code> có tự cấp quyền ghi vào database <code>shop</code> không?
11. Ping thành công chứng minh những điều gì và không chứng minh những điều gì?
12. <code>MongoCollection&lt;Document&gt;</code> và <code>MongoCollection&lt;OrderRecord&gt;</code> khác nhau ở khía cạnh nào?
13. Nếu POJO thiếu codec hoặc không map đúng <code>_id</code>, lỗi có thể xuất hiện ở đâu?
14. Vì sao không nên tạo <code>MongoClient</code> trong constructor của từng repository?
15. Hai request insert cùng <code>_id</code> sẽ gặp điều kiện gì? Idempotency ở đâu?
16. Tại sao write timeout không đồng nghĩa chắc chắn dữ liệu chưa được ghi?
17. Nếu URL <code>mongodb://localhost:27017</code> chạy được trên host nhưng không chạy trong container, nên kiểm tra điều gì?
18. Vì sao một client MongoDB dùng chung không tạo transaction chung với Redis, Cassandra và Neo4j?
19. Một integration test với MongoDB thật kiểm tra được điều gì mà mock collection không chứng minh được?
20. Với production, vì sao cần đặt rõ database/collection, write concern, schema và index theo access pattern thay vì chỉ gọi <code>getCollection()</code> rồi hoàn tất?

**Kết luận:** <code>MongoClient</code> là điểm vào và chủ sở hữu vòng đời kết nối/pool của Java MongoDB Sync Driver; <code>MongoDatabase</code> và <code>MongoCollection&lt;T&gt;</code> là các **handle nhẹ, có thể tái sử dụng** đại diện cho database/collection đích. Gọi <code>getDatabase()</code> hoặc <code>getCollection()</code> không chứng minh server đã kết nối thành công hoặc collection đã tồn tại. Muốn xây ứng dụng NoSQL bền vững, cần tạo client một lần, cấu hình URI/TLS/auth/timeouts/pool đúng, chọn kiểu BSON/codec có hợp đồng, thực hiện command thật để kiểm tra và đóng tài nguyên đúng lifecycle. Đây là nền tảng cho thiết kế truy vấn, chỉ mục, nhất quán, transaction và xử lý lỗi trong các phần MongoDB tiếp theo.
