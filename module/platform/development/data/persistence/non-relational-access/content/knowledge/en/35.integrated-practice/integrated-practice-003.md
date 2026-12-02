# Xây dựng adapter Java với client dùng chung và cấu hình theo môi trường

Trong bài thực hành này, bạn tổ chức lớp truy cập NoSQL sao cho ứng dụng Java tái sử dụng client đúng vòng đời, thay cấu hình theo môi trường và giữ chi tiết driver bên trong adapter. MongoDB, Redis, Cassandra và Neo4j có mô hình dữ liệu khác nhau; mục tiêu là thống nhất cách tổ chức mã và quản lý tài nguyên mà vẫn giữ rõ ngữ nghĩa của từng hệ lưu trữ.

Sản phẩm cần đạt gồm một cổng truy cập theo nhu cầu nghiệp vụ, adapter tương ứng, nơi khởi tạo client tập trung, cấu hình có kiểm tra hợp lệ và quy trình đóng tài nguyên rõ ràng. Các ví dụ sử dụng API đồng bộ và cú pháp Java 17; import được lược bớt. Khi đưa vào dự án, cần chốt dependency và phiên bản driver tương thích với server của môi trường triển khai.

## 1. Tình huống và phạm vi thực hành

Giả sử một dịch vụ cần đọc thông tin khóa học theo mã. Dữ liệu trả về gồm mã khóa học, tiêu đề và cấp độ. Môi trường phát triển có thể dùng một deployment nhỏ, còn môi trường kiểm thử và vận hành có topology, thông tin xác thực, TLS và giới hạn tài nguyên riêng.

Một cách triển khai dễ gặp là mỗi phương thức repository tự tạo client:

```java
// Cách tổ chức cần thay thế.
public CourseView findCourse(String id) {
    try (MongoClient client = MongoClients.create(System.getenv("MONGO_URI"))) {
        // Truy vấn và ánh xạ kết quả.
        return loadCourse(client, id);
    }
}
```

Đoạn mã có đóng tài nguyên, nhưng tạo lại client ở mỗi lần gọi. Với driver có pool, khám phá topology hoặc luồng nền, điều này lặp lại chi phí khởi tạo, làm tăng số kết nối và khiến hành vi dưới tải khác xa một thiết kế tái sử dụng client. Đọc cấu hình ngay trong repository cũng làm khó việc kiểm thử và kiểm soát cấu hình thực tế.

Thiết kế sau tách ba trách nhiệm:

```text
Môi trường triển khai
        |
        v
Đọc và kiểm tra cấu hình
        |
        v
Composition root: tạo client, kiểm tra kết nối, tạo adapter
        |
        v
Service nghiệp vụ --> CatalogReader --> Adapter --> Client/driver --> NoSQL
        |
        v
Khi ứng dụng dừng: ngừng nhận việc, chờ việc đang chạy, đóng tài nguyên
```

Composition root là nơi lắp ráp ứng dụng, chẳng hạn hàm `main` hoặc các bean cấu hình của framework. Đây là nơi quyết định adapter nào được sử dụng và ai chịu trách nhiệm đóng client.

## 2. Định nghĩa cổng theo nhu cầu nghiệp vụ

Không nên bắt đầu bằng một interface có các phương thức như `execute(String query)` hoặc `Object get(String key)`. Chúng đẩy chi tiết driver lên service, làm mất kiểu dữ liệu và không nói rõ hợp đồng sử dụng.

Với tình huống này, cổng có thể nhỏ:

```java
public record CourseView(String id, String title, String level) {
    public CourseView {
        if (id == null || id.isBlank()
                || title == null || title.isBlank()
                || level == null || level.isBlank()) {
            throw new IllegalArgumentException("Invalid course data");
        }
    }
}

public interface CatalogReader {
    Optional<CourseView> findById(String courseId);
}
```

Hợp đồng cần ghi rõ:

- `courseId` phải khác rỗng; service hoặc adapter kiểm tra tại ranh giới đã chọn.
- `Optional.empty()` chỉ có nghĩa không tìm thấy khóa học theo điều kiện đọc hiện tại.
- Lỗi kết nối, timeout, sai quyền và dữ liệu không hợp lệ không được biến thành `Optional.empty()`.
- Phương thức không tự cam kết đọc mới nhất trên toàn cụm. Mức nhất quán phụ thuộc cấu hình và cơ chế đọc được chọn.

