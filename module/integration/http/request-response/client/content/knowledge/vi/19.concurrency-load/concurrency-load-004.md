# Virtual thread trong Java 21 và lời gọi HTTP blocking

Một ứng dụng tích hợp dịch vụ thường phải chờ nhiều HTTP response cùng lúc. Với mô hình thread truyền thống, mỗi lời gọi blocking có thể giữ một platform thread trong suốt thời gian chờ mạng. Khi số lời gọi đồng thời tăng cao, ứng dụng cần nhiều thread, stack memory và chi phí lập lịch hơn. Java 21 đưa **virtual threads** thành tính năng chính thức, giúp giữ phong cách code đồng bộ dễ đọc mà vẫn phục vụ nhiều tác vụ I/O đang chờ.

Trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, chủ đề này kết nối thiết kế HTTP client tin cậy với **đồng thời và tải**: URI, header, phương thức, response, xác thực, timeout, retry, connection pool, xử lý lỗi, quan sát và kiểm thử. Ta tập trung JDK HttpClient, Spring RestClient/RestTemplate, Apache HttpClient 5 classic và Spring Cloud OpenFeign đồng bộ trên Java 21/Spring Boot 3.3; đồng thời phân biệt với WebClient reactive.

**Virtual thread làm chi phí chờ của một tác vụ blocking thấp hơn; nó không làm upstream xử lý nhanh hơn, không tạo thêm connection pool capacity và không thay thế giới hạn concurrency, deadline hay rate limit.**

## 1. Platform thread và virtual thread khác nhau thế nào?

**Platform thread** là thread được JVM ánh xạ gần với thread của hệ điều hành. Một platform thread thường giữ stack và tài nguyên tương đối đáng kể trong suốt vòng đời. Nếu một HTTP call blocking chờ response 2 giây, thread đó vẫn tồn tại trong lúc chờ.

**Virtual thread** là thread nhẹ được JVM quản lý. Nhiều virtual threads có thể được lập lịch luân phiên trên một số lượng platform threads nhỏ hơn, được gọi là **carrier threads**. Khi virtual thread thực hiện một thao tác blocking được JDK hỗ trợ, JVM thường có thể *unmount* virtual thread khỏi carrier, để carrier chạy một virtual thread khác. Khi I/O sẵn sàng, virtual thread được tiếp tục trên một carrier phù hợp.

```mermaid
flowchart TB
    subgraph V["Các virtual threads — một tác vụ cho mỗi thread"]
      A["VT-1: chờ Inventory"]
      B["VT-2: chờ Pricing"]
      C["VT-3: parse response"]
      D["VT-4: chờ Payment"]
      E["VT-5: chờ pool permit"]
    end
    V --> S["JVM scheduler"]
    S --> P1["Carrier platform thread 1"]
    S --> P2["Carrier platform thread 2"]
    S --> P3["Carrier platform thread 3"]
    P1 --> OS["OS threads / CPU"]
    P2 --> OS
    P3 --> OS
```

Sơ đồ chỉ mô tả ý tưởng. Virtual thread không phải một platform thread bị “đổi tên”; JVM quản lý việc lập lịch và gắn nó lên carrier threads.

| Đặc điểm | Platform thread | Virtual thread |
|---|---|---|
| Quản lý | Chủ yếu gắn với OS thread | JVM scheduler quản lý |
| Chi phí tạo/chờ | Cao hơn tương đối | Thấp hơn đáng kể cho nhiều tác vụ chờ |
| Blocking I/O | Thường giữ OS thread | Nhiều thao tác JDK có thể unmount virtual thread |
| Phù hợp | CPU-bound, thread affinity hoặc thư viện đặc thù | Nhiều tác vụ I/O-bound, code blocking |
| Có nên tạo pool để tái sử dụng? | Thường có | **Không nên pool virtual threads**; tạo một virtual thread cho mỗi task |
| Giới hạn downstream | Không tự giới hạn | Không tự giới hạn |

Virtual thread vẫn là một Java Thread: có tên, stack trace, ThreadLocal, interrupt status và các API quen thuộc. Sự khác biệt nằm ở cách JVM lập lịch và chi phí duy trì số lượng lớn thread đang chờ.

## 2. Tạo virtual thread trong Java 21

Java 21 cung cấp API ổn định qua `Thread.ofVirtual()` và `Executors.newVirtualThreadPerTaskExecutor()`.

### 2.1. Tạo một virtual thread

```java
Thread task = Thread.ofVirtual()
        .name("inventory-check")
        .start(() -> {
            System.out.println(
                    "virtual = " + Thread.currentThread().isVirtual());
            callInventoryBlocking();
        });

task.join();
```

Thread.currentThread().isVirtual() trả về true khi code đang chạy trên virtual thread. join() ở đây khiến caller chờ task hoàn tất; nếu caller cũng là virtual thread và thao tác blocking được hỗ trợ, JVM có thể unmount nó trong lúc chờ.

### 2.2. Một virtual thread cho mỗi task

Cách thường dùng cho batch hoặc application service:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {

    Future<Stock> inventory = executor.submit(
            () -> inventoryGateway.getStock("SKU-100"));

    Future<Price> pricing = executor.submit(
            () -> pricingGateway.getPrice("SKU-100"));

    Stock stock = inventory.get();
    Price price = pricing.get();

    buildQuote(stock, price);
}
```

Các phương thức inventoryGateway.getStock(...) và pricingGateway.getPrice(...) là blocking calls trong ví dụ. Executor tạo một virtual thread mới cho từng task được submit; nó không phải thread pool có số worker cố định.

ExecutorService hỗ trợ AutoCloseable từ Java 19, vì vậy try-with-resources có thể đóng executor và chờ các task kết thúc theo semantics của close(). Trong server chạy lâu, không tạo/đóng executor ở từng HTTP request; hãy quản lý executor theo application lifecycle hoặc dùng cơ chế task execution do Spring Boot cấu hình.

### 2.3. Virtual thread không phải tài nguyên vô hạn

newVirtualThreadPerTaskExecutor() không áp một giới hạn concurrency hữu hạn cho upstream. Nếu một triệu task được submit, executor có thể tạo rất nhiều virtual threads, khiến memory, request context, queue, socket và downstream chịu áp lực.

Cần phân biệt:

- **Virtual thread:** chi phí thực thi và chờ của task.
- **Executor/admission control:** có nhận task mới hay không.
- **Bulkhead/semaphore:** số operations được phép chạy đồng thời tới một dependency.
- **Connection pool:** số HTTP connections có thể được thuê/tái sử dụng.
- **Rate limiter:** số request được gửi trong một đơn vị thời gian.
- **Timeout/deadline:** thời gian tối đa cho từng pha hoặc toàn operation.

Virtual thread giúp xử lý nhiều tác vụ chờ; các giới hạn còn lại vẫn phải được thiết kế.

## 3. Lời gọi HTTP blocking trên virtual thread

Một lý do lớn để dùng virtual thread là có thể viết code đồng bộ tuần tự, không phải chuyển toàn bộ luồng nghiệp vụ sang callback/future chỉ để chờ I/O.

Ví dụ JDK HttpClient:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class InventoryJdkClient {
    private final HttpClient client;

    public InventoryJdkClient() {
        this.client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofMillis(500))
                .build();
    }

    public String getStockJson(URI uri)
            throws java.io.IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "Inventory HTTP " + response.statusCode());
        }

        return response.body();
    }
}
```

