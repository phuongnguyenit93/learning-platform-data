# Thiết kế metrics, logs, traces và correlation ID

> **Chương:** Quan sát hệ thống  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh:** Xây dựng, triển khai và vận hành ứng dụng trên Alibaba Cloud bằng ECS, ACK, VPC, cơ sở dữ liệu, OSS và các dịch vụ tích hợp. Bài học dùng Java/Spring Boot và ACK làm ví dụ chính, đồng thời chỉ rõ những nguyên tắc áp dụng cho hệ thống phân tán nói chung.

## 1. Bài toán quan sát hệ thống

Một ứng dụng có thể báo trạng thái **Running** và health check trả HTTP 200 nhưng người dùng vẫn gặp lỗi khi đặt hàng. Trong một luồng giao dịch thực tế, request có thể đi qua Alibaba Cloud ALB, Ingress, dịch vụ Java chạy trên Container Service for Kubernetes (ACK), một microservice khác, Redis/Tair, RDS và OSS. Khi tỷ lệ lỗi tăng, chỉ xem log của một Pod thường không đủ để biết lỗi xuất phát từ tầng nào.

Cần có **observability (khả năng quan sát)**: suy luận được trạng thái bên trong hệ thống từ các tín hiệu hệ thống phát ra. Bốn thành phần của bài này có vai trò bổ sung:

- **Metrics (số đo):** cho biết xu hướng và mức độ, chẳng hạn tỷ lệ HTTP 5xx, P95 latency, CPU throttling, độ sâu hàng đợi.
- **Logs (nhật ký):** ghi lại sự kiện và ngữ cảnh, chẳng hạn đơn hàng nào bị từ chối do timeout, mã lỗi nào xuất hiện.
- **Traces (vết phân tán):** biểu diễn đường đi và thời gian của một giao dịch qua nhiều service/span.
- **Correlation ID:** mã gắn với request hoặc quy trình nghiệp vụ để liên kết các bản ghi và kết quả điều tra, kể cả khi không có trace đầy đủ.

Nguyên tắc thực hành là **metrics phát hiện**, **traces định vị**, **logs giải thích**, còn **correlation ID** giúp nối những dữ liệu liên quan. Mỗi tín hiệu có giới hạn; không có tín hiệu nào đủ thay thế toàn bộ các tín hiệu còn lại.

Mục tiêu sau bài học:

1. Chọn tín hiệu và chỉ số dựa trên mục tiêu vận hành/SLO.
2. Tạo metrics ổn định, logs có cấu trúc, spans hữu ích và truyền trace context qua HTTP.
3. Phân biệt trace ID, span ID, correlation ID, request ID và business ID.
4. Kết nối ứng dụng Spring Boot với hệ sinh thái quan sát của Alibaba Cloud: Managed Service for Prometheus, Simple Log Service (SLS), Application Real-Time Monitoring Service (ARMS), CloudMonitor.
5. Điều tra một lỗi end-to-end bằng dữ liệu quan sát và thiết kế alert có thể hành động.
6. Kiểm soát cardinality, chi phí, dữ liệu nhạy cảm và lưu lượng telemetry.

## 2. Kiến trúc tham chiếu trên Alibaba Cloud

Giả sử một hệ thống thương mại điện tử có ứng dụng **checkout-api** viết bằng Java/Spring Boot, chạy trên ACK, gọi **inventory-api** và RDS. ALB nhận request từ người dùng. Các thành phần quan sát có thể bố trí như sau:

~~~mermaid
flowchart TB
    U["Client"] --> ALB["Alibaba Cloud ALB"]
    ALB --> C["ACK: checkout-api (Spring Boot)"]
    C --> I["ACK: inventory-api"]
    C --> DB[("RDS / Redis")]
    C --> P["/actuator/prometheus"]
    P --> PM["Managed Service for Prometheus"]
    C --> STDOUT["Structured logs → stdout"]
    STDOUT --> COL["Log collector trên ACK"]
    COL --> SLS["Simple Log Service (SLS)"]
    C --> OTLP["OpenTelemetry Protocol (OTLP)"]
    I --> OTLP
    OTLP --> OCOL["OpenTelemetry Collector / agent"]
    OCOL --> ARMS["ARMS: Distributed Tracing"]
    PM --> DASH["Dashboards / Alerts"]
    SLS --> DASH
    ARMS --> DASH
~~~

**Các điểm thiết kế:**

- **Application metrics** có thể được xuất qua endpoint Prometheus và thu thập bởi agent/scraper được Managed Service for Prometheus hỗ trợ. CloudMonitor có thể bổ sung quan sát tài nguyên ECS, hệ thống và dịch vụ cloud.
- **Application logs** thường được ghi ra stdout/stderr trong container. Log collector như **LoongCollector/Logtail** thu thập và chuyển tới **SLS** theo cấu hình cluster.
- **Distributed traces** được tạo bằng Micrometer Tracing/OpenTelemetry; ứng dụng xuất OTLP tới collector hoặc endpoint được ARMS hỗ trợ. Collector giúp chuẩn hóa giao thức, batching, sampling và quản trị thông tin xác thực.
- **Correlation ID** nên xuất hiện trong response header, log, và khi hữu ích trong span attribute. Nó đi qua dịch vụ con qua header đã thống nhất.
- Nên đặt các thành phần theo region/phạm vi dữ liệu được phép, kết hợp RAM permissions, chính sách truy cập mạng, dữ liệu lưu trữ và quản lý retention.

Tên sản phẩm, giao diện cấu hình và điều kiện hỗ trợ exporter có thể khác theo region hoặc phiên bản ACK/Spring Boot; triển khai thực tế cần đối chiếu tài liệu hiện hành của từng dịch vụ. Kiến trúc trên minh họa chức năng, không hàm ý một cấu hình duy nhất cho mọi môi trường.

## 3. Từ mục tiêu kinh doanh đến SLI, SLO và tín hiệu

Trước khi thêm metric, phải trả lời: **người dùng kỳ vọng điều gì, và khi nào hệ thống không đáp ứng?**

Với checkout-api, ví dụ:

- **SLI availability:** tỷ lệ yêu cầu checkout hợp lệ được xử lý thành công trong một khoảng thời gian.
- **SLI latency:** tỷ lệ request checkout có thời gian phản hồi dưới ngưỡng đã chọn hoặc phân vị độ trễ.
- **SLO:** ví dụ 99,9% request checkout hợp lệ thành công trong 30 ngày và 95% request hoàn tất trong 500 ms. Đây chỉ là mục tiêu minh họa; giá trị thật phải thống nhất với nhu cầu và năng lực hệ thống.
- **Error budget:** phần lỗi được chấp nhận trong cùng kỳ đo; ví dụ SLO thành công 99,9% cho phép tối đa 0,1% yêu cầu đủ điều kiện bị lỗi trong kỳ đo.

