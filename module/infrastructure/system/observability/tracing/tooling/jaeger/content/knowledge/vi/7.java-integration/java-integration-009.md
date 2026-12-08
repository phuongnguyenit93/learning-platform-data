# Bổ sung span nghiệp vụ có ý nghĩa bằng OpenTelemetry API

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này tập trung vào việc tạo span tại đúng ranh giới nghiệp vụ của ứng dụng Java. Jaeger v2 đóng vai trò backend truy vết: tiếp nhận trace qua OpenTelemetry Protocol (OTLP), chạy pipeline xử lý, lưu trữ và cung cấp khả năng truy vấn. OpenTelemetry API giúp mã Java mô tả điều gì đang xảy ra trong một giao dịch để trace thể hiện ý nghĩa nghiệp vụ, thay vì chỉ là chuỗi lời gọi kỹ thuật.

Sau bài này, bạn có thể chọn ranh giới span phù hợp, đặt tên và thuộc tính ổn định, ghi nhận sự kiện và lỗi, giữ quan hệ cha-con qua lời gọi đồng bộ hoặc bất đồng bộ, gửi trace tới Jaeger v2, rồi kiểm tra các dấu hiệu thường gặp khi trace bị thiếu hoặc bị đứt đoạn.

## 1. Vị trí của span Java trong kiến trúc Jaeger v2

Jaeger v2 được xây dựng trên nền OpenTelemetry Collector. Ở mức khái niệm, đường đi của trace gồm các lớp sau:

| Lớp | Trách nhiệm |
|---|---|
| Mã Java và OpenTelemetry API | Tạo span, đặt thuộc tính, ghi event và trạng thái cho thao tác nghiệp vụ |
| OpenTelemetry SDK hoặc Java agent | Quản lý tracer provider, context, sampling, xử lý theo lô và gửi dữ liệu |
| OTLP receiver của Jaeger v2 | Tiếp nhận trace qua gRPC hoặc HTTP khi giao thức tương ứng được bật |
| Pipeline Collector | Chạy processor như batch, memory limiter hoặc tail sampling nếu được cấu hình |
| Storage và query của Jaeger v2 | Lưu trace vào backend được cấu hình và phục vụ truy vấn, hiển thị |

Việc tạo span trong ứng dụng và việc lưu trace ở Jaeger là hai phần liên kết nhưng khác trách nhiệm. API có thể tạo ra span đúng, song người vận hành vẫn không thấy trace nếu SDK không export, endpoint OTLP sai, pipeline không nối receiver với exporter, hoặc storage gặp lỗi.

Một trace mô tả một hành trình xử lý. Trace gồm nhiều span; mỗi span đại diện cho một thao tác có thời điểm bắt đầu, kết thúc, ngữ cảnh, thuộc tính và có thể có event hoặc trạng thái lỗi. Quan hệ cha-con giúp người đọc nhận ra thao tác tổng thể đã gọi những bước nào và bước nào tiêu tốn thời gian.

Ví dụ một yêu cầu đặt hàng có thể tạo trace như sau:

~~~text
checkout.submit
├── checkout.validate
├── inventory.reserve
├── payment.authorize
└── order.persist
~~~

Các lời gọi HTTP hoặc truy vấn cơ sở dữ liệu có thể đã được Java agent hoặc thư viện được instrument tự động tạo span. Hãy kiểm tra trace thực tế trước khi tự tạo thêm span bao quanh cùng một thao tác, nếu không trace sẽ có các lớp span trùng lặp và khó đọc.

## 2. Chọn ranh giới nghiệp vụ trước khi viết mã

Một span hữu ích trả lời được câu hỏi: thao tác nào đang diễn ra, nó bắt đầu từ đâu, kết thúc khi nào và kết quả ra sao? Hãy bắt đầu từ luồng nghiệp vụ mà đội phát triển và vận hành cùng hiểu.

Với quy trình đặt hàng, có thể chọn:

