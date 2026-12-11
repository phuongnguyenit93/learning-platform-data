# Kiểm thử hồi quy timeout, retry, redirect, cookie và giải phóng tài nguyên

Một ứng dụng chuyển từ JDK HttpClient sang Apache HttpClient 5, từ RestTemplate sang RestClient, hoặc đổi WebClient connector có thể vẫn compile và trả `200 OK` trong happy path nhưng thay đổi hành vi ở production: timeout được tính từ thời điểm khác, POST bị retry ngoài ý muốn, redirect mang Authorization sang host khác, cookie của tenant A rò sang tenant B, hoặc response body không được đóng khiến pool cạn. **Kiểm thử hồi quy khi migration phải chứng minh contract quan sát được của HTTP client vẫn được giữ**, kể cả khi mạng chậm, lỗi, redirect và cancellation.

Bài thuộc chương **Chuyển đổi client** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** — thiết kế HTTP client tin cậy từ URI, header, method, response đến authentication, timeout, retry và connection management; thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, observability và kiểm thử mạng bất thường. Chủ đề trực tiếp là **kiểm thử hồi quy timeout, retry, redirect, cookie và giải phóng tài nguyên** khi thay implementation hoặc nâng phiên bản thư viện.

> **Nguyên tắc:** Chốt contract trước khi đổi client; chạy cùng một test suite trên implementation cũ và mới; tạo fault có thể tái lập; assert kết quả HTTP/business và tài nguyên sau mọi terminal path. So sánh **behavior có ý nghĩa** thay vì buộc hai thư viện ném cùng một exception class hoặc dùng cùng cách quản lý connection nội bộ.

Ví dụ dùng Java 17+/21, JUnit 5, OkHttp MockWebServer 4.x, Spring Framework, Apache HttpClient 5 và Reactor Netty. Dependency/API signatures cần khớp version thực của dự án. Hostname, cookie, IDs và secrets trong bài đều là dữ liệu test.

## 1. Vì sao migration cần regression tests theo contract?

~~~mermaid
flowchart TD
    A["Business gateway API"] --> B["Old HTTP client"]
    A --> C["New HTTP client"]
    B --> D["Old transport + pool + cookie state"]
    C --> E["New transport + pool + cookie state"]
    D --> F["Observable behavior"]
    E --> F
    F --> G["Status, body, timing, retries, redirects, cookies, cleanup"]
~~~

Nếu chỉ test compile và một GET thành công, không thể phát hiện:

- Connect timeout cũ 500ms nhưng client mới chờ 5s.
- POST bị retry tự động sau socket reset dù server đã commit.
- Redirect 302 biến POST thành GET hoặc 307 không replay được body.
- Client mới không giữ cookie giữa requests như implementation cũ.
- Cookie jar singleton bị chia sẻ giữa tenants.
- Redirect cross-origin gửi Authorization/Cookie không được phép.
- Response error body không được consume/close.
- Cancel WebClient không release pooled DataBuffers.
- Pool leased/pending tăng sau mỗi vòng test.

### 1.1. Contract cần chốt trước

| Nhóm | Contract cần mô tả |
| --- | --- |
| Request | URI normalization, method, headers, body encoding |
| Timeout | Pool acquire, connect, TLS, response headers, body idle, overall deadline |
| Retry | Eligible methods/status/errors, attempts, backoff, Retry-After, idempotency |
| Redirect | Status codes, max hops, method/body semantics, allowed origins |
| Cookies | Store scope, domain/path/secure/expiry, persistence, isolation |
| Response | Status/error mapping, decoding, body size cap, streaming |
| Resources | Body/stream/buffer/lease release on success/error/timeout/cancel |
| Security | TLS, proxy, auth forwarding, cookie forwarding, SSRF |
| Observability | Error category, attempt count, dependency labels, no secret leakage |

### 1.2. Regression không có nghĩa behavior nội bộ phải giống nhau

Ví dụ, Apache có thể ném `ConnectionRequestTimeoutException` còn Reactor Netty ném `PoolAcquireTimeoutException`. Cả hai có thể thỏa contract **“không lấy được slot trong 500ms và được phân loại là pool-acquire timeout”**. Test nên assert error category, elapsed upper bound, request arrival/no-arrival và resource recovery, không buộc exception class giống nhau.

## 2. Migration test harness: một contract suite cho nhiều clients

Tách API business khỏi transport:

~~~java
public interface InventoryHttpGateway {
    StockResponse getStock(String sku);
    OrderResult createOrder(CreateOrder request, String idempotencyKey);
}
~~~

Tạo implementation cũ và mới cùng implement interface; test contract gọi cả hai. Test không cần biết client bên trong là JDK, Apache, RestClient hay WebClient.

### 2.1. Parameterized contract tests

~~~java
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

record GatewayFixture(
        String name,
        InventoryHttpGateway gateway) {}

class InventoryGatewayContractTest {
    static Stream<GatewayFixture> implementations() {
        return Stream.of(
                new GatewayFixture("old-client", oldGateway()),
                new GatewayFixture("new-client", newGateway()));
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("implementations")
    void successfulReadPreservesContract(
            GatewayFixture fixture) {
        StockResponse response =
                fixture.gateway().getStock("SKU-42");

        assertEquals("SKU-42", response.sku());
        assertTrue(response.available());
    }
}
~~~

`oldGateway()` và `newGateway()` là fixture factory của test project. Với mỗi test case, dựng **fresh client state**, fake servers và cookie store riêng; không dùng cùng một mutable client/cookie jar giữa các test trừ khi đang kiểm persistence.

### 2.2. Những gì nên so sánh

- Business result/status/body schema.
- Request method/path/headers/body đến server.
- Number of physical attempts và side effects.
- Timing nằm trong budget.
- Redirect destinations và headers thực gửi.
- Cookie state theo origin/tenant.
- Pool/buffer state sau terminal event.
- Error category và retryability.

Không nhất thiết so exact error message, thread name, connection reuse socket ID, header ordering hoặc nội bộ event loop giữa hai libraries.

## 3. Dựng deterministic fake servers

Test network behavior bằng server local, không phụ thuộc Internet hoặc production dependency.

### 3.1. MockWebServer response sequence

~~~java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

try (MockWebServer server = new MockWebServer()) {
    server.enqueue(new MockResponse()
            .setResponseCode(503)
            .setHeader("Retry-After", "0")
            .setBody("{\"error\":\"temporary\"}"));
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("{\"available\":true}"));
    server.start();

    String baseUrl = server.url("/").toString();
    // Tạo gateway/client trỏ tới baseUrl trong test.
}
~~~

### 3.2. Latches thay cho sleep cố định

Dùng `takeRequest(timeout)`, `CountDownLatch`, `QueueDispatcher` hoặc test server handler có latches để đồng bộ:

- Request đã tới server.
- Server đã gửi headers.
- Server đang giữ body stream.
- Client đã cancel/close.
- Server được phép gửi phần body còn lại.

Không dùng `Thread.sleep(2000)` để giả định một request đã tới server. Sleep chỉ làm test chậm và flaky; test cần chờ **observable signal** với deadline hữu hạn.

### 3.3. Một server hay hai servers?

Redirect cross-origin và cookie isolation cần ít nhất hai origins/ports:

~~~text
origin A: http://127.0.0.1:portA
origin B: http://127.0.0.1:portB

A /start -> 302 Location: B/target
B /target -> capture Authorization, Cookie, custom headers
~~~

Hai ports trên cùng loopback vẫn là **hai origins khác nhau**. Không dùng hostname alias giả nếu client resolver không được cấu hình rõ; capture đúng headers tại B để chứng minh không có leak.

## 4. Timeout: phân biệt từng phase

Không có một “timeout” duy nhất. Một logical call có thể trải qua:

~~~text
Overall deadline
  + pool/connection acquire
  + DNS resolution
  + TCP connect
  + TLS handshake
  + wait for response headers
  + read response body (idle gaps)
  + decode / downstream processing
~~~

| Phase | Fault fixture | Assertion |
| --- | --- | --- |
| Pool acquire | Giữ lease A, call B | B fail trong acquire budget; server chưa nhận B |
| Connect | Destination test không accept | Connect failure/timeout trong budget |
| TLS | Test server giữ handshake hoặc cert sai | Handshake deadline/fail closed |
| Response headers | Server nhận request nhưng giữ headers | Request/response deadline |
| Body read | Headers trả ngay, body drip hoặc ngừng | Read-idle/overall timeout theo contract |
| Overall | Mỗi phase chậm vừa phải, tổng vượt deadline | Call kết thúc trước global deadline |

### 4.1. Định nghĩa contract theo elapsed upper bound

~~~text
pool acquire timeout: 400ms
connect timeout: 700ms
response/header timeout: 2s
overall operation deadline: 3s
test assertion upper bound: phase budget + scheduler margin
~~~

Đây là **fixture minh họa**. CI runner không real-time; tránh assert đúng 400ms ± 5ms. Assert lỗi đúng phase và kết thúc trước một upper bound có margin, ví dụ 1.5s cho acquire timeout 400ms. Kiểm server arrival để xác định request có được gửi hay chưa.

### 4.2. JDK HttpClient timeout

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(700))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();
~~~

`connectTimeout` thuộc client; `HttpRequest.timeout` thuộc request. Với `BodyHandlers.ofInputStream()` hoặc `ofPublisher()`, response có thể được trả cho caller trước khi body stream được consume hết; cần test riêng body-read lifecycle và application deadline. Không kết luận `request.timeout` bảo vệ mọi custom streaming consumer tới EOF theo cùng semantics ở mọi JDK version.

### 4.3. Apache HttpClient 5 timeouts

