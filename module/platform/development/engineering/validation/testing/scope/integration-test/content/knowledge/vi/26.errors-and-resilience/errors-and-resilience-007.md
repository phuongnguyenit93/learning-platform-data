# Xác minh cleanup và không rò rỉ connection sau thất bại

## Mục tiêu học tập

Một API tạo hóa đơn gọi PostgreSQL, đọc dữ liệu, sau đó gọi HTTP đối tác. Khi đối tác trả `503 Service Unavailable`, API trả lỗi như mong đợi. Test kiểm `503` và kết luận đạt. Nhưng sau vài chục lần thử lại, HikariCP báo `Connection is not available, request timed out`: một nhánh lỗi đã giữ connection, stream hoặc transaction quá lâu mà không trả về pool. Một tình huống khác: ứng dụng gọi `ResponseBody` của HTTP client nhưng không đóng stream khi JSON parse thất bại, khiến socket và connection trong pool HTTP bị giữ; thành công bình thường không thể hiện vấn đề này.

Đây là bài **Xác minh cleanup và không rò rỉ connection sau thất bại** thuộc chương **Lỗi và khả năng phục hồi**, module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Phạm vi học là thiết kế integration test xác minh tương tác thực giữa API, service, database, messaging và phụ thuộc bên ngoài, thực hành JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

Sau bài này, bạn có thể:

- Giải thích khác biệt giữa **connection được mượn hợp lệ**, **connection bị giữ quá lâu**, **connection không được trả** và **pool đã bị đóng**.
- Xác định người sở hữu vòng đời của JDBC `Connection`, `Statement`/`ResultSet`, JPA stream, HTTP response body, HTTP client, socket, transaction và thread.
- Dùng `try-with-resources`, `finally`, Spring `@Transactional`/`JdbcTemplate`, lifecycle beans và cleanup guard đúng ranh giới.
- Đo pool bằng HikariCP MXBean/Micrometer và đối chiếu PostgreSQL `pg_stat_activity` **mà không kết luận sai từ một snapshot**.
- Tạo lỗi có kiểm soát ở database, HTTP đối tác, parser, stream, timeout, cancellation và retry.
- Viết integration test Spring Boot + PostgreSQL Testcontainers + WireMock/real HTTP, đo connection được trả sau thất bại và khả năng chạy lại thành công.
- Tránh test xanh giả do rollback TestContext, `MockMvc` cùng thread, thread leak hoặc teardown thiếu cô lập.
- Thiết kế repeated-failure/stress test với ngưỡng, deadline, warm-up và negative control để phát hiện leak có ý nghĩa trong CI.

## 1. Vì sao test response đúng vẫn có thể để lại leak?

Hãy xem luồng:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Spring API
    participant P as JDBC/Hikari pool
    participant D as PostgreSQL
    participant H as HTTP client pool
    participant R as Remote service
    C->>A: POST /api/billing/reconcile
    A->>P: Borrow JDBC connection
    P->>D: SELECT/UPDATE
    D-->>A: Result
    A->>H: Borrow HTTP connection
    H->>R: GET /risk-score
    R-->>A: 503 hoặc response lỗi
    Note over A,H: Nhánh lỗi có thể bỏ quên close body
    Note over A,P: Transaction có thể giữ connection vì blocked retry
    A-->>C: 503
    C->>A: Gọi lại nhiều lần
    Note over P,H: Pool cạn, request mới bắt đầu timeout
~~~

Bất biến tối thiểu của integration test không chỉ là **“API trả status đúng”** mà còn:

1. Khi operation kết thúc, mọi connection/stream thuộc operation được trả, đóng hoặc được bàn giao cho một chủ sở hữu **có vòng đời rõ ràng**.
2. Sau các lần thất bại liên tiếp, số tài nguyên bị giữ không tăng vô hạn.
3. Một request hợp lệ sau lỗi vẫn có thể lấy connection và hoàn tất đúng SLA test.
4. Rollback transaction/cleanup business không bị bỏ dở.
5. Không còn background task của test vẫn giữ connection/ghi dữ liệu sau khi test trả về.
6. Chẩn đoán leak nêu được **resource nào, đường lỗi nào, pool nào**, không quy chụp bất kỳ socket còn mở là leak.

### Một HTTP status không chứng minh cleanup

| Test kiểm gì? | Bằng chứng có được | Điều còn thiếu |
| --- | --- | --- |
| `status().isServiceUnavailable()` | Controller/advice map lỗi thành 503 | JDBC/HTTP connection đã được trả chưa |
| `verify(mock).close()` | Mock ghi nhận invocation | Connection pool thực còn usable không |
| `@Transactional` test rollback | JDBC work của test-managed transaction rollback | HTTP socket/worker thread/transaction khác có được cleanup không |
| `pool.getActiveConnections()==0` tại một thời điểm | Không có connection đang active tại mẫu đo | Leak thoáng qua hoặc pool khác, thread pending, future còn chạy |
| Không có “leak detected” trong log | Không có log ở ngưỡng cấu hình quan sát | Không có leak dưới threshold hoặc trong client khác |
| Test thành công 1 lần | Happy path chạy | Lỗi lặp lại/slow consumers/race sau timeout |

Nên kết hợp **quan sát pool + bất biến business + liveness request kế tiếp + lỗi lặp lại**.

## 2. Phân loại tài nguyên và chủ sở hữu

| Tài nguyên | Owner thường gặp | Cleanup đúng | Sai lầm điển hình |
| --- | --- | --- | --- |
| JDBC `Connection` lấy trực tiếp từ `DataSource` | Code mượn connection | `close()` để trả về pool | Chỉ close ở happy path |
| JDBC `Statement`/`ResultSet` | Method mở chúng | try-with-resources | Return sớm trước close |
| Connection qua Spring `DataSourceUtils` | Transaction manager/owner của Spring | `DataSourceUtils.releaseConnection` trong non-managed flow | Gọi raw `close` không hiểu tx binding |
| `JdbcTemplate` query | Spring framework | Tự dọn JDBC resources theo callback | Giữ tham chiếu `ResultSet` ngoài callback |
| JPA EntityManager trong transaction | Spring/JPA container | Tx/context close theo Spring | Trả lazy stream ra ngoài transaction |
| JPA `Stream<T>` query | Caller xử lý stream | `try (Stream<T> stream = ...)` | Không close khi limit/findFirst/throw |
| HTTP `ResponseBody`/InputStream | Caller nhận streaming response | Close stream/response | Parse lỗi rồi bỏ body |
| Apache/OkHttp pooled HTTP client | Spring bean hoặc test-owned client | Close theo client lifecycle | Tạo client mới cho mỗi request và không close |
| Spring `RestClient`/`WebClient` | Client/config/lifecycle | Consume/release response theo API, đóng connector khi owner đóng | Giữ response body hoặc DataBuffer mãi |
| Reactor Netty event loops | Reactor Netty shared resources/explicit ConnectionProvider | Shutdown theo owner lifecycle | Dispose global provider trong từng test |
| Kafka consumer | Container/consumer group | Spring container stop/close | Assert response xong khi consumer còn xử lý |
| Executor/scheduler | Spring context hoặc test tạo | Shutdown ở đúng owner, drain task | Shutdown Spring-managed shared bean trong @AfterEach |
| File/Object-storage stream | Service/adapter mở stream | Close trong tất cả nhánh | Abort transfer không close remote stream |
| DB/broker Testcontainer | Class/suite fixture | Stop khi context/clients đã ngừng dùng | Stop container khi cache Spring context còn sống |

**Rule:** Người mở/mượn tài nguyên phải xác định rõ **ai trả/đóng**; trả tài nguyên khi đã xong sử dụng **không đồng nghĩa** phá hủy pool hoặc shared client. Với HikariCP, gọi `connection.close()` trên pooled connection thường trả connection về pool; gọi `hikariDataSource.close()` đóng **toàn pool** và không được làm sau mỗi test dùng chung context.

## 3. Rò rỉ thực sự, giữ lâu hợp lệ và pool đã cạn: đừng nhầm

### 3.1. Connection leak

Code mượn một pooled connection hoặc response/stream nhưng không bao giờ trả trong một nhánh kết thúc. Số active/leased có thể tăng theo số lỗi cho đến khi pool bị cạn.

### 3.2. Long-running transaction

Một transaction đang xử lý hợp lệ nhưng chờ lock, network hoặc retry kéo dài. Connection đang active có thể giảm sau deadline. Đây là **pool starvation** hoặc timeout design issue, không nhất thiết do thiếu close. Nó vẫn là điều integration test cần phát hiện.

### 3.3. Pool exhaustion do concurrency

Nếu Hikari max pool size = 4 nhưng 20 requests cùng cần connection, một số đợi là bình thường. Active có thể ở 4, pending tăng, rồi giảm. Không chẩn đoán leak chỉ từ `active == maxPoolSize` tại thời điểm tải cao.

### 3.4. Pool bị đóng ngoài ý muốn

Gọi `dataSource.close()` từ `@AfterEach` trên Spring bean singleton làm test sau báo lỗi mượn connection. Đây là lifecycle misuse, không phải leak. Cần kiểm Spring context ownership.

### 3.5. Socket còn mở nhàn rỗi do keep-alive

HTTP pool giữ **idle keep-alive sockets** để tái sử dụng. Đây là hành vi bình thường. Với HTTP connection pool, metric `leased/active` và `available/idle` khác nhau; đòi `all sockets == 0` sau mỗi request là false positive.

### 3.6. PostgreSQL session idle không đồng nghĩa JDBC connection leak

Hikari chủ động duy trì idle physical connections. PostgreSQL `pg_stat_activity.state = 'idle'` có thể tương ứng với connection đã được trả và đang nằm trong pool. Ngược lại `idle in transaction` là tín hiệu đáng xem xét vì transaction còn mở, nhưng vẫn cần biết job/transaction hợp lệ.

## 4. Sơ đồ ranh giới Spring transaction và connection pool

~~~mermaid
flowchart TD
    A["API request / @Transactional service"] --> B["Spring TransactionManager"]
    B --> C["Hikari DataSource"]
    C --> D["Pooled JDBC connection"]
    D --> E["PostgreSQL session"]
    B --> F{"Service finishes?"}
    F -->|Success| G["Commit + release connection"]
    F -->|Runtime exception| H["Rollback by default + release"]
    F -->|Caught exception inside tx| I["May commit unless marked rollback-only"]
    F -->|Timeout / blocked external call| J["Connection may remain leased"]
    G --> K["Pool idle/reusable"]
    H --> K
    I --> K
    J --> L["Await timeout/recover + verify release"]
