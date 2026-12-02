# Thu thập log ECS, container và ứng dụng Java

Một dịch vụ Spring Boot chạy trên **Alibaba Cloud ECS** có thể gặp lỗi HTTP 500 mà log nằm rải rác ở nhiều máy. Khi chuyển sang **Container Service for Kubernetes (ACK)**, Pod bị thay thế khiến việc xem log bằng `kubectl logs` không còn đủ để điều tra sự cố quá khứ. Trong khi đó, người trực vận hành cần trả lời nhanh: request nào thất bại, trên instance/Pod nào, do lỗi Java hay RDS/OSS, và lỗi có lan sang các dịch vụ khác không?

Bài học thuộc chương **Quan sát hệ thống** của module **CLOUD_PROVIDERS_ALIBABA**. Phù hợp mục tiêu xây dựng và vận hành ứng dụng Java trên Alibaba Cloud — từ VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và sự kiện — bài hướng dẫn chuẩn hóa log Java, thu thập tập trung từ ECS/container bằng **LoongCollector** (thế hệ mới của Logtail), lưu và phân tích bằng **Simple Log Service (SLS)**, liên kết với tracing của **ARMS** và xây cảnh báo, retention cùng các giới hạn chi phí.

Hướng triển khai trong bài ưu tiên **Spring Boot 3.4+**, **SLF4J 2/Logback**, Java 17+, ECS Linux và ACK dùng containerd hoặc Docker được collector hỗ trợ. Với Spring Boot 3.0–3.3 hoặc collector/agent phiên bản khác, cần điều chỉnh cấu hình theo tài liệu của phiên bản đó. Các tên project, Logstore, namespace và cấu hình tài nguyên trong ví dụ chỉ là minh họa, không tồn tại sẵn trong tài khoản.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích đường đi của một log event từ Java process đến ECS file hoặc container stdout, qua collector, tới SLS Project/Logstore và truy vấn/cảnh báo.
2. Chọn phương án thu thập phù hợp cho ECS, Docker/containerd và ACK; phân biệt **stdout**, **stderr**, **journald**, **application text file** và **SDK push**.
3. Tạo JSON log một dòng từ Spring Boot, gắn `service`, `environment`, `requestId`, `traceId`, event code và lỗi có cấu trúc mà không làm lộ bí mật.
4. Thiết lập LoongCollector, machine group/collection rule, log parsing, index, query và kiểm tra heartbeat.
5. Xử lý Java stack trace, log rotation, restart/rolling update, high-throughput ingestion và vấn đề trùng/mất log.
6. Liên kết log với trace/metric để khoanh vùng lỗi ECS/ACK/RDS/OSS và xác lập cảnh báo phù hợp.
7. Thiết kế RAM permissions, phân tách môi trường/tenant, retention, masking, access audit và quản lý chi phí SLS.
8. Kiểm thử cuối chuỗi thu thập, xử lý sự cố và dọn tài nguyên sandbox sau thực hành.

## 2. Log, metric và trace giải quyết những câu hỏi khác nhau

| Tín hiệu | Trả lời tốt nhất | Ví dụ |
|---|---|---|
| **Logs** | Chuyện gì đã xảy ra tại một bước cụ thể? | `payment_request_failed` với error code, requestId |
| **Metrics** | Lỗi/thời gian chờ có tăng trên toàn hệ thống không? | HTTP 5xx rate, JVM heap, RDS CPU/IOPS |
| **Traces** | Một request đi qua các dịch vụ và mất thời gian ở đâu? | HTTP API → order service → RDS → OSS |
| **Events/audit** | Ai thao tác và hệ thống thay đổi trạng thái gì? | Deployment, RAM policy change, instance restart |

Log cần đủ chi tiết để điều tra nhưng không nên thay thế metric: đếm error bằng cách quét mọi dòng log có thể đắt hơn dùng counter phù hợp. Trace có thể sampled nên không phải mọi request đều có span; log có thể được lọc hoặc thu thập trễ nên không phải bằng chứng hoàn chỉnh của mọi sự kiện bảo mật.

**Ba lớp cần quan sát cùng lúc** gồm ứng dụng Java, hạ tầng chạy nó (ECS/Pod/node) và dịch vụ phụ thuộc (RDS, OSS, Redis/Tair, API). Chỉ thấy stack trace trong Java mà không thấy trạng thái CPU/connection RDS sẽ khó xác định nguyên nhân gốc.

## 3. Kiến trúc thu thập log tập trung trên Alibaba Cloud

~~~mermaid
flowchart TD
    subgraph Sources["Nguồn log"]
      J1["Spring Boot trên ECS: JSON file"]
      OS["Linux/systemd/Nginx text logs"]
      J2["Spring Boot trên ACK: stdout JSON"]
      POD["Container stderr / runtime logs"]
    end
    J1 --> C1["LoongCollector trên ECS"]
    OS --> C1
    J2 --> C2["LoongCollector DaemonSet / sidecar"]
    POD --> C2
    C1 --> PIPE["Collection rule + parse/filter/mask"]
    C2 --> PIPE
    PIPE --> SLS["SLS Project / Logstore"]
    SLS --> IDX["Field indexes + Query/SQL"]
    IDX --> DASH["Dashboard + alert"]
    IDX --> INCIDENT["Điều tra theo requestId/traceId"]
    ARMS["ARMS tracing/metrics"] <--> INCIDENT
    SLS --> ARCH["Shipping/Archive theo retention"]
~~~

**Các thành phần cốt lõi:**

- **Simple Log Service (SLS)**: dịch vụ quản lý luồng thu thập, lưu trữ, tìm kiếm, phân tích, dashboard và alert.
- **Project**: đơn vị quản lý SLS theo Region; chứa nhiều Logstores và các cấu hình liên quan.
- **Logstore**: vùng lưu log theo loại dữ liệu, retention, shard/index/billing mode.
- **LoongCollector**: agent thu thập log từ host/container, tiền xử lý và gửi tới SLS; là thế hệ kế tiếp của **Logtail**. Một số màn hình/tài liệu vẫn dùng tên Logtail.
- **Machine group**: tập host ECS/VM có collection rule liên kết; heartbeat giúp xác nhận collector kết nối tới SLS.
- **Collection rule / pipeline**: xác định nguồn dữ liệu, filter, parse và đích xuất; phải được áp vào đúng machine group/collector.
- **ARMS Application Monitoring**: tracing, JVM/app instrumentation và liên kết trace/log khi cấu hình đúng; không tự động thay thế log ingestion vào SLS.

Không phải mọi SLS Project có sẵn log ngay khi bật dịch vụ. **Ứng dụng phải ghi log**, collector cần được cài và cấu hình đúng, Logstore phải nhận dữ liệu, cuối cùng index/search mới hỗ trợ truy vấn.

### 3.1. Chọn đường đi cho từng workload

| Workload | Nguồn log ưu tiên | Cách thu thập | Ghi chú |
|---|---|---|---|
| Spring Boot chạy trực tiếp trên ECS Linux | File JSONL hoặc stdout được ghi ra file/journal có kiểm soát | LoongCollector host file collector | Cần đường dẫn/quyền đọc và rotation |
| Nginx/reverse proxy trên ECS | Access/error text files | LoongCollector host text collection | Nên tách Logstore access và error |
| Spring Boot container trên ACK | **stdout** dạng JSON một dòng | LoongCollector DaemonSet | Không phụ thuộc filesystem bên trong Pod |
| Container cần thu file riêng | File trong volume có mount đúng | LoongCollector file collector hoặc sidecar | Cân nhắc lifecycle/permissions và symlink |
| Serverless container / workload đặc biệt | stdout hoặc file tùy sản phẩm | Collector được tích hợp hoặc sidecar khi hỗ trợ | Không giả định luôn có node để cài DaemonSet |
| Java cần enrich log phức tạp | Logback/Log4j2 với context/tracing | JSON → collector; SDK push chỉ khi thực sự cần | Đẩy trực tiếp qua SDK có thể đưa network/backpressure vào hot path |

**Khuyến nghị mặc định:** với Kubernetes, để ứng dụng Java ghi log ra stdout; với ECS chạy app như service, dùng JSON file ổn định mà collector đọc liên tục. Đừng vừa thu stdout vừa thu cùng nội dung từ file để tránh log bị nhân đôi.

## 4. Thiết kế Project, Logstore và vùng lưu dữ liệu

Trước khi cài agent, cần quyết định log được lưu ở đâu, ai có quyền xem và lưu trong bao lâu.

| Đối tượng | Tên ví dụ | Phạm vi |
|---|---|---|
| SLS Project dev | `myapp-dev-cn-hangzhou` | Log từ môi trường phát triển |
| SLS Project production | `myapp-prod-cn-hangzhou` | Tách quyền/chi phí khỏi dev |
| Logstore ứng dụng | `java-app-logs` | JSON logs Spring Boot |
| Logstore ingress | `ingress-access-logs` | Nginx/ALB ingress (khi nguồn và luồng thu phù hợp) |
| Logstore hệ thống | `ecs-system-logs` | syslog/journald export có kiểm soát |
| Logstore bảo mật/audit | `security-audit-logs` | Quyền đọc hạn chế hơn app logs |

