# Cấu hình timeout cho kết nối, lấy kết nối và thực thi thao tác

## 1. Vì sao phải phân biệt các loại timeout?

Trong ứng dụng Java, một request đọc dữ liệu có thể chậm dù bản thân câu truy vấn trên máy chủ chỉ mất vài mili giây. Độ trễ còn đến từ DNS, TCP/TLS, tìm máy chủ phù hợp, chờ tài nguyên kết nối, xếp hàng yêu cầu, truyền dữ liệu và giải mã kết quả.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập các mô hình NoSQL document (MongoDB), key-value (Redis), wide-column (Cassandra) và graph (Neo4j). Mỗi driver có cấu trúc tài nguyên khác nhau, nhưng đều cần trả lời ba câu hỏi cốt lõi:

1. **Kết nối (connect):** chờ bao lâu để thiết lập kết nối mạng tới một node?
2. **Lấy kết nối hoặc năng lực thực thi (acquire):** chờ bao lâu để có tài nguyên sẵn sàng gửi yêu cầu, khi pool hoặc hàng đợi đã đầy?
3. **Thực thi thao tác (execute):** sau khi gửi yêu cầu, chờ kết quả bao lâu trước khi chấm dứt việc chờ ở client?

Ba loại giới hạn trên chỉ là các **thành phần** của chính sách độ trễ. Ứng dụng còn cần một **deadline tổng** cho lời gọi nghiệp vụ, đặc biệt khi có nhiều thao tác hoặc retry.

**Mục tiêu học tập:** sau bài này, người học phân biệt được các giai đoạn chờ, cấu hình các driver Java theo đúng cơ chế, quan sát và phân loại timeout, kiểm thử tình huống chậm và thiết kế chính sách retry không phá hỏng dữ liệu.

### Một yêu cầu chậm nằm ở đâu?

~~~mermaid
flowchart LR
    A[HTTP request] --> B[Chọn endpoint / node]
    B --> C[Thiết lập TCP / TLS khi cần]
    C --> D[Lấy kết nối hoặc slot thực thi]
    D --> E[Gửi lệnh và chờ máy chủ]
    E --> F[Đọc kết quả / mapping]
    F --> G[HTTP response]
    H[Deadline tổng] -. giới hạn thời gian .-> B
    H -. giới hạn thời gian .-> D
    H -. giới hạn thời gian .-> E
    H -. giới hạn thời gian .-> F
~~~

Sơ đồ mô tả các giai đoạn *logic*. Trong thực tế, driver có thể giữ kết nối sẵn, thực hiện chọn node trước khi lấy kết nối, kết nối nền hoặc gửi nhiều request đồng thời trên một kết nối. Không phải mỗi request đều trải qua tất cả bước, cũng không phải mọi driver có cùng một timeout cho từng bước.

## 2. Từ vựng: connect, acquire, execute, deadline

| Giới hạn | Chặn giai đoạn gì? | Nếu vượt giới hạn | Hiểu nhầm thường gặp |
|---|---|---|---|
| **Connect timeout** | Thiết lập kết nối mạng mới đến host/port; tùy driver còn các bước phụ | Không thiết lập được kết nối trong thời gian cho phép | “Có connect timeout thì toàn bộ query cũng bị giới hạn” |
| **Server selection / discovery timeout** | Chọn máy chủ phù hợp theo topology, vai trò và trạng thái cluster | Không tìm được endpoint phù hợp để thao tác | Nhầm với TCP connect timeout |
| **Connection acquisition / pool wait timeout** | Chờ một connection khả dụng trong pool hoặc chờ năng lực thực thi tương đương | Pool hết tài nguyên hoặc chờ quá lâu | Nhầm với thời gian thực thi câu truy vấn |
| **Read/socket timeout** | Chờ hoạt động I/O ở cấp socket theo ngữ nghĩa driver | Một thao tác đọc mạng vượt giới hạn | Coi đây là deadline cho *toàn bộ* truy vấn |
| **Request/operation timeout** | Thời gian driver dành cho thao tác hoặc một số bước của thao tác | Client ngừng đợi và báo lỗi | Cho rằng máy chủ đã dừng thực thi |
| **Transaction timeout** | Thời gian thực thi transaction theo cơ chế hỗ trợ | Transaction bị giới hạn/huỷ theo ngữ nghĩa cụ thể | Cho rằng mọi thao tác ở mọi datastore dùng chung transaction |
| **Deadline tổng (end-to-end)** | Toàn bộ nghiệp vụ: chờ queue, gọi database, retry, mapping và trả kết quả | Hệ thống chấm dứt chờ và trả kết quả có kiểm soát | Chỉ cấu hình một timeout của driver là đủ |

Một giới hạn như <code>connectTimeout=1s</code> không có nghĩa người gọi chắc chắn nhận phản hồi sau đúng 1 giây. Driver có thể thử nhiều địa chỉ, đổi node, chờ server selection hoặc thực hiện thêm retry. Ngược lại, một kết nối đã được mở trước đó có thể khiến connect timeout không tham gia vào thời gian của request.

### Connect timeout và TLS handshake

TCP connect, DNS resolution và TLS handshake là các công đoạn khác nhau. Một số thư viện đặt timeout riêng cho socket connect, một số có thêm giới hạn cho handshake hoặc gộp vào cơ chế thời gian khác. Đừng suy rằng một thuộc tính tên <code>connectTimeout</code> bao trùm toàn bộ DNS → TCP → TLS → xác thực. Cần xem tài liệu driver, phiên bản đang dùng, rồi xác minh bằng thử nghiệm.

### Acquire timeout và kích thước pool

Đặt pool tối đa 20 kết nối không đủ để xác định độ trễ khi quá tải. Một request mới có thể phải chờ kết nối được trả lại; nếu không có giới hạn chờ, số tác vụ tồn đọng sẽ tăng. Một số driver lại hỗ trợ **multiplexing** nhiều lời gọi trên một kết nối, vì vậy khái niệm cần kiểm soát là **số thao tác chờ/đang thực thi** chứ không nhất thiết là số connection được mượn.

### Read timeout khác tổng thời gian thực thi

Socket timeout thường gắn với một lần chờ đọc I/O. Máy chủ có thể gửi dữ liệu theo nhiều lần và toàn bộ thao tác vẫn kéo dài vượt giới hạn của một lần đọc, hoặc timeout ở client trong khi máy chủ tiếp tục làm việc. Vì vậy, cần giới hạn **operation/request** phù hợp và deadline tổng khi nghiệp vụ có SLA.

## 3. Thiết kế ngân sách độ trễ từ SLA