Method nhận URI đã được dựng và kiểm tra ở boundary; không nối raw SKU vào URL. Dùng URI builder để encode đúng query component, kiểm tra input và không cho phép caller cung cấp tùy ý scheme/host.

Nếu method getStockJson(...) được gọi bên trong virtual thread, caller có thể chờ client.send(...) theo phong cách đồng bộ. JDK có thể unmount virtual thread trong các thao tác blocking mà nó hỗ trợ; điều đó giúp không cần một platform thread riêng bị giữ suốt thời gian chờ mạng.

### 3.1. Dùng URI builder và giữ nguyên hợp đồng HTTP

Với Spring URI builder, truyền raw SKU:

```java
URI uri = UriComponentsBuilder
        .fromUriString("https://inventory.example.com")
        .path("/v1/stock")
        .queryParam("sku", "{sku}")
        .encode()
        .buildAndExpand(rawSku)
        .toUri();
```

Đoạn này giả định đã import UriComponentsBuilder. Không encode raw value hai lần. Khi SKU có khoảng trắng, dấu +, &, % hoặc Unicode, test request target thực tế.

Virtual thread không thay đổi semantics URI, HTTP method, header, body, redirect hay authentication. Mọi quy tắc HTTP client vẫn áp dụng như trước.

## 4. Spring RestClient và RestTemplate phù hợp với mô hình blocking

Spring Framework 6.1 cung cấp RestClient cho HTTP calls đồng bộ. Nếu ứng dụng đã dùng RestTemplate, có thể tiếp tục vận hành với cùng mô hình blocking. Khi lời gọi chạy trên virtual thread, code nghiệp vụ vẫn dễ đọc:

```java
import org.springframework.web.client.RestClient;

public final class InventoryRestGateway {
    private final RestClient client;

    public InventoryRestGateway(RestClient client) {
        this.client = client;
    }

    public Stock getStock(String sku) {
        return client.get()
                .uri("/v1/stock?sku={sku}", sku)
                .retrieve()
                .body(Stock.class);
    }

    public record Stock(String sku, Integer available) {}
}
```

RestClient nên được cấu hình/build một lần và dùng lại; không tạo một RestClient mới trên mỗi virtual thread. Client facade, request factory, connection manager và codec có lifecycle riêng.

### 4.1. Gọi RestClient trên virtual thread

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Stock> stock = executor.submit(
            () -> inventoryRestGateway.getStock("SKU-100"));

    Stock result = stock.get();
}
```

Ở đây, virtual thread thực hiện lời gọi blocking đến RestClient. Khả năng unmount khi chờ I/O phụ thuộc request factory và API bên dưới; các JDK blocking primitives được hỗ trợ thường thân thiện với virtual threads, nhưng thư viện third-party có native call hoặc vùng monitor dài có thể pin carrier.

### 4.2. RestTemplate và OpenFeign đồng bộ

Mô hình tương tự áp dụng cho:

- RestTemplate dùng ClientHttpRequestFactory.
- RestClient dùng JDK hoặc Apache HttpClient 5 request factory.
- Spring Cloud OpenFeign synchronous proxy.
- Apache HttpClient 5 classic API khi gọi blocking execution.

Đặt lời gọi vào virtual thread **không tự làm một client không thread-safe trở nên thread-safe**. Dùng client/connection manager theo khuyến nghị của thư viện, cấu hình xong trước khi chia sẻ và không mutate headers/interceptors/converters giữa các request.

Với thư viện blocking cũ, hãy kiểm tra version và cách nó sử dụng socket, locks và native code. Chạy tải thực tế để xem virtual threads có unmount như kỳ vọng hay bị pin.

## 5. Spring Boot 3.3 bật virtual threads ở đâu?

Với Java 21, Spring Boot 3.3 có property:

```yaml
spring:
  threads:
    virtual:
      enabled: true
```

Property này cho phép các thành phần task execution/scheduling được Spring Boot hỗ trợ dùng virtual threads theo auto-configuration tương ứng. Phạm vi cụ thể phụ thuộc loại application, executor và integration được sử dụng.

**Không coi đây là công tắc biến mọi thread trong JVM thành virtual thread.** Một số thread vẫn là platform threads: carrier threads, GC/JIT/runtime threads, event-loop threads, thư viện tự tạo thread, hoặc executor tự cấu hình không dùng virtual thread factory.

### 5.1. Kiểm tra thread thật tại runtime

Có thể log:

```java
log.info("task thread={}, virtual={}",
        Thread.currentThread(),
        Thread.currentThread().isVirtual());
```

Hoặc trong chẩn đoán tạm thời:

```java
System.out.println(
        "isVirtual=" + Thread.currentThread().isVirtual());
```

Đừng suy luận từ property rằng một controller hoặc scheduled task cụ thể đã chạy trên virtual thread; hãy kiểm tra runtime trên đúng đường gọi.

### 5.2. Tự khai báo executor bean

Nếu ứng dụng cần executor riêng:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class VirtualThreadConfiguration {

    @Bean(destroyMethod = "close")
    ExecutorService outboundVirtualExecutor() {
        return Executors.newVirtualThreadPerTaskExecutor();
    }
}
```

Bean này tạo virtual thread cho mỗi task và được đóng theo lifecycle Spring. Không khai báo một executor bean mới cho mỗi upstream nếu không có nhu cầu riêng; một executor dùng chung có thể phù hợp, còn concurrency theo downstream nên được giới hạn bằng bulkhead riêng.