Tên chỉ minh họa. Không phải mọi loại control-plane/bảo mật log có thể ghi tùy ý vào Logstore tự tạo; một số dịch vụ có **dedicated Logstore** với chính sách riêng.

### 4.1. Chọn loại Logstore

Theo tài liệu SLS hiện hành, **Standard Logstore** hỗ trợ đầy đủ tìm kiếm, SQL analytics, dashboard/alert; **Query Logstore** tối ưu chi phí trong trường hợp chủ yếu tìm kiếm từ khóa và có giới hạn khả năng phân tích. Hãy chọn theo chức năng sử dụng, không chọn loại rẻ hơn rồi kỳ vọng chạy được mọi câu SQL.

SLS có các cơ chế tính phí như **pay-by-feature** (các thành phần usage theo loại) và **pay-by-ingested-data** (dựa vào lượng raw ingestion với điều kiện/tier cụ thể). Tính năng, quota và chi phí có thể thay đổi theo Region, thời điểm và loại Logstore. Vì vậy không hardcode mức giá trong runbook lâu dài; xem bảng giá và tài khoản thực.

### 4.2. Retention và dữ liệu có vòng đời riêng

Ví dụ policy vận hành (không phải mặc định của Alibaba Cloud):

- Log debug/staging: 3–7 ngày.
- App production thông thường: 14–30 ngày.
- Audit/bảo mật: theo yêu cầu pháp lý, hợp đồng và chính sách tổ chức.
- Archive dài hạn: chuyển sang OSS/kho phù hợp khi có căn cứ lưu giữ.

**Giảm retention trong SLS không tự xóa bản log đã shipping sang OSS/MaxCompute**, và cũng không tự xóa log từ APM, container runtime, backup hoặc hệ thống SIEM. Từng nơi lưu có retention/permission và thủ tục xóa riêng.

### 4.3. Nguyên tắc tổ chức field

Thống nhất các trường được khai thác xuyên dịch vụ:

| Trường logic | Ví dụ | Ghi chú |
|---|---|---|
| Timestamp | ISO-8601 UTC | SLS còn có event time riêng `__time__`; không nhầm với thời điểm ingest |
| `service` | `order-api` | Tên ngắn, ổn định |
| `environment` | `prod` | Tránh nhầm test/prod |
| `level` | `INFO`, `WARN`, `ERROR` | Thống nhất cách viết |
| `event` | `order_created`, `db_timeout` | Low-cardinality, tiện aggregate |
| `requestId` | `d8f1...` | ID do trusted gateway/app tạo; không chứa PII |
| `traceId` / `spanId` | Theo trace context | Chỉ có khi tracing active/injected |
| `tenantAlias` | Mã tenant nội bộ đã kiểm soát | Tránh full customer name/email |
| `errorCode` | `RDS_CONNECTION_TIMEOUT` | Chuẩn hóa mã lỗi |
| `durationMs` | `42` | Số để thống kê |
| `instanceId` / `pod` | Metadata từ collector | Không nên do client tự khai báo |
| `message` | Mô tả ngắn | Không nhúng raw request body/secret |

Tách trường từ ứng dụng với metadata collector: một Java process trên ECS không cần tự giả mạo `podName`; LoongCollector có thể bổ sung metadata node/Pod/container theo mode hỗ trợ.

## 5. Chuẩn hóa log Java trước khi thu thập

Dòng log tự do dạng `2026-11-29 10:00:00 ERROR ...` có thể tìm kiếm, nhưng khó tổng hợp theo field và dễ vỡ khi Java exception nhiều dòng. **JSON Lines (JSONL) — một JSON object trên một dòng** — giúp parser phân tách rõ từng event.

Ví dụ minh họa:

~~~json
{
  "@timestamp": "2026-11-29T09:00:00Z",
  "level": "ERROR",
  "logger_name": "example.orders.OrderService",
  "thread_name": "http-nio-8080-exec-3",
  "service": "order-api",
  "environment": "sandbox",
  "event": "order_save_failed",
  "requestId": "r-6a8b9c",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "errorCode": "DB_TIMEOUT",
  "durationMs": 1500,
  "message": "Unable to persist order",
  "exceptionClass": "SQLTransientConnectionException"
}
~~~

JSON ví dụ được trình bày nhiều dòng để dễ đọc; **dòng ghi thực tế nên là một JSON object/line**. Field `traceId` chỉ dùng khi thực sự có span; không tự gán UUID ngẫu nhiên rồi gọi đó là distributed trace ID. Một `requestId` của ứng dụng khác `RequestId` của Alibaba Cloud API; có thể lưu cả hai theo field phân biệt.

### 5.1. Spring Boot 3.4+: structured logging có sẵn

Với Spring Boot **3.4 trở lên**, framework cung cấp structured console/file logging và các định dạng như `ecs`, `gelf`, `logstash`. **`ecs` ở đây là Elastic Common Schema, hoàn toàn không liên quan tới Alibaba Cloud Elastic Compute Service (ECS).**

Để dễ truy vấn `level`, `message` và các MDC fields, ví dụ này dùng **Logstash JSON**:

~~~yaml
spring:
  application:
    name: order-api
logging:
  structured:
    format:
      console: logstash
  level:
    root: INFO
    example.orders: INFO
~~~

Một log có thể trông như sau (rút gọn):

~~~json
{"@timestamp":"2026-11-29T09:00:00Z","@version":"1","message":"Order created","logger_name":"example.orders.OrderService","thread_name":"http-nio-8080-exec-1","level":"INFO","level_value":20000,"requestId":"r-6a8b9c","event":"order_created"}
~~~

Spring Boot 3.0–3.3 chưa có sẵn cùng nhóm property structured logging này; có thể dùng **Logback JSON encoder** hoặc **Log4j2 JSON layout** tương thích. Không copy property Spring Boot 3.4 vào runtime cũ rồi cho rằng JSON đã bật.

Nếu dự án có custom `logback-spring.xml` hoặc `log4j2-spring.xml`, cần kiểm tra appender/encoder có tôn trọng lựa chọn structured logging hay không. Trong một số trường hợp custom encoder ghi đè hoàn toàn cấu hình Boot.

### 5.2. Ghi log bằng SLF4J 2, không nối JSON thủ công

~~~java
package example.orders;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class OrderService {

    private static final Logger log =
            LoggerFactory.getLogger(OrderService.class);

    public void markCreated(String orderId) {
        // Chỉ log ID nội bộ đã được phân loại an toàn.
        log.atInfo()
                .addKeyValue("event", "order_created")
                .addKeyValue("orderId", orderId)
                .log("Order created");
    }

    public void markFailed(String errorCode, Throwable cause) {
        log.atError()
                .addKeyValue("event", "order_save_failed")
                .addKeyValue("errorCode", errorCode)
                .setCause(cause)
                .log("Order persistence failed");
    }
}
~~~

Một số encoder/formatters chuyển key-value pairs thành structured fields, một số lại in vào message; **xem output thực** của formatter đang dùng. Không viết thủ công `"{\"message\":\"" + userInput + "\"}"`: input có newline/dấu nháy sẽ làm hỏng JSON hoặc tạo log injection. Encoder đúng phải escape chuỗi.

Exception có thể xuất hiện trong JSON dưới dạng trường stack trace chứa ký tự newline đã được escape; đó vẫn là **một log event**. Nếu formatter in stack trace qua nhiều dòng vật lý, collector cần cấu hình multi-line aggregation phù hợp.

## 6. Gắn requestId và trace context cho Java

### 6.1. Request ID ở tầng Servlet

Mỗi request nên có một correlation ID do **trusted ingress hoặc backend** tạo, đưa vào MDC để các log trong cùng thread mang ID đó. Ví dụ Spring MVC:

~~~java
package example.observability;

import java.io.IOException;
import java.util.UUID;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.slf4j.MDC;
import org.springframework.web.filter.OncePerRequestFilter;

public final class CorrelationFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        // Demo: backend tự tạo ID, không tin giá trị client tự gửi.
        String requestId = UUID.randomUUID().toString();

        MDC.put("requestId", requestId);
        response.setHeader("X-Request-Id", requestId);
        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove("requestId");
        }
    }
}
~~~

Khai báo `CorrelationFilter` thành bean trong cấu hình Spring để filter được đăng ký. Nếu hạ tầng API Gateway/ALB đã sinh request ID được tin cậy, có thể nhận một header từ **trusted proxy** với kiểm tra format/length và ingress stripping policy; không lấy tùy ý từ trình duyệt.

**Giới hạn:** MDC truyền theo platform thread. Với `@Async`, Reactor/WebFlux, virtual threads và message consumers, cần context propagation phù hợp; đừng giả định `ThreadLocal` tự vượt qua thread hop. Với Servlet async dispatch, cấu hình filter và tracing theo đúng framework, sau đó kiểm thử thực. ID đặt trong MDC không tự động lan sang RDS hoặc Alibaba Cloud API.

