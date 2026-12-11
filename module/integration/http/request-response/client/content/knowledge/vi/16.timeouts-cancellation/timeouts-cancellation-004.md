# Phân bổ deadline xuyên nhiều lời gọi và nhiều lần thử

## 1. Vấn đề: mỗi HTTP call đều có timeout nhưng toàn tác vụ vẫn quá hạn

Bài thuộc chương **Timeout và hủy** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Trong ứng dụng tích hợp dịch vụ, thiết kế HTTP client tin cậy bao gồm URI, header, HTTP method, phản hồi, xác thực, timeout, retry, connection pooling, quan sát và kiểm thử lỗi mạng bất thường. Bài này tập trung vào **phân bổ ngân sách thời gian của một yêu cầu nghiệp vụ cho nhiều lời gọi HTTP, kể cả các lần thử lại (retry)**.

Giả sử API `GET /checkout/preview` phải trả trong **1.500 ms** và cần:

1. Gọi Identity API để xác minh người dùng.
2. Gọi Inventory API để kiểm tra tồn kho.
3. Gọi Pricing API để tính giá.
4. Kết hợp dữ liệu và trả kết quả cho client.

Mỗi HTTP client đều có `readTimeout = 1.000 ms`. Nếu tuần tự thực hiện ba lời gọi và có thêm retry, toàn bộ API có thể tốn **nhiều giây**, dù không có một timeout riêng lẻ nào bị vi phạm. Đây là lỗi **timeout cục bộ không phản ánh deadline tổng**.

Sau bài học, bạn có thể:

- Phân biệt connect timeout, pool-acquire timeout, response/read timeout, **per-attempt timeout**, **overall deadline** và **retry budget**.
- Tính **thời gian còn lại** bằng đồng hồ monotonic, truyền deadline qua các tầng gọi dịch vụ và dừng sớm khi không đủ ngân sách.
- Phân bổ thời gian cho chuỗi phụ thuộc **tuần tự** và **song song**, bao gồm backoff và các lần thử lại.
- Áp dụng trong JDK `HttpClient` đồng bộ, Spring `RestClient`/Apache HttpClient 5 và Spring `WebClient`/Reactor.
- Xử lý cancellation/interrupt, HTTP 429/503, socket timeout và các POST có tác dụng phụ mà không retry thiếu kiểm soát.
- Viết test có đồng hồ giả lập, server chậm, lỗi giữa response body, kiểm tra SLA và số attempts thực tế.

**Phạm vi ví dụ:** Java 17+, Spring Framework 6.x và Reactor 3.x khi nhắc tới Spring. Timeout và cancellation của HTTP transport phụ thuộc phiên bản; ví dụ minh họa cơ chế và cần kiểm thử với dependency thực tế.

## 2. Khái niệm cần tách rạch ròi

| Giới hạn | Áp dụng vào đâu? | Không bảo đảm |
|---|---|---|
| **Pool acquire / connection request timeout** | Thời gian request chờ mượn socket từ connection pool. | Không giới hạn thời gian upstream xử lý hoặc trả body. |
| **Connect timeout** | Mở kết nối TCP mới tới server/proxy. | Không bao phủ đầy đủ mọi giai đoạn DNS/TLS trong mọi client, hoặc request dùng socket cũ. |
| **Response/read timeout** | Chờ response hoặc I/O theo semantics của transport. | Không phải deadline toàn tác vụ qua mọi chunk, mọi attempt và backoff. |
| **Per-attempt timeout** | Giới hạn **một lần thử** gọi upstream, gồm các pha được implementation áp dụng. | Không hạn chế tổng các lần thử nếu không có outer deadline. |
| **Overall deadline** | Thời điểm muộn nhất mà **cả thao tác nghiệp vụ** còn được phép chạy. | Không tự hủy socket/backend nếu chỉ ghi nhận timestamp. |
| **Retry budget** | Giới hạn attempts, tổng thời gian và/hoặc lượng retry được phép. | Không biến một POST thiếu idempotency thành an toàn. |
| **Safety margin / reserve** | Chừa thời gian parse, xử lý, gửi response, cleanup và các độ trễ không dự kiến. | Không thay thế việc đo latency thật. |

**Timeout** thường được cấu hình dưới dạng khoảng thời gian cho **một giai đoạn**. **Deadline** là thời điểm cuối cùng mà thao tác **toàn cục** còn được phép hoàn thành, ví dụ “từ bây giờ không quá 1.500 ms”. Một deadline phải giảm dần khi công việc chạy; không được làm mới lại ở mỗi tầng.

Điều kiện cơ bản:

```text
remaining = max(0, overall_deadline - now)
allowance_for_next_step = min(step_cap, remaining - safety_margin)

Nếu allowance_for_next_step <= 0: dừng sớm, không gửi HTTP call mới.
```

**Không cộng nhiều timeout độc lập để kỳ vọng tổng latency tự bị chặn.** Khi có retry, tổng thời gian gần đúng của một dependency có thể gồm:

```text
total_dependency_time
  = Σ(attempt_duration_i)
  + Σ(backoff_duration_i)
  + local_processing_time
```

Nếu thực hiện nhiều dependency tuần tự, tổng thời gian còn cộng thêm thời gian của từng dependency. Nếu chạy song song, latency thường chịu ảnh hưởng của **nhánh chậm nhất** (critical path), nhưng tài nguyên và số request đồng thời tăng.

## 3. Ví dụ phân bổ deadline cho một chuỗi nghiệp vụ

Cho SLO end-to-end **1.500 ms** tính từ lúc handler bắt đầu thực thi. Chừa **150 ms** để kết hợp kết quả, ghi trace, serialize và trả response; còn tối đa **1.350 ms** cho các HTTP dependencies.

Một đề xuất ngân sách ban đầu:

| Bước | Mức trần thử nghiệm | Phụ thuộc |
|---|---:|---|
| Identity API | 300 ms | Phải hoàn tất trước bước tiếp. |
| Inventory API | 500 ms | Có thể gọi song song với Pricing sau Identity. |
| Pricing API | 600 ms | Có thể gọi song song với Inventory sau Identity. |
| Tổng reserve cuối | 150 ms | Xử lý kết quả và phản hồi. |

Nếu Identity thực tế mất 220 ms, hai lời gọi Inventory/Pricing bắt đầu song song và nhánh chậm hơn mất 540 ms, tổng đường găng xấp xỉ `220 + 540 + 150 = 910 ms`, chưa kể queue/scheduling. Không lấy `220 + 500 + 600 + 150` để ước tính latency song song.

