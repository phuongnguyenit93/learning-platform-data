# Chọn điểm mở rộng, bộ bao (wrapper) hoặc interceptor

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định ranh giới phù hợp để instrument một thư viện hoặc thành phần tích hợp.
- Phân biệt extension point có sẵn, wrapper/decorator, interceptor/filter và AOP.
- Chọn cách instrument dựa trên quyền kiểm soát mã nguồn, vòng đời thao tác và khả năng hỗ trợ của thư viện.
- Tạo span, ghi attributes và xử lý lỗi mà không làm thay đổi hợp đồng của thư viện.
- Giữ Context chính xác qua lời gọi đồng bộ và bất đồng bộ.
- Tránh tạo span trùng với Java agent hoặc instrumentation đã có.
- Kiểm thử instrumentation về quan hệ trace, vòng đời, exception, cancellation và hiệu năng.

## 1. Vì sao phải chọn đúng điểm mở rộng?

Trong ứng dụng Java/Spring Boot, một thư viện có thể thực hiện nhiều thao tác bên trong: gửi HTTP request, truy vấn database, publish message, đọc file hoặc gọi dịch vụ bên ngoài. Muốn quan sát các thao tác đó, cần chọn vị trí đặt instrumentation sao cho phản ánh đúng ranh giới công việc và vòng đời thực tế.

Có nhiều cách tiếp cận:

- Dùng **extension point** do thư viện cung cấp, chẳng hạn listener, lifecycle hook, plugin hoặc callback.
- Dùng **wrapper/decorator** bao quanh interface hoặc đối tượng thư viện.
- Dùng **interceptor/filter** nằm trong pipeline xử lý request hoặc lời gọi.
- Dùng **AOP** để áp dụng instrumentation cho một nhóm phương thức theo pointcut hoặc annotation.

Mỗi cách có phạm vi quan sát và giới hạn khác nhau. Một listener có thể nhận được sự kiện bắt đầu/kết thúc chính xác nhưng phụ thuộc API riêng của thư viện. Wrapper dễ kiểm soát ở ranh giới interface nhưng chỉ bao phủ lời gọi đi qua wrapper. Interceptor có thể áp dụng đồng nhất cho nhiều request nhưng phụ thuộc thứ tự trong pipeline. AOP tiện cho các điểm cắt khai báo nhưng có giới hạn do proxy và lời gọi nội bộ.

Trước khi viết instrumentation thủ công, hãy xác định thư viện đã được OpenTelemetry Java agent hoặc một integration hiện có instrument chưa. Nếu đã có instrumentation tạo đúng span và propagation, thêm một wrapper tương tự có thể tạo span trùng và làm trace khó đọc.

## 2. Xác định ranh giới cần quan sát

Điểm instrument tốt thường tương ứng với một thao tác có ý nghĩa vận hành:

- Gửi request đến dịch vụ khác.
- Gọi một database hoặc cache.
- Publish hoặc consume một message.
- Thực hiện một tác vụ nền.
- Gọi một API của thư viện có thể thất bại, timeout hoặc retry.
- Chạy một bước nghiệp vụ đủ lớn để cần đo thời gian và kết quả.

Không cần tạo span cho mọi phương thức nhỏ. Nếu tạo span quá dày, trace sẽ nhiều chi tiết ít giá trị, tăng chi phí export và khiến người đọc khó nhận ra dependency quan trọng.

Trước khi chọn kỹ thuật, hãy trả lời:

1. Thao tác bắt đầu ở đâu và được xem là hoàn tất ở thời điểm nào?
2. Có một API công khai ổn định để bao quanh không?
3. Thư viện có hook hoặc interceptor chính thức không?
4. Thao tác đồng bộ, trả Future hay dùng callback/stream?
5. Có Java agent hoặc integration nào đang instrument cùng ranh giới không?
6. Có cần quan sát request/response, exception, retry hoặc cancellation không?

Ranh giới phải bao phủ đúng thời gian cần đo. Ví dụ, nếu wrapper chỉ bao quanh việc tạo Future rồi kết thúc span ngay, span không phản ánh thời gian thực thi của tác vụ bất đồng bộ.

## 3. So sánh extension point, wrapper và interceptor

