# Cấu hình agent và giới hạn đọc cấu hình riêng của Spring

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao OpenTelemetry Java agent không tự đọc các property source riêng của Spring Boot.
- Phân biệt cấu hình JVM/agent với cấu hình Spring Environment.
- Chọn biến môi trường, system property hoặc agent properties file để cấu hình telemetry theo môi trường.
- Hiểu vai trò của application.yml, profile, ConfigMap, Secret và Spring Cloud Config.
- Phân biệt Java agent với Spring Boot starter và SDK do ứng dụng tự khởi tạo.
- Tránh tạo hai SDK hoặc hai lớp instrumentation cùng hoạt động trong một ứng dụng.
- Thiết kế cách cung cấp service name, endpoint, sampler và propagator ổn định khi triển khai Spring Boot.
- Chẩn đoán trường hợp cấu hình trong Spring có giá trị nhưng Java agent không sử dụng.

## 1. Hai hệ cấu hình có mục đích khác nhau

Một ứng dụng Spring Boot thường có nhiều nguồn cấu hình: application.yml, application.properties, file theo profile, biến môi trường, system properties, command-line arguments, ConfigMap, Secret và Spring Cloud Config. Spring hợp nhất các nguồn này thành Environment để bean, controller và các thành phần ứng dụng truy cập.

OpenTelemetry Java agent có cơ chế cấu hình riêng. Agent được nạp vào JVM bằng -javaagent và đọc các nguồn cấu hình mà agent hỗ trợ, chủ yếu là:

- System properties của JVM, ví dụ -Dotel.service.name.
- Environment variables, ví dụ OTEL_SERVICE_NAME.
- File Java properties được chỉ định cho agent.
- Các extension hoặc SPI dành riêng cho autoconfiguration của OpenTelemetry.

Hai hệ cấu hình có thể nhận giá trị từ cùng một nền tảng triển khai, nhưng không tự động chia sẻ toàn bộ property source với nhau.

Ví dụ, khi Spring đọc spring.datasource.url từ application-prod.yml, điều đó không có nghĩa Java agent cũng có thể đọc một thuộc tính otel.exporter.otlp.endpoint đặt trong cùng file. Spring Environment và cơ chế cấu hình của agent là hai đường đọc khác nhau.

## 2. Vì sao Java agent không đọc application.yml?

Java agent được gắn vào JVM qua tùy chọn -javaagent. Agent khởi động và cài instrumentation trong vòng đời JVM, trước khi Spring Boot hoàn tất việc tạo ApplicationContext và hợp nhất các property source của ứng dụng.

Ở giai đoạn agent cấu hình SDK, agent không dùng Spring Environment làm nguồn cấu hình mặc định. Nó không tự khởi tạo Spring để đọc application.yml, không truy vấn @ConfigurationProperties và không đợi Spring Cloud Config tải cấu hình.

~~~text
JVM khởi động
   |
   +--> nạp OpenTelemetry Java agent
   |       |
   |       +--> đọc system properties
   |       +--> đọc environment variables
   |       +--> đọc agent properties file
   |       +--> cấu hình instrumentation / SDK
   |
   v
Application main
   |
   v
Spring Boot khởi tạo
   |
   +--> nạp application.yml
   +--> chọn Spring profile
   +--> hợp nhất Spring Environment
   +--> tạo bean và @ConfigurationProperties
~~~

Vì vậy, khai báo sau trong application.yml không tự cấu hình Java agent:

~~~yaml
otel:
  service:
    name: order-service
  exporter:
    otlp:
      endpoint: http://otel-collector:4318
~~~

Spring có thể đọc các khóa YAML này nếu ứng dụng có bean hoặc integration bind chúng. Nhưng Java agent không tự coi chúng là cấu hình agent chỉ vì tên khóa giống với thuộc tính OpenTelemetry.

Không nên dựa vào việc một instrumentation Spring được cài trong agent để suy ra agent có thể truy cập toàn bộ Spring Environment. Instrumentation hiểu framework và cấu hình autoconfiguration là hai khả năng riêng biệt.

## 3. Những cấu hình Spring nào không tự động trở thành cấu hình agent?

Với Java agent thuần, không giả định agent tự đọc các nguồn sau:

| Nguồn của Spring | Ví dụ | Agent có tự đọc không? |
|---|---|---|
| application.yml | otel.exporter.otlp.endpoint | Không |
| application.properties | otel.service.name | Không |
| File theo profile | application-prod.yml | Không |
| Spring profile | spring.profiles.active=prod | Không dùng để chọn agent properties file |
| @Value | @Value của Spring | Không |
| @ConfigurationProperties | Bean có prefix otel | Không |
| Spring Environment | environment.getProperty(...) | Không |
| Spring Cloud Config | Property tải từ config server | Không |
| Environment variables | OTEL_SERVICE_NAME | Có, nếu tên và giá trị là cấu hình agent được hỗ trợ |
| JVM system properties | -Dotel.service.name=order-service | Có |
| Agent Java properties file | otel.service.name=order-service | Có, khi được chỉ định đúng |

Một nguồn có thể được Spring và agent cùng sử dụng nếu nền tảng cung cấp nó cho cả hai. Chẳng hạn, Kubernetes có thể đặt OTEL_SERVICE_NAME thành biến môi trường cho container; Spring cũng nhìn thấy biến môi trường đó, còn agent đọc trực tiếp theo tên OTEL_*.

Điểm quan trọng là agent đọc biến môi trường của tiến trình, chứ không đọc giá trị đã được Spring biến đổi hoặc hợp nhất trong Environment.

## 4. Cấu hình agent bằng biến môi trường

Với container, Kubernetes hoặc nền tảng PaaS, biến môi trường thường là cách rõ ràng để cung cấp cấu hình agent theo môi trường.

Ví dụ:

~~~bash
JAVA_TOOL_OPTIONS="-javaagent:/opt/otel/opentelemetry-javaagent.jar"
OTEL_SERVICE_NAME="order-service"
OTEL_RESOURCE_ATTRIBUTES="service.namespace=commerce,deployment.environment.name=production,service.version=1.4.2"
OTEL_TRACES_EXPORTER="otlp"
OTEL_METRICS_EXPORTER="otlp"
OTEL_EXPORTER_OTLP_PROTOCOL="http/protobuf"
OTEL_EXPORTER_OTLP_ENDPOINT="http://otel-collector:4318"
OTEL_PROPAGATORS="tracecontext,baggage"
~~~

JVM đọc JAVA_TOOL_OPTIONS để nạp agent. Các biến OTEL_* được agent đọc khi cấu hình OpenTelemetry. Nếu chỉ đặt OTEL_SERVICE_NAME mà không nạp agent hoặc không có thành phần OpenTelemetry nào đọc biến đó, biến vẫn tồn tại nhưng không tự tạo telemetry.

Đối với Spring Boot, các biến trên có thể được khai báo ở cấu hình container hoặc manifest triển khai. Không cần đưa chúng vào application.yml chỉ để Java agent nhìn thấy.

## 5. Cấu hình bằng system properties

System properties phù hợp khi muốn truyền cấu hình trực tiếp qua lệnh JVM:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 \
  -Dotel.traces.sampler=parentbased_traceidratio \
  -Dotel.traces.sampler.arg=0.10 \
  -jar application.jar
~~~

Các tùy chọn -javaagent và -D phải được đặt trước -jar. Nếu đặt sau -jar, chúng có thể trở thành đối số của chương trình Spring Boot thay vì cấu hình JVM.

System properties có thể được đặt qua JAVA_TOOL_OPTIONS hoặc cơ chế khởi chạy của nền tảng. Khi cùng một thuộc tính xuất hiện ở nhiều nguồn, cần xét thứ tự ưu tiên của agent; không nên khai báo cùng một giá trị ở nhiều nơi nếu không có chủ đích override.

## 6. Dùng agent properties file riêng

Khi có nhiều thuộc tính, có thể gom chúng vào một file Java properties dành cho agent. File này không phải application.yml và không được Spring xử lý.

Ví dụ file /etc/otel/agent.properties:

~~~properties
otel.service.name=order-service
otel.resource.attributes=service.namespace=commerce,deployment.environment.name=production

otel.traces.exporter=otlp
otel.metrics.exporter=otlp
otel.logs.exporter=otlp

otel.exporter.otlp.protocol=http/protobuf
otel.exporter.otlp.endpoint=http://otel-collector:4318

otel.traces.sampler=parentbased_traceidratio
otel.traces.sampler.arg=0.10
otel.propagators=tracecontext,baggage
~~~