Nếu Identity mất 800 ms do retry, còn **700 ms** đến deadline tổng; sau khi chừa 150 ms, phần dành cho Inventory và Pricing chỉ còn **550 ms**. Một cấu hình bất biến `Pricing readTimeout = 600 ms` lúc này đã **lớn hơn ngân sách còn lại**. Tầng điều phối phải truyền thời gian còn lại để giới hạn các bước sau.

```mermaid
flowchart TD
    A[Request inbound: deadline 1500 ms] --> B[Identity]
    B --> C{Còn đủ thời gian sau reserve?}
    C -->|Không| X[Fail fast / timeout hợp đồng]
    C -->|Có| D[Inventory]
    C -->|Có| E[Pricing]
    D --> F[Join kết quả]
    E --> F
    F --> G{Còn deadline?}
    G -->|Có| H[Trả response]
    G -->|Không| X
```

Điều quan trọng là **một deadline gốc** đi qua cả chuỗi; không tạo lại `Duration.ofMillis(1500)` mỗi khi gọi một dependency.

### 3.1. Ngân sách cố định, động và dựa trên mức ưu tiên

Ba cách hay gặp:

- **Phân bổ cố định:** Identity tối đa 300 ms, Inventory 500 ms, Pricing 600 ms. Dễ hiểu nhưng có thể lãng phí thời gian khi một bước hoàn thành sớm hoặc buộc thất bại khi bước cần nhiều hơn.
- **Phân bổ động:** Mỗi bước nhận `min(per-step cap, remaining - reserve)`. Cách này thích nghi với tiến độ thực tế và dễ tránh vượt deadline.
- **Phân bổ theo ưu tiên:** Bước bắt buộc nhận ngân sách trước; bước tùy chọn dùng phần còn lại và có thể bị bỏ qua hoặc trả dữ liệu cache đã chấp nhận theo hợp đồng.

Không có cách chia 30%/40%/30% đúng cho mọi API. Hãy dựa vào p95/p99 latency, tỷ lệ lỗi, mục tiêu kinh doanh và độ dài đường găng; có thể điều chỉnh ngân sách theo loại request, không chỉ theo tên service.

## 4. Dùng đồng hồ monotonic để tính remaining

Đối với deadline **trong cùng một JVM**, dùng `System.nanoTime()` để đo thời gian trôi qua: nó là đồng hồ monotonic dành cho khoảng thời gian, không phụ thuộc việc chỉnh đồng hồ hệ thống (NTP/time zone). **Không dùng `System.currentTimeMillis()` để liên tục trừ thời gian nội bộ**, vì wall clock có thể nhảy.

Một utility Java đơn giản:

```java
import java.time.Duration;

public final class Deadline {
    private final long startedAtNanos;
    private final long budgetNanos;

    private Deadline(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        // Duration quá lớn có thể gây ArithmeticException: chủ động
        // giới hạn ngân sách ở tầng cấu hình, ví dụ vài giây/phút.
        this.budgetNanos = budget.toNanos();
        this.startedAtNanos = System.nanoTime();
    }

    public static Deadline after(Duration budget) {
        return new Deadline(budget);
    }

    public Duration remaining() {
        long elapsed = System.nanoTime() - startedAtNanos;
        long nanosLeft = budgetNanos - Math.max(0L, elapsed);
        return Duration.ofNanos(Math.max(0L, nanosLeft));
    }

    public boolean expired() {
        return remaining().isZero();
    }

    public Duration allowance(Duration perAttemptCap,
                              Duration reserve) {
        if (perAttemptCap.isZero() || perAttemptCap.isNegative()
                || reserve.isNegative()) {
            throw new IllegalArgumentException("Invalid time budget");
        }

        long usable = remaining().toNanos() - reserve.toNanos();
        if (usable <= 0L) {
            throw new DeadlineExceededException();
        }

        return Duration.ofNanos(
                Math.min(usable, perAttemptCap.toNanos()));
    }

    public static final class DeadlineExceededException
            extends RuntimeException {
        public DeadlineExceededException() {
            super("Operation deadline exhausted");
        }
    }
}
```

**Các giả định của đoạn code:**

1. Ngân sách thực tế được giới hạn trong khoảng nhỏ hơn rất nhiều so với giới hạn phép trừ `nanoTime` (ví dụ mili giây đến vài phút).
2. `remaining()` được tính **lại khi cần**, không cache vào một `Duration` dùng mãi.
3. `allowance()` giảm phần reserve trước khi cấp budget cho attempt; nếu không đủ, **ném lỗi trước khi mở HTTP call**.
4. Deadline này có phạm vi **trong một tiến trình**. Không serialize `System.nanoTime()` rồi gửi sang JVM khác: mốc `nanoTime` giữa hai process không có ý nghĩa tuyệt đối chung.
5. Với ứng dụng có deadline nhận từ caller, phải lấy **min** giữa hạn của caller và hạn tối đa của service; không cho input từ bên ngoài kéo dài thời hạn mà hệ thống cho phép.

### 4.1. Tránh làm mới ngân sách trong từng helper

**Sai:**

```java
String loadInventory() {
    Deadline attempt = Deadline.after(Duration.ofMillis(800));
    // Tạo deadline mới tại mỗi lần gọi, kể cả lần retry thứ ba.
    return callInventory(attempt);
}
```

**Đúng về ý tưởng:**

```java
public CheckoutView loadCheckout(String orderId) {
    Deadline deadline = Deadline.after(Duration.ofMillis(1500));

    User user = identityClient.getUser(orderId, deadline);
    Stock stock = inventoryClient.getStock(orderId, deadline);
    Price price = pricingClient.getPrice(orderId, deadline);

    // Deadline vẫn là cùng một object, không reset.
    if (deadline.expired()) {
        throw new Deadline.DeadlineExceededException();
    }
    return new CheckoutView(user, stock, price);
}
```

Các kiểu `CheckoutView`/`User`/`Stock`/`Price` và gateway là ví dụ cấu trúc nghiệp vụ; mỗi gateway cần tính lại `remaining` và giới hạn I/O. Đoạn này gọi tuần tự để minh họa **cùng một deadline**, không yêu cầu phải triển khai ba call tuần tự nếu có thể song song.

## 5. Ngân sách cho một dependency có retry

Một retry policy tối thiểu cần ba tham số độc lập:

1. **`maxAttempts`**: số lần thử tính **cả attempt đầu**.
2. **`perAttemptCap`**: giới hạn cho một attempt để lỗi chậm không ăn hết toàn bộ thời gian ngay lần đầu.
3. **`overallDeadline`**: không attempt/backoff nào được chạy quá thời gian còn lại của toàn bộ nghiệp vụ.

