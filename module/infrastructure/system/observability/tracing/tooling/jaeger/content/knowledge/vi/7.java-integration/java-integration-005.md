# Thiết lập OpenTelemetry Spring Boot starter trong trường hợp phù hợp

OpenTelemetry Spring Boot starter tích hợp OpenTelemetry SDK và các instrumentation tương thích vào ứng dụng Spring Boot thông qua cơ chế auto-configuration. Sau khi thêm dependency và cấu hình OTLP exporter, ứng dụng có thể tạo span cho các request được hỗ trợ, truyền trace context qua các client đã instrument và gửi trace tới Jaeger v2.

Starter hữu ích khi cần cấu hình OpenTelemetry ngay trong ứng dụng Spring Boot, đặc biệt với native image, yêu cầu giảm overhead lúc khởi động hoặc môi trường đã dùng một Java monitoring agent khác. Tuy nhiên, starter không phải lựa chọn mặc định cho mọi ứng dụng Java. Tài liệu OpenTelemetry khuyến nghị Java agent cho phần lớn ứng dụng Spring Boot vì agent có phạm vi instrumentation tự động rộng hơn. [OpenTelemetry — Spring Boot starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/).

Bài học này trình bày cách đánh giá trường hợp sử dụng, thêm dependency, cấu hình Resource và OTLP, mở rộng span nghiệp vụ, kết nối Jaeger v2 và kiểm tra dữ liệu sau khi triển khai.

## 1. Hiểu vai trò của Spring Boot starter trong kiến trúc Jaeger

Starter chạy bên trong ứng dụng. Nó khởi tạo OpenTelemetry SDK, đăng ký instrumentation phù hợp với Spring và các thư viện được hỗ trợ, tạo span rồi export dữ liệu qua OTLP. Jaeger v2 tiếp nhận dữ liệu qua OTLP receiver, chạy traces pipeline, ghi span vào storage và phục vụ truy vấn qua Jaeger UI.

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["Spring Boot application"]
    subgraph APP["Ứng dụng Java"]
        C["OpenTelemetry Spring Boot starter"]
        D["Instrumentation và custom spans"]
        E["OpenTelemetry SDK"]
        C --> D --> E
    end
    B --> C
    E -->|"OTLP HTTP hoặc gRPC"| J
    subgraph J["Jaeger v2"]
        R["OTLP receiver"]
        P["Traces pipeline"]
        S[("Storage backend")]
        Q["Query API"]
        UI["Jaeger UI"]
        R --> P --> S --> Q --> UI
    end
~~~

Các trách nhiệm được chia như sau:

- **Spring Boot starter:** khởi tạo SDK, tự động instrument một số thành phần Spring và thư viện được hỗ trợ, cung cấp API để tạo span tùy chỉnh.
- **OpenTelemetry SDK:** quản lý Resource, context propagation, sampling, span processor và exporter.
- **OTLP exporter:** gửi span ra endpoint được cấu hình.
- **Jaeger v2:** tiếp nhận, xử lý, lưu trữ và truy vấn trace.
- **OpenTelemetry Collector (nếu có):** đứng giữa ứng dụng và Jaeger để gom batch, retry, làm giàu metadata, sampling hoặc định tuyến.

Starter không tự tạo trace cho mọi đoạn code. Nó chỉ instrument các framework, client và thư viện có instrumentation tương ứng. Với logic nghiệp vụ riêng, có thể dùng annotation hoặc OpenTelemetry API để tạo span bổ sung.

## 2. Khi nào nên chọn starter?

OpenTelemetry có hai hướng phổ biến để instrument Spring Boot: Java agent và Spring Boot starter.

