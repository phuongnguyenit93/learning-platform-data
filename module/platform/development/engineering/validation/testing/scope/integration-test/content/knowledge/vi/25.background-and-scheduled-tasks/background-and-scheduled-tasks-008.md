# Lan truyền thông tin người dùng, tenant và trace sang luồng nền

## 1. Bài toán: request kết thúc nhưng công việc vẫn đang chạy

Trong nền tảng học tập, API `POST /courses/{courseId}/exports` nhận yêu cầu xuất báo cáo. Controller đã xác thực người dùng, xác định tenant, ghi yêu cầu vào database rồi chuyển việc tạo tệp sang luồng nền. Worker sẽ đọc dữ liệu, tạo CSV, đưa file lên object storage và phát sự kiện `ExportCompleted`.

Nếu worker chỉ nhận `courseId` và dựa vào các biến theo luồng đang có trong request, kết quả có thể sai:

- `SecurityContextHolder` ở luồng nền không có `Authentication`; code nhận nhầm người dùng ẩn danh.
- `TenantContext` lưu bằng `ThreadLocal` không đi theo task, dẫn đến truy vấn nhầm schema/tenant.
- Thread pool tái sử dụng thread đã xử lý tenant A; worker sau vô tình nhìn thấy tenant A nếu context không được dọn.
- `MDC` mất `correlationId`, khiến log API và log worker không nối được với nhau.
- Span tracing mới không có parent hợp lệ; hai phần của cùng tác vụ xuất hiện thành các trace rời nhau.
- Tác vụ theo lịch không có HTTP request để thừa hưởng danh tính người dùng; việc giả định luôn có user tạo ra lỗi hoặc lỗ hổng phân quyền.
- Task gửi qua Kafka/RabbitMQ chạy ở process khác; `ThreadLocal` của producer không bao giờ tự truyền sang consumer.
- Test chỉ gọi thẳng method xử lý thay vì đi qua executor hoặc broker nên báo xanh, dù cơ chế truyền context thật đã hỏng.

Chủ đề thuộc chương **Tác vụ nền và theo lịch**, module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Module dạy thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài, sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để bộ test ổn định trong CI.

**Mục tiêu bài học:** biết *context nào cần truyền*, *truyền bằng cơ chế nào ở từng ranh giới*, *dọn context lúc nào* và *kiểm chứng bằng integration test* để không lộ hoặc trộn dữ liệu giữa người dùng, tenant và các lần chạy.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt danh tính user, tenant, correlation ID, baggage và tracing span.
2. Mô tả các ranh giới từ HTTP thread đến `@Async`, thread pool, scheduler và message broker.
3. Cấu hình executor có truyền và khôi phục đúng SecurityContext, tenant context và MDC.
4. Biết khi nào phải mang metadata bất biến trong job/event thay vì sao chép `ThreadLocal`.
5. Cấu hình propagation của OpenTelemetry/Micrometer mà không nhầm MDC với trace.
6. Thiết kế integration test xác minh truyền context, sự vắng mặt context, tái sử dụng thread, retry và concurrency.
7. Kiểm tra cô lập tenant cả ở layer ứng dụng, truy vấn database và log/trace.

## 2. Bốn khái niệm thường bị trộn lẫn

| Ngữ cảnh | Nguồn dữ liệu | Dùng để làm gì | Điều cần lưu ý |
| --- | --- | --- | --- |
| **User / principal** | Authentication đã được server xác minh | Phân quyền và audit | Không mặc định chuyển token hoặc toàn bộ SecurityContext sang queue |
| **Tenant** | Membership, claim/route đã validate với policy | Định tuyến dữ liệu và scope xử lý | Phải kiểm tra quyền user với tenant trước khi tạo job; worker cần kiểm tra scope thích hợp |
| **Correlation / request ID** | Server tạo hoặc chấp nhận ID hợp lệ theo policy | Nối log và giao dịch nghiệp vụ | Không phải bằng chứng phân quyền hay tracing span |
| **Trace context** | Tracer tạo span và W3C trace context | Liên kết quan hệ nhân quả giữa spans | Cần propagator/instrumentation, không chỉ copy `traceId` sang MDC |

Thêm hai loại dữ liệu liên quan:

- **Baggage:** metadata tùy chọn truyền kèm distributed trace. Baggage có thể được đẩy qua HTTP/message headers; tránh đưa user PII, access token hoặc dữ liệu tenant nhạy cảm vào đó.
- **Job identity:** `jobId`/`eventId`/`operationId` bất biến, dùng cho idempotency, retry và tra cứu trạng thái. Một job có thể được thực thi trong nhiều trace khác nhau qua các lượt retry.

Không phải mọi trường đều có cùng vòng đời. Principal có thể hết hiệu lực hoặc thay quyền sau khi job được tạo; tenant là phạm vi dữ liệu cần được duy trì; trace có thể có span mới cho từng lần xử lý; correlation/job ID giúp nối sự kiện ở mức nghiệp vụ.

## 3. Các ranh giới làm mất hoặc làm biến đổi context

```mermaid
flowchart LR
    H["HTTP request: principal, tenant, span"] --> V["Validate authorization + job metadata"]
    V --> A["@Async / executor"]
    V --> DB[("DB job/outbox")]
    DB --> MQ["Kafka / RabbitMQ"]
    MQ --> C["Consumer process"]
    S["@Scheduled: không có HTTP caller"] --> J["Service principal + tenant selection"]
    A --> R["Business service / DB / storage"]
    C --> R
    J --> R
```

| Ranh giới | Có thể tự truyền gì? | Cần làm rõ |
| --- | --- | --- |
| Controller → service, **cùng thread** | ThreadLocal thường vẫn thấy được | Chỉ trong cùng execution; không được xem là durable state |
| Request thread → executor | Mặc định không bảo đảm SecurityContext, tenant ThreadLocal, MDC hoặc tracing | Cần decorator/wrapper hoặc truyền tham số rõ ràng |
| Executor thread → task kế tiếp | Thread được tái sử dụng | Phải khôi phục/xóa state trong `finally` |
| `CompletableFuture`, `parallelStream`, raw thread | Phụ thuộc executor và instrumentation thực sự dùng | Không mặc định đi qua executor Spring đã cấu hình |
| `@Scheduled` → business logic | Không có request principal | Tạo job context riêng; quyền dịch vụ phải giới hạn |
| Process → broker → process | Chỉ payload và headers được serialize/propagate | Không có ThreadLocal cross-process |
| Request transaction → async DB transaction | Không truyền transaction/EntityManager của request | Worker tạo transaction riêng, chờ commit trước assert |
| Retry / redelivery | Có thể giữ job metadata; span thường mới | Tránh nhân bản side effect và rò context giữa lần giao |