Cần thêm **backoff** (thường exponential + jitter), **retryable predicate**, reserve và kiểm soát concurrency.

```mermaid
flowchart TD
    A[Đã nhận một deadline từ caller] --> B{Deadline còn + đủ reserve?}
    B -->|Không| X[Kết thúc do deadline]
    B -->|Có| C[Tính per-attempt budget]
    C --> D[Gửi HTTP request]
    D --> E{Kết quả}
    E -->|Thành công| F[Trả kết quả]
    E -->|Không thể retry| G[Trả lỗi gốc]
    E -->|Tạm thời| H{Còn attempts và ngân sách backoff?}
    H -->|Không| G
    H -->|Có| I[Sleep/backoff có giới hạn]
    I --> B
```

### 5.1. Ví dụ tính ngân sách minh họa

Deadline tổng còn **900 ms**, reserve cuối **100 ms**, mỗi attempt tối đa **350 ms**, đã dùng một attempt thất bại sau 280 ms:

```text
Lúc bắt đầu:
  remaining = 900 ms
  usable = 900 - 100 = 800 ms
  attempt-1 cap = min(350, 800) = 350 ms

Sau attempt-1 thực tế mất 280 ms:
  remaining = 620 ms
  usable = 520 ms

Nếu backoff = 80 ms:
  sau backoff remaining xấp xỉ 540 ms
  usable = 440 ms
  attempt-2 cap = min(350, 440) = 350 ms

Nếu attempt-2 mất 350 ms:
  remaining xấp xỉ 190 ms
  usable = 90 ms
  attempt-3 phải bị giảm xuống <= 90 ms,
  hoặc không gửi nếu min-attempt budget được đặt > 90 ms.
```

**Không đẩy cả 900 ms cho mỗi attempt.** Tầng retry phải hỏi lại deadline sau mỗi response/lỗi và sau mỗi backoff. Với hệ thống có p99 latency lớn, một attempt quá ngắn có thể làm tăng tải retry và giảm tỷ lệ thành công; việc chọn cap phải dựa trên phân phối latency và lịch sử.

### 5.2. Cân nhắc thời gian backoff trước khi retry

Trước khi ngủ, nên kiểm tra:

```text
remaining_after_failure
  > desired_backoff + minimum_useful_attempt_time + final_reserve
```

Nếu không thỏa, dừng retry. Khi đủ thời gian, backoff vẫn phải **có thể hủy** nếu caller bị cancel/interrupt. Không đợi nguyên một `Retry-After` lớn hơn deadline. Nếu không còn thời gian tạo ra một attempt có ý nghĩa, trả lỗi/timeout theo hợp đồng thay vì cố làm một request rất ngắn chỉ để đủ số attempts.

### 5.3. Phân biệt "có thể retry" và "nên retry"

| Tình huống | Retry về mặt transport? | Điều kiện nghiệp vụ |
|---|---|---|
| GET nhận HTTP 429/503 | Có thể | `Retry-After` phù hợp, còn deadline, có backoff/jitter. |
| GET connect refused/reset trước response | Có thể | Lỗi tạm thời, còn attempts và ngân sách. |
| HTTP 400/401/403 | Thông thường không | Lỗi input/permission cần sửa; không retry mù quáng. |
| TLS certificate/hostname sai | Không | Sửa cấu hình trust/TLS; retry không khắc phục. |
| POST tạo thanh toán mất response | Không mặc định | Có idempotency key do server thực thi hoặc tra cứu/đối soát. |
| Caller đã cancel/interrupt | Không | Dừng ngay, không bắt lỗi rồi âm thầm gửi tiếp. |

**Một HTTP call không nhận response không cho biết chắc upstream chưa xử lý request.** Ngay cả khi client tự timeout và hủy socket, server có thể đã commit giao dịch. Retry là quyết định nghiệp vụ, không phải tác động tự động của việc còn budget.

## 6. JDK HttpClient: đặt timeout theo remaining cho từng attempt

JDK `java.net.http.HttpClient` cung cấp `connectTimeout` khi tạo client và `HttpRequest.Builder.timeout(Duration)` ở từng request. Với `send(..., BodyHandlers.ofString())`, body được nhận vào `String` trước khi trả `HttpResponse<String>`. Có thể xây request mới cho mỗi attempt với timeout được tính tại thời điểm gửi.

