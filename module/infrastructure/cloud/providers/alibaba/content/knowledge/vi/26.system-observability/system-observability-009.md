# OpenTelemetry và distributed tracing qua nhiều dịch vụ

Trong một ứng dụng monolith, log và stack trace của một tiến trình thường đủ để tìm nguyên nhân của một request chậm. Khi ứng dụng tách thành nhiều dịch vụ chạy trên Alibaba Cloud, một giao dịch có thể đi qua API Gateway, dịch vụ Spring Boot trên ACK/ECS, ApsaraDB RDS và một hàng đợi như ApsaraMQ for RocketMQ. Mỗi thành phần chỉ nhìn thấy một phần hoạt động. **Distributed tracing** liên kết các phần đó thành một hành trình có thứ tự, giúp trả lời: request đi qua đâu, bước nào tốn thời gian, lỗi xuất phát từ đâu và dịch vụ nào bị ảnh hưởng.

**OpenTelemetry (OTel)** cung cấp API, SDK, cơ chế tự động thu thập dữ liệu và giao thức OTLP theo chuẩn mở. Trên Alibaba Cloud, dữ liệu trace có thể được gửi đến **Managed Service for OpenTelemetry thuộc Application Real-Time Monitoring Service (ARMS)** để xem chi tiết, tra cứu truy vết và đối chiếu với log. Bài này tập trung vào trace xuyên dịch vụ, từ triển khai thử nghiệm đến các quyết định vận hành thực tế.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt trace, span, parent span, span kind, resource, attribute và context propagation.
2. Giải thích đường đi của <code>traceparent</code> qua HTTP và metadata thông điệp qua hàng đợi.
3. Instrument hai ứng dụng Java/Spring Boot bằng OpenTelemetry Java agent; bổ sung manual span cho nghiệp vụ.
4. Thiết lập OpenTelemetry Collector, chuyển OTLP đến ARMS và tìm một trace trong Trace Explorer.
5. Xử lý các vấn đề thường gặp: đứt trace, thiếu span, sampling, dữ liệu nhạy cảm, chi phí và sai lệch kết quả.

## 1. Bài toán: một đơn hàng, nhiều dịch vụ

Giả sử hệ thống bán hàng chạy trên Alibaba Cloud có luồng xử lý:

~~~mermaid
flowchart LR
    U[Khách hàng] --> G[API Gateway]
    G --> O[order-service<br/>ACK / Spring Boot]
    O --> I[inventory-service<br/>ECS / Spring Boot]
    I --> D[(ApsaraDB RDS)]
    O --> M[[ApsaraMQ for RocketMQ]]
    M --> F[fulfillment-service<br/>SAE / Spring Boot]
    F --> S[(Object Storage Service)]
~~~

Người dùng thấy <code>POST /orders</code> mất 1,2 giây. Riêng log của <code>order-service</code> không cho biết chậm do truy vấn tồn kho, kết nối mạng, chờ cơ sở dữ liệu hay bước đồng bộ khác. Nếu một thông điệp xử lý sau đó gặp lỗi, việc tìm kiếm qua nhiều log riêng lẻ còn khó hơn.

Khi các dịch vụ gửi span có cùng trace context, giao diện tracing có thể hiển thị một sơ đồ phân cấp tương tự:

~~~text
Trace: đặt hàng (trace_id = 4bf92f3577b34da6a3ce929d0e0e4736)
POST /orders                         SERVER      1.200 ms  order-service
├─ validate-order                    INTERNAL       20 ms  order-service
├─ GET /inventory/sku-42             CLIENT        870 ms  order-service
│  └─ GET /inventory/sku-42          SERVER        850 ms  inventory-service
│     └─ SELECT inventory            CLIENT        780 ms  inventory-service
└─ publish order-created             PRODUCER       18 ms  order-service
   └─ process order-created (*)      CONSUMER      120 ms  fulfillment-service
~~~

Các số trên là **minh họa**. Chúng cho thấy truy vấn cơ sở dữ liệu đáng kiểm tra trước, nhưng không có nghĩa thời gian của mọi span phải cộng lại thành thời gian request: nhiều span lồng nhau hoặc chạy song song. Bước bất đồng bộ đánh dấu (*) có thể hoàn thành sau khi HTTP response đã trả về; tùy cách instrument và quy ước xử lý thông điệp, nó có thể là span con trong cùng trace hoặc bắt đầu trace khác với **span link** nối về sự kiện gốc.