~~~

### Điều Spring @Transactional có thể làm

Một method được gọi **qua Spring proxy** có active transaction manager sẽ bind JDBC connection theo transaction context và release/return nó khi transaction hoàn tất, kể cả khi xảy ra exception đi qua transaction interceptor. Spring không tự bù trừ HTTP side effect đã được gửi.

### Điều @Transactional không tự bảo đảm

- Code gọi `DataSource.getConnection()` bằng raw API ngoài cơ chế transaction phù hợp hoặc giữ stream/result set ngoài method có thể tạo leak riêng.
- Nuốt exception ở trong transaction có thể khiến business state commit sai, dù connection cuối cùng vẫn được trả.
- Method tự gọi `this.otherTransactionalMethod()` thường bypass proxy; test giả định có rollback có thể sai.
- Async execution, Kafka listener và `RANDOM_PORT` request ở thread khác không dùng test transaction của JUnit thread.
- Transaction dài chứa remote HTTP call vẫn giữ DB connection/locks lâu; khi HTTP timeout lớn, active cao có thể là design bottleneck.
- `REQUIRES_NEW` dùng connection khác; pool size phải đủ khi nhiều transactions lồng nhau hoặc concurrent requests.

### Thiết kế để giảm giữ connection

Không giữ một transaction database bao quanh những việc không cần ACID:

~~~java
// Anti-pattern: giữ transaction mở qua network call chậm.
@Transactional
public void reconcile(UUID id) {
    Row row = repo.findById(id).orElseThrow();
    var remote = partner.callWithTimeout(row.ref());
    row.apply(remote);
}
~~~

Thiết kế thay thế:

~~~java
// Application service KHÔNG mở DB tx bao trùm HTTP.
public void reconcile(UUID id) {
    ReconcileSnapshot snapshot = reader.loadCommitted(id);
    var remote = partner.callWithTimeout(snapshot.ref());
    writer.applyWithVersionGuard(id, snapshot.version(), remote);
}
~~~

`reader` và `writer` là các Spring beans có transaction ngắn, DTO snapshot và optimistic guard. Không đồng nghĩa luôn phải tách mọi transaction; mục tiêu là **không giữ JDBC connection qua network I/O chậm khi không cần**.

## 5. JDBC thủ công: try-with-resources và đường lỗi

Anti-pattern dễ gây leak:

~~~java
public long countOrders(DataSource source) throws SQLException {
    Connection connection = source.getConnection();
    PreparedStatement statement =
        connection.prepareStatement(
            "SELECT COUNT(*) FROM orders");
    ResultSet rs = statement.executeQuery();

    if (someValidationFails()) {
        throw new IllegalArgumentException("invalid");
    }

    rs.next();
    long count = rs.getLong(1);
    rs.close();
    statement.close();
    connection.close();
    return count;
}
~~~

Khi exception xảy ra ở bất cứ điểm nào trước `close()`, connection có thể không trả về pool.

Phiên bản đúng cho một method **tự sở hữu connection, không tham gia Spring-managed transaction**:

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public long countOrders(DataSource source) throws SQLException {
    try (Connection conn = source.getConnection();
         PreparedStatement stmt = conn.prepareStatement(
             "SELECT COUNT(*) FROM orders");
         ResultSet rs = stmt.executeQuery()) {

        if (someValidationFails()) {
            throw new IllegalArgumentException("invalid");
        }

        if (!rs.next()) {
            throw new SQLException("Unexpected empty result");
        }
        return rs.getLong(1);
    }
}
~~~

**Cảnh báo quan trọng:** Code trên là ví dụ JDBC trực tiếp **ngoài một transaction Spring đang quản lý**. Nếu ứng dụng cần tham gia transaction hiện tại, dùng `JdbcTemplate`, repository hoặc `DataSourceUtils.getConnection/releaseConnection` theo contract Spring. Không trộn raw `getConnection()` với transaction-bound connection mà không hiểu cách Spring quản lý, vì có thể tạo connection thứ hai hoặc phá ranh giới transaction.

### JdbcTemplate giảm nguy cơ leak do boilerplate

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class OrderCountRepository {
    private final JdbcTemplate jdbc;

    OrderCountRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    long countByTenant(String tenantId) {
        Long count = jdbc.queryForObject("""
            SELECT COUNT(*)
            FROM orders
            WHERE tenant_id = ?
            """, Long.class, tenantId);

        return count == null ? 0L : count;
    }
}
~~~

`JdbcTemplate` đảm nhiệm lấy/release connection, statement, result set theo transaction context. Nó không bảo vệ bạn khỏi các tài nguyên bạn cố ý trả ra ngoài callback hoặc giữ một transaction quá lâu trong service.

## 6. JDBC ResultSet/stream chỉ hợp lệ trong phạm vi sở hữu

Một lỗi khác là trả `ResultSet` hoặc lazily accessed resource ra khỏi phạm vi connection:

~~~java
// Sai ý tưởng: trả ResultSet nhưng đóng connection ở finally.
public ResultSet rows() throws SQLException {
    try (Connection c = dataSource.getConnection();
         Statement s = c.createStatement()) {
        return s.executeQuery("SELECT * FROM orders");
    }
}
~~~

Khi caller đọc, ResultSet đã vô hiệu, hoặc người viết “sửa” bằng cách không đóng connection rồi tạo leak.

### Giải pháp: map kết quả bên trong callback

~~~java
List<OrderSummary> findAll() {
    return jdbc.query(
        "SELECT id, total FROM orders",
        (rs, rowNum) -> new OrderSummary(
            rs.getObject("id", java.util.UUID.class),
            rs.getBigDecimal("total")));
}
~~~

Nếu muốn stream lớn, phải thiết kế transaction/pagination/stream lifetime. Ví dụ với Spring Data JPA query trả `Stream<T>`, resource-backed stream cần **được đóng** và thường phải đọc trong transaction còn hoạt động:

~~~java
@Transactional(readOnly = true)
public long countHighValueOrders() {
    try (Stream<OrderProjection> rows =
            orderRepository.streamAll()) {

        return rows.filter(
                order -> order.total()
                    .compareTo(new BigDecimal("1000")) > 0)
            .count();
    }
}
~~~

`streamAll()` và `OrderProjection` là repository/DTO do ứng dụng khai báo. Transaction read-only không tự khiến stream được close ở mọi API; `try(Stream...)` làm trách nhiệm đóng rõ ràng.

### Test đường lỗi khi stream bị lỗi

- Query trả 10.000 rows; mapping callback ném exception ở row thứ 37.
- Caller dùng `findFirst`/`limit` và thoát sớm.
- Client ngắt download khi stream JDBC đang được dùng để xuất file.
- JPA lazy association throw exception.
- Sau đó đo pool trở về mức ổn định và query bình thường vẫn chạy.

**Không** chỉ kiểm exception message rồi cho rằng resource đã release.

## 7. HTTP clients: response body là tài nguyên khác JDBC

Một HTTP call thường dùng TCP/TLS connection pooled và response body streaming. Ngay cả khi status đã đọc được, body chưa tiêu thụ/đóng có thể giữ connection, nhất là khi response lỗi rất lớn hoặc server không gửi đủ bytes.

| Client/API | Vùng dễ sai | Cleanup cần làm |
| --- | --- | --- |
| JDK `HttpClient.send(..., BodyHandlers.ofInputStream())` | Caller nhận InputStream của response | Close body stream dù parse lỗi |
| Apache HttpClient 5 classic | `CloseableHttpResponse` | Close response / consume entity theo API |
| OkHttp | `Response`, `ResponseBody` | `try (Response r = ...)`, close body |
| Spring RestClient `retrieve().body(Type)` | Converter đọc body theo framework | Để framework quản lý, không thoát stream vô trách nhiệm |
| Spring RestClient `exchange(...)` | Custom response extraction | Consume/đóng đúng trong callback theo contract |
| Spring WebClient `retrieve/ exchangeToMono` | Body là reactive stream | Consume/cancel/release response & DataBuffers |
| Reactor Netty low-level | `ByteBuf`/connection | Release pooled buffers và return connection qua reactive lifecycle |
| HTTP download passthrough | Stream chuyển cho servlet response | Close underlying remote body sau transfer |

### JDK HttpClient: close stream ngay cả khi JSON parser throw

~~~java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

final class PartnerHttpReader {
    private final HttpClient client;

    PartnerHttpReader(HttpClient client) {
        this.client = client;
    }

    String fetch(URI uri) throws Exception {
        var request = HttpRequest.newBuilder(uri)
            .GET()
            .build();

        HttpResponse<InputStream> response =
            client.send(
                request,
                HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() >= 400) {
                // Đóng body sau khi đọc phần error cần thiết.
                throw new PartnerUnavailableException(
                    "HTTP " + response.statusCode());
            }

            // Parser được phép throw; try đóng stream.
            return parseResponse(body);
        }
    }
}
~~~

`parseResponse` và `PartnerUnavailableException` là thành phần ứng dụng. Không tải raw response body nhiều MB vào log khi lỗi; giới hạn error body và redaction. Với JDK client dùng body handler khác, trách nhiệm close có thể khác; test theo đúng API đang dùng.

### OkHttp: response close trong tất cả nhánh

~~~java
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

String call(OkHttpClient client, String url)
        throws IOException {

    Request request = new Request.Builder()
        .url(url)
        .build();

    try (Response response = client.newCall(request).execute()) {
        if (!response.isSuccessful()) {
            throw new IOException(
                "Partner HTTP " + response.code());
        }
        if (response.body() == null) {
            throw new IOException("Missing body");
        }
        return response.body().string();
    }
}
~~~

`Response.close()` trả tài nguyên về cho HTTP client pool theo contract OkHttp. **Không close cả `OkHttpClient` dùng chung sau mỗi request**; nếu test tự tạo client riêng thì quản lý dispatcher/connectionPool/lifecycle theo API/version OkHttp tương ứng.

## 8. RestClient, WebClient, cancellation và DataBuffer leak

Với Spring `RestClient` và converter thông thường:

~~~java
record PartnerResult(String status) {}