### 6.2. Trace ID từ ARMS/OpenTelemetry

- Instrumentation ARMS/OTel có thể sinh/nhận `traceparent` và gắn `traceId`/`spanId` vào tracing context.
- Nếu ứng dụng và agent hỗ trợ MDC/log injection, bổ sung các field này vào JSON log.
- **Không dùng requestId tự tạo để giả làm W3C traceId**; chỉ log traceId khi có active span thật.
- Không in mọi `traceparent`/baggage header: baggage có thể chứa thông tin nhạy cảm nếu cấu hình sai.
- Khi gọi RDS/OSS/OpenAPI, ghi correlation và mã lỗi/RequestId của cloud API; không log access key hay signed URL.
- Nhiều trace là sampled, nên một log có traceId không bảo đảm truy được mọi span trong ARMS; kiểm tra sampling và lưu trữ trace.

Tài liệu ARMS mô tả tích hợp **Log4j, Log4j2 và Logback**; một số phiên bản agent có tự động injection trace ID. Tính năng và cấu hình phụ thuộc phiên bản/edition. **Hãy chứng minh bằng một request test**: log có traceId thực và ARMS có trace cùng ID, rồi mới coi correlation đã hoạt động.

## 7. Quy định log level và lỗi Java

| Level | Nên dùng | Không nên dùng |
|---|---|---|
| `TRACE` | Gỡ lỗi cục bộ chuyên sâu trong thời gian ngắn | Bật hàng loạt trên production |
| `DEBUG` | Luồng kỹ thuật, retry, quyết định routing đã lọc secret | Raw HTTP headers/body, SQL parameter chứa PII |
| `INFO` | Sự kiện nghiệp vụ/vận hành quan trọng, startup, deploy | Log mỗi vòng lặp hoặc từng byte tệp |
| `WARN` | Lỗi có thể hồi phục, retry, cấu hình bất thường | Ghi mọi request bình thường như lỗi |
| `ERROR` | Thao tác thất bại thực sự cần điều tra | Ghi stack trace lặp lại ở nhiều tầng cho cùng một exception |

### 7.1. Một lỗi nên có một điểm ghi log chính

Khi một exception lan từ repository → service → controller, tránh ghi `ERROR` cùng stack trace ở cả ba tầng. Lý tưởng:

1. Tầng thấp truyền error code/exception có ngữ cảnh.
2. Tầng xử lý cuối quyết định response HTTP và ghi **một error event chính**.
3. Trace metrics và upstream RequestId bổ sung bằng fields.
4. Nếu có retry, log attempts ở mức phù hợp, ghi outcome cuối bằng một event rõ ràng.

Không log `exception.getMessage()` như thông tin an toàn mặc định: một số driver/SDK có thể chứa SQL parameters, endpoint, token fragments hoặc request body. Cần kiểm soát loại exception, redaction và audit quyền đọc log.

### 7.2. Java stack trace nhiều dòng

Collector có thể đọc file line-by-line nên exception như sau có thể bị chia thành nhiều records:

~~~text
2026-11-29 09:00:00 ERROR OrderService - failed
java.lang.IllegalStateException: demo
    at example.orders.OrderService.save(OrderService.java:42)
    at example.orders.OrderController.create(OrderController.java:19)
~~~

Hai giải pháp:

- **Ưu tiên:** dùng JSON encoder xuất exception thành chuỗi escaped trong **một dòng JSON**, collector parse bằng JSON plugin.
- **Legacy text:** cấu hình multi-line dựa trên **điều kiện bắt đầu dòng log** (ví dụ timestamp + level) để ghép các dòng `at ...` và `Caused by:` vào event trước đó; kiểm tra limit, timeout và độ trễ flush.

Với LoongCollector container, docs ghi có buffer flush multi-line và giới hạn kích thước log entry; một stack trace quá lớn có thể bị cắt hoặc chia. **Không tăng limit vô hạn**: phải sửa nguồn log quá dài, hạn chế recursion/output và test với ngoại lệ thật.

## 8. ECS Linux: ghi file JSONL ổn định

Đối với Spring Boot chạy như dịch vụ trực tiếp trên ECS, có thể cấu hình JSON log ra file **thay cho chỉ console**:

~~~yaml
spring:
  application:
    name: order-api

logging:
  file:
    name: /var/log/order-api/application.jsonl
  structured:
    format:
      file: logstash
  level:
    root: INFO
~~~

Cấu hình này áp dụng **Spring Boot 3.4+** khi dùng cấu hình logging mặc định; đảm bảo thư mục tồn tại và user chạy Java có quyền ghi. Nếu giữ cả console và file, xác định collector chỉ thu **một bản** của cùng luồng app log.

### 8.1. Đơn vị systemd minh họa

~~~ini
[Unit]
Description=Order API
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=order-api
Group=order-api
WorkingDirectory=/opt/order-api
LogsDirectory=order-api
ExecStart=/usr/bin/java -jar /opt/order-api/order-api.jar
Restart=on-failure
RestartSec=5
LimitNOFILE=65535

[Install]
WantedBy=multi-user.target
~~~

Đây là mẫu **systemd Linux**, đòi hỏi user/group `order-api`, JAR và runtime đã được cài đúng trước khi chạy. `LogsDirectory=order-api` tạo một thư mục dưới `/var/log` theo cơ chế systemd, phù hợp đường dẫn ví dụ khi quyền cho phép. Không để quyền ghi log theo kiểu `chmod 777`; tránh chạy Java bằng root.

Nếu chọn ghi console dưới systemd, log có thể vào **journald**; collector host file của SLS không tự đọc mọi bản ghi journal bằng cách trỏ vào một file JSONL không tồn tại. Cần cấu hình đường thu phù hợp (journal forwarding/agent input được hỗ trợ hoặc xuất console ra file có rotation). Đừng vừa thu journald lẫn file nếu chứa cùng dữ liệu.

### 8.2. Kiểm tra log nguồn trước khi đổ lỗi cho SLS

Trên ECS sandbox:

~~~bash
sudo systemctl status order-api
sudo journalctl -u order-api -n 50 --no-pager
sudo ls -lh /var/log/order-api/
sudo tail -n 5 /var/log/order-api/application.jsonl
~~~

`journalctl` hiển thị stdout/stderr nếu systemd capture; `tail` hiển thị file app tạo nếu `logging.file.name` hoạt động. Nếu không có log ở **nguồn**, cài LoongCollector chưa giải quyết được.

### 8.3. Rotation và permissions

Nếu log file tăng không giới hạn, có thể đầy disk ECS, kéo theo hệ thống lỗi. Cần:

- Chọn rolling file appender (Logback) hoặc logrotate phù hợp; tránh dùng **hai cơ chế rotation độc lập** cho cùng file mà không hiểu tương tác.
- Giữ số file/ngày và tổng dung lượng hữu hạn; dọn file cũ sau khi collector có cơ hội đọc.
- Kiểm tra copy-truncate/rename semantics của collector, nhất là khi file quay vòng rất nhanh.
- Đừng đặt file trong thư mục tạm bị xóa khi reboot hoặc đường dẫn symlink mà collector không hỗ trợ.
- Giới hạn read permission của agent, không cho người dùng ứng dụng đọc log nhạy cảm của service khác.

LoongCollector thường thu **incremental log mới** sau khi cấu hình, không tự ingest tất cả file cũ. Muốn import lịch sử, dùng **one-time collection** hoặc chức năng hỗ trợ tương ứng; không tự cho rằng log thiếu vì file đã có trước khi bật collector.

## 9. Cấu hình SLS cho ECS: từ máy đến Logstore

### 9.1. Tạo Project và Logstore

Trong SLS console:

1. Chọn **Region trùng Region ECS** nếu mô hình thu thập cùng vùng; chọn Project dev/sandbox riêng.
2. Tạo Logstore `java-app-logs` loại Standard khi cần SQL analytics/alerts.
3. Đặt retention, capacity/shard và billing mode theo nhu cầu, dự kiến lượng log.
4. Bật/tạo index **sau khi biết schema log**; bật index toàn văn và/hoặc các field cần truy vấn/SQL.

Không dùng root/primary account cho vận hành thường ngày; cài/thiết lập có thể cần quyền quản trị riêng, người đọc log chỉ cần read/query theo phạm vi được cấp.

### 9.2. Cài LoongCollector và machine group

Tài liệu hiện hành mô tả wizard **Import Data → Text Log → Machine Group** cho ECS cùng account/Region:

1. Chọn ECS instance sandbox trong wizard, tự động cài LoongCollector nếu chưa có.
2. Tạo hoặc gắn máy vào machine group, ví dụ `ecs-order-dev`.
3. Kiểm tra **machine group heartbeat = OK**.
4. Tạo collection rule nguồn **server text logs**, đường dẫn `/var/log/order-api/application.jsonl` hoặc pattern file tương ứng.
5. Chọn parser **JSON**, thiết lập key, filter và destination Logstore.
6. **Áp collection rule vào machine group**, không chỉ tạo rule trong console.
7. Ghi thêm một event Java thử nghiệm rồi kiểm tra data preview và query trong SLS.