Apache phân biệt connection-request (pool lease), connect và response/socket timeout. API cấu hình thay đổi giữa minor versions, vì vậy test nên gọi factory hiện dùng và kiểm behavior qua fake server. Khi đổi version, xác minh đúng loại `Timeout`/`ConnectionConfig`/`RequestConfig` đã được áp, không chỉ assert bean chứa duration.

### 4.4. Reactor Netty response timeout

`HttpClient.responseTimeout(Duration)` của Reactor Netty áp dụng giới hạn thời gian giữa các network-level reads theo semantics/version của connector; không nên mặc định coi đó là global deadline từ lúc bắt đầu tới khi business xử lý xong. Kết hợp acquire timeout, connect timeout, response timeout và deadline ở application layer.

### 4.5. Test timeout phải có negative/positive controls

Mỗi phase test nên có:

1. **Positive control:** response nhanh, call thành công.
2. **Fault case:** chỉ cố ý làm chậm phase mục tiêu.
3. **Negative control:** fault ở phase khác không bị phân loại nhầm.
4. **Recovery:** request kế tiếp thành công sau timeout/cancel.

Ví dụ response-header timeout không nên chỉ assert `TimeoutException`; server log phải chứng minh đã nhận request nhưng chưa gửi headers. Pool-acquire timeout thì server chưa nhận request B.

## 5. Retry: kiểm tra số lần gửi thực, không chỉ kết quả cuối

Một client có thể trả kết quả cuối cùng `200` sau khi gửi ba physical requests. Nếu chỉ assert DTO cuối, migration có thể vô tình tạo duplicate writes, tăng latency và tăng tải downstream.

### 5.1. Phân biệt logical call và physical attempt

~~~text
Logical operation: reserve inventory
  attempt 1 -> 503
  backoff
  attempt 2 -> 503
  backoff
  attempt 3 -> 200

Business result: success
Physical HTTP requests: 3
~~~

Mỗi attempt cần được quan sát riêng trong test server, metrics và traces; logical operation chỉ trả một business result. Không để retry policy của library tự chồng với retry của service layer, gateway hoặc message consumer.

### 5.2. Ma trận retry cần chốt

| Failure | Có retry? | Điều kiện |
| --- | --- | --- |
| Pool acquire timeout trước khi gửi request | Có thể | Còn deadline, operation safe |
| Connect failure trước khi request bytes gửi | Có thể | Client biết chắc request chưa được server xử lý hoặc operation idempotent |
| Read timeout sau khi gửi request | Không tự động | Outcome có thể ambiguous |
| HTTP 429 | Có thể | Tôn trọng Retry-After/quota/deadline |
| HTTP 502/503/504 | Có thể | Method/body replayable, retry budget còn |
| HTTP 400/401/403/404/422 | Thường không | Cần sửa request/auth/resource, không phải transient |
| TLS certificate/hostname failure | Không | Security/config failure |
| JSON decode/schema failure | Không mặc định | Retry thường lặp cùng lỗi |
| Cancellation do caller/shutdown | Không | Không tạo work mới sau cancel/drain |

Đây là policy ví dụ; business contract quyết định status nào transient. Không retry mọi exception bắt được chỉ vì “HTTP client lỗi”.

### 5.3. Retry non-idempotent POST là rủi ro lớn

~~~text
Orders -> POST /payments (attempt 1)
Payment service commits payment
Network drops response before Orders receives it
Orders sees read timeout
Orders retries POST (attempt 2)
Payment service commits a second payment
~~~

Một read timeout không chứng minh server chưa nhận request. Với POST side effect, dùng idempotency key/operation ID được server enforce, hoặc query/reconcile trạng thái trước khi retry. Client chỉ gửi header `Idempotency-Key` không đủ; server phải implement deduplication và retention semantics.

### 5.4. Request body có replay được không?

Retry chỉ có thể gửi lại body khi source còn dùng được:

- Byte array/String/immutable DTO đã serialize: thường có thể tạo body mới cho mỗi attempt.
- File: mở stream mới/seek về đầu mỗi attempt, kiểm file chưa đổi.
- InputStream một lần: không replay được nếu không buffer/tee theo giới hạn.
- Reactive publisher: có thể cold/replayable hoặc hot/one-shot; phải xác minh subscription semantics.
- Multipart upload: boundary, file stream và idempotency cần được kiểm thử.

Không buffer body không giới hạn chỉ để retry. Với payload lớn, dùng resumable upload/chunk IDs hoặc tắt retry tự động.

### 5.5. Retry-After

HTTP `Retry-After` có thể chứa số giây hoặc HTTP date. Test cần:

1. Server trả `429`/`503` kèm `Retry-After`.
2. Client không retry sớm hơn mức policy cho phép.
3. Delay không vượt remaining deadline; có cap nếu date ở quá xa.
4. Invalid header không làm crash parser hoặc sleep vô hạn.
5. Cancellation/shutdown trong backoff dừng scheduled retry.

Không dùng `Thread.sleep` trong request thread cho backoff nếu ứng dụng cần concurrency; dùng scheduler/async delay có cancellation và deadline.

### 5.6. Test số attempts và side effects

~~~java
try (MockWebServer server = new MockWebServer()) {
    server.enqueue(new MockResponse().setResponseCode(503));
    server.enqueue(new MockResponse().setResponseCode(503));
    server.enqueue(new MockResponse().setResponseCode(200)
            .setBody("{\"available\":true}"));
    server.start();

    StockResponse result = gateway(server.url("/").toString())
            .getStockWithRetry("SKU-42");

    assertTrue(result.available());
    assertEquals(3, server.getRequestCount());
}
~~~

`getRequestCount()` ở đây là tổng requests mà MockWebServer nhận. Test production-grade còn assert mỗi request có cùng logical correlation/idempotency key, attempt counter theo policy, đúng delay window và không có requests thứ tư.

## 6. Retry không được nhân bản ở nhiều tầng

Nếu HTTP library cho 2 attempts, service retry cho 3 attempts và queue redelivery cho 4 lần, số calls tối đa có thể lên tới `2 × 3 × 4 = 24`. Đây là retry amplification.

~~~mermaid
flowchart TD
    A["Message delivery: up to 4"] --> B["Service retry: up to 3"]
    B --> C["HTTP client retry: up to 2"]
    C --> D["Upstream physical attempts: up to 24"]
~~~

### 6.1. Contract một owner retry

Chọn một layer sở hữu retry cho từng failure class:

- HTTP transport có thể retry connect failures an toàn trước khi gửi bytes.
- Service layer sở hữu retry business-aware với idempotency/deadline.
- Queue consumer sở hữu redelivery của job/message với durable state.
- Các layers khác không tự retry lại cùng operation.

Nếu không thể tránh nhiều layers, tính tổng attempts/deadline và test upper bound end-to-end.

### 6.2. Kiểm thử retry storm

Mock server trả 503 liên tục; chạy N callers đồng thời:

- Đếm physical requests trên server.
- Xác nhận max attempts per logical operation.
- Xác nhận backoff/jitter phân tán theo policy.
- Xác nhận deadline giới hạn tổng thời gian.
- Xác nhận cancellation không còn scheduled retries.
- Xác nhận pool pending/active về baseline sau khi test kết thúc.

Không assert exact random jitter sequence; assert nằm trong range và tổng request rate không vượt quota.

## 7. Redirect: status code có semantics khác nhau

Redirect không phải chỉ là đổi URL. Method và body có thể thay đổi:

| Status | Semantics phổ biến với redirect | Điều cần test |
| --- | --- | --- |
| 301 | Permanent; client behavior với POST có thể chuyển thành GET theo compatibility policy | Method/body và caching |
| 302 | Found; legacy behavior thường chuyển POST thành GET ở nhiều clients | Method/body |
| 303 | Follow-up thường là GET (hoặc HEAD) | Không gửi lại body POST |
| 307 | Temporary; giữ method/body | Body phải replayable |
| 308 | Permanent; giữ method/body | Body phải replayable, cache semantics |

Behavior cụ thể còn tùy client/version/redirect strategy. Không dùng một test `302` để suy mọi redirect status.

### 7.1. Redirect policy là security policy

- Tắt redirect nếu destination phải được kiểm soát chặt.
- Giới hạn max hops và phát hiện loop.
- Allowlist scheme/host/port theo dependency.
- Revalidate DNS/IP/SSRF policy cho destination mới.
- Không forward Authorization, Proxy-Authorization, Cookie hoặc internal headers sang origin không tin cậy.
- Với HTTPS → HTTP, không downgrade credentials hoặc dữ liệu nhạy cảm.
- Ghi redirect chain đã sanitize, không log signed URL/token query.

### 7.2. JDK HttpClient redirect modes

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

JDK có các lựa chọn `NEVER`, `NORMAL` và `ALWAYS`. `NORMAL` không follow HTTPS → HTTP downgrade theo policy của JDK; `ALWAYS` follow rộng hơn. Những giá trị này **không thay destination allowlist hoặc auth policy**. Test actual requests, methods và headers ở destination, không chỉ assert builder getter.

### 7.3. Apache/Spring redirect behavior

Apache HttpClient 5 có redirect strategy/configuration riêng; Spring RestClient/WebClient phụ thuộc request factory/connector. Không mặc định `RestClient` tự follow redirects giống JDK hoặc Apache. Xác định redirect owner (transport hay application) và tránh follow hai lần ở hai layers.

### 7.4. Cross-origin redirect test

Dựng server A và B trên hai ports:

1. A trả `302 Location: http://127.0.0.1:portB/target`.
2. Request ban đầu có `Authorization: Bearer fake-secret`, `Cookie` và `X-Correlation-ID`.
3. B capture toàn bộ request headers.
4. Assert headers nhạy cảm bị strip theo policy; chỉ các headers được cho phép mới được giữ.
5. Test riêng 307/308 để kiểm method/body có replay theo contract.

Không chỉ assert response cuối `200`; điều quan trọng là **những gì đã được gửi tới B**.