## 2. Mô hình dữ liệu tracing

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Trace** | Hành trình logic của một thao tác qua các tiến trình. | Tạo đơn hàng từ API đến các dịch vụ hậu cần. |
| **Trace ID** | Mã 128 bit dùng để liên kết các span của cùng trace. | Chuỗi hex dài 32 ký tự. |
| **Span** | Một đơn vị công việc có tên, thời điểm bắt đầu/kết thúc và ngữ cảnh. | <code>GET /inventory/{sku}</code>, <code>reserve-stock</code>. |
| **Span ID** | Mã 64 bit của riêng một span. | Chuỗi hex dài 16 ký tự. |
| **Parent span / span link** | Quan hệ cha–con hoặc liên hệ giữa các span/trace; link đặc biệt hữu ích khi xử lý theo lô, bất đồng bộ. | Span HTTP client là cha từ xa của HTTP server; consumer liên kết producer. |
| **Span kind** | Vai trò tương tác: <code>SERVER</code>, <code>CLIENT</code>, <code>INTERNAL</code>, <code>PRODUCER</code>, <code>CONSUMER</code>. | Producer gửi message; consumer xử lý message. |
| **Attribute / event / status** | Thuộc tính để tìm kiếm, sự kiện tại một thời điểm và trạng thái xử lý. | <code>http.response.status_code</code>, exception event, <code>ERROR</code>. |
| **Resource** | Nhận diện tiến trình/dịch vụ phát ra telemetry. | <code>service.name=order-service</code>, môi trường triển khai. |

Một **span** có thể mang tên nghiệp vụ, thời lượng, trạng thái, thuộc tính và các sự kiện. Một **trace** ghép các span theo quan hệ được truyền từ tiến trình này sang tiến trình khác. Dịch vụ phát ra dữ liệu (instrumentation), dịch vụ thu thập/chuyển tiếp (Collector) và nơi lưu trữ/truy vấn (backend) là ba vai trò khác nhau.

**Ví dụ trace context theo W3C Trace Context:**

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Trong đó <code>00</code> là phiên bản định dạng, 32 ký tự tiếp theo là trace ID, 16 ký tự tiếp theo là parent span ID và <code>01</code> chứa cờ sampled. Giá trị cờ **không bảo đảm** trace đã được gửi và lưu ở backend. Header <code>tracestate</code> là phần tùy chọn cho dữ liệu trạng thái riêng của hệ thống tracing. Header <code>baggage</code> có thể mang cặp khóa–giá trị qua ranh giới dịch vụ, nhưng không nên mang mật khẩu, token, email hay dữ liệu cá nhân.

### Context propagation hoạt động như thế nào?

Với HTTP đồng bộ:

1. <code>order-service</code> tạo một span <code>CLIENT</code> và chèn <code>traceparent</code> vào request gọi <code>inventory-service</code>.
2. <code>inventory-service</code> trích xuất header, tạo span <code>SERVER</code> với remote parent là span <code>CLIENT</code> vừa nhận.
3. Các span SQL bên trong <code>inventory-service</code> kế thừa ngữ cảnh đang hoạt động; kết quả xuất về backend dưới cùng trace ID.

Với hàng đợi, context phải đi theo **metadata/properties của thông điệp**. Khi producer gửi một message, nó inject context vào headers/properties; consumer extract metadata trước khi bắt đầu xử lý. Cách sử dụng parent và span link cần phù hợp với thư viện, việc gom nhiều message thành batch và quy ước OpenTelemetry Messaging; không thể mặc định mọi message có một parent duy nhất.

Cần kiểm tra từng chặng hỗ trợ tự động lan truyền hay không. Proxy, gateway, custom HTTP client, thread pool và message consumer tự viết đều có thể làm mất context. Nếu yêu cầu đi qua Internet hoặc client không đáng tin cậy, phải xem trace headers nhận vào là dữ liệu bên ngoài có thể bị giả mạo.

## 3. Kiến trúc thu thập và gửi dữ liệu trên Alibaba Cloud

~~~mermaid
flowchart LR
    subgraph Applications["Ứng dụng"]
        A[order-service<br/>OTel Java agent]
        B[inventory-service<br/>OTel Java agent]
        C[fulfillment-service<br/>OTel Java agent / SDK]
    end
    A -->|OTLP| K[OpenTelemetry Collector]
    B -->|OTLP| K
    C -->|OTLP| K
    K -->|OTLP + xác thực| R[ARMS / Managed Service<br/>for OpenTelemetry]
    R --> T[Trace Explorer / topology<br/>phân tích lỗi và độ trễ]
    L[Application logs] --> S[(Simple Log Service)]
    T -. trace_id .-> S
~~~

**Ứng dụng** tạo span. **Collector** nhận dữ liệu qua OTLP, xử lý theo pipeline và xuất sang đích mong muốn. **ARMS** là nơi tìm kiếm trace, xem waterfall, phân tích độ trễ và truy vấn liên kết; log có thể được lưu ở SLS để đối chiếu theo trace ID.

