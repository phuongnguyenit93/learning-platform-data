# Cấu hình spring.rabbitmq theo môi trường chạy

Một ứng dụng Spring Boot gửi đơn hàng qua RabbitMQ có thể chạy trên máy lập trình viên, trong bài kiểm thử CI, tại staging và trên production Kubernetes. **Code Java nghiệp vụ nên giống nhau**, nhưng địa chỉ broker, virtual host, quyền truy cập, TLS, số consumer, publisher confirms, retry và health checks phải thay đổi phù hợp với từng nơi.

Nếu chỉ viết `spring.rabbitmq.host: localhost` rồi deploy container lên Kubernetes, `localhost` sẽ trỏ vào **chính container ứng dụng**, không phải RabbitMQ Service. Ngược lại, nếu sao chép nguyên `application-prod.yml` về máy cá nhân, ứng dụng có thể vô tình kết nối đến broker thật, tự khai báo queues hoặc tiêu thụ thông điệp production. Đây là lỗi **cấu hình môi trường** gây tác động nghiệp vụ, không phải lỗi của `RabbitTemplate`.

Bài thuộc chương **Spring Boot và topology** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Toàn module hướng tới xây dựng hệ thống nhắn tin bất đồng bộ, hiểu exchange, queue, binding, routing, gửi/nhận bằng Java hoặc Spring AMQP, publisher confirms, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm. Nội dung lần này tập trung vào **Spring Boot externalized configuration cho RabbitMQ AMQP 0-9.1**, cách tách cấu hình môi trường và xác minh những bất biến cần thiết trước khi phát thông điệp thật.

> **Phạm vi phiên bản:** các tên thuộc tính cốt lõi được đối chiếu với tài liệu Spring Boot 4.2 và Spring AMQP hiện hành tại thời điểm biên soạn (28/11/2026). Spring Boot 3.x có khác biệt dependency/starter và một số thuộc tính; luôn đối chiếu đúng version của dự án. Các hostname, tài khoản, giá trị timeout và thông số tải trong bài là **ví dụ môi trường giả định**, không phải giá trị mặc định bắt buộc hoặc kết quả benchmark.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **đúng namespace và dependency** cho RabbitMQ AMQP 0-9.1, phân biệt với `spring.amqp.rabbitmq.*` của AMQP 1.0 và `spring.rabbitmq.stream.*`.
2. Cấu hình `host`/`port` hoặc `addresses`, `username`, `password`, `virtual-host` và hiểu chính xác trường nào bị bỏ qua khi dùng `addresses`.
3. Thiết kế `application.yml`, `application-local.yml`, `application-test.yml`, `application-staging.yml`, `application-prod.yml` bằng Spring profiles và externalized configuration.
4. Dùng biến môi trường, command-line options, config tree, Kubernetes Secrets/ConfigMaps và credential rotation mà không commit password/certificate vào Git.
5. Cấu hình TLS đúng cách qua `spring.rabbitmq.ssl.*` và Spring Boot SSL bundles; tránh bỏ qua hostname/certificate validation.
6. Phân biệt connection timeout, heartbeat, channel caching và concurrency/prefetch; thiết kế backpressure không làm broker quá tải.
7. Bật **publisher confirms + publisher returns + mandatory publishing**, không nhầm xác nhận broker với consumer đã commit.
8. Cấu hình listener ACK mode, retry, DLX và lỗi transient/permanent; không tạo vòng lặp requeue nóng hoặc làm mất message.
9. Provision/kiểm tra topology có kiểm soát, tách việc tự động khai báo queue ở local/test khỏi triển khai production.
10. Viết integration test với broker cô lập, kiểm tra effective configuration, readiness và quy trình rollout/rollback.

## 2. Nhận diện giao thức trước khi điền thuộc tính

Spring Boot hiện hỗ trợ nhiều đường tích hợp AMQP. Các tên giống nhau nhưng **không thể thay thế**.

| Giao thức/client | Namespace cấu hình | API tiêu biểu | Công dụng |
| --- | --- | --- | --- |
| **RabbitMQ AMQP 0-9.1** | `spring.rabbitmq.*` | `RabbitTemplate`, `@RabbitListener`, `CachingConnectionFactory` | Phạm vi chính của bài: exchange/queue, ACK/NACK, confirms, DLX |
| **RabbitMQ AMQP 1.0** | `spring.amqp.rabbitmq.*` trong Spring Boot 4.x | `RabbitAmqpTemplate` và client AMQP 1.0 tương ứng | Giao thức khác, không dùng cấu hình 0-9.1 y nguyên |
| **AMQP 1.0 broker-agnostic** | `spring.amqp.*` | `AmqpClient` | Hướng đa broker AMQP 1.0 |
| **RabbitMQ Stream Protocol native** | `spring.rabbitmq.stream.*` cùng các bean Stream | `RabbitStreamTemplate`, `StreamListenerContainer` | Stream protocol/offset, không phải ACK/prefetch 0-9.1 |

**Spring Boot 4.x:** starter cho AMQP 0-9.1 có tên `spring-boot-starter-rabbitmq`. **Spring Boot 3.x:** starter quen thuộc là `spring-boot-starter-amqp`. Hai cách đặt tên theo major version không được coi là interchangeable trong mọi build. Trong bài, ví dụ Java dùng Spring AMQP `RabbitTemplate`/`@RabbitListener`, không dùng `RabbitAmqpTemplate` mới của AMQP 1.0.

Ví dụ Maven theo Spring Boot **4.x**, khi đã có parent/BOM phù hợp:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Với dự án Boot 3.x, thay dependency RabbitMQ theo starter của chính release đó. Không tự cố định version Spring AMQP khác BOM khiến `RabbitProperties`/auto-configuration không tương thích.

## 3. Bản đồ cấu hình `spring.rabbitmq`

Các nhóm quan trọng cho một service gửi/nhận sự kiện:

| Thuộc tính | Mục đích | Cạm bẫy |
| --- | --- | --- |
| `spring.rabbitmq.host` / `port` | Một endpoint đơn | Bị **bỏ qua** khi có `addresses` |
| `spring.rabbitmq.addresses` | Danh sách broker endpoints hoặc URI | Cần hiểu TLS, quyền/vhost, cách client chọn địa chỉ và LB |
| `spring.rabbitmq.username` / `password` | Định danh AMQP | Không lưu plaintext secret trong source-control |
| `spring.rabbitmq.virtual-host` | Vhost logic chứa exchange/queue/bindings | Vhost sai trông như “queue không tồn tại” |
| `spring.rabbitmq.connection-timeout` | Giới hạn thời gian mở TCP connection | Không phải publisher confirm timeout |
| `spring.rabbitmq.requested-heartbeat` | AMQP heartbeat interval/timeout đề nghị | Không phải retry interval hay socket reconnect |
| `spring.rabbitmq.ssl.enabled` | Bật TLS | `amqps://` có thể tự bật; vẫn cần trust/hostname validation |
| `spring.rabbitmq.ssl.bundle` | Tên Spring Boot SSL bundle cho RabbitMQ | Bundle phải tồn tại, certs còn hiệu lực |
| `spring.rabbitmq.publisher-confirm-type` | Publisher confirms | Dùng `correlated` khi cần map confirm về event ID |
| `spring.rabbitmq.publisher-returns` | Bật returned messages | Cần `template.mandatory=true` để phát hiện unroutable |
| `spring.rabbitmq.template.mandatory` | Gửi mandatory flag | Không phải business delivery guarantee |
| `spring.rabbitmq.template.retry.*` | Retry ở tầng send/template | Kết quả gửi có thể UNKNOWN; duplicate nếu retry mù |
| `spring.rabbitmq.listener.simple.acknowledge-mode` | `auto`/`manual`/`none` của listener container | `auto` KHÔNG phải AMQP `autoAck=true` |
| `spring.rabbitmq.listener.simple.prefetch` | Số delivery chưa ACK mỗi consumer | Nhiều instances × concurrency × prefetch có thể làm quá tải |
| `spring.rabbitmq.listener.simple.concurrency` | Số consumer threads tối thiểu | Tăng concurrency có thể làm business commit đảo thứ tự |
| `spring.rabbitmq.listener.simple.max-concurrency` | Giới hạn scale trên một instance | Không bao gồm tổng pods |
| `spring.rabbitmq.listener.simple.default-requeue-rejected` | Requeue mặc định khi listener thất bại | `true` và poison message có thể tạo vòng lặp |
| `spring.rabbitmq.listener.simple.retry.*` | Retry listener theo policies | **Không phải** durable delay retry trên broker |
| `spring.rabbitmq.cache.channel.size` | Số channels giữ trong cache | Không mặc nhiên là hard max channels |
| `spring.rabbitmq.cache.channel.checkout-timeout` | Chờ lấy channel khi cache giới hạn | Với `0`, có thể tạo channel mới thay vì block |
| `spring.rabbitmq.dynamic` | Boot có tạo `AmqpAdmin` không | Không đồng nghĩa mọi bean topology chắc chắn được khai báo ở startup |

Để biết **default thật**, xem [Spring Boot Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/) của phiên bản đang dùng. Nhiều mặc định là quyết định của Spring AMQP/client, không nên suy từ ví dụ ở bài học.

## 4. Kiến trúc cấu hình theo môi trường

```mermaid
flowchart LR
    SRC["Cùng một artifact/JAR + code Java"] --> BOOT["Spring Boot config resolution"]
    BASE["application.yml / common defaults"] --> BOOT
    PROFILES["local | test | staging | prod profile"] --> BOOT
    SECRETS["Environment / K8s Secret / configtree"] --> BOOT
    BOOT --> CFG["RabbitProperties + CachingConnectionFactory"]
    CFG --> LOCAL[("Local RabbitMQ (dev)")]
    CFG --> TEST[("Isolated broker (CI test)")]
    CFG --> STAGE[("Staging vhost/cluster")]
    CFG --> PROD[("Production HA cluster + TLS")]
```

Một cách tổ chức nên dùng:

```text
src/main/resources/
  application.yml
  application-local.yml
  application-staging.yml
  application-prod.yml

src/test/resources/
  application-test.yml

Runtime:
  SPRING_PROFILES_ACTIVE=prod
  SPRING_RABBITMQ_ADDRESSES=amqps://...
  SPRING_RABBITMQ_USERNAME=orders_app
  SPRING_RABBITMQ_PASSWORD=<secret-value-from-secret-manager>
  SPRING_RABBITMQ_VIRTUALHOST=/orders-prod
```

**Không đặt secret thật trong `application-prod.yml`.** File profile chỉ mô tả cấu trúc và chính sách (TLS, concurrency, heartbeat, topology), còn endpoint và credentials nhạy cảm/biến thiên phải đi qua **trusted runtime configuration**.

## 5. Spring Profiles và precedence: giá trị nào thắng?

Spring Boot hỗ trợ `application.yml`, `application-{profile}.yml`, biến môi trường, command-line arguments, `@ConfigurationProperties`, `spring.config.import` và nhiều property sources khác. Khi cùng một key xuất hiện ở nhiều nguồn, **nguồn có mức ưu tiên cao hơn** thắng. Trong trường hợp điển hình:

```text
application.yml trong JAR
    <
application-prod.yml trong JAR
    <
application.yml / application-prod.yml ở external location
    <
OS environment variable
    <
command-line --spring.rabbitmq.* (trong cấu hình thông dụng)
```

Sơ đồ là **một lát cắt của thứ tự ưu tiên**, không phải danh sách đầy đủ mọi nguồn như `SPRING_APPLICATION_JSON`, system properties, test properties và DevTools. Khi nghi ngờ, đối chiếu [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) và kiểm tra effective property **đã được mask secrets**.

### Kích hoạt profile

```bash
# Linux/macOS: chỉ định profile local khi chạy trên máy lập trình viên
export SPRING_PROFILES_ACTIVE=local

# Một process invocation riêng (ví dụ):
java -jar orders-service.jar --spring.profiles.active=staging
```