- Span gốc **checkout.submit** bao trùm một lần tiếp nhận và xử lý yêu cầu đặt hàng.
- Span con **checkout.validate** đại diện cho bước kiểm tra quy tắc và dữ liệu đầu vào nếu bước này đủ quan trọng để phân tích độc lập.
- Span con **inventory.reserve** đại diện cho việc giữ hàng, đặc biệt khi gọi một dịch vụ khác.
- Span con **payment.authorize** đại diện cho yêu cầu ủy quyền thanh toán.
- Span con **order.persist** đại diện cho thao tác lưu đơn hàng nếu chưa có span cơ sở dữ liệu tự động phù hợp.

Không cần tạo span cho mọi hàm, câu lệnh hoặc getter. Một span cho từng dòng mã làm tăng lượng dữ liệu, khiến trace dài và làm người đọc mất trọng tâm. Nên tạo span khi thao tác có ranh giới thời gian rõ ràng, có ý nghĩa với luồng nghiệp vụ, có thể chậm hoặc thất bại độc lập, hoặc cần đối chiếu với một dịch vụ bên ngoài.

Tên span nên ổn định và mô tả thao tác. Dùng **payment.authorize** thay vì **payment.authorize.order-92831**; mã đơn hàng thuộc về thuộc tính nếu thật sự cần thiết và được chính sách dữ liệu cho phép. Tên động làm kết quả truy vấn khó nhóm và khó so sánh.

Cũng cần phân biệt ba loại dữ liệu:

- **Span** mô tả một thao tác có thời lượng.
- **Event** ghi một mốc xảy ra bên trong span, chẳng hạn **checkout.validation.completed** hoặc **retry.scheduled**.
- **Attribute** mô tả span hoặc event bằng các giá trị có cấu trúc, chẳng hạn kênh bán hàng, số mặt hàng hoặc kết quả xử lý.

Nếu một mốc không cần thời lượng riêng, event thường đủ. Nếu cần biết bước đó mất bao lâu hoặc muốn phân tích nó như một đơn vị độc lập, hãy cân nhắc tạo span con.

## 3. Chuẩn bị OpenTelemetry API cho ứng dụng Java

Ứng dụng cần OpenTelemetry API để biên dịch mã instrument thủ công. Khi ứng dụng tự quản lý SDK, cần thêm SDK và exporter OTLP tương ứng. Dùng OpenTelemetry BOM để giữ các thư viện cùng phiên bản:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-bom</artifactId>
      <version>${otel.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
  </dependency>

  <!-- Chỉ cần trong ứng dụng tự cấu hình OpenTelemetry SDK. -->
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
</dependencies>
~~~

Nếu ứng dụng dùng OpenTelemetry Java agent để tự động instrument và cấu hình SDK, ứng dụng thường chỉ cần API ở compile time cho phần instrument thủ công. Agent chịu trách nhiệm cung cấp SDK, exporter và các instrument tự động lúc chạy. Tránh khởi tạo thêm một SDK độc lập nếu kiến trúc hiện tại đã có agent quản lý SDK.

Trong ứng dụng tự cấu hình, hãy tạo một OpenTelemetry SDK duy nhất trong vòng đời ứng dụng, cấu hình OTLP exporter cùng batch span processor, đặt resource cho dịch vụ, rồi đóng tracer provider khi ứng dụng dừng. Không tạo SDK hoặc exporter mới cho từng request. Với ứng dụng dùng dependency injection, truyền đối tượng **OpenTelemetry** vào service và lấy **Tracer** một lần trong constructor.

Ví dụ lấy tracer:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Tracer;

public final class CheckoutService {
    private final Tracer tracer;

    public CheckoutService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.checkout",
            "1.0.0"
        );
    }
}
~~~

Tên instrumentation scope (**com.example.checkout**) nhận diện thư viện hoặc thành phần tạo telemetry. Nó khác với **service.name**, là tên dịch vụ ứng dụng được Jaeger dùng để nhóm các trace. Không dùng tên người dùng, mã request hoặc tên pod làm **service.name**.

## 4. Tạo span nghiệp vụ, ghi thuộc tính và xử lý lỗi