Hai cách triển khai đều hợp lệ:

- **Ứng dụng → ARMS trực tiếp:** ít thành phần, phù hợp thử nghiệm hoặc triển khai đơn giản; từng ứng dụng cần cấu hình endpoint và thông tin xác thực thích hợp.
- **Ứng dụng → Collector → ARMS:** tập trung cấu hình exporter, batch, giới hạn bộ nhớ, lọc thông tin nhạy cảm và thay đổi backend; thích hợp cho nhiều dịch vụ chạy trên ECS, ACK hoặc SAE.

Endpoint và token gửi ARMS **phụ thuộc region, giao thức và mạng truy cập**. Trong console Managed Service for OpenTelemetry, lấy thông tin access point dành cho OpenTelemetry. Nếu workload nằm trong Alibaba Cloud, ưu tiên endpoint nội bộ/VPC khi phù hợp; bên ngoài Alibaba Cloud dùng endpoint công khai được cung cấp. Không tự ghép endpoint từ tên region. Đặc biệt, endpoint OTLP/HTTP do ARMS cung cấp có thể chứa **đường dẫn riêng** thay cho <code>/v1/traces</code>; khi dùng endpoint cụ thể, giữ nguyên đường dẫn trong console.

> **Phạm vi:** OpenTelemetry là công nghệ thu thập và lan truyền telemetry; ARMS là một backend cụ thể. Tên cấu hình, endpoint, khả năng tự instrument và màn hình console có thể khác theo phiên bản dịch vụ. Trong bài lab, luôn đối chiếu access point đang được cung cấp cho tài khoản/region.

## 4. Lab: trace qua hai dịch vụ Spring Boot

### 4.1. Chuẩn bị

Cần Java 17+, hai ứng dụng Spring Boot sử dụng <code>spring-boot-starter-web</code>, OpenTelemetry Java agent JAR và một OpenTelemetry Collector. Dùng Java agent chính thức từ bản phát hành phù hợp tại [OpenTelemetry Java Instrumentation releases](https://github.com/open-telemetry/opentelemetry-java-instrumentation/releases); lưu JAR tại <code>/opt/otel/opentelemetry-javaagent.jar</code> trên máy ví dụ. Hai ứng dụng chạy tại cổng 8081 và 8082; Collector chạy trên cùng máy tại 4318.

Không gắn đồng thời nhiều Java agent/SDK để export trùng những span giống nhau khi chưa có chủ đích tích hợp rõ ràng.

**Ứng dụng 1 – <code>order-service</code>:**

~~~java
package com.example.order;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestTemplate;

@SpringBootApplication
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}

@RestController
class OrderController {
    private final RestTemplate http = new RestTemplate();

    @GetMapping("/orders/{id}")
    public String getOrder(@PathVariable long id) {
        String stock = http.getForObject(
            "http://localhost:8082/inventory/{id}", String.class, id);
        return "order=" + id + ", " + stock;
    }
}
~~~

**Ứng dụng 2 – <code>inventory-service</code>:**

~~~java
package com.example.inventory;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class InventoryApplication {
    public static void main(String[] args) {
        SpringApplication.run(InventoryApplication.class, args);
    }
}

@RestController
class InventoryController {
    @GetMapping("/inventory/{id}")
    public String inventory(@PathVariable long id) throws InterruptedException {
        Thread.sleep(80); // Chỉ để minh họa độ trễ trong môi trường lab.
        return "sku=" + id + ", available=true";
    }
}
~~~

Đây là hai project Spring Boot riêng, mỗi project đóng gói thành một JAR (<code>order-service.jar</code> và <code>inventory-service.jar</code>). <code>Thread.sleep</code> chỉ dùng trong bài tập, không đưa vào logic nghiệp vụ thật. Java agent hỗ trợ tự instrument nhiều thư viện HTTP, Spring và JDBC phổ biến; khả năng cụ thể phụ thuộc phiên bản agent/thư viện.

### 4.2. Dựng Collector để quan sát trace tại máy học

Tạo file cấu hình <code>otel-collector.yaml</code> trong môi trường lab:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  batch: {}

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

Chạy bản Collector có exporter <code>debug</code> (ví dụ <code>otelcol-contrib</code>):

~~~bash
otelcol-contrib --config=otel-collector.yaml
~~~

Collector chỉ lắng nghe loopback cho bài lab. Nếu chạy Collector trong container riêng, cần thay endpoint listener và địa chỉ kết nối phù hợp với bridge network/port mapping; không dùng <code>localhost</code> của container để trỏ sang container khác.

