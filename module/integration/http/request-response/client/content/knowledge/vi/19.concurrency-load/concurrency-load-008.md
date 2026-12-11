# Truyền ngữ cảnh theo thread, Reactor Context và callback

## 1. Bài toán: HTTP call thành công nhưng log, trace hoặc quyền lại sai

Một dịch vụ Đặt hàng nhận đồng thời hàng trăm request. Mỗi request có mã tương quan (`correlationId`), tenant, thông tin xác thực và thời hạn xử lý (`deadline`). Service gọi Inventory qua HTTP để kiểm tra tồn kho. Trong request đồng bộ đơn giản, log hiển thị đúng:

```text
[http-nio-8080-exec-3] cid=req-71 tenant=shop-a GET /orders
[http-nio-8080-exec-3] cid=req-71 tenant=shop-a GET inventory
```

Khi chuyển một bước sang `CompletableFuture.supplyAsync`, callback của JDK HttpClient hoặc `WebClient.flatMap`, thông tin có thể mất hoặc — nguy hiểm hơn — **mang giá trị của request khác**:

```text
[http-nio-8080-exec-3] cid=req-71 tenant=shop-a start
[ForkJoinPool.commonPool-worker-2] cid=null   tenant=null  inventory callback
[reactor-http-nio-4]        cid=req-62 tenant=shop-b decode response (!)
```

Đây có thể không phải lỗi HTTP transport. Request URI, header và response body vẫn đúng; lỗi nằm ở **context propagation**: dữ liệu gắn với một *logical operation* bị giữ trong một thread, trong khi phần việc tiếp theo chạy trên thread/callback/subscription khác.

Bài thuộc chương **Đồng thời và tải** của module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**. Module hướng đến HTTP client tin cậy từ URI/header/phương thức/response và xác thực tới timeout, retry, quản lý kết nối, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường bằng JDK HttpClient, Spring RestClient/WebClient và các stack phù hợp.

Sau bài học, bạn có thể:

1. Phân biệt **ngữ cảnh theo thread**, **Reactor Context** và **ngữ cảnh cần capture/restore trong callback**.
2. Giữ MDC và correlation ID đúng khi sử dụng thread pool, `CompletableFuture`, JDK HttpClient `sendAsync` hoặc OkHttp callbacks.
3. Dùng `contextWrite`, `deferContextual`, `ContextView` và `transformDeferred` trong WebClient/Reactor.
4. Hiểu giới hạn của automatic context propagation và Micrometer Context Propagation.
5. Phân tách **trace context**, **security principal**, **tenant**, **deadline** và dữ liệu nhạy cảm; không tự tin tưởng headers bên ngoài.
6. Thiết kế cleanup, cancellation, retry và logging an toàn dưới tải cao.
7. Kiểm thử được **ngữ cảnh đúng request, không rò xuyên request, không mất khi đổi thread**.

> **Phiên bản:** Ví dụ dùng Java 17+, SLF4J/MDC, Spring Framework 6.x/Spring Boot 3.x, Reactor 3.5+ và JDK HttpClient. Micrometer Context Propagation, Reactor Hooks và Spring Security có API/cấu hình khác nhau theo version. Các đoạn mã là các phần của ứng dụng minh họa; khi ghép thành dự án, cần khóa BOM tương thích và xác nhận instrumentation đã bật. Không tự suy rằng mọi framework tự truyền mọi `ThreadLocal`.

## 2. “Context” gồm những gì, và có nên truyền tất cả không?

Context không phải một túi dữ liệu chung được phép sao chép vô hạn. Mỗi loại có **nguồn gốc, vòng đời, tính nhạy cảm và nơi tiêu thụ** khác nhau:

| Thông tin | Mục đích | Nơi nên lưu/truyền | Rủi ro |
| --- | --- | --- | --- |
| `correlationId` | Liên kết log của cùng logical request | Structured log, MDC tại ranh giới thread, header theo contract | Thiếu/trùng giữa request, cardinality cao |
| Trace/span context | Quan sát call graph phân tán | Tracing `Context`/instrumentation; W3C Trace Context | Tạo span rời rạc, parent sai |
| Tenant ID | Chọn scope dữ liệu/quota/route | Context đã xác thực hoặc **tham số rõ ràng** | Trộn dữ liệu giữa tenant |
| User principal/quyền | Quyết định truy cập | Security framework + validation ở mỗi trust boundary | Mạo danh nếu tin headers ngoài |
| Deadline còn lại | Chặn tác vụ hết hạn, giới hạn retry | Một `Deadline`/request options rõ ràng | Reset timeout ở mỗi callback |
| Locale | Định dạng đầu ra/ngôn ngữ | Request context rõ ràng, framework locale context nếu phù hợp | Định dạng sai user |
| Baggage | Metadata theo trace được phép truyền | Tracing baggage có whitelist | Lộ PII/secret qua header |
| Transaction/DB session | Gắn với transaction đang chạy | Transaction manager, ranh giới async được kiểm soát | Không hợp lệ khi chuyển thread, leak transaction |
| Auth token/API key | Xác thực downstream | Credential provider/request interceptor có scope | Rò sang tenant hoặc host khác |

**Nguyên tắc:** phân biệt **context để quan sát** với **nguồn dữ liệu dùng ra quyết định bảo mật/nghiệp vụ**. Một `X-Tenant-Id` do Internet client tự gửi không nên được coi là tenant đã xác thực. Không đưa `SecurityContext` hoặc access token vào MDC hay W3C baggage chỉ để truyền cho tiện.

## 3. Ba mô hình lan truyền: thread, subscription và callback

```mermaid
flowchart TD
    A["HTTP request arrives"] --> B{"Execution model"}
    B -->|Servlet/synchronous| C["ThreadLocal / SLF4J MDC"]
    B -->|Reactor/WebFlux| D["Reactor Context theo Subscriber"]
    B -->|Future/SDK callback| E["Capture immutable snapshot"]
    C --> F["Có đổi thread qua Executor?"]
    F -->|Có| G["Wrap task: install & restore"]
    F -->|Không| H["Scoped try/finally cleanup"]
    D --> I["contextWrite/deferContextual"]
    E --> J["Executor/callback wrapper"]
    G --> K["HTTP outbound call + telemetry"]
    H --> K
    I --> K
    J --> K
```

| Cơ chế | Context gắn với | Có tự theo sang thread khác? | Lựa chọn đúng |
| --- | --- | --- | --- |
| `ThreadLocal<T>` | Một thread JVM | **Không** mặc định | Explicit capture/restore hoặc framework hỗ trợ |
| SLF4J MDC | Thread hiện tại, tùy implementation | Không mặc định | Copy MDC map, thiết lập theo scope và khôi phục |
| `InheritableThreadLocal<T>` | Giá trị khởi tạo khi **tạo thread con** | Có trường hợp, nhưng không đúng với thread pool reuse | Tránh dùng như giải pháp async tổng quát |
| Reactor `Context` | Một subscription/subscriber chain | Có thể đi theo tín hiệu reactive qua scheduler | `contextWrite`, `deferContextual` và operator đúng |
| `CompletableFuture` | Completion stage/đường callback | Không tự chép ThreadLocal của caller | Context snapshot + executor/callback wrapper |
| JDK HTTP/OkHttp callback | Lời gọi và thread callback do client điều khiển | Không mặc định | Capture khi dispatch, restore lúc callback thực thi |
| Distributed trace | Logical trace/span do tracing library quản lý | Cần instrumentation propagation | OTel/Micrometer tracing đúng integration |

**Điểm dễ nhầm:** việc một Reactor pipeline chuyển thread với `publishOn` không phá vỡ `Reactor Context` nếu operator được dùng đúng, nhưng **MDC vẫn là thread-local**. Ngược lại, một `ThreadLocal` vẫn tồn tại trên thread, nhưng reactive processing không đảm bảo request tiếp theo sẽ không dùng chính thread đó.

## 4. ThreadLocal và MDC: phạm vi sống là thread, không phải request

`ThreadLocal` lưu một giá trị gắn với **thread hiện tại**. MDC thường dựa vào thread-local map trong logging backend và được dùng để thêm `cid`/`traceId` vào log.

```java
import org.slf4j.MDC;

public void handleOrder(String correlationId) {
    try {
        MDC.put("cid", correlationId);
        log.info("Bắt đầu xử lý order");
        callInventorySynchronously();
        log.info("Đã nhận kết quả Inventory");
    } finally {
        MDC.remove("cid");
    }
}
```

`log` và `callInventorySynchronously()` là thành phần của service minh họa. Với một request chạy trọn trên **một thread không đổi**, pattern này có thể đủ để log đúng correlation ID.

Nhưng thread pool **tái sử dụng thread**. Nếu xử lý request A đặt `tenant=shop-a` rồi không clear, thread đó được trả lại pool và có thể xử lý request B của `shop-b`. Một log B nhìn thấy `shop-a` là lỗi cách ly dữ liệu; nếu ai đó dùng MDC như thông tin xác thực sẽ trở thành lỗ hổng nghiêm trọng.

### 4.1. Cài scope và khôi phục context cũ an toàn

Không phải lúc nào `MDC.clear()` cũng phù hợp: code thư viện có thể chạy **bên trong một context cha** có các field cần được khôi phục. Mẫu tổng quát là **save previous → install → execute → restore previous**.

```java
import java.util.Map;
import org.slf4j.MDC;

public static void withMdc(
        Map<String, String> newContext,
        Runnable action) {
    Map<String, String> previous = MDC.getCopyOfContextMap();
    try {
        if (newContext == null || newContext.isEmpty()) {
            MDC.clear();
        } else {
            MDC.setContextMap(newContext);
        }
        action.run();
    } finally {
        if (previous == null || previous.isEmpty()) {
            MDC.clear();
        } else {
            MDC.setContextMap(previous);
        }
    }
}
```

**`MDC.getCopyOfContextMap()` là snapshot**, không phải map dùng chung có thể sửa tự do. Việc khôi phục đúng giá trị trước khi vào scope tránh làm hỏng context của caller trong những callback lồng nhau. Tuy nhiên, nếu mã nghiệp vụ vẫn dùng `ThreadLocal` khác ngoài MDC, helper này **không tự truyền những biến đó**.

## 5. ThreadLocal dễ rò khi task kết thúc bất thường

```text
Pool worker-3
  Task A: set tenant=shop-a
  Task A: IOException trước khi clear()
  worker-3 quay về pool
  Task B: request shop-b được schedule lên worker-3
  Task B: đọc nhầm tenant=shop-a
```

**`finally` là bắt buộc**, bao gồm code throw exception, timeout, caller cancel hoặc branch return sớm. Nếu một task có nhiều ThreadLocal, cần khôi phục **tất cả** context mà task đã thay đổi, không chỉ một MDC key.

Các triệu chứng:

- Log có `cid` của request trước.
- Dữ liệu tenant xuất hiện trong trace của request khác.
- Security check không nhất quán giữa sync và async.
- Thread pool memory tăng vì ThreadLocal giữ object lớn quá lâu.
- Unit test chạy tuần tự vẫn pass; test concurrent thất bại ngẫu nhiên.

### 5.1. Không lưu request body, access token hoặc object lớn trong ThreadLocal

Một thread pool có thể sống suốt vòng đời ứng dụng. Giá trị ThreadLocal có thể giữ tham chiếu tới dữ liệu request, session hoặc token lâu hơn dự tính. Chỉ giữ metadata tối thiểu, có nguồn tin cậy, vòng đời rõ; tránh mutable request-scoped object dùng xuyên nhiều callbacks.

## 6. Thread pool làm đứt ngữ cảnh như thế nào?

Ví dụ sai:

```java
import java.util.concurrent.CompletableFuture;
import org.slf4j.MDC;

MDC.put("cid", "req-71");

CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() -> {
            // Có thể null hoặc giá trị cũ nếu worker bị nhiễm.
            String cid = MDC.get("cid");
            return "cid=" + cid;
        });
```

`supplyAsync` không truyền `MDC` của caller theo contract. Khi không chỉ định executor, nó thường sử dụng **ForkJoinPool.commonPool()** theo điều kiện runtime; đây không phải một thread “con” mới nhận đầy đủ `ThreadLocal`.

Ngay cả khi chỉ định một `ExecutorService` riêng, nếu task chạy trên pool thread cũ, nó không tự mang context của thread submit.

**Không chữa bằng cách dùng `InheritableThreadLocal` thay `ThreadLocal`**: giá trị được kế thừa khi thread tạo mới, không phải mỗi lần pool worker được lấy ra chạy task. Với thread pool, việc kế thừa có thể khiến worker giữ **context cũ** của thời điểm tạo thread.

## 7. Snapshot MDC đúng lúc và khôi phục khi chạy task

Một executor wrapper đơn giản có thể capture MDC **lúc submit**, rồi install/restore trong worker:

```java
import java.util.Map;
import java.util.concurrent.Executor;
import org.slf4j.MDC;

public final class MdcExecutor implements Executor {
    private final Executor delegate;

    public MdcExecutor(Executor delegate) {
        this.delegate = delegate;
    }

    @Override
    public void execute(Runnable command) {
        // Capture trên thread submit, KHÔNG trong worker.
        Map<String, String> captured =
                MDC.getCopyOfContextMap();

        delegate.execute(() -> {
            Map<String, String> previous =
                    MDC.getCopyOfContextMap();
            try {
                if (captured == null || captured.isEmpty()) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                command.run();
            } finally {
                if (previous == null || previous.isEmpty()) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        });
    }
}
```

Sử dụng với thread pool **có giới hạn**, không tạo pool vô hạn để “giúp context chạy”:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.CompletableFuture;

ThreadPoolExecutor pool = new ThreadPoolExecutor(
        8, 8, 30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(64),
        new ThreadPoolExecutor.AbortPolicy());

MdcExecutor contextExecutor = new MdcExecutor(pool);

CompletableFuture<String> result =
        CompletableFuture.supplyAsync(() -> {
            return "cid=" + MDC.get("cid");
        }, contextExecutor);
```

Giới hạn queue ở đây bảo vệ tài nguyên dưới tải cao; khi đầy, `RejectedExecutionException` phải được xử lý theo policy, không được đẩy task sang pool vô hạn. **Context snapshot truyền metadata, không làm I/O tự có timeout, cancellation hoặc idempotency.**

### 7.1. Snapshot phải thuộc đúng logical request

Nếu capture khi bean khởi tạo hoặc lúc server startup, mọi task sẽ cùng dùng một snapshot sai. Capture tại **ranh giới dispatch** của request, trước khi đổi thread. Nếu task được tạo sau khi MDC đã bị clear, capture sẽ trống; đặt capture tại vị trí có context hợp lệ.

### 7.2. Context bất biến dễ an toàn hơn context có thể thay đổi

Không truyền một `HashMap` dùng chung rồi sửa `tenant` giữa các request. Với thông tin nghiệp vụ, sử dụng một `record` bất biến được validate; với MDC, copy map mỗi khi dispatch và restore trong `finally`. Hai task của cùng request có thể chạy song song mà không tranh nhau sửa state context.

## 8. Context object có kiểu tốt hơn “đọc mọi thứ từ MDC”

MDC chỉ dành cho logging, không nên làm nguồn dữ liệu quyết định nghiệp vụ. Ví dụ:

```java
import java.time.Duration;
import java.util.Objects;

public record RequestContext(
        String correlationId,
        String tenantId,
        String actorId,
        Deadline deadline) {

    public RequestContext {
        Objects.requireNonNull(correlationId);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(deadline);
        if (correlationId.isBlank() || tenantId.isBlank()) {
            throw new IllegalArgumentException(
                    "Context identity không được rỗng");
        }
    }
}

public interface InventoryGateway {
    Stock getStock(String sku, RequestContext context);
}
```

`Deadline` và `Stock` sẽ được định nghĩa trong các phần tiếp theo. `actorId` ở đây chỉ là identifier đã được xác thực từ lớp security của ứng dụng, **không phải user ID tự lấy từ HTTP header không tin cậy**.

Một DTO tối giản dùng xuyên các ví dụ:

```java
record Stock(String sku, int available) {}
```

`Stock` chỉ là kiểu minh họa; khi dùng thật, cần validate SKU, kiểu dữ liệu, giới hạn giá trị và phân biệt `OutOfStock` với `Unavailable`. `Deadline` sẽ được định nghĩa ở mục 24.

Lợi ích của **truyền tham số rõ ràng**:

- Compiler buộc caller cung cấp context.
- Code không phụ thuộc thread đang chạy.
- Dễ unit test qua fake client.
- Deadline/tenant authorization được kiểm tra tại nơi thực hiện nghiệp vụ.
- Không cần quảng bá toàn bộ token hoặc request object tới mọi task.

Với metadata logging/tracing xuyên nhiều framework, vẫn dùng mechanism chuẩn; với thông tin **có tác động bảo mật, quota hoặc kết quả nghiệp vụ**, ưu tiên context object rõ ràng và validation.

## 9. CompletableFuture: callback có thể chạy ở thread nào?

`CompletableFuture` hỗ trợ nhiều completion stage:

| API | Callback có thể chạy ở đâu? | Điều cần nhớ |
| --- | --- | --- |
| `thenApply`, `thenAccept` | Thread hoàn tất stage trước hoặc thread đang attach callback, tùy timing/implementation | Không suy ra thread caller ban đầu |
| `whenComplete` | Thread hoàn tất hoặc attach completion | Không tự có MDC request |
| `thenApplyAsync` không executor | Async executor mặc định (thường common pool) | Không tự truyền ThreadLocal |
| `thenApplyAsync(fn, executor)` | Executor được chọn | Có thể dùng wrapper capture/restore |
| `handleAsync(..., executor)` | Executor được chọn | Phải giữ cause, context và cleanup |
| `exceptionally` | Completion path có thể khác thread gốc | Không để logger đọc MDC sai |

**Điểm dễ sai:** bạn tạo một callback trong thread request nhưng lúc nó chạy, stage có thể đã hoàn tất và callback chạy ngay ở thread hiện tại, hoặc stage hoàn tất sau trên một network event thread. Không đoán thread từ nơi viết câu lệnh.

### 9.1. Truyền MDC qua callback được đặt trên executor

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Stock> pending =
        asyncInventoryFetch("SKU-42"); // API ứng dụng minh họa.

CompletableFuture<Stock> validated =
        pending.thenApplyAsync(stock -> {
            log.info("Đã nhận tồn kho: {}", stock.sku());
            if (stock.available() < 0) {
                throw new IllegalStateException(
                        "Inventory trả số lượng âm");
            }
            return stock;
        }, contextExecutor);
```

`contextExecutor` đã được định nghĩa ở mục 7 và capture MDC lúc callback được gửi tới executor. Tuy nhiên, **khi `thenApplyAsync` lên lịch worker sau khi network stage hoàn tất**, nơi gọi `Executor.execute(...)` có thể là **thread hoàn tất future**, không phải thread đã tạo request. Nếu callback được schedule từ thread không có MDC, wrapper capture theo `execute` sẽ capture **sai hoặc trống context**.

Do đó, chỉ wrap `Executor` theo submit-thread là **không đủ** cho mọi chuỗi future. Để đúng bất kể thread nào hoàn tất, capture **context snapshot khi đăng ký callback**, rồi buộc callback restore snapshot lúc chạy.

## 10. Callback wrapper: capture tại lúc đăng ký, không lúc future complete

Một helper độc lập với thread hoàn tất future:

```java
import java.util.Map;
import java.util.function.Function;
import org.slf4j.MDC;

public final class ContextCallbacks {
    private ContextCallbacks() {}

    public static <T, R> Function<T, R> withCurrentMdc(
            Function<T, R> action) {
        Map<String, String> captured =
                MDC.getCopyOfContextMap();

        return value -> {
            Map<String, String> previous =
                    MDC.getCopyOfContextMap();
            try {
                if (captured == null || captured.isEmpty()) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                return action.apply(value);
            } finally {
                if (previous == null || previous.isEmpty()) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    }
}
```

Sử dụng:

```java
// Đăng ký khi request thread còn MDC đúng.
CompletableFuture<Stock> validated = pending.thenApplyAsync(
        ContextCallbacks.withCurrentMdc(stock -> {
            log.info("Inventory completed for {}", stock.sku());
            return stock;
        }),
        pool);
```

Khi callback chạy trên thread bất kỳ, nó cài bản sao MDC của **thời điểm đăng ký** và khôi phục context cũ sau khi xong. Đây là mô hình **capture once, restore per invocation**. Nó chỉ mang MDC, không mang security context, transaction hoặc trace span nếu không có bridge tương ứng.

### 10.1. Không capture sau khi request đã kết thúc

Nếu một callback được đăng ký bởi worker sau khi request chính đã timeout và context đã bị clear, snapshot có thể trống. Muốn bám đúng *logical operation*, chụp context khi bắt đầu operation và **chuyển snapshot như dữ liệu**, không thử tìm lại từ MDC của network callback.

### 10.2. Exception và cancellation cũng cần logging đúng context

Không chỉ success handler. `whenComplete`, `handle`, `exceptionally` và timeout handler cũng có thể chạy trên các thread khác. Một lỗi TLS hoặc HTTP timeout xảy ra sau khi caller đã bỏ đi vẫn cần log đúng correlation ID, đồng thời **không cập nhật kết quả nghiệp vụ sau deadline**.

## 11. JDK HttpClient sendAsync: completion thread không thuộc request scope

JDK `java.net.http.HttpClient` có `sendAsync` trả `CompletableFuture<HttpResponse<T>>`. Mã này không tự giữ MDC request:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

HttpClient httpClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create(
                "https://inventory.example.com/v1/stocks/SKU-42"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

CompletableFuture<HttpResponse<String>> exchange =
        httpClient.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());
```

Muốn parse/log đúng context:

```java
// Capture khi request còn ở tầng ứng dụng với MDC đúng.
var callback = ContextCallbacks.<HttpResponse<String>, Stock>
        withCurrentMdc(response -> {
            log.info("HTTP status {}", response.statusCode());
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                        "Inventory HTTP " + response.statusCode());
            }
            return parseStock(response.body());
        });

CompletableFuture<Stock> stockFuture =
        exchange.thenApplyAsync(callback, pool);
```

`parseStock` là hàm parse/validate DTO của ứng dụng, chưa được định nghĩa trong snippet này. `pool` là executor có giới hạn từ mục 7. Mỗi callback phải có deadline/timeout policy riêng; **MDC không tự hủy network request**. Với body handler trả `InputStream`, phải đóng stream đúng lifecycle, kể cả khi kết quả không còn được cần.

### 11.1. Trace headers không tự theo MDC

`MDC.put("traceId", ...)` chỉ thêm metadata log. Nó **không tự tạo header `traceparent`**, span hoặc context trace thật ở lời gọi JDK HTTP. Nếu cần distributed tracing, dùng OpenTelemetry/Micrometer tracing instrumentation phù hợp hoặc tạo carrier/header qua API tracing chuẩn — không tự xây một trace ID ngẫu nhiên rồi gọi đó là W3C trace context.

## 12. OkHttp Callback: một HTTP call, nhiều thread và một chủ sở hữu response

`OkHttp.enqueue(...)` nhận callback có thể được gọi bởi dispatcher thread của OkHttp, không phải thread đang xử lý incoming HTTP request. Vì vậy `MDC.get("cid")` trong `onResponse` hoặc `onFailure` **không mặc nhiên** đọc được correlation ID từ caller.

Ví dụ capture khi dispatch và restore theo từng callback:

```java
import java.io.IOException;
import java.util.Map;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import org.slf4j.MDC;

