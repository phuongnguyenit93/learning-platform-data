# Cô lập dữ liệu, cổng, thời gian chờ và kết quả bất đồng bộ

Một bài test HTTP client chạy xanh trên máy lập trình viên nhưng thất bại ngẫu nhiên khi CI chạy song song: test A nhận JSON do test B enqueue; cổng `8080` bị chiếm; một `CompletableFuture` chưa hoàn tất khi assertion chạy; hoặc timeout 100 ms bị quá tải CPU trên runner làm lệch kết quả. Đây không chỉ là những bài test “flaky” khó chịu. Chúng khiến lỗi thực bị che khuất, làm nhóm phát triển mất tin tưởng vào bộ test và đôi khi vô tình gọi nhầm dịch vụ thật.

Muốn kiểm thử HTTP client có thể lặp lại, phải làm chủ **bốn ranh giới**: (1) dữ liệu và trạng thái test, (2) endpoint/cổng mạng, (3) đồng hồ, deadline và thời gian chờ, (4) hoàn tất hoặc hủy các phép toán bất đồng bộ. Việc dùng `MockWebServer`, `WireMock`, `WebClient`, `CompletableFuture` hoặc `StepVerifier` không tự bảo đảm tính xác định nếu một trong bốn ranh giới đó vẫn chia sẻ trạng thái ngoài ý muốn.

Đây là bài thuộc chương **Kiểm thử client** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, tập trung thiết kế HTTP client tin cậy qua URI, headers, methods, responses, xác thực, timeout, retry, quản lý kết nối và quan sát các tình huống mạng bất thường. Ví dụ ưu tiên Java 17, JUnit 5, JDK `HttpClient`, Spring `RestClient`/`WebClient`, Reactor và MockWebServer. Không có `SPECIAL_NOTE` bổ sung.

> **Mục tiêu:** mỗi bài test độc lập có thể mô tả chính xác **dữ liệu đầu vào**, **server đích**, **đồng hồ/budget**, **điểm bắt đầu/kết thúc I/O** và **số request thực sự xảy ra**. Kết quả pass/fail phải dựa vào hành vi, không dựa vào thứ tự threads hoặc “ngủ đủ lâu”.

## 1. Vì sao HTTP client tests dễ bị không xác định?

Giả sử adapter gọi `GET /v1/orders/42`, timeout 2 giây và retry `503` một lần. Một test tưởng như đơn giản có nhiều nguồn biến động:

| Nguồn biến động | Ví dụ | Hậu quả |
| --- | --- | --- |
| Fixture hoặc state dùng chung | Hai tests cùng `MockWebServer` queue | Test nhận response sai |
| Cổng cố định | Test A và B đều dùng `localhost:8080` | Bind fail hoặc gọi nhầm service |
| Client config toàn cục | Một test đổi system proxy/cookie store | Test khác bị ảnh hưởng |
| Thời gian thực | `Thread.sleep(100)`, token expiry bằng `Instant.now()` | Fail phụ thuộc tốc độ runner |
| Lịch chạy threads | Future chưa hoàn tất, callback chạy sau assertion | False pass/false failure |
| Retry ngầm | JDK/OkHttp/Spring/SDK hoặc middleware tự retry | Số HTTP attempts khác dự kiến |
| Socket lifecycle | Response stream không đóng, pool dùng chung | Port/thread/resource leak |
| Test environment | DNS, TLS CA, proxy, clock skew, external partner | CI không tái hiện local |
| Async cancellation | `cancel()` được gọi nhưng transport vẫn gửi request | Side effects sau khi test kết thúc |
| Data-dependent behavior | Order ID tự sinh không đưa vào assertion | Assertion quá lỏng, không phát hiện sai route |

### 1.1. Bốn trục cô lập

```mermaid
flowchart LR
    A["Một test case"] --> B["Data isolation<br/>fixtures / auth / cookies / cache"]
    A --> C["Port isolation<br/>ephemeral loopback server"]
    A --> D["Time isolation<br/>Clock / deadlines / schedulers"]
    A --> E["Async isolation<br/>await / cancel / cleanup"]
    B --> F["Kết quả có thể lặp lại"]
    C --> F
    D --> F
    E --> F
```

Một test có thể kiểm tra mapping logic thuần Java và không cần cổng mạng. Nhưng nếu mục tiêu là kiểm tra URI encoding, headers trên wire, TCP reset hoặc response timeout, cần **HTTP exchange thật tới server stub trên loopback**. Đó là network test thực, dù không gọi partner production. Chọn đúng tầng kiểm thử: mapper tests, HTTP mock-exchange tests và socket tests bổ sung cho nhau; không ép mọi test mở port.

### 1.2. Mẫu cấu trúc độc lập

```text
JUnit test case
  -> tạo fixture riêng, synthetic tenant/token
  -> tạo MockWebServer riêng, start() lấy ephemeral port
  -> tạo HTTP client riêng hoặc builder được inject có scope rõ
  -> enqueue/dispatcher response dành riêng test
  -> gọi một logical operation
  -> await có timeout hữu hạn
  -> assert kết quả + requests thực nhận
  -> đóng streams / cancel tasks / shutdown server
```

Không phải lúc nào cũng cần tạo một connection pool mới cho mỗi test; có thể reuse transport nếu trạng thái mutable được kiểm soát. Nhưng trong ví dụ kiểm thử cô lập, **test-local client + test-local server** thường dễ giải thích và ít phụ thuộc thứ tự.

## 2. Cô lập dữ liệu: fixture là đầu vào, không phải tài sản chia sẻ

Dữ liệu kiểm thử nên **có nguồn gốc, bất biến và rõ namespace**. Không dùng cùng một mutable `Map`/JSON object được nhiều tests chỉnh sửa trong quá trình chạy.

### 2.1. Dùng dữ liệu giả nhưng có ý nghĩa

```json
{
  "id": "ord-test-42",
  "state": "PAID",
  "amount": "125.50",
  "currency": "VND",
  "buyer_id": "buyer-synthetic-7"
}
```

Các thuộc tính như ID, state, amount cần đủ cụ thể để assert chính xác. Tuy nhiên, không nên dùng access token, session cookie, tài khoản hoặc dữ liệu cá nhân production trong fixtures; logs CI và assertion failure output có thể được lưu lâu và chia sẻ cho nhiều người.

### 2.2. Factory trả object mới theo test

```java
import java.math.BigDecimal;

public final class OrderFixtures {
    private OrderFixtures() {}

    public static PartnerOrderDto paidOrder(String id) {
        return new PartnerOrderDto(
            id, "PAID", new BigDecimal("125.50"),
            "VND", "buyer-synthetic-7");
    }
}
```

`PartnerOrderDto` là DTO theo contract của module, ví dụ:

```java
import java.math.BigDecimal;
import com.fasterxml.jackson.annotation.JsonProperty;

public record PartnerOrderDto(
    String id,
    String state,
    BigDecimal amount,
    String currency,
    @JsonProperty("buyer_id") String buyerId
) {}
```

Các `public` top-level types trong bài là ví dụ đặt ở những file Java riêng khi đưa vào dự án. DTO record có các trường bất biến ở mức tham chiếu, giúp giảm rủi ro test A chỉnh sửa fixture của test B. Với field là `List` hoặc `Map` mutable, cần defensive copy nếu object được chia sẻ.

### 2.3. Tránh mutable static và test phụ thuộc thứ tự

```java
// PHẢN MẪU
static final Map<String, String> TEST_TOKENS = new HashMap<>();

@Test
void testA() {
    TEST_TOKENS.put("tenant", "tenant-A");
}

@Test
void testB() {
    assertEquals("tenant-A", TEST_TOKENS.get("tenant"));
}
```

`testB` phụ thuộc testA chạy trước. Khi chạy độc lập hoặc JUnit parallel, kết quả không còn xác định. Thay bằng fixtures nằm trong method hoặc `@BeforeEach` cho từng test; chỉ chia sẻ immutable constants.

### 2.4. Không dùng cùng principal, cookie jar hoặc cache cho hai tenants

Nếu client giữ `CookieManager`, `Authorization`, token refresh cache hoặc application cache, phải kiểm soát scope của chúng. Ví dụ:

```java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;

HttpClient tenantAClient = HttpClient.newBuilder()
    .cookieHandler(new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpClient tenantBClient = HttpClient.newBuilder()
    .cookieHandler(new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
```

Đây là hai cookie stores độc lập cho test. Cookie domain/path/scheme không tách session theo port; chỉ dùng hai ephemeral ports trên cùng hostname không phải đủ để thử tenant isolation nếu client có cookie jar dùng chung. Một test về cookie scope cần **thực sự xác minh headers đã được gửi**, không chỉ thấy hai client instances khác nhau.

### 2.5. Cô lập trạng thái do framework giữ

| Trạng thái | Sai lầm dễ mắc | Cách xử lý |
| --- | --- | --- |
| Spring Security context | Test A thiết lập user rồi không clear | Dùng test support hoặc `SecurityContextHolder.clearContext()` sau test |
| MDC / tracing context | Trace ID, tenant context tồn tại trong thread pool | Đóng scope/clear MDC, dùng context propagation đúng |
| Static singleton auth cache | Token A được dùng ở test B | Inject cache/provider test-local hoặc reset theo contract |
| Caffeine/Redis | Entry cũ làm test hit thay vì gửi HTTP | Per-test namespace/instance và cleanup |
| HTTP cookies | Cookie jar global nhiều principals | CookieManager riêng hoặc clear hợp lệ |
| Feature flags | Test đổi global flag | Inject immutable config per test |
| System properties | `http.proxyHost` đổi toàn process | Tránh thay global; dùng per-client config |
| Clock/timezone/locale | Dựa vào timezone máy CI | Inject `Clock`, cấu hình locale rõ |