Nếu có nhiều loại task với SLA khác nhau, tách executor/admission boundary có thể hữu ích. Nhưng nhớ rằng executor virtual thread không giới hạn số task; chính sách nhận task vẫn phải có giới hạn.

## 6. Cô lập số lời gọi tới từng upstream vẫn bắt buộc

Đây là điểm dễ hiểu nhầm nhất khi chuyển sang virtual threads.

Giả sử Inventory API chỉ chịu được 20 calls đồng thời. Trước đây ứng dụng dùng thread pool 20 threads và vô tình tạo một giới hạn concurrency. Khi chuyển sang newVirtualThreadPerTaskExecutor(), ứng dụng có thể tạo 2.000 virtual threads và tất cả cùng gọi Inventory.

**Một thread pool vô tình giới hạn concurrency không phải là một chính sách bảo vệ downstream đáng tin cậy.** Khi thay executor, giới hạn đó có thể biến mất.

Dùng semaphore/bulkhead riêng:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class InventoryAdmission {
    private final Semaphore permits = new Semaphore(20, true);

    public <T> T execute(InterruptibleSupplier<T> operation)
            throws Exception {

        if (!permits.tryAcquire(50, TimeUnit.MILLISECONDS)) {
            throw new InventoryOverloadedException(
                    "Inventory concurrency limit reached");
        }

        try {
            return operation.get();
        } finally {
            permits.release();
        }
    }

    @FunctionalInterface
    public interface InterruptibleSupplier<T> {
        T get() throws Exception;
    }
}
```

InventoryOverloadedException là exception ứng dụng tự định nghĩa. tryAcquire giới hạn thời gian chờ permit; nó không phải HTTP connect timeout hoặc pool acquisition timeout.

Trong virtual thread, việc chờ Semaphore.tryAcquire(timeout, unit) là thao tác blocking có thể được JVM xử lý phù hợp; vẫn nên dùng thời gian chờ ngắn/bounded và không giữ monitor trong lúc chờ. Nếu hết permits, fail fast hoặc trả lỗi overload có kiểm soát thay vì tạo thêm queue không giới hạn.

### 6.1. Dùng bulkhead Resilience4j

Resilience4j semaphore bulkhead cũng có thể bảo vệ lời gọi đồng bộ:

```java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import java.time.Duration;

Bulkhead inventoryBulkhead = Bulkhead.of(
        "inventory",
        BulkheadConfig.custom()
                .maxConcurrentCalls(20)
                .maxWaitDuration(Duration.ZERO)
                .build());
```

Khi gọi:

```java
Supplier<Stock> protectedCall =
        Bulkhead.decorateSupplier(
                inventoryBulkhead,
                () -> inventoryRestGateway.getStock("SKU-100"));

Stock stock = protectedCall.get();
```

Instance bulkhead phải được tạo một lần và chia sẻ cho các request cùng capacity domain. Không tạo mới trong mỗi virtual thread. Nếu có nhiều replica, giới hạn 20 là **per instance**, nên tổng concurrency toàn cụm có thể lớn hơn.

### 6.2. Không giữ permit trong thời gian backoff nếu đang giới hạn HTTP attempts

Nếu GET Inventory bị 503 rồi policy chờ 300 ms trước retry, thường nên release permit sau attempt lỗi và chỉ acquire lại khi attempt tiếp theo bắt đầu. Như vậy thời gian ngủ backoff không chiếm slot dành cho một HTTP exchange đang chạy.

Ngược lại, nếu mục tiêu là giới hạn toàn bộ business workflows đang hoạt động, có thể có một operation-level bulkhead riêng. Đừng nhầm hai phạm vi.

## 7. Virtual threads và connection pool là hai giới hạn độc lập

Virtual thread có thể chờ pool mà không nhất thiết giữ một platform thread, nhưng request context và virtual thread vẫn tồn tại. Nếu 500 virtual threads cùng chờ một Apache HC5 pool chỉ cho 20 connections per route, 480 calls có thể bị pending hoặc timeout.

| Thành phần | Ví dụ giới hạn | Điều được giới hạn |
|---|---:|---|
| Virtual-thread executor | Một virtual thread cho mỗi task | Cách task được thực thi |
| Inventory bulkhead | 20 permits | Operations được chấp nhận đồng thời |
| Apache HC5 pool per route | 20 connections | Physical connections cho route |
| Pool acquire timeout | 100 ms | Thời gian đợi connection |
| HTTP response timeout | 1.000 ms | Thời gian chờ response theo transport |
| Business deadline | 1.500 ms | Toàn workflow, gồm các lần gọi và retry |
| Rate limiter | 100 rps | Số request trong thời gian |

Khi dùng HTTP/1.1 classic, một leased connection thường gắn với một exchange; với HTTP/2, một connection có thể mang nhiều streams. Vì thế bulkhead maxConcurrentCalls=20 không nhất thiết phải bằng 20 physical connections trong mọi transport.

**Sizing phải thống nhất với upstream capacity, route pool, retry và SLA.** Đừng đặt bulkhead 500 trong khi pool 20 rồi để hàng trăm virtual threads nằm chờ connection.

### 7.1. Apache HttpClient 5 classic

Một pool có thể cấu hình như sau (số liệu minh họa):

```java
PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .build();
```

Manager này được gắn vào CloseableHttpClient, sau đó vào HttpComponentsClientHttpRequestFactory của RestClient. Các virtual threads có thể gọi blocking client nhưng **không làm maxConnPerRoute tự tăng**.

Theo dõi PoolStats:

- leased: connection đang được dùng.
- available: connection idle.
- pending: request chờ cấp connection.
- max: giới hạn ở phạm vi đo.

Nếu pending tăng, cần xem upstream latency, pool capacity, response lifecycle và bulkhead. Không chỉ tăng số virtual threads.

## 8. Timeout và deadline không thay đổi khi dùng virtual threads

Một tác vụ chờ I/O ít tốn platform threads hơn không có nghĩa nó được phép chờ lâu hơn.

Một lời gọi HTTP tin cậy vẫn cần:

1. **Admission timeout:** chờ bulkhead/permit trong giới hạn.
2. **Connection acquisition timeout:** chờ pool cấp connection.
3. **Connect timeout:** thiết lập connection mới.
4. **Response/read timeout:** chờ response/dữ liệu.
5. **Business deadline:** tổng thời gian cho toàn operation.
6. **Shutdown/cancellation:** dừng công việc không còn cần thiết và giải phóng tài nguyên.

Ví dụ JDK HttpClient:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(500))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(1))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

connectTimeout áp dụng khi mở connection mới; HttpRequest.timeout là giới hạn thời gian cho request theo semantics JDK. Nó không thay thế deadline của nhiều HTTP calls, JSON validation, database hoặc retry/backoff.

### 8.1. Deadline monotonic

Dùng System.nanoTime() để tính thời gian còn lại, tránh wall clock bị điều chỉnh:

```java
long deadline = System.nanoTime()
        + Duration.ofMillis(1500).toNanos();

