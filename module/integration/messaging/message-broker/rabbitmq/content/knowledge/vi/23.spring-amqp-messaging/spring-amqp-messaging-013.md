# Điều khiển khởi động, tạm dừng và dừng listener container

Một hệ thống đặt hàng dùng Spring Boot và RabbitMQ có thể cần **tạm ngừng tiếp nhận các thông điệp mới** trong khi cơ sở dữ liệu đang bảo trì, **chỉ bắt đầu consumer** sau khi kiểm tra dependency hoặc **dừng các listener có trật tự** trước khi pod Kubernetes bị thu hồi. Nếu chỉ gọi `Thread.sleep()` trong `@RabbitListener`, khóa một thread worker hoặc xóa queue để “tạm dừng”, ứng dụng có thể tiếp tục giữ hàng trăm message chưa ACK, khiến backlog tăng, gây duplicate khi restart hoặc làm mất công việc nghiệp vụ.

Spring AMQP cung cấp **listener container** để quản lý kết nối/channel, đăng ký consumer, dispatch messages, ACK/NACK, concurrency, retry và lifecycle. Thay vì điều khiển vòng lặp `basicConsume` bằng tay, ứng dụng có thể truy cập `RabbitListenerEndpointRegistry`, dùng `start()` và `stop()` đúng mức listener, điều phối qua `SmartLifecycle` và lựa chọn graceful/force stop phù hợp.

Ví dụ: service `order-projection` xử lý các sự kiện `OrderPaid` từ quorum queue. Khi đội vận hành deploy migration DB, service phải ngừng nhận **delivery mới**, chờ công việc đang chạy commit/ACK, lưu dấu trạng thái đã dừng và chỉ tiếp tục consume sau khi schema mới sẵn sàng. Producer vẫn có thể publish vào queue; **pause listener không phải pause publisher hay pause RabbitMQ broker**. Đối với consumer xử lý theo cơ chế at-least-once, restart có thể khiến message được giao lại; cần idempotency theo `eventId`.

Bài thuộc chương **Gửi nhận với Spring AMQP** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Trong bức tranh xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding và routing, Java/Spring AMQP, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm, bài này tập trung vào **điều khiển thời điểm bắt đầu/tiếp nhận/dừng thông điệp bằng vòng đời listener container**.

> **Phạm vi:** ví dụ dựa trên **Spring AMQP với RabbitMQ AMQP 0-9-1** và Spring Boot, không phải Spring Kafka `pause()/resume()`, không phải native RabbitMQ Stream Protocol hay hành vi của queue trên broker. Các kiểu container và cấu hình thay đổi giữa Spring AMQP releases; khi áp dụng phải chốt phiên bản dự án và kiểm tra [Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html) cùng [Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html) của phiên bản đó. Không thực hiện stop/start trên production nếu chưa có quyền và runbook.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Mô tả vai trò của `@RabbitListener`, `RabbitListenerContainerFactory`, `MessageListenerContainer`, `RabbitListenerEndpointRegistry` và `SmartLifecycle`.
2. Phân biệt **tạo bean**, **khởi tạo listener endpoint**, **start consumer** và **broker giao message**.
3. Điều khiển `autoStartup` ở ba cấp: cấu hình Spring Boot, container factory và `@RabbitListener(autoStartup=...)`.
4. Tìm container theo **listener ID**, start/stop **một listener**, nhiều listeners cùng group hoặc toàn registry.
5. Xây quy trình “**pause nhận công việc mới**” dựa trên `stop()` rồi `start()`, không giả định native pause API vốn không được bảo đảm trong Spring AMQP.
6. Hiểu `stop()` mặc định xử lý các messages đã prefetch, `forceStop` requeue những messages chưa xử lý và `shutdownTimeout`/`forceCloseChannel` khi timeout.
7. So sánh hành vi của `SimpleMessageListenerContainer` (SMLC) và `DirectMessageListenerContainer` (DMLC).
8. Tách **listener stopped**, **application readiness**, **broker queue depth**, **unacked messages** và **business processing completion**.
9. Tổ chức startup theo dependency readiness, manual ACK sau commit, retry/idempotency và graceful shutdown trên Kubernetes.
10. Thiết kế một API vận hành có xác thực/phân quyền, ghi audit, idempotent commands và chống race giữa start/stop.
11. Viết integration tests kiểm tra không nhận deliveries mới khi stopped, redelivery an toàn, không mất business event và có thể resume sau sự cố.

## 2. Listener container làm những việc gì?

Khi viết:

```java
@RabbitListener(queues = "orders.events.main")
public void onOrderPaid(String json) {
    // Business processing.
}
```

Ứng dụng không tự gọi `Channel.basicConsume` trong method này. Spring AMQP tạo listener endpoint, dùng **container factory** để xây `MessageListenerContainer` và đăng ký với registry. Container chịu trách nhiệm kết nối tới RabbitMQ, khởi tạo consumers, nhận deliveries, dispatch đến method, xử lý ACK/reject và recovery theo cấu hình.

```mermaid
flowchart LR
    BOOT["ApplicationContext / Spring Boot"] --> REG["RabbitListenerEndpointRegistry"]
    ANN["@RabbitListener(id=...)"] --> REG
    FACT["RabbitListenerContainerFactory"] --> REG
    REG --> SMLC["MessageListenerContainer (SMLC/DMLC)"]
    SMLC --> CH["AMQP Connection + Channel + basicConsume"]
    CH --> Q[("orders.events.main / RabbitMQ queue")]
    Q --> HANDLER["Business handler: DB commit then ACK"]
```

### Thuật ngữ quan trọng

| Thành phần | Vai trò | Không đồng nghĩa |
| --- | --- | --- |
| `@RabbitListener` | Khai báo listener endpoint; `id` định danh container | Không phải một worker thread |
| `RabbitListenerContainerFactory` | Tạo container và cấu hình mặc định | Không phải instance đang consume |
| `SimpleMessageListenerContainer` | Container xử lý thông qua listener consumer threads / work queue nội bộ | Không phải RabbitMQ queue |
| `DirectMessageListenerContainer` | Container gọi listener trực tiếp hơn trên client consumer threads | Không giống SMLC về concurrency/cấu hình |
| `RabbitListenerEndpointRegistry` | Quản lý containers tạo từ annotation; tra ID, start/stop nhóm | Không phải broker-side registry |
| `SmartLifecycle` | Spring lifecycle contract: `isAutoStartup`, `getPhase`, `start/stop` | Không phải “message ACK” |
| `Consumer tag` | Broker nhận biết một basic.consume subscription | Không phải listener ID trong Java |
| `Delivery tag` | Định danh delivery theo AMQP channel để ACK/NACK | Không hợp lệ khi mang sang channel mới |

Một container có thể tạo **nhiều consumers** theo `concurrency`, và một pod có **nhiều listener containers**. Khi nói “dừng listener X”, cần biết bạn đang dừng **một endpoint ID trong một JVM**, không phải mọi consumers ở mọi replicas/pods.

### Vòng đời logic

```mermaid
stateDiagram-v2
    [*] --> REGISTERED: @RabbitListener detected
    REGISTERED --> STOPPED: autoStartup=false
    REGISTERED --> STARTING: autoStartup=true
    STOPPED --> STARTING: start()
    STARTING --> RUNNING: Consumers registered / active
    RUNNING --> STOPPING: stop()
    STOPPING --> STOPPED: Drain/cancel complete
    RUNNING --> RECOVERING: Connection or broker failure
    RECOVERING --> RUNNING: Reconnect + consumers recovered
    RECOVERING --> STOPPING: Operator requests stop
    STOPPED --> [*]: ApplicationContext closes
```

Sơ đồ là **mô hình suy luận**, không phải enum `State` chính thức của Spring AMQP. `isRunning()` biểu thị container đã được start ở mức lifecycle, **không chứng minh consumer đã subscribe được queue hoặc broker đang sẵn sàng**. Có thể container ở trạng thái running nhưng vẫn đang thử recovery hoặc queue bị thiếu.

## 3. Hai thao tác “tạm dừng” dễ nhầm

Trong bối cảnh Spring Kafka, nhiều người quen gọi `container.pause()` và `container.resume()`. **Không sao chép trực tiếp hai method đó vào ví dụ Spring AMQP** khi không có API tương ứng trên `MessageListenerContainer` của release sử dụng.

Với RabbitMQ AMQP 0-9-1, cách **chung và có tài liệu** để ngưng nhận công việc mới ở một listener:

1. Xác định container ID đúng.
2. Gọi `container.stop()`; container hủy consumer subscription (`basic.cancel`), đợi xử lý in-flight theo policy.
3. Giữ application process vẫn sống, producer/broker vẫn hoạt động.
4. Khi điều kiện phục hồi đạt, gọi `container.start()` để đăng ký consumer mới.

| Cách nói | Thao tác kỹ thuật | Còn nhận deliveries mới? | Còn data trong queue? |
| --- | --- | --- | --- |
| **Pause consumption** trong runbook này | `stop()` một container, sau đó `start()` khi cần | Không khi stop hoàn tất; có thể còn in-flight trong lúc stop | Có, theo queue retention/TTL/overflow |
| **Graceful shutdown** | Dừng listener, chờ drain, sau đó đóng app | Không sau khi container ngừng | Có, trừ TTL/overflow/DLX hoặc các consumers khác |
| **Publisher backpressure** | Điều tiết producer/giới hạn inflight | Consumer có thể vẫn nhận | Tùy broker/producer |
| **Broker pause/maintenance** | Thao tác node/cluster theo RabbitMQ | Có thể ảnh hưởng nhiều apps | Tùy queue/quorum |
| **Application busy-wait** | Handler sleep lâu | Consumer vẫn giữ messages/unacked | Không phải pause thực sự |
| **Readiness DOWN** | Load balancer ngừng route HTTP đến pod | Listener **vẫn có thể consume** | Không đụng queue |

**Pause listener ≠ drain hết queue.** Producer tiếp tục ghi vào queue khi listener stopped; `messages_ready` có thể tăng. Nếu queue có TTL, max-length/overflow hay delivery limit, backlog tăng đủ lâu có thể **hết hạn/được dead-letter/drop**. Cần monitor và capacity plan cho khoảng pause.

## 4. `SmartLifecycle` và thứ tự khởi động/dừng

`MessageListenerContainer` là một thành phần lifecycle có `start()`, `stop()`, `isRunning()`, `isAutoStartup()` và `getPhase()`. Spring gọi các hook này theo vòng đời `ApplicationContext`:

- Khi context được refresh, **auto-startup containers** thường được start theo thứ tự phase.
- `autoStartup=false` giữ consumer **không tự start** tại bootstrap; ứng dụng có thể gọi `start()` sau khi đủ dependency.
- Spring shutdown theo **thứ tự phase ngược** so với startup: phase thấp start sớm hơn và stop muộn hơn.
- `stop(Runnable callback)` của `SmartLifecycle` cho phép Spring biết khi stop hoàn tất, thay vì giả định mọi xử lý dừng là tức thời.
- Gọi `registry.start()`/`registry.stop()` tác động tới **những containers do registry quản lý**, không phải tự động toàn bộ background jobs trong app.

### Phase và phụ thuộc tài nguyên

Giả sử consumer phải có DB sẵn sàng trước khi chạy, và cần dừng nhận messages **trước** khi DB connection pool bị đóng. Vì phase lớn start **sau**, stop **trước**, thường đặt listener phase **lớn hơn** phase của resource mà nó cần. Nhưng DB pool thường là bean không implement `SmartLifecycle` nên cần kiểm tra thứ tự shutdown thực tế, không coi phase của listener là ràng buộc toàn bộ DB lifecycle.

```text
Startup:
  Spring beans created
    -> database/schema/outbox ready
    -> listener.start()
    -> basic.consume registered
    -> messages dispatched

Shutdown:
  ingress/readiness disabled
    -> listener.stop() and drain
    -> in-flight business commits/ACKs
    -> DB and connection resources close
```

**Không dùng `@PostConstruct` để ép start mọi listener trước khi application context đã hoàn tất**. Để tránh các race initialization/connection, dùng lifecycle/ready events và readiness predicate có kiểm soát.

## 5. Điều khiển auto-startup ở mức Spring Boot properties

Spring Boot AMQP 0-9-1 auto-configure listener factory và cung cấp các thuộc tính:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        auto-startup: false
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

Với cấu hình trên, **các listeners sử dụng auto-configured SimpleRabbitListenerContainerFactory** thường **không tự start khi ứng dụng boot**, trừ khi bị override bởi annotation hoặc custom factory. Container vẫn được tạo/đăng ký; có thể gọi `start()` về sau.

Nếu chọn direct listener container:

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        auto-startup: false
        acknowledge-mode: manual
        prefetch: 10
        consumers-per-queue: 2
```

Đây là **hai nhóm properties khác nhau**. Đặt `spring.rabbitmq.listener.simple.auto-startup=false` trong khi app đang dùng factory `direct` **không phải bằng chứng** mọi DMLC đã dừng. Đối chiếu [Spring Boot Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/) của major version đang dùng.

### Global default khác override trên từng listener

```java
@RabbitListener(
    id = "orders-projection",
    queues = "orders.events.main",
    autoStartup = "false")
public void onOrderEvent(String body) {
    // Listener này yêu cầu manual startup,
    // không phụ thuộc auto-startup default của factory.
}
```

Tham số `autoStartup` của annotation là **String**, hỗ trợ literal/property placeholders; phải dùng `"false"`, **không** là boolean Java `false`. Có thể để `autoStartup = "${app.messaging.listeners.orders.auto-start:false}"` để deployment quyết định.

### Lưu ý đặc biệt với multi-profile

```yaml
# application.yml
app:
  messaging:
    listeners:
      orders:
        auto-start: false

# application-local.yml (mẫu trong file riêng)
app:
  messaging:
    listeners:
      orders:
        auto-start: true
```

Thuộc tính `app.messaging.*` là custom configuration của ứng dụng, **không tự cấu hình Spring listener** nếu không có `@RabbitListener(autoStartup="${...}")` hoặc factory tương ứng. Đồng thời profile active/OS environment có thể override các giá trị YAML; kiểm tra effective configuration trước khi kết luận.

## 6. Dùng listener ID ổn định để điều khiển đúng container

Nên đặt `id` một cách có chủ ý:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListeners {
    @RabbitListener(
        id = "orders-projection",
        queues = "orders.events.main",
        autoStartup = "false",
        ackMode = "MANUAL")
    public void projection(
            org.springframework.amqp.core.Message message,
            com.rabbitmq.client.Channel channel)
            throws java.io.IOException {
        // Business logic + ACK after commit, xem mục sau.
    }

    @RabbitListener(
        id = "orders-notification",
        queues = "orders.notifications",
        autoStartup = "true")
    public void notification(String body) {
        // Independent listener lifecycle.
    }
}
```

