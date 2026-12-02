# Quan sát ứng dụng Spring Boot với PostgreSQL, Redis và Kafka

Một API trả lời chậm có thể do query PostgreSQL, cache Redis không hiệu quả, producer Kafka chờ phản hồi hoặc công việc nền xử lý không kịp. Chỉ nhìn CPU của ứng dụng hoặc một biểu đồ latency tổng sẽ khó phân biệt các nguyên nhân này.

Bài thực hành trong chương **Thực hành tổng hợp** xây một đường quan sát cho ứng dụng Spring Boot cùng ba phụ thuộc. Người học cần nối metrics, logs và APM để đi từ triệu chứng đến bằng chứng, kiểm tra một số lỗi có phạm vi và giải thích tác động tới trải nghiệm sử dụng.

Đây là bài hướng dẫn triển khai trong lab được phép. Các đoạn YAML là cấu hình theo từng thành phần, không phải một kho ứng dụng hoàn chỉnh có thể chạy nguyên khối. Người học cần chuẩn bị ứng dụng theo hợp đồng chức năng bên dưới, chọn phiên bản tương thích và thay các placeholders trước khi áp dụng. Bài không yêu cầu chạy lệnh hoặc thay đổi hệ thống production.

## 1. Kết quả cần đạt và phạm vi sản phẩm

Sau thực hành, cần chứng minh được:

| Năng lực | Bằng chứng |
|---|---|
| Quan sát API | Có requests, lỗi và độ trễ của các endpoint lab |
| Quan sát PostgreSQL | Agent check kết nối được và có metrics phù hợp |
| Quan sát Redis | Có metrics bộ nhớ hoặc hoạt động, cùng bằng chứng cache hit/miss ở ứng dụng |
| Quan sát Kafka | Phân biệt metrics broker với lag của consumer group |
| Liên kết tín hiệu | Từ một request hoặc đơn hàng đi tới logs và trace liên quan |
| Điều tra lỗi | Có timeline, giả thuyết, bằng chứng phân biệt và xác nhận khôi phục |
| Quản lý dữ liệu | Tags ổn định, không dùng từng order ID làm metric tag, có giới hạn tải lab |

Phần bắt buộc gồm APM của ứng dụng, logs ứng dụng và các Agent integrations tiêu chuẩn phù hợp. Database Monitoring, Data Streams Monitoring, Kafka Console và Continuous Profiler có thể là phần mở rộng riêng nếu môi trường có quyền và nhu cầu; chúng không phải điều kiện để hoàn thành đường thực hành cơ bản.

Không mặc định một tài khoản có sẵn mọi tính năng. Trước khi bắt đầu, xác nhận quyền xem dữ liệu, tạo tài sản lab và các sản phẩm được phép sử dụng.

Sản phẩm cuối là một bộ bằng chứng có thể đọc lại: topology, cấu hình đã chọn, danh sách phiên bản, một dashboard lab, monitor đề xuất hoặc được tạo trong phạm vi cho phép, cùng báo cáo các tình huống thử.

Một ảnh chụp Service Map đẹp chưa đủ thay thế các bằng chứng kết nối và dữ liệu đầu cuối.

## 2. Thiết kế hai luồng nghiệp vụ có thể kiểm tra

Sử dụng hai tiến trình ứng dụng cùng một codebase nếu thuận tiện:

- `orders-api`: phục vụ HTTP, đọc cache và tạo đơn hàng.
- `orders-worker`: nhận Kafka event rồi hoàn thành một bước xử lý.

Hợp đồng chức năng:

| Endpoint hoặc công việc | Hành vi cần có |
|---|---|
| `GET /products/{id}` | Đọc Redis; nếu miss thì đọc PostgreSQL rồi ghi cache với TTL |
| `POST /orders` | Tạo order, ghi trạng thái và phát event Kafka theo kết quả đã xác định |
| `GET /orders/{id}` | Đọc trạng thái hiện tại từ PostgreSQL |
| Consumer group `orders-worker-lab` | Nhận event và cập nhật trạng thái đã xử lý |
| Health/readiness lab | Cho biết ứng dụng sẵn sàng theo chính sách của lab |

Các trạng thái order ví dụ:

```text
PENDING -> PUBLISHED -> PROCESSED
           hoặc
        PUBLISH_FAILED
```

Cần định nghĩa phản hồi HTTP theo kết quả thực tế: chấp nhận đơn hàng không đồng nghĩa công việc nền đã hoàn tất.

Việc ghi PostgreSQL và publish Kafka không tự tạo thành một transaction phân tán. Trong lab, phải ghi rõ cách xử lý publish thất bại, retry cùng idempotency. Có thể dùng một triển khai outbox đã có hoặc một thiết kế đơn giản có trạng thái lỗi rõ ràng; không tuyên bố đảm bảo exactly-once chỉ vì luồng chạy thành công một lần.

Định danh `order_id` giúp liên kết các bước nghiệp vụ trong logs. Nó không được dùng làm chiều của mọi custom metric.

Luồng đọc cache và luồng đặt hàng tạo hai câu hỏi khác nhau: API đồng bộ chậm ở đâu, và công việc nền có đang bị dồn lại không?

## 3. Vẽ topology và phân biệt đường nghiệp vụ với đường telemetry