Nếu ECS và SLS khác account/Region hoặc là máy không thuộc Alibaba Cloud, quy trình cài agent/định danh/endpoint sẽ khác. Không đưa credential có quyền rộng vào shell script rồi ghi lại lên Git.

### 9.3. Heartbeat OK chưa chắc đã thu đúng

Heartbeat xác nhận kết nối collector tới SLS, **không** chứng minh parser/path/index đúng. Ví dụ:

- Heartbeat OK, path sai → không đọc file.
- Heartbeat OK, parser JSON sai → chỉ có raw content hoặc bị lỗi parse.
- Ingestion đã có nhưng chưa tạo index → Query & Analysis không trả kết quả như mong muốn.
- Không phát sinh log mới → collector incremental không có gì để đọc.
- Một rule chưa được áp vào machine group → file vẫn không được thu.

Do đó kiểm thử phải đi từ **source event → agent → Logstore data preview → index → query**.

## 10. Container và ACK: ưu tiên stdout một JSON event trên mỗi dòng

Với Spring Boot chạy container, cấu hình:

~~~yaml
spring:
  application:
    name: order-api
logging:
  structured:
    format:
      console: logstash
  level:
    root: INFO
~~~

Không ghi app logs trong image filesystem để rồi mong chúng tồn tại sau khi Pod bị xóa. Container runtime có thể giữ/rotate stdout log cục bộ trên node, nhưng vòng đời và khả năng xem lịch sử bị giới hạn. Thu tập trung trước khi Pod mất là mục tiêu chính của SLS.

### 10.1. Manifest Pod/Deployment minh họa

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: order-dev
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
        team: payments
    spec:
      containers:
        - name: app
          image: registry.example.invalid/order-api:1.0.0
          ports:
            - containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: "dev"
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

`registry.example.invalid` chỉ là placeholder; manifest phải dùng image đã được triển khai và namespace đã tồn tại. Không đặt AccessKey/SLS secrets vào manifest plain text. LoongCollector DaemonSet trên node cần được cài riêng; deployment app ở trên **không tự bật SLS**.

### 10.2. Kiểm tra từ Kubernetes trước

~~~bash
kubectl get pods -n order-dev -l app=order-api
kubectl logs -n order-dev deployment/order-api -c app --tail=20
kubectl logs -n order-dev deployment/order-api -c app --previous --tail=20
~~~

`--previous` hữu ích khi container hiện tại đã restart và còn lịch sử của instance trước trên node; không phải kho lưu giữ lâu dài cho Pod đã bị thay thế/xóa. Nếu nhiều Pod và bạn cần kiểm tra một Pod cụ thể, gọi `kubectl logs pod/<pod-name>` thay vì xem ngẫu nhiên một Pod của Deployment.

### 10.3. LoongCollector trên ACK

LoongCollector hỗ trợ:

- **DaemonSet:** agent trên mỗi node, thu stdout/file logs của nhiều Pod; thường là lựa chọn mặc định cho ACK.
- **Sidecar:** agent đi cùng Pod, phù hợp một số môi trường serverless/security/high-throughput/đường file riêng.
- **Collection rule theo namespace, Pod, container, label và biến môi trường** để tránh thu mọi workload không liên quan.
- **Metadata enrichment** với Pod, image, namespace và host để truy tìm vị trí log.
- **Multi-line processing** và masking/JSON parser theo pipeline được chọn.

Tài liệu container SLS hiện mô tả runtime Docker và containerd được hỗ trợ, cùng điều kiện socket/driver/permission. Không áp cùng một cấu hình cho Docker lẫn containerd nếu cách lưu stdout/file khác nhau. **Không bật hai cấu hình trùng nhau trên cùng nguồn log** khi chưa có chủ đích vì sẽ phát sinh double ingestion/chi phí.

### 10.4. Thiết lập qua ACK/SLS console

Quy trình tổng quát:

1. Trong ACK cluster sandbox, kiểm tra add-on LoongCollector/Logtail đã được cài. Với cluster mới/Region được hỗ trợ, ưu tiên LoongCollector.
2. Xác định SLS Project/Logstore cùng Region và quyền ghi dữ liệu của collector.
3. Tạo collection configuration cho **container stdout**; filter namespace `order-dev`, container `app`, label `app=order-api`.
4. Chọn JSON parsing với một event trên một dòng; cấu hình metadata enrichment.
5. Áp rule, xác nhận collector đã chọn đúng Pod/container trong **container metadata preview**.
6. Phát một log có `event=collector_probe` và `requestId` duy nhất, kiểm tra Logstore nhận event.
7. Roll Pod rồi kiểm tra log mới tiếp tục được thu và vẫn có metadata phân biệt Pod cũ/mới.
8. Chạy một negative test: Pod không khớp filter **không** bị gửi vào Logstore của `order-api`.

Không giả định `kubectl logs` hiển thị 500 dòng hay bao nhiêu là số lượng lưu trong SLS; hiển thị Pod log ở ACK console và bộ lưu trung tâm là hai cơ chế khác nhau.

## 11. Quản lý cấu hình collector bằng CRD/GitOps

Trong ACK, SLS cung cấp các CRD như **ClusterAliyunPipelineConfig (AliyunPipelineConfig)** và **AliyunLogConfig**. Tài liệu mới khuyến nghị AliyunPipelineConfig cho cấu hình theo pipeline, quản lý qua Kubernetes/GitOps.

Một CRD khai báo gồm:

~~~yaml
# Khung minh họa cấu trúc, KHÔNG phải manifest hoàn chỉnh để apply.
apiVersion: telemetry.alibabacloud.com/v1alpha1
kind: ClusterAliyunPipelineConfig
metadata:
  name: order-java-logs
spec:
  project:
    name: myapp-dev-cn-hangzhou
  config:
    inputs: []       # Phải cấu hình input plugin đúng runtime
    processors: []   # JSON parse/mask/filter theo nhu cầu
    flushers: []     # Phải cấu hình flusher_sls đúng region/logstore
~~~

Khối trên chỉ minh họa **schema tổng thể**, cố ý để `inputs`/`flushers` rỗng nhằm tránh nhầm là cấu hình có thể chạy. Khi triển khai, điền các plugin đúng phiên bản LoongCollector theo tài liệu **AliyunPipelineConfig parameters**; đặc biệt phải chỉ rõ input stdout/file và output `flusher_sls` tới Project/Logstore. Dùng lệnh sau **chỉ khi manifest thực đã hoàn chỉnh**:

~~~bash
kubectl apply -f order-java-logs.yaml
kubectl get clusteraliyunpipelineconfigs
kubectl get clusteraliyunpipelineconfigs order-java-logs -o yaml
~~~

Kiểm tra `status.success` và `status.message` (khi controller cung cấp). Khi một collection rule được tạo bởi CR, **CR là source of truth**: sửa trong console có thể bị controller ghi đè. Không đồng thời quản lý cùng một rule bằng console và GitOps. Thay đổi collector trong production phải có review vì parser sai có thể làm mất dữ liệu quan sát hoặc tăng ingestion.

Trong bài thực hành, người mới có thể dùng console wizard trước; khi vận hành nhiều cluster, dùng CRD sau khi team thống nhất schema/policy. Không copy mẫu CRD của Logtail cũ sang LoongCollector mới mà không kiểm tra API group và plugin compatibility.

## 12. Thu text file của container: khi nào thực sự cần?

Có trường hợp Java cần ghi log file bên trong Pod để kết hợp một sản phẩm/sidecar cũ. Khi đó:

- File phải nằm trên volume/mount mà collector được phép đọc.
- Đường dẫn cấu hình phù hợp với **physical path**, không dựa vào symbolic link nếu collector không hỗ trợ.
- LoongCollector phải có quyền truy cập node/container metadata và mount point theo runtime.
- Xác định rotation/retention của file **trên container và trên node**.
- Không tạo vòng lặp bằng cách thu file do chính collector ghi log chẩn đoán.
- Nếu stdout và file chứa cùng một event, chỉ thu một nguồn hoặc chủ động khử trùng.

Trên ACK, nguồn **stdout** thường đơn giản và ít phụ thuộc lifecycle file nhất. File collector chỉ nên chọn khi có lợi ích cụ thể (legacy logs, access logs, nhiều loại file) và có kiểm thử rotation/mount.

## 13. JSON parsing, index và SLS Query & Analysis

Sau khi collector ghi dữ liệu vào Logstore, cần cấu hình **index**. Theo tài liệu SLS, keyword search và SQL analysis đều phụ thuộc index thích hợp. Với trường cần tổng hợp bằng `SELECT`, phải tạo **field index** và cho phép analytics theo loại dữ liệu đúng (text/long/double).