**Lỗi điển hình:** chuyển `SecurityContextHolder` sang chế độ `MODE_INHERITABLETHREADLOCAL` rồi coi là giải pháp cho thread pool. Chế độ này chỉ liên quan tới luồng con mới tạo; pool giữ thread lâu và tái sử dụng nên có thể giữ context cũ. Không dùng nó như cơ chế cô lập cho worker pool.

### Câu hỏi thiết kế trước khi viết code

Với một job mới, cần định nghĩa rõ:

- **Ai yêu cầu?** actor ID phục vụ audit, lấy sau khi xác thực.
- **Chạy trong phạm vi nào?** tenant ID đã được xác minh tại thời điểm tiếp nhận.
- **Ai có quyền thực thi?** user đang đăng nhập, quyền uỷ quyền giới hạn hay service principal?
- **Khi nào chạy?** lập tức, sau commit, theo lịch hay sau retry?
- **Lấy trace từ đâu?** request span hiện tại, message headers, hay root span cho scheduled run?
- **Khi hết hạn hoặc đổi quyền?** dùng snapshot quyền tại thời điểm tạo job hay xác thực lại lúc chạy?
- **Làm sao chứng minh?** dữ liệu đầu ra/SQL/log/span nhận đúng context, không chỉ kiểm tra tên thread.

## 4. Truyền metadata bất biến thay vì lệ thuộc vào luồng gọi

Một job có thể chạy sau vài giây, vài phút hoặc vài giờ. Khi request kết thúc, `SecurityContext`, request-scoped bean và các header không còn là nguồn trạng thái phù hợp.

Tạo một command chứa thông tin tối thiểu đã xác thực:

```java
import java.util.UUID;

public record ExportJobCommand(
        UUID jobId,
        String tenantId,
        String requestedByUserId,
        UUID courseId,
        String correlationId
) {}
```

Ở HTTP boundary, service phải kiểm tra membership/quyền user với `tenantId` và `courseId` *trước khi tạo job*. Bản ghi job chứa identity phục vụ audit và scope để worker tải dữ liệu; nó **không phải** vé thông hành bỏ qua authorization.

Ví dụ chuyển từ HTTP sang job:

```text
Request JWT + tenant header
  -> authentication và xác thực tenant membership
  -> authorization: user có thể export course trong tenant này?
  -> lưu ExportJobCommand/job row (có audit actor)
  -> commit
  -> scheduler/outbox/worker tải job đã lưu
  -> thực thi trong tenant đã validate theo policy của worker
```

Với tác vụ chạy trì hoãn hoặc qua broker, job/event nên chứa metadata bất biến trong payload đã version hóa hoặc header được kiểm soát. Không serialize nguyên `SecurityContext`, access token, servlet request, `EntityManager`, transaction handle, hay bean request scope.

**Quy tắc phân quyền:** `requestedByUserId` có thể dùng để ghi audit, nhưng không đủ để chứng minh quyền ở thời điểm xử lý. Tùy bài toán, worker cần xác thực lại membership, áp dụng policy ở thời điểm request được chấp nhận, hoặc sử dụng một capability có scope và thời hạn rõ. Phải chọn chính sách và viết test tương ứng.

## 5. ThreadLocal dùng được khi nào?

Một số ứng dụng dùng `ThreadLocal<String>` để giữ tenant hiện hành trong lúc thực thi một đoạn code đồng bộ. Đây là tiện ích của thread, không phải nơi lưu trữ job metadata.

Ví dụ tối thiểu:

```java
public final class TenantContext {

    private static final ThreadLocal<String> CURRENT = new ThreadLocal<>();

    private TenantContext() {}

    public static String currentOrNull() {
        return CURRENT.get();
    }

    public static void set(String tenantId) {
        if (tenantId == null || !tenantId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid tenant ID");
        }
        CURRENT.set(tenantId);
    }

    public static void clear() {
        CURRENT.remove();
    }
}
```

Đoạn này minh họa context kỹ thuật. Regex chỉ kiểm tra định dạng, **không xác minh tenant có tồn tại hoặc user có quyền trên tenant**. Các kiểm tra đó phải làm ở ứng dụng, trước khi sử dụng tenant để chọn dữ liệu.

Nếu làm việc trong môi trường hỗ trợ scoped context hoặc Reactor context, có thể chọn những mô hình khác. Nhưng tất cả vẫn phải giải quyết **ranh giới khi chuyển executor hoặc process** và phải có test xác minh dữ liệu không bị trộn.

### Đúng cách: thiết lập và khôi phục trong try/finally

```java
String previous = TenantContext.currentOrNull();
try {
    TenantContext.set(command.tenantId());
    exportService.generateForTenant(command);
} finally {
    if (previous == null) {
        TenantContext.clear();
    } else {
        TenantContext.set(previous);
    }
}
```

Không chỉ `clear()` ở nhánh thành công; nếu service ném exception, luồng worker vẫn phải trở về context ban đầu. Khôi phục giá trị trước đó hữu ích khi có các scope lồng nhau.

## 6. Spring @Async: cấu hình executor truyền user và tenant

`@Async` đưa method qua Spring proxy và executor. Khi call đi qua proxy, method chạy trên thread khác; `SecurityContextHolder` dùng ThreadLocal theo mặc định nên không tự có Authentication của caller.

Một cấu hình mẫu cho Spring Boot + Spring Security + SLF4J MDC:

- Spring Security cung cấp `DelegatingSecurityContextAsyncTaskExecutor` để chuyển và khôi phục SecurityContext tại thời điểm submit.
- `TaskDecorator` chuyển tenant và bản sao MDC, sau đó khôi phục trạng thái cũ trong `finally`.
- Đường dẫn @Async chỉ sử dụng executor **được đặt tên rõ**, tránh vô tình chạy vào default pool khác.

### 6.1. TaskDecorator cho tenant và MDC

