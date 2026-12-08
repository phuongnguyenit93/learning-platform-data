# Xác minh kết thúc span và xuất dữ liệu khi ứng dụng dừng

Một span đã được tạo trong ứng dụng Java chưa chắc đã xuất hiện ngay trong Jaeger. Với OpenTelemetry Java SDK, lệnh kết thúc span chỉ đánh dấu thao tác đã hoàn thành và chuyển span tới SpanProcessor. Nếu ứng dụng dùng BatchSpanProcessor, span thường được giữ trong hàng đợi và gửi theo batch ở thời điểm sau. Khi JVM dừng, tiến trình cần kết thúc công việc đang chạy, đóng các span còn mở, flush dữ liệu đang chờ và shutdown exporter trước khi hệ điều hành kết thúc tiến trình.

Nếu bỏ qua lifecycle này, những trace cuối cùng trước khi ứng dụng dừng có thể không được gửi tới Jaeger v2. Hiện tượng thường gặp là trace xuất hiện khi ứng dụng chạy lâu nhưng mất một phần dữ liệu khi container restart, rollout Kubernetes hoặc tiến trình kết thúc ngay sau một request. Bài này giải thích vòng đời span, cách flush/shutdown OpenTelemetry Java SDK, cách tích hợp với Spring và JVM, và cách kiểm chứng việc export khi dừng ứng dụng.

## 1. Phân biệt kết thúc span, flush và shutdown

Ba thao tác có mục đích khác nhau:

| Thao tác | Ý nghĩa | Điều không được bảo đảm |
|---|---|---|
| **span.end()** | Đánh dấu thao tác của span đã hoàn tất; SpanProcessor nhận span để xử lý | Không bảo đảm span đã được gửi qua mạng hoặc lưu trong Jaeger |
| **forceFlush()** | Yêu cầu các SpanProcessor/exporter đẩy dữ liệu đang chờ ra ngoài | Không tự kết thúc các span còn mở; không bảo đảm backend đã lập chỉ mục để truy vấn ngay |
| **shutdown()** | Kết thúc SDK provider và các processor/exporter thuộc quyền quản lý của nó; BatchSpanProcessor cố gắng xuất dữ liệu còn lại trước khi dừng | Không thể bảo đảm dữ liệu khi tiến trình bị SIGKILL, máy mất điện, timeout hoặc backend không khả dụng |

Với BatchSpanProcessor, **span.end()** thường đưa span vào hàng đợi. Worker nền gửi batch theo lịch hoặc khi batch đạt ngưỡng. Vì vậy, request cuối cùng có thể đã hoàn tất nhưng span vẫn còn trong queue khi JVM nhận tín hiệu dừng.

Trình tự đúng là:

1. Ngừng nhận công việc mới và chờ request/job đang xử lý hoàn tất.
2. Đảm bảo mọi scope đã được đóng và mọi span của công việc đã gọi **end()**.
3. Gọi **forceFlush()** nếu cần chủ động xác nhận dữ liệu trong hàng đợi đã được đẩy.
4. Gọi **shutdown()** trên provider do ứng dụng sở hữu để đóng processor và exporter.
5. Chỉ kết thúc tiến trình sau khi hoàn tất hoặc hết thời gian chờ đã định.

Không gọi **shutdown()** sau mỗi request. Provider và exporter là tài nguyên dùng chung của ứng dụng; chỉ shutdown một lần trong lifecycle kết thúc ứng dụng.

## 2. Vòng đời span trong Java

Một span cần được kết thúc ở mọi nhánh thực thi, kể cả khi thao tác phát sinh exception. Mẫu phổ biến là tạo span, đưa nó vào current context trong một Scope, rồi gọi **span.end()** trong khối **finally**.

~~~java
Span span = tracer.spanBuilder("orders.create").startSpan();

