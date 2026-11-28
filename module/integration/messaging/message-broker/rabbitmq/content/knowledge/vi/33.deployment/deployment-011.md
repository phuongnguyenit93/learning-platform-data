# Kiểm tra sau triển khai bằng gửi nhận và xác minh dữ liệu

## Mục tiêu bài học

Sau bài này, bạn có thể:

1. Thiết kế **post-deployment verification** cho RabbitMQ theo bốn tầng: node/cluster khỏe, topology và quyền đúng, **gửi–nhận message thật**, kết quả nghiệp vụ được **commit và đối soát**.
2. Phân biệt TCP listener, health endpoint, publisher confirm, mandatory return, consumer acknowledgement và **business success**; không dùng một chỉ báo thay cho các chỉ báo khác.
3. Viết **canary/smoke test** bằng RabbitMQ Java Client với `messageId`, `correlationId`, checksum SHA-256, persistent delivery, publisher confirms, mandatory returns, consumer manual ACK và timeout hữu hạn.
4. Tích hợp kiểm chứng trong Spring AMQP, kiểm tra deserialize/schema, idempotency và transaction commit; phát hiện sai exchange, routing key, binding, virtual host, queue type và quyền ACL.
5. Kiểm tra quorum/cluster membership, retry/DLX/parking, message TTL, disk/memory alarm, backlog và quan sát từ Prometheus, tránh gây ảnh hưởng tới dữ liệu thật.
6. Xây dựng các **deployment gates**, cách ra quyết định **GO/NO-GO**, rollback/roll-forward, đối soát event IDs và báo cáo kiểm chứng lặp lại được.

Đây là bài thuộc chương **Triển khai** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ qua exchange, queue, binding, routing bằng Java hoặc Spring AMQP; thực hành publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

> **Nguyên tắc trọng tâm:** “RabbitMQ đang chạy” **không đồng nghĩa** “ứng dụng gửi–nhận đúng và dữ liệu đã được xử lý”. Chỉ đánh dấu triển khai thành công khi có **bằng chứng cho từng ranh giới trách nhiệm**, từ người phát sự kiện, qua broker, đến consumer và trạng thái bền vững tại đích.

## 1. Sau triển khai, ta đang kiểm chứng điều gì?

Giả sử hệ thống Orders phát `OrderCreated` vào exchange, RabbitMQ route sang quorum queue `inventory.orders.q` và Inventory consumer cập nhật database:

~~~mermaid
flowchart LR
    O["Orders<br/>outbox + producer"] --> X{"orders.events.x"}
    X -->|"order.created"| Q[("inventory.orders.q<br/>quorum queue")]
    Q --> C["Inventory consumer"]
    C --> DB[("Inventory DB")]
    O -. "publisher confirm" .-> X
    C -. "manual/AUTO ACK sau commit" .-> Q
    Q -->|"reject / DLX"| D[("inventory.orders.parking.q")]
~~~

Một lượt kiểm tra chỉ ping broker có thể bỏ sót tất cả các lỗi sau:

- Exchange tồn tại nhưng **binding thiếu** hoặc routing key sai.
- Producer kết nối tới **vhost nhầm** và publish thành công vào topology khác.
- Queue bị khai báo **classic** trong khi kế hoạch yêu cầu **quorum**.
- Tài khoản producer có quyền kết nối nhưng **không có write** trên exchange.
- Producer nhận publisher confirm ACK cho message **không route vào queue nào**.
- Consumer nhận message nhưng không deserialize được JSON/schema mới.
- Consumer chạy nhưng database transaction **rollback** hoặc business effect chưa commit.
- Message được ACK quá sớm, mất khi consumer chết.
- Retry/DLX bị cấu hình sai, sự kiện lỗi bị **drop** không lưu vào parking.
- Một quorum queue có ba members trên giấy nhưng một số replica đang offline hoặc chưa bắt kịp.
- Disk/memory alarm làm publisher bị block dù REST health endpoint còn trả thành công.

### Bốn tầng xác minh

| Tầng | Kiểm tra | Bằng chứng cần có | **Không chứng minh được** |
| --- | --- | --- | --- |
| **L1: Node/cluster** | Broker running, AMQP listener, resource alarms, vhost | CLI/HTTP health, alarm trạng thái | Binding/consumer/DB đúng |
| **L2: Topology và bảo mật** | Vhost, exchange, queue, binding, queue type, DLX, ACL | Definitions/runtime checks và broker metadata | Message đã được route/consume thật |
| **L3: Transport E2E** | Publish → route → consumer nhận → ACK | Canary ID, publisher confirm, no return, checksum match | Business transaction ở consumer production đã commit |
| **L4: Business E2E** | Outbox → broker → consumer → durable DB commit | Event ID xuất hiện đúng một lần ở business state, reconciliation | Những event khác ngoài phạm vi test chắc chắn đều đúng |

**L1–L3 là điều kiện cần, không thay cho L4.** Một canary chạy trên queue riêng chứng minh môi trường gửi–nhận **canary path** hoạt động; nó không tự kiểm thử exchange/binding/consumer business thật. Muốn xác nhận logic deploy, cần chạy thêm **business synthetic transaction** trên luồng thật đã được thiết kế an toàn.

## 2. Chốt tiêu chí GO/NO-GO trước khi triển khai

Không nên triển khai xong mới quyết định “được coi là pass nếu thấy queue rỗng”. Lập hợp đồng nghiệm thu:

| Hạng mục | Điều kiện PASS tối thiểu |
| --- | --- |
| Broker readiness | Các nodes trong phạm vi rollout chạy đúng phiên bản, AMQP listener sẵn sàng, không có alarm bất thường |
| Topology | Vhost, exchanges, queues, bindings, arguments, policies đúng bản thiết kế |
| Bảo mật | Producer/consumer đăng nhập đúng identity, write/read chỉ trên tài nguyên cho phép |
| Canary transport | Publish một message unique `eventId`, nhận confirm ACK, **không có mandatory return**, queue đích nhận đúng bytes/properties |
| Consumer ACK | ACK chỉ sau khi validate/process thành công; message được xem là hoàn tất ở queue |
| Business completion | Transaction ở đích đã **commit**; kết quả truy vấn theo eventId và business key khớp |
| Integrity | Checksum/schema/correlation/eventId đúng, không có unexpected messages hay duplicate business effects |
| Retry/DLX | Negative case đi đúng retry/parking path, không requeue vô tận hoặc drop không mong muốn |
| Quorum | Members/leader/majority healthy theo thiết kế HA |
| SLO | End-to-end latency, publish confirms, lag/backlog trong ngưỡng đã chốt |
| Phục hồi | Có sẵn rollback/roll-forward plan, giữ lại khả năng xử lý các event đã được chấp nhận |

Một chính sách ví dụ:

~~~text
GO:
  L1 + L2 + L3 + L4 đều PASS
  Không có critical alarm, missing confirmed event hoặc schema mismatch
  P95 E2E canary và real-synthetic nằm dưới SLO

NO-GO:
  Bất kỳ verify bắt buộc nào FAIL hoặc UNKNOWN sau timeout
  Có message vào sai queue/vhost, publisher returned/unconfirmed
  Consumer commit thất bại hoặc không chứng minh được kết quả
  Có nguy cơ mất message chưa đối soát
~~~

Với canary, “không thấy message trong 15 giây” là **FAIL/TIMEOUT** theo chính sách thử, không phải bằng chứng message đã mất. Trạng thái cuối của message có thể là pending/retry/unroutable/đã bị một consumer khác nhận; phải điều tra và đối soát trước khi retry hoặc rollback.

## 3. Preflight: kiểm tra node, cluster, listener, alarm

### 3.1. Các cấp health check chính thức

~~~bash
# Chạy trên RabbitMQ node/host được phép quản trị.
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q status
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics -q check_local_alarms
rabbitmq-diagnostics -q check_virtual_hosts
rabbitmq-diagnostics cluster_status
~~~

Đọc từng bước:

- `ping`: Erlang runtime tồn tại, CLI có khả năng kết nối/xác thực đến node.
- `status`: thông tin chi tiết node, resource statistics.
- `check_running`: ứng dụng RabbitMQ đang chạy (không stop/pause).
- `check_local_alarms`: không có resource alarms **trên node ấy**; cần xét thêm các nodes còn lại.
- `check_virtual_hosts`: kiểm tra trạng thái các vhosts.
- `cluster_status`: các nodes, mạng Erlang và tổng quan cluster.

**Không gộp các lệnh thành một bằng chứng cho thấy message được xử lý:** ngay cả khi tất cả trả exit code 0, producer vẫn có thể sai routing key hoặc consumer không truy cập được DB.

### 3.2. Health qua Management HTTP API

Nếu bật `rabbitmq_management`, RabbitMQ có endpoint:

~~~http
GET /api/health/checks/ready-to-serve-clients
~~~

Endpoint này trả `200` khi node phù hợp để phục vụ clients theo tổ hợp readiness checks (node in-service, AMQP/AMQPS listener và connection limit); trả `503` khi không đạt. Nó **không thực hiện consumer/producer business round trip**.

~~~bash
# Trong môi trường đã bật HTTPS và xác thực cho Management API:
# Chỉ minh họa endpoint, không lưu password trong lệnh.
curl --fail-with-body --silent --show-error \
  --user "$RMQ_MONITOR_USER" \
  "https://rabbit-node.internal:15671/api/health/checks/ready-to-serve-clients"
~~~

`curl --user "$RMQ_MONITOR_USER"` có thể yêu cầu nhập password tương tác tùy môi trường; trong CI nên dùng secret injection phù hợp và tránh in credentials. Không bật HTTP plaintext trên Internet chỉ để chạy health check.

**Tránh endpoint cũ:** `GET /api/aliveness-test` đã deprecated và thành no-op trên RabbitMQ hiện đại; `rabbitmqctl node_health_check` cũng không phù hợp làm phép thử giao dịch. Sử dụng health checks cụ thể và **canary do ứng dụng kiểm soát**.

### 3.3. Phạm vi phải có cả mọi node liên quan

| Hạng mục | Cần kiểm chứng trên đâu? |
| --- | --- |
| Liveness/readiness broker | Từng node đang rollout, và các nodes liên quan trong cluster |
| Listener TCP/AMQPS | Endpoint mà **client thực tế** dùng, gồm load balancer/DNS |
| Disk/memory alarms | Các nodes trong cluster, nhất là nodes chứa replicas |
| Quorum queue | Leader **và** các members/followers; majority hoạt động |
| Client authentication | Chính URI/vhost/TLS cert/username producer và consumer đang dùng |
| Business transaction | Ứng dụng mới triển khai **và** DB/service downstream thật |

Một Kubernetes readiness probe chỉ nhìn `localhost:5672` có thể pass dù TLS proxy, NetworkPolicy hoặc broker vhost credentials mà ứng dụng sử dụng đang sai. **Để đo path thực tế**, chạy một canary kết nối từ cùng network context/identity tương đương ứng dụng triển khai.