```mermaid
flowchart LR
    U[Client lab] --> A[Spring Boot orders-api]
    A --> R[Redis cache]
    A --> P[PostgreSQL]
    A --> K[Kafka topic orders-created]
    K --> W[Spring Boot orders-worker]
    W --> P
    A -. traces và logs .-> D[Datadog Agent]
    W -. traces và logs .-> D
    P -. Agent check .-> D
    R -. Agent check .-> D
    K -. JMX và offsets .-> D
    D --> DD[Datadog site của lab]
```

Đường liền mô tả công việc ứng dụng; đường chấm mô tả thu thập quan sát. PostgreSQL check có kết nối được không phải cùng câu hỏi với ứng dụng có quyền đọc bảng nghiệp vụ hay không.

Topology lab đề xuất dùng một mạng container riêng với các tên:

```text
orders-api
orders-worker
postgres
redis
kafka
datadog-agent
```

Các địa chỉ bên trong mạng:

| Đích | Địa chỉ minh họa |
|---|---|
| PostgreSQL | `postgres:5432` |
| Redis | `redis:6379` |
| Kafka client listener | `kafka:9092` |
| Kafka JMX endpoint | `kafka:9999`, nếu đã cấu hình phù hợp |
| Trace receiver | `datadog-agent:8126` |

Tên cùng cổng là lựa chọn của lab. Chúng chỉ đúng khi cấu hình thực tế tương ứng.

Không dùng `localhost` trong container ứng dụng để trỏ đến container PostgreSQL hoặc Agent khác. Nó thường chỉ chính namespace mạng của tiến trình đó.

Kafka cần advertised listener mà cả ứng dụng và Agent dùng offsets có thể truy cập. Việc bootstrap address mở được chưa đủ nếu broker trả về một địa chỉ khác không truy cập được từ mạng lab.

## 4. Chuẩn bị phiên bản, credentials và dữ liệu mẫu

Lập bảng phiên bản trước:

| Thành phần | Thông tin cần ghi |
|---|---|
| Java runtime | Bản cụ thể cùng kiến trúc |
| Spring Boot | Bản cụ thể và dependencies do BOM quản lý |
| Datadog Java SDK | Bản JAR được cố định |
| Datadog Agent | Image hoặc package cụ thể; khả năng JMX nếu dùng |
| PostgreSQL, Redis, Kafka | Phiên bản cùng cách triển khai |
| Client libraries | JDBC, Redis client và Kafka client |
| Logging | JSON encoder hoặc cấu hình logging đang dùng |

Đối chiếu runtime, framework và clients theo ma trận Java của Datadog. Không chỉ xác nhận “có Java” rồi mặc định mọi instrumentation đều tương thích. [Tài liệu Java Compatibility Requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/java/).

Chuẩn bị riêng danh tính ứng dụng và danh tính Agent cho PostgreSQL, Redis hoặc Kafka khi cần xác thực. Không dùng quyền quản trị của ứng dụng để thay mọi tài khoản giám sát.

Dữ liệu mẫu cần nhỏ và không mang thông tin cá nhân:

```text
Products:
  LAB-P001, LAB-P002, LAB-P003

Orders:
  định danh do ứng dụng tạo

Kafka topic:
  orders-created

Consumer group:
  orders-worker-lab

Cache keys:
  lab:product:<product-id>
```

Xác định cách reset chỉ dữ liệu lab. Không dùng thao tác xóa toàn bộ cache hoặc dữ liệu trên một dịch vụ đang dùng chung.

Ghi hạn tải, thời gian thực hành và mức usage được phép. Một lab có thể phát sinh phí thu thập; chọn lượng nhỏ đủ tạo bằng chứng, không cần chạy tải lớn để học cách nối tín hiệu.

## 5. Thống nhất service, env, version và tags

Dùng một bộ định danh nhất quán:

| Đối tượng | Service gợi ý | Env |
|---|---|---|
| API | orders-api | lab |
| Worker | orders-worker | lab |
| PostgreSQL integration | orders-postgres | lab |
| Redis integration | orders-redis | lab |
| Kafka integration | orders-kafka | lab |

Service của dependency span có thể được tracer đặt theo quy tắc instrumentation. Không đổi tên tùy ý chỉ để giống bảng; cần ghi mapping giữa service ứng dụng, dependency và nguồn integration thực tế.

Các chiều quản trị gợi ý:

```text
env:lab
team:learning
project:orders-observability
version:<bản ứng dụng cụ thể>
```

Trong ví dụ, `version` của API/worker là bản ứng dụng, không phải Agent version.

Tags cần phục vụ truy vấn ổn định. Tránh `order_id`, `request_id`, toàn bộ SQL hoặc payload Kafka trong tag metric. Các định danh chi tiết có thể nằm ở logs hoặc span attributes theo chính sách dữ liệu phù hợp.

Lập truy vấn kiểm tra tối thiểu:

```text
service:orders-api env:lab
service:orders-worker env:lab
project:orders-observability env:lab
```

Cần kiểm tra đúng ngữ nghĩa tìm tags của từng sản phẩm. Một log có tag project không chứng minh mọi metrics và spans đã có cùng tag.