```java
import java.util.Map;

import org.slf4j.MDC;
import org.springframework.core.task.TaskDecorator;

public final class TenantAndMdcTaskDecorator implements TaskDecorator {

    @Override
    public Runnable decorate(Runnable task) {
        // Chạy ở phía submitter; lấy snapshot trước khi vào pool.
        String submittedTenant = TenantContext.currentOrNull();
        Map<String, String> submittedMdc = MDC.getCopyOfContextMap();

        return () -> {
            // Đây là thread pool; lưu cả trạng thái có sẵn để restore.
            String previousTenant = TenantContext.currentOrNull();
            Map<String, String> previousMdc = MDC.getCopyOfContextMap();

            try {
                if (submittedTenant == null) {
                    TenantContext.clear();
                } else {
                    TenantContext.set(submittedTenant);
                }

                if (submittedMdc == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(submittedMdc);
                }

                task.run();
            } finally {
                if (previousTenant == null) {
                    TenantContext.clear();
                } else {
                    TenantContext.set(previousTenant);
                }

                if (previousMdc == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previousMdc);
                }
            }
        };
    }
}
```

Cách này chụp **snapshot ở thời điểm submit**. Nếu job chờ lâu và trạng thái tenant/user đã đổi, snapshot không tự cập nhật. Dùng snapshot cho đoạn việc ngắn cùng quy trình; dùng `ExportJobCommand` và revalidation cho job trì hoãn/được lưu durable.

Lưu ý: MDC chỉ là diagnostic context cho log, **không thay thế OpenTelemetry Span Context**. Nếu tracer cũng đưa `traceId` vào MDC, tự copy MDC có thể giữ chuỗi log nhưng vẫn không tạo quan hệ parent–child giữa spans.

### 6.2. Cấu hình executor có vòng đời do Spring quản lý

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.AsyncTaskExecutor;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.security.task.DelegatingSecurityContextAsyncTaskExecutor;

@Configuration
@EnableAsync
class BackgroundExecutorConfiguration {

    @Bean("rawBackgroundExecutor")
    ThreadPoolTaskExecutor rawBackgroundExecutor() {
        ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
        pool.setCorePoolSize(1);   // Cho phép test dễ phát hiện reuse.
        pool.setMaxPoolSize(1);
        pool.setQueueCapacity(64);
        pool.setThreadNamePrefix("bg-context-");
        pool.setTaskDecorator(new TenantAndMdcTaskDecorator());
        // Spring quản lý initialize và destroy của bean này.
        return pool;
    }

    @Bean("contextAwareExecutor")
    AsyncTaskExecutor contextAwareExecutor(
            @Qualifier("rawBackgroundExecutor") ThreadPoolTaskExecutor pool) {
        return new DelegatingSecurityContextAsyncTaskExecutor(pool);
    }
}
```

Trong production, kích thước pool/queue và rejection policy cần dựa trên workload, latency, shutdown policy. `corePoolSize=1` ở đây giúp test hai tác vụ dùng lại cùng thread để phát hiện context leak.

**Chú ý về mutable Authentication:** wrapper SecurityContext truyền context thích hợp cho task ngắn, nhưng không biến principal thành một snapshot quyền bất biến. Không sửa mutable `SecurityContext` sau khi submit rồi kỳ vọng worker luôn thấy giá trị ở thời điểm submit; không dùng SecurityContext request làm credential dài hạn cho job đã lưu.

### 6.3. Method @Async phải được gọi qua Spring proxy

```java
import java.util.concurrent.CompletableFuture;

import org.slf4j.MDC;
import org.springframework.scheduling.annotation.Async;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;

public record ObservedContext(
        String tenantId, String userName,
        String correlationId, String threadName) {}

@Component
public class BackgroundContextProbe {

    @Async("contextAwareExecutor")
    public CompletableFuture<ObservedContext> observe() {
        Authentication auth =
                SecurityContextHolder.getContext().getAuthentication();

        ObservedContext result = new ObservedContext(
                TenantContext.currentOrNull(),
                auth == null ? null : auth.getName(),
                MDC.get("correlationId"),
                Thread.currentThread().getName());

        return CompletableFuture.completedFuture(result);
    }
}
```

`@Async` thường dựa trên proxy, vì vậy `this.observe()` gọi trong cùng bean sẽ không kích hoạt proxy. Test nên inject `BackgroundContextProbe` từ Spring ApplicationContext rồi gọi qua bean đó. Nếu test gọi thẳng method, kết quả có thể đúng context vì vẫn ở request thread và **không chứng minh propagation**.

**Giới hạn phiên bản:** các package và hành vi phụ thuộc Spring Framework/Security/Boot đang dùng. Cấu hình trên minh họa cơ chế bằng các API Spring phổ biến; dự án thực tế phải dùng dependency tương thích và kiểm tra executor đã chọn.

## 7. Tracing: truyền context của span, không tự ghép traceId

Tracing có các đối tượng khác nhau:

- **Trace ID:** nhận diện toàn trace.
- **Span ID:** nhận diện một operation.
- **Parent span:** quan hệ nhân quả giữa operations.
- **W3C traceparent/tracestate:** định dạng propagation khi đi qua HTTP hoặc messaging.
- **MDC traceId/spanId:** dữ liệu hiển thị trong log khi có logging integration; không phải span context đầy đủ.

Một luồng hợp lệ:

```mermaid
sequenceDiagram
    participant API as HTTP request
    participant E as Instrumented executor
    participant B as Background worker
    participant T as Tracer/exporter

    API->>T: Tạo span HTTP
    API->>E: Submit task với trace context
    E->>B: Khôi phục context phù hợp
    B->>T: Tạo child span của request span
    B-->>E: Hoàn thành / lỗi
    E-->>API: Future / status
