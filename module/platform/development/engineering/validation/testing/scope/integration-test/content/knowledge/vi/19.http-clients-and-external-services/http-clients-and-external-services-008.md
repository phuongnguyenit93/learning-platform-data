# TLS, redirect, connection reuse và cấu hình HTTP client

> **Chương:** HTTP client và dịch vụ ngoài  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Định hướng:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

Một HTTP client không chỉ “gửi GET rồi đọc JSON”. Trước khi body đến service, client có thể phải tìm địa chỉ, qua proxy, mở TCP connection, bắt tay TLS, kiểm tra certificate/hostname, nhận redirect, dùng lại connection đã mở, chờ response và quyết định retry. Những phần này thường **không được kiểm chứng** nếu integration test chỉ mock một Java interface hoặc dùng `MockRestServiceServer` chặn request ngay trong JVM.

Bài này tập trung vào việc **giữ ranh giới mạng thật khi cần**, cấu hình client đủ an toàn và viết các phép kiểm thử độc lập, có oracle rõ ràng cho **TLS, chuyển hướng HTTP và tái sử dụng kết nối**. Các ví dụ dùng Java 17+, JUnit 5, Spring Boot/Spring TestContext, và server TLS thử nghiệm; khi kết hợp API/service/PostgreSQL/Redis/Kafka, cần tiếp tục kiểm chứng side effect riêng thay vì suy từ một HTTP call thành công.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `Mockito mock`, mock HTTP request in-process và một **HTTP(S) server thực sự lắng nghe trên socket**.
2. Giải thích TLS handshake, trust chain, SAN/hostname verification, SNI, truststore, client certificate (mTLS) và certificate rotation.
3. Cấu hình và kiểm chứng một `java.net.http.HttpClient` dùng truststore thử nghiệm **mà không tắt xác minh TLS**; đưa client đó vào Spring `RestClient` bằng `JdkClientHttpRequestFactory`.
4. Phân biệt status `301/302/303/307/308`, method/body khi redirect, header nhạy cảm, cross-origin, vòng lặp và TLS downgrade.
5. Hiểu HTTP/1.1 keep-alive, connection pooling, idle/leased/stale connections, giới hạn concurrent connections và HTTP/2 multiplexing.
6. Chọn connection/request/response/pool timeouts, retry/idempotency và lifecycle của HTTP client theo budget tổng của API.
7. Thiết kế integration tests cho TLS hợp lệ/sai CA/sai hostname, redirect thực, connection reuse, disconnect giữa request, idle timeout và TLS đổi certificate.
8. Chạy test ổn định với dynamic ports, fixture synthetic, Spring TestContext, Testcontainers/HTTP stub và CI; phân tích phần đã kiểm chứng và còn rủi ro với provider thật.

## 1. Xác định đường thực thi trước khi viết test

Giả sử Orders API cần hỏi Inventory Provider trước khi chốt đơn:

```mermaid
flowchart LR
    C["HTTP client bên ngoài"] --> API["Spring MVC / OrderController"]
    API --> S["OrderService"]
    S --> H["InventoryClient: RestClient / Java HttpClient"]
    H -->|"DNS, TCP, TLS, HTTP"| P["Inventory HTTPS server"]
    S --> R["OrderRepository"]
    R --> PG[("PostgreSQL")]
    S --> O["Outbox"]
    O -.-> K[("Kafka")]
```

Các mục tiêu kiểm thử phải được tách:

| Câu hỏi | Thành phần cần thực thi | Phần có thể thay | Oracle |
|---|---|---|---|
| Controller map JSON/validation đúng? | MVC, Jackson, controller | `InventoryClient`/service mock | HTTP status/body/validation |
| InventoryClient tạo URL, headers, body đúng? | Adapter/client library | HTTP server stub | Wire-level request được server nhận |
| Client có kiểm tra certificate/hostname? | TLS stack, HTTPS socket, truststore | Server dùng certificate test có kiểm soát | Handshake thành công hoặc thất bại đúng loại |
| Có xử lý 307 giữ POST body không? | HTTP redirect policy và hai endpoints thật | Target là local HTTPS server | Method/body tại destination |
| Kết nối có được dùng lại có kiểm soát? | Real client transport + server | Không mock transport | Số connection, pool metrics/connection identity |
| API nhận tồn kho và ghi order thật? | Controller, service, Inventory adapter, PostgreSQL | Inventory provider bằng HTTPS stub | Order/outbox đã commit theo request ID |
| Kafka consumer xử lý event? | Producer/broker/consumer thật | Provider bên ngoài có thể stub | Side effect consumer trên database |

Một `@SpringBootTest` full context vẫn có thể dùng `@MockitoBean InventoryClient` nên **không hề mở kết nối HTTPS**. Ngược lại, một adapter test chỉ dùng Java `HttpClient` tới server TLS local lại có thể là integration test chất lượng cho boundary **client → network/TLS → server**, dù không khởi động toàn bộ Spring application.

## 2. Chọn test double không làm biến mất ranh giới cần chứng minh

| Kỹ thuật | HTTP socket thật? | TLS handshake thật? | Phù hợp để chứng minh | Không chứng minh |
|---|---|---|---|---|
| Mockito mock `InventoryClient` | Không | Không | Service xử lý kết quả/exception giả lập | Request headers, TLS, redirects, connection pool |
| `MockRestServiceServer` với client được hỗ trợ | Không, request được intercept trong JVM | Không | Request method/URI/body và response mapping | TCP/TLS, DNS, proxy, socket lifecycle |
| WireMock trên HTTP local port | Có | Không | HTTP encoding, redirects, timeouts, keep-alive | Certificate trust, hostname verification |
| WireMock/`HttpsServer` trên HTTPS local port | Có | Có | TLS trust/hostname, HTTP semantics, pooling | Provider production, CDN/ingress và public CA operational setup |
| HTTPS server trong Testcontainers | Có | Có | Container network, certificate, dynamic port, transport | Provider live trừ khi chính provider được chạy |
| Provider staging/sandbox | Có | Có | Khả năng tương thích thực với provider ở môi trường thử nghiệm | Tính sẵn sàng/hợp đồng của production trong mọi tình huống |

Nếu yêu cầu là kiểm tra **TLS handshake**, hãy dùng server HTTPS thật với certificate đã chuẩn bị. Một mock chỉ ném `SSLHandshakeException` không chứng minh truststore hay hostname verification của client đang hoạt động.

Nếu yêu cầu là kiểm tra business behavior khi provider trả `503`, một HTTP stub qua socket là phù hợp; không cần gọi provider thật làm CI phụ thuộc mạng bên ngoài. Tuy nhiên phải ghi nhận stub chưa bảo đảm provider live vẫn giữ đúng contract.

## 3. HTTP client thực hiện những bước nào?

```mermaid
sequenceDiagram
    participant App as Application / InventoryClient
    participant Pool as HTTP client / connection pool
    participant DNS as DNS / Proxy
    participant Server as HTTPS provider
    App->>Pool: GET https://inventory.example.test/v1/items/BOOK-001
    Pool->>DNS: Resolve endpoint, chọn route/proxy khi cần
    DNS-->>Pool: Địa chỉ/route
    Pool->>Server: TCP connect (nếu chưa có connection phù hợp)
    Pool->>Server: TLS ClientHello, SNI, ALPN
    Server-->>Pool: Certificate chain, TLS handshake
    Note over Pool: Validate CA, SAN hostname, validity, algorithms
    Pool->>Server: HTTP request đã mã hóa
    Server-->>Pool: HTTP response (có thể 3xx + Location)
    Pool-->>App: Status, headers, body / exception
    Note over Pool,Server: Connection có thể được reuse khi còn hợp lệ
```

Không phải request nào cũng chạy lại đầy đủ các bước: client có thể dùng connection đang mở, session resumption hoặc HTTP/2 stream trên connection chung. Khi muốn kiểm tra *connection reuse*, test phải biết mình đang đo **TCP connection**, **TLS session** hay **HTTP request**; đó là những đơn vị khác nhau.

### Ba lớp timeout dễ bị nhầm

- **Connection establishment:** không thể tạo kết nối TCP/proxy tới provider đúng hạn.
- **TLS handshake:** TCP đã mở nhưng TLS không hoàn thành đúng hạn hoặc lỗi trust/certificate. Cách cấu hình thời gian cho giai đoạn này tùy transport.
- **Response/total request:** request đã gửi nhưng server không trả headers/body đúng hạn. Một `connectTimeout` đơn lẻ **không** giới hạn mọi giai đoạn.

Nếu request đã dùng lại connection, `connectTimeout` có thể không đóng vai trò bạn kỳ vọng vì không có lần TCP connect mới. Cần đo **end-to-end deadline** và timeouts ở tầng response.

## 4. TLS xác minh những gì?

TLS phục vụ **mã hóa dữ liệu trên đường truyền**, **xác thực endpoint** (nếu client kiểm tra certificate/hostname) và **kiểm tra tính toàn vẹn**. Một request `https://...` không tự an toàn nếu code đã vô hiệu hóa certificate validation hoặc hostname checks.

Quy trình xác thực server certificate thường gồm:

1. Server trình certificate chain tương ứng với hostname/endpoint.
2. Client xác minh chain tới CA/trust anchor trong truststore phù hợp, thuật toán chữ ký và các ràng buộc certificate.
3. Kiểm tra certificate đang có hiệu lực thời gian, mục đích sử dụng và các quy tắc PKIX được áp dụng.
4. Đối chiếu tên endpoint với **Subject Alternative Name (SAN)** theo DNS name hoặc IP thực sự được dùng.
5. Sau handshake hợp lệ, HTTP request mới được gửi qua kết nối TLS.

**Ví dụ:** certificate có `SAN=DNS:inventory.example.test` không mặc nhiên hợp lệ khi client gọi `https://127.0.0.1:8443` dù IP đó chính là server. URL dùng IP cần SAN kiểu IP phù hợp; không nên tắt hostname verification để vượt lỗi môi trường test.

### Thuật ngữ quan trọng

| Thuật ngữ | Ý nghĩa | Lỗi test có thể bắt |
|---|---|---|
| `truststore` | Danh sách trust anchors/certificates client tin cậy | Certificate test chưa được tin cậy → handshake fail |
| `keystore` phía server | Private key và certificate chain để server chứng minh danh tính | Server thiếu private key/chain → handshake fail |
| `SAN` | Tên DNS hoặc IP được chứng nhận cho endpoint | Kết nối bằng hostname/IP khác SAN |
| `SNI` | Tên server client gửi trong TLS handshake để server chọn certificate | Virtual host trả nhầm certificate |
| `ALPN` | Negotiation protocol ứng dụng như HTTP/1.1, HTTP/2 trong TLS | Client/server không thống nhất giao thức |
| `mTLS` | Server đồng thời yêu cầu certificate từ client | Không có/bị từ chối client cert → handshake fail |
| `certificate rotation` | Thay certificate/key/CA định kỳ | Client dùng trust material cũ, pool giữ connection cũ |

Trên các môi trường nghiêm ngặt, chain/hostname còn có các yêu cầu bổ sung liên quan chính sách thuật toán, revocation, certificate pinning hoặc custom trust policy. Các yếu tố này cần được test theo thiết kế thực tế; **không nên khẳng định một handshake thành công đã kiểm tra mọi cơ chế PKI có thể có**.

## 5. Không dùng trust-all và hostname-verifier luôn đúng

Các đoạn code sau là **anti-pattern** khi dùng để làm cho HTTPS test “xanh”:

```java
// KHÔNG DÙNG trong code ứng dụng hoặc bài test TLS-validation:
X509TrustManager trustAll = new X509TrustManager() {
    public void checkClientTrusted(X509Certificate[] chain, String authType) {}
    public void checkServerTrusted(X509Certificate[] chain, String authType) {}
    public X509Certificate[] getAcceptedIssuers() {
        return new X509Certificate[0];
    }
};

HostnameVerifier allowAnyHost = (hostname, session) -> true;
```