long remaining = deadline - System.nanoTime();
if (remaining <= 0) {
    throw new OperationDeadlineExceededException();
}

Duration requestBudget = Duration.ofNanos(
        Math.min(remaining, Duration.ofMillis(800).toNanos()));
```

OperationDeadlineExceededException là exception của ứng dụng. Trong code thực tế, kiểm tra overflow khi cộng deadline nếu duration đến từ cấu hình không giới hạn; validate duration ngay lúc bind configuration.

Mỗi HTTP attempt nhận ngân sách từ **thời gian còn lại**, không reset deadline toàn operation sau retry.

## 9. Interrupt và cancellation trên virtual thread

Virtual thread hỗ trợ interrupt theo mô hình Thread thông thường. Khi một task cần dừng, Future.cancel(true) có thể interrupt thread thực thi task theo contract của executor/future; một blocking JDK API có thể phản ứng với interruption theo tài liệu riêng.

Ví dụ boundary:

```java
try {
    Stock stock = inventoryRestGateway.getStock("SKU-100");
    process(stock);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException(
            "Inventory operation interrupted", ex);
}
```

Không swallow InterruptedException rồi tiếp tục retry hoặc ngủ backoff. Restore interrupt flag ở boundary phù hợp để tầng gọi biết task đã bị yêu cầu dừng.

### 9.1. JDK HttpClient.send và interrupt

HttpClient.send(...) ném InterruptedException. Với implementation mặc định của JDK 21, khi thread bị interrupt trong lúc chờ, client cố hủy HTTP exchange; nhưng cancellation là best effort và không bảo đảm server chưa nhận request hay đã rollback tác dụng phụ.

### 9.2. RestClient và thư viện bên thứ ba

RestClient facade không định nghĩa một API cancellation thống nhất giống OkHttp Call.cancel(). Nếu chạy blocking call trong virtual thread rồi interrupt thread, phản ứng của network I/O phụ thuộc request factory và transport bên dưới.

- Kiểm tra request factory hỗ trợ interruption/cancellation tới đâu.
- Test đúng Apache/JDK/OkHttp version đang dùng.
- Không giả định Future.cancel(true) chắc chắn ngắt mọi native call.
- Với POST đã gửi, remote outcome có thể không xác định; dùng idempotency/reconciliation.

### 9.3. Cancellation không thay thế resource cleanup

Nếu code đang đọc InputStream, ResponseBody hoặc DataBuffer, phải đóng/release theo ownership. Hủy thread không phải một lời gọi tự động giải phóng mọi resource do ứng dụng đang giữ.

## 10. Java 21 pinning: khi virtual thread giữ carrier

Một virtual thread chỉ có thể unmount khi runtime hỗ trợ việc tách nó khỏi carrier tại điểm blocking. Trong Java 21, virtual thread có thể bị **pinned** vào carrier khi nó block trong:

- Một synchronized block hoặc method đang giữ monitor.
- Một native method hoặc foreign function đang chạy.
- Một số tình huống runtime/library đặc thù.

Ví dụ nguy hiểm:

```java
public synchronized Stock callInventory() {
    // Nếu HTTP blocking trong lúc đang giữ monitor,
    // virtual thread có thể pin carrier trên Java 21.
    return inventoryRestGateway.getStock("SKU-100");
}
```

Ở đây synchronized giữ monitor trong toàn bộ thời gian gọi HTTP. Nếu lời gọi block, carrier có thể bị giữ thay vì được giải phóng để chạy virtual thread khác.

**Sửa bằng cách giữ critical section ngắn, không giữ monitor trong lúc I/O:**

```java
public Stock callInventorySafely() {
    String sku;
    synchronized (this) {
        sku = currentSku;
    }

    return inventoryRestGateway.getStock(sku);
}
```

Chỉ đọc/copy state cần thiết bên trong critical section, rồi thực hiện HTTP I/O bên ngoài.

Có thể dùng ReentrantLock khi cần lock qua thao tác có khả năng block, vì thao tác chờ lock của nó không có cùng semantics pinning monitor như synchronized; tuy vậy vẫn nên rút ngắn vùng lock để tránh tranh chấp và deadlock.

### 10.1. Chẩn đoán pinning

Trong Java 21 có thể bật diagnostic:

```text
-Djdk.tracePinnedThreads=full
```

JFR cũng có event jdk.VirtualThreadPinned để quan sát những lần pin vượt ngưỡng cấu hình event. Có thể dùng JFR/Java Mission Control và thread dump để tìm call stack giữ carrier.

Không bật trace chi tiết liên tục trên production nếu overhead/log volume không phù hợp. Dùng trong môi trường kiểm thử hoặc chẩn đoán có kiểm soát.

### 10.2. Đừng áp kiến thức Java 24 trở lên ngược về Java 21

Hành vi pinning thay đổi theo các phiên bản JDK. Java 21 là phiên bản được bài học sử dụng; một số cải tiến monitor pinning ở các JDK mới hơn không được mặc định coi là đã có trong Java 21. Kiểm tra đúng runtime triển khai trước khi kết luận.

## 11. ThreadLocal, MDC và context propagation

Virtual threads hỗ trợ ThreadLocal và InheritableThreadLocal, nên nhiều thư viện logging/security hiện hữu vẫn có thể hoạt động trong mô hình đồng bộ. Tuy nhiên:

- Không dùng ThreadLocal làm kho lưu trạng thái nghiệp vụ dùng chung giữa các task.
- Không đặt bearer token mutable vào một field interceptor rồi thay theo request.
- Tránh lưu object lớn vào ThreadLocal trong virtual threads có số lượng rất lớn.
- Kiểm tra propagation của MDC, security context, tracing và tenant context khi task chạy qua executor.
- Không mặc định context từ reactive pipeline tự chuyển thành ThreadLocal của virtual thread hoặc ngược lại.

Ví dụ correlation ID theo một task:

```java
try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {

    Future<?> task = executor.submit(() -> {
        try (MDC.MDCCloseable ignored =
                MDC.putCloseable("correlationId", correlationId)) {
            inventoryRestGateway.getStock("SKU-100");
        }
    });

    task.get();
}
```

MDC ở ví dụ là API logging facade được cấu hình trong ứng dụng. Phải đảm bảo cleanup context sau task và propagation đúng cho tracing. Nếu dùng Spring Security, chọn cơ chế context propagation phù hợp thay vì tự đọc một ThreadLocal không chắc có mặt.

Virtual thread-per-task giảm vấn đề **reuse thread làm rò context sang task sau**, vì mỗi task có thread riêng, nhưng không loại bỏ chi phí tạo/copy context hoặc yêu cầu cleanup.

## 12. Virtual thread và WebClient reactive

WebClient/Reactor được thiết kế cho mô hình non-blocking. Không cần chuyển mỗi subscription sang virtual thread chỉ để WebClient hoạt động.

| Mô hình | Khi phù hợp | Cách thực thi |
|---|---|---|
| RestClient trên virtual thread | Code đồng bộ, nhiều I/O blocking, muốn giữ flow tuần tự | Một virtual thread cho mỗi task |
| JDK HttpClient send() trên virtual thread | Muốn API JDK và code blocking | Virtual thread chờ response |
| JDK HttpClient sendAsync() | Đã có kiến trúc CompletionStage/async | Non-blocking future, không cần VT chỉ để chờ |
| WebClient Mono/Flux | Pipeline reactive, streaming/backpressure | Event-loop/non-blocking I/O |
| WebClient rồi block() trong event loop | Không phù hợp | Có thể block event-loop và gây lỗi |
| WebClient block() trên virtual thread trong adapter đồng bộ | Có thể thực hiện được trong một số kiến trúc | Cần kiểm tra; thường dùng RestClient rõ ý định hơn |

### 12.1. Không block Reactor event loop

Một controller WebFlux nên trả publisher:

```java
@GetMapping("/stock/{sku}")
public Mono<Stock> getStock(@PathVariable String sku) {
    return webClient.get()
            .uri("/v1/stock?sku={sku}", sku)
            .retrieve()
            .bodyToMono(Stock.class);
}
```

Không gọi block() trong event-loop thread chỉ vì Java 21 đã có virtual threads. Nếu cần gọi blocking legacy client từ WebFlux, cô lập nó trên executor phù hợp và quản lý concurrency; không để nó chiếm event loop.

### 12.2. Không trộn hai mô hình thiếu chủ đích

Nếu toàn bộ gateway đã dùng RestClient và blocking style, virtual threads có thể là lựa chọn đơn giản. Nếu hệ thống có streaming/backpressure và reactive composition phức tạp, WebClient vẫn phù hợp.

Không chuyển sang reactive chỉ vì tưởng nó luôn nhanh hơn; cũng không chuyển mọi call sang virtual threads chỉ vì chúng nhẹ hơn. Chọn một execution model dễ kiểm soát cancellation, error propagation và resource lifecycle.

## 13. Retry, timeout và concurrency trên virtual threads

Virtual threads khiến việc chờ I/O rẻ hơn về platform thread, nhưng có thể làm **số lần thử lại đồng thời** tăng lên nếu không giới hạn.

Giả sử mỗi lần retry tạo một virtual thread/task mới:

```text
500 requests ban đầu
    × 3 attempts tối đa
    = có thể có tới 1.500 HTTP attempts theo tổng workload
