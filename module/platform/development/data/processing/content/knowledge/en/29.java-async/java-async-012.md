# Tránh chia sẻ ngữ cảnh yêu cầu qua các tác vụ không được quản lý

## 1. Bối cảnh: bất đồng bộ làm thay đổi ranh giới của một yêu cầu

Trong chương **Java bất đồng bộ** của module **DATA_PROCESSING**, nhiều pipeline thực hiện đọc dữ liệu, chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp trên Java Collections, Stream API hoặc qua các dịch vụ I/O. Khi một công đoạn được đưa sang `CompletableFuture`, `ExecutorService`, một luồng mới hoặc một consumer xử lý sau, mã thực thi có thể chạy **ở luồng khác và vào thời điểm yêu cầu ban đầu đã kết thúc**.

Một yêu cầu HTTP hoặc một thông điệp được xử lý thường có *ngữ cảnh yêu cầu* (*request context*), chẳng hạn:

- **Định danh quan sát:** `requestId`, `correlationId`, `traceId`, thông tin về span dùng để lần theo một pipeline.
- **Phạm vi nghiệp vụ:** `tenantId`, `accountId`, quyền đã kiểm tra, partition hoặc nhóm dữ liệu được phép truy cập.
- **Tùy chọn xử lý:** ngôn ngữ/locale, múi giờ, định dạng dữ liệu đầu vào, phiên bản quy tắc nghiệp vụ.
- **Ràng buộc vận hành:** deadline, giới hạn tải, trạng thái hủy hoặc chính sách retry.

Ngữ cảnh ở đây là các thông tin cần thiết để hiểu một lần xử lý. Nó không đồng nghĩa với toàn bộ đối tượng HTTP request, phiên đăng nhập, transaction, `EntityManager` hay mọi biến lưu trong một `ThreadLocal`.

**Quy tắc trọng tâm:** Chỉ chuyển vào công đoạn bất đồng bộ những giá trị cần thiết, đã được xác thực và có vòng đời phù hợp. Ưu tiên một bản chụp dữ liệu **bất biến, truyền tường minh theo tham số**. Không giả định ngữ cảnh gắn với luồng request sẽ tự xuất hiện trong luồng xử lý tiếp theo.

## 2. Tác vụ “không được quản lý” là gì?

Trong phạm vi bài học, *tác vụ không được quản lý* là công việc được tạo hoặc duy trì mà **cơ chế quản lý vòng đời/ngữ cảnh của ứng dụng không theo dõi và không bảo đảm truyền ngữ cảnh đúng cách**. Những ví dụ thường gặp:

| Cách khởi chạy | Điều dễ bị bỏ sót | Rủi ro đối với pipeline dữ liệu |
| --- | --- | --- |
| `new Thread(...).start()` từ request handler | Không theo chính sách executor, không có liên kết rõ với kết quả request | Mất ngữ cảnh, khó giới hạn luồng và xử lý lỗi |
| `CompletableFuture.runAsync(...)` hoặc `supplyAsync(...)` không truyền executor | Thường chạy trên `ForkJoinPool.commonPool()`; framework không tự quản lý ngữ cảnh ứng dụng | Thiếu `tenantId`, MDC, principal; khó điều tiết I/O |
| Gửi việc tới một `ExecutorService` tự tạo rồi bỏ qua `Future` | Không chờ/ghi nhận thành công, lỗi, timeout hoặc trạng thái hủy | Bước lưu có thể tiếp tục sau khi request thất bại |
| `parallelStream()` bên trong request | Việc xử lý phần tử có thể chạy ở các luồng khác | Lấy sai ngữ cảnh luồng khi lọc/join dữ liệu |
| Callback hoặc tác vụ được hàng đợi thực thi sau khi request kết thúc | Request scope, transaction, tài nguyên nguồn có thể đã đóng | Dùng đối tượng hết vòng đời, lỗi khó tái hiện |

Một executor do framework cung cấp **cũng không mặc nhiên** truyền đầy đủ mọi loại ngữ cảnh. Phải kiểm tra cấu hình và hợp đồng thực tế của môi trường sử dụng. Ngược lại, việc dùng executor riêng vẫn có thể an toàn khi dữ liệu được truyền rõ ràng, tài nguyên và vòng đời được quản lý đầy đủ.