Đối với Redis hoặc database shared trong integration tests, dùng namespace/key prefix ngẫu nhiên cho mỗi test suite và cleanup trong `finally`/lifecycle. Không xóa toàn bộ database chung để “reset tests” nếu các suites khác đang chạy đồng thời.

## 3. Cô lập cổng: dùng ephemeral port thay vì số cố định

Trong test socket thực, để hệ điều hành chọn một cổng còn trống là cách an toàn nhất:

```java
MockWebServer upstream = new MockWebServer();
upstream.start(); // OS chọn ephemeral port.

String baseUrl = upstream.url("/").toString();
// Ví dụ: http://127.0.0.1:49152/ hoặc hostname loopback tương ứng.
```

Không hardcode cổng `8080`, `9090` hoặc giả định địa chỉ luôn là `127.0.0.1` nếu server trả URI hợp lệ khác. Dùng **URL chính stub cung cấp** để khớp host, port và protocol test.

### 3.1. Tại sao không tự “xin port rồi nhả”?

```java
// PHẢN MẪU: TOCTOU race
int port;
try (ServerSocket s = new ServerSocket(0)) {
    port = s.getLocalPort();
}
server.start(port); // Port có thể bị process khác chiếm từ lúc close.
```

Khi socket `ServerSocket(0)` bị đóng, cổng lại được cấp phát cho các process khác. Đây là race giữa check và use. Cho chính stub bind cổng 0 và giữ socket mở suốt test.

### 3.2. JUnit 5 test-local MockWebServer lifecycle

```java
import java.io.IOException;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

class PartnerHttpFixture {
    MockWebServer partner;

    @BeforeEach
    void startServer() throws IOException {
        partner = new MockWebServer();
        partner.start();
    }

    @AfterEach
    void stopServer() throws IOException {
        if (partner != null) {
            partner.shutdown();
        }
    }
}
```

Ở JUnit 5, test instances thường được tạo per method theo default lifecycle. Không đổi sang `@TestInstance(PER_CLASS)` rồi dùng chung mutable fields và parallel execution mà không xét concurrency. Khi test tự start server trong method, dùng `try/finally` hoặc `try-with-resources` nếu version thư viện hỗ trợ AutoCloseable.

### 3.3. Mock server nhận request thực từ JDK HttpClient

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class EphemeralPortHttpClientTest {
    @Test
    void usesOnlyThePortOwnedByItsLocalServer() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("ready"));
        server.start();

        try {
            HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
            HttpRequest request = HttpRequest.newBuilder(
                    server.url("/health").uri())
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            assertEquals("ready", response.body());
            RecordedRequest recorded = server.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals("/health", recorded.getPath());
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Test này **thực sự** đi qua HTTP socket loopback, request-target và parser của JDK client. Nó chưa kiểm tra TLS/certificate hoặc outbound Internet. Đừng thay `server.url(...).uri()` bằng host production trong fixture và để test phụ thuộc mạng ngoài.

## 4. Hai servers để test redirect, tenant và isolation

Có những lỗi chỉ xuất hiện khi HTTP client phải chọn giữa hai destinations. Ví dụ redirect sang host/cổng khác, failover hoặc cookie session scope. Dùng hai servers độc lập:

```java
MockWebServer source = new MockWebServer();
MockWebServer target = new MockWebServer();
source.start();
target.start();

try {
    source.enqueue(new MockResponse()
        .setResponseCode(302)
        .addHeader("Location", target.url("/collect")));
    // Client mang credential dùng Redirect.NEVER và policy kiểm tra
    // từng Location trước khi gửi request mới.
} finally {
    source.shutdown();
    target.shutdown();
}
```

**Hai cổng khác nhau là hai HTTP origins khác nhau** ngay cả khi cùng hostname. Khi test bảo vệ credential, assert:

1. Source nhận request và đúng token theo scope.
2. Target ngoài allowlist nhận **0** requests hoặc ít nhất không nhận credential theo contract.
3. App từ chối hoặc xử lý cross-origin redirect theo chính sách được chọn.
4. Không tự copy `Authorization`, `Cookie`, `Proxy-Authorization` hoặc API keys sang target.

Đừng dùng sự kiện “client ném `SecurityException`” làm bằng chứng đủ mạnh: nếu secret đã được gửi sang target trước khi exception được ném thì test vẫn phải fail.

## 5. Thời gian: phân biệt bốn loại timeout trong một test

| Timeout | Quy định điều gì? | Test ra sao? |
| --- | --- | --- |
| **Connect timeout** | Thời gian thiết lập kết nối khi cần mở connection mới | Controlled network/proxy connect fault; không chỉ delay response headers |
| **Response/read timeout** | Thời gian chờ nhận response/bytes, phụ thuộc transport | Stub chậm headers/body hoặc ngắt stream |
| **Request/operation deadline** | Tổng thời gian một attempt hoặc toàn logical operation | Budget/Clock/Scheduler và error category |
| **Test harness wait timeout** | Bài test được phép chờ assertion/future bao lâu | `Future.get(timeout)`, `StepVerifier.verify(Duration)`, `takeRequest(timeout)` |

Các loại timeout không thay thế nhau. Một test có `Future.get(1, SECONDS)` timeout chỉ chứng minh **test chờ không đủ lâu**, không tự chứng minh HTTP client đã cancel request. Ngược lại, HTTP `request.timeout(300ms)` có thể bắn exception trước khi test harness `get(3s)` hết hạn.

### 5.1. Sơ đồ deadline

```text
Logical operation deadline: 3.0 s
  attempt 1: acquire -> connect -> request -> 503   (0.4 s)
  backoff:                                         (0.2 s)
  attempt 2: acquire -> request -> slow headers     (1.5 s)
  backoff:                                         (0.4 s)
  remaining budget: 0.5 s
  attempt 3 must not start with a fresh 3.0 s deadline
```

Nếu mỗi retry reset toàn bộ operation deadline, tổng duration có thể vượt SLO. Trong test retry, cần **assert số attempts và budget**; không chỉ assert kết quả cuối sau vài giây.

### 5.2. Đừng dùng thời gian ngủ làm đồng hồ đo

```java
// PHẢN MẪU
var future = client.sendAsync(request,
    HttpResponse.BodyHandlers.ofString());
Thread.sleep(100);
assertTrue(future.isDone()); // Phụ thuộc tốc độ CI.
```

`Thread.sleep(100)` là một lời đề nghị scheduler chờ ít nhất khoảng thời gian đó, không phải đồng bộ hóa với event completion. Nếu runner bị pause hoặc network handshake chậm, test có thể fail ngẫu nhiên. Dùng `future.get(...)` để await completion, `CountDownLatch` hoặc `StepVerifier` cho tín hiệu, và injected `Clock` cho business time.

## 6. Test HTTP timeout thật, có giới hạn chờ từ phía JUnit

Ví dụ sau kiểm tra một HTTP request `java.net.http.HttpClient` bị timeout vì **local server chậm gửi response headers**. Hai thời hạn được phân biệt:

- `HttpRequest.timeout(Duration.ofMillis(400))`: chính client áp timeout.
- `future.get(3, SECONDS)`: JUnit chờ kết quả hữu hạn để không treo test.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class AsyncHttpTimeoutTest {
    @Test
    void clientTimesOutBeforeTestHarnessDeadline() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setHeadersDelay(4, TimeUnit.SECONDS)
            .setResponseCode(200)
            .setBody("late"));
        server.start();

        CompletableFuture<HttpResponse<String>> future = null;
        try {
            HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();
            HttpRequest request = HttpRequest.newBuilder(
                    server.url("/slow").uri())
                .timeout(Duration.ofMillis(400))
                .GET()
                .build();

            future = client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());
            CompletableFuture<HttpResponse<String>> pending = future;

            ExecutionException failure = assertThrows(
                ExecutionException.class,
                () -> pending.get(3, TimeUnit.SECONDS));
            assertInstanceOf(
                HttpTimeoutException.class, failure.getCause());
        } finally {
            if (future != null && !future.isDone()) {
                future.cancel(true);
            }
            server.shutdown();
        }
    }
}
```

Đây là ví dụ **request timeout sau khi TCP có thể đã kết nối**, không phải connect timeout test. `get(...)` có thể ném `TimeoutException` nếu **harness** chờ quá ngắn; đó là failure khác `ExecutionException` chứa `HttpTimeoutException` do client phát sinh. Với biến thể JDK/HTTP transport khác, hãy xác nhận exception wrapper thực tế.

### 6.1. Tại sao không assert wall-clock chính xác?

Không viết:

```java
long elapsedMs = /* System.nanoTime() delta */;
assertEquals(400, elapsedMs);
```

Thời gian thực chịu ảnh hưởng của scheduling, GC, connection setup, thread contention và CI virtualization. Đối với network integration test, khẳng định **client timeout được kích hoạt trong một giới hạn chờ rộng hợp lý**. Đối với thuật toán tính budget/retry, dùng fake clock/scheduler để khẳng định biên thời gian chính xác mà không đợi thật.

### 6.2. `assertTimeout` và `assertTimeoutPreemptively` không giống nhau

JUnit Jupiter có `assertTimeout(Duration, Executable)` và `assertTimeoutPreemptively(Duration, Executable)`.

- `assertTimeout` thực thi trong thread gọi và kiểm tra elapsed duration; **không cắt ngang** lời gọi HTTP đang block. Nếu I/O treo vô hạn, toàn bộ test vẫn có thể treo.
- `assertTimeoutPreemptively` chạy code trong thread khác và báo timeout theo giới hạn; nhưng **không nên coi việc preemptive timeout là cleanup chắc chắn của I/O**, và thread khác có thể không nhận Spring transaction/security/ThreadLocal context.
- Đối với asynchronous HTTP operations, ưu tiên **client deadline thực** cộng `Future.get(timeout)`/`StepVerifier.verify(Duration)`. Cancellation và đóng resources vẫn phải được xử lý.

Không dùng JUnit timeout như cơ chế quản lý timeout cho HTTP client production. Nó là **bảo vệ harness**, không thay thế `HttpClient`/`RestClient`/`WebClient` transport configuration.

## 7. Đồng hồ giả: test expiry và retry budget không đợi thật

Không phải mọi “timeout” đều là network timeout. Token hết hạn, cache TTL, `Retry-After`, circuit breaker reset và total deadline là **logic dựa vào thời gian**. Nếu code gọi `Instant.now()` trực tiếp, test phụ thuộc đồng hồ hệ thống và khó kiểm tra sát boundary.

### 7.1. Inject `Clock` vào logic thuần Java

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class TokenExpiryPolicy {
    private final Clock clock;
    private final Duration refreshSkew;

    public TokenExpiryPolicy(Clock clock, Duration refreshSkew) {
        this.clock = Objects.requireNonNull(clock);
        this.refreshSkew = Objects.requireNonNull(refreshSkew);
        if (refreshSkew.isNegative()) {
            throw new IllegalArgumentException("Negative skew");
        }
    }

    public boolean refreshNeeded(Instant expiresAt) {
        Objects.requireNonNull(expiresAt);
        return !clock.instant()
            .plus(refreshSkew)
            .isBefore(expiresAt);
    }
}
```