Ví dụ **GET idempotent** minh họa retry khi HTTP 503/429:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class InventoryClient {
    private final HttpClient client;
    private final URI baseUri;

    public InventoryClient(URI baseUri) {
        this.baseUri = baseUri;
        this.client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    public String readStock(Deadline deadline)
            throws IOException, InterruptedException {

        IOException lastFailure = null;
        final int maxAttempts = 3;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            // Dành 100 ms cho bước xử lý sau khi nhận kết quả.
            Duration budget = deadline.allowance(
                    Duration.ofMillis(450),
                    Duration.ofMillis(100));

            HttpRequest request = HttpRequest.newBuilder(
                            baseUri.resolve("/stock"))
                    .timeout(budget)
                    .header("Accept", "application/json")
                    .GET()
                    .build();

            try {
                HttpResponse<String> response = client.send(
                        request, HttpResponse.BodyHandlers.ofString());

                int status = response.statusCode();
                if (status == 200) {
                    return response.body();
                }
                if (status != 429 && status != 503) {
                    throw new IOException(
                            "Non-retryable HTTP status: " + status);
                }

                lastFailure = new IOException(
                        "Retryable HTTP status: " + status);
            } catch (HttpTimeoutException e) {
                lastFailure = e;
            }

            if (attempt == maxAttempts) {
                break;
            }

            // Backoff minh họa, có jitter; production còn cần
            // giới hạn concurrency và đọc Retry-After khi phù hợp.
            long backoffMillis = (long) (70 * attempt)
                    + ThreadLocalRandom.current().nextLong(30, 71);

            long leftMillis = deadline.remaining().toMillis();
            long minUsefulAttempt = 120;
            long finalReserve = 100;

            if (leftMillis <= backoffMillis
                    + minUsefulAttempt + finalReserve) {
                break;
            }
            Thread.sleep(backoffMillis);
        }

        throw lastFailure != null
                ? lastFailure
                : new IOException("No successful attempt");
    }
}
```

**Giới hạn cố ý của ví dụ:**

- Mã chỉ tự retry **HTTP 429, 503 và `HttpTimeoutException`**; các `IOException` khác từ `send()` được truyền ra ngay, không tự retry. Đây là chính sách hẹp có thể điều chỉnh sau khi phân loại lỗi/semantics thực.
- `Thread.sleep()` có thể ném `InterruptedException`, và `client.send()` cũng có thể ném exception đó. Ví dụ **truyền tiếp** để caller xử lý cancellation; không tiếp tục retry sau interrupt.
- `HttpRequest.timeout(...)` được tính lại cho mỗi attempt. `connectTimeout` của client không nên lớn hơn budget per-attempt trong các hệ thống cần giới hạn chặt; nếu đã có kết nối reuse, connect timeout có thể không được áp dụng.
- `baseUri.resolve("/stock")` là URL minh họa và cố ý không ghép input tùy ý. Nếu có path/query từ người dùng, phải encode/validate và kiểm soát host để tránh SSRF, rò credentials.
- `ofString()` phù hợp response nhỏ. Với stream/file lớn, cần tính deadline cho **toàn bộ việc tiêu thụ body**, đóng stream và hạn chế bytes, không chỉ đợi `send()` trả headers.
- Nếu cần retry 429 theo `Retry-After`, phải đọc và parse header an toàn rồi chỉ ngủ khi còn deadline. Không giả định một response 429 có thể retry vô hạn hoặc không có phí tài nguyên.

### 6.1. Lỗi mạng sau khi đã nhận headers

Với `BodyHandlers.ofInputStream()`, `send()` có thể trả sớm sau headers trong khi body vẫn đang được tải. Khi đó timeout/request budget gắn với `send` **không nên được coi là deadline cho toàn bộ vòng đọc InputStream phía caller**. Cần kiểm soát thời gian đến byte cuối, số bytes, hủy/đóng stream khi hết hạn.

Tương tự, với `HttpResponse.BodyHandlers.ofPublisher()`, kết quả HTTP response có thể xuất hiện trước khi publisher báo `onComplete`. Chỉ coi thao tác hoàn tất khi publisher thực sự hoàn tất hoặc đã hủy/đóng đúng lifecycle.

### 6.2. Không coi `CompletableFuture.orTimeout` là huỷ HTTP socket chắc chắn

`HttpClient.sendAsync` trả `CompletableFuture<HttpResponse<T>>`. `orTimeout(...)` tác động lên trạng thái hoàn thành của future; **không phải bảo đảm request HTTP bên dưới đã bị hủy hoặc server rollback**.

Nếu ứng dụng dùng `sendAsync`, phải thiết kế **cancellation propagation** tới future gốc (ví dụ gọi `cancel(true)` khi hết deadline) và kiểm tra khả năng dừng I/O của JDK client. `cancel(true)` yêu cầu hủy ở phía client theo hợp đồng tương ứng nhưng **không bảo đảm backend đã ngừng xử lý**. Không fire-and-forget một future không còn người đợi.

## 7. Spring RestClient và Apache HttpClient 5: timeout từng tầng

Spring `RestClient` là facade đồng bộ. Khi dùng `HttpComponentsClientHttpRequestFactory` và Apache HttpClient 5 Classic, có thể cấu hình pool acquire/connect/response timeout ở transport; **deadline tổng vẫn do gateway/ứng dụng sở hữu**.

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

var manager = PoolingHttpClientConnectionManagerBuilder.create()
        .setMaxConnTotal(100)
        .setMaxConnPerRoute(20)
        .setDefaultConnectionConfig(ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(2))
                .build())
        .build();

var requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(4))
        .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .disableAutomaticRetries()
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://partner.example.com")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apacheClient))
        .build();

// Trong ứng dụng Spring, tạo apacheClient như bean có destroyMethod="close"
// và dùng lại qua các request; không tạo hay đóng pool trên từng HTTP call.
```

**Quan trọng:** Ví dụ xây dựng transport. Các timeout 1/2/4 giây **không đồng nghĩa** với deadline toàn nghiệp vụ 4 giây; nhiều HTTP calls và retry vẫn có thể vượt tổng deadline. Khi gateway nhận `Deadline`, cần áp dụng per-attempt budget ở ranh giới thích hợp. Với một `CloseableHttpClient` dùng chung, thay `RequestConfig` mặc định toàn cục mỗi request là không an toàn. Có thể cấu hình request-specific context/client options theo API phiên bản, hoặc tạo client/policy theo upstream; phải kiểm thử hiệu lực timeout và không để customizer ghi đè factory.

**Lưu ý lifecycle:** Spring bean `CloseableHttpClient` cần được đóng khi shutdown. `RestClient` blocking không tự cung cấp khả năng hủy toàn bộ I/O bất chấp tình huống; interrupt hoặc executor cancellation còn phụ thuộc transport. Nếu cần deadline cứng, phải kết hợp timeout của network stack với cơ chế đóng/hủy được hỗ trợ, không chỉ `Future.get(timeout)` rồi bỏ rơi thread vẫn đang chờ.

### 7.1. Không nhầm timeout chờ pool với upstream chậm

Một request có thể hết `connectionRequestTimeout` vì connection pool đã bị 20 request khác giữ ở trạng thái leased. Nó **không chứng minh upstream đã xử lý chậm 1 giây**, và retry ngay có thể làm pool tắc hơn.

Đo `leased`, `available`, `pending`, latency và số call đồng thời. Đặt concurrency limit/bulkhead theo đối tác và phân loại pool saturation khác với HTTP 503/504 của upstream.

## 8. Spring WebClient: deadline toàn pipeline và timeout từng attempt

Với Spring `WebClient`, cách tự nhiên để đặt deadline là cấu thành một `Mono`/`Flux` và dùng Reactor `timeout` ở **phạm vi toàn tác vụ**. `retryWhen` có thể tạo subscription mới và gửi lại HTTP request; cần đặt đúng thứ tự operator.

### 8.1. Timeout ngoài retry để bao trùm cả các lần thử

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<String> result = webClient.get()
        .uri("/items/{id}", itemId)
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
                .filter(error -> {
                    if (error instanceof WebClientResponseException response) {
                        int status = response.getStatusCode().value();
                        return status == 429 || status == 503;
                    }
                    return false;
                }))
        .timeout(Duration.ofSeconds(2));