```mermaid
flowchart TD
    A["Nhận request / message"] --> B["Xác thực và xác định quyền, tenant"]
    B --> C["Tạo snapshot ngữ cảnh bất biến"]
    C --> D["Khởi chạy pipeline với executor có giới hạn"]
    D --> E["Đọc dữ liệu đúng tenant"]
    E --> F["Chuẩn hóa, lọc và join"]
    F --> G["Lưu / trả kết quả"]
    G --> H["Theo dõi hoàn tất, lỗi và timeout"]
    D -. "Không giữ request sống lâu" .-> I["Kết thúc phạm vi request"]
```

## 3. Vì sao `ThreadLocal` không phải kênh truyền ngữ cảnh bất đồng bộ?

`ThreadLocal<T>` lưu một giá trị **riêng theo từng luồng**. Nhiều framework dựa vào cơ chế này để liên kết request, thông tin bảo mật, giao dịch hoặc ngữ cảnh log với luồng đang phục vụ yêu cầu. Ví dụ, MDC của các hệ thống logging thường được dùng để hiển thị `requestId`; Spring Security thường giữ `SecurityContext` qua `SecurityContextHolder` với chiến lược theo luồng mặc định.

Đoạn mã dưới đây minh họa lỗi phổ biến:

```java
import java.util.concurrent.CompletableFuture;

class UnsafeExample {
    static final ThreadLocal<String> CURRENT_TENANT = new ThreadLocal<>();

    void handleRequest(String tenantId) {
        CURRENT_TENANT.set(tenantId);
        try {
            CompletableFuture.runAsync(() -> {
                // Luồng này thường không phải luồng đang xử lý request.
                String tenant = CURRENT_TENANT.get();

                // tenant có thể null, hoặc giá trị không mong muốn
                // nếu một luồng dùng lại bị rò rỉ trạng thái từ tác vụ khác.
                System.out.println("Background tenant = " + tenant);
            });
        } finally {
            CURRENT_TENANT.remove();
        }
    }
}
```

**Không có hợp đồng** nào buộc `runAsync` chuyển giá trị `CURRENT_TENANT` từ luồng nhận request sang luồng worker. Việc mã đôi khi “chạy đúng” trong một bài thử nhỏ không chứng minh nó an toàn khi thay executor hoặc khi tải tăng.

Một vấn đề khác xuất hiện khi một công đoạn tự `set` giá trị vào `ThreadLocal` mà quên `remove` hoặc khôi phục giá trị trước đó. Worker trong thread pool được tái sử dụng; công việc đến sau trên **cùng luồng** có thể nhìn thấy thông tin của công việc đến trước. Với hệ thống đa tenant, đây có thể trở thành lỗi phân quyền hoặc rò rỉ dữ liệu.

`InheritableThreadLocal` cũng **không phải cách khắc phục tổng quát**. Giá trị chỉ được kế thừa theo cơ chế tạo luồng con; các luồng trong pool thường tồn tại từ trước và được tái sử dụng. Ngoài ra, không nên giả định ngữ cảnh gắn với thread có thể di chuyển nguyên vẹn qua mọi callback `CompletableFuture`.

## 4. Những gì tuyệt đối không nên mang nguyên đối tượng sang tác vụ khác

Một tác vụ không được giữ tham chiếu tới các đối tượng có vòng đời ngắn hoặc chứa trạng thái thay đổi theo request chỉ để “tiện dùng lại”.