### 7.5. Redirect loop và hop limit

Mock A → B → A → B; assert client dừng sau max hops và phân loại redirect-loop/max-redirects. Không để redirect loop chiếm threads hoặc retry budget vô hạn.

## 8. Redirect có ảnh hưởng cookies và authentication

Cookies được chọn theo domain/path/secure attributes; Authorization thường được quản lý theo origin/auth strategy. Một redirect cùng host nhưng path khác có thể gửi tập cookies khác; redirect sang host khác không được tùy tiện mang credential.

| Tình huống | Kỳ vọng cần kiểm |
| --- | --- |
| Same-origin, path nằm trong cookie Path | Cookie hợp lệ được gửi |
| Same-origin, path ngoài cookie Path | Cookie không được gửi |
| Host-only cookie redirect sang subdomain | Không gửi sang subdomain |
| Domain cookie có domain match | Có thể gửi nếu còn hiệu lực/secure rules pass |
| HTTPS → HTTP với Secure cookie | Không gửi Secure cookie qua HTTP |
| Cross-origin redirect | Authorization/cookies không được leak theo policy |
| 307/308 giữ POST body | Auth/cookie vẫn theo destination policy, body replayability riêng |

Không giả định mọi Java HTTP clients triển khai SameSite giống browser; Java server-side HTTP client không phải browser security context.

## 9. Cookie jar: persistence, scope và isolation

Cookie là state giữa requests. Khi migration, implementation mới có thể không lưu cookie, lưu ở scope khác hoặc tự động gửi cookie tới destination khác với policy mong muốn.

### 9.1. Thuộc tính cần kiểm thử

| Attribute | Ý nghĩa | Regression case |
| --- | --- | --- |
| Name/Value | Cặp key/value | Nhiều cookies cùng response |
| Domain | Host/domain được phép nhận | Host-only vs domain cookie |
| Path | Request path được gửi cookie | API path vs admin path |
| Secure | Chỉ gửi qua secure transport | HTTPS vs HTTP |
| HttpOnly | Browser script không được đọc | Không đồng nghĩa Java HTTP client không được gửi |
| Max-Age | Thời hạn theo giây | Expire sau thời gian |
| Expires | Expiry date | Expire theo clock/date |
| SameSite | Browser cross-site sending policy | Java client không mặc định là browser |

**Cookie không được scope theo port.** Hai URLs có cùng host/path nhưng port khác nhau vẫn có thể match cookie theo domain/path rules. Trong khi đó, HTTP origin gồm scheme, host và port. Vì thế “cross-origin redirect” không đồng nghĩa cookie chắc chắn bị strip. Test phải mô phỏng đúng host/domain semantics, không dùng port khác nhau rồi kết luận cookie isolation đã được chứng minh.

### 9.2. JDK HttpClient dùng CookieHandler

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;

CookieManager cookieManager =
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(cookieManager)
        .build();
~~~

CookieManager này giữ cookie store trong memory. Dùng cùng client/manager có thể giữ session giữa calls; tạo manager riêng cho từng tenant/session khi cần isolation. `CookiePolicy.ACCEPT_ORIGINAL_SERVER` là policy của Java CookieHandler, không phải một authorization policy cho business application.

### 9.3. Apache HttpClient 5 CookieStore

~~~java
import org.apache.hc.client5.http.cookie.BasicCookieStore;
import org.apache.hc.client5.http.impl.classic.HttpClients;

BasicCookieStore cookieStore = new BasicCookieStore();

CloseableHttpClient client = HttpClients.custom()
        .setDefaultCookieStore(cookieStore)
        .build();
~~~

Cookie store là state được gắn vào client context/configuration. Nếu chia sẻ cùng `BasicCookieStore` giữa tenant users, session cookie có thể bị dùng nhầm. Thiết kế store per authenticated session hoặc một client isolation strategy có kiểm soát; không để một singleton mutable cookie store chứa cookies của mọi người dùng.

### 9.4. WebClient không tự động là browser cookie jar

`WebClient` facade không hứa một persistent browser-like cookie store giống browser. Cookie behavior phụ thuộc connector và custom filters/client state. Nếu cần session persistence, thiết kế cookie abstraction rõ (parse Set-Cookie, select Cookie theo URI, update jar) hoặc dùng connector có cookie support đã được kiểm chứng. Đừng copy `Cookie` header từ inbound browser sang mọi outbound dependencies.

### 9.5. Test cookie persistence

~~~java
try (MockWebServer server = new MockWebServer()) {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Set-Cookie", "sid=test-123; Path=/; HttpOnly"));
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("ok"));
    server.start();

    // Cấu hình client với cookie store.
    client.send(firstRequest, bodyHandler);
    client.send(secondRequest, bodyHandler);

    RecordedRequest first = server.takeRequest();
    RecordedRequest second = server.takeRequest();
    assertNull(first.getHeader("Cookie"));
    assertEquals("sid=test-123", second.getHeader("Cookie"));
}
~~~

Đây là **skeleton**: `client`, requests và body handler phụ thuộc implementation. Khi test với CookieManager/Apache CookieStore, cần cùng store và client cho hai requests. Không assert order của Cookie pairs nếu contract không yêu cầu.

### 9.6. Test path/domain/secure/expiry

Tạo các cookies độc lập:

- `sidRoot=1; Path=/` gửi cho API và admin paths.
- `sidScoped=2; Path=/api` gửi cho nested API paths, không gửi admin path.
- `sidSecure=3; Secure` chỉ gửi trên HTTPS.
- Host-only cookie nhận từ `localhost` không được gửi tới `127.0.0.1`.
- `Max-Age=0` xóa cookie hiện có.
- Cookie hết hạn không được gửi sau khi clock/test policy xác định expiry.

Dùng clock/test fixtures kiểm soát expiry nếu API cookie store cho phép; tránh chờ vài phút trong CI chỉ để test Max-Age.

### 9.7. Test tenant/session isolation

~~~text
Tenant A -> CookieStore A -> sid=A
Tenant B -> CookieStore B -> sid=B

Request A -> upstream receives sid=A
Request B -> upstream receives sid=B
Concurrent A/B -> never cross-send
~~~

Chạy nhiều requests đồng thời, assert fake server nhận đúng cookie theo tenant. Test cả logout/clear session và expiry. Một test tuần tự A rồi B có thể bỏ lỡ race do shared mutable store.

### 9.8. HttpOnly và SameSite không phải authorization

`HttpOnly` chủ yếu ngăn browser JavaScript đọc cookie; một server-side Java HTTP client vẫn có thể giữ/gửi cookie nếu cookie jar cho phép. `SameSite` là browser policy trong context navigation/site; đừng mặc định JDK/Apache/OkHttp sẽ mô phỏng toàn bộ browser enforcement. Authorization/CSRF defense phải do server/API contract quản lý độc lập.

## 10. Cookie migration: các behavior hay bị mất

| Thay đổi | Regression risk | Test |
| --- | --- | --- |
| RestTemplate → RestClient | Request factory/cookie state đổi | Set-Cookie rồi request tiếp |
| JDK HttpClient → Apache | CookieManager đổi sang CookieStore | Domain/path/secure/expiry |
| Apache → WebClient | Connector không có persistent jar mặc định như client cũ | Explicit jar/filters |
| Singleton client → per-request client | Cookie persistence biến mất | Session continuity |
| Shared client → multi-tenant | Cookie state rò giữa tenants | Concurrent isolation |
| Auto redirect → manual redirect | Cookie selection ở hop mới đổi | Capture mọi hops |
| HTTP → HTTPS | Secure cookies bắt đầu được gửi | TLS/secure attribute test |
| Host alias đổi | Host-only/domain matching đổi | Hostname-based tests |
| Cookie parser/library upgrade | Expires/quoted value/attributes đổi | RFC6265 fixtures |

Cookie store cần policy cho memory lifetime, persistence across process restart, encryption at rest nếu persist, logout/rotation và size limits. Đừng serialize session cookies vào logs hoặc config snapshots.

## 11. Response body và giải phóng tài nguyên sau migration

Một implementation có thể parse body đúng nhưng giữ resource khác. Regression phải kiểm các nhánh:

| Terminal path | Body/resource cần kết thúc |
| --- | --- |
| 2xx success, buffered DTO | Decoder consume hoàn tất |
| 4xx/5xx error handler | Error body bounded consume hoặc close |
| Redirect follow | Intermediate response body release |
| Retry | Response attempt cũ release trước/backoff theo policy |
| Timeout trước headers | Exchange/pending waiter cancel |
| Timeout sau headers | Body stream cancel/close |
| Caller cancellation | Subscription/future/body/buffers cleanup |
| Decode exception | Response body và pooled buffers release |
| Oversized response | Stop at byte cap, close/cancel |
| Application shutdown | In-flight body cleanup trước pool dispose |

### 11.1. JDK HttpClient InputStream ownership

~~~java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    return decodeBounded(body, 1024 * 1024);
}
~~~

Nếu response status lỗi, vẫn phải close body. `ofString()`/`ofByteArray()` buffer toàn body; chỉ dùng khi payload size có giới hạn. Với async send trả InputStream, future complete không đồng nghĩa stream đã được close.

### 11.2. Apache HttpClient 5

~~~java
try (CloseableHttpResponse response =
             apacheClient.execute(request)) {
    int status = response.getCode();
    if (status >= 400) {
        throw mapError(status, response.getEntity());
    }
    return decodeBounded(response.getEntity());
}
~~~

`mapError` phải consume error entity có giới hạn hoặc để response close; không giữ entity stream ra ngoài scope. Nếu helper ném exception trước khi close, try-with-resources vẫn đóng response.

### 11.3. RestClient exchange callback