```

`Retry.backoff(2, ...)` cho phép **2 retries sau lần đầu** (tối đa 3 HTTP attempts). `timeout(2s)` nằm **sau** `retryWhen` để giới hạn cả lần đầu, các lần thử lại và backoff. Khi timeout xảy ra, upstream được hủy theo Reactive Streams; điều đó **không có nghĩa server ngừng xử lý**.

Nếu viết ngược:

```java
bodyMono.timeout(Duration.ofSeconds(2)).retryWhen(retrySpec);
```

thì per-attempt timeout có thể được phát hiện rồi **retry lại**, khiến tổng chain kéo dài hơn 2 giây. Trong thiết kế có thể dùng **cả hai tầng**: một timeout mỗi attempt nhỏ hơn và một deadline tổng bao ngoài. Đừng dùng một operator để giả định nó tự bao phủ cả hai phạm vi.

### 8.2. Giữ một deadline qua hai dependency song song

Giả sử Inventory và Pricing độc lập sau khi đã xác minh user. Có thể chạy song song:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

public Mono<CheckoutView> loadCheckout(String id) {
    return Mono.defer(() -> {
        Deadline deadline = Deadline.after(Duration.ofMillis(1500));

        Mono<Inventory> inventory = inventoryGateway.get(id, deadline);
        Mono<Pricing> pricing = pricingGateway.get(id, deadline);

        return Mono.zip(inventory, pricing)
                .map(tuple -> new CheckoutView(tuple.getT1(),
                                               tuple.getT2()))
                .timeout(deadline.remaining());
    });
}
```

Mã giả định gateway trả `Mono<Inventory>` và `Mono<Pricing>`. `Mono.defer` tạo deadline khi **subscribe**, không phải lúc tạo bean hay khai báo publisher. Hai nhánh dùng **cùng deadline** và được chạy song song qua `zip`. Nếu một nhánh lỗi, `zip` thường hủy nhánh còn lại đang chạy; server của nhánh bị hủy vẫn có thể đã nhận request.

Tuy nhiên, phiên bản trên dùng `.timeout(deadline.remaining())` ở thời điểm dựng chuỗi bên trong `defer`, đủ để giới hạn thời gian subscription tổng ở biên này nhưng chưa chừa reserve xử lý/serialize response và chưa áp per-attempt budget bên trong gateway. Ở production, chọn một **reserve** rõ ràng và cho mỗi gateway tính lại `allowance` khi **mỗi attempt thực sự bắt đầu**.

### 8.3. Budget được tính lại khi subscribe mỗi attempt

Ý tưởng cơ bản cho một gateway reactive:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<String> inventoryWithDeadline(Deadline deadline, String id) {
    return Mono.defer(() -> {
        Duration attemptBudget = deadline.allowance(
                Duration.ofMillis(450),
                Duration.ofMillis(100));

        return webClient.get()
                .uri("/inventory/{id}", id)
                .retrieve()
                .bodyToMono(String.class)
                .timeout(attemptBudget);
    })
    .retryWhen(Retry.backoff(1, Duration.ofMillis(80))
            .filter(this::retryable));
}
```

`Mono.defer` khiến `deadline.allowance(...)` được tính lại **ở từng subscription**, kể cả khi retry. Method `retryable(Throwable)` ở đây là predicate do ứng dụng tự cài đặt, phải loại `DeadlineExceededException`, lỗi TLS không thể phục hồi, lỗi validation và các trường hợp không an toàn; không tự retry mọi `TimeoutException`.

**Phần còn cần ở tầng điều phối:** Đặt outer timeout theo remaining của deadline, cân nhắc backoff trước khi retry, tránh attempt quá ngắn và áp dụng giới hạn concurrency. Ví dụ `retryWhen` ở đây chưa có chính sách `Retry-After` hay ngân sách tập trung nhiều upstream, do đó chỉ là minh họa cơ chế recalculation.

### 8.4. Cancellation khi deadline hết

Trong Reactor, `timeout` hủy publisher upstream rồi gửi `TimeoutException` xuống downstream. Operator `doFinally` đặt trước `timeout` có thể quan sát `SignalType.CANCEL`; operator sau `timeout` có thể thấy `ON_ERROR`. Cancellation lan theo chain được compose đúng, **không lan sang subscription độc lập do code tự gọi `subscribe()`**.

Dùng `WebClient` theo kiểu:

```java
return webClient.get()
        .uri("/inventory/{id}", id)
        .retrieve()
        .bodyToMono(String.class)
        .timeout(deadline.remaining());
```

Không gọi `subscribe()` tùy tiện trong WebFlux controller hoặc filter: điều đó tạo công việc HTTP mồ côi, có thể tiếp tục sau khi caller đã hủy. Đối với response streaming và pooled `DataBuffer`, cần xử lý release/cleanup đúng vòng đời, đặc biệt khi một download bị hủy giữa chừng.

## 9. Truyền deadline giữa các service: relative budget hay absolute timestamp?

Deadline còn có thể phải đi qua nhiều microservices:

```mermaid
sequenceDiagram
    participant A as API Gateway
    participant B as Order Service
    participant C as Inventory Service
    participant D as Pricing Service
    A->>B: HTTP request + remaining budget
    Note over B: min(local policy, incoming budget)
    B->>C: HTTP request + remaining budget mới
    C-->>B: Stock hoặc timeout
    B->>D: HTTP request + remaining budget mới
    D-->>B: Price hoặc timeout
    B-->>A: Response nếu còn deadline