public final class InventoryOkHttpAdapter {
    private final OkHttpClient client;

    public InventoryOkHttpAdapter(OkHttpClient client) {
        this.client = client;
    }

    public void load(Request request) {
        // Chạy khi request thread còn MDC hợp lệ.
        Map<String, String> captured = MDC.getCopyOfContextMap();

        client.newCall(request).enqueue(new Callback() {
            @Override
            public void onFailure(Call call, IOException error) {
                withMdc(captured, () ->
                        logFailure(error)); // Helper minh họa.
            }

            @Override
            public void onResponse(
                    Call call, Response response) throws IOException {
                // Callback sở hữu Response; luôn close.
                try (response) {
                    withMdc(captured, () -> {
                        logStatus(response.code());
                        // Body nhỏ và đã biết giới hạn; không giữ stream
                        // sau callback khi deadline đã hết.
                    });
                }
            }
        });
    }
}
```

`withMdc` là helper ở mục 4; `logFailure` và `logStatus` là các method của adapter minh họa. Chú ý code cần import/đặt helper vào cùng scope khi ghép thành một class hoàn chỉnh.

Những điều code production phải bổ sung:

- **Liên kết callback với kết quả:** hoàn tất `CompletableFuture`/completion handler đúng một lần, không chỉ log.
- **Kiểm tra deadline/cancellation** trước khi decode body hoặc cập nhật trạng thái.
- **Đóng `Response`** kể cả callback chạy sau khi caller đã timeout.
- Không log raw request/response body chứa token, cookie hoặc thông tin cá nhân.
- Dùng `OkHttp Call.cancel()`/`callTimeout` phù hợp để ngừng I/O không còn cần.

### 12.1. Callback có thể chạy sau khi request đầu vào kết thúc

Request A đã trả HTTP 504 cho người dùng không có nghĩa OkHttp callback sẽ không tới nữa. Callback vẫn phải dọn response/body, ghi sự kiện đúng context **đã capture**, nhưng không được gửi một kết quả nghiệp vụ “thành công” muộn sau deadline.

## 13. Spring RestClient và RestTemplate: interceptor nhìn thấy thread thực thi

Với `RestClient` hoặc `RestTemplate` đồng bộ, `ClientHttpRequestInterceptor` có thể thêm correlation ID vào **mỗi outbound request**:

```java
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.web.client.RestClient;
import org.slf4j.MDC;

ClientHttpRequestInterceptor correlationInterceptor =
        (request, body, execution) -> {
            String cid = MDC.get("cid");
            if (cid != null && !cid.isBlank()) {
                request.getHeaders().set(
                        "X-Correlation-Id", cid);
            }
            return execution.execute(request, body);
        };

RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestInterceptor(correlationInterceptor)
        // Đặt requestFactory có connect/read/pool timeouts riêng.
        .build();
```

Trong đoạn trên, interceptor đọc MDC **trên thread đang chạy lời gọi HTTP**. Nếu `RestClient` được gọi trong `CompletableFuture.supplyAsync` không restore MDC, header có thể **thiếu hoặc mang giá trị sai**.

Với thông tin có ý nghĩa nghiệp vụ, cách vững hơn là **truyền giá trị theo tham số** vào request:

```java
public Stock getStock(
        String sku, RequestContext context) {
    if (context.deadline().expired()) {
        throw new IllegalStateException(
                "Không còn thời gian cho Inventory");
    }
    return client.get()
            .uri("/v1/stocks/{sku}", sku)
            .header("X-Correlation-Id",
                    context.correlationId())
            .retrieve()
            .body(Stock.class);
}
```

`Stock` và `Deadline` thuộc mô hình ứng dụng của bài, không phải type dựng sẵn từ Spring. **Không gửi `tenantId` hoặc `actorId` thành header được downstream tin cậy nếu không có hợp đồng xác thực và kiểm soát hop.** Gắn correlation ID phục vụ quan sát không phải là chuyển quyền truy cập.

### 13.1. Một HTTP client dùng chung không được giữ request context ở field

`RestClient` nên được cấu hình như bean dùng lại, cùng request factory/connection pool. **Không** đặt `currentTenant` hoặc `currentCid` trong field mutable của singleton RestClient interceptor rồi sửa khi nhận request; hai request đồng thời sẽ ghi đè nhau.

Request headers thuộc **từng request**, còn socket/pool thuộc **transport dùng chung**. Context của request A không được biến thành thuộc tính của một TCP connection tái sử dụng.

## 14. Spring @Async và TaskDecorator: thêm context vào task lifecycle

Trong ứng dụng Spring dùng `@Async` với `ThreadPoolTaskExecutor`, có thể thêm `TaskDecorator` để capture/restore MDC khi task đi vào executor.

```java
import java.util.Map;
import org.slf4j.MDC;
import org.springframework.core.task.TaskDecorator;