| Tiêu chí | OpenTelemetry Java agent | OpenTelemetry Spring Boot starter |
|---|---|---|
| Cách tích hợp | Gắn agent vào JVM khi chạy | Thêm dependency vào ứng dụng |
| Instrumentation có sẵn | Phạm vi rộng hơn, nhiều thư viện được instrument tự động | Tập trung vào Spring Boot và các instrumentation được starter tích hợp |
| Thay đổi mã nguồn | Thường không cần sửa mã ứng dụng | Có thể thêm annotation hoặc API cho span nghiệp vụ |
| Cấu hình | JVM properties, biến môi trường hoặc file cấu hình agent | application.properties, application.yaml, biến môi trường hoặc cấu hình lập trình |
| Native image | Java agent không phù hợp với một số ứng dụng native image | Có thể dùng với Spring Boot native image |
| Overhead khởi động | Có thể vượt ngân sách khởi động của ứng dụng | Có thể phù hợp hơn khi cần giảm overhead của agent |
| Agent khác trong JVM | Có thể xung đột với Java monitoring agent khác | Có thể là phương án khi môi trường đã dùng agent khác |
| Trường hợp phù hợp | Muốn instrument nhiều thư viện với ít thay đổi ứng dụng | Cần cấu hình trong Spring, native image hoặc kiểm soát tích hợp ở cấp ứng dụng |

Tài liệu OpenTelemetry nêu rõ Java agent là lựa chọn mặc định cho phần lớn ứng dụng Spring Boot vì có nhiều instrumentation tự động hơn. Starter phù hợp khi chạy native image, overhead khởi động của Java agent vượt yêu cầu, có một Java monitoring agent khác hoặc cần quản lý cấu hình bằng file Spring. Starter cũng hỗ trợ cấu hình khai báo theo schema OpenTelemetry trong application.yaml; tính năng này được đánh dấu experimental trong tài liệu hiện hành. [Hướng dẫn lựa chọn Spring Boot instrumentation](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/).

Nên chọn starter khi các điều kiện sau đúng:

- Ứng dụng được xây dựng bằng Spring Boot và phiên bản Spring Boot nằm trong phạm vi tương thích của starter.
- Nhóm phát triển muốn quản lý dependency và cấu hình telemetry cùng vòng đời ứng dụng.
- Cần tự instrument thêm các operation nghiệp vụ bằng annotation hoặc API.
- Native image hoặc yêu cầu khởi động khiến việc gắn Java agent không phù hợp.
- Phạm vi instrumentation mà starter hỗ trợ đáp ứng nhu cầu của ứng dụng.

Nếu cần tự động instrument nhiều thư viện Java ngoài phạm vi starter, hãy kiểm tra danh sách instrumentation trước khi quyết định. Có thể dùng Java agent hoặc kết hợp starter với các instrumentation dependency bổ sung, nhưng cần tránh tạo hai SDK hay hai bộ instrumentation cùng ghi span cho một operation.

## 3. Kiểm tra tương thích và quản lý phiên bản

Tài liệu OpenTelemetry Spring Boot starter hiện liệt kê khả năng tương thích với Spring Boot 2.6+ và 3.1+, bao gồm Spring Boot native image. Hãy kiểm tra tài liệu và dependency metadata của phiên bản starter cụ thể trước khi đưa vào ứng dụng, nhất là khi nâng cấp major version Spring Boot. [Getting started — OpenTelemetry Spring Boot starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/getting-started/).

Starter được phát hành dưới artifact:

- Group: **io.opentelemetry.instrumentation**
- Artifact: **opentelemetry-spring-boot-starter**

Cần import OpenTelemetry Instrumentation BOM để đồng bộ phiên bản starter và các dependency OpenTelemetry đi kèm. Tài liệu chính thức tại thời điểm biên soạn dùng BOM **2.34.0**; hãy kiểm tra Maven Central và compatibility notes khi nâng cấp.

### 3.1. Thêm dependency bằng Maven

Trong pom.xml, khai báo BOM trong dependencyManagement. Khi dùng Maven, import OpenTelemetry BOM trước các BOM khác như Spring Boot dependency management để các phiên bản OpenTelemetry được căn chỉnh đúng:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry.instrumentation</groupId>
      <artifactId>opentelemetry-instrumentation-bom</artifactId>
      <version>2.34.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry.instrumentation</groupId>
    <artifactId>opentelemetry-spring-boot-starter</artifactId>
  </dependency>
</dependencies>
~~~