Test biên không ngủ:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class TokenExpiryPolicyTest {
    @Test
    void refreshesExactlyAtExpiryMinusSafetySkew() {
        Instant expiry = Instant.parse(
            "2030-06-01T10:00:00Z");

        TokenExpiryPolicy before = new TokenExpiryPolicy(
            Clock.fixed(
                Instant.parse("2030-06-01T09:59:29Z"),
                ZoneOffset.UTC),
            Duration.ofSeconds(30));
        TokenExpiryPolicy onBoundary = new TokenExpiryPolicy(
            Clock.fixed(
                Instant.parse("2030-06-01T09:59:30Z"),
                ZoneOffset.UTC),
            Duration.ofSeconds(30));

        assertFalse(before.refreshNeeded(expiry));
        assertTrue(onBoundary.refreshNeeded(expiry));
    }
}
```

`Clock.fixed` kiểm tra công thức thời gian chính xác đến boundary mà không gọi TCP hoặc chờ 30 giây. Bài test này là **policy unit test**, không phải HTTP timeout test. Nếu production dùng scheduler cho retry delays, inject scheduler hoặc sử dụng virtual time tương ứng, không chỉ inject `Clock` mà giữ `Thread.sleep` trong retry code.

### 7.2. Khác biệt wall-clock và monotonic elapsed time

- `Instant.now(clock)` phù hợp cho timestamp, token expiry theo UTC, `Retry-After` HTTP-date và scheduling dựa trên thời gian tuyệt đối.
- `System.nanoTime()` hoặc `Ticker` monotonic phù hợp để tính **elapsed duration** và deadline khi đồng hồ hệ thống có thể bị điều chỉnh bởi NTP/VM.
- Với virtual-time tests, đồng hồ và scheduler **phải nhất quán**; clock đã fake nhưng retry backoff vẫn dùng real scheduler có thể làm test chạy chậm/flaky.

Không coi `System.currentTimeMillis()` là stopwatch đáng tin cậy cho latency. Ở test business policy, kiểm tra tính toán với injected clock; ở test network, dùng timeout của client thật và giới hạn harness.

## 8. Kết quả bất đồng bộ: await completion, không đoán thời điểm

Với JDK `HttpClient.sendAsync(...)`, lời gọi trả `CompletableFuture<HttpResponse<T>>`. Kết quả có thể chưa sẵn sàng ngay. Test phải xác định:

1. Khi nào asynchronous operation thực sự được khởi tạo.
2. Điều kiện nào đánh dấu thành công.
3. Exception được wrap/propagate ra future thế nào.
4. Giới hạn thời gian chờ.
5. Hành vi cancellation/cleanup nếu test thất bại.

### 8.1. Kết quả thành công với `get(timeout)`

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class AsyncGetResultTest {
    @Test
    void awaitsHttpResultAndChecksRecordedRequest() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("{\"id\":\"ord-42\"}"));
        server.start();

        CompletableFuture<HttpResponse<String>> future = null;
        try {
            HttpClient http = HttpClient.newHttpClient();
            HttpRequest request = HttpRequest.newBuilder(
                    server.url("/v1/orders/ord-42").uri())
                .timeout(Duration.ofSeconds(2))
                .GET()
                .build();

            future = http.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());
            HttpResponse<String> result = future.get(
                3, TimeUnit.SECONDS);

            assertEquals(200, result.statusCode());
            assertEquals("{\"id\":\"ord-42\"}", result.body());
            var recorded = server.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals("/v1/orders/ord-42", recorded.getPath());
            assertEquals(1, server.getRequestCount());
        } finally {
            if (future != null && !future.isDone()) {
                future.cancel(true);
            }
            server.shutdown();
        }
    }
}
```

`get(timeout, unit)` trả về result hoặc ném `InterruptedException`, `ExecutionException` hay `TimeoutException`. `join()` không nhận thời hạn và gói lỗi bằng `CompletionException`; trong test có network I/O, dùng `get(timeout)` hoặc một timeout bao ngoài có cleanup để tránh CI treo.

### 8.2. Phân biệt ba kết quả “timeout”

| Triệu chứng | Ý nghĩa thường gặp | Cần kiểm tra |
| --- | --- | --- |
| `ExecutionException(HttpTimeoutException)` | HTTP request timeout do JDK client | Request `timeout` và response delay |
| `TimeoutException` trực tiếp từ `future.get(3s)` | Harness chưa nhận future completion sau 3s | Client có timeout không, có cancel/cleanup không |
| `CancellationException` | Future đã bị cancel hoặc terminal cancellation propagated | Có request đã được gửi chưa, side effects đã xảy ra chưa |

Nếu muốn assert lỗi cụ thể, unpack đúng cause. Không dùng `assertThrows(Exception.class, ...)`: cả ba loại đều pass và test không phân biệt client bug với test infrastructure issue.

### 8.3. Cancellation là best-effort, không phải rollback

`CompletableFuture.cancel(true)` trên `sendAsync` là yêu cầu hủy; JDK HTTP client có thể cố gắng dừng exchange/đóng stream/connection theo protocol, nhưng không bảo đảm mọi side effect của request đã được đảo ngược. Request `POST` có thể đã được upstream commit trước khi client cancel hoặc timeout.

Do đó:

- Test cancellation xác minh **future/subscription lifecycle** và cleanup theo contract.
- Test idempotency/replay safety xác minh **business behavior**, không chỉ future state.
- Không retry mutation vì nghĩ `cancel(true)` chứng minh server chưa nhận request.
- Khi sử dụng HTTP/2, hủy stream không nhất thiết đóng TCP connection dùng chung.

## 9. Không khóa test vào thứ tự hoàn tất các futures

Hai GET tới hai resources có thể hoàn thành theo thứ tự bất kỳ. Test phải assert kết quả **theo request identity**, không giả định response đầu tiên là của request khởi tạo trước.

### 9.1. MockWebServer `Dispatcher` định tuyến theo path

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class ConcurrentRequestsIsolationTest {
    @Test
    void routesResponsesByPathNotArrivalOrder() throws Exception {
        MockWebServer server = new MockWebServer();
        server.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                return switch (request.getPath()) {
                    case "/orders/A" -> new MockResponse()
                        .setResponseCode(200).setBody("result-A");
                    case "/orders/B" -> new MockResponse()
                        .setResponseCode(200).setBody("result-B");
                    default -> new MockResponse().setResponseCode(404);
                };
            }
        });
        server.start();

        CompletableFuture<HttpResponse<String>> a = null;
        CompletableFuture<HttpResponse<String>> b = null;
        try {
            HttpClient http = HttpClient.newBuilder().build();
            HttpRequest reqA = HttpRequest.newBuilder(
                    server.url("/orders/A").uri())
                .timeout(Duration.ofSeconds(3)).GET().build();
            HttpRequest reqB = HttpRequest.newBuilder(
                    server.url("/orders/B").uri())
                .timeout(Duration.ofSeconds(3)).GET().build();

            a = http.sendAsync(
                reqA, HttpResponse.BodyHandlers.ofString());
            b = http.sendAsync(
                reqB, HttpResponse.BodyHandlers.ofString());

            CompletableFuture.allOf(a, b).get(
                4, TimeUnit.SECONDS);
            assertEquals("result-A", a.join().body());
            assertEquals("result-B", b.join().body());

            var first = server.takeRequest(2, TimeUnit.SECONDS);
            var second = server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(first);
            assertNotNull(second);
            assertEquals(Set.of("/orders/A", "/orders/B"),
                Set.of(first.getPath(), second.getPath()));
            assertEquals(2, server.getRequestCount());
        } finally {
            if (a != null && !a.isDone()) a.cancel(true);
            if (b != null && !b.isDone()) b.cancel(true);
            server.shutdown();
        }
    }
}
```

`MockWebServer.enqueue(...)` là một queue theo thứ tự requests **đến server**, không phải thứ tự code gọi `sendAsync`. Dùng dispatcher theo route giúp test tự xác định kết quả từng request kể cả khi threads được scheduling khác nhau. Bài test này không chứng minh thứ tự arrival; đó chính là mục đích.

### 9.2. Không dùng `allOf` rồi bỏ qua failed futures

`CompletableFuture.allOf(futures...)` hoàn tất khi các futures liên quan đã hoàn tất; nếu có lỗi, aggregate future hoàn tất exceptional. Sau `allOf(...).get(timeout)`, hãy kiểm tra từng result hoặc error đúng identity. Một HTTP call fail không nên làm assertion của HTTP call kia bị bỏ qua nếu test cần báo cáo cả hai; dùng `handle(...)`/result wrappers khi cần thu thập toàn bộ outcomes.

Nếu yêu cầu production là *fail-fast cancellation* chứ không phải đợi tất cả, hãy kiểm tra behavior đó riêng. Không giả định `allOf` tự cancel các futures còn lại khi một future fail.

## 10. WebClient và Reactor: subscription là điểm bắt đầu, không phải lúc tạo `Mono`

`WebClient` trả publisher; một `Mono<Order>` mới được tạo thường **chưa** gửi HTTP request. `StepVerifier` là công cụ kiểm tra tín hiệu reactive và có thể đặt timeout hữu hạn cho quá trình verify. Để chứng minh HTTP thật, kết hợp nó với listening server và `RecordedRequest`.

### 10.1. Local socket test: trước/sau subscription

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class WebClientAsyncIsolationTest {
    @Test
    void requestStartsOnSubscriptionAndCompletesWithinBudget()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"id\":\"ord-test-42\"}"));
        server.start();

        try {
            WebClient web = WebClient.builder()
                .baseUrl(server.url("/").toString())
                .build();

            Mono<String> operation = web.get()
                .uri("/v1/orders/{id}", "ord-test-42")
                .retrieve()
                .bodyToMono(String.class);

            // Publisher mới được khai báo, HTTP chưa thực thi.
            assertEquals(0, server.getRequestCount());

            StepVerifier.create(operation)
                .expectNext("{\"id\":\"ord-test-42\"}")
                .expectComplete()
                .verify(Duration.ofSeconds(5));

            var recorded = server.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals(
                "/v1/orders/ord-test-42", recorded.getPath());
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Yêu cầu test: Spring WebFlux, Reactor Netty (hoặc HTTP connector khác thực sự được cấu hình) và `reactor-test` trong test scope. `StepVerifier.verify(Duration)` là **giới hạn của test verifier**; nếu client request không có timeout/response budget, timeout của verifier không bảo đảm socket và background I/O đã dừng ngay. Configure timeout ở client hoặc use-case layer và kiểm tra cancellation.

### 10.2. `Mono.timeout`, HTTP timeout và StepVerifier timeout là ba lớp khác

```java
Mono<String> bounded = web.get()
    .uri("/slow")
    .retrieve()
    .bodyToMono(String.class)
    .timeout(Duration.ofSeconds(2));