## 4. Kiểm tra topology và quyền trước khi gửi canary

### 4.1. Những thành phần cần so sánh với manifest

~~~mermaid
flowchart LR
    V["vhost: /orders"] --> X{"exchange: orders.events.x<br/>type=direct, durable"}
    X -->|"routing key=order.created"| Q[("queue: inventory.orders.q<br/>type=quorum, durable")]
    Q --> C["Inventory consumer<br/>read permission"]
    X -. "producer write permission" .-> P["Orders producer"]
    Q -. "DLX policy/arguments" .-> D{"inventory.parking.x"}
    D --> PQ[("inventory.parking.q")]
~~~

Kiểm tra:

1. `vhost` đúng; production vhost `/orders` khác `/`. URI AMQP có virtual host path phải encode đúng (`/%2F` cho vhost tên `/`).
2. Exchange đúng **tên, loại** (direct/topic/fanout/headers), durable và alternate-exchange nếu cần.
3. Queue đúng type (**classic/quorum/stream**), durable, arguments và thuộc đúng vhost.
4. Binding đúng source, destination, routing key/pattern. Một chữ sai có thể làm publisher returned.
5. Permissions đúng: producer có **write** trên exchange, consumer có **read** trên queue, provisioner có quyền configure/bind theo nhu cầu.
6. DLX, message TTL, delivery limit, overflow policy có chủ đích; không vô tình để `drop-head` cho critical events.
7. Queue consumers count và trạng thái application; **có consumer** không có nghĩa consumer xử lý/commit thành công.

Ví dụ các lệnh tham khảo trên broker:

~~~bash
rabbitmqctl list_vhosts name
rabbitmqctl list_exchanges -p /orders name type durable
rabbitmqctl list_queues -p /orders \
  name type durable messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p /orders
rabbitmqctl list_permissions -p /orders
rabbitmq-diagnostics cluster_status
~~~

**Lưu ý:** output cấp broker chỉ xác nhận **metadata và trạng thái tại thời điểm đọc**. Trong lúc deploy, rollout còn có thể đổi policies/bindings hoặc consumers reconnect; sau khi topology ổn định vẫn phải chạy thử gửi–nhận thật.

### 4.2. Quorum queue không chỉ là tên chứa chữ “quorum”

~~~bash
rabbitmq-queues quorum_status -p /orders inventory.orders.q
~~~

Kiểm tra leader, số members, trạng thái từng replica, node nào hiện diện và majority. `x-quorum-initial-group-size=3` là tham số khi khai báo **ban đầu**, không phải cam kết rằng mọi member hiện đều khỏe; classic queue nằm trong cluster ba nodes **không tự nhân bản** message.

**Không thử phá node trên production trong khâu smoke sau deploy.** Đối với kiểm thử failover thực, dùng môi trường staging có cluster tương ứng và kế hoạch fault injection đã được phê duyệt.

### 4.3. Phân biệt “provision” và “probe”

**Provisioner** có quyền cấu hình topology; chạy trước ứng dụng. **Probe runtime** nên có quyền tối thiểu để:

- `read` một queue canary chuyên dụng.
- `write` một exchange canary chuyên dụng.
- Không có quyền purge/delete queues production.
- Không tự tạo exchange/queue trên môi trường production.
- Không đọc dữ liệu nghiệp vụ không thuộc phạm vi kiểm tra.

**Không chạy `queueDeclare(...)` với username chỉ read/write** rồi giải quyết lỗi bằng cấp administrator. Với probe, dùng `queueDeclarePassive`/`exchangeDeclarePassive` để kiểm tra tài nguyên đã được provision; để xác minh binding, phải publish mandatory và nhận thật.

## 5. Thiết kế canary có thể kiểm chứng dữ liệu

### 5.1. Dùng một đường canary riêng, có tên tường minh

~~~mermaid
flowchart LR
    CI["Deployment verifier"] -->|"mandatory publish"| EX{"deploy.canary.x"}
    EX -->|"deploy.canary"| CQ[("deploy.canary.q")]
    CQ -->|"manual ACK"| CI
    EX -. "publisher confirm" .-> CI
~~~

Ví dụ vhost `/deployment-lab`:

| Tài nguyên | Giá trị ví dụ | Quyền/quy tắc |
| --- | --- | --- |
| Exchange | `deploy.canary.x`, direct durable | Provision trước |
| Queue | `deploy.canary.q`, durable classic | **Dành riêng** cho một probe run, không có consumer ứng dụng khác |
| Binding | Key `deploy.canary` | Bắt buộc đúng, kiểm thử bằng actual delivery |
| Canary identity | `deployment_probe` | Read queue, write exchange; không configure |
| Message | `eventId` UUID, `correlationId` UUID, SHA-256 body | Không chứa PII, có TTL hợp lý và ownership rõ ràng |
| Deadline | Ví dụ 15 giây | Timeout hữu hạn, tiêu chí RUN FAILED |

**Tại sao queue riêng?** Nếu canary `basic.get` từ queue nghiệp vụ thật, nó có thể lấy mất một delivery của business consumer; nếu dùng `purge` có thể xóa dữ liệu người dùng. Queue canary riêng cho phép test lặp mà không ảnh hưởng business data.

**Không tự động xóa queue canary** khi kiểm tra thất bại: còn message chưa ACK hoặc returned sẽ cần đối soát. Dọn đúng tài nguyên do pipeline sở hữu **sau khi** hoàn tất audit theo retention đã duyệt.

### 5.2. Dùng checksum để xác minh bytes, không chỉ body “có chữ”

Message canary gắn:

~~~json
{
  "eventId": "a77c5481-dbe7-4b4c-9149-a12da8fd43cd",
  "correlationId": "deploy-2026-11-28-xyz",
  "kind": "deployment-canary",
  "schemaVersion": 1,
  "sentAtUtc": "2026-11-28T07:45:00Z",
  "payload": "probe-only-no-business-effect"
}
~~~

Hash SHA-256 được tính từ **byte[] body chính xác** trước publish, gửi trong một header do probe đặt. Consumer phải đọc lại và so sánh **byte-by-byte hash** lẫn `messageId`, `correlationId`, content type, schema marker và payload parse được; không chỉ làm `contains("probe")`.

Checksum trong AMQP header giúp phát hiện **sai dữ liệu vô tình hoặc sai serializer**, **không phải chữ ký bảo mật**: nếu kẻ tấn công có quyền publish thì có thể đổi body và hash đồng thời. Muốn chống giả mạo cần HMAC/chữ ký ứng dụng, bảo vệ khóa riêng và xác thực đúng TLS/ACL.

### 5.3. Chọn độ bền theo mục tiêu cần kiểm chứng

- Canary để chứng minh đường truyền AMQP căn bản có thể dùng **classic durable queue + persistent message + confirms**, hạn chế khởi tạo Raft resources không cần thiết.
- Nếu cần thử **quorum replication/majority**, dùng queue quorum riêng đã được provision đúng và kiểm tra member health.
- Nếu production sử dụng **Spring JSON converter**, thêm một business synthetic message qua cùng converter/contract thật; raw byte canary **không** chứng minh converter hoạt động.
- Nếu là **stream**, phải dùng offset/consumer group semantics; đọc xong không làm record biến mất khỏi retained log.

Một canary transport “xanh” chỉ kết luận **canary path xanh**. Điều kiện L4 vẫn cần ứng dụng và dữ liệu nghiệp vụ.

## 6. Provision topology canary bằng Java Client

Bước này chạy **một lần trong giai đoạn provision** bằng account có `configure` trên các tài nguyên `deploy.canary.*`. Không đưa quyền cấu hình cho smoke-test runtime chỉ để lệnh declare thành công.

### 6.1. Dependency Java

Ví dụ dùng Java 17 và RabbitMQ AMQP 0-9-1 Java Client 5.x:

~~~xml
<!-- Phần dependencies của pom.xml cho ví dụ độc lập -->
<dependencies>
  <dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.38.0</version>
  </dependency>
</dependencies>
~~~

Chọn Java Client version đã được kiểm chứng với BOM, security policy và RabbitMQ release của dự án; `5.38.0` là một bản ổn định được dùng trong ví dụ tại thời điểm biên soạn, không nhất thiết là bản mới nhất ở thời điểm bạn đọc.

### 6.2. Lớp provisioner tách quyền

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class CanaryTopologyProvisioner {
    static final String EXCHANGE = "deploy.canary.x";
    static final String QUEUE = "deploy.canary.q";
    static final String ROUTING_KEY = "deploy.canary";

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + key);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory f = new ConnectionFactory();
        f.setUri(required("RMQ_PROVISION_AMQP_URI"));
        f.setConnectionTimeout(5_000);
        if (required("RMQ_PROVISION_AMQP_URI")
                .startsWith("amqps://")) {
            f.enableHostnameVerification();
        }

        try (Connection connection =
                 f.newConnection("deployment-canary-provisioner");
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            AMQP.Queue.DeclareOk declared = channel.queueDeclare(
                QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);
            System.out.printf(
                "Canary topology ready, queue=%s, messages=%d%n",
                declared.getQueue(), declared.getMessageCount());
        }
    }
}
~~~

**Giới hạn quyền:** ví dụ sử dụng một URI provisioner riêng; nếu cluster chạy AMQPS, chuẩn bị CA trust và xác minh hostname. `rabbitmqctl set_permissions`, topology provisioning trong IaC hoặc công cụ quản trị cũng được; điểm mấu chốt là **tạo đúng queue và binding một cách có chủ đích**, không tự động tái khai báo production queue với loại/arguments khác.

**Queue type:** canary ở trên tạo durable **classic** queue theo default type của vhost/broker (nếu có policy/default queue type khác, hãy kiểm tra kết quả và khai báo tường minh khi cần). Nó chỉ kiểm thử transport. Nếu muốn test quorum, tạo **queue khác** với `x-queue-type=quorum` trên cluster phù hợp; không sửa type của một queue đang tồn tại bằng cách redeclare.

## 7. Java Client: publish, confirm, receive, verify, ACK

Đây là **smoke test có giới hạn thời gian**, không phải long-running consumer. Chạy với URI môi trường của **probe identity**; chỉ một process này consume canary queue trong lúc test. Khi validation thất bại, chương trình **không ACK** message không hợp lệ, để delivery trở lại queue khi connection đóng cho operator điều tra.