Cổng này phục vụ một thao tác đọc có nghĩa giống nhau trong bài tập. Nó không chứng minh bốn hệ quản trị có thể thay thế nhau cho mọi truy vấn, giao dịch hoặc yêu cầu nhất quán. Ví dụ, truy vấn đường đi đồ thị và truy vấn theo partition key của Cassandra cần được thiết kế theo mô hình riêng khi nghiệp vụ sử dụng chúng.

## 3. Xác định đối tượng nào được dùng chung

“Dùng chung client” không có nghĩa mọi đối tượng lấy từ client đều được chia sẻ giữa các luồng.

| Hệ lưu trữ và thư viện minh họa | Đối tượng thường được tái sử dụng | Đối tượng hoặc tình huống cần phạm vi riêng |
|---|---|---|
| MongoDB Java sync driver | `MongoClient`; các handle database/collection | `ClientSession`, trạng thái giao dịch và cursor đang duyệt |
| Redis với Lettuce | `RedisClient`; kết nối dùng cho lệnh thông thường theo thiết kế của thư viện | Kết nối cho thao tác blocking, Pub/Sub hoặc chuỗi lệnh có trạng thái như transaction cần được thiết kế riêng |
| Cassandra Java driver | `CqlSession`, `PreparedStatement` | Builder có thể thay đổi trạng thái; dữ liệu kết quả và trạng thái theo request |
| Neo4j Java driver | `Driver` | `Session`, transaction và kết quả chưa tiêu thụ thuộc phạm vi đơn vị công việc |

Với Lettuce, chia sẻ một kết nối cho các lệnh thông thường không có nghĩa mọi kiểu sử dụng đều an toàn về ngữ nghĩa. Ví dụ, một lệnh blocking có thể giữ đường xử lý trên kết nối; một chuỗi `MULTI`/`EXEC` cũng không nên xen lẫn tùy ý với yêu cầu khác. Không cần thêm connection pool chỉ vì đã dùng Redis; hãy chọn mô hình kết nối dựa trên loại lệnh và đo tải thực tế.

“Một client dùng chung” thường có nghĩa một đối tượng cho một cấu hình đích tương ứng trong một tiến trình ứng dụng. Nếu ứng dụng truy cập hai cụm độc lập hoặc dùng hai danh tính khác nhau, có thể cần hai client. Tránh tạo một singleton toàn cục che giấu việc chúng thực sự khác đích, khác quyền hoặc khác cấu hình.

## 4. Thiết kế cấu hình theo môi trường

### 4.1. Tách cấu hình triển khai khỏi logic truy cập

Một tập biến minh họa:

| Biến | Ý nghĩa | Ví dụ hoặc lưu ý |
|---|---|---|
| `APP_ENV` | Tên môi trường | `dev`, `test`, `staging`, `prod` |
| `DATA_BACKEND` | Adapter được chọn | `mongodb`, `redis`, `cassandra`, `neo4j` |
| `MONGO_URI` | URI MongoDB | Có thể chứa thông tin nhạy cảm; không ghi nguyên văn vào log |
| `MONGO_DATABASE` | Database sử dụng | Tên được cấp quyền rõ ràng |
| `MONGO_POOL_MAX` | Giới hạn pool MongoDB | Số nguyên dương, tính cùng số instance ứng dụng |
| `MONGO_CONNECT_TIMEOUT_MS` | Timeout thiết lập kết nối | Khác timeout lựa chọn máy chủ |
| `MONGO_SELECTION_TIMEOUT_MS` | Timeout lựa chọn máy chủ | Cần phù hợp với ngân sách request |
| `REDIS_URI` | Địa chỉ Redis cho chế độ được chọn | URI standalone không tự biến thành cấu hình Cluster |
| `REDIS_MODE` | Topology Redis | Phân biệt standalone, Sentinel và Cluster |
| `REDIS_COMMAND_TIMEOUT_MS` | Timeout lệnh theo cấu hình client | Không chứng minh lệnh hết timeout là chưa thực thi |
| `CASSANDRA_CONTACT_POINTS` | Điểm liên hệ ban đầu | Danh sách địa chỉ có định dạng được quy định rõ |
| `CASSANDRA_LOCAL_DC` | Datacenter cục bộ của client | Phải khớp topology thực tế |
| `CASSANDRA_KEYSPACE` | Keyspace sử dụng | Tạo schema qua quy trình riêng |
| `NEO4J_URI` | URI và chế độ định tuyến | Phù hợp topology và TLS |
| `NEO4J_DATABASE` | Database Neo4j | Chọn rõ khi deployment có nhiều database |
| Biến xác thực hoặc secret reference | Danh tính truy cập | Lấy từ cơ chế quản lý secret của môi trường |