Giả sử một endpoint có mục tiêu hoàn tất trong **1.500 ms** dưới tải mục tiêu đã xác định. Có thể lập ngân sách minh họa:

| Hạng mục | Ngân sách tối đa minh họa |
|---|---:|
| Xử lý đầu vào và kiểm tra quyền | 100 ms |
| Chọn server / chờ tài nguyên kết nối | 250 ms |
| Thực thi truy vấn và nhận dữ liệu | 700 ms |
| Dự phòng retry một lần khi an toàn | 300 ms |
| Mapping, xuất kết quả và truyền phản hồi | 150 ms |
| **Tổng** | **1.500 ms** |

Đây là ví dụ về phân bổ thời gian, **không phải cấu hình chuẩn** cho mọi ứng dụng. Một kết nối bình thường đã mở sẵn thì thời gian connect gần như bằng 0 ở request đó, nhưng trong sự cố failover phần thời gian chờ có thể tăng đáng kể.

### Deadline tổng

Tại thời điểm nhận request, đặt một mốc hoàn thành dựa trên đồng hồ đơn điệu:

~~~java
import java.time.Duration;

final class Deadline {
    private final long deadlineNanos;

    private Deadline(long deadlineNanos) {
        this.deadlineNanos = deadlineNanos;
    }

    static Deadline after(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        long now = System.nanoTime();
        return new Deadline(now + budget.toNanos());
    }

    Duration remaining() {
        long left = deadlineNanos - System.nanoTime();
        return Duration.ofNanos(Math.max(0L, left));
    }

    boolean expired() {
        return remaining().isZero();
    }
}
~~~

Đo bằng <code>System.nanoTime()</code> tránh ảnh hưởng của việc chỉnh đồng hồ hệ thống. Ví dụ này phù hợp với ngân sách thời gian nhỏ trong một tiến trình; với hệ thống nhiều dịch vụ còn phải thiết kế cách truyền deadline qua HTTP/message và giới hạn clock skew.

**Nguyên tắc:** trước mỗi lần thực thi hoặc retry, kiểm tra thời gian còn lại. Timeout của lần tiếp theo không nên lớn hơn ngân sách còn lại; nếu không còn thời gian, không tiếp tục gọi database chỉ để tạo ra một lỗi trễ.

~~~text
HTTP deadline 1500 ms
  |
  +-- validation 60 ms
  +-- acquire + execute 500 ms --> lỗi kết nối tạm thời
  +-- backoff 100 ms
  +-- thời gian còn lại ~840 ms
        |
        +-- chỉ retry thao tác đã chứng minh an toàn
        +-- giới hạn lời gọi tiếp theo theo thời gian còn lại
        +-- chừa thời gian trả phản hồi
~~~

Nếu chỉ định <code>connect=1s</code>, <code>acquire=1s</code>, <code>execute=2s</code> mà không có deadline tổng, thời gian thực tế có thể vượt xa SLA khi các pha diễn ra nối tiếp hoặc retry nhiều lần.

## 4. Không có một “pool timeout” chung cho cả bốn driver

| Công nghệ / Java driver | Kết nối mới | Chờ tài nguyên | Thao tác và giới hạn thực thi |
|---|---|---|---|
| **MongoDB Java Driver (sync)** | <code>SocketSettings.connectTimeout</code>; server selection có giới hạn riêng | <code>ConnectionPoolSettings.maxWaitTime</code> | Timeout I/O ở socket; giới hạn operation/deadline phụ thuộc phiên bản và cấu hình |
| **Redis Lettuce** | <code>SocketOptions.connectTimeout</code> | Dùng kết nối chia sẻ theo mặc định cho nhiều tình huống; nếu cấu hình pool bên ngoài, pool có max wait riêng | Command timeout của Lettuce; lệnh blocking cần xét riêng |
| **Apache Cassandra Java Driver 4.x** | <code>advanced.connection.connect-timeout</code> | Driver dùng nhiều request trên kết nối; có pool nội bộ, pending requests và cơ chế throttle/backpressure, không giống mượn một connection JDBC cho mỗi query | <code>basic.request.timeout</code> và timeout cấp statement |
| **Neo4j Java Driver** | <code>Config.withConnectionTimeout</code> | <code>Config.withConnectionAcquisitionTimeout</code> | Timeout cho transaction/query theo API và cấu hình máy chủ |

Bảng chỉ ra **vị trí khái niệm**, không đồng nhất ý nghĩa từng tham số giữa các driver. Tên API và default có thể thay đổi theo major version; phải pin phiên bản thư viện và kiểm tra hướng dẫn của phiên bản đó trước khi phát hành.

## 5. MongoDB: server selection, TCP connect, pool wait và đọc/ghi

### 5.1. Bốn giai đoạn dễ nhầm

Với MongoDB Java Driver đồng bộ, một thao tác có thể cần:

1. Xác định server có vai trò phù hợp (primary/secondary tùy read preference, trạng thái topology).
2. Mượn connection từ pool của server được chọn; nếu không đủ, chờ.
3. Tạo connection mới nếu pool cần mở rộng, rồi thiết lập TCP/TLS và xác thực.
4. Gửi lệnh và chờ phản hồi từ máy chủ.

Do các bước có thể tương tác và diễn ra lồng nhau, đừng suy từ một exception cụ thể rằng toàn bộ thời gian chỉ tiêu tốn ở một giai đoạn.

### 5.2. Ví dụ cấu hình driver sync

Ví dụ dùng lớp thuộc MongoDB Java Sync Driver; URI được lấy từ biến môi trường, nơi có thể chứa cấu hình host, TLS và xác thực:

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

import java.util.concurrent.TimeUnit;

public final class MongoConnectionConfiguration {
    public static MongoClient create() {
        String uri = System.getenv("MONGODB_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("MONGODB_URI is required");
        }

        MongoClientSettings settings = MongoClientSettings.builder()
                .applyConnectionString(new ConnectionString(uri))
                .applyToClusterSettings(builder ->
                        builder.serverSelectionTimeout(2, TimeUnit.SECONDS))
                .applyToSocketSettings(builder ->
                        builder.connectTimeout(1, TimeUnit.SECONDS)
                               .readTimeout(3, TimeUnit.SECONDS))
                .applyToConnectionPoolSettings(builder ->
                        builder.maxSize(40)
                               .maxWaitTime(500, TimeUnit.MILLISECONDS))
                .build();

        return MongoClients.create(settings);
    }
}
~~~