### 7.1. Toàn bộ `DeploymentCanary.java`

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.HexFormat;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public final class DeploymentCanary {
    private static final String EXCHANGE = "deploy.canary.x";
    private static final String QUEUE = "deploy.canary.q";
    private static final String KEY = "deploy.canary";

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "Missing environment variable " + key);
        }
        return value;
    }

    private static String sha256(byte[] bytes) throws Exception {
        byte[] digest = MessageDigest
            .getInstance("SHA-256").digest(bytes);
        return HexFormat.of().formatHex(digest);
    }

    private static void verify(
            com.rabbitmq.client.Delivery delivery,
            String expectedId,
            String expectedCorrelation,
            byte[] expectedBody,
            String expectedHash) throws Exception {
        AMQP.BasicProperties props = delivery.getProperties();
        if (!expectedId.equals(props.getMessageId())) {
            throw new IllegalStateException("messageId mismatch");
        }
        if (!expectedCorrelation.equals(props.getCorrelationId())) {
            throw new IllegalStateException(
                "correlationId mismatch");
        }
        if (!"text/plain".equals(props.getContentType())) {
            throw new IllegalStateException("contentType mismatch");
        }
        Object headerHash = props.getHeaders().get("sha256");
        if (headerHash == null
                || !expectedHash.equals(headerHash.toString())) {
            throw new IllegalStateException("sha256 header mismatch");
        }
        byte[] actual = delivery.getBody();
        if (!MessageDigest.isEqual(actual, expectedBody)
                || !expectedHash.equals(sha256(actual))) {
            throw new IllegalStateException(
                "Canary body changed in transit");
        }
    }

    public static void main(String[] args) throws Exception {
        String uri = required("RMQ_PROBE_AMQP_URI");
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setConnectionTimeout(5_000);
        factory.setRequestedHeartbeat(30);
        factory.setAutomaticRecoveryEnabled(false);
        if (uri.startsWith("amqps://")) {
            factory.enableHostnameVerification();
        }

        String eventId = UUID.randomUUID().toString();
        String correlationId = UUID.randomUUID().toString();
        byte[] payload = (
            "deployment-canary|eventId=" + eventId
            + "|sentAtUtc=" + Instant.now()).getBytes(
                StandardCharsets.UTF_8);
        String expectedHash = sha256(payload);

        CountDownLatch received = new CountDownLatch(1);
        AtomicReference<Throwable> validationError =
            new AtomicReference<>();
        AtomicReference<String> returnReason =
            new AtomicReference<>();
        AtomicBoolean consumerAcked = new AtomicBoolean(false);

        try (Connection connection =
                 factory.newConnection("deployment-canary")) {
            // Mỗi callback/producer dùng channel riêng.
            try (Channel consumer = connection.createChannel();
                 Channel publisher = connection.createChannel()) {

                consumer.exchangeDeclarePassive(EXCHANGE);
                AMQP.Queue.DeclareOk queue =
                    consumer.queueDeclarePassive(QUEUE);

                // Queue DÀNH RIÊNG cho một run, không consumer khác.
                if (queue.getMessageCount() != 0
                        || queue.getConsumerCount() != 0) {
                    throw new IllegalStateException(
                        "Canary queue is not isolated/empty");
                }

                consumer.basicQos(1);
                DeliverCallback callback = (consumerTag, delivery) -> {
                    try {
                        verify(delivery, eventId, correlationId,
                            payload, expectedHash);

                        // ACK sau khi đã verify dữ liệu.
                        consumer.basicAck(
                            delivery.getEnvelope().getDeliveryTag(),
                            false);
                        consumerAcked.set(true);
                    } catch (Throwable failure) {
                        // Không ACK/NACK: khi channel đóng,
                        // broker requeue delivery chưa ACK.
                        validationError.set(failure);
                    } finally {
                        received.countDown();
                    }
                };
                consumer.basicConsume(QUEUE, false,
                    callback, tag -> {});

                publisher.confirmSelect();
                publisher.addReturnListener(returned ->
                    returnReason.set(returned.getReplyText()));

                AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .correlationId(correlationId)
                        .contentType("text/plain")
                        .deliveryMode(2)
                        .headers(Map.of(
                            "sha256", expectedHash,
                            "kind", "deployment-canary",
                            "schemaVersion", 1))
                        .build();

                long startNanos = System.nanoTime();
                publisher.basicPublish(
                    EXCHANGE, KEY, true, properties, payload);

                // Confirm chứng minh broker nhận publish,
                // mandatory return chứng minh route thất bại.
                publisher.waitForConfirmsOrDie(10_000);
                if (returnReason.get() != null) {
                    throw new IllegalStateException(
                        "Unroutable: " + returnReason.get());
                }

                if (!received.await(15, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Timed out waiting for canary delivery");
                }
                if (validationError.get() != null) {
                    throw new IllegalStateException(
                        "Canary integrity check failed",
                        validationError.get());
                }
                if (!consumerAcked.get()) {
                    throw new IllegalStateException(
                        "Consumer did not ACK canary");
                }

                long elapsedMs =
                    TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - startNanos);
                System.out.printf(
                    "PASS eventId=%s sha256=%s roundtripMs=%d%n",
                    eventId, expectedHash, elapsedMs);
            }
        }
    }
}
~~~

### 7.2. Vì sao code dùng hai channels?

RabbitMQ Java Client không khuyến nghị publish **đồng thời từ nhiều threads trên cùng một Channel**. Listener callback ACK trên consumer channel, main thread publish và chờ confirm trên publisher channel; không thao tác publish/ACK cross-thread bằng một channel dùng chung.

### 7.3. Điều mà chương trình thật sự chứng minh

| Bước | Bằng chứng |
| --- | --- |
| Connect bằng `RMQ_PROBE_AMQP_URI` | DNS/network/TLS/credential/vhost đủ để mở AMQP connection |
| Passive declare exchange/queue | Hai tài nguyên được provision trước, đúng tên/vhost |
| Queue rỗng và consumer count 0 trước test | Probe có khả năng nhận delivery độc quyền trong thời gian ngắn |
| `basicPublish(..., mandatory=true)` | Broker phải trả message nếu không route được |
| `waitForConfirmsOrDie` | Broker đã ACK publish, hoặc test thất bại nếu NACK/timeout |
| Return listener trống | Không có mandatory return cho publish thử này |
| Consumer nhận `eventId`/`correlationId` | Message thuộc đúng lượt thử |
| Body và SHA-256 khớp | Payload không đổi ngoài ý muốn |
| Consumer gửi `basicAck` thành công ở client | Delivery đã được client ACK theo giao thức |

**Cảnh báo quan trọng:** lời gọi `basicAck` là lệnh một chiều và **không có publisher-style confirm trả về consumer**. Do đó `consumerAcked=true` chứng minh chương trình đã gọi ACK mà không gặp lỗi đồng bộ; nó **không phải** chứng cứ tuyệt đối ACK được broker xử lý nếu network chết đúng lúc. Muốn chắc chắn queue không còn canary, có thể kiểm tra queue **sau khi consumer/channel đã đóng và broker ổn định**, đồng thời dùng durable business completion record cho những test cần mức tin cậy cao hơn.

Đoạn này **không tạo business effect**, không test DLX/schema của ứng dụng và **không** chứng minh “exactly-once”. Nó chỉ đo **một round trip từ cùng process**, vì `System.nanoTime()` không được trừ giữa các hosts/processes khác nhau.

### 7.4. Cách chạy an toàn

~~~text
1. Provision exchange, queue và binding bằng CanaryTopologyProvisioner
   với RMQ_PROVISION_AMQP_URI.
2. Cấp probe identity quyền write trên deploy.canary.x,
   read trên deploy.canary.q trong vhost đúng.
3. Bảo đảm chỉ một pipeline sở hữu queue này;
   nếu nhiều deployments chạy song song, cấp queue riêng mỗi run.
4. Set RMQ_PROBE_AMQP_URI bằng secret manager, không in ra CI logs.
5. Chạy DeploymentCanary, kiểm tra exit code=0 và một dòng PASS.
6. Thu thập eventId, hash, timestamps, status cho audit.
7. Nếu FAIL, giữ message/queue để điều tra; không purge tự động.
~~~

Ở các lệnh shell Windows/Linux, cách đưa secret vào environment khác nhau; **không đưa trực tiếp URI chứa password vào bản hướng dẫn hoặc pipeline logs**. Dùng `amqps://` khi đi qua mạng không tin cậy, kiểm tra CA/hostname và NetworkPolicy thực tế. Việc tạo topology nên là một migration/Helm/IaC step riêng, không gắn với producer application startup nếu user runtime thiếu `configure`.

## 8. Negative controls: kiểm tra test có thực sự phát hiện lỗi

Một smoke test “pass liên tục” cũng có thể là **false green**. Để đánh giá probe có phát hiện sai routing/data, chạy các negative controls **chỉ trong lab**:

| Case | Thay đổi có chủ đích | Kết quả đúng của probe |
| --- | --- | --- |
| N01 | Xóa binding `deploy.canary` | Có mandatory return, test FAIL dù confirm ACK |
| N02 | Truyền URI tới vhost không chứa resources | Passive declare lỗi và FAIL |
| N03 | Bỏ `write` khỏi exchange | `ACCESS_REFUSED`/channel error, FAIL |
| N04 | Bỏ `read` khỏi queue | Consume bị từ chối, FAIL |
| N05 | Thay `messageId` trước khi xác minh | Check event ID thất bại |
| N06 | Thay một byte body (lab harness) | SHA-256/byte comparison thất bại |
| N07 | Giữ một message cũ trong canary queue | Preflight queue-not-empty, FAIL thay vì ăn nhầm |
| N08 | Consumer không ACK | Lệnh/program có thể timeout hoặc queue còn unacked; không báo business success |
| N09 | RabbitMQ node mất AMQP listener | Connect/readiness FAIL |
| N10 | Cấu hình TLS trust sai | Handshake FAIL, không được bypass verification |

**Không chạy negative controls trên business queues production.** Dùng queue test riêng, test IDs giả và quyền có phạm vi. Mục đích là chứng minh test sẽ báo đỏ khi xảy ra lỗi thật, không làm sai dữ liệu sản xuất để “kiểm thử cho chắc”.

## 9. Spring AMQP: kiểm chứng consumer thật và database commit

Canary raw bytes đã trả lời câu hỏi “AMQP path hoạt động chưa?”. Bây giờ cần kiểm tra **mã ứng dụng vừa được triển khai**: serializer/JSON converter mới, event schema, listener container, retry rules, transaction, idempotency và kết quả business.

### 9.1. Không dùng một event giả làm phát sinh tác dụng ngoài ý muốn

Một **business synthetic event** cần có hợp đồng an toàn:

- `tenantId=deployment-test` hoặc sandbox entity được ứng dụng hỗ trợ **có chủ đích**; dữ liệu này không được kích hoạt thanh toán/giao hàng/thông báo người dùng thật.
- Có `eventId` và `orderId` duy nhất cho run, có dấu `synthetic=true` và thời hạn truy vết.
- Consumer đi qua **đúng handler/schema/transaction path cần kiểm thử**; không route một đường tắt bypass tất cả logic.
- Kết quả được lưu vào **bảng/audit record bền vững**, có thể query theo eventId sau khi listener ACK.
- Dọn bản ghi test theo retention/đối soát đã duyệt; **không tự xóa order production**.