Lúc này có thể start riêng `orders-projection` mà **không tác động `orders-notification`**. ID này là **định danh container trong một JVM**, không phải RabbitMQ queue name, consumer tag hay cluster-wide ID. Nếu một deployment chạy 5 pods thì có thể có **5 containers cùng ID ở 5 JVM độc lập**.

### Vì sao không để ID tự sinh?

Spring có thể tạo ID khi annotation không khai báo. ID tự sinh không tốt cho runbook vì khó biết nó có ổn định qua refactor/redeploy không. Hãy đặt `id` rõ ràng, có convention và dùng `registry.getListenerContainerIds()` để inspect.

### Registry khác bean do bạn tự tạo

Các containers được tạo từ `@RabbitListener` **thường không là Spring beans độc lập để `@Autowired SimpleMessageListenerContainer` trực tiếp**. Chúng do `RabbitListenerEndpointRegistry` quản lý. Ngược lại, nếu bạn tự khai báo `@Bean SimpleMessageListenerContainer`, nó là bean và có lifecycle riêng. Phải chọn đúng đường quản lý; **không gọi `registry.getListenerContainer(id)` rồi coi null là broker lỗi** nếu listener thực tế là một standalone bean.

## 7. `RabbitListenerEndpointRegistry`: tìm, start và stop theo ID

Đây là API trung tâm để quản lý các containers được tạo bởi annotation. Các phương thức tiêu biểu:

| API | Tác dụng | Lưu ý |
| --- | --- | --- |
| `getListenerContainer(String id)` | Lấy container hoặc `null` | ID là `@RabbitListener.id`; null có thể do cấu hình/annotation khác |
| `getListenerContainerIds()` | Liệt kê những IDs đã đăng ký | Dùng trong startup diagnostics và allowlist |
| `getListenerContainers()` | Collection containers do registry quản lý | Không chứa tất cả manually declared `@Bean` containers |
| `registry.start()` | Start những containers do registry quản lý theo lifecycle | Có thể mở nhiều consumers, tránh gọi bừa ở production |
| `registry.stop()` | Stop những containers do registry quản lý | Tác động rộng; có thể làm nhiều queues cùng backlog |
| `registry.stop(Runnable)` | Stop toàn registry và callback khi complete | Dùng trong shutdown orchestration có timeout |
| `container.start()` | Start một container | Không phải publish/resume queue trên broker |
| `container.stop()` | Yêu cầu stop một container | Có thể cần đợi in-flight/drain |
| `container.stop(Runnable)` | Stop rồi báo callback | Không dùng callback để bỏ qua kiểm tra business |
| `container.isRunning()` | Trạng thái lifecycle container | Không thay được broker health/consumer count |

**Không dùng `ApplicationContext.getBean("orders-projection")` để tìm container annotation.** Bean annotation handler có thể có tên khác; container được registry quản lý bằng listener ID.

### Java: service điều khiển với allowlist

```java
package example.messaging;

import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Service;

import java.util.Set;
import java.util.concurrent.CompletableFuture;

@Service
public final class ListenerLifecycleService {
    private static final Set<String> MANAGED_IDS =
            Set.of("orders-projection", "orders-notification");

    private final RabbitListenerEndpointRegistry registry;

    public ListenerLifecycleService(
            RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    private MessageListenerContainer requireContainer(String id) {
        if (!MANAGED_IDS.contains(id)) {
            throw new IllegalArgumentException(
                    "Listener not allowed for management: " + id);
        }
        MessageListenerContainer container =
                registry.getListenerContainer(id);
        if (container == null) {
            throw new IllegalStateException(
                    "No registered listener with id: " + id);
        }
        return container;
    }

    public Set<String> registeredIds() {
        return registry.getListenerContainerIds();
    }

    public boolean isRunning(String id) {
        return requireContainer(id).isRunning();
    }

    public void start(String id) {
        MessageListenerContainer container = requireContainer(id);
        if (!container.isRunning()) {
            container.start();
        }
    }

    public CompletableFuture<Void> stop(String id) {
        MessageListenerContainer container = requireContainer(id);
        CompletableFuture<Void> stopped = new CompletableFuture<>();
        if (!container.isRunning()) {
            stopped.complete(null);
        } else {
            try {
                container.stop(() -> stopped.complete(null));
            } catch (RuntimeException e) {
                stopped.completeExceptionally(e);
            }
        }
        return stopped;
    }
}
```

**Phạm vi của mã này:** giải thích cách dùng API, có allowlist và xử lý callback. Đây **chưa phải bộ điều phối production hoàn chỉnh**: nếu hai luồng đồng thời gọi `stop` rồi `start`, vẫn có race giữa STOPPING và STARTING; `isRunning()` không đủ làm distributed lock. Production cần serialize commands **theo listener ID**, duy trì desired state có owner, timeout/status `STOPPING` và audit. Mẫu điều phối trạng thái được trình bày ở phần sau.

### Không đợi `stop()` trên thread đang xử lý message

Nếu trong `@RabbitListener` phát hiện dependency lỗi rồi trực tiếp gọi `registry.getListenerContainer(...).stop()` trên chính consumer thread, bạn có thể tự đợi việc xử lý mà thread hiện tại chưa kết thúc, sinh delay/deadlock/timeout. Với `ListenerContainerIdleEvent`, tài liệu Spring AMQP cũng khuyến nghị **không gọi `stop()` ngay trên event/listener thread**; hãy chuyển yêu cầu sang executor/supervisor quản lý lifecycle.

```java
// Phác thảo ý tưởng — từ listener chỉ gửi tín hiệu:
if (databaseCircuitBreaker.isOpen()) {
    lifecycleSupervisor.requestPause("orders-projection");
    // Supervisor thực thi stop ngoài callback thread.
}
```

Hai tên `databaseCircuitBreaker` và `lifecycleSupervisor` là **thành phần ứng dụng cần triển khai**, không phải Spring AMQP built-ins. Không sao chép snippet này như một class compile độc lập.

## 8. Khi `start()` được gọi, thực tế xảy ra điều gì?

Một `container.start()` thường dẫn tới:

1. Container kiểm tra lifecycle state/queue configuration.
2. Mượn hoặc tạo AMQP connection/channel qua `CachingConnectionFactory`.
3. Khai báo/kiểm tra queue theo cách container/RabbitAdmin được cấu hình.
4. Gửi `basic.qos` nếu có prefetch và đăng ký `basic.consume`.
5. Broker bắt đầu dispatch deliveries cho active consumers (tuân theo prefetch và những consumers khác).
6. Container chuyển message tới listener callback.

Những bước trên **không bảo đảm thành công ngay** nếu broker down, credentials sai, queue chưa tạo, queue mất quorum hoặc network partition. Spring AMQP có recovery/consumer restart logic cho một số lỗi; nếu thiếu queue hoặc mismatch declaration, có thể fail/retry/stop tùy flags như `missingQueuesFatal` và release.

### Ba trạng thái cần đo riêng

```text
Container.isRunning():  true
RabbitMQ queue consumers:  0
Business records processed:  0

=> Container "running" nhưng chưa chắc có consumer active.
   Kiểm tra broker connection/auth/queue availability và logs.
```

Để xác nhận listener **thực sự sẵn sàng**, cần quan sát container lifecycle, số consumer active trên RabbitMQ, health của queue/vhost và một synthetic event nếu business cho phép. Đừng dùng `isRunning()` là duy nhất một readiness predicate.

### Start trong cùng JVM hay cả deployment?

Nếu có bốn pods A/B/C/D dùng cùng `@RabbitListener(id="orders-projection")`:

- Gọi `start("orders-projection")` trên pod A **chỉ start container của A**.
- Pods B/C/D có trạng thái độc lập.
- Kubernetes Service không chuyển lifecycle command đến mọi replicas.
- Broker vẫn có thể giao message cho consumers B/C/D khi A đang stopped.

Muốn **pause cả fleet**, cần điều phối tập trung: một desired-state flag trong control plane/DB/config có version, broadcast/event hoặc rollout toàn deployment, sau đó **xác nhận từng pod** đã dừng consumers trước khi chạy migration. Với Single Active Consumer, dừng active consumer ở một pod có thể khiến consumer khác trong fleet nhận quyền; **không coi stop một SAC pod là pause toàn queue**.

## 9. `stop()` mặc định: cancel consumer rồi xử lý prefetched messages

Theo Spring AMQP Container Management, mặc định khi stop một container, Spring hủy consumer và **xử lý các messages đã prefetch trước khi dừng hẳn** (trong giới hạn shutdown logic/timeout). Điều đó khác với hành động “stop tức thời, không xử lý thêm message nào”.

Giả sử:

```text
Listener: orders-projection
prefetch = 10
concurrency = 2
broker đã gửi tới pod:
  Consumer #1 giữ 6 deliveries (1 đang xử lý)
  Consumer #2 giữ 8 deliveries (1 đang xử lý)

Operator gọi stop():
  -> yêu cầu hủy subscription
  -> không nhận thêm deliveries sau cancel hoàn tất
  -> những deliveries đã prefetched có thể tiếp tục chạy
  -> callback hoàn tất khi container đã dừng
```

Với `prefetch=10` và 2 consumers, một pod có thể đã nhận đến khoảng **20 deliveries** chưa ACK. Nếu mỗi message cần 5 giây để commit, shutdown có thể chờ lâu; Spring container có `shutdownTimeout` và policy đóng channel nếu quá hạn.

**Điểm cốt lõi:** `stop()` **không phải** một ACK gộp cho tất cả deliveries, không purge queue và không tự commit database. Với MANUAL ACK, listener vẫn phải `basicAck` **sau khi DB commit**; nếu channel đóng khi ACK chưa đến broker, message có thể được redeliver.

### Khi không có consumers khác

Sau stop complete:

- Queue vẫn tồn tại (nếu durable/quorum và không có chính sách auto-delete khác).
- Producer vẫn publish được nếu exchange/broker/queue hoạt động.
- `messages_ready` có thể tăng vì không còn active consumer.
- TTL, max-length/overflow, dead-letter policy vẫn chạy ở broker; **pause không đóng băng thời gian tồn tại của messages**.

### Nếu có consumers khác

Stop một container không dừng broker routing. Broker có thể chuyển công việc mới cho consumers khác của cùng queue. Điều này **thường tốt cho rolling deployments**, nhưng trái mục tiêu “tạm dừng mọi ghi business DB” nếu còn nhiều consumers sống.

## 10. `forceStop`: dừng nhanh hơn, ưu tiên handoff

Trong Spring AMQP từ các bản 2.4.14/3.0.6 trở đi, `forceStop=true` cho phép container stop **sau khi message đang xử lý hiện tại hoàn thành**, các messages đã prefetch nhưng chưa xử lý được **requeue** thay vì bắt container drain tất cả. Nó hữu ích với **Single Active Consumer** và consumer exclusive để chuyển quyền nhanh hơn.

| Chế độ | Hành vi chính | Khi nên cân nhắc |
| --- | --- | --- |
| `forceStop=false` (mặc định) | Cancel rồi tiếp tục xử lý prefetched deliveries | Muốn xử lý nốt công việc đã nhận trong giới hạn shutdown |
| `forceStop=true` | Stop sau record hiện hành, requeue prefetched chưa xử lý | Cần bàn giao consumer nhanh; SAC/exclusive, rolling restart |
| `shutdownTimeout` hết hạn | Tùy `forceCloseChannel`: có thể đóng channel khiến unacked requeue | Bắt buộc ghi nhận timeout/duplicate risk |

**Không hiểu `forceStop=true` là “abort DB transaction hiện tại”.** Message đang xử lý có thể vẫn cần kết thúc; nếu handler không cooperative hoặc mất thời gian quá lâu, shutdown timeout/force channel close có thể tạo redelivery và **business side effect bị lặp** nếu thiếu idempotency.

### Config container factory để bật forceStop có kiểm soát

```java
package example.messaging;

import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderListenerFactoryConfig {

    @Bean
    SimpleRabbitListenerContainerFactory
    handoffRabbitListenerContainerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(
                org.springframework.amqp.core.AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(1);
        factory.setContainerCustomizer(container -> {
            container.setForceStop(true);
            container.setShutdownTimeout(15_000L);
            container.setForceCloseChannel(true);
        });
        return factory;
    }
}
```

Áp dụng cho listener chỉ định:

```java
@RabbitListener(
    id = "orders-exclusive",
    queues = "orders.exclusive.main",
    containerFactory = "handoffRabbitListenerContainerFactory",
    autoStartup = "false",
    ackMode = "MANUAL")
public void exclusiveOrderHandler(
        org.springframework.amqp.core.Message message,
        com.rabbitmq.client.Channel channel)
        throws java.io.IOException {
    // Business idempotency + ACK after commit.
}
```

Giá trị `15_000L` là thời gian mẫu, **không phải default hoặc khuyến nghị chung**. Khi ứng dụng có transactions kéo dài 2 phút, timeout 15 giây rất có thể đóng channel trước khi worker commit/ACK. Phải đặt theo SLO, chiến lược cancellation, DB transaction timeout và Kubernetes termination grace.

### Kiểm tra đúng phiên bản

`setForceStop(...)` là API của các container Spring AMQP có hỗ trợ tính năng; verify từ Spring AMQP release đang chạy. Đừng đưa `spring.rabbitmq.listener.simple.force-stop=true` vào YAML rồi cho rằng Boot chắc chắn bind (không phải mọi container property đều có khóa auto-config tương ứng).

## 11. `shutdownTimeout` và `forceCloseChannel`: điểm kết thúc thực sự

`shutdownTimeout` quyết định **thời gian chờ các consumers/workers xử lý trước khi quá trình stop hết hạn**. Tài liệu Spring AMQP thường nêu mặc định 5 giây (kiểm tra release chính xác). Nếu consumer không hoàn tất trong timeout và `forceCloseChannel=true`, container có thể đóng channel; AMQP broker **requeue deliveries chưa ACK** khi channel/connection đóng.

### Timeline có ACK sau commit

```mermaid
sequenceDiagram
    participant OP as Lifecycle supervisor
    participant LC as Listener container
    participant W as Business handler
    participant DB as Database
    participant Q as RabbitMQ queue
    OP->>LC: stop() / stop(callback)
    LC->>Q: Cancel consumer
    Note over LC,W: In-flight / prefetched messages are considered
    W->>DB: COMMIT business transaction
    DB-->>W: Committed
    W->>Q: basicAck(deliveryTag)
    LC-->>OP: Stop callback after completion
```