Đoạn mã sau minh họa một span bao quanh thao tác đặt hàng. Các kiểu **CheckoutCommand** và **Receipt** đại diện cho model của ứng dụng; phần xử lý nghiệp vụ được đặt trong **validateAndCreate**:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import java.util.Locale;

public final class CheckoutService {
    private final Tracer tracer;

    public CheckoutService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.checkout",
            "1.0.0"
        );
    }

    public Receipt checkout(CheckoutCommand command) {
        Span span = tracer.spanBuilder("checkout.submit")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute(
                "app.checkout.channel",
                safeChannel(command.channel())
            );
            span.setAttribute(
                "app.checkout.item_count",
                command.items().size()
            );

            Receipt receipt = validateAndCreate(command);

            span.setAttribute(
                "app.checkout.result",
                receipt.status()
            );
            span.addEvent("checkout.completed");
            return receipt;
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR, "checkout failed");
            throw exception;
        } finally {
            span.end();
        }
    }

    private String safeChannel(String channel) {
        // Chuẩn hóa về một tập giá trị hữu hạn do ứng dụng định nghĩa.
        return channel == null ? "unknown" : channel.toLowerCase(Locale.ROOT);
    }

    private Receipt validateAndCreate(CheckoutCommand command) {
        // Thực hiện quy tắc nghiệp vụ và tạo kết quả.
        throw new UnsupportedOperationException("Implement business logic");
    }
}
~~~

Các điểm quan trọng trong ví dụ:

1. **startSpan()** bắt đầu đo thời gian. Span chưa tự động trở thành context hiện hành chỉ vì đã được tạo.
2. **makeCurrent()** đặt span vào context hiện tại trong phạm vi **Scope**. Những span được tạo trong phạm vi này sẽ mặc định kế thừa span hiện tại làm cha.
3. **try-with-resources** đóng **Scope** kể cả khi có exception, nhờ vậy context của luồng được khôi phục.
4. **finally** luôn gọi **end()** để span có thời điểm kết thúc, kể cả khi thao tác thất bại.
5. **recordException()** ghi exception lên span; **setStatus(StatusCode.ERROR, ...)** đánh dấu thao tác thất bại. Nên ghi thông tin lỗi ngắn gọn, hữu ích và không chứa dữ liệu nhạy cảm.

Trong mã sản xuất, thay phần **UnsupportedOperationException** bằng logic nghiệp vụ thật và điều chỉnh kiểu dữ liệu theo model của ứng dụng. Không nuốt exception chỉ để trace trông có vẻ thành công. Nếu lỗi cần được trả về cho tầng gọi, hãy giữ nguyên hành vi lỗi của ứng dụng sau khi ghi telemetry.

### Tạo span con

Khi một bước nghiệp vụ cần đo riêng, tạo span con trong lúc span cha đang là context hiện tại:

~~~java
private InventoryResult reserveInventory(
    Tracer tracer,
    InventoryClient inventory,
    CheckoutCommand command
) {
    Span span = tracer.spanBuilder("inventory.reserve").startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute(
            "app.inventory.item_count",
            command.items().size()
        );

        InventoryResult result = inventory.reserve(command.items());
        span.setAttribute("app.inventory.reserved", result.success());
        return result;
    } catch (RuntimeException exception) {
        span.setStatus(
            StatusCode.ERROR,
            "inventory reservation failed"
        );
        throw exception;
    } finally {
        span.end();
    }
}
~~~

Nếu phương thức được gọi bên trong **checkout()** khi scope của span **checkout.submit** còn hiệu lực, **inventory.reserve** sẽ là span con. Trong ví dụ, span con đánh dấu trạng thái lỗi và ném lại exception; span cha có thể ghi exception một lần tại ranh giới xử lý tổng thể. Chọn một quy ước nhất quán để tránh lặp cùng một exception event trên nhiều span mà không đem lại thêm thông tin.

