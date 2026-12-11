# Chuyển Apache HttpClient 4 sang 5 và kiểm tra khác biệt cấu hình

## 1. Tình huống: dependency nâng cấp nhưng hành vi HTTP đổi ngoài dự kiến

Một ứng dụng Java tích hợp cổng thanh toán đang dùng Apache HttpClient 4.5.x qua `RestTemplate`. Nhóm nâng Spring Framework lên 6.x và thay dependency `httpclient` bằng `httpclient5`. Code sửa đủ để biên dịch; API health trả 200. Tuy vậy, sau rollout có các phản ánh:

- P99 request tăng: client **chờ xin connection** lâu hơn mặc dù connect timeout đã được đặt.
- Một số GET tự động retry nhiều hơn dự kiến; số HTTP attempts khác số operations.
- Request có ký HMAC bị từ chối: query/path encoding đổi ở một số trường hợp.
- Session authentication thất bại: cookie policy hoặc auth context đổi.
- TLS certificate/private CA hoặc proxy settings không còn áp vào đúng transport.
- Pool metrics mang tên cũ biến mất, khiến on-call tưởng không có connections.

**Đây không chỉ là đổi package import**. HttpClient 5 thay đổi cấu trúc cấu hình từ tầng message-exchange tới connection/TLS, định nghĩa timeout bằng các kiểu `Timeout`/`TimeValue`, cách dựng manager và retry strategy. Nếu đổi 5.x nhưng vẫn dựa assumptions 4.x, ứng dụng có thể chạy nhưng **không còn hành vi tương đương** ở mạng bất thường.

Bài thuộc chương **Chuyển đổi client** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** — thiết kế HTTP client tin cậy từ URI, headers, methods, responses tới xác thực, timeout, retry, pooling và quan sát; thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi và kiểm thử các tình huống mạng bất thường. Chủ đề trực tiếp: **Chuyển Apache HttpClient 4 sang 5 và kiểm tra khác biệt cấu hình**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định client/runtime đang dùng HttpClient 4.x, 5.x Classic hay 5.x Async và tránh chọn sai backend khi cấu hình Spring.
2. Phân biệt Maven coordinates/Java packages `org.apache.http.*` với `org.apache.hc.client5.*` và `org.apache.hc.core5.*`.
3. Dùng migration path **4.x Classic → 5.x Classic** để giữ mô hình xử lý blocking trước khi thay đổi sang async.
4. Di chuyển connection manager, limits, lease/connect/socket/response timeouts, TTL, strict/lax pool policy và metrics.
5. Di chuyển TLS/mTLS, proxy, DNS, auth credentials/cookies, redirects, request/response entity APIs và interceptors.
6. Nhận diện thay đổi URI normalization/encoding — đặc biệt với signed URLs, signature headers và request target bytes.
7. Kiểm nội bộ retry policy, idempotency, replayable body, 429/503 và nested retries khi đổi library.
8. Tích hợp HttpClient 5 với `RestTemplate`/`RestClient` trên Spring Framework 6; giữ nguyên timeout, TLS, pool, auth và lifecycle.
9. Viết regression tests kiểm cả **HTTP bytes**, endpoint, status/body, network failures, connection lease, retry attempts và side effects.
10. Lên kế hoạch dual-run/canary/rollback có telemetry, xác nhận kết quả theo business SLO.

**Phạm vi kỹ thuật:** Java 17; Apache HttpClient **4.5.x** → **5.x Classic** (tham chiếu tài liệu 5.6.x cho một số APIs), Spring Framework 6.x/Boot 3.x; chỉ bàn Async/HTTP/2 như bước riêng có điều kiện. Code dùng `partner.example.invalid` là hostname tài liệu, không thể kết nối. Cần đồng bộ HttpClient–HttpCore theo BOM/dependency management và đối chiếu Javadocs **đúng minor version** của project.

## 2. Lộ trình an toàn: đổi phiên bản thư viện khác với đổi mô hình I/O

Tài liệu chính thức Apache khuyến nghị chuyển **Classic trước**, rồi mới đánh giá async streaming/HTTP2. Hình dung:

```mermaid
flowchart TD
  A["Apache HttpClient 4.5.x Classic"] --> B["Inventory actual behavior + baseline contract tests"]
  B --> C["Add HttpClient 5 coordinates; isolate imports"]
  C --> D["Migrate to HttpClient 5 Classic"]
  D --> E["Parity tests: URI, TLS, auth, pool, timeout, retry"]
  E --> F{"Equivalent behavior confirmed?"}
  F -->|No| G["Fix config/rollback with evidence"]
  G --> E
  F -->|Yes| H["Controlled canary and monitored cutover"]
  H --> I{"Need Async/HTTP2?"}
  I -->|No| J["Retain Classic for blocking integration"]
  I -->|Yes| K["Separate design/test migration to 5 Async"]
```

### 2.1. Không trộn ba thay đổi trong một PR

- Đổi **Apache 4 → 5**: đổi package, APIs, config mapping và behavior validation.
- Đổi **RestTemplate → RestClient**: đổi application facade, error handler, conversion, status mapping.
- Đổi **blocking Classic → async HTTP/2**: đổi concurrency model, body publisher/consumer và resource lifecycle.

Nếu làm cả ba cùng lúc, một regression có thể đến từ transport, Spring facade hoặc reactive/async scheduler. **Ưu tiên một chiều thay đổi tại một thời điểm**, dùng contract tests bất biến. Nếu Spring 6 upgrade bắt buộc diễn ra cùng lúc do compatibility, càng cần baseline test trên build cũ trước thay đổi.

### 2.2. Bộ acceptance criteria tối thiểu

Một migration đủ an toàn khi:
- Cùng request nghiệp vụ tạo **tương đương method, authority, encoded path/query, headers, body**.
- Cùng status/response headers/body được xử lý theo contract cũ.
- TLS hostname verification, trust CA và client cert mTLS vẫn thực thi, wrong certificate phải **FAIL**.
- Credential scope (origin/proxy), cookies và redirects không rộng hơn thiết kế cũ.
- Total/per-route concurrency, connection lease timeout, connect/read timeouts và body cleanup giữ đúng budget.
- Retry eligibility, maximum attempts, backoff và idempotency **không âm thầm tăng số sends**.
- Có metrics/tracing để so **logical operation vs HTTP attempt vs network send**.
- Production rollback không cần rollback dữ liệu side-effecting không thể khôi phục.

## 3. Bản đồ module Maven và namespace Java

| Chủ đề | HttpClient 4.x | HttpClient 5.x |
|---|---|---|
| Maven client artifact | `org.apache.httpcomponents:httpclient` | `org.apache.httpcomponents.client5:httpclient5` |
| Maven core artifact | `org.apache.httpcomponents:httpcore` | `org.apache.httpcomponents.core5:httpcore5` |
| Classic client package | `org.apache.http.impl.client.*` | `org.apache.hc.client5.http.impl.classic.*` |
| Classic request methods | `org.apache.http.client.methods.*` | `org.apache.hc.client5.http.classic.methods.*` |
| Classic manager | `org.apache.http.impl.conn.*` | `org.apache.hc.client5.http.impl.io.*` |
| Request config | `org.apache.http.client.config.*` | `org.apache.hc.client5.http.config.*` |
| Core HTTP types | `org.apache.http.*` | `org.apache.hc.core5.http.*` |
| Core utilities | `org.apache.http.util.EntityUtils` | `org.apache.hc.core5.http.io.entity.EntityUtils` |
| `HttpHost` | `org.apache.http.HttpHost` | `org.apache.hc.core5.http.HttpHost` |
| `Timeout` | many `int` milliseconds | `org.apache.hc.core5.util.Timeout` |
| `TimeValue` | `long` + `TimeUnit` patterns | `org.apache.hc.core5.util.TimeValue` |

Hai major versions **có thể cùng tồn tại trong một classpath** do coordinates và packages khác nhau. Điều đó hữu ích cho migration staged tests, **không có nghĩa chúng tương thích nhị phân**. Một `org.apache.http.client.HttpClient` 4.x không phải `org.apache.hc.client5.http.classic.HttpClient` 5.x; không thể truyền 4.x instance vào một Spring 6 factory cần 5.x.

### 3.1. Maven dependency theo BOM

```xml
<!-- Phiên bản do platform BOM/Spring Boot dependency management quản lý. -->
<dependency>
  <groupId>org.apache.httpcomponents.client5</groupId>
  <artifactId>httpclient5</artifactId>
</dependency>
```

Nếu project không dùng BOM, **phải chỉ định phiên bản HttpClient 5.x được quản lý, tương thích HttpCore 5.x**; không paste một version ngẫu nhiên riêng cho httpcore5. Có thể cần `httpcore5-h2` theo transport/protocol dependencies, nhưng **Classic không tự động biến thành HTTP/2 Async** chỉ vì module H2 có trong classpath.

Mẫu Gradle khi platform quản lý versions:

```gradle
dependencies {
    implementation("org.apache.httpcomponents.client5:httpclient5")
}
```

Gradle project không có version management phải cung cấp version tương thích qua catalog/platform/constraint.

### 3.2. Dependency graph và runtime verification

Khi chuẩn bị migrate, dùng Maven/Gradle dependency graph ở **bước CI do Prime hoặc project owner thực hiện**; bài học này chỉ đưa ví dụ lệnh, **không chạy build**:

```bash
mvn dependency:tree -Dincludes=org.apache.httpcomponents:*,org.apache.httpcomponents.client5:*,org.apache.httpcomponents.core5:*

# Gradle:
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency httpclient5 --configuration runtimeClasspath
```

Cần xem full classpath/bom/version conflicts; Bash/Maven `-Dincludes` dùng dấu phẩy nhưng một số shell cần quote selector pattern, điều chỉnh thực tế. Đừng xóa 4.x dependency “theo cảm giác” nếu thư viện khác vẫn dùng nó; trước tiên xác định owners, transitive consumers và nếu đồng tồn tại có leakage tài nguyên/duplicate network clients.

## 4. Bảng chuyển API chính: biên dịch là bước đầu

| 4.x | 5.x Classic / Core 5 | Lưu ý kiểm thử |
|---|---|---|
| `HttpClients.custom()` | `HttpClients.custom()` ở namespace mới | Cùng method name, **khác type** |
| `CloseableHttpClient` | `CloseableHttpClient` mới | Không interchange |
| `HttpGet`, `HttpPost` | `HttpGet`, `HttpPost` mới | Body/method semantics test |
| `HttpRequestBase` | `HttpUriRequestBase` | Request/interceptor casts thay |
| `HttpEntityEnclosingRequest` | `HttpEntityContainer` | 5.x có entity cho mọi method khi caller gán |
| `HttpResponse.getStatusLine().getStatusCode()` | `HttpResponse.getCode()` | Status reason phrase không làm business parser |
| `HttpResponse.getStatusLine()` | `new StatusLine(response)` | Legacy logging phải sửa |
| `HttpRequest.getRequestLine()` | `new RequestLine(request)` | Raw request target có thể đổi encoding |
| `HttpMessage.getAllHeaders()` | `MessageHeaders.getHeaders()` | Header multivalue/order contract |
| `BasicHttpContext` | `HttpCoreContext`/`HttpClientContext` | Context scopes thay |
| `HttpClients.custom().setRetryHandler(...)` | `setRetryStrategy(...)` | Retry behavior phải xác nhận |
| `closeExpiredConnections()` | `ConnPoolControl.closeExpired()` | Manager maintenance |
| `closeIdleConnections(...)` | `ConnPoolControl.closeIdle(...)` | Unit/time semantics |
| `RequestConfig.setConnectTimeout(...)` | `ConnectionConfig.setConnectTimeout(Timeout)` | 5.x setter trong RequestConfig deprecated |
| `RequestConfig.setSocketTimeout(...)` | `ConnectionConfig.setSocketTimeout(Timeout)` | Distinguish response timeout |
| `RequestConfig.setConnectionRequestTimeout(...)` | `RequestConfig.setConnectionRequestTimeout(Timeout)` | Lease wait |
| `HttpClients.custom().setDefaultSocketConfig(...)` | Manager builder `setDefaultSocketConfig` | Config layer moved |
| `URIUtils.normalizeSyntax(...)` | `URIBuilder.optimize()` newer 5.x | Behavior **not byte-for-byte equivalent** |

Đối chiếu [Apache migration-to-classic](https://hc.apache.org/httpcomponents-client-5.6.x/migration-guide/migration-to-classic.html). Tên một số builder API thay theo version (ví dụ `setTlsSocketStrategy` trong bản mới, `setSSLSocketFactory`/`setTlsStrategy` trong version trước), nên hãy tham chiếu tài liệu **cùng artifact đã khóa** thay vì trộn code từ các mốc 5.0/5.6.

### 4.1. Không search-replace mọi `org.apache.http` bằng một prefix

Ví dụ `HttpHost` thuộc **Core 5**, không thuộc `client5`; `Timeout` và `TimeValue` thuộc `org.apache.hc.core5.util`. Một rewrite tự động có thể tạo class name tưởng đúng nhưng không compile. Cần phân loại từng import theo package client/core/classic/async.

### 4.2. Test backward compatibility là behavior, không reflection

Hai types 4/5 có cùng name như `HttpGet` nhưng là classes khác. Nếu reflection-based interceptors, serializers hoặc plugins cache class names, cần migration riêng. Kiểm runtime bằng executed tests và dependency injection, không chỉ grep import.

## 5. Lớp cấu hình 5.x: đặt thông số ở đúng tầng

HttpClient 5 phân tách rõ:

| Tầng | Class cấu hình | Phạm vi ví dụ | Dữ liệu quan trọng |
|---|---|---|---|
| **Connection/socket** | `ConnectionConfig`/`SocketConfig` | Per-route/connection | connect, socket I/O timeout, TTL, idle timeout |
| **TLS** | `TlsConfig` và `ClientTlsStrategyBuilder`/`TlsSocketStrategy` | Host/handshake | TLS protocol/ciphers/verify/SSLContext |
| **Pool** | `PoolingHttpClientConnectionManagerBuilder` | Per-route/total | MaxTotal, DefaultMaxPerRoute, STRICT/LAX, FIFO/LIFO |
| **Message request** | `RequestConfig` | Per request/client | Connection request (lease), response timeout, redirects, cookies |
| **Execution chain** | `HttpClientBuilder` | Per client | Retry, redirect, auth, proxy, interceptors |
| **Logical integration** | Spring RestClient/RestTemplate | Per dependency | URI templates, conversion, status mapping, tracing |

Cấu hình **5.x `RequestConfig#setConnectTimeout` còn có thể xuất hiện nhưng deprecated** trong 5.6; nên chuyển sang `ConnectionConfig.Builder#setConnectTimeout`. Không đánh đồng connect timeout với `setConnectionRequestTimeout` hoặc `setResponseTimeout`.

### 5.1. Timeout là typed values

```java
import org.apache.hc.core5.util.Timeout;
import org.apache.hc.core5.util.TimeValue;

Timeout lease = Timeout.ofMilliseconds(400);
Timeout connect = Timeout.ofSeconds(2);
Timeout response = Timeout.ofSeconds(5);
TimeValue ttl = TimeValue.ofMinutes(5);
```

Các factory methods encode đơn vị rõ hơn `int 2000`, giảm lỗi nhầm milliseconds/seconds. Nhưng **typed values không tự bảo đảm một overall deadline**: redirects, retries, body decoding và pool acquire có thể làm thời gian business operation vượt một timeout đơn lẻ.

## 6. HttpClient 4.x baseline: mẫu Classic trước migration

Mã tham khảo 4.5.x đang hoạt động, cố tình làm rõ mọi giới hạn:

```java
// Apache HttpClient 4.5.x imports:
import org.apache.http.client.config.RequestConfig;
import org.apache.http.impl.client.CloseableHttpClient;
import org.apache.http.impl.client.HttpClients;
import org.apache.http.impl.conn.PoolingHttpClientConnectionManager;

PoolingHttpClientConnectionManager manager =
    new PoolingHttpClientConnectionManager();

manager.setMaxTotal(100);
manager.setDefaultMaxPerRoute(20);

RequestConfig requestConfig = RequestConfig.custom()
    .setConnectionRequestTimeout(400) // milliseconds
    .setConnectTimeout(2000)         // milliseconds
    .setSocketTimeout(5000)          // milliseconds
    .setRedirectsEnabled(false)
    .build();

CloseableHttpClient oldClient = HttpClients.custom()
    .setConnectionManager(manager)
    .setDefaultRequestConfig(requestConfig)
    .disableAutomaticRetries()
    .build();
```

Các timeout trên là **ví dụ**; 4.x `setSocketTimeout` là timeout cho socket I/O inactivity, không total response/body deadline. Connection manager phải được close khi application shutdown. Đừng đưa đoạn này vào cùng Java source file với imports 5.x có class names giống nhau; dùng separate modules/classes cho parity tests.

### 6.1. Baseline tests trước khi thay dependency

Lưu test observations cho:
- Exact scheme/authority/port, URI raw path/query (bao gồm `%2F`, `+`, dấu cách/Unicode), order/duplicate query fields.
- Headers multivalue, auth, cookies, request entity/content-type/transfer encoding.
- TLS truststore/hostname verification/mTLS/proxy.
- Connection lease wait, connect/read behavior, pool max total/per route, response close.
- Redirect policy, retry policy, idempotent methods/POST, 429/503.
- Exception class and cause chain, HTTP status conversion và logical operation result.
- Metrics/tracing tags, attempt counts and resource footprints under burst.

**Đừng chỉ chụp sample output từ curl**: nó không chứng minh client 4.x đã gửi bytes nào. Dùng HTTP stub/fixture nhận request thực và test cùng vectors sau migration.

## 7. HttpClient 5 Classic: cấu hình tương đương có chủ đích

Mẫu **Apache HttpClient 5.6.x Classic** (đối chiếu imports từ bản đã chọn):

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.pool.PoolConcurrencyPolicy;
import org.apache.hc.core5.pool.PoolReusePolicy;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

PoolingHttpClientConnectionManager manager =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setMaxConnTotal(100)
        .setMaxConnPerRoute(20)
        .setPoolConcurrencyPolicy(PoolConcurrencyPolicy.STRICT)
        .setConnPoolPolicy(PoolReusePolicy.LIFO)
        .setDefaultConnectionConfig(
            ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(2))
                .setSocketTimeout(Timeout.ofSeconds(5))
                .setTimeToLive(TimeValue.ofMinutes(5))
                .build())
        .build();