```

Nếu chỉ dùng `MDC.put("traceId", ...)`, log có thể trông liên quan nhau nhưng trace exporter vẫn nhìn thấy root spans độc lập. Muốn khẳng định propagation đúng, test phải kiểm tra **parent/child span relationship** hoặc tracing context đang active dưới executor instrumentation.

### Với Micrometer Context Propagation / Spring Boot

Trong các phiên bản Spring hỗ trợ `ContextPropagatingTaskDecorator`, có thể sử dụng nó để truyền context thông qua Micrometer Context Propagation:

```java
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
executor.setThreadNamePrefix("traced-bg-");
executor.setCorePoolSize(2);
executor.setMaxPoolSize(4);
executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
```

Đây là **lựa chọn cấu hình khác** với decorator tự viết ở mục 6; `setTaskDecorator` chỉ giữ decorator được gán sau cùng. Nếu cần cả tenant riêng, SecurityContext và tracing, phải tổ hợp decorator/wrapper hoặc đăng ký đúng `ThreadLocalAccessor` vào context registry theo phiên bản Micrometer/Spring hiện hành. Không giả định custom `TenantContext` được truyền chỉ vì đã thêm tracing dependency.

Khi dùng OpenTelemetry trực tiếp, phải capture `Context.current()` tại thời điểm submit và dùng `makeCurrent()`/`Scope.close()` trong worker (hoặc executor instrumentation tương đương). Scope cần được đóng ngay cả khi task ném exception. Dùng SDK/exporter test để kiểm chứng cây span, thay vì cố tạo cùng một trace ID bằng tay.

### Những điều test cần quan sát

1. Request span và background span có quan hệ đúng theo thiết kế; đoạn bất đồng bộ có thể dùng span link khi nghiệp vụ tách lifecycle.
2. Error span ghi nhận exception và trạng thái đúng.
3. Trace context không rò sang task khác dùng cùng thread.
4. Span thực thi sau request có thể vẫn giữ quan hệ nhân quả dù HTTP span đã kết thúc; không giữ request object sống chỉ để duy trì trace.
5. Trace context truyền qua broker bằng propagator chuẩn; header nhận từ bên ngoài không có giá trị xác thực user/tenant.

## 8. Integration test: đi qua executor thật và bắt lỗi rò context

Đây là kiểm thử tích hợp quan trọng nhất: khởi động Spring context, inject bean có `@Async`, submit hai tác vụ liên tiếp trên **cùng thread pool một worker**, và xác minh task thứ hai không mang tenant/user/MDC của task thứ nhất.

### 8.1. Ví dụ JUnit + Spring Boot

Ví dụ sử dụng `TenantContext`, `BackgroundContextProbe` và `BackgroundExecutorConfiguration` đã định nghĩa ở trên. Ứng dụng test phải load các bean này.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

@SpringBootTest
class BackgroundContextIT {

    @Autowired
    BackgroundContextProbe probe;

    @AfterEach
    void clearCallerContext() {
        TenantContext.clear();
        SecurityContextHolder.clearContext();
        MDC.clear();
    }

    @Test
    void propagatesAndRestoresContextAcrossReusedWorker() throws Exception {
        SecurityContext alice = SecurityContextHolder.createEmptyContext();
        alice.setAuthentication(new UsernamePasswordAuthenticationToken(
                "alice", "not-a-real-password",
                List.of(new SimpleGrantedAuthority("ROLE_USER"))));

        SecurityContextHolder.setContext(alice);
        TenantContext.set("tenantA");
        MDC.put("correlationId", "it-a");

        ObservedContext first = probe.observe().get(5, TimeUnit.SECONDS);

        assertEquals("tenantA", first.tenantId());
        assertEquals("alice", first.userName());
        assertEquals("it-a", first.correlationId());
        assertTrue(first.threadName().startsWith("bg-context-"));

        // Task tiếp theo được submit không có bất kỳ caller context nào.
        SecurityContextHolder.clearContext();
        TenantContext.clear();
        MDC.clear();

        ObservedContext second = probe.observe().get(5, TimeUnit.SECONDS);

        assertEquals(first.threadName(), second.threadName(),
                "Pool chỉ có một worker; task phải tái sử dụng thread");
        assertNull(second.tenantId(), "Tenant cũ không được rò");
        assertNull(second.userName(), "Principal cũ không được rò");
        assertNull(second.correlationId(), "MDC cũ không được rò");
    }
}
```

Test này vừa xác minh truyền context sang luồng khác, vừa có **oracle âm tính** cho leak. Nếu quên cleanup/restore của decorator, task thứ hai có thể thất bại. Nếu `@Async` vô tình không hoạt động, assertion về tên thread sẽ phát hiện.

Không dùng `Thread.sleep` chờ task; `CompletableFuture.get(timeout)` có điều kiện hoàn tất xác định. Với thao tác database/message broker, dùng Awaitility hoặc poll trạng thái nghiệp vụ có deadline.

### 8.2. Kiểm thử nhiều tenant đồng thời

Ngoài test tuần tự, cần test hai request/submission đồng thời:

| Given | When | Then |
| --- | --- | --- |
| Task A có user A, tenant A, ID A | Submit cùng lúc với B | Chỉ truy cập dữ liệu tenant A |
| Task B có user B, tenant B, ID B | Submit cùng lúc với A | Chỉ truy cập dữ liệu tenant B |
| A ném exception | B được chạy sau trên cùng thread | Không dính SecurityContext/MDC của A |
| Task không có tenant | Worker xử lý | Fail-closed theo business policy, không tự lấy tenant trước đó |
| Pool hết queue | Submit bị reject | Không ghi DB side effect và không mất job durable theo chính sách |
| Caller clear context ngay sau submit | Worker bắt đầu chậm | Task ngắn thấy snapshot dự kiến; job durable vẫn dùng command đã lưu |

Khi test thật, assert bằng **DB rows có tenant ID**, output files và quyền truy cập, không chỉ bằng giá trị `TenantContext.currentOrNull()`. ThreadLocal đúng chưa chắc bộ lọc repository hoặc row-level security đúng.

Để tăng khả năng bắt race, có thể dùng `CountDownLatch`/`CyclicBarrier` đồng bộ hai worker tại điểm bắt đầu, nhưng phải có timeout và giải phóng latch trong `finally`. Không tạo test phụ thuộc vào thứ tự không định trước.

## 9. Phân biệt @Async với CompletableFuture và thread thô

Spring chỉ quản lý propagation trên những task đi qua executor đã cấu hình. Các trường hợp dễ bỏ sót:

- `CompletableFuture.supplyAsync(...)` không truyền executor sẽ dùng common pool; decorator Spring không được gọi.
- `new Thread(...)` không đi qua executor Spring.
- `parallelStream()` chạy trên worker khác theo cơ chế của ForkJoinPool.
- `@Async` gọi nội bộ trong cùng bean có thể bỏ qua proxy.
- Reactor/WebFlux cần `Reactor Context` và cấu hình propagation tương ứng, không thể chỉ dựa vào ThreadLocal.
- Callback được gọi ở thread của I/O framework có thể có ranh giới propagation riêng.