Chỉ định file cho agent bằng system property:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.javaagent.configuration-file=/etc/otel/agent.properties \
  -jar application.jar
~~~

Hoặc dùng biến môi trường tương ứng:

~~~bash
OTEL_JAVAAGENT_CONFIGURATION_FILE=/etc/otel/agent.properties
~~~

Agent properties file dùng cú pháp Java properties. Không đổi đuôi file thành .yml rồi đặt YAML vào đó. Cũng không giả định placeholder theo cú pháp Spring sẽ được xử lý giống trong application.yml. Nếu cần thay giá trị theo môi trường, hãy cung cấp biến môi trường/system property hoặc để nền tảng triển khai tạo file properties đã được thay thế trước khi JVM khởi động.

File phải tồn tại và có quyền đọc khi agent khởi tạo. Với container, có thể mount file từ ConfigMap hoặc volume; tránh đưa credential trực tiếp vào file nằm trong source control.

## 7. Thứ tự ưu tiên cấu hình và lỗi override

Java agent có thứ tự ưu tiên riêng giữa các nguồn. Với cấu hình phổ biến, system properties có ưu tiên cao hơn environment variables; environment variables có ưu tiên cao hơn agent properties file. Các extension autoconfiguration có thể bổ sung hoặc tùy chỉnh cấu hình theo API riêng.

Ví dụ:

| Nguồn | Giá trị |
|---|---|
| agent.properties | otel.service.name=orders |
| Environment | OTEL_SERVICE_NAME=order-service |
| JVM | -Dotel.service.name=order-api |

Trong trường hợp các nguồn trên cùng cấu hình một khóa, giá trị system property có độ ưu tiên cao nhất sẽ được dùng. Vì vậy, khi Spring hiển thị một giá trị trong Environment nhưng resource ở backend lại có giá trị khác, hãy kiểm tra các nguồn cấu hình agent độc lập.

Không dùng Spring Environment để suy ra giá trị cuối cùng của agent. Hãy kiểm tra lệnh JVM, biến môi trường thực tế của container, file agent properties được mount và log khởi động của agent.

## 8. Spring profile không tự chọn agent configuration

Spring profile cho phép ứng dụng nạp file như application-dev.yml hoặc application-prod.yml. Profile được Spring chọn trong quá trình khởi tạo Environment.

Java agent không tự ánh xạ spring.profiles.active thành một file agent tương ứng. Ví dụ, đặt:

~~~bash
SPRING_PROFILES_ACTIVE=production
~~~

không làm agent tự tìm agent-production.properties hoặc application-production.yml.

Để cấu hình agent theo môi trường, có thể:

- Đặt OTEL_* environment variables riêng trong mỗi Deployment.
- Truyền system properties khác nhau trong lệnh khởi chạy từng môi trường.
- Mount agent.properties riêng theo môi trường và chỉ định đường dẫn bằng OTEL_JAVAAGENT_CONFIGURATION_FILE.
- Dùng hệ thống quản lý cấu hình để render biến môi trường hoặc agent properties file trước khi tiến trình Java khởi động.

Spring profile vẫn có thể được dùng cho cấu hình nghiệp vụ, datasource, logging và các bean của ứng dụng. Chỉ cần tách rõ phần nào thuộc Spring và phần nào thuộc agent.

## 9. ConfigMap, Secret và Spring Cloud Config

Kubernetes ConfigMap và Secret là nguồn cung cấp cấu hình ở cấp triển khai. Chúng không phải property source riêng của Java agent hay Spring; ứng dụng và agent chỉ nhìn thấy giá trị khi nền tảng đưa chúng vào tiến trình hoặc mount thành file.

Ví dụ Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
spec:
  template:
    spec:
      containers:
        - name: application
          image: example/order-service:1.4.2
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-javaagent:/opt/otel/opentelemetry-javaagent.jar"
            - name: OTEL_SERVICE_NAME
              value: "order-service"
            - name: OTEL_EXPORTER_OTLP_ENDPOINT
              value: "http://otel-collector:4318"
            - name: OTEL_EXPORTER_OTLP_PROTOCOL
              value: "http/protobuf"
~~~

Trong cấu hình thực tế, có thể dùng envFrom để nạp nhiều biến từ ConfigMap hoặc Secret. Chỉ đưa giá trị không nhạy cảm vào ConfigMap. Token, API key và credential cần được lưu trong Secret hoặc secret manager.