Không commit `spring.profiles.active: prod` cố định trong một artifact dùng nhiều môi trường. **Profile được chọn từ deployment boundary**. Nếu nhiều profiles được kích hoạt, thứ tự và quy tắc merge có thể ảnh hưởng kết quả; tốt nhất chỉ dùng một profile môi trường chính (local/test/staging/prod), các profile capability bổ sung phải có hợp đồng rõ.

### Relaxed binding của biến môi trường

| YAML property | Biến môi trường thường dùng |
| --- | --- |
| `spring.rabbitmq.host` | `SPRING_RABBITMQ_HOST` |
| `spring.rabbitmq.port` | `SPRING_RABBITMQ_PORT` |
| `spring.rabbitmq.addresses` | `SPRING_RABBITMQ_ADDRESSES` |
| `spring.rabbitmq.username` | `SPRING_RABBITMQ_USERNAME` |
| `spring.rabbitmq.password` | `SPRING_RABBITMQ_PASSWORD` |
| `spring.rabbitmq.virtual-host` | `SPRING_RABBITMQ_VIRTUALHOST` |
| `spring.rabbitmq.publisher-confirm-type` | `SPRING_RABBITMQ_PUBLISHERCONFIRMTYPE` |
| `spring.rabbitmq.listener.simple.acknowledge-mode` | `SPRING_RABBITMQ_LISTENER_SIMPLE_ACKNOWLEDGEMODE` |

Quy tắc canonical Spring Boot cho environment variables là: **thay dấu chấm bằng gạch dưới, bỏ dấu gạch ngang, viết hoa**. Ví dụ `virtual-host` → `VIRTUALHOST`, không bắt buộc `VIRTUAL_HOST`. Đừng dựa vào một biến viết sai rồi suy rằng Boot “bỏ qua config” do lỗi framework.

### Profiles không phải cơ chế phân quyền

Đặt `SPRING_PROFILES_ACTIVE=prod` không tự bảo vệ production. **Vhost, broker network ACL, credentials, RBAC và server-side permissions** phải chặn môi trường local/test kết nối vào production ngay cả khi developer cấu hình sai.

## 6. `application.yml`: chính sách chung không nhúng endpoint production

Tệp chung nên chứa reliability/timeout defaults dùng được trong nhiều môi trường. Địa chỉ, TLS, credentials và topology naming được cung cấp theo profile/runtime. Một chính sách ví dụ:

```yaml
# application.yml — shared RabbitMQ AMQP 0-9.1 policy
spring:
  application:
    name: orders-service
  rabbitmq:
    connection-timeout: 5s
    requested-heartbeat: 30s
    publisher-confirm-type: correlated
    publisher-returns: true
    cache:
      channel:
        size: 25
        checkout-timeout: 5s
    template:
      mandatory: true
      retry:
        enabled: false
    listener:
      type: simple
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
        default-requeue-rejected: false
        retry:
          enabled: false

management:
  endpoint:
    health:
      probes:
        enabled: true

app:
  messaging:
    topology:
      auto-declare: false
    exchange: orders.events
    queue: orders.events.main
    routing-key: orders.created
```

`app.messaging.*` là **namespace riêng của ứng dụng**, Spring Boot không tự coi nó là RabbitMQ properties. Muốn dùng phải có `@ConfigurationProperties(prefix="app.messaging")`, `@Value` hoặc bean ứng dụng. Ngược lại `spring.rabbitmq.*` được auto-config bind thành `RabbitProperties`.

**Manual ACK có điều kiện:** `acknowledge-mode: manual` chỉ phù hợp nếu **tất cả listener dùng factory đó tự ACK/NACK đúng cách**. Nếu các `@RabbitListener` hiện có chỉ return mà không gọi `basicAck`, hãy chọn `auto` ở mức chung hoặc chỉ override manual cho listener cần transaction/idempotency. Global manual mode không tự giúp reliability nếu code không được sửa.

**Channel cache:** khi `spring.rabbitmq.cache.channel.checkout-timeout` dương, kích thước channel cache có thể giới hạn số channels đang mượn trên mỗi connection và tạo hành vi chờ khi hết. Khi timeout bằng `0`, Spring thường tạo channel mới thay vì chờ. Đây **không phải** publisher-confirm timeout; phải đo channel usage trước khi thay.

## 7. Profile `local`: RabbitMQ trong Docker, Spring Boot trên máy

```yaml
# application-local.yml — chỉ lab trên máy phát triển
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: orders_local
    password: local-only-not-production
    virtual-host: /orders-local
    ssl:
      enabled: false
    listener:
      simple:
        prefetch: 5
        concurrency: 1
        max-concurrency: 2

app:
  messaging:
    topology:
      auto-declare: true
    exchange: orders.events.local
    queue: orders.events.local.main
    routing-key: orders.created
```

Mật khẩu trên là **giá trị giả lập cho broker local không chứa dữ liệu thật**; môi trường dự án nghiêm túc vẫn nên inject secret thay vì commit password. Không tái sử dụng credentials local ở staging/prod.

### Docker Compose minh họa

```yaml
# compose.yaml — local only
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq-local
    environment:
      RABBITMQ_DEFAULT_USER: orders_local
      RABBITMQ_DEFAULT_PASS: local-only-not-production
      RABBITMQ_DEFAULT_VHOST: /orders-local
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbitmq_local_data:/var/lib/rabbitmq

volumes:
  rabbitmq_local_data:
```

Khi Spring chạy **trên host**, `localhost:5672` đi tới broker qua published port, phù hợp. Nếu Spring **cũng ở trong Compose**, `localhost` lại chỉ container Spring; phải override `SPRING_RABBITMQ_HOST=rabbitmq` để dùng Docker service DNS. `rabbitmq` là tên service trong Compose, không phải tên mặc định của RabbitMQ node trong cluster.

```bash
# Linux/macOS host: khởi động local broker và chạy app
docker compose up -d rabbitmq
SPRING_PROFILES_ACTIVE=local java -jar orders-service.jar
```

Trên PowerShell có thể dùng `$env:SPRING_PROFILES_ACTIVE='local'` rồi gọi Java; cú pháp gán biến ở shell không phải thuộc tính Spring.

## 8. Profile `test`: integration test với Testcontainers cô lập

Unit test converter/router có thể mock `RabbitTemplate`. Nhưng kiểm thử routing, publisher confirms, returns, DLX hoặc listener ACK cần **broker thật trong test environment**.

```yaml
# src/test/resources/application-test.yml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
        auto-startup: true

app:
  messaging:
    topology:
      auto-declare: true
    exchange: test.orders.events
    queue: test.orders.events.main
    routing-key: orders.created
```

Không hardcode `localhost:5672` hoặc staging hostname vào test. Testcontainers tự ánh xạ dynamic port:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@ActiveProfiles("test")
class RabbitMqIntegrationTest {
    @Container
    static RabbitMQContainer broker =
            new RabbitMQContainer("rabbitmq:4-management");

    @DynamicPropertySource
    static void rabbitProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", broker::getHost);
        registry.add("spring.rabbitmq.port", broker::getAmqpPort);
        registry.add("spring.rabbitmq.username",
                broker::getAdminUsername);
        registry.add("spring.rabbitmq.password",
                broker::getAdminPassword);
    }

    @Test
    void topologyCanBeDeclared() {
        // Bổ sung assertions và publish/consume thực ở mục lab.
    }
}
```

Cần Testcontainers RabbitMQ/JUnit Jupiter, Spring Boot Starter Test và BOM tương thích; `getAdminUsername()`/`getAdminPassword()` ở đây thuộc **container test**. Trên phiên bản Boot hỗ trợ `@ServiceConnection`, có thể dùng thay `@DynamicPropertySource` nhưng **không trộn hai cơ chế khi chưa hiểu precedence**. Nếu container không khởi động, test phải **fail**, không fallback sang broker staging.

### Chặn test chạy nhầm dữ liệu thật

- CI test identity không có credential/ACL tới production.
- Dùng queue/exchange prefix `test.` hoặc unique `runId`.
- Assert endpoint thực tế đến từ Testcontainers, không lấy `RABBITMQ_ADDRESSES` còn sót trong CI worker.
- Không thử DLQ bằng cách purge/delete shared vhost.
- Chia test integration và smoke test staging; không coi chúng là cùng mức độ an toàn.

## 9. Profile `staging`: giống đặc tính production, khác tài nguyên

```yaml
# application-staging.yml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST}
    ssl:
      enabled: true
      bundle: rabbitmq-client
    listener:
      simple:
        prefetch: 10
        concurrency: 2
        max-concurrency: 4

app:
  messaging:
    topology:
      auto-declare: false
    exchange: orders.events.staging
    queue: orders.events.staging.main
    routing-key: orders.created
```

Staging nên có **TLS, vhost/credentials riêng, topology và retry/DLX tương đương về logic**; không nhất thiết cùng số nodes/hardware. Nếu staging dùng một broker node để tiết kiệm, phải ghi rõ không thể dùng test đó để chứng minh quorum failover production. Các `${...}` là Spring property placeholders, bắt buộc được cung cấp từ runtime; không tự cấp secret.

## 10. Profile `prod`: fail closed khi thiếu endpoint/Secret/TLS

```yaml
# application-prod.yml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST}
    connection-timeout: 5s
    requested-heartbeat: 30s
    ssl:
      enabled: true
      bundle: rabbitmq-client
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
      retry:
        enabled: false
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 20
        concurrency: 4
        max-concurrency: 8
        default-requeue-rejected: false
        retry:
          enabled: false

app:
  messaging:
    topology:
      auto-declare: false
    exchange: orders.events
    queue: orders.events.main
    routing-key: orders.created
```

**20 prefetch, 4–8 consumers chỉ là ví dụ capacity**, không phải cấu hình tối ưu sẵn có. Cần benchmark thực tế theo payload, business DB latency, broker resources và tổng pods. Với strict ordering theo orderId, nhiều competing consumers có thể commit version sau trước version trước nếu không có partition key/sequence gate.

### Runtime variables minh họa

```text
SPRING_PROFILES_ACTIVE=prod
RABBITMQ_ADDRESSES=amqps://rmq-0.messaging.svc.cluster.local:5671,amqps://rmq-1.messaging.svc.cluster.local:5671,amqps://rmq-2.messaging.svc.cluster.local:5671
RABBITMQ_VHOST=/orders-prod
RABBITMQ_USERNAME=orders_service
RABBITMQ_PASSWORD=<injected-by-secret-manager>
```

Không gắn mật khẩu vào `amqps://user:password@host` trong manifests/logs; URI chứa secret dễ lộ qua process args, metrics, exceptions. `addresses` **ưu tiên hơn `host`/`port`**; hai trường sau bị bỏ qua khi `addresses` được cấu hình. Danh sách địa chỉ **không có nghĩa publish đồng thời tới cả ba brokers**: thường mỗi connection chỉ kết nối một node/endpoint, và RabbitMQ tự route tới queue leader.

Những placeholder bắt buộc không có default phải làm deployment **không sẵn sàng/không chạy hoàn chỉnh** khi thiếu credentials hoặc endpoint. Cần thêm startup config validation/health policy để không quay về mặc định `guest@localhost` khi profile bị chọn sai.

## 11. Ma trận khác biệt giữa môi trường

