# Timeout và bảo vệ khi hệ thống phụ thuộc xử lý chậm

Trong một ứng dụng web Java chạy trên **Apache Tomcat**, phản hồi HTTP có thể bị chậm dù Connector, JVM và ứng dụng vẫn còn hoạt động. Nguyên nhân thường nằm ở **hệ thống phụ thuộc (downstream dependency)**: database đợi lock, dịch vụ thanh toán không trả lời, DNS chậm, connection pool JDBC hết chỗ, HTTP client giữ socket quá lâu, hoặc một API qua mạng liên tục trả lỗi. Nếu mỗi request cứ chờ không giới hạn, số thread, connection và bộ nhớ của Tomcat sẽ bị chiếm dụng; từ một lỗi downstream có thể lan thành **sự cố toàn bộ servlet container**.

Đặt `timeout` đúng không chỉ là chọn một con số trong `server.xml`. Phải phân biệt **giới hạn ở tầng nào**, **bắt đầu đếm từ đâu**, **hủy được việc gì khi hết hạn**, và **request có còn đủ thời gian để làm bước tiếp theo hay không**. Các biện pháp phòng vệ như **deadline xuyên suốt, connection pool có chờ giới hạn, bulkhead, circuit breaker, retry có ngân sách, load shedding và backpressure** giúp cô lập sự cố, nhưng nếu cấu hình thiếu nhất quán có thể tạo thêm hàng đợi, retry storm hoặc kết quả nghiệp vụ không rõ trạng thái.

Bài học này là một phần của mô-đun học kiến trúc và vận hành Tomcat: gắn cấu hình Connector, Servlet đồng bộ/async, JDBC/JNDI, reverse proxy, giám sát, hiệu năng và troubleshooting production vào cùng một mô hình chịu lỗi. Ví dụ được viết theo góc nhìn Tomcat hiện đại, Servlet API Jakarta (Tomcat 10.1), Java 17+ khi cần; **tên thuộc tính và mặc định phải đối chiếu với đúng nhánh Tomcat, Spring Boot, driver JDBC và HTTP client đang sử dụng**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích hiện tượng **slow dependency → request backlog → thread/connection exhaustion**.
2. Phân biệt connect, socket/read, response, acquisition, transaction, request và overall deadline.
3. Nhận biết `connectionTimeout` của Tomcat Connector **không phải** giới hạn tổng thời gian xử lý Servlet.
4. Chọn ngân sách timeout từ đầu đến cuối thay vì đặt các timeout rời rạc.
5. Cấu hình giới hạn ở reverse proxy, Tomcat, Java HTTP client, JDBC/pool và Servlet async.
6. Phân biệt timeout, hủy thao tác, rollback và tình trạng công việc có thể vẫn chạy sau khi client bỏ cuộc.
7. Dùng bounded queues, bulkhead, circuit breaker, retry budget và fallback phù hợp.
8. Xây dựng monitoring RED/USE, cảnh báo saturation và runbook khi downstream chậm.
9. Thử nghiệm các tình huống chậm, treo, mất kết nối và phục hồi trên staging.
10. Lập checklist phòng vệ production và tránh những cách chữa tạm như tăng thread vô hạn.

## 2. Ví dụ nền: một API chậm kéo sập Tomcat

Giả sử endpoint `POST /orders` của Tomcat làm ba việc:

- Kiểm tra dữ liệu và quyền của người dùng.
- Gọi database để giữ hàng tồn kho.
- Gọi một dịch vụ thanh toán qua HTTPS.

Bình thường database mất 30 ms, thanh toán mất 120 ms và toàn request hoàn tất dưới 300 ms. Nhưng vào một thời điểm, dịch vụ thanh toán mất 20–30 giây hoặc không trả response.

```mermaid
flowchart LR
    CLIENT["Client"]
    LB["Reverse proxy / LB"]
    TOMCAT["Tomcat<br/>worker threads"]
    DB["JDBC pool → Database"]
    PAY["HTTPS → Payment service chậm"]
    CLIENT --> LB --> TOMCAT
    TOMCAT --> DB
    TOMCAT --> PAY
```

Nếu code sử dụng HTTP client blocking **không có deadline phù hợp**, mỗi request chờ thanh toán giữ một Tomcat worker thread. Lưu lượng tiếp tục đến sẽ tạo ra các hậu quả:

1. Busy threads tăng tới giới hạn.
2. Request mới phải chờ ở Connector hoặc upstream.
3. Socket, memory, transaction và JDBC connection có thể tiếp tục bị giữ.
4. Proxy và client tự timeout; nhưng công việc backend chưa chắc đã dừng.
5. Client retry, làm số request tăng thêm.
6. Các endpoint **không liên quan thanh toán** cũng có thể chậm vì dùng chung pool/threads.

Đây là **cascading failure** hoặc **resource exhaustion do dependency chậm**. Timeout là một phần của biện pháp bảo vệ, không phải toàn bộ giải pháp.

## 3. Little's Law: vì sao tăng thời gian chờ làm tăng concurrency?

Trong trạng thái tương đối ổn định, Little's Law cho biết:

```text
L = λ × W

L: số công việc trung bình đang ở trong hệ thống
λ: tốc độ đến (requests/giây)
W: thời gian ở trong hệ thống (giây)
```

Ví dụ có 200 request/giây:

| Thời gian một request | Số request trung bình đồng thời, theo mô hình đơn giản |
|---|---:|
| 0,2 giây | 40 |
| 1 giây | 200 |
| 5 giây | 1.000 |
| 20 giây | 4.000 |

Các con số là **ước lượng toán học**, không phải công thức đo thread thực tế: request có thể bất đồng bộ hoặc hàng đợi nhiều tầng, traffic cũng có burst. Tuy nhiên, chúng cho thấy chỉ cần thời gian xử lý tăng gấp 10 lần thì lượng công việc in-flight có thể tăng tương ứng, trong khi cấu hình `maxThreads` không đổi.

Nếu phần lớn các request blocking chiếm một worker thread, Tomcat có thể cạn worker trước khi downstream trả lỗi rõ ràng. Vì vậy cần **giảm thời gian giữ tài nguyên**, **giới hạn concurrency** và **từ chối có kiểm soát** khi tài nguyên không còn.

## 4. Phân loại các timeout: không có một timeout toàn năng

| Loại giới hạn | Bắt đầu/kết thúc thường gặp | Thành phần phụ trách |
|---|---|---|
| **TCP connect timeout** | Chờ tạo kết nối tới địa chỉ đích | HTTP client, JDBC driver, proxy |
| **TLS handshake timeout** | Chờ thương lượng TLS tùy API/thành phần | HTTP client, Connector, proxy |
| **Socket/read timeout** | Chờ nhận dữ liệu trong một khoảng, theo semantics từng thư viện | HTTP client, JDBC driver |
| **Response timeout** | Chờ phản hồi hoặc trao đổi HTTP theo cách thư viện định nghĩa | HTTP client, reverse proxy |
| **Pool acquisition timeout** | Chờ mượn connection từ pool | HikariCP, DBCP, HTTP connection pool |
| **Query timeout** | Giới hạn thời gian thực thi SQL statement theo API/driver | JDBC `Statement`, database |
| **Transaction timeout** | Giới hạn phạm vi transaction, tùy transaction manager | Spring/transaction coordinator/DB |
| **Servlet async timeout** | Thời gian xử lý async được Servlet container theo dõi | `AsyncContext` |
| **Proxy upstream timeout** | Chờ backend kết nối/gửi/nhận theo từng thao tác | Nginx, ingress, LB |
| **End-to-end deadline** | Từ lúc bắt đầu tác vụ tới hạn hoàn thành | Ứng dụng/gateway/orchestrator |

Tên timeout **có thể trùng nhưng không cùng nghĩa**. Ví dụ một thư viện gọi `readTimeout=5s` có thể reset thời gian chờ sau mỗi lần đọc được bytes; nó **không nhất thiết** chặn một server liên tục gửi rất ít dữ liệu trong nhiều phút.

Bất cứ khi nào cấu hình timeout, hãy trả lời: **thời gian đo bao gồm DNS? TLS? Pool wait? Response body? Retry? Các bước CPU?** Nếu chưa rõ, phải kiểm tra tài liệu và thử nghiệm trên bản đang triển khai.

## 5. Timeout và deadline khác nhau ở đâu?

**Timeout** thường là khoảng thời gian tối đa cho một thao tác riêng lẻ, ví dụ “gọi API thanh toán tối đa 400 ms”.

**Deadline** là mốc thời điểm **tuyệt đối** tác vụ phải xong, ví dụ “request này phải tạo response trước 12:00:01.200”, hoặc một giới hạn tương đối được ghi nhận thành thời gian còn lại.

Giả sử một request có ngân sách 1.000 ms:

```text
Deadline tổng                 1000 ms
 ├─ xác thực/parse             100 ms
 ├─ chờ JDBC connection        100 ms
 ├─ SQL transaction            250 ms
 ├─ gọi downstream HTTPS       400 ms
 └─ serialize + margin         150 ms
                             --------
Tổng                          1000 ms
```