Ví dụ chọn executor rõ ràng:

```java
import java.util.concurrent.CompletableFuture;

public CompletableFuture<String> computeAsync(
        ExportJobCommand command,
        org.springframework.core.task.AsyncTaskExecutor executor) {

    return CompletableFuture.supplyAsync(
            () -> "export:" + command.jobId(),
            executor);
}
```

Khi gọi `CompletableFuture` với Spring executor, hãy kiểm tra overload và cách wrap task thực tế trong phiên bản đang dùng; nếu code tự tạo stage mới bằng `thenApplyAsync` không truyền executor, stage đó có thể lại đi qua common pool.

**Nguyên tắc:** ở mỗi điểm handoff, xác định cụ thể *ai submit*, *executor nào thực thi*, *context nào được chụp*, *context nào được khôi phục*, và *cleanup chạy ngay cả khi có exception không*.

## 10. Scheduled task: không có user request để kế thừa

Một `@Scheduled(cron = ...)` được scheduler gọi theo thời gian; nó không có HTTP principal. Phần mềm không nên tự tạo principal của người dùng cuối hoặc lấy user còn tồn trong thread.

Ví dụ job đối soát tiến độ học tập hằng giờ:

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class EnrollmentReconciliationSchedule {

    private final TenantCatalog tenantCatalog;
    private final ReconciliationWorker worker;

    public EnrollmentReconciliationSchedule(
            TenantCatalog tenantCatalog,
            ReconciliationWorker worker) {
        this.tenantCatalog = tenantCatalog;
        this.worker = worker;
    }

    @Scheduled(cron = "0 0 * * * *", zone = "UTC")
    public void reconcileHourly() {
        for (String tenantId : tenantCatalog.enabledTenantIds()) {
            // Tenant ID lấy từ catalog đáng tin cậy.
            worker.reconcile(tenantId);
        }
    }
}
```

`TenantCatalog` và `ReconciliationWorker` là interface/service ứng dụng minh họa. `ReconciliationWorker` phải thiết lập tenant scope (nếu repository dùng TenantContext), áp dụng quyền **service principal được cấp tối thiểu**, và dọn scope trong `finally`. Không dùng lại `SecurityContext` của request cũ.

Một worker có thể viết:

```java
public void reconcile(String trustedTenantId) {
    String previous = TenantContext.currentOrNull();
    try {
        TenantContext.set(trustedTenantId);
        reconciliationService.rebuildProjection(trustedTenantId);
    } finally {
        if (previous == null) {
            TenantContext.clear();
        } else {
            TenantContext.set(previous);
        }
    }
}
```

Nếu schedule gọi các bean cần `@Transactional`, cần đảm bảo giao dịch được mở trong chính worker thread, thường qua một Spring service/proxy riêng. Không mang transaction hoặc Hibernate session của scheduler/caller sang thread khác.

### Lưu ý khi chạy nhiều application instances

`@Scheduled` chạy riêng trên mỗi instance nếu không có điều phối. Nếu triển khai ba replica, cùng cron có thể tạo ba lần xử lý cho một tenant. Tùy contract cần leader election, distributed lock, database lease, unique job key hoặc idempotency. Đây là vấn đề **định danh và đồng bộ job**, không thể giải quyết bằng cách truyền SecurityContext.

### Test lịch chạy ổn định trong CI

Không chờ cron thật tới giờ cố định. Tách:

1. **Logic chọn tenant và tạo job** thành service có thể gọi bằng test.
2. **Scheduler adapter** chỉ trigger service đó.
3. **Integration test** dùng trigger chủ động/test scheduler hoặc invoke entry point có kiểm soát, assert job/DB bằng timeout.
4. Kiểm tra hai lần trigger hoặc hai instance cùng lúc có idempotency/lease đúng policy.

Khi cần test cron expression/time zone, dùng clock hoặc scheduler được kiểm soát. Không chỉnh đồng hồ OS của CI runner và không dùng `Thread.sleep` nhiều phút để chờ.

## 11. @Transactional và @Async: ranh giới commit rất quan trọng

Spring transaction gắn với thread và connection; truyền tenant hoặc SecurityContext không kéo theo transaction. Nếu request đang trong transaction mà submit job trước commit:

- Worker có thể đọc DB trước khi row được commit.
- Request rollback nhưng job đã gửi/chạy và tạo side effect ngoài transaction.
- Test đánh dấu `@Transactional` rồi rollback cuối method có thể khiến worker không bao giờ thấy dữ liệu kỳ vọng.

Với công việc cần chạy **sau commit**, dùng transactional outbox nếu cần độ bền khi process chết, hoặc listener sau commit nếu chấp nhận đặc tính giao việc trong bộ nhớ.

Ví dụ event giữ context nghiệp vụ:

```java
import java.util.UUID;

public record ExportRequested(
        UUID jobId,
        String tenantId,
        String actorUserId,
        String correlationId
) {}
```

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class ExportAfterCommitListener {

    private final ExportJobRunner runner;

    ExportAfterCommitListener(ExportJobRunner runner) {
        this.runner = runner;
    }

    @Async("contextAwareExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onCommitted(ExportRequested event) {
        // Runner lấy tenant/actor từ event đã validate/persist,
        // mở transaction riêng nếu cần và thực thi theo policy.
        runner.run(event);
    }
}
```

`ExportJobRunner` là service ứng dụng phải thực thi, validate dữ liệu và bắt lỗi theo policy. Event đã lưu tenant/actor/correlation, vì listener có thể chạy khi request context thay đổi. `AFTER_COMMIT` chỉ bảo đảm listener được kích hoạt sau commit của transaction xuất bản event; **không bảo đảm job durable** nếu process chết hoặc executor reject. Muốn bảo đảm không bỏ sót job, hãy ghi outbox row cùng giao dịch và dùng worker poll/publish sau commit.

### Oracle integration test cho commit boundary

- Trong transaction của ứng dụng, tạo export job + outbox entry.
- Sau commit, đợi worker hoặc consumer nhìn thấy row bằng connection/transaction độc lập.
- Assert output được tạo cho đúng tenant, actor và job ID.
- Khi rollback, xác minh không có job bị publish/xử lý theo contract.
- Gây lỗi worker/retry; kiểm tra không xuất nhiều file hoặc duplicate notifications ngoài chính sách.

