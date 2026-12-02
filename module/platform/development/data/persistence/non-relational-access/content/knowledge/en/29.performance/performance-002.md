# Tái sử dụng client và điều chỉnh bộ kết nối hoặc số yêu cầu đang xử lý

## 1. Bối cảnh và mục tiêu

Khi ứng dụng Java truy cập MongoDB, Redis, Cassandra hay Neo4j, độ trễ không chỉ phụ thuộc vào truy vấn và chỉ mục. Mỗi lần tạo kết nối mạng có thể phải thực hiện DNS, TCP, TLS, xác thực, khám phá topology và khởi tạo tài nguyên của driver. Nếu ứng dụng tạo client mới cho từng HTTP request, chi phí này lặp lại, gây nhiều kết nối ngắn hạn, tăng tải cho máy chủ và khiến độ trễ khó dự đoán.

Ở chiều ngược lại, giữ một client dùng chung chưa đủ để bảo đảm hiệu năng: một lượng lớn yêu cầu đồng thời vẫn có thể làm đầy connection pool, tích tụ hàng đợi, chiếm bộ nhớ hoặc khiến máy chủ dữ liệu quá tải.

Bài này nằm trong chương **Hiệu năng** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Phạm vi là ứng dụng Java làm việc với các mô hình NoSQL document, key-value, wide-column và graph. Sau bài học, người học có thể:

- Phân biệt **client/driver dài hạn**, **kết nối vật lý**, **session/transaction ngắn hạn** và **yêu cầu đang xử lý** (in-flight request).
- Thiết kế vòng đời tài nguyên phù hợp cho MongoDB, Redis, Cassandra và Neo4j.
- Chọn điểm khởi đầu hợp lý cho kích thước pool, giới hạn đồng thời, thời gian chờ và hàng đợi; sau đó điều chỉnh bằng số liệu.
- Nhận biết khi nào tăng số kết nối giúp ích, khi nào chỉ làm tăng cạnh tranh tài nguyên hoặc che giấu truy vấn chậm.

## 2. Tái sử dụng đúng đối tượng

Một hệ thống thường có luồng xử lý như sau:

~~~text
HTTP / message consumers
        |
        v
Giới hạn yêu cầu đồng thời (admission control)
        |
        v
Client/driver được tái sử dụng trong vòng đời ứng dụng
        |
        +-- Connection pool / các kết nối được multiplex
        |
        v
MongoDB / Redis / Cassandra / Neo4j
~~~

**Client** thường nắm cấu hình và tài nguyên đắt tiền như thread I/O, metadata về cluster, TLS và các kết nối. **Connection pool** quản lý các kết nối vật lý có thể tái sử dụng. **Session/transaction** thể hiện một đơn vị công việc hoặc ngữ cảnh giao dịch, không mặc nhiên có cùng quy tắc chia sẻ giữa các thread. **In-flight request** là thao tác đã được nhận nhưng chưa hoàn thành, có thể đang chạy, chờ connection hoặc chờ phản hồi.

| Công nghệ Java | Tài nguyên nên tạo ít lần, dùng chung | Tài nguyên theo thao tác | Lưu ý về kết nối |
| --- | --- | --- | --- |
| MongoDB Java Driver | **MongoClient**, các handle MongoDatabase/MongoCollection | Cursor và transaction/session theo nhu cầu, quản lý vòng đời rõ ràng | Pool theo địa chỉ máy chủ; thao tác của synchronous driver thường phải checkout connection |
| Redis với Lettuce | **RedisClient** và có thể một **StatefulRedisConnection** dùng chung cho lệnh thông thường | Ngữ cảnh transaction hoặc kết nối dành riêng cho lệnh blocking | Có thể multiplex nhiều lệnh qua một kết nối; pool không phải lúc nào cũng tăng throughput |
| Cassandra Java Driver 4.x | **CqlSession** | Statement và kết quả truy vấn theo thao tác | Nhiều request có thể đồng thời đi qua một kết nối nhờ giao thức multiplex |
| Neo4j Java Driver | **Driver** | **Session** và transaction tạo cho đơn vị công việc, đóng sau khi dùng | Driver duy trì pool; Session không được chia sẻ đồng thời giữa các thread |