Nếu bước đầu đã tốn 220 ms thay vì 100 ms, **không nên vẫn cấp downstream toàn bộ 400 ms rồi thêm các bước tiếp** mà không xét deadline tổng. Timeout con phải được chặn bởi **remaining budget**.

Cần cộng thêm overhead ở client, proxy và network. Ví dụ client có giới hạn 1.500 ms, proxy tối đa 1.250 ms, ứng dụng đặt deadline logic 1.000 ms và downstream giới hạn ngắn hơn; đây là mô hình minh họa, không phải những con số mặc định của Tomcat. Với mọi topology, timeout bên ngoài phải được thiết kế đủ thời gian cho bên trong **trả response có ý nghĩa**, không chỉ cắt socket trước khi ứng dụng fail fast.

## 6. Biểu diễn deadline bằng thời gian đơn điệu

Trong một JVM, việc đo elapsed time nên dùng clock đơn điệu như `System.nanoTime()` thay vì so sánh giờ hệ thống có thể bị NTP điều chỉnh. Ví dụ utility giữ ngân sách thời gian:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class RequestBudget {
    private final long startedAt = System.nanoTime();
    private final long budgetNanos;

    public RequestBudget(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        this.budgetNanos = budget.toNanos();
    }

    public Duration remaining() {
        long elapsed = System.nanoTime() - startedAt;
        long left = Math.max(0L, budgetNanos - elapsed);
        return Duration.ofNanos(left);
    }

    public boolean expired() {
        return remaining().isZero();
    }

    public long remainingMillisOrThrow() {
        long nanos = remaining().toNanos();
        if (nanos <= 0) {
            throw new IllegalStateException("request deadline expired");
        }
        // Làm tròn lên để tránh 0 ms bị thư viện hiểu là infinite.
        return Math.max(1L, TimeUnit.NANOSECONDS.toMillis(nanos - 1) + 1);
    }
}
```

Mẫu chỉ diễn tả logic budget trong **một tiến trình**. Để truyền deadline xuyên microservices, cần thiết kế propagation qua HTTP/gRPC metadata có validation, bảo vệ nguồn header và xử lý clock skew; không coi một header client tự khai là quyền được chờ tùy ý.

**Không dùng timeout=0 nếu thư viện định nghĩa 0 là vô hạn.** Khi budget đã hết, nên fail fast trước khi gọi downstream; khi budget còn rất ít, chọn kết quả hủy/bỏ thay vì mở một thao tác mới không có cơ hội hoàn thành.

## 7. Timeout theo chuỗi proxy → Tomcat → dependency

Đường đi request thường có nhiều tầng:

```mermaid
flowchart LR
    CLIENT["Browser / API client"]
    EDGE["Reverse proxy / LB"]
    TOMCAT["Tomcat Connector + Servlet"]
    HTTP["Downstream HTTP client"]
    DB["JDBC pool / DB"]
    CLIENT --> EDGE --> TOMCAT
    TOMCAT --> HTTP
    TOMCAT --> DB
```

Ví dụ ngân sách minh họa:

| Lớp | Giới hạn | Ý nghĩa |
|---|---:|---|
| Client tổng | 1.500 ms | Client chấp nhận đợi tối đa |
| Reverse proxy upstream | 1.250 ms | Giới hạn chờ theo semantics của proxy |
| Application deadline | 1.000 ms | Mốc mà Servlet phải cố hoàn thành |
| JDBC borrow | 100 ms | Chờ pool connection, không phải query |
| SQL | 250 ms | Budget dành cho truy vấn/transaction |
| HTTP dependency | 400 ms | Budget cho lời gọi downstream |
| Dự phòng | 150 ms | Serialization, scheduling, write, jitter |

Bảng trên mô tả một đường đi có những bước có thể tuần tự; các con số **không nên cộng máy móc** nếu dependency calls song song. Quan trọng là mọi bước cần lấy ngân sách từ thời gian còn lại tại thời điểm bắt đầu.

Nếu proxy timeout **ngắn hơn** khả năng ứng dụng quyết định và gửi lỗi, proxy sẽ thường trả `504 Gateway Timeout` và client không thấy phản hồi có kiểm soát từ ứng dụng. Nếu proxy timeout **quá dài**, request đã thất bại về mặt kinh doanh nhưng socket và queue vẫn bị giữ.

## 8. Connector connectionTimeout không giới hạn thời gian Servlet

Trong Tomcat HTTP/1.1 Connector, thuộc tính `connectionTimeout` thường chi phối thời gian chờ đầu vào request theo semantics cụ thể của Connector (đặc biệt chờ request line sau khi kết nối được chấp nhận). Nó **không phải một đồng hồ tổng** bọc toàn bộ:

```text
HTTP receive → Servlet → JDBC → HTTP downstream → JSON → response
```

Ví dụ cấu hình Connector minh họa:

```xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="10000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100"
    maxThreads="200"
    maxConnections="10000"
    acceptCount="100" />
```

Ý nghĩa cần phân biệt:

- `connectionTimeout`: giới hạn chờ nhận yêu cầu theo giao thức và cài đặt, **không tự dừng câu SQL mất 30 giây**.
- `keepAliveTimeout`: chờ request tiếp theo trên kết nối keep-alive idle, không phải timeout xử lý nghiệp vụ.
- `maxKeepAliveRequests`: giới hạn số HTTP requests có thể dùng lại một kết nối theo cấu hình.
- `maxThreads`: giới hạn worker threads cho Connector khi không dùng `Executor` chung theo cấu hình tương ứng.
- `maxConnections`: giới hạn số connection do Connector quản lý, **không đồng nghĩa số request có thể xử lý song song**.
- `acceptCount`: ảnh hưởng backlog hàng chờ connection ở lớp mạng/OS khi giới hạn khác đã chạm; phụ thuộc OS và Connector.

**Lưu ý:** thuộc tính, mặc định và cách áp dụng thay đổi theo NIO/NIO2/APR hoặc nhánh Tomcat; Connector sử dụng `Executor` có thể làm `maxThreads` tại Connector không có hiệu lực như mong đợi. Cần kiểm tra cấu hình hiệu dụng qua JMX/metrics và load test.

## 9. Request upload chậm và timeout khi đọc body

Một client có thể gửi HTTP request headers rồi truyền request body rất chậm. Đây là vấn đề khác so với một database chậm sau khi Servlet bắt đầu.

Tomcat HTTP Connector có những cấu hình liên quan tới upload timeout, bao gồm `disableUploadTimeout` và `connectionUploadTimeout` trong các phiên bản hỗ trợ. Ví dụ **mang tính minh họa**:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="10000"
    disableUploadTimeout="false"
    connectionUploadTimeout="30000"
    maxPostSize="2097152"
    maxSwallowSize="2097152" />
```

Không nhầm:

- `connectionUploadTimeout` là cơ chế chờ trong tình huống nhận body theo semantics của Connector.
- `maxPostSize` liên quan giới hạn lượng dữ liệu được container parse theo những tình huống form/parameter phù hợp; **không phải giới hạn tổng mọi request body trong mọi API**.
- `maxSwallowSize` liên quan lượng body Tomcat tiếp tục nuốt bỏ trong tình huống một request bị từ chối/hủy theo Connector; không đồng nghĩa giới hạn upload chung.
- Rate/size giới hạn tại reverse proxy hoặc application parser có thể cần thiết bổ sung.

Cần phối hợp timeout, request size limits, streaming API và bảo vệ tại edge chống slow-client/slow-body. Nhưng **không dùng cấu hình upload của Connector để giải quyết thread đang đợi một API bên ngoài**.

## 10. Servlet đồng bộ: nơi thread bị giữ lâu

Trong Servlet đồng bộ:

```java
@WebServlet("/pricing")
public class PricingServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        // Minh họa: nếu thao tác này chặn 20 giây,
        // worker xử lý request có thể bị giữ trong thời gian đó.
        String price = blockingPricingService.fetchPrice();
        response.getWriter().write(price);
    }
}
```

Đoạn ví dụ giả định `blockingPricingService` đã được cung cấp; đây không phải Servlet hoàn chỉnh có thể biên dịch độc lập. Điểm quan trọng là **thời gian chờ của một lời gọi blocking ảnh hưởng thời gian một worker bị chiếm**.

Nếu worker thread bị giữ suốt 20 giây, tăng `maxThreads` từ 200 lên 1.000 có thể chỉ giúp nhận thêm request rồi đẩy áp lực tới database, HTTP connection pool, heap hoặc downstream service. Nó không làm dependency nhanh hơn.

Hướng giải quyết gồm timeout tại client, hạn chế concurrency, giảm chờ connection pool, xử lý bất đồng bộ phù hợp và cơ chế lỗi có kiểm soát.

## 11. Servlet AsyncContext: giải phóng request thread nhưng không xóa tải

Servlet async cho phép thread nhận HTTP request **trả về container** trong khi công việc chờ hoàn tất hoặc event xảy ra; khi có kết quả, response có thể được hoàn thành sau.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat request thread
    participant A as AsyncContext
    participant D as Downstream async client
    C->>T: HTTP request
    T->>A: startAsync()
    T-->>T: Trả request worker về pool
    A->>D: Khởi tạo tác vụ bất đồng bộ
    D-->>A: Response / error / timeout
    A->>C: HTTP response + complete()