Nếu Spring Cloud Config cung cấp một giá trị chỉ nằm trong Spring Environment, Java agent không tự đọc giá trị đó. Muốn dùng cho agent, cần đưa giá trị đến tiến trình dưới dạng environment variable, system property hoặc file agent properties trước khi agent khởi tạo.

Không nên tạo một cơ chế trong đó bean Spring đọc config server rồi cố thay đổi cấu hình agent sau khi agent đã hoạt động, trừ khi có integration được thiết kế và hỗ trợ rõ ràng cho việc đó.

## 10. application.yml vẫn có vai trò gì?

application.yml vẫn là nơi phù hợp cho cấu hình của ứng dụng Spring Boot. Ví dụ:

~~~yaml
spring:
  application:
    name: order-service
  profiles:
    active: production

management:
  endpoints:
    web:
      exposure:
        include: health,info

app:
  inventory:
    timeout: 800ms
  feature:
    show-delivery-estimate: true
~~~

Các khóa Spring này cấu hình Spring và ứng dụng. Nếu muốn tên dịch vụ trong OpenTelemetry agent là order-service, hãy đặt OTEL_SERVICE_NAME rõ ràng hoặc dùng cơ chế tích hợp được tài liệu hóa của giải pháp đang chọn. Không dựa vào giả định rằng spring.application.name luôn được Java agent tự động chuyển thành service.name.

Nếu một starter hoặc integration cụ thể có hỗ trợ lấy service name từ Spring application name, hãy kiểm tra phiên bản và hành vi thực tế bằng cách xem Resource được export. Cấu hình OTEL_SERVICE_NAME tường minh giúp kết quả ít phụ thuộc vào integration hơn.

## 11. Phân biệt Java agent, Spring Boot starter và SDK tự cấu hình

Có nhiều cách tích hợp OpenTelemetry vào Spring Boot. Chúng có ranh giới cấu hình khác nhau.

| Cách tích hợp | Thành phần khởi tạo | Nguồn cấu hình | Phạm vi |
|---|---|---|---|
| Java agent | Agent được nạp vào JVM | System properties, environment variables, agent properties và SPI được hỗ trợ | Instrumentation từ bên ngoài ứng dụng |
| Spring Boot starter | Auto-configuration của starter trong Spring | Các thuộc tính mà starter hỗ trợ, có thể tích hợp với Spring Environment tùy phiên bản | Tích hợp theo vòng đời Spring |
| SDK tự cấu hình | Bean hoặc code của ứng dụng | Nguồn mà ứng dụng chủ động đọc và chuyển vào SDK | Kiểm soát trực tiếp bởi ứng dụng |

Java agent không tự biến mọi Spring property thành agent property. Spring Boot starter có thể cung cấp cơ chế cấu hình riêng dựa trên Spring, nhưng chỉ các thuộc tính được starter hỗ trợ mới có hiệu lực. Hãy kiểm tra tài liệu của đúng artifact và phiên bản, không suy rộng từ việc một khóa có tiền tố otel.

Nếu ứng dụng tự xây SdkTracerProvider, SdkMeterProvider hoặc OpenTelemetrySdk, cần xác định rõ ứng dụng có đang sở hữu SDK hay Java agent đang sở hữu SDK. Không tạo thêm provider chỉ để đọc application.yml nếu agent đã quản lý pipeline, vì có thể dẫn đến hai SDK, hai exporter, span trùng hoặc dữ liệu không nhất quán.

## 12. Khi nào nên đọc cấu hình Spring bằng code?

Có trường hợp ứng dụng cần đọc cấu hình nghiệp vụ từ Spring Environment để bổ sung telemetry tùy chỉnh. Ví dụ, một bean đọc app.inventory.timeout rồi ghi giá trị đó thành span attribute hoặc resource attribute phù hợp.

Đây là logic của ứng dụng, không có nghĩa Java agent đã đọc application.yml. Ứng dụng có thể dùng Spring bean và OpenTelemetry API để ghi telemetry vào OpenTelemetry instance đang được tích hợp.

Ví dụ minh họa:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.trace.Span;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;
import java.time.Duration;

@Component
public class InventoryTelemetry {
    private static final AttributeKey<Long> TIMEOUT_MS =
        AttributeKey.longKey("app.inventory.timeout_ms");

    private final long timeoutMillis;