| Đối tượng / dữ liệu | Vì sao dễ sai | Thay thế hợp lý |
| --- | --- | --- |
| `HttpServletRequest`, `HttpServletResponse` | Gắn với vòng đời xử lý HTTP và cơ chế của container | Trích xuất trường cần thiết thành giá trị bất biến trước khi lên lịch |
| Đối tượng request-scoped, session hoặc user session mutable | Có thể hết scope, thay đổi hoặc không thread-safe | Chụp tối thiểu định danh và tùy chọn nghiệp vụ cần thiết |
| `EntityManager`, session persistence, connection hoặc transaction đang mở | Không thể giả định dùng an toàn xuyên luồng/vòng đời | Mỗi tác vụ mở và đóng tài nguyên qua cơ chế quản lý phù hợp |
| `SecurityContextHolder` / principal ngầm qua `ThreadLocal` | Luồng khác có thể không có quyền/ngữ cảnh tương ứng | Truyền định danh được tin cậy; ủy quyền và kiểm tra quyền tại biên truy cập |
| MDC / trace context ngầm | Có thể thiếu, sai hoặc rò rỉ giữa các request | Truyền `requestId` tường minh; dùng thư viện propagation có scope đúng |
| `HashMap` / `ArrayList` mutable dùng chung làm context | Thay đổi đồng thời gây race condition hoặc kết quả không nhất quán | Dùng record, bản sao bất biến, hoặc cơ chế đồng bộ khi thật sự cần |

Đặc biệt, **không gửi token xác thực, cookie, mật khẩu hay toàn bộ header sang queue/log** nếu không có nhu cầu rõ ràng và cơ chế bảo vệ tương ứng. Một `tenantId` do client gửi lên cũng không tự động trở thành căn cứ phân quyền: phải đối chiếu với danh tính đã xác thực trước khi tạo ngữ cảnh nghiệp vụ.

## 5. Cách ưu tiên: chụp ngữ cảnh bất biến và truyền theo tham số

Ví dụ sau chạy độc lập trên **Java 17+**. Pipeline mô phỏng việc đọc sự kiện, chuẩn hóa rồi lưu. `RequestContext` là một record chứa các giá trị nhỏ, bất biến; mỗi công đoạn nhận trực tiếp cùng ngữ cảnh đó qua tham số hoặc biến được capture hợp lệ trong lambda. Không có `ThreadLocal`, không phụ thuộc request scope.

```java
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class RequestContextPipeline {
    record RequestContext(String requestId, String tenantId, Locale locale) {
        RequestContext {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(locale, "locale");
        }
    }

    record RawEvent(String eventId, String tenantId, String payload) {}
    record NormalizedEvent(String eventId, String tenantId, String payload) {}
    record Receipt(
        String eventId,
        String requestId,
        String tenantId,
        String languageTag
    ) {}

    static CompletableFuture<RawEvent> readAsync(
            String eventId,
            RequestContext context,
            Executor ioExecutor) {

        return CompletableFuture.supplyAsync(() -> {
            // Mô phỏng truy vấn. Với DB thật, bắt buộc giới hạn
            // dữ liệu theo tenant đã được xác thực.
            return new RawEvent(eventId, context.tenantId(), "  paid  ");
        }, ioExecutor);
    }

    static NormalizedEvent normalize(
            RawEvent raw, RequestContext context) {

        if (!raw.tenantId().equals(context.tenantId())) {
            throw new SecurityException("Cross-tenant event");
        }

        return new NormalizedEvent(
            raw.eventId(),
            raw.tenantId(),
            raw.payload().strip().toUpperCase(Locale.ROOT)
        );
    }

    static CompletableFuture<Receipt> saveAsync(
            NormalizedEvent event,
            RequestContext context,
            Executor ioExecutor) {

        return CompletableFuture.supplyAsync(() -> {
            if (!event.tenantId().equals(context.tenantId())) {
                throw new SecurityException("Cross-tenant write");
            }

            // Ứng dụng thật sẽ ghi kèm điều kiện tenant ở DB.
            System.out.printf(
                "request=%s tenant=%s value=%s%n",
                context.requestId(),
                context.tenantId(),
                event.payload()
            );

            return new Receipt(
                event.eventId(),
                context.requestId(),
                context.tenantId(),
                context.locale().toLanguageTag()
            );
        }, ioExecutor);
    }

    static CompletableFuture<Receipt> processAsync(
            String eventId,
            RequestContext context,
            Executor ioExecutor) {

        return readAsync(eventId, context, ioExecutor)
            .thenApply(raw -> normalize(raw, context))
            .thenCompose(event -> saveAsync(event, context, ioExecutor));
    }

    public static void main(String[] args) {
        ExecutorService ioExecutor = Executors.newFixedThreadPool(4);

        // Trong web app, thông tin này phải được trích xuất
        // từ request đã xác thực trước khi chuyển sang worker.
        RequestContext context = new RequestContext(
            "req-001",
            "tenant-A",
            Locale.forLanguageTag("vi-VN")
        );

        try {
            Receipt receipt = processAsync(
                "EV-100",
                context,
                ioExecutor
            ).orTimeout(2, TimeUnit.SECONDS).join();

            System.out.println(receipt);
        } finally {
            ioExecutor.shutdown();
        }
    }
}
```