Span mặc định có **SpanKind.INTERNAL**, phù hợp cho thao tác nội bộ. Với thao tác gọi ra hệ thống khác, **SpanKind.CLIENT** mô tả phía gọi; phía nhận thường dùng **SpanKind.SERVER**. Các thư viện HTTP, RPC và database đã được instrument thường tạo những span này tự động, vì vậy hãy tận dụng chúng và chỉ bổ sung span nghiệp vụ ở lớp điều phối.

## 5. Đặt thuộc tính có giá trị phân tích

Thuộc tính nên giúp người vận hành lọc hoặc hiểu trace mà không cần đọc log riêng. Ví dụ:

| Thuộc tính gợi ý | Kiểu giá trị | Mục đích |
|---|---|---|
| **app.checkout.channel** | Chuỗi từ tập giá trị hữu hạn | So sánh luồng web, mobile hoặc cửa hàng |
| **app.checkout.item_count** | Số nguyên | Nhận biết đơn có nhiều mặt hàng |
| **app.checkout.result** | Chuỗi trạng thái đã chuẩn hóa | Phân tích kết quả nghiệp vụ |
| **app.inventory.reserved** | Boolean | Biết bước giữ hàng thành công hay không |
| **error.type** | Loại lỗi ổn định theo quy ước đang dùng | Phân nhóm lỗi kỹ thuật |

Ưu tiên quy ước ngữ nghĩa OpenTelemetry hiện hành cho thuộc tính HTTP, RPC, database và messaging. Dùng namespace riêng của ứng dụng, chẳng hạn **app.checkout.***, cho dữ liệu nghiệp vụ không có quy ước chung tương ứng. Không tự đặt lại thuộc tính chuẩn bằng tên gần giống nếu thư viện instrument đã phát ra thuộc tính đó.

Một số nguyên tắc giúp trace dễ truy vấn và an toàn:

- Tên span và các thuộc tính dùng để nhóm nên có tập giá trị hữu hạn. Không đưa ID đơn hàng, email, URL chứa mã định danh hoặc chuỗi tùy ý vào tên span.
- Chỉ thêm mã định danh nghiệp vụ vào thuộc tính khi có nhu cầu điều tra rõ ràng, chính sách dữ liệu cho phép và có kiểm soát quyền truy cập, thời hạn lưu trữ.
- Không ghi token, mật khẩu, khóa API, thông tin thanh toán, dữ liệu cá nhân hoặc nội dung request nhạy cảm vào span hay event.
- Không ghi cùng một thông tin vào mọi span nếu người đọc có thể lấy nó từ span cha hoặc resource.
- Dùng kiểu dữ liệu đúng: boolean cho cờ, số cho số lượng, chuỗi cho nhãn. Chuẩn hóa giá trị trước khi ghi.
- Chỉ ghi event tại các mốc có ích. Tránh biến event thành log từng bước hoặc ghi payload lớn.

Span có thể chứa thuộc tính độ phân giải cao, nhưng giá trị có độ phân giải cao vẫn làm tăng dung lượng lưu trữ và có thể làm lộ dữ liệu. Đặc biệt, đừng nhầm thuộc tính span với nhãn metric: mỗi loại telemetry có đặc tính và chi phí khác nhau.

## 6. Giữ context qua luồng bất đồng bộ

Quan hệ cha-con chỉ đúng khi context được truyền qua ranh giới thực thi. Với lời gọi đồng bộ, **makeCurrent()** thường đủ. Với executor, callback hoặc message queue, công việc có thể chạy trên thread khác; context gắn với thread cũ không tự xuất hiện ở thread mới nếu không được truyền.

Có thể chụp context hiện tại trước khi gửi công việc vào executor và bọc tác vụ bằng context đó:

~~~java
import io.opentelemetry.context.Context;

// Gọi khi span nghiệp vụ cha đang là context hiện tại.
Context capturedContext = Context.current();

executor.execute(capturedContext.wrap(() -> {
    processNextStep();
}));
~~~

Khi **processNextStep()** tạo span mới, span đó có thể kế thừa context đã chụp. Với các framework và thư viện đã hỗ trợ OpenTelemetry, ưu tiên cơ chế context propagation tích hợp sẵn để tránh bọc lặp.