StepVerifier.create(bounded)
    .expectNext("ok")
    .expectComplete()
    .verify(Duration.ofSeconds(4));
```

Trong ví dụ trên, `Mono.timeout(2s)` có thể hủy subscription khi không có tín hiệu đúng hạn; `verify(4s)` giới hạn test chờ. Reactor Netty `HttpClient.responseTimeout(...)` lại là policy ở HTTP transport và không hoàn toàn đồng nghĩa `Mono.timeout`, nhất là streaming. Đừng tạo test với hai timeout bằng nhau rồi khẳng định nguyên nhân exception; chọn khoảng cách đủ rộng và assert đúng tầng.

### 10.3. Không dùng `block()` như đồng bộ hóa tiện tay

`block(Duration)` có thể hữu ích ở boundary của một **test thuần blocking**, nhưng tránh gọi `block()` trong code chạy trên Reactor event loop, và tránh dùng `block()` để che việc production flow vốn cần reactive context. Nếu test behavior là retry/timeout/cancellation/backpressure của pipeline, `StepVerifier` mô tả tín hiệu rõ hơn.

## 11. Virtual time cho retry/backoff Reactor, không dùng cho network thật

`StepVerifier.withVirtualTime` thay scheduler thời gian của Reactor bằng virtual scheduler trong phạm vi test. Nó giúp kiểm tra `Mono.delay`, `timeout` hoặc `Retry.backoff` mà **không đợi thật**. Nó **không làm TCP socket, DNS, TLS hay partner server chạy nhanh hơn** và không thể thay thế real HTTP integration test.

### 11.1. Ví dụ deterministic retry/backoff

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.IOException;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

class ReactorRetryVirtualTimeTest {
    @Test
    void retriesTwiceWithoutWaitingForRealSeconds() {
        AtomicInteger attempts = new AtomicInteger();

        StepVerifier.withVirtualTime(() ->
                Mono.defer(() -> {
                    int attempt = attempts.incrementAndGet();
                    return attempt < 3
                        ? Mono.<String>error(
                            new IOException("temporary failure"))
                        : Mono.just("recovered");
                }).retryWhen(
                    Retry.backoff(2, Duration.ofSeconds(1))
                        .jitter(0.0)))
            .thenAwait(Duration.ofSeconds(5))
            .expectNext("recovered")
            .verifyComplete();

        assertEquals(3, attempts.get());
    }
}
```

Trong Reactor `Retry.backoff(2, ...)`, `2` là **số lần retry bổ sung**, nên tổng attempts có thể là 3. Backoff có thể tăng theo cấp số nhân và jitter là ngẫu nhiên; `jitter(0.0)` loại bỏ nguồn random trong test policy này. Con số `5 seconds` là **thời gian ảo**, không phải bài test đã ngủ thật 5 giây.

Điểm quan trọng: dựng publisher **trong supplier** truyền vào `withVirtualTime` để Reactor scheduler sử dụng virtual time đúng thời điểm. Nếu dựng pipeline/time-based scheduler trước đó và capture scheduler thật, việc advance virtual time có thể không có tác dụng như mong đợi.

### 11.2. Virtual-time test không chứng minh retry qua HTTP

Test trên chỉ kiểm tra **thuật toán điều phối retries**. Để kiểm tra HTTP client thực gửi bao nhiêu attempts, cần thêm integration test:

```text
MockWebServer:
  response 1: 503 Service Unavailable
  response 2: 200 OK
Adapter with configured retry policy:
  call GET once logically
Assert:
  final result = success
  server.getRequestCount() = 2
  each RecordedRequest has correct URI, headers, idempotency context
```

Không tạo test suite mà chỉ có virtual retry policy nhưng không có bất kỳ test nào chứng minh retry code được wiring với WebClient/RestClient thật.

### 11.3. Virtual timeout test cho Mono không bao giờ phát tín hiệu

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactorTimeoutVirtualTimeTest {
    @Test
    void timesOutAStuckPublisherUsingVirtualTime() {
        StepVerifier.withVirtualTime(() ->
                Mono.<String>never()
                    .timeout(Duration.ofSeconds(2)))
            .thenAwait(Duration.ofSeconds(2))
            .expectError(TimeoutException.class)
            .verify();
    }
}
```

Đây là test **reactive operator timeout**, không phải HTTP read timeout. Nó chứng minh timeout operator phát lỗi sau một khoảng thời gian ảo khi publisher không phát tín hiệu. Để test socket timeout, dùng HTTP stub chậm và transport policy như phần 6/10.

## 12. Asynchronous cancellation: xác minh kết quả sau khi hủy

Cancellation thường là một nhánh logic quan trọng nhưng khó kiểm thử:

- Caller disconnect.
- Operation deadline hết.
- Bulkhead/circuit breaker từ chối hoặc cắt flow.
- `take(1)` dừng một stream sau phần tử đầu.
- Một logical operation chọn kết quả nhanh và hủy các calls còn lại.

### 12.1. Test `Mono` cancellation deterministic, không mở socket

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class CancellationUnitTest {
    @Test
    void cancellationInvokesPublisherCleanup() {
        AtomicBoolean cancelled = new AtomicBoolean();
        Mono<String> never = Mono.<String>never()
            .doOnCancel(() -> cancelled.set(true));

        StepVerifier.create(never)
            .thenCancel()
            .verify();

        assertTrue(cancelled.get());
    }
}
```

Test này xác minh **Reactor cancellation signal** và cleanup callback, không chứng minh một HTTP request thật đã được hủy. Một stream đã được upstream xử lý có thể vẫn có side effects; không lấy `doOnCancel` làm bằng chứng transaction chưa commit.

### 12.2. Để kiểm tra cleanup của HTTP streaming

Test socket thực nên:

1. Server bắt đầu gửi body có độ trễ/chunks theo `MockResponse`/streaming stub.
2. Client subscribe và bắt đầu nhận dữ liệu.
3. Client cancel tại điều kiện xác định (sau một phần tử/chunk).
4. Đợi một tín hiệu cancel/cleanup theo **API/metric** của connector, có timeout hữu hạn.
5. Xác minh pool active/pending không bị giữ mãi, hoặc response resources được giải phóng.

Không assert “TCP connection phải đóng ngay” cho mọi client: HTTP/2 có thể hủy stream mà giữ TCP session; HTTP/1.1 keep-alive/pooling cũng có lifetime policy riêng. Kiểm tra **resource safety**, không kiểm tra chi tiết transport không được contract bảo đảm.

### 12.3. Future completion có thể chạy muộn sau test kết thúc

Nếu test chỉ gọi:

```java
client.sendAsync(request, BodyHandlers.ofString());
// Không giữ future, không await, không cancel.
```

request có thể tiếp tục sau `@AfterEach`, chạm vào MockWebServer đã shutdown hoặc vào state của test khác. Vì vậy phải **giữ handle**, await/verify terminal state và cancel trong `finally` khi cần. Tương tự, không gọi `Mono.subscribe()` rồi bỏ `Disposable` nếu test không biết lúc nào pipeline kết thúc.

## 13. Spring Boot: dùng client builder cấu hình thật, vẫn cô lập cổng

Trong Spring Boot 3.2+/Spring Framework 6.1+, `RestClient.Builder` do Boot inject có thể nhận ObservationRegistry, customizers và cấu hình transport. Test tạo `RestClient.builder()` thuần ở ngoài context vẫn có HTTP request qua socket, nhưng có thể **bỏ qua** timeout, SSL, proxy, auth interceptors hoặc Micrometer instrumentation đang được dùng trong production.