Một lần chạy thành công sẽ có dạng:

```text
request=req-001 tenant=tenant-A value=PAID
Receipt[eventId=EV-100, requestId=req-001, tenantId=tenant-A, languageTag=vi-VN]
```

**Phân tích thiết kế:**

1. `RequestContext` được tạo **trước khi khởi chạy** pipeline, sau khi hệ thống xác thực và xác định phạm vi dữ liệu.
2. Các thuộc tính của record là `String` và `Locale`, không chứa tài nguyên giao dịch hoặc tham chiếu tới request. Các giá trị này phù hợp cho bản chụp bất biến.
3. `readAsync` và `saveAsync` nhận `context` tường minh, vì vậy không phụ thuộc callback sẽ chạy trên luồng nào. Đây là các **mô phỏng I/O**; trong ứng dụng thật phải dùng truy vấn hoặc client tương ứng và tự kiểm soát timeout, connection.
4. `thenApply` thực hiện phép biến đổi thuần trên kết quả đọc; `thenCompose` nối công đoạn ghi bất đồng bộ phụ thuộc kết quả chuẩn hóa.
5. Bước kiểm tra `tenantId` giúp phát hiện bất nhất, nhưng **không thay thế** phân quyền và ràng buộc tenant tại truy vấn đọc/ghi thật.
6. `ExecutorService` do chương trình ví dụ tạo được đóng bằng `shutdown()`. Trong dịch vụ thực, executor thường có vòng đời theo ứng dụng và được quản lý tập trung; không tạo pool mới cho từng request.
7. `join()` nằm ở ranh giới `main` của ví dụ. Với HTTP server có API bất đồng bộ, trả về `CompletionStage` cho lớp điều phối để theo dõi hoàn tất thường phù hợp hơn chặn luồng request.

Đây là mô hình dễ kiểm thử nhất: cùng một sự kiện và ngữ cảnh đầu vào tạo ra kết quả có thể dự đoán, không phụ thuộc thứ tự tái sử dụng luồng.

## 6. Nếu thư viện yêu cầu `ThreadLocal`: truyền và khôi phục đúng scope

Một số thư viện logging, tracing hoặc bảo mật sử dụng context theo luồng. Khi thực sự cần tương tác với chúng, phải **capture đúng thời điểm, cài ngữ cảnh trong thời gian tác vụ chạy và khôi phục trong `finally`**.

Ví dụ nhỏ sau minh họa kỹ thuật bọc `Executor` cho một `ThreadLocal` riêng:

```java
import java.util.concurrent.Executor;

final class ContextAwareExecutor implements Executor {
    private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

    private final Executor delegate;

    ContextAwareExecutor(Executor delegate) {
        this.delegate = delegate;
    }

    static void setRequestId(String requestId) {
        REQUEST_ID.set(requestId);
    }

    static void clearRequestId() {
        REQUEST_ID.remove();
    }

    static String currentRequestId() {
        return REQUEST_ID.get();
    }

    @Override
    public void execute(Runnable task) {
        // Capture trên luồng GỬI tác vụ, không capture trong worker.
        String captured = REQUEST_ID.get();

        delegate.execute(() -> {
            // Khôi phục cả giá trị trước đó nếu delegate dùng lại luồng.
            String previous = REQUEST_ID.get();
            try {
                if (captured == null) {
                    REQUEST_ID.remove();
                } else {
                    REQUEST_ID.set(captured);
                }
                task.run();
            } finally {
                if (previous == null) {
                    REQUEST_ID.remove();
                } else {
                    REQUEST_ID.set(previous);
                }
            }
        });
    }
}
```