```

Con số trên là giới hạn lý thuyết đơn giản nếu mọi request đều dùng đủ attempts; thực tế còn phụ thuộc timing, cancellation, backoff và policy. Nhưng nó cho thấy virtual threads không thay thế retry budget.

Policy phải có:

- maxAttempts (bao gồm attempt đầu).
- Exponential backoff có cap và jitter.
- Phân loại HTTP status/transport error.
- Retry-After khi upstream gửi.
- Deadline toàn operation.
- Idempotency cho operation có tác dụng phụ.
- Bulkhead/concurrency limit theo downstream.
- Rate limiter nếu upstream có quota.

### 13.1. Không giữ permit khi ngủ backoff ngoài ý muốn

Khi bảo vệ số HTTP attempts đồng thời, acquire permit cho mỗi attempt, release sau response/error, rồi mới chờ backoff. Khi attempt kế tiếp bắt đầu, xin permit lại.

Nếu giữ permit qua cả thời gian backoff, bạn đang giới hạn số business workflows đang retry, có thể là mục tiêu khác nhưng cần được định nghĩa. Không dùng một permit policy mơ hồ cho cả hai.

### 13.2. Không retry InterruptedException

Interruption thường thể hiện caller hoặc runtime muốn dừng task. Không bắt interruption rồi tiếp tục retry, nếu không task đã bị yêu cầu dừng lại tự khởi động lại và phá semantics cancellation.

## 14. Pool, bulkhead và virtual threads phải được sizing cùng nhau

Ví dụ Inventory:

```text
Inventory upstream capacity (ước lượng): 16 calls đồng thời
Application bulkhead per instance:        12 permits
Apache pool per route:                    16 connections
Pool acquire timeout:                     100 ms
Connect timeout:                          500 ms
Response timeout:                         800 ms
Business deadline:                       1.500 ms
Executor:                                 virtual thread per task
```

Đây là **ví dụ minh họa**, không phải cấu hình mặc định. Bulkhead thấp hơn upstream capacity một chút để còn headroom cho các client khác hoặc traffic không đi qua adapter này. Pool có thể lớn hơn bulkhead nhưng không có nghĩa bulkhead sẽ dùng hết pool.

Nếu một instance nhận 100 request đồng thời:

- 12 lời gọi có thể được nhận qua Inventory bulkhead.
- Những request khác bị từ chối hoặc chờ trong một giới hạn ngắn theo policy.
- 12 lời gọi được thực hiện trên virtual threads.
- Connection pool cấp connection phù hợp; nếu pool thiếu, request có thể chờ acquisition.
- Timeout/deadline giới hạn thời gian.
- Các request Pricing/Payment có bulkhead riêng.

Nếu có 5 replicas, mỗi replica 12 permits, tổng concurrency có thể lên tới 60. Nếu upstream quota là 16 cho toàn account, cần chia budget theo replica hoặc thực thi giới hạn toàn cụm ở gateway/service có coordination.

### 14.1. Đừng biến virtual thread executor thành hàng đợi vô hạn

Nếu HTTP server nhận 100.000 inbound requests và mỗi request lập tức submit một virtual thread gọi upstream, ứng dụng vẫn giữ 100.000 request contexts/virtual threads/objects. Virtual threads giảm chi phí thread nhưng không xóa memory, queueing, network và downstream limits.

Đặt admission control ở ranh giới sớm, trước khi tạo một lượng công việc không thể xử lý. Nếu inbound request đã được nhận bởi server, vẫn cần trả overload minh bạch khi downstream không còn capacity.

## 15. Khi nào virtual threads có ích, khi nào không?

| Workload | Kỳ vọng với virtual threads |
|---|---|
| Nhiều HTTP calls blocking, mỗi call chờ network | Thường có lợi về khả năng mở rộng số task chờ |
| Nhiều JDBC blocking calls trên driver phù hợp | Có thể đơn giản hóa concurrency, vẫn cần connection pool/DB limits |
| CPU-bound JSON transformation nặng | Không tăng tốc tính toán; CPU vẫn hữu hạn |
| Tác vụ ngắn, số lượng ít | Lợi ích có thể không đáng kể |
| Thư viện giữ monitor/native call trong thời gian dài | Có thể pin carrier; cần kiểm tra |
| Event-driven WebClient reactive | Không cần đổi thành blocking chỉ để dùng VT |
| Workload cần strict concurrency limit | Cần semaphore/bulkhead bên cạnh VT |
| Workload có giới hạn quota toàn cụm | Cần distributed rate/concurrency policy nếu local limits chưa đủ |

Virtual threads **không phải** một cách tăng số CPU cores, tăng băng thông mạng hoặc tăng giới hạn connection của upstream. Nếu 90% thời gian là server xử lý thật, VT không làm thời gian xử lý đó giảm.

### Một ví dụ đo tải có kiểm soát

So sánh cùng một HTTP workload:

- Baseline: platform thread pool có giới hạn.
- Candidate: virtual thread-per-task executor.
- Giữ nguyên HTTP client, pool size, timeout, payload, upstream latency và admission limit.
- Đo throughput, p50/p95/p99, rejection, CPU, heap, GC, connection pool, số carrier threads và pinning.
- Chạy cả trạng thái bình thường và downstream chậm.
- Đảm bảo không tăng concurrency chỉ vì executor mới có thể tạo nhiều thread hơn.

Nếu candidate tăng số task accepted nhưng làm downstream p99 và error rate tăng, đó không phải cải thiện độ tin cậy.

## 16. Observability: đo virtual threads cùng HTTP client

Một dashboard cho ứng dụng dùng virtual threads nên kết hợp runtime metrics với HTTP metrics:

| Nhóm | Chỉ số cần xem | Câu hỏi |
|---|---|---|
| Virtual thread/runtime | Số virtual threads đang sống, carrier activity, pinning events | Có quá nhiều task đang chờ? Carrier bị pin? |
| Executor/admission | Task submitted/accepted/rejected, semaphore permits | Có nhận quá nhiều work? |
| HTTP client | Request duration, status, transport failure, timeout | Upstream có chậm hoặc lỗi? |
| Connection pool | Leased, available, pending, acquire duration | Calls đang chờ connection? |
| Retry | Attempts, delay, retry reason, suppressed retry | Có retry amplification? |
| Deadline | Remaining budget, expired operations | Có vi phạm SLA? |
| Cancellation | Requested/terminal signal, cancellation reason | User cancel hay timeout? |
| Business | Order/stock/payment outcome | Local HTTP state có khớp nghiệp vụ? |

JFR và thread dumps có thể giúp chẩn đoán virtual thread. jdk.VirtualThreadPinned là event hữu ích để tìm những trường hợp pinning; diagnostic -Djdk.tracePinnedThreads=full có thể giúp điều tra trên Java 21.

Tên metric cụ thể phụ thuộc JDK, Spring Boot, Micrometer và exporter. Không gắn raw URI, SKU, order ID, tenant ID hoặc token vào metric label có cardinality cao/nhạy cảm.

### 16.1. Phân biệt local overload và upstream error

- Semaphore không cấp permit: LOCAL_BULKHEAD_REJECTED, không có HTTP status upstream.
- Pool không cấp connection: POOL_ACQUIRE_TIMEOUT, request có thể chưa được gửi.
- JDK connect timeout: lỗi transport, không nhất thiết có status.
- Upstream trả 503: có HTTP status thực.
- Virtual thread bị interrupt: cancellation/interruption, không tự gán thành upstream 500.
- HTTP 200 nhưng JSON sai: decode/contract error.

Đừng dùng một metric http_client_failure duy nhất cho tất cả các tình huống.

## 17. Kiểm thử lời gọi HTTP blocking trên virtual threads

Một unit test đơn giản xác nhận task đang chạy trên virtual thread:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;

class VirtualThreadTest {
    @Test
    void executesTaskOnVirtualThread() throws Exception {
        try (ExecutorService executor =
                Executors.newVirtualThreadPerTaskExecutor()) {

            Future<Boolean> result = executor.submit(
                    () -> Thread.currentThread().isVirtual());

            assertTrue(result.get());
        }
    }
}
```