RequestConfig requestConfig = RequestConfig.custom()
    .setConnectionRequestTimeout(
        Timeout.ofMilliseconds(400))
    .setResponseTimeout(Timeout.ofSeconds(5))
    .setRedirectsEnabled(false)
    .build();

CloseableHttpClient newClient = HttpClients.custom()
    .setConnectionManager(manager)
    .setDefaultRequestConfig(requestConfig)
    .disableAutomaticRetries()
    .build();
```

**Không phải copy-paste “bảo đảm parity”**: 4.x `socketTimeout` và 5.x `responseTimeout`/`SocketConfig` có semantics chi tiết khác theo backend, connection reuse, message framing. Mẫu đặt cả connection-level socket timeout và request-level response timeout để nêu rõ ý đồ; phải test timeout nhận headers, đọc body chậm, chunked streaming, proxy/TLS, pool lease riêng.

### 7.1. Bảng đối chiếu cấu hình mẫu

| Hành vi mong muốn | 4.x | 5.x |
|---|---|---|
| Total pool slots | `manager.setMaxTotal(100)` | `builder.setMaxConnTotal(100)` |
| Per-route slots | `setDefaultMaxPerRoute(20)` | `setMaxConnPerRoute(20)` |
| Lease wait | `setConnectionRequestTimeout(400)` | `setConnectionRequestTimeout(Timeout.ofMilliseconds(400))` |
| TCP connect | `RequestConfig.setConnectTimeout(2000)` | `ConnectionConfig.setConnectTimeout(Timeout.ofSeconds(2))` |
| I/O idle | `RequestConfig.setSocketTimeout(5000)` | `ConnectionConfig.setSocketTimeout(Timeout.ofSeconds(5))` |
| Per-message response | 4.x socket/read model | `RequestConfig.setResponseTimeout(Timeout.ofSeconds(5))` |
| Connection age | TTL in manager constructor or socket config | `ConnectionConfig#setTimeToLive(TimeValue)` |
| Redirects | `setRedirectsEnabled(false)` | `setRedirectsEnabled(false)` |
| Automatic retries | `disableAutomaticRetries()` | `disableAutomaticRetries()` |
| Pool strict cap | 4.x manager behavior | Explicit `PoolConcurrencyPolicy.STRICT` |

### 7.2. Cấu hình 5.x nên có lifecycle owner

Không tạo `CloseableHttpClient`/manager mới cho mỗi HTTP request: làm mất keep-alive/pool, tốn handshake/FD/threads. Tạo reusable client bean theo dependency/transport policy; close client/manager theo ownership khi application shutdown. Nếu manager được share giữa clients, hiểu ý nghĩa `setConnectionManagerShared` và ai chịu trách nhiệm close — không để hai beans đóng cùng manager khi client khác còn sử dụng.

## 8. Pool manager: STRICT/LAX và FIFO/LIFO không chỉ là tối ưu nhỏ

HttpClient 5 cho phép tường minh **pool concurrency policy**:

- `PoolConcurrencyPolicy.STRICT`: tôn trọng hard max connections theo contract.
- `PoolConcurrencyPolicy.LAX`: có thể vượt giới hạn per-route/total theo tình trạng tải để ưu tiên concurrency; không phù hợp nếu partner quota/FD budget bắt buộc hard cap.
- `PoolReusePolicy.LIFO`: ưu tiên dùng lại connection mới hoạt động, giúp connections ít dùng trở nên idle để expire.
- `PoolReusePolicy.FIFO`: dùng connections đều hơn, làm bớt cơ hội một nhóm idle bị thu hồi.

### 8.1. Hai policy khác nhau nhưng cả hai phải test

Từng pool policy không “tự bảo đảm p99 tốt”. Khi migrate:
- Nếu baseline 4.x có hard limit cần giữ, đặt `STRICT`.
- Nếu dùng `LAX`, kiểm số sockets thật trong load test và upstream quotas.
- Với `LIFO/FIFO`, đo TLS handshakes/sockets/idle expiry/latency khi traffic spiky.
- Đừng nhầm ``strict cookie policy`` với `PoolConcurrencyPolicy.STRICT` — hai khái niệm độc lập.
- Dùng HTTP/1.1 Classic để đo one-response-per-connection, không áp công thức HTTP/2 multiplex tự động.

### 8.2. PoolStats và việc đặt metric scopes

```java
import org.apache.hc.core5.pool.PoolStats;

PoolStats snapshot = manager.getTotalStats();

int leased = snapshot.getLeased();
int pending = snapshot.getPending();
int available = snapshot.getAvailable();
int max = snapshot.getMax();
```

Đây là **snapshot**, không nói tại sao connection bị giữ. Theo dõi total/per-route, response hold duration, outstanding callers và pool lease timeout trong cùng cửa sổ. Không dùng raw untrusted host trong metric labels; approved route/partner alias là đủ. Với `getStats(HttpRoute)`, dùng **actual route key** (gồm proxy/tunnel khi có), không giả định chỉ là hostname.

## 9. TTL, idle timeout, stale validation và connection pool cleanup

Khi chuyển 4.x → 5.x, “bao lâu thì một connection được tái sử dụng” là một **hợp đồng hiệu năng và vận hành**, không chỉ parameter tùy chọn.

### 9.1. TTL và idle timeout khác nhau

- **Connection time-to-live**: tuổi tối đa của connection trước khi bị loại theo pool policy, kể cả từng được active/keep-alive.
- **Idle timeout**: thời gian connection ở trạng thái không được sử dụng quá lâu.
- **Validate after inactivity**: sau khoảng idle nhất định, kiểm stale socket trước khi lease.
- **Keep-alive response hint**: server/proxy có thể thông báo thời gian giữ kết nối, nhưng pool vẫn cần giới hạn local.
- **Idle/expired eviction**: cơ chế đóng connections thừa/expired theo lịch hay lúc được lease.

Mẫu 5.x:

```java
ConnectionConfig connectionPolicy = ConnectionConfig.custom()
    .setConnectTimeout(Timeout.ofSeconds(2))
    .setSocketTimeout(Timeout.ofSeconds(5))
    .setTimeToLive(TimeValue.ofMinutes(5))
    .setIdleTimeout(TimeValue.ofMinutes(1))
    .setValidateAfterInactivity(TimeValue.ofSeconds(2))
    .build();

PoolingHttpClientConnectionManager manager =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setDefaultConnectionConfig(connectionPolicy)
        .setMaxConnTotal(100)
        .setMaxConnPerRoute(20)
        .build();
```

**Thực tế:** pool không nhất thiết đóng một expired connection chính xác ở millisecond expiry nếu không có maintenance/lease mới. Dùng eviction task theo ownership và test connection reuse/closed socket. Tham khảo [Apache 5.6 Connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html).

### 9.2. TTL bằng zero là bẫy migration

Apache migration preparation lưu ý **HttpClient 5 từ 5.0 coi zero TTL là không tái sử dụng connection** trong bối cảnh được hướng dẫn; trong 4.x ý nghĩa cùng giá trị ở overload cũ có thể khác. Không migrate nguyên xi `timeToLive=0` vì đoán “0 = vô hạn”. Dùng **finite positive TTL** rõ ràng rồi kiểm số connections/handshakes, hoặc cấu hình theo exact version Javadoc nếu contract cần unlimited.

### 9.3. Stale connection sau proxy/LB idle expiry

Một long-idle keep-alive socket có thể bị proxy/LB đóng từ xa. Nếu 4.x và 5.x có validate-after-inactivity/idle policy khác, request đầu sau idle dễ thấy `NoHttpResponseException`/`ConnectionClosedException`, rồi retry. Test:
1. Server nhận request A và giữ kết nối mở.
2. Local server/proxy đóng idle connection sau timeout.
3. Client gửi request B; quan sát reuse/reconnect/retry.
4. Assert không duplicate side-effecting request.
5. Quan sát handshake count/connection usage.

Đừng chỉ tăng toàn bộ retry, vì root cause có thể là stale socket/idle mismatch.

### 9.4. Eviction có lifecycle riêng

Một eviction scheduler cần được **sở hữu bởi application bean** và đóng khi service dừng. `closeExpired()`/`closeIdle(...)` của manager không phải đảm bảo HTTP response body của in-flight request sẽ complete. Không chạy maintenance với tần suất quá cao làm lock contention. Đừng thêm eviction thread riêng **mỗi request**.

### 9.5. Chi tiết 5.6 async connection lease timeouts

Trong các bản 5.6.x/HttpCore 5.4.x có caveat **riêng cho async pool**: pending lease timeout có thể được kiểm khi connection trả về hoặc khi `closeExpired()` được gọi; ở một số `STRICT` versions, behavior còn phụ thuộc HttpCore patch level. Đây **không phải lỗi mặc định của Classic pool**. Nếu migration yêu cầu Async, đọc [Apache connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html) theo **artifact versions khóa** và có integration test pending lease deadline thật — đừng giả định một API timeout được kiểm tại cùng thời điểm cho Classic và Async.

## 10. Connection lease, connect, response timeout: ba bài test riêng

```mermaid
sequenceDiagram
    participant C as Calling thread
    participant P as Apache connection manager
    participant N as TCP/TLS transport
    participant S as Partner server
    C->>P: request connection for route
    alt pool full
      P-->>C: lease timeout before HTTP send
    else lease available
      P-->>C: connection available or new slot
      C->>N: DNS/TCP/TLS if new
      alt connect fails
        N-->>C: connect timeout / I/O failure
      else connected
        C->>S: HTTP request
        alt server slow
          S-->>C: read/response timeout
        else response arrives
          S-->>C: HTTP status + body
        end
      end
    end
```

| Budget | 4.x typical config | 5.x recommended layer | Expected test evidence |
|---|---|---|---|
| Pool acquire | `RequestConfig.connectionRequestTimeout(int)` | `RequestConfig.connectionRequestTimeout(Timeout)` | Request B never reaches local stub while A holds route slot |
| TCP connect | `RequestConfig.connectTimeout(int)` | `ConnectionConfig.connectTimeout(Timeout)` | Destination not accepting TCP; no HTTP status |
| Socket read/I/O | `RequestConfig.socketTimeout(int)` | `ConnectionConfig.socketTimeout(Timeout)` | Stalled body/header read |
| Response waiting | 4.x read/socket behavior | `RequestConfig.responseTimeout(Timeout)` | Server deliberately delays response |
| TLS handshake | `SSLSocket`/socket-level settings | `SocketConfig`/`TlsConfig`/transport policies | Slow handshake test, not assumed same connect timeout |
| Business operation | Application/Resilience policy | Application deadline including all attempts | Overall end-to-end bound |

**Quan trọng:** response timeout của HC5 **không phải deadline toàn bộ**; tự động request re-execution/retry có thể làm thời gian vượt giá trị này, và một số transports multiplexed không hỗ trợ cùng semantics. Test ít nhất: chờ headers, headers sớm nhưng body chunks chậm, no body completion, proxy CONNECT slow, pool saturated, multiple retries.

### 10.1. Không đặt lease timeout quá lớn hơn total deadline

Nếu service yêu cầu operation hoàn tất trong 2s, nhưng lease timeout 30s và remote read timeout 30s, client có thể chiếm servlet worker cho tới khi caller đã hủy. Phải có total deadline/cancellation và đặt per-phase budgets hợp lý. Kể cả `timeout 0` nếu phiên bản định nghĩa là infinite, không dùng để “tránh lỗi timeout”.

### 10.2. Mẫu test saturate pool bằng local HTTP server

Với `maxConnPerRoute=1`:
- HTTP server nhận request #1 rồi cố ý giữ response body mở.
- Request #2 gửi từ thread khác phải **lease timeout** theo `connectionRequestTimeout`.
- HTTP stub nhận đúng **một** request trước release.
- Releasing/canceling request #1 cho phép request #3 tiếp tục bình thường.
- Đo `manager.getStats(route).getPending()`/`getLeased()`; kiểm route key.
- Đừng dựa tuyệt đối vào exception **message** vì package/provider version thay.

Nếu test #2 báo connect timeout thay lease timeout, setup đang không đảm bảo request #1 giữ connection; cần sửa fixture, không nới assert thành “any IOException”.

## 11. TLS trong 5.x: không chuyển trust policy thành trust-all

HttpClient 4.x thường dùng `SSLConnectionSocketFactory` hoặc `SSLContexts.custom()` với `Registry<ConnectionSocketFactory>`. 5.x đã tách **TLS strategies**, và một số class cũ vẫn tồn tại nhưng bị deprecated trong newer 5.x; migration phải chọn đúng **Classic** vs **Async** TLS builder.

### 11.1. 5.6 Classic TLS với SSLContext dành cho một partner

```java
import javax.net.ssl.SSLContext;
import org.apache.hc.client5.http.ssl.ClientTlsStrategyBuilder;
import org.apache.hc.client5.http.ssl.TlsSocketStrategy;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;

// SSLContext do ứng dụng load từ trusted CA/mTLS test keystores.
// Không dùng TrustAllStrategy/NoopHostnameVerifier.
SSLContext partnerContext =
    loadPartnerSslContextFromTrustedStores();

TlsSocketStrategy tls = ClientTlsStrategyBuilder.create()
    .setSslContext(partnerContext)
    .buildClassic();

PoolingHttpClientConnectionManager cm =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setTlsSocketStrategy(tls)
        .setMaxConnTotal(100)
        .setMaxConnPerRoute(20)
        .build();
```

`loadPartnerSslContextFromTrustedStores()` là **helper của ứng dụng**, không phải API Apache. Helper cần tạo `KeyStore`/`TrustManagerFactory`/`KeyManagerFactory` theo certificate policy; không gọi `X509TrustManager.checkServerTrusted` rỗng. API `buildClassic()`/`TlsSocketStrategy` trong ví dụ tham chiếu HttpClient 5.5+/5.6; bản 5.x cũ hơn dùng APIs khác — **phải chọn đúng runtime BOM**.

### 11.2. Certificate chain và endpoint identity bắt buộc