### 13.1. Integration test dùng Boot-managed builder và ephemeral stub

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.web.client.RestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE)
class BootManagedRestClientPortTest {
    @Autowired
    RestClient.Builder bootBuilder;

    @Test
    void injectedBuilderCanCallItsOwnEphemeralStub()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("from-stub"));
        server.start();

        try {
            RestClient client = bootBuilder.clone()
                .baseUrl(server.url("/").toString())
                .build();

            String result = client.get()
                .uri("/v1/ping")
                .retrieve()
                .body(String.class);

            assertEquals("from-stub", result);
            var recorded = server.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(recorded);
            assertEquals("/v1/ping", recorded.getPath());
        } finally {
            server.shutdown();
        }
    }
}
```

`clone()` được dùng để tránh thay đổi state của builder instance có thể còn được một test/bean khác dùng. Nếu version không hỗ trợ API đó, lấy builder mới qua provider/test configuration phù hợp. Đây là **test skeleton** cần một Boot application context hợp lệ; chưa được chạy trong bài học. Nếu app có custom interceptors mặc định yêu cầu token thật, cấu hình token provider thử nghiệm an toàn thay vì gọi partner thật.

### 13.2. Khi nào dùng `@DynamicPropertySource`?

Nếu production bean client được build tại startup từ property `partners.orders.base-url`, việc tạo client mới bên trong test có thể **không kiểm tra đúng bean production**. Khi đó:

1. Khởi động stub **trước khi Spring ApplicationContext đọc property**.
2. Đăng ký URL động bằng `@DynamicPropertySource` hoặc cơ chế dynamic property injection được version hỗ trợ.
3. Inject **đúng bean gateway/client** mà ứng dụng sử dụng.
4. Dọn server sau tất cả tests thuộc context đó, hoặc cô lập context khi URL khác nhau.

Một pattern minh họa:

```java
import java.io.IOException;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterAll;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest
class ProductionWiringTest {
    static final MockWebServer SERVER = new MockWebServer();

    static {
        try {
            SERVER.start();
        } catch (IOException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    @DynamicPropertySource
    static void overridePartnerUrl(DynamicPropertyRegistry registry) {
        registry.add(
            "partners.orders.base-url",
            () -> SERVER.url("/").toString());
    }

    @AfterAll
    static void shutdown() throws IOException {
        SERVER.shutdown();
    }

    // @Autowired đúng PartnerOrdersHttpGateway bean của production.
    // Mỗi test enqueue response và assert RecordedRequest theo contract.
}
```

Vì `@DynamicPropertySource` method là static và được dùng trong quá trình chuẩn bị Spring context, **không** trông đợi `@BeforeEach` mới start server sau khi context đã đọc property. Pattern static ở trên giữ server từ lúc class init; chỉ nên dùng khi lifecycle và context caching được kiểm soát.

Nếu nhiều test classes có URL động khác nhau nhưng Spring Test context có thể reuse context cũ, cần thiết kế key/configuration đủ phân biệt hoặc dùng `@DirtiesContext` có chủ đích. Đừng lạm dụng `@DirtiesContext` trên mọi test chỉ để né hiểu biết về shared state: nó làm test suite chậm đáng kể.

### 13.3. WebClient Boot-managed builder

Với `WebClient`, inject `WebClient.Builder` từ context thay vì tự tạo `WebClient.builder()` nếu mục tiêu là kiểm tra production customizers/observability. Cấu hình stub URL trên builder được cô lập theo test, dùng `StepVerifier` với bounded verify, và kiểm tra `RecordedRequest` như phần 10. Tránh thay connector/codec trong test nếu bug nằm chính ở cấu hình production connector/codec.

## 14. Đồng bộ hóa threads: điều khiển điểm xảy ra sự kiện bằng signal

Để kiểm tra concurrency, test đôi khi cần buộc hai operations cùng bắt đầu hoặc một callback đợi tới khi trạng thái cụ thể đã sẵn sàng. `Thread.sleep` không bảo đảm sự kiện xảy ra; dùng synchronization primitives:

| Primitive | Công dụng | Khi nên dùng |
| --- | --- | --- |
| `CountDownLatch` | Đợi một hoặc N signals | Xác nhận workers đã đến checkpoint |
| `CyclicBarrier` | Cho N participants cùng đi qua barrier | Test interleaving đồng thời cố ý |
| `Phaser` | Đồng bộ nhiều phases linh hoạt | Multi-step concurrency scenario |
| `CompletableFuture` | Đại diện hoàn tất/result/error async | HTTP async và composition |
| `AtomicInteger/AtomicBoolean` | State thread-safe đơn giản | Đếm callback, cancellation, attempts |
| Reactor `StepVerifier` | Reactive next/error/complete/cancel signals | WebClient/Mono/Flux |
| `VirtualTimeScheduler` | Advance Reactor scheduled time | Retry/backoff/timeout operator tests |

### 14.1. `CountDownLatch` thay `Thread.sleep`

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class ExplicitSignalTest {
    @Test
    void waitsForWorkerSignalInsteadOfGuessingSchedule()
            throws Exception {
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        ExecutorService pool = Executors.newSingleThreadExecutor();

        try {
            Future<String> result = pool.submit(() -> {
                started.countDown();
                if (!release.await(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Release signal not received");
                }
                return "done";
            });

            assertTrue(started.await(2, TimeUnit.SECONDS));
            // Test biết worker đã bắt đầu, không đoán thời điểm.
            release.countDown();
            assertEquals("done", result.get(3, TimeUnit.SECONDS));
        } finally {
            release.countDown();
            pool.shutdownNow();
            assertTrue(pool.awaitTermination(3, TimeUnit.SECONDS));
        }
    }
}
```

Đây là concurrency unit test, không phải HTTP test. Nó minh họa cách điều khiển interleaving ở tầng ứng dụng. Khi ứng dụng HTTP dùng executor tự tạo, thêm test với local HTTP stub để xác minh context propagation, pool saturation và cancellation trong thực tế.

### 14.2. Đừng giả định `CountDownLatch` giải quyết mọi race

Latch cho biết một thread đã phát tín hiệu, không chứng minh toàn bộ side effects đã được commit hoặc tất cả callbacks đã hoàn tất. Phải đặt signal **sau** sự kiện bạn muốn quan sát, và await future/publisher terminal state. Không dùng cùng latch xuyên nhiều test runs nếu nó không được reset rõ ràng.

### 14.3. Khi test song song, tránh assert thứ tự network arrival

Nếu hai requests độc lập, kiểm tra:

- Responses theo request IDs/paths.
- Tập routes đã được stub nhận.
- Số attempts.
- Thời gian hoàn tất trong deadline.

Đừng assert `firstRecordedRequest.path == "/A"` chỉ vì code gọi A trước B, trừ khi chính contract yêu cầu thứ tự đó và code sử dụng cơ chế synchronization/sequencing rõ ràng.

## 15. Retry, deadline và idempotency: cô lập state giữa các attempts

Một HTTP operation có thể gửi nhiều requests khi có retry. Test cần làm rõ:

- **Logical operation:** một yêu cầu nghiệp vụ từ caller.
- **HTTP attempt:** một request thực sự đã được gửi.
- **Retry decision:** lỗi/status nào được phép retry, với giới hạn nào.
- **Outcome uncertainty:** client không nhận response không chứng minh server chưa commit.

### 15.1. Ma trận policy

| Operation/error | Thường an toàn để retry? | Điều kiện quan trọng |
| --- | --- | --- |
| GET idempotent gặp `503` | Có thể | Bounded attempts, backoff, budget |
| GET gặp `404` | Thường không | Trừ contract eventual consistency được định nghĩa |
| GET gặp `429` | Có thể | `Retry-After`, rate-limit policy |
| POST payment timeout sau khi gửi body | **Không tự động** | Idempotency key + reconciliation |
| PUT idempotent theo resource | Có thể | Body replayable, server contract và concurrency control |
| PATCH tùy nội dung | Phụ thuộc | Không phải mọi PATCH đều idempotent |
| TLS certificate validation failure | Không | Sửa trust/config, không retry storm |
| Connect refused trước khi gửi bytes | Có thể với policy | Still account for total budget và failover target |

### 15.2. Assert attempts qua server, không chỉ kết quả

Giả sử retry policy được viết ở adapter. Test:

```text
server.enqueue(503)
server.enqueue(200)
call gateway.getOrder("ord-test-42") once
assert result == expected order
assert server.getRequestCount() == 2
assert first and second request URI == /orders/ord-test-42
assert Authorization scoped correctly on both
assert Idempotency-Key stable if the operation requires it
```

Không thay hai HTTP attempts bằng hai lần gọi mapper với DTO khác nhau. Nếu HTTP client/SDK cũng có retry ngầm, số `RecordedRequest` có thể vượt mong đợi; kiểm kê retry ở **mọi** layers thay vì tăng assertion count cho pass.

### 15.3. Retry backoff test không cần network ở mọi nhánh

Một chiến lược tốt:

1. Unit test retry policy với fake clock/scheduler hoặc `StepVerifier.withVirtualTime`: kiểm tra số attempts, policy, backoff, jitter và deadline.
2. Một vài integration tests qua MockWebServer: kiểm tra wiring HTTP request thực, `429/503` response handling, replayable body và auth headers.
3. Fault-injection tests chọn lọc: TCP reset/slow headers/stream abort, xác minh decision phù hợp.

Nên inject nguồn randomness hoặc tắt jitter trong policy unit tests, nhưng giữ jitter trong production để tránh synchronized retry storms. Không ràng buộc real network tests vào những khoảng delay vài milliseconds.

### 15.4. Idempotency key là dữ liệu của logical operation

Với POST có cơ chế idempotency, tạo key **một lần cho logical operation**, không tự phát key mới ở mỗi attempt:

```java
String logicalRequestId = "payment-test-42";
String idempotencyKey = "idem-" + logicalRequestId;

// Retry policy sử dụng lại idempotencyKey qua mọi attempt.
// Test đọc RecordedRequest của TỪNG attempt và so sánh header.
```

Không dùng `UUID.randomUUID()` trực tiếp trong retry loop rồi assert “mỗi attempt có một header” — test sẽ bỏ qua lỗi nghiệp vụ nghiêm trọng: mỗi retry được coi là giao dịch mới. Dùng deterministic test key và kiểm tra equality qua attempts.

## 16. Cô lập authentication, cookies, cache và tracing khi chạy song song

HTTP client test isolation không chỉ là mỗi test có một JSON fixture riêng. **Client instance, cookie jar, credential provider, cache và tracing context** cũng có thể giữ trạng thái giữa calls.

### 16.1. Các cách rò trạng thái thường gặp

| State được chia sẻ | Biểu hiện | Test cần chứng minh |
| --- | --- | --- |
| `RestClient.defaultHeader(Authorization, tokenA)` global | Tenant B nhận token A | Header của mỗi request thuộc đúng principal |
| Singleton token provider mutable | Requests đồng thời lấy token sai | Provider scope/immutability đúng |
| `CookieManager` global | Session A xuất hiện trong request B | Cookie store theo principal/tenant hoặc disable cookie |
| Shared Redis cache key theo URL | Response A được dùng cho B | Key có partition đã xác thực hoặc không cache |
| Reactor Context / ThreadLocal | Trace/tenant context lẫn request | Context propagation và cleanup |
| Client interceptor toàn cục | Một test thêm filter rồi test khác nhận | Build instance mới hoặc restore configuration |
| Shared `MockWebServer` dispatcher/queue | Request B dùng response A | Stub riêng hoặc router deterministic |

### 16.2. Hai requests cùng resource, khác token

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class TenantHeaderIsolationTest {
    @Test
    void eachRequestCarriesOnlyItsOwnCredential()
            throws Exception {
        MockWebServer partner = new MockWebServer();
        partner.enqueue(new MockResponse()
            .setBody("A"));
        partner.enqueue(new MockResponse()
            .setBody("B"));
        partner.start();

        try {
            HttpClient http = HttpClient.newHttpClient();
            var uri = partner.url("/v1/orders/42").uri();

            HttpRequest forA = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(2))
                .header("Authorization", "Bearer test-token-A")
                .GET().build();
            HttpRequest forB = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(2))
                .header("Authorization", "Bearer test-token-B")
                .GET().build();

            http.send(forA, HttpResponse.BodyHandlers.ofString());
            http.send(forB, HttpResponse.BodyHandlers.ofString());

            var a = partner.takeRequest(2, TimeUnit.SECONDS);
            var b = partner.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(a);
            assertNotNull(b);
            assertEquals("Bearer test-token-A",
                a.getHeader("Authorization"));
            assertEquals("Bearer test-token-B",
                b.getHeader("Authorization"));
        } finally {
            partner.shutdown();
        }
    }
}
```

Test minh họa chạy **tuần tự**, vì khi requests cùng path chạy song song, không thể mặc định request A đến server trước B. Với concurrency test, gắn request correlation ID test riêng và assert mapping theo ID hoặc dùng separate routes/dispatcher, không dựa vào request order.

Test này xác minh **headers được gửi**; không tự chứng minh business authorization trên server. Với shared cookie jar hoặc cache, bổ sung test thực để bảo đảm identity không rò giữa requests.

### 16.3. Header secrets trong test output

Các test credentials ở trên là chuỗi **giả**, không dùng token production. Khi assertions thất bại, tránh ghi nguyên `Authorization` hoặc full HTTP headers vào CI logs. Đặt assertions với giá trị giả trong test là chấp nhận được, nhưng production-trace/logging filters phải redact `Authorization`, `Cookie`, `Proxy-Authorization`, `X-Api-Key` và signed URL query.

### 16.4. Không dùng `SecurityContextHolder`/MDC ngầm ở async callback

`ThreadLocal` của test thread không tự truyền sang mọi callback thread. Với WebClient/Reactor, context propagation phụ thuộc Reactor Context và Spring/Micrometer integration; với `CompletableFuture`, phụ thuộc executor/decorator. Test phải đặt principal/correlation context **theo cơ chế production**, không chỉ set `ThreadLocal` trong test rồi giả định callback đọc được.

Đối với logging MDC, dọn scope trong `finally` hoặc dùng API context-management có lifecycle rõ. Không ghi trace ID/tenant ID tùy ý vào **low-cardinality metric labels**, vì sẽ tăng số time series.

## 17. Resource lifecycle: test kết thúc không có nghĩa I/O đã kết thúc

Một bài test qua HTTP socket có thể để lại:

- Listening port chưa đóng.
- Executor threads đang chờ.
- Response `InputStream` chưa consume/close.
- Reactive subscription còn active.
- Connection pool keep-alive và background eviction tasks.
- Pending futures hoàn tất sau khi fixture đã bị dọn.
- WireMock admin mappings/recordings tồn tại giữa các tests.

### 17.1. Cleanup theo nguyên tắc đối xứng

| Resource được tạo | Cleanup tương ứng | Thời điểm |
| --- | --- | --- |
| `MockWebServer.start()` | `shutdown()` | `finally`/`@AfterEach`/`@AfterAll` |
| Java `ExecutorService` | `shutdown()`/`shutdownNow()` và await termination | Sau future completion/cancel |
| JDK `HttpResponse<InputStream>` | Đóng body stream | Khi đọc xong hoặc fail |
| OkHttp `Response` | `close()`/`use` pattern tương ứng | Khi xử lý response |
| WebClient streaming `Flux` | Consume/cancel subscription, cleanup connector | Theo lifecycle publisher |
| WireMock server | `stop()`/reset mappings/request journal | Theo per-test/per-suite ownership |
| Redis cache namespace | Xóa keys thuộc namespace test | Kết thúc suite, không xóa shared DB bừa |
| Security/MDC context | Close scope/clear | Cuối mỗi test hoặc callback |
| Test temporary file | Delete trong thư mục do test sở hữu | Sau khi test dừng I/O |

Không luôn đóng toàn bộ HTTP connection pool ở cuối **mỗi request**; production cần reuse connections. Nhưng nếu test tự tạo một transport/client có resource owner riêng, nên dọn resource theo API phiên bản đó. Chẳng hạn JDK 17 `HttpClient` không có cùng lifecycle close/shutdown API như các JDK mới hơn; không copy ví dụ `client.close()` từ version khác rồi giả định Java 17 hỗ trợ.

### 17.2. Streaming response cần đóng body

Ví dụ với JDK `HttpClient` streaming:

```java
import java.io.InputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