Các đối tượng có tên giống nhau không nhất thiết có cùng ngữ nghĩa. Ví dụ, **CqlSession** là đối tượng dài hạn của Cassandra, còn **Session** của Neo4j là đối tượng ngắn hạn. Không áp dụng một quy tắc chung kiểu “mọi Session đều là singleton” cho các driver khác nhau.

Trong ứng dụng web, cách tổ chức thường là tạo một client/driver qua dependency injection khi ứng dụng khởi động, sử dụng lại ở các service và đóng khi ứng dụng dừng. Tránh tạo client mới trong controller, repository method hoặc mỗi lần tiêu thụ message.

## 3. Pool và giới hạn in-flight giải quyết hai vấn đề khác nhau

### 3.1. Connection pool

Pool giới hạn số kết nối vật lý mà một client có thể mở, đồng thời tiết kiệm chi phí khởi tạo lại. Các tham số thường gặp:

- **max pool size**: giới hạn kết nối của một pool. Giới hạn này có thể áp dụng **trên từng node/server**, tùy driver.
- **min pool size**: mức kết nối tối thiểu được giữ ấm; đặt cao làm tiêu tốn tài nguyên cả khi ít truy cập.
- **max connecting**: số kết nối mới được thiết lập đồng thời, giúp tránh bùng nổ kết nối trong lúc tăng tải.
- **connection acquisition / checkout timeout**: thời gian tối đa yêu cầu được phép chờ lấy connection.
- **idle time / lifetime**: chính sách loại bỏ kết nối rảnh hoặc cũ, tùy driver và hạ tầng.

Giữ pool quá nhỏ có thể làm yêu cầu chờ connection ngay cả khi database còn dư khả năng xử lý. Pool quá lớn có thể làm tăng số socket, bộ nhớ, context switching và lượng thao tác cùng lúc đổ vào database. **Pool tối đa là mức trần, không phải số kết nối chắc chắn đang mở**; min size, lưu lượng và hành vi driver mới quyết định số kết nối thực tế.

### 3.2. Giới hạn in-flight và backpressure

Với driver bất đồng bộ hoặc giao thức multiplex, một kết nối có thể phục vụ nhiều thao tác chưa hoàn tất. Khi đó **số connection không đồng nghĩa số request đang chạy**. Nếu nhận thao tác nhanh hơn tốc độ hệ thống hoàn thành, hàng đợi sẽ tăng; dù pool chưa đầy, p95/p99 latency vẫn có thể rất cao.

Do đó cần một giới hạn đồng thời theo khả năng chịu tải, chẳng hạn semaphore, bounded executor, giới hạn số message đang xử lý hoặc cơ chế backpressure của reactive stream. Khi hết chỗ, hệ thống phải có chính sách rõ ràng: chờ ngắn có giới hạn, từ chối có kiểm soát hoặc giảm tốc độ tiêu thụ. Không đẩy vô hạn việc vào hàng đợi để tạo cảm giác rằng ứng dụng vẫn nhận được request.

### 3.3. Thời gian chờ theo ngân sách tổng

Một thao tác có thể dành thời gian ở nhiều nơi:

~~~text
Tổng độ trễ
  = chờ được nhận xử lý
  + chờ lấy connection / chờ trong driver
  + truyền mạng
  + thời gian xử lý ở database
  + nhận và giải mã kết quả
~~~

Ví dụ endpoint có hạn xử lý 800 ms có thể phân bổ: tối đa 50 ms chờ semaphore, 150 ms chờ connection, khoảng 300 ms thực thi truy vấn, phần còn lại cho mạng, xử lý ứng dụng và dự phòng. Các timeout phải phù hợp với deadline tổng của request; không coi các con số minh họa này là cấu hình chuẩn cho mọi hệ thống.

Server-side query timeout (ví dụ **maxTimeMS** ở MongoDB) có phạm vi khác với socket timeout, checkout timeout và deadline của HTTP request. Nếu retry, cần tính cả thời gian chờ và các lần thử trong ngân sách tổng; chỉ retry thao tác an toàn theo ngữ nghĩa nghiệp vụ, có giới hạn và có backoff.

## 4. Ước lượng năng lực trước khi điều chỉnh

Theo định luật Little, trong trạng thái ổn định:

**Số yêu cầu trung bình đang ở trong hệ thống = thông lượng trung bình × thời gian lưu lại trung bình**

\[
L = \lambda W
\]