    public InventoryTelemetry(Environment environment) {
        Duration timeout = environment.getProperty(
            "app.inventory.timeout",
            Duration.class,
            Duration.ofMillis(800)
        );
        this.timeoutMillis = timeout.toMillis();
    }

    public void recordConfiguration() {
        Span span = Span.current();
        if (span.isRecording()) {
            span.setAttribute(TIMEOUT_MS, timeoutMillis);
        }
    }
}
~~~

Ví dụ chỉ minh họa việc Spring đọc cấu hình ứng dụng và mã nghiệp vụ ghi một attribute. Không gọi recordConfiguration ở mọi request nếu attribute là cấu hình ổn định; có thể ghi tại span phù hợp hoặc dùng resource attribute khi giá trị mô tả toàn bộ service instance.

Không đưa secret hoặc dữ liệu cá nhân vào span/resource. Không tạo OpenTelemetry SDK thứ hai trong bean này; dùng API instance được integration chính của ứng dụng cung cấp.

## 13. Thay đổi cấu hình sau khi ứng dụng đã chạy

Nhiều cấu hình Java agent được đọc khi agent hoặc SDK khởi tạo. Thay đổi application.yml, cập nhật Spring Cloud Config hoặc refresh bean không tự động làm agent nạp lại mọi thuộc tính.

Ví dụ, khi Spring Cloud Config refresh app.inventory.timeout, bean nghiệp vụ có thể nhận giá trị mới nếu ứng dụng hỗ trợ refresh. Nhưng không nên giả định OTEL_EXPORTER_OTLP_ENDPOINT, sampler hoặc instrumentation của Java agent cũng được thay đổi tương ứng.

Với cấu hình agent, cách vận hành an toàn thường là:

1. Cập nhật biến môi trường, system property hoặc file agent properties tại nguồn triển khai.
2. Tạo rollout hoặc khởi động lại JVM theo quy trình của nền tảng.
3. Kiểm tra agent đã nhận cấu hình mới và telemetry đi đến endpoint mong muốn.

Một số thành phần có API runtime riêng, nhưng không có nghĩa mọi thuộc tính agent đều hỗ trợ reload động. Chỉ dựa vào khả năng được tài liệu hóa của đúng thành phần và phiên bản.

## 14. Tránh cấu hình trùng lặp và instrumentation trùng

Một ứng dụng có thể vô tình kết hợp Java agent, Spring Boot starter và SDK tự cấu hình. Nếu nhiều thành phần cùng tạo span cho HTTP request hoặc cùng cấu hình exporter, backend có thể nhận span trùng, resource khác nhau hoặc metric bị nhân đôi.

Trước khi triển khai, xác định:

- Thành phần nào nạp instrumentation tự động?
- Thành phần nào khởi tạo OpenTelemetry SDK?
- Thành phần nào sở hữu tracer provider, meter provider và exporter?
- Cấu hình endpoint, service name và sampler được cung cấp từ nguồn nào?
- Instrumentation nào đã được Java agent bao phủ và instrumentation nào do starter hoặc code tự tạo?

Chọn một cơ chế chính cho SDK và automatic instrumentation. Nếu cần kết hợp agent với instrumentation thủ công, hãy dùng OpenTelemetry API và kiểm tra rõ instance/provider đang được sử dụng. Tránh đăng ký thêm instrumentation tương đương trong starter hoặc code ứng dụng.

## 15. Quy trình chẩn đoán khi Spring có cấu hình nhưng agent không dùng

Khi thấy giá trị trong Spring Actuator, Environment hoặc log của bean nhưng telemetry không phản ánh giá trị đó, hãy kiểm tra theo thứ tự:

1. Xác nhận tiến trình thực sự nạp Java agent bằng -javaagent hoặc JAVA_TOOL_OPTIONS.
2. Xác nhận tên biến môi trường và system property đúng cú pháp OTEL_* / otel.*.
3. Kiểm tra system properties, environment variables và agent properties file để phát hiện override.
4. Xác nhận đường dẫn agent properties file tồn tại và agent có quyền đọc.
5. Kiểm tra cấu hình không chỉ nằm trong application.yml hoặc application-prod.yml.
6. Xác nhận Spring profile đang hoạt động không bị nhầm với profile cấu hình agent.
7. Kiểm tra startup log của agent và endpoint exporter.
8. Xem Resource, exporter và trace thực tế ở Collector/backend.
9. Nếu dùng Spring Boot starter, kiểm tra property đó có nằm trong danh sách cấu hình được starter hỗ trợ hay không.
10. Nếu có SDK tự cấu hình, xác định provider nào đang phát telemetry.