Cần hiểu đúng **giới hạn** của ví dụ: wrapper chỉ chụp một giá trị `REQUEST_ID` từ luồng **thực sự gọi `execute`**. Nếu một `thenApplyAsync` được lên lịch bởi luồng hoàn tất future vốn không còn context, wrapper sẽ chụp `null`. Các thư viện tracing và security có thể cần scope, token hoặc quy tắc propagation riêng. Vì vậy, không nên coi một decorator đơn giản là giải pháp bao phủ toàn bộ chuỗi `CompletableFuture`.

Khi dùng framework, ưu tiên cơ chế được hỗ trợ và cấu hình thống nhất: executor hoặc task decorator phù hợp, cơ chế propagation của tracing, hoặc wrapper do thư viện bảo mật cung cấp. Kiểm tra cụ thể việc propagation ở từng ranh giới (request → executor → continuation → callback → message consumer), và xác định phạm vi nào nên được truyền.

**Đối với giao dịch dữ liệu:** không “truyền” transaction đang mở hay `EntityManager` bằng cách sao chép `ThreadLocal`. Mỗi tác vụ cần biên giao dịch của chính nó khi thao tác DB; các bước đọc, biến đổi và ghi phải được thiết kế rõ về tính nhất quán, idempotency và xử lý một phần thành công.

## 7. Kiểm soát vòng đời, lỗi và điều tiết tải

Truyền ngữ cảnh đúng là cần thiết nhưng chưa đủ. Một tác vụ nền còn phải thuộc một **vòng đời có thể quan sát và kết thúc được**.

### 7.1. Giữ liên kết với kết quả

Tránh trường hợp:

```java
void acceptEvent(String eventId, RequestContext context) {
    CompletableFuture.runAsync(
        () -> persistEvent(eventId, context)
    ); // Bỏ future: caller không biết thành công hay thất bại.
}
```

Đây là đoạn minh họa chống mẫu; `persistEvent` là hàm nghiệp vụ giả định. Tình huống này đặc biệt nguy hiểm nếu người gọi trả “đã lưu” ngay trong khi lệnh ghi vẫn đang chạy.

Thay vào đó, trả về `CompletionStage` hoặc bàn giao công việc vào queue bền vững có biên nhận rõ ràng:

```java
CompletableFuture<Receipt> acceptEvent(
        String eventId,
        RequestContext context,
        Executor ioExecutor) {

    return processAsync(eventId, context, ioExecutor);
}
```

Ví dụ `acceptEvent` dùng `RequestContext`, `Receipt` và `processAsync` của phần trước. Tầng gọi sẽ quyết định cách trả HTTP response, acknowledgement của message hoặc retry dựa trên trạng thái cuối.

### 7.2. Timeout và cancellation không đồng nghĩa đã dừng I/O

```java
CompletableFuture<Receipt> operation =
    processAsync("EV-100", context, ioExecutor);

CompletableFuture<Receipt> bounded =
    operation.orTimeout(2, TimeUnit.SECONDS);
```

`orTimeout` (Java 9+) làm **chính future nhận lời gọi** hoàn thành lỗi nếu hết hạn, nhưng không có bảo đảm ngắt tác vụ đọc/ghi bên dưới. Tương tự, hủy một `CompletableFuture` không tự động hủy mọi thao tác I/O đã khởi chạy. Cần kết hợp timeout ở HTTP client/JDBC, khả năng hủy do API nguồn hỗ trợ, giới hạn retry và khóa idempotency để tránh ghi trùng sau timeout.

Trong pipeline batch, stream hoặc phân tán, không nhất thiết tồn tại request HTTP. Ngữ cảnh cần gắn với **đơn vị công việc** tương ứng, ví dụ `jobId`, `eventId`, `tenantId`, partition và checkpoint. Khi có retry hoặc chuyển sang consumer khác, truyền các định danh cần thiết qua metadata/schema của thông điệp; không trông chờ `ThreadLocal` “đi theo” queue.

### 7.3. Không để tải bùng nổ

Sự xuất hiện của `CompletableFuture` không cho phép tạo vô hạn tác vụ. Nếu 50.000 bản ghi đều tạo `supplyAsync` truy vấn DB cùng lúc, hệ thống có thể cạn connection, tăng hàng đợi và làm quá hạn request.