Không cần đặt version riêng cho starter khi BOM đã quản lý phiên bản. Nếu dự án dùng Spring Boot parent hoặc spring-boot-dependencies BOM, hãy đặt import OpenTelemetry BOM trước BOM Spring Boot theo hướng dẫn của OpenTelemetry. [Quản lý dependency của starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/getting-started/).

### 3.2. Thêm dependency bằng Gradle

Với Gradle native platform support:

~~~kotlin
dependencies {
    implementation(platform("io.opentelemetry.instrumentation:opentelemetry-instrumentation-bom:2.34.0"))
    implementation("io.opentelemetry.instrumentation:opentelemetry-spring-boot-starter")
}
~~~

Nếu dự án dùng plugin **io.spring.dependency-management**, hãy import BOM bằng khối dependencyManagement và mavenBom thay vì đồng thời dùng Gradle platform dependency cho cùng BOM:

~~~kotlin
dependencyManagement {
    imports {
        mavenBom("io.opentelemetry.instrumentation:opentelemetry-instrumentation-bom:2.34.0")
    }
}

dependencies {
    implementation("io.opentelemetry.instrumentation:opentelemetry-spring-boot-starter")
}
~~~

Không trộn hai cơ chế quản lý BOM của Gradle. Chọn một cách theo cấu hình build hiện có. [OpenTelemetry starter — Getting started](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/getting-started/).

## 4. Cấu hình Resource và OTLP exporter

Khi ứng dụng gửi trace tới Jaeger v2, cần xác định ít nhất:

- **service.name:** tên ổn định để Jaeger phân nhóm trace theo service.
- **service.version:** phiên bản đang chạy để đối chiếu lỗi giữa các lần phát hành.
- **deployment.environment:** môi trường như local, staging hoặc production.
- **OTLP endpoint:** địa chỉ receiver của Jaeger hoặc Collector.
- **OTLP protocol:** HTTP/protobuf hoặc gRPC, phải khớp với receiver.

Spring Resource Provider của starter có thể lấy service.name từ spring.application.name hoặc build.name trong build-info.properties; service.version có thể lấy từ build.version trong build-info.properties. Vì vậy, đặt tên ứng dụng Spring Boot rõ ràng là một bước đơn giản để Resource có service name nhất quán. [SDK configuration — Spring Boot starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/sdk-configuration/).

### 4.1. Cấu hình trong application.yaml

Ví dụ gửi OTLP/HTTP tới Jaeger đang chạy trên cùng máy:

~~~yaml
spring:
  application:
    name: checkout-api

otel:
  traces:
    exporter: otlp
  exporter:
    otlp:
      protocol: http/protobuf
      endpoint: http://localhost:4318
  resource:
    attributes:
      deployment.environment: local
~~~

Trong ví dụ này:

- Spring Resource Provider dùng tên **checkout-api** làm service.name.
- Traces exporter được bật với giá trị **otlp**.
- Protocol **http/protobuf** dùng OTLP/HTTP.
- Endpoint trỏ tới receiver HTTP của Jaeger trên cổng 4318.
- Resource được bổ sung môi trường **local**.

Với OTLP/HTTP, endpoint chung thường được exporter mở rộng theo đường dẫn signal, tức **/v1/traces**. Nếu dùng biến môi trường **OTEL_EXPORTER_OTLP_TRACES_ENDPOINT** để đặt endpoint riêng cho trace, hãy cung cấp đầy đủ đường dẫn signal. Quy tắc endpoint có thể khác giữa endpoint chung và endpoint theo signal; kiểm tra tài liệu SDK khi chuyển đổi cấu hình.

Nếu Jaeger chạy trong Docker hoặc Kubernetes, thay localhost bằng DNS có thể truy cập từ container hoặc pod ứng dụng. Ví dụ, trong Kubernetes:

~~~yaml
otel:
  traces:
    exporter: otlp
  exporter:
    otlp:
      protocol: http/protobuf
      endpoint: http://jaeger.observability.svc.cluster.local:4318
~~~

### 4.2. Cấu hình bằng biến môi trường

Có thể dùng biến môi trường để cùng một image ứng dụng chạy ở nhiều môi trường mà không phải thay application.yaml:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger.observability.svc.cluster.local:4318
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment=production
~~~