~~~java
return restClient.get()
        .uri("/file/{id}", id)
        .exchange((request, response) -> {
            try (InputStream body = response.getBody()) {
                return copyBounded(body, destination);
            }
        });
~~~

Không trả InputStream ra ngoài callback rồi đọc sau khi framework đóng response. Nếu cần streaming dài, thiết kế ownership/API streaming riêng và test lifecycle.

### 11.4. WebClient DataBuffer

~~~java
return webClient.get()
        .uri("/large")
        .retrieve()
        .bodyToFlux(DataBuffer.class)
        .doOnNext(buffer -> {
            try {
                writeChunk(buffer);
            } finally {
                DataBufferUtils.release(buffer);
            }
        })
        .doOnDiscard(
                DataBuffer.class,
                DataBufferUtils::release)
        .then();
~~~

Đây là minh họa ownership khi application nhận raw DataBuffers. Kiểm đúng connector/codec và API version: không release lần hai nếu framework đã consume/release, không release trước khi write xong, và có cleanup cho discarded buffers khi cancel/error.

### 11.5. OkHttp response body

~~~java
try (okhttp3.Response response =
             okHttpClient.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException("HTTP " + response.code());
    }
    try (ResponseBody body = response.body()) {
        return decodeBounded(body.byteStream());
    }
}
~~~

OkHttp `Response` là closeable và body stream phải được đóng; không để body leak khi chuyển từ một client khác sang OkHttp. Tránh đọc `body.string()` rồi tiếp tục đọc lại vì body stream thường chỉ consume được một lần.

## 12. Intermediate responses: redirect và retry cũng phải release

Một redirect chain hoặc retry loop có thể nhận nhiều response bodies trước response cuối. Mỗi intermediate response phải được consume/close theo contract trước khi tiếp tục:

~~~text
attempt 1 -> 503 + error body -> release
attempt 2 -> 302 + redirect body -> release
redirect target -> 200 + success body -> consume/close
~~~

Không chỉ đóng final response. Nếu application tự implement redirect/retry, nó sở hữu từng intermediate response. Nếu transport tự follow, kiểm transport đã xử lý intermediate bodies; đừng tự consume lần hai một body đã được transport giải phóng.

### 12.1. Body size cap

Một error response có thể chứa body rất lớn. Test:

- `Content-Length` khai báo lớn hơn cap.
- Không có Content-Length nhưng chunked body vượt cap.
- Compressed response nhỏ khi truyền nhưng giải nén lớn.
- Decoder lỗi giữa body.
- Caller cancel giữa chunks.

Giới hạn phải tính trên **bytes sau giải nén/bytes thực được consume** nếu memory/disk resource được dùng sau decompression. Không chỉ tin header Content-Length do server cung cấp.

### 12.2. Pool recovery assertions

Sau mỗi success/error/redirect/retry/timeout/cancel:

1. Pool leased/active giảm theo expected state.
2. Pending acquire không bị giữ vô hạn.
3. DataBuffer/native memory không tăng đơn điệu qua vòng lặp.
4. Request tiếp theo tới cùng dependency hoàn tất trong deadline.
5. Client shutdown không bị treo do resource owner chưa đóng.

Không bắt buộc socket cũ được reuse sau close sớm; connection có thể bị discard. Điều bắt buộc là lease/stream/buffer được release và client vẫn phục hồi.

## 13. Test redirect method và body semantics

Tạo request POST với payload có thể nhận diện, rồi kiểm từng status riêng. Không gộp 301/302/303/307/308 thành một assertion.

### 13.1. Method capture bằng MockWebServer

~~~java
try (MockWebServer server = new MockWebServer()) {
    server.enqueue(new MockResponse()
            .setResponseCode(307)
            .setHeader("Location", "/target"));
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("ok"));
    server.start();

    // Client redirect policy được bật có chủ đích.
    Response result = gateway(server.url("/").toString())
            .postWithRedirect("/start", "payload-42");

    RecordedRequest first = server.takeRequest();
    RecordedRequest second = server.takeRequest();

    assertEquals("POST", first.getMethod());
    assertEquals("POST", second.getMethod());
    assertEquals("payload-42", first.getBody().readUtf8());
    assertEquals("payload-42", second.getBody().readUtf8());
}
~~~

Đây là skeleton: `gateway` là adapter đang được test. Với 307, test yêu cầu method/body được giữ nếu contract follow redirect; body phải replayable. Nếu client không hỗ trợ replay body, kỳ vọng là từ chối redirect/error rõ ràng, không gửi body rỗng.

### 13.2. Test riêng 301, 302, 303

Với mỗi status:

1. Enqueue redirect từ start endpoint sang target endpoint.
2. Gửi POST có payload.
3. Capture method/body tại hop 2.
4. Assert chính xác theo policy đã chốt cho client/version.
5. Assert side effect tại target chỉ xảy ra theo contract.

Nhiều clients có legacy behavior đổi POST thành GET với 301/302/303; không hardcode behavior chung cho tất cả transports. Nếu migration muốn bảo toàn semantics nghiệp vụ, application có thể tắt auto redirect và xử lý thủ công theo allowlist/status.

### 13.3. Redirect body và resource cleanup

Mock redirect response có body lớn/chậm; sau khi client follow redirect:

- Intermediate response body được transport drain/close hoặc connection bị discard có kiểm soát.
- Target response được consume/close.
- Pool leased/pending trở về baseline.
- Lặp redirect chain nhiều lần không làm pool cạn.

## 14. Test cross-origin redirect không leak credentials

Dùng hai MockWebServers trên hai hostnames/ports:

~~~java
try (MockWebServer originA = new MockWebServer();
     MockWebServer originB = new MockWebServer()) {
    originA.start();
    originB.start();

    originA.enqueue(new MockResponse()
            .setResponseCode(302)
            .setHeader("Location",
                    originB.url("/target").toString()));
    originB.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("ok"));

    // Gửi request tới originA, rồi capture requests ở cả hai.
}
~~~

Ví dụ trên dùng hai ports nhưng MockWebServer URLs thường dùng cùng loopback host. Với cookie host isolation, đổi host ở một URL sang `localhost` và giữ URL kia là `127.0.0.1` (cả hai trỏ loopback); với Authorization redirect, hai origins khác port đã đủ để test origin policy.

### 14.1. Assertions cần có

- Origin A nhận Authorization/Cookie theo request gốc.
- Origin B chỉ nhận headers được policy cho phép.
- `Authorization` và `Proxy-Authorization` không bị forward sang origin khác.
- Cookie jar chỉ gửi cookies match host/domain/path/secure rules.
- Internal headers (tenant principal, trace baggage, private correlation) không leak nếu policy cấm.
- HTTPS → HTTP redirect bị từ chối hoặc strip sensitive data theo contract.
- Redirect loop/max hops bị giới hạn.

**Cẩn thận:** Cookies không port-scoped. Nếu origin A/B chỉ khác port nhưng cùng host, cookie có thể hợp lệ cho cả hai theo domain/path; test cross-host cookie isolation bằng host khác nhau, đồng thời có test riêng same-host/different-port để xác nhận semantics.

### 14.2. Test JDK redirect mode

~~~java
HttpClient noRedirect = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpResponse<String> response = noRedirect.send(
        request, HttpResponse.BodyHandlers.ofString());

assertEquals(302, response.statusCode());
~~~

Với `NEVER`, test chứng minh client trả redirect response để application tự xử lý. Thêm tests `NORMAL`/`ALWAYS` khi dùng; kiểm requests ở cả hai servers. Không chỉ assert builder setting vì request path thực tế có thể dùng một client khác.

## 15. Cookie regression tests theo URI và session

### 15.1. Cookie Path

Server set hai cookies:

~~~http
Set-Cookie: root=R; Path=/
Set-Cookie: api=A; Path=/api
~~~

Sau đó gửi request tới đường dẫn /api/orders và /admin. Kỳ vọng:

| Request path | Cookie header |
| --- | --- |
| /api/orders | root=R; api=A |
| /admin | root=R |

Không assert thứ tự cookie pair nếu contract không yêu cầu; parse header thành map/set để so sánh.

### 15.2. Cookie domain và port

1. Host-only cookie từ `127.0.0.1` không được gửi tới `localhost`.
2. Domain cookie chỉ được gửi tới hosts match Domain rules.
3. Cookie không được scope theo port; cùng host nhưng port khác vẫn có thể nhận.
4. Cookie Secure không được gửi qua HTTP.
5. Cookie hết hạn hoặc bị xóa không được gửi.

Test phải dùng hostnames thật trong URL; chỉ sửa header `Host` thủ công có thể không thay cookie selection vì CookieHandler dựa URI host.

### 15.3. Session persistence qua nhiều requests

Test một sequence:

~~~text
GET login -> Set-Cookie: session=S1
GET profile -> Cookie: session=S1
POST logout -> Cookie: session=S1, response clears cookie
GET profile -> no session cookie
~~~

Kỳ vọng được xác định bởi server contract. Dùng cùng cookie store cho cả sequence; tạo store mới giữa requests để chứng minh test sẽ thất bại nếu persistence bị mất.

### 15.4. Isolation giữa users

~~~text
User A: login -> session=A
User B: login -> session=B
Concurrent requests:
  A/profile -> only session=A
  B/profile -> only session=B
~~~

Dùng barriers để chạy đồng thời; capture cookie tại server. Nếu client facade singleton, cookie jar không được là một shared global store chứa sessions của mọi users. Nếu contract dùng một jar per tenant, test ownership/lifecycle của từng jar.

### 15.5. Cookie parser compatibility

Dùng fixtures có:

- Nhiều `Set-Cookie` headers trong cùng response.
- Quoted values và legacy cookie syntax theo grammar được hỗ trợ; malformed comma/semicolon values phải bị reject hoặc xử lý nhất quán.
- `Expires` chứa comma trong HTTP-date.
- `Max-Age` âm, zero và dương.
- Domain attribute invalid hoặc không match.
- Path không bắt đầu bằng slash.
- Cookie name/value vượt size limit.