Test này chỉ xác minh executor, **không chứng minh HTTP client unmount khi blocking**, không đo throughput và không kiểm tra pinning.

### 17.1. Integration test với HTTP mock server

Dùng WireMock/MockWebServer hoặc server test phù hợp:

1. Endpoint /slow chờ một khoảng thời gian được điều khiển bằng latch.
2. Gọi endpoint bằng JDK HttpClient.send(...) trên virtual thread.
3. Xác nhận request được gửi và response được nhận đúng.
4. Chạy nhiều requests đồng thời, quan sát số virtual threads, carrier activity và latency.
5. Giữ bulkhead/connection pool cố định để so sánh công bằng.
6. Cho server trả 503/429/504, reset socket hoặc trì hoãn body để test retry/timeout.
7. Hủy/interrupt một số tasks, kiểm tra resource release và remote outcome.
8. Đếm wire-level HTTP requests để phát hiện retry lặp.
9. Kiểm tra Payment POST có idempotency key và không tạo giao dịch trùng khi response bị mất.

### 17.2. Test concurrency limit

Giữ Inventory responses chưa hoàn tất, rồi phát nhiều tasks trên virtual threads:

```text
Inventory bulkhead max = 12
Submit 100 virtual-thread tasks

Expected:
  accepted/in-flight <= 12
  rejected hoặc bounded-wait theo policy
  wire requests tới Inventory không vượt số calls được nhận
  Pricing/Payment vẫn có thể tiến triển theo bulkhead riêng
```