Đoạn này khiến test không còn kiểm chứng việc client từ chối certificate giả mạo/sai tên. Nếu chỉ dùng HTTP server thường, hãy ghi test đó **không bao phủ TLS**; đừng tạo cảm giác bao phủ bằng cách bật HTTPS nhưng tắt mọi xác minh.

### Cách đúng cho HTTPS trong CI

- Tạo một CA/certificate **chỉ dùng trong test** hoặc một server certificate test với SAN chính xác.
- Nạp public certificate/trust anchor vào **client test truststore**, không đưa private key của server vào truststore.
- Giữ trust checks và hostname verification bật.
- Dùng certificate âm tính khác CA, khác hostname, hết hiệu lực hoặc không có client cert để kiểm tra failure path.
- Không đưa private key production, token hoặc password thật vào repository/test logs.

Với certificate self-signed chỉ có trong môi trường test, việc tin cậy **đúng certificate đó** thông qua truststore test khác hoàn toàn với “trust-all”. Test tin cậy có giới hạn vẫn có thể phát hiện certificate ngoài danh sách và hostname sai.

## 6. Chuẩn bị certificate thử nghiệm và truststore

Với một HTTPS server tại `127.0.0.1`, certificate cần SAN kiểu **IP** chứa `127.0.0.1`. Một bộ test resources minh họa:

```text
src/test/resources/tls/
  server-keystore.p12      # server private key + certificate test
  client-truststore.p12    # public certificate hoặc CA được trust
  unrelated-truststore.p12 # CA khác để thử từ chối kết nối
```

Các đường dẫn trên là ví dụ **dành cho dự án của người học**, không phải những file được tạo ở lượt soạn tài liệu này. Trong CI thực, nên sinh test certificate theo run bằng bootstrap được quản lý, hoặc dùng certificate tổng hợp có vòng đời/rotation được kiểm soát. Không để certificate hết hạn làm suite không liên quan tới nghiệp vụ bị fail âm thầm.

Ví dụ lệnh tạo một certificate tự ký chỉ để học tập (cần OpenSSL và JDK `keytool`):

```bash
# Chạy trong workspace test riêng, không dùng cho production.
openssl req -x509 -newkey rsa:3072 -sha256 -days 30 -nodes \
  -keyout server.key -out server.crt \
  -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"

openssl pkcs12 -export \
  -inkey server.key -in server.crt \
  -name it-https-server -out server-keystore.p12 \
  -passout pass:changeit

keytool -importcert -alias it-https-server \
  -file server.crt -keystore client-truststore.p12 \
  -storetype PKCS12 -storepass changeit -noprompt
```

**Chú ý:** `changeit` chỉ là password minh họa của key material synthetic, không được coi là secret production. Nếu sinh file theo test run, test phải biết đường dẫn được cung cấp thay vì cứng hóa classpath. Tùy yêu cầu tổ chức, private key test có thể được tạo tại runtime và không commit vào Git; public CA/certificate riêng cho test cần có ownership và version.

### Truststore và keystore không thể thay cho nhau

- Server **keystore** chứa private key để server chứng minh danh tính. Không chuyển private key ấy sang client để “làm trust”.
- Client **truststore** chứa certificate/CA mà client chấp nhận làm trust anchor.
- Nếu chạy **mTLS**, client còn có một **client keystore** riêng chứa client private key/certificate; server có truststore để xác minh certificate của client.
- File `.p12`, đường dẫn, alias và loại key chỉ là cách đóng gói; việc client xác minh tên endpoint vẫn phải bật.

Trong test mTLS, có thể tạo **hai CA và hai cặp khóa khác nhau** cho server/client để dễ thấy chiều xác thực. Không dùng chung một certificate “cho tiện” nếu test đang nhằm chứng minh client identity.

## 7. Nạp truststore riêng vào Java `HttpClient`

`java.net.http.HttpClient` (Java 11+) hỗ trợ `SSLContext`. Hàm sau chỉ tin cậy các anchors trong `client-truststore.p12`; nó **không** sửa JVM-wide TLS configuration.

```java
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.io.InputStream;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Objects;

final class TestTls {
    private TestTls() {}

    static SSLContext clientContext(
            String resource, char[] password) throws Exception {
        KeyStore trust = KeyStore.getInstance("PKCS12");
        try (InputStream in = Objects.requireNonNull(
                TestTls.class.getClassLoader()
                    .getResourceAsStream(resource),
                "Missing test truststore: " + resource)) {
            trust.load(in, password);
        }

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trust);

        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(null, tmf.getTrustManagers(), new SecureRandom());
        return tls;
    }
}
```

Sau đó tạo một client dùng lại cho **nhiều requests**, không dựng mới trong từng method gọi service:

```java
import java.net.http.HttpClient;
import java.time.Duration;

SSLContext tls = TestTls.clientContext(
    "tls/client-truststore.p12", "changeit".toCharArray());

HttpClient client = HttpClient.newBuilder()
    .sslContext(tls)
    .connectTimeout(Duration.ofMillis(400))
    .followRedirects(HttpClient.Redirect.NEVER)
    .version(HttpClient.Version.HTTP_1_1)
    .build();
```

**Giải thích:**

- `connectTimeout` áp dụng cho thiết lập kết nối theo semantics của Java HTTP Client; **không** thay total request timeout.
- `followRedirects(NEVER)` yêu cầu caller quyết định nếu provider trả `3xx`. Điều này giúp kiểm soát origin và secrets; một client khác hoặc setting khác có thể có policy mặc định khác.
- `HTTP_1_1` được chọn trong một số bài kiểm tra để quan sát keep-alive. Nếu sản phẩm hỗ trợ HTTP/2, cần bài test riêng cho multiplexing/ALPN.
- Khi dùng truststore riêng, client có thể **không còn tin cậy public CA mặc định** nếu chúng không nằm trong truststore đó; đây là thiết kế có chủ đích cho endpoint test. Không nên đổi cấu hình trust của toàn JVM để sửa một provider.

Thêm deadline cho request:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://127.0.0.1:8443/health"))
    .timeout(Duration.ofSeconds(2))
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString());
```

`8443` chỉ là URL mẫu; **integration test thật** phải thay bằng cổng động mà local server cung cấp. `HttpRequest.timeout` giới hạn thời gian response theo API JDK, nhưng một workflow gồm nhiều lần redirect/retry phải quản lý **deadline tổng** chứ không cấp đủ budget mới sau mỗi lần thử.

## 8. JUnit: mở HTTPS server thật trên loopback port động

JDK có `com.sun.net.httpserver.HttpsServer` trong module `jdk.httpserver`, phù hợp tạo server nhỏ cho bài test TCP/TLS/HTTP. Nếu dùng Java module system, cần cấu hình module `jdk.httpserver`; với project classpath thông thường, JDK distribution cần có module này.

Ví dụ helper phục vụ GET `/health`:

```java
import com.sun.net.httpserver.HttpsConfigurator;
import com.sun.net.httpserver.HttpsServer;
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Objects;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;

final class LocalHttpsFixture implements AutoCloseable {
    private final HttpsServer server;

    private LocalHttpsFixture(HttpsServer server) {
        this.server = server;
    }

    static LocalHttpsFixture start() throws Exception {
        char[] password = "changeit".toCharArray();
        KeyStore keys = KeyStore.getInstance("PKCS12");

        try (InputStream in = Objects.requireNonNull(
                LocalHttpsFixture.class.getClassLoader()
                    .getResourceAsStream("tls/server-keystore.p12"))) {
            keys.load(in, password);
        }

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(keys, password);

        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(kmf.getKeyManagers(), null, new SecureRandom());

        HttpsServer server = HttpsServer.create(
            new InetSocketAddress("127.0.0.1", 0), 0);
        server.setHttpsConfigurator(new HttpsConfigurator(tls));
        server.createContext("/health", exchange -> {
            byte[] bytes = "healthy".getBytes(
                StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=UTF-8");
            exchange.sendResponseHeaders(200, bytes.length);
            try (var body = exchange.getResponseBody()) {
                body.write(bytes);
            }
        });
        server.start();
        return new LocalHttpsFixture(server);
    }

    URI uri(String path) {
        return URI.create(
            "https://127.0.0.1:" +
            server.getAddress().getPort() + path);
    }

    @Override
    public void close() {
        server.stop(0);
    }
}
```

**Điều kiện:** certificate trong `server-keystore.p12` có `SAN=IP:127.0.0.1` và còn hiệu lực. Server bind vào loopback; port `0` yêu cầu hệ điều hành cấp port còn trống, tránh xung đột CI. Server trả body/headers thực qua TCP và TLS, không chỉ một response được mock trong client library.

**Phạm vi giới hạn:** `HttpsServer` của JDK là server test nhỏ, không phải Tomcat/Netty/HTTP/2 proxy, cũng không mô phỏng toàn bộ load balancer hoặc provider production. Nó phù hợp cho TLS trust/hostname và HTTP/1.1/redirect cơ bản; khi kiểm tra HTTP/2 ALPN hoặc proxy behavior, cần hạ tầng test tương ứng.

## 9. Test hai chiều: đúng truststore thành công, sai truststore thất bại

Một bộ test TLS có giá trị **không được chỉ có case thành công**. Nếu code bị chỉnh thành trust-all, test “client gọi HTTPS thành công” vẫn PASS. Negative case phải chứng minh client thật sự từ chối server không tin cậy.

```java
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import javax.net.ssl.SSLHandshakeException;
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

class HttpsTrustIT {
    static LocalHttpsFixture server;

    @BeforeAll
    static void start() throws Exception {
        server = LocalHttpsFixture.start();
    }

    @AfterAll
    static void stop() {
        if (server != null) server.close();
    }

    static HttpClient withTruststore(String resource)
            throws Exception {
        return HttpClient.newBuilder()
            .sslContext(TestTls.clientContext(
                resource, "changeit".toCharArray()))
            .connectTimeout(Duration.ofSeconds(1))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
    }

    @Test
    void acceptedCertificateAndHostnameAllowsHttps()
            throws Exception {
        HttpClient client = withTruststore(
            "tls/client-truststore.p12");
        HttpRequest req = HttpRequest.newBuilder(
                server.uri("/health"))
            .timeout(Duration.ofSeconds(2))
            .GET().build();

        HttpResponse<String> response = client.send(
            req, HttpResponse.BodyHandlers.ofString());
        assertThat(response.statusCode()).isEqualTo(200);
        assertThat(response.body()).isEqualTo("healthy");
    }