Không parse `Set-Cookie` bằng `split(",")` đơn giản vì Expires date chứa dấu phẩy và response có thể có nhiều headers. Dùng parser/cookie store phù hợp và test kết quả được chọn cho request tiếp theo.

## 16. Timeout regression tests: các pha độc lập

### 16.1. Response headers chậm

~~~java
try (MockWebServer server = new MockWebServer()) {
    server.enqueue(new MockResponse()
            .setHeadersDelay(2, TimeUnit.SECONDS)
            .setResponseCode(200)
            .setBody("late"));
    server.start();

    HttpRequest request = HttpRequest.newBuilder(
            server.url("/slow-headers").uri())
            .timeout(Duration.ofMillis(300))
            .GET()
            .build();

    assertThrows(HttpTimeoutException.class, () ->
            HttpClient.newHttpClient().send(
                    request,
                    HttpResponse.BodyHandlers.ofString()));
}
~~~

Đây là JDK test fixture; timeout scheduler/CI có margin. Server log/captured request chứng minh request đã tới nhưng response headers bị delay. Với Apache/RestClient/WebClient, dựng test tương đương bằng đúng request factory/connector đang migrate.

### 16.2. Body chậm sau khi headers đã tới

Enqueue response có headers ngay và body được throttle theo chunks. Đọc body qua streaming handler; test read-idle/overall timeout và close stream khi lỗi. Với JDK `ofInputStream`, `send` có thể trả response sau headers, nên phải kiểm timeout/cancellation của **body consumer** riêng thay vì chỉ assert future completed.

### 16.3. Pool acquire timeout

1. Pool max=1; request A giữ response body chưa close.
2. Request B bắt đầu; chờ pool pending count = 1.
3. Assert B chưa xuất hiện ở MockWebServer.
4. Acquire timeout của B xảy ra trong upper bound.
5. Đóng A; gửi C; assert C thành công, leased/pending trở về baseline.

### 16.4. Connect/TLS timeout

Dùng local test network/proxy fixture được kiểm soát để trì hoãn connect hoặc TLS handshake. Không phụ thuộc một IP Internet “có thể không reachable” vì kết quả thay đổi theo CI network. Tạo positive control với cert hợp lệ và negative control với cert không trusted/hostname mismatch.

### 16.5. Overall deadline qua retries

Cho mỗi attempt trả response chậm vừa phải và cấu hình backoff; tổng các attempts sẽ vượt deadline. Assert logical operation dừng trước global budget, không reset full timeout mỗi retry. Kiểm server request count để xác nhận không có attempt tiếp theo sau deadline/cancel.

## 17. Test retry: attempt count, delay và replay safety

### 17.1. Status retry sequence

~~~text
503 -> 503 -> 200
Expected physical requests: 3
Expected business result: success
Expected logical operation: one
~~~

Thêm case 503 quá max attempts; expected failure có error category transient. Kiểm intermediate error bodies được release trước khi backoff/attempt kế tiếp.

### 17.2. Non-retryable cases

- 400/401/403/404/422 không retry theo contract.
- TLS hostname/certificate failure không retry.
- JSON decode failure không retry mù.
- Caller cancellation/shutdown không schedule attempt mới.
- POST không có idempotency support không được tự retry sau read timeout ambiguous.

### 17.3. Retry-After tests

Test cả `Retry-After: 2` và HTTP-date:

- Delay tôn trọng header nhưng bị cap bởi operation deadline.
- Invalid/negative/malformed header fallback theo policy.
- Cancellation trong backoff không phát attempt tiếp theo.
- Đồng thời nhiều callers không tạo retry storm.

Để test không chờ lâu, inject clock/scheduler abstraction hoặc dùng retry policy test với virtual time. Không đổi production policy thành zero-delay chỉ để test nhanh nếu behavior đó khác contract.

### 17.4. Replayable request bodies

Cho POST body có sequence ID và server ghi lại bytes từng attempt. Assert mọi attempt có body giống nhau khi contract cho phép retry. Dùng one-shot InputStream fixture và assert client **không retry** khi không thể replay. Với file uploads, sửa file giữa attempts phải fail hoặc dùng snapshot immutable; không gửi payload khác dưới cùng idempotency key.

### 17.5. Idempotency contract

Server fake giữ một map `Idempotency-Key -> result R`:

1. Attempt 1 nhận key K, commit result R nhưng response bị drop.
2. Attempt 2 gửi lại key K.
3. Server trả cùng result R và không tăng side effect count.
4. Test key khác K2 tạo operation riêng.
5. Key hết retention window được xử lý theo documented policy.

Test này cần server deduplication behavior; client-only test không thể chứng minh exactly-once.

## 18. Resource-release regression: đo sau mọi terminal path

Không chỉ kiểm body có thể đọc. Phải kiểm client đã trả lại tài nguyên sau success, error, redirect, retry, timeout và cancellation.

### 18.1. Apache PoolStats baseline

Với `PoolingHttpClientConnectionManager`, chụp snapshot trước và sau test:

~~~java
PoolStats before = manager.getTotalStats();

try (CloseableHttpResponse response =
             client.execute(new HttpGet(url))) {
    assertEquals(200, response.getCode());
    EntityUtils.consume(response.getEntity());
}

await().atMost(Duration.ofSeconds(2)).untilAsserted(() -> {
    PoolStats after = manager.getTotalStats();
    assertEquals(0, after.getLeased());
    assertEquals(0, after.getPending());
});
~~~

`await()` là Awaitility-style helper của test project; không phụ thuộc một library cụ thể nếu dự án không dùng Awaitility. Có thể thay bằng polling có deadline. Không assert `available` bằng một giá trị tuyệt đối vì idle eviction/keep-alive policy có thể thay đổi giữa clients.

### 18.2. Pool exhaustion và recovery

1. Pool max per route = 1.
2. Request A nhận headers và giữ response body mở.
3. Request B bắt đầu; assert pending = 1 hoặc acquire timeout theo policy.
4. Đóng/cancel A.
5. Assert B hoàn tất hoặc timeout theo budget đã định.
6. Gửi C; assert C thành công.
7. Assert leased/pending trở về baseline.

Nếu client mới dùng HTTP/2 multiplexing, test stream limit/cancellation thay vì giả định một connection tương ứng một request.

### 18.3. WebClient DataBuffer leak

Bật Netty leak detector trong test profile:

~~~text
-Dio.netty.leakDetection.level=paranoid
~~~

`paranoid` có overhead lớn, chỉ bật trong test/debug. Kiểm log leak detector kết hợp native-memory/pool metrics và repeated cancellation loops. Không coi “không có warning” là chứng minh không có leak; ownership review và resource recovery assertions vẫn cần thiết.

### 18.4. JDK InputStream

Gửi response body chậm, đọc một chunk rồi close `InputStream`. Sau đó gửi follow-up request. Assert follow-up hoàn tất trong deadline; không bắt buộc cùng TCP connection được reuse nếu transport loại connection sau early close.

### 18.5. Response error và decoder failure

Enqueue:

- 500 với error body nhỏ.
- 500 với error body lớn hơn cap.
- 200 với JSON malformed.
- 200 với body disconnect giữa stream.

Assert mỗi nhánh trả đúng error category, đóng response/body và follow-up request thành công.

## 19. Cancellation và timeout: body đã mở phải được đóng

### 19.1. Cancel trước response headers

Dùng MockWebServer `SocketPolicy.NO_RESPONSE` hoặc fake server giữ request mở. Gọi `sendAsync`/WebClient publisher, chờ server xác nhận request đã tới rồi cancel. Assert future/subscription terminal và client có thể phục vụ request mới.

### 19.2. Cancel sau response headers

Server trả headers ngay, body throttle chậm. Caller nhận response/first chunk rồi cancel:

- JDK: close InputStream hoặc cancel subscription của BodyPublisher/BodySubscriber theo API đang dùng.
- Apache: close response/entity stream.
- RestClient: consume/close trong callback; không trả stream ngoài callback.
- WebClient: cancel subscription và release buffers đang sở hữu/discard.
- OkHttp: close Response/ResponseBody hoặc cancel Call.

### 19.3. Timeout của caller và timeout của transport

Một outer future timeout có thể chỉ dừng việc caller chờ, không tự động giải phóng response body đã được trả. Test phải kiểm **transport exchange**, body owner và pool metrics. Với reactive `timeout` operator, cancellation thường được propagate upstream, nhưng custom buffers/side tasks vẫn phải cleanup.

### 19.4. Không giả định server đã dừng

Sau cancellation, fake server có thể vẫn xử lý logic đã nhận request. Assert client resources được release; kiểm business side effect/idempotency riêng. Không dùng “server không ghi access log sau cancel” làm tiêu chí duy nhất.

## 20. Security regression: auth, cookies và redirect

Khi đổi HTTP client, các defaults về redirect/auth/cookie forwarding có thể thay đổi. Dùng fake servers capture wire-level requests:

| Case | Request gốc | Destination | Assertion |
| --- | --- | --- | --- |
| Same-origin redirect | Authorization + cookie | Same origin | Chỉ gửi theo contract |
| Cross-origin redirect | Authorization + cookie | Host khác | Không leak credentials |
| HTTPS → HTTP | Bearer token | Cleartext origin | Reject hoặc strip |
| Cookie host-only | Set-Cookie từ host A | Host B | Không gửi |
| Domain cookie | Domain match | Subdomain hợp lệ | Gửi nếu rules pass |
| Proxy auth | Proxy-Authorization | Origin server | Không forward tới origin |
| Internal correlation | Tenant/internal headers | Third-party host | Strip theo egress policy |
| Redirect to loopback/private IP | External URL | Internal target | SSRF policy từ chối |