HttpResponse<InputStream> response = http.send(
    request, HttpResponse.BodyHandlers.ofInputStream());
try (InputStream body = response.body()) {
    byte[] firstBytes = body.readNBytes(1024);
    // Assert hoặc parse dữ liệu cần thiết.
}
```

Đây là **mảnh ví dụ**, giả định `http` và `request` đã được dựng; `readNBytes(1024)` vẫn có thể chờ nếu stream chưa đủ dữ liệu, nên test cần request/body deadlines phù hợp. Đừng chỉ đọc 1 KB rồi bỏ stream mà không close. Với response body lớn hoặc không kết thúc, cần thiết kế cancellation/resource cleanup test riêng.

### 17.3. Thứ tự shutdown khi còn async tasks

Trình tự nên là:

1. Hoàn tất hoặc cancel các futures/subscriptions thuộc test.
2. Đợi terminal signals/cleanup trong giới hạn hữu hạn.
3. Đóng response bodies/streams.
4. Dừng executors/clients mà test sở hữu.
5. Dừng local server.

Nếu dừng server đầu tiên, các futures đang chạy có thể nhận `Connection reset` do chính test teardown tạo ra, làm báo cáo lỗi khó phân biệt với lỗi production code. Dùng `finally` để bảo đảm cleanup cả khi assertion fail; không dựa vào code sau `assertEquals` nếu test có thể ném exception trước đó.

### 17.4. Không tự “reset” trạng thái của test khác

Với shared WireMock instance hoặc một service sandbox chung, `resetAll()` trong `@AfterEach` có thể xóa stubs của test khác chạy song song. Nếu muốn chạy parallel:

- Một server instance riêng mỗi test; hoặc
- Tách namespaces/routes và request journals, sử dụng dispatcher deterministic; hoặc
- Có lock/parallelism policy rõ nếu thực sự phải dùng shared server.

Không gọi `resetAll()` trên một shared instance để giải quyết race mà không hiểu ownership; nó có thể tạo flakiness còn khó tìm hơn.

## 18. CI parallelism: cô lập từng test trước khi tăng tốc

Khi chạy JUnit parallel, cùng một JVM có thể thực thi nhiều tests trên nhiều threads. Nếu bật nhiều forks/containers, mỗi process còn có hệ thống ports, caches và resources riêng. Một thiết kế ổn định cần giải quyết cả **test-level isolation** lẫn **shared system pressure**.

### 18.1. Các quyết định CI

| Quyết định | Ưu tiên |
| --- | --- |
| Local stub port | Cấp phát ephemeral port, không hardcode |
| Fixture/data namespace | Per-test immutable IDs và không dùng production data |
| Test timeout | Có limit cho each future/request/verify và overall CI stage |
| Virtual time | Dùng cho policy/scheduler tests; không thay HTTP network tests |
| Network error tests | Chạy có kiểm soát, ít phụ thuộc wall-clock |
| Test class lifecycle | Biết per-method vs per-class, không dùng shared mutable state |
| WireMock/MockWebServer | Per-test server hoặc deterministic dispatcher + scoped reset |
| HTTP client transport | Reuse theo purpose; isolate stateful cookies/tokens/pools |
| Spring context caching | Kiểm tra dynamic property/port ownership |
| Retry on test failure | Không biến auto-rerun thành cách che flaky tests |
| Failure artifacts | Redact secrets, có request method/path/status/trace |
| Resource limits | Giới hạn threads, sockets, open files, body size |

### 18.2. Một số tests không nên song song

Nếu test thay global system properties, JVM default timezone, static tracer, singleton cache hoặc mock static methods, nên refactor để inject dependencies. Nếu không thể, đánh dấu resource lock/không chạy song song có chủ đích, không trông vào may mắn. Với JUnit 5 có `@ResourceLock`/`@Execution(SAME_THREAD)` cho các trường hợp cụ thể; đây là biện pháp tạm hoặc policy xác định, không phải thay thế isolation design.

### 18.3. Flaky test cần được điều tra, không chỉ rerun

Để khoanh vùng một test thỉnh thoảng fail:

1. Chạy riêng nhiều lần với cùng seed/config.
2. Chạy lặp lại dưới parallel CI load.
3. Kiểm tra hardcoded port, race queue/dispatcher, mutable shared state.
4. Kiểm tra `Thread.sleep`, quá nhiều assertions theo time, thiếu bounded wait.
5. Xem futures/subscriptions có còn chạy sau test không.
6. Kiểm tra cleanup socket/threads và Spring context reuse.
7. Chỉ sau đó mới xét timeout budget hợp lý cho runner.

Không tăng timeout 100 ms thành 30 giây một cách mù quáng: điều đó có thể khiến test chậm hơn mà vẫn bỏ qua race thật. Cần xác định **tín hiệu completion đúng** và **deadline hợp lý**.

## 19. Ma trận kiểm thử bốn ranh giới cô lập

Từ một adapter gọi partner, có thể tạo test matrix theo cả **dữ liệu**, **địa chỉ**, **thời gian** và **kết quả async**:

| Kịch bản | Cách test | Assertion quan trọng |
| --- | --- | --- |
| Hai calls cùng URL, khác principals | Synthetic A/B tokens, ghi request | Không dùng token/cookie/cache entry của principal khác |
| Hai tests dùng cùng fixture ID | Fixtures immutable hoặc per-test namespace | Không ảnh hưởng qua lại khi chạy song song |
| Hai tests cần listening HTTP server | Mỗi test `MockWebServer.start()` cổng động | Không collision, client gọi đúng stub |
| Hai requests đồng thời tới một stub | Dispatcher định tuyến theo URI | Response theo identity, không theo arrival order |
| Redirect đổi hostname/port | Source/target servers | Không gửi credentials sang target ngoài allowlist |
| Response headers đến muộn | `setHeadersDelay` + client request timeout | HTTP timeout được phát trong harness deadline |
| Connect timeout | Controlled proxy/network connect fault | Không nhầm với delay response |
| Token sắp hết hạn | `Clock.fixed` | Refresh decision ở biên chính xác |
| Retry backoff | Reactor virtual time/fake scheduler | Đúng số attempts/budget không cần ngủ thật |
| `CompletableFuture` thành công | `get(timeout)` | Status/body đúng, request được stub ghi nhận |
| `CompletableFuture` thất bại | `ExecutionException.getCause()` | Đúng error category, không chỉ `Exception.class` |
| Future bị cancel | Cancel/await cleanup | Không coi cancel là rollback |
| `Mono` tạo nhưng chưa subscribe | Check request count trước subscribe | Stub chưa nhận HTTP |
| `StepVerifier` terminal completion | `verify(Duration)` | Next/error/complete trong test budget |
| `Mono.timeout` | Virtual time hoặc HTTP stub tùy mục đích | Phân biệt operator timeout với transport timeout |
| HTTP streaming cancel | Stub stream + cancel + resource metrics | Stream/resource release đúng contract |
| GET `503` → retry → `200` | Enqueue responses, assert attempts | Số requests thực, headers và outcome |
| POST timeout sau gửi body | Disconnect fault + idempotency policy | Không nhân đôi mutation |
| WebClient kết thúc sau teardown | Giữ `Disposable`/subscription handle | Không có background work chạm fixture đã đóng |
| Shared WireMock mappings | Per-test instance hoặc dispatcher namespaces | Không cross-test stub resets |
| Spring client đã Boot configure | Inject builder/bean trong test context | Không bỏ qua timeout/auth/observation customizers |
| Slow CI runner | Await signals, rộng hợp lý ở harness | Không assert wall-clock milliseconds chính xác |
| Failed test cleanup | `finally`/`@AfterEach` | Server/streams/executor không rò |
| Metrics/traces ở test | Assert bounded labels, redact secrets | Không ghi raw principal/token/URL query |

### 19.1. Test đúng tầng để giảm flakiness

Không phải mọi tình huống đều cần HTTP thật:

| Mục tiêu | Tầng nên bắt đầu |
| --- | --- |
| Token refresh trước expiry 30 giây | Unit với injected `Clock` |
| Retry backoff và jitter policy | Unit với fake scheduler/virtual time |
| JSON mapping, currency/enum | Pure mapper/codec tests |
| URI, headers, status mapping trong Spring | `MockRestServiceServer` (không socket) |
| Response timeout, reset, wire encoding | Local real HTTP socket/proxy |
| TLS trust/hostname, mTLS | HTTPS local stub có test CA |
| Distributed tracing across reactive callbacks | Boot-context + real client instrumentation test |
| Contract với partner thật | Provider verification/sandbox (suite tách biệt) |

Một bài unit test policy giả clock có thể kiểm tra hàng chục boundary cases trong vài milliseconds; chỉ một vài local HTTP tests cần chứng minh policy được wiring đúng với transport. Không nhân bản toàn bộ matrix bằng socket tests nếu chỉ làm CI chậm và flaky.

## 20. Những sai lầm phổ biến

| Sai lầm | Vấn đề | Cách sửa |
| --- | --- | --- |
| Dùng cổng `8080` trong mọi test | Port collision/call nhầm process | Stub bind ephemeral port, dùng `server.url()` |
| Mở `ServerSocket(0)` rồi đóng để lấy port | TOCTOU race giữa check và bind | Cho server stub tự bind port 0 |
| Cùng một `MockWebServer` queue cho các tests song song | Response rơi nhầm test | Per-test server hoặc dispatcher có namespace |
| Dùng `enqueue` cho concurrent calls rồi assert order | Arrival order bất định | Dispatch theo path/request key |
| Dùng mutable static fixture/map | State test A ảnh hưởng B | Immutable/per-test fixtures |
| Cùng cookie jar cho nhiều tenants | Session leakage | Isolated cookie stores và wire assertions |
| Dùng default Authorization header của tenant A trên shared client | Credential leak | Per-request credential scope |
| Cache key chỉ chứa URI | Cross-tenant response leak | Principal/tenant partition sau authorization |
| Test đặt raw production token | Secret leak qua logs/CI | Synthetic test-only credentials |
| `Thread.sleep(100)` trước assert future | Không biết callback đã hoàn tất | `get(timeout)` hoặc signal |
| Gọi `future.isDone()` ngay sau `sendAsync` | Race với scheduler | Await terminal state |
| Dùng `join()` không có deadline | Test có thể treo vô hạn | `get(timeout)`/test guard |
| Dùng `future.get(1s)` để “test HTTP timeout” | Chỉ đo harness wait | Configure client timeout và assert HTTP cause |
| Gọi `assertTimeout` quanh I/O không có timeout | Không ngắt blocking request | Client deadline + harness wait |
| Cho rằng preemptive JUnit timeout tự đóng sockets | Side effects/background I/O còn | Cleanup/cancel trong `finally` |
| Assert timeout đúng 100 ms | Nhạy với GC/CPU/network jitter | Fake clock policy, wide network bounds |
| Chỉ dùng `Clock.fixed` nhưng retry vẫn `Thread.sleep` | Không virtual hóa backoff | Inject scheduler/fake sleeper |
| Dùng `withVirtualTime` để kiểm tra TCP timeout | Không tác động lên TCP thật | Local HTTP fault stub |
| Tạo reactive chain ngoài virtual-time supplier | Scheduler có thể được capture trước | Tạo publisher trong supplier |
| Tạo `Mono` và assert server nhận request | Chưa subscribe, chưa HTTP | `StepVerifier`/subscriber |
| `subscribe()` rồi bỏ `Disposable` | Async tiếp tục sau test | Verify terminal hoặc dispose + cleanup |
| Coi `cancel(true)` chứng minh POST chưa commit | Remote side effect có thể đã xảy ra | Idempotency/reconciliation |
| `allOf` rồi giả định tự cancel sibling futures | Không phải contract | Explicit cancellation/coordination |
| Chỉ assert kết quả cuối sau retries | Không phát hiện extra attempts | Assert `getRequestCount()` và headers mỗi attempt |
| Tạo idempotency key mới ở mỗi retry | Dễ tạo duplicate business writes | One key per logical operation |
| `@DynamicPropertySource` nhưng server mới start `@BeforeEach` | Property có thể được đọc trước | Start stub trước context creation |
| Reuse Spring context với dynamic URL khác mà không kiểm soát | Bean có thể giữ port cũ | Context/URL ownership rõ |
| Test dùng `RestClient.builder()` khác production bean | Bỏ qua Boot customizers | Inject correct builder/client trong context |
| `resetAll()` trên shared WireMock đang chạy parallel | Xóa stubs của test khác | Per-test WireMock/namespace/lock |
| Không đóng response stream | Pool exhaustion và thread/socket leak | try-with-resources/cancel |
| Server shutdown trước khi futures kết thúc | Reset giả do teardown | Cancel/await trước server shutdown |
| Assert logs chứa raw headers để debug | Lộ token/cookie | Structured redacted diagnostics |
| Dùng retry rerun CI để che flaky test | Lỗi thực tồn tại lâu | Chẩn đoán race và isolation |
| Tin local HTTP stub đã kiểm tra HTTPS/TLS | Không có TLS handshake | HTTPS stub + test CA |

## 21. Bài tập tình huống và đáp án

**Tình huống 1.** Hai JUnit tests cùng bind `http://localhost:8080`. Khi chạy tuần tự đều pass, khi parallel một test fail `BindException`. Cách sửa nào đúng nhất?