```

Quan trọng:

- `AsyncContext.setTimeout(...)` giới hạn **Servlet async lifecycle** theo container; không tự cấu hình timeout trong JDBC driver/HTTP client.
- Nếu AsyncContext timeout nhưng downstream blocking task không có cancellation, công việc vẫn có thể tiếp tục chạy trong thread khác.
- Nếu ứng dụng spawn unbounded background threads/tasks, nó có thể chuyển tắc nghẽn từ Tomcat worker sang executor của ứng dụng.
- Sau khi async response đã complete hoặc client disconnect, callback kết quả đến muộn không được ghi tiếp vào response.
- Error handling và timeout cần đảm bảo **complete() đúng một lần theo thiết kế**, không giữ request/session references vô thời hạn.

Servlet async giúp sử dụng worker hiệu quả hơn với I/O dài hạn **khi pipeline thực sự không chặn hoặc giới hạn blocking tasks**. Nó không biến backend chậm thành nhanh hay tạo capacity vô hạn.

## 12. Ví dụ AsyncContext timeout ở Servlet

Mẫu tối giản minh họa timeout của Servlet async (đã có client async riêng trong ứng dụng):

```java
import jakarta.servlet.AsyncContext;
import jakarta.servlet.AsyncEvent;
import jakarta.servlet.AsyncListener;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.atomic.AtomicBoolean;

@WebServlet(value = "/recommendations", asyncSupported = true)
public class RecommendationServlet extends HttpServlet {

    private final RecommendationClient downstream = null; // Inject thực tế.

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        AsyncContext async = request.startAsync();
        async.setTimeout(1_000L); // milliseconds

        AtomicBoolean finished = new AtomicBoolean();
        async.addListener(new AsyncListener() {
            @Override
            public void onTimeout(AsyncEvent event) throws IOException {
                if (finished.compareAndSet(false, true)) {
                    HttpServletResponse res =
                        (HttpServletResponse) async.getResponse();
                    if (!res.isCommitted()) {
                        res.sendError(504, "Dependency deadline exceeded");
                    }
                    async.complete();
                }
            }

            @Override public void onComplete(AsyncEvent event) {}
            @Override public void onStartAsync(AsyncEvent event) {}
            @Override public void onError(AsyncEvent event) {
                if (finished.compareAndSet(false, true)) {
                    async.complete();
                }
            }
        });

        CompletionStage<String> call = downstream.fetchAsync();
        call.whenComplete((value, error) -> {
            if (!finished.compareAndSet(false, true)) {
                return; // Kết quả đến muộn sau timeout/complete.
            }
            try {
                HttpServletResponse res =
                    (HttpServletResponse) async.getResponse();
                if (!res.isCommitted()) {
                    if (error != null) {
                        res.sendError(503, "Recommendation unavailable");
                    } else {
                        res.setContentType("text/plain; charset=UTF-8");
                        res.getWriter().write(value);
                    }
                }
            } catch (IOException ignored) {
                // Client có thể đã ngắt, ghi log/metric có kiểm soát.
            } finally {
                async.complete();
            }
        });
    }

    interface RecommendationClient {
        CompletionStage<String> fetchAsync();
    }
}
```

**Đây là mẫu học thuật, không phải production-ready code.** Cần thực hiện dependency injection thật thay dòng `= null`, thiết kế error/timeout race đầy đủ, chỉ chạy các thao tác I/O tương thích với executor/callback policy của container, và **hủy downstream request** khi budget hết nếu client hỗ trợ. Trong một ứng dụng thật, dùng framework và Servlet async support đã được kiểm thử thường dễ bảo đảm lifecycle hơn code tự viết.

Bộ đếm `finished` ngăn ghi response hai lần trong những nhánh minh họa, nhưng không đảm bảo mọi race và không thu hồi tài nguyên downstream theo mặc định.

## 13. Java HttpClient: connect timeout và request timeout

Với Java 11+ `java.net.http.HttpClient`, có thể cấu hình timeout kết nối và timeout cho request.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class PricingClient {
    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(300))
        .build();

    public String fetch(String itemId) throws Exception {
        URI uri = URI.create(
            "https://pricing.internal.example.test/api/prices/" +
            java.net.URLEncoder.encode(
                itemId, java.nio.charset.StandardCharsets.UTF_8));

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofMillis(700))
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                "Pricing dependency returned " + response.statusCode());
        }
        return response.body();
    }
}
```

Lưu ý:

- `connectTimeout` là chờ thiết lập kết nối mới theo semantics của `HttpClient`; khi dùng pooled/reused connection có thể không có bước TCP connect mới.
- `HttpRequest.timeout` giới hạn tác vụ request theo contract của Java HttpClient; cần xác minh tác động với streaming body/cancellation trong ứng dụng cụ thể.
- `HttpClient.send()` là lời gọi **blocking**. Nếu thread chờ bị interrupt, mã sử dụng cần xử lý `InterruptedException` phù hợp, thường khôi phục interrupt flag khi thoát biên xử lý.
- Không tạo `HttpClient` mới cho từng request nếu muốn tái sử dụng connection pool và tài nguyên; nên quản lý client lâu dài theo lifecycle.
- Việc request timeout không đảm bảo downstream server đã ngừng thực thi hoặc transaction đã rollback.

Trong production, URI host/path phải do cấu hình đáng tin và dữ liệu đã validate quyết định; không cho người dùng cung cấp arbitrary URL để tránh SSRF.

## 14. Lỗi khi gọi downstream: phân loại trước khi retry

Các lỗi khi gọi HTTP dependency có ý nghĩa khác nhau:

| Nhóm | Ví dụ | Có nên retry? |
|---|---|---|
| TCP connect timeout | Không thiết lập được kết nối kịp | Có thể, nếu còn budget và dependency có khả năng hồi phục |
| DNS lỗi | Không phân giải được tên | Phụ thuộc nguyên nhân; retry liên tục thường không hữu ích |
| TLS certificate/hostname mismatch | PKIX hoặc SNI/certificate sai | **Không** retry vô hạn; phải sửa cấu hình bảo mật |
| Read/request timeout | Không có response trong hạn | Chỉ retry khi thao tác an toàn/idempotent |
| HTTP 429 | Downstream giới hạn tốc độ | Tôn trọng `Retry-After` khi thích hợp và budget còn |
| HTTP 502/503/504 | Proxy/upstream tạm thất bại | Có thể retry có giới hạn và backoff |
| HTTP 400/401/403 | Input/authentication/authorization | Thường không retry mù quáng |
| HTTP 409 | Conflict nghiệp vụ | Cần logic nghiệp vụ, không tự động retry mọi conflict |
| Circuit breaker open | Đường gọi đang được chặn bảo vệ | Fail fast/fallback; không bypass breaker |

**Timeout không chứng minh request chưa được thực thi.** Khi client chờ phản hồi POST thanh toán quá lâu, downstream có thể đã ghi giao dịch rồi mới mất kết nối; retry một lần nữa có thể **thu tiền hai lần** nếu API không hỗ trợ idempotency.

## 15. Retry có ngân sách: khi nào có lợi, khi nào gây bão?

Retry có thể giải quyết lỗi mạng hoặc lỗi tạm thời, nhưng cũng làm tăng số lời gọi vào hệ thống đang bị quá tải.

Giả sử:

```text
1 request từ client
→ API A gọi B (tối đa 3 attempts)
→ B gọi C (tối đa 3 attempts mỗi lần)
→ C gọi D (tối đa 3 attempts mỗi lần)

Trong trường hợp xấu, 1 request gốc có thể
kích hoạt tới 3 × 3 × 3 = 27 attempts ở tầng D.
```

Đây là **retry amplification**. Với lưu lượng cao, nó có thể biến một lỗi 503 tạm thời thành sự cố kéo dài.

Một retry policy tốt:

1. Có **max attempts** nhỏ và rõ ràng.
2. Chỉ retry các lỗi được phân loại là tạm thời.
3. Có exponential backoff và jitter để tránh đồng bộ đồng loạt.
4. Kiểm tra **remaining deadline** trước mỗi attempt.
5. Dùng **idempotency key** hoặc nghiệp vụ idempotent cho thao tác có side effect.
6. Tôn trọng rate limit/Retry-After khi hợp lý.
7. Có retry budget ở cấp hệ thống; không cho mọi tầng cùng retry nhiều lần.
8. Ghi metric attempts/retries, không log một lỗi thành hàng nghìn stack trace.

Ví dụ ngân sách 800 ms, mỗi attempt 250 ms và backoff 100 ms không có nghĩa chắc chắn thực hiện đủ ba attempts; phải dừng khi thời gian còn lại không đủ để có kết quả có ích.

## 16. Idempotency: điều kiện trước khi retry tác vụ ghi

Một API idempotent bảo đảm những lần gọi lặp với cùng một định danh logic không gây side effect trùng không mong muốn.

Ví dụ giao dịch tạo thanh toán:

```http
POST /payments HTTP/1.1
Host: payments.internal.example.test
Idempotency-Key: order-7f15-payment-v1
Content-Type: application/json

{"orderId":"7f15","amount":125000,"currency":"VND"}
```