Đặt giới hạn số tác vụ đang thực hiện, tài nguyên I/O, kích thước batch và hàng đợi. Xác định chính sách backpressure hoặc từ chối nhận thêm dữ liệu khi bão hòa. Nếu dùng context theo tenant để giới hạn quota, hãy giữ context theo **mỗi bản ghi/công việc**, không dùng một biến mutable toàn cục bị cập nhật khi chuyển tenant.

## 8. Quan sát và xác minh tính đúng đắn khi có nhiều request đồng thời

Một lỗi propagation thường chỉ lộ ra khi pool tái sử dụng luồng hoặc nhiều tenant chạy xen kẽ. Vì vậy cần kiểm tra **tính cô lập ngữ cảnh**, không chỉ giá trị trả về của một future.

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| Hai request tenant A và tenant B chạy xen kẽ trên cùng pool | Không có bản ghi hoặc log nào dùng nhầm tenant; `requestId` đúng từng công việc |
| Callback chạy trên luồng khác luồng tiếp nhận | Pipeline vẫn đủ dữ liệu vì các stage nhận context tường minh |
| Một stage ném ngoại lệ | Future cuối lỗi; không báo lưu thành công; ghi nhận cùng `requestId` |
| Tác vụ dùng `ThreadLocal` có propagation | Sau khi xong, giá trị cũ được khôi phục hoặc xóa ở `finally` |
| Request trả kết quả trước khi tác vụ ghi hoàn tất | Hợp đồng phản hồi phải thể hiện “đã nhận xử lý” nếu công việc thực sự còn chờ |
| Timeout trong khi ghi đang chạy | Không giả định tác vụ đã dừng; có cơ chế theo dõi và chống ghi lặp |
| Batch có nhiều partition/tenant | Context đúng với từng record hoặc batch hợp lệ, không bị nhánh khác ghi đè |

Trong log, ưu tiên các trường `requestId`, `jobId`, `eventId`, `tenantId` ở mức phù hợp với chính sách dữ liệu. Không đưa dữ liệu nhạy cảm hoặc credential vào context chỉ để phục vụ logging. Nếu dùng OpenTelemetry, cần kiểm tra span con có được tạo với context cha phù hợp hay không; việc có `requestId` trong log **không tự đồng nghĩa** trace đã được propagate.

## 9. Checklist áp dụng cho DATA_PROCESSING

Khi thêm bất đồng bộ vào pipeline chuẩn hóa, lọc, gom nhóm, join hoặc ghi dữ liệu, hãy xác nhận:

1. Mọi trường ngữ cảnh cần thiết đã được **trích xuất, xác thực và đóng gói bất biến** trước khi rời ranh giới request.
2. Mỗi stage dùng tham số rõ ràng hoặc propagation có scope được kiểm chứng; không đọc `ThreadLocal` của request một cách ngầm định.
3. Không giữ tham chiếu tới HTTP request, transaction, connection, đối tượng request-scoped hay collection mutable dùng chung ngoài vòng đời an toàn.
4. Executor được quản lý theo vòng đời ứng dụng, có giới hạn concurrency và chính sách lỗi; mọi future hoặc queue item đều có đường theo dõi kết quả.
5. Phân quyền và cách ly tenant được kiểm tra **ở thao tác dữ liệu**, bên cạnh việc truyền `tenantId`.
6. Timeout, retry, cancellation, idempotency, checkpoint và backpressure phù hợp với batch, streaming và xử lý phân tán.
7. Kiểm thử nhiều yêu cầu xen kẽ trên pool nhỏ để phát hiện thiếu context hoặc rò rỉ trạng thái giữa hai lần dùng luồng.

**Điểm cần nhớ:** Ranh giới của một yêu cầu và ranh giới của một luồng không trùng nhau khi xử lý bất đồng bộ. Thiết kế an toàn bắt đầu bằng **ngữ cảnh tối thiểu, bất biến, truyền tường minh**, sau đó mới bổ sung propagation theo cơ chế của framework khi thư viện thực sự cần. Nhờ đó, kết quả xử lý, quyền truy cập, log và điều tiết tải vẫn đúng dù các công đoạn chạy ở nhiều luồng hoặc tiếp tục sau khi request ban đầu đã kết thúc.