- Server cert chain phải đi về CA được trust.
- Client phải kiểm hostname URL khớp `Subject Alternative Name`/service identity.
- TLS protocol/cipher đúng policy; không bật TLS 1.0/1.1 để chữa handshake.
- Nếu mTLS, client có **private key + client certificate** và server tin client CA.
- Proxy TLS interception nếu được cho phép phải có security owner/trust boundaries.
- Không chuyển sang `NoopHostnameVerifier`, `TrustAllStrategy` hoặc `TrustSelfSignedStrategy` như một “fix migration”.

### 11.3. Bẫy TLS code copied từ 4.x

Một file 4.x dùng `SSLConnectionSocketFactory` có thể được thay bằng class tên giống ở 5.x nhưng constructor/registry/manager path khác. Nó có thể compile nhờ deprecated APIs nhưng không áp đúng SSLContext mới, đặc biệt khi Spring Boot tự tạo request factory khác. **Test wrong CA/wrong SAN bắt buộc fail** với actual outbound client và đúng truststore; positive TLS handshake không đủ.

### 11.4. Hạn chế bảo mật khi setSystemProperties/useSystemProperties

Nếu HttpClient builder dùng `useSystemProperties()` hoặc TLS builder gọi tương tự, các JVM global proxy/TLS properties có thể được áp, tùy library. Trong migration phải kiểm:
- `javax.net.ssl.trustStore`/`keyStore` và certificate sources.
- `https.protocols`/`https.cipherSuites`.
- `http.proxyHost`/`https.proxyHost`, nonProxyHosts.
- Mặc định trust anchors (JDK) vs partner-specific CA.

Không mặc định rằng Java HTTP client nào cũng tự đọc `HTTPS_PROXY` environment giống curl. **Ưu tiên per-client explicit config**, giảm khác biệt laptop/CI/production.

## 12. mTLS, keystore và cert selection phải test riêng

Một outbound service dùng mTLS thường có:
- **Client truststore**: CA chứng minh server.
- **Client keystore**: client cert/private key để server xác thực caller.
- **Server truststore**: CA chứng minh client (nằm phía đối tác).
- Certificate alias, key password, validity, EKU, trust chain và SAN là các assumptions cần giữ.

### 12.1. Tạo SSLContext từ JSSE KeyManagerFactory và TrustManagerFactory

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.SSLContext;

static SSLContext mtlsContext(
        Path clientIdentityP12,
        char[] clientStorePassword,
        Path serverCaTrustP12,
        char[] trustPassword) throws Exception {

    KeyStore identity = KeyStore.getInstance("PKCS12");
    try (InputStream in =
            Files.newInputStream(clientIdentityP12)) {
        identity.load(in, clientStorePassword);
    }

    KeyManagerFactory kmf =
        KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm());
    kmf.init(identity, clientStorePassword);

    KeyStore trust = KeyStore.getInstance("PKCS12");
    try (InputStream in =
            Files.newInputStream(serverCaTrustP12)) {
        trust.load(in, trustPassword);
    }

    TrustManagerFactory tmf =
        TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm());
    tmf.init(trust);

    SSLContext ssl = SSLContext.getInstance("TLS");
    ssl.init(
        kmf.getKeyManagers(), tmf.getTrustManagers(),
        new SecureRandom());
    return ssl;
}
```

Đoạn minh họa dùng **cùng password để mở keystore và phục hồi private key**; nếu key password khác, cần tham số riêng. Không đọc arbitrary path từ user; dùng secret manager/approved volumes. Cấu hình `ClientTlsStrategyBuilder#setSslContext` với context ấy. **Client cert không tự được gửi nếu server không yêu cầu**, và server cert vẫn phải được verify — đừng coi mTLS thay hostname validation.

### 12.2. Bộ negative tests

| Case | Mong đợi |
|---|---|
| Correct CA, correct SAN, client cert hợp lệ | Handshake PASS |
| Client trust CA sai | TLS fail trước HTTP response |
| Server cert SAN sai | TLS hostname verify fail |
| Client keystore thiếu private key | Initialization/handshake fail |
| Client leaf expired/wrong EKU | Server TLS rejection |
| Server không request client cert | mTLS policy test phải phát hiện (không tự PASS) |
| Client cert trusted nhưng app unauthorized | TLS PASS, có thể HTTP 403 |
| Cert rotation với pooled old connection | Force new handshake để test cert mới |

Nếu TLS exception nằm trong Spring `ResourceAccessException`, inspect cause chain; không map nó thành HTTP 503 từ partner.

## 13. Proxy routing: đổi manager có thể đổi route key

HttpClient 5 hỗ trợ proxy qua `HttpHost`/`HttpRoutePlanner`, SystemDefaultRoutePlanner và related policies. Khi di chuyển:
- Xác minh **proxy used or bypassed** per partner.
- HTTP `CONNECT` cho HTTPS và proxy auth 407.
- Tên proxy thực được DNS resolve ở đâu; destination DNS có thể ở proxy.
- Per-route connection limits dùng actual `HttpRoute`, có thể khác intuitive hostname.
- Không gửi `Authorization` origin sang proxy, và không gửi `Proxy-Authorization` cho origin.
- TLS SNI/hostname vẫn ràng buộc hostname URL, dù TCP route qua proxy.
- System property `http.proxyHost` không đồng nghĩa env variable `HTTPS_PROXY` của shell.

### 13.1. HttpHost ở Core 5

Ví dụ dạng API:

```java
import org.apache.hc.core5.http.HttpHost;
import org.apache.hc.client5.http.impl.classic.HttpClients;

HttpHost proxy = new HttpHost(
    "http", "proxy.corp.example.invalid", 8080);

CloseableHttpClient apache = HttpClients.custom()
    .setProxy(proxy)
    .setConnectionManager(cm)
    .build();
```

`cm` là manager 5.x đã xây. Đây là **chỉ dẫn API**; không kết nối hostname `example.invalid`. Trong production, credentials provider/proxy exclusions hoặc route planner có thể phức tạp hơn; test actual proxy CONNECT/407/redirect scenarios, không chỉ assert `setProxy` được gọi.

### 13.2. Proxy trong Spring RestClient khác browser

`RestClient` với Apache `HttpComponentsClientHttpRequestFactory` chỉ dùng proxy cấu hình trên Apache/route planner hoặc thuộc defaults có chủ đích. Không tự suy `HTTP_PROXY`/`NO_PROXY` environment variables có cùng semantics giữa JDK/Apache/OkHttp/WebClient. Test outbound route bằng local proxy server có request counting và proper authorization redaction.

## 14. Authentication: Basic/Digest/Bearer và phạm vi credential

Trong 4.x có `CredentialsProvider`/`AuthScope` và auth schemes. 5.x vẫn có concepts tương ứng nhưng package khác, API constructor/credentials char[] thay đổi; **đừng giữ auth provider 4.x** rồi truyền vào client 5.x.

### 14.1. BasicCredentialsProvider trong 5.x

```java
import org.apache.hc.client5.http.auth.AuthScope;
import org.apache.hc.client5.http.auth.UsernamePasswordCredentials;
import org.apache.hc.client5.http.impl.auth.BasicCredentialsProvider;

BasicCredentialsProvider credentials =
    new BasicCredentialsProvider();

credentials.setCredentials(
    new AuthScope(
        "https", "partner.example.invalid", 443,
        null, null),
    new UsernamePasswordCredentials(
        "sandbox-user",
        sandboxPasswordCharArray));
```

Mã minh họa API 5.x; `sandboxPasswordCharArray` đến từ secret provider, không hardcode production password. `AuthScope` nên ràng buộc **scheme, host, port và realm** theo policy, không wildcard mọi host trừ khi contract thật sự yêu cầu. HTTP Basic chỉ truyền trên TLS endpoint được verify. Với OAuth2 Bearer token, thường ứng dụng dùng interceptor/filter riêng; đừng coi BasicCredentialsProvider sẽ tự làm OAuth refresh/token caching.

### 14.2. Auth cache và preemptive authentication

Chuyển từ challenge-based auth (server gửi 401 `WWW-Authenticate` trước) sang preemptive Basic có thể giảm một round trip nhưng cũng làm rủi ro leak tăng. Test:
- Request đầu có gửi `Authorization` ngay hay sau challenge?
- Redirect same-origin/cross-origin có forward credentials không?
- Proxy 407 dùng đúng `Proxy-Authorization` và credential scope.
- Auth cache có bị share sai giữa tenants/partners?
- TLS hostname verification vẫn luôn bật trước gửi secret.
- Retry hoặc resend có nhân số auth headers/requests ngoài expected không?

### 14.3. NTLM/Kerberos/SPNEGO có rủi ro migration riêng

Một số schemes/chains từng được dùng trong HttpClient 4.x có trạng thái hỗ trợ/deprecated khác trong 5.x mới (ví dụ legacy NTLM). **Không tuyên bố mọi auth mechanism 4.x được thay thế tương đương**; kiểm đúng 5.x minor version, server negotiation, corporate SSO/proxy policies và integration tests. Nếu không được hỗ trợ, thiết kế transport/auth replacement rõ ràng thay vì bypass security.

## 15. Cookie policy và CookieStore có thể thay hành vi đăng nhập

Cookie handling thay đổi giữa major versions, nhất là `SameSite`/domain/path/expiry, strict vs relaxed parsing và date handling. Với server-to-server stateless APIs, đôi khi **nên disable cookie management**; với sessionful legacy API, phải test giữ cookie.

### 15.1. 5.x strict cookie policy

```java
import org.apache.hc.client5.http.cookie.StandardCookieSpec;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.cookie.BasicCookieStore;
import org.apache.hc.client5.http.protocol.HttpClientContext;

RequestConfig config = RequestConfig.custom()
    .setCookieSpec(StandardCookieSpec.STRICT)
    .build();

HttpClientContext context = HttpClientContext.create();
context.setCookieStore(new BasicCookieStore());
context.setRequestConfig(config);
```

`CookieStore`/`HttpClientContext` ở trên có thể dùng **per session/request context**, không nhất thiết là global singleton. Hướng dẫn Apache khuyến nghị strict policy; nhưng nếu partner cũ gửi cookie không chuẩn, migration cần chọn behavior theo hợp đồng và **không nới tất cả validation chỉ vì một cookie lạ**.

### 15.2. Session isolation và concurrency

- Shared global CookieStore trong multitenant client có thể rò session của tenant A sang B.
- Per-request context quá hẹp có thể mất session giữa nhiều requests nếu app thực sự cần cookie.
- Cookie path/domain/secure rules và redirects cần test qua local HTTP stub.
- Kiểm `Set-Cookie`/`Cookie` **trên wire**, không chỉ assert `CookieStore` entry count.
- Dữ liệu `Cookie` là secret: không log full header trong wire debugging hoặc incident reports.
- Không retry POST tạo session/CSRF token khi body không replayable.

## 16. Request URI normalization và encoding: nguy cơ đặc biệt với HMAC

Apache ghi nhận **5.x có khác biệt trong URL normalization/encoding**. 4.x có `RequestConfig.normalizeUri`; setting ấy bị loại bỏ ở 5.x. `URIUtils.normalizeSyntax` (4.x) không là API công khai tương đương ở 5.x. Trong Core 5 `URIBuilder`, `normalizeSyntax` phiên bản 5.3 đã chuyển/deprecate favor `optimize` với semantics mã hóa kỹ hơn theo RFC 3986.

### 16.1. Khi nào một byte khác cũng quan trọng?

Nếu ứng dụng ký HMAC signature dựa trên canonical method/path/query/headers, chỉ cần thay cách encode một ký tự có thể dẫn tới `401 Signature mismatch`. Những input đáng test:

| Input logical | Wire target/encoding cần so | Rủi ro |
|---|---|---|
| ID có dấu cách | `space` → `%20` vs `+` | Khác query/form encoding |
| Slash trong path segment | `a/b` vs `a%2Fb` | Khác route/authorization |
| Dấu cộng literal | `a+b` vs `a%2Bb` | Bị decode thành space nếu form-style |
| Percent encoded | `%2F` vs `%252F` | Double encoding |
| Unicode | NFC/NFD/UTF-8 percent bytes | Signature/canonical mismatch |
| Dot segments | `/x/../y` vs `/y` | Path normalization |
| Repeated query names | `a=1&a=2` | Thứ tự/cardinality |
| Empty vs absent | `?a=` vs no `a` | Canonical query khác |
| Query parameter order | `b=2&a=1` vs `a=1&b=2` | Signature algorithm may care |
| Reserved characters | `?`, `#`, `&`, `=`, `;` | URI parser changes |
| Raw path with trailing slash | `/items` vs `/items/` | API route differs |
| IDN hostname | Unicode label vs punycode | TLS SAN/Host verification |

**Không làm “string normalization” tùy tiện trước hoặc sau khi ký**, và không xây URI bằng nối raw untrusted path segments. Chọn **URI builder/canonicalization algorithm có versioned contract**, test từ logical inputs tới exact request target bytes.

### 16.2. So sánh thực sự trên HTTP stub

Với request:
```text
GET /v1/items/a%2Fb?tag=x%20y&tag=x%2By&empty=
```

Test cần giữ:
- Exact request method và raw path/query.
- Content-Type/Accept và Host/authority, percent-encoding.
- Duplicate `tag` values, thứ tự nếu signature contract yêu cầu.
- Không normalize `%2F` thành `/` gây route khác.
- Signature header tính từ canonical request đúng algorithm và được stub verifier chấp nhận.

Một HTTP server framework có thể decode path trước khi đến controller; nếu cần **wire bytes nguyên bản**, chọn HTTP test server/recording layer lưu raw request line hoặc Netty pipeline trước decoding. Dùng request body/headers/logs đã sanitize.

## 17. Body entity và request method: không chỉ sửa HttpEntityEnclosingRequest

HttpClient 4.x có `HttpEntityEnclosingRequest` và các `HttpPost`/`HttpPut` classes gắn entity; 5.x `ClassicHttpRequest`/`HttpEntityContainer` hỗ trợ đặt entity cho các phương thức theo API rộng hơn. **Khả năng thư viện gửi entity trên GET/DELETE không có nghĩa upstream/gateway chấp nhận nó**.

### 17.1. JSON body trong HC5 Classic

```java
import org.apache.hc.client5.http.classic.methods.HttpPost;
import org.apache.hc.core5.http.ContentType;
import org.apache.hc.core5.http.io.entity.StringEntity;

HttpPost post = new HttpPost(
    "https://partner.example.invalid/v1/invoices");

post.setEntity(new StringEntity(
    "{\"amount\":1000,\"currency\":\"VND\"}",
    ContentType.APPLICATION_JSON));
```

String literal trong demo không chứa private account info. `StringEntity` thường có nội dung replayable, khác `InputStreamEntity` có thể **không** replayable. Phải giữ charset, Content-Type, content-length/transfer-encoding, request compression và idempotency contract khi migrate.

### 17.2. Multipart và file upload

Các builders có thể có namespaces `org.apache.hc.client5.http.entity.mime.MultipartEntityBuilder` và API thay đổi so với 4.x. Test:
- Multipart boundary/CRLF, `Content-Disposition`, field names, repeated file parts.
- Filename/UTF-8, per-part Content-Type và content length.
- Streaming behavior vs buffering heap.
- Replayability khi auth challenge/redirect/retry.
- Server parsing contract và kích thước upload lớn.
- Timeout/cancellation và InputStream/File handle cleanup.

Không so sánh multipart **boundary string ngẫu nhiên** byte-for-byte giữa requests nếu contract không yêu cầu; parse semantic multipart parts, đồng thời assert important raw header/body properties. Không đóng file stream trước khi Apache transport đọc xong body.

## 18. Response API: code, entity, message handler và connection release

HttpClient 4.x thường đọc:

```java
// 4.x:
try (CloseableHttpResponse response =
         oldClient.execute(new HttpGet(endpoint))) {
    int status = response.getStatusLine()
        .getStatusCode();

    String body = EntityUtils.toString(
        response.getEntity(), StandardCharsets.UTF_8);
}
```

HttpClient 5 Classic ưu tiên **execute với response handler** để framework đóng response/giải phóng connection theo contract:

```java
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.EntityUtils;

String text = newClient.execute(
    new HttpGet("https://partner.example.invalid/health"),
    response -> {
        int code = response.getCode();

        if (code != 200) {
            throw new IllegalStateException(
                "Upstream status " + code);
        }

        HttpEntity entity = response.getEntity();
        return entity == null
            ? ""
            : EntityUtils.toString(entity);
    });
```