| Thành phần | Local | CI integration test | Staging | Production |
| --- | --- | --- | --- | --- |
| RabbitMQ | Docker một node | Testcontainers ephemeral | Cluster riêng | Cluster HA |
| Endpoint | `localhost` nếu app ở host | Dynamic mapped port | DNS/addresses riêng | DNS/LB hay danh sách nodes |
| Credentials | Chỉ local | Container scoped | Secret staging | Secret production, rotate |
| Vhost | `/orders-local` | Test-only vhost | `/orders-staging` | `/orders-prod` |
| TLS | Có thể tắt trên loopback lab | Theo test scenario | Bật | Bắt buộc |
| Topology | Có thể tự khai báo | Khai báo test | IaC/pre-provision | IaC/pre-provision |
| Prefetch/concurrency | Thấp | 1/1 để deterministic | Gần production | Theo benchmark/SLO |
| Confirms/returns | Bật để học lỗi | Test đầy đủ | Bật | Bật với critical events |
| DLX/retry | Synthetic | Test poison/recovery | Giống contract production | Có bounded retry/runbook |
| Data | Giả | Synthetic | Sanitized | Dữ liệu thật |

Mục tiêu là **giữ cùng business contract**, nhưng giới hạn và topology phù hợp failure budget của mỗi nơi. Staging không tự chứng minh production HA khi broker staging ít nodes hơn.

## 12. TLS: `amqp://`, `amqps://` và SSL bundles

AMQP 0-9.1 thường dùng TCP **5672** không mã hóa và TLS **5671** khi broker được cấu hình listener bảo mật. Spring Boot có thể tự nhận biết TLS khi `spring.rabbitmq.addresses` dùng scheme `amqps://`. Với production, đặt rõ:

```yaml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES}
    ssl:
      enabled: true
      bundle: rabbitmq-client
```

**TLS không tự sinh trust.** Cần thiết lập truststore/CA hợp lệ và để hostname trong broker certificate khớp hostname DNS client kết nối. Nếu node certificate chỉ chứa `rmq-0.example.internal` mà client đi qua `rabbitmq.example.internal` không có trong SAN, TLS hostname verification có thể thất bại dù CA được trust.

### Bundle PEM từ Secret-mounted CA

```yaml
# application-staging.yml hoặc application-prod.yml
spring:
  ssl:
    bundle:
      pem:
        rabbitmq-client:
          truststore:
            certificate: file:/etc/ssl/rabbitmq/ca.pem
  rabbitmq:
    ssl:
      enabled: true
      bundle: rabbitmq-client
```

`/etc/ssl/rabbitmq/ca.pem` phải được mount vào container với permissions phù hợp. File certificate CA **khác private key**: CA public certificate có thể đi qua ConfigMap hoặc Secret tùy policy, nhưng client private key phải qua Secret.

### Khi RabbitMQ yêu cầu mutual TLS (mTLS)

```yaml
spring:
  ssl:
    bundle:
      pem:
        rabbitmq-client:
          truststore:
            certificate: file:/etc/ssl/rabbitmq/ca.pem
          keystore:
            certificate: file:/etc/ssl/rabbitmq/client.crt
            private-key: file:/etc/ssl/rabbitmq/client.key
  rabbitmq:
    ssl:
      enabled: true
      bundle: rabbitmq-client
```

Client certificate được dùng khi server xác thực client qua mTLS; **không đồng nghĩa tự loại bỏ `username/password`**. RabbitMQ có thể dùng EXTERNAL auth mechanism/x509 mapping nếu broker được cấu hình phù hợp; đừng tự bỏ credentials mà không kiểm tra authentication mode và quyền vhost.

### Các tùy chọn cũ không nên trộn tùy tiện

Spring Boot cũng có `spring.rabbitmq.ssl.trust-store`, `key-store`, password/type và `validate-server-certificate`. Với release hỗ trợ SSL bundles, nên ưu tiên **một cơ chế nhất quán**, không vừa chỉ định `ssl.bundle` vừa khai các path/store cũ rồi trông đợi kết quả merge không được tài liệu chứng minh. **Không bật cấu hình bỏ qua server certificate hoặc hostname verification để làm production “kết nối được”.**

### Kiểm chứng TLS

1. Broker listener 5671 có thật và Service/Kubernetes NetworkPolicy cho phép traffic.
2. Trust CA đúng môi trường; certificate chưa hết hạn.
3. SAN khớp DNS endpoint thực tế, kể cả khi dùng LB/Service.
4. TLS protocol/cipher theo policy (có thể do bundle/client/server phối hợp).
5. Client private key nếu mTLS được mount với permissions tối thiểu.
6. Có test fail với CA sai, hostname sai và certificate hết hạn; **không coi “handshake thành công” khi tắt verify là đạt**.

## 13. Secret và ConfigMap: inject thế nào để không lộ password

Có hai cách thường dùng:

**Cách 1: Inject biến môi trường** từ Secret đã tồn tại (phù hợp cấu hình đơn giản):

```yaml
# Fragment trong Deployment của Kubernetes, chỉ ví dụ.
spec:
  template:
    spec:
      containers:
        - name: orders-service
          image: registry.example.invalid/orders-service:<pinned-version>
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
            - name: RABBITMQ_ADDRESSES
              valueFrom:
                configMapKeyRef:
                  name: orders-messaging-config
                  key: addresses
            - name: RABBITMQ_VHOST
              valueFrom:
                configMapKeyRef:
                  name: orders-messaging-config
                  key: vhost
            - name: RABBITMQ_USERNAME
              valueFrom:
                secretKeyRef:
                  name: orders-rabbitmq-credentials
                  key: username
            - name: RABBITMQ_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-rabbitmq-credentials
                  key: password
          volumeMounts:
            - name: rabbitmq-tls
              mountPath: /etc/ssl/rabbitmq
              readOnly: true
      volumes:
        - name: rabbitmq-tls
          secret:
            secretName: orders-rabbitmq-tls
```

Đây **không phải manifest Deployment hoàn chỉnh** (thiếu metadata/selectors/resources/probes...) và các Secret/ConfigMap phải được provision an toàn. Giá trị `image: registry.example.invalid` chỉ là placeholder. Trong Kubernetes, env vars lấy từ Secret thường **không tự thay đổi trong process đang chạy khi Secret được cập nhật**; cần rotation/rollout và kiểm tra connection mới.

**Cách 2: Mount config tree** để Spring Boot đọc secrets như properties. Ví dụ container có các file:

```text
/etc/app/rabbitmq/
  spring.rabbitmq.username
  spring.rabbitmq.password
  spring.rabbitmq.virtual-host
```

Các file tương ứng chứa **một giá trị** cho mỗi property. Trong cấu hình:

```yaml
spring:
  config:
    import: "configtree:/etc/app/rabbitmq/"
```

Không thêm `optional:` cho production nếu **thiếu secret phải làm startup thất bại**. Dấu `optional:` hữu ích trong local dev nhưng nguy hiểm khi che mất Secret required. Config tree filenames có thể chứa dấu chấm; Spring Boot bind được thành `spring.rabbitmq.username` v.v.

### Nguồn config nào thực sự thắng?

Nếu `application-prod.yml` có `spring.rabbitmq.username`, configtree cũng có username và OS env chứa `SPRING_RABBITMQ_USERNAME`, kết quả phụ thuộc **PropertySource order** của Spring Boot (thông thường env vượt các config data). Không giả định file Secret “tự thắng mọi nguồn”. Cần **quan sát effective configuration có che giá trị** và loại bỏ những overrides không chủ đích.

### Secrets có mặt trong memory/logs không?

Password vẫn tồn tại trong JVM process memory và có thể lộ qua heap dump, environment/debug/Actuator nếu phân quyền sai. Đừng xuất `Environment`/`RabbitProperties` toàn bộ vào log. Các endpoint `/actuator/env` hoặc `/actuator/configprops` phải bị giới hạn truy cập và mask secrets; không public endpoint chỉ để debug connection.

## 14. `addresses`, host/port và vhost: những quy tắc ưu tiên

### Một broker qua host/port

```yaml
spring:
  rabbitmq:
    host: rmq-local
    port: 5672
    username: app_local
    password: local-only
    virtual-host: /orders-local
```

### Cluster endpoints qua addresses

```yaml
spring:
  rabbitmq:
    addresses: "amqps://rmq-a.internal:5671,amqps://rmq-b.internal:5671"
    username: app_service
    password: ${RABBITMQ_PASSWORD}
    virtual-host: /orders-prod
    ssl:
      enabled: true
      bundle: rabbitmq-client
```

