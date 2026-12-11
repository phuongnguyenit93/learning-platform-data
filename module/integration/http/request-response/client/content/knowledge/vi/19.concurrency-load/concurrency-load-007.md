# Hủy các nhánh còn lại khi yêu cầu tổng đã hết deadline

> **Chương:** Đồng thời và tải  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Phạm vi:** Một logical request gọi đồng thời nhiều upstream (fan-out), tổng hợp kết quả và hủy những nhánh còn đang chạy khi deadline toàn operation hết hạn. Ví dụ dùng Java 17+, JDK HttpClient, CompletableFuture, Spring WebClient và Reactor; kiểm tra API đúng phiên bản đang triển khai.

## 1. Bài toán: response của một nhánh đến muộn, cả request đã hết hạn

Một trang tổng hợp thông tin đơn hàng gọi ba dịch vụ cùng lúc:

- Customer API lấy hồ sơ người mua.
- Inventory API lấy số lượng tồn.
- Pricing API tính giá và chiết khấu.

Mỗi API riêng lẻ có timeout 5 giây. Nhưng giao diện chỉ cho phép tổng thời gian xử lý là 2 giây. Nếu Pricing API mất 4 giây mới trả dữ liệu, request tổng đã hết hạn. Tiếp tục chờ Pricing API sẽ giữ socket, worker, buffer và các tài nguyên liên quan dù caller đã không còn chờ kết quả.

Một thiết kế tốt cần:

1. Tạo **một deadline chung** cho logical request ngay khi operation bắt đầu.
2. Truyền **thời gian còn lại** cho từng nhánh; không cấp lại 2 giây mới mỗi khi bắt đầu một call.
3. Khi deadline hết, phát tín hiệu timeout/cancel cho các nhánh còn pending.
4. Để HTTP transport thực hiện hủy/cắt request theo khả năng của nó và giải phóng response body, connection, permit, buffer.
5. Ghi nhận rõ nhánh nào hoàn tất, nhánh nào bị cancel, nhánh nào có kết quả không xác định.

**Điểm quan trọng:** hủy ở client dừng việc chờ hoặc cố gắng dừng công việc phía client. Nó **không chứng minh server đã rollback** một side effect đã nhận.

### 1.1. Ví dụ fan-out và deadline tổng

```mermaid
flowchart TD
    A["Inbound request<br/>deadline = 2s"] --> B["Fan-out"]
    B --> C["Customer API"]
    B --> D["Inventory API"]
    B --> E["Pricing API"]
    C --> F["Tổng hợp kết quả"]
    D --> F
    E --> F
    G["Deadline hết"] --> H["Cancel nhánh pending"]
    H -.-> C
    H -.-> D
    H -.-> E
    H --> I["Cleanup + timeout result"]
```

Các nhánh hoàn tất trước deadline có thể đã trả dữ liệu. Nhánh bị cancel có thể chưa gửi request, đang chờ response, hoặc server đã xử lý nhưng response chưa về. Phải phân biệt **trạng thái client** với **trạng thái nghiệp vụ tại upstream**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt deadline toàn operation, timeout riêng từng nhánh và timeout của HTTP transport.
- Thiết kế fan-out với một deadline chung và thời gian còn lại cho từng request.
- Hủy các publisher đang chạy trong Reactor/WebClient khi tổng deadline hết.
- Quản lý các `CompletableFuture` của JDK HttpClient và chủ động cancel futures con.
- Hiểu giới hạn cancellation của RestClient/OpenFeign blocking.
- Chọn chính sách all-or-nothing, partial result hoặc quorum.
- Tránh giữ connection, worker, buffer và bulkhead permits sau timeout/cancel.
- Kiểm thử nhánh nhanh, nhánh chậm, nhánh lỗi, cancellation và side effect đã được server commit.

## 2. Deadline tổng khác timeout riêng của từng HTTP call

### 2.1. Timeout của một nhánh

Timeout riêng giới hạn một HTTP call. Ví dụ:

```text
Customer API:  1.5s
Inventory API: 2.0s
Pricing API:   2.0s
```

Nó bảo vệ nhánh đó khỏi chờ vô hạn. Nhưng nếu caller bắt đầu ba nhánh cùng lúc và tổng deadline chỉ là 2 giây, không thể chờ từng nhánh hết timeout riêng rồi mới trả kết quả.

### 2.2. Deadline của logical operation

Deadline là **mốc cuối cùng** mà toàn bộ operation được phép hoàn tất. Mọi nhánh con phải dùng phần ngân sách còn lại:

```text
Tổng budget: 2.0s

t=0.0s   bắt đầu operation, tạo deadline
t=0.1s   ba nhánh được subscribe/gửi
t=0.4s   Customer hoàn tất
t=0.9s   Inventory hoàn tất
t=2.0s   deadline hết
         Pricing vẫn pending -> cancel
         tổng operation trả timeout/degraded result
```

Nếu nhánh Pricing chỉ bắt đầu ở t=1.5s, nó chỉ còn 0.5s, không được nhận thêm 2 giây.

### 2.3. Deadline phải bao gồm những gì?

Một logical request có thể trải qua:

1. Đợi admission/bulkhead hoặc executor.
2. Lấy/refresh token.
3. Đợi connection pool.
4. DNS, TCP connect, TLS handshake.
5. Gửi request và đọc response body.
6. Retry/backoff nếu được phép.
7. Decode, validate, tổng hợp dữ liệu và serialize response.

Nếu SLA là 2 giây end-to-end, chỉ đặt `responseTimeout=2s` cho từng HTTP client là chưa đủ. **Deadline tổng phải được tạo ở tầng operation**, rồi kiểm tra ở các bước.

## 3. Một đồng hồ deadline dùng chung trong một process

### 3.1. Dùng đồng hồ đơn điệu để đo thời gian còn lại

Trong cùng JVM, `System.nanoTime()` phù hợp để đo elapsed time. Không dùng `System.currentTimeMillis()` làm đồng hồ deadline nội bộ vì đồng hồ lịch có thể thay đổi do NTP hoặc thao tác quản trị.

```java
import java.time.Duration;

public final class Deadline {
    private final long startedAtNanos;
    private final long budgetNanos;

    private Deadline(Duration budget) {
        if (budget == null || budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException(
                    "Deadline budget must be positive");
        }
        this.startedAtNanos = System.nanoTime();
        this.budgetNanos = budget.toNanos();
    }

    public static Deadline after(Duration budget) {
        return new Deadline(budget);
    }

    public Duration remainingOrZero() {
        long elapsed = System.nanoTime() - startedAtNanos;
        long remaining = budgetNanos - elapsed;
        return remaining <= 0
                ? Duration.ZERO
                : Duration.ofNanos(remaining);
    }

    public boolean isExpired() {
        return remainingOrZero().isZero();
    }

    public Duration cap(Duration perCallLimit) {
        Duration remaining = remainingOrZero();
        return remaining.compareTo(perCallLimit) <= 0
                ? remaining
                : perCallLimit;
    }
}
```

Class này minh họa một budget trong **một JVM**. Production cần giới hạn duration hợp lý để tránh overflow khi chuyển sang nanoseconds. Deadline dùng `nanoTime` không được serialize trực tiếp sang máy khác vì mỗi process có mốc thời gian đơn điệu riêng.

### 3.2. Tạo deadline một lần, không tạo trong từng nhánh

Đúng:

```java
Deadline deadline = Deadline.after(Duration.ofSeconds(2));
Mono<Dashboard> result = aggregate(deadline);
```

Sai:

```java
// Sai: mỗi nhánh được cấp một budget mới tính từ thời điểm nhánh bắt đầu.
Mono<Customer> customer =
        customerClient.get().timeout(Duration.ofSeconds(2));
Mono<Inventory> inventory =
        inventoryClient.get().timeout(Duration.ofSeconds(2));
Mono<Pricing> pricing =
        pricingClient.get().timeout(Duration.ofSeconds(2));
```