### 13.1. Kiểm tra dữ liệu thô trước

1. Vào SLS Project → Logstore → **Query & Analysis**.
2. Chọn đúng time range và time zone (ví dụ 15 phút qua).
3. Mở Data Preview/Raw Logs, xác nhận event JSON được parse thành các field hay vẫn là `content` string.
4. Nếu chưa có index, bật index theo field cần thiết: `level`, `service`, `environment`, `event`, `requestId`, `traceId`, `durationMs`, `errorCode`.
5. Kiểm tra lại tên field **thực**; Logstash JSON có `level`, còn Elastic Common Schema JSON có thể dùng `log.level`.
6. Chỉ thực thi SQL khi field index và analytics đã sẵn sàng; index mới bật không mặc nhiên làm dữ liệu cũ truy vấn được trọn vẹn nếu chưa reindex khi sản phẩm hỗ trợ.

### 13.2. Câu truy vấn mẫu

Các câu truy vấn dưới đây giả định collector đã parse JSON thành **các field cấp cao** và SLS đã index tương ứng:

**Tìm log lỗi:**

~~~text
level:ERROR
~~~

**Tìm theo requestId:**

~~~text
requestId:"r-6a8b9c"
~~~

**Đếm log theo level trong khoảng thời gian được chọn:**

~~~sql
* | SELECT level, count(*) AS events
    GROUP BY level
    ORDER BY events DESC
~~~

**Top mã lỗi:**

~~~sql
level:ERROR | SELECT errorCode, count(*) AS errors
              GROUP BY errorCode
              ORDER BY errors DESC
              LIMIT 10
~~~

**Thống kê lỗi theo service:**

~~~sql
level:ERROR | SELECT service, count(*) AS errors
              GROUP BY service
              ORDER BY errors DESC
~~~

**Xem p95 của durationMs (ví dụ field đã index dạng số):**

~~~sql
event:api_request_completed | SELECT approx_percentile(CAST(durationMs AS DOUBLE), 0.95) AS p95_ms
~~~

Hàm `approx_percentile` của SLS nhận giá trị kiểu DOUBLE; ví dụ ép kiểu để tránh lỗi nếu field `durationMs` được index dạng LONG. Field index và SQL engine thực tế vẫn phải hỗ trợ phép ép kiểu đó. Các câu trên cũng không phải chỉ số p95 chuẩn nếu ứng dụng chỉ log event theo sampling/nhóm request, thiếu request hoặc duration field được ghi không đều.

Nếu log JSON còn được lưu nguyên trong `content`, cần parse thành field trước hoặc thay truy vấn bằng cách truy vấn nested/json theo cách SLS thực sự đang index. **Không copy truy vấn trên rồi kết luận “không có log” khi schema thực là khác.**

### 13.3. Ví dụ truy vấn theo thời gian và service

~~~sql
* | SELECT date_trunc('minute', from_unixtime(__time__)) AS minute,
           count(*) AS events
    WHERE service = 'order-api'
    GROUP BY minute
    ORDER BY minute
~~~

`__time__` là field thời gian SLS dùng cho log event theo cơ chế lưu dữ liệu. Cần phân biệt **event timestamp** trong JSON, thời gian thiết bị và thời gian ingest, nhất là khi ECS lệch NTP hoặc log bị buffer/delay.

## 14. Kết hợp log với ARMS traces và metric

Khi một khách hàng báo “đặt hàng lỗi”, điều tra theo trình tự:

1. Xác định request ID do ingress/backend trả về hoặc trace ID thật.
2. SLS: tìm event `order_request_failed`, service, Pod/instance và `errorCode`.
3. ARMS trace: xem HTTP spans, thời gian tại RDS, OSS/OpenAPI, retries và downstream.
4. CloudMonitor/RDS/ACK: kiểm tra CPU, memory, pod restarts, DB connections, QPS, networking tại cùng thời điểm.
5. Kết luận lỗi nằm ở code, pool kết nối, network hay dịch vụ cloud; tạo incident với bằng chứng có thể đối chiếu.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant B as Spring Boot
    participant R as RDS
    participant O as OSS
    participant S as SLS
    participant A as ARMS
    C->>B: POST /api/orders
    B->>A: Trace spans
    B->>R: SQL
    R-->>B: timeout
    B->>S: JSON log {requestId, traceId, errorCode}
    B-->>C: 503 + X-Request-Id
    C->>B: Báo requestId
    Note over S,A: Tra log -> trace -> RDS metrics
~~~

Sơ đồ thể hiện **đích quan sát logic**. Với LoongCollector, Java ghi stdout/file trước, agent đẩy sang SLS; không nhất thiết ứng dụng gửi trực tiếp sang SLS khi log event phát sinh. Trace thường được agent gửi riêng đến ARMS.

### 14.1. Correlation ID nào dùng cho mục đích gì?

| ID | Ai tạo/xác nhận | Dùng để |
|---|---|---|
| `requestId` nội bộ | API Gateway/backend | Ghép log của một HTTP request |
| `traceId`/`spanId` | OpenTelemetry/ARMS tracing context | Đi theo distributed trace |
| `RequestId` của OSS/RDS/OpenAPI | Dịch vụ Alibaba Cloud trả về | Tra cứu sự cố với cloud support |
| `messageId`/`eventId` | Queue/event producer | Đối soát message, retry, idempotency |
| `jobId` | Batch/scheduler | Gom log tác vụ nền |

Nếu chỉ lưu request ID trong mỗi request thread mà không truyền vào message/job, phần xử lý async có thể mất liên kết. Với event-driven workflow, mang correlation trong message metadata và tái thiết lập context khi consumer nhận message.

## 15. Phân tách log hệ thống, container và ứng dụng

Không phải log nào cũng nằm trong cùng Logstore:

- **ECS host:** OS syslog/journald, sshd/security events, Nginx, Java service stdout/file.
- **ACK node/container:** node runtime, kubelet hoặc container logs, app stdout, ingress access logs.
- **ACK control plane:** API server/audit/controller logs khi dịch vụ/edition hỗ trợ cấu hình xuất; có thể vào dedicated Logstores.
- **Java app:** business event, exception, latency, connection pools, retries, request context.
- **Cloud services:** RDS audit/slow logs, OSS access logs, API Gateway/ALB access logs, RAM ActionTrail — mỗi sản phẩm có cơ chế xuất riêng, không tự “xuất hiện” khi cài LoongCollector lên ECS.

Khi thiết kế dashboard, cần biết **nguồn nào là log từ host**, **nguồn nào là managed service log**. Không cài collector vào RDS/OSS managed service được như cài trên ECS; dùng tích hợp log của sản phẩm.

## 16. Bảo vệ dữ liệu nhạy cảm trong log

Một tập log có thể chứa payload khách hàng, token và thông tin định danh nếu developer log quá nhiều. Ngay cả khi bucket/file app ban đầu private, việc gom vào SLS tạo thêm một nơi phải bảo vệ.

### 16.1. Những gì không nên ghi

- `Authorization: Bearer ...`, API key, AccessKey, STS session token, cookie, mật khẩu.
- Request/response body chứa hồ sơ khách hàng, số tài khoản, dữ liệu sức khỏe hoặc dữ liệu nhạy cảm.
- **Full presigned URL OSS** (query có signature và credential).
- JDBC URL có password, environment dump, Kubernetes Secret values.
- Prompt/response AI hoặc tài liệu RAG nếu không có quy trình cho phép lưu và retention phù hợp.
- Stack trace/lỗi driver có thể lộ SQL parameter hoặc request body mà chưa redacted.

### 16.2. Thứ tự ưu tiên giảm rủi ro

1. **Không sinh dữ liệu nhạy cảm trong log**: logging policy, code review, structured fields allowlist.
2. **Redact tại Java logging layer** khi có dữ liệu phát sinh khó kiểm soát.
3. **Mask/drop trước khi đưa vào Logstore**, dùng collector processing plugins phù hợp với phiên bản (không đặt tất cả kỳ vọng vào một regex).
4. **RBAC/RAM cho SLS** theo project/Logstore và trách nhiệm người xem; audit thao tác khi cần.
5. **Encryption, network, retention và archive policy** theo loại dữ liệu.
6. **Kiểm thử bằng dữ liệu giả** để phát hiện key/token leaks; bổ sung secret scanning trong CI/log pipeline.

**Cảnh báo:** masking sau khi log đã lưu vào SLS hoặc sau khi được shipping không loại bỏ bản gốc khỏi nơi khác. Thiết kế tốt nhất là **không log từ nguồn**.

### 16.3. RAM permissions tối thiểu

Các policy quản trị chung như `AliyunLogFullAccess` cấp quyền rộng đối với SLS; `AliyunLogReadOnlyAccess` cấp quyền đọc rộng theo account trong phạm vi policy. Production nên dùng **custom RAM policy** giới hạn project/Logstore và action thích hợp cho nhóm vận hành.

Tách tối thiểu:

- **Collector identity:** có quyền ghi log/đọc cấu hình cần thiết vào đúng đích theo cơ chế tích hợp, không có quyền quản trị account.
- **Developer:** quyền tìm kiếm Logstore dev hoặc dữ liệu production đã được phê duyệt.
- **SRE/on-call:** truy vấn và quản lý cảnh báo theo trách nhiệm.
- **Security/audit:** truy cập Logstore nhạy cảm theo approval và retention policy.
- **Automation:** quyền tạo/cập nhật collection config trong phạm vi được ủy quyền; không cấp full access mọi Project.

SLS có **Permission Assistant** để tạo policy cụ thể. Cần đọc kỹ các hành động `log:Get*`, `log:List*`, `log:*LogStore` và ARN tài nguyên; một quyền chỉ cho xem project list không tự cho xem nội dung Logstore. Với cross-account, thêm điều kiện truy cập/assume-role phù hợp, tránh lưu static AccessKey lâu dài trong container.

## 17. Retention, index, sampling và chi phí

### 17.1. Một phép tính minh họa

Giả sử dịch vụ có 10 Pod, mỗi Pod ghi **25 sự kiện log/giây**, trung bình **500 bytes/event**:

\[
10 \times 25 \times 500 = 125\,000 \text{ bytes/giây}
\]

Trong một ngày:

\[
125\,000 \times 86\,400
= 10{,}8\ \text{GB/ngày (thập phân, gần đúng)}
\]

Trong 30 ngày: khoảng **324 GB dữ liệu gốc** trước compression, indexing, metadata, copies và các kiểu billing. Đây không phải ước tính chính xác hóa đơn SLS. Với burst traffic, stack trace và access log lớn, mức thực có thể cao hơn nhiều.

### 17.2. Các đòn bẩy quản lý chi phí

| Quyết định | Cách tối ưu | Rủi ro cần cân nhắc |
|---|---|---|
| Log level | Production INFO/WARN/ERROR, DEBUG bật có hạn | Quá ít log gây khó điều tra |
| Event schema | Tránh log body lớn và event lặp | Mất thông tin nếu lọc sai |
| Field indexes | Index field cần truy vấn/analytics thay vì toàn bộ | Không tìm được trường chưa index |
| Retention | Chọn số ngày theo nhu cầu và tuân thủ | Xóa dữ liệu trước khi điều tra |
| Logstore type | Standard để SQL analytics, Query cho search-only | Query không có đầy đủ analytics |
| Tiering/archive | Dùng storage tier/phương án shipping hợp lý | Khó truy vấn tức thời, phải quản lý vòng đời bản sao |
| Multi-line | Gom stack trace thành một event | Cần buffer và size limit, có thể tăng delay |
| Filtering | Bỏ healthcheck thành công/heartbeat không quan trọng | Không loại bỏ toàn bộ bằng chứng lỗi |
| Sampling | Hạn log debug hoặc sampled successful events | Không được sample mất audit/failure quan trọng |

Không chỉ nhìn “số GB đang lưu”: tùy billing mode còn có **ingestion/index traffic/shards/operations/analytics/shipping/egress** hoặc các khoản khác. Xác minh giá theo Region và tháng, không dùng số phí cố định trong bài.

### 17.3. Bảo toàn các sự kiện trọng yếu

Có thể hạn log thành công tần suất cao, nhưng không nên sampling bừa bãi:

- Sự kiện security/audit theo policy bắt buộc.
- Thay đổi quyền RAM/secret.
- Lỗi thanh toán/ghi dữ liệu khó phục hồi.
- Resource creation/deletion trên cloud.
- Sự cố xuyên tenant hoặc unauthorized data access.

Đối với throughput quá cao, giải quyết bằng thiết kế telemetry pipeline, quota/capacity và lưu trữ thích hợp, không che mất sự kiện quan trọng chỉ để giảm chi phí.

## 18. Monitoring pipeline: log collector cũng cần được giám sát

Một quy trình logging có thể hỏng dù ứng dụng vẫn trả HTTP 200. Các nhóm kiểm tra:

| Chặng | Metric/dấu hiệu | Hậu quả |
|---|---|---|
| Java source | Log count, app errors, stdout/file size, logging exceptions | Không có event đầu vào |
| ECS/Pod | Disk space, container restarts, file rotation, CPU/memory | Log file bị xóa/không ghi kịp |
| LoongCollector | Agent heartbeat, CPU/memory, collection errors, retry queue | Drop/delay, parsing failure |
| SLS ingestion | Ingest bytes/events, rate, latency, write errors/throttle | Log tới muộn hoặc thiếu |
| SLS index/query | Index status, field types, time range | Có data nhưng không tìm thấy |
| Alert/delivery | Query execution, false positives, notification delivery | Có lỗi nhưng không ai được báo |

Tài liệu SLS hỗ trợ **Basic Diagnostics** và **Advanced Diagnostics** cho LoongCollector, giúp kiểm tra heartbeat, parse errors, file path, speed và blockages. Một collector quá tải hoặc node churn có thể tạo **mất log**; checkpoint giảm nguy cơ nhưng không tự chứng minh exactly-once delivery từ mọi nguồn.

### 18.1. Độ trễ end-to-end

Với event probe có ID duy nhất và timestamp nguồn, đo:

- `T0`: Java ghi event.
- `T1`: collector đọc event.
- `T2`: event xuất hiện trong Logstore.
- `T3`: index sẵn sàng và query trả kết quả.
- `T4`: alert được kích hoạt (nếu phù hợp).

Đừng coi `T2` và `T3` là cùng thời điểm: dữ liệu có thể được ingest trước rồi index chưa hoàn tất. Hạn cảnh báo không nên quá ngắn so với window và độ trễ thực.

## 19. Alerting: thiết kế để người trực vận hành hành động được

Các rule phổ biến:

| Alert | Điều kiện mẫu | Thông tin cần kèm |
|---|---|---|
| HTTP 5xx burst | Tỷ lệ lỗi vượt ngưỡng trong 5 phút | Service, environment, errorCode, dashboard |
| RDS timeout | `DB_TIMEOUT` tăng bất thường | Connection pool pending, RDS CPU/IOPS |
| OSS access denied | `OSS_ACCESS_DENIED` tăng sau deploy | Region, service, role, requestId |
| LoongCollector silent | Không có heartbeat/data trong ngưỡng hợp lý | Machine group, node, last seen, ingestion lag |
| Container restart loop | Pod restarts tăng và ứng dụng không có log mới | Namespace, pod, image version |
| Auth failure spike | Tăng lỗi xác thực theo service | Source category đã ẩn PII, policy response |

Không tạo alert dựa trên `ERROR > 0` cho mọi service nếu nhiều lỗi có thể retry bình thường; cần baseline và phân loại severity. Một query chỉ đếm event được log có thể sai khi collector mất dữ liệu; **alert mất telemetry** phải độc lập với alert lỗi ứng dụng.

### 19.1. Quy trình phản ứng nhanh

1. Alert gồm **service, env, thời điểm, link dashboard/search và owner**.
2. On-call kiểm tra liệu lỗi lan rộng hay chỉ một instance/tenant.
3. Dùng `requestId/traceId` để đối chiếu app, RDS và OSS.
4. Xác minh deployment/config thay đổi gần thời điểm lỗi.
5. Rollback, giảm concurrency hoặc khôi phục dependency khi có đủ bằng chứng.
6. Sau sự cố, lưu incident timeline với log đã **lọc secret**, không copy raw SLS logs vào chat công khai.

Thông báo ngoài (email/webhook/IM) cũng là nơi lưu thông tin: không gửi raw payload/token/PII trong alert body.

## 20. Troubleshooting khi không thấy log trong SLS

### 20.1. Bảng chẩn đoán theo đúng thứ tự

| Triệu chứng | Kiểm tra ưu tiên | Cách xử lý |
|---|---|---|
| Không có file trên ECS | Logging config, quyền thư mục, app startup | Sửa `logging.file.name`/systemd permission |
| `kubectl logs` không có JSON | Sai Boot version/profile hoặc custom Logback | Kiểm tra runtime/config, encoder |
| Machine group heartbeat FAIL | Agent cài chưa đúng, UID/IP/Region/endpoint/network | Dùng SLS heartbeat diagnostics, xác minh collector |
| Heartbeat OK nhưng no data | Rule chưa apply, path sai, file không cập nhật | Kiểm tra rule, path, phát log mới |
| Container không match | Namespace/labels/container name filter sai | Xem container metadata preview, sửa selector |
| Logstore có data nhưng search rỗng | Chưa index, sai field, sai time range/timezone | Bật field index, chọn thời gian đúng |
| JSON parse lỗi | Log nhiều dòng, encoder không ổn định, field quá lớn | Thử JSON sample, cấu hình parser/multi-line |
| Log bị nhân đôi | Thu cả console lẫn file, hoặc hai collection rules | Giữ một nguồn hoặc chủ động dedup |
| Log tới chậm | Collector backlog, SLS throughput, network | Đo lag, kiểm tra diagnostics, tăng/giảm pipeline capacity |
| Pod mất log khi restart | Rotation và lifecycle node/container, collector chậm | Thu stdout tập trung, kiểm tra buffer/size |
| Thiếu traceId | Agent không inject MDC hoặc không có active trace | Kiểm tra ARMS version, tracing propagation và sample |
| SLS query 403 | RAM chỉ có list project nhưng không có quyền logstore | Cấp custom permission đúng Logstore |