Đối tượng <code>MongoClient</code> thường được chia sẻ theo vòng đời ứng dụng và đóng khi ứng dụng dừng. Đoạn trên chỉ tạo client; với nhiều triển khai, việc tạo đối tượng **không chứng minh đã kết nối thành công**. Khi cần readiness check, thực hiện một lệnh kiểm tra có giới hạn thời gian phù hợp.

Ý nghĩa cấu hình:

| Tham số | Vai trò | Khi quá thấp / quá cao |
|---|---|---|
| <code>serverSelectionTimeout</code> | Đợi tìm server đủ điều kiện phục vụ lệnh | Quá thấp: báo lỗi trong failover ngắn; quá cao: request treo lâu khi không có primary phù hợp |
| <code>connectTimeout</code> | Giới hạn tạo kết nối mạng mới | Quá thấp: dễ sai trong mạng chập chờn; quá cao: lâu nhận biết node không tiếp cận được |
| <code>maxWaitTime</code> | Giới hạn thời gian chờ mượn connection từ pool | Quá thấp: lỗi dưới tải tăng vọt; quá cao: hàng đợi gây đuôi latency dài |
| <code>readTimeout</code> | Giới hạn chờ I/O socket đọc phản hồi | Không thay thế deadline tổng cho mọi thao tác |
| <code>maxSize</code> | Giới hạn số connection trong pool | Đặt quá lớn có thể gây áp lực lên database và tài nguyên hệ thống |

Nếu ứng dụng dùng bản driver có cơ chế **Client-Side Operation Timeout (CSOT)** hoặc cấu hình operation timeout riêng, cần ưu tiên hiểu đúng cách tính thời gian của cơ chế đó và sự tương tác với timeout legacy. Không nên tự trộn các tùy chọn mà chưa đọc hợp đồng của phiên bản cụ thể.

### 5.3. Đọc hay ghi timeout nói lên điều gì?

Đọc timeout có thể được coi là lời gọi thất bại ở góc nhìn ứng dụng, nhưng một yêu cầu **ghi** timeout không chứng minh server đã không ghi. Ví dụ <code>insertOne</code> có thể đã ghi thành công trước khi phản hồi bị mất.

Nếu retry ghi, phải có cơ chế idempotency phù hợp, chẳng hạn dùng <code>requestId</code> ổn định kết hợp unique index, cập nhật có điều kiện hoặc tính năng retryable writes trong đúng phạm vi hỗ trợ. Driver retryable writes không tự biến mọi thao tác nghiệp vụ thành idempotent.

### 5.4. Dấu hiệu cần quan sát

Theo dõi sự kiện connection pool (checkout started/succeeded/failed và thời gian chờ), lỗi chọn server, thời lượng command, tỷ lệ truy vấn chậm và replication lag khi có liên quan. Nếu thời gian chờ pool tăng mà thời gian câu truy vấn ở server không đổi, việc tăng query timeout khó xử lý tận gốc vấn đề; cần xem kích thước pool, concurrency và lệnh giữ connection lâu.

## 6. Redis Lettuce: connect timeout khác command timeout và pool tùy chọn

### 6.1. Lettuce thường dùng kết nối chia sẻ

Lettuce hỗ trợ kết nối stateful với API đồng bộ, bất đồng bộ và reactive. Với các lệnh thông thường, một kết nối có thể được nhiều luồng dùng chung; nó không nhất thiết được mượn từ pool cho mỗi request. Các thao tác blocking, transaction hoặc thay đổi trạng thái kết nối có thể cần connection riêng theo thiết kế.

Vì vậy, cụm từ “timeout lấy connection Redis” chỉ có nghĩa rõ ràng nếu ứng dụng **thực sự sử dụng một pool** hoặc lớp giới hạn concurrency nào đó. Khi không có pool, cần xem command timeout, thời gian xếp hàng và độ trễ reconnect.

### 6.2. Ví dụ Lettuce với connect và command timeout

~~~java
import io.lettuce.core.ClientOptions;
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.SocketOptions;
import io.lettuce.core.api.StatefulRedisConnection;
import java.time.Duration;

public final class RedisConnectionConfiguration {
    public static void main(String[] args) {
        String rawUri = System.getenv("REDIS_URI");
        if (rawUri == null || rawUri.isBlank()) {
            throw new IllegalStateException("REDIS_URI is required");
        }

        RedisURI uri = RedisURI.create(rawUri);
        RedisClient client = RedisClient.create(uri);

        client.setOptions(ClientOptions.builder()
                .socketOptions(SocketOptions.builder()
                        .connectTimeout(Duration.ofMillis(600))
                        .build())
                .build());

        client.setDefaultTimeout(Duration.ofSeconds(2));

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {

            String value = connection.sync().get("order:ord-101");
            System.out.println(value == null ? "CACHE_MISS" : value);
        } finally {
            client.shutdown();
        }
    }
}
~~~

<code>connectTimeout</code> của socket options áp dụng khi thiết lập kết nối. Timeout mặc định của client chi phối chờ command theo chế độ API và phiên bản Lettuce. Giá trị trong Redis URI, cấu hình timeout ở command hoặc tại lớp ứng dụng có thể tác động tới hành vi cuối cùng; hãy kiểm tra cấu hình hiệu lực, không chỉ tên trường trên code.

Với async API, ứng dụng cần xử lý future bị timeout/cancel và tài nguyên chờ, không chỉ gọi <code>get()</code> không giới hạn. Timeout của future phía Java không nhất thiết ngăn một command đã gửi tiếp tục chạy ở Redis.

### 6.3. Nếu dùng pool Redis

Pool thường được thêm khi cần cô lập blocking commands, transactions hoặc giới hạn rõ số connection. Khi dùng pool (chẳng hạn thư viện connection pool trên nền Apache Commons Pool), phải đặt:

- Số connection tối đa và số connection chờ.
- **Max wait** khi borrow connection; tránh chờ vô hạn.
- Điều kiện kiểm tra connection còn dùng được.
- Cách xử lý khi connection lỗi hoặc pool đã đóng.
- Giới hạn concurrency ngoài pool nếu request vẫn có thể chất đống.

Không lấy <code>maxWait</code> của pool Java rồi gọi nó là <code>Redis connect timeout</code>: một thao tác borrow có thể chờ vì không còn connection rỗi dù Redis hoàn toàn khỏe.

### 6.4. Những lỗi riêng của Redis