Không ép tất cả driver dùng một biến `POOL_SIZE` hoặc một biến `TIMEOUT_MS` rồi gán máy móc. Mỗi driver quản lý kết nối và timeout khác nhau. Cấu hình chung chỉ nên chứa phần thực sự chung, còn phần riêng giữ trong cấu hình của từng backend.

Chỉ đọc và kiểm tra nhóm biến của backend được chọn. Một dịch vụ chạy MongoDB không cần có mật khẩu Neo4j để khởi động. Ngược lại, khi chọn Neo4j, thiếu thông tin bắt buộc phải làm khởi động thất bại rõ ràng.

### 4.2. Ví dụ bộ đọc cấu hình cho MongoDB

```java
record MongoConfig(
        String uri,
        String database,
        int maxPoolSize,
        int connectTimeoutMs,
        int selectionTimeoutMs) {

    // Record mặc định sinh toString(); phải tránh làm lộ URI nhạy cảm.
    @Override
    public String toString() {
        return "MongoConfig[uri=<redacted>, database=" + database
                + ", maxPoolSize=" + maxPoolSize
                + ", connectTimeoutMs=" + connectTimeoutMs
                + ", selectionTimeoutMs=" + selectionTimeoutMs + "]";
    }
}

final class EnvConfig {
    static String required(Map<String, String> env, String name) {
        String value = env.get(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing configuration: " + name);
        }
        return value;
    }

    static int positiveInt(Map<String, String> env, String name) {
        String raw = required(env, name);
        try {
            int value = Integer.parseInt(raw.trim());
            if (value <= 0) {
                throw new NumberFormatException();
            }
            return value;
        } catch (NumberFormatException invalid) {
            // Không đưa giá trị gốc vào thông báo lỗi cấu hình.
            throw new IllegalArgumentException(
                    "Configuration must be a positive integer: " + name);
        }
    }

    static MongoConfig mongo(Map<String, String> env) {
        return new MongoConfig(
                required(env, "MONGO_URI"),
                required(env, "MONGO_DATABASE"),
                positiveInt(env, "MONGO_POOL_MAX"),
                positiveInt(env, "MONGO_CONNECT_TIMEOUT_MS"),
                positiveInt(env, "MONGO_SELECTION_TIMEOUT_MS"));
    }
}
```

Đây là kiểm tra cấu hình cơ bản. Dự án thực tế cần thêm kiểm tra giá trị môi trường, backend hợp lệ, giới hạn phù hợp hạ tầng, định dạng URI và quan hệ giữa các timeout. Không đặt một giới hạn số học tùy ý rồi coi đó là cấu hình vận hành tối ưu.

Tên môi trường không nên tự đổi ngữ nghĩa nghiệp vụ. Chẳng hạn, không để `prod` âm thầm dùng retry khác nhưng không có quan sát, hoặc `test` bỏ hoàn toàn kiểm tra quyền/TLS mà sau đó vẫn kết luận đã xác minh cấu hình vận hành. Các khác biệt có chủ đích cần được khai báo và kiểm thử.

### 4.3. Không ghi secret cùng cấu hình thông thường

URI, mật khẩu và token có thể xuất hiện qua `toString`, thông báo ngoại lệ, log debug hoặc endpoint hiển thị cấu hình. Redact ở lớp cấu hình là một bước, nhưng vẫn phải kiểm tra đường log của driver và cơ chế báo lỗi.

Không commit mật khẩu mẫu đang có hiệu lực. Ví dụ cấu hình nên dùng placeholder hoặc tên secret. Trong bài tập, có thể cấp biến môi trường tại tiến trình chạy; trong triển khai thực tế, dùng cơ chế secret phù hợp nền tảng. Việc xoay vòng secret cũng cần được thiết kế: không phải mọi client tự nạp lại thông tin xác thực khi biến môi trường thay đổi.

## 5. Adapter MongoDB: nhận collection, không tự tạo client

Tổ chức document cho bài tập:

```json
{
  "_id": "java-nosql-01",
  "title": "Java và truy cập NoSQL",
  "level": "intermediate"
}
```

Adapter nhận handle đã được tạo ở bên ngoài:

```java
final class MongoCatalogReader implements CatalogReader {
    private final MongoCollection<Document> courses;

    MongoCatalogReader(MongoCollection<Document> courses) {
        this.courses = Objects.requireNonNull(courses);
    }

    @Override
    public Optional<CourseView> findById(String courseId) {
        requireCourseId(courseId);
        Document doc = courses.find(Filters.eq("_id", courseId)).first();
        if (doc == null) {
            return Optional.empty();
        }
        return Optional.of(new CourseView(
                doc.getString("_id"),
                doc.getString("title"),
                doc.getString("level")));
    }

    private static void requireCourseId(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("courseId is required");
        }
    }
}
```

Adapter không đọc `System.getenv`, không tạo `MongoClient` và không đóng client sau một lượt đọc. Nếu dữ liệu có trường sai kiểu hoặc thiếu trường bắt buộc, lỗi cần được phát hiện; không biến một document hỏng thành khóa học không tồn tại.

Read concern, read preference và giới hạn thời gian thao tác cần được chọn theo hợp đồng của dịch vụ. Việc dùng một collection handle chung không tự chọn giúp bạn mức nhất quán đúng.

## 6. Khởi tạo một lần và quy định chủ sở hữu tài nguyên

Một đối tượng runtime có thể gom adapter và hành động đóng tương ứng:

```java
final class CatalogRuntime implements AutoCloseable {
    private final CatalogReader reader;
    private final AutoCloseable resources;

    CatalogRuntime(CatalogReader reader, AutoCloseable resources) {
        this.reader = Objects.requireNonNull(reader);
        this.resources = Objects.requireNonNull(resources);
    }

    CatalogReader reader() {
        return reader;
    }

    @Override
    public void close() throws Exception {
        resources.close();
    }
}
```

Ví dụ factory MongoDB:

```java
static CatalogRuntime openMongo(MongoConfig cfg) {
    MongoClientSettings settings = MongoClientSettings.builder()
            .applyConnectionString(new ConnectionString(cfg.uri()))
            .applyToConnectionPoolSettings(pool ->
                    pool.maxSize(cfg.maxPoolSize()))
            .applyToSocketSettings(socket -> socket.connectTimeout(
                    cfg.connectTimeoutMs(), TimeUnit.MILLISECONDS))
            .applyToClusterSettings(cluster -> cluster.serverSelectionTimeout(
                    cfg.selectionTimeoutMs(), TimeUnit.MILLISECONDS))
            .build();

    MongoClient client = MongoClients.create(settings);
    try {
        MongoDatabase database = client.getDatabase(cfg.database());
        database.runCommand(new Document("ping", 1));

        CatalogReader reader = new MongoCatalogReader(
                database.getCollection("course_catalog"));
        return new CatalogRuntime(reader, client::close);
    } catch (RuntimeException | Error startupFailure) {
        try {
            client.close();
        } catch (RuntimeException closeFailure) {
            startupFailure.addSuppressed(closeFailure);
        }
        throw startupFailure;
    }
}
```

Thứ tự builder ở đây có chủ đích: đọc URI trước rồi đặt các giá trị có quy định riêng từ cấu hình ứng dụng. Nếu cùng một tùy chọn xuất hiện trong cả URI và mã, cần biết nguồn nào thắng và chỉ duy trì một chính sách rõ ràng. Không để mỗi adapter áp dụng một thứ tự khác nhau.

Lệnh `ping` giúp phát hiện một số lỗi kết nối và xác thực ngay khi khởi động; nó không chứng minh collection tồn tại, tài khoản có đủ quyền nghiệp vụ, chỉ mục đúng hoặc truy vấn đạt yêu cầu hiệu năng. Các kiểm tra đó có phạm vi riêng.

Đường khởi tạo thất bại cũng phải đóng tài nguyên đã mở. Trong ví dụ, nếu `ping` lỗi, client vẫn được đóng trước khi lỗi được đẩy lên. Lỗi khi đóng được gắn thêm thay vì thay mất nguyên nhân khởi tạo ban đầu.

### 6.1. Dùng runtime trong ứng dụng

Với chương trình dòng lệnh ngắn, phạm vi dùng có thể là:

```java
public static void main(String[] args) throws Exception {
    Map<String, String> env = System.getenv();
    MongoConfig config = EnvConfig.mongo(env);

    try (CatalogRuntime runtime = openMongo(config)) {
        Optional<CourseView> course = runtime.reader().findById("java-nosql-01");
        // Chỉ hiển thị dữ liệu nghiệp vụ đã được phép hiển thị.
        course.ifPresent(view -> System.out.println(view.title()));
    }
}
```