### 4.3. Chạy ứng dụng cùng Java agent

Trong terminal 1 (Bash/Linux), khởi động <code>inventory-service</code>:

~~~bash
export JAVA_TOOL_OPTIONS="-javaagent:/opt/otel/opentelemetry-javaagent.jar"
export OTEL_SERVICE_NAME="inventory-service"
export OTEL_RESOURCE_ATTRIBUTES="service.namespace=shop,deployment.environment.name=lab"
export OTEL_TRACES_EXPORTER="otlp"
export OTEL_METRICS_EXPORTER="none"
export OTEL_LOGS_EXPORTER="none"
export OTEL_EXPORTER_OTLP_PROTOCOL="http/protobuf"
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT="http://127.0.0.1:4318/v1/traces"
export OTEL_PROPAGATORS="tracecontext,baggage"
export OTEL_TRACES_SAMPLER="parentbased_traceidratio"
export OTEL_TRACES_SAMPLER_ARG="1.0"
java -jar inventory-service.jar --server.port=8082
~~~

Trong terminal 2, đặt cùng các biến <code>JAVA_TOOL_OPTIONS</code>, <code>OTEL_RESOURCE_ATTRIBUTES</code>, <code>OTEL_TRACES_EXPORTER</code>, <code>OTEL_METRICS_EXPORTER</code>, <code>OTEL_LOGS_EXPORTER</code>, <code>OTEL_EXPORTER_OTLP_PROTOCOL</code>, <code>OTEL_EXPORTER_OTLP_TRACES_ENDPOINT</code>, <code>OTEL_PROPAGATORS</code> và <code>OTEL_TRACES_SAMPLER*</code>; thay <code>OTEL_SERVICE_NAME</code> thành <code>order-service</code>:

~~~bash
export OTEL_SERVICE_NAME="order-service"
# Đảm bảo các biến OTel còn lại giống terminal 1.
java -jar order-service.jar --server.port=8081
~~~

Nếu terminal 2 là phiên độc lập, phải thiết lập lại đầy đủ các biến môi trường như terminal 1; comment phía trên là lời nhắc, không tự nạp biến. Nếu sử dụng PowerShell/Windows, thiết lập biến bằng <code>$env:TEN_BIEN="gia-tri"</code> và dùng đường dẫn Java agent tương ứng.

Tạo request:

~~~bash
curl -v http://localhost:8081/orders/42
~~~

Kỳ vọng response có <code>order=42, sku=42, available=true</code>. Console Collector phải xuất các span của hai <code>service.name</code>. Chúng có **cùng trace ID**; thường thấy một span HTTP server ở mỗi dịch vụ và span HTTP client do <code>order-service</code> tạo. Nếu mỗi dịch vụ phát ra một trace ID khác nhau, kiểm tra phần propagation ở mục 8.

**Vì sao chọn sampler 100% trong lab?** Để quan sát từng request. Production phải cân nhắc tỷ lệ sampling và chi phí; không áp dụng mặc định 100% cho mọi lưu lượng lớn.

## 5. Bổ sung manual span cho nghiệp vụ

Tự động instrument thấy ranh giới HTTP, JDBC hoặc thư viện có hỗ trợ, nhưng không tự biết bước <code>kiểm tra hạn mức khách hàng</code> hay <code>khóa tồn kho</code> có ý nghĩa gì. Có thể bổ sung manual instrumentation qua OpenTelemetry API để tạo span nghiệp vụ bên trong trace hiện hành.

Thêm dependency <code>io.opentelemetry:opentelemetry-api</code> theo phiên bản tương thích với bộ OpenTelemetry đang dùng, sử dụng BOM/dependency management nhất quán trong project. Khi chạy Java agent, dùng API đã có để tạo span; tránh tự khởi tạo một SDK/exporter thứ hai nếu không cần.

~~~java
package com.example.order;

import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import java.util.function.Supplier;

public class InventoryReservation {
    private static final Tracer TRACER =
        GlobalOpenTelemetry.getTracer("shop.order-business");

    public String reserve(String sku, Supplier<String> reservationAction) {
        Span span = TRACER.spanBuilder("reserve-inventory").startSpan();
        try (Scope ignored = span.makeCurrent()) {
            // Chỉ dùng mã SKU được kiểm soát độ dài/cardinality.
            span.setAttribute("product.sku", sku);
            return reservationAction.get();
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Inventory reservation failed");
            throw error;
        } finally {
            span.end();
        }
    }
}
~~~