Lưu ý `EntityUtils.toString` chỉ phù hợp **body nhỏ, bounded**. Với file/streaming JSON lớn, dùng handler xử lý streaming InputStream trong scope callback và đóng đúng; không materialize toàn bộ vào heap.

### 18.1. Vì sao response handler quan trọng với pool?

Một request đã nhận 200 headers nhưng application bỏ body không close có thể tiếp tục giữ connection/không tái sử dụng được. Sau migration, hiện tượng `lease timeout` xuất hiện trong tải lớn dù upstream trả nhanh. Test nhiều 4xx/5xx và cancellation/exception paths để chứng minh `leased` quay về baseline.

### 18.2. Không dùng StatusLine parsing làm hợp đồng

5.x có `getCode()` trực tiếp. `StatusLine(response)` hữu ích cho log compatibility, không nên parse reason phrase hoặc so string `"HTTP/1.1 200 OK"`; reason phrase có thể vắng/khác giữa protocols/gateways.

### 18.3. Exception khác HTTP status

`HttpResponseException`, `ClientProtocolException`, `ConnectTimeoutException`, `ConnectionRequestTimeoutException` hoặc TLS `SSLHandshakeException` ở các packages/version khác nhau. Trong Spring chúng thường được bọc vào `ResourceAccessException`/HTTP status exceptions. Test nhóm semantic/cause chain thay vì message cụ thể. **Không** ghi `http.response.status_code=503` nếu connection lease fail trước khi có response.

## 19. Retry policy: sự khác biệt mặc định rất đáng sợ

HttpClient 4.5.x có `DefaultHttpRequestRetryHandler`; constructor mặc định từng dùng **retry count 3** cho nhóm I/O được phép với các ràng buộc nhất định. HttpClient 5.6 có `DefaultHttpRequestRetryStrategy` với mặc định **max retry count 1**, default interval 1s và còn xét **HTTP status 429/503** theo policy. Chúng **không tương đương**.

### 19.1. Compare default, không chỉ method names

| Chủ đề | 4.x | 5.x |
|---|---|---|
| Interface | `HttpRequestRetryHandler` | `HttpRequestRetryStrategy` |
| Builder | `setRetryHandler` | `setRetryStrategy` |
| Default retries | 4.5 `DefaultHttpRequestRetryHandler` default retry count 3 | 5.6 `DefaultHttpRequestRetryStrategy` default max retries 1 |
| HTTP status retries | Cần xem 4.x execution strategy/nhánh riêng | Mặc định 5.x strategy có 429/503 status logic |
| Retry interval | Có thể do 4.x/custom handler khác xử lý | `TimeValue` interval, 429 Retry-After theo strategy |
| Automatic retries off | `disableAutomaticRetries()` | `disableAutomaticRetries()` |
| Custom callback | `retryRequest(IOException,int,HttpContext)` kiểu 4.x | Overloads for `HttpRequest` + IOException/`HttpResponse` + execCount |