- Lệnh <code>GET</code> cache timeout: có thể fallback về nguồn chính khi chính sách tải cho phép.
- Lệnh <code>SET</code> timeout: không thể tự kết luận dữ liệu đã hoặc chưa cập nhật.
- Lệnh blocking như <code>BLPOP</code> có thời gian chờ **ngữ nghĩa lệnh**; command timeout cần tương thích, tránh cắt trước thời gian block chủ đích.
- Khi mất mạng, auto-reconnect và hàng đợi lệnh có thể làm backlog tăng. Phải có chiến lược giới hạn, cảnh báo và không xem reconnect là bảo đảm thành công của mọi command.

Nếu Redis chỉ đóng vai trò cache, việc fallback cần kết hợp rate limit để tránh dồn toàn bộ tải sang datastore chính khi cache gặp sự cố.

## 7. Cassandra Java Driver: connect, request timeout, pool và hàng đợi

### 7.1. Kết nối Cassandra phục vụ nhiều request

Apache Cassandra Java Driver 4.x quản lý các connection đến node và có thể thực thi nhiều request trên một connection. Thay vì mô hình “mỗi request mượn một connection và giữ đến khi xong” như một số JDBC pool, driver Cassandra cần quản lý:

- Kết nối tới node và thiết lập session.
- Số request đang gửi hoặc chờ theo connection/node.
- Request throttling, hàng đợi và backpressure nếu được cấu hình.
- Thời gian chờ kết quả từng request, bao gồm lựa chọn coordinator và retry theo chính sách.

Do đó, không có lý do để ép “connection acquisition timeout” của JDBC sang Cassandra. Khi quá tải, chỉ số cần xem có thể là in-flight requests, pool saturation, queueing và request timeout, tùy cấu hình driver.

### 7.2. Ví dụ với chương trình cấu hình driver 4.x

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.config.DefaultDriverOption;
import com.datastax.oss.driver.api.core.config.DriverConfigLoader;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

import java.net.InetSocketAddress;
import java.time.Duration;
import java.util.UUID;