Gọi <code>reserve(...)</code> từ code đang xử lý request. Span <code>reserve-inventory</code> sẽ lấy parent từ active context. Nếu một thư viện hoặc <code>ExecutorService</code> tự chuyển việc sang thread khác, context có thể không được truyền tự động; phải kiểm tra instrumentation của executor hoặc chủ động dùng API truyền <code>Context</code> phù hợp. Không gọi <code>span.end()</code> trước khi tác vụ bất đồng bộ thực sự hoàn tất.

**Nguyên tắc thiết kế span:** tên nên mô tả thao tác, ổn định theo loại công việc; dùng attribute cho các giá trị thay đổi. Không nhúng ID từng khách hàng, URL có thông số nhạy cảm hoặc query SQL đầy đủ vào tên span, vì chúng làm tăng cardinality và gây rủi ro lộ dữ liệu.

## 6. Trace qua ApsaraMQ for RocketMQ và tác vụ bất đồng bộ

HTTP thường được Java agent hỗ trợ inject/extract tự động. Với RocketMQ, phải xác minh phiên bản client, agent và instrumentation hiện hành có hỗ trợ hay không. Nếu dùng client tùy biến hoặc một lớp wrapper không được hỗ trợ, cần truyền context thủ công qua **user properties** của message (hoặc metadata tương đương), đồng thời bảo toàn chúng qua retry hoặc chuyển tiếp.

Ví dụ logic thuần Java cho một message, độc lập với SDK RocketMQ cụ thể:

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.util.Map;

class MessageTracing {
    private static final Tracer TRACER =
        GlobalOpenTelemetry.getTracer("shop.messaging");

    private static final TextMapSetter<Map<String, String>> SETTER =
        (carrier, key, value) -> carrier.put(key, value);

    private static final TextMapGetter<Map<String, String>> GETTER =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Map<String, String> carrier) {
                return carrier.keySet();
            }

            @Override
            public String get(Map<String, String> carrier, String key) {
                return carrier.get(key);
            }
        };

    // Gọi ngay trước khi đưa một message vào broker.
    static void publish(Map<String, String> userProperties, Runnable send) {
        Span span = TRACER.spanBuilder("publish order-created")
            .setSpanKind(SpanKind.PRODUCER)
            .startSpan();
        try (Scope ignored = span.makeCurrent()) {
            GlobalOpenTelemetry.getPropagators().getTextMapPropagator()
                .inject(Context.current(), userProperties, SETTER);
            send.run(); // SDK RocketMQ gửi message chứa userProperties.
        } finally {
            span.end();
        }
    }

    // Gọi khi nhận một message; handler xử lý nghiệp vụ của message.
    static void consume(Map<String, String> userProperties, Runnable handler) {
        Context extracted = GlobalOpenTelemetry.getPropagators()
            .getTextMapPropagator()
            .extract(Context.root(), userProperties, GETTER);

        Span span = TRACER.spanBuilder("process order-created")
            .setSpanKind(SpanKind.CONSUMER)
            .setParent(extracted)
            .startSpan();
        try (Scope ignored = span.makeCurrent()) {
            handler.run();
        } finally {
            span.end();
        }
    }
}
~~~

Ở tầng tích hợp thực tế, producer phải **ghi các cặp khóa–giá trị của <code>userProperties</code> lên message RocketMQ** rồi gửi; consumer phải đọc lại chính các properties đó. Các hàm trên minh họa điểm inject/extract, không thay thế mã gọi RocketMQ SDK, cơ chế ack/retry hay xử lý ngoại lệ. Khi thêm manual spans, cần tắt hoặc điều chỉnh instrumentation trùng lặp nếu agent đã tự tạo các span message tương ứng.

Với **batch, fan-in, fan-out** hoặc một consumer xử lý nhiều messages có các parent khác nhau, dùng **span links** tới các context nguồn thay vì cố chọn một message làm parent chung. Có thể mở trace mới cho một quy trình tồn tại rất lâu và thêm link về trace khởi nguồn. Phương án này giữ được quan hệ nhân quả mà không kéo dài một cây cha–con thiếu tự nhiên qua nhiều giờ.

**Ranh giới bảo mật:** chỉ lan truyền những trường trace cần thiết; không gắn access token, nội dung đơn hàng, dữ liệu cá nhân hay khóa nội bộ vào <code>baggage</code>. Các headers hoặc message properties lấy từ bên ngoài phải được kiểm soát độ dài và độ tin cậy.

## 7. Chuyển dữ liệu từ Collector lên Alibaba Cloud ARMS

Sau khi lab đã có trace tại Collector, thay exporter <code>debug</code> bằng OTLP exporter đến access point ARMS. Ví dụ sau minh họa **gRPC endpoint** theo cách mô tả trong tài liệu ARMS; giá trị biến môi trường phải lấy từ console của region đang dùng:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 5s
    limit_mib: 512
    spike_limit_mib: 128
  batch:
    timeout: 5s
    send_batch_size: 512