| Cách tiếp cận | Cách hoạt động | Phù hợp khi | Giới hạn chính |
|---|---|---|---|
| Extension point | Đăng ký listener, hook, plugin hoặc callback do thư viện cung cấp | Thư viện có lifecycle API đầy đủ và ổn định | Phụ thuộc API và phiên bản thư viện |
| Wrapper/decorator | Bọc một interface hoặc đối tượng, chuyển tiếp lời gọi đến delegate | Ứng dụng kiểm soát nơi tạo và inject dependency | Chỉ quan sát lời gọi đi qua wrapper |
| Interceptor/filter | Chèn logic trước/sau một thao tác trong pipeline | Nhiều lời gọi cùng đi qua một pipeline chung | Phụ thuộc thứ tự interceptor và ranh giới pipeline |
| AOP | Áp dụng advice cho phương thức khớp pointcut | Muốn instrument một nhóm phương thức nội bộ có quy ước rõ | Phụ thuộc proxy, self-invocation và loại method |

Không có một lựa chọn luôn tốt nhất. Hãy ưu tiên API chính thức của thư viện nếu nó cung cấp đầy đủ lifecycle và Context. Nếu không, wrapper thường dễ kiểm soát vì ranh giới rõ. Interceptor phù hợp với pipeline chung. AOP nên được dùng có chọn lọc cho các phương thức nghiệp vụ có annotation hoặc quy ước ổn định.

## 4. Dùng extension point do thư viện cung cấp

Extension point là API mà thư viện thiết kế để ứng dụng hoặc integration bổ sung hành vi. Các dạng thường gặp:

- Listener nhận sự kiện operation started, completed hoặc failed.
- Callback được gọi trước/sau một request.
- Plugin được đăng ký vào client hoặc connection pool.
- Hook cho phép thay đổi request, response hoặc lifecycle.
- Event handler nhận trạng thái retry, reconnect hoặc transaction.

Nếu extension point cung cấp cả điểm bắt đầu và điểm kết thúc, nó có thể giúp đo chính xác vòng đời thao tác mà không phải thay thế đối tượng thư viện.

Ví dụ minh họa API listener tổng quát:

~~~java
libraryClient.addOperationListener(new OperationListener() {
    @Override
    public void onStart(Operation operation) {
        // Tạo span và lưu trạng thái theo operation.
    }

    @Override
    public void onComplete(Operation operation, Result result) {
        // Ghi kết quả và kết thúc span tương ứng.
    }

    @Override
    public void onFailure(Operation operation, Throwable error) {
        // Ghi exception, status lỗi và kết thúc span.
    }
});
~~~

OperationListener, Operation và Result trong ví dụ là kiểu minh họa, không phải API của một thư viện cụ thể. Khi áp dụng, dùng đúng hook và quy tắc vòng đời của thư viện đang tích hợp.

### 4.1. Lưu trạng thái giữa các callback

Với listener bất đồng bộ, onStart và onComplete có thể chạy trên các thread khác nhau. Cần một cách ghép đúng sự kiện bắt đầu với sự kiện kết thúc:

- Dùng operation handle hoặc context object do thư viện cung cấp.
- Lưu span state theo operation ID nội bộ có vòng đời hữu hạn.
- Gắn state vào callback closure nếu API cho phép.
- Dọn trạng thái khi complete, failure hoặc cancellation.

Không dùng một biến Span dùng chung cho mọi operation. Nhiều request đồng thời sẽ ghi dữ liệu vào cùng span hoặc kết thúc nhầm span của request khác.

Nếu thư viện cung cấp callback terminal cho cả success, failure và cancellation, hãy kết thúc span đúng một lần khi nhận một trạng thái kết thúc. Nếu có nhiều callback có thể cạnh tranh, dùng cơ chế bảo đảm terminal transition chỉ xử lý một lần.

### 4.2. Ưu và nhược điểm

Extension point thường ít xâm lấn và có thể cung cấp metadata giàu ngữ nghĩa. Tuy nhiên, hook có thể không bao phủ toàn bộ vòng đời, không expose exception gốc hoặc chỉ chạy trên một thread nhất định. Cần đọc hợp đồng API của thư viện và kiểm thử hành vi khi retry, timeout, reconnect và shutdown.