Đây là ví dụ khái niệm; cơ chế `Idempotency-Key`, TTL và semantics do **API cung cấp** quyết định, không tự có trong Tomcat/JDBC/HTTP. Server phải kiểm soát uniqueness, trạng thái in-flight, kết quả lưu bền và hành vi khi payload thay đổi nhưng key giống nhau.

Các tình huống cần phân biệt:

- Client timeout trước khi server xử lý.
- Server đã commit nhưng response bị mất.
- Server đang xử lý request cùng key.
- Retry đến node khác của cluster.
- Downstream trả lỗi sau khi một phần side effect đã xảy ra.

**Không retry POST/transaction write chỉ vì nhận `SocketTimeoutException`** nếu không có hợp đồng idempotency, trạng thái giao dịch hoặc cơ chế đối soát đủ tin cậy.

## 17. JDBC connection acquisition timeout

Khi Servlet gọi `DataSource.getConnection()`, nó có thể phải **chờ một connection rảnh trong pool**. Đây là một loại chờ khác với thời gian thực thi SQL.

Ví dụ HikariCP trong ứng dụng Spring Boot:

```properties
spring.datasource.hikari.maximum-pool-size=20
spring.datasource.hikari.connection-timeout=1000
spring.datasource.hikari.validation-timeout=500
```

Cần hiểu:

- `maximum-pool-size` giới hạn số connections mà pool được phép giữ theo policy.
- `connection-timeout` của **HikariCP** là thời gian chờ để lấy một connection từ pool, **không phải** TCP socket connect timeout của JDBC driver.
- `validation-timeout` liên quan giới hạn kiểm tra connection; phải tuân theo các ràng buộc hợp lệ giữa thuộc tính trong version HikariCP đang dùng.
- Pool của Tomcat DBCP2 sử dụng các tên như `maxTotal` và `maxWaitMillis`, không dùng nguyên các thuộc tính Hikari này.

**Cảnh báo về giá trị mẫu:** một số phiên bản HikariCP áp dụng giới hạn tối thiểu cho `connectionTimeout` và yêu cầu `validationTimeout` nhỏ hơn `connectionTimeout`. Hãy kiểm tra cấu hình tại startup để chắc chắn chúng thực sự có hiệu lực.

Trong Tomcat có JNDI DataSource do container tạo, sửa `spring.datasource.hikari.*` trong WAR **không tự điều khiển** pool DBCP2 đang chạy ở cấp Tomcat.

## 18. JDBC query timeout và những giới hạn của nó

JDBC hỗ trợ `Statement.setQueryTimeout(int seconds)`, ví dụ:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public String readStatus(DataSource ds, long orderId)
        throws java.sql.SQLException {

    try (Connection connection = ds.getConnection();
         PreparedStatement ps = connection.prepareStatement(
             "SELECT status FROM orders WHERE id = ?")) {

        ps.setQueryTimeout(2); // seconds; phụ thuộc driver/DB.
        ps.setLong(1, orderId);

        try (ResultSet rs = ps.executeQuery()) {
            return rs.next() ? rs.getString(1) : null;
        }
    }
}
```

Nhưng:

- `setQueryTimeout(2)` thường đo **thực thi statement** theo JDBC driver, không bao gồm chờ mượn Connection trước đó.
- Không phải mọi driver/database thực thi hủy query nhanh hoặc giống nhau.
- Query có thể đang giữ lock hoặc transaction; cancellation ở client không đồng nghĩa rollback đã hoàn tất trên server.
- Network đọc kết quả có thể bị ảnh hưởng bởi driver socket timeout hoặc DB-specific timeout riêng.
- Nếu JDBC driver dùng đơn vị giây trong API này, không truyền giá trị milliseconds như thể cùng đơn vị.

Nên bổ sung các giới hạn tại database nếu khả dụng, ví dụ statement/lock/idle transaction timeout theo DB engine. Nhưng mỗi DB có cú pháp và semantics riêng; không áp dụng cấu hình PostgreSQL sang MySQL hoặc Oracle theo tên tương tự.

## 19. Transaction timeout và rủi ro giữ lock lâu

Trong một request, một transaction có thể chứa nhiều SQL statements, CPU logic và thậm chí lời gọi HTTP ngoài hệ thống.

**Không nên giữ transaction DB mở khi chờ một dependency bên ngoài lâu** nếu kiến trúc có thể tách bước. Một transaction giữ lock lâu gây chậm cho các request khác; pool bị chiếm, gây bùng nổ latency.

Ví dụ thiết kế dễ tạo vấn đề:

```text
BEGIN TRANSACTION
  UPDATE inventory
  HTTP call payment service (có thể chờ 20 giây)
COMMIT
```

Ngay cả khi HTTP client có timeout, transaction vẫn có thể giữ lock suốt thời gian đó. Các hướng thay thế, tùy nghiệp vụ:

- Tách bước theo workflow/saga và định nghĩa trạng thái trung gian.
- Dùng outbox/inbox và idempotent consumer khi có yêu cầu bất đồng bộ.
- Đặt transaction ngắn, chỉ bao quanh thao tác database cần atomicity.
- Có reconciliation cho trường hợp payment kết quả chưa rõ.
- Dùng DB transaction timeout, lock timeout và monitor long-running transactions.

Các kỹ thuật này thay đổi hợp đồng nghiệp vụ; không tự chuyển một giao dịch thanh toán thành bất đồng bộ mà chưa làm rõ consistency, retry và cơ chế bồi hoàn.

## 20. Socket timeout của JDBC driver: thêm một lớp cần kiểm soát

Ngoài query timeout, JDBC driver còn có các tham số network riêng. Ví dụ PostgreSQL JDBC hỗ trợ các thuộc tính kiểu `connectTimeout` và `socketTimeout` nhưng **đơn vị, mặc định và phạm vi cần kiểm tra theo tài liệu driver đang dùng**.

Ví dụ minh họa cho PostgreSQL (đơn vị giây theo driver PG JDBC thường dùng):

```text
jdbc:postgresql://db.internal.example.test:5432/orders
    ?connectTimeout=3
    &socketTimeout=5
    &sslmode=verify-full
```

Dòng được xuống hàng để dễ đọc; JDBC URL thực phải là chuỗi hợp lệ một dòng. `sslmode=verify-full` yêu cầu xác minh certificate/hostname và trust material tương ứng, **không phải** cách xử lý lỗi timeout.

Chú ý:

- **Driver connect timeout** không phải **Hikari connection acquisition timeout**.
- **Socket read timeout** có thể giới hạn chờ I/O, nhưng không nhất thiết là transaction deadline.
- **Statement/query timeout** có thể phải gửi cancel đến database, không luôn thành công.
- Giới hạn tại DB (lock/statement/idle) giúp tránh công việc tồn tại vô hạn khi client đã bỏ cuộc.
- Luôn ghi rõ đơn vị thời gian: ms, s, nanoseconds.

## 21. Chờ lấy HTTP connection cũng có thể làm hệ thống chậm

HTTP client có connection pool và giới hạn per-host/total connections. Một request có thể **chờ mượn một connection từ pool** trước khi TCP connect hay gửi dữ liệu.

Ví dụ luồng:

```mermaid
flowchart TD
    REQ["Request cần gọi payment"]
    POOL{"HTTP connection pool có slot?"}
    WAIT["Chờ acquire theo timeout"]
    CONNECT["TCP/TLS connect"]
    SEND["Gửi HTTP request"]
    READ["Chờ response"]
    DONE["Thành công / lỗi / timeout"]
    REQ --> POOL
    POOL -->|"Không"| WAIT --> CONNECT
    POOL -->|"Có"| CONNECT --> SEND --> READ --> DONE
```

Với Apache HttpClient, Reactor Netty WebClient hoặc thư viện khác, timeout cho **pool pending acquire** có thể độc lập với connect/read/response timeout; tên thuộc tính cụ thể phụ thuộc thư viện.

Khi dependency chậm, tăng số connection pool không giới hạn có thể làm backend nhận thêm tải và tăng lỗi. **Pool size và pending-acquire queue phải có giới hạn**, phù hợp với capacity của downstream.

## 22. Spring Boot HTTP client: cấu hình phải theo đúng thư viện

Trong ứng dụng Spring Boot, các lựa chọn HTTP client có thể gồm:

- `RestClient` hoặc `RestTemplate` sử dụng `ClientHttpRequestFactory` tương ứng.
- `WebClient` chạy trên Reactor Netty hoặc client connector khác.
- `java.net.http.HttpClient` trực tiếp.
- Feign/HTTP client khác có cấu hình riêng.

Các thuộc tính `connectTimeout`, `readTimeout`, `responseTimeout`, `pendingAcquireTimeout` **không thể hoán đổi** giữa các thư viện. Nếu `RestTemplate` dùng một request factory nhưng bạn chỉ chỉnh cấu hình Reactor Netty, timeout bạn nghĩ đã bật có thể hoàn toàn không có tác dụng.

Một ví dụ Reactor Netty có connect và response timeout:

```java
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import java.time.Duration;

HttpClient nettyClient = HttpClient.create()
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 300)
    .responseTimeout(Duration.ofMillis(700));