Các timeout riêng vẫn có thể hữu ích làm **cap theo nhánh**, nhưng phải lấy giá trị nhỏ hơn giữa per-call cap và remaining deadline. Một nhánh được khởi chạy muộn phải nhận ít thời gian hơn nhánh đã khởi chạy sớm.

### 3.3. Truyền deadline qua ranh giới dịch vụ

Không truyền giá trị `System.nanoTime()` sang service khác. Có thể truyền một ngân sách tương đối còn lại (ví dụ header nội bộ `X-Request-Timeout-Ms`) hoặc một deadline chuẩn hóa theo giao thức đã thống nhất.

Service nhận phải:

- Kiểm tra giá trị hợp lệ và đặt cap nội bộ.
- Trừ thời gian xử lý/độ trễ truyền theo policy.
- Không tin một caller bên ngoài có thể tự yêu cầu deadline vô hạn.
- Truyền **remaining budget** xuống các downstream tiếp theo.
- Không reset toàn bộ timeout cho mỗi nhánh hoặc retry.

Nếu dùng timestamp tuyệt đối qua nhiều máy, cần xử lý clock skew và đồng bộ đồng hồ. Với một request nội bộ trong một process, monotonic elapsed time đơn giản và an toàn hơn.

## 4. Chọn chính sách tổng hợp: all-or-nothing, partial result hay quorum?

Hủy nhánh còn lại chỉ có ý nghĩa khi biết **kết quả tổng cần gì**.

| Chính sách | Khi nào hoàn tất? | Khi deadline hết |
| --- | --- | --- |
| **All-or-nothing** | Tất cả nhánh bắt buộc hoàn tất | Cancel các nhánh còn pending và trả timeout/failure |
| **Partial result** | Có thể trả kết quả từ các nhánh đã hoàn tất | Cancel phần còn lại; trả dữ liệu kèm trạng thái thiếu |
| **Quorum** | Đủ số lượng/kết quả tối thiểu | Nếu đã đủ quorum thì cancel phần còn lại; nếu chưa đủ, hết deadline thì fail/degraded |
| **First-success** | Một nhánh trong nhiều nguồn dự phòng thành công | Cancel các nguồn còn lại |

Ví dụ dashboard có thể hiển thị profile và tồn kho, còn giá khuyến mãi là tùy chọn. Nếu Pricing chậm, trả partial result với trạng thái `pricing=UNAVAILABLE` có thể hợp lý. Nhưng nếu thao tác đặt hàng cần cả inventory và price được xác nhận, không được tự bỏ qua nhánh bắt buộc.

### 4.1. Không biến timeout thành dữ liệu giả

Nếu Pricing API bị cancel, không tự gán `price=0`. Nếu Inventory API bị cancel, không gán `available=0` hoặc `available=999`. Biểu diễn rõ:

```java
sealed interface BranchResult<T>
        permits BranchSuccess, BranchUnavailable {}

record BranchSuccess<T>(T value) implements BranchResult<T> {}

record BranchUnavailable<T>(
        String reasonCode) implements BranchResult<T> {}
```

Đây là mô hình minh họa; ứng dụng cần xác định nhánh nào bắt buộc, nhánh nào có thể suy giảm và dữ liệu partial có được phép sử dụng trong nghiệp vụ hay không.

## 5. Reactor/WebClient: đặt timeout ngoài fan-out để cancel các nhánh

### 5.1. Mono.zip khởi chạy các nhánh khi subscribe

Với ba publisher độc lập:

```java
Mono<Customer> customer = customerClient.get()
        .uri("/customers/{id}", customerId)
        .retrieve()
        .bodyToMono(Customer.class);

Mono<Inventory> inventory = inventoryClient.get()
        .uri("/items/{sku}", sku)
        .retrieve()
        .bodyToMono(Inventory.class);

Mono<Pricing> pricing = pricingClient.get()
        .uri("/prices/{sku}", sku)
        .retrieve()
        .bodyToMono(Pricing.class);

Mono<Dashboard> dashboard = Mono.zip(
        customer, inventory, pricing)
        .map(tuple -> new Dashboard(
                tuple.getT1(), tuple.getT2(), tuple.getT3()));
```

`Mono.zip` subscribe vào các nguồn khi publisher tổng được subscribe. Nó chờ đủ các kết quả cần thiết để tạo tuple. Khi một nguồn phát lỗi hoặc kết thúc theo trường hợp làm zip không thể tạo tuple, zip có thể cancel các nguồn còn lại. **Đừng tự subscribe từng nhánh** rồi ghép kết quả bằng side effects.

### 5.2. Đặt deadline tổng bên ngoài zip

```java
Mono<Dashboard> dashboard = Mono.defer(() -> {
    Deadline deadline = Deadline.after(Duration.ofSeconds(2));

    Mono<Customer> customer = customerBranch(deadline);
    Mono<Inventory> inventory = inventoryBranch(deadline);
    Mono<Pricing> pricing = pricingBranch(deadline);

    return Mono.zip(customer, inventory, pricing)
            .map(tuple -> new Dashboard(
                    tuple.getT1(), tuple.getT2(), tuple.getT3()))
            .timeout(deadline.remainingOrZero());
});
```

`Mono.defer` tạo deadline tại thời điểm subscription, phù hợp khi publisher có thể được tạo trước rồi mới được framework subscribe. `timeout` đặt **sau khi hợp nhất các nhánh**, nên khi tổng thời gian hết nó phát TimeoutException và cancel upstream publisher tổng; cancellation được truyền xuống các nhánh theo Reactive Streams, nếu các nguồn hỗ trợ.

Nếu deadline đã hết trước lúc zip bắt đầu, `remainingOrZero()` là zero và timeout kích hoạt ngay. Trong production, nên có một error mapper phân biệt `DeadlineExceeded` với lỗi HTTP 504 nhận từ upstream.

### 5.3. Mỗi nhánh cũng dùng phần thời gian còn lại

```java
private <T> Mono<T> withinDeadline(
        Deadline deadline,
        java.util.function.Supplier<Mono<T>> source) {
    return Mono.defer(() -> {
        Duration remaining = deadline.remainingOrZero();
        if (remaining.isZero()) {
            return Mono.error(new java.util.concurrent.TimeoutException(
                    "Operation deadline exceeded before branch start"));
        }
        return source.get().timeout(remaining);
    });
}

private Mono<Customer> customerBranch(Deadline deadline) {
    return withinDeadline(deadline, () ->
            customerClient.get()
                    .uri("/customers/{id}", customerId)
                    .retrieve()
                    .bodyToMono(Customer.class));
}
```

Tương tự cho Inventory và Pricing. Đây là **timeout publisher theo remaining budget**. Vẫn nên cấu hình connect/response timeout trên HTTP connector để giới hạn các pha transport cụ thể; deadline Reactor không thay toàn bộ timeout của network stack.

### 5.4. Ví dụ đầy đủ: WebClient fan-out với deadline và cancellation observation

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

public final class DashboardGateway {
    private final WebClient customerClient;
    private final WebClient inventoryClient;
    private final WebClient pricingClient;

    public DashboardGateway(
            WebClient customerClient,
            WebClient inventoryClient,
            WebClient pricingClient) {
        this.customerClient = customerClient;
        this.inventoryClient = inventoryClient;
        this.pricingClient = pricingClient;
    }