### 20.2. Heartbeat và endpoint

Với ECS cùng account/Region, LoongCollector wizard hỗ trợ cài tự động; khi heartbeat không OK, xác minh:

- ECS và SLS Project cùng Region (trừ trường hợp cross-region có cấu hình riêng).
- Agent có thực sự chạy và kết nối được endpoint SLS (public/internal tương ứng với network).
- Machine group nhận đúng host qua IP/custom identifier.
- Agent user identifier/UID và RAM permission hợp lệ.
- Firewall/security group/proxy/DNS có chặn kết nối không.
- Collection rule đã apply; một số giai đoạn khởi tạo có thể cần thời gian để heartbeat ổn định.

Tài liệu SLS có phương pháp xem log collector tại `/usr/local/ilogtail/ilogtail.LOG` hoặc các file chẩn đoán đi kèm tùy phiên bản. Đừng sửa/xóa checkpoint khi chưa hiểu tác động: collector có thể đọc lại hoặc bỏ qua dữ liệu.

### 20.3. Log format và size

Với Java, test cả các tình huống:

1. Event JSON ngắn bình thường.
2. Exception chứa nhiều `Caused by`.
3. Message chứa Unicode và ký tự newline.
4. Event gần giới hạn entry size.
5. Rolling file rename/truncate trong ECS.
6. Pod restart/schedule lại node.
7. Mất kết nối SLS vài phút và phục hồi.

Cần đo mất/trùng và độ trễ, không chỉ xác minh một dòng đơn giản.

## 21. Bài thực hành: quan sát Spring Boot trên ECS và ACK

**Bối cảnh:** hệ thống quản lý đơn hàng chạy một bản Spring Boot trên ECS để thử nghiệm và một Deployment hai Pod trên ACK. Mỗi request tạo đơn hàng dùng RDS, lưu hóa đơn vào OSS. Mục tiêu: sau khi phát sinh một lỗi giả lập, tìm được request và nguyên nhân trên SLS mà không cần SSH lần lượt vào từng máy.

### Phần A — Chuẩn hóa Java logs

1. Bật Spring Boot 3.4+ structured logging Logstash JSON.
2. Ghi event `order_created`, `order_failed`, `invoice_stored` và `collector_probe`, mỗi event có `requestId` và error code khi phù hợp.
3. Dùng `CorrelationFilter`, tạo requestId một lần cho HTTP request, xác minh MDC được xóa ở cuối.
4. Tạo một exception giả lập; xác minh stack trace được đóng gói trong JSON một dòng.
5. Chứng minh log **không** chứa Authorization header, STS token, customer email, raw request body hoặc presigned OSS URL.

### Phần B — Thu trên ECS

1. Tạo SLS Project và Standard Logstore trong Region sandbox.
2. Cấu hình Java ghi `/var/log/order-api/application.jsonl` với service account không phải root.
3. Cài LoongCollector qua ECS wizard, tạo machine group, xác nhận heartbeat.
4. Cấu hình JSON file collection và gắn vào đúng machine group.
5. Tạo event `collector_probe` mới, xác minh nó xuất hiện trong SLS và tìm được theo `requestId`.
6. Thử rotation rồi tiếp tục ghi 20 events; thống kê số event nhận để phát hiện thiếu/trùng.

### Phần C — Thu trên ACK

1. Triển khai Spring Boot ghi JSON một dòng ra stdout ở namespace sandbox.
2. Cài/kích hoạt LoongCollector DaemonSet đã được ACK hỗ trợ.
3. Tạo collection rule lọc namespace/container/label, gửi tới Logstore riêng hoặc Logstore chung có metadata.
4. Dùng `kubectl logs` xác nhận nguồn, rồi tìm event `collector_probe` trên SLS.
5. Rolling restart Deployment, xác minh log từ Pod mới có metadata mới và không mất khả năng truy vấn log lịch sử trong retention.
6. Tạo container khác không khớp filter và xác minh không bị thu vào Logstore ứng dụng.

### Phần D — Query, cảnh báo và sự cố

1. Bật field index cho `level`, `event`, `service`, `requestId`, `errorCode`.
2. Viết query đếm `ERROR` theo service, query theo requestId và top error codes.
3. Cấu hình một alert khi `order_failed` tăng trên ngưỡng thử nghiệm.
4. Bật/kiểm chứng trace correlation với ARMS nếu account có tính năng.
5. Thử ngắt LoongCollector trong sandbox có kiểm soát, xem alert telemetry gap và thời gian hồi phục.
6. Báo cáo ingest GB/ngày ước tính, retention, role quyền đọc log, chi phí và rủi ro lộ dữ liệu.

### Tiêu chí hoàn thành

- **Đúng nguồn:** ECS file và ACK stdout tạo log JSON parse được.
- **Đúng đường thu:** collector heartbeat và rule hoạt động, SLS có dữ liệu.
- **Đúng tìm kiếm:** requestId/traceId và error code query được với index.
- **Đúng an toàn:** không có secret/raw PII trong log, RAM theo quyền tối thiểu.
- **Đúng vận hành:** cảnh báo lỗi/mất telemetry, rotation/restart đã được thử.
- **Đúng chi phí:** retention, field indexes và ước tính ingestion có kiểm soát.
- **Đúng cleanup:** xóa đúng đối tượng test/Pod/Logstore sandbox khi không cần; tuyệt đối không xóa Logstore production vì **xóa Logstore có thể làm mất log không thể khôi phục**.

## 22. Ma trận kiểm thử và các trường hợp góc

| ID | Thiết lập | Kết quả mong đợi |
|---|---|---|
| T01 | Log INFO JSON từ Spring Boot | 1 event có `level`, `message`, `service` |
| T02 | Một HTTP request qua `CorrelationFilter` | Các log trong thread có cùng requestId, response có header |
| T03 | Hai request liên tiếp dùng lại thread | Không rò requestId cũ do MDC đã cleanup |
| T04 | Exception Java nhiều dòng | Một event JSON/hoặc được collector gom đúng, không chia vỡ |
| T05 | Message có Unicode/newline | JSON vẫn hợp lệ, không tạo record giả |
| T06 | Secret giả lập trong input | Không xuất hiện trong SLS theo policy |
| T07 | ECS LoongCollector chưa apply rule | Không có data dù agent chạy; sửa rule mới có data |
| T08 | ECS app file quay vòng | Không mất/trùng ngoài mức chấp nhận đã xác định |
| T09 | ACK Pod không khớp selector | Không bị thu vào Logstore của service |
| T10 | ACK container restart | Log mới có metadata Pod/container đúng |
| T11 | Collector ngừng gửi | Alert telemetry gap trong thời gian mục tiêu |
| T12 | Có data nhưng chưa index | Không query được như yêu cầu; sau index và dữ liệu mới thì tìm được |
| T13 | RAM role chỉ có project list | Không truy cập được logstore content ngoài quyền |
| T14 | Sai Region/endpoint | Heartbeat lỗi, xuất hiện diagnostics |
| T15 | Log event quá lớn | Collector cắt/từ chối theo giới hạn; app hạn chế event size |
| T16 | Hai rules thu cùng file/stdout | Phát hiện duplicate ingestion, sửa rule |
| T17 | Trace sampling | Log có requestId vẫn tìm được dù một trace không sampled |
| T18 | Hết retention | Dữ liệu cũ không còn trong SLS nhưng phải kiểm tra bản archive khác |
| T19 | Chi phí tăng khi bật DEBUG | Ingest/GB/ngày tăng, alert hoặc dashboard phát hiện |
| T20 | Dọn tài nguyên sandbox | Chỉ xóa đúng resources thử nghiệm, không ảnh hưởng log production |

## 23. Những lỗi thiết kế thường gặp