Đừng khẳng định transaction đúng chỉ vì method annotated `@Transactional` đã được gọi. Query DB sau commit bằng một session độc lập hoặc API thật.

## 12. Qua Kafka/RabbitMQ: phải serialize và xác minh metadata

Khi phát message sang process khác, `ThreadLocal` và `SecurityContextHolder` không được truyền. Payload/headers cần thể hiện rõ dữ liệu nghiệp vụ, còn trace propagator inject/extract trace context.

Ví dụ message contract:

```json
{
  "eventId": "c633d1ee-3b74-44b8-8437-d78c9d75c7af",
  "jobId": "6d8fe5e7-69b3-4b0b-9502-2cbd42068b4b",
  "tenantId": "tenantA",
  "actorUserId": "user42",
  "correlationId": "export-req-174",
  "eventType": "ExportRequested",
  "version": 1
}
```

Trong message headers có thể có W3C `traceparent`, `tracestate` và thông tin routing tương ứng. Không đưa access token hoặc toàn bộ principal serialized vào event chỉ để consumer dùng lại như đang chạy request.

### Producer → broker → consumer

```mermaid
sequenceDiagram
    participant P as API/Publisher
    participant K as Kafka/RabbitMQ
    participant C as Consumer
    participant DB as Database

    P->>P: Validate user + tenant
    P->>K: Event payload + injected trace headers
    K->>C: Delivery/retry/redelivery
    C->>C: Validate schema + trusted tenant scope
    C->>C: Extract trace + create processing span
    C->>DB: Transaction với tenant rõ ràng
    DB-->>C: Commit
    C->>K: Ack/commit theo processing policy
```

Consumer phải xử lý:

1. Kiểm tra event schema/version, tenant ID và danh tính hệ thống gửi.
2. Resolve tenant theo nguồn được tin cậy; không tin header tùy ý từ client bên ngoài để truy cập dữ liệu tenant.
3. Tạo scope tenant với `try/finally`; kết thúc span/scope sau xử lý.
4. Truyền `eventId` hoặc `jobId` để ngăn xử lý trùng.
5. Mở DB transaction mới trong consumer; commit trước ack theo contract.
6. Với retry/redelivery, kiểm tra actor/tenant vẫn hợp lệ theo policy và log correlation nhất quán.

Broker có thể giao message nhiều lần; **trace không phải idempotency key**. Mỗi attempt có thể sở hữu span khác nhau dù cùng `eventId`.

### Khi nào dùng header, khi nào dùng payload?

| Loại | Thông tin | Lý do |
| --- | --- | --- |
| Payload nghiệp vụ | `jobId`, `tenantId` đã validate, actor ID, version | Durable và có thể replay/audit |
| Propagation headers | `traceparent`, `tracestate`, correlation ID tùy contract | Nối observability và điều phối |
| Không truyền trực tiếp | Raw bearer token, servlet session, EntityManager, private credentials | Hết hạn, rò dữ liệu, không có semantics cross-process |

Với dữ liệu nhận từ ngoài trust boundary, xác thực message/channel/source là yêu cầu độc lập với việc trích xuất trace context.

## 13. Testcontainers: kiểm thử thật qua broker và database

Một integration test messaging + context nên dùng broker thật qua Testcontainers khi cần xác minh serializer, headers, consumer wiring và transaction:

```text
SpringBootTest
  -> PostgreSQLContainer (job/outbox/projection)
  -> KafkaContainer hoặc RabbitMQContainer
  -> Spring producer thật
  -> Kafka/Rabbit listener thật
  -> Context validation + per-tenant DB write
  -> Awaitility query kết quả theo eventId/jobId
```

Các kiểm tra có giá trị cao:

- Producer đưa đúng tenant/actor đã validate vào event.
- Listener lấy lại metadata đúng khi chạy trên consumer thread; không trông vào context của producer process.
- Hai event của tenant A/B được gửi xen kẽ; output/database rows không bị trộn.
- Hai consumer xử lý cùng topic/queue khi chạy song song; mỗi lần xử lý setup và cleanup context.
- Event không có tenant hoặc tenant không hợp lệ bị reject/dead-letter theo contract, không fallback sang tenant trước đó.
- Retry hoặc redelivery cùng event ID không tạo side effect kép.
- Trace headers có định dạng hợp lệ, consumer span có relationship theo instrumentation.
- Restart consumer/đổi group không khiến dữ liệu từ run khác xuất hiện vì fixture, group ID và event ID được cô lập.

Đừng dùng embedded in-memory queue để kết luận Kafka/Rabbit propagation đã chính xác. Testcontainers giúp kiểm tra boundary thật. Nếu không dùng broker ở bài test cụ thể, phải nêu rõ scope là *logic test*, không phải messaging integration test.

### Cách đợi kết quả

Dùng Awaitility hoặc polling có timeout:

```java
await()
    .atMost(java.time.Duration.ofSeconds(10))
    .untilAsserted(() -> {
        ExportRecord row = exportRepository.findByJobId(jobId).orElseThrow();
        assertEquals("tenantA", row.getTenantId());
        assertEquals("COMPLETED", row.getStatus());
    });
```

Trong test thực tế, bảo đảm repository query không đọc lại entity từ persistence context đã cache mà chưa nhìn thấy transaction worker. Dùng truy vấn độc lập khi cần xác nhận commit.

## 14. Kiểm thử trace: quan sát spans thay vì suy đoán từ log

Một test trace đầy đủ nên dùng SDK/exporter có thể thu thập spans, ví dụ OpenTelemetry SDK với test exporter hoặc in-memory span exporter nếu dependency hỗ trợ.

Ma trận cần kiểm tra:

| Trường hợp | Oracle |
| --- | --- |
| HTTP submit `@Async` có propagation | Span worker là child/link hợp lệ của span request theo thiết kế |
| Không có propagation | Test phát hiện span worker thành root độc lập ngoài mong đợi |
| Scheduled job | Root span của lần chạy schedule, attribute job/tenant theo policy |
| Broker producer → consumer | Span consume được nối qua trace headers/links theo instrumentation |
| Retry event | Attempts được phân biệt; job ID vẫn giữ bất biến |
| Task B chạy sau A cùng thread | Trace context của B không chứa parent/span của A |
| Exception | Span lỗi đóng, không rò active Scope |
| Sampled-out trace | Hệ thống vẫn xử lý đúng; test không mặc định mọi span đều được export |