Nếu cùng lúc `host: localhost` và `addresses: amqps://rmq-a...`, theo [Spring Boot RabbitMQ application properties](https://docs.spring.io/spring-boot/appendix/application-properties/) thì **host/port bị bỏ qua**. Khi config runtime dường như “không chịu đổi HOST”, hãy kiểm tra xem `SPRING_RABBITMQ_ADDRESSES` có còn tồn tại ở môi trường không.

### URI có vhost hoặc credentials

RabbitMQ URI `amqp://user:pass@host:5672/%2Forders` có thể mang username/password/vhost trong URI theo cách client giải mã. Kết hợp URI **chứa authentication/vhost** với các properties riêng có thể gây ưu tiên khó nhận biết theo client/Boot version. Quy tắc ứng dụng:

- Dùng **addresses không nhúng credential/vhost** và định nghĩa `username`, `password`, `virtual-host` riêng; hoặc
- Nếu tổ chức dùng full URI do secret manager cấp, lấy **cả URI như một secret thống nhất**, không trộn quyền/vhost từ nguồn khác.

Không chuyển URI chứa password vào command-line vì dễ lộ khi xem process list/log. Với dấu `/` trong vhost, cần URL-encode đúng khi vhost nằm trên **URI path**; khi dùng property `virtual-host: /orders-prod` thì giữ chuỗi vhost đúng như broker khai báo.

### Virtual host là isolation logic, không phải cluster failover

Hai queue `orders.events.main` cùng tên có thể tồn tại độc lập ở vhost `/orders-staging` và `/orders-prod`; permission/vhost sai có thể khiến application:

1. `ACCESS_REFUSED` dù username/password đúng;
2. Thấy `NOT_FOUND` cho exchange/queue tưởng như đã tạo;
3. Vô tình khai báo topology mới trong vhost không mong muốn khi role có `configure` permission.

Phải kiểm tra cặp **(broker cluster, vhost)** trước khi kết luận topology không tồn tại.

## 15. Connection timeout, heartbeat và reconnect

Đây là ba mốc khác nhau:

| Tham số/cơ chế | Mục đích | Không thay thế |
| --- | --- | --- |
| `connection-timeout` | Chờ TCP connection ban đầu | Broker confirm timeout hay business request timeout |
| `requested-heartbeat` | Phát hiện dead TCP peers nhờ AMQP heartbeat | Reconnect/backoff policy hoặc network routing |
| Connection recovery | Client/Spring tái kết nối khi TCP mất | Retry chắc chắn mọi publish đã gửi nhưng chưa confirm |
| Publisher confirm timeout ứng dụng | Giới hạn thời gian đợi broker ACK/NACK | Heartbeat |
| Reply timeout (RPC) | Giới hạn chờ reply của request/reply pattern | Publisher confirm |
| Queue delivery ACK timeout | Broker giới hạn consumer giữ unacked quá lâu | `connection-timeout` |

Ví dụ:

```yaml
spring:
  rabbitmq:
    connection-timeout: 5s
    requested-heartbeat: 30s
    template:
      reply-timeout: 10s
```

**Không dùng `requested-heartbeat: 0` để “tắt timeout cho khỏe”** trên network production: mất heartbeat làm việc phát hiện dead connections chậm hoặc khó hơn. Ngược lại heartbeat quá ngắn trong môi trường network/GC bận có thể gây false disconnect. Benchmark theo latency/network budget, không sao chép cứng những con số từ lab.

### Mất connection tạo cửa sổ UNKNOWN

Một publisher gọi `RabbitTemplate.convertAndSend`, broker nhận và lưu message, nhưng connection đóng trước khi publisher confirm về ứng dụng. `RabbitTemplate` có thể ném exception hoặc future confirm chưa hoàn tất; **không suy message chưa được broker nhận**. Nếu application tự retry với event ID mới, có thể tạo **hai event nghiệp vụ**.

Thiết kế cần:

- Persistent outbox lưu eventId trước khi publish.
- Correlated confirms/returns, timeout và kết quả `UNKNOWN` được lưu có kiểm soát.
- Retry cùng eventId/payload đã commit nguồn, dùng exponential backoff/jitter.
- Consumer idempotency và consumer ACK sau business commit.

### Nhiều nodes không đồng nghĩa hoàn toàn HA

Nếu cluster có ba nodes nhưng queue đích là classic queue trên một node, việc thêm ba addresses **không tự biến queue thành quorum queue**. Client có thể kết nối tới node B nhưng queue leader/data ở node A; khi A down, khả năng xử lý tùy queue type/membership. Cấu hình client và topology queue cần được thiết kế **cùng nhau**, không coi `addresses` là một tùy chọn “bảo đảm không mất dữ liệu”.

## 16. Cấu hình tên topology bằng `@ConfigurationProperties`

Mỗi môi trường có thể dùng exchange/queue names khác nhau. Thay vì lặp string literal trong `RabbitTemplate`, `@RabbitListener` và test, ta định nghĩa tên thông qua `app.messaging`.

Ví dụ Java 17+ (Spring Boot 4.x yêu cầu JDK phù hợp với release) sử dụng record:

```java
package example.messaging;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.messaging")
public record MessagingNames(
        String exchange,
        String queue,
        String routingKey,
        Topology topology) {

    public record Topology(boolean autoDeclare) {}
}
```

Đăng ký binding qua `@EnableConfigurationProperties` trong configuration class ở mục sau. Ứng dụng production nên dùng `jakarta.validation` (`@NotBlank`, `@Validated`), kiểm tra không có hai environments trỏ cùng exchange/vhost trái phép và có phép kiểm tra bắt buộc topology trước khi nhận traffic.

### Vì sao không hardcode queue name vào listener?

```java
// Anti-pattern: tên production bị dính vào code.
@RabbitListener(queues = "orders.events.main")
public void handle(String body) {
    // ...
}
```

Thay bằng:

```java
@RabbitListener(queues = "${app.messaging.queue}")
public void handle(String body) {
    // ...
}
```

Chuỗi `${app.messaging.queue}` là Spring placeholder được resolve ở runtime; nếu ứng dụng chạy `test`, listener sẽ dùng `test.orders.events.main`. Tuy vậy, **tên queue chỉ được đổi khi queue thật đã tồn tại hoặc được khai báo trước**; property placeholder không tự tạo queue.

## 17. Tạo topology ở local/test, không tự ý sửa production

RabbitMQ topology được định nghĩa bằng:

- **Exchange**: direct/topic/fanout/headers với type/durable/auto-delete.
- **Queue**: classic/quorum/stream, durable, arguments/policies.
- **Binding**: liên kết exchange → queue bằng routing key.
- **DLX/DLQ**: đường xử lý thông điệp lỗi, nên được thiết kế, test và provision riêng.

Trong Spring AMQP, `RabbitAdmin` có thể tự khai báo các `Queue`/`Exchange`/`Binding` beans khi kết nối được thiết lập. Nhưng **đừng cho mọi ứng dụng production tự sửa topology**: một ứng dụng deploy cùng namespace với quyền `configure` rộng có thể redeclare khác type/durable/arguments và gây `PRECONDITION_FAILED`, hoặc khai báo topology ngoài ý muốn.

### Bean topology có điều kiện theo profile-specific property

```java
package example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(MessagingNames.class)
public class MessagingTopologyConfiguration {

    @Bean
    @ConditionalOnProperty(
            prefix = "app.messaging.topology",
            name = "auto-declare",
            havingValue = "true")
    Declarables localOrTestTopology(MessagingNames names) {
        DirectExchange exchange =
                new DirectExchange(names.exchange(), true, false);
        Queue queue = QueueBuilder.durable(names.queue())
                .quorum()
                .build();
        Binding binding = BindingBuilder
                .bind(queue)
                .to(exchange)
                .with(names.routingKey());
        return new Declarables(exchange, queue, binding);
    }
}
```

**Đây là mẫu tạo topology ở local/test**. `QueueBuilder.quorum()` yêu cầu queue type quorum **ngay từ lần khai báo đầu**; nếu đã tồn tại classic queue cùng tên, code có thể thất bại. Một-node local lab có thể chỉ có một quorum member, **không chứng minh HA**. Staging/prod nên dùng provisioning có kiểm soát (IaC, Operator, definitions import hoặc scripts quản trị), cùng code xác minh contract.

### `auto-declare` là custom property, không phải Boot switch

`app.messaging.topology.auto-declare: false` **chỉ điều khiển bean có `@ConditionalOnProperty` nói trên**. Nó **không tự tắt `RabbitAdmin`, không ngăn những bean topology khác trong dự án được khai báo**. Muốn giảm auto-declaration toàn ứng dụng có thể xem `spring.rabbitmq.dynamic=false` để ngăn Boot tạo auto-configured `AmqpAdmin`; ngoài ra phải kiểm tra những `RabbitAdmin` beans do chính app/dependencies tạo.

Ví dụ production IaC:

```yaml
# application-prod.yml — thêm vào spring.rabbitmq nếu
# tổ chức chủ động provision và không muốn Boot auto-create admin
spring:
  rabbitmq:
    dynamic: false

app:
  messaging:
    topology:
      auto-declare: false
```

`dynamic=false` không có nghĩa ứng dụng không được connect/publish/consume: nó chủ yếu liên quan auto-configured admin. Listener `@RabbitListener` vẫn cần queue tồn tại và quyền `read`; publisher cần exchange/binding có thật.

### Topology as code phải kiểm tra những gì?

| Thuộc tính | Cần kiểm tra | Nếu khác |
| --- | --- | --- |
| Exchange name/type/durable | `orders.events` direct hay topic? | Redeclare khác type → channel precondition error |
| Queue name/type/durable | `orders.events.main` quorum hay classic? | Không chuyển type bằng redeclare |
| Bindings/routing keys | `orders.created` có route đúng queue? | Publisher có thể RETURNED/unroutable |
| Queue policies | TTL, delivery-limit, DLX, overflow, max-length | Cấu hình khác có thể làm mất/đẩy message |
| Vhost | `/orders-prod` chính xác | NOT_FOUND/ACCESS_REFUSED |
| Permissions | Publisher write, consumer read, admin configure riêng | Runtime không nên có quyền admin toàn cụm |
| Replica/membership | Quorum queue có majority và placement dự kiến | Client addresses không sửa được queue HA |

Ưu tiên **RabbitMQ policies** cho các thuộc tính runtime có thể thay đổi an toàn theo tài liệu thay vì xáo trộn hardcoded queue `x-arguments` trong nhiều ứng dụng. Các thuộc tính bất biến cần migration queue thay vì redeclare.

## 18. Publisher confirms + mandatory returns: cấu hình và giới hạn

Trong `application.yml`/`application-prod.yml` đã có:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Ba lựa chọn có ý nghĩa riêng:

1. **Publisher confirm ACK/NACK:** broker đã nhận trách nhiệm đối với một lần publish tới queues theo semantics của broker/queue type; không phải consumer đã xử lý.
2. **Publisher return:** với `mandatory=true`, exchange không route message tới bất kỳ queue nào có thể tạo `basic.return`; broker vẫn có thể gửi **confirm ACK** cho publish tới exchange.
3. **Correlation:** `CorrelationData` giúp liên kết confirm/return với đúng event/outbox record; nếu thiếu correlation, không thể cập nhật source obligation an toàn khi có nhiều sends.

### Java sample một publish attempt

```java
package example.messaging;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

@Service
public class OrderPublisher {
    private final RabbitTemplate template;
    private final MessagingNames names;

    public OrderPublisher(
            RabbitTemplate template, MessagingNames names) {
        this.template = template;
        this.names = names;
    }

    public enum Outcome {
        CONFIRMED_AND_ROUTED, NACKED, RETURNED, UNKNOWN
    }

    public Outcome publishOne(String eventId, String jsonBody) {
        CorrelationData correlation = new CorrelationData(eventId);

        try {
            template.convertAndSend(
                    names.exchange(),
                    names.routingKey(),
                    jsonBody.getBytes(StandardCharsets.UTF_8),
                    message -> {
                        message.getMessageProperties()
                                .setMessageId(eventId);
                        message.getMessageProperties()
                                .setContentType("application/json");
                        message.getMessageProperties()
                                .setDeliveryMode(
                                        MessageDeliveryMode.PERSISTENT);
                        return message;
                    },
                    correlation);

            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(10, TimeUnit.SECONDS);
            if (correlation.getReturned() != null) {
                return Outcome.RETURNED;
            }
            return confirm.isAck()
                    ? Outcome.CONFIRMED_AND_ROUTED
                    : Outcome.NACKED;

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return Outcome.UNKNOWN;
        } catch (Exception unknownOutcome) {
            // Timeout, broker disconnect, channel error...
            // Production should classify pre-publish validation.
            return Outcome.UNKNOWN;
        }
    }
}
```

Đây là **một publish attempt có timeout minh họa**, chưa bao gồm database outbox/attempt journal. Nếu `getFuture().get` timeout hoặc TCP mất, broker có thể **đã nhận message** nhưng confirm bị thất lạc: trạng thái **UNKNOWN**, không tự xóa event nguồn. Retry cùng `eventId`/payload đã commit trước; người nhận cần idempotency.

**RETURNED khác NACKED:** RabbitMQ có thể confirm ACK một publish không route được và trả `basic.return` trước ACK. Vì thế `confirm.isAck()` **một mình không đủ**. Cũng cần validate **đúng binding/queue đích**, bởi một message được route vào queue ngoài ý muốn sẽ không bị RETURNED.

### Publisher confirm không phải DB distributed transaction

```text
BEGIN transaction DB
  UPDATE order SET status='PAID'
COMMIT
RabbitTemplate.convertAndSend(OrderPaid)
// Nếu process crash giữa hai bước: business state có, event không.
```

Đối với business events quan trọng, dùng **transactional outbox**:

```text
BEGIN DB transaction
  UPDATE order...
  INSERT outbox_event(eventId, payload, PENDING)
COMMIT

Relay:
  publish outbox_event with correlated confirms/returns
  mark CONFIRMED only after broker confirm and not returned
  UNKNOWN -> retry same eventId, consumer idempotent
```

**Không bật `spring.rabbitmq.template.retry.enabled=true` rồi suy hệ thống đã có outbox.** Template retry có thể lặp một publish attempt không rõ kết quả, khiến broker nhận hai bản, và không giải quyết atomically database update + publish.

## 19. Consumer ACK mode: chọn rõ ràng theo hợp đồng

Spring AMQP listener containers có:

| ACK mode | Thao tác | Trường hợp |
| --- | --- | --- |
| `AUTO` | Container ACK khi listener xử lý thành công; khi throw exception, áp error/requeue policy | Synchronous handlers, nghiệp vụ đơn giản |
| `MANUAL` | Listener ứng dụng tự gọi `Channel.basicAck`/`basicNack` | Khi cần ACK chính xác sau DB transaction/durable handoff |
| `NONE` | Broker coi delivery đã ACK khi gửi (AMQP autoack) | Chỉ khi chấp nhận mất work khi consumer crash |

**Lưu ý dễ sai:** Spring `AUTO` **không phải** AMQP `autoAck=true`. Spring `NONE` mới là chế độ không chờ ACK từ client. Trong `AUTO`, nếu handler trả về bình thường trước khi async work hoàn tất, container có thể ACK quá sớm trừ khi dùng async listener contract của Spring.

### Consumer manual ACK sau transaction commit

```java
package example.messaging;

import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class OrderEventsListener {
    private final IdempotentOrderHandler handler;

    public OrderEventsListener(IdempotentOrderHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(
            queues = "${app.messaging.queue}",
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel)
            throws IOException {

        long deliveryTag =
                message.getMessageProperties().getDeliveryTag();

        // Handler applies eventId in one DB transaction, checks
        // processed_event uniqueness and returns AFTER commit.
        handler.applyCommitted(message);

        // If ACK fails after DB commit, redelivery must be safe.
        channel.basicAck(deliveryTag, false);
    }
}
```

`IdempotentOrderHandler` là contract của ứng dụng cần tự triển khai, với **processed-event ledger + business update cùng transaction**. Đoạn code cố ý không giả lập error handler. Khi `applyCommitted` fail, không có ACK; **error/recovery policy của container trong manual mode** phải được thiết kế để không treo unacked vô hạn hoặc requeue nóng. Việc ném unchecked exception không tự chứng minh message đã vào DLQ.

### Delivery tags và reconnect

AMQP `deliveryTag` có phạm vi **channel**, không phải event ID bền vững. Sau reconnect/leader failover, không ACK bằng tag của channel cũ. Broker có thể redeliver event đã business commit khi ACK bị mất; nhờ eventId đã ghi trong DB, consumer xử lý như duplicate hợp lệ rồi ACK delivery mới.

## 20. Prefetch, concurrency, workers và số in-flight thật

Với `prefetch=P`, `concurrency=C` trên mỗi instance và `pods=K`, một ước lượng upper bound cho những deliveries có thể unacked là:

\[
\text{inflight deliveries}\ \lesssim P\times C\times K
\]

Ví dụ `prefetch=20`, `concurrency=4` và 6 pods:

\[
20\times4\times6=480\ \text{deliveries}
\]

Nếu payload 1 MiB/message, riêng payload có thể chiếm hàng trăm MiB trên consumer fleet, chưa tính Java objects, decode, business transaction context và broker allocations. Đây là **ước lượng**, không phải cố định: SimpleRabbitListenerContainer có thể scale tới `max-concurrency`, số consumers/queues thay đổi và các queues/broker có chính sách khác.

### Với `max-concurrency=8`

```text
6 pods x tối đa 8 consumers/pod x prefetch 20
= tối đa khoảng 960 deliveries in-flight
```

Tăng consumers giúp throughput khi DB còn khả năng, nhưng:

- Mỗi consumer có channel/connection resources.
- Nhiều consumers trên cùng queue có thể commit nghiệp vụ **khác thứ tự**.
- Không tăng vô hạn nếu DB transaction/HTTP downstream đang giới hạn.
- Single Active Consumer hoặc phân vùng theo key cần được xem xét khi ordering nghiêm ngặt.
- Mỗi pod có `concurrency: 1` không đảm bảo toàn queue chỉ có một consumer khi deploy nhiều pods.

### Đặt concurrency theo môi trường thế nào?

| Môi trường | Cách tiếp cận |
| --- | --- |
| Local | 1 consumer, prefetch nhỏ để debug rõ |
| CI integration | 1/1 để test ACK/retry deterministic |
| Staging | Gần production để phát hiện memory/ordering issues |
| Production | Theo throughput, p99 business commit, DB pool, queue load và broker health |

**Không chọn prefetch=250 hoặc max-concurrency=50 chỉ vì thấy tài liệu nói đó là con số phổ biến.** Đối với message lớn, slow/long-running consumer hoặc strict ordering, prefetch=1 có thể hợp lý; đo latency và throughput để chọn.

## 21. Retry theo môi trường: phân biệt retry gửi, retry handler và delay queue

Những thuộc tính có chữ `retry` nhưng ở các vị trí khác nhau sẽ tác động lên **những giai đoạn khác nhau**:

| Tầng | Cấu hình/cơ chế | Đang retry việc gì? | Lỗi dễ gặp |
| --- | --- | --- | --- |
| **Producer template** | `spring.rabbitmq.template.retry.*` | Thử lại thao tác gửi của `RabbitTemplate` | Mất confirm → retry trùng một message đã đến broker |
| **Consumer listener advice** | `spring.rabbitmq.listener.simple.retry.*` | Chạy lại xử lý listener trong process | Retry ngay hoặc backoff trong JVM, chưa phải durable delay |
| **Broker requeue** | `basicNack(tag,false,true)` hoặc container requeue | Đưa message trở lại queue | Poison message tạo hot requeue loop |
| **DLX/TTL delay queue** | Broker policy + retry exchanges/queues | Đưa message đến queue khác, xử lý sau | Message retry có thể reorder, DLX transfer có rủi ro |
| **App durable retry/outbox** | Application DB + scheduler | Retry business operation có ID ổn định | Phải quản lý trạng thái UNKNOWN/reconciliation |

**Không coi `spring.rabbitmq.template.retry.enabled=true` là cơ chế bảo đảm exactly-once publishing.** Nếu publisher gọi `convertAndSend` và network disconnect khi broker đã accept nhưng confirm chưa đến, retry có thể phát bản trùng. Cần event ID, outbox và consumer idempotency.

### Ví dụ local test retry synchronous handler (chỉ khi dùng AUTO ACK)

```yaml
# application-test.yml — minh họa listener AUTO đồng bộ riêng
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        retry:
          enabled: true
          max-retries: 3
          initial-interval: 500ms
          multiplier: 2.0
          max-interval: 5s
        default-requeue-rejected: false
```

Trong một ứng dụng production đang dùng **MANUAL ACK**, không copy block trên rồi kỳ vọng container tự ACK/NACK đúng như AUTO. Với manual, người viết listener phải thiết kế kết quả xử lý từng delivery; retry interceptor/error handler có phạm vi khác tùy Spring AMQP release. Phải test bằng **một message lỗi có kiểm soát**, kiểm chứng delivery cuối là ACK, giữ lại, retry hay dead-letter.

Giới hạn retry properties cũng có thể khác qua Boot major release. `max-retries` trong bảng thuộc tính của Spring Boot 4.2 phải được đối chiếu semantics (số retry bổ sung vs tổng attempts) trên đúng code/config; không cộng nhẩm rồi thiết kế độ trễ nghiệp vụ chưa kiểm chứng.

### DLX không tự xuất hiện khi đặt `default-requeue-rejected=false`

`default-requeue-rejected: false` có thể làm message bị reject **không requeue** sau lỗi không xử lý được. Nếu source queue **không có dead-letter exchange**, RabbitMQ có thể loại message thay vì đưa vào DLQ. Vì vậy:

1. Provision source exchange/queue/binding.
2. Provision **DLX và target DLQ** đúng vhost.
3. Thiết lập policy dead-letter exchange/routing key cho source queue.
4. Kiểm tra route DLX → DLQ bằng synthetic poison event.
5. Theo dõi DLQ ready/unacked, dead-letter errors, retries và retention.
6. Đối chiếu source queue type: quorum queues có tùy chọn at-least-once dead-lettering dưới những điều kiện nhất định; default transfer có thể at-most-once.
7. Cung cấp runbook replay/idempotency từ DLQ sau khi sửa lỗi.

**Không requeue=true mãi khi exception vĩnh viễn** (schema không hợp lệ, thiếu required field). Nó gây CPU/network churn và có thể làm quorum delivery limits/poison handling hoạt động. Phân loại **transient** (DB unavailable, HTTP 503) với **permanent** (schema/version sai, forbidden payload) để xử lý riêng.

### Retry có thể phá thứ tự theo thực thể

Ví dụ `OrderPaid(seq=2)` bị đưa sang retry queue TTL, nhưng consumer chính tiếp tục xử lý `OrderShipped(seq=3)`. Nếu subscriber không kiểm tra sequence, nghiệp vụ có thể commit 3 trước 2 dù producer ban đầu publish đúng thứ tự. Phải có **per-aggregate expected-sequence gate** hoặc xử lý tuần tự/paused partition theo contract.

## 22. Topology DLX trong staging/prod nên được provision thế nào?

Một thiết kế ví dụ:

```mermaid
flowchart LR
    P["Order outbox relay"] --> X["orders.events / direct"]
    X -->|"orders.created"| Q[("orders.events.main / quorum")]
    Q --> C["Order listener + manual ACK"]
    C -->|"ACK after business commit"| DONE[("Processed-event ledger")]
    Q -->|"Reject/dead-letter according to policy"| DX["orders.events.dlx"]
    DX --> DQ[("orders.events.failed / DLQ")]
    DQ --> OPS["Operator review + replay with same eventId"]
```

**Không dùng `QueueBuilder.deadLetterExchange(...)` để hardcode mọi chính sách production** nếu tổ chức muốn thay đổi qua RabbitMQ policies. Queue type, durable flag và immutable arguments cần migration cẩn thận. DLX target phải có queue binding sẵn, permission hợp lệ và retention/replay policy riêng; có DLQ không đồng nghĩa lỗi không thể mất dữ liệu.

Với staging, thử synthetic messages:

- Một message hợp lệ → ACK sau DB commit, không vào DLQ.
- Một message lỗi schema → quarantine đúng nơi, không hot requeue.
- Một message lỗi DB tạm → retry/backoff có giới hạn, không drop.
- Một message retry bị gửi trùng → idempotency đảm bảo một business effect.
- Một DLX target unavailable → quan sát source/target behavior thực tế; không khẳng định at-least-once nếu chưa cấu hình source quorum đúng.

## 23. Service account và quyền RabbitMQ

RabbitMQ phân tách quyền theo **vhost** và các regex permissions:

| Actor | `configure` | `write` | `read` | Cách triển khai |
| --- | --- | --- | --- | --- |
| Publisher runtime | Hạn chế/không cần | Exchange được phép | Không cần trên consumer queue | Identity riêng để publish |
| Consumer runtime | Hạn chế/không cần | Một số đường DLX theo cơ chế broker | Queue được phép | Identity riêng để consume |
| Topology provisioner | Chỉ trên names cần quản trị | Theo thao tác binding | Theo kiểm thử | GitOps/IaC/Operator |
| Local developer | Phù hợp vhost dev | Dev exchange | Dev queue | Không truy cập prod |
| CI integration | Trong Testcontainers | Test vhost | Test vhost | Credentials tạm |

Nếu một service vừa publish vừa consume, có thể cần **một identity tổng hợp** với cả write/read, nhưng vẫn không cần quyền admin toàn cluster. RabbitMQ permission checks còn phụ thuộc hành động cụ thể và resource (ví dụ khai báo binding, publish qua DLX); phải test đúng topology và role.

**Tránh `guest/guest` trong môi trường ngoài loopback**. RabbitMQ hạn chế guest từ remote theo default phổ biến; không mở hạn chế guest ra Internet chỉ để giải quyết lỗi xác thực.

### Vhost và tên topology đủ để cách ly môi trường?

Không. Vhost tạo isolation logic trong broker nhưng **cùng cluster vẫn chia sẻ CPU, disk, memory, network**. Staging và production cần failure domains/cluster tách biệt nếu yêu cầu không bị load test ảnh hưởng lẫn nhau. Không chạy benchmark làm đầy disk của cluster chung chỉ vì hai vhost khác nhau.

### Credential rotation

1. Tạo credential mới trong broker/secret manager trước khi thu hồi credential cũ.
2. Cập nhật Secret/configtree/credential provider, rolling restart hoặc cơ chế refresh credentials được client hỗ trợ.
3. Kiểm tra new TCP connections authenticate được vào đúng vhost với TLS.
4. Giám sát sự kiện `ACCESS_REFUSED`/reconnect errors.
5. Chỉ revoke credential cũ khi toàn bộ clients đã chuyển.
6. Nếu nghi rò rỉ, phối hợp security incident response; không log raw password trong console để debug.

**Đổi giá trị env/Secret không tự biến một AMQP connection đang mở sang credentials mới**. Cần kế hoạch reconnect/rotation phù hợp.

## 24. Validation: fail fast khi production config thiếu hoặc trỏ sai

Một ứng dụng production nên từ chối sẵn sàng nếu:

- Profile active không thuộc danh sách đã cho phép.
- `RABBITMQ_ADDRESSES` hoặc vhost required rỗng.
- TLS bundle không load được, hostname/certificate verification thất bại.
- Credentials không được cấp hoặc không có quyền vào vhost.
- Exchange/queue/binding quan trọng không tồn tại, queue type sai, hoặc không có quorum majority cần thiết.
- Consumer không có idempotency/retry/DLQ policy theo hợp đồng.

**Đừng đặt tất cả assertions ở Java `ApplicationRunner` rồi tưởng nó chặn kết nối từ đầu**: một số auto-configured beans/listeners có thể tạo connection trước khi runner chạy. Validation cần kết hợp deployment checks, required properties, bean configuration và kiểm tra startup/health trước khi nhận traffic.

### Ví dụ guard ở Bean creation

```java
package example.messaging;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MessagingSafetyConfiguration {

    @Bean
    MessagingSafetyGuard messagingSafetyGuard(
            @Value("${app.messaging.exchange}") String exchange,
            @Value("${app.messaging.queue}") String queue) {
        if (exchange.isBlank() || queue.isBlank()) {
            throw new IllegalStateException(
                    "Missing required messaging topology names");
        }
        return new MessagingSafetyGuard(exchange, queue);
    }

    public record MessagingSafetyGuard(
            String exchange, String queue) {}
}
```

Mẫu này chỉ kiểm tra **custom topology names**, không phải TLS hay broker credentials; cần thêm validation từ deployment và integration test. Trong production, có thể dùng `@Validated`/`@NotBlank` trên `@ConfigurationProperties` và validation starter phù hợp. Đừng log toàn bộ `RabbitProperties` để xem password.

## 25. Actuator health, readiness, liveness và RabbitMQ availability

Với Spring Boot Actuator trên classpath và RabbitMQ infrastructure phù hợp, Spring Boot có thể auto-configure health indicator `rabbit` để kiểm tra broker connection. Điều đó hữu ích nhưng phải hiểu scope:

- **Rabbit health = UP:** ứng dụng có thể liên lạc với một broker theo probe; **không chứng minh exchange/binding/queue đích tồn tại**, queue có quorum hay publisher event được confirm.
- **Liveness:** process còn hoạt động được và có thể tự phục hồi hay không; **không nên phụ thuộc trực tiếp vào RabbitMQ** vì broker outage có thể khiến Kubernetes restart toàn bộ pods và làm tình trạng tệ hơn.
- **Readiness:** service có sẵn sàng nhận request/work phù hợp hợp đồng không; có thể phụ thuộc RabbitMQ nếu request path không có buffer/outbox.
- **Business readiness:** outbox backlog, DLQ, consumer processing lag, queue membership và downstream DB có thể quan trọng hơn một TCP connection đơn thuần.

### Ví dụ cấu hình Actuator

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus

spring:
  rabbitmq:
    template:
      observation-enabled: true
    listener:
      simple:
        observation-enabled: true
```

Để xuất Prometheus metrics cần dependency Micrometer registry Prometheus phù hợp. Exposure endpoint `/actuator/prometheus` phải có authentication/network protection, không mở toàn bộ Actuator endpoints cho Internet.

### Có nên thêm rabbit vào readiness group?

Nếu service không thể phục vụ requests khi RabbitMQ mất, có thể chủ động khai báo:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,rabbit
```

**Đây là quyết định ứng dụng, không phải yêu cầu bắt buộc.** Nếu service ghi transactional outbox và có thể tiếp nhận request ngay cả khi RabbitMQ tạm mất, đưa Rabbit health vào readiness có thể làm pods bị loại khỏi traffic đúng lúc chúng vẫn có khả năng lưu request bền vững. Thay vào đó, theo dõi outbox backlog và fail business-specific endpoints khi đạt hard threshold. Không thêm Rabbit vào **liveness**, tránh restart storm trong cluster-wide outage.

### Startup topology validation khác health

Một `RabbitHealthIndicator` UP không chứng minh:

1. Exchange `orders.events` có đúng type/direct hay topic.
2. Queue `orders.events.main` đang là quorum và còn majority.
3. `orders.created` binding route tới đúng queue.
4. Publisher có đủ permission để publish và nhận confirms.
5. Consumer có quyền đọc và có active listener.
6. DLX, retry queue và failed queue hoạt động đúng.

Các kiểm tra này cần integration tests hoặc một **pre-deployment topology validator** dùng tài khoản quyền phù hợp. Không cho mỗi pod production tự modify topology chỉ để verify.

## 26. Metrics và log phải đo cùng lúc

| Mục tiêu | Nguồn quan sát | Ý nghĩa |
| --- | --- | --- |
| Connection/reconnect | Spring/CachingConnectionFactory logs + RabbitMQ Management | Phát hiện node/endpoint network errors |
| Channels current/open/close | RabbitMQ metrics | Channel churn do cache quá nhỏ hoặc leak |
| Publisher confirms ACK/NACK | Application correlation ledger | Event accepted/not accepted broker-side |
| Returned messages | RabbitTemplate ReturnsCallback/CorrelationData | Exchange không route được message |
| Publisher outcome UNKNOWN | Application outbox | Timeout/connection loss cần retry/reconciliation |
| Queue ready/unacked | RabbitMQ metrics | Backlog và consumer work đang giữ |
| Consumer count | RabbitMQ queues | Listener chưa kết nối hoặc scale nhầm |
| Consumer ACK/reject/redelivery | RabbitMQ + app metrics | Retry storm/duplicate deliveries |
| Listener processing latency | Micrometer/Observation | P95/P99 business commit |
| DB transaction errors | Application DB metrics | Bottleneck downstream |
| Oldest pending outbox event | Outbox DB | Nghĩa vụ chưa publish lâu nhất |
| DLQ size/oldest age | Broker DLQ + app/runbook | Poison/failure chưa xử lý |
| Quorum members/leader | RabbitMQ CLI/management | Queue HA thực tế, không chỉ số cluster nodes |
| TLS certificate validity | SSL health/secret monitor | Hạn chế outage do cert hết hạn |

**Không đưa `eventId`, `orderId` hoặc `tenantId` có cardinality cao thành Prometheus labels**. Đưa vào logs/traces/audit stores có masking, retention và quyền truy cập. Không log full `RabbitProperties`, URI chứa password hay message body có PII chỉ để debug connection.

### Gắn connection name có ý nghĩa

Spring Boot/Spring AMQP có thể dùng `ConnectionNameStrategy` để đặt tên AMQP connections, thuận tiện phân biệt deployment/pod. Một ví dụ:

```java
import org.springframework.amqp.rabbit.connection.ConnectionNameStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class RabbitConnectionNaming {
    @Bean
    ConnectionNameStrategy connectionNameStrategy() {
        String deployment = System.getenv()
                .getOrDefault("DEPLOYMENT_NAME", "orders-service");
        String instance = System.getenv()
                .getOrDefault("HOSTNAME", "local");
        return factory -> deployment + "/" + instance;
    }
}
```

Tên connection phục vụ quan sát, **không dùng như security principal**. Giới hạn độ dài và tránh PII; với nhiều pods cần tên ổn định/không trùng trong một khoảng hữu ích.

## 27. Troubleshooting: một YAML có thể gây nhiều lỗi giống nhau

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra và xử lý |
| --- | --- | --- |
| `Connection refused localhost:5672` trong Kubernetes | Host mặc định/local config, không có broker trong pod | Xem active profile/effective `addresses`/Service DNS |
| `UnknownHostException: rabbitmq` trên host | Dùng service DNS của Docker Compose bên ngoài network | Trên host dùng published port localhost; trong Compose dùng `rabbitmq` |
| `ACCESS_REFUSED` | Sai username/password/vhost/permissions | Xác minh credential secret và quyền trong vhost |
| `NOT_FOUND - no exchange` | Sai vhost, topology chưa provision, tên môi trường khác | Kiểm tra cluster/vhost, exchange name/type |
| `PRECONDITION_FAILED inequivalent arg` | Redeclare queue với type/durable/arguments khác | Không sửa queue bằng redeclare, lập migration |
| TLS handshake fails | CA sai, certificate hết hạn, hostname mismatch | Kiểm tra SSL bundle, SAN, trust path, listener |
| `spring.rabbitmq.host` đổi nhưng app vẫn nối node cũ | `addresses` override host/port | Tìm `SPRING_RABBITMQ_ADDRESSES` và property sources |
| Publisher ACK nhưng consumer không thấy | Wrong queue/binding, consumer down, backlog, khác vhost | Mandatory return + actual bindings + queue status |
| Publisher được ACK nhưng message unroutable | `mandatory=false` hoặc không kiểm tra returned | Bật `mandatory`, returns, correlate kết quả |
| Message liên tục redeliver | Exception + requeue true/thiếu DLQ/retry budget | Phân loại permanent/transient, bounded retry |
| Message biến mất sau error | Reject/no-requeue nhưng không có DLX hoặc TTL/overflow | Kiểm tra source policy/DLX/failed queue |
| `messages_unacknowledged` tăng mãi | Manual ACK bật nhưng listener không gọi ACK | Kiểm tra ACK mode, xử lý listener, delivery tags |
| Consumer DB cạn connection pool | Quá nhiều pods × concurrency/prefetch | Giảm concurrency/rate, đo DB pool |
| Unacked messages tăng sau deploy | Consumer latency hoặc ACK exception | Kiểm tra DB timeouts, manual ACK, channel recovery |
| App test bất ngờ đọc production | Env `ADDRESSES` leak hoặc nhầm profile | CI isolation, assert Testcontainers endpoint |
| Một node RabbitMQ down và app mất publish | Client hardcode node, queue không đủ quorum | Addresses/recovery + per-queue quorum health |
| Actuator rabbit UP nhưng publish lỗi | Health probe không kiểm tra exchange/binding/permissions | Synthetic routed publish + topology validator |
| Password đã rotate nhưng pod vẫn báo auth fail | Pod vẫn giữ env/connection cũ | Rolling restart/refresh credential, kiểm tra new connections |
| Một config dùng được trên Boot 3 nhưng lỗi Boot 4 | Starter/namespace/property API đổi | Pin version, đọc release-specific migration notes |

### Không dùng các biện pháp “sửa nhanh” nguy hiểm

- Không đổi `spring.rabbitmq.ssl.validate-server-certificate=false` để bỏ qua TLS verification ở production.
- Không mở quyền guest remote hoặc cấp admin toàn vhost/cụm chỉ để thử một listener.
- Không `purge` queue/DLQ để làm message count bằng 0 khi chưa đối soát.
- Không bật `default-requeue-rejected: false` rồi bỏ mặc thiếu DLX.
- Không tăng `prefetch` và concurrency khi downstream DB đã quá tải.
- Không redeclare classic queue thành quorum dưới cùng tên.
- Không tắt publisher confirms để giảm latency rồi tuyên bố vẫn đạt durability SLO.
- Không cho test stage/prod dùng chung vhost/credentials.

## 28. Config review và rollout cho một môi trường mới

**Bước 1 — Phân loại môi trường:** local, test, staging hay prod; xác định broker cluster, vhost, failure domains, data classification, compliance requirements.

**Bước 2 — Chuẩn bị broker:** provision vhost, account, permissions, TLS, exchange/queue/binding, DLX và queue policies bằng quy trình có quyền quản trị; kiểm tra queue type/replication.

**Bước 3 — Deploy Secret/Config:** endpoint, SSL bundle, username/password, profile, topology names được inject đúng namespaces. Không log values nhạy cảm.

**Bước 4 — Validate effective config:** xác minh `spring.rabbitmq.addresses` thắng host/port đúng dự kiến; không có stale environment overrides; TLS và vhost chính xác.

**Bước 5 — Smoke test publish:** gửi synthetic event vào đúng exchange/routing key, bật mandatory/returns và nhận publisher confirm ACK, đồng thời kiểm tra queue đích.

**Bước 6 — Smoke test consume:** listener xử lý business no-op/định danh test, commit rồi ACK; mô phỏng connection loss/replay để kiểm tra idempotency.

**Bước 7 — Negative tests:** unroutable message, invalid schema, DB timeout, DLQ target unavailable và rolling restart một node **chỉ trên lab/staging được phép**.

**Bước 8 — Capacity/SLO:** đo confirmed rate, queue ready/unacked, processing p95/p99, DB pool, DLQ age và outbox oldest pending.

**Bước 9 — Rollout canary:** một số pods, theo dõi credentials/TLS/connection churn/returns/NACK/consumer lag; sau đó mới tăng replicas.

**Bước 10 — Rollback:** có artifact/config version trước đó, secret compatibility window, queue/schema migration plan; **không rollback bằng purge hoặc đổi queue type ngay trên queue đang chứa data**.

### Checklist nhanh trước production

- [ ] Starter/dependency đúng Spring Boot major version và AMQP 0-9.1.
- [ ] Profile `prod` được chọn từ deployment, không hardcode trong source.
- [ ] Không có fallback guest/localhost khi endpoint prod bị thiếu.
- [ ] `addresses`/DNS/LB được xác minh từ trong container; không chứa password.
- [ ] TLS được bật, CA/SAN/hostname validation đạt, cert rotation có kế hoạch.
- [ ] Vhost, RabbitMQ service account và permissions đúng giới hạn.
- [ ] Topology exchange/queue/binding/queue type đã provision/verify.
- [ ] Publisher correlated confirms/returns/mandatory đã được thử.
- [ ] Outbox/reconciliation xử lý UNKNOWN, consumer idempotency.
- [ ] Manual ACK listener đúng ranh giới commit; nếu AUTO thì error handler được kiểm chứng.
- [ ] Prefetch/concurrency theo benchmark và tổng số pods, không chỉ một instance.
- [ ] DLX/failed queue thực sự tồn tại; bounded retry và replay có owner.
- [ ] Health/readiness/liveness tách biệt, không tự tạo restart storm.
- [ ] Actuator/logs/secrets được bảo vệ, metrics có giới hạn cardinality.
- [ ] Integration test/smoke test staging và canary/rollback đã có bằng chứng.

## 29. Bộ bài thực hành theo môi trường

Các bài lab chỉ dùng **vhost/broker cô lập**, synthetic events và quyền được phép. Mỗi bài cần ghi Spring Boot version, profile, effective address/vhost đã mask secret, tên exchange/queue thực tế và kết quả PASS/FAIL. Không can thiệp vào cluster production để thử lỗi.

### Lab A — Từ `application.yml` đến `application-local.yml`

1. Tạo application với shared config nhưng không chứa host/credentials production.
2. Tạo `application-local.yml` và broker Docker local đúng vhost `/orders-local`.
3. Chạy `SPRING_PROFILES_ACTIVE=local`, kiểm tra broker endpoint, user/vhost và listener.
4. Tắt RabbitMQ local, quan sát connection/health error.
5. **PASS:** local chỉ kết nối vhost dev, không có credential thật trong file.

### Lab B — Profile precedence

1. Trong `application.yml` đặt `prefetch=10`, trong `application-local.yml` đặt `prefetch=5`.
2. Chạy với profile local và kiểm tra effective value.
3. Override bằng một property source cao hơn như command line `--spring.rabbitmq.listener.simple.prefetch=2`.
4. Ghi rõ tại sao giá trị cuối là 2 (nếu không có override cao hơn).
5. **PASS:** giải thích được property precedence thay vì đoán theo thứ tự tên file.

### Lab C — Host Docker khác DNS trong Compose

1. Spring app chạy trên host, RabbitMQ chạy Compose với published 5672.
2. Dùng `host=localhost` và gửi synthetic event.
3. Chuyển Spring app vào cùng Compose network rồi thử lại `host=localhost`.
4. Thay thành `SPRING_RABBITMQ_HOST=rabbitmq` và xác nhận kết nối.
5. **PASS:** phân biệt loopback host với loopback container.

### Lab D — `addresses` ghi đè host/port

1. Đặt `spring.rabbitmq.host=localhost` và `spring.rabbitmq.addresses=amqp://rmq-a:5672` trong một môi trường lab.
2. Kiểm tra ứng dụng thực sự chọn endpoint nào.
3. Xóa `addresses` rồi thử lại host/port.
4. **PASS:** chứng minh addresses override host/port, không coi đây là lỗi reconnect.

### Lab E — Integration test cô lập bằng Testcontainers

1. Tạo `@Testcontainers` + `@SpringBootTest` + `@ActiveProfiles("test")`.
2. Sử dụng `@DynamicPropertySource` để bind container host/dynamic port và credentials.
3. Gửi synthetic event tới exchange/queue của test.
4. Cố ý tắt Docker/Testcontainers để test fail thay vì fallback staging.
5. **PASS:** test không có khả năng đọc hoặc publish vào production.

### Lab F — Detect environment variable leak trong CI

1. Trong môi trường CI giả lập, đặt `SPRING_RABBITMQ_ADDRESSES` trỏ đến một dummy endpoint không dùng.
2. Chạy integration test chỉ override `host`/`port` bằng dynamic container properties.
3. Quan sát ứng dụng có thể vẫn chọn `addresses` cũ; xác định nguyên nhân.
4. Sửa pipeline bằng cách xóa inherited variable hoặc override addresses rõ ràng theo test contract.
5. **PASS:** CI không bao giờ có cơ chế fallback tự động sang broker ngoài test.

### Lab G — TLS verification

1. Tạo RabbitMQ TLS listener trên broker lab, dùng CA nội bộ.
2. Inject `spring.ssl.bundle.pem.rabbitmq-client.truststore.certificate` từ file mounted.
3. Kết nối bằng `amqps://` đúng hostname; xác nhận handshake.
4. Đổi thành hostname không nằm trong SAN hoặc CA sai; phải **fail**.
5. **PASS:** không cần tắt hostname/server certificate validation để kết nối đúng.

### Lab H — Secret rotation

1. Cấp một tài khoản/credential lab riêng.
2. Inject qua Secret/env hoặc configtree; gửi/nhận bình thường.
3. Provision credential mới, rollout application để mở connection mới.
4. Thu hồi credential cũ sau khi đã xác minh app dùng credential mới.
5. **PASS:** không downtime ngoài SLO, không log password hoặc commit secret vào Git.

### Lab I — Tách virtual host

1. Tạo vhost `/orders-local` và `/orders-staging` trong broker lab (không production).
2. Tạo cùng tên exchange/queue trên hai vhosts.
3. Kiểm tra publish/consume không chảy chéo vhost.
4. Dùng account thiếu quyền ở staging, quan sát `ACCESS_REFUSED`.
5. **PASS:** hiểu vhost là isolation logic cùng broker, không phải cluster redundancy.

### Lab J — Topology auto-declare theo `app.messaging.topology.auto-declare`

1. Chạy local với `auto-declare=true` và `RabbitAdmin` đủ quyền.
2. Xác nhận `Declarables` tạo exchange/queue/binding đúng names.
3. Chạy staging simulation với `auto-declare=false` và pre-provision topology thủ công/IaC.
4. Thử xóa queue trên vhost test để thấy listener không có queue sẽ báo lỗi; **không để app lặng lẽ tạo topology sai**.
5. **PASS:** phân biệt custom flag với `spring.rabbitmq.dynamic` và quyền `configure`.

### Lab K — Redeclare topology không tương thích

1. Trên vhost lab, tạo classic queue `orders.test.q`.
2. Thử khai báo lại cùng tên với `QueueBuilder.quorum()`.
3. Ghi nhận `PRECONDITION_FAILED` và channel closure.
4. Tạo queue mới tên khác theo migration plan rồi so sánh.
5. **PASS:** không đề xuất đổi queue type bằng redeclare.

### Lab L — Mandatory return và publisher confirm

1. Khai báo exchange nhưng thiếu binding trên lab.
2. Gửi một event với `publisher-confirm-type=correlated`, `publisher-returns=true`, `template.mandatory=true`.
3. Quan sát `CorrelationData.getReturned()` có thông tin unroutable dù confirm ACK có thể true.
4. Thêm binding đúng, gửi lại cùng business eventId qua outbox flow.
5. **PASS:** không đánh dấu publisher success chỉ vì confirm ACK.

### Lab M — Publisher confirm UNKNOWN

1. Producer lưu eventId vào outbox trước khi publish.
2. Giả lập connection loss khi chưa nhận confirm trên broker lab.
3. Ghi trạng thái UNKNOWN thay vì FAILED chắc chắn.
4. Retry với **cùng eventId** sau reconnect; consumer idempotent.
5. **PASS:** không mất source obligation, không có duplicate business effect.

### Lab N — Manual ACK so với AUTO

1. Consumer manual ACK xử lý message rồi ghi database transaction/processed marker.
2. Gây crash sau DB commit nhưng trước lúc broker nhận ACK trên lab.
3. Cho message redeliver, kiểm tra chỉ một side effect.
4. So sánh với `AUTO` synchronous listener và `NONE`, ghi khác biệt.
5. **PASS:** lý giải được vì sao manual cần code ACK và NONE có thể mất work khi crash.

### Lab O — Prefetch/concurrency và downstream DB

1. Đặt `prefetch=1`/`concurrency=1` trên một pod.
2. Tăng `prefetch=20`/`concurrency=4`, chạy nhiều replicas.
3. Đo queue unacked, p99 DB commit, RabbitMQ channels, heap, duplicate effects.
4. **PASS:** tính được upper-bound deliveries tổng pods và chọn capacity có giới hạn.

### Lab P — Poison message, retry và DLX

1. Provision source queue, retry policy, DLX và DLQ trong vhost lab.
2. Gửi một payload invalid schema.
3. Với retry hữu hạn/`default-requeue-rejected=false`, quan sát message được dead-letter đúng route (nếu đã cấu hình).
4. Thử source không có DLX trong vhost lab riêng để thấy rủi ro drop, **không thử trên dữ liệu thật**.
5. **PASS:** không có hot requeue loop và có runbook xử lý DLQ.

### Lab Q — Actuator liveness/readiness trong broker outage

1. Bật `/actuator/health/liveness` và `/actuator/health/readiness` trong app lab.
2. Khi RabbitMQ down, kiểm tra health indicator `rabbit`.
3. Không để Rabbit outage làm liveness thất bại không cần thiết.
4. Thử readiness có `rabbit` khi service không thể phục vụ thiếu broker; so sánh với service có outbox buffer.
5. **PASS:** health policy phù hợp business contract, không restart storm.

### Lab R — Boot major version migration

1. Ghi Spring Boot major version, AMQP starter và RabbitMQ client release dự án.
2. Với Boot 3.x, xem starter `spring-boot-starter-amqp`; với Boot 4.x, dùng starter AMQP 0-9.1 theo release documentation.
3. So sánh `spring.rabbitmq.*` với `spring.amqp.rabbitmq.*` dành cho AMQP 1.0.
4. Chạy integration test publish/consume khi upgrade; không chỉ dựa vào build thành công.
5. **PASS:** không thay đổi giao thức ngoài ý muốn, các property names thực sự được bind.

### Lab S — Canary deploy và rollback

1. Provision production-like vhost cluster lab có TLS/permissions.
2. Triển khai một pod canary với profile prod-like (Secret giả lập).
3. Gửi synthetic events, quan sát confirms/returns, ACKs, readiness, channel count.
4. Tạo lỗi binding/hostname trên canary rồi rollback config, không purge data.
5. **PASS:** có chỉ số để quyết định go/no-go và rollback không phá source obligations.

## 30. Mẫu test report cho cấu hình RabbitMQ

```text
SERVICE_NAME:          INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ
SPRING_BOOT_VERSION:   <exact>
SPRING_AMQP_VERSION:   <exact>
RABBITMQ_VERSION:      <exact>
PROFILE:               staging
PROTOCOL:              AMQP 0-9.1
ENDPOINT_KIND:         amqps addresses (masked/hosts only)
TLS_VALIDATED:         yes
VHOST:                 /orders-staging
TOPOLOGY_SOURCE:       IaC; auto-declare=false
EXCHANGE_TYPE:         direct
QUEUE_TYPE:            quorum
PUBLISHER_CONFIRMS:    correlated
MANDATORY_RETURNS:     true
CONSUMER_ACK_MODE:     manual
PREFETCH:              10
CONSUMER_CONCURRENCY:  2..4 per pod
TEST_EVENT_IDS:        <count synthetic>
CONFIRMED_ROUTED_IDS:  <count measured>
UNROUTABLE:            <count measured>
UNKNOWN_ATTEMPTS:      <count measured>
BUSINESS_APPLIED_IDS:  <count measured>
DUPLICATE_EFFECTS:     <count measured>
DLQ_ROUTE_VERIFIED:    yes/no
READINESS_POLICY:      <explicit decision>
RESULT:                PASS / FAIL / INCONCLUSIVE
EVIDENCE:              link to logs, metrics, test run IDs
```

**Mẫu chỉ là khung ghi kết quả, không phải test đã chạy.** PASS phải dựa trên expected unique event IDs và business outcomes, chứ không chỉ nhìn status broker xanh hoặc queue messages_ready bằng 0.

## 31. Câu hỏi tự kiểm tra

1. `spring.rabbitmq.*` trong Spring Boot 4.x phục vụ giao thức RabbitMQ nào?
2. `spring.amqp.rabbitmq.*` khác `spring.rabbitmq.*` như thế nào?
3. Vì sao starter RabbitMQ có thể khác tên giữa Spring Boot 3.x và 4.x?
4. `host`/`port` có được dùng khi `addresses` đã được cấu hình không?
5. Vì sao Spring Boot trong Docker container thường không kết nối được RabbitMQ bằng `localhost`?
6. Khi app chạy trên host và RabbitMQ được publish port trong Compose, `localhost` có thể đúng không?
7. Nếu `SPRING_RABBITMQ_ADDRESSES` còn sót từ môi trường CI, tại sao `@DynamicPropertySource` chỉ đặt host/port chưa chắc đủ?
8. `virtual-host` có tác dụng gì đối với exchange, queue, binding và permissions?
9. Vhost riêng có bảo đảm staging load test không ảnh hưởng cluster production đang chia tài nguyên không?
10. Các cấp cấu hình `application.yml`, `application-prod.yml` và OS environment variable thường ưu tiên nhau như thế nào?
11. Quy tắc Spring Boot relaxed binding chuyển `spring.rabbitmq.virtual-host` thành environment variable nào?
12. Vì sao không nên commit `spring.profiles.active: prod` cứng vào một JAR dùng nhiều môi trường?
13. Profile prod có tự ngăn ứng dụng local dùng credentials production không?
14. Tại sao nên để TLS, endpoint và vhost ở runtime config thay vì hardcode trong code?
15. Lợi ích và giới hạn của `configtree:` khi mount Kubernetes Secrets là gì?
16. Vì sao không dùng `optional:configtree:` cho một secret production bắt buộc?
17. Khi Secret thay đổi, Spring app có tự rotate credentials của một TCP connection đang mở không?
18. Với `amqps://`, những điều kiện nào cần kiểm tra ngoài việc kết nối tới port 5671?
19. SSL truststore khác client keystore trong mTLS ở đâu?
20. Vì sao không nên tắt certificate/hostname verification chỉ để TLS handshake thành công?
21. Nếu broker certificate SAN không chứa DNS hostname ứng dụng sử dụng, điều gì xảy ra?
22. `connection-timeout` khác `requested-heartbeat`, `template.reply-timeout` và publisher confirm timeout như thế nào?
23. Vì sao dùng ba RabbitMQ addresses không tự biến một classic queue thành quorum queue HA?
24. `spring.rabbitmq.dynamic=false` giải quyết gì và không giải quyết gì?
25. `app.messaging.topology.auto-declare=false` có phải property của Spring Boot không?
26. RabbitAdmin có thể tạo những topology beans nào và tại sao production nên dùng IaC?
27. Vì sao không thể redeclare một classic queue thành quorum cùng tên bằng `QueueBuilder.quorum()`?
28. Khi queue không tồn tại trong vhost, `@RabbitListener(queues="...")` có tự cứu được không?
29. `publisher-confirm-type=correlated` cung cấp điều gì cho một outbox publisher?
30. Vì sao publisher confirm ACK không chứng minh consumer đã commit business?
31. Tại sao `mandatory=true` cần đi cùng publisher returns để phát hiện unroutable?
32. Một publish được confirm ACK nhưng nhận `basic.return` có nên đánh dấu source event đã gửi thành công không?
33. Connection mất sau publish nhưng trước confirm khiến event có trạng thái gì?
34. Vì sao retry một publish UNKNOWN phải dùng cùng event ID?
35. `spring.rabbitmq.template.retry.enabled=true` có tự tạo transactional outbox không?
36. Sự khác nhau giữa Spring listener ACK modes `AUTO`, `MANUAL`, `NONE` là gì?
37. Vì sao `AUTO` của Spring không tương đương AMQP autoAck=true?
38. Consumer manual ACK phải làm gì **sau khi** transaction idempotent commit?
39. Khi DB đã commit nhưng `basicAck` bị mất trong connection failure, hệ thống tránh double side effect thế nào?
40. Với 6 pods, mỗi pod 8 consumers và prefetch 20, có thể có khoảng bao nhiêu unacked deliveries?
41. Tại sao `prefetch=1` có thể phù hợp hơn với payload lớn hoặc strict ordering?
42. `listener.simple.retry` và broker DLX/TTL retry khác nhau ở đâu?
43. Đặt `default-requeue-rejected=false` mà không có DLX có thể dẫn đến hậu quả gì?
44. Vì sao queue DLQ cần quyền, binding, target health và retention riêng?
45. Spring `RabbitHealthIndicator` UP chứng minh những gì, và không chứng minh những gì?
46. Tại sao RabbitMQ outage không nên khiến Kubernetes liveness probe của mọi app thất bại?
47. Khi nào nên đưa RabbitMQ health vào readiness group, khi nào nên để outbox cho phép tiếp nhận requests?
48. Testcontainers `@DynamicPropertySource` giúp tránh lỗi nào so với test kết nối trực tiếp localhost?
49. RabbitMQ username/password không hiện trong `application-prod.yml` thì chúng được cung cấp từ đâu?
50. Một deployment có profile prod, TLS và confirms đã bật có thể vẫn gửi nhầm queue không? Vì sao?
51. Khi 20 pods đồng thời khai báo cùng queue với arguments khác nhau, lỗi nào có thể xuất hiện?
52. Tại sao các role publisher, consumer và topology provisioner nên có permissions khác nhau?
53. Nếu Actuator `/env` hoặc `/configprops` bị public, rủi ro nào với credentials?
54. Những điều gì phải được đo trước khi tăng consumer concurrency để “sửa backlog”?
55. Một test staging chỉ có một RabbitMQ node có thể chứng minh quorum failover production không?
56. Nếu rollout config mới lỗi binding, cách rollback nào tránh làm mất source events?

## 32. Tài liệu tham khảo chính thức

- [Spring Boot — AMQP support](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): các giao thức AMQP, starter cho RabbitMQ AMQP 0-9.1, `spring.rabbitmq.*`, RabbitTemplate, auto-config và Stream.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): danh sách property chuẩn của `spring.rabbitmq` (addresses, host, virtual-host, SSL, confirms, listener, caching, retry, stream).
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): precedence, profiles, config import, environment-variable binding, `configtree:` và secrets.
- [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): `spring.profiles.active`, profile-specific config, activation và giới hạn.
- [Spring Boot — SSL Bundles](https://docs.spring.io/spring-boot/reference/features/ssl.html): JKS/PKCS12/PEM truststore/keystore, client-side SSL bundle và property binding.
- [Spring Boot — Testcontainers integration](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection`/`@DynamicPropertySource`, test service connections và RabbitMQ test support.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): health groups, RabbitHealthIndicator, liveness/readiness và exposure.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated publisher confirms, returned messages, mandatory publishing, callback ordering và scoped operations.
- [Spring AMQP — Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `@RabbitListener`, container concurrency, prefetch và consumer lifecycle.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `AcknowledgeMode.NONE/MANUAL/AUTO`, queue missing/requeue/retry và error handling.
- [Spring AMQP — Annotation-driven Listeners](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): `@RabbitListener` `ackMode`, property placeholders và concurrency.
- [Spring AMQP — Asynchronous Listener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): async work, manual acknowledgement và failure semantics.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): vhost, users, configure/write/read permissions và policies.
- [RabbitMQ — TLS](https://www.rabbitmq.com/docs/ssl): broker certificates, client TLS, hostname verification và mutual TLS.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): publisher ACK/NACK, mandatory return và consumer delivery ACK semantics.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct/topic/fanout, routing và bindings.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue declaration, durable properties, classic/quorum/stream type và lỗi equivalence.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum majority, delivery limits, DLX choices và replicated queues.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing, policies, target queue, retry pitfalls.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): retry, failure recovery, publisher ambiguity, consumer redelivery, idempotency.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue/node metrics, resource alarms, Management và Prometheus.

## 33. Ghi nhớ

**Một ứng dụng, nhiều môi trường, nhưng chỉ một hợp đồng nghiệp vụ.** Hãy giữ code Spring Boot chung, dùng `application.yml` cho chính sách ổn định và profile `local/test/staging/prod` cho kết nối/topology/capacity. Externalized configuration qua environment, Secret/configtree và SSL bundles giúp deploy cùng JAR vào nhiều nơi mà không nhúng password hoặc endpoint production trong source.

**Trước hết phải chọn đúng giao thức.** Trong Spring Boot 4.x, `spring.rabbitmq.*` là cấu hình **RabbitMQ AMQP 0-9.1** dùng `RabbitTemplate`/`@RabbitListener`; `spring.amqp.rabbitmq.*` thuộc AMQP 1.0. `addresses` bỏ qua `host/port`; vhost và TLS phải phù hợp broker. Khi app chạy trong container, `localhost` không tự trỏ tới RabbitMQ Service của Docker/Kubernetes.

**Reliability không đến từ một YAML flag.** Publisher cần correlated confirms, returns, mandatory publishing, outbox và retry cùng event ID khi kết quả UNKNOWN; consumer cần ACK sau transaction idempotent hoặc AUTO/error handler đúng hợp đồng. `prefetch`/concurrency phải tính trên cả fleet, còn DLX/failed queue, queue type, binding, permissions và quorum availability phải được provision/kiểm chứng thực sự.

**Production topology cần được quản lý thay vì tự sửa mù.** Dùng custom `app.messaging.topology.auto-declare`/`spring.rabbitmq.dynamic` đúng phạm vi để local/test khai báo thuận tiện, staging/prod thường pre-provision bằng IaC và validation. Kiểm tra readiness theo business path, không biến RabbitMQ outage thành liveness restart storm.

Chỉ coi cấu hình theo môi trường đạt yêu cầu khi **endpoint, vhost, TLS, quyền, topology, publisher confirms/returns, consumer ACK, retry/DLX, monitoring và test rollback** đều có bằng chứng. Một log “RabbitMQ connected” hoặc health UP chưa đủ để khẳng định message đã được định tuyến, lưu và xử lý nghiệp vụ an toàn.