Qua HTTP hoặc messaging, context thường được truyền bằng propagator, phổ biến là W3C Trace Context với header **traceparent** và có thể có **tracestate**. Hãy bảo đảm thành phần gửi inject context vào carrier và thành phần nhận extract context trước khi tạo span xử lý. Nếu một consumer xử lý batch chứa nhiều message thuộc các trace khác nhau, span xử lý batch có thể cần dùng span link để liên kết nhiều context nguồn thay vì ép tất cả thành một quan hệ cha-con giả tạo.

Khi trace bị tách thành nhiều trace độc lập tại ranh giới thread, queue hoặc RPC, hãy kiểm tra propagation trước khi thêm span thủ công. Thêm span không thể khôi phục quan hệ cha-con nếu trace context ban đầu đã mất.

## 7. Kết nối ứng dụng Java với Jaeger v2 qua OTLP

Để Java gửi trace đến Jaeger v2, cấu hình SDK hoặc Java agent trỏ tới địa chỉ OTLP receiver mà bản triển khai Jaeger v2 đang công bố. Ví dụ cấu hình cho OTLP/gRPC:

~~~bash
OTEL_SERVICE_NAME=checkout-service
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc.cluster.local:4317
~~~

Tên DNS ở ví dụ là minh họa cho Service Kubernetes trong namespace **observability**. Hãy thay bằng Service và cổng thực tế trong cụm. Jaeger v2 cần bật OTLP receiver tương ứng; cổng gRPC thường là **4317**, còn OTLP/HTTP thường là **4318** khi giao thức HTTP được cấu hình. Nếu dùng HTTP/protobuf, đặt protocol tương ứng và trỏ tới endpoint HTTP. Nếu cụm yêu cầu TLS hoặc xác thực, cấu hình chứng thư và thông tin xác thực theo môi trường triển khai.

Ở phía Jaeger v2, kiểm tra cấu hình Collector có receiver OTLP và pipeline trace sử dụng receiver đó. Pipeline phải nối qua các processor cần thiết tới exporter lưu trữ mà cấu hình Jaeger đang sử dụng. Các thành phần storage và query cũng phải tham chiếu đúng backend. Tên component và cấu hình storage cụ thể phụ thuộc bản phân phối và backend được triển khai; hãy kiểm tra cấu hình đang chạy thay vì giả định mọi cụm đều dùng cùng tên Service hoặc cùng loại storage.

Một cấu hình Kubernetes tối giản cho ứng dụng có thể truyền các biến môi trường như sau:

~~~yaml
env:
  - name: OTEL_SERVICE_NAME
    value: checkout-service
  - name: OTEL_TRACES_EXPORTER
    value: otlp
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: grpc
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://jaeger-collector.observability.svc.cluster.local:4317
~~~

Trong triển khai thực tế, cân nhắc đặt endpoint trong ConfigMap hoặc cấu hình theo môi trường, còn thông tin xác thực và khóa bí mật phải lấy từ Secret hoặc hệ thống quản lý bí mật. Mỗi dịch vụ nên có **service.name** ổn định giữa các pod; thông tin nhận diện instance như pod name hoặc container ID nên được biểu diễn bằng resource attribute phù hợp, không thay thế tên dịch vụ.

## 8. Sampling và ảnh hưởng đến span nghiệp vụ

Sampling quyết định trace nào được ghi nhận và gửi tiếp. Vì vậy, một span được tạo trong mã Java chưa chắc xuất hiện trong Jaeger.

**Head sampling** ra quyết định ở SDK khi trace bắt đầu. Cách này giảm dữ liệu và chi phí truyền ngay tại ứng dụng, nhưng có thể loại bỏ trace trước khi biết request có chậm hoặc thất bại hay không. Với SDK tự cấu hình, có thể dùng sampler theo tỷ lệ và giữ quyết định nhất quán theo trace, ví dụ:

~~~java
Sampler sampler = Sampler.parentBased(
    Sampler.traceIdRatioBased(0.10)
);
~~~