Tránh assert trace ID string cố định: mỗi run thường có ID mới. Test nên assert quan hệ parent ID hoặc links, tên span/attributes cần thiết và trạng thái. Khi dùng sampling, cấu hình test exporter và sampler phù hợp; không biến log có trace ID thành phép chứng minh tracing thật.

Không đặt email, token, nội dung CSV người dùng hay dữ liệu nhạy cảm vào span attributes chỉ để dễ test. Tenant ID có thể là thông tin nhạy cảm trong hệ thống nhất định; áp dụng chính sách observability của dự án.

## 15. Trạng thái lỗi, retry và phân quyền thay đổi

Task nền là hệ thống bất đồng bộ, vì vậy context cần đi kèm với policy xử lý lỗi:

### Khi quyền người dùng đổi trước lúc worker chạy

Ví dụ user yêu cầu export lúc 10:00, quyền bị thu hồi lúc 10:01, worker bắt đầu lúc 10:05.

Hai contract hợp lệ thường gặp:

- **Authorization-at-submit:** quyết định quyền ở thời điểm tạo job, ghi lại audit/snapshot và cho phép job hoàn thành theo policy.
- **Authorization-at-execution:** worker kiểm tra lại membership/quyền khi chạy; nếu bị thu hồi thì dừng job.

Cần chọn policy rõ và có integration test chứng minh. Không “truyền lại” Authentication cũ như một cách không chủ ý để bỏ qua revocation.

### Khi worker fail giữa chừng

- `CompletableFuture` trả exception đến caller bằng `get`/`join`; test phải assert nhánh thất bại.
- `@Async void` không cho caller nhận future; cần `AsyncUncaughtExceptionHandler`/job status/monitoring theo cấu hình.
- Với queue, exception có thể gây retry/redelivery. Consumer context phải được restore trong `finally` trước delivery tiếp.
- Retry phải có idempotency key đủ ổn định. Dùng `jobId`/`eventId` cho business deduplication; tracing span ID có thể đổi.
- Không gọi API phụ thuộc request scope từ worker sau khi request hoàn tất.

### Khi context bị thiếu

Nên **fail closed** nếu operation cần tenant mà không có tenant đã xác minh. Đừng tự động chọn tenant mặc định từ biến global, user đầu tiên hoặc giá trị còn sót trên worker. Với scheduled maintenance toàn hệ thống, hãy định nghĩa rõ service scope thay vì giả lập tenant rỗng.

## 16. Cô lập fixture và trạng thái test giữa nhiều lần chạy CI

Propagation test có thể đúng đơn lẻ nhưng fail khi suite chạy song song nếu:

- Spring context cache giữ executor có task còn chạy từ test trước.
- Test A/B cùng dùng tenant ID và job ID, làm oracle query trúng row của test khác.
- MDC/ThreadLocal của test thread không được cleanup sau assertion thất bại.
- Một test chỉnh `SecurityContextHolder` strategy toàn cục rồi không restore.
- Consumer group, topic hoặc queue dùng chung giữa CI shards.
- Tracing exporter dùng chung toàn JVM, test lọc span theo tên thay vì correlation ID.
- Task nền vẫn đang chạy khi test method kết thúc, nên cleanup database/container quá sớm.

Cô lập theo **test-run namespace**, `tenantId`/`jobId` riêng, event ID riêng và executor lifecycle rõ. Khi dùng Spring TestContext, quyết định giữ context lâu cùng resources, hoặc đóng context đúng ranh giới. Với database và broker trong Testcontainers, container phải sống tối thiểu lâu bằng các producer/consumer đang sử dụng.

Dọn `SecurityContextHolder`, `TenantContext`, `MDC` trong `@AfterEach` của test khi chính test đã thiết lập chúng. Không giả định rollback transaction trên test thread sẽ rollback side effect của async worker; worker có transaction khác và có thể commit thật.

## 17. Những cách kiểm thử dễ cho false positive

| Test sai lệch | Vì sao dễ xanh giả | Cách thay thế |
| --- | --- | --- |
| Gọi trực tiếp `probe.observe()` trên object tạo bằng `new` | Không đi qua `@Async` proxy | Autowire bean và assert thread thực sự khác |
| Assert `MDC.get("traceId")` | Chỉ kiểm tra chuỗi log | Kiểm tra span parent/link bằng exporter |
| Test với hai thread mới cho hai task | Không phát hiện leak khi reuse worker | Dùng pool một thread và chạy A rồi B |
| Dùng `Thread.sleep(2000)` | CI chậm/nhanh khác nhau gây flaky | Future/latch/Awaitility có timeout |
| Chỉ assert tenant ThreadLocal | Repository có thể bỏ qua tenant filter | Assert DB row và access scope thật |
| Mock producer/consumer | Bỏ qua serializer/header và broker | Testcontainers cho ranh giới messaging |
| Dùng `@Transactional` trên test rồi đợi worker đọc row | Row chưa commit hoặc rollback | Tạo transaction ứng dụng thật rồi quan sát độc lập |
| Chuyển cả access token vào event | Token có thể bị lộ/hết hạn | Job metadata tối thiểu + server-side policy |
| Giữ chung tracing exporter không lọc | Test bắt span của lần chạy khác | Lọc bằng `jobId`/correlation ID, dọn collector |
| Chỉ chạy thành công | Không kiểm tra `finally` | Chủ động tạo exception/retry rồi kiểm tra task tiếp |

## 18. Bài thực hành: Export báo cáo học tập đa tenant

**Bối cảnh:** User Alice ở tenant A và Bob ở tenant B cùng gửi yêu cầu export. API kiểm tra quyền, ghi job vào PostgreSQL, publisher gửi `ExportRequested`, consumer tạo báo cáo CSV trên object storage, cập nhật job thành `COMPLETED`.

### Yêu cầu triển khai