```

Để dùng với Spring `WebClient` cần gắn client vào `ReactorClientHttpConnector` tương ứng, có thêm cấu hình pool, TLS và route. Đoạn trên **chưa** là `WebClient` hoàn chỉnh và chưa đặt deadline tổng nếu ứng dụng có retry hoặc nhiều bước. Giá trị 300/700 ms chỉ minh họa.

Không dùng `block()` tùy tiện trong pipeline reactive/event-loop; có thể làm nghẽn event loop, khiến hệ thống rất chậm dù số Tomcat worker threads còn trống.

## 23. Bounded queue và admission control: không nhận vô hạn

Khi downstream mất khả năng xử lý, hàng đợi không giới hạn chỉ làm tích lũy những request **đã hết giá trị** trước khi tới lượt được thực thi.

```mermaid
flowchart LR
    ARRIVE["Incoming requests"]
    GATE["Admission control"]
    QUEUE["Bounded queue"]
    WORKER["Bounded worker/connection pool"]
    DOWN["Downstream service"]
    REJECT["Fast reject / 503 / 429"]
    ARRIVE --> GATE
    GATE -->|"Có capacity"| QUEUE --> WORKER --> DOWN
    GATE -->|"Quá tải"| REJECT
```

Cơ chế bảo vệ:

1. Giới hạn số request **đang chạy** bằng semaphore/bulkhead.
2. Giới hạn số request **đang chờ** và thời gian chờ.
3. Dừng nhận công việc mới khi hàng đợi/latency vượt ngưỡng.
4. Trả lỗi **503 Service Unavailable** hoặc **429 Too Many Requests** phù hợp ý nghĩa và API contract.
5. Với `Retry-After`, chỉ cung cấp giá trị dựa trên policy đáng tin; không đảm bảo client sẽ tuân thủ.
6. Tách hàng đợi cho thao tác quan trọng để tránh công việc batch cướp chỗ của request tương tác.
7. Không để request sắp hết deadline đứng trong queue lâu hơn giá trị còn lại.

Load shedding là **chủ động từ chối sớm để giữ hệ thống phục vụ phần tải còn đáp ứng được**, không phải dấu hiệu đội vận hành bỏ mặc lỗi.

## 24. Bulkhead: cô lập lỗi giữa các dependency

**Bulkhead** giới hạn concurrency của từng nhóm công việc/dependency. Ví dụ ứng dụng có hai API:

- Payment API tối đa 20 lời gọi in-flight.
- Recommendation API tối đa 10 lời gọi in-flight.

Nếu Recommendation bị treo, nó chỉ chiếm quota của nhóm mình thay vì chiếm mọi worker/HTTP connections dùng chung.

```mermaid
flowchart TB
    TOMCAT["Tomcat request handlers"]
    PAY["Bulkhead payment: 20"]
    REC["Bulkhead recommendations: 10"]
    DB["Bulkhead DB write: 30"]
    PAYAPI["Payment service"]
    RECAPI["Recommendation service"]
    DATABASE["Database"]
    TOMCAT --> PAY --> PAYAPI
    TOMCAT --> REC --> RECAPI
    TOMCAT --> DB --> DATABASE
```

Có thể dùng semaphore, thread-pool bulkhead hoặc cơ chế concurrency limit của framework. Nhưng cần hiểu trade-off:

- Semaphore giới hạn số tác vụ đồng thời, nhưng các tác vụ blocking vẫn giữ thread gọi nếu chờ.
- Thread-pool bulkhead cô lập executor; phải có queue **bounded** và chính sách rejection.
- Trong ứng dụng reactive/async, dùng concurrency limits phù hợp không chặn event loop.
- Cấu hình quá thấp có thể từ chối tải hợp lệ; quá cao không bảo vệ downstream.

Bulkhead **không thay thế timeout**. Một tác vụ trong bulkhead vẫn có thể treo mãi nếu không có deadline/cancellation.

## 25. Ví dụ semaphore bulkhead fail fast

Ví dụ Java giới hạn lời gọi tới một dependency cụ thể:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class PaymentBulkhead {
    private final Semaphore permits = new Semaphore(20);

    public <T> T call(ThrowingSupplier<T> operation)
            throws Exception {

        boolean acquired = permits.tryAcquire(
            50, TimeUnit.MILLISECONDS);

        if (!acquired) {
            throw new DependencyBusyException(
                "Payment bulkhead at capacity");
        }

        try {
            return operation.get();
        } finally {
            permits.release();
        }
    }

    @FunctionalInterface
    public interface ThrowingSupplier<T> {
        T get() throws Exception;
    }

    public static final class DependencyBusyException
            extends RuntimeException {
        public DependencyBusyException(String msg) {
            super(msg);
        }
    }
}
```

Đoạn này thể hiện **giới hạn concurrency + chờ permit có hạn**. Nó **chưa giới hạn thời gian chạy operation**; phải cấu hình timeout ở HTTP client/downstream. Nếu request deadline còn dưới 50 ms, permit wait cũng phải giảm theo ngân sách còn lại.

Nếu `tryAcquire` bị `InterruptedException`, caller phải xử lý interruption đúng theo API và không giữ permit khi chưa acquire thành công. Metric cần theo dõi: permit available, active calls, rejection count, wait duration và downstream outcome.

## 26. Circuit breaker: chặn bớt lời gọi khi downstream đã lỗi

**Circuit breaker** quan sát tỉ lệ lỗi/chậm trên một cửa sổ rồi quyết định có cho các lời gọi mới đi qua hay không.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Error/slow-call threshold vượt
    OPEN --> HALF_OPEN: Open-wait duration kết thúc
    HALF_OPEN --> CLOSED: Probe thành công theo policy
    HALF_OPEN --> OPEN: Probe thất bại
```

Ý nghĩa:

| Trạng thái | Hành vi |
|---|---|
| CLOSED | Cho phép lời gọi, đo kết quả |
| OPEN | Từ chối nhanh thay vì tiếp tục đẩy tải tới downstream |
| HALF_OPEN | Chỉ cho phép một số request probe để đánh giá phục hồi |

Các tham số thường được thiết kế:

- Failure-rate và slow-call-rate threshold.
- Sliding window theo count/time.
- Minimum number of calls trước khi tính ngưỡng.
- Open-state wait duration và số half-open probes.
- Danh sách exception HTTP/network được tính là lỗi hay không.
- Metric breaker transitions/rejected calls và cơ chế fallback.

**Circuit breaker không tự hủy lời gọi đang chạy** và không nên xem mọi HTTP 4xx như lỗi hệ thống. Cấu hình breaker chỉ dựa trên vài request lúc traffic rất ít dễ gây flap; cần thiết kế ngưỡng, sample size và monitoring hợp lý.

## 27. Fallback phải đúng nghĩa nghiệp vụ

Khi dependency chậm hoặc breaker OPEN, một số dịch vụ có thể cung cấp fallback:

- Recommendation: trả danh sách mặc định đã được kiểm duyệt.
- Catalog read: dùng cache gần đây với TTL và thông báo dữ liệu có thể cũ.
- Feature không quan trọng: tạm bỏ personalization nhưng giữ trang chính.
- Notification: ghi job vào queue có giới hạn thay vì chờ gửi đồng bộ.

Những fallback **không** an toàn nếu áp dụng tùy tiện:

- Thanh toán: trả “thành công” khi downstream timeout.
- Inventory: coi chưa phản hồi là còn hàng.
- Authentication: cho phép đăng nhập khi Identity Provider lỗi.
- Authorization: bỏ qua kiểm tra quyền vì service cấp quyền chậm.
- Chuyển tiền: retry tạo giao dịch mà không có idempotency/reconciliation.

Fallback cần được thiết kế theo **hợp đồng nghiệp vụ và bảo mật**, không chỉ là `catch(Exception) return defaultValue`.

## 28. Timeout không đảm bảo đã hủy công việc

Một trong những hiểu lầm nguy hiểm nhất:

> “Client timeout rồi thì downstream đã dừng xử lý.”

Thực tế có thể:

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat
    participant P as Payment service
    C->>T: POST /payments
    T->>P: Create payment
    P->>P: Commit payment
    Note over T: Request deadline exceeded
    T-->>C: Timeout/error hoặc kết nối bị đóng
    P-->>T: Success đến muộn / socket đã đóng
```

Client nhìn thấy timeout nhưng payment **có thể đã commit**. Các layer cần kiểm soát:

1. Cancel/hủy I/O nếu API client hỗ trợ.
2. Đặt server-side deadline ở downstream để công việc không chạy mãi.
3. Không giữ transaction lock vô hạn.
4. Thiết kế idempotency key và trạng thái “pending/unknown” với đối soát khi cần.
5. Không ghi response lần hai nếu request đã complete hoặc client disconnect.
6. Dọn tài nguyên đúng sau timeout, kể cả connection và task/executor.
7. Khi retry, kiểm tra đã commit hay chưa bằng protocol nghiệp vụ đáng tin.

Ngay cả khi `Future.cancel(true)` được gọi, một blocking operation có thể **không phản hồi interrupt ngay** tùy driver/library. Cancellation là yêu cầu, không phải cam kết toàn bộ side effect đã biến mất.