**Đáp án:** Để từng `MockWebServer`/WireMock server bind ephemeral port, sử dụng URL do server cung cấp. Không tự thử port bằng `ServerSocket(0)` rồi close trước bind.

**Tình huống 2.** Test tạo `Mono<String> operation`, lập tức assert `MockWebServer.getRequestCount()==1`. Vì sao fail?

**Đáp án:** WebClient publisher thường lazy; chưa subscribe thì chưa gửi HTTP. Dùng `StepVerifier.create(operation).verify(Duration)` hoặc subscriber phù hợp, sau đó assert request.

**Tình huống 3.** `sendAsync()` trả future; test `Thread.sleep(100)` rồi `assertTrue(future.isDone())`. Thỉnh thoảng CI fail. Sửa thế nào?

**Đáp án:** Await `future.get(timeout, unit)` hoặc terminal callback/latch, assert response/error thật. Đặt client request timeout riêng và cleanup future khi cần.

**Tình huống 4.** `future.get(500ms)` ném `TimeoutException`; developer kết luận HTTP read timeout bị kích hoạt. Có chính xác không?

**Đáp án:** Không. Đây là test harness hết thời gian chờ future. Phải cấu hình HTTP request/response timeout và assert error cause từ client để chứng minh transport timeout.

**Tình huống 5.** Server stub trả headers sau 5 giây, client request timeout 400 ms, harness `get(3s)`. Lỗi nào là kết quả đúng của test?