Cần thống nhất **mẫu số**. Không nên gộp mọi 4xx thành lỗi hệ thống: HTTP 400 do nhập sai là hành vi dự kiến; HTTP 429 do hệ thống tự giới hạn tải lại có thể ảnh hưởng trải nghiệm. Với nghiệp vụ đặt hàng, một HTTP 200 kèm kết quả nghiệp vụ không thành công chưa chắc là thành công của SLI. Hãy định nghĩa rõ quy tắc phân loại.

Hai phương pháp thực hành:

| Phương pháp | Dùng cho | Tín hiệu gợi ý |
|---|---|---|
| **RED**: Rate, Errors, Duration | HTTP/gRPC, API, worker service | Requests/s, error rate, P95/P99 latency |
| **USE**: Utilization, Saturation, Errors | CPU, memory, network, disk, connection pool | CPU usage/throttling, queue depth, saturation, lỗi tài nguyên |

Bổ sung **business metrics** khi có ý nghĩa: số đơn hàng hoàn tất, số thanh toán lỗi, thời gian xử lý đơn, số tác vụ tồn đọng. Business metrics nên gắn với sự kiện nghiệp vụ thật, tránh chỉ suy ra từ HTTP 200.

## 4. Thiết kế metrics đúng loại và đúng nhãn

### 4.1. Counter, Gauge, Histogram và Timer

| Loại | Ý nghĩa | Ví dụ checkout |
|---|---|---|
| **Counter** | Giá trị tích lũy không giảm giữa các lần reset tiến trình | Số thao tác checkout thành công/thất bại |
| **Gauge** | Giá trị có thể tăng/giảm tại một thời điểm | Số job đang chờ, số kết nối đang sử dụng |
| **Histogram** | Phân phối quan sát vào các bucket | Thời gian response cho PromQL histogram_quantile |
| **Timer** (Micrometer) | Đo thời gian, số lần, tổng thời gian; có thể xuất histogram | checkout duration |

Một bộ metric tối thiểu cho checkout-api:

| Metric khái niệm | Unit | Label có kiểm soát | Câu hỏi trả lời |
|---|---|---|---|
| HTTP request count | requests | service, route template, method, status | Lưu lượng và tỷ lệ lỗi tăng ở tuyến nào? |
| HTTP request duration | seconds | service, route template, method | P95/P99 latency tăng ở đâu? |
| Checkout outcome count | operations | operation, outcome | Tác vụ nghiệp vụ thất bại bao nhiêu? |
| DB connection pool usage | connections | pool name | Pool gần cạn kết nối không? |
| JVM heap / GC pauses | bytes / seconds | service, instance | Có áp lực heap hoặc GC không? |
| CPU throttling | seconds hoặc tỷ lệ | namespace, pod, container | Giới hạn CPU đang ảnh hưởng không? |
| Queue depth | items | queue name | Worker có đang theo kịp tải không? |

**Nhất quán đơn vị:** latency nên dùng giây trong Prometheus để kết hợp dễ với các hàm phân vị; dashboard có thể hiển thị milli-giây. Dùng tên có ý nghĩa và giữ ổn định giữa các phiên bản.

### 4.2. Cardinality và nguy cơ nổ chuỗi thời gian

**Cardinality** là số tổ hợp nhãn khác nhau của một metric. Ví dụ:

~~~text
service        = 4 giá trị
route          = 12 giá trị
method         = 4 giá trị
status         = 10 giá trị
environment    = 3 giá trị
--------------------------------
Tối đa lý thuyết = 4 × 12 × 4 × 10 × 3 = 5.760 series
~~~

Thêm label **userId** có 100.000 giá trị có thể làm số series tăng cực mạnh, gây áp lực bộ nhớ và chi phí lưu trữ. **Không dùng** orderId, traceId, correlationId, sessionId, path động hoặc email làm label của metric thông thường.

Thay vì **/orders/ab123/detail**, metric HTTP nên gắn route template **/orders/{orderId}/detail**. Với business outcome, dùng tập giá trị hữu hạn như **success**, **validation_error**, **dependency_timeout** thay vì message lỗi tự do.

**Trace ID có độ phân biệt cao** rất phù hợp để lưu trong log/span; chính vì vậy nó hầu như không phù hợp làm metric label.

### 4.3. Metrics trong Spring Boot với Micrometer

Trong Spring Boot 3.x, actuator cung cấp metrics tự động cho JVM, HTTP server và nhiều client/integration tùy dependency, cấu hình. Thêm dependency Maven (giả định Spring Boot BOM quản lý version):

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
  </dependency>
</dependencies>
~~~

Cấu hình application.yml:

~~~yaml
spring:
  application:
    name: checkout-api

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 100ms,300ms,500ms,1s,3s
~~~

Khi actuator Prometheus đã hoạt động, đường dẫn mặc định thường là **/actuator/prometheus** trên management port/context path tương ứng. Dùng:

~~~bash
curl -s http://localhost:8080/actuator/prometheus
~~~

Chỉ kiểm tra trong môi trường cho phép. Endpoint metrics có thể hé lộ topology, đường dẫn và thông tin nội bộ, nên cần hạn chế truy cập (Service nội bộ, NetworkPolicy, authentication nếu dùng). Khi đặt management port riêng, nhớ điều chỉnh cấu hình scrape.

**Ghi chú version:** tên thuộc tính Spring Boot và phiên bản registry có thể thay đổi; ví dụ được viết theo cách cấu hình thông dụng của Spring Boot 3.x. Luôn đối chiếu bản Spring Boot đang chạy.

### 4.4. Ghi metric nghiệp vụ bằng Java

Ví dụ một wrapper ghi số lần checkout và thời gian xử lý. Dùng nhãn **outcome** có tập giá trị cố định, không dùng exception message làm label:

~~~java
package com.example.checkout;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CheckoutTelemetry {

    private final MeterRegistry registry;

    public CheckoutTelemetry(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordCheckout(Runnable operation) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            operation.run();
        } catch (RuntimeException exception) {
            outcome = "error";
            throw exception;
        } finally {
            sample.stop(Timer.builder("checkout.operation.duration")
                    .description("Thời gian thực thi checkout")
                    .tag("operation", "place_order")
                    .tag("outcome", outcome)
                    .register(registry));

            Counter.builder("checkout.operation.count")
                    .tag("operation", "place_order")
                    .tag("outcome", outcome)
                    .register(registry)
                    .increment();
        }
    }
}
~~~

Hàm **recordCheckout** nhận một **Runnable** đại diện cho thao tác thật do ứng dụng truyền vào. Trong production, cần định nghĩa outcome theo nghiệp vụ rõ hơn: **success**, **business_rejection**, **dependency_error**, **internal_error**. Không nên coi mọi exception là cùng một loại lỗi nếu chúng có ý nghĩa khác nhau.