    public Mono<Dashboard> load(String customerId, String sku) {
        return Mono.defer(() -> {
            Deadline deadline =
                    Deadline.after(Duration.ofSeconds(2));

            Mono<Customer> customer = withinDeadline(
                    deadline, () -> customerClient.get()
                            .uri("/customers/{id}", customerId)
                            .retrieve()
                            .bodyToMono(Customer.class))
                    .doFinally(signal -> recordBranch("customer", signal));

            Mono<Inventory> inventory = withinDeadline(
                    deadline, () -> inventoryClient.get()
                            .uri("/items/{sku}", sku)
                            .retrieve()
                            .bodyToMono(Inventory.class))
                    .doFinally(signal -> recordBranch("inventory", signal));

            Mono<Pricing> pricing = withinDeadline(
                    deadline, () -> pricingClient.get()
                            .uri("/prices/{sku}", sku)
                            .retrieve()
                            .bodyToMono(Pricing.class))
                    .doFinally(signal -> recordBranch("pricing", signal));

            return Mono.zip(customer, inventory, pricing)
                    .map(t -> new Dashboard(
                            t.getT1(), t.getT2(), t.getT3()))
                    .timeout(deadline.remainingOrZero());
        });
    }

    private <T> Mono<T> withinDeadline(
            Deadline deadline,
            java.util.function.Supplier<Mono<T>> source) {
        return Mono.defer(() -> {
            Duration remaining = deadline.remainingOrZero();
            if (remaining.isZero()) {
                return Mono.error(
                        new java.util.concurrent.TimeoutException(
                                "No remaining operation budget"));
            }
            return source.get().timeout(remaining);
        });
    }

    private void recordBranch(String name, SignalType signal) {
        // Chỉ ghi outcome/metrics đã được phân loại; không log body/token.
    }
}
```

`Customer`, `Inventory`, `Pricing` và `Dashboard` là DTO của ứng dụng. `recordBranch` là hook metrics/logging cần triển khai. Với cách đặt timeout này, khi một nhánh vượt remaining budget, nhánh đó phát timeout; `Mono.zip` không thể tạo dashboard đầy đủ và cancel các nhánh còn lại. Timeout tổng ngoài zip bảo vệ trường hợp các nhánh đều chậm.

**Không ghi mọi `SignalType.CANCEL` là “server đã hủy công việc”.** Nó chỉ chứng minh subscriber đã cancel publisher ở phía client.

### 5.5. Timeout ngoài zip và timeout từng nhánh có vai trò khác nhau

| Timeout | Vai trò |
| --- | --- |
| Connect timeout trên Reactor Netty | Giới hạn thiết lập kết nối TCP |
| Response/read timeout trên connector | Giới hạn pha đọc mạng theo semantics connector |
| Timeout trong từng branch | Không cho một nhánh vượt phần budget còn lại |
| Timeout ngoài zip | Deadline cuối cùng của logical request |

Nếu chỉ có timeout riêng từng nhánh và nhánh được subscribe lệch thời điểm, tổng thời gian có thể dài hơn SLA. Timeout ngoài zip là **hàng rào cuối**. Nếu chỉ có timeout ngoài zip, một connector có thể vẫn giữ resource trong một pha transport mà cancellation chưa giải phóng tức thời; cấu hình transport timeout và kiểm thử cleanup vẫn cần.

## 6. Cancellation trong Reactor là tín hiệu ngược dòng

Reactive Streams có tín hiệu `cancel` từ Subscriber về Publisher. Khi timeout operator hết thời gian, nó cancel upstream subscription. Trong fan-out, operator tổng hợp như `Mono.zip` có thể chuyển cancellation tới các nhánh đã subscribe.

```mermaid
sequenceDiagram
    participant O as Overall Mono / timeout
    participant Z as Mono.zip
    participant C as Customer WebClient
    participant I as Inventory WebClient
    participant P as Pricing WebClient
    O->>Z: subscribe
    Z->>C: subscribe
    Z->>I: subscribe
    Z->>P: subscribe
    C-->>Z: onNext Customer
    I-->>Z: onNext Inventory
    Note over O,P: Deadline tổng hết hạn
    O-->>Z: cancel
    Z-->>P: cancel
    Z-->>C: release/cancel nếu còn hoạt động
    Z-->>I: release/cancel nếu còn hoạt động
```

Trong sơ đồ, Customer và Inventory đã có kết quả trước deadline, còn Pricing vẫn pending. Chúng không còn cần thiết cho kết quả tổng nếu chính sách là all-or-nothing và timeout đã quyết định kết thúc operation.

### 6.1. Cancellation không phải một error signal

`doOnCancel` và `doFinally(SignalType.CANCEL)` hữu ích để quan sát cancellation. Nhưng cancellation khác `onError(TimeoutException)`:

- Timeout operator thường phát lỗi timeout tới downstream và cancel upstream.
- Một caller chủ động đóng kết nối có thể cancel subscription mà không phát timeout error.
- Một nhánh có thể bị cancel do sibling error, do zip không còn tạo được kết quả, hoặc do caller hủy.
- Không phải mọi cancellation đều là deadline hết hạn.

Ghi reason riêng: `OPERATION_DEADLINE`, `CALLER_DISCONNECTED`, `SIBLING_FAILED`, `QUORUM_REACHED` nếu ứng dụng có thể phân biệt.

### 6.2. Cancellation propagation cần được transport hỗ trợ

WebClient với Reactor Netty thường có thể hủy exchange/channel operation khi subscription bị cancel. Tuy nhiên:

- Request bytes có thể đã gửi tới server.
- Server có thể đã đọc body và bắt đầu xử lý.
- Proxy/gateway có thể đã buffer hoặc forward request.
- Một số thao tác decode/CPU hoặc resource tùy chỉnh có thể không dừng ngay.

Do đó, **cancellation là best-effort ở network/remote boundary**, không phải rollback transaction.

### 6.3. Không nuốt timeout trước khi tổng hợp

Nếu viết:

```java
Mono<Pricing> pricing = pricingBranch()
        .onErrorResume(error -> Mono.empty());

return Mono.zip(customerBranch(), inventoryBranch(), pricing);
```

`Mono.zip` có thể hoàn tất rỗng hoặc không tạo tuple như kỳ vọng khi một nguồn empty. Nếu chính sách partial result, map sang một kiểu `BranchResult` rõ ràng:

```java
Mono<BranchResult<Pricing>> pricing =
        pricingBranch()
                .<BranchResult<Pricing>>map(BranchSuccess::new)
                .onErrorResume(error ->
                        Mono.just(new BranchUnavailable<>(
                                classify(error))));
```

Không biến deadline tổng thành `BranchUnavailable` rồi tiếp tục chạy các nhánh còn lại vô hạn. Timeout ngoài operation vẫn phải cancel toàn bộ công việc pending.

## 7. JDK HttpClient: cancel từng CompletableFuture khi deadline tổng hết

### 7.1. sendAsync trả về handle của từng nhánh

JDK HttpClient cung cấp `sendAsync` và trả `CompletableFuture<HttpResponse<T>>`. Khi fan-out, phải giữ lại **từng future gốc** để có thể yêu cầu cancel:

```java
HttpRequest customerRequest = HttpRequest.newBuilder(customerUri)
        .GET().build();
HttpRequest inventoryRequest = HttpRequest.newBuilder(inventoryUri)
        .GET().build();
HttpRequest pricingRequest = HttpRequest.newBuilder(pricingUri)
        .GET().build();

CompletableFuture<HttpResponse<String>> customer =
        client.sendAsync(customerRequest,
                HttpResponse.BodyHandlers.ofString());
CompletableFuture<HttpResponse<String>> inventory =
        client.sendAsync(inventoryRequest,
                HttpResponse.BodyHandlers.ofString());
CompletableFuture<HttpResponse<String>> pricing =
        client.sendAsync(pricingRequest,
                HttpResponse.BodyHandlers.ofString());