**Đáp án:** Theo kỳ vọng JDK, future hoàn tất exceptional vì `HttpTimeoutException` và `get` ném `ExecutionException` chứa cause tương ứng. Nếu `get` tự ném `TimeoutException`, harness hết hạn mà client chưa báo lỗi mong đợi.

**Tình huống 6.** Token refresh policy kiểm tra `Instant.now()` và expiry sau 30 giây, test dùng `Thread.sleep(30_000)`. Cách tốt hơn?

**Đáp án:** Inject `Clock`, test bằng `Clock.fixed` ngay trước và tại boundary. Không đợi thời gian thực để kiểm tra phép so sánh.

**Tình huống 7.** Reactor retry policy có backoff 1, 2, 4 giây. Bạn muốn unit test số attempts mà không đợi. Dùng gì?

**Đáp án:** `StepVerifier.withVirtualTime` và `Retry.backoff` với jitter được kiểm soát. Tạo publisher trong supplier. Thêm một local-socket integration test riêng để xác minh HTTP attempts thật.

**Tình huống 8.** Hai `CompletableFuture` gọi `/A` và `/B` cùng lúc. Stub dùng `enqueue(responseA)` rồi `enqueue(responseB)`. Test đôi khi đọc response đảo thứ tự. Cách sửa?

**Đáp án:** Dùng `Dispatcher.dispatch(RecordedRequest)` theo path/request ID. Assert kết quả theo identity, không theo thứ tự request đến server.

**Tình huống 9.** Future A fail, bạn dùng `allOf(A,B)` và nghĩ B tự bị hủy. Đúng không?

**Đáp án:** Không. `allOf` không mặc định cancel sibling futures. Nếu cần fail-fast cancellation, điều phối explicit và kiểm tra cleanup cũng như side effects.

**Tình huống 10.** Test gọi `future.cancel(true)` sau POST, rồi tự động retry với key mới vì tin request cũ chưa commit. Nguy cơ?

**Đáp án:** POST có thể đã được server commit trước cancellation. Dùng idempotency key ổn định qua attempts, reconciliation và retry policy an toàn.

**Tình huống 11.** Hai tenants dùng cùng hostname khác port, client dùng `CookieManager` global. Có chắc cookie không chia sẻ giữa hai ports không?

**Đáp án:** Không. Cookie domain/path/secure rules thường không dùng port làm boundary. Isolate cookie stores/principal contexts, và assert `Cookie` headers đã gửi bằng local HTTP tests.

**Tình huống 12.** `@DynamicPropertySource` trả URL của server nhưng server chỉ start tại `@BeforeEach`. Tại sao đôi lúc Spring bean lấy URL sai?

**Đáp án:** Spring context có thể đọc dynamic property trước `@BeforeEach`. Start server trước context creation hoặc dùng cơ chế dynamic endpoint registration có lifecycle tương ứng; quản lý context caching khi nhiều classes có dynamic URLs.

**Tình huống 13.** Một test mạng fail ngẫu nhiên khi CPU runner bận; tăng timeout từ 100 ms lên 30 giây làm test xanh. Vấn đề đã được giải quyết chưa?

**Đáp án:** Chưa chắc. Có thể chỉ che race hoặc thiếu terminal await. Kiểm tra client deadline, synchronization signal, resource pressure, cleanup và lý do thật của timeout trước khi điều chỉnh giới hạn chờ.

**Tình huống 14.** Test đã khởi động MockWebServer và nhận `200` qua HTTP. Có chứng minh TLS hostname verification hoạt động?

**Đáp án:** Không nếu server dùng HTTP plain-text. Cần HTTPS stub, test certificate có SAN đúng/sai và trust policy thực; không bật trust-all.

**Tình huống 15.** Callback của test A chạy sau khi `@AfterEach` đã shutdown server. Test B đôi lúc nhận lỗi lạ. Giải pháp?

**Đáp án:** Giữ handle future/subscription, await/cancel theo contract trước khi shutdown server; dọn streams/executors và không dùng state shared giữa tests.

## 22. Checklist triển khai bộ kiểm thử HTTP client đáng tin cậy

### Dữ liệu và quyền sở hữu

- [ ] Mỗi test sử dụng fixtures tổng hợp và immutable/per-test; không dùng dữ liệu production.
- [ ] Không có static mutable fixture, mutable token cache hoặc cookie jar dùng chung ngoài policy rõ ràng.
- [ ] Tenant/principal, Authorization, Cookie và application cache context được cô lập.
- [ ] Test multi-tenant assert **headers và data thực nhận** ở stub, không chỉ khác client instance.
- [ ] Không có tests phụ thuộc execution order, static global timezone/proxy hoặc side effects của test khác.
- [ ] Logs/trace/test report redact credentials, signed URL, PII và response bodies nhạy cảm.

### Cổng và network boundary

- [ ] Server stub bind port 0/ephemeral port và giữ socket mở suốt test.
- [ ] Client lấy base URL từ server đang chạy, không hardcode localhost port.
- [ ] Có server riêng cho test hoặc Dispatcher deterministic khi chạy parallel.
- [ ] Test redirect/fallback có hai origins và assert secret không đi sai destination.
- [ ] Test HTTP socket được phân biệt với `MockRestServiceServer` (không socket) và real partner E2E.
- [ ] HTTPS, mTLS, proxy và DNS fault tests được thiết kế riêng khi production cần.

### Thời gian và bất đồng bộ

- [ ] Connect, response/read, request, logical operation và harness timeouts được phân biệt.
- [ ] Client/operation có deadline phù hợp; JUnit `get(timeout)`/`verify(Duration)` không thay timeout client.
- [ ] Token expiry/cache TTL/Retry-After policy tests dùng injected `Clock` hoặc scheduler/fake time.
- [ ] Reactor backoff/timeout operator tests dùng virtual time khi phù hợp, không giả định virtual time điều khiển TCP.
- [ ] Không dùng `Thread.sleep` hoặc assert wall-clock milliseconds chính xác để đồng bộ test.
- [ ] Future/subscription được await tới terminal state hoặc cancel/cleanup rõ.
- [ ] Concurrent requests được assert theo identity, không theo arrival order.
- [ ] Retry tests assert số attempts thực, headers, idempotency key và total budget.
- [ ] Cancellation test không mặc định chứng minh remote side effect đã rollback.

### Cleanup, Spring và CI

- [ ] Response streams, connections owned by test, futures, executors và local servers được cleanup trong `finally`/lifecycle hook.
- [ ] Spring context tests dùng đúng Boot-managed client builder/bean khi kiểm tra production wiring.
- [ ] Dynamic properties/ports có lifecycle trước Spring context initialization, không bị context cache trỏ port cũ.
- [ ] JUnit parallel tests không reset shared WireMock/client state của test khác.
- [ ] Có timeouts rõ trên CI steps và wait APIs, không có hung tests vô hạn.
- [ ] Test suite được phân tầng: pure mapper/clock, mock HTTP exchange, local HTTP socket, targeted faults, contract/E2E.
- [ ] Test flakiness được chẩn đoán bằng state/port/time/async signals, không chỉ tăng timeout hoặc rerun.
- [ ] Có coverage cho `200/404/429/503`, network timeout/reset, retry, cancellation và auth isolation theo contract.
- [ ] Khi chạy fail, logs cho biết route/method/attempt/error category đã redact mà không lộ secret.

**Ghi nhớ:** Một HTTP client test ổn định phải cô lập **dữ liệu, cổng, thời gian và vòng đời bất đồng bộ**. Hãy để stub bind **ephemeral port**, dùng **immutable test fixtures**, đặt **client deadline riêng với harness timeout**, dùng **Clock/virtual scheduler** cho logic thời gian, và **await/cancel/cleanup** futures hoặc Reactor subscriptions có chủ đích. Đối với concurrency, route responses theo request identity thay vì thứ tự đến. Đối với retry/cancel, đếm **requests thực trên wire** và không coi cancellation là rollback của server. Bộ test như vậy vừa phát hiện lỗi HTTP thực sự vừa có thể chạy song song, lặp lại trong CI mà không phụ thuộc may rủi của scheduler.