1. Tạo `ExportJobCommand` với `jobId`, `tenantId` đã validate, `requestedByUserId` và `correlationId`.
2. Lưu job/outbox trong transaction ứng dụng, publish event sau commit.
3. Nếu có `@Async` trong cùng process, cấu hình executor truyền/restore SecurityContext và tenant/MDC cho task ngắn.
4. Producer inject trace headers; consumer extract trace context bằng tracing library, tạo span xử lý riêng.
5. Consumer resolve tenant từ event đã được xác thực, mở transaction riêng, ghi output theo `tenantId` + `jobId`.
6. Dùng Testcontainers cho PostgreSQL và broker; object storage có thể dùng MinIO/Testcontainers hoặc fake storage có contract rõ tùy scope.
7. Gửi hai request song song từ Alice/Bob; đợi bằng timeout, xác minh mỗi người chỉ thấy báo cáo trong tenant của mình.
8. Gửi một event thiếu tenant và một event tenant không hợp lệ; xác minh reject/dead-letter, không fallback.
9. Gây exception sau khi tạo file staging, kiểm tra cleanup, status FAILED/retry và không rò context.
10. Gửi lại event ID đã xử lý, xác minh idempotency; tiếp đó cho worker xử lý event của tenant khác trên cùng thread.
11. Tạo scheduled reconciliation job không có request user, xác minh service principal và tenant scope đúng.
12. Thu thập spans của từng job và kiểm tra quan hệ với producer/consumer; test không phụ thuộc ID sinh ngẫu nhiên cụ thể.

### Ma trận Given – When – Then

| Given | When | Then |
| --- | --- | --- |
| Alice trong tenant A có quyền export | Submit HTTP, worker xử lý | Output thuộc A, audit Alice, correlation đúng |
| Bob trong tenant B chạy đồng thời | Submit cùng Alice | B không đọc/ghi bất kỳ record/file nào của A |
| Worker vừa xử lý A | B được đưa vào cùng thread pool | B không nhìn thấy TenantContext/SecurityContext/MDC của A |
| Event thiếu tenant | Consumer nhận | Từ chối và ghi trạng thái lỗi theo contract |
| User đã mất quyền trước lúc chạy | Worker bắt đầu | Quyết định theo policy authorization-at-execution hoặc at-submit |
| Event được giao lại | Consumer xử lý lần 2 | Không tạo duplicate output/business event |
| HTTP transaction rollback | Đã cố yêu cầu export | Không publish công việc đã rollback |
| Cron chạy trên nhiều instances | Trigger đồng thời | Không xử lý lặp nếu contract yêu cầu single execution |
| Trace propagation bật | Consumer xử lý event | Parent/link span đúng, audit không bị lẫn với tracing |
| Task A ném exception | Task B bắt đầu | B chạy với context mới hoặc context rỗng đúng quy định |

### Câu hỏi tự kiểm tra

1. Vì sao `ThreadLocal` không tự truyền sang `@Async` hoặc Kafka consumer?
2. Vì sao `MODE_INHERITABLETHREADLOCAL` nguy hiểm khi dùng thread pool tái sử dụng?
3. Một `TaskDecorator` đúng phải làm gì ở cả nhánh success và exception?
4. `DelegatingSecurityContextAsyncTaskExecutor` giải quyết phần nào; phần nào vẫn cần metadata job?
5. Vì sao copy `traceId` vào MDC chưa chứng minh đã truyền span context?
6. Scheduled job không có HTTP principal thì nên chạy dưới identity nào?
7. Khi user bị thu hồi quyền sau khi tạo job, worker phải áp dụng policy nào?
8. Vì sao `@TransactionalEventListener(AFTER_COMMIT)` không bảo đảm durable delivery?
9. Nếu handler được gọi trực tiếp trong test, ranh giới nào chưa được kiểm tra?
10. Làm sao phát hiện context A rò sang B trên cùng worker thread?
11. Vì sao một event ID ổn định cần thiết dù span ID thay đổi ở mỗi lần retry?
12. Cần test dữ liệu database/object storage ra sao để phát hiện rò dữ liệu tenant?

## 19. Checklist review integration test cho context nền

- [ ] Định nghĩa tách biệt user principal, tenant, audit actor, correlation/job ID và trace context.
- [ ] Tenant ID và quyền user được xác minh ở request/message boundary.
- [ ] Job trì hoãn lưu metadata bất biến, không giữ servlet request/EntityManager/token.
- [ ] `@Async` đi qua Spring proxy và executor được cấu hình rõ.
- [ ] SecurityContext được truyền/khôi phục qua wrapper thích hợp khi cần cho task ngắn.
- [ ] Tenant ThreadLocal/MDC được capture và restore trong `finally`.
- [ ] Trace context được propagate bằng instrumentation/propagator, kiểm chứng bằng spans.
- [ ] Scheduled task có service identity và chính sách tenant scope rõ ràng.
- [ ] Worker mở transaction của chính nó; job được phát sau commit hoặc qua outbox.
- [ ] Message broker truyền metadata nghiệp vụ và trace headers đúng contract.
- [ ] Consumer không tin raw tenant/actor headers làm bằng chứng authorization.
- [ ] Integration test chạy qua executor/broker thật, không gọi handler để thay thế.
- [ ] Test có trường hợp no-context, exception, thread reuse, concurrent tenants và retry.
- [ ] Assert DB/output/job state sau commit, có timeout; không dùng sleep cố định.
- [ ] Idempotency gắn `jobId`/`eventId`, không gắn trace ID.
- [ ] Fixture, tenant/job IDs, broker resources và trace exporter được cô lập theo run.
- [ ] Cleanup context, executor, container và background task theo đúng lifecycle trong CI.

## 20. Tổng kết

Lan truyền context sang tác vụ nền là việc **xác định ranh giới tin cậy và vòng đời của từng loại thông tin**. Với một task ngắn trên executor, có thể capture/restore SecurityContext, tenant ThreadLocal và MDC; tracing cần propagation riêng để giữ quan hệ span. Với scheduled job hoặc công việc qua broker, phải lưu metadata tối thiểu và tái thiết lập context tại nơi xử lý, đồng thời áp dụng policy phân quyền phù hợp.

Bài integration test đáng tin phải chạy qua **executor, scheduler hoặc broker thực**, quan sát kết quả DB/storage/log/span và kiểm tra cả trạng thái âm tính: không tenant, lỗi, retry, thread reuse và nhiều request song song. Khi bám sát JUnit, Spring TestContext, Testcontainers, transaction và fixture cô lập, ta có thể chứng minh rằng task nền xử lý đúng người dùng và tenant, truy vết được, đồng thời không để context từ một lần chạy rò sang lần khác.
