# Đặt service.name và các thuộc tính tài nguyên cho ứng dụng Java

Jaeger nhóm trace theo dịch vụ phát sinh telemetry. Với ứng dụng Java, danh tính dịch vụ cần được khai báo trong OpenTelemetry Resource, đặc biệt là thuộc tính **service.name**. Khi thuộc tính này ổn định và nhất quán, người vận hành có thể tìm trace theo đúng dịch vụ, phân biệt các phiên bản triển khai và xác định instance nào phát ra span.

Resource được gắn vào TracerProvider và được dùng chung cho các span do provider đó tạo ra. Vì vậy, **service.name**, namespace, phiên bản và môi trường triển khai mô tả ứng dụng hoặc instance đang chạy; chúng không phải dữ liệu riêng của từng request. Các thuộc tính thay đổi theo thao tác như HTTP method, route, mã đơn hàng hoặc tên database nên được đặt trên span tương ứng.

Trong Jaeger v2, ứng dụng Java thường gửi trace qua OTLP tới receiver của Jaeger hoặc một OpenTelemetry Collector đứng trước Jaeger. Jaeger hiển thị service dựa trên Resource của span. Nếu Resource thiếu hoặc đặt sai **service.name**, trace có thể xuất hiện dưới một tên mặc định khó nhận diện, làm việc tìm kiếm và phân tích quan hệ dịch vụ trở nên khó khăn.

## 1. Phân biệt Resource, span attributes và instrumentation scope

OpenTelemetry chia metadata thành các phạm vi khác nhau:

- **Resource** mô tả thực thể phát telemetry: dịch vụ, instance, môi trường, container, máy chủ hoặc cụm Kubernetes.
- **Span attributes** mô tả một thao tác cụ thể: HTTP method, route, loại truy vấn, mã kết quả hoặc thuộc tính nghiệp vụ.
- **Instrumentation scope** nhận diện thư viện hoặc thành phần instrumentation tạo telemetry, thường gồm tên và phiên bản instrumentation.

Ví dụ, một dịch vụ checkout có ba replica. Cả ba replica đều có cùng **service.name=checkout**, nhưng mỗi replica có **service.instance.id** riêng. Một span của request có thể mang **http.request.method=POST** và **url.route=/checkout**; các giá trị này thay đổi theo thao tác nên thuộc span, không thuộc Resource.

| Thuộc tính | Phạm vi | Ví dụ | Ý nghĩa |
| --- | --- | --- | --- |
| **service.name** | Resource | checkout | Tên logic ổn định của dịch vụ |
| **service.namespace** | Resource | commerce | Nhóm hoặc miền chứa dịch vụ |
| **service.instance.id** | Resource | pod UID hoặc UUID | Định danh một instance cụ thể |
| **service.version** | Resource | 2.4.1 | Phiên bản ứng dụng đang chạy |
| **deployment.environment.name** | Resource | production | Môi trường triển khai |
| **http.request.method** | Span | POST | Phương thức HTTP của request |
| **url.route** | Span | /checkout | Route được xử lý |
| **db.system.name** | Span | postgresql | Hệ quản trị database của thao tác |

Không đặt tên Pod, hostname hoặc ID container vào **service.name**. Nếu mỗi replica có một service name khác nhau, Jaeger sẽ hiển thị một dịch vụ logic thành nhiều service riêng biệt. Hãy giữ tên dịch vụ ổn định và dùng **service.instance.id** để phân biệt từng instance.

## 2. Chọn bộ thuộc tính Resource phù hợp

Các thuộc tính Resource nên phản ánh danh tính và nơi chạy của ứng dụng. Bộ thuộc tính cơ bản thường gồm:

- **service.name**: bắt buộc nên được đặt rõ ràng; dùng tên ngắn, ổn định, dễ nhận diện, ví dụ **checkout** hoặc **inventory**.
- **service.namespace**: nhóm các dịch vụ có liên quan, ví dụ **commerce** hoặc **payments**. Kết hợp namespace và name giúp phân biệt các dịch vụ trùng tên ở những miền khác nhau.
- **service.instance.id**: duy nhất cho từng instance trong cùng một dịch vụ. Dùng Pod UID, container instance ID hoặc UUID được tạo khi tiến trình khởi động.
- **service.version**: phiên bản ứng dụng hoặc bản build được triển khai. Không dùng giá trị này để thay cho tên dịch vụ.
- **deployment.environment.name**: môi trường như **development**, **staging** hoặc **production**.