```

Có hai cách phổ biến:

| Cách truyền | Ưu điểm | Rủi ro |
|---|---|---|
| **Remaining duration** (ví dụ header `X-Request-Timeout-Ms: 850`) | Không cần đồng bộ wall clock giữa tiến trình | Thời gian transit làm giá trị cũ đi; mỗi hop phải trừ overhead và không được reset lên mức cũ. |
| **Absolute wall-clock deadline** (timestamp epoch milliseconds) | Nhiều hop có thể cùng nhìn một mốc thời gian | Clock skew/NTP adjustment; service phải giới hạn input và chừa skew margin. |

Trong cùng JVM, `System.nanoTime()` là lựa chọn cho elapsed time. Nhưng **không gửi giá trị `System.nanoTime()` qua HTTP** vì nó không là timestamp có chung origin giữa các tiến trình.

### 9.1. Một header tương đối nên được xử lý như thế nào?

Giả sử Order Service nhận:

```text
X-Request-Timeout-Ms: 850
```

Nó nên:

1. Parse chỉ một giá trị dạng số hợp lệ trong phạm vi cho phép; thiếu, âm, quá lớn hoặc có ký tự bất thường phải bị từ chối/áp default rõ ràng.
2. Lấy `min(incomingBudget, localPolicyMax)` và chừa safety margin; **không cho caller kéo dài deadline**.
3. Tạo deadline monotonic **mới ở service nhận** với budget đã được clamp.
4. Trước mỗi downstream call, truyền **remaining hiện tại**, không truyền lại 850 ms ban đầu.
5. Cân nhắc độ trễ mạng, proxy queue và overhead tại ranh giới hop; relative header không cho deadline xuyên tiến trình chính xác tuyệt đối như một clock thống nhất.

Chỉ thêm custom header là chưa đủ để có propagation tự động: HTTP client phải dùng giá trị đó khi cấu hình timeout/cancellation, và mỗi upstream phải thực sự tôn trọng nó.

### 9.2. Không tin deadline từ bên ngoài một cách vô điều kiện

Một request inbound không được tin cậy có thể gửi `X-Request-Timeout-Ms: 999999999` để buộc hệ thống giữ connection và resources rất lâu. Luôn clamp theo **giới hạn cục bộ**, xác thực caller khi cần và không biến deadline/remaining thành một quyền được dùng tài nguyên vô hạn.

Nếu không có hợp đồng deadline propagation giữa service, ghi rõ “không có hỗ trợ downstream budget”, sử dụng timeout cục bộ theo chính sách; đừng dựa vào assumption rằng mọi hop đều tự hiểu header do bạn định nghĩa.

## 10. Khi chỉ còn ít thời gian: fail fast, degradation hay hedging?

Không phải mọi workflow phải thử gọi đủ các dependency khi đã gần hết deadline. Một policy vận hành có thể có ba nhánh:

- **Fail fast:** dừng ngay nếu `remaining <= reserve + minimumUsefulAttempt`; trả lỗi/timeout theo hợp đồng, tránh tăng tải upstream không có cơ hội hoàn thành.
- **Graceful degradation:** bỏ qua thông tin không bắt buộc (ví dụ một gợi ý giá) hoặc trả cache có giới hạn tuổi khi hợp đồng cho phép, nhưng phải ghi rõ dữ liệu stale/partial thay vì âm thầm báo kết quả đầy đủ.
- **Hedged requests:** gửi thêm một yêu cầu tương đương tới replica khác khi một attempt quá chậm để giảm tail latency, nhưng **tăng tải**, tiêu tốn budget và chỉ phù hợp thao tác có thể lặp an toàn; không áp dụng mặc định cho POST có side effect.

Hedging khác retry tuần tự. Hai requests có thể cùng đang chạy; cancellation của request thua không rollback công việc phía server. Cần quota và sampling/threshold rõ ràng, không tự kích hoạt hedging khi upstream đã quá tải.

### 10.1. Phân bổ dựa trên đường găng thay vì chia đều

Một workflow có hai nhánh độc lập Inventory và Pricing thì thời gian của cả nhóm gần bằng nhánh chậm nhất, cộng overhead. Nếu áp cùng timeout quá ngắn cho cả hai, cả nhóm có thể thất bại vì nhánh Pricing thường dài hơn.

Một policy tốt có thể:

- Inventory cap 350 ms, Pricing cap 600 ms, cùng outer deadline 900 ms.
- Giảm budget của cả hai nếu Identity trước đó chạy chậm.
- Không dành thời gian retry riêng cho mỗi nhánh mà bỏ qua deadline chung.
- Khi một nhánh thất bại không phục hồi, hủy nhánh kia nếu kết quả không còn hữu ích.
- Nếu Pricing có cache và hợp đồng cho phép stale, dùng fallback tường minh thay vì kéo dài toàn tác vụ.

Đo p95/p99 **theo từng dependency và theo đường găng**, không chỉ trung bình mỗi HTTP call.

## 11. Retry budget còn là giới hạn về tải

Deadline chỉ khống chế thời gian của một thao tác, nhưng nếu hàng nghìn requests cùng gặp HTTP 503 và cùng retry, hệ thống vẫn có thể tạo **retry storm**. Cần thêm:

- **Max attempts** cho một operation; đếm số lần **HTTP thực sự được gửi**, không chỉ số lần gateway method được gọi.
- **Exponential backoff + jitter** để không tất cả clients retry cùng lúc.
- **Rate limiting / retry token budget** theo upstream để giới hạn tổng retry qua nhiều requests.
- **Circuit breaker** để dừng sớm khi upstream đang lỗi liên tục; không thay thế deadline.
- **Bulkhead/concurrency limit** để request đang chờ pool hoặc downstream không chiếm vô hạn thread/socket.
- **Respect `Retry-After`** khi còn deadline; nếu header quá lớn thì ngừng retry thay vì chờ quá SLO.

Ví dụ một GET được phép tối đa 3 attempts nhưng deadline còn 120 ms, trong khi backoff tiếp theo 200 ms. Retry thứ ba **không nên xảy ra** dù quota attempts còn. **Attempts là trần, không phải mục tiêu phải dùng hết.**

### 11.1. Tránh retry chồng tầng

Trong chuỗi:

```text
OrderService
  -> resilience layer retries
  -> Spring HTTP client
  -> Apache/Feign internal retry
  -> upstream