exporters:
  otlp/arms:
    endpoint: ${env:ARMS_GRPC_ENDPOINT}
    headers:
      Authentication: ${env:ARMS_GRPC_AUTH_TOKEN}
    # Chỉ dùng khi endpoint gRPC Alibaba Cloud được cung cấp chạy
    # không TLS như ví dụ chính thức; giới hạn bằng VPC/firewall.
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/arms]
~~~

Ý nghĩa các cấu phần:

- <code>receivers.otlp</code> lắng nghe ứng dụng gửi OTLP/gRPC (4317) hoặc OTLP/HTTP (4318).
- <code>memory_limiter</code> đặt ngưỡng quản lý bộ nhớ; <code>batch</code> gom span trước khi gửi, giảm chi phí request.
- <code>otlp/arms</code> gửi dữ liệu đến backend, thêm header <code>Authentication</code> do ARMS cung cấp.
- <code>service.pipelines.traces</code> **kích hoạt** các receiver, processor và exporter theo đúng thứ tự. Chỉ khai báo thành phần mà không gắn vào pipeline thì thành phần đó chưa được dùng.

**Lưu ý TLS:** Ví dụ gRPC chính thức của ARMS có thể dùng địa chỉ không TLS và <code>tls.insecure: true</code>. Chỉ áp dụng cho access point được nhà cung cấp ghi rõ, trong mạng có kiểm soát; nếu có endpoint TLS, ưu tiên mã hóa và xác thực chứng chỉ, điều chỉnh exporter tương ứng. Không tự đặt <code>insecure: true</code> cho endpoint công khai mà chưa hiểu cơ chế truyền dữ liệu và bảo vệ mạng.

Nếu dùng OTLP/HTTP trực tiếp đến ARMS, lấy **đầy đủ endpoint HTTP traces** từ console thay vì sao chép endpoint gRPC ở ví dụ trên. Khi ứng dụng trỏ vào Collector bằng OTLP/HTTP, giá trị <code>OTEL_EXPORTER_OTLP_TRACES_ENDPOINT</code> thường là <code>http://collector:4318/v1/traces</code>; khi trỏ trực tiếp đến ARMS thì đường dẫn là đường dẫn ARMS công bố.

**Checklist tích hợp Alibaba Cloud:**

1. Bật quyền sử dụng ARMS/Managed Service for OpenTelemetry tại region mong muốn; lấy endpoint tương ứng loại protocol và token xác thực.
2. Từ ACK/ECS/SAE, kiểm tra DNS, route và security group cho đường kết nối tới Collector và backend; tránh mở cổng OTLP receiver ra Internet.
3. Đặt token vào secret/environment variable của hệ thống triển khai, hạn chế quyền đọc và không ghi token ra git, log hay ví dụ công khai.
4. Thiết lập <code>service.name</code> duy nhất, thêm <code>service.namespace</code> và môi trường triển khai để phân biệt các phiên bản, nhưng tránh tạo tên service biến thiên theo request/pod.
5. Gửi request kiểm thử, xem dữ liệu ở danh sách ứng dụng/traces hoặc **Trace Explorer** của ARMS; lọc theo service, khoảng thời gian và trace ID; mở waterfall để xác định span chậm/lỗi.
6. Nếu gửi cả log, cấu hình tuyến thu thập log phù hợp đến **Simple Log Service (SLS)** và chuẩn hóa trường <code>trace_id</code>/<code>span_id</code> trong log để tra cứu chéo.

Theo tài liệu Alibaba Cloud cập nhật tháng 10/2026, Managed Service for OpenTelemetry hỗ trợ nhập traces qua OpenTelemetry trực tiếp hoặc qua Collector; dữ liệu log xuất qua Collector Contrib đến SLS theo hướng dẫn tích hợp tương ứng. Khả năng xuất metrics/logs và quyền sử dụng tính năng phụ thuộc phương án triển khai, không suy ra rằng một trace exporter tự động gửi cả ba loại telemetry.