Timer của Micrometer sẽ tạo các chuỗi đo phù hợp với registry. Tên metric hiển thị trong Prometheus có thể được chuẩn hóa (dấu chấm thành gạch dưới, hậu tố đơn vị); xem output thực tế trước khi viết truy vấn.

### 4.5. Truy vấn PromQL tham khảo

Khi xuất **http.server.requests** từ Micrometer và bật histogram, các truy vấn PromQL điển hình là:

~~~promql
# Lưu lượng HTTP trung bình 5 phút
sum(rate(http_server_requests_seconds_count{application="checkout-api"}[5m]))
~~~

~~~promql
# Tỷ lệ HTTP 5xx trong 5 phút (0..1)
sum(rate(http_server_requests_seconds_count{
  application="checkout-api",status=~"5.."}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    application="checkout-api"}[5m])),
  0.000001
)
~~~

~~~promql
# P95 latency trong 5 phút, đơn vị giây
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      application="checkout-api"}[5m])
  )
)
~~~

Các label **application**, **status** và tên series ở trên là **ví dụ**. Nhãn application không tự động tồn tại trên mọi cấu hình; nó có thể do scraper/agent gắn hoặc common tags thiết lập. Cần kiểm tra chính xác output tại /actuator/prometheus trước khi áp dụng. Nếu chỉ có summary mà không có histogram bucket phù hợp, truy vấn histogram_quantile sẽ không hoạt động như ví dụ.

Truy vấn error ratio dùng **clamp_min** để tránh chia cho 0 khi không có lưu lượng; dashboard vẫn nên hiển thị trạng thái **no traffic/no data** rõ ràng thay vì xem 0 request là thành công tuyệt đối.

## 5. Thiết kế logs có cấu trúc và dễ điều tra

### 5.1. Từ dòng text sang sự kiện

Một dòng log yếu:

~~~text
ERROR Failed to call inventory
~~~

Một bản ghi tốt cung cấp thời điểm, môi trường, service, lỗi có ý nghĩa và liên kết truy vết:

~~~json
{
  "timestamp": "2026-11-29T06:10:43.219Z",
  "level": "ERROR",
  "service": "checkout-api",
  "environment": "production",
  "event": "inventory_reservation_failed",
  "message": "Inventory call timed out",
  "errorCode": "INVENTORY_TIMEOUT",
  "durationMs": 803,
  "route": "/api/orders/{orderId}/checkout",
  "traceId": "d3c8347b1c0842fe9ba6ff3eec7ce619",
  "spanId": "81f4d2b80c429dbc",
  "correlationId": "e2d809bf-4254-446b-9f83-b964c31cf1f8"
}
~~~

Dữ liệu trên hoàn toàn **minh họa**; không phải log thật. Định dạng JSON giúp SLS lập chỉ mục/query theo trường và dễ tổng hợp. Mỗi sự kiện cần thống nhất **event name**, **severity**, **timestamp UTC**, **service**, **environment**, **version**, **errorCode**, cùng trace/correlation ID nếu có.

Nên phân biệt:

- **DEBUG:** chi tiết khắc phục sự cố, thường bật có thời hạn.
- **INFO:** mốc nghiệp vụ/vận hành quan trọng, không ghi một INFO cho mọi dòng vòng lặp.
- **WARN:** tình huống bất thường có thể phục hồi.
- **ERROR:** thao tác thất bại, cần điều tra hoặc đã được xử lý bằng fallback.

Tránh ghi nhiều lần cùng một exception tại mọi tầng. Ví dụ tầng repository ghi ERROR rồi service/controller lại ghi cùng stack trace sẽ làm tăng chi phí và nhiễu cảnh báo; nên ghi tại ranh giới xử lý lỗi phù hợp.

### 5.2. Log fields nên có và không nên có

| Nên có | Không nên ghi trực tiếp |
|---|---|
| traceId, spanId, correlationId | API Key, RAM AccessKey Secret, token JWT, mật khẩu |
| service, version, environment | Toàn bộ Authorization/Cookie header |
| operation, errorCode, durationMs | Thông tin thanh toán/thẻ, nội dung PII không cần thiết |
| HTTP route template, status | URL chứa query token, email trong raw path |
| dependency name, timeout type | Full request/response body mặc định |
| deployment/pod metadata với quyền truy cập phù hợp | Dữ liệu khách hàng chưa được phép lưu |

Dùng masking, allowlist fields và retention theo loại dữ liệu. Logs không nên trở thành bản sao ngoài ý muốn của dữ liệu nghiệp vụ RDS/OSS.

### 5.3. Spring Boot logging và MDC

**MDC (Mapped Diagnostic Context)** cho phép gắn ngữ cảnh vào các dòng log trên thread đang xử lý. Khi ứng dụng tích hợp Micrometer Tracing, traceId/spanId có thể được đưa vào MDC thông qua bridge và log configuration.

Cấu hình cơ bản với SLF4J/Logback (mẫu Spring Boot 3.x):

~~~yaml
spring:
  application:
    name: checkout-api

logging:
  pattern:
    level: "%5p [traceId=%X{traceId:-},spanId=%X{spanId:-},correlationId=%X{correlationId:-}]"
~~~

**Định dạng trên tạo tiền tố cho log text**, không tự biến mọi log thành JSON. Nếu chọn structured JSON logging, hãy dùng encoder/formatter phù hợp với Spring Boot và pipeline SLS của dự án, rồi đưa các MDC fields vào output JSON. Đừng dựa vào regex parse log text trong dài hạn nếu có thể xuất fields có cấu trúc ngay từ đầu.

### 5.4. Thu thập logs trên ACK và ECS

Với ACK, cách phổ biến là ứng dụng ghi stdout/stderr, collector chạy trên node/cluster nhận log container và chuyển tới **SLS Logstore**. Tránh ghi trực tiếp vào file bên trong container nếu không có cơ chế rotate/volume/collector, vì Pod có thể bị xóa và file mất theo.

Với ECS, có thể dùng agent thu thập file log hoặc journal theo cấu hình hệ điều hành. Trong cả hai trường hợp, kiểm tra:

1. Timestamp và timezone (ưu tiên UTC theo chuẩn ISO-8601).
2. Metadata đúng: cluster, namespace, pod, node, service, environment, version.
3. Thời gian từ khi log sinh ra tới khi có thể tìm được trong SLS.
4. Quyền đọc Logstore, quyền truy vấn dữ liệu giữa các team/tenant.
5. Chính sách rotate, retention và chi phí index/query.

Nếu log không được thu thập trong lúc collector lỗi, cần biết khả năng buffer, mất dữ liệu có thể xảy ra, và alert được thiết kế cho chính pipeline telemetry.

## 6. Distributed tracing: trace, span và propagation

### 6.1. Phân biệt trace và span