Một bảng mapping nhỏ sẽ hữu ích khi so timeline API, worker và phụ thuộc. Không nên tạo tên dịch vụ khác nhau mỗi lần chạy lab; dùng định danh ổn định và phân biệt đợt bằng một thuộc tính có phạm vi khi cần.

## 6. Cấu hình đường nhận APM và thu logs của Agent

Đoạn Compose sau chỉ mô tả phần Agent; các dịch vụ khác và mạng lab cần được khai báo tương ứng:

```yaml
services:
  datadog-agent:
    image: registry.datadoghq.com/agent:<PINNED_VERSION>-jmx
    environment:
      DD_API_KEY: "<nạp từ cơ chế secrets của lab>"
      DD_SITE: "<site của tổ chức>"
      DD_APM_ENABLED: "true"
      DD_APM_NON_LOCAL_TRAFFIC: "true"
      DD_LOGS_ENABLED: "true"
      DD_LOGS_CONFIG_CONTAINER_COLLECT_ALL: "false"
      DD_TAGS: "env:lab team:learning project:orders-observability"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - /var/lib/docker/containers:/var/lib/docker/containers:ro
      - ./conf.d:/etc/datadog-agent/conf.d:ro
    networks:
      - lab
```

Đây là phần cấu hình minh họa cho Docker Linux. Cần bổ sung mounts và cấu hình theo cách thu thập host/container của nền tảng thực tế; không dùng nguyên đường dẫn Linux trên Windows hoặc macOS.