public final class CassandraConnectionConfiguration {
    public static void main(String[] args) {
        DriverConfigLoader loader =
                DriverConfigLoader.programmaticBuilder()
                        .withDuration(
                            DefaultDriverOption.CONNECTION_CONNECT_TIMEOUT,
                            Duration.ofSeconds(2))
                        .withDuration(
                            DefaultDriverOption.REQUEST_TIMEOUT,
                            Duration.ofSeconds(3))
                        .build();

        try (CqlSession session = CqlSession.builder()
                .addContactPoint(
                    new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("datacenter1")
                .withKeyspace("shop")
                .withConfigLoader(loader)
                .build()) {

            SimpleStatement query = SimpleStatement.builder(
                    "SELECT status FROM order_by_id WHERE order_id = ?")
                    .addPositionalValue(UUID.fromString(
                        "550e8400-e29b-41d4-a716-446655440000"))
                    .setTimeout(Duration.ofMillis(900))
                    .build();

            session.execute(query).one();
        }
    }
}
~~~

Các giá trị localhost, datacenter và keyspace trong ví dụ là giả định môi trường thực hành. Cần thay bằng topology và phương thức xác thực/TLS phù hợp khi triển khai thực tế. <code>CqlSession</code> nên được tái sử dụng ở cấp ứng dụng.

Ở đây:

- <code>CONNECTION_CONNECT_TIMEOUT</code> giới hạn thiết lập connection cấp driver.
- <code>REQUEST_TIMEOUT</code> đặt giới hạn mặc định khi thực thi yêu cầu.
- <code>setTimeout</code> trên statement có thể đặt giới hạn riêng cho truy vấn cụ thể.
- Cấu hình bootstrap/initialization, request throttler, speculative execution và retry (nếu dùng) phải được xem xét độc lập.

Một query ghi có timeout vẫn có thể đã được coordinator chấp nhận; kết quả chưa biết cần xử lý bằng idempotency và đối soát. Không tăng timeout để che việc thiết kế partition gây quét rộng hoặc nhiều tombstone.

### 7.3. Đặt concurrency và timeout theo truy vấn

Một API đọc 20 hoạt động của khách theo partition có thể có deadline ngắn. Một batch xử lý nền có giới hạn khác. Đừng dùng một giá trị 30 giây cho mọi truy vấn chỉ vì một thao tác tổng hợp dữ liệu cần thời gian dài.

Với Cassandra, timeout thấp liên tiếp có thể do:

- Partition quá lớn hoặc phân phối tải lệch.
- Query không phù hợp với partition/clustering.
- Tombstone và compaction làm đọc chậm.
- Node đang quá tải, mạng có vấn đề hoặc consistency level không thể đáp ứng trong thời điểm đó.
- Quá nhiều request đồng thời và hàng đợi chưa được giới hạn hợp lý.

Đối với ghi có điều kiện bằng lightweight transaction (LWT), cần đo riêng độ trễ và tỷ lệ tranh chấp vì chi phí khác với thao tác ghi thường.

## 8. Neo4j: connection acquisition timeout và transaction timeout

### 8.1. Giai đoạn lấy connection hiện diện rõ

Neo4j Java Driver quản lý pool connection. Session là phạm vi làm việc nhẹ, nhưng một giao dịch/operation cần có connection thực tế; khi pool chạm giới hạn, request có thể phải **chờ mượn** connection.

Đặc biệt với cluster, driver còn cần chọn server dựa trên routing, làm mới thông tin topology hoặc mở kết nối mới. Pool wait tăng là dấu hiệu năng lực connection không theo kịp concurrency hoặc query/transaction giữ connection quá lâu.

### 8.2. Ví dụ cấu hình kết nối và transaction

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Config;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.TransactionConfig;

import java.util.Map;
import java.util.concurrent.TimeUnit;

public final class Neo4jConnectionConfiguration {
    public static void main(String[] args) {
        Config config = Config.builder()
                .withConnectionTimeout(1, TimeUnit.SECONDS)
                .withConnectionAcquisitionTimeout(
                        500, TimeUnit.MILLISECONDS)
                .withMaxConnectionPoolSize(40)
                .build();

        try (Driver driver = GraphDatabase.driver(
                System.getenv("NEO4J_URI"),
                AuthTokens.basic(
                    System.getenv("NEO4J_USER"),
                    System.getenv("NEO4J_PASSWORD")),
                config)) {

            driver.verifyConnectivity();

            try (Session session = driver.session(
                    SessionConfig.forDatabase("neo4j"))) {

                TransactionConfig txConfig =
                        TransactionConfig.builder()
                                .withTimeout(2, TimeUnit.SECONDS)
                                .build();

                long count = session.executeRead(tx -> {
                    var result = tx.run(
                            "MATCH (p:Product {id: $id}) " +
                            "RETURN count(p) AS n",
                            Map.of("id", "p-101"));
                    return result.single().get("n").asLong();
                }, txConfig);

                System.out.println(count);
            }
        }
    }
}
~~~

Ví dụ minh họa APIs của Neo4j Java Driver theo dòng 5.x; với major version khác phải xác minh chữ ký phương thức tương ứng. Client được tạo cho vòng đời ứng dụng, không khởi tạo mới liên tục cho từng HTTP request.

- <code>withConnectionTimeout</code>: giới hạn thiết lập kết nối mới.
- <code>withConnectionAcquisitionTimeout</code>: giới hạn chờ có một connection khả dụng.
- <code>withMaxConnectionPoolSize</code>: đặt giới hạn pool, cần cân đối với tài nguyên server.
- <code>TransactionConfig.withTimeout</code>: đặt giới hạn transaction theo cơ chế driver/server hỗ trợ, không mặc nhiên bao trùm toàn bộ quá trình nhận request HTTP, chờ pool và trả response.

**Lưu ý về managed transaction:** callback của <code>executeRead</code>/<code>executeWrite</code> có thể được driver thử lại theo chính sách lỗi tạm thời. Không đặt tác dụng phụ bên ngoài database như gửi email, ghi thanh toán hoặc phát message trực tiếp trong callback nếu không có cơ chế chống lặp.

### 8.3. Khi nào cần tăng acquire timeout?

Nếu 40 connection đều đang phục vụ query lâu và hàng chờ tăng, tăng max wait từ 500 ms lên 10 giây chỉ giúp request đợi lâu hơn. Cần đo đồng thời:

1. Phân vị độ trễ query và thời gian giữ connection.
2. Độ trễ chờ pool, số connection đang dùng, mức độ dùng CPU/RAM/page cache.
3. Số request đến theo giây và số transaction đồng thời.
4. Các query có traversal lớn, Cartesian product hoặc thiếu index.
5. Sự cố routing/cluster và kết nối mới.

Tăng pool size quá cao có thể gây thêm tải lên server. Lựa chọn hợp lý thường là tối ưu query, rút ngắn transaction, giới hạn concurrency hoặc điều chỉnh pool theo số đo thực tế.

## 9. So sánh một tình huống giữa bốn datastore

Giả sử endpoint <code>GET /orders/ord-101</code> có deadline 1,2 giây, và tầng dữ liệu thấy chậm. Cần xác định đúng chỗ nghẽn:

| Tình huống thực tế | MongoDB | Redis Lettuce | Cassandra | Neo4j |
|---|---|---|---|---|
| Không có node reachable | Server selection / connect failure | Connect / reconnect failure | Không có coordinator phù hợp, connect failure | Routing / connect failure |
| Tải đồng thời vượt mức | Connection pool checkout wait | Command queue / app-level pool hoặc giới hạn concurrency | In-flight, throttling, pending queue | Connection acquisition wait |
| Query bản thân chạy lâu | Command/read/operation timeout | Command timeout; chú ý blocking command | Request timeout | Transaction/query timeout |
| Bản ghi đã ghi nhưng client timeout | Trạng thái ghi có thể chưa rõ | Trạng thái command có thể chưa rõ | Mutation có thể đã áp dụng | Transaction có thể đã commit hoặc rollback tùy thời điểm; cần xác minh |
| Client retry vô hạn | Dồn server selection/pool | Command backlog tăng khi reconnect | Coordinator và node bị tăng tải | Pool và transaction bị dồn |

Không thể dựa vào một log “timeout after 1000ms” để quyết định tăng tham số nào. Đầu tiên phải biết **giai đoạn nào vượt ngân sách** và **liệu thao tác có thể đã được áp dụng**.

## 10. Thiết kế chính sách lỗi và retry thống nhất

### 10.1. Lỗi khác nhau đòi cách xử lý khác nhau

| Nhóm lỗi | Ý nghĩa chính | Hướng xử lý |
|---|---|---|
| Connect timeout | Không tạo được connection tới endpoint theo thời gian cho phép | Kiểm tra địa chỉ, DNS/TLS/mạng, cluster health; retry có giới hạn khi an toàn |
| Server selection / discovery timeout | Không tìm thấy server có thể phục vụ thao tác | Kiểm tra topology, vai trò leader/primary, routing và mạng |
| Pool acquisition timeout | Không lấy được tài nguyên do contention | Quan sát pool, query giữ tài nguyên, concurrency và queue |
| Operation/request timeout | Không có kết quả trong giới hạn | Kiểm tra query/index, tải, mạng, phân vùng; xác định tính an toàn trước khi retry |
| Validation / permission error | Tham số sai, không có quyền | Sửa input/config; không retry tự động |
| Conflict / conditional write not applied | Trạng thái thay đổi hoặc điều kiện không thỏa | Trả conflict/không áp dụng; không coi là lỗi kết nối |

**Một số driver có thể tự retry hoặc thực hiện rediscovery.** Ứng dụng cần biết điều này trước khi thêm retry ở HTTP/service. Nếu mỗi tầng retry ba lần, số thao tác xuống database có thể tăng theo cấp số nhân.

### 10.2. Những tình huống timeout khi ghi

Xem trình tự:

~~~mermaid
sequenceDiagram
    participant A as Java Service
    participant D as Driver
    participant S as Database