PartnerResult fetch(RestClient restClient, String id) {
    return restClient.get()
        .uri("/partners/{id}", id)
        .retrieve()
        .body(PartnerResult.class);
}
~~~

Framework thực hiện HTTP response extraction; code gọi không trực tiếp cầm stream. Nhưng custom extractor/streaming callback cần tuân contract đóng/consume đúng. Tránh giữ `ClientHttpResponse.getBody()` ra ngoài callback rồi dùng sau khi response bị framework đóng.

### WebClient dùng higher-level API khi có thể

~~~java
Mono<PartnerResult> fetchReactive(
        WebClient webClient, String id) {

    return webClient.get()
        .uri("/partners/{id}", id)
        .retrieve()
        .bodyToMono(PartnerResult.class)
        .timeout(Duration.ofSeconds(2));
}
~~~

Không dùng `block()` trong event-loop thread. Timeout/cancellation sẽ đi qua reactive operators, nhưng **custom low-level buffer handling** phải release đúng.

### DataBuffer cần chú ý khi xử lý thủ công

~~~java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Flux;

// Chỉ minh họa khi thực sự làm việc với DataBuffer:
// nếu discard một buffer mà chưa được tiêu thụ,
// phải release theo contract của allocator/framework.
Flux<DataBuffer> raw = webClient.get()
    .uri("/large-download")
    .retrieve()
    .bodyToFlux(DataBuffer.class)
    .doOnDiscard(
        DataBuffer.class, DataBufferUtils::release);
~~~

Đây **không** phải công thức thay thế mọi buffer cleanup. Khi stream buffer được chuyển đến file writer hoặc output response, consumer phải dùng API như `DataBufferUtils.write(... )` đúng lifecycle và release buffers theo contract tương ứng. Spring/Reactor Netty có logic release nội bộ cho các API higher-level; **double release** cũng nguy hiểm. Test với leak detection/buffer allocator metrics cho code low-level; không tự gọi `DataBufferUtils.release` cho mọi buffer mà framework đã giải phóng.

### HTTP timeout và connection reuse

Cần kiểm:

- Connection sau timeout được đóng/evict hoặc đủ điều kiện reuse theo client/transport semantics; không cố reuse socket hỏng.
- Pool leased/active giảm về baseline sau khi operation kết thúc.
- Retry hữu hạn, có overall deadline; không mở nhiều HTTP connections song song vô hạn.
- Một request hợp lệ sau nhiều timeout vẫn thành công.
- Nếu streaming response bị cancel, body/response thực sự được release.
- Không gọi network request bên trong DB transaction dài nếu không cần.

## 9. HikariCP metrics: đo điều gì và kết luận ra sao?

Với Spring Boot/HikariCP, `HikariDataSource` cung cấp `HikariPoolMXBean`:

~~~java
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;

HikariPoolMXBean bean = hikari.getHikariPoolMXBean();

int active = bean.getActiveConnections();
int idle = bean.getIdleConnections();
int total = bean.getTotalConnections();
int waiting = bean.getThreadsAwaitingConnection();
~~~

| Metric | Ý nghĩa | Bẫy |
| --- | --- | --- |
| Active | Connections đang được application mượn | Không phải mọi active đều leak |
| Idle | Connections đang ở pool, sẵn sàng mượn | Idle != leaked |
| Total | Kết nối vật lý pool đang quản lý | Hikari có thể điều chỉnh theo minIdle/max |
| Threads awaiting | Số threads đang đợi mượn connection | Có thể do tải hợp lệ |
| Borrow/usage duration | Thời gian connection được mượn | Thời gian dài có thể do lock/query/network |
| Timeout count | Connection acquisition timeout | Có thể do pool size/load, không tự kết luận leak |

**Hikari leakDetectionThreshold** là cảnh báo **connection bị mượn quá ngưỡng**, không phải máy chứng minh memory/resource leak:

~~~yaml
# Chỉ cấu hình để chẩn đoán trong test/debug.
spring:
  datasource:
    hikari:
      maximum-pool-size: 4
      minimum-idle: 1
      connection-timeout: 1500
      leak-detection-threshold: 5000
~~~

Giá trị threshold 5000 ms phải đủ lớn so với thao tác hợp lệ trong test; HikariCP yêu cầu threshold tối thiểu theo version (thường từ 2 giây). Một connection chậm có thể phát warning rồi được trả; **không** xem log warning là bằng chứng leak vĩnh viễn. Và không có warning không chứng minh leak-free nếu time-to-return ngắn hơn threshold hoặc không đi qua pool đó.

### Pool MXBean không nên được poll từ một active test transaction

Nếu test method `@Transactional` đang giữ connection để assert DB row, `active` có thể lớn hơn baseline dù application đã dọn hoàn toàn. Muốn đo pool sau request/worker, dùng test **không có outer transaction**, seed fixture qua transaction đã commit, đợi operation kết thúc, rồi đo.

## 10. Baseline: đo trước/sau như thế nào để không flaky?

Một naive assertion:

~~~java
assertThat(hikari.getHikariPoolMXBean()
    .getActiveConnections()).isZero();
~~~

Có thể fail nếu Actuator health check, Flyway, scheduler, listener hoặc test khác đang thực sự dùng pool. Cần kiểm soát concurrency và đo baseline.

**Quy trình đề xuất:**

1. Chạy test class trên DB/pool và Spring context cô lập (hoặc disable job scheduler, parallel tests).
2. Warm up pool bằng query/HTTP requests để tránh init connections trong lúc đo.
3. Chờ hoạt động cũ yên ổn; snapshot active/idle/total/waiting và thread/HTTP leased metrics.
4. Trigger một **thất bại được biết chắc đã đi qua acquisition path**.
5. Chờ request/async task kết thúc và pool ổn định theo bounded deadline.
6. So sánh active trở về mức baseline hợp lý, waiting = 0; cần quan sát không còn connection borrowed cho fixture.
7. Lặp lại N lần; xác minh không có xu hướng tăng, và một request thành công sau đó hoạt động.
8. Khi thất bại, ghi snapshots, pool name, job/request ID, thread states, DB sessions, lỗi client nhưng không log secrets.

### Tránh đòi total connections về 0

Hikari giữ idle connections đến `minimumIdle`/lifecycle, nên `total > 0` sau test là bình thường. Một pool khỏe thường có `idle > 0` và `active = 0` khi không có work. `getThreadsAwaitingConnection()==0` khi request đã kết thúc là bằng chứng bổ trợ.

### Với nhiều pools

Ứng dụng có thể có writer/reader DataSource, Flyway-only pool, JDBC và R2DBC connection factory, HTTP pools riêng. Đo đúng pool đi qua đoạn code bị inject lỗi; không khẳng định leak-free của toàn ứng dụng khi chỉ đo writer Hikari pool.

## 11. PostgreSQL pg_stat_activity: bằng chứng đối chiếu, không tuyệt đối

Query gợi ý, chạy bằng observer connection **tách biệt**:

~~~sql
SELECT application_name,
       state,
       wait_event_type,
       COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
  AND backend_type = 'client backend'
GROUP BY application_name, state, wait_event_type
ORDER BY application_name, state, wait_event_type;
~~~

Cần set `ApplicationName` hoặc tên client trong JDBC URL/properties để lọc theo ứng dụng test. Quyền đọc thống kê của user có thể giới hạn; số sessions có thể tính cả **observer** đang chạy query, pool idle và background maintenance. Không sử dụng con số “tất cả active == 0” nếu chính observer đang tạo active backend.

### State đáng quan tâm

- `active`: backend đang thực thi query; không nhất thiết connection leak.
- `idle`: client connection mở nhưng không có transaction hoạt động; thường tương ứng Hikari idle.
- `idle in transaction`: transaction còn mở nhưng không chạy query, có thể giữ lock và vacuum; cần điều tra.
- `idle in transaction (aborted)`: transaction lỗi chưa được rollback/đóng, thường đáng báo động.
- `wait_event_type = 'Lock'`: query chờ lock; có thể giải thích pool active lâu.
- `application_name`: hữu ích để phân biệt connection từ app với test observer/other services.

**Một JDBC connection leak và một PostgreSQL session count không phải quan hệ 1-1 tuyệt đối** khi có PgBouncer/connection proxy, pool resize hoặc disconnect. Kết hợp Hikari MXBean, request tracing và server view.

## 12. Failure modes cần bao phủ trước khi viết test

| Lỗi có chủ đích | Nguồn phát | Resource có nguy cơ bị giữ |
| --- | --- | --- |
| JDBC query lỗi SQL grammar/constraint | PostgreSQL | Transaction/connection sau exception |
| JDBC mapper throw ở giữa result set | Application callback | ResultSet/Statement/connection |
| PostgreSQL lock wait/statement timeout | PostgreSQL | Borrowed connection/transaction |
| PostgreSQL connection drop giữa request | Network/container | Stale physical connection, retry |
| Partner trả `503` | HTTP server | HTTP response body/pooled socket |
| Partner trả JSON invalid | Parser | HTTP stream/body không được close |
| Partner gửi response rất chậm | HTTP delay | HTTP connection + DB tx nếu giữ chung |
| Partner disconnect giữa stream | Transport | HTTP connection/buffer cleanup |
| User hủy HTTP request | Servlet/reactive cancellation | Stream/executor/DB connection |
| Timeout HTTP khi retry | HTTP client/retry | Nhiều connections vượt budget |
| Thread bị interrupt | Executor | JDBC transaction/HTTP call chưa kết thúc |
| Kafka consumer throw | Messaging | Consumer thread/transaction/resource |
| Object store download fail | S3/MinIO stream | Remote response body |
| File parser throw | I/O/parsing | InputStream/temporary file |
| DB commit fail sau remote call | Cross-resource | Remote side effect + local cleanup |
| Test teardown ngắt context giữa task | Spring lifecycle | Connection còn borrowed/queued task |

Mỗi lỗi cần một **injection point có chứng cứ** rằng nó thật sự đã xảy ra. Ví dụ, WireMock stub 503 không đủ nếu request bị circuit breaker short-circuit trước khi tới server; cần verify request đã được nhận, hoặc đo branch fallback tương ứng.
## 13. Chuẩn bị Spring Boot integration test với PostgreSQL và WireMock

Ví dụ dùng Java 17+, Spring Boot 3.1+, JUnit 5, PostgreSQL Testcontainers, WireMock 3 và Awaitility. App minh họa có:

- `POST /api/partner-checks/{accountId}`: đọc account từ PostgreSQL rồi gọi HTTP đối tác.
- `app.partner.base-url`: endpoint đối tác; integration test thay bằng WireMock dynamic port.
- `JdbcTemplate`/JPA repository đi qua HikariCP.
- `@RestControllerAdvice` map lỗi remote thành `503`, lỗi database thành lỗi API theo contract.
- Scheduler/background consumers được tắt hoặc cô lập để không làm nhiễu baseline pool.

**Cấu hình là khung để tích hợp vào ứng dụng thực**, không khẳng định các endpoint/beans này có sẵn trong dự án. Mọi ví dụ đều ghi rõ helpers cần triển khai.

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;

import com.github.tomakehurst.wiremock.WireMockServer;
import com.zaxxer.hikari.HikariDataSource;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
@TestPropertySource(properties = {
    "spring.datasource.hikari.maximum-pool-size=3",
    "spring.datasource.hikari.minimum-idle=1",
    "spring.datasource.hikari.connection-timeout=1200",
    "spring.datasource.hikari.leak-detection-threshold=5000",
    "app.jobs.scheduler.enabled=false"
})
class ConnectionCleanupIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    static final WireMockServer partner =
        new WireMockServer(options().dynamicPort());

    static {
        partner.start();
    }

    @DynamicPropertySource
    static void partnerEndpoint(
            DynamicPropertyRegistry registry) {
        registry.add("app.partner.base-url",
            partner::baseUrl);
    }

    @LocalServerPort int port;
    @Autowired JdbcTemplate jdbc;
    @Autowired HikariDataSource hikari;

    @BeforeEach
    void resetPartner() {
        partner.resetAll();
    }

    // Tests và các helper ở các mục tiếp theo.
}
~~~

### Vòng đời WireMock và Spring context

Nếu WireMock static server được dừng ở `@AfterAll` nhưng Spring ApplicationContext vẫn cache client trỏ đến base URL cũ để tái sử dụng ở class khác, test sau có thể lỗi. Trong codebase thật, nên dùng một trong các chiến lược:

1. WireMock Spring integration có lifecycle gắn với test context và reset theo method.
2. Test class có context riêng, đóng context và WireMock theo **owner đúng thứ tự** sau khi tất cả requests/workers yên ổn.
3. Một test-owned WireMockServer per-class không bị dừng khi còn bean/context nào sử dụng endpoint đó.

Không `resetAll()` trên WireMock dùng chung nếu các test cùng chạy song song. Không dừng server giữa một HTTP response đang stream mà không cố tình test disconnect.

### Tại sao dùng RANDOM_PORT?

`RANDOM_PORT` mở HTTP server thật trên port động: request được xử lý ở server thread, có transaction riêng. Nếu chỉ dùng `MockMvc` trong test thread đang `@Transactional`, code có thể tham gia test-managed transaction và tạo false positive cho cleanup/commit. `MockMvc` vẫn hữu ích khi muốn test nhanh servlet/controller nhưng phải hiểu ranh giới thread/transaction.

### Test dependencies

Cần có Spring Boot Starter Test, Spring JDBC/JPA + Hikari, PostgreSQL driver, Testcontainers JUnit 5/PostgreSQL, WireMock, AssertJ, Awaitility và Docker/container runtime. Với `@ServiceConnection`, yêu cầu Spring Boot 3.1+; trong version mới hơn, cấu hình properties/image/SDK theo dependency thực. Mọi migration phải chạy trên PostgreSQL test; không thay bằng H2 nếu muốn kiểm locks/transactions/pool behavior giống deployment.

## 14. Thiết kế endpoint fail path để kết quả đo có ý nghĩa

Service dùng một transaction **ngắn** đọc dữ liệu, rồi gọi HTTP ngoài transaction:

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

record AccountSnapshot(UUID id, String partnerRef) {}
record PartnerCheckResult(String status) {}

@Repository
class AccountSnapshotRepository {
    private final JdbcTemplate jdbc;

    AccountSnapshotRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    AccountSnapshot load(UUID id) {
        return jdbc.queryForObject("""
            SELECT id, partner_ref
            FROM accounts
            WHERE id = ?
            """,
            (rs, row) -> new AccountSnapshot(
                rs.getObject("id", UUID.class),
                rs.getString("partner_ref")),
            id);
    }
}

@Service
class PartnerCheckService {
    private final AccountSnapshotRepository accounts;
    private final RestClient restClient;

    PartnerCheckService(
            AccountSnapshotRepository accounts,
            RestClient restClient) {
        this.accounts = accounts;
        this.restClient = restClient;
    }

    PartnerCheckResult check(UUID id) {
        AccountSnapshot account = accounts.load(id);

        // Không giữ transaction JDBC qua HTTP chậm.
        return restClient.get()
            .uri("/v1/partner-checks/{ref}",
                account.partnerRef())
            .retrieve()
            .body(PartnerCheckResult.class);
    }
}
~~~

Bean `RestClient` cần cấu hình `baseUrl` từ `app.partner.base-url` và finite connect/read timeout. Repository code giả định migration có bảng `accounts(id UUID, partner_ref TEXT)`; nếu không có, tạo schema/fixture tương ứng trong module thực.

**Cẩn thận:** Method `load` không annotated `@Transactional` nhưng `JdbcTemplate` vẫn mượn và trả connection cho một query theo datasource/transaction context. Với GET snapshot gồm nhiều queries cần nhất quán, tạo transaction đọc ngắn trên bean riêng; không đưa JPA entity lazy ra ngoài transaction.

Controller/advice ví dụ:

~~~java
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestClientException;

@RestController
@RequestMapping("/api/partner-checks")
class PartnerCheckController {
    private final PartnerCheckService service;

    PartnerCheckController(PartnerCheckService service) {
        this.service = service;
    }

    @PostMapping("/{accountId}")
    PartnerCheckResult check(
            @PathVariable UUID accountId) {
        return service.check(accountId);
    }
}

@RestControllerAdvice
class PartnerErrorHandler {
    @ExceptionHandler(RestClientException.class)
    @ResponseStatus(HttpStatus.SERVICE_UNAVAILABLE)
    ErrorResponse upstream(RestClientException ex) {
        return new ErrorResponse(
            "PARTNER_TEMPORARILY_UNAVAILABLE");
    }
}

record ErrorResponse(String code) {}
~~~

Đây là **contract minh họa**; production cần map lỗi 4xx nghiệp vụ khác lỗi 5xx/timeout, tránh trả mọi lỗi như nhau, đồng thời không lộ raw upstream body/credentials. Nếu service có circuit breaker, xác minh call thật được đưa tới WireMock trong ca cần đo network resource.

## 15. Helper đo pool trở về mức ổn định

Tạo helper chỉ dùng trong một integration class với Hikari pool được cô lập, không có background activity không kiểm soát:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.zaxxer.hikari.HikariDataSource;
import java.time.Duration;

static void awaitPoolSettled(
        HikariDataSource hikari,
        int baselineActive) {

    await().atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            var p = hikari.getHikariPoolMXBean();
            assertThat(p.getActiveConnections())
                .isEqualTo(baselineActive);
            assertThat(p.getThreadsAwaitingConnection())
                .isZero();
        });
}
~~~

**Điều kiện:** baseline phải được đo **sau warm-up và khi không có request/job đang chạy**. Nếu có health check/metric scraper tự mượn connection, so sánh strict equality có thể flaky; trong context đó, dùng test-owned pool/namespace hoặc đo eventual quiescent windows với application-level borrow tracking, thay vì nới ngưỡng tùy tiện cho test luôn pass.

### Snapshot để chẩn đoán

~~~java
record PoolSnapshot(
    int active, int idle, int total, int pending
) {}

static PoolSnapshot snapshot(HikariDataSource hikari) {
    var p = hikari.getHikariPoolMXBean();
    return new PoolSnapshot(
        p.getActiveConnections(),
        p.getIdleConnections(),
        p.getTotalConnections(),
        p.getThreadsAwaitingConnection());
}
~~~

Lưu snapshot trước và sau test trong assertion diagnostic. `total` hoặc `idle` có thể thay đổi sau load/handover mà không phải leak; signal cốt lõi là borrowed connections trở lại bình thường và pending requests không bị mắc.

### Warm-up trước baseline

~~~java
jdbc.queryForObject("SELECT 1", Integer.class);

await().atMost(Duration.ofSeconds(5))
    .untilAsserted(() -> assertThat(
        hikari.getHikariPoolMXBean().getActiveConnections())
        .isZero());

PoolSnapshot before = snapshot(hikari);
~~~

Nếu test cũng dùng REST server/partner, có thể warm up endpoint trước, rồi đợi các background traces/requests yên ổn. Không đưa chính test method vào `@Transactional` vì sẽ giữ JDBC connection xuyên các assertions.

## 16. Test 1 — SQL exception không giữ JDBC connection

Test lỗi JDBC thực trên PostgreSQL:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.springframework.dao.DataAccessException;

@Test
void sqlFailureReleasesConnectionAndNextQueryWorks() {
    jdbc.queryForObject("SELECT 1", Integer.class);
    int baseline = snapshot(hikari).active();

    // PostgreSQL division-by-zero.
    assertThatThrownBy(() ->
        jdbc.queryForObject("SELECT 1 / 0", Integer.class))
        .isInstanceOf(DataAccessException.class);

    awaitPoolSettled(hikari, baseline);

    // Chứng minh pool/connection còn usable sau lỗi.
    Integer ok = jdbc.queryForObject(
        "SELECT 42", Integer.class);

    assertThat(ok).isEqualTo(42);
    awaitPoolSettled(hikari, baseline);
}
~~~

Bài test này đi qua `JdbcTemplate`, HikariCP và PostgreSQL thật; kiểm được exception translation/resource release của Spring stack. Nó **không** chứng minh một manual JDBC implementation khác không leak — cần test path đó riêng.

### Negative control: chứng minh phép đo đủ nhạy

Trong một pool test **không có background activity**, cố tình mượn connection trong try-with-resources, quan sát active tăng rồi đóng:

~~~java
@Test
void poolProbeObservesBorrowAndRelease() throws Exception {
    jdbc.queryForObject("SELECT 1", Integer.class);
    int baseline = snapshot(hikari).active();

    try (var borrowed = hikari.getConnection()) {
        assertThat(snapshot(hikari).active())
            .isGreaterThan(baseline);
        assertThat(borrowed.isClosed()).isFalse();
    }

    awaitPoolSettled(hikari, baseline);
}
~~~