Một **trace** là tập hợp spans thuộc cùng một luồng xử lý phân tán. Mỗi **span** mô tả một thao tác có thời gian bắt đầu/kết thúc, tên, attributes, status và quan hệ cha/con. Trace ID thường là chuỗi hex 128-bit; span ID thường là chuỗi hex 64-bit theo chuẩn W3C/OpenTelemetry. Tracing không có nghĩa mọi thao tác chắc chắn được ghi, vì có thể bị sampling hoặc mất telemetry.

Ví dụ với một giao dịch checkout:

~~~mermaid
flowchart TD
    T["Trace: POST /checkout"] --> S1["Span A: ALB → checkout-api"]
    S1 --> S2["Span B: checkout.validate"]
    S1 --> S3["Span C: HTTP POST inventory-api/reserve"]
    S3 --> S4["Span D: inventory.reserve"]
    S4 --> S5["Span E: DB query"]
    S1 --> S6["Span F: save order to RDS"]
~~~

Khi tổng request mất 1,2 giây, trace cho biết chính xác nhánh nào dài bất thường; logs tại span đó giải thích lỗi như **connection timeout** hoặc **pool exhausted**.

Một span tốt có:

- **Tên thao tác ổn định:** ví dụ **POST /api/orders/{id}/checkout**, **inventory.reserve**, **db.query**.
- **Duration:** đo tự động theo vòng đời thao tác.
- **Status:** bình thường hoặc lỗi; không dùng mọi business rejection làm exception nếu đó là hành vi dự kiến.
- **Attributes có kiểm soát:** http.request.method, http.response.status_code, server.address, db.system, dependency.
- **Events khi cần:** retry hoặc cache miss. Tránh đính kèm payload thô hoặc ID khách hàng.

Không thêm từng iteration của một vòng lặp nhỏ thành span mới nếu gây quá tải. Một span cần cung cấp thông tin giúp giải thích hiệu năng hoặc lỗi.

### 6.2. W3C Trace Context

Chuẩn phổ biến để nối trace qua HTTP là header **traceparent**, có cấu trúc:

~~~text
traceparent: 00-d3c8347b1c0842fe9ba6ff3eec7ce619-81f4d2b80c429dbc-01
~~~

Các phần gồm **version – trace ID – parent span ID – trace flags**. Header **tracestate** có thể mang dữ liệu thêm của nhà cung cấp/ứng dụng theo chuẩn. **Baggage** là cơ chế khác để truyền key/value ngữ cảnh, nhưng phải hạn chế dữ liệu và độ dài để tránh lộ thông tin hoặc tốn băng thông.

Spring Boot dùng Micrometer Tracing/OpenTelemetry có thể hỗ trợ tạo/tiếp nhận trace context và truyền tiếp qua các HTTP client được framework instrument. **Đừng tự tạo trace ID từ UUID rồi gắn vào MDC để giả vờ có distributed trace**; cần context propagation và exporter thật sự.

**Điểm cần kiểm tra:** nếu service A có traceId khác service B cho cùng một request, có thể A tạo HTTP client thủ công không được instrument, worker queue không truyền metadata, hoặc reverse proxy đã bỏ header. Cần đánh giá theo từng protocol HTTP/gRPC/messaging.

### 6.3. Tích hợp Micrometer Tracing với OTLP

Mẫu dependency cho Spring Boot 3.x dùng OpenTelemetry bridge:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-otel</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
</dependencies>
~~~

Ví dụ cấu hình ứng dụng xuất trace OTLP/HTTP tới collector nội bộ của ACK:

~~~yaml
spring:
  application:
    name: checkout-api

management:
  tracing:
    sampling:
      probability: 0.20
  otlp:
    tracing:
      endpoint: "http://otel-collector.monitoring.svc.cluster.local:4318/v1/traces"
~~~

**0.20** nghĩa là lấy mẫu khoảng 20% request theo chính sách sampling tương ứng; không có nghĩa chắc chắn nhận đúng 20% ở mọi khoảng thời gian ngắn. Trong lab có thể đặt 1.0 tạm thời để kiểm tra; production cần xác định volume/chi phí và khả năng tìm lỗi hiếm.

Ví dụ chỉ mô tả **collector nhận OTLP/HTTP nội bộ**. Để xuất từ collector sang Alibaba Cloud ARMS, cấu hình exporter đúng endpoint, authentication, region của ARMS theo tài liệu tích hợp; không dùng thông tin endpoint/credential suy đoán. Với TLS, môi trường production nên dùng HTTPS hoặc bảo vệ transport nội bộ, cùng secret handling phù hợp.

Dùng **RestClient.Builder**, **WebClient.Builder** hoặc template do Spring Boot quản lý sẽ thuận lợi hơn cho instrumentation và propagation. Nếu tạo HTTP client mới thủ công ở các lớp nghiệp vụ, phải kiểm tra traceparent có được đưa vào request outbound thực tế không.

### 6.4. Tạo span nghiệp vụ

Auto-instrumentation nhìn thấy HTTP request và một số client, nhưng không hiểu chi tiết như bước **đặt giữ hàng**. Có thể dùng Micrometer Observation:

~~~java
package com.example.checkout;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
public class InventoryReservation {

    private final ObservationRegistry observations;
    private final InventoryGateway inventoryGateway;

    public InventoryReservation(
            ObservationRegistry observations,
            InventoryGateway inventoryGateway) {
        this.observations = observations;
        this.inventoryGateway = inventoryGateway;
    }

    public void reserve(String sku, int quantity) {
        Observation.createNotStarted("inventory.reserve", observations)
                .lowCardinalityKeyValue("operation", "reserve")
                .observe(() -> inventoryGateway.reserve(sku, quantity));
    }
}
~~~

**InventoryGateway** là interface nghiệp vụ do dự án định nghĩa, không phải lớp có sẵn của Spring Boot. Mã dùng Observation tạo ngữ cảnh quan sát; khi tracing bridge hoạt động, observation có thể sinh span. Không gắn **sku** làm low-cardinality key mặc định nếu SKU có số lượng lớn; nếu cần điều tra một mã cụ thể, dùng dữ liệu nghiệp vụ/log an toàn hoặc attribute có chính sách riêng.

### 6.5. Thread pool và tác vụ bất đồng bộ

MDC và trace context thường gắn với luồng thực thi hiện tại. Khi gọi **@Async**, CompletableFuture, thread pool tự tạo hoặc phát message tới queue, context có thể mất nếu không có cơ chế truyền qua.

- Với **HTTP**, sử dụng client đã instrument và kiểm tra header traceparent.
- Với **Executor**, dùng cơ chế context propagation được Micrometer/Spring hỗ trợ (ví dụ task decoration/context snapshot) tương ứng với phiên bản thực tế.
- Với **queue**, truyền trace context qua message metadata rồi tiếp nhận ở consumer.
- Với **scheduled jobs** không có incoming request, tạo trace/root span mới và có thể dùng jobRunId để liên kết chuỗi công việc.