Khi cấu hình qua biến môi trường, **OTEL_SERVICE_NAME** đặt tên service; **OTEL_RESOURCE_ATTRIBUTES** bổ sung các Resource attribute khác. Các giá trị trong môi trường triển khai có thể override cấu hình mặc định trong application.yaml theo cơ chế binding của Spring và OpenTelemetry SDK.

Nếu dùng OTLP/gRPC, đổi protocol thành **grpc** và endpoint tới cổng 4317:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger.observability.svc.cluster.local:4317
~~~

Không gửi HTTP/protobuf tới cổng gRPC hoặc gRPC tới receiver HTTP. Nếu có Collector ở giữa, endpoint phải trỏ tới Collector; Collector sẽ export tiếp tới Jaeger.

### 4.3. Kết nối với Jaeger v2

Trong cấu hình all-in-one phổ biến, Jaeger v2 nhận OTLP/gRPC qua cổng 4317 và OTLP/HTTP qua cổng 4318. Cần xác nhận receiver thực tế được bật trong file cấu hình Jaeger đang triển khai.

Luồng dữ liệu:

1. Starter tạo span từ request hoặc operation được instrument.
2. SDK áp dụng sampler và xử lý span bằng processor.
3. OTLP exporter gửi span tới Jaeger receiver hoặc Collector.
4. Jaeger traces pipeline xử lý span và ghi vào storage.
5. Query service cung cấp trace cho Jaeger UI.