## 5. Dùng wrapper hoặc decorator

Wrapper bao quanh interface mà ứng dụng đang sử dụng. Nó nhận một delegate, thực hiện instrumentation, sau đó chuyển tiếp lời gọi đến delegate.

Ví dụ, ứng dụng có interface:

~~~java
public interface CatalogClient {
    CatalogItem find(String itemId);
}
~~~

Có thể tạo wrapper:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class InstrumentedCatalogClient implements CatalogClient {
    private final CatalogClient delegate;
    private final Tracer tracer;

    public InstrumentedCatalogClient(
            CatalogClient delegate,
            Tracer tracer) {
        this.delegate = delegate;
        this.tracer = tracer;
    }

    @Override
    public CatalogItem find(String itemId) {
        Span span = tracer.spanBuilder("catalog.find")
            .setSpanKind(SpanKind.CLIENT)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("catalog.operation", "find");
            return delegate.find(itemId);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
~~~

CatalogItem và CatalogClient là kiểu của ứng dụng. Ví dụ giả định find là lời gọi đến một hệ thống catalog từ xa; vì vậy span dùng CLIENT. Nếu wrapper chỉ bao quanh một phép tính nội bộ trong cùng tiến trình, INTERNAL có thể phù hợp hơn.

Wrapper có các đặc điểm:

- Delegate vẫn thực hiện công việc gốc.
- Span được tạo ngay trước lời gọi và kết thúc sau khi lời gọi đồng bộ hoàn tất.
- Scope kích hoạt span để instrumentation bên dưới có thể đọc Context hiện hành.
- Exception được ghi nhận rồi ném lại để giữ nguyên hành vi của delegate.
- Không trả một giá trị mặc định khi delegate lỗi chỉ để telemetry không thất bại.

### 5.1. Bảo toàn hợp đồng của delegate

Wrapper phải giữ nguyên semantics mà caller mong đợi:

- Giữ nguyên kiểu trả về và giá trị trả về.
- Ném lại exception theo hợp đồng của interface.
- Không đổi thứ tự gọi hoặc số lần gọi delegate.
- Không nuốt cancellation hoặc interrupt.
- Không thay đổi timeout, retry hoặc transaction semantics.
- Không sửa request/response trừ khi đó là trách nhiệm được API cho phép.

Nếu interface có checked exception, wrapper cần khai báo và xử lý đúng các kiểu đó. Nếu interface có streaming response hoặc trả về tài nguyên phải đóng, span cần phản ánh lifecycle thực tế của tài nguyên chứ không chỉ thời điểm tạo stream.

### 5.2. Chọn attributes có ý nghĩa

Attributes nên mô tả thao tác bằng các giá trị ổn định và hữu ích. Khi có semantic conventions phù hợp, hãy dùng tên thuộc tính chuẩn thay vì tự tạo tên tương tự.

Ví dụ:

- server.address và server.port cho địa chỉ peer khi phù hợp.
- Các thuộc tính database theo semantic conventions cho thao tác database.
- Các thuộc tính RPC/HTTP theo convention tương ứng.
- Thuộc tính tùy chỉnh có cardinality thấp như catalog.operation.

Không đưa itemId, customerId, token hoặc query đầy đủ vào span name. Nếu cần một định danh để điều tra, hãy cân nhắc chính sách dữ liệu, quyền truy cập và cách lưu phù hợp; tránh ghi định danh nhạy cảm mặc định.

## 6. Dùng interceptor hoặc filter

Interceptor nằm trong một pipeline chung và có thể quan sát nhiều thao tác mà không cần bọc từng dependency. Nó thường có lifecycle trước/sau, có thể đọc metadata request và response, đồng thời truy cập exception.

Một interceptor tổng quát có thể có dạng:

~~~java
public Response intercept(Request request, Chain chain) {
    Span span = tracer.spanBuilder("remote.call")
        .setSpanKind(SpanKind.CLIENT)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        addRequestAttributes(span, request);
        Response response = chain.proceed(request);
        addResponseAttributes(span, response);
        return response;
    } catch (IOException | RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
~~~

Đây là pseudocode thể hiện lifecycle, không phải chữ ký của một interceptor framework cụ thể. Trong ứng dụng thật, dùng đúng kiểu request, response và exception của client đang sử dụng.

### 6.1. Xác định chính xác thời gian interceptor đo

Một interceptor có thể kết thúc khi nhận response headers, trong khi body còn được đọc hoặc giải mã sau khi interceptor trả về. Khi đó span đo thời gian exchange đến response, không bao gồm toàn bộ thời gian tiêu thụ body.

Nếu yêu cầu đo toàn bộ thao tác, hãy:

- Dùng instrumentation chính thức của client nếu nó quản lý cả response body lifecycle.
- Bọc response body/stream và kết thúc span khi body được đọc hoặc đóng.
- Đặt wrapper ở lớp client nghiệp vụ nơi deserialize hoàn tất.

Không tuyên bố span đo toàn bộ request nếu thực tế chỉ bao quanh một đoạn pipeline.

### 6.2. Thứ tự interceptor

Thứ tự interceptor có thể ảnh hưởng đến nội dung quan sát:

- Interceptor xác thực có thể thêm header sau khi instrumentation đã đọc request.
- Interceptor retry có thể gọi chain nhiều lần.
- Interceptor logging có thể đọc hoặc buffer body.
- Interceptor instrumentation có thể kết thúc trước khi body được tiêu thụ.

Hãy xác định liệu muốn một span cho toàn bộ thao tác logical hay một span cho từng network attempt. Nếu retry tạo nhiều attempt, mỗi attempt có thể cần span riêng theo semantics của client, với span cha đại diện thao tác tổng thể.

## 7. Spring AOP như một điểm cắt có chọn lọc

Spring AOP có thể instrument các phương thức được đánh dấu bằng annotation hoặc thuộc một pointcut. Cách này hữu ích khi muốn đo một nhóm phương thức nghiệp vụ có quy ước rõ mà không thay đổi từng lời gọi.

Ví dụ annotation:

~~~java
@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
public @interface TracedOperation {
    String value();
}
~~~

Advice đồng bộ minh họa:

~~~java
@Aspect
@Component
public class TracingAspect {
    private final Tracer tracer;

    public TracingAspect(Tracer tracer) {
        this.tracer = tracer;
    }

    @Around("@annotation(tracedOperation)")
    public Object trace(
            ProceedingJoinPoint joinPoint,
            TracedOperation tracedOperation) throws Throwable {
        Span span = tracer.spanBuilder(tracedOperation.value()).startSpan();

        try (Scope scope = span.makeCurrent()) {
            return joinPoint.proceed();
        } catch (Throwable error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR);
            throw error;
        } finally {
            span.end();
        }
    }
}
~~~

Đây là ví dụ cho phương thức đồng bộ. Với phương thức trả về CompletableFuture, Publisher hoặc stream, advice không được kết thúc span ngay khi phương thức trả về handle bất đồng bộ. Cần bọc lifecycle completion hoặc dùng integration hỗ trợ kiểu trả về đó.

### 7.1. Giới hạn của proxy

Spring AOP thường dựa trên proxy. Một số trường hợp có thể không đi qua proxy:

- Self-invocation: một phương thức trong cùng object gọi trực tiếp phương thức khác.
- Phương thức private hoặc không thể override theo loại proxy.
- Lời gọi constructor hoặc code chạy trước khi bean được proxy hóa.
- Đối tượng được tạo thủ công ngoài Spring container.

Hãy kiểm tra phương thức thực sự được intercept trong test. Không giả định annotation tự động instrument mọi lời gọi có mặt trên source code.

## 8. Chọn span kind và tên span

Span kind mô tả vai trò của thao tác trong trace:

| Span kind | Khi phù hợp |
|---|---|
| INTERNAL | Công việc nội bộ trong tiến trình |
| CLIENT | Lời gọi ra hệ thống hoặc dịch vụ khác |
| SERVER | Tiếp nhận và xử lý request từ bên ngoài |
| PRODUCER | Tạo hoặc gửi message |
| CONSUMER | Nhận hoặc xử lý message |

Không chọn CLIENT chỉ vì đang gọi một method của thư viện. Nếu method thực hiện tính toán cục bộ, INTERNAL phù hợp hơn. Nếu wrapper bao quanh một HTTP client call, CLIENT thường phù hợp khi chưa có instrumentation tự động đảm nhiệm.

Tên span nên ổn định và mô tả thao tác:

- catalog.find
- inventory.reserve
- cache.lookup
- orders.publish

Tránh tên chứa dữ liệu động như catalog.find.12345 hoặc URL có ID người dùng. Dữ liệu định danh động không nên làm tăng cardinality của tên span.

## 9. Context và quan hệ cha-con

Khi wrapper hoặc interceptor được gọi trong một request đã có span hiện hành, startSpan() thường lấy Context hiện hành làm parent mặc định. Sau khi tạo span, gọi makeCurrent() trong một Scope để các lời gọi phía dưới tiếp tục dùng Context của span mới.

~~~text
HTTP server span
      |
      v
order.load span
      |
      v
catalog.find span
      |
      v
HTTP client instrumentation
~~~

Nếu thư viện chạy công việc trên executor hoặc callback, Context không nhất thiết tự chuyển sang thread khác. Cần capture Context tại thời điểm submit và kích hoạt nó trong tác vụ. Nếu không, span con có thể trở thành root hoặc nối vào Context của worker thread không liên quan.

Không lưu Context của request trong biến static. Mỗi request và mỗi tác vụ phải có Context riêng. Dùng try-with-resources để đóng Scope và khôi phục Context trước đó.

## 10. Instrumentation cho lời gọi bất đồng bộ

Với API trả CompletableFuture, span phải sống đến khi Future hoàn tất. Nếu kết thúc span ngay sau khi delegate trả Future, span chỉ đo thời gian tạo tác vụ chứ không đo thời gian thực thi.

Ví dụ wrapper cho API bất đồng bộ:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

import java.util.concurrent.CompletableFuture;

public CompletableFuture<CatalogItem> findAsync(String itemId) {
    Context parentContext = Context.current();
    Span span = tracer.spanBuilder("catalog.find")
        .setParent(parentContext)
        .setSpanKind(SpanKind.CLIENT)
        .startSpan();

    Context spanContext = parentContext.with(span);
    CompletableFuture<CatalogItem> operation;

    try (Scope scope = spanContext.makeCurrent()) {
        operation = delegate.findAsync(itemId);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        span.end();
        throw exception;
    }

    return operation.whenComplete((result, error) -> {
        try (Scope scope = spanContext.makeCurrent()) {
            if (error != null) {
                span.recordException(error);
                span.setStatus(StatusCode.ERROR);
            }
        } finally {
            span.end();
        }
    });
}
~~~

Đoạn mã minh họa cần được điều chỉnh theo hợp đồng thực tế của delegate. Nếu Future hỗ trợ cancellation, callback hoàn tất thường nhận trạng thái exceptional/cancelled; hãy xác minh mọi terminal path đều kết thúc span đúng một lần. Với API callback hoặc stream, dùng cơ chế tương ứng để kết thúc span khi complete, error hoặc cancel.

Không giữ Scope mở trong lúc chờ Future. Scope chỉ nên bao quanh lời gọi đăng ký tác vụ hoặc callback đang thực thi; Context được capture và kích hoạt riêng tại mỗi ranh giới thread.

## 11. Đoạn instrumentation không được làm thay đổi nghiệp vụ

Instrumentation là phần bổ sung quan sát. Nó phải bảo toàn kết quả và hành vi của thư viện:

- Không nuốt exception để trace không báo lỗi.
- Không đổi giá trị trả về hoặc thứ tự callback.
- Không gọi delegate thêm lần nữa.
- Không thay đổi retry hoặc timeout.
- Không giữ lock nghiệp vụ lâu hơn.
- Không chặn thread chỉ để chờ export.
- Không để lỗi telemetry làm hỏng request.

Span API thường cho phép ghi telemetry trên span không recording mà không gây lỗi. Nếu chuẩn bị attributes có chi phí cao, có thể kiểm tra span.isRecording() trước khi tạo chúng. Không dùng isRecording() làm điều kiện thực hiện validation, authorization hoặc xử lý nghiệp vụ.

Chỉ đánh dấu ERROR khi thao tác mà span mô tả thực sự thất bại theo semantics của nó. Một kết quả nghiệp vụ như "không tìm thấy mặt hàng" có thể là kết quả bình thường, không nhất thiết là exception hoặc ERROR. Không đặt status OK cho mọi span thành công nếu không cần; trạng thái mặc định UNSET thường đủ.

## 12. Tránh instrument trùng với Java agent

Java agent có thể đã instrument HTTP client, JDBC, gRPC, messaging client hoặc framework mà wrapper định bao quanh. Nếu cả agent và wrapper tạo span cho cùng một thao tác, trace có thể xuất hiện hai span client tương đương.

Trước khi thêm instrumentation:

1. Kiểm tra thư viện và phiên bản có nằm trong danh sách agent hỗ trợ không.
2. Chạy một request mẫu và xem trace hiện tại.
3. Xác định span nào đã được tạo tự động và ranh giới nó bao phủ.
4. Nếu cần thêm thông tin nghiệp vụ, cân nhắc tạo span INTERNAL ở lớp nghiệp vụ thay vì tạo lại span CLIENT giống hệt.
5. Nếu cần thay thế instrumentation tự động, cấu hình tắt đúng instrumentation trước khi thêm wrapper.
6. Kiểm tra trace sau thay đổi để chắc chắn không còn span trùng.

Không tắt instrumentation toàn cục chỉ để xử lý một span trùng. Tắt đúng instrumentation hoặc chọn ranh giới khác có ý nghĩa.

## 13. Chọn điểm mở rộng theo tình huống

| Tình huống | Lựa chọn nên xem xét trước | Lý do |
|---|---|---|
| Thư viện có listener đầy đủ cho start/complete/error | Extension point | Có lifecycle rõ và ít thay đổi lời gọi |
| Ứng dụng inject một interface client qua dependency injection | Wrapper/decorator | Bao quanh đúng dependency và dễ kiểm thử |
| Nhiều request cùng đi qua một HTTP client pipeline | Interceptor | Có thể áp dụng nhất quán cho toàn pipeline |
| Nhiều phương thức nghiệp vụ có annotation chung | Spring AOP | Tránh lặp instrumentation trên từng method |
| Thư viện đã được Java agent instrument | Dùng instrumentation hiện có | Tránh span trùng |
| API trả Future hoặc stream | Hook lifecycle hoặc wrapper bất đồng bộ | Cần kết thúc span đúng thời điểm terminal |
| Không kiểm soát được nơi gọi method | Interceptor hoặc extension point toàn cục | Có thể quan sát từ pipeline chung nếu thư viện hỗ trợ |

Quyết định cuối cùng cần dựa vào lifecycle thật, không chỉ dựa trên số dòng code cần viết.

## 14. Kiểm thử instrumentation

Kiểm thử phải xác nhận cả telemetry và hành vi gốc của thư viện.

Các trường hợp nên có:

1. Lời gọi thành công tạo đúng span với tên và kind mong đợi.
2. Span có parent đúng và trace ID nối với thao tác gọi.
3. Attributes tuân theo semantic conventions và không chứa dữ liệu nhạy cảm.
4. Delegate được gọi đúng một lần.
5. Giá trị trả về và exception được giữ nguyên.
6. Lỗi tạo span hoặc ghi attribute không làm thay đổi kết quả nghiệp vụ.
7. Với Future, span chỉ kết thúc khi tác vụ hoàn tất, thất bại hoặc bị hủy.
8. Với callback/stream, mọi terminal path đều kết thúc span đúng một lần.
9. Context được khôi phục sau Scope và không rò sang request kế tiếp trên thread pool.
10. Không tạo span trùng với Java agent hoặc instrumentation hiện có.
11. Instrumentation không thêm I/O, blocking hoặc lock dài vào đường request.

Có thể dùng InMemorySpanExporter hoặc exporter kiểm thử tương thích với phiên bản OpenTelemetry SDK để kiểm tra span sau khi kết thúc. Với async API, kiểm tra cả trạng thái trước và sau khi Future hoàn tất.

## 15. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Trace có hai span cho cùng HTTP call | Java agent và interceptor cùng instrument | Kiểm tra instrumentation hiện có và tắt đúng phần trùng |
| Span quá ngắn so với tác vụ | Wrapper kết thúc khi Future mới được tạo | Kết thúc tại completion/error/cancel |
| Span con thành root | Context không được truyền qua executor | Capture và kích hoạt Context ở worker |
| Context request bị trộn | Dùng biến Span/Context dùng chung | Lưu trạng thái riêng cho từng operation |
| Span không kết thúc khi lỗi | Thiếu finally hoặc terminal callback | Đảm bảo end trên mọi đường kết thúc |
| Span kết thúc hai lần | Nhiều terminal callback cùng xử lý | Bảo đảm chỉ một terminal transition |
| Wrapper làm thay đổi exception | Nuốt hoặc đổi exception gốc | Ghi telemetry rồi ném lại đúng lỗi |
| Interceptor không đo body | Span kết thúc khi response headers đã trả về | Bao lifecycle body hoặc instrument lớp deserialize |
| AOP không chạy ở self-invocation | Lời gọi không qua proxy | Đổi ranh giới hoặc dùng cơ chế phù hợp |
| Metric/trace có cardinality cao | Dùng ID động trong tên hoặc attributes | Chuẩn hóa tên và giới hạn thuộc tính |

## 16. Quy trình chọn và triển khai

Một quy trình thực tế:

1. Xác định thao tác cần quan sát và thời điểm hoàn tất thật.
2. Kiểm tra Java agent hoặc integration hiện có.
3. Tìm extension point chính thức của thư viện.
4. Nếu không có hook phù hợp, đánh giá wrapper quanh interface được inject.
5. Nếu thao tác nằm trong pipeline chung, đánh giá interceptor/filter.
6. Chỉ dùng AOP khi pointcut có phạm vi rõ và proxy bao phủ được lời gọi.
7. Chọn span kind, tên span và attributes theo semantic conventions.
8. Thiết kế Context cho đồng bộ và bất đồng bộ.
9. Bảo toàn exception, cancellation, retry, return value và tài nguyên.
10. Kiểm thử trace, lifecycle, hiệu năng và trường hợp cạnh.

## 17. Nguyên tắc áp dụng trong Java/Spring Boot

Hãy instrument ở ranh giới có thể mô tả trọn vẹn một thao tác. Nếu thư viện cung cấp lifecycle hook ổn định, dùng extension point. Nếu ứng dụng kiểm soát interface client, wrapper/decorator thường dễ kiểm soát và dễ kiểm thử. Nếu nhiều lời gọi cùng đi qua một pipeline, interceptor có thể là điểm tập trung hợp lý. Spring AOP phù hợp với nhóm phương thức có quy ước rõ, nhưng phải tính đến giới hạn proxy và các API bất đồng bộ.

Trong mọi trường hợp, giữ nguyên semantics của thư viện, dùng Context riêng cho từng thao tác, kết thúc span đúng lifecycle và kiểm tra instrumentation đã có để tránh span trùng. Với Java agent, ưu tiên để agent instrument các thư viện được hỗ trợ; thêm span nghiệp vụ ở lớp phù hợp khi cần thông tin mà instrumentation tự động không thể cung cấp.

## Tài liệu tham khảo

- [OpenTelemetry Java instrumentation](https://opentelemetry.io/docs/zero-code/java/agent/)
- [OpenTelemetry Java API — Tracing](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry Trace API specification](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/)
- [Spring AOP reference](https://docs.spring.io/spring-framework/reference/core/aop.html)

## Kết luận

Extension point, wrapper và interceptor là các cách khác nhau để đặt instrumentation tại ranh giới thư viện. Extension point phù hợp khi thư viện cung cấp lifecycle hook đầy đủ; wrapper phù hợp với interface do ứng dụng kiểm soát; interceptor phù hợp với pipeline dùng chung; AOP hữu ích cho nhóm phương thức có quy ước rõ. Lựa chọn phải phản ánh đúng thời gian thao tác, giữ nguyên hành vi gốc, truyền Context qua ranh giới bất đồng bộ và tránh trùng với Java agent. Khi kiểm thử cả trace lẫn hợp đồng của thư viện, instrumentation sẽ cung cấp ngữ cảnh hữu ích mà không làm thay đổi hoạt động của ứng dụng.