try (Scope scope = span.makeCurrent()) {
    validateOrder();
    reserveInventory();
    persistOrder();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

Đóng Scope và kết thúc span là hai việc riêng. Scope khôi phục current context trước đó trên thread; **span.end()** đánh dấu span hoàn tất. Không được giả định đóng Scope sẽ tự kết thúc span. Nếu bỏ **span.end()**, span có thể vẫn mở và không được processor export như một span hoàn chỉnh.

Nếu một span cha gọi các thao tác con, hãy giữ context của cha trong thời gian tạo span con. Span con nên được tạo trong scope phù hợp để quan hệ parent-child được ghi đúng. Không kết thúc span cha trước khi công việc con thực sự hoàn tất nếu muốn trace phản ánh đúng thời gian và quan hệ của thao tác.

### Span trong xử lý bất đồng bộ

Với executor, CompletableFuture hoặc callback, thread thực thi có thể khác thread nhận request. Current context không tự động được truyền qua mọi ranh giới bất đồng bộ. Hãy capture context khi submit công việc và wrap Runnable/Callable bằng OpenTelemetry Context:

~~~java
Context captured = Context.current();

executor.submit(captured.wrap(() -> {
    Span child = tracer.spanBuilder("inventory.reserve").startSpan();
    try (Scope scope = child.makeCurrent()) {
        reserveInventory();
    } catch (RuntimeException error) {
        child.recordException(error);
        child.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        child.end();
    }
}));
~~~

Đoạn ví dụ minh họa việc truyền context; xử lý exception và kiểu trả về cần điều chỉnh theo executor thực tế. Nếu công việc bất đồng bộ vẫn chạy khi ứng dụng bắt đầu shutdown, phải có cơ chế chờ hoặc hủy công việc rõ ràng. Flush exporter không thể tự hoàn tất một span mà code nghiệp vụ chưa gọi **end()**.

## 3. Kết nối OpenTelemetry Java SDK với Jaeger v2 qua OTLP

Jaeger v2 tiếp nhận trace qua OTLP. Với OTLP/gRPC, ứng dụng Java thường gửi tới cổng 4317; với OTLP/HTTP, endpoint thường dùng cổng 4318 và đường dẫn traces theo OTLP/HTTP. Trong Docker Compose hoặc Kubernetes, hãy dùng DNS/service name có thể truy cập từ ứng dụng thay cho localhost nếu Jaeger nằm trong container hoặc pod khác.

Ví dụ dưới đây tạo SDK provider thủ công, gắn BatchSpanProcessor và OTLP/gRPC exporter:

~~~java
OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint("http://localhost:4317")
    .build();

BatchSpanProcessor processor = BatchSpanProcessor.builder(exporter)
    .setScheduleDelay(500, TimeUnit.MILLISECONDS)
    .setMaxQueueSize(2048)
    .setMaxExportBatchSize(512)
    .setExporterTimeout(5, TimeUnit.SECONDS)
    .build();

Resource resource = Resource.getDefault().merge(
    Resource.builder()
        .put("service.name", "orders-java")
        .put("deployment.environment.name", "local")
        .build()
);

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    .addSpanProcessor(processor)
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .build();

Tracer tracer = openTelemetry.getTracer("orders-instrumentation");
~~~

Các import chính thuộc những package OpenTelemetry Java SDK và OTLP exporter, gồm io.opentelemetry.api.trace, io.opentelemetry.context, io.opentelemetry.sdk, io.opentelemetry.sdk.trace, io.opentelemetry.sdk.trace.export và io.opentelemetry.exporter.otlp. Dùng OpenTelemetry BOM để đồng bộ phiên bản các artifact SDK và exporter.

Giá trị endpoint ở ví dụ phù hợp khi Jaeger OTLP/gRPC được publish trên cùng máy. Nếu ứng dụng chạy trong container khác, thay localhost bằng DNS của Jaeger Service hoặc container. Khi dùng OTLP/HTTP, chọn exporter HTTP tương ứng và endpoint đúng dạng HTTP traces; không dùng exporter gRPC với cổng HTTP.

Tên service nên ổn định theo dịch vụ logic, ví dụ **orders-java**. Không đặt service.name bằng pod name hoặc process ID vì điều đó làm một dịch vụ bị tách thành nhiều service khi truy vấn dependency.

### Batch queue và nguy cơ mất span

BatchSpanProcessor có queue giới hạn. Khi tốc độ tạo span cao hơn tốc độ export trong thời gian dài, queue có thể đầy và span mới có thể bị drop. Các tham số như max queue size, max export batch size, schedule delay và exporter timeout ảnh hưởng tới bộ nhớ, độ trễ và khả năng thoát dữ liệu khi shutdown.

| Tham số | Tác động |
|---|---|
| Schedule delay | Khoảng chờ tối đa theo lịch trước khi worker gửi batch; giá trị nhỏ thường giảm độ trễ nhưng tăng số lần export |
| Max queue size | Số span tối đa có thể chờ; tăng giá trị cần thêm bộ nhớ |
| Max export batch size | Số span tối đa trong một lần export; phải phù hợp giới hạn receiver/proxy |
| Exporter timeout | Thời gian chờ một lần export; cần cân đối với timeout shutdown và độ trễ mạng |

Không tăng queue vô hạn để xử lý shutdown. Queue lớn làm tăng bộ nhớ và không giúp nếu Jaeger hoặc mạng đã ngừng hoạt động. Cần theo dõi log/metrics của SDK, exporter failure, queue pressure và thời gian export thực tế.

## 4. Flush và shutdown SDK provider một cách có kiểm soát

OpenTelemetry Java SDK cung cấp **forceFlush()** và **shutdown()** qua SdkTracerProvider. Kết quả là CompletableResultCode, cho phép chờ trong thời hạn và kiểm tra thao tác thành công hay thất bại.

~~~java
static void stopTelemetry(SdkTracerProvider tracerProvider) {
    CompletableResultCode flushResult = tracerProvider.forceFlush();
    flushResult.join(8, TimeUnit.SECONDS);

    if (!flushResult.isSuccess()) {
        System.err.println("OpenTelemetry forceFlush did not complete successfully");
    }

    CompletableResultCode shutdownResult = tracerProvider.shutdown();
    shutdownResult.join(8, TimeUnit.SECONDS);

    if (!shutdownResult.isSuccess()) {
        System.err.println("OpenTelemetry shutdown did not complete successfully");
    }
}
~~~

Đây là ví dụ minh họa cho provider do ứng dụng tự tạo và sở hữu. Trong hệ thống thật, nên dùng logger và metric thay cho System.err, đồng thời đặt timeout phù hợp với thời gian shutdown tổng thể. **shutdown()** cũng yêu cầu processor kết thúc và flush phần dữ liệu còn lại; gọi **forceFlush()** trước đó hữu ích khi muốn quan sát riêng kết quả flush hoặc chủ động đẩy batch trước khi đóng provider.

Luôn gọi shutdown kể cả khi forceFlush thất bại. Nếu backend tạm thời không sẵn sàng, shutdown có thể cũng không gửi hết được dữ liệu, nhưng vẫn cần giải phóng tài nguyên cục bộ và kết thúc lifecycle có kiểm soát. Ghi lại lỗi, trace ID của request cuối và tình trạng OTLP receiver để điều tra.

Không gọi shutdown trên provider mà ứng dụng không sở hữu. Ví dụ, nếu OpenTelemetry Java Agent hoặc framework starter quản lý SDK, lifecycle có thể đã được tích hợp sẵn. Tự tạo provider thứ hai hoặc đóng provider do agent quản lý có thể gây export trùng, mất telemetry hoặc làm hỏng các instrumentation khác. Hãy xác định rõ ai là chủ sở hữu SDK trước khi thêm hook.

## 5. Tích hợp với Spring và lifecycle của ứng dụng

Trong ứng dụng Spring, nên gắn shutdown vào lifecycle của ApplicationContext. Nếu ứng dụng tự tạo SdkTracerProvider, một bean có thể quản lý provider và đóng nó khi context dừng:

~~~java
@Component
public final class TelemetryLifecycle {
    private final SdkTracerProvider tracerProvider;

    public TelemetryLifecycle(SdkTracerProvider tracerProvider) {
        this.tracerProvider = tracerProvider;
    }

    @PreDestroy
    public void stop() {
        CompletableResultCode flush = tracerProvider.forceFlush();
        flush.join(8, TimeUnit.SECONDS);

        CompletableResultCode shutdown = tracerProvider.shutdown();
        shutdown.join(8, TimeUnit.SECONDS);
    }
}
~~~

Đoạn này chỉ phù hợp khi bean thực sự sở hữu provider và không có thành phần khác đóng nó. Trong ứng dụng dùng Spring Boot OpenTelemetry starter hoặc Java agent, hãy theo tài liệu lifecycle của phiên bản tích hợp đó; không thêm bean đóng một SDK dùng chung nếu starter/agent đã quản lý.

Với server Spring Boot, bật graceful shutdown để server ngừng nhận kết nối mới và chờ request đang xử lý trong thời gian giới hạn:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=20s
~~~

Thời gian chờ mỗi shutdown phase cần phù hợp với thời gian drain request và flush telemetry. Nếu phase kết thúc trước khi request cuối gọi **span.end()**, SDK không thể xuất span đó. Nếu phase quá dài, quá trình rollout có thể kéo dài và vượt thời gian Kubernetes cho phép.

Tránh tự gọi shutdown SDK ngay khi nhận một tín hiệu dừng nhưng server vẫn đang xử lý request. Hãy để framework hoàn tất bước drain trước, sau đó lifecycle bean mới flush/shutdown provider.

## 6. JVM shutdown hook và giới hạn của nó

Với một ứng dụng Java thuần không có framework lifecycle, có thể đăng ký shutdown hook để dọn dẹp provider do ứng dụng sở hữu:

~~~java
Runtime.getRuntime().addShutdownHook(
    new Thread(() -> stopTelemetry(tracerProvider), "otel-shutdown")
);
~~~

Shutdown hook thường chạy khi JVM nhận tín hiệu kết thúc có thể xử lý như SIGTERM hoặc khi ứng dụng gọi **System.exit()**. Tuy nhiên, hook không chạy khi tiến trình bị SIGKILL, máy mất điện, runtime bị crash nghiêm trọng hoặc container bị kết thúc ngay sau khi hết termination grace period.

Không đặt toàn bộ logic nghiệp vụ dài hoặc chờ vô hạn trong shutdown hook. Hook cần có timeout rõ ràng, không khởi tạo thêm request, không chờ thread pool đã bị đóng và không phụ thuộc vào dịch vụ có thể đã dừng. Đóng exporter phải là một trong các bước cuối cùng sau khi công việc tạo span đã dừng.

Nếu ứng dụng dùng Java agent, để agent quản lý provider của nó. Không đăng ký hook thứ hai để shutdown SDK của agent trừ khi tài liệu agent xác nhận API/lifecycle đó được hỗ trợ.

## 7. Thứ tự shutdown trong Kubernetes

Khi Pod bị xóa hoặc Deployment rollout, Kubernetes đánh dấu Pod đang kết thúc, thực hiện lifecycle hook nếu có và gửi SIGTERM tới tiến trình trong container. Sau khi hết **terminationGracePeriodSeconds**, container có thể bị SIGKILL. Vì vậy, thời gian flush phải nằm trong tổng ngân sách shutdown.

Ví dụ cấu hình Deployment:

~~~yaml
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: orders
          image: example/orders:1.0.0
          command: ["java", "-jar", "/app/orders.jar"]
~~~

Với Spring Boot, kết hợp graceful shutdown của server và timeout lifecycle phù hợp. Ngân sách 60 giây ở ví dụ chỉ là giá trị minh họa; cần đo thời gian drain request, đóng worker pool, forceFlush và shutdown trên workload thực tế. Tổng thời gian cần có khoảng dự phòng trước khi Kubernetes gửi SIGKILL.

Trình tự mong muốn:

1. Pod bắt đầu termination và ngừng nhận traffic mới qua readiness/endpoint routing.
2. Server chờ request đang xử lý hoàn tất; mỗi request đóng Scope và gọi **span.end()**.
3. Ứng dụng dừng producer/worker hoặc chờ các tác vụ nền đang chạy theo chính sách.
4. Lifecycle telemetry gọi forceFlush nếu cần, sau đó shutdown provider/exporter.
5. JVM thoát trước khi hết grace period.

Nếu container chạy qua shell wrapper, hãy bảo đảm shell chuyển tiếp tín hiệu tới JVM, chẳng hạn dùng **exec java -jar ...** trong script. Cấu hình command trực tiếp tới Java như ví dụ giúp JVM nhận SIGTERM rõ ràng hơn. Một tiến trình shell đứng PID 1 nhưng không forward signal có thể khiến hook Java không chạy như dự kiến.

**preStop** hook có thể được dùng cho bước drain riêng, nhưng thời gian chạy hook cũng bị tính vào termination grace period. Không thêm sleep cố định nếu chưa có lý do đo được; hãy kiểm tra thời gian cập nhật endpoint và hành vi load balancer trước.

## 8. Timeout phải khớp với nhau

Một cấu hình có thể thất bại dù từng thành phần đều hoạt động nếu timeout không tương thích. Ví dụ, exporter timeout 10 giây nhưng Kubernetes chỉ cho ứng dụng 5 giây để dừng thì shutdown có thể bị cắt trước khi export hoàn tất.

Hãy xác định các khoảng thời gian:

| Khoảng thời gian | Câu hỏi cần trả lời |
|---|---|
| Request drain | Request đang chạy tối đa bao lâu trước khi hoàn tất? |
| Background task drain | Có worker hoặc scheduled task đang tạo span không; chờ bao lâu? |
| Export timeout | Một lần gửi OTLP được phép chờ bao lâu? |
| Force flush | Tổng thời gian chờ queue được gửi là bao lâu? |
| SDK shutdown | Processor/exporter cần thêm bao lâu để dừng? |
| Container grace period | Kubernetes cho tiến trình bao nhiêu thời gian trước SIGKILL? |

Đặt timeout forceFlush và shutdown hữu hạn, phù hợp với thời gian grace còn lại. Không cộng máy móc mọi timeout vì một số thao tác có thể chạy tuần tự hoặc chồng lấn; hãy đo thời gian thực tế trong log và để khoảng dự phòng. Nếu exporter đang retry lâu, cần cân nhắc giảm retry/timeout trong giai đoạn shutdown hoặc chấp nhận một giới hạn dữ liệu có thể mất.

## 9. Xác minh span cuối cùng đã tới Jaeger

Một bài kiểm thử lifecycle nên có trace ID và tiêu chí quan sát được:

1. Khởi chạy Jaeger v2 với OTLP receiver, kiểm tra receiver hoạt động trên endpoint ứng dụng có thể truy cập.
2. Khởi chạy ứng dụng Java với một service.name cố định.
3. Gửi một request tạo trace có span gốc và ít nhất một span con.
4. Đảm bảo code kết thúc các span bằng **end()** trước khi ứng dụng dừng.
5. Gửi SIGTERM hoặc yêu cầu Spring ApplicationContext dừng theo cách graceful.
6. Thu log forceFlush/shutdown và mã kết quả của CompletableResultCode.
7. Mở Jaeger UI hoặc truy vấn theo trace ID sau khi ứng dụng đã dừng.
8. Kiểm tra số span, parent-child relationship, timestamp, status và attributes.

Nên chạy ít nhất hai kịch bản riêng:

| Kịch bản | Cách dừng | Kết quả cần quan sát |
|---|---|---|
| Graceful | SIGTERM hoặc dừng ApplicationContext đúng lifecycle | Span đã end được flush và có thể truy vấn sau khi ứng dụng dừng |
| Abrupt | SIGKILL hoặc kết thúc tiến trình không cho hook chạy | Có thể mất span còn trong queue; dùng làm đối chứng để hiểu giới hạn |

Không dùng kịch bản abrupt làm tiêu chí thành công cho lifecycle. Nó chứng minh giới hạn của tiến trình khi không có cơ hội dọn dẹp. Khi test graceful, ghi lại trace ID, thời gian request, thời điểm SIGTERM, thời gian flush, thời gian shutdown và thời điểm trace xuất hiện trong Jaeger.

Query UI có thể chưa hiển thị trace ngay tại thời điểm SDK forceFlush hoàn tất vì storage/index/query có độ trễ riêng. Phân biệt export hoàn tất với truy vấn đã sẵn sàng. Nếu không thấy trace, kiểm tra receiver/exporter logs và storage trước khi kết luận shutdown hook không chạy.

## 10. Chẩn đoán trace bị mất khi ứng dụng dừng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Request cuối không có span | Span chưa gọi end() hoặc exception bỏ qua finally | Kiểm tra code tạo span và tất cả nhánh thoát |
| Span đã end nhưng không tới Jaeger | Batch queue chưa flush hoặc exporter chưa shutdown | Kiểm tra lifecycle log, forceFlush và shutdown result |
| Chỉ mất một số span khi tải cao | Batch queue đầy, exporter chậm hoặc receiver từ chối | Kiểm tra queue/drop metrics, exporter failures và receiver errors |
| Trace mất khi rollout Kubernetes | Grace period ngắn, SIGKILL trước khi flush xong | Đối chiếu Pod events, termination timing và JVM logs |
| Hook không chạy | SIGKILL, crash hoặc shell không forward SIGTERM | Kiểm tra exit code, PID 1, container command và signal |
| Span con bị tách khỏi trace cha | Context không được truyền qua executor hoặc callback | Kiểm tra capture/wrap Context và scope |
| Trace có span nhưng thiếu span con | Công việc async chưa kết thúc khi parent hoặc SDK shutdown | Chờ task hoàn tất và end span trong finally |
| Flush thành công nhưng UI chưa thấy trace | Storage/index/query còn độ trễ hoặc truy vấn sai time range | Tìm theo trace ID, xem receiver/storage logs và mở rộng time range |
| Shutdown timeout | Exporter chờ backend hoặc retry vượt ngân sách | Đo export latency, timeout và grace period |

Khi điều tra, ghi lại:

- Service name, trace ID và span ID của request cuối.
- Thời điểm span bắt đầu/kết thúc và thời điểm ứng dụng nhận SIGTERM.
- BatchSpanProcessor queue/batch configuration và exporter endpoint.
- Kết quả forceFlush/shutdown và thời gian mỗi thao tác.
- JVM exit code, container termination reason và Kubernetes grace period.
- Jaeger receiver, exporter/storage log và thời điểm trace có thể truy vấn.

Không chỉ tăng termination grace period khi chưa xác định điểm nghẽn. Nếu span chưa end, tăng thời gian chờ không giúp. Nếu receiver/storage không khả dụng, flush có thể vẫn thất bại sau khi chờ lâu hơn. Hãy phân biệt lỗi vòng đời span, lỗi exporter và lỗi backend.

## 11. Checklist triển khai

Trước khi đưa Java service lên môi trường có rollout/restart thường xuyên, xác nhận:

- Tất cả span thủ công được kết thúc trong finally, kể cả khi có exception.
- Scope được đóng riêng và context được truyền đúng qua tác vụ bất đồng bộ.
- BatchSpanProcessor có queue, batch size, schedule delay và exporter timeout phù hợp.
- Endpoint OTLP trỏ tới Jaeger v2 đúng protocol, DNS, TLS và cổng.
- Ứng dụng có một chủ sở hữu rõ ràng cho SDK provider.
- Provider được forceFlush khi cần và shutdown đúng một lần trong lifecycle.
- Không đóng SDK do Java agent hoặc framework quản lý nếu ứng dụng không sở hữu nó.
- Server ngừng nhận traffic mới và chờ request/job đang chạy trước khi đóng exporter.
- JVM nhận SIGTERM; shell wrapper forward signal nếu có.
- Kubernetes grace period lớn hơn tổng thời gian drain, flush, shutdown và khoảng dự phòng.
- Log/metrics ghi nhận export failure, flush timeout và shutdown result.
- Kiểm thử graceful stop xác nhận trace cuối cùng truy vấn được trong Jaeger.

## 12. Kết luận

Để trace cuối cùng xuất hiện trong Jaeger v2, ứng dụng Java phải hoàn tất cả vòng đời span và vòng đời exporter. **span.end()** kết thúc thao tác và đưa span vào xử lý; **forceFlush()** đẩy dữ liệu đang chờ; **shutdown()** đóng provider, processor và exporter. Các thao tác này phải diễn ra sau khi server đã ngừng nhận request mới và công việc đang chạy đã hoàn tất.

Trong Kubernetes, SIGTERM và termination grace period quyết định ứng dụng có đủ thời gian drain, flush và shutdown hay không. Hãy quản lý SDK theo đúng chủ sở hữu, truyền context qua luồng bất đồng bộ, đặt timeout hữu hạn và xác minh bằng trace ID sau một lần dừng graceful. Cách làm này giúp phân biệt span chưa kết thúc, batch chưa được gửi, exporter gặp lỗi và dữ liệu đã tới backend nhưng chưa sẵn sàng truy vấn.