## 29. Tính toán năng lực theo thread, pool và dependency

Nếu Tomcat có `maxThreads=200`, Hikari pool `maximumPoolSize=20` và HTTP client cho tối đa 50 in-flight calls tới một dependency, giới hạn thực tế của từng request path khác nhau.

Ví dụ:

```text
Tomcat worker pool           200 threads
JDBC pool                    20 connections
Payment HTTP concurrency     50 calls
Recommendation concurrency   10 calls
```

Một request chỉ cần JDBC có thể bị chặn ở pool 20 trước khi Tomcat hết 200 threads. Một request gọi Recommendation có thể bị bulkhead từ chối ở mức 10, bảo vệ tài nguyên của các API khác.

Nếu có 4 Tomcat nodes, mỗi node cấu hình 20 DB connections, DB có thể nhận khoảng 80 connections từ nhóm pool đó, chưa tính ứng dụng khác. Nếu mỗi node được tăng lên 100 “để hết timeout”, DB có thể phải chịu 400 connections và query latency còn cao hơn.

**Capacity planning phải tính theo toàn hệ thống**, gồm downstream rate limits, LB retries, queue sizes, JVM heap, thread stack memory và database `max_connections`.

## 30. Reverse proxy timeout: Nginx không điều khiển SQL ở Tomcat

Giả sử Nginx đứng trước Tomcat HTTP Connector:

```nginx
upstream tomcat_app {
    server 127.0.0.1:8080;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/server.key;

    location / {
        proxy_pass http://tomcat_app;
        proxy_http_version 1.1;
        proxy_set_header Host app.example.test;

        proxy_connect_timeout 2s;
        proxy_send_timeout 5s;
        proxy_read_timeout 2s;
    }
}
```

**Ý nghĩa cần hiểu đúng:**

- `proxy_connect_timeout` giới hạn giai đoạn thiết lập kết nối tới upstream.
- `proxy_send_timeout` giới hạn thời gian giữa các thao tác ghi dữ liệu request lên upstream, không nhất thiết là tổng thời gian upload.
- `proxy_read_timeout` giới hạn thời gian giữa các thao tác đọc dữ liệu từ upstream, **không phải tổng thời gian một response**. Nếu backend gửi dữ liệu đều đặn, kết nối có thể tồn tại lâu hơn nhiều so với 2 giây.
- TLS trong ví dụ kết thúc ở Nginx; chặng Nginx → Tomcat dùng HTTP qua loopback.
- HTTP request có thể tiếp tục xử lý bên trong Tomcat sau khi Nginx hết hạn, nếu ứng dụng/downstream không có deadline và cancellation.

Ví dụ chỉ cho **topology minh họa**; chưa có toàn bộ TLS hardening, rate limit và forwarded-header sanitation. Hãy cấu hình timeout của proxy **cùng với** deadline ứng dụng và quan sát trạng thái khi backend bị ngắt.

## 31. Phân biệt 502, 503, 504 và 429 trong kịch bản chậm

| Status | Cách hiểu thường dùng | Ví dụ |
|---|---|---|
| **502 Bad Gateway** | Proxy nhận phản hồi lỗi/không hợp lệ từ upstream | Tomcat reset connection, protocol upstream sai |
| **503 Service Unavailable** | Dịch vụ tạm không thể xử lý request | Bulkhead full, server draining, dependency breaker OPEN |
| **504 Gateway Timeout** | Gateway/proxy không nhận được phản hồi kịp từ upstream | Nginx chờ Tomcat quá hạn |
| **429 Too Many Requests** | Client bị rate limit theo policy | User/API key vượt quota |
| **408 Request Timeout** | Server không nhận đủ request từ client kịp | Slow client/request input timeout |

Một Servlet đóng vai trò gateway tới downstream có thể chọn phản hồi phù hợp theo API contract; không có quy tắc đơn giản rằng “mọi downstream timeout = 504” trong mọi loại ứng dụng. Nếu status thực tế do reverse proxy tạo, Tomcat không nhất thiết có access log tương ứng với cùng status.

Ứng dụng nên trả một mã lỗi ổn định, không lộ hostname nội bộ hoặc stack trace, và ghi `error.type`/correlation ID ở logs/metrics. Khi có `Retry-After`, client phải được hướng dẫn theo khả năng phục hồi thực tế, tránh tạo retry đồng loạt.

## 32. Monitoring theo RED/USE: biết đang chờ ở đâu

Một dashboard chẩn đoán slow dependency cần kết hợp nhiều lớp:

| Nhóm | Metric nên quan sát | Dấu hiệu |
|---|---|---|
| HTTP RED | Request rate, 5xx ratio, p95/p99 latency | Người dùng bị ảnh hưởng |
| Tomcat threads | Busy/current/max threads, executor queue | Servlet worker gần cạn |
| Tomcat connections | Current/active connections, rejection/backlog | Socket tích lũy |
| JVM | CPU, heap, GC pause, live threads, FD | Tài nguyên container cạn |
| JDBC pool | Active, idle, pending, borrow timeouts | Tắc ở connection pool |
| HTTP client | Pending acquire, in-flight, connect/read timeouts | Downstream chậm/không phục vụ |
| Resilience | Retry attempts, bulkhead rejects, breaker open duration | Cơ chế bảo vệ hoạt động |
| Database | Query/lock latency, active transactions, max connections | Nguyên nhân bên trong DB |
| Proxy | 502/503/504, upstream response time, retries | Biên ngoài gặp lỗi |

Một dấu hiệu điển hình:

```text
http p95 latency ↑
Tomcat busy threads ↑
CPU tương đối thấp
JDBC pool pending ↑
DB lock wait ↑
```

Tổ hợp này gợi ý request **đang chờ I/O hoặc lock** hơn là thiếu CPU. Tăng JVM CPU limit hoặc `maxThreads` không nhất thiết giúp ích; cần xem transaction/SQL/lock và pool sizing.

## 33. Ánh xạ timeout thành metric và log dễ chẩn đoán

Một lỗi chung `java.net.SocketTimeoutException` không đủ để điều tra nếu không biết thao tác nào, dependency nào, timeout loại gì và request đang còn budget bao nhiêu.

Nên phát log structured:

```json
{
  "timestamp": "2026-11-28T08:10:12.345Z",
  "level": "WARN",
  "service": "orders-web",
  "request_id": "req-71a9",
  "dependency": "payment",
  "operation": "create-payment",
  "failure_type": "response_timeout",
  "duration_ms": 405,
  "budget_remaining_ms": 120,
  "retry_attempt": 1,
  "breaker_state": "CLOSED"
}
```

Giá trị chỉ là ví dụ; không đưa credentials, token, request body nhạy cảm, SQL parameters hoặc URL có secrets vào log.

Metrics tags cần có **cardinality thấp**:

- `dependency=payment`.
- `operation=create_payment`.
- `outcome=timeout/error/success/rejected`.
- `timeout_type=connect/read/pool/query/deadline`.

Không dùng request ID, order ID, full URL, user email hoặc exception message làm metric tag. Các định danh giàu chi tiết có thể nằm trong logs/traces có kiểm soát và retention thích hợp.

## 34. Tracing: xác định bước nào dùng hết deadline

Distributed tracing giúp chia request 1 giây thành các spans:

```text
HTTP POST /orders                     1000 ms budget
  ├─ authentication                   35 ms
  ├─ JDBC pool borrow                 90 ms
  ├─ SQL stock reservation           180 ms
  ├─ HTTP payment call               410 ms  ← near timeout
  └─ serialization / response         45 ms

Tổng observed: 760 ms
Remaining ≈ 240 ms
```

Trong failure case, span có thể ghi kết quả như `DEADLINE_EXCEEDED`, `timeout` hoặc exception type theo tracing library. Tracing có sampling, nên không phải mọi request đều được ghi đầy đủ.

Quan trọng:

- Dùng **trace context** theo hệ thống đã triển khai, không tự ghi lại headers nhạy cảm.
- Span duration không tự khẳng định downstream side effect đã rollback.
- Span chờ connection pool và span thực thi SQL nên tách nếu khả thi.
- Trong async Servlet/reactive code, phải propagation context qua executor/callback đúng cách.
- Clock giữa các service có thể lệch, nên duration local thường đáng tin hơn so sánh timestamp tuyệt đối giữa JVM.

Tracing bổ sung cho metrics/logs, không thay thế timeout policy.

## 35. Failure mode: client timeout nhưng Tomcat vẫn làm việc

Một trình tự thường gặp:

1. Client đặt timeout 2 giây.
2. Reverse proxy đợi tối đa 5 giây.
3. Tomcat gọi downstream không có overall deadline.
4. Client bỏ cuộc sau 2 giây.
5. Tomcat vẫn giữ worker/connection trong nhiều giây nữa.
6. Client retry request, tạo thêm việc ở Tomcat.
7. Connection pool hoặc bulkhead cạn.

Để khắc phục:

- Đặt **application deadline ngắn hơn hoặc có quan hệ rõ với SLA client**.
- Dùng client-side cancellation khi có thể.
- Propagate cancellation tới các bước còn chạy.
- Kiểm tra `response.isCommitted()` và lifecycle trước khi ghi kết quả.
- Chặn duplicate side effects bằng idempotency.
- Monitor `client disconnects`, request age và công việc tiếp tục sau deadline.
- Hạn chế concurrency và queue, trả lỗi sớm nếu request không còn đủ budget.