Ứng dụng ở container khác cần tới đúng Agent trên cùng mạng. `DD_APM_NON_LOCAL_TRAFFIC` cho phép receiver nhận từ nơi khác ngoài loopback; không cần publish cổng APM ra toàn bộ máy ngoài mạng lab chỉ để hai container giao tiếp. [Tài liệu Tracing Docker Applications](https://docs.datadoghq.com/containers/docker/apm/).

Thu logs container cần bật collection và có cấu hình cho các nguồn được chọn. Trong bài này, không bật thu tất cả container theo mặc định; chọn logs API/worker và bổ sung phụ thuộc khi công việc cần. Cơ chế collection còn phụ thuộc log driver, mounts và nền tảng. [Tài liệu Docker Log Collection](https://docs.datadoghq.com/containers/docker/log/).

Đường Kafka JMX yêu cầu Agent có tiện ích JVM phù hợp. Image JMX-enabled sử dụng hậu tố `-jmx` theo hướng dẫn Datadog; chọn tag cụ thể đã kiểm tra. [Tài liệu Autodiscovery with JMX](https://docs.datadoghq.com/containers/guide/autodiscovery-with-jmx/).

Không lưu API key thật trong ví dụ hoặc commit. Chuẩn bị secrets theo cơ chế được phép rồi xác minh Agent gửi tới đúng tổ chức và site.

## 7. Gắn Java SDK vào API và worker

Chọn cách thủ công để thấy rõ đường cấu hình. Chuẩn bị `dd-java-agent.jar` của một phiên bản cụ thể đã đối chiếu; không cần đóng SDK vào mã nghiệp vụ.

Ví dụ khởi động:

```bash
java -javaagent:/opt/datadog/dd-java-agent.jar   -jar /app/orders.jar
```

Các biến môi trường cho API:

```text
DD_AGENT_HOST=datadog-agent
DD_TRACE_AGENT_PORT=8126
DD_SERVICE=orders-api
DD_ENV=lab
DD_VERSION=<application-version>
DD_LOGS_INJECTION=true
```

Worker dùng cùng đường gửi nhưng `DD_SERVICE=orders-worker`.

Datadog hỗ trợ cách gắn Java SDK bằng `-javaagent` cùng cấu hình tracing. Cần chọn một phương pháp instrumentation rõ ràng và xác minh phiên bản thực tế; không đồng thời thêm một cách injection khác mà chưa có thiết kế. [Tài liệu Tracing Java Applications](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/java/).

Đoạn cấu hình Spring Boot minh họa, cần thay secrets và áp dụng phù hợp từng tiến trình:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://postgres:5432/orders_lab
    username: "<APP_DB_USER>"
    password: "<APP_DB_PASSWORD>"
  data:
    redis:
      host: redis
      port: 6379
      username: "<APP_REDIS_USER>"
      password: "<APP_REDIS_PASSWORD>"
  kafka:
    bootstrap-servers: kafka:9092
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
    consumer:
      group-id: orders-worker-lab
      enable-auto-commit: false
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
    listener:
      ack-mode: record
```

Ví dụ dùng payload JSON được ứng dụng serialize thành string. Producer và consumer phải thống nhất schema. Cấu hình Kafka trên không thay các yêu cầu xử lý lỗi, retry và idempotency của ứng dụng.

Trong bài, worker cập nhật trạng thái trước khi kết thúc xử lý record thành công. Cần biết chính xác policy commit/error handler của bản Spring Kafka được chọn; không dùng một lựa chọn ack để tuyên bố không thể trùng hoặc mất xử lý.

Gọi một endpoint nhỏ, xác minh service API xuất hiện và có dữ liệu mới. Sau đó mới tăng sang luồng có phụ thuộc.

Nếu host metrics đã có nhưng APM không có, kiểm tra SDK được nạp, địa chỉ Agent, mạng container và startup logs. Host metrics không chứng minh SDK đã gửi traces thành công.

## 8. Thu logs JSON và nối với trace

Ứng dụng nên phát logs có cấu trúc, ví dụ nội dung một sự kiện lab:

```json
{
  "event_type": "order_publish_completed",
  "service": "orders-api",
  "env": "lab",
  "version": "lab-build-a",
  "order_id": "LAB-ORDER-042",
  "outcome": "success",
  "duration_ms": 18,
  "message": "Order event accepted by broker",
  "dd.trace_id": "<ID do tracer cung cấp>",
  "dd.span_id": "<ID do tracer cung cấp>"
}
```

Đây là schema đầu ra mong đợi, không phải lệnh tự tạo trace IDs. Logging encoder cần thực sự xuất các giá trị correlation trong context đang hoạt động.

Java tracer hỗ trợ correlation injection với các logging frameworks được hỗ trợ. Log collection vẫn phải được cấu hình, và nếu field trace ID được đặt ở đường khác cần mapping đúng để Datadog hiểu. Một log ngoài active span có thể không có correlation ID hợp lệ. [Tài liệu Correlating Java Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/java/).

Ví dụ labels trên container API:

```yaml
labels:
  com.datadoghq.ad.logs: >-
    [{"source":"java","service":"orders-api"}]
  com.datadoghq.tags.env: "lab"
  com.datadoghq.tags.service: "orders-api"
  com.datadoghq.tags.version: "lab-build-a"
```

Worker đổi service thành orders-worker. Cần kiểm tra labels thực sự nằm trên container được tạo và Agent có thể phát hiện nguồn logs.

Nghiệm thu theo một order:

1. Ghi mốc UTC và order ID.
2. Tìm log API theo `service:orders-api env:lab`.
3. Xem field trace ID ở đúng kiểu dữ liệu.
4. Mở trace liên quan khi trace đã được thu và giữ.
5. Tìm log worker theo order ID để theo dõi nghiệp vụ bất đồng bộ.

Không giả định mọi log có trace ID đều có trace còn truy cập được; retention và lựa chọn giữ cần được xem riêng. Order ID là bằng chứng nghiệp vụ bổ sung, không thay thế context propagation.

Không ghi passwords, authorization headers, toàn bộ SQL parameters hoặc payload người dùng chỉ để làm bài dễ tìm. Giữ các trường phục vụ câu hỏi và dữ liệu lab.

## 9. Thu metrics PostgreSQL bằng standard integration

Chuẩn bị tài khoản giám sát riêng. Với PostgreSQL hiện đại phù hợp hướng dẫn, các quyền cần thiết của standard integration gồm vai trò giám sát và truy cập thống kê; không dùng superuser như cách mặc định. Xác minh bằng user Agent thực sự sử dụng. [Tài liệu Postgres integration](https://docs.datadoghq.com/integrations/postgres/).

Ví dụ nội dung `postgres.d/conf.yaml` cho lab:

```yaml
init_config: {}
instances:
  - host: postgres
    port: 5432
    dbname: orders_lab
    username: datadog
    password: "<PG_MONITOR_PASSWORD>"
    tags:
      - env:lab
      - service:orders-postgres
      - project:orders-observability
```

Placeholder cần được thay hoặc nạp qua cơ chế secrets đã cấu hình; nó không tự được Agent giải quyết.

Kiểm tra:

| Bước | Bằng chứng |
|---|---|
| Network | Agent truy cập đúng PostgreSQL trong mạng lab |
| Authentication | User giám sát đăng nhập được |
| Permissions | Query thống kê cần thiết không bị từ chối |
| Agent status | Instance postgres có trạng thái phù hợp |
| Datadog | Metrics có điểm mới cùng tags đã xác nhận |

Các tín hiệu khởi đầu có thể dùng gồm `postgresql.connections` và service check `postgres.can_connect`. Phạm vi metrics còn phụ thuộc cấu hình; standard integration không tự cung cấp mọi tính năng query-level của Database Monitoring. [Tài liệu Postgres integration](https://docs.datadoghq.com/integrations/postgres/).

So sánh hai đường:

- APM JDBC span giúp xem lời gọi từ ứng dụng trong một request.
- Integration giúp xem trạng thái PostgreSQL ở phạm vi được thu.

Một JDBC span chậm không tự chứng minh PostgreSQL CPU cao hoặc có lock. Cần thêm bằng chứng liên quan trước khi kết luận nguyên nhân.

Đừng gắn một cơ sở dữ liệu dùng chung thành nhiều nguồn check trùng nhau nếu chưa có mục đích rõ ràng.

## 10. Thu metrics Redis và tách cache hit/miss của ứng dụng

Ví dụ `redisdb.d/conf.yaml`:

```yaml
init_config: {}
instances:
  - host: redis
    port: 6379
    username: "<REDIS_MONITOR_USER>"
    password: "<REDIS_MONITOR_PASSWORD>"
    tags:
      - env:lab
      - service:orders-redis
      - project:orders-observability
```

Tài khoản và ACL cần phù hợp các thao tác mà integration dùng; không chỉ kiểm tra một lệnh PING. Redis integration thu các nhóm thông tin như memory, clients, keys và persistence. `redis.mem.used` là một metric có thể dùng để bắt đầu quan sát bộ nhớ. [Tài liệu Redis integration](https://docs.datadoghq.com/integrations/redis/).

Nghiệm thu:

1. Agent check kết nối được và không báo lỗi quyền liên quan.
2. Có điểm Redis metrics trong khoảng lab.
3. Gọi cùng product nhiều lần.
4. Logs ứng dụng ghi cache miss/hit theo thiết kế.
5. Trace của lần miss có đường đọc PostgreSQL nếu triển khai đúng.
6. Trace của lần hit không cần cùng truy vấn database của cache miss.

Cache metrics ở server không luôn bằng số requests của endpoint. Redis có thể phục vụ các key và client khác; phân tích theo câu hỏi đang cần.

Nên có event ứng dụng:

```text
event_type=product_lookup
cache_result=hit|miss|error
product_id=<mã lab>
duration_ms=<thời gian>
```

Nếu tạo custom metric từ event, chỉ dùng các chiều cần thiết như service, env, cache_result và operation. Không dùng product ID nếu tập giá trị không được kiểm soát hoặc không cần cho phép tổng hợp.

Cần phân biệt cache miss bình thường với lỗi kết nối Redis. Ứng dụng fallback tốt có thể vẫn trả 2xx khi Redis lỗi nhưng latency và tải PostgreSQL tăng. Đó là một tình huống quan sát cần giải thích, không chỉ đếm lỗi HTTP.

## 11. Thu Kafka broker metrics và consumer lag riêng

Kafka Broker integration dùng JMX/JMXFetch, còn Kafka Consumer integration đọc offsets để tính lag. Hai check trả lời hai câu hỏi khác nhau: broker có hoạt động phù hợp không, và consumer group đã theo kịp dữ liệu tới đâu. [Tài liệu Kafka Broker](https://docs.datadoghq.com/integrations/kafka/), [Tài liệu Kafka Consumer](https://docs.datadoghq.com/integrations/kafka-consumer/).

Ví dụ `kafka.d/conf.yaml` cho một JMX endpoint đã chuẩn bị:

```yaml
init_config:
  is_jmx: true
  collect_default_metrics: true
instances:
  - host: kafka
    port: 9999
    tags:
      - env:lab
      - service:orders-kafka
      - project:orders-observability
```

JMX/RMI cần quảng bá địa chỉ và các cổng mà Agent thực sự truy cập được. Một cổng JMX mở chưa đủ nếu RMI trả hostname khác hoặc một cổng không phù hợp. Giữ endpoint trong mạng lab và áp cơ chế xác thực phù hợp khi môi trường yêu cầu.

Ví dụ `kafka_consumer.d/conf.yaml`:

```yaml
init_config: {}
instances:
  - kafka_connect_str: kafka:9092
    consumer_groups:
      orders-worker-lab: {}
    tags:
      - env:lab
      - service:orders-kafka
      - project:orders-observability
```

Bổ sung TLS/SASL theo cấu hình broker thực tế nếu dùng. Không coi snippet không có authentication là cấu hình production.

Kafka Consumer integration cung cấp `kafka.consumer_lag` theo group phù hợp; nó là lag tính bằng messages, không phải độ trễ giây. Tránh triển khai nhiều Agents chạy cùng một check offsets ngoài ý định. [Tài liệu Kafka Consumer](https://docs.datadoghq.com/integrations/kafka-consumer/).

Các kiểm tra:

- JMXFetch có check Kafka khởi tạo phù hợp.
- Broker metrics có điểm mới.
- Group lab thực sự tồn tại và commit offsets.
- Lag có dữ liệu cho group đúng.
- Topic và partitions được quan sát theo cấu hình.
- Kafka client trong API/worker có thể kết nối advertised listener.

Không dùng lag 0 làm bằng chứng mọi order đã xử lý đúng. Consumer có thể commit mà logic nghiệp vụ sai; cần đối chiếu trạng thái order và logs worker.

## 12. Chứng minh luồng bất đồng bộ bằng order ID và context

Sau baseline, thực hiện một order lab:

```text
POST /orders
  -> PostgreSQL ghi trạng thái
  -> producer phát orders-created
  -> worker nhận event
  -> PostgreSQL cập nhật PROCESSED
```

Java tracer hỗ trợ Kafka clients và context propagation qua message headers trong các phiên bản phù hợp. Cần đối chiếu compatibility và đường client đang dùng; một wrapper hoặc cơ chế truyền khác cần được kiểm chứng riêng. [Tài liệu Java Compatibility Requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/java/).

Phiếu bằng chứng theo một order:

| Bước | Bằng chứng |
|---|---|
| HTTP nhận | Status cùng thời điểm request |
| Database ghi | Trạng thái đã định nghĩa trong ứng dụng |
| Publish | Kết quả broker acknowledgment theo cách triển khai |
| Consumer nhận | Log worker có order ID |
| Consumer hoàn tất | Log hoặc trạng thái PROCESSED |
| APM | Spans producer/consumer và quan hệ context được xác minh |
| Lag | Hành vi group trong cùng cửa sổ |

Không ép mọi phiên bản hiển thị một trace theo đúng một bố cục giống nhau. Hãy kiểm tra quan hệ context cùng thời gian, service và order ID. Liên kết nghiệp vụ qua logs vẫn có giá trị khi một phần traces không được giữ.

Một trace không thay phép kiểm chứng xử lý nghiệp vụ. Worker có span thành công nhưng trạng thái order không cập nhật là tình huống cần điều tra riêng.

Với retry, sử dụng order ID hoặc event ID theo thiết kế idempotency. Ghi các lần thử vào logs có cấu trúc, nhưng không đưa từng lần thử thành một metric name mới.

Điểm hoàn thành bước này là người học giải thích được một order đã đi qua đâu và bằng chứng nào xác nhận từng chặng.

## 13. Chạy workload nhỏ và ghi baseline trước lỗi

Chỉ bắt đầu workload sau khi ứng dụng cùng các check sẵn sàng. Không dùng trạng thái container running thay mọi kiểm tra readiness.

Ví dụ yêu cầu HTTP theo hợp đồng ứng dụng của lab:

```http
GET /products/LAB-P001 HTTP/1.1
Host: 127.0.0.1:8080
```

```http
POST /orders HTTP/1.1
Host: 127.0.0.1:8080
Content-Type: application/json

{"product_id":"LAB-P001","quantity":1}
```

API cần được triển khai để nhận đúng payload này hoặc người học phải ghi schema thay thế tương ứng. Đọc order ID trong phản hồi rồi dùng `GET /orders/{id}` theo hợp đồng đã định.

Kế hoạch tải giả định:

| Giai đoạn | Hoạt động |
|---|---|
| Kiểm tra đơn | Một product lookup và một order |
| Baseline đọc | Một lượng nhỏ requests lặp trên ba products |
| Baseline ghi | Một lượng nhỏ orders, đủ để consumer có công việc |
| Nghỉ | Cho worker xử lý hết và kiểm tra dữ liệu đã đến |
| Đối chiếu | Lưu mốc thời gian, tải và các kết quả |

Không cần đạt requests/second lớn. Mục tiêu là tạo đủ dữ liệu để phân biệt cache hit/miss cùng luồng bất đồng bộ.

Ghi baseline bằng đơn vị:

```text
Khoảng UTC:
Requests và loại endpoint:
HTTP errors:
Latency API:
Số orders được chấp nhận:
Số orders PROCESSED theo thiết kế:
Cache hit/miss/error:
PostgreSQL và Redis metrics:
Kafka lag:
Agent/integration status:
Độ mới dữ liệu:
```

Một tỷ lệ từ tập rất nhỏ cần được diễn giải đúng giới hạn. Một lỗi trong mười requests cho tỷ lệ 10%, nhưng không đại diện cho độ tin cậy dài hạn của một hệ thống thật.

Giữ cùng kiểu tải khi thử lỗi nếu muốn so trước/sau. Nếu vừa tăng tải vừa thay dependency, cần ghi rõ để không quy mọi thay đổi cho một yếu tố.

## 14. Tạo dashboard theo câu hỏi điều tra

Đặt một dashboard lab có biến env và service phù hợp, nhưng cần kiểm tra giá trị query sau khi áp biến.

Bố cục gợi ý:

| Hàng | Nội dung | Câu hỏi |
|---|---|---|
| API | Lưu lượng, lỗi và latency theo endpoint | Triệu chứng ảnh hưởng người gọi là gì? |
| Traces | Các resource và dependency chậm | Thời gian nằm ở bước nào? |
| PostgreSQL | Kết nối, service check và tín hiệu được thu | Có bằng chứng trạng thái database liên quan không? |
| Redis | Bộ nhớ cùng cache outcome ở ứng dụng | Cache đang giúp giảm đọc database không? |
| Kafka | Broker hoạt động và lag theo group/topic/partition | Dữ liệu có tới và worker theo kịp không? |
| Telemetry | Agent/check errors và độ mới | Có thể tin các số đang nhìn không? |

Không đặt một nhãn “orders latency” cho cả latency HTTP và thời gian từ nhận order tới PROCESSED. Hai chỉ tiêu có mốc kết thúc khác nhau.

Một custom metric nghiệp vụ tùy chọn có thể mô tả:

```text
Tên do ứng dụng thiết kế:
  orders.lab.processed

Loại:
  count của lần xử lý nghiệp vụ được định nghĩa rõ

Chiều:
  env, service, outcome

Không dùng làm tags:
  order_id, payload, exception message nguyên văn
```

Đây không phải metric Datadog tự có. Chỉ dùng sau khi người học đã phát metric qua một đường được cấu hình và xác nhận được count cùng đơn vị.

Khi số liệu lệch, tách tử số/mẫu số, cửa sổ thời gian và nguồn dữ liệu trước. Một dashboard từ logs indexed không tự đại diện toàn bộ requests nếu chính sách chọn dữ liệu đã khác.

Bổ sung liên kết tới một truy vấn logs và vùng APM cùng khoảng thời gian. Mục tiêu là chuyển nhanh từ triệu chứng sang bằng chứng, không nhồi toàn bộ mọi metric của bốn thành phần lên một trang.

Nghiệm thu dashboard bằng một order đã biết và một lần product lookup. Người đọc phải chỉ ra được nơi xem API, phụ thuộc và worker.

## 15. Đặt monitor và một SLI có ý nghĩa

Chọn một tập nhỏ monitor có runbook:

| Monitor đề xuất | Điều kiện cần định nghĩa | Hướng xử lý |
|---|---|---|
| API error/latency | Nguồn, window, endpoint và ngưỡng lab | Mở trace mẫu và logs tương ứng |
| PostgreSQL connectivity | Instance cùng no-data behavior | Kiểm tra user, quyền, mạng và server |
| Redis connectivity hoặc lỗi cache | Phân biệt cache error với miss | Kiểm tra fallback và tải database |
| Consumer lag | Group, topic, partition và độ kéo dài | Xem worker, commits và tốc độ xử lý |
| Telemetry thiếu | Nguồn kỳ vọng cùng thời gian chờ | Xác minh Agent và đường dữ liệu |

Ngưỡng cần được chọn từ baseline và mục tiêu bài lab; không dùng một con số chung như khuyến nghị production.

Một alert message hữu ích gồm env, service, thời gian, phạm vi, query điều tra và hành động đầu tiên. Nếu chỉ có “Kafka lag cao”, người trực chưa biết group nào và việc xử lý nghiệp vụ có đang bị ảnh hưởng không.

Có thể đề xuất hai SLI khác nhau:

```text
SLI API:
  phần requests đủ điều kiện đáp ứng tiêu chí HTTP đã định

SLI xử lý đơn:
  phần orders đủ điều kiện hoàn tất trong hạn nghiệp vụ đã định
```

SLI thứ hai cần dữ liệu thực sự đo từ lúc nhận tới lúc hoàn tất. Không dùng HTTP 202 làm bằng chứng order đã được xử lý đúng hạn.

Nếu triển khai Metric-based SLO, cần counts good/bad cùng tập sự kiện đủ điều kiện, không lấy trung bình các tỷ lệ theo bucket để thay mọi trường hợp. Định nghĩa phải phù hợp nguồn metric đã chuẩn bị. [Tài liệu Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/).

Khi mới có workload nhỏ, có thể nộp định nghĩa và phép tính kiểm chứng thay vì tạo một SLO dài hạn không đủ dữ liệu. Nếu môi trường cho phép tạo, xác nhận query có dữ liệu thật và thời gian đang chọn có ý nghĩa.

Không tạo monitor hoặc SLO chỉ để hoàn thành số lượng tài sản. Mỗi tài sản cần một câu hỏi và người biết phản ứng.

## 16. Thử ba tình huống lỗi có phạm vi

Mỗi lần chỉ thay một yếu tố trong lab, ghi mốc UTC, giữ tải đã định rồi khôi phục trước khi chuyển tình huống tiếp theo.

### PostgreSQL chậm trên luồng đọc

Một phương án lab là thêm một bước query trì hoãn có kiểm soát qua JDBC trong một endpoint thử riêng. Nếu dùng SQL như `SELECT pg_sleep(...)`, phải giới hạn số request và giá trị trong lab được phép, rồi gỡ hoặc tắt sau thử.

Cần phân biệt:

- Sleep trong Java trước query là thời gian ứng dụng.
- Một query trì hoãn thực sự qua JDBC là một lời gọi database của luồng thử.
- Hai cách tạo độ trễ không phải cùng bằng chứng về PostgreSQL.

Kỳ vọng điều tra:

| Bằng chứng | Điều cần xem |
|---|---|
| API latency | Tăng ở đúng endpoint thử |
| Trace | Bước JDBC hoặc vùng thời gian ứng dụng theo cách gây chậm |
| Logs | Request/order cùng duration và outcome |
| PostgreSQL integration | Tình trạng kết nối cùng các metrics có liên quan |

Một query chờ có chủ đích không tự chứng minh CPU hoặc connections phải tăng mạnh. Người học cần mô tả điều quan sát được, không vẽ trước một nguyên nhân ngoài bằng chứng.

Sau tắt lỗi, dùng request mới để xác nhận latency cùng trace trở lại baseline trong phạm vi đã đo.

### Redis cache lạnh hoặc cache lỗi

Bắt đầu bằng cache lạnh: đợi TTL hoặc xóa đúng key lab đã biết, sau đó gọi lại product.

Kỳ vọng lần đầu miss có đường đọc PostgreSQL; lần sau hit phù hợp triển khai. Đối chiếu logs cache outcome và trace, không suy luận chỉ từ latency ngắn/dài.

Tiếp theo, nếu được phép, mô phỏng lỗi truy cập Redis trong phạm vi lab. Cần ghi chính sách ứng dụng: fail request hay fallback database?

Ứng dụng fallback có thể vẫn trả 2xx. Dấu hiệu có thể là cache error tăng, đường JDBC xuất hiện nhiều hơn và latency đổi. Không cần HTTP lỗi để kết luận cache gặp vấn đề.

Khôi phục Redis và kiểm tra cả kết nối, hit/miss cùng tải database. Không dùng `FLUSHALL` trên Redis dùng chung.

### Kafka worker xử lý chậm

Giữ broker và producer hoạt động, tăng thời gian xử lý worker bằng cơ chế lab có giới hạn. Theo dõi để consumer vẫn vận hành phù hợp cấu hình poll, commit và retry; một worker rời group là tình huống khác với worker còn chạy nhưng chậm.

Kỳ vọng:

- API có thể vẫn chấp nhận orders nếu publish thành công.
- Trạng thái hoàn tất nghiệp vụ đến muộn.
- Lag có thể tăng khi tốc độ vào lớn hơn tốc độ xử lý.
- Broker metrics không nhất thiết cho thấy lỗi broker.
- Logs worker và traces giúp xác định phần xử lý bị chậm.

Lag tính bằng messages không trực tiếp là số giây phải chờ. Không chuyển 100 messages thành 100 giây nếu chưa có dữ liệu tốc độ và phân phối xử lý.

Khôi phục tốc độ worker, quan sát lag cùng số orders PROCESSED. Lag giảm không đủ chứng minh mọi order đúng; cần kiểm tra kết quả nghiệp vụ và xử lý retry.

## 17. Viết báo cáo điều tra từ bằng chứng

Với mỗi tình huống, dùng một cấu trúc:

```text
Mục tiêu:
Biện pháp gây lỗi lab:
Phạm vi và thời gian:
Triệu chứng API hoặc nghiệp vụ:
Bằng chứng metrics:
Bằng chứng logs:
Bằng chứng APM:
Giả thuyết đã xác nhận hoặc loại trừ:
Biện pháp khôi phục:
Bằng chứng luồng mới sau khôi phục:
Giới hạn và phần chưa xác minh:
```

Ví dụ kết luận có căn cứ:

> Trong cửa sổ thử, worker bị làm chậm ở bước xử lý lab trong khi broker vẫn nhận dữ liệu. API publish thành công nhưng đơn hàng hoàn tất muộn; lag của group tăng. Sau khi tắt độ trễ, worker tiếp tục xử lý và trạng thái các order mẫu được xác minh. Chưa đánh giá tải lớn hoặc độ bền của hệ thống production.

Không viết “Kafka chậm” chỉ vì có lag. Kafka broker, network, producer và consumer có các vai trò khác nhau; cần nêu bước nào được làm chậm và bằng chứng nào xác nhận.

Một bảng đối chiếu cuối:

| Câu hỏi | Nơi lấy bằng chứng |
|---|---|
| Người dùng thấy gì? | HTTP cùng trạng thái order |
| Thời gian ở đâu? | Trace và các mốc logs |
| Dependency có trạng thái gì? | Integration metrics/service checks |
| Dữ liệu có đầy đủ để kết luận không? | Agent/check status cùng retention/phạm vi query |
| Khôi phục đã thành công chưa? | Mẫu mới và kết quả nghiệp vụ |
| Có thể so trước/sau không? | Tải, window, version và cấu hình |

Nếu một tín hiệu không có, ghi “chưa thu” hoặc “chưa xác minh” thay vì số 0. Một dashboard trống không chứng minh dependency không có lỗi.

Giữ order ID trong báo cáo lab đủ để người khác lần lại, nhưng không đưa các định danh đó thành chiều metric dài hạn.

Sản phẩm nộp nên thể hiện cả một luồng khỏe và các luồng lỗi. Chỉ chụp màn hình khi lỗi mà không có baseline sẽ khó chứng minh mức thay đổi.

## 18. Tiêu chí hoàn thành và kết thúc lab

Hoàn thành khi các hạng mục sau có bằng chứng trong phạm vi được giao:

| Hạng mục | Kết quả yêu cầu |
|---|---|
| Inventory | Các phiên bản, topology và địa chỉ rõ ràng |
| Agent | Đúng site, nhận APM và thu đúng nguồn logs |
| PostgreSQL | Standard check cùng dữ liệu mới được xác nhận |
| Redis | Check hoạt động và cache outcome được giải thích |
| Kafka | Có phân biệt broker JMX với consumer lag |
| Ứng dụng | API và worker có service/env/version phù hợp |
| Correlation | Một order được lần qua logs và APM theo bằng chứng thực |
| Dashboard | Trả lời được các câu hỏi API/phụ thuộc/worker |
| Monitor/SLI | Có định nghĩa, nguồn và runbook phù hợp |
| Tình huống lỗi | Có nguyên nhân, bằng chứng và xác nhận khôi phục |
| Usage | Tải cùng phạm vi thu thập được ghi nhận |
| Dọn lab | Các thay đổi tạm đã được kết thúc đúng phạm vi |

Khi kết thúc:

- Tắt các cơ chế gây chậm hoặc lỗi của lab.
- Trả worker và ứng dụng về cấu hình bình thường đã xác minh.
- Kết thúc workload, debug hoặc sampling tạm theo kế hoạch.
- Giữ lại bằng chứng cần nộp trong nơi được phép.
- Dừng tài nguyên và tài sản lab không còn dùng theo đúng danh sách của bài.
- Xác nhận không vô tình xóa dữ liệu hoặc monitor ngoài phạm vi.

Không cần giữ một ứng dụng chạy liên tục chỉ để bảo toàn ảnh chụp. Báo cáo cần ghi kết quả đã quan sát và giới hạn của chúng.

Bài thực hành đạt mục tiêu khi người học giải thích được một request và một order đi qua Spring Boot, PostgreSQL, Redis và Kafka như thế nào; biết dùng metrics để phát hiện, traces để khoanh vùng, logs để bổ sung ngữ cảnh và kiểm chứng kết quả nghiệp vụ sau khôi phục.