Không kết luận agent bị lỗi chỉ vì Spring Environment trả về một giá trị khác. Trước hết phải xác định hai hệ cấu hình đang nhận dữ liệu từ đâu.

## 16. Bảng lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| application.yml có otel.exporter.otlp.endpoint nhưng agent vẫn gửi đến endpoint khác | Java agent không đọc Spring YAML | Đặt OTEL_EXPORTER_OTLP_ENDPOINT hoặc system property |
| application-prod.yml không đổi service name | Spring profile không chọn agent properties | Cấu hình agent riêng theo Deployment/môi trường |
| @Value đọc đúng nhưng agent không đổi sampler | Bean Spring không phải nguồn cấu hình sampler của agent | Cung cấp OTEL_TRACES_SAMPLER trước startup |
| Spring Cloud Config refresh nhưng exporter vẫn dùng endpoint cũ | Agent không tự refresh từ Spring Environment | Cập nhật nguồn cấu hình agent và rollout JVM |
| Có hai trace cho một HTTP request | Agent và starter/manual instrumentation cùng tạo span | Chọn một cơ chế instrumentation và kiểm tra lại |
| Service name khác spring.application.name | Không có mapping tự động trong cấu hình đang dùng | Đặt OTEL_SERVICE_NAME hoặc cấu hình integration được hỗ trợ |
| File agent properties không có hiệu lực | Chưa chỉ định đúng đường dẫn hoặc bị nguồn ưu tiên cao ghi đè | Kiểm tra OTEL_JAVAAGENT_CONFIGURATION_FILE và nguồn khác |
| Spring starter đọc được property nhưng agent không đọc | Starter có cơ chế Spring binding riêng | Phân biệt starter với Java agent và kiểm tra tài liệu phiên bản |
| Thay đổi biến môi trường nhưng process cũ vẫn giữ cấu hình | Cấu hình đã được đọc khi startup | Rollout hoặc khởi động lại JVM |

## 17. Nguyên tắc triển khai cho Java/Spring Boot

Với Java agent, đặt cấu hình telemetry ở nơi agent có thể đọc trực tiếp: system properties, environment variables hoặc agent properties file. Dùng ConfigMap/Secret, biến môi trường của container hoặc file được mount để cung cấp giá trị theo môi trường. Không đặt cấu hình agent chỉ trong application.yml và chờ agent tự đọc.

Giữ application.yml cho cấu hình Spring và nghiệp vụ. Dùng Spring profile cho datasource, feature flag và bean configuration; dùng OTEL_* hoặc agent properties riêng cho service resource, OTLP endpoint, exporter, sampler và propagator. Nếu dùng Spring Boot starter, kiểm tra chính xác cơ chế binding mà phiên bản starter hỗ trợ.

Xác định một thành phần sở hữu SDK và automatic instrumentation để tránh provider hoặc span trùng. Nếu code ứng dụng cần đọc Spring Environment để bổ sung telemetry, hãy dùng OpenTelemetry API của integration đang hoạt động và chỉ ghi dữ liệu có ngữ nghĩa phù hợp. Với thay đổi cấu hình agent, chuẩn bị rollout JVM và xác minh Resource, endpoint cùng trace thực tế sau khi khởi động.

## Tài liệu tham khảo

- [OpenTelemetry Java agent — Configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
- [OpenTelemetry Java agent — Getting started](https://opentelemetry.io/docs/zero-code/java/agent/getting-started/)
- [OpenTelemetry Java SDK — Configuration](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry Spring Boot starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/)
- [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)

## Kết luận

Java agent và Spring Boot có hai cơ chế cấu hình riêng. Agent đọc system properties, environment variables và agent properties file; Spring đọc application.yml, profile, Environment, @Value và các property source tích hợp. Vì agent không tự đọc Spring Environment, thay đổi Spring profile hoặc Spring Cloud Config không tự cập nhật endpoint, sampler hay instrumentation của agent. Hãy cung cấp cấu hình agent từ nguồn runtime mà agent hỗ trợ, phân biệt rõ Java agent với Spring Boot starter và SDK tự cấu hình, đồng thời chỉ để một cơ chế chính sở hữu SDK và automatic instrumentation.