    A->>D: Ghi order(requestId=R1)
    D->>S: INSERT / UPDATE
    S->>S: Áp dụng thay đổi
    S--xD: Phản hồi bị mất / mạng chậm
    D-->>A: Timeout
    Note over A,S: Timeout ở client không chứng minh ghi thất bại
    A->>D: Tra cứu bằng operation ID hoặc retry idempotent
    D->>S: Kiểm tra trạng thái đã ghi
    S-->>D: Dữ liệu hiện có
    D-->>A: Kết quả đối soát
~~~

Trường hợp này được gọi là **unknown outcome** hoặc trạng thái chưa xác định. Để xử lý:

1. Sinh <code>requestId</code> hoặc operation ID ổn định trước khi ghi.
2. Thiết kế tính idempotent bằng unique index/constraint, điều kiện ghi hoặc trạng thái xử lý riêng.
3. Khi timeout, kiểm tra theo ID ổn định hoặc đưa công việc vào đối soát; tránh tạo ID mới mỗi lần retry.
4. Chỉ retry thao tác đã chứng minh an toàn, trong deadline còn lại và retry budget đã định.
5. Trả trạng thái cho người dùng phản ánh đúng mức độ chắc chắn; không khẳng định “chưa ghi” khi chỉ biết đã timeout.

Với một thao tác thanh toán qua dịch vụ ngoài database, điều kiện an toàn còn khó hơn; cần thiết kế idempotency ở phía dịch vụ thanh toán, vì transaction của MongoDB/Redis/Cassandra/Neo4j không bao phủ hệ thống bên ngoài.

### 10.3. Backoff, jitter và giới hạn tải

Nếu một node đang chậm, 10.000 request retry ngay có thể tạo thêm nghẽn. Dùng exponential backoff có jitter và **giới hạn số lần thử**. Bất kỳ thời gian backoff nào cũng tiêu thụ deadline tổng. Đừng retry khi thời gian còn lại thấp hơn thời gian cần thiết để trả kết quả có ích.

Một chính sách minh họa:

~~~text
Read operation, deadline 1200 ms:
- Lần 1: timeout tối đa 650 ms (hoặc thời gian còn lại nhỏ hơn)
- Nếu gặp lỗi transient và còn ngân sách:
    nghỉ 50-120 ms (có jitter)
- Lần 2: timeout theo ngân sách còn lại, trừ khoảng dành cho response
- Không retry tiếp nếu deadline đã gần hết

Write operation:
- Chỉ cho retry khi được chứng minh idempotent
- Nếu timeout khiến kết quả chưa xác định: đối soát hoặc trả trạng thái pending
~~~

Các con số cần được hiệu chỉnh theo workload, mạng và SLA thực. Timeout quá nhỏ làm tăng false failure; quá lớn làm hàng đợi và thread/connection bị giữ lâu.

## 11. Kiến trúc cấu hình timeout trong Java

### 11.1. Tách cấu hình nghiệp vụ và cấu hình driver

Một đối tượng cấu hình cấp dịch vụ có thể cung cấp các ràng buộc cấp cao:

~~~java
import java.time.Duration;

record DataAccessPolicy(
        Duration overallDeadline,
        Duration singleAttemptBudget,
        Duration maximumBackoff,
        int maximumAttempts) {

    DataAccessPolicy {
        if (overallDeadline.isNegative()
                || overallDeadline.isZero()
                || singleAttemptBudget.isZero()
                || singleAttemptBudget.isNegative()
                || maximumBackoff.isNegative()
                || maximumAttempts < 1) {
            throw new IllegalArgumentException(
                    "Invalid data access policy");
        }
    }
}
~~~

Cấu hình driver nằm trong infrastructure/composition root; chính sách nghiệp vụ có thể nằm ở application. Tránh để domain service biết các kiểu như <code>MongoClientSettings</code>, <code>RedisURI</code>, <code>DriverConfigLoader</code> hoặc <code>org.neo4j.driver.Config</code> trừ khi có lý do kiến trúc rõ ràng.

Ví dụ một cấu trúc dự án:

~~~text
application/
  OrderReader.java
  DataAccessPolicy.java
  DataAccessDeadline.java

ports/
  OrderAccess.java

infrastructure/
  mongo/MongoOrderAdapter.java
  mongo/MongoClientFactory.java
  redis/RedisCacheAdapter.java
  redis/RedisClientFactory.java
  cassandra/CassandraActivityAdapter.java
  cassandra/CassandraSessionFactory.java
  neo4j/Neo4jGraphAdapter.java
  neo4j/Neo4jDriverFactory.java

configuration/
  DataAccessProperties.java
~~~

Ứng dụng quản lý vòng đời client và quyết định deadline, còn adapter ánh xạ sang các timeout mà driver thực sự hỗ trợ. Nếu driver không thể huỷ một lệnh đã gửi, adapter phải ghi rõ giới hạn đó trong hành vi và log.

### 11.2. Khi có nhiều datastore trong một request

Giả sử API đọc Redis cache, cache miss thì đọc MongoDB. Đây là **một** deadline, dù có hai lời gọi:

~~~mermaid
flowchart TD
    A[HTTP GET order, deadline 900ms] --> B[Đọc Redis]
    B -->|hit hợp lệ| C[Trả response]
    B -->|miss hoặc cache không sẵn sàng| D[Đọc MongoDB với thời gian còn lại]
    D --> E{Có kết quả?}
    E -->|Có| F[Trả và tùy chọn cập nhật cache]
    E -->|Không| G[NOT_FOUND hoặc lỗi phù hợp]
~~~

Không nên để Redis chờ 800 ms rồi mới cấp MongoDB 800 ms nếu request chỉ có 900 ms. Cache timeout thường phải ngắn hơn deadline tổng và có dự phòng cho nguồn chính.

Khi đọc song song nhiều datastore, tổng độ trễ không đơn giản bằng tổng từng timeout, nhưng vẫn cần giới hạn fan-out, concurrency và deadline. Với timeout phía client, các thao tác phụ đang chạy có thể cần chủ động cancel hoặc ngăn chúng gây tải dư, tùy API driver hỗ trợ.

### 11.3. Cấu hình theo môi trường mà không che giấu lý do

Các ngưỡng thường được đưa vào file cấu hình ứng dụng hoặc biến môi trường, ví dụ minh họa:

~~~yaml
data-access:
  order-read:
    overall-deadline: 1200ms
    max-attempts: 2
  mongo:
    server-selection-timeout: 2s
    connect-timeout: 1s
    pool-max-wait: 500ms
  redis:
    connect-timeout: 600ms
    command-timeout: 300ms
  cassandra:
    connect-timeout: 2s
    request-timeout: 900ms
  neo4j:
    connect-timeout: 1s
    acquisition-timeout: 500ms
    transaction-timeout: 2s
~~~

Đây là **schema cấu hình do ứng dụng tự định nghĩa**, không phải định dạng mặc định được mọi driver đọc trực tiếp. Mỗi adapter/factory phải ánh xạ chính xác thuộc tính sang API tương ứng. Các giá trị có thể áp dụng cho các tuyến request khác nhau nên không có yêu cầu mọi timeout trong cùng file phải nhỏ hơn deadline của endpoint đọc đơn.

Khi thay đổi cấu hình, ghi lại bản build, phiên bản driver, trường đã sửa, trước/sau của các chỉ số và cách rollback. Không sửa ngầm mọi timeout lên một giá trị mới mà không đo kết quả.

## 12. Quan sát để biết timeout xảy ra ở pha nào

### 12.1. Thu thập dấu hiệu ở nhiều tầng

| Tầng | Metric hoặc trace cần có | Câu hỏi cần trả lời |
|---|---|---|
| HTTP / use case | p50/p95/p99, request timeout, deadline exceeded, số retry | Người dùng bị chậm ở endpoint nào? |
| Connect / topology | Thời gian thiết lập connection, lỗi DNS/TLS/connect, đổi node, server selection failures | Có lỗi tiếp cận node không? |
| Pool / queue | Pool in-use/available, checkout latency, waiters, timeout khi acquire, in-flight requests | Có đang xếp hàng vì giới hạn tài nguyên không? |
| Command / query | Thời gian thao tác, số timeout, query plan, kết quả đọc/ghi | Lệnh nào chậm và vì sao? |
| Datastore server | CPU, memory, storage, network, replication/cluster health, slow query | Có vấn đề do query, node hay replication? |
| Retry / fallback | Tỷ lệ retry, số lần thử, cache fallback, unknown outcomes | Có đang khuếch đại tải hoặc tạo bất định dữ liệu? |

Không đưa ID người dùng, order ID hay full query chứa dữ liệu nhạy cảm làm label metric vì gây cardinality cao và rủi ro lộ thông tin. Có thể dùng operation name cố định như <code>order.findById</code> và trace ID để ghép các sự kiện.

### 12.2. Một ví dụ log có ý nghĩa

~~~json
{
  "operation": "order.findById",
  "datastore": "mongo",
  "phase": "pool_acquire",
  "durationMs": 523,
  "deadlineRemainingMs": 310,
  "attempt": 1,
  "outcome": "acquisition_timeout",
  "traceId": "example-trace-id"
}
~~~

Log này là dạng do ứng dụng chuẩn hóa; driver thực tế không nhất thiết cung cấp đúng các trường như trên. Nếu không có sự kiện checkout từ driver, không nên tự suy “pool_acquire” chỉ từ tổng thời lượng lệnh.

### 12.3. Chẩn đoán bằng triệu chứng

**Triệu chứng 1:** thời gian chờ pool tăng trước khi có query chậm. Kiểm tra concurrency, transaction giữ connection lâu và pool size. Điều chỉnh capacity có thể giúp, nhưng cần đảm bảo server chịu được số connection cao hơn.

**Triệu chứng 2:** connect timeout tăng sau triển khai sang vùng mạng mới. Kiểm tra DNS, TLS, firewall, định tuyến, số node và topology. Tăng operation timeout đơn thuần không sửa một host unreachable.

**Triệu chứng 3:** kết nối nhanh nhưng Cassandra request timeout nhiều. Xem partition, consistency level, tombstones, compaction và tải node.

**Triệu chứng 4:** Redis command latency thấp trên server nhưng ứng dụng vẫn timeout. Kiểm tra command queue, event loop, mạng, thread starvation, thao tác blocking và việc dùng cùng connection cho các lệnh có đặc tính khác nhau.

**Triệu chứng 5:** Neo4j acquire timeout tăng sau khi mở truy vấn graph nhiều bước. Quan sát thời gian transaction, số kết quả và execution plan; rút ngắn giao dịch, giới hạn traversal rồi mới cân nhắc tăng pool.

## 13. Kiểm thử timeout bằng các tình huống có thể tái hiện

### 13.1. Ma trận kiểm thử

| Kịch bản | Cách kích hoạt | Kỳ vọng |
|---|---|---|
| Endpoint không reachable | Kết nối tới cổng không lắng nghe hoặc chặn đường mạng | Thoát có giới hạn, phân loại connect/discovery error chính xác |
| Pool bị chiếm hết | Giữ đủ connection/transaction, gửi thêm request | Acquire timeout có giới hạn; hàng chờ không tăng vô tận |
| Câu lệnh chậm | Dùng môi trường test có query chậm hoặc kiểm soát network delay | Deadline được tuân thủ ở client; log phân biệt execute timeout |
| Cache Redis không phản hồi | Ngắt Redis trong request cache-aside | Fallback theo chính sách hoặc trả lỗi có kiểm soát |
| Cassandra node chậm | Thử trong cụm test với network latency/CPU pressure | Request timeout và retry không khuếch đại tải ngoài kế hoạch |
| Neo4j transaction giữ connection lâu | Giữ transaction trong test, tạo contention | Đo acquire latency và limit pool rõ ràng |
| Ghi được nhưng phản hồi bị mất | Chặn phản hồi sau khi server nhận ghi | Không tạo bản ghi trùng khi retry; đối soát được |
| Retry hết ngân sách | Gây nhiều lỗi transient liên tiếp | Không vượt deadline đáng kể do retry bổ sung; số lần thử hữu hạn |
| Đổi cấu hình | Chạy cùng workload trước/sau khi giảm/tăng một ngưỡng | Có số liệu p95/p99 và error rate để đánh giá |
| Shutdown | Dừng ứng dụng trong khi có tác vụ | Tài nguyên được đóng và xử lý in-flight có giới hạn |

Ở mức test tích hợp, có thể dùng Testcontainers với datastore thật và một công cụ mô phỏng mất kết nối, độ trễ hoặc chặn gói tin. Test đơn vị với fake clock/fake adapter có thể xác minh quyết định retry, nhưng **không chứng minh** socket, pool hoặc transaction timeout của driver hoạt động như dự kiến.

### 13.2. Những assertion nên có

1. Lời gọi có giới hạn thời gian: sau timeout, request hoàn tất theo hợp đồng API, không treo vô hạn.
2. Hệ thống phân loại lỗi đúng, không biến timeout thành <code>NOT_FOUND</code>.
3. Khi acquire timeout, số request xếp hàng và thread/connection được kiểm soát.
4. Khi một attempt timeout, retry chỉ xảy ra nếu còn ngân sách và thao tác an toàn.
5. Với ghi có <code>requestId</code> ổn định, số hiệu ứng nghiệp vụ sau retry vẫn đúng một.
6. Hết request deadline không mặc định tuyên bố database đã rollback.
7. Shutdown hoàn tất có kiểm soát, không rò client/session/connection.

Khi kiểm thử, lưu phiên bản driver/server, số node, môi trường mạng, workload, cấu hình timeout, số connection, kết quả assertion và thông số đo. Nếu thực hiện ngắt mạng, cần xác định điểm ngắt để biết đây là lỗi **trước khi gửi lệnh**, **trong khi gửi**, hay **sau khi server đã xử lý**.

## 14. Quy trình chọn giá trị timeout cho production

Không có một bộ số chung tối ưu cho mọi mô hình NoSQL. Nên chọn theo quy trình:

1. **Đo baseline:** độ trễ kết nối bình thường, thời gian acquire, phân vị query, peak concurrency và mức tải server.
2. **Xác định SLA/SLO:** request nào cần trả trong bao lâu? Có chấp nhận stale read, retry hay trạng thái pending?
3. **Chọn deadline tổng:** tính cả xử lý ứng dụng, network hop, cache lookup, backoff và phản hồi.
4. **Giới hạn pool/queue:** tránh request chờ không giới hạn khi lượng vào vượt khả năng xử lý.
5. **Đặt timeout cho từng lớp:** gắn chúng với giai đoạn và tài nguyên thực của driver, kiểm tra các giá trị chồng lấp.
6. **Kiểm tra lỗi hiếm:** node failover, TLS delay, high latency, loss of response và quá tải đồng thời.
7. **Theo dõi production:** timeout rate, retry rate, pool wait, p99, throughput, CPU/memory và error budget.
8. **Điều chỉnh có bằng chứng:** sửa một nhóm tham số, kiểm tra ảnh hưởng và có phương án rollback.

### Ví dụ phân tích hai cấu hình

**Cấu hình A: pool max wait = 10 giây, HTTP deadline = 1 giây.** Phần lớn thời gian chờ pool dài hơn nhu cầu caller. Các tác vụ sau timeout phía HTTP có thể tiếp tục chiếm tài nguyên nếu không được hủy hoặc giới hạn thích hợp. Nên điều chỉnh pool wait/kiểm soát concurrency sao cho thống nhất với deadline.

**Cấu hình B: TCP connect timeout = 50 ms trên đường mạng liên vùng, retry 5 lần liên tiếp.** Trong mạng chập chờn, ứng dụng dễ báo lỗi giả và gửi thêm tải do retry. Cần đo kết nối thật, khả năng failover, phân phối RTT và tổng retry budget.

Trong cả hai trường hợp, việc giảm số timeout quan sát được không phải mục tiêu duy nhất: cần giữ độ trễ, độ đúng dữ liệu và hiệu quả sử dụng tài nguyên trong giới hạn mong muốn.

## 15. Bài tập tổng hợp: cấu hình và chứng minh timeout

**Bối cảnh:** một API Java đọc đơn hàng từ MongoDB, dùng Redis làm cache. Ứng dụng còn có hai module đọc độc lập: hoạt động khách hàng trên Cassandra và quan hệ sản phẩm trên Neo4j. Mỗi module đã có driver hoạt động; nhiệm vụ là thiết kế giới hạn thời gian và chứng minh hành vi dưới lỗi.

**Phần A — Phân tích:**

- Viết bảng cho từng driver: connect, discovery/server selection (nếu có), acquire/queue, command/request/transaction, deadline tổng.
- Đặt deadline minh họa cho <code>GET /orders/{id}</code>, cache timeout ngắn hơn giới hạn còn lại của nguồn chính, nêu cách xử lý cache timeout.
- Chỉ rõ cơ chế giữ tính đúng đắn khi <code>PATCH /orders/{id}</code> timeout sau khi gửi write.
- Nêu quy tắc giới hạn retry và điều kiện dừng khi deadline cạn.

**Phần B — Hiện thực:**

1. Đưa cấu hình timeout ra ngoài code cứng (environment/properties) và kiểm tra giá trị hợp lệ.
2. Khởi tạo mỗi loại client/session theo đúng vòng đời; đóng tài nguyên khi ứng dụng dừng.
3. Cấu hình các timeout có hỗ trợ cho từng driver; ghi lại phiên bản thư viện và API sử dụng.
4. Gắn operation name, trace ID, attempt count và độ trễ vào metric/log đã loại bỏ dữ liệu nhạy cảm.
5. Viết một integration test cho connect failure, một test cho acquire/queue pressure và một test cho request timeout.
6. Mô phỏng unknown outcome của thao tác ghi và chứng minh không tạo hiệu ứng nghiệp vụ trùng.

**Phần C — Báo cáo:**

| Câu hỏi | Bằng chứng cần nộp |
|---|---|
| Timeout nào xảy ra ở từng pha? | Bảng cấu hình, phiên bản driver, log/trace |
| Kết nối hoặc pool có gây nghẽn không? | Đồ thị pool occupancy, queue, in-flight hoặc metric tương ứng |
| Retry có làm vượt deadline không? | Số attempt, thời gian từng attempt, tổng thời gian |
| Timeout ghi có làm sai dữ liệu không? | Test idempotency và kết quả đối soát |
| Thay đổi có cải thiện SLO không? | So sánh p95/p99, lỗi, throughput trước/sau cùng workload |

**Tiêu chí đạt:** người học xác định đúng nơi đặt giới hạn thời gian trên từng driver, biết thời gian acquire khác connect, áp dụng deadline tổng, xử lý timeout ghi theo tính bất định thực tế và có kiểm thử/metric chứng minh hệ thống đáp ứng hành vi đã cam kết.

## 16. Câu hỏi tự đánh giá

1. Vì sao <code>connectTimeout=1s</code> không bảo đảm mọi thao tác NoSQL kết thúc trong một giây?
2. Sự khác nhau giữa MongoDB <code>serverSelectionTimeout</code> và <code>maxWaitTime</code> là gì?
3. Trong Lettuce dùng kết nối chia sẻ, có nhất thiết tồn tại bước borrow connection từ pool cho mỗi request không?
4. Cassandra có thể gửi nhiều request trên một connection; khi quá tải cần quan sát thêm những đại lượng nào ngoài số kết nối?
5. Neo4j connection acquisition timeout có thể tăng dù thời gian TCP connect ổn định không? Vì sao?
6. Timeout phía client có chứng minh transaction hoặc mutation trên server đã dừng chưa?
7. Khi gọi Redis rồi MongoDB trong một request, tại sao mỗi driver không nên tự sử dụng hết toàn bộ deadline HTTP?
8. Khi retry một yêu cầu ghi tạo đơn sau timeout, điều kiện nào giúp ngăn tạo trùng?
9. Khi mọi truy vấn cùng chậm, làm cách nào phân biệt thiếu connection với server CPU quá tải hoặc query plan không tốt?
10. Vì sao phải ghi nhận phiên bản driver và cơ chế timeout có hiệu lực khi xây dựng cấu hình production?

**Kết luận:** cấu hình timeout hiệu quả bắt đầu bằng việc hiểu **thời gian bị tiêu tốn ở giai đoạn nào**. Connect timeout quản lý thiết lập kết nối; acquire timeout giới hạn chờ tài nguyên (khi có); request, command hoặc transaction timeout giới hạn chờ thao tác theo cơ chế driver; deadline tổng bảo vệ trải nghiệm người gọi. Kết hợp những giới hạn ấy với quan sát, backpressure, retry có điều kiện và idempotency mới tạo ra tầng truy cập NoSQL Java đáng tin cậy.