**Nếu hệ thống chưa có safe synthetic mode, không đưa bừa `OrderCreated` vào luồng thật.** Ưu tiên staging có topology/DB tương đương, hoặc thiết kế một business probe được phê duyệt trước khi bật production canary.

### 9.2. Contract JSON tối thiểu

~~~json
{
  "eventId": "7ec9248b-19e1-4f7f-bdb2-fb94689dfb90",
  "orderId": "deploy-probe-2026-11-28-001",
  "tenantId": "deployment-test",
  "schemaVersion": 1,
  "synthetic": true,
  "occurredAtUtc": "2026-11-28T07:45:00Z",
  "sku": "PROBE-NO-STOCK",
  "quantity": 1
}
~~~

Định nghĩa record tương ứng:

~~~java
import java.time.Instant;

public record OrderCreatedEvent(
    String eventId,
    String orderId,
    String tenantId,
    int schemaVersion,
    boolean synthetic,
    Instant occurredAtUtc,
    String sku,
    int quantity
) {}
~~~

Ứng dụng có thể dùng Protobuf/Avro thay JSON; khi đó canary phải dùng **đúng serializer và schema registry version**. Không xác nhận schema bằng cách chỉ thấy delivery count tăng.

### 9.3. Consumer Spring AMQP tách transaction service

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryOrderListener {
    private final ObjectMapper mapper;
    private final InventoryEventService service;

    public InventoryOrderListener(
            ObjectMapper mapper,
            InventoryEventService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(queues = "inventory.orders.q")
    public void receive(Message message) throws IOException {
        OrderCreatedEvent event = mapper.readValue(
            message.getBody(), OrderCreatedEvent.class);

        if (event.eventId() == null
                || event.eventId().isBlank()
                || event.schemaVersion() != 1
                || event.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Invalid OrderCreated schema");
        }

        // @Transactional ở bean KHÁC:
        // khi method return, DB transaction đã commit.
        service.applyOnce(event);

        // Container AUTO ACK chỉ sau khi listener return thành công.
    }
}
~~~

Interface nghiệp vụ:

~~~java
public interface InventoryEventService {
    /**
     * Atomically:
     * - claim eventId bằng unique constraint;
     * - apply business side effect an toàn/idempotent;
     * - commit transaction rồi mới return.
     *
     * Trên tenant deployment-test, chỉ ghi audit/test state
     * theo chế độ đã được phê duyệt.
     */
    boolean applyOnce(OrderCreatedEvent event);
}
~~~

### 9.4. Ví dụ implement idempotency bền vững với PostgreSQL

Ví dụ này dùng PostgreSQL và Spring JDBC; schema tables phải được migration bằng công cụ DB được phê duyệt **trước khi chạy**:

~~~sql
CREATE TABLE inventory_received_events (
    event_id VARCHAR(64) PRIMARY KEY,
    order_id VARCHAR(128) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE inventory_probe_results (
    event_id VARCHAR(64) PRIMARY KEY
        REFERENCES inventory_received_events(event_id),
    order_id VARCHAR(128) NOT NULL,
    result VARCHAR(32) NOT NULL,
    committed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
~~~

Và một service **chỉ dành cho synthetic tenant** để không mô phỏng cập nhật tồn kho thật bằng các dòng lệnh SQL giả:

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SyntheticInventoryEventService
        implements InventoryEventService {
    private final JdbcTemplate jdbc;

    public SyntheticInventoryEventService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    @Transactional
    public boolean applyOnce(OrderCreatedEvent event) {
        if (!event.synthetic()
                || !"deployment-test".equals(event.tenantId())) {
            // Đây chỉ là một handler minh họa riêng cho canary.
            // App production cần handler thật cho event không synthetic.
            throw new IllegalArgumentException(
                "Synthetic handler only");
        }

        int inserted = jdbc.update("""
            INSERT INTO inventory_received_events(
                event_id, order_id, tenant_id)
            VALUES (?, ?, ?)
            ON CONFLICT (event_id) DO NOTHING
            """,
            event.eventId(),
            event.orderId(),
            event.tenantId());

        if (inserted == 0) {
            return false; // Already processed.
        }

        jdbc.update("""
            INSERT INTO inventory_probe_results(
                event_id, order_id, result)
            VALUES (?, ?, 'APPLIED')
            """,
            event.eventId(), event.orderId());

        return true; // Transaction commits at proxy boundary.
    }
}
~~~

**Ranh giới ví dụ:** lớp trên chỉ dùng cho synthetic events; nếu gắn nguyên nó vào queue production nhận cả events thật, events không synthetic sẽ bị từ chối. Để kiểm tra handler business thực, cần tích hợp nhánh synthetic **vào thiết kế đã phê duyệt** mà vẫn đi qua parser, validations, concurrency, DB transaction và idempotency giống luồng thật. Không để production consumer mặc định chỉ nhận canary.

Lý do dùng `@Transactional` ở **một Spring bean riêng**: Spring proxy mở và commit transaction khi `service.applyOnce` trở về; listener bên ngoài chỉ return sau khi commit thành công. Nếu đặt `@Transactional` ở method tự gọi trong cùng bean hoặc xử lý async sau khi listener return, phép kiểm tra commit/ACK có thể sai.

### 9.5. Đọc lại DB để xác minh hậu điều kiện

Sau khi đã publish eventId canary và chờ timeout hữu hạn, đọc **trạng thái bền vững**:

~~~sql
SELECT event_id, order_id, result, committed_at
FROM inventory_probe_results
WHERE event_id = :event_id;
~~~

Kỳ vọng:

1. Có **đúng một** row mang `event_id` đã phát; `result='APPLIED'`.
2. `order_id` khớp event gốc; `committed_at` hợp lệ.
3. Khi cố tình replay cùng `eventId` trong lab, không có business effect/row thứ hai; có thể có duplicate delivery nhưng unique constraint giữ kết quả một lần.
4. Số record **không** tăng vì eventId khác đã chạy cùng lúc; phép kiểm tra query đúng khóa.

**Không kết luận thành công chỉ từ việc listener in log “Received”**. Log có thể được ghi trước DB rollback; ngay cả metric `listener_invocations_total` cũng không bằng số durable business completions.

### 9.6. Spring RabbitTemplate publisher confirms và returns

Trong Spring AMQP cần dùng **correlated publisher confirms** và **mandatory returns** nếu routing quan trọng. Ví dụ cấu hình Boot:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 100
~~~

Các khóa trên dành cho Spring Boot phiên bản hỗ trợ chúng; verify `RabbitTemplate`, `CachingConnectionFactory` và listener factory thực tế, nhất là dự án có cấu hình tùy biến. `AUTO` trong Spring là ACK sau khi listener return bình thường; **không đồng nghĩa** RabbitMQ protocol `autoAck=true` khi vừa nhận.

Ví dụ publisher tạo `CorrelationData` để theo dõi kết quả:

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class CheckedBusinessPublisher {
    private final RabbitTemplate template;

    public CheckedBusinessPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishOrder(String payloadJson, String eventId)
            throws Exception {
        CorrelationData correlation =
            new CorrelationData(eventId);

        template.convertAndSend(
            "orders.events.x",
            "order.created",
            payloadJson,
            message -> {
                message.getMessageProperties()
                    .setMessageId(eventId);
                message.getMessageProperties()
                    .setContentType("application/json");
                message.getMessageProperties()
                    .setDeliveryMode(
                        org.springframework.amqp.core
                            .MessageDeliveryMode.PERSISTENT);
                return message;
            },
            correlation);

        var confirm = correlation.getFuture()
            .get(10, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Publish not ACKed: " + confirm.getReason());
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                "Unroutable: " + correlation.getReturned());
        }
    }
}
~~~

**Không lấy kết quả `confirm.isAck()` làm business success.** Sau đó vẫn phải chờ DB outcome như phần 9.5. Đồng thời, asynchronous callback/reply ordering và exception handling cần kiểm thử trên Spring AMQP version cụ thể; đoạn mẫu minh họa bounded wait cho **một publish canary**, không phải lựa chọn throughput tối ưu cho hàng triệu messages/s.

**Một điểm cần kiểm tra trong code thật:** việc dùng `convertAndSend` với String có thể tạo content-type/serialization không giống hợp đồng JSON nếu không thiết lập converter phù hợp. Với message schema quan trọng, dùng Jackson JSON converter hoặc gửi bytes đã serialize đúng chuẩn và xác nhận schema end-to-end.

## 10. Xác minh dữ liệu, định danh và tính nhất quán

### 10.1. Dữ liệu phải đối soát qua những mốc nào?

~~~mermaid
sequenceDiagram
    participant O as Orders DB + Outbox
    participant P as Publisher
    participant Q as RabbitMQ
    participant C as Inventory Listener
    participant D as Inventory DB
    O->>O: Commit eventId=evt-101
    O->>P: Outbox relay loads evt-101
    P->>Q: Publish evt-101
    Q-->>P: Publisher confirm ACK
    Q->>C: Delivery evt-101
    C->>D: Idempotent transaction
    D-->>C: Durable commit
    C-->>Q: Consumer ACK
    Note over O,D: So sánh eventId/payload/business effect
~~~

Với deployment canary, lưu:

| Trường | Vai trò |
| --- | --- |
| `deploymentId` | Phiên rollout/canary (log/traces, không Prometheus label theo từng run) |
| `eventId` | ID ổn định qua retry/redelivery, dùng dedup và reconciliation |
| `correlationId` | Gắn publisher/consumer spans cùng một thử nghiệm |
| `schemaVersion` | Xác minh producer/consumer tương thích |
| `occurredAtUtc` | Bắt đầu tính business latency theo định nghĩa |
| `payloadSha256` | So sánh wire bytes nếu message không có transform hợp lệ |
| `confirmedAt` | Broker xác nhận publish; **chưa** là business commit |
| `receivedAt` | Consumer bắt đầu xử lý, đo age |
| `committedAt` | DB transaction success, mốc E2E |
| `ackAttemptedAt` | Consumer gửi ACK; không có broker-side ACK-confirm |
| `terminalOutcome` | `COMPLETED`, `REJECTED`, `PARKED`, `PENDING`… |

### 10.2. Không sửa eventId/timestamp khi retry

Khi producer không nhận confirm, trạng thái có thể là **UNKNOWN**: broker có thể đã nhận publish nhưng ACK bị mất. Retry cùng business event cần:

- Giữ **eventId gốc**, `occurredAt` và nội dung nghiệp vụ không đổi.
- Consumer dùng **idempotency key** và durable uniqueness/transaction.
- Nếu retry qua DLX, Shovel hoặc republish app, không tự đặt `occurredAt=now` để làm ngắn E2E giả.
- Đối soát eventId có thể xuất hiện nhiều lần delivery nhưng **một business effect**.

Không có một thao tác nguyên tử xuyên **source outbox DB → RabbitMQ → destination DB** chỉ vì bật publisher confirms và consumer ACK. Đó là ba ranh giới giao dịch khác nhau.

### 10.3. Hash sau chuyển đổi schema

Nếu consumer có transform hợp lệ như JSON reorder keys, giải nén hoặc chuyển Protobuf version, **raw SHA-256 của body** không nhất thiết giữ nguyên. Cần chia hai phép đo:

1. **Transport canary:** cùng byte[] trước publish và sau delivery, SHA-256 phải khớp.
2. **Business synthetic:** parse schema và so sánh các **trường nghiệp vụ** (orderId, SKU, quantity, eventId, kết quả DB), cho phép transform đã được hợp đồng chấp nhận.

Không kết luận “data corrupt” chỉ vì JSON được normalize thứ tự field, nhưng cũng không bỏ kiểm tra wire bytes ở canary transport nơi không có transform.

## 11. Kiểm chứng routing, topology và tương thích phiên bản

### 11.1. Ma trận routing theo event type

Với exchange `orders.events.x` kiểu topic, các bindings có thể trông như sau:

| Event/routing key | Destination queue mong đợi | Kỳ vọng |
| --- | --- | --- |
| `order.created` | `inventory.orders.q` | Inventory nhận |
| `order.created` | `audit.orders.q` | Audit nhận **một bản riêng** |
| `order.cancelled` | `inventory.cancellations.q` | Inventory cancel flow |
| `invoice.created` | Không có binding tới inventory | Không tới Inventory |
| `order.malformed` | Error/rejected pathway theo contract | Không tạo business effect |

Nếu test chỉ publish/consume với default exchange `""` và routing key đúng tên queue, nó **không đi qua exchange/binding ứng dụng**, nên không đủ để kiểm chứng deployment mapping.

**Thực hành:** chạy một canary “routing matrix” bằng `mandatory=true` cho các key **phải route**, dùng queue canary độc lập bind cùng exchange với keys kiểm thử và xác minh từng ID ở destination mong đợi. Với key cố ý **không route**, kiểm tra `basic.return`/alternate exchange theo contract — không coi việc publisher confirm ACK là đích nhận.

### 11.2. Binding có thể đổi ngay sau khi check

Đọc `list_bindings` trước deploy chỉ là snapshot. Sau khi apply Helm/IaC/migration, phải:

1. Đọc lại metadata từ broker mục tiêu.
2. Chờ rollout ổn định, queue leader/consumer attach xong.
3. Publish canary qua routing key thật.
4. Kiểm chứng destination queue/consumer nhận ID.
5. Theo dõi thay đổi binding/policy trong khoảng quan sát sau deploy.

Nếu một rollout tạo exchange type khác với resource đã tồn tại, RabbitMQ có thể trả `PRECONDITION_FAILED` và đóng channel khi application tự declare. **Không xóa exchange/queue production để “khai báo lại cho sạch”**: có thể làm mất bindings và backlog. Phải lập migration topology có tương thích, dual-publish/dual-consume hoặc cutover được duyệt.

### 11.3. Schema producer và consumer

| Thay đổi | Rủi ro | Xác minh sau deploy |
| --- | --- | --- |
| Thêm JSON field optional | Consumer cũ có thể chấp nhận, nhưng converter tùy cấu hình | Old/new consumer deserialize cùng sample |
| Đổi tên field bắt buộc | Consumer cũ fail hoặc silently default | Contract test và DLQ monitor |
| Đổi `contentType` | Converter chọn sai format | Assert header và parser thật |
| Đổi `schemaVersion` | Consumer không biết version mới | Cả hai chiều tương thích theo rollout order |
| Đổi routing key | Message có thể unroutable | Mandatory returns, binding matrix |
| Đổi queue type classic → quorum | Không đổi trực tiếp trong place | Provision queue mới, chuyển dữ liệu có kế hoạch |
| Đổi DLX/retry policy | Event lỗi có thể drop hoặc loop | Negative E2E retry test |
| Đổi serialization Avro/Protobuf | Wire bytes/schema registry version thay đổi | Producer/consumer compatibility test |

**Rollout hai phía phải có chiến lược:** consumer tương thích event mới được đưa lên trước producer phát schema mới; nếu cần quay lại, version cũ vẫn phải hiểu events đang nằm trong backlog. Kiểm thử các **message từ phiên bản cũ còn trong queue** cùng message từ phiên bản mới.

## 12. Kiểm chứng retry, DLX và hành vi message lỗi

Một deployment có thể xử lý happy path thành công nhưng **mất message khi phát sinh lỗi** nếu DLX/retry sai.

~~~mermaid
flowchart LR
    P["Producer"] --> X{"orders.events.x"}
    X --> Q[("inventory.orders.q")]
    Q -->|"ACK after commit"| DB["Inventory DB"]
    Q -->|"reject/nack requeue=false"| DLX{"inventory.retry.x"}
    DLX --> RQ[("inventory.retry.q<br/>TTL/backoff")]
    RQ -->|"expire / route back"| Q
    Q -->|"permanent/hết lượt"| PX{"inventory.parking.x"}
    PX --> PQ[("inventory.parking.q")]
~~~

### 12.1. Lần lượt thử 3 loại lỗi

| Loại sự kiện lỗi | Cách tạo trong staging/lab | Kết quả đúng |
| --- | --- | --- |
| **Transient**: DB tạm không sẵn sàng | Inject timeout kiểm soát | Retry có giới hạn, không requeue vô hạn, cuối cùng commit |
| **Permanent**: schema/validation sai | Payload thiếu field bắt buộc | Reject không requeue, vào parking/DLQ đã cấu hình |
| **Duplicate** sau ACK nguồn thất lạc | Publish lại cùng eventId | Không có business effect lần hai; ACK delivery trùng |

Kiểm tra:

- Queue có DLX binding đúng và destination queue tồn tại.
- Retry có `TTL/backoff` và **max attempts** hoặc delivery limit phù hợp.
- DLX/quorum at-least-once delivery semantics nếu dùng, target queue có năng lực nhận.
- `x-death` (nếu có dead-letter events) phản ánh queue/reason, không coi nó là toàn bộ số lần xử lý nội bộ Spring Retry.
- Parking queue có retention/monitoring và runbook replay; không lặng lẽ purge.
- Mỗi `eventId` có terminal outcome được ghi nhận, không phải biến mất khỏi main queue là thành công.

**Chỉ thực hiện lỗi chủ động trên test vhost/queue hoặc synthetic events đã được thiết kế.** Không tắt database production, reset nodes hoặc phát poison payload vào business flow để chạy smoke “cho đầy đủ”.

### 12.2. ACK và NACK có những nghĩa khác nhau

| Hành vi consumer | Tác dụng | Cạm bẫy |
| --- | --- | --- |
| `basicAck(tag,false)` sau commit | Mark delivery hoàn tất ở queue | Nếu ACK trước DB commit có nguy cơ mất business event |
| `basicNack(tag,false,true)` | Requeue/redelivery | Nếu lỗi permanent có thể tạo hot loop |
| `basicNack(tag,false,false)` | Reject/không requeue | Nếu không có DLX, message có thể bị drop |
| Mất connection khi còn unacked | Broker có thể redeliver | Có thể duplicate do DB đã commit trước khi ACK mất |
| `autoAck=true` | Broker coi delivery thành công ngay khi giao | Không kiểm chứng business processing |

Trong Spring `AcknowledgeMode.AUTO`, container ACK khi listener return thành công và reject/nack theo error handler/requeue policy khi lỗi. Nó **không phải** AMQP protocol auto ACK. Trong post-deploy test, kiểm tra bean/config thực tế và đường đi của exception, không suy từ tên một property duy nhất.

### 12.3. Quorum queue delivery limit và poison message

Quorum queue có thể quản lý `delivery-limit`; những delivery redeliver quá nhiều lần có thể bị dead-letter hoặc dropped tùy topology và policy. Trong staging, tạo một poison event có `eventId` duy nhất rồi kiểm tra:

1. Số lượt reject/requeue phù hợp.
2. Nó vào **parking queue thật** chứ không biến mất khỏi mọi queue.
3. Không có vòng lặp DLX → source queue vô hạn.
4. Main queue tiếp tục phục vụ events hợp lệ khác.
5. Cảnh báo DLQ/parking tăng theo ngưỡng vận hành.

**Không thay đổi `delivery-limit`/overflow policy trong production chỉ để bài test pass.** Những chính sách đó ảnh hưởng dữ liệu thật và cần change control.

## 13. Xác minh cluster, quorum và khả năng phục hồi

### 13.1. Phân biệt readiness với redundancy

Một queue `quorum` có thể publish/consume được khi đủ majority, nhưng **không chắc đang ở trạng thái redundancy lý tưởng**. Ví dụ thiết kế có ba members A/B/C; nếu một member offline, canary vẫn pass trên A/B còn sống nhưng khả năng chịu thêm một lỗi đã giảm.

~~~text
Expected: 3 quorum members across 3 RabbitMQ nodes
Actual:   leader A, follower B, follower C
GO:       all members healthy, majority available, no alarm

Degraded: leader A, follower B, C offline
Decision: transport canary may PASS but HA gate may FAIL
~~~

Quan sát:

~~~bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status \
  -p /orders inventory.orders.q
rabbitmqctl list_queues -p /orders \
  name type messages_ready messages_unacknowledged consumers
~~~

**Không dùng check này cho stream như thể nó là quorum work queue**: stream có leader/replica/retention và offset semantics riêng. Với native stream use case, kiểm tra `rabbitmq-streams stream_status` cùng consumer group/offset lag; record được giữ sau khi consumer đọc, nên `messages_ready` của work queue không đại diện stream backlog.

### 13.2. Quorum failover là một test riêng

Khi muốn chứng minh rollout chịu được mất một member:

1. Tạo **cluster staging ba nodes thật**, queue quorum có ba members healthy.
2. Gửi tập events có eventId và publisher confirms.
3. Dừng một node/leader **trong staging** theo fault injection được cho phép.
4. Quan sát election, publisher reconnection, consumer redelivery, DB idempotency.
5. Khôi phục node, kiểm tra member catch-up và backlog drain.
6. Đối soát **toàn bộ confirmed event IDs**, không chỉ dựa vào một canary PASS sau hồi phục.

Đó không phải health probe chạy mỗi lần Kubernetes liveness check; phải là bài **resilience/integration test** định kỳ hoặc trước release có rủi ro. Tránh tự động kill node production trong gate mỗi deploy.

### 13.3. DLX và source khác cluster

Nếu có Shovel/Federation/bridge liên-cluster, canary trên broker A không chứng minh broker B đã nhận event. Phải theo dõi:

- **Source broker:** producer confirm, message ready/unacked ở dedicated source queue.
- **Shovel/Federation/bridge:** worker status, reconnect, retry.
- **Destination broker:** destination queue/consumer nhận eventId.
- **Destination DB:** business commit, idempotency.

Shovel `on-confirm` có thể gửi trùng khi destination đã confirm nhưng source ACK thất lạc. Với nhiều brokers, ghi eventId/occurredAt xuyên suốt và **đối soát ở đích**, không coi nguồn ACK là end-to-end success.

## 14. Observability: chứng minh bằng metrics chứ không chỉ một dòng PASS

### 14.1. Metrics từ broker

Bật exporter trong môi trường quản trị được phê duyệt:

~~~bash
rabbitmq-plugins enable rabbitmq_prometheus
~~~

RabbitMQ Prometheus plugin thường expose trên port `15692`. Với nhiều queues, dùng `/metrics` tổng hợp hoặc `/metrics/detailed` có lọc families/vhost/queue để hạn chế overhead; không scrape `/metrics/per-object` bừa bãi trên cluster có hàng trăm nghìn resources.

Ví dụ:

~~~text
GET /metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics&vhost=%2Forders&queue=^inventory%5C.orders%5C.q$
~~~

Trong ví dụ, `vhost` phải biểu diễn vhost thực (ở đây `/orders`) theo cách URI-encode đúng của endpoint; phần `queue` dùng regex đã encode ký tự backslash. Trong deployment pipeline, hãy dùng URL builder/HTTP client thay vì tự nối các chuỗi chứa reserved characters.

Một số metrics RabbitMQ ở detailed endpoint:

| Metric | Ý nghĩa | Cần quan tâm khi deploy |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Message còn chờ giao | Backlog đột tăng sau rollout |
| `rabbitmq_detailed_queue_messages_unacked` | Message đã giao nhưng chưa ACK | Listener/DB/transaction bị kẹt |
| `rabbitmq_detailed_queue_messages_acked_total` | Tổng delivery được consumer ACK | Thông lượng xử lý cấp queue |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Số message redelivered | Consumer crash/retry/ACK thất lạc |
| RabbitMQ disk free / alarm metrics | Node/resource pressure | Publisher có thể bị block |
| RabbitMQ connections/channels/consumers | Phía client reconnect | Bất thường khi rollout |

**Các metric names/labels phụ thuộc exporter version và family đang scrape**, phải xác minh từ `/metrics/detailed` thực tế trước khi tạo dashboard/alert. Cũng cần chú ý queue statistics từ broker không chứng minh DB đã commit.

### 14.2. Application metrics sau commit

Một dashboard deployment nên có:

| Tín hiệu | Điểm đo |
| --- | --- |
| `orders.outbox.pending`, tuổi outbox lâu nhất | Producer/Orders DB |
| `orders.publisher.confirmed`, `publisher.returned` | RabbitTemplate/Java Client producer |
| `inventory.processing.success` | Sau durable DB commit, eventId đã dedup |
| `inventory.processing.duplicate` | Idempotency service |
| `inventory.processing.failure` | Consumer error handler |
| `inventory.business.e2e` Timer/histogram | `committedAt - occurredAt` của event gốc |
| DLQ/parking depth | RabbitMQ |
| Synthetic probe pass/fail | Deployment verifier và audit record |
| Last successful canary time | Nguồn trạng thái riêng, không metric label theo eventId |

**Đừng đưa từng `eventId`, `orderId`, `deploymentId` vào Prometheus labels.** Mỗi event làm một time series sẽ gây cardinality explosion. Đặt IDs trong structured logs/traces/DB audit, chỉ dùng labels có tập giá trị nhỏ: `service`, `event_type`, `outcome`, `environment`.

### 14.3. PromQL mẫu: ACK và backlog

~~~promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/orders", queue="inventory.orders.q"
}
+
rabbitmq_detailed_queue_messages_unacked{
  vhost="/orders", queue="inventory.orders.q"
}
~~~

ACK rate 5 phút:

~~~promql
sum(
  rate(
    rabbitmq_detailed_queue_messages_acked_total{
      vhost="/orders", queue="inventory.orders.q"
    }[5m]
  )
)
~~~

Redelivery rate 5 phút:

~~~promql
sum(
  rate(
    rabbitmq_detailed_queue_messages_redelivered_total{
      vhost="/orders", queue="inventory.orders.q"
    }[5m]
  )
)
~~~

Với low-traffic canary, rate 5 phút có thể quá thưa để kết luận mỗi event đã được nhận: hãy dùng **event ID exact-match trong durable audit** cho pass/fail, còn Prometheus để phát hiện xu hướng/ảnh hưởng toàn hệ thống.

### 14.4. E2E latency và deadline

Định nghĩa business SLO:

\[
L_{\mathrm{business}} = t_{\mathrm{destination\;DB\;commit}}
                       - t_{\mathrm{source\;event\;commit}}
\]

Trong canary dùng cùng process Java, `roundtripMs` đo khoảng publish → consume → ACK attempt theo local monotonic clock; **không** tính thời gian source DB outbox, transform, downstream DB commit của ứng dụng. Vì vậy không thay nó cho business E2E.

Khi đo E2E trên nhiều hosts, dùng timestamp UTC có đồng bộ NTP/chrony; khi đo duration trong cùng process, ưu tiên `System.nanoTime()`. Không trừ nanosecond monotonic clocks giữa hai máy.

**SLO gồm cả message không hoàn tất:** histogram chỉ có successful samples có thể trông rất đẹp khi consumer chết hẳn (không có sample mới). Thêm **outstanding event age** hoặc một phép đối soát outbox IDs chưa có completion sau deadline.

## 15. Tự động hóa deployment gates trong CI/CD

Một quy trình kiểm chứng tốt tách bước **triển khai hạ tầng**, **đưa ứng dụng lên**, **thử transport canary**, **thử business synthetic**, **xác minh metrics**.

~~~mermaid
flowchart TD
    A["Preflight manifest + backup/rollback plan"] --> B["Apply topology/policies có kiểm soát"]
    B --> C["Rollout broker/app theo chiến lược"]
    C --> D{"L1 broker readiness<br/>L2 topology/ACL"}
    D -->|FAIL| STOP["NO-GO: giữ log, điều tra, rollback/roll-forward"]
    D -->|PASS| E{"L3 canary publish/receive<br/>confirm + checksum"}
    E -->|FAIL| STOP
    E -->|PASS| F{"L4 business synthetic<br/>DB commit + dedup"}
    F -->|FAIL| STOP
    F -->|PASS| G{"Metrics/SLO/alarms<br/>ổn định trong cửa sổ quan sát"}
    G -->|FAIL| STOP
    G -->|PASS| GO["GO: mở traffic/canary rollout tiếp"]
~~~

### 15.1. Phân chia responsibility

| Stage | Chủ sở hữu | Bằng chứng |
| --- | --- | --- |
| Provision topology | IaC/DBA/messaging platform | Apply result, definitions diff, queue types |
| Broker readiness | Platform/SRE | Node/cluster health, alarms, quorum member health |
| Canary transport | Deployment pipeline | EventId/hash/pass, bounded latency, queue name/vhost |
| Business synthetic | Service owner | Durable DB result và ID reconciliation |
| Monitoring gate | SRE + service owner | P95/P99, DLQ, resource headroom, error rate |
| Promotion/rollback | Release manager | GO/NO-GO decision, timestamps, owner |

### 15.2. Pseudocode một pipeline

~~~yaml
stages:
  - stage: provision
    actions:
      - verify_runtime_parameters_and_topology
      - apply_reviewed_declarative_changes
      - verify_queue_types_and_bindings
  - stage: deploy
    actions:
      - rollout_service_in_small_batch
      - wait_for_application_readiness_with_timeout
      - rabbitmq_health_and_resource_checks
  - stage: verify_transport
    actions:
      - run_one_shot_deployment_canary_with_protected_amqp_uri
      - require_confirm_ack_and_no_mandatory_return
      - compare_message_id_correlation_id_sha256
  - stage: verify_business
    actions:
      - publish_synthetic_order_with_unique_event_id
      - poll_durable_inventory_result_until_deadline
      - verify_one_business_effect_and_schema
  - stage: monitor
    actions:
      - observe_errors_queue_lag_dlq_alarms_and_slo
  - stage: decide
    policy:
      on_all_pass: promote_next_batch
      on_failure_or_unknown: halt_and_investigate
~~~

Đây là **workflow minh họa**, không phải một GitHub Actions/GitLab YAML có thể dán và tự chạy. Từng action phải map vào command/job của hạ tầng và đi kèm permission/timeout/log redaction/owner phù hợp.

### 15.3. Kubernetes: không dùng E2E canary làm liveness mỗi 10 giây

**Không chạy publish/consume mỗi lần `livenessProbe`**:

- Có thể tạo nhiều canary messages khi cluster thay pods hoặc probe chạy song song.
- Dễ gây restart loop khi DB downstream lỗi tạm, trong khi RabbitMQ node vẫn khỏe.
- Test làm mutation nhưng chạy tần suất rất cao, làm nhiễu business SLO.
- Probe không được thiết kế ownership/cleanup có thể cạnh tranh consumer và leak queue.

Thiết kế hợp lý hơn:

- **Liveness/readiness**: dùng RabbitMQ health check phù hợp hoặc app readiness để quyết định pod phục vụ traffic; timeout/failureThreshold đủ tránh flap.
- **Post-deploy one-shot Job**: chạy canary L3 + L4 **một lần theo release**, có giới hạn số lần retry, deadline và artifact kết quả.
- **Continuous synthetic monitoring**: một job riêng có lịch/quota/TTL rõ ràng, không gắn với kubelet liveness; cần owner và cảnh báo thực.

Ví dụ tham khảo thao tác rollout (tên/namespace là placeholder):

~~~bash
# Ở CI đã có kubeconfig/RBAC hợp lệ, dự án cần thay tên thật:
kubectl rollout status deployment/inventory -n messaging \
  --timeout=180s

# Sau đó chạy deployment canary one-shot trong đúng network namespace,
# không coi rollout status SUCCESS là đã test RabbitMQ round trip.
~~~

**Không bắt pipeline trực tiếp dùng account `administrator`** chỉ để xem readiness; tách account để probe data plane, monitor API và topology provision.

### 15.4. Khi nhiều releases cùng deploy

Nếu hai pipelines cùng đọc một queue canary, một run có thể consume message của run khác rồi báo checksum mismatch hoặc mất message. Các phương án:

1. **Serialize** deployments cùng environment bằng release lock, mỗi lần chạy độc quyền queue.
2. Provision **một queue riêng mỗi release** và binding tách biệt theo namespace `deploy.probe.<release>`; cấp permissions hạn chế.
3. Dùng correlation/event IDs trong metadata cùng audit logs để phát hiện việc cross-run.
4. Không dùng một queue ephemeral tự sinh tên rồi giả định nó có durable backlog khi service offline.
5. Đặt chính sách cleanup rõ ràng; không xóa queue đang chứa message chưa ACK hoặc đã được operator đưa vào trạng thái điều tra.

**Một canary khó kiểm soát ownership có thể tạo lỗi giả** khiến rollback không cần thiết. Việc cô lập bài thử là một phần thiết kế reliability.

## 16. Rollback, roll-forward và xử lý kết quả UNKNOWN

### 16.1. Không phải lỗi nào cũng xử lý bằng rollback tức thì

| Tình trạng | Quyết định gợi ý | Lý do |
| --- | --- | --- |
| L1 readiness fail, pod mới chưa nhận traffic | Dừng rollout; khôi phục cấu hình/số node | Broker không đủ sức phục vụ |
| L2 sai binding/routing sau topology migration | Tạm dừng producer mới; sửa topology có kiểm soát | Rollback app đơn thuần có thể chưa phục hồi binding |
| L3 mandatory return | NO-GO, sửa binding/vhost/exchange | Confirm ACK không chứng minh vào queue |
| L3 timeout, publish outcome không rõ | Đánh dấu UNKNOWN, đối soát eventId | Retry mù có thể tạo duplicate |
| L4 DB commit/schema mismatch | Dừng rollout app mới; kiểm tra backward compatibility | Schema/event đã phát không tự biến mất |
| Quorum degraded, canary transport vẫn pass | Chặn promotion theo HA gate | Đã giảm redundancy, có nguy cơ mất majority |
| DLQ tăng sau deploy | Tạm dừng tăng traffic, điều tra payload/schema | Main queue giảm không đồng nghĩa dữ liệu đã xử lý |
| E2E P95 tăng nhẹ nhưng còn trong budget | Theo dõi trong observation window | Một canary nhanh không thay dữ liệu xu hướng |
| Critical alarm, publisher bị block | NO-GO; khôi phục resource headroom | Broker bảo vệ disk/memory khỏi cạn |

**Không dùng “rollback” như một lệnh xóa queue hoặc purge backlog.** Dữ liệu message đã được publisher-confirmed có thể còn nằm ở queue cũ, retry/DLQ hoặc đã được consume; việc cài lại phiên bản application **không rollback được những thay đổi này**.

### 16.2. Những bước an toàn khi phải dừng rollout

1. **Đóng băng promotion**: không tiếp tục đưa phiên bản mới lên nhiều pods/nodes.
2. **Giữ thông tin**: deployment ID, event IDs, producer confirms/returns, logs/traces, schema version, queue/DLQ depths, node alarms.
3. **Xác định message đã được chấp nhận**: trạng thái outbox, broker confirms, destination business outcomes.
4. **Chọn hành động dữ liệu**: sửa topology rồi replay; consumer phiên bản tương thích cũ; chuyển event vào parking có kiểm soát; hoặc rollback service binary nếu dữ liệu/schema cho phép.
5. **Không ACK/drop để “làm sạch”**: nếu consumer chưa commit, message phải còn đường redelivery/parking phù hợp.
6. **Đối soát và chạy lại canary** sau khi sửa; không bỏ qua các checks vì đã chạy trước thay đổi.
7. **Ghi rõ partial success**: nếu consumer mới đã commit một phần events, không chạy lại side effects cho cùng eventId.

### 16.3. Blue/green và rolling deployment không tự tạo fan-out

Nếu hai phiên bản consumer cũ/mới **cùng subscribe một queue**, chúng là **competing consumers**. Không có gì bảo đảm mỗi event sẽ được cả hai phiên bản xử lý; dùng shared queue không phải shadow traffic.

Để thử new consumer mà không tác động old consumer:

- Tạo **shadow queue** riêng bind cùng exchange (chỉ dành cho dữ liệu cho phép), xử lý vào shadow DB/sink không tạo side effects.
- Hoặc replay một tập event IDs đã được khử PII trong staging.
- Hoặc dùng dual-read/dual-write theo chiến lược migration được phê duyệt.
- **Không** tạo hai consumers trên cùng queue rồi so sánh số event như thể mỗi bên đều nhận đủ.

Khi promote green, phải xác nhận ordering/idempotency và có kế hoạch chuyển outstanding messages. Không đổi queue type hoặc schema break in-place chỉ vì deployment manifest được apply thành công.

## 17. Bảo mật và vận hành canary

### 17.1. Tài khoản tối thiểu

| Identity | Quyền nên có | Quyền không cần |
| --- | --- | --- |
| `topology_provisioner` | Configure/write/read cần thiết trên `deploy.canary.*` theo migration | Cluster-wide administrator cho runtime |
| `deployment_probe` | Write `deploy.canary.x`, read `deploy.canary.q` | Purge/delete queues nghiệp vụ |
| `orders_publisher` | Write `orders.events.x` | Read toàn bộ queues |
| `inventory_consumer` | Read `inventory.orders.q` | Configure tất cả exchanges |
| `metrics_reader` | Monitoring API/Prometheus theo RBAC | AMQP publish/consume business data |
| `business_probe` | Thao tác synthetic tenant cụ thể, xem audit test | Bypass mọi validation production |

Đặt ACL theo **vhost và resource regex**. Trong RabbitMQ, thứ tự khi cấp permission là `configure write read`. Ví dụ minh họa **chỉ chạy sau khi đã tạo user/vhost**:

~~~bash
# Trên broker lab với đúng vhost /deployment-lab:
rabbitmqctl set_permissions -p /deployment-lab \
  deployment_probe '^$' '^deploy\.canary\.x$' '^deploy\.canary\.q$'
~~~

Quyền publish vào exchange mặc định `amq.default` khác quyền publish vào exchange `deploy.canary.x`; không cấp write toàn vhost khi chỉ một exchange canary là đủ. Việc passive declaration có thể cần khả năng kiểm tra existence theo protocol/ACL, nên xác minh dưới **đúng probe identity**, không chỉ admin.

### 17.2. Secrets và TLS

- Dùng `amqps://` với CA/hostname verification trong mạng không tin cậy; không coi `--insecure` hoặc tắt peer verification là cách khắc phục production.
- Cất URI/password trong secret manager, không ghi nguyên văn vào stdout, CI variables hiển thị, ticket, dashboard hoặc metrics labels.
- Vhost path cần percent-encoding; vhost tên `/` là `/%2F` trong URI AMQP khi ghi tường minh.
- Dùng tên connection ổn định như `deployment-canary` để tracing, **không** đưa thông tin nhạy cảm vào client-provided connection name.
- Cách lưu SHA-256/eventId vào audit logs cũng cần giới hạn retention và quyền truy cập; đừng log toàn bộ payload chứa PII.
- NetworkPolicy/firewall của canary phải tương đương với các app muốn kiểm tra. Một canary chạy trực tiếp trên broker node có thể pass trong khi pod ứng dụng không thể kết nối.

### 17.3. Quotas, cleanup và concurrency

- Mỗi canary gửi **số lượng nhỏ, có giới hạn** (ví dụ một message mỗi lượt kiểm tra), không làm thử tải.
- Không purge queue production hoặc delete bindings được ứng dụng sở hữu khi test fail.
- Không đặt TTL rất ngắn khiến canary expire trước deadline dưới tải thực, tạo false negative không rõ nguyên nhân.
- Không đặt TTL quá dài vô hạn mà không có runbook cleanup; thông điệp canary lỗi có thể tích lũy và chiếm disk.
- Khi test fail, giữ evidence trong khoảng điều tra, rồi chỉ dọn đúng `deploy.canary.*` với ownership được chứng minh.
- Tách canary queue/prefix cho mỗi environment hoặc serialize releases; tránh consumer cạnh tranh giữa pipelines.

## 18. Ma trận integration test sau triển khai

| ID | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| D01 | Broker start đúng release | `ping/status/check_running` trên node mục tiêu PASS |
| D02 | No resource alarms | `check_local_alarms` và cluster metrics không có alarm cần chặn |
| D03 | AMQP/AMQPS readiness | Health API đúng, canary connect từ network context thật |
| D04 | Sai vhost | Passive declare/consumer FAIL có lý do, không báo false green |
| D05 | Missing exchange | Passive exchange declare FAIL, không tạo exchange ngầm |
| D06 | Missing binding | Mandatory return được phát hiện, ngay cả khi publish confirm ACK |
| D07 | Producer thiếu write | `ACCESS_REFUSED`, gate NO-GO |
| D08 | Consumer thiếu read | Consume bị từ chối, gate NO-GO |
| D09 | Happy path canary | `eventId`/`correlationId`/SHA-256 khớp, client ACK sau validate |
| D10 | Canary queue còn message cũ | Preflight FAIL, không consume nhầm |
| D11 | Hai canary chạy đồng thời | Release lock/queue isolation tránh cross-run |
| D12 | Schema version không tương thích | Deserialize/validation FAIL, ghi lại lỗi rõ ràng |
| D13 | Business synthetic commit | DB có đúng một durable result theo eventId |
| D14 | Business duplicate event | Re-delivery/replay không tạo effect lần hai |
| D15 | DB rollback tạm thời | Không ACK trước commit, có retry/backoff phù hợp |
| D16 | Poison event | DLX/parking nhận dữ liệu lỗi, không loop vô hạn |
| D17 | Quorum replica degraded | HA gate phát hiện dù transport canary có thể PASS |
| D18 | Publisher confirm timeout | Outcome UNKNOWN, không tự kết luận publish thất bại chắc chắn |
| D19 | Disk alarm trong staging | Publisher blocked được ghi nhận, không coi health PASS là business PASS |
| D20 | Chuyển schema qua rolling deploy | Old backlog và new producer events đều được consumer hỗ trợ |
| D21 | Shovel/Federation tới broker thứ hai | Destination broker + DB outcome được kiểm chứng độc lập |
| D22 | Thời gian E2E vượt deadline | Gate NO-GO theo SLO, có trace/eventId phục vụ điều tra |
| D23 | Mất broker node trong staging | Quorum/failover/reconnect trong RTO, integrity giữ nguyên |
| D24 | Sau rollback/roll-forward | Chạy lại L1–L4, không dựa vào kết quả cũ |

**Không phải mỗi deploy đều chạy fault injection D17/D19/D23 trong production.** Chia thành hai cấp:

1. **Bắt buộc trong mỗi rollout:** health, topology, ACL, happy-path canary, business synthetic, metrics gate, audit (D01–D14 và các ca phù hợp).
2. **Định kỳ trong staging/pre-release:** missing binding/permissions, DB fail/retry, DLX, node failover, disk alarm và backward-compatibility tests.

Mọi test phải ghi kết quả **PASS/FAIL/UNKNOWN** riêng, không gom tất cả vào một boolean mà không biết trường hợp nào chưa thực thi.

## 19. Runbook điều tra khi kiểm tra sau deploy thất bại

~~~mermaid
flowchart TD
    S["Deployment canary FAIL"] --> H{"Broker readiness/alarm OK?"}
    H -->|Không| INFRA["Node/version/cluster/disk/memory"]
    H -->|Có| T{"Vhost/exchange/queue/binding đúng?"}
    T -->|Không| META["Provisioner/policy/queue-type mismatch"]
    T -->|Có| P{"Publisher confirm ACK<br/>và no return?"}
    P -->|Không| PUB["Write ACL, routing, connection,<br/>publisher blocked/timeout"]
    P -->|Có| C{"Consumer nhận ID/checksum đúng?"}
    C -->|Không| CON["Read ACL, competing consumer,<br/>binding, schema, connection"]
    C -->|Có| DB{"Business DB commit đúng?"}
    DB -->|Không| APP["DB rollback, serialization,<br/>retry, idempotency, DLQ"]
    DB -->|Có| OBS["Metrics, HA, SLO, GO/NO-GO"]
~~~

### Trình tự chẩn đoán thực tế

1. **Đọc lỗi đầu tiên** của pipeline (network, 403/ACCESS_REFUSED, return, confirm timeout, consumer timeout, checksum mismatch, DB result missing).
2. So sánh URI/vhost TLS và target DNS với manifest; một hostname chỉ đến cluster cũ là lỗi triển khai nghiêm trọng.
3. Đọc rabbitmq-diagnostics health và alarms; không sửa nhầm binding khi publisher bị disk-blocked.
4. Đối chiếu exchange, binding, routing key, queue type, DLX và users/permissions từ broker.
5. Tìm `eventId` trong publisher audit, RabbitMQ delivery logs/metrics, destination consumer logs và DB audit.
6. Phân loại trạng thái: **NOT_PUBLISHED**, **CONFIRMED**, **ROUTED**, **DELIVERED**, **COMMITTED**, **PARKED**, **UNKNOWN**.
7. Nếu có confirm nhưng không có delivery, kiểm tra mandatory returns, cạnh tranh consumer, DLX/TTL, queue unavailable/overflow.
8. Nếu có delivery nhưng không có commit, kiểm tra schema/transaction/retry; không ACK/purge để làm queue trống.
9. Giữ traces/logs và trạng thái broker đã đọc trước khi sửa; sau đó áp dụng remediation theo change-control.
10. **Chạy lại kiểm chứng L1–L4** và ghi quyết định GO/NO-GO sau sửa.

### Bảng triệu chứng → nguyên nhân khả dĩ

| Triệu chứng | Nguyên nhân ưu tiên | Kiểm tra |
| --- | --- | --- |
| Health xanh nhưng canary không connect | NetworkPolicy, TLS, user/vhost, load balancer | URI từ pod/host thật, certificate validation |
| `NOT_FOUND` khi passive declare | Thiếu exchange/queue hoặc sai vhost | Definitions đã apply? |
| `PRECONDITION_FAILED` khi service startup | Exchange type/queue type/arguments khác | Compare manifest, không delete production queue |
| `ACCESS_REFUSED` khi publish | Sai user hoặc write ACL trên exchange | Permissions theo vhost/resource |
| Publisher confirm ACK nhưng consumer không nhận | Mandatory return/unroutable, binding sai hoặc consumer khác lấy | Return callback, bindings, competing consumers |
| Canary body/hash sai | Serializer, khác event/run, body transform | ID, hashes, exclusive queue ownership |
| Consumer xử lý nhưng DB không có row | DB rollback, async work chưa commit | Transaction boundary và durable query |
| DB có hai business effects | Thiếu idempotency/unique constraint | Replay same eventId và transaction log |
| Main queue giảm, DLQ tăng | Poison event hoặc schema break | DLX reason, parking queue, `x-death` |
| Queue vẫn unacked tăng | Listener treo, DB latency, prefetch quá cao | Consumer processing P95, thread pool |
| Quorum canary PASS nhưng node thiếu replica | Majority còn sống, redundancy degraded | `quorum_status`, node placement |
| Tất cả pipeline checks hết giờ | Timeout quá thấp hoặc dependency thật bị nghẽn | Phân biệt waiting và failed; SLO gate rõ |

## 20. Bài thực hành và câu hỏi tự đánh giá

### Lab A — L3 transport canary

1. Tạo vhost `/deployment-lab` trong RabbitMQ lab và một user provisioner giới hạn quyền.
2. Chạy `CanaryTopologyProvisioner` tạo `deploy.canary.x`, `deploy.canary.q`, binding `deploy.canary`.
3. Tạo user `deployment_probe` chỉ có write exchange/read queue; thêm URI vào secret storage.
4. Chạy `DeploymentCanary`; ghi eventId, SHA-256, roundtripMs, exit code.
5. Kiểm tra queue không còn canary sau khi channel đóng/đã xử lý và broker ổn định; đừng dùng `purge` để giả tạo kết quả.
6. Xóa binding **chỉ trong lab** và chạy lại; xác nhận mandatory return làm test FAIL dù publish được confirm ACK.

**Đạt:** phân biệt được broker confirm với destination consume, chỉ ACK sau byte verification, và giải thích được giới hạn không có consumer ACK-confirm.

### Lab B — L4 business synthetic và idempotency

1. Tạo schema synthetic `OrderCreatedEvent` và test tenant đã được cho phép, đảm bảo không có side effects thật.
2. Chạy consumer có transaction/idempotency service và durable table `inventory_probe_results`.
3. Publish eventId mới qua đúng `orders.events.x` / `order.created` với schema JSON hợp lệ.
4. Chờ bằng polling có **timeout hữu hạn** cho DB row `APPLIED`, không dùng `Thread.sleep(3000)` rồi đoán.
5. Gửi lại **cùng eventId** trong lab; chứng minh không có row/business effect thứ hai.
6. Inject một DB rollback có kiểm soát; xác nhận consumer không ACK trước commit, event còn đường retry/parking.

**Đạt:** chứng minh được commit ở đích, không chỉ listener invocation, và một business effect khi có duplicate.

### Lab C — Quorum deployment gate

1. Tạo cluster staging ba nodes thật và quorum queue có ba members.
2. Kiểm tra `cluster_status`, `quorum_status` và node/resource alarms.
3. Gửi/nhận eventId, đối chiếu publisher confirms và DB commit.
4. Dừng một node **chỉ staging**, quan sát degraded state và canary; ghi rõ transport có thể PASS dù HA gate không.
5. Khôi phục node, xác nhận replica catch-up và chạy lại L1–L4.

**Đạt:** không nhầm “còn phục vụ được” với “đủ redundancy như thiết kế”.

### Lab D — Rollout/schema compatibility

1. Chuẩn bị hai phiên bản producer/consumer cùng một hợp đồng event với thay đổi schema có chủ đích.
2. Giữ một số events phiên bản cũ trong queue, deploy consumer mới và verify parse các events cũ.
3. Deploy producer mới, publish synthetic events v2, kiểm tra consumer mới xử lý đúng.
4. Mô phỏng rollback consumer nếu tương thích ngược được hỗ trợ; phát hiện khi v2 không còn được hiểu.
5. Ghi quyết định GO/NO-GO, event IDs chưa có terminal outcome và remediation.

**Đạt:** diễn giải được tại sao rollback binary không rollback các events/schema đã được publish.

### Câu hỏi tự kiểm tra

1. Vì sao `rabbitmq-diagnostics ping` thành công chưa chứng minh application delivery?
2. Publisher confirm ACK có thể xuất hiện khi exchange không có binding không? Phải bật flag/callback gì để phát hiện?
3. Đọc `messages_ready=0` có đủ kết luận business message đã commit không?
4. Vì sao canary dùng riêng queue của chính nó thay vì `basicGet` trên queue production?
5. Kiểm tra SHA-256 body giúp phát hiện những lỗi gì, và tại sao nó không phải chữ ký chống giả mạo?
6. Trong Java example, vì sao publisher và consumer dùng **hai channels**?
7. Khi consumer có DB commit thành công nhưng ACK thất lạc, điều gì có thể xảy ra?
8. Phép đối soát nào mạnh hơn việc nhìn một dòng `Received` trong application log?
9. Spring `AcknowledgeMode.AUTO` khác `autoAck=true` của AMQP ra sao?
10. Khi deploy producer mới có schema thay đổi, nên triển khai producer hay consumer tương thích trước?
11. Quorum queue còn majority nhưng một replica down có nên tự động đạt HA gate không?
12. Tại sao Kubernetes liveness probe không nên publish một message mỗi vài giây?
13. Hai deployment jobs cùng consume một canary queue có thể tạo lỗi gì?
14. Khi publisher confirm timeout, tại sao không được kết luận message chắc chắn chưa đến broker?
15. Nếu rollback app khi vẫn còn events v2 trong backlog, cần kiểm tra khả năng tương thích gì?
16. DLQ tăng sau deployment nhưng main queue giảm; nên xem đây là success hay NO-GO?

**Tiêu chí hoàn thành bài:** bạn có thể dựng một canary transport độc lập có xác minh payload/hash và ACK, chạy thêm business synthetic qua transaction/idempotency path thật, đánh giá broker/HA/SLO gates, phân loại một kết quả UNKNOWN và ghi quyết định rollout có thể audit được.

## 21. Tài liệu tham khảo chính thức

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): các cấp health checks, node/cluster metrics, queue ready/unacked và application monitoring.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): `/api/health/checks/ready-to-serve-clients`, các endpoints quản trị và các APIs deprecated.
- [RabbitMQ — rabbitmq-diagnostics Manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): `ping`, `status`, `check_running`, `check_local_alarms`, `check_virtual_hosts`.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): queue/exchange/binding/permissions/list commands và `await_startup`.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publish, `mandatory`, unroutable message, confirms và unknown publish outcome.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer ACK/manual, publisher confirms, redelivery, và ranh giới bảo đảm.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): ConnectionFactory, Channel, passive declarations, return listeners, consumer ACK, recovery và concurrency.
- [RabbitMQ — AMQP 0-9-1 URI Specification](https://www.rabbitmq.com/docs/uri-spec): TLS URI, credential percent-encoding và vhost.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): users, vhosts, permissions và least privilege.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): peer/hostname verification, CA và AMQPS.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue types, declaration equivalence và consumer behavior.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): membership, majority, dead lettering, leader/follower và availability.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): retry/DLQ routing và dead-letter metadata.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, expiry semantics và hậu quả vận hành.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `/metrics/detailed`, các queue delivery metrics và chi phí scrape.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network failures, reconnect, at-least-once, duplicates và idempotency.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, `CorrelationData` và returned messages.
- [Spring AMQP — Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): acknowledgement modes, prefetch, error handling và transaction boundaries.

> **Ghi nhớ:** Kiểm tra sau triển khai phải đi đủ đường **broker ready → topology đúng → publish confirm + mandatory no-return → delivery/verify → consumer ACK → business DB commit và đối soát eventId**. Không được đồng nhất health check, publisher ACK hoặc queue rỗng với nghiệp vụ thành công. Canary riêng bảo vệ dữ liệu thật; business synthetic xác minh ứng dụng mới; mọi FAIL/UNKNOWN cần giữ bằng chứng trước khi rollback hoặc replay.