### 20.1. Authentication challenge và redirect

Test 401/407 challenge, token refresh và redirect riêng. Client không được:

- Retry 401 bằng cùng expired token vô hạn.
- Gửi Proxy-Authorization tới origin.
- Forward bearer token tới untrusted origin.
- Đưa credential vào query string khi redirect.
- Lặp token refresh đồng thời gây refresh storm.

Nếu dùng preemptive Basic/Bearer auth, xác minh auth scope theo origin và destination allowlist. Không chỉ kiểm response cuối thành công.

### 20.2. Cookie và CSRF

Cookie jar là session transport state, không phải bằng chứng request hợp lệ. Nếu server yêu cầu CSRF token/header, kiểm flow lấy/cập nhật token riêng; không suy từ việc cookie persistence pass rằng CSRF protection cũng pass. Java HTTP client không tự áp browser SameSite/navigation rules.

### 20.3. TLS negative tests

Chạy cùng certificate fixtures trên old/new clients:

- Trusted CA + đúng SAN → success.
- Unknown CA/self-signed → fail.
- SAN mismatch → fail.
- Expired certificate → fail.
- mTLS thiếu/sai client cert → fail.
- Proxy CONNECT với cert hợp lệ/không hợp lệ → đúng policy.

Không tắt hostname verification hoặc dùng trust-all để migration tests pass.

## 21. Observability regression: đo logical operation và physical attempts

Client mới có thể vẫn trả đúng response nhưng mất metric/traces hoặc ghi sai số attempts. Một migration test nên kiểm:

- Một logical operation có correlation/operation ID ổn định.
- Mỗi physical attempt được đếm đúng.
- Timeout/error phân biệt pool acquire, connect, response headers, body read và TLS.
- Redirect hops được nhận diện mà không log raw signed URL.
- Status code ghi đúng khi response đã có; transport error không giả tạo HTTP status.
- Trace/client spans không bị duplicate bởi manual instrumentation + agent.
- Cookie, Authorization, request/response body và secrets không xuất hiện trong logs.

### 21.1. Metric labels có cardinality hữu hạn

Dùng dependency alias, method, route template, status class và error category. Không dùng full URL, query string, trace ID, correlation ID, cookie value hoặc user ID làm metric labels. IDs có thể nằm trong structured logs/traces với access control.

### 21.2. So sánh attempts

~~~text
Logical operation: inventory.read
  attempt 1: 503
  attempt 2: 200

Expected:
  logical_calls_total += 1
  physical_attempts_total += 2
  retry_attempts_total += 1
  final_outcome = success
~~~

Đây là semantics minh họa; mapping meter names tùy instrumentation. Test có thể assert counters qua registry test, và server request count để đối chiếu.

## 22. So sánh behavior old/new theo bảng kết quả

Không so implementation internals; so contract:

| Dimension | Old client | New client | Acceptance |
| --- | --- | --- | --- |
| Success GET/POST | Capture | Capture | Same business semantics |
| Connect/response timeout | Measured | Measured | Within agreed budget |
| Pool acquire | Measured | Measured | Bounded, correct error category |
| Retry count | Count | Count | No extra side effects |
| Retry-After | Observed | Observed | Policy preserved |
| 301/302/303 method | Captured | Captured | Matches explicit contract |
| 307/308 body replay | Captured | Captured | Replay or fail safely |
| Cross-origin auth | Captured | Captured | No credential leak |
| Cookie persistence | Captured | Captured | Contract preserved |
| Cookie isolation | Captured | Captured | No cross-session leakage |
| Error body cleanup | Pool stats | Pool stats | No leak |
| Cancel after headers | Recovery | Recovery | Follow-up request succeeds |
| TLS positive/negative | Results | Results | Same trust policy |
| Proxy routing | Capture | Capture | Same egress policy |
| HTTP version | Negotiated | Negotiated | Meets explicit compatibility need |
| Trace/metrics | Exported | Exported | No duplicate/missing signals |

### 22.1. Không dùng golden snapshot mù

Header ordering, Date, Server, connection IDs, ephemeral ports, trace IDs và cookie order có thể thay đổi hợp lệ. Normalize volatile values và assert semantics. Nếu golden file ghi raw Authorization/Cookie, đó là secret leak trong test artifacts; dùng fake tokens và redaction.

### 22.2. Tolerances cần được phê duyệt

Đặt acceptance thresholds cho timeout latency, retry attempts, p95/p99, pool pending và memory growth trước khi chạy tests. Không nới threshold sau khi thấy test fail nếu chưa giải thích regression. Ghi lý do mọi behavioral change được chấp nhận.

## 23. Migration regression matrix

| # | Scenario | Evidence/expected result |
| ---: | --- | --- |
| 1 | Happy path GET | Status/body/headers đúng |
| 2 | Happy path POST | Method/body đúng, one side effect |
| 3 | Pool acquire timeout | Bounded wait, request chưa tới server |
| 4 | Connect refused | Connect error category |
| 5 | Connect timeout | Bounded connect phase |
| 6 | TLS handshake failure | Fail closed |
| 7 | Response headers delayed | Header/request timeout đúng |
| 8 | Body drip slow | Read-idle/overall deadline đúng |
| 9 | Overall deadline across retries | No attempt after deadline |
| 10 | 429 + Retry-After seconds | Delay/budget đúng |
| 11 | 503 + Retry-After date | Date parser/cap đúng |
| 12 | 503 → 503 → 200 | Exact attempt count |
| 13 | Retry max reached | Correct final error |
| 14 | 400/401/403/404/422 | No unintended retry |
| 15 | TLS/hostname failure | No retry |
| 16 | Read timeout after POST | No blind duplicate write |
| 17 | Idempotency key repeated | One side effect |
| 18 | One-shot body retry | Safely refused/no replay |
| 19 | Replayable file body | Identical bytes per attempt |
| 20 | 301 POST | Method/body according to contract |
| 21 | 302 POST | Method/body according to contract |
| 22 | 303 POST | Follow-up method according to contract |
| 23 | 307 POST | Method/body preserved or safe failure |
| 24 | 308 POST | Method/body preserved or safe failure |
| 25 | Redirect loop | Max hops enforced |
| 26 | Redirect cross-origin | No auth/cookie leak |
| 27 | HTTPS → HTTP redirect | Downgrade rejected/stripped |
| 28 | Redirect body large | Intermediate body released |
| 29 | Cookie Set-Cookie persistence | Next request sends cookie |
| 30 | Cookie Path | Correct path selection |
| 31 | Cookie host-only/domain | Correct host selection |
| 32 | Cookie Secure | No cleartext send |
| 33 | Cookie expiry/Max-Age=0 | Expired/cleared cookie absent |
| 34 | Cookie same host, different port | Domain/path semantics respected |
| 35 | Cookie tenant isolation | No cross-user/session leakage |
| 36 | Multiple Set-Cookie headers | All valid cookies parsed |
| 37 | Expires comma/quoted value | Parser compatibility |
| 38 | 2xx body close | Resource released |
| 39 | 4xx/5xx body close | Error path released |
| 40 | Decoder failure | Body/buffer cleanup |
| 41 | Oversized Content-Length | Rejected under cap |
| 42 | Chunked oversized body | Rejected under cap |
| 43 | Cancel before headers | Exchange cancelled, client recovers |
| 44 | Cancel after headers | Stream/body released |
| 45 | WebClient DataBuffer cancel | No buffer leak/double release |
| 46 | Pool max=1, pending | Waiter observed |
| 47 | Release first response | Next request succeeds |
| 48 | Repeated 100 cancellations | No monotonic resource growth |
| 49 | Client shutdown with body open | Bounded close/cancel |
| 50 | Proxy route/CONNECT | Correct proxy and auth scope |
| 51 | Trace propagation | Correct spans/attempt metrics |
| 52 | Old/new runtime dependency graph | Approved versions resolved |

### 23.1. Tầng kiểm thử

| Test level | Kiểm gì? |
| --- | --- |
| Unit | Retry policy, redirect allowlist, cookie policy adapter, timeout budget |
| Component | Client factory, request factory, cookie store ownership |
| Integration | MockWebServer/proxy/TLS + real transport |
| Concurrency | Cookie isolation, retry storm, pool pressure |
| Resource | Pool stats, DataBuffer leak, body cleanup |
| Staging | Real DNS/proxy/service mesh/TLS, rollout |
| Canary | SLO, errors, latency, retries, resource behavior |

Không dùng unit mock để tuyên bố đã kiểm redirect header forwarding hoặc TLS; những thứ đó cần transport/network-level tests.

## 24. Quy trình migration: baseline, shadow, canary, cutover

### 24.1. Baseline trước khi thay client

Ghi:

- Artifact digest, JDK vendor/version, Spring Boot/Framework.
- Old client/library versions và resolved runtime dependency graph.
- Request factory/connector thực tế.
- Timeout/pool/retry/redirect/cookie/TLS/proxy settings.
- Traffic volume, status/error categories, latency p50/p95/p99.
- Physical attempts/logical calls ratio.
- Cookie store scope và persistence contract.
- Pool leased/available/pending, active streams, native memory.
- Current test suite và known accepted behavior differences.

### 24.2. Shadow traffic có kiểm soát

Nếu có thể chạy old và new clients song song:

- Chỉ mirror **read-only/idempotent** operations.
- Không gửi POST/PUT side effects tới production shadow target trừ khi downstream có sandbox/dedup contract.
- Không chia sẻ mutable cookie jars hoặc auth sessions giữa old/new clients.
- Redact headers/body và không mirror secrets không cần thiết.
- So status/schema/latency/redirects/cookie state theo sampled traffic.

Shadow mode không thể tự chứng minh retry safety cho writes nếu downstream thực sự tạo side effects.