Jaeger v2 được xây dựng trên OpenTelemetry Collector. Nếu muốn tập trung retry, batching, metadata enrichment hoặc tail sampling, có thể gửi từ starter tới một Collector độc lập trước Jaeger. Trong mô hình đó, ứng dụng chỉ cần biết endpoint Collector; Jaeger vẫn là backend lưu trữ và truy vấn. [Kiến trúc Jaeger v2](https://www.jaegertracing.io/docs/2.23/architecture/).

## 5. Instrumentation tự động mà starter cung cấp

Starter sử dụng Spring Boot auto-configuration để đăng ký instrumentation tương ứng khi các dependency và framework cần thiết có mặt. Các nhóm instrumentation đáng chú ý gồm:

| Thành phần | Hành vi quan sát |
|---|---|
| Spring Web MVC | Tạo server span cho quá trình xử lý request HTTP và tiếp nhận trace context |
| Spring WebFlux | Instrument các request đi ra qua WebClient được hỗ trợ |
| RestTemplate | Tạo span cho request đi ra qua RestTemplate bean |
| RestClient | Instrument request qua các cách khởi tạo được starter hỗ trợ |
| Kafka client | Tích hợp instrumentation cho client Kafka khi có dependency phù hợp |
| JDBC và database client | Có thể bổ sung instrumentation tương ứng theo dependency và cấu hình |
| Micrometer | Cung cấp bridge từ Micrometer sang OpenTelemetry khi tích hợp phù hợp |

Spring Web MVC autoconfiguration thêm servlet Filter để tạo server span cho request và tiếp tục trace context nhận được trong HTTP request. Với Spring WebFlux, starter tích hợp WebClient instrumentation; RestTemplate, RestClient và WebClient cần được tạo theo cách mà auto-configuration hỗ trợ để interceptor hoặc filter được gắn đúng. [Out-of-the-box instrumentation](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/out-of-the-box-instrumentation/).

Ví dụ sử dụng RestClient Builder do Spring quản lý:

~~~java
package com.example.checkout;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;

@RestController
public class InventoryController {

    private final RestClient restClient;

    public InventoryController(RestClient.Builder builder) {
        this.restClient = builder
            .baseUrl("http://inventory-service")
            .build();
    }

    @GetMapping("/inventory-check")
    public String checkInventory() {
        return restClient.get()
            .uri("/health")
            .retrieve()
            .body(String.class);
    }
}
~~~

Khi RestClient được tạo từ Builder do Spring cung cấp, instrumentation có thể tạo client span và truyền trace context tới service đích. Nếu tự tạo HTTP client hoặc dùng thư viện không có instrumentation tương ứng, cần kiểm tra hỗ trợ hoặc bổ sung instrumentation thủ công.

Tương tự, với WebClient:

~~~java
package com.example.checkout;

import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;

@Service
public class PricingClient {

    private final WebClient webClient;

    public PricingClient(WebClient.Builder builder) {
        this.webClient = builder
            .baseUrl("http://pricing-service")
            .build();
    }

    public String getPrice() {
        return webClient.get()
            .uri("/price")
            .retrieve()
            .bodyToMono(String.class)
            .block();
    }
}
~~~

Dùng Builder được Spring quản lý giúp starter đăng ký các filter cần thiết. Nếu tự tạo WebClient hoặc RestClient theo cách khác, kiểm tra hướng dẫn instrumentation của starter và xác nhận trace context được truyền qua request.

## 6. Thêm span cho logic nghiệp vụ

Instrumentation tự động thường mô tả request HTTP, lời gọi client hoặc truy vấn thư viện. Nó không biết ý nghĩa của từng bước nghiệp vụ như kiểm tra hạn mức, tính phí, quyết định khuyến mãi hoặc phê duyệt thanh toán. Có thể mở rộng trace bằng annotation hoặc OpenTelemetry API.

### 6.1. Dùng @WithSpan và @SpanAttribute

Starter hỗ trợ annotation:

- **@WithSpan:** bọc một method trong span.
- **@SpanAttribute:** ghi tham số method thành span attribute.
- **Span.current():** lấy span hiện tại để bổ sung event hoặc attribute.

Để annotation hoạt động, thêm Spring Boot AOP starter:

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-aop</artifactId>
</dependency>
~~~

Ví dụ:

~~~java
package com.example.checkout;

import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.instrumentation.annotations.SpanAttribute;
import io.opentelemetry.instrumentation.annotations.WithSpan;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {

    @WithSpan("payment.authorize")
    public void authorize(
            @SpanAttribute("payment.provider") String provider) {
        Span.current().addEvent("payment.authorization.started");

        // Thực hiện bước gọi cổng thanh toán tại đây.

        Span.current().setAttribute("payment.authorization.result", "accepted");
    }

    @WithSpan(value = "payment.gateway.call", kind = SpanKind.CLIENT)
    public void callGateway() {
        // Thực hiện lời gọi tới payment gateway.
    }
}
~~~

Method được đánh dấu sẽ tạo span có tên chỉ định; nếu không chỉ định tên, mặc định là tên class và method. SpanKind mặc định là INTERNAL. Có thể chọn CLIENT, SERVER, PRODUCER hoặc CONSUMER khi operation thực sự mang vai trò tương ứng.

Các annotation dựa trên Spring AOP proxy. Chúng chỉ hoạt động khi lời gọi đi qua proxy do Spring quản lý. Nếu một method trong cùng class gọi trực tiếp method khác có @WithSpan, self-invocation có thể bỏ qua proxy và annotation không tạo span. Hãy đặt method được instrument trong một Spring bean phù hợp và gọi từ bean khác, hoặc dùng OpenTelemetry API để tạo span thủ công. [OpenTelemetry Spring Boot starter — Annotations](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/annotations/).

Không đưa dữ liệu bí mật, token, số thẻ hoặc thông tin cá nhân vào SpanAttribute. Chỉ ghi các giá trị có ích cho điều tra và đã được kiểm soát.

### 6.2. Khi nào cần dùng OpenTelemetry API?

Dùng API khi cần kiểm soát chính xác vòng đời span, tạo event, đặt status, thêm link hoặc instrument logic bất đồng bộ. Annotation phù hợp với method-level span đơn giản; API phù hợp với operation có nhiều nhánh và cần quyết định rõ khi nào span kết thúc.

Dù dùng cách nào, hãy giữ tên span ổn định theo loại operation. Không đưa ID biến thiên của từng request vào tên span; nếu cần truy vấn, cân nhắc attribute có cardinality và quyền riêng tư phù hợp.

## 7. Sampling và giới hạn span

Starter sử dụng OpenTelemetry SDK Autoconfiguration, vì vậy có thể cấu hình sampler và giới hạn span qua các thuộc tính SDK được hỗ trợ. Sampling quyết định trace nào được giữ trước khi export. Nếu SDK loại trace ở head sampling, Jaeger sẽ không nhận được trace đó.

Ví dụ dùng sampler parent-based với tỷ lệ 10% cho trace root qua biến môi trường:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.1
~~~

Hãy xác nhận tên thuộc tính và sampler được hỗ trợ bởi phiên bản SDK mà BOM đang quản lý. Khi service nhận một trace context đã được đánh dấu sampled từ upstream, parent-based sampler có thể giữ quyết định của parent để các service duy trì tính nhất quán của trace.

Không nên tăng sampling lên 100% trong production chỉ để kiểm tra nếu lưu lượng lớn. Có thể tăng tạm thời trong môi trường local hoặc staging, sau đó đánh giá CPU, network, queue và storage trước khi áp dụng tỷ lệ cao hơn.

Span cũng có giới hạn số lượng attribute, event, link và độ dài chuỗi. Các giới hạn này giúp kiểm soát kích thước trace và tránh việc một span mang quá nhiều dữ liệu. [SDK configuration — OpenTelemetry Spring Boot starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/sdk-configuration/).

## 8. Triển khai trên Kubernetes

Trong Kubernetes, không nên đóng cứng endpoint Jaeger vào mã nguồn. Hãy dùng ConfigMap hoặc biến môi trường để ứng dụng có thể gửi trace tới Collector hoặc Jaeger Service tùy môi trường.

Ví dụ các biến môi trường cho Deployment:

~~~yaml
env:
  - name: SPRING_APPLICATION_NAME
    value: checkout-api
  - name: OTEL_TRACES_EXPORTER
    value: otlp
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: http/protobuf
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://jaeger.observability.svc.cluster.local:4318
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: service.version=1.4.0,deployment.environment=production
~~~

Nếu dùng Collector gateway, thay endpoint thành DNS của Collector, ví dụ:

~~~yaml
- name: OTEL_EXPORTER_OTLP_ENDPOINT
  value: http://otel-collector.observability.svc.cluster.local:4318
~~~

Khi đó Collector sẽ chuyển trace tới Jaeger theo pipeline đã cấu hình. Nếu Jaeger hoặc Collector yêu cầu TLS, cần cấu hình certificate và endpoint tương ứng; không dùng chế độ insecure cho kết nối qua mạng không tin cậy.

Với nhiều replica của cùng ứng dụng, tất cả nên dùng cùng **service.name**. Resource attribute riêng như pod name hoặc instance ID có thể được bổ sung bằng Kubernetes Downward API hoặc Collector processor. Điều này giúp Jaeger nhóm đúng service nhưng vẫn phân biệt được từng instance.

## 9. Xác minh trace trong Jaeger UI

Sau khi ứng dụng khởi động, thực hiện một request HTTP tới endpoint đã instrument. Mở Jaeger UI, chọn service name được cấu hình trong Spring Boot và tìm trace mới.

Kiểm tra theo thứ tự:

1. **Service:** tên service trong Jaeger có khớp với spring.application.name hoặc OTEL_SERVICE_NAME không?
2. **Server span:** request vào Spring MVC hoặc WebFlux có tạo server span không?
3. **Client span:** lời gọi qua RestClient, RestTemplate hoặc WebClient có tạo span con không?
4. **Context propagation:** TraceId có tiếp tục qua service đích không?
5. **Custom span:** method có @WithSpan có xuất hiện đúng tên không?
6. **Attributes:** Resource và span attribute có đủ thông tin để phân tích không?
7. **Sampling:** trace có bị loại trước khi export không?

Một trace mẫu có thể gồm:

~~~text
checkout-api: GET /checkout/{id}              SERVER
  checkout-api: payment.authorize             INTERNAL
    checkout-api: payment.gateway.call       CLIENT
  checkout-api: GET inventory-service/health CLIENT
    inventory-service: GET /health           SERVER
~~~

Nếu chỉ thấy server span mà không thấy client span, hãy kiểm tra cách tạo client bean, instrumentation tương ứng và context propagation. Nếu chỉ thấy span custom nhưng thiếu request span, kiểm tra Spring Web auto-configuration và dependency web đang dùng.

## 10. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Ứng dụng khởi động nhưng Jaeger không có trace | Exporter chưa bật hoặc endpoint sai | Kiểm tra traces exporter, OTLP endpoint và log exporter |
| Lỗi kết nối tới Jaeger | Sai cổng hoặc protocol | HTTP/protobuf dùng receiver HTTP; gRPC dùng receiver gRPC |
| Jaeger hiển thị unknown_service | Resource thiếu service.name | Đặt spring.application.name hoặc OTEL_SERVICE_NAME |
| Trace chỉ có một số request | Sampling rate thấp hoặc sampler loại trace | Kiểm tra sampler và parent context |
| Server span có nhưng không có client span | Client không được instrument hoặc bean tạo sai cách | Dùng Spring-managed builder và kiểm tra hỗ trợ của client |
| Không có span từ @WithSpan | Thiếu AOP dependency hoặc self-invocation | Thêm spring-boot-starter-aop và gọi qua Spring proxy |
| Span bị trùng | Java agent và starter cùng instrument operation | Kiểm tra cách khởi chạy JVM và dependency; chọn một cơ chế instrumentation chính |
| Trace bị tách ở service khác | Context propagation không hoạt động | Kiểm tra W3C Trace Context, HTTP client và proxy/gateway |
| Trace có nhưng thiếu attribute | SDK giới hạn span hoặc attribute chưa được gắn | Kiểm tra span limits và instrumentation |
| Dữ liệu không xuất hiện sau restart Jaeger | Storage backend tạm thời hoặc mất dữ liệu trước khi export | Kiểm tra storage Jaeger và SDK/exporter queue |

### 10.1. Kiểm tra endpoint và protocol

OTLP/HTTP và OTLP/gRPC sử dụng receiver khác nhau. Với Jaeger v2, cổng phổ biến là 4318 cho HTTP và 4317 cho gRPC. Kiểm tra receiver thực tế trong cấu hình Jaeger trước khi thay đổi exporter.

Nếu dùng OTLP/HTTP với endpoint chung, exporter thường tự thêm đường dẫn signal. Nếu dùng endpoint riêng cho trace, cần chỉ rõ đường dẫn **/v1/traces**. Nếu nhận HTTP 404 hoặc lỗi protocol, kiểm tra endpoint và đường dẫn trước khi điều tra instrumentation.

### 10.2. Kiểm tra cấu hình bị ghi đè

Spring Boot có cơ chế relaxed binding và biến môi trường có thể override giá trị trong application.yaml. Khi local có trace nhưng Kubernetes không có trace, so sánh các biến môi trường thực tế của pod với cấu hình đóng gói trong image.

Kiểm tra:

- OTEL_SERVICE_NAME và OTEL_RESOURCE_ATTRIBUTES.
- OTEL_TRACES_EXPORTER.
- OTEL_EXPORTER_OTLP_PROTOCOL.
- OTEL_EXPORTER_OTLP_ENDPOINT hoặc endpoint riêng cho traces.
- Các thuộc tính sampler và sampling argument.
- Cấu hình TLS, DNS và NetworkPolicy.

Không ghi token, certificate private key hoặc dữ liệu nhạy cảm ra log khi chẩn đoán.

### 10.3. Tránh khởi tạo nhiều SDK

Một ứng dụng Spring Boot chỉ nên có một đường khởi tạo OpenTelemetry SDK rõ ràng. Khi vừa gắn Java agent, vừa thêm Spring Boot starter, hoặc tự khởi tạo SDK thủ công song song với auto-configuration, có thể xuất hiện span trùng, Resource khác nhau, context propagation không đồng nhất hoặc nhiều exporter gửi cùng dữ liệu.

Nếu cần Java agent cho một số instrumentation đặc biệt, hãy thiết kế rõ cách phân chia instrumentation và kiểm thử để không instrument trùng cùng một operation. Không tự tạo OpenTelemetrySdk trong application code khi starter đã quản lý SDK, trừ khi có yêu cầu nâng cao và đã tắt hoặc thay thế auto-configuration tương ứng.

## 11. Phân biệt OpenTelemetry starter với Spring Boot OpenTelemetry support

Spring Boot có thể cung cấp tích hợp tracing riêng qua Micrometer Tracing. Tài liệu Spring Boot hiện hành cũng liệt kê dependency **spring-boot-starter-opentelemetry** cho tích hợp OpenTelemetry với OTLP. Đây là đường tích hợp thuộc Spring Boot và Micrometer; nó khác artifact **io.opentelemetry.instrumentation:opentelemetry-spring-boot-starter** của dự án OpenTelemetry Java Instrumentation.

Không thêm đồng thời hai starter chỉ vì tên tương tự. Trước khi chọn, xác định ứng dụng muốn dùng OpenTelemetry SDK starter trực tiếp hay Micrometer Tracing bridge theo mô hình quản lý observability của Spring Boot. Sau đó chọn dependency, property namespace và API tương ứng. [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html).

## 12. Quy trình triển khai đề xuất

1. **Đánh giá lựa chọn:** so sánh Java agent và starter theo native image, startup overhead, instrumentation coverage và agent khác trong JVM.
2. **Kiểm tra tương thích:** xác nhận Spring Boot, Java và starter version tương thích.
3. **Thêm BOM và dependency:** đồng bộ phiên bản OpenTelemetry, tránh khai báo phiên bản rời rạc.
4. **Đặt service identity:** cấu hình spring.application.name, service.version và deployment environment.
5. **Cấu hình OTLP:** chọn HTTP/protobuf hoặc gRPC, endpoint Jaeger hoặc Collector và TLS.
6. **Kiểm tra instrumentation:** tạo request HTTP và lời gọi client, xác nhận server/client spans.
7. **Bổ sung span nghiệp vụ:** dùng @WithSpan hoặc OpenTelemetry API ở những operation cần phân tích sâu.
8. **Đặt sampling:** chọn tỷ lệ theo lưu lượng và mục tiêu quan sát.
9. **Triển khai thử nghiệm:** xác minh trace trong Jaeger UI, sau đó kiểm tra tải và lỗi kết nối.
10. **Theo dõi vận hành:** quan sát lỗi export, dropped spans, sampling, queue và storage backend.

## 13. Checklist hoàn thành

- [ ] Đã xác định starter phù hợp hơn Java agent cho yêu cầu cụ thể.
- [ ] Phiên bản Spring Boot và starter đã được kiểm tra tương thích.
- [ ] OpenTelemetry BOM được import và quản lý phiên bản thống nhất.
- [ ] Dependency opentelemetry-spring-boot-starter được thêm đúng.
- [ ] spring.application.name hoặc OTEL_SERVICE_NAME được đặt ổn định.
- [ ] OTLP protocol và endpoint khớp với Jaeger v2 hoặc Collector.
- [ ] Jaeger receiver và traces pipeline đang hoạt động.
- [ ] Server span và client span xuất hiện trong Jaeger UI.
- [ ] Trace context được truyền qua lời gọi giữa các service.
- [ ] Annotation @WithSpan hoạt động qua Spring AOP proxy nếu được sử dụng.
- [ ] Sampling và Resource attributes phù hợp với môi trường.
- [ ] Không có hai SDK hoặc hai cơ chế instrumentation tạo span trùng.
- [ ] Endpoint OTLP và Jaeger UI được bảo vệ theo chính sách mạng và TLS.

## Tài liệu tham khảo

- [OpenTelemetry — Spring Boot starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/)
- [OpenTelemetry — Getting started](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/getting-started/)
- [OpenTelemetry — SDK configuration](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/sdk-configuration/)
- [OpenTelemetry — Declarative configuration](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/declarative-configuration/)
- [OpenTelemetry — Out-of-the-box instrumentation](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/out-of-the-box-instrumentation/)
- [OpenTelemetry — Annotations](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/annotations/)
- [OpenTelemetry — OTLP exporter configuration](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [Maven Central — opentelemetry-spring-boot-starter](https://central.sonatype.com/artifact/io.opentelemetry.instrumentation/opentelemetry-spring-boot-starter)