public final class MdcTaskDecorator implements TaskDecorator {
    @Override
    public Runnable decorate(Runnable task) {
        Map<String, String> captured =
                MDC.getCopyOfContextMap();

        return () -> {
            Map<String, String> previous =
                    MDC.getCopyOfContextMap();
            try {
                if (captured == null || captured.isEmpty()) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                task.run();
            } finally {
                if (previous == null || previous.isEmpty()) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    }
}
```

Cấu hình executor có giới hạn:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class AsyncExecutorConfig {

    @Bean("integrationExecutor")
    public ThreadPoolTaskExecutor integrationExecutor() {
        ThreadPoolTaskExecutor executor =
                new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(64);
        executor.setTaskDecorator(new MdcTaskDecorator());
        executor.setThreadNamePrefix("integration-");
        executor.initialize();
        return executor;
    }
}
```

Để `@Async("integrationExecutor")` có hiệu lực còn cần bật cơ chế async của Spring (ví dụ `@EnableAsync`) và gọi qua Spring proxy phù hợp. **Self-invocation** như `this.loadAsync()` trong cùng bean có thể bỏ qua `@Async`. Decorator chỉ quản lý **task được gửi qua executor này**; nó không tự trang bị MDC cho callback của OkHttp/JDK HTTP do thư viện tự chạy trên thread khác.

### 14.1. TaskDecorator không phải giải pháp truyền mọi ngữ cảnh

Nếu cần Spring Security context, Observation/trace context hoặc tenant data, dùng integration tương ứng và đặc biệt tránh context không có quyền truy cập:

- **MDC:** capture map nhỏ và restore.
- **Trace context:** ưu tiên Micrometer/OpenTelemetry context propagation.
- **Security:** dùng Spring Security executor wrappers hoặc explicit security boundary theo loại ứng dụng.
- **Tenant:** dùng typed request context, validate server-side và không tin headers bên ngoài.
- **Transaction:** không chuyển transaction resource giữa các thread bằng cách copy ThreadLocal.

## 15. InheritableThreadLocal và virtual threads không xóa ranh giới context

`InheritableThreadLocal` có thể khởi tạo dữ liệu cho **thread mới** từ thread tạo nó. Nhưng khi dùng thread pool, worker thường đã được tạo trước request; giá trị kế thừa ban đầu có thể không liên quan request hiện tại.

Với virtual threads (Java 21+), mỗi virtual thread cũng có ngữ nghĩa thread-local, nhưng điều đó **không tự** khiến context đi qua `CompletableFuture`, một SDK callback hoặc Reactor subscription. Vẫn phải nêu rõ **task nào là chủ sở hữu context**, ai xác thực nó và thời điểm context được hủy.

Không dùng `InheritableThreadLocal` để phát tán toàn bộ security principal/access token một cách ngầm định. Nếu task mới nhận thông tin mà nó không cần, phạm vi lộ dữ liệu và tuổi thọ tham chiếu sẽ tăng.

**Java 17 là baseline của các ví dụ biên dịch trong bài; virtual threads là phần lưu ý cho các dự án dùng Java 21+.** Không giả định đoạn code Java 21 chạy được nguyên vẹn trên Java 17.

## 16. Reactor Context: gắn với subscriber, không phải thread

`Reactor Context` là cấu trúc key/value **bất biến, theo subscription**, được truy cập qua `ContextView`. Ý tưởng là:

```mermaid
sequenceDiagram
    participant A as HTTP/WebFlux subscriber
    participant O as Operators
    participant S as Scheduler/thread
    participant U as Upstream HTTP publisher
    A->>O: Subscribe với Context(correlationId=req-71)
    O->>U: Context đi ngược theo subscription
    U-->>S: onNext(response)
    S-->>O: onNext trên thread khác
    Note over O: deferContextual đọc cid=req-71
    O-->>A: Result
```

Phân biệt với `ThreadLocal`:

- Cùng một thread Reactor có thể chạy các bước của **nhiều subscriber** khác nhau.
- Một subscriber có thể thực thi trên **nhiều thread** nhờ `publishOn` hoặc `subscribeOn`.
- Reactor Context đi theo **subscriber chain**, không dựa trên thread hiện tại.
- `Context` là immutable: `put` tạo context mới, không sửa map dùng chung.
- Context **không tự lan** sang một `CompletableFuture` hoặc callback tự subscribe ngoài chain nếu không có bridge.

### 16.1. Dùng key có namespace

Không dùng key chung `"id"` hay `"user"` dễ va chạm giữa thư viện. Có thể dùng `Class<?>` hoặc String có namespace:

```java
public final class ReactorKeys {
    public static final String CORRELATION_ID =
            "integration.http.correlationId";
    public static final String REQUEST_CONTEXT =
            "integration.http.requestContext";

    private ReactorKeys() {}
}
```

Vì Reactor Context có thể được nhiều operator đọc, **không đưa access token hoặc toàn bộ body request** vào đó chỉ vì tiện truyền. Context không phải vùng lưu trữ bí mật tự động mã hóa.

## 17. contextWrite và deferContextual: ví dụ đúng theo subscription

Đọc context trong publisher:

```java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<String> message = Mono.deferContextual(view -> {
    String cid = view.get(ReactorKeys.CORRELATION_ID);
    return Mono.just("process " + cid);
});

Mono<String> scoped = message
        .contextWrite(ctx -> ctx.put(
                ReactorKeys.CORRELATION_ID, "req-71"));
```

Khi subscribe `scoped`, kết quả là `process req-71` ngay cả khi upstream/downstream đi qua scheduler khác, miễn là context thuộc cùng chuỗi subscription và các operators tuân thủ hợp đồng Reactor.

**Không đọc `Reactor Context` bằng `ThreadLocal.get()`.** Nó không tự nằm trong MDC hoặc biến global; trong Reactor dùng `deferContextual` hoặc tín hiệu mang `ContextView`.

### 17.1. contextWrite tác động về phía upstream

```java
Mono<String> value = Mono.deferContextual(ctx ->
        Mono.just(ctx.get("cid")))
        .contextWrite(ctx -> ctx.put("cid", "near-source"))
        .contextWrite(ctx -> ctx.put("cid", "downstream"));
```

Đối với `deferContextual` ở source, giá trị nhìn thấy là **`near-source`**: khi subscription đi từ downstream lên upstream, phép `contextWrite` gần source áp thay đổi sau phép ở downstream. Đừng hình dung `contextWrite` là một phép gán biến global “mọi operator đều đọc cùng map mới”.

### 17.2. Nhiều subscriber có context riêng

```java
Mono<String> source = Mono.deferContextual(ctx ->
        Mono.just(ctx.get("cid")));

Mono<String> requestA = source
        .contextWrite(ctx -> ctx.put("cid", "req-A"));
Mono<String> requestB = source
        .contextWrite(ctx -> ctx.put("cid", "req-B"));
```

Kể cả khi source object được reuse, **mỗi subscription** có context riêng. Không cache một `ContextView` từ request A trong singleton rồi sử dụng cho request B.

## 18. publishOn và subscribeOn: chuyển lịch không đồng nghĩa mất Reactor Context

`publishOn` chuyển nơi thực thi một phần downstream signals sang `Scheduler`. `subscribeOn` ảnh hưởng việc subscription/source work được schedule. Cả hai đều có thể thay đổi thread được nhìn thấy trong log, **nhưng Reactor Context không phải ThreadLocal**.

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> pipeline = Mono.deferContextual(view ->
        Mono.just(view.get(ReactorKeys.CORRELATION_ID)))
        .subscribeOn(Schedulers.boundedElastic())
        .publishOn(Schedulers.parallel())
        .map(cid -> {
            // Reactor Context đã cung cấp cid bằng giá trị.
            return cid + " on "
                    + Thread.currentThread().getName();
        })
        .contextWrite(ctx -> ctx.put(
                ReactorKeys.CORRELATION_ID, "req-71"));
```

Chú ý:

- `boundedElastic` là scheduler hữu ích khi phải chuyển một task **blocking có kiểm soát** ra khỏi event loop; nó không biến blocking I/O thành non-blocking hoặc bảo đảm hủy TCP ngay khi timeout.
- `parallel` thích hợp với công việc tính toán nhỏ; **không dùng thread event loop/parallel để chặn lâu** bằng `Thread.sleep` hoặc gọi RestTemplate.
- `MDC.get("cid")` trong `map` **vẫn có thể null**, dù `deferContextual` đọc được CID chính xác.
- `Context` phải có ở thời điểm subscription; context được gắn tại chỗ không nằm trong chain của subscriber sẽ không tự lan tới nó.

## 19. WebClient: đặt correlation header từ Reactor Context

Với Spring WebFlux, một `WebClient` filter có thể đọc Reactor Context **tại lúc subscription** và gắn header vào từng outbound request:

```java
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient client = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .filter((request, next) ->
                Mono.deferContextual(view -> {
                    String cid = view.getOrDefault(
                            ReactorKeys.CORRELATION_ID, "");

                    ClientRequest outbound =
                            ClientRequest.from(request)
                                    .headers(headers -> {
                                        if (!cid.isBlank()) {
                                            headers.set(
                                                "X-Correlation-Id", cid);
                                        }
                                    })
                                    .build();
                    return next.exchange(outbound);
                }))
        .build();
```

Sử dụng từ một reactive handler:

```java
Mono<Stock> stock = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(Stock.class)
        .contextWrite(ctx -> ctx.put(
                ReactorKeys.CORRELATION_ID, "req-71"));
```

Một filter đọc context ở `Mono.deferContextual(...)`, thay vì `MDC.get(...)` trên Reactor Netty event loop. Header `X-Correlation-Id` là **quy ước ví dụ** giữa các dịch vụ; không phải header chuẩn tracing. Không tự mang `Authorization`, `X-Tenant-Id` hoặc `X-User-Id` từ inbound request sang một hostname khác mà không xác minh trust boundary.

### 19.1. Vì sao filter không nên capture cid lúc khởi tạo bean?

`WebClient` thường là singleton. Nếu khi build bean đọc `MDC.get("cid")` và lưu vào field, sẽ capture một ID sai/cũ hoặc null **cho tất cả request**. Lấy CID khi request được subscribe/execute, hoặc truyền request-specific value vào API đúng ranh giới.

### 19.2. Đặt timeout và retry ngoài filter

WebClient filter chịu trách nhiệm header/context. Deadline, connect/read timeout và retry phải có chính sách riêng. Một `.retryWhen(...)` có thể resubscribe; filter sẽ được chạy lại theo từng attempt. Khi đó correlation ID của **logical operation** nên giữ nguyên, còn attempt number có thể là metadata riêng.

## 20. MDC trong Reactor: scope riêng cho log event

Không giải pháp nào an toàn nếu đơn giản chạy `MDC.put("cid", ...)` trong `doOnNext` rồi bỏ quên. Event loop có thể chạy signals của subscriber khác **ngay sau đó**.

Một pattern thủ công là lấy `ContextView` từ `Signal` và chỉ cài MDC trong **scope ngắn của lệnh log**:

```java
import org.slf4j.MDC;
import reactor.core.publisher.Mono;

Mono<Stock> observed = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(Stock.class)
        .doOnEach(signal -> {
            if (!signal.isOnNext()) {
                return;
            }
            String cid = signal.getContextView()
                    .getOrDefault(
                            ReactorKeys.CORRELATION_ID, "unknown");

            String previous = MDC.get("cid");
            try {
                MDC.put("cid", cid);
                log.info("Inventory returned {}", signal.get().sku());
            } finally {
                if (previous == null) {
                    MDC.remove("cid");
                } else {
                    MDC.put("cid", previous);
                }
            }
        })
        .contextWrite(ctx -> ctx.put(
                ReactorKeys.CORRELATION_ID, "req-71"));
```

`log` là SLF4J logger trong class ứng dụng. **Không đặt `MDC.put(...)` trong một operator rồi kỳ vọng context đó tiếp tục đúng qua các operator ở thread khác.** Mẫu trên chỉ dùng MDC **khi đang ghi log**, rồi restore đúng giá trị cũ.

### 20.1. Điểm giới hạn của manual MDC bridge

- Không tự truyền trace/span context.
- Không giúp thư viện logging ở nơi khác nếu logger chạy ngoài scope đã cài.
- Tốn chi phí copy/put/remove nếu làm quá nhiều lần dưới tải cao.
- Dễ bỏ sót `onError`, `onComplete` và `onCancel` nếu chỉ instrument `onNext`.
- Với hệ thống nhiều thư viện, ưu tiên **Observation/Micrometer tracing và context propagation chuẩn** thay vì tự viết hàng trăm `doOnEach`.

## 21. Micrometer Context Propagation và Reactor automatic mode

Trong những phiên bản Reactor hiện đại, thư viện **Micrometer Context Propagation** hỗ trợ bridge giữa `ThreadLocal` được đăng ký và Reactor `Context`. Reactor có chế độ propagation giới hạn và chế độ tự động; tính sẵn có/phạm vi phục hồi phụ thuộc version và hook được bật.

Ví dụ đăng ký accessor cho đúng một MDC key:

```java
import io.micrometer.context.ContextRegistry;
import org.slf4j.MDC;

ContextRegistry.getInstance().registerThreadLocalAccessor(
        ReactorKeys.CORRELATION_ID,
        () -> MDC.get("cid"),
        value -> {
            if (value == null) {
                MDC.remove("cid");
            } else {
                MDC.put("cid", value);
            }
        },
        () -> MDC.remove("cid"));
```

Sau đó, ở khởi tạo ứng dụng (trước khi tạo subscriptions):

```java
import reactor.core.publisher.Hooks;

Hooks.enableAutomaticContextPropagation();
```

Khi cần capture context ở điểm subscribe theo API phù hợp:

```java
Mono<String> greeting = Mono.deferContextual(view ->
        Mono.just(view.getOrDefault(
                ReactorKeys.CORRELATION_ID, "none")))
        .contextCapture();
```

Những đoạn này là **minh họa API Reactor/Micrometer**, không nên coi chúng là cấu hình duy nhất cho mọi Spring Boot release. Chế độ automatic và `contextCapture` có semantics theo **thời điểm subscription**, các ThreadLocalAccessors đã đăng ký và vị trí operator. Một accessor cho key `cid` không tự propagation **MDC map toàn phần**, security principal, token hay mọi `ThreadLocal` tùy ý.

### 21.1. Điều kiện và rủi ro khi bật automatic propagation

- Cần có dependency `io.micrometer:context-propagation` tương thích và Reactor version hỗ trợ.
- Hook ảnh hưởng phạm vi xử lý **toàn ứng dụng/JVM**, không bật/tắt tùy tiện giữa các request.
- Đăng ký accessor **có chọn lọc**; không capture toàn bộ ThreadLocal chứa secrets hoặc object lớn.
- Phải có cách reset/restore để worker không giữ context của subscription trước.
- Cần test logging/tracing và overhead dưới tải cao; propagation không thay observability instrumentation.
- Trong ứng dụng WebFlux, một số request không đi qua chỗ `contextCapture` tự viết; Spring/framework integration có thể đã có propagation riêng, tránh tạo hai bridge chồng nhau.

### 21.2. Manual Context và automatic propagation không phải một thứ

`contextWrite(...)` đặt giá trị **trực tiếp** vào Reactor Context. `contextCapture()` lấy những `ThreadLocal` được accessor đăng ký **tại thời điểm phù hợp** và chèn vào Context. Automatic mode cố khôi phục ThreadLocal khi Reactor chạy các operator được hỗ trợ. Không nên thay đổi toàn bộ code chỉ bằng một `Hooks.enableAutomaticContextPropagation()` mà bỏ qua kiểm thử ngữ cảnh, đặc biệt khi có future/callback **ngoài** reactive chain.

## 22. Trace context, correlation ID và baggage là ba thứ khác nhau

Nhiều ứng dụng gọi mọi mã trong log là “trace ID”, nhưng cách chúng được quản lý khác nhau:

| Loại | Nguồn | Dùng để làm gì? | Cơ chế khuyến nghị |
| --- | --- | --- | --- |
| Correlation/request ID | Gateway hoặc ứng dụng, theo contract | Liên kết log của một logical request | Request context + header đã validate |
| Trace ID và span ID | Distributed tracing SDK | Quan hệ parent/child giữa các operations | OpenTelemetry/Micrometer tracing |
| Baggage | Tracing context metadata cho phép truyền | Thuộc tính nhỏ, được whitelist | Baggage propagation có kiểm soát |
| Tenant/security principal | Authentication/authorization pipeline | Truy cập dữ liệu, định tuyến bảo mật | Security framework + explicit contract |

**Correlation ID không nhất thiết bằng trace ID.** Có thể sử dụng cả hai; một logical request có thể tạo nhiều spans và một span có span ID riêng. Không giả định giá trị MDC `traceId` là W3C `traceparent` hợp lệ.

### 22.1. W3C Trace Context

Các HTTP headers phổ biến trong distributed tracing là:

```http
GET /v1/stocks/SKU-42 HTTP/1.1
Host: inventory.example.com
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
X-Correlation-Id: req-71
```

Header `traceparent` bao gồm version, trace ID, parent span ID và flags theo format quy định; `tracestate` mang metadata của vendor được phép. **Không tự điền những giá trị này bằng thao tác nối chuỗi** rồi giả định hợp lệ. Instrumentation tracing phải tạo span, xử lý parent, sampling và injection/extraction theo chuẩn.

Một request qua nhiều tầng:

```mermaid
sequenceDiagram
    participant U as User
    participant O as Order API
    participant G as Inventory Gateway
    participant I as Inventory API
    U->>O: HTTP request
    Note over O: Extract/validate trace context
    O->>G: Call HTTP với trace context hiện hành
    G->>I: Inject traceparent/tracestate qua instrumentation
    I-->>G: HTTP response
    G-->>O: Span outcome, status, latency
    O-->>U: Response
```

Nếu Spring Boot đã bật Micrometer Tracing/OpenTelemetry instrumentation cho WebClient hoặc RestClient, cần **kiểm chứng client builder/instrumentation thực sự được sử dụng**. Tự tạo `WebClient.builder()` ngoài vùng auto-config có thể thiếu filter observation mà `WebClient.Builder` do Spring cấu hình đã có. Không khẳng định “Spring Boot tự truyền trace cho mọi HTTP client” khi client được dựng thủ công hoặc bởi thư viện khác.

### 22.2. Trace context không phải bằng chứng định danh

Một client bên ngoài có thể gửi `traceparent` tùy ý để yêu cầu nối trace. Giá trị đó **không phải credential**, không chứng minh quyền truy cập và không được dùng làm tenant ID, user ID hoặc authorization token. Hãy giới hạn kích thước/định dạng đầu vào, áp chính sách sampling và không tin baggage ngoài trust boundary.

## 23. Security Context: không sao chép quyền truy cập tùy tiện

Trong Spring Security:

- Ở Servlet/ứng dụng imperative, `SecurityContextHolder` thường dùng chiến lược gắn với thread.
- Ở WebFlux, `ReactiveSecurityContextHolder` gắn với Reactor Context theo cơ chế security reactive.

Ví dụ truy cập reactive security context:

```java
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

Mono<String> currentActor =
        ReactiveSecurityContextHolder.getContext()
                .map(security -> security.getAuthentication())
                .filter(authentication ->
                        authentication != null
                        && authentication.isAuthenticated())
                .map(authentication -> authentication.getName());
```

Đây là cách đọc authentication **đã được security pipeline thiết lập**, không phải cách xác thực token đầu vào. Việc `isAuthenticated()` ở đây chưa tự chứng minh token có scope phù hợp cho hành động cụ thể; phân quyền vẫn cần chính sách security/domain.

### 23.1. Sai lầm nguy hiểm: truyền user/tenant bằng MDC

```java
// KHÔNG dùng MDC như nguồn xác thực.
String tenant = MDC.get("tenant");
stockRepository.findByTenant(tenant);
```

Nếu một worker thread giữ MDC của request trước, mã này có thể truy cập **dữ liệu tenant khác**. Ngoài ra MDC có thể bị sửa trong logging adapter. Thay thế bằng một `RequestContext`/`Authentication` đã được verify, kiểm tra quyền tại domain boundary, và truyền tenant như tham số có kiểu.

### 23.2. Không forward Authorization header theo kiểu copy-all

Một inbound `Authorization: Bearer ...` cho Order API **không nhất thiết được phép** sử dụng khi gọi Inventory, đặc biệt nếu token có audience khác. Nếu Inventory dùng client credentials, lấy token từ credential provider dành cho Inventory; nếu dùng delegated user token, phải qua policy được chấp nhận. **Không forward toàn bộ inbound headers** vào outbound HTTP request.

### 23.3. Spring Security wrappers không tương đương MDC wrappers

Spring Security có các cách wrap executor/task để truyền `SecurityContext` theo policy; chúng khác `MdcTaskDecorator` trong ví dụ. Nếu chỉ copy MDC, security context không tự có; nếu chỉ dùng security wrapper, các MDC fields không tự đi theo. Một ứng dụng có thể cần nhiều lớp propagation nhưng nên ưu tiên **framework integration chính thống**, tránh tự viết code truyền credential thiếu kiểm soát.

## 24. Deadline là dữ liệu nghiệp vụ, không chỉ là một MDC key

Deadline giúp HTTP client không tiếp tục giữ thread/connection hoặc phát retry sau khi operation không còn cần kết quả. **Không nên đọc deadline từ `MDC.get("deadline")`**: MDC là dữ liệu log kiểu String, có thể thiếu/sai hoặc bị rò từ request trước.

Ví dụ class dùng đồng hồ đơn điệu:

```java
import java.time.Duration;

public final class Deadline {
    private final long startNanos;
    private final long budgetNanos;

    private Deadline(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("Budget phải dương");
        }
        this.startNanos = System.nanoTime();
        this.budgetNanos = budget.toNanos();
    }

    public static Deadline after(Duration budget) {
        return new Deadline(budget);
    }

    public Duration remaining() {
        long elapsed = Math.max(
                0, System.nanoTime() - startNanos);
        return Duration.ofNanos(Math.max(
                0, budgetNanos - elapsed));
    }

    public boolean expired() {
        return remaining().isZero();
    }
}
```

Đây là ví dụ cho budget **ngắn, hữu hạn**; `Duration.toNanos()` có thể tràn với duration cực lớn. `System.nanoTime()` chỉ dùng để tính elapsed **trong cùng tiến trình**, không gửi giá trị đó cho JVM khác để so sánh.

### 24.1. Truyền deadline qua callback/future

```java
public CompletableFuture<Stock> getStockAsync(
        String sku, RequestContext context) {
    Duration left = context.deadline().remaining();
    if (left.isZero()) {
        return CompletableFuture.failedFuture(
                new java.util.concurrent.TimeoutException(
                        "Deadline đã hết trước HTTP dispatch"));
    }
    return inventoryHttpCall(sku, left)
            .thenApply(stock -> validateSku(sku, stock));
}
```

`inventoryHttpCall` và `validateSku` là methods của adapter minh họa. Dù future hoàn tất trên thread khác, `context` vẫn có thể truyền như **tham số/closure bất biến**. Trước một retry sau backoff, phải đọc lại `context.deadline().remaining()`; không tạo timeout mới 3 giây cho mỗi attempt.

**Lưu ý:** `Deadline` object chỉ mang thông tin thời gian; nó không tự hủy underlying I/O. Phải phối hợp request/transport timeout, cancellation và response cleanup.

### 24.2. Deadline trong Reactor Context

Nếu caller không muốn truyền tham số qua mọi operator, có thể giữ object deadline trong Reactor Context:

```java
Mono<Stock> stockMono = Mono.deferContextual(view -> {
    RequestContext requestContext =
            view.get(ReactorKeys.REQUEST_CONTEXT);

    Duration remaining =
            requestContext.deadline().remaining();
    if (remaining.isZero()) {
        return Mono.error(
                new java.util.concurrent.TimeoutException(
                        "Không còn budget"));
    }
    return inventoryWebClientCall(
            "SKU-42", remaining);
}).contextWrite(ctx -> ctx.put(
        ReactorKeys.REQUEST_CONTEXT, requestContext));
```

`requestContext` trong `contextWrite` là object đã được xác thực ở request boundary; `inventoryWebClientCall` là method được định nghĩa trong adapter. **`Mono.deferContextual` đánh giá ở subscription time**, nên remaining budget không bị chốt sớm lúc tạo pipeline.

Không lưu một `Deadline` dùng chung cho **mọi request** trong singleton Reactor Context; mỗi logical operation cần context riêng.

## 25. Timeout, retry và resubscription: giữ cùng logical context

Với WebClient/Reactor, `retryWhen` có thể **resubscribe** upstream. Nếu context được đặt bên ngoài chuỗi retry, những lần subscribe lại trong cùng logical operation vẫn có thể đọc cùng correlation ID và deadline.

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<Stock> operation = Mono.deferContextual(view -> {
    RequestContext requestContext =
            view.get(ReactorKeys.REQUEST_CONTEXT);
    Duration left = requestContext.deadline().remaining();
    if (left.isZero()) {
        return Mono.error(
                new java.util.concurrent.TimeoutException(
                        "Deadline hết trước attempt"));
    }
    return inventoryWebClientCall("SKU-42", left);
})
        .retryWhen(Retry.backoff(
                2, Duration.ofMillis(100))
                .filter(this::isRetryable))
        .contextWrite(ctx -> ctx.put(
                ReactorKeys.REQUEST_CONTEXT, requestContext));
```

`isRetryable(Throwable)` là method policy của adapter minh họa: chỉ cho phép những lỗi transient phù hợp và operation an toàn/idempotent. Đoạn code có tối đa 2 retries theo operator, nhưng **mỗi attempt vẫn phải kiểm tra deadline**, và tổng operation cần được giới hạn ở lớp ngoài nếu SLA yêu cầu.

### 25.1. Một correlation ID cho operation, attempt ID cho từng lần thử

Một logical request có thể tạo nhiều HTTP attempts. Giữ `correlationId` cho toàn operation để log nối được, còn `attemptNo` là metadata riêng mỗi attempt. **Không tạo trace ID mới tùy ý** mỗi lần retry khiến trace graph đứt; tracing instrumentation sẽ quản lý spans theo cấu hình, thường có thể tạo span cho từng outbound attempt.

### 25.2. Tránh dùng doOnError để tạo side effect sau retry

`doOnError` có thể chạy ở mỗi attempt, không chỉ một lần cuối. Nếu mỗi lỗi đều ghi “Order failed” hoặc tạo compensating transaction, bạn có thể thực thi side effect nhiều lần. Phân biệt **attempt failure** và **logical operation final failure**, tương tự cách phân biệt context operation và context attempt.

## 26. Cancellation và context cleanup không được quên

Khi caller hết deadline hoặc cancel request:

1. Phần xử lý không còn hữu ích phải ngừng schedule thêm work.
2. HTTP transport nhận tín hiệu cancel qua API hỗ trợ (JDK `sendAsync` future, OkHttp `Call.cancel()`, Reactor subscription).
3. Response/body stream được consume/close đúng lifecycle.
4. Những task/callback đến muộn **không ghi kết quả trái deadline**.
5. MDC/ThreadLocal đã install **được restore** dù callback thành công, lỗi hoặc throw.
6. Log/metric phản ánh đúng operation correlation và nguyên nhân timeout.

```mermaid
sequenceDiagram
    participant R as Incoming request
    participant C as Context snapshot
    participant H as HTTP client
    participant B as Callback
    R->>C: Capture cid + deadline
    C->>H: sendAsync / subscribe
    Note over R: Deadline expired
    R->>H: cancel/abort best effort
    H-->>B: Late success hoặc error
    B->>B: Install captured context
    B->>B: Check deadline, skip stale commit
    B->>H: Close response/body
    B->>B: Restore previous context
```

**Context cleanup và network cleanup là hai việc khác nhau**. Một `finally { MDC.clear(); }` không đóng socket. Ngược lại `Call.cancel()` không khôi phục MDC của dispatcher thread nếu callback đã đặt giá trị vào đó.

### 26.1. Reactor doFinally là lifecycle signal, không phải socket receipt

```java
Mono<Stock> observed = inventoryWebClientCall(
        "SKU-42", Duration.ofSeconds(2))
        .doFinally(signal -> {
            // Signal có thể là ON_COMPLETE, ON_ERROR, CANCEL.
            recordTermination(signal); // Hàm metric minh họa.
        });
```

`doFinally(CANCEL)` cho biết subscription được cancel, **không chứng minh backend chưa xử lý POST** hay connection đã được trả vào pool ngay tại nanosecond đó. Muốn chứng minh không leak, cần test/instrument HTTP connector và pool.

## 27. Khi context bị truyền sai, lỗi biểu hiện dưới tải cao như thế nào?

| Triệu chứng | Lỗi nền thường gặp | Cách chẩn đoán |
| --- | --- | --- |
| Log có `cid=null` ở callback | Callback chạy trên thread khác không được capture | Log thread/stage, kiểm tra wrapper |
| Log request B mang CID A | Không restore MDC trong worker hoặc interceptor giữ state | Test thread pool size 1, chạy liên tiếp A/B |
| Trace A có span từ request B | Trace context propagation sai hoặc reused mutable holder | So traceparent/spans và subscriber boundary |
| Tenant sai ở HTTP header | Lấy tenant từ stale ThreadLocal hoặc copy inbound header thiếu validation | Audit nguồn tenant và outgoing headers |
| `subscribeOn` gây mất MDC | Dựa vào ThreadLocal trên scheduler | Dùng Reactor Context/registered accessor |
| `contextWrite` không có hiệu lực | Đặt ở chain/subscription không bao upstream cần đọc | Kiểm tra vị trí operator và context keys |
| Future success log đúng, error log sai | Chỉ wrap success handler | Wrap `whenComplete`/`handle`/timeout path |
| Retry tạo CID khác | Tạo context mới cho từng attempt | Giữ operation ID, thêm attempt metadata |
| Cancellation xong vẫn log cập nhật đơn | Callback muộn không check state/deadline | Guard completion và resource cleanup |
| Metrics bùng nổ | Cho CID/SKU vào label | Dùng route template/status/error category |
| Request “ngẫu nhiên” thiếu quyền | ThreadLocal security không theo callback | Dùng security context integration/explicit authorization |

**Concurrency bugs thường không tái hiện khi chạy một request đơn lẻ**. Chúng xuất hiện lúc thread pool, Reactor event loop và HTTP connection được reuse bởi nhiều logical operations.

## 28. Pooling và connection reuse không phải nơi lưu request context

Một TCP/TLS connection được pool giữ sống có thể phục vụ request A rồi request B. Đó là mục tiêu của connection pooling, không phải lỗi. Lỗi phát sinh khi ứng dụng gắn **ngữ cảnh request A lên connection/client singleton** rồi quên thay/clear.

```mermaid
sequenceDiagram
    participant A as Request A / shop-a
    participant P as Shared HTTP connection pool
    participant I as Inventory
    participant B as Request B / shop-b
    A->>P: GET + cid A (per-request headers)
    P->>I: HTTP request A trên connection #1
    I-->>P: Response A
    P-->>A: Response A; release connection
    B->>P: GET + cid B (per-request headers)
    P->>I: HTTP request B trên connection #1 được reuse
    I-->>P: Response B
    P-->>B: Response B
```

**Đúng:** request A và B có headers/correlation ID riêng, cùng dùng connection #1. **Sai:** pool/client interceptor giữ `currentCid=A` trong field, khiến B gửi CID A. Với HTTP/2, các streams A và B còn có thể chạy **đồng thời trên cùng TCP/TLS connection**; vì vậy gắn tenant/auth/cid vào connection-wide mutable state càng nguy hiểm.

### 28.1. Connection pool context khác logging context

HTTP client connection manager quản lý DNS/TCP/TLS, route, socket lifecycle và pool limits. Reactor Context/MDC quản lý dữ liệu logic của operation. **Không phải vì cùng chữ context mà được phép dùng chúng thay thế nhau.**

Tương tự, connection acquire timeout, connect timeout hay TLS handshake timeout **không tự tạo/khôi phục MDC**. Hãy instrument network phases với tracing/Observation và vẫn giữ context propagation ở tầng thực thi.

## 29. Unit test ThreadLocal/MDC không rò qua thread được tái sử dụng

Một test quan trọng là dùng **chỉ một worker** để chắc chắn request A và B lần lượt sử dụng **cùng thread**, sau đó xác minh B không thấy MDC của A.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;

class MdcExecutorIsolationTest {
    @Test
    void restoresContextAcrossReusedWorker() {
        ExecutorService worker =
                Executors.newSingleThreadExecutor();
        try {
            MdcExecutor propagated = new MdcExecutor(worker);

            MDC.put("cid", "request-A");
            String a = CompletableFuture.supplyAsync(
                    () -> MDC.get("cid"), propagated).join();
            assertEquals("request-A", a);

            MDC.put("cid", "request-B");
            String b = CompletableFuture.supplyAsync(
                    () -> MDC.get("cid"), propagated).join();
            assertEquals("request-B", b);

            MDC.remove("cid");
            String empty = CompletableFuture.supplyAsync(
                    () -> MDC.get("cid"), propagated).join();
            assertNull(empty);

            // Quan sát trực tiếp thread thật sau các scoped tasks.
            assertNull(CompletableFuture.supplyAsync(
                    () -> MDC.get("cid"), worker).join());
        } finally {
            MDC.clear();
            worker.shutdownNow();
        }
    }
}
```

Ở đây `MdcExecutor` là class của mục 7. `shutdownNow()` chỉ là cleanup cho executor riêng do **test sở hữu**, không phải mẫu để shutdown executor dùng chung mỗi khi một HTTP call timeout.

Test đảm bảo:

1. A thấy CID A.
2. B thấy CID B, không phải CID A.
3. Một task trống MDC không “nhận ké” CID trước.
4. Worker thực sau các task không còn CID bị bỏ quên.

### 29.1. Inject exception rồi xác nhận cleanup

Thêm kịch bản task ném `RuntimeException` ở giữa:

```java
MDC.put("cid", "request-error");

CompletableFuture<String> failed =
        CompletableFuture.supplyAsync(() -> {
            throw new IllegalStateException("simulated failure");
        }, propagated);

assertThrows(
        java.util.concurrent.CompletionException.class,
        failed::join);

MDC.remove("cid");
assertNull(CompletableFuture.supplyAsync(
        () -> MDC.get("cid"), worker).join());
```

Mã trên là **phần thêm vào test có `worker`/`propagated` đã khai báo**, không phải test độc lập. Nếu quên `finally` trong decorator, test lỗi thường để lại giá trị MDC trên worker và fail tại assertion sau.

## 30. Unit test CompletableFuture: callback chạy trên thread bất kỳ

Muốn chứng minh helper `ContextCallbacks.withCurrentMdc` thật sự capture lúc **đăng ký**, không phụ thuộc thread hoàn tất future:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;

class CallbackContextTest {

    @Test
    void callbackKeepsRegisteringRequestContext() {
        ExecutorService worker =
                Executors.newSingleThreadExecutor();
        try {
            CompletableFuture<String> source =
                    new CompletableFuture<>();

            MDC.put("cid", "logical-A");
            CompletableFuture<String> observed =
                    source.thenApplyAsync(
                        ContextCallbacks.withCurrentMdc(
                                value -> MDC.get("cid") + ":" + value),
                        worker);

            // Future hoàn tất ở thread không có request MDC.
            MDC.remove("cid");
            worker.execute(() -> source.complete("done"));

            assertEquals("logical-A:done", observed.join());
            assertNull(CompletableFuture.supplyAsync(
                    () -> MDC.get("cid"), worker).join());
        } finally {
            MDC.clear();
            worker.shutdownNow();
        }
    }
}
```

Thử thêm ba biến thể:

- Future đã hoàn tất **trước khi** đăng ký callback.
- Future hoàn tất exceptional/timeout, dùng `handle` hoặc `whenComplete`.
- Caller cancel ngay trước khi response hoàn tất; callback không được cập nhật state đã hết hạn.

Với `thenApplyAsync`, callback chạy trên executor chỉ định, nhưng **capture diễn ra khi tạo wrapper**. Điều này khắc phục lỗi snapshot ở `Executor.execute(...)` nếu chính một network thread không có MDC là nơi submit callback.

### 30.1. Test race không được dựa vào Thread.sleep

Dùng `CountDownLatch` hoặc barrier để buộc hai sự kiện timeout/callback tới gần nhau. Assert:

1. Chỉ một nhánh hoàn tất logical result.
2. Late callback dùng context đúng nếu cần ghi log.
3. Body/connection được close ngay cả khi kết quả không còn được chấp nhận.
4. Worker không giữ MDC của request đã kết thúc.

`CompletableFuture.complete(...)` trả `false` khi kết quả đã hoàn tất, có thể dùng để phân biệt callback thắng/thua race. **Đừng dựa vào việc “thường callback về trước timeout”** để bỏ kiểm tra state.

## 31. StepVerifier: Reactor Context không trộn giữa subscribers

Với `reactor-test` và JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

class ReactorContextIsolationTest {