Tránh chép nguyên toàn bộ MDC từ một request sang thread tái sử dụng mà không clear: điều đó có thể khiến correlation ID của người A xuất hiện trong log của người B.

## 7. Correlation ID: nối logs, traces và các hệ thống ngoài

### 7.1. Đừng nhầm các loại ID

| ID | Nguồn tạo thông thường | Phạm vi / mục đích |
|---|---|---|
| **traceId** | Tracing instrumentation | Một distributed trace theo mô hình OpenTelemetry |
| **spanId** | Tracing instrumentation | Một span cụ thể trong trace |
| **correlationId** | Edge gateway hoặc backend ứng dụng | Nhóm các log/sự kiện liên quan theo chính sách hệ thống |
| **requestId** | ALB, gateway, framework hoặc service | Một request tại một ranh giới cụ thể; có thể đổi ở downstream |
| **orderId / jobId** | Hệ thống nghiệp vụ | Định danh đối tượng/công việc, thường tồn tại lâu hơn request |

Một correlation ID có thể trùng với request ID trong hệ thống đơn giản, nhưng hai khái niệm không mặc định giống nhau. Một quy trình nghiệp vụ bất đồng bộ có thể kéo dài qua **nhiều trace ID**, trong khi business ID/job ID hoặc correlation ID dùng để liên kết toàn bộ vòng đời. Ngược lại, trong một request đồng bộ đơn giản, trace ID thường đủ cho phần lớn điều tra kỹ thuật.

**Quy ước đề xuất cho ví dụ bài học:**

- Header ứng dụng: **X-Correlation-ID**.
- Trace context giữa service: **traceparent** (theo W3C).
- Khi ghi log: **traceId**, **spanId**, **correlationId** là các trường riêng.
- Khi trả HTTP response: trả **X-Correlation-ID** để bộ phận hỗ trợ có thể yêu cầu người dùng cung cấp mã.
- Khi tạo sự kiện bất đồng bộ: lưu businessJobId và metadata trace/correlation đã lọc theo nhu cầu.

### 7.2. Vòng đời correlation ID

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as ALB / Edge
    participant C as checkout-api
    participant I as inventory-api
    participant L as Logs / SLS
    U->>A: POST /checkout
    Note over A: Chuẩn hóa / tạo correlation ID
    A->>C: X-Correlation-ID + traceparent
    C->>I: X-Correlation-ID + traceparent
    I->>L: Log correlationId + traceId + spanId
    I-->>C: Result
    C->>L: Log lỗi/thành công + correlationId
    C-->>U: HTTP status + X-Correlation-ID
~~~

**Ranh giới tin cậy:** với API công khai, không nên tin vô điều kiện X-Correlation-ID do client tự gửi. Edge gateway có thể tạo lại hoặc xác minh, giới hạn định dạng/độ dài và xóa header không hợp lệ trước khi chuyển tiếp. Chỉ tin ID từ upstream đã xác thực và trong mạng được kiểm soát.

### 7.3. Filter Java để thiết lập correlation ID

Ví dụ dùng Spring Boot 3.x (Jakarta Servlet). Filter nhận header đã qua lớp edge đáng tin cậy, hoặc sinh UUID mới nếu không có/không hợp lệ:

~~~java
package com.example.checkout;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class CorrelationIdFilter extends OncePerRequestFilter {

    private static final String HEADER = "X-Correlation-ID";
    private static final String MDC_KEY = "correlationId";
    private static final Pattern SAFE_ID =
            Pattern.compile("^[A-Za-z0-9._:-]{8,64}$");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String incoming = request.getHeader(HEADER);
        String correlationId =
                incoming != null && SAFE_ID.matcher(incoming).matches()
                        ? incoming
                        : UUID.randomUUID().toString();

        response.setHeader(HEADER, correlationId);

        try (MDC.MDCCloseable ignored =
                     MDC.putCloseable(MDC_KEY, correlationId)) {
            chain.doFilter(request, response);
        }
    }
}
~~~

Lưu ý về ví dụ:

1. Filter không thể biết header đến từ **client công khai** hay **trusted edge** chỉ bằng regex. Tại ingress, cần cấu hình rõ việc tạo/ghi đè header; nếu backend trực tiếp nhận Internet, nên **luôn sinh mới** thay vì tin header do client gửi.
2. **MDC.putCloseable** đảm bảo xóa giá trị do filter đặt khỏi thread khi hoàn tất đoạn xử lý. Với async dispatch và thread pool, vẫn cần propagation riêng.
3. Code chỉ tạo và trả **correlation ID**, không tạo trace span. Trace ID do tracing instrumentation quản lý.
4. Với request qua hệ thống message, hãy chuyển ID qua header/properties của message theo quy ước.
5. Nếu hệ thống hỗ trợ nhiều loại client hoặc proxy, bảo vệ khỏi header injection bằng cách cho phép ký tự và độ dài hữu hạn.

Một downstream service Java có thể chuyển X-Correlation-ID qua outgoing HTTP header. Hạn chế tự truyền bằng cách sao chép mọi HTTP header inbound, vì việc đó có thể làm lộ cookie, Authorization hoặc nội dung không phù hợp.

### 7.4. Tìm sự kiện trong SLS

Với SLS Logstore đã index trường correlationId, quy trình điều tra thông thường:

1. Người dùng cung cấp X-Correlation-ID từ phản hồi lỗi.
2. Tìm chính xác correlationId trong khoảng thời gian, region và Logstore thích hợp.
3. Lấy traceId/spanId liên quan từ bản ghi, rồi mở trace tương ứng trên ARMS.
4. Kiểm tra các bản ghi của inventory-api, checkout-api và tình trạng cơ sở dữ liệu tại cùng thời điểm.
5. Đối chiếu metrics để đánh giá đây là một lỗi đơn lẻ hay sự cố diện rộng.

Ví dụ truy vấn mang tính minh họa (cú pháp lọc/index cụ thể phụ thuộc cấu hình SLS):

~~~text
correlationId: "e2d809bf-4254-446b-9f83-b964c31cf1f8"
~~~

Thời gian xuất hiện trên SLS có thể chậm hơn thời điểm ghi log. Đừng tự kết luận thiếu bản ghi là ứng dụng không chạy khi collector đang chậm hoặc log đã bị lọc.

## 8. Truy vết từ alert đến nguyên nhân gốc

Giả sử cảnh báo báo **5xx rate checkout-api > 2% trong 10 phút**. Đây là một ngưỡng minh họa, không phải tiêu chuẩn chung.

**Bước 1 — Kiểm tra metric:** xác minh request rate, error ratio, P95/P99 latency và mức tải ACK/RDS. Nếu 5xx tăng cùng lúc P99 tăng, có thể nghi ngờ nghẽn phụ thuộc hơn là lỗi validation.