Đừng đặt toàn bộ trách nhiệm lên reverse proxy. Proxy đóng connection không bảo đảm Java thread đang chờ database tự dừng.

## 36. Failure mode: request timeout nhưng database còn giữ lock

Ví dụ:

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat
    participant P as JDBC pool
    participant D as Database
    C->>T: POST /orders
    T->>P: getConnection()
    P-->>T: Connection
    T->>D: UPDATE inventory (giữ lock)
    D->>D: Chờ lock / query chậm
    Note over T: Deadline phía app hết
    T-->>C: Timeout response
    D-->>T: Kết quả/cancel đến muộn
```

Nếu connection/transaction không được close/rollback, các request khác có thể bị chặn liên tiếp.

Các bước phòng vệ:

1. Dùng `try-with-resources` để trả Connection về pool.
2. Đảm bảo transaction manager rollback theo exception/timeout policy.
3. Có database-level lock/statement timeout tương ứng.
4. Quan sát DB active transactions, locks, wait events và pool pending.
5. Tách network calls khỏi transaction DB dài nếu kiến trúc cho phép.
6. Phân biệt `SQLException` sau cancel với trạng thái nghiệp vụ đã commit.
7. Diễn tập DB restart/slow query trên staging, không tạo lock cố ý trên production.

Một JDBC query timeout **không thay thế** transaction deadline hay DB-side lock timeout; các tầng khác nhau có trách nhiệm khác nhau.

## 37. Failure mode: retry storm sau sự cố ngắn

Giả sử 1.000 client cùng nhận 503 rồi retry ngay lập tức. Nếu mỗi client thử ba lần không delay, dependency nhận 3.000 lời gọi trong một khoảng rất ngắn, thường đúng lúc nó đang phục hồi.

```text
T=0s:  1000 client requests
T=1s:  1000 retries đồng loạt
T=2s:  1000 retries đồng loạt
       → overload kéo dài
```

Biện pháp:

- Exponential backoff với jitter ở client/SDK.
- Retry budget và maximum attempts có kiểm soát.
- Tránh retry cùng một thao tác ở mọi tầng proxy, service A/B và SDK.
- Rate limiting theo user/service, bulkhead và circuit breaker.
- Ưu tiên phục hồi (recovery probes/half-open) trước khi mở lại toàn bộ tải.
- Khi cần phân phối công việc, dùng queue có giới hạn, DLQ và idempotent consumers.
- Theo dõi `retry_attempts_total`, `request_attempts_per_original_request` và downstream saturation.

Nếu nghiệp vụ cho phép, trả kết quả “đã tiếp nhận, đang xử lý” qua một protocol bất đồng bộ có job ID có thể an toàn hơn giữ HTTP request 30 giây chờ side effect.

## 38. Khi nào dùng 202 Accepted và xử lý bất đồng bộ?

Có những công việc vốn mất nhiều giây/phút như xuất báo cáo lớn, gửi email hàng loạt hoặc tính toán batch. Cố xử lý hết trong một HTTP request dễ bị timeout tại client, proxy và Tomcat.

Một mô hình khác:

```mermaid
flowchart LR
    CLIENT["Client"]
    API["Tomcat API"]
    QUEUE["Durable bounded work queue"]
    WORKER["Background worker"]
    STORE["Job status store"]
    CLIENT -->|"POST /exports"| API
    API -->|"202 + jobId"| CLIENT
    API --> QUEUE --> WORKER --> STORE
    CLIENT -->|"GET /exports/{id}"| API
    API --> STORE