Đoạn trên minh họa tỷ lệ 10% cho trace gốc; quyết định của span con tuân theo quyết định của parent. API cấu hình sampler cần được áp dụng lên **SdkTracerProvider** trong lúc khởi tạo SDK. Nếu dùng Java agent, cấu hình sampler qua cơ chế cấu hình của agent và phiên bản đang triển khai.

**Tail sampling** ra quyết định ở Collector sau khi nhận span, có thể giữ lại trace có lỗi hoặc thời gian xử lý dài dù các trace bình thường được lấy mẫu ở tỷ lệ thấp hơn. Để tail sampling hoạt động đúng, Collector phải nhận đủ các span của một trace trong thời gian chờ quyết định. Khi chạy nhiều Collector, cần định tuyến theo trace ID tới cùng một điểm quyết định hoặc dùng kiến trúc phân phối phù hợp; nếu span của cùng trace bị chia sang nhiều Collector độc lập, quyết định có thể thiếu dữ liệu.

Không nên bật head sampling quá thấp ở SDK nếu mục tiêu là dùng tail sampling để chọn trace lỗi, vì span đã bị loại tại SDK sẽ không tới Collector. Bắt đầu với sampling đầy đủ trong môi trường phát triển để xác minh instrument và propagation; ở production, chọn chính sách dựa trên lưu lượng, dung lượng, yêu cầu điều tra và khả năng của Collector/storage. Theo dõi số span được tạo, số span được export, số span bị drop và lỗi exporter để phân biệt sampling có chủ đích với mất dữ liệu ngoài ý muốn.

## 9. Kiểm tra trace trong Jaeger

Sau khi triển khai, tạo một yêu cầu nghiệp vụ có thể lặp lại, chẳng hạn một đơn hàng thử nghiệm. Trong Jaeger UI, chọn đúng service theo **service.name**, đặt khoảng thời gian phù hợp và tìm trace tương ứng. Kiểm tra theo thứ tự:

1. Có trace cho yêu cầu vừa tạo hay không.
2. Span gốc có tên **checkout.submit** và thời lượng hợp lý hay không.
3. Các bước nghiệp vụ xuất hiện dưới dạng span con với quan hệ cha-con đúng hay không.
4. Các thuộc tính như channel, item count và result có giá trị đã chuẩn hóa hay không.
5. Span lỗi có status **ERROR** và exception event phù hợp hay không.
6. Các span HTTP/RPC hoặc database tự động instrument có liên kết với span nghiệp vụ hay không.
7. Tên service của các thành phần tham gia có nhất quán và giúp đọc được quan hệ giữa các dịch vụ hay không.

Service graph chỉ hữu ích khi các dịch vụ liên quan đều gửi telemetry với resource nhận diện dịch vụ đúng và context được truyền qua các lời gọi. Một span nghiệp vụ đơn lẻ không đủ để thể hiện quan hệ giữa nhiều service nếu các dịch vụ khác chưa được instrument hoặc không gửi trace.

## 10. Chẩn đoán khi trace hoặc span bị thiếu

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không thấy trace mới | SDK/agent chưa export, endpoint sai, DNS hoặc cổng không truy cập được | Kiểm tra cấu hình exporter, log khởi động ứng dụng, kết nối tới OTLP receiver và log Collector |
| Chỉ thấy một phần trace | Context không được truyền qua executor, queue hoặc RPC | Kiểm tra **Scope**, context wrapping, inject/extract propagator và header **traceparent** |
| Span có nhưng sai service | Resource thiếu hoặc đặt sai **service.name** | Kiểm tra resource của SDK/agent và biến **OTEL_SERVICE_NAME** |
| Chỉ trace lỗi hoặc một tỷ lệ nhỏ xuất hiện | Head sampler đang loại trace | Kiểm tra sampler của SDK/agent và quyết định sampling ở parent |
| Collector nhận dữ liệu nhưng Jaeger không truy vấn được | Processor drop dữ liệu, exporter lỗi hoặc storage/query tham chiếu sai backend | Kiểm tra pipeline trace, log exporter, health/metrics của Collector và cấu hình storage/query |
| Trace bị thiếu span khi dùng tail sampling | Span của cùng trace tới các Collector khác nhau hoặc thời gian chờ quá ngắn | Kiểm tra định tuyến theo trace ID, **decision_wait**, năng lực bộ nhớ và lưu lượng dự kiến |
| Export bị trễ hoặc mất khi tải cao | Batch/queue đầy, memory limiter kích hoạt, backend chậm hoặc lỗi mạng | Kiểm tra log và metrics của SDK/Collector, retry, queue, batch và dung lượng storage |
| Không thấy dữ liệu dù trace tồn tại | Khoảng thời gian truy vấn sai, đồng hồ lệch hoặc dữ liệu đã hết hạn lưu | Mở rộng time range, kiểm tra đồng bộ thời gian và retention của backend |