Nếu DB commit thành công nhưng ACK bị mất khi channel đóng:

```text
T1: E99 được deliver
T2: Handler COMMIT vào DB
T3: Container stop timeout/connection đóng
T4: basicAck chưa được broker ghi nhận (UNKNOWN)
T5: E99 có thể được redeliver tới consumer khác
T6: Consumer mới check processed_events(E99) → no-op → ACK
```

**At-least-once delivery** nghĩa là stop/start không nên được dùng như cơ chế “exactly-once”. Một consumer có unique `eventId` trong DB cùng business effect transaction sẽ làm duplicate deliveries **không tạo duplicate effects**.

### Cửa sổ không thể chứng minh đã drain bằng mỗi `isRunning=false`

Ngay cả khi container đã STOPPED, một task async mà listener đã submit rồi return có thể **vẫn chạy ngoài container**. Nếu listener ACK tự động khi method return, bạn có thể có message ACK xong nhưng công việc DB chưa commit. **Không sử dụng `CompletableFuture.runAsync(...)` fire-and-forget trong listener** trừ khi đã có hợp đồng async return/ack và một durable work handoff.

## 12. SMLC và DMLC: lifecycle cùng mục tiêu, cơ chế khác

Spring AMQP có ít nhất hai container AMQP 0-9-1 thông dụng:

| Đặc điểm | SMLC | DMLC |
| --- | --- | --- |
| Kiểu lớp | `SimpleMessageListenerContainer` | `DirectMessageListenerContainer` |
| Dispatch | Client thread nhận rồi consumer/invoker threads của container | Listener được gọi trực tiếp hơn từ Rabbit Java Client dispatch threads |
| Concurrency | `concurrentConsumers`/`maxConcurrentConsumers`, có adaptive scale | `consumersPerQueue`, không cùng cơ chế auto-scale SMLC |
| Đổi queues lúc runtime | Thường restart các consumers của container | Có thể thêm/bớt queue hiệu quả hơn, unaffected consumers ít bị gián đoạn |
| stop/start | Qua `MessageListenerContainer`/`SmartLifecycle` | Cùng lifecycle contract |
| Shutdown handling | `shutdownTimeout`, `forceStop` nếu release hỗ trợ | Các cờ tương ứng cần kiểm tra release |
| Consumer threads | Cần task executor đủ threads | Cần Rabbit client executor đủ năng lực |
| Runtime tradeoff | Phù hợp nhiều ứng dụng Spring Boot phổ biến | Phù hợp kiểm soát queue dynamic và latency path |

Đối với cả hai, **không chạy blocking stop trên consumer callback/idle event thread**. Với DMLC, điều này càng dễ ảnh hưởng Rabbit Java Client dispatch threads và consumers khác dùng chung connection.

### Chọn qua Spring Boot

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        auto-startup: false
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

Hoặc:

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        auto-startup: false
        prefetch: 10
        consumers-per-queue: 2
```

**Đừng cấu hình đồng thời `simple.concurrency` và mong nó thay `direct.consumers-per-queue`.** Những properties nào được bind phụ thuộc container factory được tạo/tham chiếu thực tế và Spring Boot major version.

## 13. Start có điều kiện khi dependency thực sự sẵn sàng

Một trường hợp hợp lệ của `autoStartup=false` là consumer chỉ được start sau khi:

- DB migration mới đã hoàn tất.
- Consumer đã có quyền vào đúng vhost/queue.
- Đọc được schema/config version cần thiết.
- Idempotency ledger và downstream dependencies sẵn sàng.
- Ứng dụng không đang ở maintenance mode, circuit breaker được phép nhận work.

**Tránh start listener trong `@PostConstruct`** khi nhiều beans/connection chưa dựng xong. Có thể điều phối từ `ApplicationReadyEvent` hoặc một startup supervisor có thể được gọi sau khi đã qua health checks.

### Ví dụ start một listener sau `ApplicationReadyEvent`

```java
package example.messaging;