Dùng latch/barrier để kiểm soát response; không dựa chỉ vào Thread.sleep() vì dễ tạo race/flaky test. Kiểm tra permit được release khi response hoàn tất, exception hoặc interruption.

### 17.3. Test pinning có chủ đích

Trong môi trường thử nghiệm:

- Tạo một synchronized method giữ monitor trong lúc gọi HTTP chậm.
- Chạy nhiều virtual threads gọi method đó.
- Bật -Djdk.tracePinnedThreads=full hoặc JFR.
- So sánh với phiên bản chỉ giữ monitor để đọc state rồi thực hiện HTTP bên ngoài.
- Quan sát carrier utilization và thời gian hoàn thành.

Không cố tình tạo pinning trong production chỉ để kiểm tra. Mục tiêu là xác nhận code path và thư viện thực tế có giữ carrier không.

### 17.4. Load test không chỉ đếm thread

Một load test tốt phải giữ cố định:

- Số inbound requests/giây và phân phối burst.
- Latency/status của upstream giả lập.
- Connection pool max và per-route limit.
- Bulkhead concurrency.
- Retry/backoff và deadline.
- Payload size/codec.
- CPU/memory limits và số replicas.

So sánh platform threads với virtual threads trong cùng điều kiện. Đo p95/p99, rejection, queue/pool pending, CPU, heap, GC, pinning và error rates. Không tuyên bố “nhanh hơn X lần” chỉ từ một test chạy trên laptop.

## 18. Những lỗi triển khai thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Dùng virtual threads rồi bỏ bulkhead | Hàng nghìn calls cùng vào upstream | Giới hạn concurrency theo dependency |
| Pool virtual threads để tái sử dụng | Đi ngược mô hình thread-per-task | Dùng executor tạo VT cho mỗi task |
| Tạo executor mới mỗi request | Overhead/lifecycle phức tạp | Quản lý executor theo application lifecycle |
| Cho rằng mọi task Spring đều chạy virtual | Giả định sai runtime | Kiểm tra Thread.isVirtual() trên path thực |
| Giữ synchronized qua HTTP call | Pin carrier trên Java 21 | Thu hẹp critical section, I/O bên ngoài |
| Dùng ThreadLocal làm state nghiệp vụ | Context propagation/lifecycle khó kiểm soát | Truyền context rõ hoặc dùng cơ chế propagation |
| Coi virtual thread là CPU acceleration | Kỳ vọng throughput sai | Đo CPU và bottleneck thật |
| Để virtual threads chờ pool vô hạn | Tăng memory và tail latency | Acquire timeout + admission control |
| Bulkhead lớn hơn nhiều so với pool | Nhiều calls chờ lease, tail latency tăng | Cân đối các giới hạn và đo |
| Retry mọi InterruptedException | Task bị yêu cầu dừng lại tiếp tục chạy | Restore interrupt và dừng |
| Gọi WebClient block() trên event loop | Block non-blocking I/O thread | Trả Mono/Flux hoặc cô lập blocking call |
| Release permit ngay sau sendAsync | Limit không còn hiệu lực | Release theo completion/lifecycle |
| Coi cancel là rollback | Sai trạng thái Payment | Idempotency và reconciliation |
| Tắt timeout vì VT chờ rẻ | Request giữ tài nguyên vô hạn | Timeout từng pha và deadline |
| Chỉ benchmark số thread | Không đo năng lực downstream | Đo throughput, p99, pool, rejection và lỗi |

## 19. Quy trình chuyển một HTTP client blocking sang virtual threads

Có thể thực hiện theo trình tự:

1. **Kiểm kê call sites:** tìm JDK send, RestClient/RestTemplate, Apache classic và OpenFeign đồng bộ.
2. **Xác định thư viện/transport:** kiểm tra thread safety, blocking I/O, native calls, synchronized regions và cancellation behavior.
3. **Thiết lập executor:** dùng virtual-thread-per-task executor được quản lý theo lifecycle, không tạo pool virtual threads.
4. **Đặt admission control:** bulkhead theo upstream, giới hạn queue/wait, rate limit nếu có quota.
5. **Giữ HTTP resource limits:** connection pool, TLS, max connections, acquire/connect/response timeout.
6. **Giữ business deadline:** tính thời gian còn lại qua nhiều upstream và retries.
7. **Kiểm tra context:** security, correlation, tracing, MDC, tenant.
8. **Kiểm tra pinning:** JFR/trace diagnostics trên Java 21.
9. **Kiểm thử tải và lỗi:** upstream chậm, reset, timeout, cancellation, pool exhaustion.
10. **Triển khai có đo lường:** so sánh baseline/candidate và điều chỉnh theo p95/p99, reject rate, downstream capacity.

Không chuyển tất cả API sang blocking chỉ để dùng virtual threads. Chọn đúng execution model cho từng service và duy trì ranh giới tài nguyên rõ.

## 20. Tình huống tổng hợp: OrderService gọi ba upstream

Một ứng dụng đặt hàng có:

- Inventory: GET kiểm tra tồn kho, nhiều calls, SLA nhanh.
- Pricing: GET tính giá, workload độc lập.
- Payment: POST tạo giao dịch, cần idempotency và đối soát.

Kiến trúc gợi ý:

```mermaid
flowchart TB
    A["OrderService"] --> E["Virtual thread per inbound/task"]
    E --> I["Inventory Gateway"]
    E --> P["Pricing Gateway"]
    E --> M["Payment Gateway"]
    I --> IB["Inventory bulkhead"]
    P --> PB["Pricing bulkhead"]
    M --> MB["Payment bulkhead"]
    IB --> IT["RestClient / JDK / HC5 pool"]
    PB --> PT["RestClient / JDK / HC5 pool"]
    MB --> MT["Payment client / TLS / pool"]
    IT --> IA["Inventory API"]
    PT --> PA["Pricing API"]
    MT --> MA["Payment API"]
```

Ví dụ cấu hình tự định nghĩa:

```yaml
integration:
  inventory:
    max-concurrent-calls: 12
    acquire-timeout: 50ms
    response-timeout: 800ms
  pricing:
    max-concurrent-calls: 16
    response-timeout: 1200ms
  payment:
    max-concurrent-calls: 8
    response-timeout: 2s
    idempotency-required: true

spring:
  threads:
    virtual:
      enabled: true
```