1. **Tin rằng có Logstore là đủ.** Chưa có agent/rule thì Logstore vẫn trống.
2. **Dùng `kubectl logs` làm kho lưu lịch sử.** Log cục bộ có thể mất khi Pod/node bị thay thế.
3. **Thu cùng event qua file và stdout.** Trùng log, sai thống kê và tốn tiền.
4. **Log request body và Authorization header vì “debug”.** Làm lộ dữ liệu nhạy cảm trên SLS/APM.
5. **Không chuẩn hóa JSON schema.** SQL analytics và correlation rất khó.
6. **Không tạo field indexes.** Có data nhưng truy vấn/phân tích không hoạt động như kỳ vọng.
7. **Sai time range hoặc lệch đồng hồ.** Tưởng log biến mất.
8. **Bỏ qua RAM.** Mọi developer được xem cả log production chứa customer context.
9. **Không thiết lập retention.** Storage/shipping tiếp tục phát sinh phí.
10. **Không test rotation/restart.** Log mất khi ECS disk đầy hoặc Pod thay thế.
11. **Đưa traceId tự sinh ngẫu nhiên.** Không liên kết được với trace thật trong ARMS.
12. **Copy CRD từ phiên bản agent cũ không tương thích.** Collection config bị controller từ chối hoặc sai parser.
13. **Sửa collection rule do CRD quản lý ngay trong console.** Bị GitOps/controller ghi đè.
14. **Tăng max log size vô hạn.** Buffer/throughput collector giảm, OOM và chi phí tăng.
15. **Chỉ theo dõi app ERROR, không theo dõi collector silence.** Pipeline logging hỏng mà không ai biết.
16. **Không tách ECS host logs khỏi managed RDS/OSS logs.** Bỏ sót nguồn dữ liệu cần thiết.
17. **Lấy audit log như log nghiệp vụ hoặc ngược lại.** Mỗi loại có retention, bảo mật và owner riêng.
18. **Xóa Logstore để dọn thử nghiệm nhưng nhầm production.** Dữ liệu đã xóa không thể phục hồi theo tài liệu SLS.

## 24. Checklist triển khai production

- [ ] Xác định nguồn: ECS file/journald, container stdout, ingress, RDS/OSS managed logs và chủ sở hữu.
- [ ] Chọn SLS Project/Logstore đúng Region, môi trường, loại dữ liệu và RAM boundary.
- [ ] Dùng Spring Boot 3.4+ structured logging hoặc JSON encoder tương thích với runtime cũ.
- [ ] Một event một dòng JSON, schema field ổn định, error/event code rõ ràng.
- [ ] Có requestId và traceId thật khi trace active; MDC/context được cleanup và propagate đúng.
- [ ] Không ghi tokens, passwords, signed URL, raw PII/prompt vào logs.
- [ ] LoongCollector/Logtail được cài đúng phiên bản và topology; không đồng thời hai collector cho cùng nguồn.
- [ ] ECS machine group heartbeat OK và collection rule đã apply vào đúng máy.
- [ ] ACK filter namespace/container/label chính xác; DaemonSet/sidecar mode được chọn có căn cứ.
- [ ] JSON parser và field indexes đúng schema; đã kiểm tra Query & Analysis bằng event probe.
- [ ] Có kiểm thử exception stack traces, rotation, container restart, pod rollout và log lớn.
- [ ] Có alert cho app errors **và** ingest/collector silence.
- [ ] ARMS/CloudMonitor được đối chiếu bằng requestId/traceId/RequestId của cloud service.
- [ ] Người xem log được cấp RAM tối thiểu; log audit/security được kiểm soát chặt hơn.
- [ ] Retention, SLS billing mode, index, ingestion volume và shipping archive đã được phê duyệt.
- [ ] Có runbook chẩn đoán từ nguồn → collector → Logstore → index → alert, và phương án khôi phục.

## 25. Câu hỏi tự kiểm tra

1. Vì sao `kubectl logs` không thể thay thế SLS khi điều tra Pod bị xóa hôm qua?
2. Khác biệt giữa ECS file collection và ACK container stdout collection là gì?
3. LoongCollector, Logtail, machine group, collection rule và Logstore có vai trò riêng ra sao?
4. Vì sao heartbeat OK không bảo đảm log được thu đúng?
5. Tại sao nên dùng JSON một dòng cho Java exceptions thay vì stack trace text nhiều dòng?
6. Khi bật `logging.structured.format.console: ecs`, chữ `ecs` là Alibaba Cloud ECS hay Elastic Common Schema?
7. Một requestId tự tạo có thể thay thế traceId của ARMS/OpenTelemetry không?
8. Vì sao `@Async` và message consumer thường làm mất MDC nếu không có context propagation?
9. Có data trong SLS nhưng tìm `level:ERROR` không thấy — cần kiểm tra những gì?
10. Field index khác full-text index như thế nào đối với SQL analysis?
11. Nếu một collection rule do `ClusterAliyunPipelineConfig` tạo, nên sửa ở đâu?
12. Vì sao không thu cả stdout và file của cùng ứng dụng khi chúng chứa cùng event?
13. Khi log chứa presigned OSS URL, rủi ro khác gì việc log object key?
14. Retention SLS 7 ngày có xóa bản sao đã shipping lên OSS không?
15. Những giới hạn nào của Logstore type Query làm nó không phù hợp dashboard SQL?
16. Một bộ lọc chỉ log lỗi nhưng collector ngừng hoạt động: phải dùng alert nào để phát hiện?
17. Những khoản phí có thể tăng khi bật DEBUG trên 50 Pod cùng lúc?
18. Tại sao phải kiểm thử file rotation, container restart và mất network để kết luận pipeline tin cậy?
19. Vai trò của ARMS trace, CloudMonitor RDS metrics và SLS log trong chẩn đoán một timeout?
20. Dùng resource nào để phân tách quyền xem log production với log dev?

## 26. Tài liệu tham khảo

Tài liệu chính thức được đối chiếu theo các sản phẩm hiện hành; khả năng hỗ trợ, tên thành phần, UI và chi phí có thể thay đổi theo Region/edition/version:

**Alibaba Cloud Simple Log Service và thu thập host:**

- [SLS — Collect and analyze ECS text logs using LoongCollector](https://www.alibabacloud.com/help/en/sls/getting-started) — quick start từ ECS tới Logstore, truy vấn và cảnh báo.
- [SLS — Continuously collect text logs from hosts](https://www.alibabacloud.com/help/en/sls/host-text-log-collection-auto-install) — máy ECS, machine group, incremental collection, heartbeat và file path.
- [SLS — Kubernetes container log collection](https://www.alibabacloud.com/help/en/sls/kubernetes-cluster-container-log-collection-instructions) — stdout, file, metadata, DaemonSet/sidecar và runtime limitations.
- [ACK — Collect container logs by LoongCollector DaemonSet](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/collect-kubernetes-cluster-text-logs-daemonset) — tích hợp collector trong cluster.
- [SLS — Use CRs to manage Logtail configurations](https://www.alibabacloud.com/help/en/sls/use-crd-to-manage-collection-configurations/) — AliyunPipelineConfig và AliyunLogConfig, GitOps.
- [SLS — AliyunPipelineConfig parameters](https://www.alibabacloud.com/help/en/sls/kubernetes-cr-parameter-description) — schema input/processor/flusher và chính sách source of truth.

**Truy vấn, quyền, retention và troubleshooting:**

- [SLS — Query and analysis quick start](https://www.alibabacloud.com/help/en/sls/quick-guide-to-query-and-analysis) — index, SQL examples và chọn time range.
- [SLS — Query and analyze JSON logs](https://www.alibabacloud.com/help/en/sls/query-and-analyze-json-logs) — JSON field index và SQL analysis.
- [SLS — Manage a Logstore](https://www.alibabacloud.com/help/en/sls/manage-a-logstore/) — Standard/Query, retention, billing mode, tiering.
- [SLS — RAM access control](https://www.alibabacloud.com/help/en/sls/log-service-ram-access-control-permissions-configuration) — fine-grained permissions theo Project/Logstore.
- [SLS — Troubleshoot heartbeat issues](https://www.alibabacloud.com/help/en/sls/troubleshooting-of-abnormal-heartbeat-problems) — cài agent, endpoint, UID/IP, heartbeat.
- [SLS — Troubleshoot LoongCollector collection issues](https://www.alibabacloud.com/help/en/sls/loongcollector-collection-exception-troubleshooting) — source, parser, rule, collection diagnostics.
- [SLS — Manage log retention](https://www.alibabacloud.com/help/en/sls/log-management) — data deletion, shipping và archive lifecycle.

**Java structured logging, tracing và agent:**

- [Spring Boot — Logging and structured logging](https://docs.spring.io/spring-boot/reference/features/logging.html) — `logging.structured.format.console/file`, ECS/GELF/Logstash JSON.
- [Spring — Structured logging in Spring Boot 3.4](https://spring.io/blog/2024/08/23/structured-logging-in-spring-boot-3-4/) — ví dụ output JSON cho Logback/SLF4J.
- [Alibaba Cloud ARMS — Log analysis and trace ID correlation](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/log-analysis) — liên kết Java logs với tracing.

**Ghi nhớ:** để thu log ECS, container và Java hiệu quả, hãy **chuẩn hóa nguồn log trước**, dùng collector phù hợp với ECS/ACK, kiểm tra đường dữ liệu **source → heartbeat/rule → SLS ingest → index → query → alert**, đồng thời giữ **quyền truy cập, bí mật, retention và chi phí** trong phạm vi kiểm soát. Một dashboard đẹp không chứng minh hệ thống quan sát tốt nếu collector có thể mất log hoặc log không liên kết được với request/traces.