Nếu positive test cứ pass dù một connection đang bị giữ, negative control sẽ giúp thấy phép đo hoặc pool bị chọn sai. **Không cố ý leak thật** bằng cách giữ connection ngoài try/finally trên shared pool; nếu muốn kiểm detection mechanism sâu hơn, dùng pool/container cô lập rồi đóng trong teardown.

### Vì sao pool active baseline có thể là 0?

Khi `JdbcTemplate` query kết thúc ngoài active transaction, Spring release connection, nên active của pool cô lập thường về 0. Không lấy giá trị 0 làm hằng số đúng với mọi context; đo theo baseline và kiểm environment.

## 17. Test 2 — Mỗi lỗi 503 đều trả lại connection

Dùng WireMock tạo upstream `503` và test HTTP request thật qua RANDOM_PORT:

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.assertj.core.api.Assertions.*;
import static org.awaitility.Awaitility.await;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.UUID;

@Test
void upstream503DoesNotExhaustJdbcPool() throws Exception {
    UUID id = seedAccountCommitted("tenant-a", "ref-9");

    partner.stubFor(get(urlEqualTo(
        "/v1/partner-checks/ref-9"))
        .willReturn(aResponse()
            .withStatus(503)
            .withHeader("Content-Type", "application/json")
            .withBody("{\"error\":\"TEMPORARY\"}")));

    int baseline = snapshot(hikari).active();

    try (HttpClientAdapter client = new HttpClientAdapter()) {
        for (int n = 0; n < 15; n++) {
            int httpStatus = client.postStatus(URI.create(
                "http://localhost:" + port
                + "/api/partner-checks/" + id));

            assertThat(httpStatus).isEqualTo(503);
            awaitPoolSettled(hikari, baseline);
        }
    }

    partner.verify(15, getRequestedFor(
        urlEqualTo("/v1/partner-checks/ref-9")));

    jdbc.queryForObject("SELECT 1", Integer.class);
    awaitPoolSettled(hikari, baseline);
}
~~~

**Trong ví dụ:** `seedAccountCommitted` và `HttpClientAdapter` là helpers của test harness, không phải Spring classes. `HttpClientAdapter.postStatus` phải thực sự gửi HTTP POST tới RANDOM_PORT, tiêu thụ/đóng response body, có timeout và `close()` chỉ khi client là test-owned; một cách đơn giản là dùng JDK HttpClient với `BodyHandlers.discarding()`, phù hợp vì chỉ quan sát status. Nếu version Java/HTTP client không có `close()` API, adapter helper sở hữu tài nguyên có thể quản lý theo client/version cụ thể.

### Không chỉ assert số request vào WireMock

- Verify 15 requests bảo đảm circuit breaker không short-circuit ngoài ý muốn trong case này.
- Đo JDBC pool chỉ kiểm connection database; muốn khẳng định HTTP connection không leak phải thêm **HTTP client leased metrics** hoặc một test với pool HTTP nhỏ để xác minh liveness/draint.
- Nếu API chứa retry, WireMock count có thể > 15; phải kiểm retry contract thật và đặt expected count theo policy, không ép đúng 15 nếu app được phép retry mỗi request.
- Với remote status 503, kiểm exception mapping response code và mọi business transaction/row không bị commit sai.

### Biến thể lỗi JSON

Stub trả `200 OK` nhưng body không parse được thành `PartnerCheckResult`, ví dụ `{"status": ` (truncated). Client converter có thể throw; assert API error chuẩn hóa, JDBC active về baseline và request hợp lệ sau đó vẫn chạy. Parse error là một **đường cleanup quan trọng**, không giống remote 503 thuần.

## 18. Test 3 — Response parser throw, HTTP pool vẫn release

Hikari metric **không đo HTTP pool**. Với Apache HttpClient 5 classic, có thể tạo một client test-only dùng `PoolingHttpClientConnectionManager` max size nhỏ và kiểm leased connections:

~~~java
import static org.assertj.core.api.Assertions.*;

import java.io.IOException;

import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;

@Test
void handlerExceptionStillReleasesHttpConnections()
        throws Exception {

    var manager =
        PoolingHttpClientConnectionManagerBuilder.create()
            .setMaxConnTotal(2)
            .setMaxConnPerRoute(2)
            .build();

    try (var client = HttpClients.custom()
            .setConnectionManager(manager)
            .build()) {

        partner.stubFor(get(urlEqualTo("/malformed"))
            .willReturn(ok("not-valid-json")));

        for (int n = 0; n < 12; n++) {
            HttpGet get =
                new HttpGet(partner.baseUrl() + "/malformed");

            assertThatThrownBy(() ->
                client.execute(get, response -> {
                    // Thất bại trong callback xử lý response.
                    throw new IOException("Injected parse failure");
                }))
                .isInstanceOf(IOException.class);
        }

        await().atMost(Duration.ofSeconds(5))
            .untilAsserted(() ->
                assertThat(
                    manager.getTotalStats().getLeased())
                    .isZero());
    }
}
~~~

**Bản chất test:** Apache response-handler execution pattern có trách nhiệm kết thúc response theo API, kể cả khi handler throw. Điều này là **kiểm của HTTP client code path đang dùng trong test**, không phải bằng chứng rằng một `RestClient`/`WebClient` khác của ứng dụng cũng dùng cùng connection manager. Muốn test ứng dụng thật, inject chính pooled client/manager vào HTTP adapter, gây lỗi parse trên request từ service và đo `manager.getTotalStats()` sau đó.

### Cấu hình max=2 làm leak nhanh lộ ra

Nếu mỗi failure giữ lại một leased connection, đến attempt thứ ba sẽ chờ/timeout; test không cần chạy hàng ngàn requests mới phát hiện. Nhưng **không được** giảm pool size nhỏ mà bỏ tính đến một vài requests hợp lệ chạy đồng thời; tắt test parallel hoặc dùng client riêng cho test.

## 19. Test 4 — Chặn response giữa chừng và cancel/timeout

Một response chưa hoàn tất tạo ra ranh giới khác 503: client có thể nhận HTTP headers, bắt đầu đọc bytes rồi server dừng gửi hoặc đóng kết nối.

### Thiết kế fault

1. WireMock hoặc một HTTP test server hỗ trợ chunked/streaming và fault sau N bytes.
2. Application mở response và bắt đầu đọc/parse.
3. Server đóng socket hoặc dừng truyền đủ lâu để vượt read timeout.
4. Application thoát branch lỗi và release response stream/socket theo client semantics.
5. Một HTTP request khác chạy thành công trên cùng client/pool.
6. HTTP leased connections cuối cùng về baseline; không có thread đứng chờ vô hạn.

Với WireMock, một cấu hình có thể mô phỏng connection reset theo fault API, tùy version:

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

partner.stubFor(get(urlEqualTo("/unstable-stream"))
    .willReturn(aResponse()
        .withFault(
            com.github.tomakehurst.wiremock.http.Fault.CONNECTION_RESET_BY_PEER)));
~~~

WireMock reset connection giúp kiểm transport error, nhưng **không luôn** mô phỏng “đã gửi 3 chunk rồi reset”; nếu muốn giữa-body failure thực, dùng streaming fake server hoặc Toxiproxy có khả năng kiểm chính xác điểm cắt.

### Test timeout cần deadline hữu hạn

- Connect timeout, response/read timeout và overall business deadline khác nhau.
- Một server nhận request nhưng không trả body có thể giữ connection đến timeout; test phải đợi operation **và worker/future** kết thúc.
- `Future.cancel(true)`/reactive cancellation không bảo đảm external provider ngừng; không dùng cancellation một mình làm bằng chứng socket/resource đã release.
- Client pool có thể loại socket hỏng thay vì reuse; verify bằng liveness và metrics, không yêu cầu tái dùng cùng TCP connection ID.
- Khi service gọi database rồi HTTP **trong cùng transaction**, đo active JDBC trong thời gian HTTP delay có thể phơi bày long-held connection design bug ngay cả khi cuối cùng release.

## 20. Test 5 — JDBC transaction rollback sau lỗi runtime

Ví dụ một method transactional:

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class FailingInvoiceWriter {
    private final JdbcTemplate jdbc;

    FailingInvoiceWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void insertThenThrow(UUID id) {
        jdbc.update("""
            INSERT INTO invoices(id, state)
            VALUES (?, 'PENDING')
            """, id);

        throw new IllegalStateException(
            "Injected business failure");
    }
}
~~~

Integration test:

~~~java
@Test
void transactionalFailureRollsBackAndReleasesPool() {
    UUID id = UUID.randomUUID();
    int baseline = snapshot(hikari).active();

    assertThatThrownBy(() ->
        failingInvoiceWriter.insertThenThrow(id))
        .isInstanceOf(IllegalStateException.class);

    Integer count = jdbc.queryForObject("""
        SELECT COUNT(*) FROM invoices WHERE id = ?
        """, Integer.class, id);

    assertThat(count).isZero();
    awaitPoolSettled(hikari, baseline);
}
~~~

**Điều kiện bắt buộc:** Test phải gọi `FailingInvoiceWriter` qua Spring-managed proxy, có PostgreSQL migration cho bảng invoices và không dùng outer transaction test che hành vi service. Vì exception runtime thoát interceptor, Spring `@Transactional` mặc định rollback. Nếu service bắt và nuốt exception hoặc dùng checked exception không được cấu hình rollback, kết quả có thể khác; test theo contract thật.

### Transaction rollback != external cleanup

Nếu method cũng gọi HTTP hoặc ghi object store trước khi throw, JDBC rollback **không** hoàn tác side effect ngoài database. Bài đang kiểm connection cleanup, nhưng integration test vẫn cần phát hiện orphan/partial success và có phương án bù trừ/outbox.

## 21. Test 6 — Data mapper throw khi đọc nửa chừng

Mẫu `JdbcTemplate.query`:

~~~java
@Test
void mapperFailureDoesNotLeakConnection() {
    int baseline = snapshot(hikari).active();

    assertThatThrownBy(() ->
        jdbc.query("""
            SELECT generate_series(1, 100) AS n
            """,
            (rs, rowNum) -> {
                int number = rs.getInt("n");
                if (number == 37) {
                    throw new IllegalArgumentException(
                        "Injected mapping error");
                }
                return number;
            }))
        .isInstanceOf(IllegalArgumentException.class);

    awaitPoolSettled(hikari, baseline);
    assertThat(jdbc.queryForObject(
        "SELECT 1", Integer.class)).isEqualTo(1);
}
~~~