    @Test
    void unrelatedCaIsRejectedBeforeHttpExchange()
            throws Exception {
        HttpClient client = withTruststore(
            "tls/unrelated-truststore.p12");
        HttpRequest req = HttpRequest.newBuilder(
                server.uri("/health"))
            .timeout(Duration.ofSeconds(2))
            .GET().build();

        assertThrows(SSLHandshakeException.class, () ->
            client.send(req, HttpResponse.BodyHandlers.ofString()));
    }
}
```

**Giả định quan trọng:** `unrelated-truststore.p12` chứa **một CA khác** (không trust server test), không phải bản sao của `client-truststore.p12`. Kiểu exception có thể khác giữa thư viện transport: JDK thường ném `SSLHandshakeException` trong trường hợp validation thất bại; thư viện khác có thể wrap exception. Nếu đổi client library, assert theo **cause chain** có ý nghĩa, không nuốt mọi `IOException` làm “TLS đã được bảo vệ”.

### Test hostname mismatch riêng

Chuẩn bị một server certificate **được trust** nhưng chỉ có `SAN=DNS:other.example.test`, rồi gọi cùng loopback URL `https://127.0.0.1:<dynamic-port>`. Handshake phải bị từ chối do hostname/IP mismatch. Dùng certificate khác CA để test hostname sẽ không chứng minh được điều gì: client có thể fail ở bước chain validation **trước khi** kiểm tra SAN.

Nếu dự án có security policy cấm TLS versions/ciphers cũ, tạo server chỉ hỗ trợ cấu hình không được phép, assert handshake fail theo policy đó. Không phụ thuộc vào default của từng JDK mà không ghi rõ runtime/version trong báo cáo.

## 10. SNI, ALPN, TLS phiên bản và mTLS

### SNI: đúng server trên cùng địa chỉ IP

Một load balancer có thể phục vụ nhiều DNS names trên cùng IP/port và chọn certificate theo `SNI` trong ClientHello. Nếu test gọi trực tiếp IP hoặc dùng URL không khớp, server có thể chọn default certificate. Vì vậy:

- **Tách** lỗi hostname SAN và lỗi chọn certificate theo SNI.
- Test môi trường có virtual hosts phải có cách map tên DNS test tới server phù hợp, không tắt hostname verification.
- Nếu không có bài test SNI, một HTTPS server chỉ có một certificate không chứng minh khả năng kết nối tới các virtual hosts của provider.

### ALPN: HTTP/1.1 và HTTP/2

TLS handshake có thể thương lượng HTTP/2 bằng ALPN nếu client/server hỗ trợ. Trong HTTP/2, **nhiều streams** có thể dùng chung một connection, nên khái niệm “20 concurrent requests phải mở 20 TCP sockets” là sai.

Một `HttpsServer` JDK chỉ kiểm thử HTTP/1.1 không đủ cho HTTP/2 multiplexing, GOAWAY, flow control hoặc server push policy. Với HTTP/2, dùng server/nginx/Netty hỗ trợ HTTP/2 trong môi trường test và **assert protocol đã negotiated**, rồi kiểm tra streams/concurrency/connection reuse.

### Mutual TLS

Trong mTLS, ngoài xác minh server, client phải trình certificate của chính mình. Cấu hình conceptually:

```text
Client SSLContext:
  - TrustManagers: xác minh server CA + SAN hostname
  - KeyManagers: client private key/certificate để server xác minh

Server SSLContext:
  - KeyManagers: server certificate/private key
  - TrustManagers: CA tin cậy dùng ký client certificate
  - needClientAuth = true
```

Trong JDK `HttpsServer`, có thể cấu hình `HttpsParameters` và `SSLParameters.setNeedClientAuth(true)` để yêu cầu client certificate, cùng server trust managers thích hợp. **Không chỉ bật flag** mà quên nạp client-CA truststore cho server.

Ma trận tối thiểu:

| Client credential | Server validation | Kết quả kỳ vọng |
|---|---|---|
| Certificate hợp lệ đúng client CA | Server cert hợp lệ, hostname khớp | Handshake/HTTP thành công |
| Không gửi client cert | Server bắt buộc mTLS | Handshake thất bại |
| Client cert ký bởi CA không được trust | Server kiểm tra client chain | Handshake thất bại |
| Client cert hết hạn / EKU không hợp lệ | Server enforcing policy | Handshake thất bại |
| Server cert sai SAN | Client vẫn kiểm tra hostname | Handshake thất bại dù client cert đúng |

Không dùng chứng thư production hoặc private key thật để làm test. Nếu mTLS chỉ được áp dụng ở proxy/ingress mà Spring service nằm sau proxy, bài test adapter cần phản ánh **đúng boundary thực tế**, không tự giả định client cert kết thúc ở application.

## 11. Cấu hình Spring `RestClient` trên một transport được kiểm soát

Trong ứng dụng Spring MVC imperative, `RestClient` (Spring Framework 6.1+; thường dùng trong Spring Boot 3.2+) là một HTTP client API thuận tiện. **`RestClient` không tự quyết định mọi chi tiết TCP/TLS/pool**: hành vi cuối phụ thuộc `ClientHttpRequestFactory` và HTTP engine được chọn.

Một cấu hình minh họa dùng `java.net.http.HttpClient` làm transport, tránh việc mỗi lời gọi tạo một transport mới:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import javax.net.ssl.SSLContext;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class InventoryClientConfiguration {

    @Bean("inventoryRestClient")
    RestClient inventoryRestClient(
            RestClient.Builder builder,
            @Qualifier("inventoryTls") SSLContext tls,
            @Value("${inventory.base-url}") String baseUrl) {

        HttpClient transport = HttpClient.newBuilder()
            .sslContext(tls)
            .connectTimeout(Duration.ofMillis(400))
            .followRedirects(HttpClient.Redirect.NEVER)
            .version(HttpClient.Version.HTTP_1_1)
            .build();

        JdkClientHttpRequestFactory requestFactory =
            new JdkClientHttpRequestFactory(transport);
        requestFactory.setReadTimeout(Duration.ofSeconds(2));

        return builder
            .baseUrl(baseUrl)
            .requestFactory(requestFactory)
            .build();
    }
}
```

**Điều kiện:** `inventoryTls` phải là bean `SSLContext` được xây từ truststore/SSL bundle đã phê duyệt; `inventory.base-url` phải là URL đúng provider hoặc HTTPS server test. `JdkClientHttpRequestFactory`/`setReadTimeout(Duration)` dựa trên API Spring hỗ trợ theo phiên bản; nếu dự án dùng release cũ hơn, cần chọn request factory/config đúng phiên bản. Trong Spring Boot mới, SSL bundles có thể giúp quản lý keystore/truststore và áp dụng cho các client integration được hỗ trợ, nhưng phải xác minh request factory cuối cùng thực sự dùng bundle.

### Tại sao phải xác minh request factory sau khi cấu hình?

Nếu project có dependency Apache HttpClient 5, hoặc cấu hình customizer, `RestClient.Builder` có thể được cấu hình theo một transport khác. Đoạn code tự cung cấp `JdkClientHttpRequestFactory` để xác định hành vi cần kiểm tra; không thể lấy kết quả test của JDK transport rồi kết luận Apache/OkHttp/Reactor Netty có **cùng mặc định** về redirect, pooling hoặc timeouts.

### Mỗi provider nên có policy riêng

- Inventory API: trust anchors, connect/response deadline, redirect policy, idempotent GET retries phù hợp.
- Payment API: không auto-follow cross-origin redirect cho POST có credential; policy chặt hơn về mTLS/idempotency.
- Public metadata API: có thể cho same-origin 301/308 đã được contract hóa, nhưng vẫn phải kiểm tra HTTPS downgrade.

Không cấu hình JVM-wide `javax.net.ssl.trustStore` để thay trust policy của tất cả outbound connections khi chỉ một provider cần custom CA, trừ khi đó là quyết định kiến trúc có lý do và được kiểm thử trên tất cả clients.

### RestClient xử lý error response khác transport failure

Một response `503 Service Unavailable` là **HTTP response hợp lệ về mặt transport**: TLS có thể đã thành công, server trả status/body và client phải map theo contract. Lỗi `SSLHandshakeException`, `ConnectException`, timeout hoặc connection reset là **transport failures**: chưa chắc provider đã nhận/xử lý request. Chúng cần phân loại khác nhau, đặc biệt khi quyết định retry mutating requests.

## 12. Certificate rotation và các kết nối đã được giữ lại

Khi server thay certificate:

1. **Connection TLS đang tồn tại** đã handshake với certificate cũ; request mới trên connection ấy có thể **không thực hiện lại handshake** ngay.
2. Khi cần kết nối mới, client phải trust certificate/CA mới và xác minh SAN tương ứng.
3. Client có `SSLContext` được nạp từ truststore cũ không mặc nhiên **reload file** khi file được thay trên đĩa. Nhiều implementations cần tái tạo SSL context/transport hoặc dùng cơ chế reload được hỗ trợ.
4. Nếu mTLS client certificate hết hạn/được rotate, pooled connection cũ có thể che việc kết nối mới sẽ thất bại.

Do đó, test chỉ gửi liên tiếp hai requests trên một connection còn sống **không đủ chứng minh** certificate rotation đã được áp dụng. Một test rotation cần:

- Warm connection bằng certificate A và chứng minh request đầu thành công.
- Rotate server sang certificate B theo quy trình test.
- Buộc dùng **connection TLS mới** hoặc đợi connection cũ đóng theo policy.
- Nếu B được CA hiện tại trust, kỳ vọng handshake mới thành công; nếu B không trust, kỳ vọng bị từ chối.
- Nếu client trust material thay đổi, kích hoạt cơ chế reload/recreate client đúng thiết kế và quan sát kết quả.

Kết nối được giữ lại không phải bằng chứng trust validation bị bỏ qua; nó có thể chỉ là **không có handshake mới**. Phải đo giai đoạn mình muốn chứng minh.

## 13. Redirect không đơn giản là “trả 302 rồi client tự chuyển”

`3xx` là một HTTP response có thể mang header `Location` để hướng client tới URI khác. Status khác nhau có ảnh hưởng tới method/body:

| Status | Ý nghĩa phổ biến | Hành vi method/body cần test |
|---|---|---|
| `301 Moved Permanently` | Resource chuyển lâu dài | Client có thể rewrite POST sang GET theo lịch sử; đừng suy cùng hành vi ở mọi library |
| `302 Found` | Resource chuyển tạm thời | Nhiều clients rewrite POST sang GET; cần kiểm tra implementation thực |
| `303 See Other` | Theo dõi một URI khác | Thường chuyển thành GET (trừ HEAD), không resend nguyên POST body |
| `307 Temporary Redirect` | Chuyển tạm thời, giữ method | Client follow phải giữ method và body theo semantics |
| `308 Permanent Redirect` | Chuyển lâu dài, giữ method | Client follow phải giữ method và body theo semantics |

**Một client có thể được cấu hình không tự follow redirect.** Khi đó việc nhận `307` ở caller là hành vi đúng. Test phải xuất phát từ hợp đồng provider và redirect policy của adapter, không ép `3xx` luôn trở thành `200`.

### Cẩn trọng với POST có side effect

Nếu một payment API POST sang `/payments` và trả `307` trỏ sang server khác, client có thể **gửi lại body** đến destination khi follow. Điều này có thể làm lộ credential hoặc tạo mutation trùng nếu provider/route có lỗi. Với `301/302`, việc một thư viện tự đổi sang GET có thể làm mất body và thay đổi ý nghĩa nghiệp vụ.

Đối với các mutation quan trọng, **mặc định không tự follow** khi chưa có chính sách rõ về allowed targets, method preservation và idempotency. Với một GET đọc dữ liệu công khai, same-origin redirect có thể được chấp nhận khi có giới hạn.

### `Location` là URI tương đối hoặc tuyệt đối

```http
HTTP/1.1 307 Temporary Redirect
Location: /v2/inventory/BOOK-001
```

```http
HTTP/1.1 302 Found
Location: https://inventory-secondary.example.test/v1/items/BOOK-001
```

URI tương đối được resolve dựa trên URI của request hiện tại. URI bắt đầu bằng `//attacker.example.test/path` thay đổi authority dù không ghi rõ scheme; code không được coi nó là “path tương đối an toàn” chỉ vì không có tiền tố `http://`.

## 14. Redirect policy là một ranh giới bảo mật

Một redirect không được kiểm soát có thể gây:

- **Lộ `Authorization`, cookies hoặc signed headers** nếu request đi sang origin khác và client forwarding rules không phù hợp.
- **HTTPS downgrade** sang HTTP plaintext, làm mất bảo vệ transport.
- **SSRF** nếu provider hoặc dữ liệu người dùng có thể dẫn client tới địa chỉ nội bộ, metadata service, loopback hoặc các endpoint không được phép.
- **Redirect loop/chain không giới hạn** làm vượt request deadline hoặc tốn connections.
- **Thay method/body** của POST/PUT không đúng hợp đồng, gây duplicate/unsafe mutation.
- **Proxy bypass hoặc sai trust policy** khi redirect tới host khác.

Không nên tin rằng mọi library tự xóa header nhạy cảm khi cross-origin; xác minh bằng test trên **client version đang dùng**. Nếu không cần redirect, cách đơn giản và rõ nhất là cấu hình `NEVER` và xử lý `3xx` như một response cần quyết định.

### Mẫu same-origin redirect policy cho GET

Đoạn code sau chỉ cho phép HTTPS cùng scheme, host, effective port với URI trước đó; nó từ chối userinfo và target khác origin:

```java
import java.net.URI;

final class RedirectPolicy {
    private RedirectPolicy() {}

    private static int effectiveHttpsPort(URI uri) {
        return uri.getPort() == -1 ? 443 : uri.getPort();
    }

    static URI requireSameHttpsOrigin(URI from, String location) {
        URI to = from.resolve(URI.create(location)).normalize();

        if (!"https".equalsIgnoreCase(from.getScheme()) ||
            !"https".equalsIgnoreCase(to.getScheme()) ||
            from.getHost() == null || to.getHost() == null ||
            from.getUserInfo() != null || to.getUserInfo() != null ||
            !from.getHost().equalsIgnoreCase(to.getHost()) ||
            effectiveHttpsPort(from) != effectiveHttpsPort(to)) {
            throw new IllegalArgumentException(
                "Redirect target is outside approved HTTPS origin");
        }
        return to;
    }
}
```

**Giới hạn:** đây là một helper minh họa cho **same-origin GET**, chưa phải một bộ chống SSRF hoàn chỉnh. Với client có thể gọi URL từ input không tin cậy, cần validate endpoint ban đầu, DNS resolution/IP ranges, proxy policy, URL encoding, userinfo, credentials và kết nối thực tế. Không tin một hostname cho mọi mục đích chỉ vì nó có cùng hậu tố; so sánh host bằng phép kiểm tra rõ ràng.

### Redirect thủ công với hop limit và cycle detection

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.HashSet;
import java.util.Set;

static HttpResponse<String> sendSameOriginGet(
        HttpClient client, URI first)
        throws IOException, InterruptedException {
    URI current = first;
    Set<URI> seen = new HashSet<>();

    for (int hop = 0; hop <= 3; hop++) {
        if (!seen.add(current)) {
            throw new IllegalStateException("Redirect loop: " + current);
        }
        var req = HttpRequest.newBuilder(current)
            .timeout(Duration.ofSeconds(2))
            .GET().build();
        var response = client.send(
            req, HttpResponse.BodyHandlers.ofString());
        int status = response.statusCode();

        if (status < 300 || status >= 400) {
            return response;
        }
        String location = response.headers()
            .firstValue("Location")
            .orElseThrow(() -> new IllegalStateException(
                "3xx response without Location"));
        if (hop == 3) {
            throw new IllegalStateException("Too many redirects");
        }
        current = RedirectPolicy.requireSameHttpsOrigin(
            current, location);
    }
    throw new IllegalStateException("Unexpected redirect state");
}
```

Đoạn code nhận mọi `3xx` làm redirect candidate; trong code production, nên chỉ follow **các status được hợp đồng cho phép** (ví dụ 301, 302, 303, 307, 308) và xử lý riêng `304 Not Modified` hoặc `300 Multiple Choices`. Khi dùng cho client nghiệp vụ, timeout **mỗi hop** chưa bảo đảm deadline tổng, vì ba hops có thể tiêu tốn nhiều lần budget. Cần một overall deadline theo `Clock`/monotonic time và quy tắc giới hạn body/headers.

Quan trọng: hàm trên **chỉ GET**; không sử dụng để tự động replay mutating POST. Khi cho phép POST redirect theo hợp đồng, cần case cụ thể cho `307/308` giữ body và chính sách idempotency.

## 15. Kiểm thử redirect trên HTTPS server thật

Để kiểm tra HTTP redirect, response phải xuất phát từ một **server thật**. Một Mockito mock trả `307` cho service không chứng minh client có gửi request thứ hai, có giữ method/body hay có làm lộ headers.

### Thêm hai routes vào HTTPS fixture

Trong hàm `LocalHttpsFixture.start()` ở mục 8, có thể bổ sung **trước lệnh `server.start()`**:

```java
// GET hoặc POST /move307 sẽ trả Location tương đối.
server.createContext("/move307", exchange -> {
    exchange.getResponseHeaders().set("Location", "/target");
    exchange.sendResponseHeaders(307, -1);
    exchange.close();
});

// Destination thực sự đọc method/body từ HTTP request thứ hai.
server.createContext("/target", exchange -> {
    String method = exchange.getRequestMethod();
    String requestBody = new String(
        exchange.getRequestBody().readAllBytes(),
        StandardCharsets.UTF_8);
    String result = method + "|" + requestBody;
    byte[] bytes = result.getBytes(StandardCharsets.UTF_8);
    exchange.sendResponseHeaders(200, bytes.length);
    try (var out = exchange.getResponseBody()) {
        out.write(bytes);
    }
});
```

Đoạn trên là **phần mở rộng** của HTTPS server test, không phải source file độc lập. Khi tích hợp, cần đảm bảo local certificate SAN/truststore ở các mục trước và import `StandardCharsets`.

### JDK client `Redirect.NEVER`: không gửi request thứ hai

```java
HttpClient noRedirect = HttpClient.newBuilder()
    .sslContext(TestTls.clientContext(
        "tls/client-truststore.p12",
        "changeit".toCharArray()))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest request = HttpRequest.newBuilder(
        server.uri("/move307"))
    .timeout(Duration.ofSeconds(2))
    .POST(HttpRequest.BodyPublishers.ofString("order=123"))
    .build();

HttpResponse<String> first = noRedirect.send(
    request, HttpResponse.BodyHandlers.ofString());
assertThat(first.statusCode()).isEqualTo(307);
assertThat(first.headers().firstValue("Location"))
    .contains("/target");
```

**Đã chứng minh:** HTTP client thực sự nhận response `307` và `Location` qua TLS; policy `NEVER` không tự follow. Muốn chứng minh `/target` không bị gọi, thêm một **request counter trên server** và assert bằng 0; không chỉ nhìn status vì một server misconfiguration khác có thể trả `307` ở bước sau.

### JDK client `Redirect.NORMAL`: 307 giữ method/body

```java
HttpClient follow = HttpClient.newBuilder()
    .sslContext(TestTls.clientContext(
        "tls/client-truststore.p12",
        "changeit".toCharArray()))
    .followRedirects(HttpClient.Redirect.NORMAL)
    .build();

HttpResponse<String> result = follow.send(
    request, HttpResponse.BodyHandlers.ofString());
assertThat(result.statusCode()).isEqualTo(200);
assertThat(result.body()).isEqualTo("POST|order=123");
```

**Đã chứng minh:** với JDK HTTP client/version/config đang test, `307` same-origin HTTPS dẫn tới request thứ hai giữ method/body. Bài này không tự chứng minh rằng Apache HttpClient 5, Spring `RestTemplate` với một factory khác hoặc WebClient Reactor Netty có cùng policy.

### Ma trận redirect nên có

| Scenario | Response nguồn | Oracle bắt buộc |
|---|---|---|
| Relative Location | `307 Location: /target` | Đúng origin/path, POST/body giữ nguyên khi follow được phép |
| `303` sau POST | `303 Location: /result` | GET tới result nếu contract/client policy cho follow |
| `301/302` POST | Method có thể bị đổi theo transport | Ghi nhận behavior cụ thể, không suy từ `307` |
| Cross-origin | `302` sang host/port khác | Không lộ Authorization/cookies; reject nếu không allowlist |
| HTTPS → HTTP | `302 Location: http://...` | Không có downgrade khi policy cấm |
| Redirect loop | A → B → A | Dừng sau hop limit/cycle; không treo |
| Missing Location | `302` không có Location | Lỗi có kiểm soát, không tự gọi URL ngẫu nhiên |
| Redirect sang endpoint nội bộ | `Location` dùng IP/private/internal | SSRF policy từ chối nếu ngoài allowlist |
| Body không thể replay | `307` + streaming request body | Không tự resend nếu publisher không replayable; lỗi/cách xử lý rõ |

## 16. Redirect và bearer token: kiểm chứng request đến destination

Đối với một client có `Authorization: Bearer ...`, điều cần đo là **server đích có nhận header không**, không chỉ xem client trả status nào. Một setup test tốt gồm:

1. HTTPS server A trả `302` hoặc `307` với `Location` tới server B ở cổng động khác.
2. Server B ghi nhận method, path và các **tên headers** cùng một marker synthetic, không giữ token thật.
3. Client dùng redirect policy hiện tại và gửi request có test bearer token `integration-token`.
4. Nếu policy cấm cross-origin, assert client **không gửi request B**.
5. Nếu có business case cho cross-origin redirect, assert chính xác credentials nào được bỏ/tạo lại theo allowlist; không mặc định chuyển mọi headers.

**Origin** gồm scheme, hostname và effective port. Hai endpoints cùng hostname nhưng khác port là **khác origin**. Trong CI, hai HTTPS servers cùng bind `127.0.0.1` nhưng ở hai dynamic ports đủ để test chính sách same-origin theo port.

Khi redirect xảy ra trước khi caller kiểm tra `Location`, ví dụ dùng một client auto-follow không qua application policy, một whitelist kiểm tra **chỉ URL ban đầu** sẽ không đủ. Cần tích hợp policy ở đúng tầng transport hoặc tắt auto-follow và xử lý thủ công.

### Tránh vô tình sửa “lỗi test” bằng cách nới security

Nếu provider staging trả redirect tới một endpoint ngoài allowlist, test nên **FAIL với thông tin target đã được làm sạch**, để nhóm xác nhận contract. Không tự thêm wildcard host, bật `Redirect.ALWAYS` hoặc tắt TLS validation chỉ để request hoàn tất.

## 17. HTTP/1.1 connection reuse thực sự là gì?

Với HTTP/1.1, client và server có thể giữ một TCP connection sau một request và dùng lại cho request tiếp theo. Điều này giúp giảm chi phí TCP/TLS handshake và latency. Một số điểm cần nhớ:

- HTTP/1.1 mặc định hỗ trợ **persistent connections** trừ khi một bên đóng; không cần hiểu `Connection: keep-alive` như hợp đồng đảm bảo 100% reuse.
- Connection chỉ được reuse khi **route, proxy, TLS identity, protocol và state** cho phép. Hai hostname khác nhau không mặc nhiên chung một connection.
- Response body cần được **đọc hết hoặc đóng đúng API**; bỏ quên `InputStream` làm socket không trở về pool trong nhiều client implementations.
- Server có thể đóng connection sau idle timeout, `Connection: close`, restart hoặc lỗi mạng.
- Client có thể giữ **nhiều connections** theo concurrency/pool limit; reuse không đồng nghĩa “chỉ một connection cho cả ứng dụng”.
- Với HTTP/2, một connection có thể có nhiều concurrent streams; số requests không tỷ lệ 1:1 với số TCP sockets.

```mermaid
sequenceDiagram
    participant App as Application
    participant Pool as Shared HTTP client / pool
    participant Inv as HTTPS Inventory
    App->>Pool: Request A
    Pool->>Inv: TCP + TLS handshake (connection #1)
    Pool->>Inv: HTTP/1.1 GET A
    Inv-->>Pool: 200 + body (connection vẫn mở)
    Pool-->>App: Đọc hết body, trả connection về pool
    App->>Pool: Request B cùng origin
    Pool->>Inv: HTTP/1.1 GET B trên connection #1
    Inv-->>Pool: 200 + body
    Pool-->>App: Trả connection về pool
```

Không nên tạo mới `HttpClient`/`RestClient`/Apache `CloseableHttpClient` ở mỗi request rồi kỳ vọng pooling có tác dụng. Tùy transport, việc tạo client mới có thể kéo theo executor, DNS cache, pool và TLS session riêng. Cách thông thường là quản lý client hoặc underlying connection manager **theo bean lifecycle**, dùng chung hợp lý theo provider/security policy và đóng khi application context kết thúc.

### Connection reuse khác TLS session resumption

Nếu một TCP connection mới được mở nhưng TLS session resumption giảm thời gian bắt tay, điều đó **không phải** dùng lại cùng TCP socket. Test đo số TLS full handshakes chưa tự chứng minh reuse connection; test đếm số TCP accept cũng chưa khẳng định session cache hay client authentication rotation.

### Connection reuse làm kết quả TLS test bị nhiễu như thế nào?

Một certificate bị thay trên server sau request A có thể chưa được client kiểm tra ở request B nếu B dùng **connection đã handshake từ trước**. Để test certificate mới, phải tạo điều kiện bắt buộc **TLS handshake mới**, không chỉ gọi cùng URL lần nữa.

## 18. Pooling và giới hạn tài nguyên

Một HTTP client có thể có giới hạn tổng connections, giới hạn per-route, idle eviction, connection lifetime, pending acquisition queue và các timeouts. **Tên cấu hình/semantics tùy transport**; đừng giả định JDK HttpClient, Apache HttpClient 5, Reactor Netty và OkHttp đều có cùng tuning knobs.

| Tham số | Kiểm soát | Rủi ro khi sai |
|---|---|---|
| Max total connections | Tổng sockets đang quản lý | Quá thấp gây queue; quá cao gây cạn file descriptors/upstream load |
| Max per route/host | Concurrent connections tới một provider | Bottleneck hoặc gây quá tải provider |
| Acquire/pending timeout | Chờ connection rảnh trong pool | Request chờ vô hạn hoặc trả lỗi chậm |
| Connect timeout | Thời gian tạo TCP/proxy connection | Hang khi provider không reachable |
| Response/read timeout | Chờ headers/body theo transport | Provider treo giữ thread/connection |
| Max idle time | Bao lâu giữ connection không dùng | Stale sockets và memory/FD leak |
| Max connection lifetime | Tuổi socket trong pool | Connection sống quá lâu qua server rotate |
| Validate after inactivity | Phát hiện connection stale trước reuse ở clients hỗ trợ | Request đầu sau idle bị reset |
| TLS session cache | Tối ưu handshake trên connection mới | Có thể che một số thay đổi về certificate nếu test không đo đúng |
| HTTP/2 max streams | Concurrent streams trên một connection | Queuing/GOAWAY hoặc bottleneck không giống HTTP/1.1 |

**Không phải tất cả các knob trên đều được JDK HTTP Client expose qua public builder.** Khi cần per-route pool limits, leased/pending metrics và eviction policy cụ thể, một transport như Apache HttpClient 5 có thể thuận tiện hơn; khi đổi transport phải chạy lại các tests về redirect/TLS/response handling.

### Pooling không tự giải quyết quá tải

Nếu một service có 200 concurrent requests nhưng max per-route là 10, 190 requests có thể chờ trong queue. Pool bảo vệ số sockets nhưng **không bảo đảm caller được phản hồi trước deadline**. Nên đặt queue/acquire timeout, concurrency budget, retries/breaker và load shedding dựa trên SLO.

## 19. Cấu hình và quan sát connection pool với Apache HttpClient 5

Spring `RestClient` có thể sử dụng Apache HttpClient 5 thông qua `HttpComponentsClientHttpRequestFactory`. Khác với một mock `InventoryClient`, cách này giữ HTTP transport thật và cho phép đọc số connections **leased/available/pending** từ pooling manager.

### Mã minh họa quản lý pool theo vòng đời

```java
import java.net.URI;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.pool.PoolStats;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

PoolingHttpClientConnectionManager pool =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setMaxConnTotal(8)
        .setMaxConnPerRoute(2)
        .build();

try (CloseableHttpClient apache = HttpClients.custom()
        .setConnectionManager(pool)
        .build()) {
    RestClient client = RestClient.builder()
        .requestFactory(
            new HttpComponentsClientHttpRequestFactory(apache))
        .build();

    URI health = URI.create(
        "http://127.0.0.1:" + localHttpPort + "/health");
    for (int i = 0; i < 3; i++) {
        String result = client.get()
            .uri(health)
            .retrieve()
            .body(String.class);
        assertThat(result).isEqualTo("healthy");
    }

    PoolStats stats = pool.getTotalStats();
    assertThat(stats.getLeased()).isZero();
    // Với server HTTP/1.1 giữ connection và body đã đọc hết,
    // có thể kiểm tra stats.getAvailable() >= 1.
}
```

**Điều kiện:** đây là snippet cần JUnit/AssertJ imports, Apache HttpClient **5.x**, Spring Framework hỗ trợ `HttpComponentsClientHttpRequestFactory` và một local HTTP server có body `healthy`; `localHttpPort` được cấp động. Kết nối **HTTP plaintext chỉ dùng để đo pooling**, không được coi là bằng chứng TLS. Với HTTPS pooling, phải cấu hình TLS trust/hostname đúng trên Apache connection manager và kiểm tra riêng.

Trong ví dụ, closing `CloseableHttpClient` sau scope giúp giải phóng pool. Trong Spring Boot production, `CloseableHttpClient` thường là **singleton bean có lifecycle shutdown** thay vì tạo một instance mỗi method. Nếu đo `getAvailable()`, cần kiểm soát server keep-alive; server chủ động đóng thì available có thể là 0 dù client hoạt động đúng.

### Có đo được TCP reuse không?

Trong test server HTTP/1.1 đơn giản, handler có thể ghi `exchange.getRemoteAddress().getPort()` theo các requests. Hai requests được server quan sát trên **cùng remote TCP port** trong cùng thời gian sống là bằng chứng hỗ trợ việc reuse socket. Tuy nhiên:

- Một client có thể hợp lệ mở connection mới nếu server đóng hoặc hết idle time.
- Proxy/NAT có thể làm quan sát remote port không còn phản ánh trực tiếp socket của client.
- HTTP/2 streams có thể chia sẻ connection nhưng server test `HttpsServer` không đại diện cho HTTP/2.
- Các metrics pool `leased`, `available` và số server accepts đo các thứ khác nhau; cần dùng đúng oracle.

Một bài test đặt mục tiêu **pool reuse dưới server keep-alive ổn định** có thể assert ≤ một số connects đã được chấp nhận. Một bài API contract thông thường không nên fail chỉ vì port TCP thay đổi khi client/server vẫn đáp ứng đúng hợp đồng.

### Test connection leak

Kịch bản có giá trị:

1. Server trả response có body đủ lớn; client gọi nhiều lần, kể cả response lỗi.
2. Test luôn **consume/close response body**, hoặc chủ động cancel khi timeout.
3. Sau khi requests hoàn tất, assert `leased` trở về 0 trong thời hạn; không để stream đang mở.
4. Kiểm tra các requests sau vẫn hoạt động khi pool max per route thấp.

Với raw Java `HttpClient` sử dụng `BodyHandlers.ofInputStream()`, caller phải đóng body stream. Với `BodyHandlers.ofString()`, body được đọc hoàn chỉnh trước khi trả response, phù hợp để kiểm tra reuse trong ví dụ nhỏ. Với WebClient reactive, cần consume/release body theo cơ chế Reactor Netty và tránh subscribe/bỏ kết quả mà không xử lý lifecycle.

## 20. Pool saturation, stale connection và HTTP/2

### Pool saturation

Giả sử pool max per route 2, server xử lý mỗi request trong 1 giây, còn client gửi 10 requests đồng thời. Có thể xảy ra:

- Hai requests giữ connections đang leased.
- Tám requests chờ trong queue.
- Một số requests hết acquire/request deadline và fail có kiểm soát.

Nếu test chỉ đo `status=200` cho một request, nó không phát hiện overload. Integration test cần ghi nhận pending, leased, thời gian chờ, response status và policy load shedding theo acceptance criteria.

### Stale pooled connection sau idle

Server có thể đóng idle socket mà client chưa phát hiện. Request kế tiếp gặp `Connection reset` hoặc cần mở socket mới; client có thể retry **nếu an toàn** và transport hỗ trợ. Một test thực dụng:

1. Warm connection và xác nhận request đầu thành công.
2. Server chủ động đóng connection hoặc inject reset trên route.
3. Gửi request thứ hai trên client được reuse (không tạo client mới).
4. Quan sát retry/reconnect bounded; với GET có thể mong đợi thành công sau reconnect theo policy, với POST không tự replay không kiểm soát.
5. Kiểm tra pool không giữ leased connections bị rò rỉ sau failure.

Để đảm bảo test đánh đúng **stale reuse**, phải chắc chắn connection đã được giữ trong pool trước khi server đóng; nếu server luôn `Connection: close`, test đó chỉ đo tạo kết nối mới.

### HTTP/2 multiplexing

Với HTTP/2, một connection có thể phục vụ nhiều requests đồng thời dưới dạng streams. Các phép đo HTTP/1.1 “max per-route = số requests concurrent” không còn tương đương. Hãy kiểm tra:

- ALPN negotiated `h2` thật sự, không âm thầm fallback HTTP/1.1.
- Concurrency của streams trên một hoặc nhiều connections, theo client/server settings.
- Request cancellation, GOAWAY, stream reset và connection-level failure.
- Timeout và retry đúng với tình trạng stream vs whole connection.

Nếu API dùng HTTP/1.1 ở production, không cần ép HTTP/2 chỉ vì thư viện hỗ trợ; chọn protocol theo kiến trúc và kiểm chứng đúng thứ đang vận hành.

## 21. Timeout budget cho một lời gọi tới dịch vụ ngoài

Một request đi qua Spring MVC có thể gọi Inventory qua HTTPS, PostgreSQL và gửi outbox. Muốn client nhận response trong hạn định, cần tính **tổng thời gian** thay vì đặt timeout ở một tầng.

Ví dụ budget giả định 1.200 ms:

```text
Total API budget:                        1,200 ms
  Request validation + routing:             80 ms
  DNS / connect / TLS:                     250 ms
  Inventory response:                      400 ms
  PostgreSQL transaction:                  300 ms
  Serialize / safety margin:               170 ms
```

Đây chỉ là **ví dụ số**, không phải SLO mặc định. Nếu client follow 3 redirects và mỗi request được cấp `timeout=2s`, tổng request có thể vượt budget 1.200 ms nhiều lần. Nếu retry thêm, tình hình còn nặng hơn.

### Tách từng loại timeout

| Timeout/failure | Khi xảy ra | Điều cần kiểm tra |
|---|---|---|
| DNS failure/timeout | Không resolve host | Lỗi có kiểm soát, không tự retry vô hạn |
| Connect timeout | TCP/proxy không kết nối được | Bounded failure trước deadline |
| TLS handshake timeout | TCP mở nhưng TLS không hoàn tất | Cấu hình transport có hạn định, xử lý tài nguyên |
| Read/response timeout | Server nhận request nhưng trì hoãn headers/body | Không giữ thread/connection vô hạn |
| Pool acquisition timeout | Không có connection rảnh | Fail fast/load-shed hoặc bounded queue |
| Redirect chain timeout | Nhiều hops tiêu tốn thời gian | Overall deadline không bị reset qua từng hop |
| Total request timeout | Toàn lời gọi vượt deadline | Không có retry ngoài thời gian còn lại |

**Điểm dễ bị bỏ sót:** `connectTimeout` trong Java client không phải `readTimeout`; một request trên connection reuse có thể không tạo TCP mới. Với Spring `RestClient`, cần xác nhận `JdkClientHttpRequestFactory.setReadTimeout(...)` hoặc API tương đương của transport đã được cấu hình theo version thực tế.

### Test server chậm phải đo ranh giới thực

Cho HTTPS test server nhận request rồi **trì hoãn response**, trong khi client có timeout hữu hạn. Một cách có thể lặp lại:

- Server handler báo `CountDownLatch` khi request đã tới, sau đó chờ một latch khác hoặc delay có kiểm soát.
- JUnit gửi request bằng `Future`, chờ xác nhận handler đã nhận request trước khi quan sát timeout.
- Assert exception có nguyên nhân `HttpTimeoutException`/response timeout phù hợp transport và thời gian toàn lời gọi không vượt budget có tolerance CI hợp lý.
- Trong `finally`, mở latch và đóng response/server đúng lifecycle để không treo worker.

Chỉ cho test thread `Thread.sleep(1000)` không làm provider chậm đi. Và một `503` do server trả là response HTTP **khác** với transport timeout; hãy test riêng.

## 22. Retry + redirect + connection reset: nguy cơ gọi trùng

Một client có thể không biết provider đã xử lý request trước khi kết nối bị reset. Xét POST tạo một charge:

```mermaid
sequenceDiagram
    participant A as Payment client
    participant P as Payment provider
    A->>P: POST /charges, idempotency-key K
    P->>P: Ghi charge thành công
    P--xA: TCP reset trước khi response tới client
    Note over A: Không biết provider đã commit hay chưa
    A->>P: Retry POST với cùng K theo policy
    P-->>A: Trả lại charge cũ / cùng kết quả
```

**Không được** suy từ `IOException` rằng provider chưa nhận request. Với mutation có side effect, retry chỉ nên diễn ra khi idempotency được hỗ trợ, request body replayable, server có khả năng deduplicate và client giữ **cùng idempotency key** theo một operation.

| Loại request | Retry thường an toàn? | Điều kiện |
|---|---|---|
| GET đọc dữ liệu | Thường có thể, có giới hạn | Không có side effect ẩn, deadline và rate limit |
| PUT idempotent theo hợp đồng | Có thể, có giới hạn | Thực hiện lại cùng state và conditional headers phù hợp |
| DELETE | Tùy contract/status | Xử lý 404/204 và tác dụng phụ phụ thuộc |
| POST tạo resource | **Không mặc định** | Idempotency key/durable server deduplication |
| POST qua 307/308 | Cẩn trọng | Body/method/credentials preserved theo policy, destination approved |
| TLS certificate validation error | Không nên tự retry mù | Cần sửa trust/identity/config hoặc rotation policy có kiểm soát |

### Retry-After và circuit breaker

Server có thể trả `429` hoặc `503` với `Retry-After`. Một client cần giới hạn retries/backoff, tôn trọng deadline tổng và phân biệt status nào theo provider contract có thể retry. Circuit breaker có thể tránh gọi provider đang down nhưng không tự bảo đảm một fallback đúng nghiệp vụ. Test nên kiểm chứng *số attempts*, *request IDs* và *side effects*, không chỉ xem response cuối thành công.

## 23. Proxy, DNS, NAT và các vùng mạng

Một HTTP client trong JVM test và một HTTP client chạy trong application **container** có thể cần URL khác nhau.

| Client đang ở đâu? | HTTPS server ở đâu? | Endpoint cần dùng |
|---|---|---|
| JVM test trên host | JDK `HttpsServer` cùng host | `https://127.0.0.1:<dynamic-port>` với SAN IP đúng |
| Spring Boot chạy trên host | WireMock/Testcontainers HTTPS server | `server.getHost()` + `server.getMappedPort(...)` hoặc URL do API server trả |
| Spring Boot trong Docker network | HTTPS container cùng Docker network | Network alias + **internal port**, certificate SAN cho tên alias |
| Spring Boot qua corporate proxy | Provider external | Proxy settings, HTTPS CONNECT, trust rules phù hợp |
| CI runner bị chặn outbound | Provider staging | Bài unit/HTTP local có thể chạy; live integration pipeline riêng |

**Không nhầm `localhost` trong container với host/Redis/PostgreSQL container khác.** Khi client kết nối tới `https://inventory-mock:8443` trong Docker network, certificate cần được cấp cho `inventory-mock` (SAN DNS) hoặc một DNS name thích hợp; certificate có SAN chỉ cho `127.0.0.1` sẽ bị hostname mismatch, dù routing container đúng.

### HTTP CONNECT qua proxy

Với một HTTPS URL, client có thể phải gửi `CONNECT host:port` tới HTTP proxy để tạo tunnel, rồi thực hiện TLS bên trong tunnel. Test chỉ dùng HTTPS local server **trực tiếp** không chứng minh proxy authentication, allowed destinations, DNS resolution tại proxy hoặc connection reuse qua proxy. Nếu kiến trúc production bắt buộc proxy, cần integration scenario có một test proxy thực và xác định chính sách TLS inspection/CA tương ứng.

### DNS thay đổi qua deployment

Connection pool có thể giữ socket tới một địa chỉ IP cũ dù DNS đã đổi. Test “thay DNS record rồi gọi lại” không đủ nếu client tái sử dụng connection; phải xác định thời điểm connection mới được mở và client resolver/TTL policy. Với một test địa chỉ IP local, **không** suy ra đã kiểm chứng DNS failover của provider thực.

## 24. Kết hợp TLS client thật với Orders API và PostgreSQL

Để chứng minh Spring Boot **thực sự dùng HTTPS adapter đã cấu hình**, có thể viết một integration scenario qua:

```mermaid
flowchart LR
    JT["JUnit TestRestTemplate"] -->|"HTTP tới RANDOM_PORT"| API["Orders Spring MVC"]
    API --> S["OrderService thật"]
    S --> I["InventoryClient / RestClient thật"]
    I -->|"TLS được xác minh"| H["HTTPS server test"]
    S --> R["OrderRepository thật"]
    R --> P[("PostgreSQL Testcontainers")]
    S --> O[("Outbox table")]
```

Với setup này, Inventory **provider production** được thay bởi HTTPS server do test sở hữu, nhưng Spring adapter, TLS trust/hostname logic, HTTP method/headers và business service vẫn là thật. Lợi ích so với `@MockitoBean InventoryClient` là test sẽ fail nếu certificate không được trust, base URL sai, redirect policy sai hoặc client không thể decode provider response.

### Bổ sung endpoint vào local HTTPS server

Trong `LocalHttpsFixture.start()` trước `server.start()`, bổ sung một handler giả lập provider:

```java
server.createContext("/api/inventory/", exchange -> {
    String path = exchange.getRequestURI().getPath();
    boolean correctMethod = "GET".equals(
        exchange.getRequestMethod());
    boolean hasSku = path.length() >
        "/api/inventory/".length();

    if (!correctMethod || !hasSku) {
        exchange.sendResponseHeaders(400, -1);
        exchange.close();
        return;
    }
    byte[] json = "{\"available\":true}".getBytes(
        StandardCharsets.UTF_8);
    exchange.getResponseHeaders().set(
        "Content-Type", "application/json");
    exchange.sendResponseHeaders(200, json.length);
    try (var body = exchange.getResponseBody()) {
        body.write(json);
    }
});
```

Nếu mục tiêu bao gồm header `Authorization`/correlation ID, handler nên **ghi nhận và assert** đúng header synthetic đã gửi; không hard-code provider luôn cho phép mọi request rồi tuyên bố đã kiểm chứng auth.

### Cấu hình endpoint động qua Spring TestContext

Giả định project có `POST /orders`, `OrderService`, `InventoryClient` dùng bean `inventoryRestClient`, migration tạo bảng `orders` và `outbox_events`. Khung test:

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import java.util.Map;
import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrdersInventoryTlsIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    static final LocalHttpsFixture inventoryHttps;