Đây là ví dụ chạy tác vụ ngắn. Với web server, runtime phải sống suốt vòng đời server. Không đặt nó trong một khối `try` kết thúc ngay sau khi gọi một hàm khởi động bất đồng bộ, vì client sẽ bị đóng trong khi server vẫn nhận request.

Khi dùng framework quản lý dependency, tạo client ở phạm vi singleton phù hợp, inject vào adapter và cấu hình hàm hủy của bean. Chọn một chủ sở hữu chịu trách nhiệm đóng; tránh vừa đăng ký hook thủ công vừa để nhiều bean tùy ý đóng cùng tài nguyên.

Thứ tự dừng nên là: ngừng nhận việc mới, chờ hoặc kết thúc có kiểm soát các tác vụ đang chạy trong ngân sách cho phép, rồi đóng session/kết nối/client. Đóng client trước khiến các request đang xử lý thất bại khó phân biệt với sự cố database.

## 7. Chuyển mô hình sang Redis mà vẫn giữ đúng vòng đời

Với bài tập, mỗi khóa học được biểu diễn bằng một Redis hash:

```text
key: catalog:course:java-nosql-01
fields:
  title = Java và truy cập NoSQL
  level = intermediate
```

Adapter minh họa cho lệnh thông thường trên một `StatefulRedisConnection<String, String>` của Lettuce:

```java
final class RedisCatalogReader implements CatalogReader {
    private final StatefulRedisConnection<String, String> connection;

    RedisCatalogReader(StatefulRedisConnection<String, String> connection) {
        this.connection = Objects.requireNonNull(connection);
    }

    @Override
    public Optional<CourseView> findById(String courseId) {
        if (courseId == null || courseId.isBlank()) {
            throw new IllegalArgumentException("courseId is required");
        }

        Map<String, String> fields = connection.sync()
                .hgetall("catalog:course:" + courseId);
        if (fields.isEmpty()) {
            return Optional.empty();
        }
        return Optional.of(new CourseView(
                courseId, fields.get("title"), fields.get("level")));
    }
}
```

Trong schema này, hash hợp lệ luôn có trường bắt buộc. Nếu có dữ liệu nhưng thiếu trường, việc tạo `CourseView` sẽ báo lỗi dữ liệu. Nếu cần phân biệt khóa không tồn tại với một trạng thái nghiệp vụ khác, phải thiết kế schema và hợp đồng tương ứng.

Composition root tạo `RedisClient`, cấu hình timeout, mở kết nối rồi inject kết nối vào adapter. Khi dừng, đóng kết nối trước rồi shutdown client. Nếu ứng dụng cung cấp `ClientResources` dùng chung từ bên ngoài, cần chỉ rõ ai sở hữu và shutdown tài nguyên đó; không mặc định mọi client đều được quyền đóng nó.

Factory standalone không được dùng lại mù quáng cho Redis Cluster. Cluster dùng client và cấu hình topology tương ứng; Sentinel cũng cần cấu hình khám phá primary theo mô hình của nó. Nếu `REDIS_MODE` chưa được hỗ trợ trong bài triển khai, factory phải từ chối chế độ đó thay vì lặng lẽ kết nối trực tiếp một nút.

Một kết nối thông thường dùng chung cần được kiểm thử dưới tải và giới hạn hàng đợi. Nếu bổ sung thao tác blocking, Pub/Sub hoặc transaction nhiều lệnh, hãy cấp tài nguyên phù hợp và kiểm soát phạm vi riêng cho chúng.

## 8. Cassandra: dùng chung session và chuẩn bị câu lệnh một lần

Schema minh họa dùng `course_id` làm partition key:

```cql
CREATE TABLE course_catalog (
    course_id text PRIMARY KEY,
    title text,
    level text
);
```

Keyspace và chính sách replication thuộc quy trình schema/deployment. Không để mọi instance ứng dụng tự tạo hoặc sửa schema lúc khởi động thông thường.

```java
final class CassandraCatalogReader implements CatalogReader {
    private final CqlSession session;
    private final PreparedStatement selectById;

    CassandraCatalogReader(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.selectById = session.prepare(
                "SELECT course_id, title, level "
                + "FROM course_catalog WHERE course_id = ?");
    }

    @Override
    public Optional<CourseView> findById(String courseId) {
        if (courseId == null || courseId.isBlank()) {
            throw new IllegalArgumentException("courseId is required");
        }
        BoundStatement statement = selectById.bind(courseId);
        Row row = session.execute(statement).one();
        if (row == null) {
            return Optional.empty();
        }
        return Optional.of(new CourseView(
                row.getString("course_id"),
                row.getString("title"),
                row.getString("level")));
    }
}
```