**Bước 2 — Khoanh vùng tuyến:** so sánh **/api/orders/{orderId}/checkout** với các route khác. Xem phiên bản image/pod nào xuất hiện sau lần deploy gần nhất.

**Bước 3 — Chọn trace chậm/lỗi:** trên ARMS hoặc hệ thống tracing, tìm trace được lấy mẫu của tuyến checkout. So sánh thời gian span HTTP inventory với các span DB và logic nội bộ.

**Bước 4 — Mở log cùng traceId/correlationId:** trong SLS, tìm bản ghi có errorCode **INVENTORY_TIMEOUT**; kiểm tra tên dependency, retry count và timeout configuration. Không cần in toàn bộ dữ liệu đơn hàng.

**Bước 5 — Kiểm tra backend:** trên inventory-api xem thread pool, DB connection pool, CPU throttling, số lỗi 429/5xx, dịch vụ RDS/Tair và thay đổi topology.

**Bước 6 — Kết luận có kiểm chứng:** ví dụ chỉ kết luận "pool RDS cạn" khi có metric pool saturation, lỗi timeout và trace DB span phù hợp. Nếu chỉ một trace chậm, không được tự suy ra toàn hệ thống chậm.

**Bước 7 — Khắc phục và xác minh:** triển khai cải tiến, đo lại error ratio và P95/P99, xác định alert hết vi phạm và không có regression sau một khoảng giám sát đã thống nhất.

Bảng giúp liên kết tín hiệu trong cùng tình huống:

| Câu hỏi | Metrics | Traces | Logs / correlation |
|---|---|---|---|
| Lỗi xảy ra thường xuyên không? | Error rate, requests/s | Một tập trace lỗi có tính đại diện | Đếm sự kiện lỗi theo errorCode |
| Chậm ở đâu? | P95/P99 theo route/service | Thời gian từng span | Log thời điểm timeout |
| Ảnh hưởng bản triển khai nào? | Series theo deployment/version | Span resource/service.version | Pod/image version trong log |
| Ai cần được hỗ trợ? | Không đưa userId thành label | Trace được phép truy cập theo quyền | Correlation ID từ phản hồi người dùng |
| Lỗi có tái diễn không? | Trend sau khi sửa | So sánh trace trước/sau | Tìm cùng errorCode theo thời gian |

**Cảnh giác sampling:** nếu chỉ lấy mẫu 10% traces, một request lỗi cụ thể có thể không có trace. Vẫn cần logs có cấu trúc và correlation ID đủ để điều tra. Nếu muốn tăng cơ hội lưu trace lỗi, xem xét tail-based sampling tại collector, chi phí và yêu cầu giữ dữ liệu tạm thời; không coi sampling mặc định là đủ cho mọi incident.

## 9. Thiết kế dashboards và alerts có thể hành động

### 9.1. Dashboard theo đối tượng sử dụng

Một dashboard tốt phục vụ câu hỏi cụ thể:

| Dashboard | Tập trung |
|---|---|
| **SLO / Product** | Availability SLI, latency SLI, error budget, tác động người dùng |
| **Service RED** | Requests/s, error rate, P50/P95/P99, top routes/errors |
| **Infrastructure USE** | CPU, memory, network, pod restarts, throttling, node pressure |
| **Dependencies** | RDS connection/pool saturation, Redis latency, OSS errors, downstream HTTP |
| **Telemetry health** | Scrape failures, collector queue, exporter errors, log ingestion delay |

Nên có bộ lọc service, environment, region, cluster và version; tránh để dashboard phụ thuộc vào pod name biến động quá nhiều. Khi cần truy sâu mới lọc theo Pod hoặc trace ID trong log/tracing.

### 9.2. Alert dựa trên triệu chứng và hậu quả

Một ngưỡng CPU trên 80% có thể chỉ là tình trạng sử dụng tài nguyên bình thường. Alert quan trọng nên gắn với **tác động người dùng hoặc nguy cơ vi phạm SLO**.

Ví dụ:

- **Page:** tỷ lệ checkout thất bại trong 5–10 phút vượt ngưỡng có ý nghĩa và đủ số request, hoặc error-budget burn rate quá cao.
- **Ticket:** P95 latency tăng liên tục khi traffic ổn định nhưng chưa vi phạm nghiêm trọng.
- **Infrastructure warning:** CPU throttling cao và P95 xấu đi, hoặc DB pool saturation có xu hướng kéo dài.
- **Telemetry warning:** mất scrape/collector trong thời gian đủ dài; tránh mặc định "không có lỗi" khi nguồn dữ liệu im lặng.

Alert phải có ít nhất: mô tả tác động, service/region, dashboard, liên kết log/trace khi có, runbook, owner và điều kiện giải quyết. Dùng **grouping**, **deduplication**, thời gian chờ (**for**) và inhibition để tránh alert storm khi một sự cố phụ thuộc khiến nhiều dịch vụ cùng báo.

### 9.3. Ví dụ alert PrometheusRule trên ACK

Đây là YAML minh họa nếu cluster đã cài **Prometheus Operator/CRD PrometheusRule** và pipeline Managed Service for Prometheus có thể đọc rule tương ứng. Không phải mọi bản ACK đều tự có CRD này:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-api-slo
  namespace: monitoring
spec:
  groups:
    - name: checkout-api
      rules:
        - alert: CheckoutHighErrorRate
          expr: |
            (
              sum(rate(http_server_requests_seconds_count{
                application="checkout-api",status=~"5.."}[10m]))
              /
              clamp_min(
                sum(rate(http_server_requests_seconds_count{
                  application="checkout-api"}[10m])),
                0.000001
              )
            ) > 0.02
            and
            sum(rate(http_server_requests_seconds_count{
              application="checkout-api"}[10m])) > 1
          for: 5m
          labels:
            severity: warning
            service: checkout-api
          annotations:
            summary: "Checkout 5xx vượt 2%"
            description: "Kiểm tra error rate, P95 và traces của checkout-api."
~~~

**Tất cả ngưỡng, label và tên metric là ví dụ.** Biểu thức giả định có nhãn **application** và status trong cùng chuỗi HTTP; cần đối chiếu metric thực tế. Điều kiện request rate > 1 requests/s hạn chế báo giả khi lưu lượng quá thấp, nhưng có thể bỏ sót sự cố nghiêm trọng ở dịch vụ có lưu lượng nhỏ. Cân nhắc nhiều cửa sổ và error budget burn-rate thay cho một ngưỡng cố định khi vận hành quy mô lớn.

## 10. Kiểm soát chi phí và độ tin cậy của telemetry

Quan sát hệ thống cũng tiêu thụ tài nguyên. Trên Alibaba Cloud, chi phí phụ thuộc lượng dữ liệu ghi, thời gian lưu, mức index, truy vấn, metric cardinality, số lượng spans và các gói dịch vụ đang dùng.