Nguồn: [HC4 DefaultHttpRequestRetryHandler](https://hc.apache.org/httpcomponents-client-4.5.x/current/httpclient/apidocs/org/apache/http/impl/client/DefaultHttpRequestRetryHandler.html), [HC5 DefaultHttpRequestRetryStrategy](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/DefaultHttpRequestRetryStrategy.html).

**Hàm ý:** Chỉ thay dependency rồi giữ defaults có thể **giảm retries I/O nhưng thêm HTTP 429/503 attempts**. Vì vậy một migration không thể tuyên bố “mặc định giống nhau” dựa trên happy-path.

### 19.2. Cách kiểm soát đơn giản nhất khi đã có retry cấp ứng dụng

Nếu application sử dụng Resilience4j Retry hoặc retry policy ở orchestration layer, có thể **tắt automatic retry trong Apache** để tránh nested retry (sau khi xác minh hợp đồng):

```java
CloseableHttpClient apache = HttpClients.custom()
    .setConnectionManager(manager)
    .setDefaultRequestConfig(requestConfig)
    .disableAutomaticRetries()
    .build();
```

Như vậy client không tự resend theo Apache automatic strategy; **proxy/gateway/mesh** vẫn có thể retry, và application retry vẫn cần test. Không tắt retry rồi assume toàn hệ đã không resend.

### 19.3. Khi muốn explicit retry strategy

```java
import org.apache.hc.client5.http.impl.DefaultHttpRequestRetryStrategy;
import org.apache.hc.core5.util.TimeValue;

DefaultHttpRequestRetryStrategy retryStrategy =
    new DefaultHttpRequestRetryStrategy(
        1, TimeValue.ofSeconds(1));

CloseableHttpClient apache = HttpClients.custom()
    .setRetryStrategy(retryStrategy)
    .build();
```

Đây là **cấu hình minh họa** để khóa số retry, **không** phải lựa chọn an toàn cho mọi POST. `maxRetries=1` nghĩa một retry thêm, tức có thể có **hai executions** ở lớp client; request replayability/idempotency và status eligibility vẫn do strategy quyết định. Cần so default 429/503, Retry-After, exceptions và request methods bằng stub.

### 19.4. Nested attempts có thể nhân nhau

Nếu Apache cho **1 retry thêm** (tối đa 2 HTTP executions) và Resilience4j có `maxAttempts=3` (tổng 3 calls của facade), một operation trong điều kiện eligible có thể phát **tới 6 HTTP executions** chưa kể proxy/mesh retries. Không gộp `business_operation_total` với `http_attempt_total`. Đặt deadline/retry budget, jitter, concurrency/rate limiter theo actual wire sends.

## 20. Idempotency, replayable body và unknown outcomes

Một GET thuần đọc có thể retry trong một số điều kiện transient; một POST tạo giao dịch thì không. Body buffering/repeatability và semantics HTTP là **hai điều kiện độc lập**.

| Scenario | Body có thể phát lại? | Side effect đã chắc chắn chưa? | Quy tắc |
|---|---|---|---|
| Pool lease fail trước send | Có/không không quan trọng cho attempt này | Không có network send | Có thể thử khi capacity + deadline cho phép |
| DNS lookup fail | Body chưa gửi | Chưa có remote side effect ở attempt ấy | Fix config/transient DNS classifier |
| Connect fail trước HTTP write | Body chưa gửi | Thường chưa có HTTP side effect, nhưng kiểm evidence | Bounded retry nếu eligible |
| POST body đã gửi, read timeout | Có thể | **Không biết remote đã commit chưa** | Reconcile/idempotency |
| POST bằng one-shot InputStream | **Không** | Bất định | Không auto resend |
| 429 Retry-After sau POST | Có thể | Tuỳ contract | Chỉ retry nếu API hợp đồng cho phép |
| 503 sau server đã nhận POST | Có thể | **Unknown** | Không tự retry nếu thiếu idempotency |
| GET response headers OK, body truncated | Response incomplete | Không nhất thiết remote mutation | Bounded retry/read semantics |

### 20.1. Idempotency-Key không tự là sự bảo đảm

Header `Idempotency-Key` có ý nghĩa khi **server hỗ trợ** với phạm vi, retention và replay semantics đã công bố. Client phải giữ cùng key cho các retry của **cùng business operation**, không tạo key mới mỗi HTTP attempt. Backend phải không tạo duplicate effects; test bằng fake server lưu key và HTTP request count.

### 20.2. Apache automatic retry và application retry cần một owner

Lập bảng: retry ở Apache, Spring Retry, Resilience4j, Feign, gateway, service mesh. Chỉ nên có **một chủ quản logical retry budget**; các tầng khác có thể còn internal transport recovery cần được kiểm, nhưng không “mỗi tầng 3 lần cho an toàn”.

### 20.3. Compression/redirect/auth challenge cũng có thể tạo replay

Không chỉ retries theo 503. HTTP 307/308, proxy CONNECT auth challenge, 401 Basic/Digest negotiation và stale connection re-execution có thể yêu cầu phát lại entity. Test streaming one-shot body **không** bị tự động resend hoặc buffer ngầm vượt memory limits; giữ đúng `Content-Length`/chunked semantics.

## 21. Interceptors, execution chain và HTTP message processing

4.x có `HttpRequestInterceptor`/`HttpResponseInterceptor` và builder `addInterceptorFirst/Last`; 5.x phân biệt các **protocol-level request/response interceptors** và **execution chain interceptors** (thấy toàn execution, retries, redirects, compression tùy vị trí).

### 21.1. Vì sao thứ tự interceptor gây lộ thông tin?

Một logging interceptor chèn quá gần raw entity/headers có thể log `Authorization`, `Cookie`, `Set-Cookie`, bearer token, query signed URL hoặc raw request body. Khi migration, `addExecInterceptorFirst("name", handler)` có thể cho visibility ở layer khác với 4.x `addInterceptorLast(...)`, nhưng **không copy nguyên** nếu không hiểu lifecycle.

### 21.2. Mapping chính thức cho 5.x

Apache migration guide có recipe `addInterceptorLast(<logging>)` 4.x → `addExecInterceptorFirst("...",<logging>)` 5.x trong trường hợp cần quan sát payload trước compression. **Đây là guideline có điều kiện**; mọi interceptor phải kiểm:
- Có được gọi một lần logical operation hay một lần wire execution?
- Có thấy retries/redirects không?
- Có mutate `Host`/`Content-Length`/`Transfer-Encoding` ngoài contract không?
- Có đọc stream entity mà không reset cho transport không?
- Có bị gọi trên TLS/proxy route không?
- Có leak sensitive headers/body vào logs/traces không?
- Có giữ `HttpContext` per-request hay shared mutable state không?

### 21.3. Không đặt auth ở logging interceptor tùy tiện

Auth/signature interceptor nên có logic canonicalization rõ, chạy đúng vị trí so với URI encoding/compression, không chia sẻ mutable token giữa tenants, và xử lý retry/redirect per origin. Một signature tạo trước URI normalization có thể bị invalid trên wire. Test raw request target và server verifier, không chỉ compare debug logs của client.

## 22. Compression và Content-Length/Transfer-Encoding

Khi migrate, body/headers có thể khác:
- `Accept-Encoding`: gzip/br/deflate support tùy artifacts/transports/runtime.
- Automatic decompression: response body bytes application thấy khác compressed wire bytes.
- `Content-Encoding`/`Content-Length` headers có thể được library biến đổi sau decode.
- `Transfer-Encoding: chunked` vs fixed length khi streaming.
- HTTP entity `isRepeatable` và send/retry eligibility khác.
- Compression/interceptor order ảnh hưởng HMAC over body.
- Proxy/gateway có thể reject content encoding không hỗ trợ.

### 22.1. Quan sát cả wire và decoded payload

Test server ghi `Content-Encoding`/`Accept-Encoding`/raw bytes; client assert DTO decoded body. Một response gzip 200 có thể bị tự giải nén đúng ở 4.x nhưng không đúng 5.x do dependency hoặc `disableContentCompression()` config mới. Không log raw compressed payload hoặc bearer secrets trong sản xuất.

### 22.2. Tắt compression không phải universal fix

`HttpClients.custom().disableContentCompression()` có thể dùng cho contract đặc biệt hoặc cô lập test nhưng tăng băng thông/latency. Chỉ áp khi đã xác minh partner interface, wire signature/canonicalization và decompression failure. Không dùng nó để che khác biệt Content-Type/charset.

## 23. Redirect policy: sang origin khác có thể thay auth/cookies

Cả 4.x/5.x hỗ trợ redirect policies nhưng logic cho 301/302/303/307/308, method/body replay, header forwarding và protocol downgrade có thể khác theo version/custom strategy.

### 23.1. Chọn explicit policy

```java
RequestConfig noRedirect = RequestConfig.custom()
    .setRedirectsEnabled(false)
    .build();

CloseableHttpClient client = HttpClients.custom()
    .setDefaultRequestConfig(noRedirect)
    .disableRedirectHandling()
    .build();
```

Có thể dùng một hoặc cả hai tầng config theo API, nhưng nên **chọn một source of truth rõ ràng**; `disableRedirectHandling()` tắt redirect handling ở builder, còn `setRedirectsEnabled(false)` ở request config. Đừng cấu hình trái ngược trên contexts/request-specific overrides rồi kỳ vọng behavior hiển nhiên.

### 23.2. Những ca redirect bắt buộc

| Nguồn | Location | Expected |
|---|---|---|
| Approved partner | Relative same-origin | Follow chỉ nếu contract cho phép |
| Approved partner | Absolute host khác | Reject nếu outside allowlist |
| HTTPS | HTTP downgrade | Reject theo security policy |
| POST | 307/308 same-origin | Chỉ replay nếu body repeatable/idempotency |
| GET | Loop A↔B | Fail bounded redirects |
| Request có Authorization | Cross-origin | Không leak bearer |
| Cookie session | Same-origin vs cross-origin | Theo domain/path/Secure rules |
| Proxy auth | 407 | Không forward Proxy-Authorization tới origin |

### 23.3. API response 200 sau redirect chưa đủ

Một 200 HTML login page từ SSO có thể thay 200 JSON response của partner; tests phải kiểm final origin, Content-Type, expected DTO và service identity. Redirect history/attempt counts phải được quan sát nếu business cần route verification.

## 24. DNS và route: 5.x DnsResolver cho test cô lập

Apache HttpClient 5 vẫn hỗ trợ `DnsResolver` interface để thay name resolution theo manager/transport test. Điều này phù hợp để kiểm:
- Local custom hostname map sang loopback.
- Unknown host fail trước HTTP send.
- Multiple A/AAAA answers và address selection.
- DNS rebinding/nội bộ host protection ở egress policy.
- Wrong proxy resolution vs direct destination.
- Connection reuse sau DNS record change.

Nhưng **không dùng DNS resolver injection như cơ chế an ninh duy nhất**. Application cần host/scheme/port allowlist, connect-time IP/egress checks theo trust boundary, redirect validation và TLS hostname verification.

### 24.1. Test migration không được sửa global /etc/hosts

Dùng một local server/route test và dedicated resolver cho **một** Apache client; đừng đổi JVM global DNS cache/hosts file ảnh hưởng test song song. Nếu chạy HTTPS tới synthetic hostname, server phải có test cert SAN cho hostname ấy; không tắt TLS verification.

### 24.2. DNS cache và pooled socket độc lập

Sau migration, DNS record A→B không bảo đảm request tiếp theo đi B nếu 5.x pool giữ existing connection tới A. TTL/idle/lifetime và connection draining cần được test trên **new connection**; nếu migration thêm proxy/route planner, resolver tại client có thể khác proxy DNS.

## 25. Spring Framework 5.x/6.x: cùng tên factory nhưng constructor đổi major

Một nguồn migration lỗi phổ biến là thấy `HttpComponentsClientHttpRequestFactory` vẫn ở `org.springframework.http.client` nên tưởng có thể giữ HttpClient 4 instance. **Không thể** khi dùng Spring Framework 6.

| Spring/transport | Apache compatibility |
|---|---|
| Spring Framework 5.x `HttpComponentsClientHttpRequestFactory` | HttpClient 4.x (theo version 5.x API) |
| Spring Framework 6.x `HttpComponentsClientHttpRequestFactory` | Apache HttpComponents **5.1+** |
| Spring Framework 6.1+ RestClient | Spring HTTP facade; chọn request factory/transport tường minh |
| Spring Boot 3.x | Spring Framework 6.x; BOM quyết định các HC5 versions được quản lý |

Javadoc Spring 6.2 xác nhận constructor nhận `org.apache.hc.client5.http.classic.HttpClient`. Một `org.apache.http.impl.client.CloseableHttpClient` 4.x không phải subtype, dù đều có tên `HttpClient` và cùng là blocking.

### 25.1. RestTemplate trên Spring 6 dùng Apache 5

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

HttpComponentsClientHttpRequestFactory requestFactory =
    new HttpComponentsClientHttpRequestFactory(newClient);

RestTemplate restTemplate =
    new RestTemplate(requestFactory);
```

`newClient` là HC5 `CloseableHttpClient` từ mục 7, không phải 4.x. Những `HttpMessageConverters`, `ResponseErrorHandler`, interceptors và `UriTemplateHandler` thuộc Spring vẫn cần regression tests, **không tự được giữ chỉ vì transport 5 đã chạy**.

### 25.2. Spring 6.1+ RestClient cũng có thể dùng Apache 5

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

RestClient billing = RestClient.builder()
    .baseUrl("https://partner.example.invalid")
    .requestFactory(
        new HttpComponentsClientHttpRequestFactory(newClient))
    .build();

String status = billing.get()
    .uri("/health")
    .retrieve()
    .body(String.class);
```

`RestClient` là synchronous facade; kết nối vẫn là **Apache Classic blocking**, không trở thành Reactor Netty Async. `baseUrl` có thể bị bypass bởi absolute `uri(...)`; test fixed destination policy/redirect authorization.

### 25.3. Spring auto-selection có thể đổi backend

Khi thêm `httpclient5` vào classpath, Spring/Boot có thể chọn default request factory khác tùy version/conventions; ngoài ra `RestClientSsl`/Boot SSL bundles có thể replace request factory đã cấu hình. Nếu đang kiểm parity Apache 5, hãy **gắn requestFactory tường minh** và test actual `getHttpClient()`/bean wiring. Không chỉ thấy dependency trong Maven graph rồi kết luận outbound code đã dùng nó.

## 26. Spring factory timeouts và request body buffering trong migration

`HttpComponentsClientHttpRequestFactory` ở Spring 6.2 có:
- `setConnectionRequestTimeout(Duration)`: map sang underlying Apache `RequestConfig` lease timeout.
- `setReadTimeout(Duration)` (Spring 6.2): map sang `RequestConfig.responseTimeout`, không overall deadline.
- `setConnectTimeout(Duration)` đã deprecated từ **Spring 6.2.13**, favor configuring `ConnectionConfig` ở manager.
- `setBufferRequestBody(boolean)` deprecated từ **Spring 6.1**, và kể từ 6.1 requests **không còn được buffered nội bộ** theo phương thức cũ.
- `setHttpContextFactory(...)` có thể cung cấp context per request (ví dụ user-token/client cert session) khi cần.

### 26.1. Cẩn thận trùng nhiều nguồn timeout

```java
HttpComponentsClientHttpRequestFactory factory =
    new HttpComponentsClientHttpRequestFactory(newClient);

factory.setConnectionRequestTimeout(
    Duration.ofMillis(400));

factory.setReadTimeout(
    Duration.ofSeconds(5));
```

Đoạn trên dùng Spring **6.2** (trong 6.1 API có thể chưa có setReadTimeout tương đương). Nếu `newClient` đã có `RequestConfig` default với các giá trị khác, factory có thể **merge** config per request. Hãy chọn source of truth và test effective timeouts, không cho 400ms ở factory vô tình override giá trị 2s của client mà đội vận hành tưởng vẫn hiệu lực.

### 26.2. Streaming body từ Spring 6.1 khác các cài đặt cũ

Khi nâng Spring cùng Apache:
- Một 4.x RestTemplate request từng buffer body có thể phát lại khi auth challenge/retry.
- Với Spring 6.1+, factory không buffer theo `setBufferRequestBody(true)` cũ.
- Một `InputStreamResource`/streaming publisher có thể one-shot; request replay sau redirect/auth/retry có thể không khả thi.
- Large upload có thể tiết kiệm heap nhưng tăng nhu cầu backpressure và body lifecycle.
- Test multipart, POST JSON/file, response body read/close và retries trên actual factory.

**Đừng “sửa” bằng cách bật `setBufferRequestBody(true)` trong Spring 6.2**, Javadoc ghi rõ flag bị bỏ chức năng; muốn repeatable body cần source replayable rõ ràng hoặc application-level buffering **có giới hạn an toàn**.

## 27. Spring Boot SSL bundles và thay request factory

Trong Spring Boot 3.x hỗ trợ SSL bundles, có `RestClientSsl.fromBundle("partner")` để áp trust material cho client. Theo Boot 3.5 Javadoc, áp bundle có thể **thay request factory** và bỏ custom settings không được giữ bởi factory settings.

### 27.1. Migration failure mode

```java
RestClient.builder()
    .requestFactory(
        new HttpComponentsClientHttpRequestFactory(newClient))
    .apply(restClientSsl.fromBundle("partner"))
    .build();
```

**Cảnh báo:** thứ tự ở trên có thể khiến factory Apache custom bị **thay** bởi bundle-applied factory; pool/TLS/timeout/observability policy bạn tưởng còn có thể không còn. Không copy làm production code không kiểm. Nếu cần kết hợp Boot SSL bundle và Apache custom manager, dùng supported factory builder/customizer hoặc tạo `SSLContext` từ bundle rồi truyền vào Apache TLS strategy/factory theo đúng Boot version và API, test actual transport.

### 27.2. Cách ít bất ngờ hơn khi migration

- Tạo HC5 Classic manager có TLS trust material/hostname verification đã kiểm.
- Tạo HC5 `CloseableHttpClient` có pool, timeout, proxy, retry policy.
- Gắn vào Spring `HttpComponentsClientHttpRequestFactory` **một cách tường minh**.
- Đảm bảo bean lifecycle đóng đúng manager/client.
- Regression test factory backend, TLS wrong CA/SAN, pool lease, redirects, retries.
- Nếu dùng Boot SSL bundle, kiểm docs version về factory replacement và cấu hình qua supported API.

## 28. Classic sang Async/HTTP2 không phải một phần tự động của upgrade

Apache HttpClient 5 cung cấp hai I/O models:

| Hạng mục | 5.x Classic | 5.x Async |
|---|---|---|
| Client | `CloseableHttpClient` | `CloseableHttpAsyncClient` |
| Builder | `HttpClients.custom()` | `HttpAsyncClients.custom()` |
| Manager | `PoolingHttpClientConnectionManager` | `PoolingAsyncClientConnectionManager` |
| TLS | `ClientTlsStrategyBuilder.buildClassic()` | `buildAsync()` |
| API completion | Caller thread blocking | Futures/callbacks, event-driven I/O |
| Body | `HttpEntity`, `InputStream` | Simple buffered hoặc streaming producers/consumers |
| HTTP/2 | Không tự thành HTTP/2 | Hỗ trợ qua Async transport và negotiated protocol |
| Lifecycle | Close manager/client | Start Async client, then close/shutdown |

**Chuyển 4.x Classic → 5.x Classic trước** giúp cô lập các lỗi migration. Sau khi hành vi ổn định mới xem xét Async, HTTP/2 và streaming full-duplex; đây là thay đổi khác với yêu cầu về concurrency, backpressure, memory và cancellation. Thêm `httpcore5-h2` không tự làm RestClient Apache Classic chạy HTTP/2.

### 28.1. Không ép Async client vào Spring blocking factory

`HttpComponentsClientHttpRequestFactory` dùng `org.apache.hc.client5.http.classic.HttpClient`, không nhận `CloseableHttpAsyncClient`. Spring WebClient có `HttpComponentsClientHttpConnector` cho Apache Async theo version, khác lifecycle/buffering; nếu cần migrate tới WebClient, làm một bài/thay đổi kiến trúc riêng.

### 28.2. Async Simple không tự an toàn cho file lớn

Async Simple handlers có thể **materialize full message** trong memory. Với upload/download lớn, cần async streaming APIs, backpressure, buffer ownership, HTTP/2 flow control và cancellation tests. Một future không đồng nghĩa network I/O đã bị hủy khi timeout.

### 28.3. Async execution example có ràng buộc

```java
// Minh họa HC5 Async Simple, imports theo phiên bản đã khóa.
CloseableHttpAsyncClient async = HttpAsyncClients.createDefault();
async.start();

try {
    SimpleHttpRequest req = SimpleRequestBuilder
        .get("https://partner.example.invalid/health")
        .build();

    Future<SimpleHttpResponse> pending =
        async.execute(req, null);

    SimpleHttpResponse response =
        pending.get(5, TimeUnit.SECONDS);
    int code = response.getCode();
} finally {
    async.close();
}
```

Đây là snippet trình bày types, **không gọi `future.get()` trong WebFlux event loop**. Với timeout và cancel, phối hợp `Future.cancel(...)`/client lifecycle theo contract exact version, không khẳng định remote POST chưa xử lý. Body Simple chỉ phù hợp known bounded payloads.

## 29. Quản trị dependency 4/5 coexistence

Có thể gặp đồng thời:

```text
org.apache.httpcomponents:httpclient:4.5.x
org.apache.httpcomponents:httpcore:4.4.x
org.apache.httpcomponents.client5:httpclient5:5.x
org.apache.httpcomponents.core5:httpcore5:5.x
```

Coexistence hợp lệ do package khác, nhưng có thể tạo:
- Hai bộ pools/network threads/FD consumption.
- Một Spring gateway dùng HC5 nhưng third-party SDK vẫn dùng HC4.
- Hai cấu hình proxy/TLS/cookie/retry khác nhau cho cùng partner.
- Dashboard HC5 không phản ánh traffic HC4.
- Số HTTP attempts tăng khi hai layers đều retry.
- Security scanner vẫn báo vulnerability ở HC4 transitively included.

**Không xóa dependency HC4 trước khi tìm owner**: third-party SDK/Feign/integration client có thể vẫn cần HC4. Lập inventory dependency graph có source-of-truth; loại bỏ HC4 chỉ khi không còn runtime consumers.

### 29.1. Chặn Apache types lan ra domain boundary

```java
public interface PartnerGateway {
    InvoiceResult createInvoice(CreateInvoiceCommand command);
    InvoiceResult findInvoice(String externalId);
}
```

`InvoiceResult`/`CreateInvoiceCommand` là domain DTO do ứng dụng định nghĩa. Adapter có thể triển khai bằng HC4 hoặc HC5. Domain layer không nên expose `HttpGet`, `HttpResponse`, `EntityUtils`, giúp chạy cùng contract tests/rollback bằng dependency injection. Nếu dual implementation chỉ phục vụ migration, có sunset plan để tránh maintenance/security debt.

## 30. Matrix hành vi phải giữ và những khác biệt được phép

| Contract | Cần giữ | Có thể thay nếu được duyệt |
|---|---|---|
| Scheme/origin | HTTPS approved host, no wrong redirect | Port/route chỉ theo contract |
| URI path/query | Raw encoded bytes nếu ký HMAC | Header order nếu server không yêu cầu |
| HTTP method | Safe/idempotent semantics | Reason phrase không cần parity |
| Request body | Content-Type/charset/replay semantics | Multipart boundary random |
| Authentication | No credential leakage, same audience | Auth challenge timing nếu được duyệt |
| TLS | Chain/SAN/mTLS identity policy | Supported cipher suite mạnh |
| Pool | Per-route/total quotas, reuse lifecycle | LIFO/FIFO nếu SLO không tệ |
| Timeout | Lease/connect/response and overall budgets | Internal exception text |
| Retry | Eligibility, max sends, idempotency | Backoff details nếu policy versioned |
| Error handling | HTTP status vs no-response classification | Internal exception package |
| Metrics | Operation, attempt, connection scopes | Meter naming có migration bridge |
| Resource cleanup | All success/error/cancel paths close | Implementation-specific disposal |

**Parity không có nghĩa mọi wire byte đều identical:** header order, content compression, boundary và reason phrase có thể thay khi hợp đồng cho phép. Với signature/HMAC, *canonicalized request bytes* phải đúng thuật toán server, nên không nới test raw path/query chỉ vì 5.x encode khác.

## 31. Local HTTP test: assert raw path, headers và số executions

Một unit test mock method `execute` không kiểm URL encoding, HTTP headers hay retry. Dùng **local HTTP listener thật** như OkHttp MockWebServer 4.x hoặc WireMock. Ví dụ JUnit 5:

```java
@Test
void apache5PreservesRequiredRawRequestTarget() throws Exception {
    try (MockWebServer server = new MockWebServer()) {
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("{\"ok\":true}"));

        server.start();

        String url =
            server.url("/v1/items/a%2Fb").toString()
            + "?tag=x%20y&tag=x%2By&empty=";

        HttpGet req = new HttpGet(URI.create(url));

        int code = newClient.execute(
            req, response -> response.getCode());

        RecordedRequest wire =
            server.takeRequest(2, TimeUnit.SECONDS);

        assertNotNull(wire);
        assertEquals(200, code);
        assertEquals("GET", wire.getMethod());
        assertEquals(
            "/v1/items/a%2Fb?tag=x%20y&tag=x%2By&empty=",
            wire.getPath());
        assertEquals(1, server.getRequestCount());
    }
}
```

`newClient` là HC5 client **có quản lý lifecycle** từ test fixture. Imports JUnit/OkHttp MockWebServer/HC5 đúng version; đoạn này có thể được đặt vào JUnit class có setup. Test được thiết kế **để fail nếu raw request target đổi**, sau đó điều chỉnh canonical URI builder theo server contract. Đừng biến assert thành `contains("/v1/items")` nếu API dùng HMAC/raw URL signature.

### 31.1. Cross-version adapter test

```java
interface PartnerTransport extends AutoCloseable {
    ResponseSnapshot exchange(RequestVector request);
}

record RequestVector(
    String method,
    URI uri,
    Map<String, String> headers,
    byte[] body) {}

record ResponseSnapshot(
    int statusCode,
    Map<String, List<String>> headers,
    byte[] body) {}
```

Đây là **test abstractions do nhóm tự định nghĩa**, không phải Apache built-ins. Viết hai adapters `Apache4Transport`/`Apache5Transport`, chạy cùng vectors với stub: status/body, raw URI, content type, duplicate headers, redirects, retries, auth, TLS, pending lease. Một `200` response từ generic stub chưa đủ; phải assert **server nhận đúng một request và đúng bytes**.

## 32. Controlled pool lease timeout test bằng local server

Để test `ConnectionConfig.connectTimeout` khác `RequestConfig.connectionRequestTimeout`:
1. Dùng HC5 pool `maxConnTotal=1` và `maxConnPerRoute=1`.
2. Local HTTP stub nhận request #1 rồi **giữ response chưa xong**.
3. Gửi request #2 ở thread khác và đặt lease timeout ngắn (ví dụ 200ms).
4. Request #2 phải fail tại **lease phase** khi server mới nhận **một request**.
5. Release/cancel request #1; gửi request #3 để kiểm pool hồi phục.
6. Verify `manager.getTotalStats()` leased/pending trở baseline, cleanup ở `finally`.

### 32.1. Latch fixture ngăn timing flakiness

```java
CountDownLatch entered = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

MockWebServer server = new MockWebServer();
server.setDispatcher(new okhttp3.mockwebserver.Dispatcher() {
    @Override
    public MockResponse dispatch(RecordedRequest request)
            throws InterruptedException {
        entered.countDown();
        release.await(5, TimeUnit.SECONDS);
        return new MockResponse()
            .setResponseCode(200)
            .setBody("ok");
    }
});
server.start();

// Test executor A gửi #1 và giữ pool slot.
// entered.await(3, TimeUnit.SECONDS) xác nhận #1 đã tới.
// Test executor B gửi #2, kiểm lease timeout, not HTTP 503.
// assertEquals(1, server.getRequestCount()) trước release.
// finally: release.countDown(), cancel futures,
//         close HC5 client/manager, shutdown mock server.
```

Đây là **blueprint** (không phải method biên dịch độc lập); executor setup/finally còn cần viết. Không dùng `Thread.sleep` trên event loop hay random sleeps để “chờ queue đầy”. Nếu test báo connect timeout, fixture có thể không giữ lease đúng — **sửa setup trước khi nới assertion**.

### 32.2. Các test timeout khác nhau

| Case | Fixture | Kỳ vọng |
|---|---|---|
| Lease timeout | Route slot held | Fail **before** HTTP send |
| Connect timeout | TCP không lập được | No HTTP status, typed connect error |
| Slow TLS handshake | Test TLS server | TLS/handshake error, not HTTP 503 |
| Response wait | Server accepts then delays headers | Response timeout |
| Slow chunks | Headers early then body stalls | Read/response timeout theo HC5 |
| Deadline | Retries/backoff/lease | Operation bounded |
| Retry 503 | 503 then 200 | Exact HTTP request count |
| Redirect | 302 to second local server | Validate origin and auth scope |

## 33. Negative TLS/mTLS và proxy integration tests

Tạo test CA R1, server cert S1 có SAN đúng và truststore chỉ tin R1. Positive HTTPS phải pass. Negative cases:
- Server cert ký bởi R2 không được trust.
- Cert signed R1 nhưng SAN không khớp hostname.
- Expired CA-signed server leaf.
- Server yêu cầu mTLS nhưng client không có cert/private key.
- Client cert từ untrusted CA hoặc wrong EKU.
- Proxy CONNECT HTTP 407 hoặc gateway TLS interception theo policy.

**Tuyệt đối không** dùng `TrustAllStrategy`/`NoopHostnameVerifier` để test pass. Nếu change SSLContext manager làm test wrong CA/SAN pass, đó là **security regression**. Nếu đổi certificate khi pool giữ connection cũ, force new handshake để kiểm rotation.

### 33.1. Proxy và redirects có thể làm đổi actual destination

Đặt hai local HTTPS origins A (approved) và B (unapproved). A trả `302 Location: https://B/...`. Test phải chứng minh:
- Client không tự follow B nếu policy cấm.
- Không forward origin `Authorization`/cookies tới B.
- Không downgrade HTTPS→HTTP.
- Proxy `407` khác origin `401`.
- TLS SNI/SAN vẫn verified khi qua CONNECT.
- HTTP Host/authority đúng.
- Retry/redirect totals nằm trong deadline.

## 34. Retry parity tests cần nhìn số request trên wire

| Tình huống | Stub responses | Điều phải assert |
|---|---|---|
| GET 200 | 200 | 1 execution |
| GET 503→200 | 503,200 | 1 hoặc 2 tùy policy đã khóa |
| GET 429 | 429 Retry-After,200 | Wait/attempt count/deadline |
| POST 503 | 503,200 | No unsafe duplicate |
| POST read timeout | Body read, response stall | Unknown remote outcome |
| PUT idempotent | 503,200 | Replay theo contract |
| POST one-shot stream | 401/307/503 | Không resend body unsafe |
| DNS fail | No resolution | No request reached stub |
| TLS fail | Wrong SAN/CA | Pre-response failure |
| Pool lease fail | Route capacity exhausted | No second HTTP request |
| Redirect loop | 302 A↔B | Bounded hops, no secret leakage |

### 34.1. Tách retry ở hai tầng

Nếu Apache internal `maxRetries=1` cho tối đa **2 executions** và Resilience4j `maxAttempts=3` cho **3 invocations**, một operation có thể tới **6 executions** trong trường hợp cả hai policies eligible. Không gộp `business_operation_count` với `http_attempt_count`. Dùng shared retry budget, jitter, rate limiter theo HTTP attempts và idempotency key giữ nguyên trong một logical operation.

### 34.2. Đừng chỉ so response cuối

GET 503→200 có final status 200 nhưng server có thể đã nhận hai requests. Một test chỉ `assertEquals(200)` không phát hiện retry amplification, quota tiêu thụ hoặc duplicate writes. `MockWebServer.getRequestCount()` và RecordedRequests là bằng chứng quan trọng.

## 35. Spring integration regression: đang dùng HC5 hay factory khác?

Tạo `RestClient` với `new HttpComponentsClientHttpRequestFactory(newClient)` tường minh. Test:
- Actual request factory giữ HC5 instance và manager được monitor.
- TLS trust + hostname verification đúng.
- Connection request/read timeouts đang effective.
- Interceptors/status handlers/converters không đổi bất ngờ.
- `RestClientSsl.fromBundle(...)` nếu có không replace factory ngoài dự kiến.
- Body streaming sau Spring 6.1 tương thích one-shot/repeatability.
- Absolute `uri(...)` không bypass baseUrl và approved destination policy.
- Client/manager đóng đúng lúc application shutdown.

Đối với `RestTemplate` Spring 6, same factory dùng HC5; không nhầm `org.apache.http.impl.client.CloseableHttpClient` 4.x với `org.apache.hc.client5.http.impl.classic.CloseableHttpClient` 5.x.

## 36. Observability trước/sau: operation, attempt và connection

| Độ đo | Dùng để | Lưu ý |
|---|---|---|
| `integration.operation.total` | Business SLO denominator | One per logical operation |
| `integration.operation.duration` | End-to-end p95/p99 | Include lease, retries, decode |
| `integration.http.attempts` | Retry/redirect amplification | Counts executions, not just facade calls |
| `integration.http.retries.executed` | Actual retry sends | Not scheduled-only |
| `apache.pool.leased` | Active connections | From PoolStats per approved pool/route |
| `apache.pool.available` | Idle reusable | Snapshot gauge |
| `apache.pool.pending` | Lease backlog | Snapshot gauge |
| `apache.pool.max` | Pool capacity | Snapshot |
| `integration.http.errors` | DNS/TLS/connect/lease/HTTP class | Low-cardinality taxonomy |
| `integration.http.redirects` | Cross-origin/hops | Don't log signed Location |
| `integration.credential_leak.blocked` | Security policy | Audit count, not token |

Các tên `integration.*`/`apache.pool.*` là **đề xuất instrumentation của ứng dụng**, không phải metric names Apache tự cung cấp. Expose `PoolStats` bằng Micrometer gauges với pool/route enum cố định; không gắn raw URL, tenant ID, token hoặc arbitrary remote host vào label.

### 36.1. Business outcomes khác HTTP attempt outcomes

Nếu có 100 operations, 20 retries, 99 final successes, 1 failure:
- Business success rate: `99/100 = 99%`.
- HTTP attempts có thể là 120.
- Attempt error ratio không đồng nhất với operation failure rate.
- Tracing sampling không được dùng làm SLO exact denominator.

### 36.2. OpenTelemetry scopes sau migration

HTTP client spans của HC4/HC5 có thể khác nhau tùy instrumentation agents/version. Verify **client instrumentation tương thích namespace 5.x**, span parent-child và attempt/redirect visibility trong test exporter. `http.response.status_code` chỉ có khi nhận HTTP response; DNS/pool lease/TLS failures không được gán 503 giả. Log/span chứa approved URI template/partner alias; redaction query/body/credentials.

## 37. Kế hoạch migration theo pha: baseline, canary và retirement

Migration thành công khi client mới duy trì **hành vi đúng, an toàn, hiệu năng và khả năng rollback**, không phải chỉ khi build xanh.

```mermaid
flowchart TD
    A["Inventory HC4 dependencies & behavior"] --> B["Baseline tests on HC4"]
    B --> C["HC5 Classic adapter/configuration"]
    C --> D["Parity + negative security + load tests"]
    D --> E{"Pass acceptance criteria?"}
    E -->|No| F["Fix mapping; hold rollout"]
    F --> D
    E -->|Yes| G["Small, controlled canary"]
    G --> H{"SLO, auth, retries, pool healthy?"}
    H -->|No| I["Rollback canary, reconcile effects"]
    H -->|Yes| J["Gradual traffic expansion"]
    J --> K["Remove HC4 when all consumers migrated"]
```

### 37.1. Pha 0: inventory trước khi sửa dependency

Lập bảng cho từng partner adapter:
- Owner, use cases, traffic/QPS, HTTP method, side effects, partner quotas.
- Maven/Gradle HC4/HttpCore4 consumers (cả transitive SDKs), Spring request factory và actual runtime client.
- Base URL, URI signing/encoding, credentials, cookie/session, redirects, proxy, TLS/mTLS.
- Pool total/per-route, idle/TTL/stale validation, close/eviction lifecycle.
- Lease/connect/read/overall timeout và retry ở Apache/app/mesh.
- Content compression, JSON/multipart/file streaming và request repeatability.
- Error classification, response body consumption, HTTP metrics/trace instrumentation.
- Security risk nếu endpoint/auth behavior thay.

**Không** chỉ đọc một giá trị config trong YAML rồi kết luận nó đã được apply; dùng test/diagnostic của actual client/factory.

### 37.2. Pha 1: baseline 4.x bằng request tests có thể lặp lại

Đo wire requests, request counts, status/body, TLS/proxy, pool stress, timeout scenarios, cookies, signed URLs. Một lỗi security tồn tại trong 4.x (ví dụ trust-all hoặc unsafe POST retry) **không phải điều phải giữ**; ghi rõ security fix có chủ đích và tests mới cho behavior an toàn.

### 37.3. Pha 2–3: HC5 Classic và parity trước khi triển khai

- Lock phiên bản HC5/HttpCore theo BOM, không chọn module versions rời rạc.
- Chuyển imports theo client5/core5 đúng.
- Thiết lập manager, RequestConfig, ConnectionConfig và TLS theo nơi thực sự có hiệu lực.
- So 4.x/5.x qua same HTTP fixture/hợp đồng đã versioned.
- Test wrong TLS cert, wrong URI/redirect, 429/503 retry count, nonreplayable POST, pool lease, streaming cleanup.
- Kiểm JDK/GC/FD/CPU, Spring factory/observation và total deadline.
- Test exact protocol; không vô tình đổi sang Async/HTTP2 trong giai đoạn Classic parity.

### 37.4. Pha 4–5: canary

Canary tách traffic cohort có kiểm soát; so **business operation success/p95/p99**, error classes, HTTP sends, 401 signature failures, 429/503, pool pending/FD count/heap, HTTP retry amplification. **Không shadow/mirror side-effecting POST** sang cả client cũ và mới rồi tạo duplicate invoice. Shadow chỉ phù hợp read-only/idempotent operation được phê duyệt, vẫn cần bảo vệ PII/token/quotas.

### 37.5. Pha 6: retirement

Chỉ gỡ HC4 khi mọi adapter/SDK owners đã xong; verify runtime classpath và dependency graph. Loại config/interceptors/cookie stores cũ, giữ test suite hồi quy, cập nhật security patch ownership. Nếu vẫn còn transitive HC4 hợp lệ, ghi rõ owner và mitigation, không dùng Maven exclusion tùy tiện gây `ClassNotFoundException`.

## 38. Rollback không đồng nghĩa khôi phục side effects

Một rollback có thể là redeploy artifact HC4 đã test hoặc feature flag chọn `PartnerGateway` implementation — nhưng phải phân tích:

- Two clients/pools cùng tồn tại khi dual-run có thể tăng FD/threads/SSL sessions.
- Mỗi logical operation phải dùng một policy nhất quán; không đổi client giữa các attempts sau timeout mà không có idempotency.
- Cookie sessions/client certificates/proxy credentials không được share sai scope.
- Graceful draining của in-flight HTTP body/connection khi cutover.
- Reconciliation nếu payment/invoice được tạo hai lần; rollback code không tự đảo tác dụng.
- Rollback artifact cần còn bảo mật/được phép vận hành, không sử dụng vulnerable build vô thời hạn.

| Signal | Hành động |
|---|---|
| TLS validation bypass/credential leak | Dừng ngay affected traffic, security containment |
| Duplicate POST effects | Dừng writes, reconcile idempotency keys |
| HMAC signature failures | Stop signed endpoint rollout, fix canonical bytes |
| Wrong proxy/redirect origin | Block destination, rollback routing |
| Pool lease timeout tăng mạnh | Freeze canary, inspect effective caps/hold time |
| 503 retry amplification | Disable unsafe retry or rollback |
| Business SLO p99/error regression | Compare cohort + rollback threshold |
| Legitimate header order change | Document if contract unaffected; không tự blocker |
| HC4 transitive dependency | Remediation owner; không tự nghĩa canary thất bại |

**Lưu before/after evidence:** deployment IDs, exact HC4/HC5/HttpCore versions, traffic cohort, counts, p99, TLS identity, tracing, cleanup, action owner. Redact credentials và signed query strings.

## 39. Runbook lỗi thường gặp sau upgrade

| Triệu chứng | Giả thuyết chính | Bằng chứng cần |
|---|---|---|
| `NoSuchMethodError` ở `org.apache.hc.*` | HC5/HttpCore mismatch | Actual runtime dependency tree |
| `ClassNotFoundException org.apache.http.*` | Vẫn có HC4 consumer | Caller stack + transitive graph |
| Spring constructor type mismatch | Truyền HC4 vào Spring6 HC5 factory | Exact imported types |
| Pool acquire timeout | Route limit, held connection, request factory changed | PoolStats leased/pending, request count |
| Slow p99 with fast partner | Queue/retry/body cleanup | Timeline lease vs response |
| HTTP 401 with HMAC | Raw URI path/query/body encoding changed | Wire bytes + signature test |
| HTTP 401 Basic/Digest | Credential scope/challenge/auth scheme | 401 flow + headers redacted |
| Session lost | Strict cookie scope/path/domain | Set-Cookie/Cookie exchange |
| POST duplicated | Retry defaults or nested app policy | Server received attempts + key |
| TLS PKIX | Missing trust CA/incorrect SSLContext | CA chain/truststore |
| TLS wrong hostname | SNI/SAN/URL/redirect | HTTPS certificate fixture |
| mTLS server rejects | Client keypair/cert alias missing | CertificateRequest/client cert |
| Proxy 407 | Proxy credentials/route planner | CONNECT and proxy logs |
| HTTP 404/421 | Wrong Host, URI path, virtual host, redirect | Gateway route + raw request |
| Upload stuck | One-shot body/length/framing | Streaming fixture + resource state |
| HTTP 200 gzip gibberish | Content decompression behavior | Raw vs decoded bytes |
| Idle connection closed | TTL/stale validation/keepalive changed | Timed reuse test |
| FD/heap rises | Leaked responses or clients per request | Pool/threads/OS FD trends |
| Missing traces | Instrumentation still targets HC4 | HC5 span hooks/agent version |

### 39.1. Local transport failure không phải HTTP 503

DNS, TCP connect, TLS handshake và pool lease có thể fail **trước HTTP response**. Ghi `error_type` dạng bounded enum và `status=none`; chỉ ghi HTTP status 503 khi origin/proxy có response 503. Spring `ResourceAccessException` cần xem typed cause, không gọi mọi I/O error “partner down”.

### 39.2. Nhiều root causes có thể nối tiếp

Ví dụ HC5 retry HTTP 503 tăng sends; pool max per-route giữ 20 khiến lease pending, rồi timeout thứ cấp. Tăng pool che triệu chứng nhưng gửi thêm tải vào upstream 503. Phân tích timeline **attempts → pool pending → upstream statuses → business latency** để chữa đúng chuỗi.

## 40. Decision tree cho on-call

```mermaid
flowchart TD
  A["HC5 canary errors/p99 differ"] --> B["Verify Spring actual HC5 backend + versions"]
  B --> C{"HTTP response received?"}
  C -->|No| D{"DNS/connect/TLS/lease failure?"}
  C -->|Yes| E{"HTTP contract matches?"}
  D -->|TLS| F["Truststore/SAN/SNI/mTLS/proxy"]
  D -->|Lease| G["Per-route pool + body cleanup"]
  D -->|Connect| H["DNS/proxy/TCP/phase timeout"]
  E -->|401| I["URI HMAC, credentials/cookies"]
  E -->|3xx| J["Redirect/secret scope"]
  E -->|429 or 503| K["Default retry amplification"]
  E -->|200 but bad DTO| L["Body decoding/charset/endpoint"]
  F --> M["Reproduce with local fixture"]
  G --> M
  H --> M
  I --> M
  J --> M
  K --> M
  L --> M
  M --> N{"Parity/security/SLO PASS?"}
  N -->|No| O["Rollback and reconcile"]
  N -->|Yes| P["Increase canary gradually"]
```

**Thứ tự hành động:** cô lập writes rủi ro → xác minh backend/version → phân loại phase/response → xem effective config và PoolStats → local reproduction → sửa một biến → test positive/negative → canary/rollback → ghi postmortem. Không dùng production payment API để ép 503 hoặc pool starvation.

## 41. Ma trận kiểm thử regression trước khi bật HC5

Các ca cần chạy trên actual **Apache HC5 Classic transport**, không mock `CloseableHttpClient.execute()`.

| ID | Mục kiểm | Pass criteria |
|---|---|---|
| DEP-01 | HC4 + HC5 coexistence test | Không class linking conflict |
| DEP-02 | HC4 transitive consumers | Owner và phase retirement rõ |
| DEP-03 | HC5/HttpCore version conflict | CI fail version mismatch |
| API-01 | 4.x status line → 5.x code | Business status mapping như contract |
| API-02 | Query encode `%2F`, `%20`, `+` | Raw request target/signature đúng |
| API-03 | Unicode NFC/NFD | Canonicalization rõ và consistent |
| API-04 | Duplicate query fields/order | Preserved when required |
| API-05 | HTTP headers multivalue | Correct set/order semantics |
| API-06 | JSON charset/Content-Type | Decoded/parses correctly |
| API-07 | GZIP response | Correct decoded body and headers |
| API-08 | Chunked request body | Server accepts and reads |
| API-09 | Multipart multiple files | Correct part metadata |
| API-10 | One-shot stream POST | No unsafe replay on auth/redirect |
| API-11 | 100MB streaming upload | Bounded heap, cleanup |
| API-12 | 1000 error response bodies | Pool leased returns baseline |
| API-13 | HTTP 200 with bad DTO | Business operation failure |
| POOL-01 | Max per route=1, 2 callers | Second waits/lease timeout |
| POOL-02 | Max total across routes | Total cap respected (STRICT) |
| POOL-03 | LAX policy under burst | Explicitly observed relaxed caps |
| POOL-04 | LIFO/FIFO policy | Behavior and reuse measured |
| POOL-05 | Idle stale connection | Reconnect/validation without duplicate POST |
| POOL-06 | 0 TTL in migrated config | No unexpected no-reuse |
| POOL-07 | Connection lifetime/idle | Correct turnover under load |
| POOL-08 | Pool shared across clients | No premature close |
| POOL-09 | Many RestClient instances | No unbounded pools/FDs |
| TIME-01 | Lease pending timeout | No HTTP send for timed-out attempt |
| TIME-02 | TCP connect timeout | Distinct from lease |
| TIME-03 | TLS handshake slow | Bounded and classified |
| TIME-04 | Response headers slow | Response timeout |
| TIME-05 | Slow response body chunks | Read semantics according to backend |
| TIME-06 | Total retries/backoff/deadline | Operation bounded |
| RETRY-01 | GET 503 then 200 | Exactly expected sends and interval |
| RETRY-02 | GET 429 Retry-After | Within overall deadline |
| RETRY-03 | POST read timeout | No unsafe duplicate |
| RETRY-04 | PUT repeatable/idempotent | Retry only per contract |
| RETRY-05 | Resilience4j plus Apache | No nested storm |
| RETRY-06 | Caller cancel during backoff | No next request |
| TLS-01 | Trusted CA + matching SAN | HTTPS pass |
| TLS-02 | Untrusted CA | Pre-response failure |
| TLS-03 | Wrong SAN | Endpoint verification fail |
| TLS-04 | mTLS valid client key | Handshake pass |
| TLS-05 | mTLS client key absent | Server rejects |
| TLS-06 | Certificate rotation | Fresh TLS handshake |
| AUTH-01 | Basic challenge | Correct credential scope |
| AUTH-02 | Proxy 407 | No origin credential leak |
| AUTH-03 | Cookie session | Correct cookie policy |
| AUTH-04 | Tenant A/B sessions | No cross-tenant CookieStore leak |
| AUTH-05 | Redirect cross-origin | No bearer/cookie forwarding |
| AUTH-06 | 307 POST replay | Only if safe/repeatable |
| SPR-01 | Spring 6 factory HC5 | Instance identity confirmed |
| SPR-02 | RestClient/RestTemplate status/error mapping | Contract parity |
| SPR-03 | Spring 6.1 body streaming | Repeatability expected |
| SPR-04 | Boot SSL bundle apply | Custom factory not silently lost |
| OBS-01 | Logical operation vs HTTP attempts | Correct denominators |
| OBS-02 | PoolStats gauges | Correct route and lifecycle |
| OBS-03 | OTel HC5 instrumentation | Spans visible and redact secrets |
| OPS-01 | Canary p95/p99 and QPS | Within approved SLO |
| OPS-02 | Rollback artifact | Successful reversion without duplicate effects |
| OPS-03 | Dependency scanner | Managed HC5/security patches |

### 41.1. Tách deterministic tests và load tests

Deterministic:
- Latch giữ pool slot và server request count.
- Stub trả sequence `503→200`, `429 Retry-After`.
- TLS wrong SAN/CA với fixtures.
- Signed URL raw path/query.
- Redirect A→B và credentials capture.
- Request body one-shot/replay.

Load/performance:
- Burst QPS, p95/p99, pool leased/pending.
- Multiple routes and STRICT/LAX.
- Idle stale connections, time-to-live and token refresh concurrency.
- Streaming large bodies, memory/FD over time.
- Long-running canary to detect resource leaks.

Không dùng `Thread.sleep` tùy tiện thay controlled latches trong deterministic tests; dùng timeouts có trần và cleanup trong `finally`. Load tests cần môi trường cô lập, không phát hàng nghìn requests tới payment production.

### 41.2. Negative security tests là release gate

- Wrong CA/hostname phải fail; không trust-all.
- Redirect sang unapproved origin phải block hoặc không forward secrets.
- OAuth token audience/scope không trộn giữa partners.
- Certificate mTLS alias/key phải đúng.
- URL caller không thể bypass baseUrl để SSRF.
- Auth challenge/HTTP 401 khác TLS handshake error.
- Raw signed query không bị normalize sai.

## 42. Những hiểu lầm và anti-pattern thường gặp

1. **“4.x → 5.x chỉ là đổi package.”** Connection/TLS/timeout/retry/encoding thay đổi.
2. **“Spring 6 HttpComponents factory vẫn nhận HC4.”** Spring 6 yêu cầu HC5.
3. **“HC4 và HC5 không thể cùng classpath.”** Có thể, nhưng types không interchange.
4. **“httpclient5 dependency tự làm runtime adapter dùng HC5.”** Spring factory phải được xác nhận.
5. **“Add httpcore5-h2 là RestClient chuyển HTTP/2.”** Classic vẫn Classic.
6. **“Chuyển Classic sang Async là migration miễn phí.”** Threading/body/lifecycle khác.
7. **“Async Simple luôn stream file mà không buffer.”** Có thể materialize body.
8. **“Một tên class HttpGet ở hai versions là cùng type.”** Packages khác.
9. **“Mọi org.apache.http chuyển thành org.apache.hc.client5.”** Core5 types nằm core5 package.
10. **“HttpResponse.getStatusLine().getStatusCode() dùng nguyên ở 5.”** Dùng getCode().
11. **“Status reason phrase là business contract cứng.”** Không tin vào phrase.
12. **“4.x RequestConfig.connectTimeout ở 5.x vẫn là nơi tốt nhất.”** 5.x mới dùng ConnectionConfig.
13. **“Lease timeout và TCP connect timeout là một.”** Khác phase.
14. **“Response timeout là deadline toàn operation.”** Retries/queue/body có thể kéo dài.
15. **“Timeout 0 luôn là vô hạn trong mọi API.”** Semantics khác theo parameter; 5.x TTL 0 đặc biệt.
16. **“TTL 0 trong 5.x chắc chắn giữ connection mãi.”** Có thể nghĩa không reuse.
17. **“Connection maxTotal=100 nghĩa một partner có 100 slots.”** Per-route cap có thể 20.
18. **“Pool LAX vẫn hard-cap total.”** Có thể relax giới hạn.
19. **“Pool STRICT là strict cookie policy.”** Hai policies khác nhau.
20. **“FIFO/LIFO chỉ thay hiệu năng, không ảnh hưởng reuse/idle expiry.”** Có thể thay đáng kể.
21. **“Active leased=max chứng minh pool quá nhỏ.”** Body leak/partner latency cũng gây.
22. **“Connection age TTL kết thúc đúng millisecond không cần maintenance.”** Eviction lifecycle có chi tiết riêng.
23. **“4.x và 5.x cùng stale validation default.”** Cần kiểm config và actual behavior.
24. **“Một request headers đã về là connection đã được giải phóng.”** Body chưa consume có thể giữ.
25. **“Không cần close HttpEntity/response khi exception.”** Cần lifecycle ownership.
26. **“EntityUtils.toString phù hợp file 5GB.”** Không, buffer toàn body.
27. **“Spring 6.2 setBufferRequestBody(true) vẫn bật buffering cũ.”** Từ 6.1 không còn.
28. **“InputStreamEntity luôn replayable.”** Có thể one-shot.
29. **“Nếu POST có JSON StringEntity thì luôn retry an toàn.”** Replayable != idempotent.
30. **“HTTP 503 sau POST nghĩa chắc chắn không commit.”** Outcome có thể unknown.
31. **“Apache 4.5 và 5.6 default retries giống nhau.”** 4 default I/O 3, 5 default khác và có 429/503.
32. **“maxRetries=1 nghĩa chỉ một execution tổng.”** Có thể 1 retry thêm.
33. **“Retry on status không cần đếm attempts.”** Dễ khuếch đại quota.
34. **“Resilience4j và Apache retries độc lập không ảnh hưởng nhau.”** Multiplicative attempts.
35. **“Authorization được phép forward theo mọi redirect.”** Rủi ro credential leak.
36. **“Proxy-Authorization và origin Authorization cùng phạm vi.”** Khác trust boundary.
37. **“HTTPS qua CONNECT không cần verify server hostname.”** TLS vẫn bắt buộc SAN.
38. **“TLS test pass nếu trust-all.”** Đã mất security assurance.
39. **“NoopHostnameVerifier chỉ tiện cho test.”** Negative TLS tests sẽ bỏ lọt.
40. **“Chỉ thay keystore path là mTLS tự hoạt động.”** Need KeyManagers/key alias/server request.
41. **“Client truststore phải chứa server private key.”** Chỉ public trust material.
42. **“Có TLS mTLS pass thì app auth 403 không thể xảy ra.”** Authorization vẫn độc lập.
43. **“URI normalization không ảnh hưởng chữ ký.”** Một byte khác có thể invalid HMAC.
44. **“Dấu + và %20 luôn tương đương trong raw URL.”** Không theo mọi canonicalizer.
45. **“%2F và / trong path segment luôn giống nhau.”** Có thể đổi route.
46. **“Duplicate query params không quan trọng.”** Có thể thuộc signature contract.
47. **“Multipart boundary cần cố định để parity.”** Thường chỉ cần đúng semantics.
48. **“Content compression không ảnh hưởng body/HMAC.”** Wire vs decoded bytes khác.
49. **“Strict cookie policy luôn giữ mọi cookie legacy.”** Có thể reject nonstandard values.
50. **“Shared CookieStore trong multitenant app vô hại.”** Session leakage.
51. **“Không thấy Apache metrics nghĩa không có Apache pool.”** Instrumentation có thể thiếu.
52. **“PoolStats.getPending là response HTTP status.”** Là gauge queue.
53. **“Một HTTP 200 trong canary chứng minh migration xong.”** Cần fault/negative/load cases.
54. **“Client default proxy chắc chắn đọc HTTPS_PROXY env.”** Khác runtime/library.
55. **“Spring RestClientSsl chỉ thêm TLS mà không thể replace request factory.”** Có caveat.
56. **“JDK/Apache/Netty response timeout cùng semantics.”** Khác transport.
57. **“Error ResourceAccessException luôn DNS.”** Có thể lease/TLS/connect/read.
58. **“UnknownHost nên giả HTTP 503 do partner.”** DNS không có response.
59. **“HC5 Async lease timeout giống Classic trên mọi HttpCore versions.”** Có caveat.
60. **“Copy HC5 5.6 TLS builder imports vào 5.1 chắc chắn compile.”** Version matters.
61. **“Auto retry default an toàn cho POST body.”** Side-effect unknown.
62. **“Java async Future.get timeout đảm bảo remote POST không chạy.”** Không.
63. **“4.x package còn trong dependencies luôn là lỗi.”** Có thể SDK consumer chưa migrate; cần owner.
64. **“Xóa HC4 transitives không cần runtime test.”** Có thể ClassNotFoundException.
65. **“Các tests dùng mock HttpClient.execute đủ chứng minh wire URI encoding.”** Không.
66. **“Comparing only DTO body đủ xác định redirect/attempt counts.”** Không.
67. **“Pool upgrade nên đồng thời tăng total/per-route/retry vô hạn.”** Làm mất causal clarity.
68. **“Canary mirror POST vào hai stacks vô hại.”** Có thể duplicate.
69. **“Rollback binary đồng nghĩa payment duplicate đã rollback.”** Cần reconciliation.
70. **“Sau migration có thể bỏ toàn bộ HC4 test vectors.”** Nên giữ parity regression/golden contracts.

## 43. Checklist xác nhận cấu hình trước production

### 43.1. Dependencies & client selection

- [ ] Có inventory direct/transitive 4.x consumers.
- [ ] Spring Framework 6 factory dùng HC5 5.1+ compatible.
- [ ] Chọn HC5 Classic trước Async nếu đang dùng blocking.
- [ ] Lock versions HC5 và HttpCore qua BOM/constraints.
- [ ] Không có `NoSuchMethodError`/class linkage ở runtime test.
- [ ] `RestClient`/`RestTemplate` actual backend được assert.
- [ ] Không lẫn HC4/HC5 types trong Spring config/DI.
- [ ] Không tạo new HttpClient/manager mỗi request.
- [ ] Có owner đóng client/manager, đặc biệt shared pool.
- [ ] Có sunset plan cho HC4 còn transitive.

### 43.2. Connection, timeout và resilience

- [ ] Max total/per-route phù hợp upstream quotas và burst.
- [ ] `PoolConcurrencyPolicy` STRICT/LAX được chọn có chủ đích.
- [ ] `PoolReusePolicy` FIFO/LIFO được đo.
- [ ] Connection TTL positive và idle timeout/stale validation/eviction rõ.
- [ ] Lease timeout nằm ở RequestConfig, connect timeout ở ConnectionConfig.
- [ ] Response/socket timeouts được test với slow body/header.
- [ ] Overall operation deadline bao retries/backoff/lease.
- [ ] Automatic Apache retry policy explicit (thường disable khi app có retry owner).
- [ ] 429/503 Retry-After và max request count được kiểm.
- [ ] POST/multipart/InputStream one-shot không retry mù.
- [ ] Idempotency key/reconciliation cho unknown outcome.
- [ ] Response entity close/release cả 4xx/5xx/cancel.
- [ ] PoolStats leased/available/pending/max có gauges bounded.

### 43.3. TLS, credentials, URI và proxy

- [ ] TLS server cert chain và SAN phải được verify.
- [ ] Wrong CA/wrong SAN negative tests FAIL như expected.
- [ ] Migrate mTLS KeyManager/truststores/aliases đúng.
- [ ] Không TrustAllStrategy/NoopHostnameVerifier.
- [ ] Proxy route planner, CONNECT 407 và nonProxy hosts được test.
- [ ] Không leak Proxy-Authorization/Authorization vào sai origin.
- [ ] Redirect allowlist và downgrade policy được enforce.
- [ ] URI `%2F`, `+`, `%20`, Unicode, duplicate params đúng.
- [ ] Signed URL/HMAC canonical request bytes được so với fixture.
- [ ] Cookie policy strict/relaxed được chọn theo hợp đồng.
- [ ] CookieStore/auth context không leak session giữa tenants.
- [ ] Request/response compression và body framing được test.
- [ ] Spring 6.1+ streaming body và replayability được test.

### 43.4. Verification, rollout, cleanup

- [ ] Có local MockWebServer/WireMock/HTTPS/proxy contract tests.
- [ ] Test pool saturation lease timeout và full cleanup.
- [ ] Test no automatic retry duplication, kể cả nested policies.
- [ ] Test no cross-origin redirect credential leakage.
- [ ] Test 1000 response error paths và memory/FD stability.
- [ ] Test actual tracing/metrics HC5 instrumentation.
- [ ] Operation SLO vs HTTP attempts có dashboards tách biệt.
- [ ] Canary traffic cohort đủ representative, ramp-up có guardrails.
- [ ] Rollback artifact, owner, triggers và pending reconciliation rõ.
- [ ] Không shadow side-effecting POST cả hai implementations.
- [ ] Document version changes, deprecations, selected HTTP protocol.
- [ ] Lộ trình retirement HC4, vulnerability management và owner có deadline.

## 44. Câu hỏi và bài tập tự đánh giá

1. Vì sao chuyển Apache HttpClient 4.x sang 5.x không chỉ là thay imports?
2. Apache khuyến nghị chuyển Classic trước Async vì lý do gì?
3. Maven coordinates `httpclient` 4.5 và `httpclient5` 5.x khác ra sao?
4. Phân biệt Java packages `org.apache.http`, `org.apache.hc.client5` và `org.apache.hc.core5`.
5. Vì sao Spring 6 `HttpComponentsClientHttpRequestFactory` không thể nhận HC4 HttpClient?
6. Hai versions có thể cùng classpath không? Những rủi ro vận hành nào còn?
7. SDK/Feign nào có thể giữ HC4 transitively và phải kiểm owner ra sao?
8. Làm cách nào quản lý version của HttpClient và HttpCore qua BOM?
9. `NoSuchMethodError` ở `org.apache.hc.*` gợi ý kiểm gì?
10. Thay `getStatusLine().getStatusCode()` bằng API nào?
11. `new StatusLine(response)` có vai trò gì?
12. `HttpRequestBase` 4.x chuyển thành class nào?
13. `HttpEntityEnclosingRequest` khác `HttpEntityContainer` thế nào?
14. Vì sao thư viện cho phép GET body không có nghĩa gateway hỗ trợ?
15. Có nên search-replace toàn bộ namespace 4.x bằng `client5` không?
16. `Timeout` và `TimeValue` giúp tránh lỗi đơn vị gì?
17. `ConnectionConfig`/`SocketConfig` và `RequestConfig` khác scope nào?
18. Tại sao `RequestConfig.setConnectTimeout` ở HC5 mới bị deprecated?
19. Connection lease wait khác TCP connect timeout thế nào?
20. Response timeout có bảo đảm deadline cho ba retries không?
21. Làm sao test request B lease timeout trước HTTP send?
22. Khi pool lease fail, có HTTP 503 từ partner không?
23. `maxConnTotal` và `maxConnPerRoute` khác nhau thế nào?
24. Pool `STRICT` và `LAX` khác thế nào về giới hạn hard cap?
25. LIFO và FIFO ảnh hưởng connection reuse thế nào?
26. Tại sao TTL=0 nguy hiểm khi copy từ version trước?
27. TTL khác idle timeout và validate-after-inactivity thế nào?
28. Periodic eviction có cần lifecycle owner không?
29. Có thể giả định Async lease timeout giống Classic trên mọi version không?
30. Response headers đến nhưng body chưa đọc xong, connection có idle chưa?
31. Vì sao handler-based `execute` an toàn hơn giữ raw response không close?
32. `EntityUtils.toString` có phù hợp response file nhiều GB không?
33. Khi nào `InputStreamEntity` là one-shot?
34. Khác biệt retry defaults 4.5/5.6 quan trọng ra sao?
35. `setRetryHandler` 4.x chuyển sang API nào 5.x?
36. `maxRetries=1` có thể tạo tối đa bao nhiêu executions?
37. Mặc định 5.x strategy có thể retry HTTP status nào?
38. Tại sao Resilience4j và Apache retries có thể nhân số attempts?
39. POST read timeout sau body sent có kết quả remote chắc chắn không?
40. Idempotency-Key phải được giữ như thế nào qua các attempts?
41. TLS server truststore và mTLS client keystore khác role gì?
42. Khi nào dùng `buildClassic()` và khi nào `buildAsync()`?
43. Tại sao TrustAllStrategy/NoopHostnameVerifier không được dùng?
44. CA trusted nhưng SAN sai có cần fail không?
45. Proxy CONNECT có bỏ nhu cầu TLS hostname verification không?
46. Proxy-Authorization và Authorization khác trust boundary nào?
47. Có nên giả định Apache đọc HTTPS_PROXY env giống curl không?
48. `AuthScope` nên hạn chế host/port/realm ra sao?
49. Shared CookieStore trong multitenant app có rủi ro gì?
50. Cookie strict policy có thể tác động API legacy thế nào?
51. Thay raw `%2F` bằng slash có thể làm HMAC fail không?
52. Dấu plus literal và space được percent-encode ra sao?
53. Duplicate query params và thứ tự có thể ảnh hưởng chữ ký thế nào?
54. `URIBuilder.optimize` có phải bản sao byte-for-byte của URI normalization 4.x không?
55. Compression có thể đổi wire bytes so với decoded body như thế nào?
56. Spring 6.1+ thay request buffering theo cách nào?
57. Vì sao RestClient vẫn blocking khi dùng HC5 Classic?
58. Boot SSL bundle apply có thể replace custom request factory khi nào?
59. Add HTTP/2 module có biến Classic thành Async HTTP2 không?
60. Simple Async body handler có nguy cơ memory nào?
61. Mock `execute` có chứng minh raw URL wire encoding không?
62. Test final 200 có phát hiện retry 503 trước đó không?
63. 429 Retry-After vượt total deadline nên xử lý thế nào?
64. Tại sao không shadow side-effecting POST vào cả HC4 và HC5?
65. Binary rollback có tự hoàn tác duplicate invoice không?
66. PoolStats `getPending` là gauge của cái gì?
67. TLS rotation test trên pooled connection cũ có thể false positive ra sao?
68. Nếu SSL configuration đổi, cần test actual Spring bean/factory thế nào?
69. Vì sao tracing sampled spans không là exact business SLO denominator?
70. Nêu năm tín hiệu cho biết migration đủ an toàn để cutover.

### 44.1. Thực hành A — chuyển timeout và pool

**Baseline HC4:**

```java
PoolingHttpClientConnectionManager cm =
    new PoolingHttpClientConnectionManager();
cm.setMaxTotal(80);
cm.setDefaultMaxPerRoute(10);

RequestConfig cfg = RequestConfig.custom()
    .setConnectionRequestTimeout(300)
    .setConnectTimeout(1500)
    .setSocketTimeout(4000)
    .build();
```

**Yêu cầu:** viết lại bằng HC5 Classic với `setMaxConnTotal`, `setMaxConnPerRoute`, `ConnectionConfig`/`RequestConfig`, `Timeout`, `TimeValue`; đặt STRICT, TTL=3 phút, idle=30s. Dùng local HTTP stub tạo ba tests lease/connect/response timeout, không thay cả ba bằng một read timeout. Tính tác động nếu partner chỉ cho tối đa 10 concurrent requests.

### 44.2. Thực hành B — HMAC và raw URI

```text
Baseline: GET /v1/items/a%2Fb?name=x%20y&name=x%2By
Migrated: GET /v1/items/a/b?name=x+y&name=x%2By
```

Viết JUnit MockWebServer test lưu raw path/query rồi so với canonical string được phép ký. Thêm vectors literal `%252F`, `%2F`, `+`, dấu cách, Unicode và duplicate parameters. **Không** nới signature verification chỉ để migration trả 200.

### 44.3. Thực hành C — default retry và duplicate POST

Thiết kế local stub gửi 503 sau khi ghi fake invoice. HC5 retry count 1 nghĩa có thể hai executions; Resilience4j `maxAttempts=3` có thể tạo ba outer invocations. Hãy tính **tối đa 6 HTTP executions nếu cả hai policies eligible**, chứng minh request counts, giữ một idempotency-key xuyên retries, không tạo hai invoices. Thêm test POST read timeout sau body received nhưng response chưa về.

### 44.4. Thực hành D — TLS và mTLS

Tạo test CA, HTTPS server cert có SAN `localhost` và client HC5 dùng `ClientTlsStrategyBuilder.buildClassic()`. Kiểm positive 200, wrong CA, wrong SAN, expired server leaf, server NEED-client-cert nhưng client thiếu keypair, mTLS valid nhưng business HTTP 403. Không dùng `TrustAllStrategy`/`NoopHostnameVerifier`; force new handshake khi rotation.

### 44.5. Thực hành E — Spring 6 actual request factory

Một app Spring 5 dùng HC4 custom manager với RestTemplate. Chuyển sang Spring 6 và HC5, gắn `HttpComponentsClientHttpRequestFactory(newClient)` tường minh cho RestTemplate và RestClient. Kiểm `setReadTimeout` Spring 6.2, body streaming Spring 6.1+, Boot SSL bundle apply order và lifecycle manager. Khi test wrong CA/saturated pool, phải thấy lỗi/metrics từ **HC5 actual manager**, không từ một unused bean.

### 44.6. Thực hành F — canary và rollback

Dashboard sau cutover:

```text
Business success:    99.9% → 98.3%
Operation p99:       450ms → 2.8s
HTTP sends/operation: 1.01 → 1.38
Pool pending/route:   0 → 25
HTTP 503 count:       +35%
HMAC 401 failures:    +0.5%
Upstream p95 headers: stable
```

Lập bảng **thời gian — bằng chứng — giả thuyết — thử nghiệm — mitigation/rollback**. Giải thích vì sao 503 retry amplification làm p99/lease pending tăng dù partner p95 ổn; vì sao HMAC 401 có thể do URI bytes. Đề xuất freeze canary, test signed URL, disable unsafe retries, kiểm PoolStats, giữ rollback artifact và reconcile affected writes.

### 44.7. Thực hành G — tách riêng bước Async/HTTP2

Viết ADR cho service cần 1000 concurrent long polls: lý do Classic không đáp ứng, chọn Async streaming vs Simple buffer, TLS `buildAsync()`/manager, HTTP2 protocol and stream limits, cancellation/backpressure, Async pool timeout version caveats, load tests/observability, rollback. Không ghép tự phát vào PR chỉ nhằm thay Apache 4→5.

## 45. Tài liệu tham khảo chính thức và nguồn đối chiếu

### 45.1. Apache HttpComponents 4.x → 5.x

- **HttpClient 5.6 Migration Guide:** chọn Classic trước rồi Async Simple/Streaming/HTTP2. https://hc.apache.org/httpcomponents-client-5.6.x/migration-guide/index.html
- **Apache Migration Preparation 4.x:** finite timeouts, TLS policy, reuse client, TTL zero. https://hc.apache.org/httpcomponents-client-5.6.x/migration-guide/preparation.html
- **Migration to 5.x Classic:** package map, pool, TLS, timeout, URI normalization/encoding và response handler. https://hc.apache.org/httpcomponents-client-5.6.x/migration-guide/migration-to-classic.html
- **Connection Management:** per-route/total limit, idle/TTL, validate-after-inactivity, pool concurrency policy và Async timeout caveats. https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html
- **Configuration Guide:** `SocketConfig`, `ConnectionConfig`, `TlsConfig` và `RequestConfig` scopes. https://hc.apache.org/httpcomponents-client-5.6.x/configuration.html
- **HC5 RequestConfig.Builder:** `setConnectionRequestTimeout`, `setResponseTimeout`, deprecated `setConnectTimeout`. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html
- **HC5 ConnectionConfig.Builder:** connect/socket timeout, TTL, idle, stale validation. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/ConnectionConfig.Builder.html
- **PoolingHttpClientConnectionManagerBuilder:** route/pool policy and TLS socket strategy. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManagerBuilder.html
- **ClientTlsStrategyBuilder:** `buildClassic` vs `buildAsync` version-specific APIs. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/ssl/ClientTlsStrategyBuilder.html
- **HC5 HttpClientBuilder:** `setRetryStrategy`, `disableAutomaticRetries`, auth/proxy/redirect/interceptor settings. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/HttpClientBuilder.html
- **HC4 DefaultHttpRequestRetryHandler:** 4.5 default 3 retries. https://hc.apache.org/httpcomponents-client-4.5.x/current/httpclient/apidocs/org/apache/http/impl/client/DefaultHttpRequestRetryHandler.html
- **HC5 DefaultHttpRequestRetryStrategy:** 5.x default retry 1, 429/503 và intervals. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/DefaultHttpRequestRetryStrategy.html
- **HC5 HttpRequestRetryStrategy interface:** callbacks for I/O failures and HTTP status. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/HttpRequestRetryStrategy.html
- **Async Simple migration:** differences in message handlers/buffering. https://hc.apache.org/httpcomponents-client-5.6.x/migration-guide/migration-to-async-simple.html
- **Apache project status:** branch support/maintenance. https://hc.apache.org/status.html

### 45.2. Spring Framework và Spring Boot

- **Spring Framework 6.2 HttpComponentsClientHttpRequestFactory:** HC5 5.1+ requirement, constructor, timeout/body buffering semantics. https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/http/client/HttpComponentsClientHttpRequestFactory.html
- **Spring Framework Upgrade 6.x:** RestTemplate factory switches to HC5. https://github.com/spring-projects/spring-framework/wiki/Upgrading-to-Spring-Framework-6.x
- **Spring Framework REST clients:** RestTemplate/RestClient factory, URI and error handling. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Boot SSL bundles:** explicit truststore/keystore lifecycle. https://docs.spring.io/spring-boot/reference/features/ssl.html
- **Spring Boot 3.5 REST clients:** RestClientSsl and applying SSL bundle. https://docs.spring.io/spring-boot/3.5/reference/io/rest-client.html
- **Spring WebClient reactive connectors:** Async path as a separate decision. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html

### 45.3. HTTP, TLS, observability và testing

- **RFC 3986 — URI:** percent-encoding and normalization. https://www.rfc-editor.org/rfc/rfc3986
- **RFC 9110 — HTTP Semantics:** idempotency, redirects, auth, Retry-After. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9113 — HTTP/2:** streams/flow control. https://www.rfc-editor.org/rfc/rfc9113
- **RFC 5280 — X.509:** trust chain, expiry. https://www.rfc-editor.org/rfc/rfc5280
- **RFC 9525 — TLS Service Identity:** SAN/hostname verification. https://www.rfc-editor.org/rfc/rfc9525
- **OkHttp MockWebServer:** local HTTP integration testing. https://square.github.io/okhttp/
- **JUnit 5 User Guide:** test assertions/fixtures/timeouts. https://junit.org/junit5/docs/current/user-guide/
- **Micrometer metrics concepts:** gauges/timers/cardinality. https://docs.micrometer.io/micrometer/reference/concepts.html
- **OpenTelemetry HTTP semantic conventions:** HTTP client spans, error/status semantics. https://opentelemetry.io/docs/specs/semconv/http/http-spans/
- **OWASP SSRF prevention:** outbound URL, redirects, egress. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- **OWASP TLS cheat sheet:** certificate verification and protocol policy. https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html

**Đọc đúng phiên bản:** Javadoc HC5 5.6 có TLS builder/timeout APIs khác vài mốc 5.1; Spring 6.2 có thêm factory `setReadTimeout`, deprecations không hoàn toàn giống Spring 6.0. Quyết định migration phải được kiểm bằng dependency versions **đang chạy** và contract tests trên actual transport.

## 46. Kết luận: kiểm hành vi outbound chứ không đếm imports đã thay

Một migration **Apache HttpClient 4.x sang 5.x** tin cậy cần:

1. **Inventory:** xác định HC4 consumers, Spring/SDK request factory, partner contracts và rủi ro side effects.
2. **Classic trước:** dùng HC5 Classic để giữ mô hình blocking; Async/HTTP2 là đề án khác.
3. **Đúng cấu hình:** `ConnectionConfig` cho connect/socket/TTL, `RequestConfig` cho lease/response/cookie/redirect, manager cho total/per-route, TLS strategy cho trust/mTLS.
4. **Đúng semantics:** URI encoding/HMAC, credentials/cookies/proxy, redirect, compression, JSON/multipart/streaming, response release và **4.x/5.x retry defaults khác nhau**.
5. **Đúng test:** HTTP stub thật ghi raw URI, headers, body, request count; HTTPS cert negative tests, lease saturation, delayed headers/body, replay/idempotency và resource cleanup.
6. **Đúng vận hành:** operation vs HTTP attempt vs connection metrics, deadline/retry budget, low-cardinality telemetry, rollback/reconciliation và bảo vệ secrets.
7. **Đúng rollout:** baseline HC4 → parity HC5 → canary → business SLO và security guardrails → retirement legacy khi mọi owners hoàn tất.

**Ghi nhớ:** *“HttpClient 5 biên dịch được” không đồng nghĩa “HTTP client còn giữ nguyên hành vi đáng tin”*. Bằng chứng migration nằm ở **đúng endpoint và bytes, đúng TLS/auth, đúng timeout/retry/pool, đúng body lifecycle và đúng kết quả nghiệp vụ**. Chỉ khi những điều đó được xác minh bằng kiểm thử thực và vận hành có kiểm soát, chuyển đổi mới hoàn thành.