```

nếu mỗi tầng thử ba lần, số outbound requests có thể lớn hơn kế hoạch. Chọn **một tầng sở hữu chính sách retry**, tắt/cấu hình rõ retry nội bộ transport, ghi lại attempt count và kiểm thử bằng server đếm request thực nhận.

`Connection reset` từ socket stale cũng phải được phân loại cẩn thận; một transport có thể tự retry GET trước khi lớp trên thấy exception. Đừng tăng max attempts ở tầng ứng dụng chỉ vì một số request bị reset sau idle mà chưa kiểm tra hành vi nội bộ.

## 12. Cancellation: deadline hết thì phải dừng công việc hữu ích

Một deadline hết mà code vẫn tiếp tục gửi requests hoặc retry thì chỉ tạo thêm tải vô ích. Cách dừng phụ thuộc mô hình thực thi:

| Mô hình | Cách quản lý hủy thường gặp | Giới hạn thực tế |
|---|---|---|
| JDK `HttpClient.send()` blocking | Thread interruption, timeout của request, đóng body stream khi cần | `InterruptedException` không chứng minh backend dừng xử lý. |
| `sendAsync()` + `CompletableFuture` | Cancel original future và kiểm tra trạng thái completion | Future timeout đơn thuần không đảm bảo socket/server bị hủy. |
| Spring `RestClient`/`RestTemplate` blocking | Timeouts của request factory, interruption và executor theo transport | `Future.get(timeout)` có thể hết hạn trong khi task HTTP còn chạy. |
| Spring `WebClient`/Reactor | `timeout`, cancellation của subscription, cleanup theo lifecycle | Cancel không rollback và không buộc server dừng side effect. |

Khi hủy, phải:

1. Ngừng retry và mọi bước phụ thuộc sau đó.
2. Giải phóng HTTP response body/stream; nếu download dở thì đóng output và xóa file tạm.
3. Ghi metric outcome như `deadline_exceeded`, `cancelled` hoặc `upstream_timeout` với phân loại rõ.
4. Giữ nguyên tín hiệu hủy ở tầng gọi và không dùng `catch (Exception)` rộng rồi chuyển thành một HTTP retry.
5. Đảm bảo caller nhận một phản hồi phù hợp hợp đồng nếu kết nối vẫn còn; khi client đã disconnect, không cố ghi response bằng mọi giá.

**Hủy không phải rollback.** Nếu request là POST tạo thanh toán, phải có idempotency/reconciliation để xử lý tình huống timeout sau khi server commit.

### 12.1. InterruptedException trong Java blocking

Nếu thread đang chờ `send()` hoặc `Thread.sleep()` bị interrupt, phương thức có thể ném `InterruptedException`. Nếu API có thể khai báo `throws InterruptedException`, nên truyền lên. Nếu bắt rồi chuyển sang unchecked exception, phải **khôi phục interrupt flag** để lớp trên thấy tín hiệu:

```java
try {
    HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());
    return response.body();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("HTTP call interrupted", e);
}
```

Không tiếp tục retry sau khi interrupt. Trong môi trường dùng thread pool/virtual thread, interruption vẫn không phải bảo đảm mọi socket đóng ngay hoặc server dừng xử lý.

## 13. Observability cho deadline và retry

Các metric/log/traces nên cho thấy **deadline thực tế đã được dùng như thế nào**, không chỉ có status cuối:

| Dữ liệu | Ý nghĩa |
|---|---|
| `overall_budget_ms` và `remaining_ms` tại mỗi dependency | Nhìn rõ khi một upstream tiêu quá nhiều ngân sách. |
| `attempt_number`, `max_attempts`, `retry_reason` | Phân biệt request thực hiện lại vì 503, 429, reset hay timeout. |
| `backoff_ms` và `retry_after_ms` | Biết thời gian nằm ngoài HTTP exchange. |
| Pool pending/leased, connection acquire timeout | Phát hiện tắc nghẽn tài nguyên cục bộ. |
| Connect, response/read timeout, TLS failure | Phân loại lỗi I/O theo giai đoạn. |
| p50/p95/p99 của từng upstream và whole operation | Đo đường găng và SLO tổng. |
| `cancelled`, `deadline_exceeded`, `success`, `http_error` | Không gộp mọi kết thúc thành “HTTP 500”. |
| Số byte gửi/nhận và thời gian đến byte cuối | Phát hiện response streaming chậm, body bị cắt. |
| Correlation/trace ID và route template | Nối các calls, tránh dùng user ID/raw URL làm metric labels. |

**Quan sát deadline nên đo bằng monotonic time trong JVM.** Dùng wall clock cho timestamp log nhưng không dùng nó làm nguồn duy nhất để tính remaining vì NTP điều chỉnh có thể gây lệch. Với tracing xuyên process, gắn correlation/trace metadata theo công cụ quan sát và chỉ truyền deadline theo hợp đồng được kiểm soát.

Không ghi Authorization, cookie, request body nhạy cảm, raw URL chứa secret hoặc metadata tenant không được phép. Số attempts và trạng thái HTTP là đủ cho nhiều cảnh báo mà không cần log payload.

## 14. Kiểm thử: không chỉ assert timeout xảy ra

### 14.1. Unit test cho Deadline với đồng hồ giả

`Deadline` trong ví dụ trên dùng trực tiếp `System.nanoTime()`; để test **quyết định ngân sách** không lệ thuộc `Thread.sleep`, nên trừu tượng đồng hồ monotonic:

```java
import java.time.Duration;
import java.util.function.LongSupplier;

final class TestableDeadline {
    private final LongSupplier nanos;
    private final long begin;
    private final long budget;

    TestableDeadline(LongSupplier nanos, Duration budget) {
        this.nanos = nanos;
        this.begin = nanos.getAsLong();
        this.budget = budget.toNanos();
    }

    long remainingNanos() {
        long elapsed = nanos.getAsLong() - begin;
        return Math.max(0L, budget - Math.max(0L, elapsed));
    }
}
```

Trong test, dùng `AtomicLong fakeClock` và tăng giá trị theo ý muốn, không cần đợi thời gian thật:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong fakeClock = new AtomicLong(1_000_000L);
TestableDeadline deadline = new TestableDeadline(
        fakeClock::get, Duration.ofMillis(1000));

assert deadline.remainingNanos() == 1_000_000_000L;

fakeClock.addAndGet(Duration.ofMillis(400).toNanos());
assert deadline.remainingNanos() == 600_000_000L;

fakeClock.addAndGet(Duration.ofMillis(700).toNanos());
assert deadline.remainingNanos() == 0L;
```

`assert` ở đây minh họa ý tưởng; trong JUnit dùng assertion API thực tế, tránh phụ thuộc Java assertions chỉ hoạt động khi bật `-ea`. Unit test cần kiểm tra cả budget âm/rỗng, overflow, reserve lớn hơn remaining và không phát call mới sau deadline.

### 14.2. Test Reactor bằng thời gian ảo

`reactor-test` có `StepVerifier.withVirtualTime` để kiểm tra timeout/backoff mà không chờ giây thật. Khi dùng virtual time, **tạo publisher bên trong supplier** để scheduler ảo được cài đúng thời điểm:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import java.util.concurrent.TimeoutException;

StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofSeconds(10))
                .timeout(Duration.ofSeconds(2)))
        .thenAwait(Duration.ofSeconds(2))
        .expectError(TimeoutException.class)
        .verify();