import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public final class OrderListenerStartupGate {

    private final ListenerLifecycleService lifecycle;
    private final ConsumerPrerequisites prerequisites;

    public OrderListenerStartupGate(
            ListenerLifecycleService lifecycle,
            ConsumerPrerequisites prerequisites) {
        this.lifecycle = lifecycle;
        this.prerequisites = prerequisites;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void afterApplicationReady() {
        // Đọc DB/schema & dependencies, không phải "sleep(30000)".
        if (!prerequisites.safeToConsumeOrders()) {
            // Giữ STOPPED và đánh dấu business readiness phù hợp.
            return;
        }
        lifecycle.start("orders-projection");
    }

    public interface ConsumerPrerequisites {
        boolean safeToConsumeOrders();
    }
}
```

`ConsumerPrerequisites` là interface ứng dụng cần implement; giá trị `true` phải dựa trên checks có thật. Mẫu trên **chỉ kiểm tra một lần**, vì vậy nếu DB chưa ready tại thời điểm event, listener có thể đứng yên mãi; production cần **supervisor retry có backoff/jitter hoặc một lệnh start có kiểm soát**. Nếu start có thể chặn lâu, không chạy việc blocking trên startup event thread; dùng executor được quản lý và theo dõi status.

### Một bẫy: startup check qua connection không kiểm chứng business

Thấy `rabbitHealth=UP` không chứng minh DB migration đã xong hay queue có đúng schema version. Readiness nên kết hợp queue topology, target DB và business invariants. Không nên dùng một lệnh `getListenerContainer(id).isRunning()` như bằng chứng consumer đã sẵn sàng cho mọi message versions.

### Không tự restart listener khi operator đang pause

Nếu supervisor định kỳ thấy `isRunning()==false` rồi gọi `start()` vô điều kiện, nó sẽ **vô hiệu hóa lệnh pause của operator**. Duy trì **desired state**:

```text
desiredState(orders-projection) = PAUSED
actualState                    = STOPPED
=> Không tự start.

desiredState(orders-projection) = RUNNING
actualState                    = STOPPED
prerequisites                 = READY
=> Supervisor có thể start.
```

Desired state phải có owner, audit và persistence phù hợp để tránh pod restart khôi phục sai hành vi. Local variable volatile chỉ giúp **một JVM**, không đủ cho fleet multi-pod.

## 14. Dừng toàn registry, một group hay một ID?

`RabbitListenerEndpointRegistry` có thể dừng toàn bộ annotation listeners:

```java
// Gọi từ orchestration layer đã được phép, KHÔNG từ callback.
registry.stop();   // ảnh hưởng tất cả containers thuộc registry này
registry.start();  // gọi lại lifecycle start theo semantics registry
```

Nhưng trong microservice có nhiều queue, dừng tất cả có thể làm cả notification, audit và order processing ngừng cùng lúc. Ưu tiên **chọn một ID**, hoặc một group đã xác định.

### Group trong `@RabbitListener`

```java
@RabbitListener(
    id = "orders-created",
    group = "ordersListeners",
    queues = "orders.created.queue",
    autoStartup = "false")
public void onCreated(String body) {
    // ...
}

@RabbitListener(
    id = "orders-paid",
    group = "ordersListeners",
    queues = "orders.paid.queue",
    autoStartup = "false")
public void onPaid(String body) {
    // ...
}
```

Với `group="ordersListeners"`, Spring AMQP tạo một bean kiểu `Collection<MessageListenerContainer>` cho nhóm đó trong `ApplicationContext` (theo tài liệu registry):

```java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

import java.util.Collection;

@Service
public class OrdersGroupLifecycle {
    private final Collection<MessageListenerContainer> containers;

    public OrdersGroupLifecycle(
            @Qualifier("ordersListeners")
            Collection<MessageListenerContainer> containers) {
        this.containers = containers;
    }

    public void startGroup() {
        containers.forEach(MessageListenerContainer::start);
    }

    public void stopGroup() {
        containers.forEach(MessageListenerContainer::stop);
    }
}
```

Điều này **không phải lệnh atomic**: một container có thể stop trước container khác. Khi mục tiêu là migration đòi tất cả dừng, sau mỗi `stop` phải **xác nhận completion và số active consumers**, không chỉ gọi vòng `forEach` rồi bắt đầu migration ngay. Group bean thuộc **một JVM**; không điều phối tất cả pods.

### Group có thể ảnh hưởng thứ tự xử lý nghiệp vụ

Nếu queue created và queue paid được xử lý bởi hai listeners độc lập, stop nhóm rồi resume không tạo một thứ tự toàn cục. Các messages đã prefetched/được ACK hoặc bị requeue có thể đến lại theo thứ tự khác. Business code cần version/sequence gate khi đòi strict per-order ordering.

## 15. Container tạo thủ công là `@Bean`: quản lý qua Bean Lifecycle

Không phải mọi listener đều dùng `@RabbitListener`. Bạn có thể tạo SMLC thủ công:

```java
package example.messaging;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.amqp.rabbit.listener.api.ChannelAwareMessageListener;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ManualContainerConfig {

    @Bean
    SimpleMessageListenerContainer invoiceListenerContainer(
            ConnectionFactory connectionFactory,
            InvoiceHandler invoiceHandler) {
        SimpleMessageListenerContainer container =
                new SimpleMessageListenerContainer(connectionFactory);
        container.setQueueNames("invoices.created.queue");
        container.setConcurrentConsumers(1);
        container.setPrefetchCount(5);
        container.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        container.setAutoStartup(false);
        container.setMessageListener(
                (ChannelAwareMessageListener) (message, channel) -> {
                    invoiceHandler.applyCommitted(message);
                    channel.basicAck(
                            message.getMessageProperties()
                                    .getDeliveryTag(),
                            false);
                });
        return container;
    }

    public interface InvoiceHandler {
        void applyCommitted(
                org.springframework.amqp.core.Message message)
                throws Exception;
    }
}
```

Trong cách này, `invoiceListenerContainer` là **Spring Bean**. Có thể inject chính bean để `start()`/`stop()`; **không mặc nhiên xuất hiện trong `RabbitListenerEndpointRegistry`**. Nếu hệ thống có cả hai loại container, runbook phải ghi cụ thể owner/lookup path. Đừng đăng ký container bean thủ công lại với registry bằng cùng listener ID để tránh double consume.

### Vì sao `@Bean` cũng là lifecycle component?

Spring context gọi `SmartLifecycle` callbacks trên beans hỗ trợ lifecycle. `setAutoStartup(false)` giữ container ở trạng thái stopped sau init; nếu muốn start thủ công:

```java
@Service
public class InvoiceLifecycle {
    private final SimpleMessageListenerContainer invoices;

    public InvoiceLifecycle(
            @org.springframework.beans.factory.annotation.Qualifier(
                "invoiceListenerContainer")
            SimpleMessageListenerContainer invoices) {
        this.invoices = invoices;
    }

    public void start() {
        invoices.start();
    }

    public void stop() {
        invoices.stop();
    }
}
```

**Cần giới hạn quyền gọi các method này**: chúng thay đổi năng lực xử lý nghiệp vụ và có thể khiến queue backlog tăng. Dừng container đã running trong production không phải một thao tác đọc dữ liệu vô hại.

## 16. Thiết kế một “pause” nghiệp vụ có thể kiểm tra được

Giả sử DB cần schema migration 2 phút và queue có retention đủ dài. Quy trình:

1. **Đóng cổng nhận thêm work** ở tất cả pods bằng desired state `PAUSED`.
2. Supervisor gửi `stop()` tới đúng listener IDs trên từng pod.
3. Đợi callback/stop complete và kiểm tra RabbitMQ consumer count của queue.
4. Đợi các transactions và async tasks còn lại commit hoặc chuyển sang durable handoff.
5. Kiểm tra queue `messages_unacknowledged` không còn work do fleet đang dừng giữ, theo contract.
6. Thực hiện migration/maintenance.
7. Xác minh new schema, DB health, compatibility và không có poison messages.
8. Đổi desired state sang `RUNNING` và start listeners lần lượt hoặc theo rollout.
9. Theo dõi backlog drain, p95/p99 processing, DB pool và DLQ.
10. Kết thúc khi business outcomes đã đối soát.

### Sơ đồ từ pause tới resume

```mermaid
sequenceDiagram
    participant OP as Operator / control plane
    participant A as Pod A listener supervisor
    participant B as Pod B listener supervisor
    participant Q as RabbitMQ queue
    participant DB as Database
    OP->>A: desired=PAUSED
    OP->>B: desired=PAUSED
    A->>Q: basic.cancel consumers
    B->>Q: basic.cancel consumers
    A->>DB: finish/commit in-flight
    B->>DB: finish/commit in-flight
    A-->>OP: stopped + drained
    B-->>OP: stopped + drained
    OP->>DB: schema migration
    DB-->>OP: ready
    OP->>A: desired=RUNNING
    OP->>B: desired=RUNNING
    A->>Q: basic.consume
    B->>Q: basic.consume
    Q-->>A: new delivery
    Q-->>B: new delivery
```

Trong các hệ thống có đồng thời **producer ghi trực tiếp DB** hoặc jobs không thông qua RabbitMQ, chỉ pause listener chưa đủ để khóa schema changes. Cần xem **toàn bộ write paths** và chiến lược backward-compatible migration, không dùng listener pause để giả định mọi service đã ngừng sử dụng DB.

### Khi không thể stop nhanh

Nếu handler đang gửi external payment API hoặc chạy transaction dài:

- Không kill thread sau vài giây rồi coi như rollback side effect.
- Đặt DB/HTTP timeout, cancellation hoặc durable handoff policy rõ ràng.
- Cho đủ `shutdownTimeout` và Kubernetes termination grace phù hợp.
- Nếu broker phải requeue, yêu cầu **idempotency token** ở external side effect.
- Ghi các IDs còn UNKNOWN vào audit/reconciliation để kiểm tra sau resume.

**Pause không phải một distributed transaction hay global barrier tự nhiên.** Bằng chứng có thể cần **stop acknowledgements từ mọi pods + no-active-consumer broker metrics + business in-flight ledger**.

## 17. Security: không phơi API start/stop ra Internet

Điều khiển consumer lifecycle là thao tác có tác động vận hành tương đương “tạm dừng xử lý đơn hàng”. Cần:

- Authentication + authorization dựa trên role/scope `MESSAGING_OPERATOR`.
- Kênh quản trị riêng (internal management plane), TLS/mTLS và network policy.
- Allowlist listener IDs, không cho client tùy ý truyền queue name rồi điều khiển tất cả.
- Audit actor, reason, request ID, old/new desired state, pod/cluster ID, timestamp.
- Chống lệnh start/stop đồng thời bằng serializing per ID hoặc versioned desired state.
- Rate limit thao tác, tránh request storm gây churn consumers/channels.
- Phân biệt **action accepted** với **stop completed**.
- Idempotency: repeated pause khi đã PAUSED là no-op; repeated resume phải an toàn.

### HTTP management interface: chỉ minh họa contract

```text
POST /internal/operations/listeners/orders-projection/pause
  -> 202 Accepted + operationId

GET  /internal/operations/listeners/orders-projection
  -> desiredState=PAUSED
     actualState=STOPPING|STOPPED
     activeConsumers=<measured or unknown>

POST /internal/operations/listeners/orders-projection/resume
  -> 202 Accepted + operationId
```

Đây là **đề xuất contract**, không phải API mà Spring Boot tự tạo. Nếu cần implement bằng `@RestController`, phải dùng Spring Security, `@PreAuthorize` hoặc security filters thực sự; **không gửi endpoint quản trị vào public ingress** rồi chỉ dựa vào tên URL `/internal` để bảo vệ.

### Mẫu tối giản của coordinator bảo vệ race trong một JVM

```java
package example.messaging;

import org.springframework.stereotype.Service;

import java.util.concurrent.CompletableFuture;

@Service
public final class OnePodOrdersControl {
    private final ListenerLifecycleService lifecycle;
    private boolean stopping;
    private boolean desiredRunning;

    public OnePodOrdersControl(ListenerLifecycleService lifecycle) {
        this.lifecycle = lifecycle;
    }

    public synchronized CompletableFuture<Void> pause() {
        desiredRunning = false;
        if (stopping) {
            // Production: return the existing in-flight future,
            // not a new completed one; this is a simplified policy.
            return CompletableFuture.failedFuture(
                    new IllegalStateException("Stop already in progress"));
        }
        stopping = true;
        CompletableFuture<Void> done =
                lifecycle.stop("orders-projection");
        return done.whenComplete((ok, error) -> {
            synchronized (this) {
                stopping = false;
            }
        });
    }

    public synchronized void resume() {
        if (stopping) {
            throw new IllegalStateException("Cannot start while stopping");
        }
        desiredRunning = true;
        lifecycle.start("orders-projection");
    }

    public synchronized boolean isDesiredRunning() {
        return desiredRunning;
    }
}
```

**Giới hạn:** đồng bộ hóa Java `synchronized` chỉ có tác dụng trong **một JVM**, desired state chưa được persist và lỗi stop/start cần được quan sát/khôi phục. Không lấy `desiredRunning=true` từ đoạn code này để tự công bố “listener active” khi broker có thể đang down. Với fleet cần control plane/distributed desired-state reconciliation và operational fencing.

## 18. Graceful shutdown Spring Boot và Kubernetes

Một pod bị xóa trong rolling deployment thường nhận **SIGTERM** trước, rồi **SIGKILL** nếu hết `terminationGracePeriodSeconds`. Spring Boot có thể graceful-shutdown HTTP server và dừng Spring lifecycle beans; Rabbit listener containers cũng cần thời gian để hủy consumers và xử lý/ACK những messages in-flight.

### Cấu hình ví dụ (chỉ mẫu, cần benchmark)

```yaml
# application-prod.yml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 35s
  rabbitmq:
    listener:
      type: simple
      simple:
        auto-startup: true
        acknowledge-mode: manual
        prefetch: 5
        concurrency: 2
```

`server.shutdown=graceful` chủ yếu nói về **HTTP server** trong Spring Boot; nó **không tự hứa** listener đã drain xong. `spring.lifecycle.timeout-per-shutdown-phase` là khoảng thời gian cho mỗi Spring shutdown phase, cần đối chiếu với `shutdownTimeout` nội bộ của container, DB timeout, external API timeout và termination grace của orchestrator.

Fragment Kubernetes:

```yaml
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: orders-service
          image: registry.example.invalid/orders-service:<pinned-tag>
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
```

Đây là **fragment**, không phải Deployment đầy đủ. Các giá trị `35s/60s` cần tính theo SLO và thời gian xử lý thực tế; không cứng hóa thành defaults chung.

### Cách tính ngân sách tắt pod

Đặt:

- `T_route`: thời gian hệ thống điều phối ngừng gửi HTTP traffic vào pod (nếu liên quan).
- `T_cancel`: thời gian container hủy các consumer subscriptions.
- `T_work`: thời gian tối đa xử lý/commit những deliveries đã nhận, theo stop policy.
- `T_close`: thời gian đóng channels, connection và other resources.
- `T_margin`: buffer cho GC/network jitter.

\[
T_{\text{terminationGrace}}
\;>\; T_{\text{route}}+T_{\text{cancel}}+T_{\text{work}}+T_{\text{close}}+T_{\text{margin}}
\]

Đây là **ngân sách worst-case gần đúng**; một số giai đoạn có thể diễn ra đồng thời. Nếu `T_work` là 2 phút mà pod chỉ có 30 giây grace, **không có flag cấu hình nào bảo đảm mọi ACK kịp tới broker**. Cần idempotency, bounded processing hoặc durable handoff; kéo dài grace khi được phép.

### Thứ tự shutdown khuyến nghị

```mermaid
flowchart TD
    S["Kubernetes rollout / SIGTERM"] --> G["Mark pod draining / do not accept new business"]
    G --> STOP["Stop target Rabbit listeners"]
    STOP --> WAIT{"In-flight commits / ACKs completed?"}
    WAIT -->|yes| CLOSE["Close channels + DB / Spring context"]
    WAIT -->|timeout| REQUEUE["Stop policy: close channel; unacked redeliver"]
    REQUEUE --> CLOSE
    CLOSE --> EXIT["Process exits before SIGKILL"]
```

**Readiness=false không dừng Rabbit listeners.** HTTP readiness chỉ giúp Service/Ingress giảm routing HTTP traffic; những `@RabbitListener` vẫn nhận AMQP deliveries cho tới khi container thực sự stop. Ngược lại, listener stop không nhất thiết khiến HTTP service phải readiness=false nếu API có thể ghi durable outbox.

### PreStop và startup race

Kubernetes `preStop` hook có thể hữu ích để báo “draining” trước SIGTERM, nhưng:

- Hook **cũng dùng chung termination grace budget**.
- Không dùng `sleep 30` để thay thế graceful listener drain.
- Một số abnormal failures/force kill không cho hook cơ hội chạy.
- Nên duy trì **application-level graceful shutdown** ngay cả khi có preStop.
- Với readiness check, phân biệt desired PAUSE do operator với temporary DRAIN trong rollout.

### Khi Spring context shutdown

Containers auto-managed bởi Spring sẽ nhận stop theo `SmartLifecycle`. Nếu bạn tự tạo lifecycle supervisor ngoài context hoặc dùng threads unmanaged, phải đảm bảo chúng được dừng và join; không giữ DB transaction chạy sau khi pool đã close.

## 19. Manual ACK sau business commit: chìa khóa an toàn khi stop

Để STOP/START an toàn trong hệ thống xử lý đơn hàng, business method phải có:

1. `eventId` duy nhất và payload immutable.
2. Transaction cập nhật business state và bảng `processed_events` **nguyên tử**.
3. Listener chỉ `basicAck` sau khi transaction đã commit.
4. Nếu ACK thất lạc do stop/reconnect, redelivery sẽ **no-op về business side effect**.
5. Với errors, có retry/backoff/quarantine policy riêng, không requeue nóng vô hạn.

### Ví dụ listener MANUAL

```java
package example.messaging;

import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public final class ManagedOrderProjectionListener {
    private final IdempotentOrderStore store;

    public ManagedOrderProjectionListener(
            IdempotentOrderStore store) {
        this.store = store;
    }

    @RabbitListener(
            id = "orders-projection",
            queues = "${app.messaging.queue}",
            autoStartup = "false",
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();

        // Store phải validate eventId, commit transaction rồi return.
        // Bất kỳ duplicate eventId cùng hash sẽ no-op.
        store.applyCommitted(eventId, message.getBody());

        // ACK riêng ngoài business try/catch:
        // lỗi ACK sau commit => outcome UNKNOWN, không NACK mù.
        channel.basicAck(tag, false);
    }

    public interface IdempotentOrderStore {
        void applyCommitted(String eventId, byte[] body);
    }
}
```

**Đoạn code chưa phải listener production đầy đủ**: `IdempotentOrderStore` cần triển khai, validate schema, phân loại exception và có container error handler phù hợp. Khi store throw, method chưa ACK; container ACK mode/manual error policy và RabbitMQ DLX cần kiểm chứng. Không giả định throw ở MANUAL mode tự đưa message vào DLQ. Code trên minh họa **đường thành công sau commit**, không thay thế bounded retry/poison handling.

### Vì sao `basicAck` không nằm trong `try/catch` của DB?

Sai lầm:

```java
try {
    store.applyCommitted(eventId, body);
    channel.basicAck(tag, false);
} catch (Exception e) {
    channel.basicNack(tag, false, true);
}
```

Nếu DB đã commit và `basicAck` ném exception vì channel đóng, `catch` sẽ cố gửi `basicNack` trên channel đã hỏng hoặc gửi lại vào loop, khiến outcome khó hiểu hơn. Trên thực tế **cứ để redelivery + idempotency xử lý** và ghi rõ ACK UNKNOWN; không hứa từ callback client có thể xác định chắc broker đã nhận ACK hay chưa.

### Manual ACK và `AcknowledgeMode.AUTO`

| Mode | ACK ai gửi? | Khi listener xử lý xong |
| --- | --- | --- |
| `AUTO` (Spring listener) | Container | Listener method thành công → ACK; lỗi → theo error/requeue policy |
| `MANUAL` | Listener/application | Phải tự ACK/NACK đúng delivery tag |
| `NONE` | AMQP auto-ack | Broker coi delivery đã được xử lý khi dispatch; dễ mất work khi process crash |

`AcknowledgeMode.AUTO` của Spring **không đồng nghĩa** `autoAck=true` ở AMQP 0-9-1. Trong nhiều use cases synchronous, AUTO với transactional handler **có thể phù hợp**, miễn transaction commit trước method return và error handler được kiểm chứng. Với async fire-and-forget, AUTO có thể ACK quá sớm nếu method return ngay.

## 20. Poison message, DLX và nguy cơ pause che lỗi

Giả sử consumer xử lý E42 lỗi vĩnh viễn vì schema không hợp lệ:

- Gọi `stop()` sau lỗi có thể ngăn message mới, nhưng **không sửa E42**.
- Nếu `defaultRequeueRejected=true`, E42 có thể bị requeue và giao lại liên tục khi resume.
- Nếu `basicNack(requeue=false)` mà **không có DLX**, E42 có thể bị drop khỏi source queue.
- Nếu có DLX nhưng routing không đúng/target unavailable, dead-letter transfer có thể mất tùy queue type/strategy.
- Nếu queue là quorum, delivery limit hoặc poison handling theo release có thể dead-letter/drop sau nhiều lần.

### Pipeline an toàn hơn

```mermaid
flowchart LR
    Q[("orders.events.main")] --> L["Listener / manual ACK"]
    L -->|success + COMMIT| ACK["basicAck"]
    L -->|transient failure| RETRY["Bounded retry / delayed strategy"]
    L -->|permanent failure| DLX["DLX -> failed queue"]
    RETRY --> Q
    DLX --> OPS["Alert + inspect + replay with same eventId"]
```

**Pause không phải retry policy.** Khi pause để sửa DB outage, phải biết message đang in-flight sẽ được ACK, requeue hoặc quarantined như thế nào, đặc biệt khi container bị forceCloseChannel vì timeout.

### Thời gian dừng listener và TTL

Queue vẫn áp dụng TTL/expiry trong lúc consumer stopped. Nếu dự kiến pause 2 giờ, queue max TTL chỉ 30 phút, messages có thể expire và chuyển DLX hoặc bị loại. Đánh giá:

- Message TTL/queue TTL và dead-letter policy.
- Queue max-length/overflow, quorum delivery limit.
- Expected producer rate × pause duration → backlog/bytes.
- Disk/memory alarms và replication headroom.
- Retention/replay source outbox hoặc producer-side backpressure.

Ví dụ producer 2.000 messages/s và pause 10 phút sẽ tạo tối đa khoảng **1,2 triệu messages mới**, nếu producer giữ nguyên tốc độ và không có consumer khác. Đó là công việc cần budget, không phải một phép “pause miễn phí”.

## 21. Scale concurrency không thay cho stop/resume

SMLC có các cấu hình `concurrentConsumers`, `maxConcurrentConsumers`; DMLC có `consumersPerQueue`. Tăng/giảm chúng là **điều tiết công suất tiêu thụ**, khác với `start/stop`.

| Mục tiêu | Công cụ phù hợp |
| --- | --- |
| Không nhận bất kỳ delivery mới nào sau drain | `container.stop()` theo toàn bộ fleet |
| Giảm tải DB nhưng vẫn tiêu thụ | Giảm concurrency/prefetch hoặc rate-limit worker |
| Tạm dừng xử lý khi dependency unavailable | Pause desired state + stop, có watchdog/backoff |
| Một queue cần ordering nghiêm | SAC/partition + sequence gate, không đơn giản concurrency=1 ở mỗi pod |
| Nhanh chóng nhường exclusive/SAC consumer | `forceStop=true` có điều kiện, monitor redelivery |
| Chờ xử lý nốt prefetched work | Graceful stop + đủ timeout |

### Tính giới hạn in-flight khi drain

Với `prefetch=10`, `concurrency=4` mỗi pod, 6 pods:

\[
\operatorname{maxUnackedApprox}
\lesssim10\times4\times6=240
\]

Nếu bật max concurrency=8, bound có thể đến khoảng `10 × 8 × 6 = 480` deliveries. Số thật còn phụ thuộc consumer count và queue activity. Thời gian drain của những deliveries này **không chỉ là một message processing time**, nhất là khi mỗi consumer có một chuỗi prefetched công việc cần xử lý.

### Reduce to zero concurrency có được không?

Đừng giả định `container.setConcurrentConsumers(0)` hoặc `setConsumersPerQueue(0)` là API “pause” được hỗ trợ/đáng tin trên mọi release. Các phương thức có ràng buộc giá trị và cơ chế cập nhật khác nhau. Với yêu cầu **tạm dừng hoàn toàn**, dùng `stop()/start()` theo tài liệu và đo consumer count, không tùy tiện gửi concurrency=0.

## 22. Readiness, liveness và trạng thái listener

Ứng dụng có thể có ba nhóm trạng thái:

| Trạng thái | Câu hỏi | Không được suy ra |
| --- | --- | --- |
| **Process liveness** | JVM/service còn hoạt động và có thể phục hồi? | RabbitMQ outage phải restart tất cả pods |
| **HTTP/business readiness** | Pod có nên nhận HTTP requests mới? | Consumer chắc chắn đang stopped/running |
| **Listener readiness** | Container đã start, broker có consumers/queue healthy, DB handler có thể commit? | `container.isRunning()` một mình là đủ |

Khi pause listener cho maintenance DB, có thể chọn `readiness=OUT_OF_SERVICE` nếu HTTP requests phụ thuộc việc consumer xử lý ngay. Nhưng nếu HTTP API vẫn có thể **ghi transactional outbox bền vững** và trả kết quả đúng, không nhất thiết loại pod khỏi HTTP traffic vì consumer đang paused. Đây là **quyết định business contract**.

### Spring Boot Actuator probe mẫu

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,ordersConsumerReadiness
  endpoints:
    web:
      exposure:
        include: health,info
```

Muốn dùng `ordersConsumerReadiness`, phải **định nghĩa một HealthIndicator bean có tên đó**. Nếu không, health group có thể báo lỗi khi khởi động. Đừng thêm `rabbit` vào liveness của tất cả pods rồi tạo restart storm trong sự cố broker-wide.

### Custom indicator minh họa

```java
package example.messaging;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("ordersConsumerReadiness")
public final class OrdersConsumerReadiness
        implements HealthIndicator {
    private final ListenerLifecycleService lifecycle;

    public OrdersConsumerReadiness(ListenerLifecycleService lifecycle) {
        this.lifecycle = lifecycle;
    }

    @Override
    public Health health() {
        boolean running = lifecycle.isRunning("orders-projection");
        if (!running) {
            return Health.outOfService()
                    .withDetail("listener", "orders-projection")
                    .withDetail("status", "not-running")
                    .build();
        }
        // Chỉ một tín hiệu local: health cuối cần broker/DB checks.
        return Health.up()
                .withDetail("listener", "orders-projection")
                .build();
    }
}
```

**Đây là minimal example**. Khi broker down, `container.isRunning()==true` có thể vẫn xuất hiện trong quá trình recovery; nên thêm broker consumer count, DB/inbox readiness hoặc heartbeat/event metrics nếu hợp đồng yêu cầu. Không đưa credentials hoặc raw queue payload vào health details. Endpoint health thường cần chặn public thông tin chi tiết.

### Trạng thái “intentionally paused”

Không coi một listener bị pause có chủ đích là một incident ngoài kế hoạch. Monitoring nên phân biệt:

```text
desiredState = PAUSED, actualState = STOPPED
  => trạng thái phù hợp kế hoạch, phải kiểm soát backlog/TTL.

desiredState = RUNNING, actualState = STOPPED
  => cần alert/restart hoặc điều tra broker.

desiredState = RUNNING, actualState = RUNNING, activeConsumers = 0
  => container lifecycle có thể up nhưng AMQP subscription thất bại.
```

Nếu có listener consumer trên nhiều pods, health một pod không bảo đảm toàn fleet có đủ capacity.

## 23. Quan sát listener lifecycle và queue backlog

| Tín hiệu | Nguồn | Câu hỏi |
| --- | --- | --- |
| Registered listener IDs | `RabbitListenerEndpointRegistry` | Annotation endpoints nào có mặt? |
| `isAutoStartup`, `isRunning` | Container API | Start policy và lifecycle state là gì? |
| Desired state/version | Control plane / database | Người vận hành muốn chạy hay pause? |
| Active consumer count | RabbitMQ Management/CLI | Broker còn consumer thực sự cho queue không? |
| Consumer tags/channels | RabbitMQ CLI | Khi stop đã cancel subscription chưa? |
| `messages_ready` | Broker queue | Backlog đang chờ phát có tăng không? |
| `messages_unacknowledged` | Broker queue | Có in-flight work đang giữ không? |
| Redelivery/requeue rate | Broker + app metrics | Stop/restart có phát sinh duplicate deliveries không? |
| Business commit rate | App/DB | Các events thực sự hoàn tất ra sao? |
| Oldest pending age | DB/outbox hoặc event timestamp | Pause quá lâu có đe dọa SLO/TTL không? |
| DLQ queue depth/oldest age | RabbitMQ | Có poison messages bị đẩy đi không? |
| Stop duration, timeout count | App lifecycle supervisor | Graceful stop có hoàn tất trong grace không? |
| Listener start/recovery attempts | App logs/metrics | Có retry storm hoặc queue missing? |
| Processing p95/p99 | Micrometer/Observation | Dừng cần bao lâu cho in-flight work? |

### RabbitMQ CLI — chỉ đọc trên môi trường được phép

```bash
# Đọc số consumers/ready/unacked của queue cụ thể.
rabbitmqctl list_queues -p /orders-staging \
  name consumers messages_ready messages_unacknowledged

# Kiểm tra active consumer tags/channels khi cần:
rabbitmqctl list_consumers -p /orders-staging

# Trạng thái toàn node/cluster khi có sự cố:
rabbitmqctl cluster_status
```

Các lệnh trên cần chạy trên RabbitMQ nodes/vhost đúng môi trường và CLI syntax hỗ trợ theo release. Với broker managed/Kubernetes Operator, dùng Management HTTP API hoặc Prometheus exporter nếu CLI không được expose; không mở broker admin cho application user chỉ vì muốn biết consumer count.

### Ví dụ metric/alert

```text
listener_desired_running{listener="orders-projection"} = 1
listener_actual_running{listener="orders-projection"}  = 0
=> alert nếu lệch quá ngưỡng và không có maintenance window.

rabbitmq_queue_consumers{queue="orders.events.main"} = 0
queue_ready > 0
=> consumer stopped/unavailable; kiểm tra rollout/desired state.

listener_stop_duration_seconds p99 > termination budget
=> tăng grace hoặc giảm prefetched work / cải thiện handler.
```

Đây là **metric names minh họa cho ứng dụng**; đừng giả định mọi tên có sẵn từ RabbitMQ Prometheus exporter. Với multi-pod phải dùng namespace/cluster/vhost labels có cardinality hợp lý và đối soát không nhầm prod/staging.

## 24. `ListenerContainerIdleEvent` khác stop/pause

Spring AMQP có sự kiện **`ListenerContainerIdleEvent`** khi container không nhận delivery trong khoảng `idleEventInterval` được cấu hình.

```java
import org.springframework.amqp.rabbit.listener.ListenerContainerIdleEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public final class OrderListenerIdleObserver {
    @EventListener
    public void idle(ListenerContainerIdleEvent event) {
        if ("orders-projection".equals(event.getListenerId())) {
            // Chỉ ghi metric/log ít thông tin; không stop trực tiếp
            // trên event/listener thread.
        }
    }
}
```

`idleEventInterval` là **khoảng không có message delivered**, không có nghĩa queue trống trong mọi trường hợp: một listener có thể mất subscription, queue bị partition hoặc routing chưa tới queue. Cũng không có nghĩa listener đã được pause.

### Tạo factory với idle event interval

```java
@Bean
org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory
idleAwareListenerFactory(
    org.springframework.amqp.rabbit.connection.ConnectionFactory cf) {
    var factory =
        new org.springframework.amqp.rabbit.config
            .SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(cf);
    factory.setIdleEventInterval(60_000L);
    return factory;
}
```

Trong production, đừng stop listener chỉ vì idle 60 giây: ứng dụng ít traffic có thể hoàn toàn khỏe. Nếu muốn autoscale về zero hoặc pause khi idle, cần control plane và logic đảm bảo không bỏ miss những messages đầu tiên sau idle.

## 25. Race conditions khi stop/start nhanh hoặc có nhiều operators

### Những race phổ biến

| Tình huống | Rủi ro | Biện pháp |
| --- | --- | --- |
| `start` đến khi `stop` chưa callback | Containers/consumers churn, trạng thái khó đo | Serialize per ID, đợi STOPPED |
| Operator A pause, operator B resume | Lệnh sau vô hiệu hóa maintenance | Versioned desired state + approval/audit |
| Pod restart trong khi fleet paused | Annotation autoStartup=true → tự consume trở lại | Source-of-truth desired state, startup gate |
| Supervisor auto-restart thấy stopped | Phá lệnh pause chủ đích | So sánh desired/actual thay vì isRunning đơn lẻ |
| Consumer cùng queue ở pod khác | Một pod stop nhưng queue vẫn nhận ACK | Fleet-wide coordination |
| SAC active pod stop | Quyền active chuyển sang pod khác | Stop tất cả contenders nếu mục tiêu là pause toàn queue |
| Grace timeout + channel close | Redelivery khi business side effect đã commit | Event ID idempotency, replay audit |
| Multiple stop callbacks | Duplicate completion/audit status | Idempotent operation ID / once semantics |
| Queue deleted/redeclared giữa stop và resume | Start fail/consume sai topology | Topology validator và migration plan |

### State machine quản trị khuyến nghị

```mermaid
stateDiagram-v2
    [*] --> PAUSED: desired=PAUSED
    PAUSED --> STARTING: authorize resume
    STARTING --> RUNNING: consumers healthy
    STARTING --> DEGRADED: broker/queue not ready
    DEGRADED --> STARTING: bounded recovery
    RUNNING --> STOPPING: authorize pause/drain
    DEGRADED --> STOPPING: operator stop
    STOPPING --> PAUSED: stop callback + checks
    STOPPING --> STOP_FAILED: timeout/recovery needed
    STOP_FAILED --> STOPPING: investigate/retry
    RUNNING --> DEGRADED: connection lost / no consumers
```

Đây là **state machine do ứng dụng xây dựng**, không phải enum/lifecycle status mặc định của Spring AMQP. `STARTING` và `STOPPING` cần operation ID, timestamps và watchdog; `DEGRADED` không đồng nghĩa container đã stopped.

### Khi nào cần một điều khiển tập trung?

- Nhiều pods đồng thời consume cùng một queue và cần **global pause**.
- Có rolling upgrades/failover dẫn tới nhiều instances khởi động lại không cùng lúc.
- Phải chứng minh trước migration rằng tất cả consumers đã ngừng nhận mới.
- Có compliance/audit yêu cầu biết ai đã dừng/xử lý lại business processing.

Một cấu hình `ConfigMap` hoặc DB row `desired_state` có thể là nguồn sự thật, nhưng **thay đổi ConfigMap không tự gọi `container.stop()` trong những JVM đã chạy**; cần một controller/reconciliation process theo dõi và apply. Có thể dùng Kubernetes rollout để đạt fleet-wide pause nhưng vẫn phải kiểm tra rollout state và broker consumers.

## 26. Single Active Consumer, exclusive consumer và ownership handoff

**Single Active Consumer (SAC)** là chức năng broker chọn một consumer active trong những consumers subscribe cùng queue. Dừng active container:

1. Broker phát hiện consumer cũ cancel/disconnect.
2. Một consumer standby khác có thể trở thành active.
3. Message đang in-flight ở consumer cũ có thể được ACK hoặc requeue/redeliver theo shutdown.
4. Business side effects có thể overlap nếu handler cũ vẫn đang commit trong khi active mới bắt đầu.

Vì vậy **SAC không tự là distributed lock cho DB/HTTP side effects**. Khi chuyển ownership cần event ID idempotency và đôi khi fencing token/sequence gate nếu hai handlers có thể ghi cùng aggregate.

### `forceStop` hữu ích khi nào?

Nếu có nhiều prefetch messages nhưng muốn nhường active role sớm, `forceStop=true` cho phép requeue prefetched chưa xử lý và dừng sau record hiện tại. Tuy nhiên operator phải chấp nhận **redelivery**. Với strict ordering, prefetch thấp, xử lý tuần tự và per-key sequence checks có thể quan trọng hơn việc chuyển rất nhanh.

### Exclusive consumer

Exclusive consumer loại trừ consumers khác nhận cùng queue. Khi dừng một exclusive container, broker sẽ giải phóng subscription, consumer khác được phép đăng ký nếu không còn exclusive lock. Không nhầm với **exclusive queue** có lifecycle phụ thuộc connection và có thể bị xóa khi connection cũ đóng. Stop/start đối với một queue auto-delete/exclusive **có thể ảnh hưởng tồn tại của topology**, không chỉ delivery flow.

## 27. Event-driven stop: dùng supervisor thay vì callback thread

Nếu database circuit breaker báo unhealthy, handler có thể yêu cầu pause nhưng **không chờ stop trên chính thread đang xử lý**.

```java
package example.messaging;

import org.springframework.stereotype.Component;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

@Component
public final class ListenerPauseSupervisor
        implements org.springframework.beans.factory.DisposableBean {
    private final ListenerLifecycleService lifecycle;
    private final ExecutorService operations =
            Executors.newSingleThreadExecutor(r -> {
                Thread thread = new Thread(r, "listener-operations");
                thread.setDaemon(false);
                return thread;
            });

    public ListenerPauseSupervisor(ListenerLifecycleService lifecycle) {
        this.lifecycle = lifecycle;
    }

    public void requestPause(String id) {
        // Bounded orchestration: production phải thêm coalescing,
        // auth/audit, dedup và desired-state reconciliation.
        operations.submit(() ->
                lifecycle.stop(id).whenComplete((ok, error) -> {
                    if (error != null) {
                        System.err.println(
                            "Could not stop " + id + ": " + error);
                    }
                }));
    }

    @Override
    public void destroy() {
        operations.shutdown();
    }
}
```

Mẫu trên **chưa giới hạn số lượng request queue nội bộ** của `newSingleThreadExecutor` (work queue mặc định có thể lớn); production nên **coalesce repeated stop requests và dùng bounded executor**, đồng thời giữ các lệnh start/stop theo ID tuần tự tới khi callback hoàn tất. Không để event source không đáng tin gửi 10.000 yêu cầu pause mỗi giây.

**Cảnh báo về shutdown:** `destroy()` được gọi sau khi context đóng/bean bị destroy; nếu task đang pending hoặc listener vẫn đang processing, cần phối hợp lifecycle rõ ràng, không chỉ `shutdown()` rồi xem như operation hoàn tất.

## 28. Integration test: start, stop, nhận lại messages

Để chứng minh vòng đời listener thực sự đúng, một **unit test mock registry** chưa đủ. Cần ít nhất một integration test chạy RabbitMQ thật trong Testcontainers hoặc cluster lab cô lập.

### Phụ thuộc thử nghiệm

Ứng dụng Spring Boot dùng module AMQP 0-9-1 tương thích version (Boot 3.x thường `spring-boot-starter-amqp`, Boot 4.x dùng starter RabbitMQ theo release docs), cùng `spring-boot-starter-test`, Testcontainers RabbitMQ/JUnit. Không cần chạy broker production hoặc test với customer messages.

### Fixture listener với autoStartup=false

```java
package example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;

import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public final class LifecycleProbeListener {
    private final BlockingQueue<String> seen =
            new LinkedBlockingQueue<>();

    @RabbitListener(
            id = "lab-probe",
            queues = "lab.lifecycle.orders",
            autoStartup = "false")
    public void handle(String payload) {
        seen.add(payload);
    }

    public BlockingQueue<String> seen() {
        return seen;
    }
}
```

Chỉ dùng một listener và một queue test mới; nếu còn consumer khác trên cùng queue, message có thể được phân phối sang consumer đó và làm test sai. Dùng basic String conversion cho fixture này để tập trung lifecycle; bài production dùng MANUAL ACK/idempotent DB ở mục 19.

### JUnit + Testcontainers

```java
package example.messaging;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest
@ActiveProfiles("test")
@Import(LifecycleContainerIT.Fixtures.class)
class LifecycleContainerIT {

    @Container
    static RabbitMQContainer broker =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @DynamicPropertySource
    static void rabbit(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", broker::getHost);
        registry.add("spring.rabbitmq.port", broker::getAmqpPort);
        registry.add("spring.rabbitmq.username",
                broker::getAdminUsername);
        registry.add("spring.rabbitmq.password",
                broker::getAdminPassword);
    }

    @TestConfiguration
    static class Fixtures {
        @Bean
        Queue lifecycleQueue() {
            return new Queue("lab.lifecycle.orders", true);
        }

        @Bean
        LifecycleProbeListener lifecycleProbeListener() {
            return new LifecycleProbeListener();
        }
    }

    @Autowired RabbitListenerEndpointRegistry registry;
    @Autowired RabbitTemplate rabbitTemplate;
    @Autowired RabbitAdmin rabbitAdmin;
    @Autowired LifecycleProbeListener probe;

    @Test
    void stopThenStartKeepsQueuedMessages() throws Exception {
        rabbitAdmin.initialize(); // lab-only topology beans

        MessageListenerContainer listener =
                registry.getListenerContainer("lab-probe");
        assertNotNull(listener);
        assertFalse(listener.isRunning());

        rabbitTemplate.convertAndSend(
                "", "lab.lifecycle.orders", "E1");
        assertNull(probe.seen().poll(300, TimeUnit.MILLISECONDS));

        listener.start();
        assertEquals(
                "E1", probe.seen().poll(10, TimeUnit.SECONDS));

        CountDownLatch stopped = new CountDownLatch(1);
        listener.stop(stopped::countDown);
        assertTrue(stopped.await(15, TimeUnit.SECONDS));

        rabbitTemplate.convertAndSend(
                "", "lab.lifecycle.orders", "E2");
        assertNull(probe.seen().poll(300, TimeUnit.MILLISECONDS));

        listener.start();
        assertEquals(
                "E2", probe.seen().poll(10, TimeUnit.SECONDS));

        listener.stop();
    }
}
```

**Giới hạn tích hợp:** đây là test synthetic, không chứng minh no-duplicate side effects vì handler chỉ ghi vào queue RAM và sử dụng Spring AUTO ACK. Trong CI:

- Assert không có `spring.rabbitmq.addresses` do môi trường ngoài override host/port, hoặc inject addresses từ container theo policy.
- Chỉ một test fixture sở hữu queue `lab.lifecycle.orders` trong cùng container.
- Dùng container image/version được pin và dependency versions tương thích.
- Đảm bảo `@RabbitListener` annotation processing được bật (Spring Boot Rabbit AMQP auto-config hoặc `@EnableRabbit` theo setup).
- Chờ `stop(callback)`; `stop()` đơn thuần và test immediately publish có thể bị race.
- Với test cần chắc chắn có `0 active consumers`, đọc thêm broker Management/CLI consumer count sau stop.
- Giới hạn timeout để test không treo CI vô thời hạn.

### Vì sao test chờ 300 ms không đủ một mình?

Một consumer bị chậm do CPU/GC cũng có thể chưa nhận message trong 300 ms dù **chưa stopped**. Vì thế kết luận “stop thành công” phải dựa trên **callback hoàn tất + broker consumer count + không có side effect mới**, không chỉ `assertNull(poll(...))`. Test này là điểm bắt đầu, cần thêm kiểm tra topology/multi-pod nếu triển khai production.

## 29. Integration test: force stop và redelivery

Một test khác kiểm tra ranh giới at-least-once:

1. Khai báo queue durable trong broker lab, manual ACK listener, prefetch=5.
2. Publish 10 messages với `eventId` duy nhất, có sổ source IDs.
3. Giữ message E1 xử lý trong một DB transaction test/đồng bộ latch, để E2..E5 được broker prefetch.
4. Gọi `stop()` với `forceStop=true` từ supervisor thread.
5. Cho E1 commit/ACK; các prefetched messages chưa xử lý được **requeue**.
6. Start consumer mới cùng queue (có thể cùng pod hoặc pod khác).
7. Đối chiếu E1..E10 đã xử lý một lần về **business effect**, dù deliveries có thể >10.
8. Kiểm tra RabbitMQ `messages_unacknowledged` trở về 0 và queue không bị purge.

**Không dùng `Thread.sleep` để đồng bộ test quan trọng**: dùng `CountDownLatch`, barrier/event signal và deadline rõ ràng. Vì việc requeue/ordering phụ thuộc broker/consumer timing, đừng assert một **thứ tự delivery cố định** sau failover; assert event IDs/terminal business outcomes.

### Test DB commit rồi ACK bị mất

```text
E42 delivered, tag=7 on channel A
Consumer transaction commits processed_event(E42)
Channel A closes before ACK arrives
E42 redelivered on channel B, tag=1
Consumer sees E42 already committed => no-op
Consumer ACK tag=1 on channel B

Business effect E42 = exactly one
Physical deliveries of E42 >= one (possibly two)
```

**Không thử ACK tag=7 trên channel B**. AMQP delivery tags scoped per channel; idempotency key phải là event ID do producer/business cung cấp.

## 30. Test startup gating, readiness và multi-pod

| Test | Setup | PASS criteria |
| --- | --- | --- |
| `autoStartup=false` | App context start, queue có messages | Container registered nhưng chưa tạo active consumer |
| Manual `start()` | DB/schema prerequisites ready | Consumer subscribe, xử lý messages |
| Missing prerequisites | DB migration pending | Desired RUNNING chưa làm listener consume |
| Bad broker credentials | Sai user/vhost trong lab | Start không tạo consumer healthy; alert đúng |
| Listener ID sai | Registry lookup ID không tồn tại | Error có kiểm soát, không stop nhầm listener |
| Stop đúng ID | Hai listeners khác queues | Listener A stopped, B vẫn running |
| Registry/group stop | Nhiều listener IDs | Chỉ phạm vi chỉ định được ảnh hưởng |
| Stop timeout | Handler bị chặn quá grace | Cảnh báo, unacked có thể redeliver an toàn |
| Force stop SAC | Active + standby consumers | Handoff và idempotency, không double effect |
| K8s rolling restart | 2–3 pods cùng queue | Không mất source business obligation |
| Global pause | Desired PAUSED gửi mọi pods | Broker consumers=0 trong scope, business in-flight complete |
| Auto-recovery | Broker connection down/up | RUNNING desired có thể phục hồi theo policy |
| Resume after maintenance | Migration hoàn tất | Backlog drain, no poison loop, DB khỏe |
| Restart while paused | Pod mới khởi động | Không tự consume khi control plane desired PAUSED |

### Bài test production giống thật

Nếu mục tiêu là pause cả deployment, test từng pod không đủ. Cần một staging cluster riêng, có **ít nhất hai pods**, operator gửi desired PAUSED, nhận acknowledgements từ từng pod, xác minh broker consumer count toàn queue giảm về **0** (trừ service khác được phép consume) và queue backlog vẫn trong retention/capacity budget. Sau đó restart một pod trong lúc PAUSED và xác minh nó **không tự start**. Cuối cùng resume, kiểm tra recovery và business IDs.

### Không chạy fault injection trên production để chứng minh lý thuyết

Mô phỏng pod kill, broker outage, slow DB và mất quorum chỉ trên **lab/staging được phép**, với synthetic data, rollback path và alert owners. Kiểm thử start/stop của ứng dụng không yêu cầu dừng RabbitMQ cluster thật.

## 31. Runbook: chuẩn bị pause listener trước bảo trì

Mỗi lệnh lifecycle trong production cần **scope rõ ràng**, người phê duyệt, dữ liệu quan sát và tiêu chí hoàn tất.

### Trước khi pause

1. Xác nhận cluster, vhost, queue, listener ID, tên deployment/pod và mục đích maintenance.
2. Xác nhận ai đang consume cùng queue (có các services, pods, batch jobs khác không?).
3. Đo `messages_ready`, `messages_unacknowledged`, consumer count, rate publish và processing p95/p99.
4. Kiểm tra queue TTL, max-length, overflow và DLX: backlog có chịu được thời gian pause không?
5. Kiểm tra transactional idempotency, xử lý ACK UNKNOWN, DB transaction/HTTP timeouts.
6. Xác minh control plane có desired state `PAUSED` và **không tự start lại khi pod restart**.
7. Tính thời gian drain tối đa và thời gian hỗ trợ của Kubernetes.
8. Chốt backout/rollback: nếu maintenance kéo dài hoặc lỗi migration thì resume từ schema tương thích nào?

### Trong khi pause

1. Chuyển desired state về `PAUSED` (kèm actor, reason, operation ID).
2. Đẩy lệnh đến supervisor trên từng pod.
3. Đợi callback/stop completion; **không chỉ log “stop requested”**.
4. Xác minh broker consumer count về mức dự kiến, in-flight work/ACKs đã xử lý đủ.
5. Kiểm tra queue depth/TTL và alerts trong suốt maintenance.
6. Không purge queue/DLQ hoặc đổi queue type để giảm backlog.

### Resume

1. Kiểm tra migration/DB schema sẵn sàng, connector credentials/TLS/queue topology đúng.
2. Chuyển desired state sang `RUNNING` theo operation ID/version mới.
3. Start các listeners theo thứ tự/canary nếu cần; không bật 100 pods một lần nếu backlog rất lớn.
4. Theo dõi consumer count, DB pool, p99 commit, redelivery, DLQ và queue backlog age.
5. Đối soát source events với processed-events ledger; không khẳng định hoàn tất chỉ vì queue ready=0.

### Kết luận PAUSE thành công

- Mọi pod trong scope báo actual state STOPPED.
- Broker không còn active consumers **thuộc scope**.
- Công việc in-flight đã commit/ACK hoặc có retry/recovery ledger rõ ràng.
- Backlog không mất do TTL/overflow ngoài business contract.
- Có thể resume và business completion trở lại bình thường.

## 32. Runbook: listener không start khi operator yêu cầu

| Triệu chứng | Khả năng | Cách xác minh |
| --- | --- | --- |
| `getListenerContainer(id)==null` | Sai ID/annotation không được scan, là `@Bean` standalone | `getListenerContainerIds()`, bean scan, factory config |
| `isRunning=false` sau start | Startup exception, container stopped, desired PAUSED | Container logs và operation ID |
| `isRunning=true`, broker consumers=0 | Auth/connection/queue missing, ongoing recovery | Broker CLI, vhost/permissions/TLS, listener logs |
| `ACCESS_REFUSED` | Wrong credentials/permissions/vhost | Secret rotation/ACL và queue read permission |
| `NOT_FOUND - no queue` | Queue chưa provision hoặc sai vhost | IaC/topology check; không auto-create mù |
| `PRECONDITION_FAILED` | Redeclare queue type/durable/arguments khác | Migration, không sửa bằng drop/redeclare |
| Broker down | Retry/recovery state | Heartbeat/network/cluster health |
| Queue quorum thiếu majority | Node còn sống nhưng queue không available | Quorum member/leader status |
| Listener luôn tự start lại | Supervisor desired state sai | Startup gate, reconciliation, config flags |
| Start đúng listener nhưng không có message | Queue rỗng hoặc routing sai | Exchange/binding, producer confirm/returns |
| Consumer nhận nhưng không ACK | Manual ACK code thiếu hoặc DB treo | Unacked, delivery tags, transaction/handler logs |

### Hành động an toàn

1. Không gọi `registry.start()` hàng trăm lần để “đánh thức” hệ thống.
2. Không thay credentials/SSL verification một cách tùy tiện.
3. Kiểm tra dependencies/broker trước khi retry có backoff.
4. Khi start thất bại vì topology, sửa provisioning trước; không bỏ qua bằng cách khai báo một queue mới cùng tên ở vhost khác.
5. Nếu thiếu quorum, phục hồi quorum theo runbook RabbitMQ đúng release, không force reset.
6. Ghi `desiredState=RUNNING`, `actualState=DEGRADED` và alert để operator biết đây **không phải pause chủ đích**.

## 33. Runbook: stop bị kẹt hoặc vượt deadline

### Dấu hiệu

- Operation `PAUSE` ở trạng thái `STOPPING` lâu.
- `container.stop(callback)` chưa gọi callback.
- `messages_unacknowledged` không giảm.
- In-flight DB transactions hoặc HTTP calls treo.
- K8s SIGKILL xảy ra trước khi application shutdown hoàn tất.

### Điều tra theo thứ tự

1. Ghi lại start/stop timestamps, consumer tags, thread dumps và event IDs đang xử lý.
2. Xác minh `shutdownTimeout`, `forceStop`, `forceCloseChannel` và Kubernetes grace được đặt ra sao.
3. Đo handler DB transaction duration, connection pool exhaustion, downstream API timeout.
4. Kiểm tra prefetch và concurrency: mỗi consumer có bao nhiêu messages đã nhận?
5. Xác minh có `CompletableFuture`/worker task chạy ngoài container nhưng callback trả về quá sớm không.
6. Nếu phải force close do deadline, ghi các events có ACK UNKNOWN vào reconciliation, dự kiến redelivery.
7. Đánh giá cần giảm prefetch, cải thiện handler, nâng timeout hợp lý hoặc dùng durable handoff.
8. Không mark operation PAUSED chỉ vì Java method `stop()` đã return; cần callback/actual/consumer count.

### Stop timeout không bằng data loss

Khi channel đóng, unacked messages thường được RabbitMQ **requeue và redeliver** (nếu queue vẫn giữ chúng theo policies). Vì vậy test có thể cho thấy số deliveries tăng. Điều cần chứng minh là **business effect không bị nhân đôi** và source event có terminal outcome. Trong khi đó với `AcknowledgeMode.NONE`/AMQP autoack, broker có thể đã loại message khi dispatch, khiến abrupt shutdown mất công việc.

## 34. Runbook: listener vẫn consume sau khi đã “pause”

### Nguyên nhân hay gặp

| Nguyên nhân | Phát hiện |
| --- | --- |
| Chỉ stop một pod | Broker còn consumers ở pods khác |
| Một application khác cùng queue | Consumer tags/connection names khác |
| Group chưa bao trùm tất cả listener IDs | Registry IDs đối chiếu nhóm |
| Pod mới autoStartup=true | Startup logs/config active profile |
| Supervisor tự resume | Desired-state reconciliation sai |
| `isRunning=false` nhưng async worker đang commit | DB active transactions/worker queue |
| SAC standby được promote | Broker SAC status/consumer tags |
| Operator gọi stop rồi không đợi callback | State vẫn STOPPING |
| Stop nhầm `@Bean` container vs registry | Bean identity/listener registry IDs |
| Queue có auto-delete/exclusive semantics | Container reconnect tạo/xóa topology |

**Không dùng cách “chặn bằng firewall toàn broker” để pause một listener**: nó làm các ứng dụng khác mất connections và tăng publisher UNKNOWN. Hãy điều khiển đúng container scope rồi xác minh fleet.

### Ngăn restart storm khi DB xuống

Nếu handler DB lỗi, mọi listener có thể retry/requeue liên tục. Có thể:

- Chuyển desired state sang PAUSED với reason và thời gian hữu hạn.
- Stop/await đúng consumers; giữ source message trong queue/outbox theo retention.
- Alert downstream DB và giới hạn publisher ingress khi storage gần đầy.
- Khi DB hồi phục, start canary một listener rồi tăng dần concurrency/replicas.
- Dùng idempotency để xử lý events đã commit trước khi connection bị dừng.

Đừng “pause” chỉ bằng việc khiến `@RabbitListener` ném exception ngay tức thì; container có thể requeue message nóng, tăng tải broker và logs.

## 35. Các mục tiêu vận hành cần đo

| KPI | Cách đo | Điểm cần phân biệt |
| --- | --- | --- |
| **Pause request latency** | Khi nhận yêu cầu → khi bắt đầu stop | Không phải stop duration |
| **Listener stop duration** | Stop requested → callback completed | Phụ thuộc prefetched work và timeout |
| **Consumer drain duration** | Stop requested → in-flight business commits/ACKs hoàn tất | Có thể khác callback nếu async work unmanaged |
| **Resume latency** | Start requested → broker consumer active | `isRunning()==true` chưa chắc queue healthy |
| **First business completion latency** | Start requested → transaction committed | Có thể lâu vì DB/downstream |
| **Backlog growth while paused** | Ingress - effective consume rate | TTL/overflow có thể làm ready giảm giả |
| **Redeliveries per restart** | Broker redelivered + event ID audit | Không đồng nghĩa duplicate business effects |
| **Duplicate side effects** | DB/external idempotency ledger | Mục tiêu 0 |
| **Listener desired/actual mismatch age** | Control plane vs pod & broker | Phát hiện failed start/stop |
| **Graceful shutdown deadline breach** | SIGTERM → callback/exit vs grace | Có thể gây channel close/requeue |

### Công thức dự kiến backlog trong lúc pause

Với production rate `λ` events/s và consumer effective rate bằng 0 trong thời gian `t`:

\[
\operatorname{newReadyMessages}\approx \lambda t
\]

Ví dụ: 1.500 messages/s và 15 phút pause:

\[
1\,500\times(15\times60)=1\,350\,000\ \text{messages}
\]

Con số này là **ước lượng nếu không có consumers khác, không TTL/overflow, producer giữ tốc độ đều**. Với payload trung bình 2 KiB, dữ liệu logic mới khoảng 2,57 GiB (chưa kể index/replication/overhead); quorum queue có nhiều replicas có thể cần nhiều lần storage/replication traffic. Vì vậy pause dài phải có **queue/disk/retention budget** và đôi khi cần rate-limit publishers.

### Alert theo ý định, không chỉ theo metrics

```text
IF desired=PAUSED AND actual=STOPPED:
    page? No — planned, monitor backlog and time budget.

IF desired=RUNNING AND actual=STOPPED > threshold:
    alert — unexpected lack of consumption.

IF desired=PAUSED AND broker activeConsumers>0 after deadline:
    alert — incomplete fleet-wide pause.

IF outbox/queue oldest age > business SLA:
    alert even if pause was intentional.
```

## 36. Bộ bài thực hành: điều khiển và kiểm chứng vòng đời listener

**Môi trường:** broker RabbitMQ lab độc lập hoặc Testcontainers, vhost/queue synthetic, một Spring Boot application có `@RabbitListener` và ít nhất một listener `autoStartup=false`. Không triển khai management API thử nghiệm ra public Internet. Khi fault injection/pod kill, chỉ dùng môi trường có chủ đích và có quyền khôi phục.

### Lab A — Nhìn thấy registry và ID

1. Tạo hai listeners `orders-projection` và `orders-notification` với IDs tường minh.
2. Inject `RabbitListenerEndpointRegistry` và in `getListenerContainerIds()`.
3. Dùng `getListenerContainer(id)`, `isRunning()`, `isAutoStartup()` và kiểm tra broker consumer count.
4. Thử ID không tồn tại và xử lý `null` bằng một lỗi có kiểm soát.
5. **PASS:** phân biệt annotation endpoint ID với broker consumer tag/queue name.

### Lab B — Global `auto-startup=false`

1. Trong `application-test.yml` đặt `spring.rabbitmq.listener.simple.auto-startup=false`.
2. Boot app, publish vài synthetic events vào queue durable.
3. Xác minh listener đã đăng ký nhưng không consume tự động.
4. Gọi container `start()` và chờ xử lý/ACK.
5. **PASS:** messages được giữ đúng scope và xử lý sau khi start.

### Lab C — Per-listener override `autoStartup`

1. Global factory autoStartup=true.
2. Listener A khai báo `autoStartup="false"`, B để default.
3. Boot app, ghi trạng thái A/B và broker consumers.
4. Chỉ start A khi prerequisite test trả true.
5. **PASS:** A không tự consume, B vẫn consume khi được phép.

### Lab D — Start bị chặn bởi DB migration chưa hoàn tất

1. Dùng `ConsumerPrerequisites` giả lập schema chưa sẵn sàng.
2. Gửi `ApplicationReadyEvent` trong test hoặc start app với event tương ứng.
3. Xác minh desired START/actual STOPPED hoặc trạng thái chờ, không nhận event.
4. Chuyển schema ready rồi cho supervisor có backoff start.
5. **PASS:** không cần `Thread.sleep` để ước lượng migration duration.

### Lab E — Stop một ID, listener khác không bị ảnh hưởng

1. Hai listeners xử lý hai queues độc lập.
2. Gọi `lifecycle.stop("orders-projection")`, đợi callback.
3. Publish vào cả hai queues.
4. Xác minh notification listener B vẫn xử lý, projection A chưa xử lý.
5. Resume A, đối soát cả hai event sets.
6. **PASS:** không dùng `registry.stop()` khi chỉ cần dừng một consumer.

### Lab F — Group stop

1. Đặt `group="ordersListeners"` trên hai listeners.
2. Inject nhóm `Collection<MessageListenerContainer>`.
3. Start group rồi stop group với callback/consumer count verification riêng.
4. Kiểm tra một listener không nằm nhóm không bị ảnh hưởng.
5. **PASS:** giải thích group scope chỉ trong JVM.

### Lab G — Container tạo thủ công

1. Tạo `@Bean SimpleMessageListenerContainer` có `setAutoStartup(false)`.
2. Kiểm tra `ApplicationContext.getBean("invoiceListenerContainer")`.
3. Kiểm tra registry annotation ID không chứa Bean container đó.
4. Start/stop trực tiếp bean và quan sát broker.
5. **PASS:** không nhầm quản lý `@Bean` với registry.

### Lab H — Graceful stop với prefetch=5

1. Publish 10 synthetic events với thời gian xử lý có latch.
2. Start consumer MANUAL ACK, prefetch 5.
3. Gọi `stop(callback)` khi một message đang xử lý và others prefetched.
4. Cho handler commit, đợi callback, ghi business effect IDs.
5. **PASS:** stop không nhận delivery mới sau completion, work đã nhận được xử lý/ACK hoặc recovery policy rõ.

### Lab I — `forceStop=true` và requeue

1. Bật `setForceStop(true)` ở lab container.
2. Có một message đang xử lý và một số messages prefetched chưa xử lý.
3. Stop container, cho message đang xử lý finish.
4. Start consumer dự phòng và quan sát prefetched messages bị requeue/redeliver.
5. **PASS:** không double business side effects, hiểu khác graceful drain mặc định.

### Lab J — Stop timeout và channel close

1. Dùng manual ACK listener với transaction synthetic chậm hơn `shutdownTimeout`.
2. Đặt `forceCloseChannel=true` trong môi trường thử nghiệm.
3. Gọi stop và ghi unacked/requeue/timeout.
4. Khởi động consumer khác, xử lý redelivery bằng event ID.
5. **PASS:** không khẳng định ACK chắc chắn đã đến nếu channel đóng.

### Lab K — ACK thất lạc sau DB commit

1. Consumer ghi processed-event record và business effect cùng transaction.
2. Sau commit, đóng connection/channel trước hoặc đúng lúc ACK.
3. Cho event redeliver, đối chiếu unique ID và payload hash.
4. ACK delivery mới, không lặp side effect.
5. **PASS:** effectCount mỗi event là 1 dù delivery count có thể lớn hơn.

### Lab L — AUTO, MANUAL và NONE ACK

1. Thử ba listener factory/queues riêng biệt trong lab.
2. Đưa một event vào mỗi queue.
3. Mô phỏng handler exception/process crash theo từng mode.
4. Kiểm tra broker redelivery/ACK/DLX cùng error handler.
5. **PASS:** phân biệt Spring AUTO với AMQP autoack/NONE, không dùng NONE cho critical work.

### Lab M — Stop từ idle event không block consumer thread

1. Cấu hình `idleEventInterval`, listener nhận `ListenerContainerIdleEvent`.
2. Trong event handler chỉ đẩy request pause tới supervisor executor.
3. Xác nhận stop callback và không có deadlock/timeout do gọi stop trên callback thread.
4. **PASS:** idle event là tín hiệu không có delivery, không tự là bằng chứng queue rỗng.

### Lab N — Lệnh start và stop đến gần nhau

1. Start listener, làm handler xử lý một event trong 2–5 giây bằng latch.
2. Gửi `pause` rồi ngay lập tức `resume`.
3. Controller phải từ chối hoặc queue lệnh resume chờ STOPPED, không chạy đồng thời.
4. Ghi operation IDs, desired/actual state timeline.
5. **PASS:** không có trạng thái STOPPING→RUNNING không kiểm soát.

### Lab O — Pause cả fleet hai pods

1. Deploy hai pods nhận cùng queue synthetic.
2. Gửi desired `PAUSED` tới cả hai; đợi stop completion từ từng pod.
3. Kiểm tra RabbitMQ queue consumers giảm về 0 (nếu không còn service khác).
4. Publish thêm synthetic events, đo backlog tăng.
5. Resume từng pod, đếm business terminal IDs.
6. **PASS:** pause là global thật, không chỉ pod được gọi REST endpoint.

### Lab P — Pod mới không phá lệnh pause

1. Giữ desired state trong control plane là PAUSED.
2. Scale deployment từ 2 lên 3 pods hoặc restart một pod.
3. Đảm bảo startup gate nhận desired state trước khi listener được start.
4. Kiểm tra broker không có consumer mới từ pod vừa khởi động.
5. **PASS:** auto-startup không phá maintenance window.

### Lab Q — Single Active Consumer handoff

1. Tạo queue SAC đúng broker policy/arguments trong lab.
2. Start hai consumer containers, quan sát active/standby.
3. Dừng active container có `forceStop=true`.
4. Quan sát standby nhận quyền và events có thể redeliver.
5. **PASS:** không coi SAC là mutex cho side effects, có dedup/ordering guard.

### Lab R — Quorum queue thiếu majority

1. Dùng cluster RabbitMQ lab ba members và quorum queue synthetic.
2. Dừng một node trên lab theo runbook, quan sát queue/consumer recovery.
3. Kiểm tra listener có thể `isRunning()` mà broker queue đang unavailable/recovering.
4. Khôi phục quorum, xác minh consumer đăng ký lại và backlog được xử lý.
5. **PASS:** không gán `isRunning=true` là chứng cứ quorum healthy.

### Lab S — Rolling deployment trên Kubernetes

1. Deploy nhiều pods, queue durable, producer synthetic và DB ledger.
2. Pin `terminationGracePeriodSeconds`, Spring lifecycle timeout và container `shutdownTimeout` phù hợp.
3. Roll từng pod và ghi SIGTERM, stop callback, broker consumer tags/connection changes.
4. Đối soát events/side effects sau rollout.
5. **PASS:** không có lost business obligation, có thể có redelivery nhưng no duplicate effects.

### Lab T — TTL/overflow trong maintenance dài

1. Tạo queue synthetic có TTL/overflow policy trong lab và DLX.
2. Pause toàn bộ consumers trong khoảng được phép để tạo backlog.
3. Quan sát ready, expired/dead-lettered, disk usage và DLQ.
4. Resume, đối soát event IDs nguồn với business/DLQ outcomes.
5. **PASS:** không kết luận “pause là giữ mãi message” khi broker retention khác.

### Lab U — Poison message + circuit breaker pause

1. Tạo một event invalid schema và một batch valid.
2. Thiết kế policy permanent error → DLQ, transient DB failure → bounded retry/pause.
3. Quan sát không có vòng lặp requeue nóng.
4. Resume khi DB healthy và xử lý valid events.
5. **PASS:** không dùng `stop()` thay cho DLX/retry classification.

### Lab V — Endpoint quản trị có auth và audit

1. Tạo management API chỉ trong môi trường thử, yêu cầu operator role/scope.
2. Kiểm tra anonymous request → 401, user không có quyền → 403.
3. User hợp lệ gửi pause với reason/operation ID; API trả 202 khi nhận.
4. Poll status đến STOPPED, ghi audit và broker consumer count.
5. **PASS:** không public endpoint, không trả “completed” trước khi stop thật.

### Lab W — Readiness khác listener state

1. App có HTTP API ghi outbox bền vững và một consumer projection.
2. Pause consumer, vẫn cho HTTP request commit outbox.
3. Thử readiness policy có và không phụ thuộc consumer state.
4. Đánh giá business SLO, không thiết kế Kubernetes liveness theo RabbitMQ availability.
5. **PASS:** readiness biểu diễn đúng khả năng phục vụ của ứng dụng.

### Lab X — Tổng hợp một runbook

Tạo tài liệu chạy thử gồm: `listenerId`, deployment/cluster/vhost, desired/actual states, event IDs, prefetch/concurrency, stop duration, redelivery, DLQ, backlog age, timeout, người phê duyệt và rollback. Trình diễn một lượt pause/resume có ít nhất hai pods, đợi broker consumer count đúng và reconcile business ledger.

**PASS:** đội khác có thể lặp lại theo hướng dẫn mà **không cần dừng RabbitMQ broker hoặc xóa queue**, và phân biệt “đã nhận lệnh” với “listener dừng thật”.

## 37. Mẫu báo cáo kết quả start/pause/stop

```text
RUN_ID:                   <uuid>
SPRING_BOOT_VERSION:      <exact major.minor.patch>
SPRING_AMQP_VERSION:      <exact major.minor.patch>
RABBITMQ_VERSION:         <exact broker release>
CLUSTER / VHOST:          lab / /orders-lab
QUEUE:                    orders.events.main
LISTENER_IDS:             [orders-projection, orders-notification]
CONTROL_SCOPE:            single-container | group | all-pods
CONTAINER_TYPE:           SMLC
DESIRED_STATE_BEFORE:     RUNNING
DESIRED_STATE_AFTER:      PAUSED
AUTOSTARTUP_POLICY:       false
PREFETCH / CONCURRENCY:   5 / 2 per pod
POD_COUNT:                3
FORCE_STOP:               false
SHUTDOWN_TIMEOUT_MS:      30000
STOP_REQUESTED_AT:        <timestamp>
STOP_COMPLETED_AT:        <timestamp>
BROKER_CONSUMERS_BEFORE:  <measured>
BROKER_CONSUMERS_AFTER:   <measured>
UNACKED_AFTER_STOP:       <measured>
SOURCE_EVENT_IDS:         <measured>
BUSINESS_APPLIED_IDS:     <measured>
REDELIVERY_COUNT:         <measured>
DUPLICATE_EFFECTS:        <measured>
QUEUED_BACKLOG:           <measured>
TTL/OVERFLOW_SAFE:        yes | no | unknown
RESUME_COMPLETED_AT:      <timestamp>
RESULT:                   PASS | FAIL | INCONCLUSIVE
EVIDENCE:                 <logs, DB, broker metrics, operation IDs>
```

Các giá trị trong ví dụ chỉ là **template đo lường**, không phải số liệu của một cluster đã chạy. Một run chỉ PASS khi event source/outcome có thể đối soát, listener scope thực sự dừng, data safety được duy trì và trở lại hoạt động theo SLO. Nếu không biết còn consumer nào ở pod khác, hãy ghi **INCONCLUSIVE** thay vì suy đoán toàn queue đã pause.

## 38. Câu hỏi tự kiểm tra

1. `@RabbitListener` là listener container hay chỉ khai báo một listener endpoint?
2. Vì sao Spring AMQP không yêu cầu viết vòng `basicConsume` thủ công cho mỗi method listener?
3. `RabbitListenerContainerFactory` có phải listener container đang chạy không?
4. `RabbitListenerEndpointRegistry` quản lý loại containers nào?
5. Vì sao `@RabbitListener(id="orders-projection")` nên có ID rõ ràng thay vì để Spring tự sinh?
6. Listener ID và broker consumer tag khác nhau ở điểm nào?
7. `getListenerContainer(id)` trả `null` có chắc RabbitMQ broker down không?
8. Container `@Bean SimpleMessageListenerContainer` có tự xuất hiện trong registry như annotation listener không?
9. `spring.rabbitmq.listener.simple.auto-startup=false` có áp dụng cho DirectRabbitListenerContainerFactory không?
10. `@RabbitListener(autoStartup="false")` có nhận Java boolean `false` hay String?
11. `@RabbitListener(autoStartup="${app.listeners.orders.enabled:false}")` lấy giá trị ở đâu?
12. Khi container registered nhưng autoStartup=false, queue có thể giữ messages đã publish không?
13. `SmartLifecycle` quyết định start/stop theo phase ra sao?
14. Phase nhỏ start sớm hay muộn; stop sớm hay muộn?
15. Tại sao không nên dùng `@PostConstruct` gọi trực tiếp mọi listener.start()?
16. `ApplicationReadyEvent` có thay thế được DB/schema prerequisite checks không?
17. Khi prerequisite false ở một lần check, cần cơ chế nào để listener có thể start sau này?
18. `registry.start()` khác `registry.getListenerContainer(id).start()` thế nào?
19. `registry.stop()` sẽ dừng tất cả consumers của cả cluster RabbitMQ không?
20. `group` trong `@RabbitListener` giúp điều phối phạm vi nào?
21. Stop một pod trong deployment có bốn pods có thể xem như pause toàn queue không?
22. Vì sao cần xác minh broker consumer count sau `stop(callback)`?
23. `isRunning()==true` chứng minh có active consumer thực sự trên broker chưa?
24. Nếu `desired=PAUSED` mà supervisor thấy `isRunning()==false`, có nên gọi start không?
25. Vì sao lệnh pause phải lưu desired state đủ bền cho pod restart?
26. “Pause” trong runbook này dùng API nào của Spring AMQP?
27. Có nên copy `container.pause()/resume()` của Spring Kafka vào Spring RabbitMQ không?
28. Container stop có tự pause publisher và ngăn message vào queue không?
29. `stop()` mặc định làm gì với prefetched messages?
30. Tại sao `stop()` không có nghĩa mọi message đang unacked đã được ACK?
31. `forceStop=true` thay đổi hành vi prefetched messages thế nào?
32. Vì sao `forceStop` có thể hữu ích với Single Active Consumer?
33. `forceStop` có tự rollback DB transaction của record đang xử lý không?
34. `shutdownTimeout` khác `spring.rabbitmq.connection-timeout` thế nào?
35. Nếu `shutdownTimeout` hết và `forceCloseChannel=true`, broker có thể làm gì với unacked deliveries?
36. Vì sao message có thể redeliver sau khi consumer đã commit DB?
37. Trong MANUAL ACK, nên gọi `basicAck` trước hay sau DB commit?
38. Vì sao không nên đặt `basicAck` vào cùng catch với DB rồi gửi `basicNack` khi ACK lỗi?
39. `AcknowledgeMode.AUTO` của Spring có giống AMQP `autoAck=true` không?
40. `AcknowledgeMode.NONE` nguy hiểm thế nào với critical messages khi app crash?
41. Vì sao phải có processed-event ledger với unique eventId?
42. Stop trong consumer callback thread có thể gây vấn đề gì?
43. `ListenerContainerIdleEvent` có chứng minh queue không còn messages không?
44. Event idle nên gọi `stop()` trực tiếp trên event thread hay chuyển cho supervisor?
45. SMLC và DMLC khác nhau về concurrency và dispatcher ở đâu?
46. `spring.rabbitmq.listener.direct.consumers-per-queue` có giống `simple.max-concurrency` không?
47. Với prefetch=10, concurrency=4 và 6 pods, có thể có khoảng bao nhiêu unacked deliveries?
48. Nếu giảm concurrency về 0 được phép trong một release, có nên dùng thay `stop()` như quy tắc phổ quát không?
49. K8s readiness=false có tự stop `@RabbitListener` không?
50. `server.shutdown=graceful` có tự chứng minh Spring AMQP listeners đã drain không?
51. `spring.lifecycle.timeout-per-shutdown-phase` cần được cân đối với các timeout nào?
52. Vì sao `terminationGracePeriodSeconds` phải lớn hơn thời gian worst-case commit/ACK?
53. `preStop sleep` có thể thay thế quy trình stop container không?
54. Nếu RabbitMQ broker outage, tại sao không nên buộc liveness probe của mọi pod phụ thuộc rabbit health?
55. SAC chỉ có một active consumer có tạo distributed lock cho external payment side effects không?
56. Khi active SAC dừng, standby consumer có thể nhận quyền ngay cả khi operator muốn “pause” không?
57. Tại sao một operator API cần allowlist ID, xác thực, audit và operation ID?
58. Khi API trả 202 Accepted cho pause, liệu đã có thể bắt đầu DB migration ngay không?
59. Nếu operator A gửi pause còn B gửi resume, cần giải quyết race ra sao?
60. Một container STOPPED có bảo đảm các async tasks do handler tự tạo đã hoàn tất không?
61. Điều gì xảy ra với message TTL/max-length khi listener paused lâu?
62. Nếu 1.500 events/s và pause 15 phút, có khoảng bao nhiêu events mới chờ xử lý?
63. Vì sao có thể `messages_ready=0` nhưng còn business work chưa hoàn tất?
64. Trong Testcontainers start-stop-resume, tại sao cần chờ stop callback và không chỉ sleep?
65. Một integration test một pod có đủ chứng minh global pause trên fleet nhiều pods không?
66. Tại sao `getListenerContainerIds()` giúp phát hiện lỗi khi refactor annotations?
67. Queue bị delete/redeclare giữa pause/resume ảnh hưởng start như thế nào?
68. `defaultRequeueRejected=false` có tự tạo DLX/DLQ không?
69. Khi consumer lỗi DB tạm, tại sao ném exception/requeue nóng không phải retry policy tốt?
70. Khi nào một runbook nên kết luận **INCONCLUSIVE** thay vì PASS?

## 39. Tài liệu tham khảo chính thức

- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): registry, lấy container theo ID, quản lý nhóm, semantics dừng mặc định và `forceStop`.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `autoStartup`, `phase`, `shutdownTimeout`, `forceCloseChannel`, `forceStop`, prefetch, concurrency và recovery.
- [Spring AMQP — Asynchronous Consumer / Message Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): SMLC/DMLC, connection, channel, lifecycle của các async consumers.
- [Spring AMQP — Enabling Annotation-Driven Listeners](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): `@RabbitListener.id`, `autoStartup`, `ackMode`, `concurrency`, container factories.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): tradeoffs giữa `SimpleMessageListenerContainer` và `DirectMessageListenerContainer`.
- [Spring AMQP — Using Container Factories](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/using-container-factories.html): container factories, programmatic endpoints và standalone containers.
- [Spring AMQP — Detecting Idle Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/idle-containers.html): `ListenerContainerIdleEvent`, `idleEventInterval` và vì sao không stop trên listener thread.
- [Spring AMQP — Asynchronous Listener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): async listener completion/ACK semantics, tránh fire-and-forget.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): SMLC adaptive concurrency vs DMLC consumersPerQueue.
- [Spring AMQP — RabbitTemplate and Message Consumers](https://docs.spring.io/spring-amqp/reference/amqp/template.html): AMQP client and sending/receiving contexts.
- [Spring Boot — AMQP Support](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): Boot listener auto-configuration, `RabbitListenerContainerFactory` và properties.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.listener.simple.auto-startup`, `direct.auto-startup`, prefetch/concurrency.
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): `server.shutdown` và `spring.lifecycle.timeout-per-shutdown-phase`.
- [Spring Boot — Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes): liveness/readiness, business-specific health.
- [Spring Framework — SmartLifecycle API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/SmartLifecycle.html): auto startup, phase order, `stop(Runnable)`.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): scope delivery tags, ACK/NACK, redelivery và channel close.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer registration, cancel, priorities và single active consumers.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durable/exclusive/auto-delete queues, queue lifecycle, ready/unacked.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): availability, membership, delivery limit, dead-lettering.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): TTL/poison/retry route và dead-letter risk.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): consumers, ready/unacked, alerts, Management/Prometheus.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): ephemeral RabbitMQ container cho integration tests.

Các tài liệu trên có thể cập nhật theo Spring AMQP/Spring Boot release. Khi copy ví dụ, ghi lại exact dependency versions và **kiểm tra API thực tế** trước khi triển khai. Bài này giải thích Spring AMQP **AMQP 0-9-1 container lifecycle**; không suy những API đặc thù của Kafka/Streams/AMQP 1.0 cũng tồn tại ở đây.

## 40. Ghi nhớ

**Listener container là đơn vị lifecycle để quản lý việc nhận RabbitMQ messages trong Spring AMQP.** `@RabbitListener` tạo endpoint; `RabbitListenerContainerFactory` tạo container, `RabbitListenerEndpointRegistry` cho phép lấy container theo `id`; `SmartLifecycle` quyết định tự start, thứ tự phase và start/stop. Muốn khởi động có điều kiện, đặt `autoStartup=false` ở đúng factory/annotation và gọi `start()` sau khi các dependency đã thực sự sẵn sàng.

**Tạm dừng tiêu thụ an toàn thường là `stop()` rồi `start()`**, không phải sleep trong handler, giảm concurrency về 0 hay copy `pause()/resume()` từ Spring Kafka. Dừng mặc định có thể xử lý các messages prefetched; `forceStop=true` ưu tiên handoff/requeue prefetched chưa xử lý. `shutdownTimeout` và `forceCloseChannel` xác định chuyện gì xảy ra khi handler không thể hoàn tất trong thời gian shutdown. Dù dừng “gracefully”, ACK vẫn có thể thất lạc và message được giao lại.

**Độ tin cậy nghiệp vụ nằm ở ranh giới DB commit → ACK.** Listener MANUAL ACK cần commit transaction/idempotent no-op trước khi ACK delivery tag hiện tại; khi ACK mất, consumer mới phải an toàn trước redelivery. Không coi `isRunning()` là broker consumer health, không coi queue depth là số business effects còn thiếu, không nhầm stop một pod với pause toàn fleet. TTL/overflow, DLX/retry và backlog capacity vẫn hoạt động khi consumer stopped.

**Vận hành production đòi điều phối theo desired state, phạm vi và bằng chứng.** Cho phép pause/resume qua control plane có auth/audit, tránh race start khi STOPPING, đồng bộ nhiều pods, quan sát broker consumer count, in-flight commits và stop callbacks. Khi Kubernetes shutdown, cân đối Spring lifecycle timeout, container drain và SIGTERM grace; khi resume, kiểm tra dependencies, tăng consumers từng bước và đối soát event IDs.

Chỉ kết luận listener lifecycle **an toàn** khi đã chứng minh cả bốn điều: **stop đúng scope**, **không có work đã commit nguồn bị mất ngoài khả năng khôi phục**, **không có duplicate business side effects**, và **resume xử lý backlog trong SLO**. Một lệnh `stop()` trả về hay một metric `isRunning=false` riêng lẻ chưa đủ để tuyên bố các điều đó.