integration.* là property do ứng dụng định nghĩa; phải bind và validate bằng @ConfigurationProperties rồi áp dụng vào bulkhead/transport. spring.threads.virtual.enabled là property Spring Boot dành cho hỗ trợ virtual thread tương ứng.

Quyết định thiết kế:

1. Dùng virtual threads cho các lời gọi blocking theo task.
2. Dùng một bulkhead singleton cho từng downstream capacity domain.
3. Dùng connection pool và timeout riêng phù hợp từng đối tác.
4. GET Inventory/Pricing chỉ retry status/lỗi tạm thời đã cho phép, có capped backoff, jitter, max attempts và deadline.
5. Payment POST giữ idempotency key cho cùng một ý định giao dịch; response timeout dẫn đến trạng thái chưa xác định và đối soát.
6. Không giữ monitor trong khi HTTP blocking; không để context nhạy cảm rò giữa requests.
7. Đo virtual thread runtime/pinning, pool leased/pending, bulkhead permits, attempts và HTTP latency.
8. Load test khi Inventory chậm để xác nhận Pricing/Payment còn capacity.

**Virtual threads giúp OrderService chờ nhiều I/O calls bằng code đồng bộ rõ ràng. Bulkhead và transport limits mới là những cơ chế giữ cho từng upstream không bị quá tải.**

## 21. Câu hỏi tự kiểm tra

1. Platform thread khác virtual thread ở cách JVM quản lý và ánh xạ lên OS thread như thế nào?
2. Vì sao virtual threads phù hợp với nhiều lời gọi HTTP blocking?
3. Executors.newVirtualThreadPerTaskExecutor() tạo thread pool cố định hay một virtual thread cho mỗi task?
4. Vì sao không nên pool virtual threads để tái sử dụng?
5. Virtual threads có tăng tốc CPU-bound JSON transformation không?
6. Khi virtual thread blocking trên JDK-supported I/O, JVM có thể làm gì với carrier?
7. Carrier thread là gì?
8. Vì sao spring.threads.virtual.enabled=true không chứng minh mọi thread trong ứng dụng là virtual?
9. Vì sao phải kiểm tra Thread.currentThread().isVirtual() trên execution path thực?
10. Một virtual thread executor không giới hạn concurrency có thể làm upstream quá tải thế nào?
11. Bulkhead khác connection pool và rate limiter ở đâu?
12. Vì sao thread pool cũ vô tình giới hạn concurrency không phải policy bảo vệ downstream bền vững?
13. Khi dùng JDK HttpClient send() trên virtual thread, timeout nào vẫn cần?
14. Vì sao không nên nối raw SKU trực tiếp vào URI query?
15. Với Apache HC5 classic, virtual threads có tự tăng maxConnPerRoute không?
16. Vì sao hàng trăm virtual threads có thể chờ trong pool acquisition queue?
17. Khi nào cần semaphore/bulkhead riêng cho Inventory, Pricing và Payment?
18. Vì sao giới hạn 20 calls mỗi instance không tự giới hạn toàn cluster?
19. Java 21 virtual thread có thể bị pin khi blocking trong synchronized như thế nào?
20. -Djdk.tracePinnedThreads=full giúp chẩn đoán vấn đề gì?
21. Vì sao không nên giữ monitor trong suốt một HTTP call?
22. Virtual threads hỗ trợ ThreadLocal không, và cần lưu ý gì với MDC/security context?
23. WebClient reactive có cần virtual thread chỉ để thực hiện I/O không?
24. Vì sao không block Reactor event loop bằng block()?
25. Future.cancel(true) có bảo đảm mọi third-party HTTP transport dừng I/O không?
26. Vì sao InterruptedException cần được restore interrupt flag ở boundary?
27. Khi HTTP POST Payment bị interrupt sau khi gửi, vì sao remote outcome có thể chưa xác định?
28. Tại sao response stream phải được đóng dù đang dùng virtual threads?
29. Làm thế nào cân đối bulkhead, pool max per route và upstream capacity?
30. Những metric nào cần đo trong load test platform-thread và virtual-thread?
31. Vì sao số virtual threads cao không đồng nghĩa hệ thống xử lý được nhiều request hơn?
32. Khi nào nên giữ WebClient reactive thay vì chuyển sang RestClient blocking trên virtual threads?

## 22. Tài liệu tham khảo

- **JEP 444 — Virtual Threads (Java 21):** [OpenJDK](https://openjdk.org/jeps/444), giải thích mô hình virtual threads, scheduler, blocking và pinning.
- **Java SE 21 API:** [Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html), [Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html), [Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html).
- **Java SE 21 API:** [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html).
- **Spring Boot 3.3 Reference:** [Task Execution and Scheduling](https://docs.spring.io/spring-boot/3.3/reference/features/task-execution-and-scheduling.html), gồm hỗ trợ virtual threads và cấu hình executor.
- **Spring Framework 6.1 Reference:** [REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html), cho RestClient/RestTemplate/WebClient.
- **Resilience4j:** [Bulkhead](https://resilience4j.readme.io/docs/bulkhead), giới hạn concurrency độc lập với thread execution model.
- **OpenJDK JFR:** tài liệu runtime/JFR của JDK 21 để quan sát event jdk.VirtualThreadPinned và chẩn đoán pinning.

Khi triển khai, kiểm tra JDK runtime thực tế, Spring Boot dependency management và HTTP transport version; hành vi pinning hoặc auto-configuration có thể khác giữa các phiên bản.

**Ghi nhớ:** Java 21 virtual threads giúp chạy nhiều **tác vụ blocking I/O** với chi phí thread thấp và giữ code tuần tự dễ hiểu. Dùng newVirtualThreadPerTaskExecutor() cho mô hình một task/một virtual thread, không pool virtual threads. Vẫn phải đặt **bulkhead theo upstream, connection pool, acquire/connect/response timeout, business deadline, retry budget, rate limit và idempotency**. Chú ý pinning khi blocking trong synchronized/native code trên Java 21, kiểm tra context propagation và không block Reactor event loop. Đo p95/p99, pool pressure, rejection, pinning và downstream capacity bằng load test thực tế; virtual threads cải thiện cách ứng dụng chờ I/O, còn giới hạn tài nguyên mới giữ hệ thống tích hợp HTTP hoạt động ổn định.