Trong đó **L** là số thao tác trung bình chưa hoàn thành, **λ** là số thao tác mỗi giây, **W** là độ trễ trung bình tính theo giây. Phải dùng cùng phạm vi đo và dùng **trung bình**, không thay W bằng p95/p99.

Giả sử mỗi instance tạo trung bình **250 thao tác dữ liệu/giây**, thời gian hoàn thành trung bình của một thao tác là **60 ms**:

\[
L = 250 \times 0{,}060 = 15
\]

Ở mức tải đó, trung bình có khoảng 15 thao tác đồng thời. Có thể thử giới hạn in-flight khoảng **24–32 thao tác/instance** làm điểm bắt đầu, rồi chạy kiểm thử tải để điều chỉnh. Đây không phải công thức tự động tính kích thước connection pool: với MongoDB synchronous driver, một số thao tác cần checkout connection trong lúc chạy; với Redis và Cassandra, nhiều thao tác có thể cùng sử dụng một kết nối.

Hãy tính theo **thao tác gửi tới database**, không chỉ HTTP requests. Nếu một HTTP request gọi database ba lần, workload database có thể lớn hơn rất nhiều workload API. Đồng thời tính theo **từng instance** và toàn cụm: tám instance cùng cấu hình giới hạn 32 có khả năng phát sinh tới 256 thao tác in-flight toàn ứng dụng, chưa tính tác vụ nền hoặc dịch vụ khác.

Một ví dụ về ngân sách kết nối: nếu tám instance ứng dụng cùng truy cập một MongoDB server và mỗi instance có pool tối đa 120, riêng các pool đó có thể cần tới **8 × 120 = 960 kết nối tới server ấy** khi tất cả đều đạt trần. Trong replica set, driver có thể có pool và kết nối giám sát tới nhiều thành viên, nên phải đối chiếu với metrics thực tế của từng server.

## 5. Triển khai trong Java

### 5.1. Tạo MongoClient một lần và cấu hình pool

Ví dụ với Spring và MongoDB synchronous Java Driver:

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import java.util.concurrent.TimeUnit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
public class MongoConnectionConfig {
    @Bean(destroyMethod = "close")
    MongoClient mongoClient(Environment environment) {
        String uri = environment.getRequiredProperty("app.mongodb.uri");

        MongoClientSettings settings = MongoClientSettings.builder()
            .applyConnectionString(new ConnectionString(uri))
            .applyToConnectionPoolSettings(pool -> pool
                .maxSize(40)
                .minSize(4)
                .maxConnecting(4)
                .maxWaitTime(150, TimeUnit.MILLISECONDS))
            .build();

        return MongoClients.create(settings);
    }
}
~~~

Ở đây, **40**, **4** và **150 ms** chỉ là thông số để minh họa cách cấu hình. URI cần được cấp qua cấu hình bảo mật của ứng dụng. Spring quản lý singleton bean và gọi **close()** khi context dừng; nhiều repository có thể dùng chung client ấy. Không gọi **close()** sau mỗi truy vấn.

Giới hạn pool chỉ bảo vệ số kết nối; để hạn chế số tác vụ cùng truy cập tài nguyên, có thể thêm một giới hạn in-flight tại tầng service:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import org.bson.Document;
import org.springframework.stereotype.Service;

@Service
public class OrderReader {
    private final MongoCollection<Document> orders;
    private final Semaphore permits = new Semaphore(32);

    public OrderReader(MongoClient client) {
        this.orders = client.getDatabase("app").getCollection("orders");
    }