### 24.3. Canary rollout

~~~text
Stage 0: unit + component + integration regression pass
Stage 1: canary 1% or one isolated instance
Stage 2: small traffic increase after evidence review
Stage 3: gradual rollout with automated stop gates
Stage 4: full cutover + post-deploy observation
~~~

Các tỷ lệ/steps là ví dụ; lựa chọn theo blast radius, capacity và deployment platform. Giữ old artifact/config rollback-ready cho tới khi canary vượt đủ traffic/time window.

### 24.4. Stop/rollback gates

- Retry attempts hoặc duplicate side effects vượt contract.
- Cross-origin credential/cookie leak (rollback ngay).
- TLS verification bị yếu đi hoặc unexpected HTTP downgrade.
- Timeout/pool pending/acquire errors vượt threshold.
- p95/p99 hoặc error rate suy giảm ngoài budget.
- Native memory/connection churn tăng liên tục.
- Response body/cancel path không release.
- Tracing/metrics mất tới mức không thể chẩn đoán.

### 24.5. Sau cutover

Chạy smoke tests vào đúng client/transport mới; xác nhận resolved versions, config revision, negotiated HTTP protocol, cookie/session behavior và pool metrics. Archive test report và approved behavior differences. Gỡ old client khi rollback window kết thúc; không giữ hai implementations indefinitely nếu chúng có config/security policy khác nhau.

## 25. Anti-patterns khi kiểm thử migration

| Anti-pattern | Vì sao không đủ/sai | Cách sửa |
| --- | --- | --- |
| Chỉ assert final status 200 | Không thấy attempts/duplicate writes | Count requests + side effects |
| Assert exact exception class cũ | Libraries khác có types khác | Assert normalized error category |
| Dùng một timeout cho mọi phase | Không biết chậm ở đâu | Phase-specific fault tests |
| Assert elapsed đúng tới millisecond | CI không real-time | Upper bound + phase evidence |
| Test timeout bằng public Internet IP | Network thay đổi/flaky | Local server/proxy fixtures |
| Retry mọi IOException | Có thể duplicate writes/TLS retry | Explicit retryability policy |
| Retry POST không idempotency | Duplicate side effects | Idempotency/reconciliation |
| Chỉ test status 503 | Không test Retry-After/body replay | Delay/attempt/body assertions |
| Chồng retries ở transport/service/queue | Retry amplification | One owner per failure class |
| Test 302 đại diện mọi redirects | 307/308 khác method/body semantics | Test từng status |
| Chỉ assert redirect cuối 200 | Credentials có thể leak ở hop giữa | Capture every origin |
| Hai redirect servers chỉ khác port để test cookie isolation | Cookie không port-scoped | Dùng hostnames khác và test port riêng |
| Tin Cookie jar của WebClient giống browser | Connector-specific, SameSite khác | Explicit store contract |
| Singleton cookie store cho mọi tenants | Session leakage | Per-session/tenant isolation |
| Parse Set-Cookie bằng split comma | Expires date có comma | Standards-aware parser |
| Chỉ test cookies tuần tự | Bỏ lỡ race cross-session | Concurrent isolation tests |
| Bỏ qua error response body | Connection/buffer leak | Consume bounded/close |
| Chỉ close final response | Intermediate redirect/retry leak | Verify every hop/attempt |
| Cancel future rồi bỏ InputStream | Body còn mở | Close returned stream |
| Release DataBuffer hai lần | Ref-count corruption | Ownership boundary rõ |
| Không release discarded DataBuffers | Native memory leak | Discard/cancel cleanup |
| Bắt buộc socket reuse sau early close | Transport có thể discard hợp lệ | Assert lease recovery/follow-up |
| Chỉ test HTTP/1.1 nhưng production HTTP/2 | Miss stream limits/multiplexing | Protocol-specific tests |
| Dùng cùng cookie jar cho old/new | Tests ảnh hưởng lẫn nhau | Fresh isolated state |
| Dùng production secrets trong fixtures | Leak CI artifacts | Fake credentials |
| Không assert follow-up request sau cancel | Chưa chứng minh recovery | Send next request |
| Chỉ chạy unit tests | Không kiểm wire behavior | Mock servers/proxy/TLS |
| So golden headers raw | Ephemeral/volatile fields | Normalize, assert semantics |
| Bật trust-all TLS để pass | Test false positive/security regression | Positive/negative certificate tests |
| Bật full body/header logging | Secrets/PII leak | Sanitization + allowlist |

## 26. Checklist review trước cutover

### 26.1. Timeout/retry

- [ ] Timeout được phân biệt theo pool/connect/TLS/headers/body/overall?
- [ ] Old/new tests dùng cùng fault fixture và deadline budget?
- [ ] Pool acquire timeout xảy ra trước khi server nhận request?
- [ ] Retry attempts được đếm ở physical request level?
- [ ] Retry-After seconds/date được xử lý?
- [ ] Retry chỉ áp cho failures/methods an toàn?
- [ ] POST writes có idempotency/reconciliation?
- [ ] Body replayability được test?
- [ ] Retry ở nhiều layers có tổng upper bound?
- [ ] Cancel/shutdown dừng scheduled retries?

### 26.2. Redirect/cookie/security

- [ ] 301/302/303/307/308 được test riêng?
- [ ] Method/body semantics phù hợp contract?
- [ ] Redirect max hops/loop được giới hạn?
- [ ] Cross-origin headers được capture và kiểm?
- [ ] Authorization/Proxy-Authorization không leak?
- [ ] Cookie domain/path/secure/expiry được test?
- [ ] Same-host/different-port semantics được hiểu đúng?
- [ ] Cookie store được cô lập theo session/tenant?
- [ ] Logout/expiry/rotation được test?
- [ ] TLS hostname verification và HTTPS downgrade policy giữ nguyên?

### 26.3. Resource lifecycle/observability

- [ ] Success/error/redirect/retry/cancel đều release body?
- [ ] Raw DataBuffers có ownership và cleanup?
- [ ] Pool leased/pending về baseline sau repeated tests?
- [ ] Follow-up request thành công sau cancel/timeout?
- [ ] HTTP/1.1 và HTTP/2 được kiểm theo production protocol?
- [ ] Retry attempts, timeout categories và redirects có metrics?
- [ ] Logs không chứa cookies/tokens/body?
- [ ] Client/connection pool có lifecycle owner rõ?

### 26.4. Release

- [ ] Resolved dependency versions được kiểm?
- [ ] Runtime transport/factory thực được xác nhận?
- [ ] Regression matrix pass trên đúng JDK/runtime image?
- [ ] Canary stop/rollback thresholds đã được định nghĩa?
- [ ] Old artifact/config vẫn rollback-compatible?
- [ ] Behavior changes được ghi và phê duyệt?

## 27. Bài thực hành: migrate một Inventory client

**Đề bài:** chuyển Inventory gateway từ implementation cũ sang implementation mới. Giữ contract business, timeout, retry, redirect, cookie và resource cleanup. Dùng cùng một fake server suite để chạy old/new side by side.

### 27.1. Fixture

~~~text
GET /stock -> 200 JSON
GET /slow-headers -> delay headers
GET /slow-body -> 200 headers, throttled body
GET /redirect-302 -> Location /target
POST /redirect-307 -> Location /target, preserve body
GET /cookie-login -> Set-Cookie session=S1
GET /cookie-profile -> capture Cookie
GET /retry -> 503, 503, 200
GET /large-error -> 500, body exceeds cap
GET /disconnect -> disconnect during response body
GET /target -> capture method/body/headers
~~~

Thêm origin B ở hostname khác để kiểm cross-origin redirect; thêm local proxy/TLS fixture nếu ứng dụng có các policy đó.

### 27.2. Chặng A — Contract harness

1. Tạo `InventoryHttpGateway` interface.
2. Implement old và new gateways.
3. Parameterize cùng test suite qua cả hai.
4. Dựng fresh client/cookie store per test.
5. Chốt expected behavior trước khi chạy.

### 27.3. Chặng B — Timeout/retry

1. Kiểm timeout headers/body/pool acquire theo từng phase.
2. Kiểm số physical attempts và Retry-After.
3. Dùng POST giả lập payment với idempotency key, response bị drop sau commit.
4. Assert retry không tạo duplicate side effect.
5. Kiểm body publisher replayable và one-shot.

### 27.4. Chặng C — Redirect/cookie

1. Test 301/302/303/307/308 riêng.
2. Capture method/body tại redirect target.
3. Cross-origin redirect, assert Authorization/Cookie không leak.
4. Set-Cookie rồi request tiếp để kiểm persistence.
5. Test path/domain/secure/expiry.
6. Chạy hai sessions đồng thời và assert không cross-send.

### 27.5. Chặng D — Resource release

1. Success/error response body được consume/close.
2. Cancel sau headers và giữa body.
3. Disconnect/decode error/oversized response.
4. Apache/Reactor pool max=1, tạo pending waiter.
5. Release request A, chứng minh request B/C tiến hành.
6. Lặp 100 vòng, kiểm leased/pending/direct memory.

### 27.6. Chặng E — Compare/canary

1. Chạy full suite old/new.
2. Phân loại behavior differences và quyết định accepted/rejected.
3. So latency/error/attempts/pool metrics trên cùng workload.
4. Deploy canary theo rollout gates.
5. Rollback nếu auth/cookie leak, TLS downgrade, duplicate write hoặc resource leak.

### 27.7. Báo cáo nghiệm thu