### 10.1. Ước lượng khối lượng

Ví dụ **minh họa**, không phải báo giá:

~~~text
Ứng dụng ghi 400 log/s, trung bình 500 bytes/log:
400 × 500 = 200.000 bytes/s (khoảng 0,2 MB/s)
Một ngày ≈ 17,28 GB log thô, trước nén, index, replication.

Metric: 1000 series mới × 2 bytes/sample là sai về mặt dự toán
vì còn overhead, metadata, chỉ mục và chính sách retention.
Cần dùng kích thước và pricing thực đo của hệ thống lưu trữ.
~~~

Nếu bổ sung 10.000 giá trị userId vào metric label, khối lượng metric có thể tăng theo cấp số nhân. Nếu giữ 100% traces cho mọi request, lượng spans có thể tăng rất mạnh trong giờ cao điểm. Vì vậy phải lập dự toán theo **samples/s**, **series count**, **spans/s**, **logs GB/day** và retention.

### 10.2. Sampling traces và giảm nhiễu logs

- **Head sampling:** quyết định lấy mẫu ở gần đầu trace; dễ triển khai, chi phí thấp hơn, có thể bỏ sót request lỗi hiếm.
- **Tail sampling:** quyết định sau khi nhìn thấy phần lớn/toàn bộ trace; có thể ưu tiên lỗi, request chậm nhưng đòi hỏi collector giữ dữ liệu tạm và tài nguyên lớn hơn.
- **Log sampling:** cân nhắc chỉ lấy mẫu DEBUG/INFO có tần suất cao; ERROR quan trọng nên có chính sách riêng. Không bỏ sự kiện cần cho audit/bảo mật chỉ vì muốn giảm chi phí.
- **Metric aggregation:** dùng histogram và counter để nắm phân phối/xu hướng thay vì ghi một dòng log cho mọi sample.

Sampling quyết định **độ đầy đủ của dữ liệu**. Khi điều tra phải biết trace/log nào có thể đã bị lọc; không diễn giải dữ liệu lấy mẫu như toàn bộ request mà không tính điều chỉnh xác suất.

### 10.3. Bảo vệ pipeline quan sát

Telemetry pipeline có thể gặp nghẽn hoặc mất kết nối. Ứng dụng không nên treo request nghiệp vụ chỉ vì backend observability chậm.

Kiến trúc tốt:

- Ghi metric và spans bằng đường đi non-blocking khi có thể.
- Batching và giới hạn queue/bộ nhớ ở collector; có metrics về dropped spans/logs.
- Nếu collector không khả dụng, có chiến lược retry/buffer phù hợp, có giới hạn, không chặn vô hạn.
- Có dashboard cho ingestion lag, exporter failure, scrape errors và storage quota.
- Cấu hình retention và quyền đọc/ghi riêng cho logs, metrics, traces; tránh một API Key có quyền quá rộng.

Khi cần audit bắt buộc không thể mất, hãy thiết kế **audit trail bền vững** tách khỏi log thông thường. Không coi stdout/SLS logs không có cam kết giao dịch là nguồn duy nhất cho bằng chứng nghiệp vụ pháp lý.

## 11. An toàn thông tin và quản trị dữ liệu

Telemetry có thể chứa thông tin nhạy cảm. Dữ liệu càng dễ truy vấn càng cần được bảo vệ đúng mức:

1. **Secrets:** không ghi token, password, API Key, connection string đầy đủ hoặc header Authorization.
2. **PII:** mask/redact email, số điện thoại, địa chỉ, định danh người dùng; xác định mục đích và thời hạn lưu.
3. **ID nghiệp vụ:** orderId/jobId trong logs/traces chỉ dùng khi cần thiết và có quyền truy cập phù hợp; tuyệt đối tránh đưa vào metric label có cardinality cao.
4. **Trace attributes:** không lưu raw SQL cùng tham số nhạy cảm, request body hoặc object serialization ngoài kiểm soát.
5. **Truy cập:** áp dụng RAM, quyền theo namespace/project/Logstore, tách prod/dev, audit truy cập dữ liệu quan sát.
6. **Khu vực lưu trữ:** cân nhắc yêu cầu nơi đặt dữ liệu khi chọn region của ARMS, SLS, Prometheus và backend tương ứng.
7. **Retention:** định nghĩa riêng logs, traces, metrics theo nhu cầu điều tra, chi phí và tuân thủ.
8. **Headers:** chỉ truyền correlation/trace context sau khi xác định ranh giới tin cậy, giới hạn ký tự và kích thước.

Đối với request đi ra Internet hoặc sang đối tác, quyết định rõ có truyền traceparent/baggage/correlation ID hay không; không mặc định phát tán toàn bộ nội dung baggage ra dịch vụ ngoài.

## 12. Runbook ngắn cho các tình huống thường gặp

| Hiện tượng | Kiểm tra ưu tiên | Cách xử lý dựa trên bằng chứng |
|---|---|---|
| P95 tăng nhưng CPU thấp | Trace spans, DB/query, network, connection pool | Xác định dependency hoặc queue đang chờ; sửa timeout/pool/query sau khi có số đo |
| HTTP 5xx tăng sau deploy | Metrics theo version, traces lỗi, logs errorCode | So sánh old/new revision, xem rollback khi impact cao |
| SLS không thấy log một Pod | stdout, collector status, permissions, pipeline lag | Khôi phục thu thập, xác định khoảng dữ liệu đã mất |
| Trace bị tách ở hai service | traceparent, HTTP client instrumentation, proxy config | Sửa propagation và kiểm tra một trace end-to-end |
| Logs có correlationId nhưng trace không tồn tại | Sampling, exporter errors, retention, trace ID | Dùng logs điều tra, cân nhắc chính sách sampling |
| Số series metric tăng đột ngột | Labels mới, pod churn, URI động, user/order ID | Bỏ nhãn high cardinality, giới hạn dimension |
| Cảnh báo CPU liên tục không có lỗi | Traffic dự kiến, auto-scaling, P95, saturation | Điều chỉnh mức ưu tiên/điều kiện alert |
| Log chứa thông tin nhạy cảm | MDC, access log, request logging, serialization | Dừng ghi, kiểm soát truy cập, xử lý dữ liệu đã lưu theo quy trình |
| Pod restart nhưng không có application ERROR | OOMKilled, node events, kubelet, memory limits | Xem events và infrastructure metrics ngoài ứng dụng |
| Collector hoạt động nhưng không thấy spans ở ARMS | Exporter endpoint/credential/region, sampler, queue | Kiểm tra telemetry health và cấu hình kết nối |

**Nguyên tắc:** không suy ra nguyên nhân chỉ từ một tín hiệu. Ví dụ Pod restart và CPU cao không chứng minh CPU là nguyên nhân; Kubernetes events có thể cho thấy OOMKilled hoặc liveness failure.