    @Test
    void contextFollowsSubscriptionAcrossScheduler() {
        Mono<String> source = Mono.deferContextual(view ->
                Mono.just(view.get(
                        ReactorKeys.CORRELATION_ID)));

        Mono<String> requestA = source
                .subscribeOn(Schedulers.boundedElastic())
                .publishOn(Schedulers.parallel())
                .contextWrite(ctx -> ctx.put(
                        ReactorKeys.CORRELATION_ID, "req-A"));

        Mono<String> requestB = source
                .subscribeOn(Schedulers.boundedElastic())
                .publishOn(Schedulers.parallel())
                .contextWrite(ctx -> ctx.put(
                        ReactorKeys.CORRELATION_ID, "req-B"));

        StepVerifier.create(requestA)
                .expectNext("req-A")
                .verifyComplete();
        StepVerifier.create(requestB)
                .expectNext("req-B")
                .verifyComplete();
    }
}
```

Test chỉ chứng minh **giá trị trong Reactor Context** đi theo subscription; nó không tự chứng minh MDC hay OpenTelemetry span được cài vào thread khi logger chạy.

### 31.1. Test không có context

Nếu operator yêu cầu một key bắt buộc mà subscriber chưa cung cấp, `ContextView.get(key)` có thể ném lỗi. Với metadata tùy chọn, dùng `getOrDefault` hoặc `hasKey`; với tenant/security context bắt buộc, **fail closed** thay vì âm thầm dùng tenant mặc định.

```java
Mono<String> optionalCid =
        Mono.deferContextual(view ->
                Mono.just(view.getOrDefault(
                        ReactorKeys.CORRELATION_ID, "missing")));

StepVerifier.create(optionalCid)
        .expectNext("missing")
        .verifyComplete();
```

**Không dùng `"missing"` làm tenant/account ID.** Giá trị fallback ở đây chỉ dành cho correlation trong log, giúp chẩn đoán thiếu context.

## 32. HTTP integration test: đúng correlation header cho từng request

`StepVerifier` kiểm tra Reactor Context, nhưng không chứng minh WebClient filter thực sự gắn header vào HTTP request. Dùng **MockWebServer** (OkHttp 4.x `mockwebserver`) hoặc WireMock để nhận request qua socket thật:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;

class CorrelationHeaderIntegrationTest {

    @Test
    void sendsHeaderFromReactorContext() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody(
                        "{\"sku\":\"SKU-42\",\"available\":3}")
                    .addHeader("Content-Type", "application/json"));

            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .filter((request, next) ->
                        reactor.core.publisher.Mono.deferContextual(view -> {
                            String cid = view.get(
                                    ReactorKeys.CORRELATION_ID);
                            var outbound =
                                    org.springframework.web.reactive
                                            .function.client.ClientRequest
                                            .from(request)
                                            .header("X-Correlation-Id", cid)
                                            .build();
                            return next.exchange(outbound);
                        }))
                    .build();

            Stock result = client.get()
                    .uri("/v1/stocks/{sku}", "SKU-42")
                    .retrieve()
                    .bodyToMono(Stock.class)
                    .contextWrite(ctx -> ctx.put(
                            ReactorKeys.CORRELATION_ID, "req-A"))
                    .block(Duration.ofSeconds(3));

            assertNotNull(result);
            var received = server.takeRequest(
                    2, TimeUnit.SECONDS);
            assertNotNull(received);
            assertEquals("req-A",
                    received.getHeader("X-Correlation-Id"));
        }
    }
}
```

`block(Duration)` ở đây chạy trên **JUnit test thread**, không phải WebFlux event loop, và chỉ dùng để lấy kết quả trong test. Trong WebFlux handler production, giữ `Mono`/`Flux` thay vì blocking.

**Cẩn trọng API version:** MockWebServer 4.x cung cấp `okhttp3.mockwebserver.MockWebServer`/`MockResponse`; với các dòng OkHttp mới, artifact/package có thể khác. Quan trọng là test server có socket thật và đếm được request/headers, không phải một thư viện cụ thể.

### 32.1. Test hai request thực sự song song

Thêm hai request có CID A/B, cho server giữ response bằng latch hoặc delay xác định. Assert **mỗi HTTP request có header đúng**, dù connections/threads được reuse. Sau đó cho request C không có CID, kiểm tra nó **không nhận ké** CID A/B từ interceptor hoặc event loop.

### 32.2. MockRestServiceServer kiểm tra được gì?

Với `RestClient`, `MockRestServiceServer` có thể kiểm URI, headers, method và error mapping **ở tầng request factory đã được mock**. Nó hữu ích cho contract của interceptor, nhưng **không kiểm chứng được TCP/TLS, connection pool reuse hoặc race thật của async callbacks**. Muốn chứng minh vấn đề concurrency/network, dùng thêm HTTP server thực, instrumentation và controlled delays.

## 33. Test automatic context propagation có cô lập môi trường

`Hooks.enableAutomaticContextPropagation()` và `ContextRegistry` có tác dụng ở cấp JVM; nếu một test bật hook, test khác có thể chịu ảnh hưởng nếu không cleanup. Cần:

1. Test helper manual propagation **không phụ thuộc global hook**.
2. Test integration framework propagation trong Spring application context riêng, hoặc JVM/test suite có setup/teardown chủ sở hữu hook rõ.
3. Đăng ký accessor một lần với key nhất quán, không đăng ký đè ngẫu nhiên giữa test chạy song song.
4. Không gọi `Hooks.disableAutomaticContextPropagation()` tùy tiện trong test nếu framework/app khác đang sở hữu hook.
5. Kiểm tra cả `onNext`, `onError`, cancellation và đổi scheduler.
6. Đo performance overhead khi throughput cao và logs dày.

**Hook giúp bridge đúng những ThreadLocal đã có accessor, không có nghĩa mọi callback ngoài Reactor được bảo vệ.** JDK `sendAsync`, OkHttp dispatcher và executor do code khác tạo vẫn cần kiểm tra cơ chế propagation riêng.

### 33.1. Test một subscriber thiếu key không nhận key của subscriber trước

Trong cùng một event loop, chạy subscription A với CID, rồi B không có CID. B phải nhận giá trị mặc định logging như `missing` hoặc lỗi context bắt buộc tùy policy — **không được nhìn thấy CID A**. Nếu test fail, xem lại code đã đặt MDC mà quên restore, accessor reset, hoặc đã lưu `ContextView` trong singleton.

## 34. Test phân quyền đa tenant và chống rò dữ liệu

Đối với tenant/security context, kiểm thử **không chỉ correlation header**. Tạo hai request đã xác thực `shop-a` và `shop-b`, schedule chúng xen kẽ trên cùng executor và WebClient connection pool:

| Trường hợp | Dữ liệu phải đúng | Không được xảy ra |
| --- | --- | --- |
| A đọc SKU thuộc A | Tenant A từ trusted authentication | Không dùng tenant B |
| B đọc SKU thuộc B | Tenant B từ trusted authentication | Không dùng tenant A |
| A timeout/cancel, B tiếp tục | B có context và deadline của B | Callback A update state của B |
| HTTP connection reused | Header request B chứa CID B | Connection giữ header A |
| Backend trả 403 | Caller nhận lỗi quyền | Fallback trả dữ liệu tenant khác |
| Missing authenticated tenant | Fail closed | Ngầm dùng tenant mặc định |
| Callback lỗi sau khi request kết thúc | Log A đúng snapshot, cleanup worker | MDC A lây sang request C |

Đây là kiểm thử ranh giới bảo mật, **không phải chỉ benchmark concurrency**. Nếu ứng dụng cho phép tenant ID trong header, test phải chứng minh middleware **xác thực/ủy quyền** nó trước khi adapter dùng, hoặc lấy tenant từ token/identity đã xác minh.

### 34.1. Không lưu SecurityContext vào shared map của singleton

Một `ConcurrentHashMap<String, RequestContext>` toàn cục không tự giải quyết lifecycle. Nó có thể giữ security identity/token lâu hoặc trả sai khi key trùng. Dùng context theo operation và cơ chế security chính thống; chỉ lưu state bền vững nếu có TTL, ownership, giới hạn memory và policy bảo mật rõ.

## 35. Quan sát context propagation dưới tải

Một dashboard chỉ nhìn HTTP latency/5xx có thể bỏ sót việc log trace rời rạc hay tenant bị ghi sai. Một số tín hiệu:

| Metric/trace/log signal | Câu hỏi |
| --- | --- |
| Tỷ lệ logs thiếu `correlationId` | Callback/stage nào không có context? |
| Số trace orphan spans | Parent trace context có bị mất? |
| Header `traceparent` trên outbound calls | Tracing instrumentation có được gắn thật? |
| Request CID khác outbound CID | Context có bị lẫn giữa request/connection reuse? |
| Async queue wait + active threads | Delay/cancel có làm context sống quá lâu? |
| HTTP client in-flight/cancel count | Callback nào đến sau deadline? |
| MDC cleanup failure (test) | Worker có giữ giá trị sau scope không? |
| Tenant mismatch (security audit) | Có xử lý dưới identity sai không? |
| Retry attempt count | Các attempt có giữ logical operation context? |
| Tracing baggage size/cardinality | Có metadata nhạy cảm hay kích thước quá lớn? |
| Observability overhead | Copy MDC/restore có tạo CPU/alloc bất thường? |

**Không dùng CID hoặc user ID làm metric label**. Chúng có cardinality gần như số request, gây bùng nổ time-series. CID phù hợp ở structured logs/traces; metric nên gắn route template, client name, method, outcome và error category có tập giá trị hữu hạn.

### 35.1. Độ trễ propagation cũng là chi phí

Capture/copy MDC map, khôi phục ThreadLocal cho mỗi callback và tạo spans đều có chi phí. Với 10.000 callbacks/giây, không nên chép một map 200 keys vào mỗi stage. Tối giản context, chỉ đăng ký accessor cần thiết và đo CPU/allocations/GC trước khi bật global instrumentation.

### 35.2. Không để context logging làm nghẽn event loop

Logging đồng bộ quá nhiều tại `reactor-http-nio` hoặc xử lý nặng trong tracing callback có thể làm p99 latency tăng. Dùng async logging có giới hạn, sampling theo policy và không log nguyên HTTP body. Quan sát phải phục vụ vận hành, không biến thành bottleneck mới.

## 36. Callback lỗi: capture/restore không được chỉ nằm trên đường thành công

Một HTTP client chịu sự cố mạng có thể thất bại trước khi có bất kỳ response: DNS không phân giải, TCP connect bị từ chối, TLS handshake thất bại, pool acquire timeout hoặc read timeout. Nếu chỉ wrap `thenApply` thành công, log ở nhánh lỗi thường thiếu context.

Một helper cho callback cả success và error:

```java
import java.util.Map;
import java.util.function.BiConsumer;
import org.slf4j.MDC;

public final class CompletionContexts {
    private CompletionContexts() {}

    public static <T> BiConsumer<T, Throwable> withCurrentMdc(
            BiConsumer<T, Throwable> action) {
        Map<String, String> captured =
                MDC.getCopyOfContextMap();

        return (value, error) -> {
            Map<String, String> previous =
                    MDC.getCopyOfContextMap();
            try {
                if (captured == null || captured.isEmpty()) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                action.accept(value, error);
            } finally {
                if (previous == null || previous.isEmpty()) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    }
}
```

Đăng ký callback trước khi request context bị clear:

```java
CompletableFuture<HttpResponse<String>> pending =
        httpClient.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());

pending.whenComplete(
        CompletionContexts.withCurrentMdc((response, error) -> {
            if (error != null) {
                log.warn("Inventory call failed: {}",
                        error.getClass().getSimpleName());
                return;
            }
            log.info("Inventory HTTP status {}",
                    response.statusCode());
        }));
```

**Không log `Throwable.getMessage()` hoặc raw response body** nếu có thể chứa URI nhạy cảm, token, PII hoặc payload từ upstream. Wrapper ở trên truyền MDC cho logging, **không tự quyết định retry/cancellation**. Với các completion stages trả giá trị, cần chuyển exception đúng thay vì “nuốt lỗi để tiếp tục”.

### 36.1. Completion callback có thể chạy inline

Nếu future đã hoàn tất khi `whenComplete` được đăng ký, callback có thể thực thi trên chính thread đăng ký. Mẫu restore previous bảo vệ cả trường hợp đó: kết thúc callback sẽ trả MDC của thread caller về trạng thái trước khi cài snapshot.

### 36.2. Error callback vẫn phải cleanup network resource

Nếu callback nhận `HttpResponse<InputStream>` sau khi caller đã hết deadline, **đóng stream** dù không còn parse. Nếu OkHttp `onResponse` đến muộn, **đóng `Response` trong `try-with-resources`**. Nếu WebClient subscription cancel, kiểm tra connector release body/buffer. Không có cơ chế truyền context nào thay thế trách nhiệm tài nguyên.

## 37. Ma trận lỗi HTTP, tải và sự lan truyền ngữ cảnh

| Tình huống | Đường thực thi/callback | Kỳ vọng context và cleanup |
| --- | --- | --- |
| Sync RestClient trả 200 | Cùng thread caller | CID đúng, interceptor header đúng, response hoàn tất |
| RestClient chạy trong executor | Thread pool worker | Snapshot đúng khi dispatch, restore trong `finally` |
| Executor queue đầy | Rejected task trước HTTP | Không gửi request, log CID của caller, không leak worker |
| CompletableFuture hoàn tất trước đăng ký | Callback có thể chạy inline | Không phá MDC gốc của caller |
| CompletableFuture hoàn tất trên I/O thread | Callback chạy ngoài request thread | Capture từ lúc đăng ký, không lấy MDC của I/O thread |
| JDK sendAsync DNS fail | Exceptional completion, không có HTTP status | CID đúng ở error handler, không bịa status 500 |
| TCP connect timeout | Exception ở transport | Trace/correlation đúng, không retry vô hạn |
| TLS cert không hợp lệ | TLS validation failure | Không bypass TLS verification, log an toàn |
| HTTP 429 và `Retry-After` | Response error qua decoder/callback | Cùng logical CID ở các attempt, quota/deadline riêng |
| HTTP 503 sau retry | Nhiều attempts | Cùng CID operation, attempt metadata riêng |
| Gateway trả `504` | Có HTTP response thật | Ghi status từ gateway, không nhầm local timeout |
| Response 200 nhưng JSON sai | Decoder exception sau headers | Lỗi gắn đúng CID, không ghi success giả |
| Body stream trả nhỏ giọt | Subscription giữ connection lâu | Deadline, cancellation, buffer release |
| Caller cancel trước callback | Late completion | Không ghi state muộn, MDC restore, body close |
| Reactor `publishOn` đổi thread | Scheduler khác nhau | `ContextView` vẫn đúng, MDC chỉ đúng khi bridge |
| `contextWrite` đặt sai chain | Subscriber thiếu key | Fail rõ hoặc logging default, không dùng tenant cũ |
| Hai subscribers cùng scheduler | Event loop reuse | A và B không trộn CID hoặc principal |
| OkHttp dispatcher reuse | Callback trên shared pool | Install/restore MDC của từng callback |
| HTTP/2 multiplex | Nhiều streams trên một connection | Header/context per stream/request, không connection-wide state |
| Tenant A và B cùng gọi gateway | Security boundary | Không dùng MDC làm tenant authority, không lộ dữ liệu chéo |
| Tracing instrumentation tắt | Không có `traceparent` outbound | Chẩn đoán thiếu instrumentation, MDC alone không đủ |
| Auto propagation hook không đăng ký key | MDC không bridge | Test và cấu hình accessor đúng, không giả tự hoạt động |
| Request đã hết deadline trong queue | Task chạy muộn | Không phát HTTP attempt, log operation đúng |
| Servlet request đi vào WebFlux | Thay đổi execution model | Chuyển đúng context ở ranh giới, không copy mọi ThreadLocal |

**Với mỗi lỗi, kiểm tra cả hai chiều:** thông tin **có đến nơi cần** và **không ở lại nơi không nên**. Một bài test chỉ assert `MDC.get("cid") != null` chưa đủ; CID có thể thuộc request khác.

## 38. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “ThreadLocal nghĩa là request-local.” | ThreadLocal gắn với thread, mà thread pool được tái sử dụng cho nhiều request. |
| “MDC tự truyền qua `CompletableFuture`.” | Không mặc định; cần snapshot và restore/context integration. |
| “`InheritableThreadLocal` giải quyết tất cả thread pool.” | Chỉ liên quan khởi tạo thread con, không mỗi lần reuse worker. |
| “Executor wrapper là đủ cho mọi callback.” | Future có thể được hoàn tất/schedule trên I/O thread không có context; cần capture khi đăng ký callback. |
| “Chỉ wrap success callback là đủ.” | Timeout, HTTP 4xx/5xx, TLS và cancellation cũng cần context/cleanup. |
| “`MDC.clear()` ở callback luôn đúng.” | Callback lồng nhau có thể cần restore previous context, không xóa của caller. |
| “Reactor Context chính là ThreadLocal.” | Context thuộc subscriber chain, không thuộc một thread cố định. |
| “`publishOn` làm mất Reactor Context.” | Context theo subscription vẫn có; MDC không tự có. |
| “`contextWrite` sửa một global map cho toàn ứng dụng.” | Tạo context bất biến theo subscription và tác động upstream theo vị trí. |
| “Một `Mono` object dùng lại sẽ dùng chung CID.” | Mỗi subscription có context riêng nếu code đúng. |
| “`deferContextual` đọc MDC.” | Nó đọc `ContextView`, không tự đọc ThreadLocal. |
| “`Hooks.enableAutomaticContextPropagation` tự truyền mọi secret.” | Chỉ những accessor/context được hỗ trợ; truyền secret tùy tiện là sai. |
| “`contextCapture` luôn lấy context từ thread tạo `Mono`.” | Thời điểm capture phụ thuộc subscription/operator semantics. |
| “MDC traceId tự sinh W3C `traceparent`.” | Tracing SDK/instrumentation quản lý trace/span propagation. |
| “traceparent là credential xác thực.” | Trace headers chỉ phục vụ observability, không cấp quyền. |
| “Baggage thích hợp để mang access token.” | Baggage có thể được truyền/log qua nhiều hop, cần whitelist và tránh secrets. |
| “Có CID nghĩa tenant/auth đúng.” | Correlation ID không chứng minh danh tính hoặc quyền. |
| “Copy mọi inbound header sang outbound là tiện và an toàn.” | Có thể rò token/cookie/tenant identity sang host khác. |
| “Một RestClient singleton nên giữ currentCid trong field.” | Singleton dùng chung; state mutable per request gây data race. |
| “Connection pool giữ context của caller.” | Pool giữ socket/route, không phải identity của từng HTTP request. |
| “Future timeout đồng nghĩa callback và HTTP đã dừng.” | Có thể còn task/connection đang chạy; cần cancel/cleanup riêng. |
| “Retry được phép tạo request context mới hoàn toàn.” | Giữ logical CID/deadline, thêm attempt metadata. |
| “Dùng MDC làm Deadline là đủ.” | Deadline là dữ liệu/điều kiện logic, không chỉ String để log. |
| “Không cần test nhiều request vì code từng request đúng.” | Rò context chỉ lộ rõ khi thread/callback/connection reuse và chạy đồng thời. |
| “CID là nhãn metric tốt để tra lỗi.” | CID có cardinality cao, phù hợp logs/traces hơn metric labels. |
| “TaskDecorator truyền luôn SecurityContext và transaction.” | Decorator minh họa chỉ truyền MDC; security/transaction có semantics riêng. |
| “Virtual thread tự xử lý context ở mọi callback.” | Cùng virtual thread giữ ThreadLocal, nhưng chuyển sang task/callback khác vẫn cần cơ chế. |

## 39. Checklist triển khai production

1. **Boundary:** Đã biết inbound request chạy Servlet thread, reactive subscriber hay callback/future nào?
2. **Context types:** Correlation, tracing, tenant, security và deadline có được phân biệt rõ?
3. **Source of truth:** Tenant/principal đã được verify; không dựa vào MDC hoặc header không tin cậy để phân quyền?
4. **Thread pool:** Mọi task dùng executor nào; có bounded queue, proper cancel và MDC restore?
5. **Capture timing:** Snapshot được lấy khi logical request context còn hiệu lực, không ở thread completion thiếu context?
6. **Future callbacks:** Success, error, timeout, cancel và late callback có đúng correlation và cleanup?
7. **Reactor:** `contextWrite/deferContextual` đúng vị trí; không dùng ThreadLocal làm source of truth trong `flatMap`?
8. **Schedulers:** Có chuyển `publishOn/subscribeOn`, `boundedElastic` hoặc thực thi blocking trong event loop?
9. **WebClient filters:** Header được gắn **per request/subscription**, không lấy giá trị từ singleton mutable field?
10. **RestClient/Feign/JDK/OkHttp:** Mỗi transport có interceptor/instrumentation phù hợp; không giả auto propagation ở mọi client?
11. **Tracing:** Traceparent/tracestate và spans được tạo/inject/extract bằng SDK chính thống?
12. **Baggage:** Có whitelist, giới hạn kích thước và không chứa access token, PII, bí mật?
13. **Security:** Không forward bearer token sang origin khác nếu audience/quyền không phù hợp?
14. **Deadline:** Dữ liệu thời gian được truyền bằng typed context/argument, kiểm tra trước retry/queue/HTTP dispatch?
15. **Cancellation:** Operation hết hạn được cancel best effort, response/body/buffer được close, không phát side effect muộn?
16. **Retry:** Mỗi attempt giữ logical CID/deadline, không tạo duplicate POST và có attempt budget?
17. **Pool/reuse:** HTTP connection/client singleton không giữ current tenant/correlation trong shared mutable state?
18. **Leak prevention:** MDC, ThreadLocal, ContextRegistry accessors và hook được cài/restore đúng lifecycle?
19. **Tests:** Có test single-thread executor reuse, future completion race, Reactor subscriber isolation và HTTP header qua test server?
20. **Load:** Tỷ lệ logs thiếu CID, orphan spans, CPU overhead và metric cardinality được theo dõi?
21. **Runbook:** Khi thấy CID lẫn giữa request, có cách tái hiện bằng latch, thread pool size 1 và tracing không?
22. **Version:** API Reactor/Micrometer/Spring Security tracing được đối chiếu với dependency đang dùng?

## 40. Bài tập tự thực hành

**Bối cảnh:** Order API xử lý 500 request/giây, phục vụ hai tenant `shop-a` và `shop-b`. Mỗi request gọi Inventory bằng WebClient rồi gọi Pricing qua một SDK chỉ có API callback. Để theo dõi, yêu cầu mọi log có cùng `correlationId` của logical request; tenant phải được xác thực; overall deadline là 1,5 giây. Hệ thống đang gặp ba lỗi:

- Log Pricing callback đôi khi mang CID của một request khác.
- Một số WebClient requests thiếu `X-Correlation-Id` sau khi thêm `publishOn`.
- Retry lần hai của Inventory chạy sau khi caller đã timeout, tiêu thêm connection.

**Câu hỏi:**

1. Vì sao dùng `MDC.put` trong controller không đủ với `WebClient.publishOn` và SDK callback?
2. Context nào nên nằm trong typed `RequestContext`? Context nào thuộc tracing SDK?
3. Hãy viết `WebClient` filter đọc `Reactor Context` ở subscription time và gắn CID per request.
4. Với SDK callback, bạn capture CID lúc dispatch hay lúc callback thực thi? Vì sao?
5. Với `CompletableFuture.thenApplyAsync`, wrapper Executor capture ở `execute` có luôn đủ không?
6. Làm sao chứng minh `shop-b` không bao giờ đọc nhầm tenant `shop-a` khi pool size 1?
7. Làm sao giữ cùng deadline cho attempt 1 và retry attempt 2?
8. Nếu callback tới sau khi deadline hết, có cần đóng response body và ghi log không?
9. Cần metric/tracing nào để phát hiện error callback thiếu context?
10. Vì sao không đưa `correlationId` vào metric label?

**Gợi ý giải:**

- Giữ `RequestContext(correlationId, tenantId, actorId, deadline)` đã xác thực ở ứng dụng, không dùng MDC làm dữ liệu phân quyền.
- Với Reactor, đặt `contextWrite` trên chain được subscribe; filter dùng `Mono.deferContextual`. `publishOn` không làm mất Reactor Context.
- SDK callback capture immutable snapshot **trước dispatch**, cài MDC trong scope `try/finally`, restore previous ở cả success và error.
- Với future, có thể capture **khi đăng ký callback**, không phụ thuộc thread complete sau đó.
- Dùng executor single-thread, request A/B xen kẽ, assert CID/header đúng, kiểm tra worker MDC rỗng sau mỗi task.
- Truyền cùng `Deadline` qua các attempts; kiểm tra remaining trước retry và cancel underlying I/O khi không còn thời gian.
- Callback muộn chỉ cleanup/log theo ngữ cảnh đúng, không cập nhật nghiệp vụ đã quá hạn.
- Dùng tracing instrumentation cho spans và W3C headers; không coi correlation ID hay baggage là security credential.
- Metric label dùng client name, route template, outcome và error category; CID giữ trong logs/traces.

## 41. Tổng kết

**Truyền ngữ cảnh đúng là vấn đề sở hữu và vòng đời, không đơn thuần là copy một biến String.**

- **`ThreadLocal`/MDC** gắn với thread. Khi thread pool được tái sử dụng, phải **capture khi dispatch, install khi thực thi và restore trong `finally`** để không rò thông tin giữa các request.
- **`CompletableFuture`, JDK HttpClient `sendAsync` và OkHttp Callback** có thể hoàn tất trên thread khác; nên **capture khi đăng ký callback**, không dựa vào MDC của network/completion thread.
- **`Reactor Context`** là context bất biến theo subscription, được đọc qua `deferContextual/ContextView` và bổ sung bằng `contextWrite`. Nó có thể đi theo reactive chain qua `publishOn/subscribeOn`, nhưng **không tự biến MDC thành context theo subscriber**.
- **Micrometer Context Propagation** có thể bridge ThreadLocal được đăng ký với Reactor Context, nhưng cần đúng version, hook, accessor, cleanup và test; không phải phép truyền mọi biến/secret tự động.
- **Tracing**, **correlation ID**, **tenant/security** và **deadline** có ý nghĩa khác nhau. Trace context không phải quyền truy cập; MDC không phải nguồn dữ liệu nghiệp vụ; deadline phải điều khiển timeout/retry/cancellation thật.

Trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, một HTTP client đáng tin cậy cần bảo đảm cả **sự đúng đắn của dữ liệu trên từng request** lẫn **sự cách ly giữa những request đồng thời**. Một implementation chỉ hoàn thành khi test chứng minh context không mất trên callback, không lẫn qua thread/connection reuse, không bị giữ sau timeout, và không tạo thêm lỗi bảo mật hoặc tải thừa trong quá trình quan sát.