| Nhóm | Old | New | Kết quả |
| --- | --- | --- | --- |
| Timeout phase behavior | *(điền)* | *(điền)* | PASS/FAIL |
| Retry attempts/side effects | *(điền)* | *(điền)* | PASS/FAIL |
| Retry-After/deadline | *(điền)* | *(điền)* | PASS/FAIL |
| Redirect method/body | *(điền)* | *(điền)* | PASS/FAIL |
| Cross-origin auth/cookie | *(điền)* | *(điền)* | PASS/FAIL |
| Cookie persistence/isolation | *(điền)* | *(điền)* | PASS/FAIL |
| Body release/cancellation | *(điền)* | *(điền)* | PASS/FAIL |
| Pool leased/pending recovery | *(điền)* | *(điền)* | PASS/FAIL |
| TLS/proxy/HTTP version | *(điền)* | *(điền)* | PASS/FAIL |
| Metrics/tracing/redaction | *(điền)* | *(điền)* | PASS/FAIL |

**Tiêu chí đạt:** old/new implementations cùng thỏa business contract; không có extra retries hoặc duplicate side effects; redirects không leak credentials; cookie state được giữ đúng và cô lập; timeouts xảy ra ở đúng phase; response/buffer/pool resources được release sau mọi terminal path; follow-up requests thành công trong deadline.

## 28. Câu hỏi tự kiểm tra

1. Vì sao test GET 200 không đủ để kết luận HTTP client migration an toàn?
2. Regression test theo contract khác test implementation internals ở điểm nào?
3. Những chiều hành vi nào cần được chốt trước khi thay client?
4. Vì sao old và new implementations nên chạy cùng một contract suite?
5. Khi nào không nên chia sẻ cookie store giữa hai implementations trong test?
6. Vì sao exact exception class không phải acceptance criteria tốt giữa hai libraries?
7. Một fake server cần cung cấp những signals nào để timeout/cancellation tests deterministic?
8. Vì sao cần hai origins để kiểm cross-origin redirect?
9. HTTP origin gồm những thành phần nào?
10. Cookie có được scope theo port không?
11. Pool acquire timeout khác connect timeout thế nào?
12. Connect timeout khác response/header timeout ra sao?
13. Read-idle timeout khác overall deadline thế nào?
14. Vì sao JDK HttpClient request timeout không nên được coi là deadline của mọi custom InputStream consumer?
15. Reactor Netty responseTimeout cần được phân biệt với timeout nào?
16. Vì sao test timeout cần positive control và negative control?
17. Vì sao CI test nên assert elapsed upper bound thay vì đúng số mili-giây?
18. Pool-acquire timeout test cần chứng minh server chưa nhận request B bằng cách nào?
19. Vì sao một logical call có thể có nhiều physical attempts?
20. Retry status 503 → 503 → 200 cần assert những gì ngoài final 200?
21. Vì sao read timeout sau POST có thể dẫn tới duplicate side effect?
22. Idempotency key chỉ do client gửi có đủ bảo đảm exactly-once không?
23. Khi nào một request body replayable?
24. Vì sao one-shot InputStream thường không thể retry an toàn?
25. Retry-After có những hai dạng giá trị nào?
26. Retry backoff cần tôn trọng deadline và cancellation ra sao?
27. Retry amplification xuất hiện khi nhiều layers cùng retry thế nào?
28. Vì sao TLS certificate failure không nên retry như transient 503?
29. 301, 302 và 303 có thể ảnh hưởng method/body ra sao?
30. 307 và 308 khác 302 thế nào về method/body preservation?
31. Vì sao 307/308 cần request body replayable?
32. JDK HttpClient có những redirect modes nào?
33. Vì sao redirect mode không thay thế destination allowlist?
34. Redirect cross-origin cần kiểm tra headers nào?
35. Vì sao không chỉ assert response cuối cùng 200 khi test redirect?
36. Vì sao phải test redirect loop và max hops?
37. Cookie Path ảnh hưởng việc gửi cookie như thế nào?
38. Host-only cookie khác Domain cookie ra sao?
39. Cookie Secure được gửi qua HTTP không?
40. HttpOnly có ngăn Java server-side HTTP client gửi cookie không?
41. SameSite có phải mọi Java HTTP clients đều thực thi như browser không?
42. Vì sao WebClient facade không tự hứa browser-like persistent cookie jar?
43. JDK HttpClient sử dụng abstraction nào để nhận/gửi cookies?
44. Apache HttpClient 5 dùng cookie store nào trong ví dụ?
45. Vì sao singleton BasicCookieStore có thể làm lộ session giữa tenants?
46. Vì sao cookie không port-scoped nhưng Authorization redirect policy vẫn có thể phân biệt origin theo port?
47. Tại sao test host-only cookie nên dùng hostname khác thay vì chỉ đổi port?
48. Vì sao không parse Set-Cookie bằng split comma?
49. Max-Age=0 thường biểu thị điều gì?
50. Logout test cần chứng minh state nào đã được xóa?
51. Vì sao concurrency test cần hai cookie stores độc lập?
52. Response body nào cần được release ngoài final success response?
53. Redirect intermediate response và retry error response cần cleanup ra sao?
54. Vì sao JDK BodyHandlers.ofInputStream cần caller close stream?
55. Vì sao Apache CloseableHttpResponse nên được quản lý bằng try-with-resources?
56. Vì sao RestClient exchange callback không nên trả InputStream ra ngoài?
57. Khi nhận raw DataBuffer, ownership và release boundary cần được xác định ra sao?
58. Vì sao DataBuffer release quá sớm có thể gây use-after-release?
59. Vì sao release hai lần có thể làm hỏng reference counting?
60. Sau cancellation, những pool/buffer metrics nào cần trở về baseline?
61. Vì sao follow-up request là assertion quan trọng sau timeout/cancel?
62. Vì sao không bắt buộc cùng TCP socket được reuse sau early close?
63. Khi HTTP/2 multiplexing, pool/stream capacity khác HTTP/1.1 thế nào?
64. Vì sao cần assert physical request count để phát hiện retry thừa?
65. Metric labels nào nên tránh vì cardinality hoặc privacy?
66. Vì sao không dùng raw Authorization/Cookie trong golden test artifacts?
67. Shadow traffic nên giới hạn với những operations nào?
68. Vì sao không mirror production POST side effects sang shadow client nếu thiếu dedup/sandbox?
69. Canary cần theo dõi latency, errors, retry attempts và pool metrics ra sao?
70. Những điều kiện nào cần trigger immediate rollback?
71. Vì sao rollback app artifact có thể không đủ nếu truststore/proxy/config đã đổi?
72. Tại sao TLS negative tests phải có hostname mismatch và untrusted CA?
73. Vì sao trust-all TLS làm regression tests mất ý nghĩa?
74. Làm thế nào chứng minh cookie state không bị cross-send giữa tenants?
75. Vì sao client-only test không thể chứng minh server-side idempotency?
76. Một migration regression matrix tối thiểu cần cover những nhóm nào?
77. Vì sao old/new tests cần dùng cùng fake-server fixtures?
78. Khi nào cần integration test thay vì unit mock?
79. Làm thế nào phân biệt body leak với peak traffic hợp lệ?
80. Một migration chỉ nên được cutover khi có những bằng chứng nào về timeout, retry, redirect, cookie và resource release?

## 29. Tài liệu tham khảo chính thức

- [JDK 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): connect timeout, redirects, CookieHandler, send/sendAsync và client lifecycle.
- [JDK 21 — HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html): request timeout, URI, method và body publisher.
- [JDK 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): buffered/streaming response handlers.
- [Java CookieManager](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/CookieManager.html): CookieHandler, CookieStore và CookiePolicy.
- [Java HttpCookie](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/HttpCookie.html): cookie attributes/domain/path/expiry semantics.
- [Apache HttpClient 5 — Redirect Handling](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/): redirect strategies, request config và client behavior theo version.
- [Apache HttpClient 5 — Cookie Management](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/cookie/package-summary.html): CookieStore, cookie specs và cookie matching.
- [Apache HttpClient 5 — Connection Management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html): pool lease, connection reuse và resource management.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient request factories, retrieve/exchange và error handling.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive client request/response lifecycle, exchange và cancellation.
- [Spring Framework — DataBufferUtils](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html): buffer release, write, discard và lifecycle APIs.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection provider, timeout, redirect, proxy, metrics và resource lifecycle.
- [OkHttp — Follow-up Requests](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-ok-http-client/): redirects, authentication follow-ups và connection behavior; đối chiếu đúng major version đang dùng.
- [OkHttp — CookieJar](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-cookie-jar/): cookie persistence contract và store ownership.
- [OkHttp MockWebServer](https://square.github.io/okhttp/4.x/mockwebserver/okhttp3.mockwebserver/): deterministic HTTP responses, delays và socket faults.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, status codes, redirect semantics, retry and idempotency concepts.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): Set-Cookie, Domain, Path, Secure, HttpOnly, expiry và cookie selection.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): 429 Too Many Requests và Retry-After context.
- [RFC 9110 — Retry-After](https://www.rfc-editor.org/rfc/rfc9110#section-10.2.3): delay-seconds và HTTP-date.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): client spans, resend count, HTTP attributes và error semantics.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): TLS, authentication, redirects và outbound API security considerations.

**Kết luận:** Một migration HTTP client chỉ an toàn khi old và new implementations cùng thỏa **contract quan sát được** dưới cả success lẫn fault. Timeout phải được kiểm theo phase; retry phải có giới hạn, body replayability và idempotency; redirect phải giữ method/body đúng semantics nhưng không làm rò credentials; cookie jar phải giữ session theo contract và cô lập tenants; response bodies, streams, buffers và pool leases phải được release sau mọi terminal path. Dùng fake servers, proxies và TLS fixtures để đo requests thật, không suy từ builder settings hay một status cuối cùng. Cutover khi regression matrix, resource recovery, security checks và canary gates đều có bằng chứng trên đúng transport/version sẽ giảm nguy cơ migration biến một HTTP client đang hoạt động thành nguồn gây lỗi production.