```

Yêu cầu thiết kế:

- API trả `202 Accepted` sau khi công việc được **durably accepted**, không chỉ sau khi thêm vào một unbounded in-memory queue.
- Có job ID, trạng thái, hết hạn, quyền truy cập và idempotency.
- Queue có capacity, retry/backoff và DLQ theo policy.
- Worker có timeout/deadline riêng cho các bước downstream.
- Không tiết lộ kết quả job của tenant khác.
- Có cơ chế hủy/reconciliation phù hợp với tính chất công việc.

Đây không phải giải pháp mặc định cho một API đọc dữ liệu cần trả tức thì; chọn mô hình theo trải nghiệm người dùng và business contract.

## 39. Load test có kiểm soát: đo thời gian chờ và bão hòa

Để đánh giá timeout policy, cần thử cả **latency bình thường**, **slow dependency**, **hard failure** và **phục hồi**.

Ma trận thử nghiệm:

| Kịch bản | Mô phỏng ở staging | Cần quan sát |
|---|---|---|
| Bình thường | Dependency p95 ở mức baseline | Throughput, latency, pool idle |
| Slow response | Thêm 300–2000 ms delay | p95, timeout ratio, thread busy |
| Hard timeout | Dependency không phản hồi trong deadline | Fail fast, cleanup, breaker |
| Connection refused | Upstream port không listen | Connect errors và retries |
| DNS fail | Tên dịch vụ không phân giải được | DNS/connect failure semantics |
| Pool exhausted | Giới hạn concurrency nhỏ trên staging | Borrow wait, rejection |
| DB lock | Transaction test giữ lock có kiểm soát | Query timeout/rollback |
| Burst | Tăng RPS trong thời gian ngắn | Bounded queue/load shedding |
| Proxy timeout | Upstream delay dài hơn proxy policy | HTTP 504, backend cancellation |
| Client disconnect | Client đóng socket khi đang chờ | Work cleanup và logging |
| Recovery | Bỏ delay sau sự cố | Circuit breaker HALF_OPEN → CLOSED |

Không chạy kịch bản DB lock, network chaos, timeout ồ ạt hoặc tải cao trên production/shared environment khi chưa có phê duyệt rõ và rollback.

## 40. Các chỉ số SLO và lựa chọn ngưỡng

Một nhóm kỹ thuật có thể đặt SLO, ví dụ:

```text
99% GET /catalog hoàn tất dưới 500 ms trong 30 ngày
99.5% POST /orders nhận phản hồi hợp lệ dưới 1200 ms
5xx ratio dưới 0.5% trong cửa sổ đánh giá
```

Đây chỉ là **ví dụ SLO**. Giá trị thực tế phải dựa vào hành vi người dùng, giới hạn network, dependency latency và business contract.

Cần phân biệt:

- **Latency SLO** đo trải nghiệm tại một điểm quan sát cụ thể, thường edge/client.
- **Dependency timeout** là quyết định kỹ thuật nằm bên trong request.
- **Availability** có thể vẫn bị ảnh hưởng khi server trả 200 nhưng dữ liệu bị thiếu/không đúng.
- **Error budget** dùng để quyết định mức độ chấp nhận rủi ro thay đổi, không phải “được quyền bỏ qua” lỗi.
- **Apdex/p95/p99** có tính chất khác nhau; p99 có thể nhiễu khi số request trong cửa sổ nhỏ.

Đặt alert dựa trên tác động người dùng và xu hướng, không page chỉ vì một lần `SocketTimeoutException` khi downstream thỉnh thoảng chậm.

## 41. Runbook điều tra production khi downstream chậm

Khi tỷ lệ 504 và thời gian xử lý tăng:

1. **Xác nhận tác động:** route, khách hàng/tenant, thời gian bắt đầu, vùng/instance bị ảnh hưởng.
2. **Xác định tầng trả lỗi:** client, LB, Nginx, Tomcat hay dependency.
3. **Đối chiếu thời gian:** proxy upstream duration, HTTP p95, JDBC/HTTP client duration và request deadline.
4. **Đo saturation:** Tomcat busy threads, current connections, executor queue, heap/GC, file descriptors.
5. **Xem pool:** JDBC active/pending, HTTP pending acquisition, bulkhead rejected.
6. **Xem downstream:** error/timeout rate, database query/lock waits, saturation và thay đổi gần đây.
7. **Đánh giá retry:** attempts/request, retry storm, circuit breaker state, rate limiting.
8. **Kiểm tra cancellation:** khi client timeout, backend còn giữ transaction/thread không.
9. **Giảm tác động:** load shedding, bật fallback đã được phê duyệt, ngừng feature phụ, drain node hoặc rollback deployment nếu phù hợp.
10. **Giữ chứng cứ:** structured logs, correlation IDs, thread dumps/metrics có kiểm soát; không log credentials.
11. **Kiểm tra phục hồi:** latency/5xx giảm, queue tiêu thoát, pool cân bằng, breaker đóng ổn định.
12. **Postmortem:** sửa budget/queue/SQL/resilience policy, thêm cảnh báo và test hồi quy.

**Không tự tăng toàn bộ timeout và maxThreads trong lúc sự cố** nếu chưa biết bottleneck. Tăng timeout có thể giữ tài nguyên lâu hơn và làm sự cố kéo dài.

## 42. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Hướng chẩn đoán |
|---|---|---|
| Proxy trả 504 sau đúng 60s | `proxy_read_timeout`/LB timeout hoặc giá trị mặc định | Log proxy, timeout giữa các lần đọc, thời gian backend |
| Tomcat trả response rất chậm nhưng CPU thấp | Request chờ I/O/lock/connection | Thread dump, JDBC pending, downstream latency |
| Tăng `connectionTimeout` không giải quyết request chậm | Thuộc tính chỉ kiểm soát một pha đọc HTTP | Đặt timeout trong app và downstream |
| Hikari báo timeout mượn connection | Pool hết connection, DB chậm hoặc leak | Active/pending/max, slow SQL, transaction |
| JDBC `setQueryTimeout` nhưng query vẫn lâu | Driver cancel không tức thì, lock/network semantics | DB query/statement timeout, driver docs |
| HTTP client connect timeout ít khi xuất hiện | Reused connection hoặc lỗi ở read/pool acquisition | Pool metrics, request/response timeout |
| Servlet async response 504 nhưng task vẫn chạy | Không propagate cancellation | Async lifecycle, future cancel, client API |
| 502 khi dependency restart | Upstream connection reset/invalid response | Proxy logs, backend health, keepalive |
| 503 sau khi bulkhead đầy | Admission control đang bảo vệ capacity | Rejected/in-flight metrics và SLO |
| 429 tăng cùng client retries | Rate limit và retry policy không khớp | Retry-After, jitter, budget |
| DB locks kéo dài dù client rời đi | Transaction không rollback/cancel đúng | DB active sessions, JDBC lifecycle |
| p95 tăng sau nâng maxThreads | Downstream bị dồn thêm tải | Pool/DB metrics và throughput |
| Circuit breaker flap OPEN/CLOSED | Ngưỡng/sample quá nhỏ hoặc probes quá dày | Window, minimum calls, half-open |
| Kết quả payment bị nhân đôi sau timeout | Retry non-idempotent operation | Idempotency key, reconciliation |
| Chỉ một Tomcat node chậm | Pool config/GC/connection leak/route lệch | Per-node dashboard, recent deploy |
| Cả cluster chậm khi DB lỗi | Chưa có bulkhead/fail fast, retry storm | Thread/pool states, dependency errors |
| HTTP access log còn 200 nhưng user báo lỗi | Client timeout trước khi backend hoàn tất | Edge/client logs, request duration |
| Cấu hình timeout có nhưng không hiệu lực | Sai thư viện/config scope hoặc unit | Runtime config, active HTTP client factory |

Một triệu chứng có thể nhiều nguyên nhân. Không dựa chỉ vào HTTP status để kết luận request đã/đang thực thi tới bước nào; cần correlation theo request ID, span và logs của từng tầng.

## 43. Bài thực hành: chẩn đoán dependency bị chậm trên Tomcat staging

**Mục tiêu:** chứng minh các timeout được đặt đúng tầng, có ranh giới concurrency và request không giữ tài nguyên quá mức khi dependency chậm.

### Chuẩn bị

- Một ứng dụng Servlet/Spring Boot staging chạy trên Tomcat.
- Một dependency giả lập có thể trả sau 50 ms, 500 ms, 3 giây hoặc không phản hồi theo test case.
- Một API demo `/pricing` gọi dependency qua HTTP client có timeout.
- Nếu cần, một PostgreSQL/DB staging hoặc fake DB đủ để mô phỏng pool wait.
- Dashboard cho HTTP p95, Tomcat busy threads, HTTP client timeout và bulkhead state.
- Proxy staging có timeout riêng và không public backend.
- Quyền thực hiện load test trong phạm vi staging đã được cho phép.

### Thực hiện

1. Gọi dependency nhanh 50 ms, ghi baseline về response time và error rate.
2. Đặt HTTP connect timeout và request timeout trong client; kiểm tra giá trị hiệu dụng.
3. Giả lập delay 3 giây, gửi request tới Tomcat và xác minh fail fast trước app deadline.
4. So sánh log/status ở edge, Tomcat và downstream để biết tầng nào quyết định timeout.
5. Thử một request HTTP/1.1 tới Tomcat có request line chậm để phân biệt `connectionTimeout` với business timeout (trong phòng lab được phép).
6. Dùng concurrent traffic tăng dần, quan sát busy threads và pool saturation.
7. Đặt semaphore bulkhead nhỏ, xác minh request vượt capacity được từ chối có kiểm soát.
8. Bật circuit breaker với ngưỡng phù hợp trong staging, quan sát CLOSED → OPEN → HALF_OPEN → CLOSED.
9. Bật retry với budget nhỏ, đo tổng attempts/request; thêm jitter để tránh burst đồng loạt.
10. Thử client disconnect trước deadline và quan sát backend cancellation/cleanup.
11. Thử kết quả downstream đến muộn; xác minh không ghi response thứ hai và không duplicate side effect.
12. Mô phỏng JDBC pool wait/slow query và tách acquisition timeout khỏi query timeout.
13. Khôi phục dependency, đo thời gian queue tiêu thoát và mức trở lại baseline.
14. Kiểm tra logs không lộ tokens/credentials, metrics không dùng dynamic request IDs làm tags.
15. Khôi phục cấu hình trước lab, lưu báo cáo giá trị timeout, đường đi và kết quả.

### Kết quả mong đợi

- Request chậm thất bại trong **ngân sách xác định**, không chờ vô hạn.
- Tài nguyên được giới hạn, queue không tăng không kiểm soát.
- Bulkhead/circuit breaker từ chối có mục đích và tự phục hồi theo policy.
- Lời gọi không idempotent không bị retry gây side effect trùng.
- Không nhầm proxy timeout với query timeout hoặc Connector timeout.
- Có thể xác định bottleneck bằng metrics/traces/logs trong một lần điều tra.

## 44. Checklist production: timeout và bảo vệ khi dependency chậm

- [ ] Đã vẽ sơ đồ request path: client → proxy → Tomcat → DB/HTTP dependencies.
- [ ] Đã phân biệt connect, read, pool acquire, SQL, transaction, Servlet async và overall deadline.
- [ ] Không coi Tomcat `connectionTimeout` là giới hạn tổng Servlet processing.
- [ ] Có application deadline theo SLO và remaining budget cho từng bước.
- [ ] Timeout bên ngoài và bên trong tương thích, có margin cho lỗi được trả có kiểm soát.
- [ ] HTTP client có connect/request/read/pool wait policy đúng theo thư viện đang dùng.
- [ ] JDBC pool có giới hạn acquisition, max size và query/transaction timeout phù hợp.
- [ ] Không giữ DB transaction mở khi chờ HTTP dependency dài nếu có thể tránh.
- [ ] Có DB-side statement/lock/idle timeout khi hệ quản trị hỗ trợ và cần thiết.
- [ ] Mọi connection/statement được đóng; xử lý rollback/cancellation rõ ràng.
- [ ] Servlet async không spawn unbounded threads/queues; AsyncContext timeout không bị hiểu nhầm là hủy downstream.
- [ ] Có bounded concurrency và bounded pending queue; request hết budget được loại sớm.
- [ ] Bulkhead tách các dependency hoặc workload có mức tin cậy/capacity khác nhau.
- [ ] Circuit breaker có failure/slow threshold, minimum sample và half-open probes hợp lý.
- [ ] Retry có max attempts, exponential backoff + jitter và retry budget toàn hệ thống.
- [ ] Không retry thao tác ghi không idempotent khi kết quả commit chưa rõ.
- [ ] Fallback có hợp đồng nghiệp vụ/bảo mật, không cho phép auth/payment “thành công giả”.
- [ ] Rate limit/load shedding trả status phù hợp và client hiểu Retry-After khi cần.
- [ ] Proxy timeout và Tomcat response behavior đã được test cùng nhau.
- [ ] Timeout/hủy request không bị nhầm với việc downstream side effects đã rollback.
- [ ] Có monitoring HTTP RED, Tomcat worker/connection, JDBC/HTTP pool, retries, breaker và queue.
- [ ] Metrics tags có cardinality thấp; log/traces có request ID nhưng không ghi secrets.
- [ ] Có phân tích capacity toàn cluster, không chỉ giới hạn của một Tomcat node.
- [ ] Đã kiểm thử slow dependency, connect fail, DB lock, pool exhaustion, client disconnect và recovery.
- [ ] Có canary/rollback và runbook xử lý khi latency/5xx/504 tăng.
- [ ] Thay đổi timeout/resilience policy được review như thay đổi ảnh hưởng SLO và correctness.
- [ ] Kết quả kiểm thử chứng minh hệ thống **fail fast có kiểm soát**, thay vì chỉ tăng thời gian chờ.

**Timeout hiệu quả là một ngân sách thời gian xuyên suốt, không phải một giá trị đơn lẻ trong `server.xml`.** Khi dependency chậm, Tomcat cần giới hạn bao lâu một request được chờ, bao nhiêu kết nối/thread được phép bị giữ, công việc nào có thể hủy, retry nào có thể gây side effect trùng và lúc nào phải trả lỗi sớm. Kết hợp **deadline, timeout theo đúng tầng, bounded concurrency, bulkhead, circuit breaker, retry idempotent và quan sát tài nguyên** giúp ngăn một sự cố DB/API lan thành sự cố toàn bộ servlet container và duy trì khả năng phục vụ cho những chức năng còn khỏe mạnh.