Mục tiêu: tạo lỗi **sau khi ResultSet thật sự đã có nhiều rows**, không chỉ fail trước acquisition. Spring `JdbcTemplate` phải dọn statement/result set/connection khi callback ném lỗi. Test với raw JDBC path ứng dụng mở bằng tay nếu muốn kiểm thủ công.

### JPA stream variant

Nếu repository trả stream, throw trong mapping giữa stream nhưng dùng `try-with-resources`, connection phải được release khi transaction kết thúc. Cần test riêng cho `Stream<T>`, `findFirst`/`limit`, những stream không tiêu thụ hết và premature exceptions. `@Transactional(readOnly=true)` không thay thế `Stream.close()`.

## 22. Test 7 — Pool exhaustion có chủ đích không phải leak

Để không kết luận sai, test cần phân biệt **giữ connection hợp lệ** và **rò rỉ**. Tạo pool test-owned max=2, giữ hai connections trong hai tasks bằng barrier, task thứ ba chờ rồi timeout theo configured acquisition timeout.

~~~java
try (var c1 = hikari.getConnection();
     var c2 = hikari.getConnection()) {

    assertThat(snapshot(hikari).active())
        .isGreaterThanOrEqualTo(2);

    // Một attempt khác có thể timeout do pool cạn;
    // đây là hành vi kỳ vọng trong lúc hai connection
    // còn được chủ sở hữu giữ có kiểm soát.
}

awaitPoolSettled(hikari, baseline);
~~~

**Ví dụ cần chỉnh nếu maximumPoolSize=3** theo test skeleton mục 13; với test pool max=2 phải cấu hình context riêng và không có background borrowers. Cố tình giữ pooled connection trong try-with-resources rồi trả lại sau test giúp chứng minh probe liveness, **không phải** rò rỉ lâu dài.

### Pool exhausted vì lock wait

Một transaction giữ row lock, transaction khác chờ; active tăng khi chúng chờ. Dùng PostgreSQL Testcontainers thật, hai connections/transactions riêng, `CountDownLatch` để điều khiển lock, rồi release trong `finally`. Kiểm sau khi release, cả transactions kết thúc và pool về baseline. Không dùng `Thread.sleep` cố định để “đợi lock”.

## 23. Test 8 — Connection reset và transaction bị lỗi giữa chừng

Một failure injection nâng cao: mạng đến PostgreSQL bị gián đoạn khi transaction đang chạy. Có thể dùng Toxiproxy Testcontainers, proxy TCP hoặc network fault được cô lập, thay vì dừng một PostgreSQL container đang phục vụ cả test suite.

### Quy trình có kiểm soát

1. Khởi chạy PostgreSQL Testcontainers và proxy trước DataSource.
2. Kiểm PostgreSQL/Hikari đã sẵn sàng, chụp baseline.
3. Bắt đầu service operation cần query hoặc commit.
4. Qua test barrier xác nhận query đã bắt đầu, inject reset/blackhole TCP.
5. Kiểm operation kết thúc bằng exception/timeout theo hợp đồng và không giữ connection borrowed vô hạn.
6. Restore network, đợi Hikari loại connection hỏng và tạo replacement nếu cần.
7. Một query mới thành công; DB transaction không giữ state nửa chừng ngoài contract.
8. Đóng proxy/container ở lifecycle đúng và báo diagnostics nếu pool không hồi phục.

**Không** tuyên bố `Hikari active==0` ngay thời điểm TCP bị reset; driver có thể cần timeout để nhận biết disconnect. Test phải có finite network timeout/query timeout và overall deadline. Nếu transaction commit outcome có thể không xác định (client mất response sau commit), cần **reconcile business state bằng unique operation ID**, không retry mù tạo duplicate.

### Test statement_timeout thay cho network fault ở nhóm nhanh

PostgreSQL có thể từ chối query lâu do `statement_timeout`. Ví dụ trong một transaction test-owned:

~~~sql
SET LOCAL statement_timeout = '150ms';
SELECT pg_sleep(1);
~~~

`SET LOCAL` chỉ tồn tại trong transaction hiện tại; phải sử dụng **cùng connection/transaction**. Nếu query bị cancel, PostgreSQL transaction vào trạng thái failed cho tới `ROLLBACK`. Spring transaction manager/owner phải rollback và release connection; test query sau đó vẫn chạy. Dùng connection riêng không trả cho pool trong lúc transaction aborted sẽ gây false positive/contamination.

### Giới hạn: không dùng Testcontainers để ngầm chứng minh production failover

Container PostgreSQL + proxy test chứng minh adapter/driver/pool phục hồi dưới fault đã tạo. Nó không thể mô phỏng đầy đủ primary failover, PgBouncer, DNS flip, TLS termination, transaction routing và connection-drain policy của production. Chọn thêm staging tests nếu hệ thống yêu cầu HA behavior.
## 24. Retry, circuit breaker và bulkhead có thể làm connection leak trông khác đi

Các pattern resilience hữu ích khi downstream bị lỗi nhưng cũng tạo thêm các đường mượn/giữ resource cần kiểm.

### Retry

Một request HTTP có thể được thử tối đa ba lần, nhưng mỗi attempt phải có timeout và **đóng response body** trước attempt tiếp theo. Nếu body lỗi bị bỏ lại, retry có thể chiếm ba connections chỉ cho một yêu cầu nghiệp vụ.

~~~mermaid
sequenceDiagram
    participant C as API Client
    participant S as Service + Retry
    participant P as HTTP Connection Pool
    participant R as Remote Partner
    C->>S: Reconcile request
    loop Tối đa 3 attempts
        S->>P: Lease connection
        P->>R: HTTP request
        R-->>S: 503 / timeout
        S->>P: Release/discard response + connection
        Note over S: Backoff không giữ JDBC transaction
    end
    S-->>C: 503 sau budget
~~~

Test nên ghi nhận:

- Số attempts thực đã tới partner (WireMock request journal/metrics).
- Số leased HTTP connections sau khi toàn bộ retry kết thúc.
- Hikari active trở về baseline nếu trước HTTP có đọc PostgreSQL.
- Có overall deadline cho toàn bộ attempt + backoff, không chỉ từng read timeout.
- Request sau chuỗi lỗi có thể thành công; circuit breaker reset/open policy đúng.
- Retry chỉ dùng với operation idempotent hoặc có stable idempotency key; timeout của một POST có side effect có thể là outcome unknown.

### Circuit breaker

Khi circuit mở, request mới có thể bị từ chối **trước khi mượn HTTP connection**. Một test “partner trả 503” không thật sự kiểm HTTP cleanup nếu circuit đã open vì test trước. Hãy reset breaker ở đúng test-owned lifecycle hoặc dùng circuit instance riêng, sau đó xác nhận WireMock nhận request trong case cần đo network fault.

### Bulkhead

Semaphore/thread-pool bulkhead hạn chế concurrency. Một request bị từ chối vì bulkhead đầy không đồng nghĩa database hoặc HTTP pool bị rò rỉ. Test tách:

- Rejection **trước** acquisition → không có resource mới được mượn.
- Timeout khi đã mượn resource → resource phải được trả.
- Queue đang chờ có thể tăng nhưng eventually drain theo deadline.
- Cancelled/expired task không còn tiếp tục dùng fixture sau khi test kết thúc.

### Timeout đặt ở đâu?

| Timeout | Bảo vệ | Không thay thế |
| --- | --- | --- |
| Hikari connection acquisition | Thời gian chờ mượn JDBC connection | Query/transaction timeout |
| JDBC query/statement timeout | Thời gian query chạy | HTTP read timeout |
| JDBC network/socket timeout | Mạng đến DB không đáp ứng | Business deadline |
| HTTP connect timeout | TCP/TLS establishment | HTTP response read timeout |
| HTTP response/read timeout | Chờ response/body bytes | Overall retry budget |
| Resilience operation timeout | Thời hạn của một operation | Việc tự động đóng custom InputStream |
| End-to-end request deadline | Tổng thời gian người dùng chờ | Job compensation/reconciliation sau timeout |

Không chỉ tăng Hikari pool size để test hết timeout: điều đó có thể **che** một leak. Trước tiên phân tích pending/active, query locks và số resources không được close.

## 25. Async, @Scheduled, Kafka và worker threads: sau API lỗi vẫn có thể còn việc

Một API có thể trả `503` nhưng đã gửi message hoặc lập lịch retry trước đó. Khi test kiểm pool, cần phân biệt operation foreground và background:

~~~mermaid
flowchart TD
    A["API returns 503"] --> B{"Có task/consumer đã được submit?"}
    B -->|Có| C["Chặn submission mới cho fixture"]
    C --> D["Đợi/cancel + reconcile in-flight work"]
    D --> E["Kiểm JDBC/HTTP pool settled"]
    B -->|Không| E
    E --> F["Cleanup metadata + external side effects"]
~~~

### Spring @Async

`@Async` chạy ở executor thread riêng; nó không tham gia test-managed transaction của JUnit thread. Nếu task mở connection và chưa thoát, đo `active==0` ngay sau API response có thể không đúng ngay nhưng **không nhất thiết leak**. Test phải đợi future/attempt completion bằng bounded wait, sau đó mới so pool.

### @Scheduled

Scheduler singleton trong Spring context có thể tiếp tục tick giữa hai tests. Chạy phần lớn integration tests với `app.jobs.scheduler.enabled=false` và trigger dispatcher thủ công; thêm một nhóm tests riêng với scheduler thật để kiểm wiring. Không shutdown Spring-managed scheduler trong `@AfterEach` nếu context được cache, vì test khác sẽ không thể reuse bean.

### Kafka consumer

Consumer thread có thể tham gia transaction hoặc sử dụng DataSource khác. Trong một test message failure:

- Event đã được consume, handler ném exception.
- JDBC transaction rollback và connection release theo transaction manager.
- Broker redeliver có retry budget và DLT policy.
- Sau khi consumer ngừng/retry kết thúc, pool không tăng active theo số lần redelivery.
- Dedupe inbox/business side effects vẫn đúng.
- Test observer group không tranh partition với consumer ứng dụng.