    public Document findByOrderId(String orderId) {
        boolean acquired;
        try {
            acquired = permits.tryAcquire(50, TimeUnit.MILLISECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while waiting for capacity", e);
        }
        if (!acquired) {
            throw new RejectedExecutionException("Database concurrency limit reached");
        }

        try {
            return orders.find(Filters.eq("orderId", orderId))
                .maxTime(250, TimeUnit.MILLISECONDS)
                .first();
        } finally {
            permits.release();
        }
    }
}
~~~

**Điểm cần hiểu:** semaphore giới hạn tối đa 32 lời gọi đồng thời **qua service này trong một instance**. Những đường truy cập khác tới MongoDB vẫn cần được tính vào ngân sách. Với API, hãy chuyển tình trạng hết khả năng nhận việc thành phản hồi hoặc cơ chế giảm tải phù hợp; đừng nuốt lỗi và tiếp tục chờ không giới hạn. Nếu dùng WebFlux/reactive driver, không gọi **tryAcquire** kiểu blocking trên event-loop; dùng concurrency operator/backpressure bất đồng bộ và giải phóng permit cả khi thành công, lỗi hoặc hủy.

**maxTime(...)** trong ví dụ là giới hạn thực thi truy vấn phía MongoDB ở mức thích hợp; nó không thay thế deadline đầu-cuối, giới hạn chờ pool hay kiểm soát mạng. Truy vấn theo **orderId** cần có chỉ mục thích hợp theo workload, nếu không tăng pool chỉ làm nhiều truy vấn quét dữ liệu chạy đồng thời.

### 5.2. Redis: cân nhắc multiplex trước khi thêm pool

Với Lettuce, **RedisClient** và **StatefulRedisConnection** dùng cho lệnh Redis thông thường có thể được chia sẻ giữa các thread:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public final class RedisLookup implements AutoCloseable {
    private final RedisClient client;
    private final StatefulRedisConnection<String, String> connection;

    // Khởi tạo một lần khi ứng dụng khởi động.
    public RedisLookup(String redisUri) {
        this.client = RedisClient.create(redisUri);
        this.connection = client.connect();
    }

    public String get(String key) {
        return connection.sync().get(key);
    }

    @Override
    public void close() {
        connection.close();
        client.shutdown();
    }
}
~~~

Với các lệnh thông thường, Lettuce có thể gửi nhiều lệnh đang chờ phản hồi trên một connection. Điều chỉnh **in-flight commands**, mức tăng của hàng đợi, thời gian xử lý lệnh, kích thước payload và giới hạn timeout trước khi kết luận phải tạo nhiều connection. Các thao tác blocking (ví dụ **BLPOP**) hoặc ngữ cảnh transaction cần cân nhắc kết nối dành riêng; chia sẻ bừa bãi có thể gây giữ kết nối hoặc ảnh hưởng đến các luồng khác. Nếu dùng Jedis hay thư viện khác, xem lại quy tắc thread-safety và pooling của đúng phiên bản, không sao chép giả định từ Lettuce.

### 5.3. Cassandra: một CqlSession, nhiều yêu cầu qua connection

Với Cassandra Java Driver 4.x, **CqlSession** thường được tạo một lần và dùng chung. Driver hỗ trợ thực hiện bất đồng bộ, quản lý các connection theo node và có thể gửi nhiều yêu cầu đồng thời trên mỗi connection.

~~~java
// Tạo CqlSession trong cấu hình ứng dụng, dùng chung cho các repository.
// PreparedStatement cũng nên được chuẩn bị và tái sử dụng.
CompletionStage<AsyncResultSet> future =
    cqlSession.executeAsync(boundStatement);
~~~

Đo số request in-flight, request timeout, queue/overload và độ trễ theo node trước khi tăng pool. Giới hạn số tác vụ đang đợi **CompletionStage** hoặc giới hạn mức đồng thời của luồng xử lý message, vì mở thêm connection không tự bảo đảm máy chủ Cassandra xử lý thêm được thao tác. Cần bảo đảm thao tác bất đồng bộ được theo dõi tới lúc hoàn tất và không phát sinh một danh sách future tăng vô hạn.

### 5.4. Neo4j: Driver dùng chung, Session ngắn hạn

Ví dụ với Neo4j Java Driver 5.x:

~~~java
// driver là singleton do ứng dụng tạo và đóng khi dừng.
try (Session session = driver.session(SessionConfig.forDatabase("neo4j"))) {
    String name = session.executeRead(tx ->
        tx.run(
            "MATCH (u:User {id: $id}) RETURN u.name AS name",
            Values.parameters("id", userId))
          .single()
          .get("name")
          .asString()
    );
    return name;
}
~~~

**Driver** được chia sẻ và quản lý pool; **Session** được tạo cho đơn vị công việc và đóng sớm bằng **try-with-resources**. Session không phải đối tượng an toàn để nhiều thread cùng thực hiện thao tác đồng thời. Chú ý thời gian transaction giữ kết nối, connection acquisition timeout và giới hạn đồng thời của ứng dụng. **executeRead** có cơ chế transaction retry của driver theo ngữ nghĩa API; callback phải phù hợp với khả năng được thực hiện lại.

## 6. Quy trình điều chỉnh có số liệu

Không thể chọn một giá trị pool hay concurrency tối ưu chỉ dựa vào số CPU hoặc số HTTP threads. Cần đo ở đúng điểm nghẽn:

1. **Xác định workload.** Ghi số thao tác database/giây, tỉ lệ đọc/ghi, truy vấn phổ biến, kích thước kết quả, số instance, cấu hình cluster và mục tiêu p95/p99 cùng lỗi cho từng API.
2. **Thiết lập baseline.** Bắt đầu bằng một client dài hạn mỗi cấu hình kết nối, đặt timeout hữu hạn và giới hạn in-flight thận trọng. Dùng truy vấn có chỉ mục và payload tương ứng sản xuất.
3. **Chạy tăng tải có kiểm soát.** So sánh các mức lưu lượng ổn định, đo cả lúc warm-up lẫn steady state. Giữ nguyên workload khi thay đổi một tham số, không đồng thời tăng pool, concurrency và số instance.
4. **Tìm điểm bão hòa.** Quan sát throughput ngừng tăng trong khi p95/p99, thời gian chờ hoặc lỗi bắt đầu tăng. Giảm mức đồng thời về vùng vận hành ổn định, giữ một phần dư địa cho đột biến.
5. **Kiểm tra khi có sự cố.** Đo hành vi lúc database phản hồi chậm, mất kết nối, failover hoặc deploy nhiều instance; xác nhận hàng đợi, timeout và retry đều kết thúc trong ngân sách dự kiến.

Các nhóm số liệu cần theo dõi cùng nhau:

| Vị trí đo | Số liệu hữu ích | Ý nghĩa |
| --- | --- | --- |
| Ứng dụng | Throughput, số thao tác in-flight, số bị từ chối, queue depth, p50/p95/p99 | Cho biết giới hạn đồng thời có phù hợp với lưu lượng hay không |
| Pool/driver | Connection đang dùng/rảnh/đang tạo, số waiter, thời gian checkout, connection acquisition timeout | Phát hiện thiếu connection hoặc chờ pool |
| Driver bất đồng bộ | Pending commands/requests, request timeout, hàng đợi theo node | Phát hiện multiplex quá nhiều việc dù connection count thấp |
| Database | CPU, bộ nhớ, network, active operations, slow query, lock/contention, số connection | Nhận biết máy chủ đã bão hòa hay truy vấn có vấn đề |
| Hệ thống phân tán | Số pod/instance, topology, lỗi theo node, retry rate | Kiểm tra tổng ngân sách tài nguyên của toàn cụm |

### Diễn giải triệu chứng và quyết định

| Quan sát | Giả thuyết cần kiểm chứng | Hành động thử nghiệm |
| --- | --- | --- |
| Database còn dư tài nguyên; thời gian chờ checkout cao; pool luôn kín | Pool là nút thắt | Tăng pool theo bước nhỏ và đo lại, đồng thời kiểm tra connection bị giữ quá lâu |
| Pool có nhiều connection rảnh; p99 vẫn tăng, CPU database cao | Truy vấn hoặc server là nút thắt | Tối ưu chỉ mục/truy vấn, giảm concurrency, xem giới hạn tài nguyên server |
| Redis/Cassandra ít connection nhưng pending requests liên tục tăng | Hàng đợi lệnh đang phình, có thể do downstream chậm | Giới hạn in-flight, kiểm tra latency server và payload; chưa vội tăng pool |
| Lỗi timeout bùng lên lúc scale-out | Nhiều instance cùng tạo connection hoặc tăng lưu lượng quá nhanh | Tính tổng pool, giảm tốc độ tạo connection, warm-up và điều chỉnh retry |
| Throughput gần như không tăng khi nâng concurrency nhưng p95/p99 xấu đi | Hệ thống đã tới vùng bão hòa | Hạ concurrency, xử lý bottleneck hoặc scale đúng tầng |

Một quy tắc thực tế: **nếu tăng pool mà thời gian chờ pool giảm nhưng throughput không tăng, còn database nóng hơn và tail latency xấu đi, pool đã che bớt hàng đợi chứ chưa giải quyết năng lực xử lý**.

## 7. Sai lầm thường gặp

- **Tạo MongoClient/RedisClient/CqlSession/Driver mới cho từng request:** gây churn socket, thread và tài nguyên; hãy tái sử dụng theo vòng đời ứng dụng.
- **Chia sẻ mọi đối tượng có tên “session”:** dễ sai thread-safety; phân biệt Neo4j Session với Cassandra CqlSession và MongoDB ClientSession.
- **Đặt pool thật lớn để hết timeout:** có thể làm database bão hòa nhanh hơn, nhất là khi có nhiều instance.
- **Cho phép hàng đợi hoặc số future không giới hạn:** lượng việc tồn đọng, bộ nhớ và thời gian phản hồi sẽ tăng cho tới khi hệ thống quá tải.
- **Dùng p95 làm W trong định luật Little:** phép tính không còn biểu diễn số thao tác trung bình trong hệ thống.
- **Thiếu deadline và chờ pool vô hạn:** khi database chậm, request và thread bị giữ lâu, làm lỗi lan sang các thành phần khác.
- **Đóng client dùng chung khi một request hoàn tất:** làm hỏng các request khác; chỉ đóng client khi container/application shutdown.
- **Dùng cấu hình máy đơn cho cluster:** tổng số connection và in-flight tăng theo instance, node, job nền và các service khác.

## 8. Bài thực hành: lựa chọn giới hạn cho một dịch vụ đơn hàng

Một dịch vụ Java chạy **6 instance**, mỗi instance xử lý **100 HTTP requests/giây**. Mỗi HTTP request phát sinh trung bình **2 truy vấn MongoDB**, thực hiện tuần tự. Độ trễ trung bình của một truy vấn là **40 ms**.

**Bước 1 — Tính nhu cầu đồng thời:** mỗi instance gửi khoảng 200 truy vấn MongoDB/giây. Theo Little, số truy vấn trung bình đang thực hiện là **200 × 0,04 = 8**. Số này là mức trung bình lý thuyết ở trạng thái ổn định, chưa bao gồm biến động lưu lượng và hàng đợi.

**Bước 2 — Đề xuất điểm khởi đầu:** thử giới hạn khoảng **16–24 truy vấn in-flight/instance** và pool MongoDB tối đa khoảng **24–32 connection** tới server có liên quan, với acquisition timeout hữu hạn. Đây là cấu hình thử nghiệm, không phải kết luận đã tối ưu. Sáu instance có thể tạo nhu cầu và số kết nối cao hơn một instance gấp sáu lần.

**Bước 3 — Kiểm chứng:** tăng tải lên 1,5–2 lần, theo dõi số connection được checkout, p95/p99, query execution time, CPU và slow queries. Nếu kết quả cho thấy pool chờ cao trong khi database còn dư sức, thử tăng pool từng bước. Nếu database CPU đã cao và độ trễ tăng theo concurrency, giảm mức in-flight và tối ưu truy vấn trước.

**Bước 4 — Thử tình huống xấu:** giả lập một nhóm truy vấn mất 400 ms hoặc một node không sẵn sàng. Kiểm tra giới hạn chờ có phát huy tác dụng, request bị từ chối đúng chính sách, retry không nhân tải vô hạn và các thao tác khác vẫn có tài nguyên để hoàn thành.

### Câu hỏi tự kiểm tra

1. Tại sao một Redis connection có thể phục vụ nhiều command in-flight, trong khi việc tăng connection pool ở MongoDB synchronous driver thường tác động trực tiếp tới số thao tác được checkout connection?
2. Vì sao một **Driver** Neo4j có thể là singleton nhưng **Session** thường được tạo mới theo thao tác?
3. Nếu throughput không tăng nhưng p99 và CPU database cùng tăng sau khi nhân đôi in-flight limit, bạn sẽ kiểm tra hoặc thay đổi điều gì?
4. Trong cụm 10 instance, vì sao cấu hình max pool size 100 không đồng nghĩa toàn cụm chỉ dùng tối đa 100 connection?

**Ghi nhớ để áp dụng:** tái sử dụng client/driver đúng vòng đời, giữ pool trong ngân sách của toàn cụm, chủ động giới hạn số thao tác đang xử lý và điều chỉnh bằng throughput, latency, queue cùng tài nguyên database. Mục tiêu là lưu lượng ổn định dưới điểm bão hòa, không phải số connection hay concurrency lớn nhất.