```

Không gọi `client.send(...)` đồng bộ rồi mới bọc kết quả vào future. Khi đó request đã block thread trước khi có thể điều phối cancellation.

### 7.2. allOf không tự cancel các nhánh con

```java
CompletableFuture<Void> all = CompletableFuture.allOf(
        customer, inventory, pricing);
```

`allOf` tạo một future tổng hợp việc hoàn tất của các futures đầu vào. Nó **không tự động cancel các future còn lại** khi deadline của operation hết hoặc khi một nhánh lỗi. `orTimeout` trên future tổng hợp cũng không tự động cancel từng future con.

Cần giữ danh sách futures và viết một coordinator có trách nhiệm:

- Lập timer theo **remaining deadline**.
- Khi timer thắng cuộc đua hoàn tất, hoàn tất operation tổng bằng timeout và cancel từng future còn pending.
- Nếu caller cancel future tổng, cancel các futures con.
- Khi một nhánh lỗi và policy fail-fast, cancel các nhánh khác.
- Khi tất cả thành công, tổng hợp theo thứ tự đã định và hủy timer.

### 7.3. Coordinator minh họa cho CompletableFuture

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public final class FutureFanOut {
    private FutureFanOut() {}

    public static <T> CompletableFuture<List<T>> allOrCancel(
            List<CompletableFuture<T>> branches,
            Duration remainingBudget,
            ScheduledExecutorService timer) {

        CompletableFuture<List<T>> result = new CompletableFuture<>();
        if (remainingBudget.isZero()
                || remainingBudget.isNegative()) {
            branches.forEach(f -> f.cancel(true));
            result.completeExceptionally(
                    new TimeoutException("Deadline already expired"));
            return result;
        }
        if (branches.isEmpty()) {
            result.complete(List.of());
            return result;
        }

        AtomicInteger successful = new AtomicInteger();
        ScheduledFuture<?> deadlineTask = timer.schedule(() -> {
            if (result.completeExceptionally(
                    new TimeoutException("Overall deadline exceeded"))) {
                branches.forEach(f -> f.cancel(true));
            }
        }, remainingBudget.toNanos(), TimeUnit.NANOSECONDS);

        for (CompletableFuture<T> branch : branches) {
            branch.whenComplete((value, error) -> {
                if (error != null) {
                    Throwable cause = unwrap(error);
                    if (result.completeExceptionally(cause)) {
                        branches.forEach(other -> {
                            if (other != branch) {
                                other.cancel(true);
                            }
                        });
                    }
                    return;
                }

                if (successful.incrementAndGet() == branches.size()) {
                    List<T> values = branches.stream()
                            .map(CompletableFuture::join)
                            .toList();
                    result.complete(values);
                }
            });
        }

        result.whenComplete((value, error) -> {
            deadlineTask.cancel(false);
            if (result.isCancelled()) {
                branches.forEach(f -> f.cancel(true));
            }
        });
        return result;
    }

    private static Throwable unwrap(Throwable error) {
        if (error instanceof CompletionException
                && error.getCause() != null) {
            return error.getCause();
        }
        return error;
    }
}
```

Đây là coordinator minh họa **all-or-nothing**:

- Deadline được cấp từ operation caller; không tự tạo lại một budget mới cho từng branch.
- Khi timer hoàn tất `result` bằng timeout trước, nó gọi `cancel(true)` trên futures con.
- Khi một branch lỗi trước deadline, nó hoàn tất operation tổng bằng lỗi và cancel các branch khác.
- Khi tất cả thành công, nó tổng hợp theo thứ tự list đầu vào.
- Khi caller cancel `result`, callback cancel các nhánh con và timer được hủy.

`ScheduledExecutorService` phải là executor dùng chung do ứng dụng quản lý, không tạo một thread/timer mới cho từng request. Trong code production cần bổ sung metrics cho từng nhánh, xử lý lỗi cancellation có phân loại, deadline overflow và policy partial/quorum nếu cần.

### 7.4. Cancel CompletableFuture là yêu cầu best-effort

`CompletableFuture.cancel(true)` làm future hoàn tất theo trạng thái cancelled. Với `sendAsync` của JDK HttpClient, cancellation có thể được dùng để yêu cầu hủy exchange, nhưng **không đảm bảo server chưa nhận hoặc chưa xử lý request**. Với future do `supplyAsync` bọc blocking RestClient, cancel future không nhất thiết interrupt hoặc dừng HTTP I/O đang chạy.

### 7.5. orTimeout và completeOnTimeout không thay coordinator

`orTimeout(long, TimeUnit)` hoàn tất future bằng `TimeoutException` sau ngưỡng; `completeOnTimeout(value, long, TimeUnit)` hoàn tất bằng một giá trị fallback. Cả hai không tự hiểu danh sách nhánh con mà bạn muốn cancel. Nếu dùng trên future tổng, vẫn phải gắn callback để cancel futures gốc.

Không dùng `completeOnTimeout(emptyDashboard)` nếu ứng dụng không thể phân biệt dashboard thật với dashboard bị cắt nhánh. Dữ liệu partial cần có trạng thái và provenance.

## 8. Spring RestClient/OpenFeign blocking: cancellation có giới hạn hơn

### 8.1. Fan-out blocking bằng executor riêng

Nếu đang dùng RestClient hoặc OpenFeign đồng bộ, mỗi nhánh thường chiếm một worker trong lúc chờ network. Có thể chạy qua executor có giới hạn:

```java
ExecutorService workers = new ThreadPoolExecutor(
        8, 8,
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(32),
        new ThreadPoolExecutor.AbortPolicy());

Future<Customer> customer = workers.submit(
        () -> customerRestClient.get()
                .uri("/customers/{id}", customerId)
                .retrieve()
                .body(Customer.class));
```

Ví dụ chỉ khởi chạy một nhánh để minh họa. Trong fan-out thực tế, giữ `Future` của **mọi task** và khi deadline tổng hết, gọi `cancel(true)` cho task còn pending/running, sau đó đặt timeout thực ở HTTP transport.

### 8.2. Future.cancel(true) không bảo đảm dừng socket I/O

Với task blocking:

- `cancel(true)` có thể yêu cầu interrupt worker.
- HTTP client hoặc request factory có thể không phản ứng ngay với interrupt.
- Thread có thể tiếp tục bị giữ đến khi connect/read timeout thật hết.
- Server có thể đã nhận và xử lý request trước khi worker bị interrupt.
- Queue task chưa bắt đầu có thể bị hủy dễ hơn task đang chạy.

Do đó, **không dùng cancellation thay cho connect/read/response timeout**. Cần transport có timeout hữu hạn, pool lease timeout và giới hạn worker/queue.

### 8.3. Bọc blocking client trong Reactor

Nếu một WebFlux endpoint tạm thời phải gọi RestClient/OpenFeign:

```java
Mono<Customer> customer = Mono.fromCallable(
                () -> blockingCustomerClient.get(customerId))
        .subscribeOn(Schedulers.boundedElastic());
```

Khi operation tổng timeout, Reactor sẽ cancel subscription của nhánh. Tuy nhiên, lời gọi blocking đã bắt đầu **có thể vẫn tiếp tục trên worker** nếu transport không dừng ngay. Cần:

- Timeout thật ở RestClient/Feign transport.
- Bounded scheduler/bulkhead và queue cap.
- Kiểm thử thread được giải phóng sau timeout.
- Không gọi `block()` trên event-loop để đợi nhánh blocking.

Nếu fan-out nhiều HTTP I/O đồng thời là workload chính, cân nhắc WebClient reactive để cancellation/backpressure đi xuyên pipeline tốt hơn.

## 9. Deadline tổng và timeout transport phải phối hợp

Một request fan-out có thể được bảo vệ bởi nhiều giới hạn:

| Lớp | Ví dụ | Mục tiêu |
| --- | --- | --- |
| Overall operation deadline | 2 giây cho dashboard | Kết thúc toàn logical request |
| Per-branch budget | remaining 1,4 giây cho Pricing | Không cho một nhánh vượt phần còn lại |
| Connection pool lease | 200 ms | Không chờ lấy socket quá lâu |
| Connect timeout | 300 ms | Giới hạn tạo TCP connection |
| TLS handshake | Theo transport | Giới hạn bắt tay TLS nếu có knob riêng |
| Response/read timeout | Theo connector | Không chờ response/dữ liệu vô hạn |
| Body-size limit | Ví dụ 1 MB | Không buffer response quá lớn |

Không cộng các timeout một cách máy móc: pha có thể chồng lấp hoặc timer bắt đầu ở thời điểm khác nhau. **Deadline tổng là hàng rào end-to-end**, còn timeout pha là bảo vệ tài nguyên và giúp phân loại nguyên nhân.

### 9.1. Truyền remaining budget cho mỗi nhánh

Ví dụ deadline còn 900 ms, nhưng policy của Inventory cho phép tối đa 600 ms:

\[
branchTimeout = \min(remainingDeadline,\ perBranchCap)
\]

Khi đó nhánh Inventory nhận 600 ms. Nếu deadline còn 250 ms, nhánh chỉ nhận 250 ms dù per-branch cap là 600 ms.

### 9.2. Đừng để retry reset deadline

Nếu mỗi nhánh retry một lần, không cấp lại toàn bộ budget 2 giây. Attempt thứ hai phải dùng **remaining budget sau attempt đầu và backoff**. Khi không còn đủ thời gian cho backoff + attempt, dừng retry và cancel các nhánh còn lại nếu deadline operation đã hết.

### 9.3. Queue time cũng tiêu thụ deadline

Nếu request phải đợi 700 ms trong bulkhead/executor queue trước khi được schedule, nó chỉ còn 1,3 giây trong deadline 2 giây. Đừng tạo deadline **sau khi task đã chờ queue**, nếu SLA được đo từ lúc inbound request đến.

## 10. Khi một nhánh lỗi sớm: cancel siblings hay đợi tất cả?

Deadline hết không phải nguyên nhân duy nhất khiến các nhánh còn lại không cần thiết. Một nhánh có thể lỗi sớm, làm kết quả tổng không thể hoàn thành.

### 10.1. Fail-fast

Nếu mọi nhánh đều bắt buộc:

- Một nhánh lỗi → kết quả tổng thất bại.
- Cancel các nhánh pending ngay.
- Không chờ tới deadline mới dừng.

`Mono.zip` thường phù hợp với mô hình fail-fast khi lỗi một nguồn làm tổng hợp không thể tiếp tục. Với CompletableFuture, cần coordinator chủ động cancel siblings khi nhận lỗi đầu tiên.

### 10.2. Partial result

Nếu một nhánh là tùy chọn:

- Chuyển lỗi có thể chấp nhận thành `BranchUnavailable`.
- Chờ các nhánh bắt buộc.
- Deadline tổng vẫn cancel các nhánh pending.
- Trả partial result kèm danh sách dữ liệu thiếu và trạng thái freshness.

Không chuyển `TimeoutException` thành giá trị mặc định rồi quên rằng nhánh bị cắt. Caller phải biết dữ liệu nào đã xác minh.

### 10.3. Quorum / first-success

Một truy vấn có thể gọi ba replica hoặc nhiều nguồn dữ liệu. Khi đủ hai kết quả nhất quán (quorum) hoặc có một nguồn dự phòng thành công (first-success), các nhánh còn lại không còn cần thiết.

Khi đạt quorum/first-success:

- Cancel các nhánh pending.
- Vẫn giữ lại kết quả/metadata cần đối chiếu nếu consistency policy yêu cầu.
- Không cancel nhánh đang thực hiện side effect nếu không có giao thức an toàn.
- Đo số nhánh đã chạy và số nhánh bị cancel để theo dõi chi phí fan-out.

**Hủy nhánh vì đã đủ kết quả** khác hủy vì deadline hết. Metrics nên phân biệt hai reason.

## 11. Side effects: cancellation không rollback request đã tới server

### 11.1. Read fan-out an toàn hơn write fan-out

GET profile, GET inventory và GET pricing thường có thể cancel khi caller không còn cần kết quả. Tuy nhiên, chúng vẫn có thể tạo audit logs, cache misses hoặc tải database; cancellation không làm các chi phí đã xảy ra biến mất.

Fan-out nhiều POST để tạo order, payment hoặc reservation nguy hiểm hơn. Một nhánh bị cancel sau khi gửi body có thể đã commit thành công. Client không nhận response không có nghĩa operation chưa xảy ra.

### 11.2. Ví dụ POST đã commit nhưng nhánh bị cancel

```mermaid
sequenceDiagram
    participant A as Aggregator
    participant P as Payment API
    participant O as Order API
    A->>P: POST payment (key=pay-42)
    A->>O: POST order (key=order-42)
    P->>P: Commit payment
    O->>O: Commit order
    Note over A,O: Deadline tổng hết
    A--xP: Cancel client wait
    A--xO: Cancel client wait
    Note over P,O: Server có thể đã commit cả hai
    P-->>P: Hoàn tất xử lý nội bộ
    O-->>O: Hoàn tất xử lý nội bộ
```

Nếu aggregator trả timeout, trạng thái hai nghiệp vụ có thể **không xác định**. Không thể “hủy các nhánh còn lại” theo nghĩa rollback những gì đã commit.

### 11.3. Idempotency và operation status

Với side-effecting calls:

1. Sinh một operation key cho mỗi logical operation.
2. Gửi cùng key qua mọi attempt của cùng nhánh.
3. Provider phải hỗ trợ deduplication và định nghĩa retention window.
4. Khi outcome unknown, tra cứu operation/payment/order status trước khi phát lệnh mới.
5. Nếu cần bù trừ, dùng business compensation/saga theo workflow, không dựa vào TCP cancel.

### 11.4. Deadline hết không nên âm thầm xóa kết quả đã biết

Nếu Payment branch đã trả `201` và Order branch vẫn pending khi deadline hết, aggregator phải giữ thông tin Payment đã thành công để reconciliation. Không chỉ ném một TimeoutException chung rồi mất operation ID. Với write workflows, nên lưu correlation/operation IDs ở durable store trước khi trả trạng thái timeout.

## 12. Cleanup: response body, connection, permit và worker

Cancellation có ích khi nó giải phóng tài nguyên. Cần kiểm tra từng lớp:

| Resource | Cleanup cần làm | Rủi ro nếu không |
| --- | --- | --- |
| WebClient subscription | Propagate cancel và xử lý `doFinally(CANCEL)` | Request/stream vẫn tiếp tục |
| Reactor Netty channel/exchange | Connector hủy/dispose theo khả năng | Connection/socket bị giữ lâu |
| JDK HttpClient future | Gọi `cancel(true)` trên futures gốc | Nhánh pending vẫn chờ |
| Response body/stream | Đóng hoặc drain theo contract | Pool không reuse được connection |
| Semaphore Bulkhead | Release permit khi complete/error/cancel | Permit leak, mọi calls sau bị reject |
| ThreadPoolBulkhead/executor | Cancel queued tasks, interrupt running tasks best-effort | Queue và worker bị chiếm |
| Scheduler/timer | Hủy timeout tasks đã không còn cần | Timer queue phình |
| Buffer/file/temp resource | Dispose/delete trong finally/usingWhen | Memory/disk leak |

### 12.1. Dùng usingWhen cho resource reactive

Khi một nhánh sở hữu resource cần async cleanup, `usingWhen` có thể biểu diễn cleanup cho complete, error và cancel:

```java
Mono<Result> readWithResource() {
    return Mono.usingWhen(
            acquireResource(),
            resource -> readFrom(resource),
            resource -> closeAsync(resource),             // complete
            (resource, error) -> closeAsync(resource),    // error
            resource -> closeAsync(resource));            // cancel
}
```

Các hàm `acquireResource`, `readFrom` và `closeAsync` là thành phần ứng dụng. Cleanup cần idempotent, bounded và không block event-loop. Không nuốt cleanup errors một cách mù; ghi metrics/log có redaction.

### 12.2. Đừng dùng doFinally như nơi đóng mọi resource blocking

`doFinally` hữu ích để quan sát terminal signal. Nếu cleanup cần blocking I/O, không thực hiện trực tiếp trên event-loop. Dùng resource abstraction có cleanup async hoặc offload có kiểm soát. Đảm bảo cleanup không vượt deadline vô hạn và có timeout riêng phù hợp.

### 12.3. Permit phải được release trên cancel

Khi Bulkhead operator giữ permit cho một branch đang chạy, cancellation phải dẫn tới release theo semantics của operator. Test cả complete, error và cancel; không chỉ kiểm thử đường thành công. Nếu tự viết semaphore wrapper, dùng `try/finally` hoặc `doFinally` theo đúng lifecycle để release một lần.

## 13. CompletableFuture: những điểm dễ hiểu nhầm

### 13.1. allOf không phải structured cancellation

`CompletableFuture.allOf(a, b, c)` chỉ tạo một future tổng hợp việc hoàn tất. Nó không tự:

- Cancel `b` và `c` khi `a` lỗi.
- Cancel các nhánh khi caller đóng kết nối.
- Đặt một deadline tuyệt đối xuyên cả fan-out.
- Biết nhánh nào là optional hay side-effecting.

Phải viết coordinator hoặc dùng abstraction structured concurrency phù hợp phiên bản/runtime.

### 13.2. thenCombine không tự hủy nhánh

`thenCombine` ghép kết quả hai futures sau khi cả hai có kết quả. Nếu một nhánh chậm, future tổng thường vẫn chờ. Nếu deadline hết, cần cancel các future gốc được giữ lại.

### 13.3. Cancel stage dẫn xuất không chắc cancel source

Nếu:

```java
CompletableFuture<Response> original = client.sendAsync(request, handler);
CompletableFuture<Dto> mapped = original.thenApply(this::decode);
```

...giữ cả `original` và `mapped`. Hủy stage dẫn xuất không nên được coi là bằng chứng HTTP exchange gốc chắc chắn đã bị hủy theo ý muốn. Coordinator cần giữ handle tới **future do transport trả về**.

### 13.4. Interrupt không phải remote rollback

`Future.cancel(true)` hoặc `CompletableFuture.cancel(true)` có thể yêu cầu interruption/cancellation tùy implementation, nhưng:

- HTTP transport có thể không phản ứng tức thì.
- Request có thể đã gửi tới proxy/origin.
- Server có thể đã commit.
- Một tác vụ CPU hoặc callback có thể cần tự kiểm tra interrupt/cancel.

Đặt timeout thật ở HTTP client và thiết kế idempotency/compensation cho writes.

## 14. Kiểm thử cancellation với WebClient và MockWebServer

Một test tốt phải chứng minh:

1. Các nhánh thực sự được subscribe và gửi request.
2. Nhánh nhanh hoàn tất trước deadline.
3. Nhánh chậm vẫn pending.
4. Deadline tổng phát timeout.
5. Nhánh pending nhận cancellation signal.
6. Không có thêm request mới được phát sau khi operation đã hết hạn.

### 14.1. MockWebServer: một nhánh nhanh, một nhánh chậm