### Virtual threads và structured concurrency

Nếu runtime sử dụng virtual threads, một virtual thread bị block không tương đương một platform thread bị giữ mãi; connection pools vẫn có giới hạn physical resources. Test **connection lease counts và operation deadlines**, không chỉ đếm threads. Một task cancelled không có nghĩa socket/response đã release nếu code không tuân lifecycle.

## 26. Rò rỉ JDBC không chỉ là lỗi hiệu năng: còn có lock và state contamination

Một connection bị giữ có thể mang theo transaction chưa commit, session variables, temp tables hoặc locks.

### Connection trả về pool nhưng session state chưa chuẩn hóa

Trong pool chuẩn, Hikari biết reset một số trạng thái JDBC như autoCommit/readOnly/isolation khi chúng được sửa qua JDBC API. Tuy nhiên không mặc định mọi **session-level SQL state** được reset: các lệnh `SET search_path`, `SET ROLE`, `SET application_name`, temporary table hoặc session advisory locks có thể tồn tại theo semantics PostgreSQL khi connection được reuse.

Vì vậy “`active` trở về 0” **không bảo đảm mọi trạng thái connection sạch**. Một suite multi-tenant cần test một tenant/session không ảnh hưởng tenant khác.

Ví dụ dùng `SET LOCAL` trong transaction thay vì thay đổi session vô thời hạn khi cần scoped settings:

~~~sql
BEGIN;
SET LOCAL app.tenant_id = 'tenant-a';
SELECT * FROM tenant_documents;
COMMIT;
~~~

Giá trị `SET LOCAL` có phạm vi transaction theo PostgreSQL. Trong Spring transaction, dùng cách set qua cùng connection/transaction và kiểm quyền phù hợp. Nếu thao tác `SET ROLE` hoặc session-level settings được dùng, phải có cleanup rõ và integration test với **cùng pooled connection tái sử dụng** theo cấu hình môi trường thực.

### Lock leak

Một transaction `idle in transaction` có thể giữ row locks, làm request khác bị block. Test:

1. Transaction A update một row rồi bị hold bởi latch ở safe point.
2. Transaction B update cùng row, quan sát wait/timeout có kiểm soát.
3. Release A/rollback trong `finally`.
4. B hoặc một request mới hoàn tất sau khi lock được nhả.
5. Hikari pool trở về baseline; `pg_stat_activity` không còn test-owned `idle in transaction`.

Không dùng `Thread.sleep` để tạo lock race; dùng `CountDownLatch`/barrier và connection/transaction riêng. Không bao giờ để transaction A mở khi test fail, vì sẽ phá test suite kế tiếp.

### Session state cross-tenant leak

Một test ít thấy nhưng quan trọng:

- Request A dùng tenant A, có row-level security/session variable.
- Operation A fail giữa chừng.
- Request B dùng tenant B trên cùng pool.
- Kiểm B không thấy dữ liệu A và session context đúng B.

Dù pool active không leak, **quên reset tenant/security context** có thể dẫn đến rủi ro bảo mật lớn hơn exhaustion.

## 27. Cleanup JUnit: thứ tự và ownership

Teardown cho resource leak test cần tránh hai cực đoan:

- **Cleanup quá sớm:** Xóa fixture hoặc stop server khi request/worker vẫn đang dùng resource.
- **Cleanup quá mạnh:** Gọi `hikari.close()`, `executor.shutdown()` hoặc `container.stop()` khi Spring context/other tests vẫn dùng chung.

Thứ tự khuyến nghị:

1. Ngăn tạo thêm work test-owned (disable scheduler/tick, close test-owned publisher input, mark job cancelled theo contract).
2. Release test-only latches/proxies đang chặn threads, cả khi assertion fail.
3. Đợi request/future/consumer đã được submit kết thúc bằng bounded deadline.
4. Kiểm connection pools settle và không còn pending/leased connections thuộc fixture.
5. Cleanup external artifacts qua operation/test ID và trả response streams.
6. Xóa PostgreSQL rows, outbox/inbox/audit/fixture theo đúng FK.
7. Reset WireMock/test stubs/fault gates **trong phạm vi test**, không reset endpoint shared với class khác chạy song song.
8. Đóng client/pool/executor **do test tự tạo** trong `@AfterEach`/`@AfterAll` đúng owner; Spring beans được context quản lý.
9. Thu thập diagnostics khi teardown không đạt thay vì xóa “cho sạch” rồi báo pass.

### Một @AfterEach skeleton

~~~java
import org.junit.jupiter.api.AfterEach;
import java.time.Duration;
import java.util.Set;
import java.util.UUID;

@AfterEach
void cleanup() {
    Set<UUID> ids = Set.copyOf(fixtureIds);

    try {
        fixtureScheduler.preventNewSubmissions(ids);

        for (UUID id : ids) {
            faultGates.releaseIfPresent(id);
        }

        await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() -> {
                assertThat(
                    requestsAndJobsCompleted(ids))
                    .isTrue();

                assertThat(
                    allOwnedHttpResponsesClosed(ids))
                    .isTrue();
            });

        awaitPoolSettled(hikari, expectedActiveBaseline);

        for (UUID id : ids) {
            partnerFixture.cleanup(id);
            dbFixtureCleanup.deleteExactly(id);
        }

    } finally {
        for (UUID id : ids) {
            faultGates.releaseIfPresent(id);
            faultGates.remove(id);
        }
        fixtureIds.clear();
    }
}
~~~

Đây là **pseudocode test harness**: `fixtureScheduler`, `requestsAndJobsCompleted`, `allOwnedHttpResponsesClosed`, `partnerFixture`, `dbFixtureCleanup` và baseline tracking phải do module triển khai. Tên helper không phải Spring API. Nếu await timeout, vẫn release latches trong finally, **không** mặc định delete rows khi worker còn có thể ghi lại; fail test và thu thập status/trace/borrow metrics.

### Khi exception xuất hiện trong teardown

JUnit có thể ghi nhận lỗi teardown bên cạnh assertion failure; một test harness trưởng thành nên aggregate failures, dọn các ID có thể dọn độc lập mà không nuốt lỗi đầu tiên. Không đưa một `catch(Exception ignored)` quanh cleanup chỉ để CI xanh.

## 28. Spring context caching và Testcontainers lifecycle

Một số sai lầm teardown cụ thể:

| Hành động | Vì sao sai | Cách đúng |
| --- | --- | --- |
| Gọi `HikariDataSource.close()` ở `@AfterEach` | Spring context cache tái dùng DataSource đã đóng | Để Spring bean lifecycle đóng khi context đóng |
| Stop PostgreSQL container sau test A | Context B vẫn giữ pool đến DB đã dừng | Căn lifecycle container theo context/suite |
| Stop WireMock khi HTTP request chưa xong | Gây socket reset không chủ ý, che root cause | Đợi in-flight, stop theo fixture owner |
| `@DirtiesContext` sau mọi method | Tăng startup, không dọn external side effects | Chỉ dùng khi thật sự làm bẩn context |
| Close shared WebClient Reactor resources mỗi test | Phá requests khác dùng event loops chung | Dispose theo component/context owner |
| Dùng global thread dump count | Kafka/JVM/Testcontainers threads không thuộc test | Đo đúng pool/client/future/fixture |
| Reset Hikari `softEvictConnections()` để “fix” leak | Che connection không được close, có thể gián đoạn work | Sửa owner/close path, không giả làm cleanup |
| Truncate all DB tables | Xóa state của test khác | Cleanup chính xác test-owned IDs/schema |

### Khi nào cần context riêng?

Nếu test chủ động thay bean lifecycle, dispose HTTP connection manager hoặc đóng DataSource để kiểm shutdown behavior, hãy dùng **context độc lập**, không phá bean của suite đang dùng. `@DirtiesContext(classMode=AFTER_CLASS)` có thể yêu cầu Spring TestContext evict/close context sau class, nhưng không thay cho việc stop external jobs và xóa resource đã được tạo.

### Test restart/failover khác cleanup bình thường

Nếu bài test đang đo behavior khi container PostgreSQL bị kill/restart, nó không nên chạy cùng context với những tests bình thường trên cùng container. Cô lập class/container và có readiness/recovery steps rõ; không coi lỗi do container đã bị test khác stop là bằng chứng application resilience.

## 29. Viết stress/repeated-failure test đủ nhạy nhưng ổn định

Một leak thường chỉ hiện sau nhiều failures. Với pool nhỏ và một failure path đã cô lập, có thể chạy 20–100 lần tùy chi phí, không cần 100.000 lần.

~~~java
@Test
void repeatedFailureDoesNotAccumulateBorrowedConnections() {
    int baseline = snapshot(hikari).active();

    for (int attempt = 0; attempt < 30; attempt++) {
        assertThatThrownBy(() ->
            failingRepository.queryAndThrow())
            .isInstanceOf(ExpectedQueryFailure.class);

        awaitPoolSettled(hikari, baseline);
    }

    // Kết quả sau lỗi phải vẫn phục vụ request tốt.
    assertThat(jdbc.queryForObject(
        "SELECT 42", Integer.class))
        .isEqualTo(42);
}
~~~

`failingRepository.queryAndThrow`/`ExpectedQueryFailure` là application test fixture; hãy đảm bảo helper thật sự mở connection và lỗi xảy ra **sau acquisition**, không chỉ throw trước khi query. Với JDBC raw code, exception class có thể là `DataAccessException`/`SQLException` thay vì helper custom; khớp với contract thật.

### Ngưỡng và điều kiện để tránh flaky

- Không chạy parallel với các test khác dùng cùng pool khi so active baseline.
- Mỗi poll có overall deadline, không dựa vào `Thread.sleep`.
- Bắt đầu sau warm-up, tránh JIT/classloading/connection creation làm nhiễu.
- Với reactive HTTP, chờ subscriptions cancelled/disposed, không chỉ main thread xong.
- Nếu đo percentiles/throughput, dùng performance test riêng; integration test tập trung vào **resource correctness**.
- Cố tình giữ một connection trong negative control và bảo đảm detection fail hoặc metric tăng rồi release (không leak tồn dư).
- Kiểm kết quả không phụ thuộc test order bằng chạy suite lặp lại.
- Giới hạn số requests để không gây load vô ý lên target thật; dùng Testcontainers/WireMock.

### Test “pool = 0” có thể che leak?