Nếu chạy trên Kubernetes, có thể bổ sung **k8s.namespace.name**, **k8s.pod.name**, **k8s.deployment.name** và **k8s.container.name**. Nếu chạy trên hạ tầng cloud, các thuộc tính như **cloud.provider**, **cloud.region** và **cloud.availability_zone** giúp phân tích vị trí phát sinh lỗi.

Chỉ thêm thuộc tính có ích cho truy vấn hoặc chẩn đoán. Không đưa email, số điện thoại, access token, session ID hoặc dữ liệu cá nhân vào Resource. Resource được lặp lại trên nhiều span và có thể được lưu trong thời gian dài; thêm dữ liệu có độ biến thiên cao cũng làm tăng kích thước và số lượng chuỗi giá trị trong backend.

## 3. Cấu hình nhanh bằng OpenTelemetry Java Agent

Với ứng dụng Java đã đóng gói thành JAR, cách nhanh nhất để bắt đầu là gắn OpenTelemetry Java Agent vào lệnh khởi chạy. Agent tự động instrument các thư viện được hỗ trợ và cấu hình Resource từ biến môi trường hoặc system properties.

Các biến quan trọng:

| Biến môi trường | Mục đích |
| --- | --- |
| **OTEL_SERVICE_NAME** | Đặt giá trị service.name |
| **OTEL_RESOURCE_ATTRIBUTES** | Khai báo các Resource attributes bổ sung |
| **OTEL_EXPORTER_OTLP_ENDPOINT** | Endpoint OTLP chung |
| **OTEL_EXPORTER_OTLP_PROTOCOL** | Giao thức xuất, ví dụ grpc hoặc http/protobuf |

Ví dụ chạy ứng dụng trên máy phát triển, gửi OTLP/gRPC tới Jaeger v2 đang chạy cục bộ:

~~~bash
OTEL_SERVICE_NAME=checkout \
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.4.1,deployment.environment.name=development \
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317 \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
java -javaagent:opentelemetry-javaagent.jar -jar checkout.jar
~~~

Trên Windows PowerShell, thiết lập biến môi trường trước khi chạy:

~~~powershell
$env:OTEL_SERVICE_NAME = "checkout"
$env:OTEL_RESOURCE_ATTRIBUTES = "service.namespace=commerce,service.version=2.4.1,deployment.environment.name=development"
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4317"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "grpc"
java -javaagent:opentelemetry-javaagent.jar -jar checkout.jar
~~~

Trong ví dụ, **OTEL_SERVICE_NAME** đặt tên logic là checkout; các thuộc tính còn lại bổ sung namespace, version và môi trường. Endpoint **localhost:4317** phù hợp khi Jaeger publish cổng gRPC trên chính máy host. Nếu ứng dụng chạy trong Docker hoặc Kubernetes, hãy dùng DNS Service và cổng nội bộ có thể truy cập từ workload đó, ví dụ **jaeger:4317** trong mạng Compose.

Khi cả **OTEL_SERVICE_NAME** và **service.name** trong **OTEL_RESOURCE_ATTRIBUTES** cùng được khai báo, **OTEL_SERVICE_NAME** có độ ưu tiên cao hơn. Để tránh cấu hình gây nhầm lẫn, nên đặt tên dịch vụ tại một nơi rõ ràng và chỉ dùng **OTEL_RESOURCE_ATTRIBUTES** cho các thuộc tính Resource bổ sung.

## 4. Khai báo Resource attributes trong Java SDK

Nếu ứng dụng tự khởi tạo OpenTelemetry SDK thay vì dùng Java Agent, hãy tạo Resource một lần khi khởi tạo TracerProvider. Ví dụ Maven dưới đây dùng BOM để các thư viện OpenTelemetry có cùng phiên bản:

~~~xml
<properties>
    <otel.version>1.50.0</otel.version>
</properties>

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

Chọn một phiên bản OpenTelemetry Java ổn định và đồng bộ BOM với các dependency trong dự án. Phiên bản minh họa có thể được cập nhật theo chính sách dependency của ứng dụng.

Ví dụ Java tạo Resource và cấu hình OTLP/gRPC exporter:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import io.opentelemetry.api.common.Attributes;

import java.time.Duration;
import java.util.UUID;

public final class Telemetry {
    private static final String SERVICE_NAME = "checkout";