## 8. Kiểm tra và chẩn đoán lỗi

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xác minh/sửa |
|---|---|---|
| Không thấy trace trong Collector | Java agent chưa nạp, exporter bị tắt, sai cổng/protocol. | Kiểm tra log startup của agent, <code>OTEL_TRACES_EXPORTER</code>, endpoint, đường kết nối; thử exporter <code>debug</code>. |
| Có span ở Collector nhưng không có trong ARMS | Sai region, URL, token, header xác thực, TLS hoặc đường mạng. | Xem lỗi exporter/queue trong Collector và đối chiếu access point ở console. |
| Mỗi dịch vụ có trace ID khác nhau | Thiếu <code>traceparent</code>, proxy loại header, client/server chưa instrument hoặc không khớp propagator. | Ghi nhận header tại ranh giới tin cậy của lab; bật <code>tracecontext</code> tại cả hai đầu. |
| HTTP trace đầy đủ nhưng RocketMQ tách rời | Chưa inject/extract user properties; wrapper hoặc SDK không tương thích. | Kiểm tra properties khi gửi/nhận, xác minh cách parent/link span. |
| Mất context sau executor/async | Thread mới không kế thừa context hoặc span kết thúc quá sớm. | Xác minh hỗ trợ instrument executor; thử truyền <code>Context</code> tường minh. |
| Thiếu một số request hoặc lỗi hiếm | Head sampling, chính sách sampling ở Collector/backend hoặc dữ liệu bị rớt vì quá tải. | Kiểm tra sampler ở mọi dịch vụ, dropped spans/queue/limit và chính sách retention. |
| Span nhiều nhưng khó tìm nguyên nhân | Thiếu attribute nghiệp vụ, tên span không ổn định, quá nhiều span chi tiết. | Thêm manual span có chọn lọc cho bước quan trọng; giữ tên/attribute có ý nghĩa. |
| Độ trễ trong trace không bằng thời gian người dùng thấy | Mốc thời gian khác nhau, tải trình duyệt, hàng đợi, sampling hoặc span lồng/chạy song song. | So sánh thời gian server/client, network, đồng hồ hệ thống; phân tích critical path. |

**Quy trình điều tra ví dụ:** phát sinh request <code>GET /orders/42</code>, lấy trace ID; trong ARMS chọn cùng khoảng thời gian và lọc trace; mở waterfall, tìm span có thời lượng lớn, xem attribute/exception; tìm các log cùng <code>trace_id</code> trong SLS nếu đã bật log correlation; cuối cùng đối chiếu metric latency/error rate của service để xác định sự cố đơn lẻ hay xu hướng. Nếu một span SQL chiếm đa số thời gian, chuyển sang kiểm tra chỉ mục, pool kết nối và metric database; tracing chỉ định vị điểm nghẽn, không tự kết luận nguyên nhân bên trong cơ sở dữ liệu.

## 9. Sampling, hiệu năng và quản trị dữ liệu

Không phải mọi hệ thống đều cần lưu 100% trace. Một ứng dụng nhận 2.000 request/giây, mỗi request sinh 20 span, có thể tạo 40.000 span/giây trước cả các bước bất đồng bộ. Đây là **ước lượng minh họa**, chưa tính retries, kích thước payload hoặc span bổ sung.

- **Head sampling:** quyết định sớm ở đầu trace. <code>parentbased_traceidratio</code> giúp các dịch vụ tôn trọng quyết định sampling được lan truyền qua parent trong các trường hợp thông thường. Tỷ lệ nhỏ giúp giảm chi phí nhưng có thể bỏ lỡ một request lỗi hiếm.
- **Tail sampling:** quyết định sau khi quan sát các span của trace, có thể ưu tiên trace lỗi/chậm. Thường cần bộ xử lý hỗ trợ trong Collector Contrib, đủ thời gian đệm và định tuyến các span cùng trace đến cùng nơi quyết định; nếu mỗi replica Collector tự nhìn thấy một phần trace thì quyết định có thể sai.
- **Batch và giới hạn tài nguyên:** sử dụng <code>batch</code>, giới hạn memory, theo dõi exporter queue/dropped spans và lập giới hạn khả năng gửi. Lưu lượng telemetry có thể tăng khi hệ thống lỗi hàng loạt.
- **Thông tin nhạy cảm:** tránh xuất request/response body, credentials, session cookie, SQL literal và thông tin cá nhân. Cần kiểm tra chính sách thu thập headers và cách redact ngay ở ứng dụng/Collector.
- **Cardinality và retention:** không đưa mã người dùng/đơn hàng vào tên span hoặc <code>service.name</code>. Nếu cần truy vấn theo mã nghiệp vụ, dùng attribute đã được kiểm soát quyền truy cập, giá trị, độ dài và chính sách lưu trữ.
- **Bảo mật vận chuyển:** bảo vệ token, phân tách quyền ghi/read trace, giới hạn mạng OTLP; dùng TLS/mTLS khi endpoint hỗ trợ. Trace ID và baggage không phải cơ chế xác thực.
- **Liên kết logs–metrics–traces:** dùng cùng tên service và ID để nối ba góc nhìn. Span mô tả hành trình của một request; metric phù hợp đánh giá xu hướng; log lưu sự kiện và ngữ cảnh chi tiết.