Hãy lần theo đường đi của dữ liệu từ ứng dụng tới backend. Trước hết xác nhận span đã được tạo và được SDK lấy mẫu; tiếp theo xác nhận exporter gửi OTLP; sau đó kiểm tra receiver, pipeline processor, exporter lưu trữ và query. Cách kiểm tra theo từng chặng giúp xác định trace bị loại có chủ đích, bị mất khi truyền hay đã lưu nhưng không được truy vấn đúng.

## 11. Quy trình triển khai an toàn

Có thể triển khai instrument theo từng luồng nghiệp vụ:

1. Chọn một thao tác quan trọng và xác định span gốc cùng các bước con thực sự cần đo.
2. Kiểm tra Java agent hoặc SDK hiện có, tránh khởi tạo hai tracer provider hoặc export cùng một thao tác nhiều lần.
3. Thêm span với tên ổn định, thuộc tính có kiểu rõ ràng và event tại các mốc hữu ích.
4. Bảo đảm **Scope** được đóng và span được **end()** trong mọi đường đi, kể cả exception.
5. Kiểm tra propagation qua thread, HTTP, RPC và messaging; dùng span link khi quan hệ nghiệp vụ là liên kết nhiều nguồn thay vì cha-con.
6. Gửi OTLP tới receiver của Jaeger v2 và xác nhận pipeline lưu trữ, query hoạt động.
7. Đối chiếu trace trong UI với log ứng dụng bằng trace ID nếu hệ thống log đã tích hợp trace context.
8. Đánh giá sampling, lưu lượng, dữ liệu nhạy cảm, dung lượng và retention trước khi mở rộng sang các luồng khác.

Một span tốt giúp trả lời câu hỏi vận hành cụ thể: bước nghiệp vụ nào chậm, dịch vụ nào gây lỗi, kết quả xử lý là gì và context có đi xuyên suốt các thành phần hay không. Khi thiết kế span theo câu hỏi đó, Jaeger v2 trở thành công cụ phân tích hành trình nghiệp vụ thay vì chỉ là nơi hiển thị các lời gọi kỹ thuật.

## 12. Checklist rà soát

- [ ] Tên span ổn định, mô tả thao tác nghiệp vụ và không chứa ID động.
- [ ] Span được tạo ở ranh giới có ý nghĩa; không instrument trùng với thư viện tự động.
- [ ] Thuộc tính có kiểu phù hợp, giá trị được chuẩn hóa và không chứa dữ liệu nhạy cảm.
- [ ] Span được kết thúc trong **finally**; scope được đóng bằng try-with-resources.
- [ ] Exception được ghi nhận và trạng thái lỗi phản ánh đúng kết quả kỹ thuật.
- [ ] Context được truyền qua thread, HTTP, RPC và messaging.
- [ ] **service.name** ổn định và OTLP endpoint trỏ tới receiver Jaeger v2 đang hoạt động.
- [ ] Pipeline Collector nối OTLP receiver với processor và storage exporter.
- [ ] Sampling không vô tình loại trace cần cho điều tra; tail sampling nhận đủ span theo trace.
- [ ] Trace đã được xác minh trong Jaeger UI từ span gốc tới các bước nghiệp vụ liên quan.