    public static SdkTracerProvider createTracerProvider() {
        String instanceId = System.getenv()
            .getOrDefault("SERVICE_INSTANCE_ID", UUID.randomUUID().toString());

        Resource applicationResource = Resource.create(
            Attributes.builder()
                .put(AttributeKey.stringKey("service.name"), SERVICE_NAME)
                .put(AttributeKey.stringKey("service.namespace"), "commerce")
                .put(AttributeKey.stringKey("service.instance.id"), instanceId)
                .put(AttributeKey.stringKey("service.version"), "2.4.1")
                .put(AttributeKey.stringKey("deployment.environment.name"), "development")
                .build()
        );

        Resource resource = Resource.getDefault().merge(applicationResource);

        OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
            .setEndpoint("http://localhost:4317")
            .setTimeout(Duration.ofSeconds(10))
            .build();

        return SdkTracerProvider.builder()
            .setResource(resource)
            .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
            .build();
    }

    public static void main(String[] args) {
        SdkTracerProvider tracerProvider = createTracerProvider();
        OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .build();

        Runtime.getRuntime().addShutdownHook(
            new Thread(tracerProvider::close)
        );

        Tracer tracer = openTelemetry.getTracer("com.example.checkout");
        Span span = tracer.spanBuilder("checkout.process").startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.channel", "web");
            span.setAttribute("order.type", "standard");

            Span paymentSpan = tracer.spanBuilder("payment.authorize").startSpan();
            try (Scope paymentScope = paymentSpan.makeCurrent()) {
                paymentSpan.setAttribute("payment.provider", "example-gateway");
            } finally {
                paymentSpan.end();
            }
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

Điểm quan trọng trong ví dụ:

1. **Resource.getDefault()** giữ lại các thuộc tính mặc định mà SDK phát hiện được, chẳng hạn thông tin process hoặc host tùy môi trường.
2. **merge(applicationResource)** thêm metadata của dịch vụ. Khi hai Resource có cùng khóa, giá trị từ Resource được merge vào sẽ được ưu tiên; vì vậy giá trị ứng dụng có thể ghi đè giá trị mặc định.
3. **setResource(resource)** gắn Resource vào TracerProvider. Tất cả span do provider này tạo ra sẽ mang cùng Resource.
4. **BatchSpanProcessor** gom span trước khi gửi tới Jaeger qua OTLP/gRPC. Khi tiến trình kết thúc, shutdown hook đóng provider để flush dữ liệu còn trong hàng đợi.
5. **getTracer("com.example.checkout")** đặt instrumentation scope. Tên scope giúp nhận diện instrumentation, không thay thế **service.name**.

Đoạn code minh họa việc tạo SDK thủ công. Nếu ứng dụng đã dùng Java Agent hoặc Spring Boot Starter tự cấu hình OpenTelemetry, không tạo thêm một TracerProvider độc lập cho cùng luồng instrumentation. Nhiều provider hoặc nhiều SDK cùng xuất telemetry có thể tạo trace trùng, thiếu context hoặc cấu hình Resource không nhất quán.

## 5. Phân biệt tên dịch vụ và tên instrumentation

Tên truyền vào **openTelemetry.getTracer(...)** là instrumentation scope name. Nó thường là tên package hoặc module tạo telemetry, ví dụ **com.example.checkout**. Tên này giúp xác định thư viện instrumentation đã tạo span.

**service.name** lại nhận diện dịch vụ đang chạy, ví dụ **checkout**. Một ứng dụng có thể có nhiều instrumentation scope nhưng cùng một service.name. Tương tự, nhiều service instance có thể dùng cùng service.name nhưng mỗi instance có service.instance.id riêng.

| Giá trị | Ví dụ | Có thay thế service.name không? |
| --- | --- | --- |
| Service name | checkout | Đây là tên dịch vụ cần dùng để lọc service trong Jaeger |
| Instrumentation scope | com.example.checkout | Không |
| Service version | 2.4.1 | Không |
| Service instance ID | pod UID hoặc UUID | Không |
| Span name | checkout.process | Không |

Tránh dùng một tên span hoặc tên package làm tên service. Điều đó khiến người vận hành khó nhận diện ranh giới dịch vụ khi hệ thống có nhiều module hoặc nhiều thư viện instrumentation.

## 6. Đặt Resource theo môi trường triển khai

Resource cần giữ ổn định trong một tiến trình. Những giá trị như service name, version, namespace và environment nên được cấp khi ứng dụng khởi động. Không thay đổi chúng theo từng request.

Ví dụ cấu hình cho ba môi trường:

| Môi trường | service.name | service.namespace | deployment.environment.name | service.version |
| --- | --- | --- | --- | --- |
| Local | checkout | commerce | development | 2.4.1-SNAPSHOT |
| Staging | checkout | commerce | staging | 2.4.1-rc2 |
| Production | checkout | commerce | production | 2.4.1 |

Giữ **service.name** giống nhau giữa các môi trường để tên dịch vụ phản ánh cùng một thành phần logic. Dùng **deployment.environment.name** để phân biệt nơi triển khai. Nếu muốn phân tách truy vấn theo môi trường, có thể lọc theo Resource attribute đó trong UI hoặc hệ thống phân tích hỗ trợ.

Không gắn hostname, Pod name hoặc namespace môi trường vào service.name để tạo tên như **checkout-prod-pod-123**. Cách đặt tên này làm danh sách service tăng theo số replica và khiến so sánh giữa môi trường hoặc phiên bản trở nên khó khăn.

## 7. Gắn metadata Kubernetes vào ứng dụng Java

Trong Kubernetes, Downward API có thể cung cấp metadata của Pod cho container. Những giá trị này có thể được ghép vào **OTEL_RESOURCE_ATTRIBUTES** khi chạy Java Agent hoặc được đọc để tạo Resource khi khởi tạo SDK thủ công.

Ví dụ phần env trong Pod template:

~~~yaml
env:
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: OTEL_SERVICE_NAME
    value: checkout
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: "service.namespace=commerce,service.version=2.4.1,deployment.environment.name=production,service.instance.id=$(POD_UID),k8s.pod.name=$(POD_NAME),k8s.namespace.name=$(POD_NAMESPACE)"
~~~

Các biến POD_UID, POD_NAME và POD_NAMESPACE được khai báo trước để Kubernetes có thể mở rộng chúng trong giá trị OTEL_RESOURCE_ATTRIBUTES. Pod UID thích hợp làm service.instance.id vì nó phân biệt vòng đời của từng Pod; tên Pod có thể được tái sử dụng sau khi Pod cũ bị xóa.

Khi dùng Java Agent, các biến OTEL được đọc lúc agent khởi tạo. Khi dùng SDK thủ công, hãy đọc metadata từ environment hoặc cấu hình ứng dụng và đưa vào Resource trước khi xây dựng TracerProvider. Không giả định rằng mọi thuộc tính Kubernetes tự xuất hiện trong Resource chỉ vì ứng dụng chạy trong Pod; việc phát hiện phụ thuộc resource detector hoặc cách cấp metadata đã cấu hình.

Với hệ thống có nhiều workload, có thể để OpenTelemetry Collector bổ sung metadata Kubernetes bằng Kubernetes Attributes Processor. Cách này giúp tập trung việc làm giàu telemetry ở tầng collector, nhưng cần cấu hình quyền RBAC và cache metadata phù hợp. Tránh đồng thời ghi các giá trị khác nhau cho cùng một khóa ở ứng dụng và collector mà không xác định rõ quy tắc ưu tiên.

## 8. Kiểm tra Resource trong Jaeger

Sau khi khởi chạy ứng dụng Java với Jaeger hoặc Collector endpoint hợp lệ, tạo một số request rồi kiểm tra:

1. Mở Jaeger UI và chọn service **checkout**.
2. Chọn khoảng thời gian có request vừa phát sinh và tìm trace.
3. Mở một trace, chọn span gốc và kiểm tra phần Resource hoặc các thuộc tính được hiển thị cùng span.
4. Xác nhận **service.name**, **service.namespace**, **service.version** và **deployment.environment.name** có giá trị mong đợi.
5. Nếu có nhiều replica, so sánh **service.instance.id** để phân biệt span phát ra từ từng instance.
6. Mở span con **payment.authorize** và xác nhận Resource của nó vẫn giống span gốc, trong khi span attributes có thể khác nhau.

Resource được lưu cùng span. Khi nhiều span thuộc cùng một trace được tạo bởi cùng một TracerProvider, chúng thường mang cùng Resource. Nếu các span trong một trace đến từ nhiều dịch vụ khác nhau, mỗi nhóm span có thể có Resource khác nhau; đây là điều bình thường trong trace phân tán.

## 9. Chẩn đoán khi Jaeger hiển thị sai tên service

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Jaeger hiển thị **unknown_service** hoặc tên mặc định | Thiếu service.name trong Resource hoặc cấu hình agent không được nạp | Kiểm tra OTEL_SERVICE_NAME, system properties hoặc cấu hình SDK |
| Nhiều service có tên giống nhau | Nhiều ứng dụng dùng chung một service.name | Đặt tên theo ranh giới dịch vụ logic và dùng service.namespace nếu cần phân nhóm |
| Mỗi Pod xuất hiện như một service riêng | Pod name hoặc instance ID được dùng làm service.name | Đặt service.name ổn định, chuyển Pod UID sang service.instance.id |
| Thiếu service.version | Chưa khai báo Resource attribute hoặc cấu hình không được truyền tới provider | Kiểm tra OTEL_RESOURCE_ATTRIBUTES hoặc Resource builder |
| Thuộc tính môi trường không đúng | Biến môi trường của workload không được cấp hoặc sai tên khóa | Kiểm tra Pod spec, môi trường tiến trình và tên deployment.environment.name |
| Span từ cùng ứng dụng có Resource khác nhau | Có nhiều TracerProvider hoặc SDK được khởi tạo với cấu hình khác nhau | Kiểm tra vòng đời SDK, Java Agent và các thư viện tự cấu hình |
| Trace xuất hiện ở Jaeger nhưng service không nằm trong danh sách mong đợi | Resource thiếu service.name hoặc pipeline sửa/xóa thuộc tính | So sánh Resource tại ứng dụng, collector và dữ liệu trong UI |

Khi dùng Java Agent, kiểm tra agent có thực sự được nạp bằng cách xem log khởi động. Xác nhận đúng file agent trong tham số **-javaagent**, biến OTEL có mặt trong tiến trình và endpoint exporter có thể truy cập. Khi dùng SDK thủ công, xác nhận đúng provider đã được đăng ký và tracer được lấy từ cùng OpenTelemetry instance.

Nếu Collector có processor chỉnh sửa Resource, kiểm tra cấu hình processor và thứ tự pipeline. Một processor có thể xóa, đổi hoặc ghi đè thuộc tính; khi đó Jaeger chỉ hiển thị kết quả sau xử lý. Đừng chỉ kiểm tra Java application nếu dữ liệu đã bị biến đổi ở một chặng trung gian.

## 10. Bài thực hành

Tạo một ứng dụng Java nhỏ có một span gốc **checkout.process** và một span con **payment.authorize**. Khởi chạy Jaeger v2 ở chế độ all-in-one hoặc một OpenTelemetry Collector chuyển trace tới Jaeger.

Thực hiện các bước:

1. Chạy ứng dụng với Java Agent và đặt **OTEL_SERVICE_NAME=checkout**.
2. Đặt **OTEL_RESOURCE_ATTRIBUTES** gồm namespace, version và deployment environment.
3. Gửi request tạo trace và tìm service checkout trong Jaeger UI.
4. Chạy hai instance ứng dụng với cùng service.name nhưng hai service.instance.id khác nhau. Xác nhận Jaeger vẫn nhóm trace dưới một service logic.
5. Thay service.name thành một giá trị khác rồi gửi request mới. Quan sát service mới xuất hiện.
6. Chạy ứng dụng trong Kubernetes và cấp Pod UID, Pod name cùng namespace qua Downward API. Kiểm tra các thuộc tính tương ứng trên trace.
7. Nếu có Collector, thêm bước xử lý Resource trong pipeline rồi so sánh metadata trước và sau khi đi qua Collector.

Kết quả mong đợi là người học giải thích được vì sao service.name thuộc Resource, phân biệt service name với instrumentation scope và span name, biết cách cấp metadata qua Java Agent hoặc SDK, và có thể dùng Jaeger UI để xác minh danh tính dịch vụ cùng instance đang phát telemetry.

## 11. Tài liệu tham khảo

- [OpenTelemetry – Resource SDK](https://opentelemetry.io/docs/specs/otel/resource/sdk/): cách tạo, phát hiện và kết hợp Resource.
- [OpenTelemetry – Resource semantic conventions](https://opentelemetry.io/docs/specs/semconv/resource/): thuộc tính service, deployment, host, container và Kubernetes.
- [OpenTelemetry Java – Getting Started](https://opentelemetry.io/docs/languages/java/getting-started/): cấu hình Java Agent và SDK.
- [OpenTelemetry Java – Instrumentation](https://opentelemetry.io/docs/languages/java/instrumentation/): tạo tracer, span và quản lý SDK.
- [OpenTelemetry Environment Variable Specification](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/): OTEL_SERVICE_NAME, OTEL_RESOURCE_ATTRIBUTES và cấu hình exporter.
- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): nhận trace OTLP và truy vấn service trong Jaeger UI.
- [Kubernetes – Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/): cấp metadata Pod cho container qua environment hoặc volume.