```

Đây là test semantics `timeout` của Reactor, **không chứng minh socket timeout/cancellation của Reactor Netty**. Network test vẫn cần dùng connector thật.

### 14.3. Ma trận network integration test

Dùng WireMock, MockWebServer, local HTTP server hoặc proxy điều khiển fault (ví dụ Toxiproxy) để tạo độ trễ theo từng giai đoạn và đếm request thực nhận:

| Kịch bản | Điều phải xác minh |
|---|---|
| A nhanh, B/C chạy song song | Tổng latency theo đường găng, không cộng tất cả timeout cố định. |
| A tiêu gần hết deadline | B/C nhận ngân sách còn lại nhỏ hơn hoặc fail fast; không reset lên deadline gốc. |
| GET trả 503 rồi 200 | Số attempts đúng, backoff nằm trong deadline, status được phân loại. |
| GET trả `Retry-After` dài hơn remaining | Không chờ rồi retry vượt SLO. |
| Server chậm kết nối | Connect timeout được đo riêng; DNS/TLS cũng được quan sát khi phù hợp. |
| Pool bão hòa | Acquire timeout không bị nhầm với upstream 503; thêm retry không làm tắc hơn. |
| Response chậm mỗi chunk | Deadline tổng giới hạn đến byte cuối, không chỉ headers. |
| Response bị ngắt giữa body | Không trả file/JSON dở thành thành công; cleanup. |
| POST commit rồi mất response | Không retry gây duplicate nếu thiếu idempotency; đối soát được. |
| Caller cancel giữa backoff | Không có attempt mới sau hủy; timeout/cancel metrics đúng. |
| Đồng hồ wall clock bị điều chỉnh | Deadline tính bằng monotonic clock không bị nhảy theo giờ hệ thống. |
| Downstream không hỗ trợ deadline header | Vẫn có timeout cục bộ; không giả định propagation đã hoạt động. |
| Hàng trăm requests cùng 503 | Jitter/bulkhead hạn chế retry storm, đo tổng traffic upstream. |

**Cách xác minh chính xác:** Ngoài việc assert exception/HTTP status, đo timestamps đầu/cuối của toàn request, số calls tại từng dependency, cấu hình timeout thực tế của HTTP transport, số connections còn leased và trạng thái cleanup. Nhiều test chỉ chứng minh `per-attempt timeout` mà chưa chứng minh **deadline end-to-end**.

## 15. Bài thực hành: Checkout có ba dependencies và retry budget

**Đề bài:** Spring Boot cung cấp `POST /checkout/preview` với SLO **1.500 ms**. Sau khi xác thực Identity, hệ thống gọi Inventory và Pricing song song. Inventory thỉnh thoảng trả 503; Pricing có thể chậm 600 ms. Yêu cầu không log token, không gây retry storm, không vượt deadline và có thể dùng JDK HttpClient hoặc WebClient theo kiến trúc.

Hãy thực hiện:

1. Tạo `Deadline` monotonic với tổng budget 1.500 ms và reserve 150 ms; truyền cùng deadline qua các gateway.
2. Dựng phương án sequential và parallel, giải thích đường găng và số connection/thread cần dùng.
3. Mỗi HTTP call lấy `min(perAttemptCap, remaining - reserve)`; khi không đủ budget thì fail fast.
4. Retry chỉ những lỗi tạm thời được cho phép cho GET/operation idempotent; tối đa ba attempts gồm lần đầu, backoff có jitter, tôn trọng `Retry-After`.
5. Khi outer deadline hết, hủy nguồn HTTP theo cơ chế phù hợp (interrupt, `CompletableFuture.cancel` hoặc Reactor subscription cancellation), đóng body/stream và dọn file tạm nếu có.
6. Nếu thay `POST /checkout/preview` bằng `POST /payments` gây side effect, chứng minh vì sao không retry mù quáng và thiết kế idempotency key/reconciliation phía server.
7. Truyền deadline qua một hop HTTP khác bằng header remaining budget đã validate/clamp; downstream không được nhận lại nguyên ngân sách 1.500 ms.
8. Test bằng đồng hồ giả và server local: Identity dùng hết 1.100 ms, Inventory trả 503 hai lần, Pricing gửi body nhỏ giọt, caller cancel giữa backoff.
9. Thu thập metric remaining, attempt count, backoff, timeout per stage, latency p95/p99 và trạng thái hủy; xác minh requests không tiếp tục sau deadline.

**Tiêu chí đạt:** Tất cả downstream calls dùng cùng một ngân sách giảm dần; retry dừng khi không đủ thời gian; nhánh song song có cancellation/cleanup; server có thể đã xử lý POST được đối soát; tổng latency quan sát đáp ứng deadline trong phạm vi hủy mà client kiểm soát, không chỉ từng timeout riêng lẻ.

## 16. Sai lầm thường gặp và tổng kết

- **“Mỗi HTTP call timeout 1 giây là toàn API timeout 1 giây.”** Sai: tuần tự/retry có thể cộng nhiều lần.
- **Tạo `Deadline.after(1s)` trong mỗi attempt.** Sai: làm mới ngân sách ở retry, có thể kéo dài vô hạn.
- **Dùng `System.currentTimeMillis()` để đo elapsed liên tục.** Sai: NTP/clock adjustment có thể làm thời gian đi ngược.
- **Truyền `System.nanoTime()` qua HTTP.** Sai: mốc này không có origin dùng chung giữa tiến trình.
- **Dùng mỗi connect/read timeout mà bỏ pool wait/TLS/body/retry.** Sai: tổng thời gian có thể dài hơn.
- **Retry mọi 503 hoặc `IOException` mà không kiểm tra idempotency.** Sai: có thể nhân tác dụng phụ và tải.
- **Còn attempts là phải dùng hết.** Sai: attempts là trần, deadline còn lại mới quyết định có nên retry.
- **`CompletableFuture.orTimeout()` chắc chắn hủy socket.** Sai: phải nối cancellation tới nguồn và kiểm tra transport.
- **Reactor `timeout` làm server rollback.** Sai: server có thể đã commit trước khi client cancel.
- **Bỏ qua phần reserve để trả response.** Sai: upstream hoàn tất ngay sát deadline có thể khiến gateway không còn thời gian xử lý.
- **Lấy deadline inbound bất kỳ làm quyền sử dụng tài nguyên.** Sai: phải validate, clamp theo policy cục bộ và xác thực caller.
- **Retry ở Feign, Apache và Resilience4j cùng lúc.** Sai: số attempts thực tế có thể nhân lên, gây retry storm.
- **Chỉ test một HTTP timeout và khẳng định SLA được bảo đảm.** Sai: phải test toàn pipeline, số attempts và cleanup.

**Ghi nhớ:** Deadline là **ngân sách thời gian chung, giảm dần**, được truyền xuyên các lời gọi và mọi lần retry. Mỗi attempt chỉ lấy một phần còn lại, có reserve cho việc kết thúc và gửi response. Với nhánh song song, đo critical path; với nhánh tuần tự, đo tổng thời gian. Timeout và cancellation của HTTP client chỉ là cơ chế thực thi; sự an toàn đến từ idempotency, retry policy, phân bổ deadline, quản lý tài nguyên và kiểm thử thật.

**Câu hỏi tự kiểm tra:** Vì sao ba lời gọi đều có `readTimeout=1s` vẫn có thể khiến API mất trên 3 giây? Khi attempt đầu dùng 500 ms trong budget tổng 1.000 ms, attempt sau được cấp ngân sách thế nào? Tại sao `System.nanoTime()` phù hợp trong JVM nhưng không thể gửi trực tiếp sang service khác? Khi `WebClient.timeout` hủy request POST đang chờ response, server có chắc chưa commit không? Vì sao một `Retry-After: 5` không nên được chờ nếu deadline chỉ còn 300 ms?