Với dòng API driver Cassandra dùng trong ví dụ, `CqlSession` là đối tượng dùng chung; các prepared statement cũng có thể tái sử dụng. Mỗi lời gọi tạo bound statement chứa tham số riêng. Không chia sẻ một builder có thể thay đổi rồi đặt tham số từ nhiều request.

Composition root chịu trách nhiệm thiết lập contact points, local datacenter, keyspace, TLS, xác thực và cấu hình driver. Session phải được đóng khi ứng dụng dừng. Nếu session mở thành công nhưng việc tạo adapter hoặc prepare thất bại, factory cần đóng session đó.

Consistency level và timeout truy vấn nên được đặt trong chính sách hoặc execution profile rõ ràng. Không hạ consistency level chỉ vì chuyển sang môi trường kiểm thử rồi dùng kết quả đó để đánh giá hành vi vận hành. Một truy vấn theo partition key chạy đúng ở replication factor bằng một chưa kiểm chứng hành vi quorum của cụm nhiều replica.

## 9. Neo4j: dùng chung driver, tạo session theo công việc

Mô hình đồ thị của bài tập có node `Course` với các thuộc tính `courseId`, `title`, `level`. Schema cần bảo đảm `courseId` duy nhất theo cơ chế constraint phù hợp deployment, để truy vấn theo mã có đúng ngữ nghĩa một khóa học.

```java
final class Neo4jCatalogReader implements CatalogReader {
    private final Driver driver;
    private final String database;

    Neo4jCatalogReader(Driver driver, String database) {
        this.driver = Objects.requireNonNull(driver);
        this.database = Objects.requireNonNull(database);
    }

    @Override
    public Optional<CourseView> findById(String courseId) {
        if (courseId == null || courseId.isBlank()) {
            throw new IllegalArgumentException("courseId is required");
        }

        SessionConfig config = SessionConfig.builder()
                .withDatabase(database)
                .withDefaultAccessMode(AccessMode.READ)
                .build();

        try (Session session = driver.session(config)) {
            return session.executeRead(tx -> {
                Result result = tx.run(
                        "MATCH (c:Course {courseId: $id}) "
                        + "RETURN c.courseId AS id, "
                        + "c.title AS title, c.level AS level",
                        Map.of("id", courseId));

                if (!result.hasNext()) {
                    result.consume();
                    return Optional.empty();
                }

                org.neo4j.driver.Record row = result.single();
                CourseView view = new CourseView(
                        row.get("id").asString(),
                        row.get("title").asString(),
                        row.get("level").asString());
                return Optional.of(view);
            });
        }
    }
}
```

Driver được dùng chung, còn session ở phạm vi phương thức và được đóng bằng `try-with-resources`. Kết quả được ánh xạ thành dữ liệu Java ngay trong callback; không trả `Result` hoặc transaction ra ngoài sau khi session đã đóng. `single()` cũng giúp phát hiện kết quả nhiều hơn một dòng thay vì âm thầm lấy dòng đầu khi dữ liệu vi phạm hợp đồng.

Composition root tạo `Driver` với URI và thông tin xác thực phù hợp, có thể dùng `verifyConnectivity()` để kiểm tra kết nối ban đầu, rồi đóng driver khi dừng. Kiểm tra kết nối này không thay thế kiểm tra quyền với database đích, constraint hoặc truy vấn nghiệp vụ.

URI cần phản ánh topology: dạng có định tuyến và dạng kết nối trực tiếp có hành vi khác nhau. Khi nghiệp vụ cần đọc theo quan hệ nhân quả sau ghi giữa các session, bổ sung quản lý bookmark theo hợp đồng. Một driver dùng chung không tự biến mọi session thành cùng một phiên nhân quả.

## 10. Factory chỉ khởi tạo backend được chọn

Một composition root có thể chọn adapter theo giá trị đã được chuẩn hóa và kiểm tra:

```text
DATA_BACKEND=mongodb   -> đọc MongoConfig     -> mở MongoClient
DATA_BACKEND=redis     -> đọc RedisConfig     -> mở đúng loại Redis client
DATA_BACKEND=cassandra -> đọc CassandraConfig -> mở CqlSession
DATA_BACKEND=neo4j     -> đọc Neo4jConfig     -> mở Driver
giá trị khác          -> báo lỗi cấu hình và không khởi động
```

Mỗi factory trả một runtime chứa `CatalogReader` và chủ sở hữu tài nguyên tương ứng. Phần chọn backend không nằm trong từng phương thức `findById`. Backend được chọn một lần lúc khởi động, trừ khi ứng dụng có yêu cầu chuyển đích động được thiết kế riêng.

Không tạo cả bốn client rồi chỉ dùng một. Cách đó mở thêm kết nối, kéo theo secret không cần thiết và làm ứng dụng phụ thuộc vào sức khỏe của những hệ không nằm trong luồng đang chạy.

Nếu kiến trúc thật sự dùng đồng thời nhiều hệ, hãy đặt tên vai trò rõ ràng, chẳng hạn `catalogReader`, `sessionCache`, `activityStore` hoặc `recommendationGraph`. Chúng có thể cùng tồn tại mà không cần ép vào một cổng CRUD chung.

## 11. Bổ sung đường ghi mà không che giấu ngữ nghĩa

Bài tập tập trung vào vòng đời client và cấu hình, nên cổng đọc được chọn để giữ ví dụ gọn. Khi bổ sung ghi, cần xác định thêm:

- Thao tác là tạo mới, thay thế toàn bộ hay cập nhật một phần?
- Trường hợp cùng một mã đã tồn tại được xử lý ra sao?
- Cần chống cập nhật mất dữ liệu bằng version hoặc điều kiện nào?
- Retry có an toàn không, và mã idempotency thuộc phạm vi nào?
- Kết quả được xác nhận ở mức nào; timeout có thể tạo trạng thái chưa rõ kết quả không?
- Cần nguyên tử trên một document, một key, một partition hay nhiều thực thể?

Một phương thức `save` không tự tạo cùng cam kết trên MongoDB, Redis, Cassandra và Neo4j. Nếu nghiệp vụ đòi hỏi giao dịch nhiều thực thể, hãy thể hiện hợp đồng cụ thể và kiểm chứng khả năng đáp ứng của adapter tương ứng.

Đặc biệt, không đặt hiệu ứng ngoài database như gửi email hoặc gọi thanh toán trong callback giao dịch có thể được driver chạy lại mà không có cơ chế chống trùng. Vòng đời client đúng giải quyết tài nguyên; tính đúng đắn của giao dịch và retry vẫn cần thiết kế riêng.

## 12. Xác minh bài thực hành

### 12.1. Kiểm tra cấu hình trước khi mở tài nguyên

Với các hàm đọc cấu hình thuần, kiểm tra những trường hợp có ý nghĩa:

| Đầu vào | Kỳ vọng |
|---|---|
| Thiếu biến bắt buộc của backend được chọn | Báo rõ tên biến, không mở client |
| Giá trị số bằng không, âm hoặc không phải số | Từ chối cấu hình |
| Backend không được hỗ trợ | Từ chối, không tự chuyển sang backend khác |
| Không có cấu hình của backend không được chọn | Không cản trở khởi động |
| Cấu hình có URI chứa thông tin xác thực | Log và thông báo không lộ giá trị nhạy cảm |

Không cần gọi database để kiểm tra việc parse số. Truyền `Map<String, String>` vào bộ đọc cấu hình giúp kiểm thử độc lập với biến môi trường của máy đang chạy.

### 12.2. Kiểm tra tích hợp adapter

Với backend được chọn, tạo schema và dữ liệu mẫu theo quy trình kiểm thử, rồi xác minh:

1. Mã tồn tại trả đúng `CourseView`.
2. Mã không tồn tại trả `Optional.empty()`.
3. Dữ liệu thiếu trường bắt buộc được phát hiện theo chính sách.
4. Sai quyền hoặc database không khả dụng tạo lỗi truy cập, không bị hiểu thành không có dữ liệu.
5. Nhiều lời gọi liên tiếp không tạo thêm client theo số request.
6. Các lời gọi đồng thời không chia sẻ session hoặc trạng thái request không an toàn.
7. Khởi tạo dở dang thất bại vẫn giải phóng tài nguyên đã mở.
8. Dừng ứng dụng đúng thứ tự không để lại tài nguyên do ứng dụng sở hữu.