Ví dụ dùng OkHttp MockWebServer 4.x, JUnit Jupiter, Spring WebFlux và Reactor Test:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class FanOutCancellationTest {
    @Test
    void totalDeadlineCancelsSlowBranch() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(200).setBody("{\"name\":\"Ada\"}"));
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setHeadersDelay(3, java.util.concurrent.TimeUnit.SECONDS)
                .setBody("{\"available\":12}"));
        server.start();

        AtomicBoolean slowBranchCancelled = new AtomicBoolean();
        try {
            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            Mono<String> fast = client.get()
                    .uri("/customer")
                    .retrieve()
                    .bodyToMono(String.class);

            Mono<String> slow = client.get()
                    .uri("/inventory")
                    .retrieve()
                    .bodyToMono(String.class)
                    .doOnCancel(() -> slowBranchCancelled.set(true));

            Mono<String> total = Mono.zip(fast, slow)
                    .map(tuple -> tuple.getT1() + tuple.getT2())
                    .timeout(Duration.ofMillis(500));

            StepVerifier.create(total)
                    .expectError(java.util.concurrent.TimeoutException.class)
                    .verify(Duration.ofSeconds(3));

            assertTrue(slowBranchCancelled.get());
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Test này chứng minh cancellation được gửi tới publisher chậm và cả hai request đã được tạo trong kịch bản loopback. Nó **không chứng minh server đã dừng xử lý**, cũng không kiểm tra TLS/proxy hay remote rollback. Thời gian delay/timeout cần đủ cách biệt để tránh flaky CI.

### 14.2. Kiểm tra branch error cancel siblings

Thêm fixture:

- Nhánh A trả 503 nhanh.
- Nhánh B chờ response nhiều giây.
- Tổng hợp theo all-or-nothing.

Kỳ vọng: nếu lỗi A không được map thành partial result, tổng phát error và nhánh B nhận cancellation. Nếu policy là partial result, map lỗi A thành `BranchUnavailable` và chờ nhánh bắt buộc còn lại trong cùng deadline.

### 14.3. Test không subscription thì không có request

WebClient publisher thường lazy:

```java
Mono<String> pending = client.get()
        .uri("/inventory")
        .retrieve()
        .bodyToMono(String.class);

assertEquals(0, server.getRequestCount());
// Chỉ khi subscribe/verify mới phát HTTP request.
```

Đừng gọi `subscribe()` trong service để “chạy trước” rồi trả cùng publisher cho controller. Điều đó có thể tạo hai subscriptions và hai HTTP requests.

## 15. Kiểm thử JDK HttpClient future cancellation

### 15.1. Test coordinator bằng future chưa hoàn tất

Có thể kiểm tra logic hủy bằng future được điều khiển thủ công:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.List;
import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

class FutureFanOutTest {
    @Test
    void deadlineCancelsOutstandingBranches() throws Exception {
        ScheduledExecutorService timer =
                Executors.newSingleThreadScheduledExecutor();
        CompletableFuture<String> fast =
                CompletableFuture.completedFuture("customer");
        CompletableFuture<String> slow = new CompletableFuture<>();

        try {
            CompletableFuture<List<String>> total =
                    FutureFanOut.allOrCancel(
                            List.of(fast, slow),
                            Duration.ofMillis(100),
                            timer);

            ExecutionException error = assertThrows(
                    ExecutionException.class,
                    () -> total.get(2, TimeUnit.SECONDS));
            assertInstanceOf(TimeoutException.class, error.getCause());
            assertTrue(slow.isCancelled());
            assertEquals("customer", fast.join());
        } finally {
            timer.shutdownNow();
        }
    }
}
```

Đây là test coordinator, không phải HTTP wire test. Nó chứng minh future đang pending được cancel khi timer thắng. Bổ sung integration test với JDK HttpClient `sendAsync` và server loopback để kiểm tra transport cancellation trong JDK version thực tế.

### 15.2. Test transport bằng MockWebServer

Kịch bản đề xuất:

1. MockWebServer giữ response nhánh Inventory bằng header delay dài hơn operation deadline.
2. JDK HttpClient gọi `sendAsync` cho Customer và Inventory.
3. Coordinator `allOrCancel` nhận cùng deadline 500 ms.
4. Future tổng kết thúc bằng TimeoutException.
5. `inventoryFuture.isCancelled()` là true.
6. Server request count cho thấy Inventory đã nhận request trước khi cancellation được yêu cầu.
7. Không kết luận server chưa xử lý chỉ từ future cancelled.

Đóng server và timer trong `finally`. Không dùng delay sát deadline; dùng khoảng cách đủ lớn để CI ổn định.

## 16. Deadline propagation và cancellation khi client disconnect

### 16.1. Caller disconnect là một lý do cancel khác

Một trình duyệt có thể đóng kết nối trước khi server hoàn tất. Framework reactive có thể cancel response pipeline. Khi đó, các outbound branches không còn cần thiết nếu không có tác vụ nền được ủy quyền riêng.

Phân biệt:

- `OPERATION_DEADLINE`: hết ngân sách xử lý.
- `CALLER_DISCONNECTED`: client inbound đã ngắt kết nối.
- `SIBLING_FAILED`: một nhánh bắt buộc thất bại.
- `QUORUM_REACHED`: đã đủ kết quả.
- `APPLICATION_SHUTDOWN`: service đang graceful shutdown.

Mỗi reason có thể có policy khác nhau. Ví dụ một tác vụ thanh toán đã được chấp nhận và phải hoàn tất sau khi caller disconnect có thể cần **durable background workflow**, không phải cancel như một GET dashboard.

### 16.2. Không tiếp tục fan-out sau deadline

Nếu một nhánh hoàn tất và callback của nó định khởi chạy nhánh tiếp theo, kiểm tra deadline trước khi schedule:

```java
if (deadline.isExpired()) {
    return Mono.error(new TimeoutException(
            "No budget remains for next branch"));
}
return nextBranch(deadline);
```

Không phát thêm HTTP calls khi operation đã timeout. Với retry, kiểm tra cả **remaining budget trước backoff và trước mỗi attempt**.

### 16.3. Propagate cancellation qua nested fan-out

Một nhánh có thể tự fan-out tiếp:

```text
Dashboard operation
  ├─ Customer branch
  ├─ Inventory branch
  │    ├─ Warehouse A
  │    └─ Warehouse B
  └─ Pricing branch
       ├─ Base price
       └─ Promotion
```

Khi deadline tổng hết, cancellation phải đi xuống cả cây publisher/future. Nếu một tầng tự `subscribe()` rồi tách khỏi parent, nó trở thành **orphan work** và không còn nhận cancellation của operation gốc.

Dùng composition/structured ownership: nhánh con là child của publisher/future tổng; không tách vòng đời nếu chưa có một workflow background được quản lý rõ.

## 17. Observability: biết nhánh nào bị cancel và tại sao

### 17.1. Metrics nên tách theo operation và branch

| Metric/event | Ý nghĩa |
| --- | --- |
| Logical operation count | Số yêu cầu tổng từ caller |
| Branch started/completed | Số nhánh thực sự được khởi chạy/hoàn tất |
| Branch cancelled by deadline | Nhánh bị cancel vì deadline tổng |
| Branch cancelled by sibling failure | Nhánh bị hủy sau lỗi bắt buộc |
| Branch cancelled after quorum | Không còn cần kết quả bổ sung |
| Branch timeout | Timeout riêng nhánh/transport |
| Overall deadline exceeded | Deadline của operation tổng |
| HTTP request attempts | Số attempts thực sự tới connector/origin |
| Active connections/pool pending | Tài nguyên network đang bị chiếm |
| Active workers/queue/rejections | Tài nguyên executor/bulkhead |
| Unknown side-effect outcomes | Calls có thể đã commit nhưng không nhận response |

Không gộp tất cả thành một metric `cancelled_total` duy nhất nếu cần phân tích nguyên nhân. Dùng nhãn low-cardinality như tên branch `inventory`/`pricing` và cancellation reason; không dùng customer ID, order ID, raw URL hay token làm labels.

### 17.2. Log an toàn và hữu ích

Một event có thể ghi:

```json
{
  "event": "fanout_branch_cancelled",
  "operation": "dashboard-read",
  "branch": "pricing",
  "reason": "OPERATION_DEADLINE",
  "elapsed_ms": 2000,
  "remaining_ms": 0,
  "request_id": "correlation-id"
}
```

JSON trên chỉ là cấu trúc minh họa. Trong production không log bearer token, cookie, body nhạy cảm hoặc định danh cá nhân; correlation ID chỉ nên xuất hiện trong log/traces theo chính sách, không làm metric label có cardinality cao.

### 17.3. Đừng hiểu request count giảm là cancellation hoạt động

Một request có thể timeout trước khi nhánh được schedule, nên origin không thấy request. Trường hợp khác, request đã tới server nhưng client cancel trước response; origin vẫn đếm request. Đo đồng thời:

- Branch subscription/start.
- Connector request started/completed/cancelled nếu có.
- Origin request count.
- Server-side operation commit/status cho writes.

Chỉ kết hợp các góc nhìn mới phân biệt được **chưa gửi**, **đã gửi rồi cancel chờ**, và **đã commit nhưng response mất**.

## 18. Các phản mẫu cần tránh

### 18.1. Mỗi nhánh tự tạo timeout mới

```java
// Sai với một deadline tổng:
Mono.zip(
    customer().timeout(Duration.ofSeconds(2)),
    inventory().timeout(Duration.ofSeconds(2)),
    pricing().timeout(Duration.ofSeconds(2)));
```

Các nhánh có thể cùng chạy gần 2 giây, nhưng nếu có queue/schedule lệch hoặc retry, tổng operation vẫn có thể vượt ngân sách. Tạo deadline một lần và đặt timeout tổng ngoài aggregate.

### 18.2. Timeout aggregate nhưng không giữ handle futures gốc

```java
// Chưa đủ: timeout future tổng không tự cancel các futures con.
CompletableFuture.allOf(a, b, c)
        .orTimeout(2, TimeUnit.SECONDS);
```

Giữ danh sách `a`, `b`, `c` và chủ động gọi `cancel(true)` khi deadline thắng. Nếu cần fail-fast khi một branch lỗi, coordinator cũng phải cancel siblings ngay lúc lỗi đầu tiên.

### 18.3. Tự subscribe nhánh rồi không quản lý lifecycle

```java
// Sai: publisher tách khỏi request tổng.
pricingBranch().subscribe();
return Mono.zip(customerBranch(), inventoryBranch());
```

Pricing trở thành orphan work; timeout/cancel của zip không kiểm soát nó. Giữ tất cả branches trong một composition tree.

### 18.4. Dùng Thread.sleep trên event-loop để chờ nhánh

Không dùng `Thread.sleep` hoặc `Future.get`/`join` blocking trong WebFlux event-loop. Dùng reactive composition hoặc offload blocking tasks sang executor có giới hạn.

### 18.5. Tin rằng cancel(true) rollback remote

Cancel chỉ tác động đến future/call ở client theo khả năng implementation. Server có thể đã commit. Với writes, cần idempotency, operation status và compensation.

### 18.6. Dùng fallback giả để zip hoàn tất

Không map mọi timeout thành giá trị nghiệp vụ bình thường như price 0, stock 0 hoặc payment success. Dùng trạng thái partial/degraded rõ ràng và chỉ khi business contract cho phép.

### 18.7. Không đóng response body/stream

Một branch bị timeout trong lúc đọc body phải giải phóng stream/connection theo contract. Nếu không, request tiếp theo có thể chờ pool lease dù upstream đã hồi phục.

### 18.8. Deadline bắt đầu quá muộn

Nếu chỉ tạo deadline sau khi chờ executor/bulkhead, thời gian queue không được tính vào SLA. Tạo deadline ở đầu logical operation.

## 19. Bài tập tình huống và lời giải định hướng

### Bài A — Một nhánh chậm hơn tổng deadline

Dashboard gọi ba API song song. Customer hoàn tất 300 ms, Inventory 700 ms, Pricing 5 giây. Tổng deadline 1 giây.

**Đáp án:** Đặt deadline chung 1 giây ở operation. Khi timeout, cancel publisher/future Pricing còn pending; không chờ timeout riêng 5 giây. Trả timeout hoặc partial result theo contract. Quan sát cancellation reason.

### Bài B — Mỗi nhánh có timeout 1 giây, nhưng tổng mất 2,5 giây

Các nhánh được schedule lệch nhau vì worker queue; nhánh cuối bắt đầu muộn và nhận timeout mới.

**Đáp án:** Deadline phải được tạo trước queue và chia sẻ. Khi branch bắt đầu, dùng remaining budget; không reset duration từ lúc nhánh được schedule.

### Bài C — Mono.zip timeout nhưng server vẫn ghi request

WebClient gửi GET và sau 200 ms aggregate timeout. Mock server đã nhận request, nhưng client không đọc response.

**Đáp án:** Đây là điều có thể xảy ra. Cancellation dừng subscriber/transport ở client; server đã nhận request không tự quên nó. Với GET thường chỉ còn chi phí đã xảy ra; với POST phải xem outcome unknown.

### Bài D — CompletableFuture.allOf timeout nhưng nhánh vẫn chạy

Nhóm gọi `CompletableFuture.allOf(a, b, c).orTimeout(2, TimeUnit.SECONDS)` và cho rằng a/b/c đã cancel.

**Đáp án:** Sai. Future tổng bị complete exceptionally; futures con không tự động cancel. Giữ handles và chủ động cancel pending futures khi deadline task thắng.

### Bài E — RestClient chạy trong boundedElastic, timeout tổng hết

Reactor cancel Mono wrapping RestClient, nhưng worker vẫn chờ socket 15 giây.

**Đáp án:** Cancellation không nhất thiết interrupt/dừng blocking I/O. Đặt connect/read/response timeout thật ở request factory, bounded workers/queue, và kiểm thử resource release. Cân nhắc WebClient cho fan-out I/O lớn.

### Bài F — Payment và Order fan-out cùng lúc

Payment API đã commit, Order API còn pending. Deadline tổng hết, aggregator cancel cả hai.

**Đáp án:** Không được hiểu là cả hai transaction rollback. Ghi operation IDs và trạng thái known/unknown; tra cứu/reconcile payment/order. Thiết kế saga/compensation nếu nghiệp vụ yêu cầu.

### Bài G — Partial result có stock nhưng không có price

Pricing là nhánh tùy chọn; Inventory là nhánh bắt buộc. Deadline hết khi Pricing pending nhưng Inventory đã hoàn tất.

**Đáp án:** Nếu contract cho phép, trả partial dashboard với `pricing=UNAVAILABLE` và freshness/provenance rõ. Không gán price mặc định. Hủy nhánh Pricing còn pending.

### Bài H — Nested fan-out không dừng

Dashboard zip ba nhánh, nhưng Pricing tự gọi `subscribe()` để fan-out sang promotion service.

**Đáp án:** Promotion publisher đã tách khỏi lifecycle tổng, nên parent cancellation không truyền xuống. Compose nested branches thành publisher con và trả về parent; không tự subscribe.

### Bài I — Future đã hoàn tất khi timer chạy

Một nhánh hoàn tất đúng lúc deadline task chạy; race khiến coordinator báo timeout dù kết quả đã có.

**Đáp án:** Dùng atomic completion (`complete`/`completeExceptionally`) để chỉ một bên thắng; định nghĩa deadline strict hay cho phép completion trước mốc. Test race nhiều lần và không dùng hai boolean không đồng bộ.

## 20. Checklist triển khai fan-out cancellation

### Deadline và fan-out

- [ ] Deadline được tạo một lần ở đầu logical operation, trước queue/scheduler.
- [ ] Mỗi nhánh dùng remaining budget, không nhận timeout mới đầy đủ.
- [ ] Có timeout transport cho connect/read/response và giới hạn body size.
- [ ] Timeout aggregate đặt ngoài composition để cancel các nhánh pending.
- [ ] Chọn rõ all-or-nothing, partial result, quorum hoặc first-success.
- [ ] Nếu một nhánh lỗi bắt buộc, cancel siblings ngay theo fail-fast policy.
- [ ] Không phát thêm branch/retry sau khi deadline hết.

### Reactor/WebClient

- [ ] Các nhánh được compose bằng `Mono.zip`/`Flux` operators; không tự `subscribe()` để chạy ngầm.
- [ ] `timeout` bao phủ aggregate và từng branch dùng remaining budget.
- [ ] Quan sát `doFinally(CANCEL)`/`doOnCancel` nhưng không coi đó là remote rollback.
- [ ] Test cancellation đi xuống connector và response body được cleanup.
- [ ] `Mono.block()`/`Future.get()` không chạy trên Reactor event-loop.
- [ ] Nested fan-out vẫn nằm trong cùng publisher lifecycle.

### JDK futures và blocking clients

- [ ] Giữ handle của từng `sendAsync` future gốc.
- [ ] Không nghĩ `CompletableFuture.allOf(...).orTimeout(...)` tự cancel futures con.
- [ ] Deadline coordinator cancel các nhánh pending; caller cancel cũng cancel child futures.
- [ ] `CompletableFuture.cancel(true)` được xem là best-effort với transport.
- [ ] RestClient/OpenFeign blocking chạy trên executor/bounded scheduler có giới hạn.
- [ ] Có HTTP transport timeout để giải phóng worker khi interrupt không dừng I/O.
- [ ] Không tạo timer/executor mới cho từng request; quản lý lifecycle tập trung.

### Side effects và tài nguyên

- [ ] GET fan-out được phân biệt với write fan-out có side effects.
- [ ] Outcome unknown sau POST được lưu/đối soát, không suy là chưa xử lý.
- [ ] Idempotency key ổn định theo logical operation nếu provider hỗ trợ.
- [ ] Không dùng cancel để giả định server rollback.
- [ ] Response body, stream, connection, bulkhead permit, worker và buffer được cleanup trên complete/error/cancel.
- [ ] Partial result thể hiện rõ nhánh thiếu, không bịa dữ liệu mặc định.

### Kiểm thử và quan sát

- [ ] Test nhánh nhanh + nhánh chậm, deadline hết và cancellation signal.
- [ ] Test sibling failure cancel các nhánh còn lại.
- [ ] Test CompletableFuture child cancellation khi timer thắng.
- [ ] Test cancel sau khi server đã nhận/commit side effect.
- [ ] Test caller disconnect và không có orphan work.
- [ ] Metrics tách logical operations, branch outcomes, cancellation reasons và HTTP attempts.
- [ ] Theo dõi pool/worker/queue và outcome unknown.
- [ ] Logs không chứa token, cookie, PII hoặc raw payload nhạy cảm.

**Kết luận:** Khi một yêu cầu tổng hết deadline, ứng dụng phải **ngừng chờ kết quả không còn giá trị và chủ động cancel mọi nhánh con còn pending**. Với Reactor, đặt timeout ở aggregate và giữ các nhánh trong cùng publisher lifecycle; với JDK CompletableFuture, giữ handle từng future và cancel tường minh; với RestClient/OpenFeign blocking, cancellation chỉ best-effort nên cần transport timeout và worker limits. Deadline phải được chia sẻ từ đầu operation, không reset theo nhánh. Cuối cùng, cancellation phía client **không rollback side effect đã tới server** — writes cần idempotency, operation tracking và đối soát.