    static {
        try {
            inventoryHttps = LocalHttpsFixture.start();
        } catch (Exception e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    @DynamicPropertySource
    static void endpoints(DynamicPropertyRegistry p) {
        p.add("spring.datasource.url", postgres::getJdbcUrl);
        p.add("spring.datasource.username", postgres::getUsername);
        p.add("spring.datasource.password", postgres::getPassword);
        p.add("inventory.base-url", () ->
            inventoryHttps.uri("/").toString());
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void ordersApiCallsHttpsInventoryAndCommits() {
        String requestId = "it-" + UUID.randomUUID();
        String sku = "BOOK-001"; // Cần fixture DB đã commit phù hợp.

        ResponseEntity<JsonNode> response = http.postForEntity(
            "/orders",
            Map.of("requestId", requestId,
                   "sku", sku, "quantity", 2),
            JsonNode.class);

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId = UUID.fromString(
            response.getBody().path("orderId").asText());

        Long saved = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders " +
            "WHERE id = ? AND request_id = ?",
            Long.class, orderId, requestId);
        Long outbox = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = ?",
            Long.class, orderId, "OrderCreated");

        assertThat(saved).isEqualTo(1L);
        assertThat(outbox).isEqualTo(1L);
    }

    @AfterAll
    static void closeLocalTlsServer() {
        inventoryHttps.close();
    }
}
```

**Tiền điều kiện và giới hạn:** đây là khung code để học, **chưa được compile/chạy** trong repository cụ thể. Cần application classes, DTO, DB migrations và **fixture SKU đã commit** đúng schema; đoạn code chưa tạo fixture `BOOK-001` và không giả định bảng Products có thể seed bằng SQL cố định. Cần bean `inventoryTls` trỏ tới đúng truststore test, server certificate SAN IP `127.0.0.1`, cùng Spring/JUnit/Jackson/JDBC/AssertJ/Testcontainers runtime.

Vì `@SpringBootTest(RANDOM_PORT)` xử lý HTTP trên server thread, **không đặt `@Transactional` trên test để hy vọng rollback các rows server đã commit**. Cần request ID duy nhất, cleanup theo scenario hoặc PostgreSQL container riêng; với một test class dùng container class-scoped, `@DirtiesContext` tránh cache context dùng lại endpoint đã dừng.

### Bằng chứng và khoảng trống

| Quan sát | Kết luận chính xác |
|---|---|
| API trả `201` từ server cổng động | HTTP request đi qua Spring MVC/server |
| HTTPS stub ghi nhận GET Inventory | Adapter gửi request thực qua TLS tới server test |
| TLS test riêng có case certificate không trust | Client thực sự có thể từ chối chain không tin cậy |
| PostgreSQL có order/outbox theo request ID | Service/DB thực đã ghi các rows ở happy path |
| Không có Kafka broker/consumer trong test | **Không được** kết luận event đã publish/consume |
| Inventory HTTPS stub luôn trả `available=true` | **Không được** kết luận provider production tương thích mọi response/status |

Để bắt lỗi redirect của Inventory thực, thêm vào chính HTTPS stub scenario `307/303/cross-origin` và assert behavior của **RestClient bean thực**. Một test JDK HttpClient thuần ở mục 15 chỉ chứng minh transport đã chọn có behavior đó; nếu app wiring thay transport, phải có **application integration test** nối tới cùng route.

## 25. Kiểm thử TLS sai cấu hình trong Spring application context

Chạy HTTPS fixture và cấu hình hai contexts/scenarios độc lập:

| Scenario | Setup | Expected |
|---|---|---|
| Certificate test hợp lệ | Truststore tin server; SAN đúng URL | `InventoryClient` nhận response |
| Không tin certificate | Client truststore không có CA/server cert | TLS handshake fail; service map lỗi theo contract |
| SAN không khớp | Chain trusted, URL hostname khác SAN | Hostname verification fail, không gọi HTTP handler |
| Certificate đã hết hạn | Signed chain nhưng validity không còn | Fail handshake nếu verification policy áp dụng |
| mTLS thiếu client cert | Server yêu cầu client certificate | Handshake fail; không tạo protected side effect |
| TLS downgrade redirect | HTTPS server gửi `Location: http://...` | Reject khi policy forbids downgrade |
| Client trust rotation | Server dùng cert mới/CA mới, client reload theo thiết kế | Connection mới chấp nhận/từ chối đúng policy |

**Không dùng một thứ tự phụ thuộc test:** case truststore sai không được chạy chung HTTP client singleton đã có pooled TLS connection từ case truststore đúng rồi suy rằng client sẽ handshake lại. Tạo client/SSLContext độc lập hoặc buộc connection mới; đảm bảo failure thực sự xuất phát từ TLS validation.

### Quan sát HTTP side effects

Nếu handshake bị từ chối trước khi request được gửi, server HTTP handler **không nên ghi nhận request body**. Tuy nhiên TLS handshake đã diễn ra ở transport; có thể có socket accept/TLS error logs. Nếu test chỉ assert HTTP `500` từ Orders API, chưa biết nguyên nhân thật là TLS, DNS, timeout hay provider status `500`; hãy kiểm tra cause chain hoặc test probe phù hợp, không in secrets.

## 26. Ma trận kiểm thử HTTP client theo rủi ro

Một dự án không nhất thiết chạy tất cả kịch bản mạng trên mỗi pull request. Nhưng cần biết **phần nào được chứng minh và phần nào còn rủi ro**, để chọn gate theo tính quan trọng của dịch vụ.

| ID | Kịch bản | Điều kiện/fault | Oracle | Chưa được chứng minh |
|---|---|---|---|---|
| `HTTP-01` | HTTPS hợp lệ | Truststore + SAN khớp | TLS + GET 200/body đúng | Provider live |
| `HTTP-02` | CA không trusted | Client truststore khác server cert | Handshake fail trước HTTP handler | Hostname mismatch nếu CA đã fail trước |
| `HTTP-03` | SAN sai | Cert trusted nhưng hostname khác | Handshake fail đúng nguyên nhân | Client cert mTLS |
| `HTTP-04` | mTLS hợp lệ | Server và client cert hợp lệ | Request đi qua server handler | Certificate rotation |
| `HTTP-05` | mTLS thiếu client cert | Server require client auth | Handshake fail | Provider production ACL |
| `HTTP-06` | 307 redirect | HTTPS same-origin, POST replayable | Destination nhận POST + body nguyên | Cross-origin policy |
| `HTTP-07` | 303 redirect | POST nhận `303` | GET sau redirect nếu được phép | 301/302 behavior ở mọi library |
| `HTTP-08` | Cross-origin Location | Hai HTTPS local ports | Reject hoặc không leak credential | Proxy policy ngoài test |
| `HTTP-09` | HTTPS → HTTP redirect | Location trỏ plaintext | Không downgrade theo contract | TLS inspection bởi proxy |
| `HTTP-10` | Loop A→B→A | Server trả redirect lặp | Max hops/cycle detection, không treo | Long chain hợp lệ |
| `HTTP-11` | Normal HTTP/1.1 reuse | Server keep-alive, nhiều GET | Pool leased→0, accepts/reuse theo setup | HTTP/2 |
| `HTTP-12` | Stale socket | Server đóng idle socket | Request sau reconnect bounded | DNS failover |
| `HTTP-13` | Pool saturated | N requests > max per route | Acquire queue/timeout theo policy | Traffic production |
| `HTTP-14` | Response chậm | Server giữ response sau request | Timeout tổng, không leak connections | Network packet loss thực |
| `HTTP-15` | TCP reset sau mutation | Server xử lý rồi đóng trước response | Không retry POST bừa; idempotency | Payment provider live semantics |
| `HTTP-16` | Rotate server certificate | Existing pooled connection + new connection | Handshake mới dùng trust policy hiện hành | Rotation toàn bộ production fleet |
| `HTTP-17` | HTTP → DB integration | Orders API + Inventory HTTPS stub + PostgreSQL | Order/outbox committed theo request ID | Kafka consumer |
| `HTTP-18` | Live provider contract | Staging/sandbox do provider vận hành | Request/response hợp đồng thật | SLA/sự cố production |

### Ưu tiên theo rủi ro

- **Bắt buộc sớm:** đúng CA/SAN, từ chối CA sai, không downgrade/cross-origin credential leak, timeout hữu hạn.
- **Quan trọng khi nhiều traffic:** connection reuse/leaks, pool saturation, idle stale socket và retry bounded.
- **Quan trọng với mutation:** redirect method/body, idempotency key và response lost sau provider commit.
- **Quan trọng khi có certificate quản lý nội bộ:** mTLS, certificate rotation, trust material reload, SNI.
- **Quan trọng cho business integration:** public API → real service → HTTPS adapter → DB state.

Các kịch bản có chi phí cao hoặc cần sandbox có thể chạy trong pipeline riêng, nhưng không dùng điều đó làm lý do bỏ **mọi** test transport trong CI.

## 27. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân có thể | Điều cần kiểm tra |
|---|---|---|
| `PKIX path building failed` | Truststore thiếu CA/chain, wrong trust material | In metadata cert chain/alias không có private key, đúng client SSLContext |
| `No subject alternative names matching ...` | URL host/IP không nằm trong SAN | URL thực, SAN DNS vs IP, reverse proxy/SNI |
| HTTPS chạy khi “trust all” | TLS validation đã bị tắt | Negative test CA/SAN sai phải fail |
| TLS pass local, fail CI | Cert test hết hạn, clock/JDK/truststore khác | Validity, JDK runtime, test truststore bootstrap |
| Request nhận 302 thay vì 200 | Client không follow redirect | Redirect policy và Location |
| Redirect POST biến thành GET | Status 301/302/303 hoặc transport rewrites | Capture method/body tại target; chọn status contract |
| Credentials xuất hiện ở server B | Auto-follow cross-origin hoặc shared headers | Origin checks, Authorization propagation |
| Vòng lặp redirect/timeout quá dài | Không giới hạn hops/deadline tổng | Redirect chain logging, max hops, timeout per hop/overall |
| Chạy đơn lẻ xanh, song song `Connection refused` | Cổng cố định hoặc fixture server đã stop | Dynamic port, lifecycle Spring context/cache |
| `Connection pool shut down` | Client/pool bị close khi request khác còn chạy | Bean lifecycle, không dùng try-with-resources bên trong mỗi request |
| `Pool timeout` dù server khỏe | Leaked response body hoặc per-route limit quá thấp | Leased/pending metrics, body close, concurrency |
| Request đầu sau idle bị reset | Server đóng socket cũ | Idle eviction, stale validation, safe retry |
| Certificate đổi nhưng test vẫn pass trên client cũ | Pooled TLS connection không handshake lại | Buộc new connection, trust material rotation test |
| GET thành công nhưng DB side effect sai | Test chỉ kiểm tra adapter, service/DB mock | Full-path integration với PostgreSQL |
| Kafka không có event dù HTTP 201 | Outbox publisher/consumer không được chạy hoặc thất bại | Broker integration riêng, query outbox/event ID |
| JDK client test đúng, Spring app vẫn lỗi | Application dùng request factory/transport khác | Kiểm tra bean wiring và actual outgoing requests |
| Timeout bị vượt dù có connectTimeout | Đang chờ response/pool/redirect/retries | End-to-end budget và từng stage |

### Lấy bằng chứng theo từng lớp

Khi một request thất bại, thu thập trong logs/metrics test:

1. URI đã được chuẩn hóa **không có credentials** và origin được chọn.
2. DNS/proxy route và kết quả TCP connect ở mức metadata.
3. TLS handshake success/failure, server SAN/issuer/test alias và negotiated protocol nếu có.
4. HTTP status, Location và số redirect hops/attempts.
5. Pool stats `leased/available/pending` cùng request duration.
6. Outbound method, correlation ID, idempotency key **dạng đã che**, không in raw secrets.
7. Business outcome ở PostgreSQL/outbox/Kafka nếu nằm trong phạm vi test.

Không log private key, bearer token, Authorization header thật, cookie phiên hoặc raw customer payload để debug TLS. Với certificate lỗi, subject/issuer/SAN/validity có thể đủ để xác định sai trust/hostname; vẫn áp dụng chính sách dữ liệu nội bộ cho artifacts.

## 28. Bài thực hành có hướng dẫn

**Bối cảnh:** Orders service gọi Inventory qua HTTPS khi nhận `POST /orders`. Client được cấu hình `RestClient` dùng JDK HttpClient hoặc Apache HttpClient 5. Provider có thể trả `307` khi chuyển endpoint, dùng certificate nội bộ và đôi lúc đóng idle connections. Orders lưu order/outbox trong PostgreSQL; Kafka publisher xử lý nền.

### Bài 1 — Thiết kế matrix TLS

Tạo một local HTTPS server trên port động có certificate `SAN=IP:127.0.0.1`, và hai truststores: trust A chứa certificate server, trust B không có certificate server.

Thực hiện:

1. Kết nối với trust A: assert HTTP `200` và body mong đợi.
2. Kết nối với trust B: assert handshake fail, HTTP handler không nhận request.
3. Tạo cert được trust nhưng SAN không khớp: assert hostname verification fail.
4. Giải thích vì sao dùng trust B **không phải** bằng chứng test đã kiểm tra SAN mismatch.

**Đáp án định hướng:** test chain và test hostname phải độc lập; chain có thể fail sớm trước hostname. Không dùng trust-all/allow-any-host để “sửa” test.

### Bài 2 — Redirect và bảo vệ credentials

Server A nhận `POST /reserve` với body `{"sku":"BOOK-001"}` rồi trả `307 Location: /reserve-v2`. Server B ở cổng khác trả `302 Location: http://127.0.0.1:...`.

Hãy:

1. Với `Redirect.NEVER`, assert A trả `307` và không có request tới target.
2. Với policy cho phép **same-origin 307**, assert target nhận POST/body nguyên.
3. Với `303`, kiểm tra target nhận GET theo policy.
4. Với redirect sang port khác hoặc HTTP plaintext, assert policy từ chối.
5. Dùng marker bearer token synthetic để xác nhận không có token bị lộ tới target không cho phép.
6. Dựng A→B→A và kiểm tra hop limit/cycle detection.

**Đáp án định hướng:** redirect status, origin và policy của transport đều ảnh hưởng behavior. Không chỉ assert “cuối cùng trả 200” vì có thể đã rò credential hoặc đổi method.

### Bài 3 — Vì sao connection reuse test không ổn định?

Một developer gửi hai GET bằng hai instance `new HttpClient` rồi assert server nhận một TCP connection; test đôi khi FAIL.

Hãy giải thích:

- Tạo client mới có thể tạo pool riêng; không có bằng chứng reuse.
- Server có quyền đóng socket hoặc connection hết idle time.
- TLS session resumption không giống TCP connection reuse.
- Client/HTTP version và server keep-alive cần cố định trong test.
- Chọn metrics pool/accept count trong controlled fixture và đừng dùng một assertion phụ thuộc hạ tầng ngoài mục tiêu.

**Nhiệm vụ sửa:** dùng một shared client/pool bean, đọc hết body, gửi requests tuần tự, ghi pool leased/available và server accepts. Nếu mục tiêu là resource leak, assert `leased` về 0 sau khi response được consume; nếu mục tiêu là reuse, kiểm soát HTTP/1.1 server keep-alive và thời gian giữa requests.

### Bài 4 — Timeout và retry của POST

Provider xử lý thành công một charge nhưng cắt TCP trước khi response tới client. Retry tự động có thể tạo charge lần hai nếu provider không hỗ trợ idempotency.

Yêu cầu:

1. Tạo HTTP server test ghi side effect theo idempotency key.
2. Gửi `POST`, làm mất response rồi quan sát client failure.
3. Chỉ retry khi contract cho phép và giữ nguyên idempotency key.
4. Assert tổng số **logical charges** vẫn là một; không chỉ assert số HTTP attempts.
5. Đặt tổng deadline bao gồm retries và redirect hops.

**Đáp án định hướng:** network exception sau POST là trạng thái **kết quả chưa biết**; không đồng nghĩa server chưa xử lý. Idempotency phải nằm ở provider/server hoặc durable store thích hợp, không chỉ ở retry policy client.

### Bài 5 — Full-path HTTP → HTTPS Inventory → PostgreSQL

Viết `@SpringBootTest(RANDOM_PORT)` sử dụng PostgreSQL Testcontainers, HTTPS Inventory fixture và `@DynamicPropertySource` truyền base URL động. Không mock `InventoryClient` hoặc `OrderRepository`.

Oracle:

- Server Inventory có bằng chứng nhận đúng HTTP method/path/header synthetic.
- TLS client tin đúng CA và hostname.
- Orders API trả đúng response contract.
- PostgreSQL có đúng order/outbox liên kết `requestId`.
- Redis/Kafka không được kết luận đã hoạt động nếu chưa chạy thật.

**Nhiệm vụ mở rộng:** thay HTTPS server test bằng certificate không trusted; xác minh Orders API không commit order khi không kiểm tra được Inventory theo policy. Kiểm tra exception mapping đúng contract thay vì chỉ nhìn `500`.

### Bài 6 — TLS certificate rotation

Khi server thay certificate A thành B, client đã có một pooled TLS connection. Hãy thiết kế:

1. Request đầu qua connection A thành công.
2. Force một connection mới và kiểm tra kết quả với B.
3. Với B nằm ngoài truststore: handshake mới thất bại dù connection cũ có thể còn.
4. Cập nhật truststore và kích hoạt reload/recreate transport theo thiết kế.
5. Force connection mới lần nữa, assert thành công nếu B có SAN/CA đúng.

**Đáp án định hướng:** đừng dùng một request trên connection đã warm làm bằng chứng certificate mới được trust; đó là vấn đề **handshake boundary**.

### Bài 7 — Review cấu hình client

Xét đoạn sai:

```java
HttpClient client = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.ALWAYS)
    .connectTimeout(Duration.ofSeconds(30))
    .build();
// Client được tạo mới cho mỗi HTTP request trong service.
// POST payment không có idempotency key; không có overall deadline.
```

Hãy đề xuất:

- Shared client theo bean lifecycle, không tạo per request.
- Redirect `NEVER` hoặc policy allowlist, giới hạn hops và cấm HTTPS downgrade.
- Truststore/hostname verification được quản lý, không trust-all.
- Request timeout, pool/acquire/response deadline theo budget.
- Retry chỉ khi operation an toàn/idempotency được xác nhận.
- Test server TLS thật, không chỉ Mockito exception.
- Metrics/logs đủ để chẩn đoán nhưng không chứa secrets.

### Tiêu chí nghiệm thu thực hành

| Nội dung | Bằng chứng phải trình bày |
|---|---|
| TLS | Positive và negative trust/hostname cases qua server HTTPS thật |
| Redirect | Status/method/body/Location, allowed origin và credential isolation |
| Connection reuse | Shared client, pool lifecycle, metrics hoặc connection identity đúng transport |
| Timeout | Bounded deadline cho connect/response/pool/redirect/retry |
| Retry/idempotency | Side effect không trùng khi response bị mất |
| Spring integration | Bean/request factory thật, dynamic endpoint, PostgreSQL oracle |
| CI isolation | Dynamic ports, test cert lifecycle, cleanup, không chạm secrets |
| Phạm vi | Nêu rõ phần đã/chưa kiểm chứng so với provider live và messaging |

## 29. Vận hành bộ test HTTP client trong CI

Với các bài TLS, redirect và connection reuse, **tính lặp lại** quan trọng không kém việc có nhiều assertions. Test local có thể PASS nhưng CI FAIL nếu certificate hết hạn, localhost khác container hostname, redirect target dùng cổng cố định, hoặc HTTP client bị close trước khi request cuối kết thúc.

### Nguyên tắc cô lập

| Tài nguyên | Cách tổ chức | Điều không nên làm |
|---|---|---|
| HTTPS server local | Bind loopback + port `0`; lấy URI sau khi server start | Hard-code `localhost:8443` cho nhiều tests song song |
| Certificate và truststore test | SAN đúng hostname test, CA synthetic, vòng đời hợp lệ | Copy production private key vào test resources |
| SSL context | Tạo theo provider/test scenario, giữ hostname verification | Dùng global trust-all hoặc sửa JVM-wide SSL defaults |
| HTTP client/pool | Một lifecycle rõ; close khi test/class/context hoàn tất | Tạo client mỗi request hoặc đóng khi còn in-flight calls |
| Redirect destination | Dynamic port và request journal riêng | Gửi đến provider bên ngoài không kiểm soát |
| Proxy/fault injector | Reset trong `finally`, endpoint riêng | Để một fault làm hỏng suite khác |
| PostgreSQL/Redis/Kafka | Testcontainers lifecycle theo Spring context | Tắt container class A nhưng reuse context class B |
| Request/event IDs | Synthetic và duy nhất theo scenario | Dùng chung idempotency key giữa các tests độc lập |
| Spring profiles | Test config rõ TLS/client factory/timeout | Local dùng JDK, CI dùng transport khác không chủ đích |
| Diagnostic artifacts | Metadata/diff và secret redaction | Log token/cookie/private key/raw customer body |

### Tại sao cần test report và dấu vết cấu hình?

Nếu bài test được đặt tên `HttpsHandshakeIT` nhưng CI báo **0 tests executed**, nó không chứng minh gì. Sau khi chạy, xem JUnit reports và kết quả thực tế:

- Test class/method nào đã được thực thi, có skipped không?
- Server HTTPS có start và bind dynamic port thành công không?
- Request factory của Spring là JDK, Apache hay transport khác?
- TLS trust/hostname negative cases có thật sự **fail khi dự kiến fail** không?
- Với redirect, target server có nhận request và credential test marker không?
- Với pool, leased connections có được trả lại sau response/exception?
- Với full-path test, database có state đã commit đúng không?

### Lệnh chạy minh họa

Nếu dự án cấu hình Maven Failsafe chạy các class `*IT`:

```bash
./mvnw "-Dit.test=HttpsTrustIT" verify
./mvnw "-Dit.test=OrdersInventoryTlsIT" verify
```

Nếu dự án có Gradle task `integrationTest`:

```bash
./gradlew integrationTest --tests "com.example.http.HttpsTrustIT"
./gradlew integrationTest --tests "com.example.orders.OrdersInventoryTlsIT"
```

Các lệnh này **chỉ là ví dụ cho người học**, không được chạy trong tác vụ soạn bài. Maven `verify` có thể thực thi các bước/tests khác trước Failsafe; Gradle task và package name phải được định nghĩa trong project thực. Kiểm tra output để xác nhận class được chọn thực sự chạy.

### Báo cáo khi một test transport thất bại

```text
Test: InventoryTlsIT.untrustedCertificateIsRejected
Boundary: InventoryClient -> HTTPS server test
Transport: JDK HttpClient / JdkClientHttpRequestFactory
Target: https://127.0.0.1:<dynamic-port>/api/inventory/BOOK-001
Expected: SSL validation rejects unrelated test CA
Observed: ... exception type and sanitized cause chain ...
Certificate: test alias, issuer, SAN, validity (no private key)
Redirect policy: NEVER
Pool: leased=..., pending=...
Not proven: provider production, Kafka consumer, DNS failover
```

Đây là **mẫu định dạng**, không phải một kết quả chạy thực tế. Với logs production, hostname hoặc alias có thể cũng nhạy cảm; áp dụng chính sách bảo mật dữ liệu tổ chức. Không in Authorization header hoặc tokens trong test failure.

## 30. Checklist kết thúc bài

- [ ] Đã xác định ranh giới cần kiểm: adapter mapping, TCP/TLS, redirect, pool hay toàn luồng API → DB.
- [ ] Nếu claim là HTTPS, test dùng server TLS **thật** thay vì chỉ Mockito exception.
- [ ] Truststore và server keystore có vai trò riêng; không trao private key của server cho client.
- [ ] Server certificate test có SAN đúng DNS/IP mà client thực sự gọi.
- [ ] Có test chain hợp lệ **và** chain không được tin cậy.
- [ ] Có test hostname mismatch độc lập với unknown-CA failure.
- [ ] Không dùng trust-all hoặc allow-any-host để làm test xanh.
- [ ] Nếu cần mTLS, đã kiểm tra client certificate hợp lệ, thiếu và không được trust.
- [ ] Nếu cần SNI/ALPN/HTTP/2, test server hỗ trợ đúng những giao thức đó.
- [ ] Java `HttpClient`/Spring `RestClient` dùng đúng SSLContext và request factory.
- [ ] Không suy defaults của JDK client sang Apache HttpClient, Reactor Netty hoặc `RestTemplate`.
- [ ] Client được dùng lại theo lifecycle, không tạo pool mới cho mỗi request.
- [ ] Redirect policy được chỉ định; không mặc định mọi `3xx` đều phải follow.
- [ ] `301/302/303/307/308` được phân biệt về method/body theo contract.
- [ ] `Location` tương đối được resolve đúng, absolute/cross-origin được kiểm tra.
- [ ] HTTPS downgrade, redirect loop và target ngoài allowlist bị từ chối theo chính sách.
- [ ] Authorization/cookies/signed headers không bị chuyển sang origin không được phép.
- [ ] POST mutating không tự retry/follow redirect gây trùng side effect khi thiếu idempotency.
- [ ] Connection reuse được kiểm tra bằng socket/pool evidence phù hợp, không nhầm với TLS resumption.
- [ ] Response body/streams được consume hoặc close đúng cách; không leak leased connections.
- [ ] Test idle/stale connection và pool saturation có timeout hữu hạn.
- [ ] HTTP/2 multiplexing không bị đo nhầm bằng số sockets của HTTP/1.1.
- [ ] Có connect/read/acquire/overall timeout theo tổng API budget; retries/redirect hops không reset budget vô hạn.
- [ ] Certificate rotation được thử trên **connection mới**, không chỉ trên TLS connection đã warm.
- [ ] Dynamic ports, Docker aliases, SNI hostname và certificate SAN nhất quán giữa JVM/containers.
- [ ] Fault injectors/HTTPS servers được dọn trong `finally`/`@AfterAll` và không phá test song song.
- [ ] Spring TestContext cache không trỏ tới server/container đã stop.
- [ ] Nếu test bao gồm business write, đã xác minh PostgreSQL state theo request ID sau HTTP response.
- [ ] Không coi HTTPS stub là bằng chứng provider production và không coi outbox row là bằng chứng Kafka consumer.
- [ ] CI xác nhận tests executed thật, ghi logs đã làm sạch và có review khi thay đổi TLS/redirect/client policy.

## 31. Tổng kết

**TLS, redirect và connection reuse là một phần của hành vi tích hợp HTTP client**, không phải chi tiết có thể suy ra chỉ từ việc Mockito trả JSON đúng. TLS test phải xác thực certificate chain, hostname và các yêu cầu mTLS/SNI thực tế; redirect test phải xem chính xác request nào đi tới destination, có đổi method/body hay làm lộ credential không; connection reuse test phải quan sát socket/pool lifecycle và phân biệt HTTP/1.1 với HTTP/2.

Trong Spring Boot, hành vi cụ thể phụ thuộc HTTP transport và `ClientHttpRequestFactory`. Vì thế hãy đặt cấu hình trust, redirect, timeout, pool và retry **ở đúng tầng**, dựng HTTPS server test trên cổng động và assert cả trường hợp thành công lẫn failure. Khi kết hợp với Orders API, PostgreSQL hoặc Kafka, cần tiếp tục xác nhận **business state đã commit và consumer side effect** tại những ranh giới tương ứng, không dùng một HTTP `200` làm bằng chứng cho toàn chuỗi.

**Câu hỏi tự đánh giá:** Nếu một certificate hợp lệ nhưng sai SAN, client có từ chối không? Nếu server trả `307` trỏ sang host khác, POST body và bearer token sẽ đi đâu? Nếu pooled connection bị đóng giữa hai requests, client có phục hồi trước deadline mà không lặp mutation không? Khi trả lời được bằng các **integration tests quan sát hành vi thật** thay vì phỏng đoán theo annotation, bạn đã có nền tảng để cấu hình và kiểm thử HTTP client an toàn, ổn định trong CI.