## 13. Bài thực hành: quan sát checkout-api trên ACK

Mục tiêu là tạo một luồng end-to-end có thể tái hiện và truy tìm từ alert đến request. Bài lab yêu cầu một Spring Boot 3.x/Java 17, một service backend giả lập và một môi trường ACK có quyền sử dụng dịch vụ observability tương ứng. Có thể thực hiện bước ứng dụng cục bộ trước, sau đó tích hợp SLS/ARMS/Managed Service for Prometheus theo quyền môi trường.

### Bước 1 — Lập thiết kế telemetry

Liệt kê ba API quan trọng, ghi SLI và ngưỡng SLO minh họa. Đặt tên service nhất quán: **checkout-api**, **inventory-api**, environment và region. Chọn trường log chung **timestamp, level, event, service, traceId, spanId, correlationId, errorCode**.

### Bước 2 — Bật metrics

Thêm Actuator + Prometheus registry. Mở **/actuator/prometheus** chỉ cho mạng nội bộ. Gọi API và xác nhận có request count, latency series và JVM metrics. Bổ sung CheckoutTelemetry để ghi business outcomes. Kiểm tra không có userId/orderId trong metric labels.

### Bước 3 — Bật tracing

Thêm Micrometer Tracing bridge, OTLP exporter và endpoint collector đúng môi trường. Dùng HTTP client Spring được instrument, tạo observation **inventory.reserve**. Gửi request checkout, kiểm tra spans giữa checkout-api và inventory-api có cùng traceId khi được sampled.

### Bước 4 — Gắn correlation ID

Thêm CorrelationIdFilter trên hai dịch vụ. Chuẩn hóa header **X-Correlation-ID** ở ingress hoặc tại public edge. Gửi một request có lỗi, lấy ID từ HTTP response header và tìm đúng log bằng ID đó. Xác minh traceId/spanId xuất hiện trong log của mỗi service khi tracing đang hoạt động.

### Bước 5 — Kết nối Alibaba Cloud

- Thiết lập collector log trên ACK để chuyển container logs tới SLS; xác nhận Logstore có index cho correlationId, traceId, service và errorCode.
- Thiết lập Managed Service for Prometheus hoặc scraper tương ứng để thu metric application; xem trực tiếp tên series/labels.
- Thiết lập collector/agent OTLP và exporter được ARMS hỗ trợ; xác minh thấy service map/trace.
- Đặt quyền RAM, egress network, retention, region và quản lý secret của pipeline observability.

### Bước 6 — Mô phỏng lỗi

Tạo tình huống inventory-api trả HTTP 503 hoặc sleep vượt timeout, trong môi trường không ảnh hưởng khách hàng thật. Quan sát:

1. Error rate và P95 latency tăng trên dashboard.
2. Span gọi inventory chiếm nhiều thời gian hoặc có lỗi.
3. Log tại checkout-api và inventory-api có cùng correlationId.
4. Trace ID được giữ qua downstream khi tracing không bị sampling bỏ qua.
5. ErrorCode và version giúp khoanh vùng; không có dữ liệu nhạy cảm trong log.

### Bước 7 — Kiểm tra alerts và tài liệu điều tra

Tạo rule alert trên môi trường lab, xác nhận trạng thái firing/resolved trong điều kiện ngưỡng. Viết runbook một trang gồm biểu đồ cần xem, truy vấn SLS theo correlationId, cách tìm trace ARMS, owner, cách giảm tác động và kiểm tra sau khi khắc phục.

### Bước 8 — Nghiệm thu

Bài lab đạt yêu cầu khi:

- Tìm được ít nhất một request thành công và một request lỗi từ correlation ID trong log.
- Traces nối được ít nhất hai service bằng W3C trace context khi cả hai được lấy mẫu.
- Dashboard hiển thị traffic, error rate, latency và có phân biệt no-data.
- Một incident có thể được điều tra từ metric → trace → log; kết luận có bằng chứng.
- Không có ID có cardinality cao trong metric labels, không log API Key/PII.
- Có mô tả rõ chính sách sampling, retention, quyền truy cập và xử lý telemetry bị mất.

## 14. Câu hỏi tự kiểm tra

1. Tại sao gắn traceId vào Prometheus label là ý tưởng không tốt dù rất tiện để tìm một request?
2. Hai request có cùng correlationId nhưng traceId khác nhau có phải luôn là lỗi không? Nêu ví dụ quy trình bất đồng bộ.
3. Vì sao service có HTTP 200 từ health check nhưng vẫn vi phạm SLO checkout?
4. Khi trace đứt ở inventory-api, bạn sẽ kiểm tra yếu tố nào trước: sampling, traceparent, HTTP client hay exporter?
5. Một trace bị sampling bỏ qua thì điều tra lỗi được hỗ trợ bởi những tín hiệu nào?
6. Vì sao không nên gọi upstream API để kiểm tra trực tiếp trong liveness probe của từng Pod?
7. Khi SLS mất log trong 15 phút, dashboard business vẫn bình thường, điều gì khiến bạn phải coi đây là một sự cố telemetry?
8. Một alert CPU > 80% có thể gây ồn như thế nào, và bạn sẽ bổ sung điều kiện gì?
9. Log có orderId và email người dùng giúp điều tra nhanh hơn, nhưng cần điều kiện quản trị gì để được ghi?
10. Khi worker xử lý message từ queue, correlation ID và trace context nên được truyền ra sao để không rơi vào nhầm request khác?

## Tài liệu tham khảo

- [Alibaba Cloud Application Real-Time Monitoring Service (ARMS)](https://www.alibabacloud.com/help/en/arms/): theo dõi hiệu năng ứng dụng, distributed tracing và tích hợp quan sát.
- [Alibaba Cloud Simple Log Service (SLS)](https://www.alibabacloud.com/help/en/sls/): thu thập, lập chỉ mục, truy vấn và quản lý logs.
- [Alibaba Cloud Managed Service for Prometheus](https://www.alibabacloud.com/help/en/prometheus/): thu thập và phân tích Prometheus metrics trên Alibaba Cloud.
- [Alibaba Cloud CloudMonitor](https://www.alibabacloud.com/help/en/cms/): monitoring tài nguyên/dịch vụ nền tảng.
- [Spring Boot Reference – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation và tích hợp Spring.
- [Spring Boot Reference – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): meter, registry, HTTP/JVM metrics.
- [Spring Boot Reference – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, context propagation, OTLP.
- [OpenTelemetry – Signals](https://opentelemetry.io/docs/concepts/signals/): logs, metrics và traces.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): cấu trúc và propagation của traceparent/tracestate.
- [Prometheus – Metric and Label Naming](https://prometheus.io/docs/practices/naming/): đặt tên và kiểm soát label/cardinality.
- [Kubernetes – Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): logging của containers và nodes.