Có. Nếu branch lỗi chưa hề mượn connection, active vẫn 0. Vì vậy test phải có **positive evidence** branch đi qua resource: Spy data source borrow counter, query log correlation, SQL side effect/lock, HTTP server request journal hoặc instrumentation scoped per request. Nếu không, test chỉ chứng minh branch không dùng pool, không chứng minh borrow → release.

## 30. Ma trận kiểm thử cleanup sau thất bại

| Tình huống | Injection | Quan sát mong đợi |
| --- | --- | --- |
| JDBC SQL exception | `SELECT 1/0` trên PostgreSQL | Exception đúng, active trở baseline, query sau OK |
| JDBC mapper throw | Ném tại row 37 | ResultSet/statement/connection release |
| Raw JDBC early return/throw | Error sau acquisition | try-with-resources release |
| JPA stream processing throw | Throw giữa Stream<T> | Stream close + transaction end |
| JDBC transaction runtime rollback | INSERT rồi RuntimeException | Không commit, connection trả |
| Checked exception không cấu hình rollback | Theo contract service | Phân biệt commit policy vs pool release |
| DB statement timeout | `SET LOCAL statement_timeout` | Rollback aborted transaction, query sau OK |
| Row lock wait | Hai transactions + latches | Sau release, không idle in transaction |
| DB network reset | Toxiproxy isolated | Broken connection evicted/recovered |
| Upstream HTTP 503 | WireMock | Body/response closed, pool stable |
| HTTP invalid JSON | Converter/parser throw | HTTP leased không tăng |
| HTTP reset giữa stream | Fault proxy/server | Stream release, next request OK |
| HTTP long delayed body | Timeout hữu hạn | No stuck leased connection |
| JDK HttpClient InputStream | Error trước read hết body | Close stream in finally/try |
| Apache HttpClient handler throws | Real leased pool max 2 | Leased → 0 |
| WebClient response cancelled | Cancellation signal | No DataBuffer/connection leak |
| Retry 3× 503 | Controlled retry count | Mỗi attempt release, budget hữu hạn |
| Circuit breaker open | Breaker state test | Short-circuit không mượn resource |
| Bulkhead rejection | Saturated test pool | Rejection không giữ connections |
| @Async task lỗi | Worker future/DB state | Await completion rồi pool settle |
| @Scheduled tick muộn | Disabled or isolated scheduler | Không có late fixture writes |
| Kafka redelivery | Broker Testcontainers | Handler cleanup mỗi retry |
| Hikari pool intentionally borrowed | Negative control | Active tăng và về baseline khi close |
| Pool closed too early | Isolated context only | Detect lifecycle misuse |
| Tenant session state after failure | SET LOCAL/role test | Không rò tenant vào request kế |
| 20–30 repeated failures | Small isolated pool | No monotonic active increase |
| Teardown test assertion fails | Latch/fault injection | Finally releases, no orphan task |
| Cross-resource partial success | PUT object + DB fail | Cleanup/reconcile, DB conn release |
| Re-run suite twice | CI | Không còn leaked leases/threads/artifacts |

Những case tốn tài nguyên có thể chạy nightly, nhưng tối thiểu mỗi **resource owner và đường lỗi chính** cần có một integration test trên stack thực tương ứng.

## 31. Bài thực hành có hướng dẫn

**Bối cảnh:** Một Spring Boot API xử lý đối soát hóa đơn, lấy dữ liệu từ PostgreSQL và gọi Partner API qua HTTP. Sau một số lỗi, người dùng báo timeout mượn DB connection và API trở nên không phản hồi.

### Phần A — Thiết lập

1. Dựng PostgreSQL Testcontainers với migration `accounts`/`invoices` và HikariCP max pool size 3; dùng `RANDOM_PORT`.
2. Dựng WireMock dynamic port, cấu hình `app.partner.base-url` qua `@DynamicPropertySource`.
3. Tạo API `POST /api/partner-checks/{id}`, service có repository JDBC và HTTP client; timeout rõ.
4. Thêm HikariPoolMXBean helper snapshot active/idle/total/pending; warm up rồi lấy baseline.
5. Viết positive control borrow một connection rồi close, kiểm metric tăng/về baseline.

### Phần B — Các đường lỗi

6. Inject JDBC `SELECT 1/0` và row-mapper throw, xác nhận connection release và query sau thành công.
7. Inject WireMock `503`, invalid JSON và connection reset; kiểm response mapping và request/connection metrics.
8. Với Apache pooled HTTP client hoặc HTTP client thực của dự án, đo leased connections sau 20 lần lỗi.
9. Gây JDBC statement timeout trong transaction; xác minh rollback và không còn `idle in transaction` của fixture.
10. Thêm retry có giới hạn, kiểm mỗi attempt release response và overall deadline; test breaker open không gọi HTTP.
11. Tạo một lỗi asynchronous: Kafka listener hoặc `@Async` worker throw, dùng Awaitility đợi hoàn tất rồi đo pool.
12. Dùng fault proxy để reset PostgreSQL connection ở test class cô lập, kiểm khả năng query lại sau restore.

### Phần C — Cleanup và CI

13. Thiết kế `@AfterEach` ngăn submissions mới, release latches, await outstanding attempts, dọn artifacts/DB rows theo UUID và reset gates.
14. Không gọi `hikari.close()`/`executor.shutdown()` trên Spring beans dùng chung trong mỗi method; giữ đúng lifecycle.
15. Thực hiện repeated-failure test 30 lần, pool active/waiting trở baseline và request success sau lỗi.
16. Thêm test session context tenant A/B để không rò state/quyền sau lỗi.
17. Chạy suite hai lần với thứ tự khác nhau; lưu metrics khi thất bại và loại bỏ `Thread.sleep` mù.
18. Nếu ứng dụng dùng S3 stream/WebClient Reactor Netty, bổ sung test riêng cho stream cancellation/DataBuffer lifecycle.

**Tiêu chí đạt:** Test chứng minh request đã đi qua đúng DB/HTTP acquisition path, cố tình tạo lỗi sau acquisition, resource được trả/đóng, các tasks liên quan đã kết thúc, trạng thái DB/remote không sai, và operation mới **vẫn thành công** sau một chuỗi thất bại. Không chấp nhận bằng chứng duy nhất là HTTP error status hoặc không có warning trong log.

## 32. Checklist trước khi review

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Có phân biệt leak, long-running transaction và load contention? | Resource ownership + timeline |
| Đã xác định tất cả pools được dùng? | JDBC, HTTP, R2DBC nếu có |
| DataSource thuộc Spring hay test? | Owner/lifecycle rõ |
| JDBC manual use có try-with-resources? | Early exception path tests |
| Spring @Transactional có gọi qua proxy đúng? | DB rollback/commit evidence |
| Có tránh network I/O dài trong DB tx không cần thiết? | Snapshot + short tx design |
| JdbcTemplate mapper error được kiểm? | Row 37 throw + pool release |
| JPA stream có close khi early return/throw? | Streaming tests |
| HTTP body/Response được close khi lỗi? | Parser/stream fault tests |
| WebClient low-level DataBuffer có release đúng? | Cancellation/buffer metrics |
| HTTP timeout có overall deadline? | Request after timeout still succeeds |
| Có retry budget và no retry storm? | WireMock attempts |
| Có phân biệt breaker short-circuit với remote 503? | Server request verification |
| Hikari metrics active/idle/total/pending đúng? | MXBean snapshots |
| Có tránh coi idle connection là leak? | Interpretation rõ |
| Có biết leakDetectionThreshold chỉ là tín hiệu? | Warning threshold/baseline |
| Baseline đo khi không có test tx/background work? | Warmup + quiescence |
| Có negative control cho borrow/release measurement? | Active rises then settles |
| Có kiểm một query/request tốt sau lỗi? | Liveness test |
| Có dùng PostgreSQL thật để tạo SQL errors? | Testcontainers + migrations |
| Có kiểm lock/statement timeout và rollback? | DB state + pg_stat_activity |
| Có phân biệt pg_stat_activity observer session? | app_name/filter context |
| Có xử lý session-level tenant/security state? | Cross-tenant reuse test |
| Async/Kafka jobs được chờ xong trước cleanup? | Future/probe/DB terminal state |
| Teardown có giải phóng latches trong finally? | Failing test scenario |
| Có tránh shutdown shared Spring pools? | Context reuse test |
| Có cleanup fixture đúng test ID, không truncate bừa? | UUID scoped cleanup |
| Network fault ở DB có test isolation? | Dedicated proxy/container |
| Có đánh giá R2DBC/HTTP pools riêng nếu dùng? | Correct client metrics |
| Có repeated-failure test với deadline hữu hạn? | 20–30 attempts, stable pool |
| Test có tránh false positives do parallel scheduling? | Dedicated context/pool |
| Có logs/metrics/trace đủ chẩn đoán leak? | Pool name/request ID/error path |
| Không log secret/PII/connection string credentials? | Redacted diagnostics |
| Có xác minh retry/partial side effects không lặp? | Idempotency/reconciliation |
| Suite chạy lặp lại trong CI không tích lũy tài nguyên? | Repeated-run evidence |

## 33. Tổng kết: đo tài nguyên được trả, không chỉ lỗi được bắt

Một hệ thống chịu lỗi tốt không chỉ trả HTTP `503` hoặc ném exception đúng. Nó còn phải **trả lại connection, kết thúc transaction, đóng response stream, thu hồi background work và giữ pool hoạt động cho request kế tiếp**. Một số active connections là hợp lệ khi có tải; idle keep-alive sockets không phải leak; còn một connection được trả nhưng để lại session-level tenant state sai cũng là lỗi nghiêm trọng.

Với kiểm thử tích hợp, hãy đi từ **chủ sở hữu tài nguyên → failure point sau khi mượn → đo borrowed/leased và side effects → bounded quiescence → liveness request tiếp theo**. Dùng PostgreSQL Testcontainers, HTTP test server và đúng client/pool thực của ứng dụng; chọn các lỗi dễ tái hiện, có negative control và không để cleanup test tạo lỗi cho test sau.

**Ghi nhớ:** Không có warning “connection leak” không chứng minh hệ thống không rò rỉ; một integration test tốt phải cho thấy **ngay cả khi thất bại lặp lại, mọi tài nguyên thuộc thao tác đều có đường release/recovery được kiểm chứng**.