Khi chuyển từ lab sang production, thử cấu hình với tải đại diện; kiểm tra CPU, bộ nhớ, throughput exporter, lượng dữ liệu và giá lưu trữ trước khi chọn sampling/retention. Với truy vết xuyên nhiều môi trường hoặc tổ chức, cần kiểm soát việc truyền headers và ranh giới dữ liệu.

## 10. Bài thực hành tự kiểm chứng

**Bối cảnh:** hai Spring Boot service trên ACK/ECS gọi HTTP, sau đó một tác vụ hậu cần nhận sự kiện <code>order-created</code> qua ApsaraMQ for RocketMQ. Dùng OpenTelemetry để chứng minh mối liên hệ giữa các bước và tìm một lỗi giả lập.

**Yêu cầu thực hiện:**

1. Chạy <code>order-service</code> và <code>inventory-service</code> ở mục 4, gửi 5 request. Ghi lại một trace ID và chỉ ra span <code>CLIENT</code> ở order trỏ đến span <code>SERVER</code> ở inventory.
2. Tạo manual span <code>reserve-inventory</code>, đặt thuộc tính nghiệp vụ không chứa dữ liệu cá nhân và kiểm tra nó nằm đúng dưới parent span.
3. Thêm một message <code>order-created</code> có trace context trong RocketMQ user properties. Ở consumer, đối chiếu cùng trace ID hoặc span link hợp lệ theo cơ chế được chọn.
4. Thay exporter <code>debug</code> bằng ARMS endpoint thật của môi trường lab; xác nhận trace xuất hiện trong Trace Explorer.
5. Giả lập HTTP lỗi 5xx hoặc cho hàm nghiệp vụ ném exception. Chỉ ra span lỗi, service phát sinh lỗi và một log có trace ID tương ứng (nếu đã bật log correlation).
6. Hạ sampling ratio xuống mức nhỏ hơn 1, chạy nhiều request rồi giải thích vì sao không thể dùng số trace đã lấy mẫu làm số request thực tế nếu không xét tỷ lệ/phương pháp sampling.

**Tiêu chí đạt:** trình bày được đường đi của context tại mỗi ranh giới; có trace liên dịch vụ quan sát được; giải thích được root cause dựa trên span/log; biết phân biệt mất context với trace bị lấy mẫu hoặc rớt khi export. Bài thực hành dùng tài nguyên cloud có thể phát sinh phí; thu hồi tài nguyên lab sau khi kiểm tra.

## 11. Tóm lược kiến thức cốt lõi

OpenTelemetry mô tả và truyền ngữ cảnh giữa các ứng dụng; Java agent/SDK tạo span, Collector nhận và xử lý OTLP, ARMS cho phép tra cứu và phân tích hành trình. HTTP có thể được instrument tự động nhưng các chặng không được hỗ trợ, thread bất đồng bộ và hàng đợi có thể cần xử lý context thủ công. Một trace chỉ hữu ích khi tên service, parent/link, thuộc tính và thời lượng được thu thập nhất quán. Ở production, độ hữu ích của tracing phụ thuộc đồng thời vào cấu hình sampling, an toàn dữ liệu, đường truyền, khả năng lưu trữ và đối chiếu log/metric.

### Nguồn đọc và tài liệu tham khảo

- [OpenTelemetry – Traces](https://opentelemetry.io/docs/concepts/signals/traces/): khái niệm trace, span, quan hệ và span kind.
- [OpenTelemetry – Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/): truyền context qua ranh giới tiến trình, W3C headers và lưu ý baggage.
- [OpenTelemetry – Java agent](https://opentelemetry.io/docs/zero-code/java/agent/getting-started/): hướng dẫn cài và cấu hình agent cho JVM.
- [OpenTelemetry – Extending Java agent with API](https://opentelemetry.io/docs/zero-code/java/agent/api/): tạo span thủ công khi đã dùng agent.
- [OpenTelemetry – Collector configuration](https://opentelemetry.io/docs/collector/configuration/): receiver, processor, exporter, service pipelines và bảo mật TLS.
- [OpenTelemetry – Messaging semantic conventions](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/): quan hệ các span khi gửi/nhận và xử lý message.
- [Alibaba Cloud ARMS – OpenTelemetry integration](https://www.alibabacloud.com/help/en/arms/tracing-analysis/use-opentelemetry-sdks): loại dữ liệu hỗ trợ, access point, Collector và cách cấu hình endpoint xác thực.
- [Alibaba Cloud ARMS – Integrate OpenTelemetry with ARMS](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/use-opentelemetry-to-import-trace-data-from-java-applications): ingest trace Java, Collector và Trace Explorer (cập nhật 19/10/2026).