Đừng dùng một phép đếm kết nối tức thời để khẳng định đã có đúng một client. Pool và topology có thể tạo nhiều kết nối hợp lệ. Có thể kiểm tra số lần factory được gọi, số tài nguyên được tạo, cùng số đo kết nối thực tế dưới tải để đánh giá toàn diện hơn.

### 12.3. Kiểm tra cấu hình triển khai

Một URI kết nối được tới địa chỉ ban đầu chưa đủ cho driver có khám phá topology. Từ vị trí mạng của ứng dụng, kiểm tra các địa chỉ được quảng bá hoặc trả về qua định tuyến, DNS, chứng chỉ TLS, datacenter và quyền truy cập database/keyspace đích.

Nếu deployment nhiều nút, thêm kịch bản mất một nút hoặc chuyển vai trò để xác minh client dùng chung vẫn cập nhật topology đúng. Môi trường một nút chỉ chứng minh phần tích hợp một nút; nó không kiểm chứng failover, quorum hoặc độ trễ sao chép.

Không suy từ việc chia sẻ client rằng cấu hình pool đã tối ưu. Tổng kết nối còn phụ thuộc số instance ứng dụng, số máy chủ đích, kiểu driver và tải. Đo thời gian chờ pool, độ trễ, timeout, số thao tác đang chờ và tài nguyên phía server trước khi điều chỉnh.

## 13. Các lỗi cần nhận ra khi review

| Dấu hiệu trong mã | Hệ quả | Cách sửa |
|---|---|---|
| `new client` nằm trong mỗi phương thức repository | Lặp khởi tạo và tạo áp lực kết nối | Chuyển về composition root, inject tài nguyên |
| Adapter đọc biến môi trường ở nhiều chỗ | Cấu hình phân tán, khó kiểm thử | Đọc và kiểm tra một lần thành đối tượng có kiểu |
| Một Neo4j `Session` được giữ toàn cục | Request chia sẻ trạng thái không an toàn | Dùng chung `Driver`, tạo session theo công việc |
| MongoDB `ClientSession` được dùng chung tùy ý | Giao dịch và trạng thái phiên chồng lấn | Phạm vi phiên theo đơn vị công việc |
| Redis dùng chung kết nối cho mọi loại lệnh | Blocking hoặc trạng thái giao thức ảnh hưởng request khác | Tách theo ngữ nghĩa và đo hành vi |
| Cassandra prepare lại cho mỗi request | Chi phí lặp và mã quản lý statement rối | Chuẩn bị ở phạm vi phù hợp, bind tham số mỗi lần |
| Bắt mọi ngoại lệ rồi trả rỗng | Mất phân biệt giữa thiếu dữ liệu và lỗi hạ tầng | Giữ hoặc chuyển lỗi có nguyên nhân rõ ràng |
| In toàn bộ cấu hình khi khởi động | Lộ secret qua log | Chỉ log tóm tắt an toàn và giá trị đã redact |
| Khởi tạo tất cả backend | Mở tài nguyên không cần và thêm điểm lỗi | Chỉ khởi tạo tài nguyên có vai trò thực tế |
| Không có chủ sở hữu thao tác đóng | Rò rỉ hoặc đóng trước khi dùng xong | Xác định một nơi quản lý vòng đời |

## 14. Sản phẩm bàn giao của bài tập

Hoàn thành một backend trước, sau đó triển khai backend thứ hai nếu muốn so sánh. Với mỗi backend, bàn giao:

- Cổng nghiệp vụ và hợp đồng về dữ liệu rỗng, lỗi, mức đọc.
- Adapter chỉ nhận tài nguyên hoặc handle cần thiết, không tự đọc môi trường.
- Cấu hình có kiểu và kiểm tra hợp lệ, không chứa secret trong mã nguồn hoặc log.
- Composition root tạo client một lần cho mỗi cấu hình đích và xử lý cả lỗi khởi tạo dở dang.
- Quy trình dừng đúng thứ tự, đóng các tài nguyên do ứng dụng sở hữu.
- Bằng chứng kiểm thử cấu hình, đọc dữ liệu, lỗi hạ tầng, sử dụng đồng thời và vòng đời.

Tiêu chí hoàn thành là service gọi được cổng nghiệp vụ mà không phải quản lý driver; tài nguyên có chủ sở hữu rõ ràng; thay cấu hình môi trường không cần sửa mã truy vấn; và các giới hạn về topology, nhất quán, giao dịch vẫn được thể hiện đúng trong hợp đồng của adapter.
