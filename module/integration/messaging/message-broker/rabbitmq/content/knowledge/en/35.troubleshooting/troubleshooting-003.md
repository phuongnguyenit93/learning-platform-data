# PRECONDITION_FAILED khi khai báo tài nguyên khác thuộc tính

## Mục tiêu học tập

Bạn triển khai một phiên bản Spring Boot mới, producer vẫn kết nối TCP được nhưng consumer không start. Log xuất hiện:

```text
reply-code=406, reply-text=PRECONDITION_FAILED -
inequivalent arg 'durable' for queue 'orders.billing.q' in vhost '/orders':
received 'false' but current is 'true',
class-id=50, method-id=10
```

Một đội khác nhìn thấy lỗi `inequivalent arg 'x-queue-type'` sau khi chuyển classic queue sang quorum queue; một đội khác gặp lỗi khi đổi `x-message-ttl` hay exchange từ `direct` sang `topic`. Điểm chung là **tài nguyên cùng tên đã tồn tại nhưng khai báo mới không tương đương với trạng thái thực tế**.

Đây là bài học trong chương **Chẩn đoán sự cố** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, gắn với exchange, queue, binding, routing, Java Client/Spring AMQP, publisher confirms, consumer acknowledgement, retry, DLX, quorum queue, giới hạn tải, bảo mật và vận hành cluster. Sau bài, bạn có thể:

1. Đọc log `406 PRECONDITION_FAILED` và xác định queue/exchange, vhost, field mâu thuẫn, value received/current.
2. Phân biệt **redeclare khác thuộc tính** với resource không tồn tại (404), không đủ quyền (403), exclusive queue thuộc connection khác (405) và lỗi phiên bản/config khác.
3. Hiểu quy tắc **property equivalence** và vì sao cùng tên **không có nghĩa** cấu hình mới được ghi đè.
4. So sánh `durable`, `exclusive`, `autoDelete`, exchange `type`, `internal`, `x-arguments`, queue type và default queue type.
5. Chẩn đoán bằng `rabbitmqctl`, Management HTTP API, RabbitMQ logs, Spring `RabbitAdmin`, và CRDs/Operators nếu dùng Kubernetes.
6. Khôi phục channel sau `406`, điều phối publisher/consumer và xử lý `CONFIRM UNKNOWN` mà không tạo retry storm.
7. Chọn sửa **application declaration** hay thay topology qua **migration**, không xóa queue có messages để “hết lỗi”.
8. Viết Java/Spring AMQP examples, integration tests, dashboard/alert, runbook và checklist an toàn trước production.

> **Giới hạn:** bài minh họa RabbitMQ AMQP 0-9-1. Chi tiết tên exception/callback, enum và thuộc tính khả dụng khác nhau theo RabbitMQ/Spring AMQP version. Các lệnh tạo hoặc xóa queue chỉ chạy trên **broker lab cô lập**, tránh queue production đang có event chưa ACK. Nội dung hoàn chỉnh ở bước viết tài liệu; kiểm thử chuyên môn/Content QA được thực hiện ở giai đoạn khác.

## 1. Hiểu lỗi 406 ở cấp giao thức

RabbitMQ dùng AMQP 0-9-1 `queue.declare` và `exchange.declare` để **khai báo tài nguyên nếu chưa có** hoặc **kiểm tra khai báo tương đương nếu đã tồn tại**:

```mermaid
flowchart TD
    C["Client gọi queue.declare / exchange.declare"] --> E{"Tên + vhost đã tồn tại?"}
    E -->|"Không"| A["Tạo resource với thuộc tính khai báo"]
    E -->|"Có"| P{"Các thuộc tính tương đương?"}
    P -->|"Có"| OK["Declare idempotent, OK"]
    P -->|"Không"| F["406 PRECONDITION_FAILED"]
    F --> CLOSE["Broker đóng channel (channel.close)"]
    CLOSE --> FIX["Sửa mismatch rồi tạo channel mới"]
    A --> DONE["Tạo/bind/consume theo topology"]
    OK --> DONE
```

### 1.1. Điểm quan trọng nhất

**Declare không phải UPDATE.** Nếu queue `orders.billing.q` đang `durable=true`, bạn không thể khai báo lại cùng tên với `durable=false` để biến nó thành non-durable. RabbitMQ trả `PRECONDITION_FAILED` và đóng **channel** vì hai declarations không tương đương.

Các field có thể phải so sánh:

| Resource | Thuộc tính đáng kiểm tra | Ví dụ mismatch |
| --- | --- | --- |
| Queue | `durable` | Queue hiện `true`, code khai báo `false` |
| Queue | `autoDelete` | Queue hiện `false`, client mới khai báo `true` |
| Queue | `exclusive`/ownership | Static exclusive declaration trái với shared durable queue |
| Queue | Optional `arguments` | Có/không có `x-message-ttl`, `x-max-priority`, `x-dead-letter-exchange`, `x-max-length`... |
| Queue | `x-queue-type` | Classic và quorum, hoặc explicit header lệch default/type hiện có |
| Exchange | `type` | `direct` hiện có, code mới khai báo `topic` |
| Exchange | `durable`, `autoDelete`, `internal`, `arguments` | Cấu hình từ app khác/Helm/Topology Operator không khớp |

Không phải **mọi optional argument** đều được phép thay đổi sau khi tạo queue. `x-queue-type` và `x-max-priority` là những ví dụ quan trọng về thuộc tính thiết lập lúc declare. Các tuỳ chọn hỗ trợ **policy** nên cân nhắc policy thay vì hardcode vào ứng dụng, nhưng policy cũng không tự biến một classic queue thành quorum queue.

### 1.2. Channel bị đóng, connection có thể vẫn sống

`406` do declare sai thường là **channel-level exception**. RabbitMQ gửi `channel.close`, channel không thể dùng tiếp; application/library có thể bọc lỗi bằng `IOException`, `ShutdownSignalException` hoặc Spring `AmqpIOException`/`AmqpException` tùy call path.

- Không reuse channel vừa bị broker đóng.
- Không retry ngay **cùng declaration sai** trên channel mới vô hạn: tạo vòng lặp channel opens/closes, làm logs đầy.
- **Connection** có thể vẫn mở và các channel khác vẫn chạy; đừng quy mọi `406` thành broker outage.
- Publisher confirms outstanding trên channel bị đóng có thể có kết quả **UNKNOWN**; reconcile outbox và retry có idempotency.
- Nếu listener dùng channel mới để declare tiếp nhưng định nghĩa vẫn sai, nó sẽ lỗi lại. **Sửa căn nguyên cấu hình trước**.

```mermaid
sequenceDiagram
    autonumber
    participant A as Spring Boot / Java Client
    participant CH as AMQP Channel 1
    participant R as RabbitMQ
    A->>CH: queue.declare("orders.billing.q",durable=false)
    CH->>R: queue.declare
    Note over R: Existing queue: durable=true
    R-->>CH: channel.close(406, inequivalent durable)
    CH-->>A: IOException / ShutdownSignalException
    Note over A: Channel 1 closed, don't reuse
    A->>R: Inspect actual queue and source of declaration
    A->>A: Fix app spec or plan migration
    A->>R: Create Channel 2, declare durable=true
    R-->>A: queue.declare-ok
```

### 1.3. Một log có đủ thông tin nếu đọc đúng

Ví dụ:

```text
PRECONDITION_FAILED - inequivalent arg 'x-message-ttl'
for queue 'events.retry.q' in vhost '/orders':
received the value '120000' of type 'signedint'
but current is the value '60000' of type 'signedint'
```

Đọc theo thứ tự:

1. **Resource:** `queue events.retry.q`, không phải exchange hay binding.
2. **Vhost:** `/orders`. Cùng tên ở `/` là **resource khác**; xem đúng vhost.
3. **Field:** `x-message-ttl`, không phải `x-queue-type`.
4. **Received:** `120000` do client lần này gửi (120s).
5. **Current:** `60000` trên broker (60s).
6. **Type:** `signedint` theo AMQP field table, cần xem cả value và kiểu encode nếu có.

**Không suy chỉ từ một dòng lỗi rằng RabbitMQ tự đổi TTL.** Có thể deployment khác hoặc `RabbitAdmin`/Operator đang khai báo giá trị mâu thuẫn. Phải truy ngược **owner/source-of-truth**.

## 2. Phân biệt 406 với những lỗi gần giống

| AMQP code/triệu chứng | Thường có ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| **406 PRECONDITION_FAILED** | Redeclare resource có thuộc tính không tương đương; hoặc precondition khác bị vi phạm | Đọc đúng error text, method id, current/received; sửa declaration |
| **404 NOT_FOUND** | Consume/bind/passive declare resource không tồn tại trong đúng vhost | Kiểm tra tạo topology/vhost và thứ tự startup |
| **403 ACCESS_REFUSED** | User thiếu quyền trên vhost/resource hoặc thao tác bị từ chối | Soát `configure/write/read` và authorization |
| **405 RESOURCE_LOCKED** | Thường liên quan exclusive queue đang thuộc connection khác | Kiểm tra exclusive lifecycle và client reconnect race |
| **404 với exchange không tồn tại** | Publish/declare passive tới exchange chưa có | Kiểm tra topology provision và channel error |
| **Connection reset/TLS/heartbeat** | Kết nối mạng hoặc giao thức bị đứt | Điều tra network/TLS/credentials/alarms, không quy về inequivalent args |
| **No route + basic.return** | Publish hợp lệ nhưng routing key không match binding với `mandatory=true` | Sửa binding/routing, không phải 406 |

`406` là nhóm **precondition failures**, không chỉ property inequivalence. Đề bài tập trung dạng **inequivalent arg**; luôn đọc phần `reply-text` trước khi quyết định.

## 3. Những tình huống thực tế thường gây mismatch

### 3.1. Hai services cùng khai báo một queue nhưng durable khác nhau

`orders-service` khai báo:

```java
channel.queueDeclare("orders.billing.q", true, false, false, null);
```

`billing-service` khai báo:

```java
channel.queueDeclare("orders.billing.q", false, false, false, null);
```

Vì queue `orders.billing.q` đã tồn tại với `durable=true`, khai báo thứ hai tạo `406`. Nếu đổi thứ tự startup ở môi trường mới, queue có thể lần đầu được tạo **non-durable**, rồi service đầu tiên lỗi. Điều đó lý giải vì sao lỗi chỉ xảy ra sau deploy hoặc cold start.

**Cách sửa:** thống nhất topology contract, để một bên/platform quản lý queue. Không đổi `durable` thành false chỉ để service thứ hai khởi động; có thể làm giảm độ bền cần thiết.

### 3.2. Exchange type khác nhau dù cùng tên

```java
channel.exchangeDeclare("orders.events", "direct", true);
// Ứng dụng khác cố declare cùng tên type topic:
channel.exchangeDeclare("orders.events", "topic", true);
```

Nếu exchange đã là `direct`, declare `topic` trả mismatch. Đổi exchange type cũng đổi **ngữ nghĩa routing**. Dùng một exchange mới, migrate producer/bindings/consumers có kế hoạch; không xóa exchange cũ để “cập nhật type” giữa lúc đang có traffic.

### 3.3. Queue TTL, priority, DLX và length limits khai báo khác

```java
import java.util.Map;

channel.queueDeclare(
        "orders.retry.q", true, false, false,
        Map.of("x-message-ttl", 60_000));

// Một service khác cố đặt 120 giây bằng x-argument:
channel.queueDeclare(
        "orders.retry.q", true, false, false,
        Map.of("x-message-ttl", 120_000));
```

Khi client hardcode `x-arguments` khác nhau, equivalence validation có thể từ chối declaration. Các trường cho phép quản lý động như TTL, DLX, max length thường nên cấu hình bằng **policies** theo quy tắc RabbitMQ; nhưng xem mục 7 để tránh hiểu rằng policy sẽ xóa mọi x-arguments do client đã gắn.

**`x-max-priority` đặc biệt:** priority count của classic queue là thuộc tính tạo queue, không thể tăng từ 5 lên 10 trên cùng queue chỉ bằng policy hoặc declare lại.

### 3.4. Classic và quorum queue

```java
channel.queueDeclare(
        "orders.billing.q", true, false, false,
        Map.of("x-queue-type", "quorum"));
```

Nếu resource hiện là classic, việc khai báo type `quorum` có thể trả `406`. **Queue type không thay đổi tại chỗ** bằng declare hoặc policy. Có tùy chọn **relaxed equivalence check riêng cho x-queue-type**, và `default_queue_type` theo vhost/node (xem mục 7), nhưng chúng **không migrate dữ liệu/type**. Chúng chỉ ảnh hưởng một số trường hợp kiểm tra declaration.

### 3.5. Exclusive/auto-delete queue bị tái sử dụng sai

Anonymous/reply queue tạm của một client thường nên có **tên do broker cấp**, `exclusive=true`/`autoDelete=true`. Dùng tên cố định `reply.q` trong nhiều instance dễ tạo ownership contention, delete/redeclare race hoặc 405/406.

**Giải pháp:** dùng broker-named exclusive queue hoặc RabbitMQ Direct Reply-To cho RPC khi phù hợp, không khai báo shared durable business queue thành exclusive để “tối ưu”.

### 3.6. Vhost hoặc namespace khác thực tế

Hai queues cùng tên nhưng ở `/orders` và `/` **không phải cùng resource**. Khi đổi `spring.rabbitmq.virtual-host` hoặc credentials, ứng dụng có thể khai báo queue vào vhost khác (tạo resource mới hoặc nhận 404/403), gây nhầm lẫn như property mismatch. Luôn ghi đầy đủ key **cluster + vhost + type + name** khi so sánh.

### 3.7. Race giữa nhiều nguồn quản lý topology

Một queue có thể được khai báo bởi:

- Spring Boot `@Bean Queue` / `RabbitAdmin` của producer.
- Spring Boot `@Bean Queue` / `RabbitAdmin` của consumer.
- Java Client startup code.
- Management UI/HTTP API script/`rabbitmqadmin`.
- Helm/IaC/Definitions import.
- RabbitMQ Messaging Topology Operator (Kubernetes).
- Một release cũ của cùng service còn chạy khi rolling deploy.

Với cấu hình khác nhau, resource vẫn chỉ có **một trạng thái thực tại broker**, trong khi mỗi client tưởng mình sở hữu topology. Quyết định **một source-of-truth** trước khi sửa lỗi.

## 4. Runbook đọc log và định vị lỗi trong 5 phút đầu

### 4.1. Thu thập thông tin tối thiểu

Không thay queue lúc chưa đọc:

| Dữ kiện | Cần biết |
| --- | --- |
| RabbitMQ cluster/node, vhost | Đã xác định đúng môi trường và tài nguyên chưa? |
| Resource kind/name | Queue hay exchange? Tên chính xác? |
| `reply-code` và `reply-text` | `406`? `inequivalent arg` nào? |
| `received` và `current` | Ứng dụng định nghĩa gì? Broker đang có gì? |
| Client identity | App version, Pod, service, connection name, user/vhost |
| Deployment timeline | Release mới, rollback, restart, migration, policy update? |
| State của queue | Ready, Unacked, consumers, message bytes, DLQ/quorum |
| Source-of-truth | CRD/Helm/definitions/Java config nào quản lý? |

```mermaid
flowchart TD
    LOG["Log 406 inequivalent arg"] --> RV["Xác định resource + vhost + current/received"]
    RV --> ACT["Đọc broker actual properties"]
    ACT --> SRC["So với GitOps / Spring / Java / Operator"]
    SRC --> Q{"Resource có dữ liệu / quan trọng?"}
    Q -->|"Có"| SAFE["Giữ nguyên resource; sửa declaration hoặc migration"]
    Q -->|"Không, chỉ lab"| LAB["Có thể tạo lại test resource với approval"]
    SAFE --> DEC{"Change là mutable policy hay immutable property?"}
    DEC -->|"Mutable"| POLICY["Dùng policy có kế hoạch, kiểm tra precedence"]
    DEC -->|"Immutable"| MIG["Versioned queue/exchange migration"]
    POLICY --> VER["Verify declaration OK + publish/consume + data"]
    MIG --> VER
    LAB --> VER
```

### 4.2. Những câu hỏi phải trả lời trước khi can thiệp

1. Queue có `messages_ready`, `messages_unacknowledged` hoặc quorum replicated data không?
2. Resource được phục vụ bởi bao nhiêu producer/consumer, có rolling deploy song song không?
3. Có bắt buộc giữ thứ tự message và tránh duplicate side effects không?
4. Có durable outbox/inbox, publisher confirms, dead-letter policy và backup/restore không?
5. Mismatch là do một service **gõ sai** hay business contract thật sự **đổi**?
6. Có thể **khôi phục ngay** bằng cách sửa code về property hiện hữu, không chạm broker không?

Trong sự cố production, **sửa declaration cho khớp resource đã có** thường là hành động an toàn hơn xóa queue. Nhưng nếu thuộc tính hiện hữu trái yêu cầu nghiệp vụ, cần migration chứ không “để sai cho qua”.

## 5. Kiểm tra resource thực tế bằng CLI và Management API

### 5.1. Đọc queue từ rabbitmqctl

Trên một broker node bạn có quyền, **chỉ đọc**:

```bash
# Xác định vhosts, đừng mặc định mọi resource nằm ở '/'.
rabbitmqctl list_vhosts

# Các cột thực tế của queues trong vhost /orders.
rabbitmqctl list_queues -p /orders \
  name type durable auto_delete arguments \
  policy operator_policy messages_ready \
  messages_unacknowledged consumers

# Danh sách exchanges cùng vhost.
rabbitmqctl list_exchanges -p /orders \
  name type durable auto_delete internal arguments

# Kiểm tra chính sách có thể ảnh hưởng effective options.
rabbitmqctl list_policies -p /orders
rabbitmqctl list_operator_policies -p /orders
```

Một số RabbitMQ versions không hỗ trợ mọi `list_queues` fields; xem `rabbitmqctl help list_queues` ở đúng version và loại bớt field không hỗ trợ, thay vì sửa/đổi broker. Lưu ý:

- `arguments` là các x-arguments **lưu trong declaration**.
- `policy`/`operator_policy` phản ánh chính sách áp dụng, không phải vì thế mọi key đã trở thành x-arguments do client gửi.
- `type` là queue type thực, như `classic` hoặc `quorum`.
- `messages_unacknowledged`/`messages_ready` cho biết **rủi ro mất dữ liệu nếu xóa**.

Với một exchange mismatch, kiểm tra `type` trước: đổi `direct` sang `topic` làm thay đổi semantics của binding/routing, không thể “fix nhanh” bằng policy nếu exchange type khác.

### 5.2. Management HTTP API: đọc một queue cụ thể

Giả sử vhost `/orders` và queue `orders.billing.q`, cần URL-encode cả vhost và tên resource. Với vhost `/`, path component là `%2F`; với `/orders` là `%2Forders`:

```bash
# curl sẽ yêu cầu nhập password tương tác nếu chỉ có username.
# Chỉ dùng HTTP localhost trong lab, production dùng HTTPS.
curl --fail --silent --show-error \
  --user "$RMQ_ADMIN_USER" \
  'http://127.0.0.1:15672/api/queues/%2Forders/orders.billing.q'

# Exchange tương ứng (chỉ GET).
curl --fail --silent --show-error \
  --user "$RMQ_ADMIN_USER" \
  'http://127.0.0.1:15672/api/exchanges/%2Forders/orders.events'
```

Nếu tên resource có dấu cách, `#`, `?`, dấu `/` hoặc ký tự Unicode, phải URL-encode **mỗi path segment**; không nối raw name tùy tiện. Tránh gửi credentials trong command-line arguments, chat hoặc CI logs. Nếu đã có script quản trị với token/Secret manager được phê duyệt, dùng cách đó.

Một queue object ví dụ (đã lược bỏ nhiều fields):

```json
{
  "name": "orders.billing.q",
  "vhost": "/orders",
  "type": "quorum",
  "durable": true,
  "auto_delete": false,
  "arguments": {
    "x-queue-type": "quorum"
  },
  "messages_ready": 1200,
  "messages_unacknowledged": 36
}
```

Đây là **ví dụ diễn giải**, không phải output thực tế từ một môi trường cụ thể. Nếu queue có 1.200 Ready và 36 Unacked, tuyệt đối **không** xóa queue rồi tạo lại để sửa `durable` hay `x-queue-type`, vì messages và trạng thái delivery có thể bị mất.

### 5.3. Passive declare chỉ kiểm tra tồn tại

```java
channel.queueDeclarePassive("orders.billing.q");
channel.exchangeDeclarePassive("orders.events");
```

**Passive declare không phải công cụ cập nhật hay so sánh toàn bộ thuộc tính**. Nó chủ yếu kiểm tra tài nguyên có tồn tại; queue passive declare có thể trả metadata số messages/consumers, nhưng không đem ra so đủ durable, x-queue-type, TTL và effective policy. Muốn so sánh, dùng `rabbitmqctl`/HTTP API/nguồn topology theo phiên bản.

Nếu passive declare resource không tồn tại, broker có thể trả `404` và đóng channel; vì vậy hãy dùng **diagnostic channel riêng**, không làm trên channel đang giữ publish confirms/consumer ACK quan trọng.

### 5.4. Thu thập log và “ai đã declare?”

Trên ứng dụng:

- Tìm `PRECONDITION_FAILED`, `inequivalent arg`, tên queue/exchange, vhost, `reply-code` và channel ID.
- Ghi version/image Git SHA của pod và thời điểm deployment.
- Kiểm tra class cấu hình Java/Spring có các `@Bean Queue/Exchange/Binding`, `RabbitAdmin`, `Declarables`, `AnonymousQueue`, `QueueBuilder` hoặc startup script không.
- Với Kubernetes, xem **Deployment/Helm/Argo CD/Flux** version và Topology Operator CR status, không chỉ logs một pod.
- Xác định **có bao nhiêu replica app** đang chạy với hai versions khác nhau; rolling deploy có thể khiến code cũ và code mới tiếp tục redeclare luân phiên.

Trên broker:

- Kiểm tra log channel closure tương ứng, connection name, user và vhost.
- Xem resource real properties/queue type, message counts.
- Kiểm tra user/operator policies và default queue type (DQT).
- Kiểm tra có ai import definitions hoặc sửa Management UI ngay trước lỗi không.

### 5.5. Đừng dùng “try and see” trên queue production

Gọi `queueDeclare` với một loạt x-arguments khác nhau để thử xem lúc nào không báo 406 vừa làm nhiều channels bị đóng, vừa có nguy cơ **tạo resource ngoài ý muốn** nếu tên/vhost sai. Hãy **đọc** state trước và chỉ declare lại khi contract đã được xác minh.

## 6. Java Client: tái hiện mismatch an toàn trên resource test riêng

Đây là lab có thể chạy với RabbitMQ Java Client và broker test. Dùng queue name ngẫu nhiên, durable=false để không đụng queue production. Không chạy trên vhost chứa nghiệp vụ thật.

### 6.1. Phụ thuộc Maven

```xml
<dependency>
  <groupId>com.rabbitmq</groupId>
  <artifactId>amqp-client</artifactId>
</dependency>
```

Phiên bản `amqp-client` nên do BOM/dependency management của project quyết định hoặc pin version phù hợp. Không copy một version bất kỳ từ bài viết cũ vào ứng dụng đang chạy production.

### 6.2. Demo queue durable mismatch

```java
package com.example.rabbitmq.troubleshooting;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.ShutdownSignalException;
import java.io.IOException;
import java.util.UUID;

public final class QueueDeclareMismatchDemo {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("lab_user");
        factory.setPassword("lab_password");
        factory.setVirtualHost("/");

        String queue = "lab.inequivalent." + UUID.randomUUID();

        try (Connection connection =
                factory.newConnection("declare-mismatch-lab")) {

            // 1. First declaration succeeds.
            try (Channel create = connection.createChannel()) {
                create.queueDeclare(
                        queue, false, false, false, null);
            }

            // 2. Same name, different durable => 406.
            try (Channel wrong = connection.createChannel()) {
                try {
                    wrong.queueDeclare(
                            queue, true, false, false, null);
                    throw new AssertionError("Expected a mismatch");
                }
                catch (IOException expected) {
                    // The client may wrap a ShutdownSignalException
                    // with the channel.close(406) reason.
                    Throwable cause = expected.getCause();
                    System.out.println("Expected declare failure: "
                            + expected.getMessage());
                    if (cause instanceof ShutdownSignalException signal) {
                        System.out.println("Shutdown reason: "
                                + signal.getReason());
                    }
                }
            }

            // 3. New channel; declaration matches actual state.
            try (Channel correct = connection.createChannel()) {
                correct.queueDeclare(
                        queue, false, false, false, null);
                System.out.println("Matched existing queue");

                // Cleanup ONLY our uniquely named empty lab queue.
                correct.queueDelete(queue, true, true);
            }
        }
    }
}
```

**Đọc code trước khi chạy:**

1. Dùng user/vhost riêng cho lab, không dùng `guest/guest` từ máy remote vì RabbitMQ mặc định hạn chế quyền truy cập remote cho `guest`.
2. `IOException` trong `queueDeclare` là cách Java Client thường biểu diễn lỗi từ server; chuỗi exception/cause thay đổi tùy client version.
3. Khi channel bị đóng bởi `406`, **không** gửi tiếp `basicPublish`/`basicAck` trên channel đó.
4. `correct.queueDeclare(...)` chỉ kiểm tra lại; **không đổi** queue durable từ false sang true.
5. `queueDelete(queue, ifUnused=true, ifEmpty=true)` là cleanup có guard cho **queue ngẫu nhiên của lab**. Nếu queue không rỗng hoặc có consumer, broker từ chối; không dùng tương tự cho queue production.
6. `try-with-resources` đóng channel lỗi có thể không cần thêm hành động; không nên dựa vào exact exception text khi automated test chỉ cần kiểm tra broker reply code.

### 6.3. Quan sát error code 406 từ ShutdownSignalException

Khi muốn phân loại bằng protocol reply, có thể kiểm tra:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.ShutdownSignalException;

static boolean isPreconditionFailed(Throwable error) {
    for (Throwable cursor = error;
            cursor != null; cursor = cursor.getCause()) {
        if (cursor instanceof ShutdownSignalException signal
                && signal.getReason() instanceof AMQP.Channel.Close close) {
            return close.getReplyCode() == 406;
        }
    }
    return false;
}
```

**Không retry 406 như transient error:** nếu application đang gửi cùng queue/exchange definition sai, mở channel mới chỉ nhận 406 lần nữa. Đánh dấu **configuration error**, alert/deployment rollback; chỉ restart sau khi đã sửa definition hoặc migration xong.

### 6.4. Exchange mismatch trên channel khác

```java
// Chỉ chạy với tên exchange random và vhost lab.
String exchange = "lab.exchange." + UUID.randomUUID();
try (Channel ch = connection.createChannel()) {
    ch.exchangeDeclare(exchange, "direct", false);
}

try (Channel ch = connection.createChannel()) {
    // Existing type=direct, received type=topic: 406.
    ch.exchangeDeclare(exchange, "topic", false);
}
```

Không copy nguyên snippet này vào production; với exchange non-durable vừa tạo ở lab, dọn dẹp chỉ sau khi đã đảm bảo không có bindings/traffic thật. Code minh họa chủ yếu cho **error diagnosis**, không phải deployment topology chuẩn.

## 7. Optional arguments, policies và default queue type: những góc khuất

### 7.1. Client x-arguments khác policy-defined values

RabbitMQ cho phép một số options cấu hình qua **user policies**, ví dụ TTL, dead-letter exchange và queue length limit. Nếu đồng thời có:

- **Client-provided x-arguments** lúc queue được declare.
- **User policy** áp dụng theo regex/tags.
- **Operator policy** để đặt giới hạn quản trị.

thì không thể đơn giản nói “policy luôn ghi đè code”. Với các key tương ứng, **client x-arguments thường có precedence cao hơn user policy**, trong khi **operator policy áp ràng buộc theo quy tắc riêng** (đặc biệt numeric limits thường dùng giá trị hạn chế hơn). Chính sách không phải cách biến một thuộc tính **immutable** thành mutable.

### 7.2. Một cách thiết kế linh hoạt hơn

**Không nên hardcode trong mọi service:**

```java
Map<String, Object> args = Map.of(
        "x-message-ttl", 60000,
        "x-dead-letter-exchange", "orders.dlx");
channel.queueDeclare(
        "orders.retry.q", true, false, false, args);
```

**Có thể ưu tiên (khi topology owner phê duyệt):**

```bash
# Đầu tiên kiểm tra hiện trạng và dữ liệu:
rabbitmqctl list_queues -p /orders \
  name type durable auto_delete arguments
rabbitmqctl list_policies -p /orders

# Chỉ lab / change đã phê duyệt:
rabbitmqctl set_policy -p /orders retry-ttl \
  '^orders\.retry\.q$' \
  '{"message-ttl":60000,"dead-letter-exchange":"orders.dlx"}' \
  --apply-to queues
```

Sau đó ứng dụng có thể khai báo queue chỉ với durable/autoDelete và những **immutable arguments** bắt buộc (ví dụ `x-queue-type`), thay vì đính cứng mọi mutable x-arg. **Nhưng chuyển từ hardcoded x-arguments sang policies trên queue đã có phải được kiểm tra equivalence và behavior trước**; chỉ thay code bỏ key không tự bảo đảm mọi declaration trên mọi version đã hợp lệ.

Policy TTL/DLX mới có thể khiến **messages đang chờ** expire/dead-letter hoặc queue không còn routing như mong đợi. Thay đổi phải có rollout plan, không dùng như “mẹo” để đánh lừa 406.

### 7.3. Queue type là immutable

`x-queue-type` chọn loại queue `classic`, `quorum` hoặc `stream` lúc tạo. **Không thể** đổi queue hiện hữu từ classic sang quorum chỉ bằng:

```yaml
# KHÔNG phải cú pháp migration!
arguments:
  x-queue-type: quorum
```

Nếu queue cũ đã là classic, cần **queue mới + migration dữ liệu/consumer/producers** như mục 11.

### 7.4. DQT (Default Queue Type) và relaxed equivalence checks

RabbitMQ có khả năng đặt **default queue type** theo vhost hoặc node. Khi client không gửi `x-queue-type`, broker áp DQT cho **queue mới**; thay đổi DQT **không đổi type của queue cũ**.

Một số phiên bản hỗ trợ:

```ini
# CHỈ cân nhắc khi có yêu cầu chuyển tiếp tương thích
# và đã xem docs/version, không áp rộng để giấu mismatch.
quorum_queue.property_equivalence.relaxed_checks_on_redeclaration = true
```

Khi bật tuỳ chọn này, equivalence check với header `x-queue-type` có thể được nới lỏng trong phạm vi tài liệu, **không có nghĩa queue được chuyển từ classic sang quorum**. Đây là công cụ compatibility có điều kiện, không phải cách sửa bất đồng durable, exclusive hay tất cả x-args.

**Ưu tiên tốt:** client declare đúng actual type, có topology owner và migration tường minh. Nếu phải nới lỏng để chuyển tiếp legacy, giới hạn scope, kiểm tra những invariant còn lại và lên kế hoạch xóa reliance vào exception.

### 7.5. Kiểu số trong x-arguments

Với AMQP field table, `120000` có thể được encode thành kiểu số khác nếu Java code dùng `Integer`, `Long` hoặc serializer khác. Tùy argument và phiên bản broker, giá trị/type có thể nằm trong diagnostic `received/current`. Đừng khắc phục bằng ép mọi value thành string; chuẩn hóa typed contract giữa các producers, và đối chiếu tài liệu từng argument.

```java
// Ví dụ: x-message-ttl biểu diễn milliseconds.
Map<String, Object> typed = Map.of(
        "x-message-ttl", Integer.valueOf(120_000));
```

Nếu error báo received/current có kiểu khác nhau, kiểm tra lại API serialization và config binding. Nhưng không mặc định mọi bất đồng `Integer`/`Long` đều gây 406 trong mọi RabbitMQ version; dựa vào **server reply** và tài liệu thực tế.

## 8. Spring AMQP và Spring Boot: lỗi xảy ra ngay khi ứng dụng khởi động

Spring AMQP có thể khai báo topology tự động bằng `RabbitAdmin` khi ứng dụng mở connection. Vì vậy một thay đổi trong `@Bean Queue` hoặc `@Bean Exchange` có thể làm lỗi startup dù code business chưa chạy tới `RabbitTemplate.convertAndSend`.

### 8.1. Một ví dụ đúng cho durable quorum queue

```java
package com.example.billing.config;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BillingTopology {
    @Bean
    DirectExchange billingExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue billingQueue() {
        // Chỉ hợp lệ nếu queue mới hoặc existing queue đã là quorum.
        return QueueBuilder.durable("orders.billing.q")
                .quorum()
                .build();
    }

    @Bean
    Binding billingBinding(
            Queue billingQueue, DirectExchange billingExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(billingExchange)
                .with("orders.created");
    }
}
```

**Giới hạn quan trọng:** code đang **giả định** `orders.events` là `direct` và queue `orders.billing.q` là `quorum`. Nếu broker thực tế đang có `topic exchange` hoặc `classic queue` cùng tên, ứng dụng sẽ gặp 406; code không có phép màu tự chuyển đổi. **Không đổi QueueBuilder.quorum() thành classic() chỉ vì muốn app startup qua, nếu mục tiêu của dự án là HA quorum queue.**

Trong Spring Boot, tùy auto-configuration/ConnectionFactory, một `RabbitAdmin` có thể nhận các beans `Queue`, `Exchange`, `Binding` và tự declare. Một ứng dụng consumer chỉ muốn *consume existing queue* có thể **không cần** khai báo lại mọi tài nguyên nếu topology đã được quản lý bởi platform, miễn đã thống nhất ownership.

### 8.2. Biểu hiện trong logs Spring AMQP

Một số triệu chứng thường gặp:

```text
org.springframework.amqp.AmqpIOException:
  java.io.IOException
  ...
Shutdown Signal: channel error;
  protocol method: #method<channel.close>
  (reply-code=406, reply-text=PRECONDITION_FAILED -
   inequivalent arg 'x-queue-type' ...)
```

Sau lỗi declare, listener container có thể không start hoặc liên tục cố khôi phục tùy cách ứng dụng cấu hình. Một số queues khác không được declare vì `RabbitAdmin` mặc định dừng xử lý declarations khi gặp exception. Không vội tăng `recoveryInterval`/retries; đây có thể là **config mismatch bền vững**, không phải RabbitMQ đang chậm.

### 8.3. Bắt sự kiện DeclarationExceptionEvent

Spring AMQP phát `DeclarationExceptionEvent` khi một declaration thất bại. Bạn có thể dùng để log có cấu trúc và tăng metric:

```java
package com.example.billing.monitoring;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.core.DeclarationExceptionEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class RabbitDeclarationMonitor {
    private static final Logger log =
            LoggerFactory.getLogger(RabbitDeclarationMonitor.class);

    @EventListener
    public void onDeclarationFailure(DeclarationExceptionEvent event) {
        Object resource = event.getDeclarable();
        Throwable error = event.getThrowable();
        log.error("RabbitMQ topology declaration failed; resource={}",
                resource, error);
        // Có thể tăng counter metric với labels bounded:
        // service, resourceType, errorClass.
        // Không đưa connectionId/eventId vào Prometheus label.
    }
}
```

`event.getDeclarable()` có thể bằng `null` trong trường hợp broker-named queue. Event cho biết thao tác thất bại; **không thay thế** so sánh trạng thái broker, và không nên dùng handler để xóa resource tự động.

### 8.4. Vì sao ignoreDeclarationExceptions không phải giải pháp sửa topology?

Spring `RabbitAdmin` có:

```java
RabbitAdmin admin = new RabbitAdmin(connectionFactory);
admin.setIgnoreDeclarationExceptions(true);
```

Khi bật, RabbitAdmin có thể log lỗi và tiếp tục khai báo các resources khác, tùy version và phần tử. Nhưng:

- **Queue thực tế vẫn giữ thuộc tính cũ.**
- Một consumer có thể nhận/ACK message trên queue với semantics **khác contract** (ví dụ classic thay vì quorum, TTL khác).
- Lỗi 406 vẫn xảy ra; chỉ thay cách Spring xử lý exception.
- Khi production chạy mixed deployments, warning dễ bị bỏ qua khiến lỗi topology tồn tại lâu.
- Nếu ứng dụng thực sự cần quorum, việc “tiếp tục chạy” trên classic queue là một **suy giảm data safety** có thể không chấp nhận được.

**Khuyến nghị:** mặc định fail-fast hoặc phản ánh trạng thái degraded rõ ràng với topology quan trọng; chỉ dùng ignore có phê duyệt cho migration tạm thời, có monitor/alert, thời hạn và kế hoạch xử lý. Đừng bật toàn cục như mẹo tránh 406.

### 8.5. multiple RabbitAdmin và auto-declare ownership

Trong một Spring application có nhiều `ConnectionFactory` hoặc `RabbitAdmin`, mặc định những admins có auto-startup có thể khai báo các `Declarable` beans trừ khi được scope rõ. Cân nhắc:

- `RabbitAdmin#setExplicitDeclarationsOnly(true)`: admin chỉ declare các beans được chỉ định tường minh.
- `Declarable#setAdminsThatShouldDeclare(...)`: gắn owner cho một `Queue`/`Exchange`/`Binding`.
- `Declarable#setShouldDeclare(false)`: để platform/Topology Operator tạo resource, app chỉ tham chiếu name (khi đúng use case).

Ví dụ một bean **không tự declare** khi runtime chỉ consume:

```java
@Bean
Queue existingBillingQueueReference() {
    Queue queue = new Queue("orders.billing.q", true);
    queue.setShouldDeclare(false);
    return queue;
}
```

Tùy container setup, có thể không cần `Queue` bean, chỉ dùng `@RabbitListener(queues = "orders.billing.q")`. Khi đó cần **provision topology trước application rollout** và kiểm tra startup/permissions. `setShouldDeclare(false)` không thay đổi queue tồn tại, không làm RabbitMQ kiểm tra/hủy bỏ mismatch; nó chỉ tránh declaration từ bean đó.

### 8.6. missingQueuesFatal không phải 406 workaround

Tham số listener container `missingQueuesFatal` liên quan queue **không tồn tại hoặc không thể tìm thấy** khi khởi động. Tắt nó không giải quyết một queue **có tồn tại nhưng khai báo khác thuộc tính**. Cũng không nên bật/tắt `autoDeclare` hoặc recovery settings ngẫu nhiên nếu source-of-truth chưa rõ.

## 9. Kubernetes và Messaging Topology Operator: hai hệ điều khiển

Nếu RabbitMQ chạy Kubernetes, cần phân biệt:

- **RabbitMQ Cluster Operator**: quản lý RabbitMQ brokers, Pods, StatefulSet, PVC, Services, TLS, RabbitmqCluster CR.
- **RabbitMQ Messaging Topology Operator**: tạo/duy trì `Queue`, `Exchange`, `Binding`, `Policy`, `User`, `Vhost` và các resources khác trong RabbitMQ.

Topology Operator không thể “ép” broker thay đổi một immutable property. Nếu bạn thay spec của Queue CR nhưng queue thực có thuộc tính không tương thích, Operator có thể ghi lỗi reconciliation; nếu các app khác đang tự declare cùng tài nguyên, reconciliation tiếp tục tranh chấp.

### 9.1. Kiểm tra Queue/Exchange CRs

```bash
kubectl -n messaging get queues.rabbitmq.com
kubectl -n messaging get exchanges.rabbitmq.com
kubectl -n messaging get bindings.rabbitmq.com

kubectl -n messaging describe queue orders-billing
kubectl -n messaging get queue orders-billing -o yaml
kubectl -n messaging describe exchange orders-events
```

Những commands chỉ hoạt động nếu Messaging Topology Operator CRDs đã được cài. Tên CR `orders-billing` là **Kubernetes resource name**, có thể khác `spec.name: orders.billing.q` của RabbitMQ queue; đừng đối chiếu sai tên.

### 9.2. CR mẫu và nguy cơ delete/recreate

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: orders-billing
  namespace: messaging
spec:
  name: orders.billing.q
  vhost: /orders
  durable: true
  autoDelete: false
  type: quorum
  deletionPolicy: retain
  rabbitmqClusterReference:
    name: orders-rmq
```

Đây là **minh họa contract**: cần kiểm tra field schema version của Topology Operator cài thực tế bằng `kubectl explain queue.spec`. Với các bản Operator hỗ trợ `deletionPolicy: retain`, xóa Kubernetes CR có thể giữ RabbitMQ resource; mặc định `delete` có thể **xóa queue và mất messages** khi CR bị xóa. Đừng đổi CR name/deletionPolicy bằng guesswork trong production.

**Ghi nhớ:** CR's `spec.type: quorum` khác với AMQP client `x-queue-type=quorum` ở cách khai báo, nhưng cùng nhằm tạo queue type quorum. Nếu queue đang là classic, sửa CR sang quorum không phải migration in-place.

### 9.3. Xác định thủ phạm khi Spring và Operator cùng quản lý

Một tình huống phổ biến:

```text
GitOps/Topology Operator:
  orders.billing.q  durable=true  type=quorum

Spring service release cũ:
  QueueBuilder.durable("orders.billing.q")
  // Không khai báo x-queue-type; DQT có thể khác

Spring service release mới:
  QueueBuilder.durable("orders.billing.q").quorum()

RabbitMQ actual queue:
  classic hoặc quorum, tùy lần tạo đầu tiên.
```

Runbook:

1. Đọc actual queue `type/durable/arguments` trên broker.
2. Đọc Queue CR và status conditions/events của Operator.
3. Đọc Spring bean/runtime configuration của **tất cả replicas**.
4. Xác định version RabbitMQ, DQT/relaxed equivalence policy.
5. Đặt owner **một** bên; nếu platform quản lý, vô hiệu **redeclaration của app** hoặc cho app declare contract nhất quán.
6. Nếu actual queue type sai business goal, lên kế hoạch migrate sang queue mới.
7. Verify messages/consumers, not just CR Ready/Pod Running.

### 9.4. GitOps “reconcile” không phải cập nhật immutable RabbitMQ state

Không dùng:

```text
kubectl delete queue orders-billing
kubectl apply -f new-queue.yaml
```

như giải pháp mặc định. Xóa CR có thể trigger deletion of RabbitMQ queue tùy `deletionPolicy`, làm mất toàn bộ Ready/Unacked data. Với ứng dụng có outbox/idempotency, vẫn phải quản lý điều kiện migration chứ không coi dữ liệu mất là vô hại.

## 10. Quyết định cách sửa: giữ nguyên, thay policy hay migration?

| Nhu cầu | Hướng xử lý | Có cần tạo resource mới? |
| --- | --- | --- |
| Code nhầm `durable=false`, broker đúng `true` | Sửa bean/declare cho `true`; rollback release sai | Không |
| Code khai báo `topic`, broker exchange đúng `direct` | Sửa code về `direct` nếu contract yêu cầu direct | Không |
| Muốn đổi actual exchange từ `direct` sang `topic` | Tạo exchange version mới, migrate bindings/publishers | **Có** |
| Muốn đổi classic queue sang quorum | Tạo **queue quorum mới**, chuyển dữ liệu và consumers | **Có** |
| Muốn đổi `durable` hoặc `autoDelete` của queue hiện hữu | Dùng resource mới/migration khi yêu cầu thật | Thông thường có |
| Muốn đổi `x-max-priority` của classic queue | Tạo queue mới với priority count đúng | **Có** |
| Muốn đổi TTL/DLX/max length do policy quản lý | Update policy theo scope phù hợp, có kiểm chứng | Thường không |
| App gửi x-args không tương đương với queue hiện hữu | Thống nhất contract/owner; cân nhắc policy và redeclaration rules | Phụ thuộc loại argument |
| Sai vhost | Sửa client vhost/permissions; không gộp data ngầm | Tùy dữ liệu hiện hữu |
| Queue dành riêng cho RPC reply bị resource locked | Dùng tên do broker cấp, lifecycle exclusive đúng | Tạo queue tạm mới |

Trước mọi thay đổi, **ưu tiên sửa declaration phía client** để phục hồi dịch vụ nếu broker actual state đang đúng. Nếu business contract bắt buộc đổi immutable behavior, cần kế hoạch có dữ liệu/rollback, không sửa một key rồi hy vọng RabbitMQ chuyển type tự động.

## 11. Migration an toàn khi thật sự phải đổi thuộc tính immutable

### 11.1. Vì sao không “delete + redeclare”?

Giả sử queue `orders.billing.q` có 120.000 Ready và 2.000 Unacked, đang là classic. Đội platform muốn chuyển thành quorum để chịu lỗi node tốt hơn.

**Sai:**

```text
1. rabbitmqctl delete_queue orders.billing.q
2. Declare lại orders.billing.q x-queue-type=quorum
3. Resume producers/consumers
```

Việc xóa queue có thể **mất toàn bộ Ready/Unacked** và bindings; các publisher/consumer đang gửi/nhận có thể lỗi, không có rollback khôi phục messages nếu outbox không đầy đủ. Đổi queue type qua `x-queue-type` **không phải** in-place migration.

**Đúng:** tạo queue **mới có version**, chuyển luồng dữ liệu và kiểm chứng, chỉ retired queue cũ sau khi không còn message hay publisher/consumer phụ thuộc. Dùng `Shovel`/controlled replay nếu có backlog cũ, kết hợp idempotency và message reconciliation.

### 11.2. Sơ đồ migration classic → quorum

```mermaid
flowchart TB
    PUB["Producers: Order service"] --> X{{"orders.events exchange"}}
    X -->|"Routing key orders.created"| OLD[("orders.billing.q<br/>Classic, OLD")]
    X -->|"Sau cutover / binding mới"| NEW[("orders.billing.v2.q<br/>Quorum, NEW")]
    OLD -->|"Shovel hoặc migration worker<br/>ACK source sau confirm target"| NEW
    OLD --> C1["Old consumer / drain"]
    NEW --> C2["Billing v2 consumer<br/>Inbox idempotent"]
    SRC[("Durable Outbox / event source")] -.-> PUB
    C2 --> DB[("Billing DB + eventId unique")]
```

Sơ đồ thể hiện **các lựa chọn trong những giai đoạn khác nhau**, không phải lời khuyên bật tất cả mũi tên cùng lúc. Nếu exchange có **hai bindings** tới OLD và NEW trong thời gian overlap, mỗi publish có thể được route vào **cả hai queues**. Nếu đồng thời Shovel chuyển OLD→NEW, NEW có thể nhận **hai bản** của cùng event. Cần chủ động thiết kế chuyển tiếp, không vô tình bật trùng cả ba đường.

### 11.3. Quy trình migration từng bước

1. **Baseline:** chụp snapshot cấu hình (definitions, policies, type, arguments), ghi Ready/Unacked/bytes, DLQ, consumer count, routing, quorum health và event ID watermark.
2. **Bảo đảm phục hồi:** có durable outbox hoặc nguồn replay, đủ storage/IOPS, giới hạn retry và khả năng đối soát event IDs.
3. **Tạo queue mới:** `orders.billing.v2.q` với `x-queue-type=quorum`, durable, DLX/policies đúng, membership/leader được kiểm tra. Không xóa queue cũ.
4. **Tạo consumer mới:** triển khai Billing v2 với inbox/idempotency. Ban đầu có thể giữ consumer **paused** để thử topology và security.
5. **Quyết định điểm cutover:** tạm pause publishers/consumers trong một thời gian ngắn nếu nghiệp vụ cần FIFO/strict ordering; hoặc chấp nhận at-least-once/duplicates trong overlap với inbox dedup.
6. **Chuyển messages cũ:** dùng Shovel hoặc consumer→publisher chuyển tiếp có confirms: ACK source chỉ khi destination publish được confirm/route hợp lệ. Cân nhắc retries/UNKNOWN và đúng eventId.
7. **Đổi bindings/producers:** trong window đã kiểm soát, chuyển routing của new publications sang queue mới; kiểm tra `mandatory returns` và publisher confirms.
8. **Draining old queue:** đo Ready/Unacked về 0, đảm bảo không có producers vẫn route tới OLD, và không còn Shovel messages pending.
9. **Đối soát:** so sánh unique event IDs outbox, old+new queues, downstream inbox/DB, DLQ, confirm logs và consumer side effects.
10. **Giữ rollback window:** nếu cần quay lại, phục hồi route có kế hoạch; không tạo hai consumers gây double side effects không kiểm soát. Giữ old queue một khoảng retention theo policy.
11. **Retire old:** sau approval, xóa bindings/CR/queue cũ theo runbook cụ thể và dữ liệu đã được bảo đảm; lưu bản definitions trước thao tác.

**Không hứa zero downtime/zero duplicate chung cho mọi migration.** Muốn chuyển tiếp không mất events nhưng vẫn có confirm/ACK timeouts, cần hiểu at-least-once và thiết kế idempotent side effects. Nếu bắt buộc strict ordering toàn cục, phải có single-writer/cutover barrier hoặc cơ chế ordering ở application level.

### 11.4. Tạo queue đích bằng Spring AMQP

Đây là bean cho **queue mới**, không sửa queue cũ:

```java
package com.example.billing.config;

import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BillingV2Queue {
    @Bean
    Queue billingV2QuorumQueue() {
        return QueueBuilder.durable("orders.billing.v2.q")
                .quorum()
                .build();
    }
}
```

Đối với một app chỉ consumer, nếu Topology Operator quản lý queue mới, có thể không cần bean này ở runtime; ưu tiên một owner duy nhất.

### 11.5. Tạo queue đích bằng Messaging Topology Operator

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: orders-billing-v2
  namespace: messaging
spec:
  name: orders.billing.v2.q
  vhost: /orders
  durable: true
  autoDelete: false
  type: quorum
  deletionPolicy: retain
  rabbitmqClusterReference:
    name: orders-rmq
```

**Không áp dụng** vào production nếu chưa kiểm tra Topology Operator version, CR schema và owner. Khi chuyển routing, chỉ tạo queue mới chưa đủ: cần binding mới, publisher mapping và listener queue names, phù hợp security vhost permissions.

### 11.6. Shovel để chuyển messages cũ: nơi có thể gặp duplicate

RabbitMQ Shovel có thể đọc queue cũ rồi publish vào queue mới. Với chế độ acknowledgement `on-confirm` phù hợp, Shovel chờ destination publisher confirm trước khi ACK source, giảm nguy cơ mất message trong transfer. Nhưng nếu destination nhận được message và confirm/ACK bị mất, Shovel có thể chuyển lại **cùng event**. Do đó:

- Giữ stable `messageId`/`eventId`.
- Theo dõi Shovel status, transfer throughput, source backlog, target queue arrival.
- Không ack source trước khi destination được xác nhận **và routing đúng**.
- Không bật binding OLD→NEW fanout trùng với Shovel một cách vô thức.
- Kiểm tra DLX, message persistence, TTL, headers khi chuyển.
- Luôn có consumer inbox idempotent.
- Khi cần strict order, phải kiểm tra prefetch/concurrency và cutover barriers riêng.

### 11.7. Exchange type migration còn nguy hiểm hơn vì đổi routing

Nếu muốn chuyển `orders.events` từ `direct` sang `topic`, tạo `orders.events.v2` kiểu topic, viết đúng binding patterns và tách producer routing:

```text
OLD:
  exchange orders.events       type=direct
  binding key orders.created   -> queue orders.billing.q

NEW:
  exchange orders.events.v2    type=topic
  binding pattern orders.*     -> queue orders.billing.v2.q
```

Với `topic`, dấu `*` match **một** từ trong routing key, `#` match **không hoặc nhiều** từ; với `direct`, binding key được so exact. Đừng tạo exchange mới rồi dùng wildcard patterns thiếu review: có thể route thừa/thiếu events. Thử bắt buộc `mandatory=true` và returns để phát hiện unroutable publishes sau cutover.

### 11.8. Thay TTL/DLX mutable policy không giống immutable migration

Nếu business chỉ muốn tăng retry TTL từ 60 giây lên 120 giây, trước tiên xác minh key có thể điều chỉnh bằng policy trên queue/version đó và client **không hardcode conflicting x-argument**. Hãy staging policy mới trong lab, kiểm tra message expiry/dead-letter behavior, rồi rollout theo vhost/pattern có approval. Không tự chuyển thành “queue v2” nếu dynamic policy đáp ứng được an toàn; ngược lại không cố dùng policy cho `x-queue-type`.

## 12. Bảo toàn dữ liệu: publisher confirms, consumer ACK, DLQ và idempotency

Lỗi declaration thường xuất hiện trước khi listener/producer phục vụ bình thường, nhưng trong rolling deployments hoặc network recovery, đã có message **in-flight**:

### Publisher side

- Nếu khai báo exchange/queue lỗi trước publish, **không đánh dấu source outbox là SENT**.
- Nếu channel bị đóng khi đang có outstanding publisher confirms, các attempts chưa settled là **UNKNOWN**; không kết luận broker chưa lưu.
- Khi retry một attempt, giữ **business eventId**, dùng attemptId mới và backoff/jitter.
- Bật **publisher confirms** và xử lý **mandatory returns**: một confirm ACK không chứng minh message đã vào queue nếu publish unroutable.
- Không tái phát toàn bộ batch với event IDs mới; sẽ làm duplicate side effects khó deduplicate.

### Consumer side

- Consumer manual ACK hoặc container-managed ACK **sau khi DB transaction commit**, không ACK trước để “giảm queue”.
- Khi consumer mất channel do declaration lỗi, những deliveries chưa ACK có thể được requeue/redeliver.
- Mọi business side effect cần **idempotency key**/inbox unique constraint theo eventId.
- Nếu message không xử lý được, dùng bounded retry, DLX/DLQ và owner/triage. Không dùng `basicNack(requeue=true)` vô hạn tạo hot loop.
- Khi migration, old/new consumer có thể đồng thời nhận cùng logical event; phải đối soát unique event IDs.

### SQL inbox/outbox mẫu

```sql
-- PostgreSQL minh họa, migration và index phải được review.
CREATE TABLE consumed_event (
    event_id       varchar(128) PRIMARY KEY,
    consumer_name  varchar(128) NOT NULL,
    processed_at   timestamptz NOT NULL DEFAULT now()
);

-- Trong một DB transaction:
-- 1. INSERT eventId vào inbox nếu chưa tồn tại.
-- 2. Nếu INSERT có conflict, bỏ qua business side effect.
-- 3. Nếu mới, ghi side effect + commit rồi ACK AMQP.
```

Nếu có **nhiều consumer groups độc lập** cùng cần xử lý một event, primary key chỉ `event_id` trong bảng chung có thể sai: group A đã ghi khiến group B bị coi là duplicate. Khi đó dùng unique constraint **`(consumer_name, event_id)`**, hoặc bảng inbox riêng cho mỗi consumer service.

```sql
CREATE TABLE consumed_event_per_service (
    consumer_name varchar(128) NOT NULL,
    event_id      varchar(128) NOT NULL,
    processed_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

**Exactly-once effect** chỉ được hiểu trong phạm vi transaction/side effect được bảo vệ; RabbitMQ AMQP vẫn có thể **deliver at-least-once** và tạo physical duplicates. Nếu side effect là một HTTP API không hỗ trợ idempotency key, inbox DB đơn lẻ không đủ để đảm bảo external side effect exactly once.

## 13. Chẩn đoán tự động, metrics và observability

### 13.1. Những metrics nên phát từ ứng dụng

RabbitMQ broker có thể expose connections/channels, nhưng bản thân `PRECONDITION_FAILED` thường dễ phát hiện nhất qua application error logs, Spring `DeclarationExceptionEvent` và protocol close reason. Đề xuất custom metrics:

| Metric đề xuất | Label cardinality thấp | Ý nghĩa |
| --- | --- | --- |
| `app_rabbitmq_declare_failure_total` | service, resource_kind, reply_code, environment | Số lần declare lỗi |
| `app_rabbitmq_channel_closed_total` | service, reason_class | Số channels đóng bất thường |
| `app_rabbitmq_topology_expected_version` | service, topology_version | Contract version dự kiến |
| `app_rabbitmq_topology_check_success` | service, vhost_group | 1 khi startup compatibility check đạt |
| `app_rabbitmq_publisher_unknown_total` | service, exchange | Attempt chưa xác định sau channel close |
| `app_rabbitmq_consumer_startup_failure_total` | service, listener_id | Container không start được |

Đây là **tên metrics thiết kế**, không phải RabbitMQ builtin series. Không dùng `queueName` nếu queue được tạo động hàng nghìn tên, không dùng `messageId`/`eventId`/`channelId` làm Prometheus labels. Các định danh cụ thể nên ở **structured logs/traces** có redaction và retention.

### 13.2. Alert và dashboard minh họa

```promql
# Any topology declaration failure in past 10 minutes.
increase(
  app_rabbitmq_declare_failure_total{
    environment="prod"
  }[10m]
) > 0
```

Với service quan trọng, đây có thể là **deployment blocker**; nhưng không đặt mọi warning thành critical page nếu một lab resource optional không ảnh hưởng business. Có dashboard:

- Deployments/version/canary status.
- Rate lỗi `406` phân loại queue/exchange và service.
- Consumer count vs expected listeners; per-queue Ready/Unacked/Total.
- Publisher confirmed/returned/UNKNOWN attempts.
- RabbitMQ channel churn và connection recovery.
- Quorum queue type/leader, TTL/DLX policy changes.
- Topology Operator reconcile status và GitOps drift.

### 13.3. Structured log hữu ích

```json
{
  "time": "2026-11-28T03:00:00Z",
  "environment": "prod",
  "service": "billing-worker",
  "release": "billing-2.4.1",
  "rabbitmqCluster": "rmq-orders",
  "vhost": "/orders",
  "resourceKind": "queue",
  "resourceName": "orders.billing.q",
  "amqpReplyCode": 406,
  "mismatchedProperty": "x-queue-type",
  "received": "quorum",
  "current": "classic",
  "action": "blocked-rollout"
}
```

Log trên là **minh họa đã rút gọn**, không phải một sự kiện thực. Không log credentials, connection URI có password, toàn bộ message payload hay thông tin khách hàng.

### 13.4. CI/CD topology contract test

Một pipeline tốt kiểm tra:

1. Definitions/CRs/Java Queue builders từ các services đều thống nhất về **cluster/vhost/name/type**.
2. Durable/exclusive/autoDelete và immutable x-arguments tương đương.
3. Những thay đổi mutable thuộc **policy owner** được xét theo scope/priority.
4. Cài một ephemeral RabbitMQ broker lab với release tương thích.
5. Lần đầu declare thành công; **lần hai với cùng contract** phải idempotent.
6. Lần hai với thuộc tính trái contract phải phát hiện được 406 trên channel riêng.
7. Không auto-delete production resource khi schema migration fail.
8. Verify publisher mandatory returns/confirm và consumer idempotency sau rollout.

Không chỉ “test app khởi động trên broker rỗng”: môi trường production có **queue tồn tại từ nhiều release trước**, nên cần test **redeclaration against persisted topology** hoặc tạo broker seeded definitions từ source-of-truth.

## 14. Integration test với Testcontainers và JUnit 5

Để kiểm tra broker thực sự trả `406`, test cần RabbitMQ thật trong môi trường cô lập, không chỉ mock `RabbitAdmin`. Testcontainers cung cấp `RabbitMQContainer` để chạy một RabbitMQ test riêng, không cần phụ thuộc broker production.

### 14.1. Dependencies test

```xml
<!-- Chỉ trong test scope; version do BOM/test platform quản lý. -->
<dependency>
  <groupId>org.testcontainers</groupId>
  <artifactId>rabbitmq</artifactId>
  <scope>test</scope>
</dependency>
<dependency>
  <groupId>org.testcontainers</groupId>
  <artifactId>junit-jupiter</artifactId>
  <scope>test</scope>
</dependency>
<dependency>
  <groupId>org.junit.jupiter</groupId>
  <artifactId>junit-jupiter</artifactId>
  <scope>test</scope>
</dependency>
```

Mã dưới đây minh họa Testcontainers Java 1.x. Với Testcontainers major versions mới, cần điều chỉnh artifact coordinates/APIs theo tài liệu release đang dùng. CI phải có Docker/container runtime được phê duyệt; không được kết nối đến RabbitMQ production để chạy integration test.

### 14.2. Test redeclare, 406 và channel recovery

```java
package com.example.rabbitmq.troubleshooting;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.ShutdownSignalException;
import java.io.IOException;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class QueuePropertyEquivalenceIT {
    @Container
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer(
                    DockerImageName.parse("rabbitmq:4.3-management"))
                    .withEnv("RABBITMQ_DEFAULT_USER", "lab_user")
                    .withEnv("RABBITMQ_DEFAULT_PASS", "lab_password");

    @Test
    void mismatchedDurableClosesOnlyDeclarationChannel()
            throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(rabbit.getHost());
        factory.setPort(rabbit.getAmqpPort());
        factory.setUsername("lab_user");
        factory.setPassword("lab_password");

        String name = "lab.406." + UUID.randomUUID();
        try (Connection connection = factory.newConnection()) {
            try (Channel create = connection.createChannel()) {
                create.queueDeclare(name, false, false, false, null);
            }

            IOException failure;
            try (Channel wrong = connection.createChannel()) {
                failure = assertThrows(IOException.class,
                        () -> wrong.queueDeclare(
                                name, true, false, false, null));
                assertFalse(wrong.isOpen());
            }

            assertTrue(isPreconditionFailed(failure));
            assertTrue(connection.isOpen());

            // New channel and correct declaration.
            try (Channel correct = connection.createChannel()) {
                correct.queueDeclare(
                        name, false, false, false, null);
                correct.queueDelete(name, true, true);
            }
        }
    }

    static boolean isPreconditionFailed(Throwable error) {
        for (Throwable t = error; t != null; t = t.getCause()) {
            if (t instanceof ShutdownSignalException signal
                    && signal.getReason() instanceof AMQP.Channel.Close close
                    && close.getReplyCode() == 406) {
                return true;
            }
        }
        return false;
    }
}
```

**Ý nghĩa của test:**

1. Queue test có prefix riêng/UUID, không đụng queue production.
2. Lần đầu khai báo thành công, lần hai với `durable` khác gây 406.
3. Kết quả là lỗi trên **channel**, connection khác có thể còn hoạt động.
4. Tạo channel mới, khai báo lại đúng thuộc tính và dọn resource test bằng conditional delete.
5. Không cố gắng đổi queue cũ từ non-durable thành durable bằng một lần declare.

**Lưu ý version:** tag image `rabbitmq:4.3-management` là minh họa; khi chạy thật chọn tag được registry/CI hỗ trợ và version tương thích. Bài chỉ viết tài liệu, **không chạy Maven/JUnit/Gradle** ở bước worker này.

### 14.3. Test contract Spring Boot

Ứng dụng cần thêm các test:

- Startup `RabbitAdmin` trên broker có **definitions từ release trước**, không chỉ broker rỗng.
- Redeclare với cùng contract phải thành công; x-arguments không bị serialize lệch.
- Với quorum queue, xem actual `type=quorum` qua HTTP API/CLI, không chỉ app bean name.
- Listener có thể subscribe và nhận message đúng routing key/binding.
- Một thay đổi cố ý khác immutable property phải fail-fast và không delete queue.
- Publisher confirms, mandatory returns và consumer idempotency vẫn hoạt động sau rollout.

CI chỉ kiểm thử “clean install” có thể bỏ sót **resource cũ tồn tại từ nhiều bản release**. Dùng seeded topology/contract snapshots và thử nhiều application versions khi có rolling deploy.

## 15. Thực hành chẩn đoán theo tình huống

Tất cả bài sau phải chạy trên RabbitMQ **lab/vhost test**, với queues/exchanges chỉ dành cho bài học. Không xóa hoặc sửa bất kỳ resource đang giữ message production, kể cả thông qua Kubernetes CR.

### Bài 1 — Durable mismatch

Tạo queue `lab.406.durable` với `durable=true`, rồi khai báo cùng tên với `durable=false` từ **channel mới**.

**PASS:** ghi được error 406, nhận diện received/current, chứng minh broker không thay đổi durable hiện tại. Tạo channel mới với thuộc tính đúng thì declare thành công.

### Bài 2 — Exchange type mismatch

Tạo exchange `lab.406.ex` loại `direct`, rồi declare type `topic`. Đọc error text, kiểm tra `rabbitmqctl list_exchanges`.

**PASS:** exchange vẫn là `direct`; giải thích vì sao đổi type thay đổi routing semantics.

### Bài 3 — TTL khác x-arguments

Tạo queue `lab.406.ttl` với `x-message-ttl=60000`, rồi redeclare `120000`. Đọc `arguments` qua HTTP API.

**PASS:** nêu rõ milliseconds, received/current và hướng dùng policy có kiểm soát khi phù hợp.

### Bài 4 — autoDelete khác durable

Tạo `durable=true,autoDelete=false` và thử `autoDelete=true` trên channel khác. So sánh với thay đổi `durable`.

**PASS:** hiểu những thuộc tính độc lập và vì sao declare không tự cập nhật chúng.

### Bài 5 — Classic vs quorum

Tạo queue classic test, sau đó thử `x-queue-type=quorum`. Nếu broker có relaxed check và không báo 406, dùng CLI chứng minh queue vẫn là classic.

**PASS:** không tuyên bố relaxed equivalence là migration.

### Bài 6 — Default Queue Type

Trên vhost test, đổi DQT theo tài liệu RabbitMQ version đang chạy. Tạo một queue mới **không gửi x-queue-type**, đồng thời xem type của queue đã tồn tại.

**PASS:** DQT chỉ ảnh hưởng queue tạo mới, không đổi queue cũ.

### Bài 7 — Classic priority immutable

Khai báo classic queue test có `x-max-priority=5`, sau đó thử 10.

**PASS:** ghi nhận mismatch/behavior và trình bày phương án queue v2 thay vì cố cập nhật.

### Bài 8 — Exclusive reply queue

Trên broker lab, hai connections cố khai báo cùng một tên queue exclusive, rồi chuyển sang broker-named exclusive reply queues.

**PASS:** phân biệt `405 RESOURCE_LOCKED` và `406`, giải thích race khi reconnect.

### Bài 9 — Sai vhost

Tạo queues cùng tên tại `/` và `/orders` với properties khác nhau. Đăng nhập mỗi vhost bằng đúng quyền, đọc CLI/API và quan sát khác biệt.

**PASS:** biết khóa xác định resource là **cluster + vhost + kind + name**.

### Bài 10 — RabbitAdmin và DeclarationExceptionEvent

Trong Spring Boot lab, tạo `@Bean Queue` với thuộc tính trái actual resource. Thu thập `DeclarationExceptionEvent` và log exception, sau đó sửa bean.

**PASS:** không bật ignoreDeclarationExceptions như cách chữa lỗi vĩnh viễn.

### Bài 11 — Consumer chỉ tham chiếu queue

Với platform quản lý topology, dùng `@RabbitListener(queues="orders.billing.q")` và không tự declare resource không thuộc sở hữu.

**PASS:** consumer chạy nếu queue đã provision đúng, không có hai sources-of-truth tranh chấp.

### Bài 12 — Two-release rolling deployment

Chạy service v1 định nghĩa `direct exchange`, v2 định nghĩa `topic exchange` cùng tên trên lab.

**PASS:** thấy v2 gặp 406 trong khi v1 có thể vẫn publish; giải thích vì sao đây là config drift giữa deployments.

### Bài 13 — Policy vs client x-argument

Trên queue test, thử TTL từ policy và từ hardcoded x-argument. Xem `arguments`, applied `policy` và effective behavior; điều chỉnh policy an toàn ở lab.

**PASS:** hiểu precedence và không dùng policy để thay `x-queue-type`.

### Bài 14 — HTTP API path encoding

Truy vấn queue qua `/api/queues/%2Forders/orders.billing.q` và thử sai `/api/queues/%2F/...`.

**PASS:** phân biệt sai vhost/404 với declare mismatch/406.

### Bài 15 — Topology Operator drift

Trên Kubernetes lab đã cài Messaging Topology Operator, tạo Queue CR có `type=quorum`; cho Spring app cố declare classic. Xem `kubectl describe queue`, Operator status và RabbitMQ logs.

**PASS:** xác định controller owner, actual type và con đường sửa/migration.

### Bài 16 — deletionPolicy retain

Trên **queue test rỗng**, tạo Queue CR `deletionPolicy: retain` nếu Operator version hỗ trợ. Xóa CR lab và kiểm tra queue có còn trong RabbitMQ hay không. So sánh default `delete` trên một resource test khác không có messages.

**PASS:** nhận biết xóa CR có thể xóa dữ liệu broker, không dùng làm rollback production.

### Bài 17 — Classic → quorum migration

Tạo old classic queue và new quorum queue với **hai tên khác nhau** trên cluster test có quorum members phù hợp. Publish 100 event IDs, dùng Shovel/migration worker, xác nhận destination trước ACK source.

**PASS:** downstream inbox có đầy đủ unique event IDs; có thể có duplicate deliveries nhưng không tạo duplicate side effects.

### Bài 18 — Direct → topic migration

Tạo exchange mới `lab.events.v2` thay vì redeclare old exchange. Thử binding patterns `orders.*` và `orders.#`, quan sát mandatory returns khi key không match.

**PASS:** không route thừa/thiếu messages trong cutover.

### Bài 19 — Consumer redelivery sau channel error

Cho consumer lab nhận một số messages manual ACK, rồi đóng channel qua lỗi declaration trên chính channel test. Khi client reconnect, theo dõi redelivery và kiểm tra idempotent inbox.

**PASS:** event side effects được commit một lần dù có redelivery. Không cố ACK trên channel đã đóng.

### Bài 20 — Seeded topology integration test

Seed RabbitMQContainer bằng định nghĩa từ app v1 rồi chạy auto-declaration của app v2. Thử một trường hợp tương thích và một trường hợp bất tương thích.

**PASS:** CI chặn release có 406 trước production, không xóa resource hoặc bỏ qua lỗi.

### Bài 21 — Publisher confirm UNKNOWN khi channel đóng

Trong broker lab, tạo outstanding confirm attempt rồi gây lỗi declaration trên publishing channel riêng. Theo dõi các attempts chưa settle, retry từ outbox cùng eventId.

**PASS:** không đánh dấu sent/confirmed bừa; consumer có inbox dedup.

### Bài 22 — Viết runbook rollback

Giả lập release mới gây `406 inequivalent x-queue-type` nhưng classic queue cũ vẫn có 10.000 messages. Chọn giữa rollback code, chỉnh declarations tương đương hoặc migrate sang queue v2.

**PASS:** có owner, thời gian, dừng publish hay không, cách xử lý messages, rollback conditions; **không purge/delete queue**.

## 16. Troubleshooting: triệu chứng → nguyên nhân → bước tiếp theo

| Triệu chứng | Chẩn đoán ưu tiên | Hành động an toàn | Không nên làm |
| --- | --- | --- | --- |
| `inequivalent durable received false current true` | App mới declare non-durable, queue hiện durable | Đổi app về durable=true; xác minh contract | Xóa queue durable đang có messages |
| `inequivalent type for exchange` | Exchange loại direct/topic khác | Xác nhận business routing; rollback code hoặc tạo exchange v2 | Cố “đổi type” bằng redeclare |
| `inequivalent x-message-ttl` | Client hardcoded TTL khác actual argument | Đọc arguments, policies; thống nhất owner | Tự gỡ TTL/đặt 0 trên production |
| `inequivalent x-queue-type` | Classic/quorum hoặc DQT/relaxed check | Đọc actual `type`, server version; migration nếu thật cần đổi | Coi relaxed check là convert type |
| `x-max-priority` mismatch | Priority max immutable | Tạo queue v2/rollback contract | Policy update để “đổi” max priority |
| `inequivalent auto_delete` | Client reply/temp queue vs shared queue | Sửa lifecycle/queue name/owner | Tắt autoDelete mù nếu queue cần dọn |
| `RESOURCE_LOCKED 405` | Exclusive queue thuộc connection khác | Dùng broker-named reply queue | Lặp reconnect/declare cùng tên |
| `NOT_FOUND 404` | Queue/exchange/vhost chưa có | Provision resource trước app | Quy mọi 404 thành 406 |
| `ACCESS_REFUSED 403` | Permissions/user/vhost sai | Kiểm tra configure/write/read ACLs | Dùng admin user trong app để né |
| Spring app fail lúc bootstrap | RabbitAdmin auto-declare sai resource | Đọc `DeclarationExceptionEvent` và actual state | Bật ignore exceptions toàn cục |
| Một số queues thiếu sau deploy | Admin dừng declarations sau 406 | Sửa error đầu tiên; redeploy kiểm tra | Coi queue thiếu là nguyên nhân duy nhất |
| Chỉ một pod bị lỗi | Mixed app versions/rollout; config riêng | So sánh image/env/Secret/vhost của pod | Restart tất cả RabbitMQ nodes |
| K8s Queue CR Ready=False | Topology Operator reconcile lỗi/CR mismatch | Đọc CR status, broker actual state và Operator logs | Delete CR ngay lập tức |
| Queue CR đổi type bị webhook reject | Immutable Queue CR field hoặc broker property | Tạo resource v2 có plan | Force delete CR/PVC để bỏ validation |
| App vẫn chạy khi ignore 406 | Broker giữ **actual cũ**, không giống desired | Kiểm tra side effects/SLO; bật alert | Xem warning là đã thành công |
| Publisher không nhận confirm | Channel closed trước settle | Pending attempts → UNKNOWN; outbox retry | Gửi lại ID mới và xóa outbox |
| Consumer sau restart nhận message trùng | ACK lost/channel close | Inbox idempotent rồi ACK | Coi duplicate delivery là lỗi RabbitMQ |
| `No route` nhưng exchange declare OK | Binding key hoặc vhost sai | Mandatory returns, kiểm tra bindings | Sửa durable/queue type không liên quan |
| Message mất sau “fix queue” | Queue bị purge/delete/recreate | Incident response/data reconciliation | Tiếp tục xóa DLQ/queues khác |
| `rabbitmqctl list_queues` không có resource | Sai vhost, name, offline queue, permission | Đọc vhosts/topology/status | Tạo ngẫu nhiên queue cùng tên khác kiểu |
| CLI/HTTP thấy queue type khác app | Multiple owners hoặc DQT khác | Contract diff, migration release plan | Ẩn mismatch bằng config relax không review |

### 16.1. Khi lỗi tái diễn sau reconnect

RabbitMQ Java Client hoặc Spring có cơ chế automatic recovery. Điều đó **không sửa** durable/TTL/type mismatch. Sau recovery, client vẫn thực hiện declarations sai và channel có thể bị đóng lại:

```text
network disconnect
  -> reconnect succeeds
  -> Spring RabbitAdmin redeclares queue
  -> 406 mismatch
  -> channel closed
  -> retry/recovery loop
```

Hướng điều tra: dừng publish retries không cần thiết, lấy exception đầu tiên, soạn một **compatibility patch** trong app/CR và rollback nếu cần. Không tăng số reconnect threads/tốc độ retry để “vượt” lỗi metadata.

### 16.2. Khi lỗi chỉ xuất hiện sau môi trường production restore

Khi restore definitions hoặc attach lại data volume, properties thực tế có thể là **schema cũ**, trong khi app mới đang khai báo schema mới. Điều tra:

1. RabbitMQ server version trước/sau restore.
2. Vhost DQT/policies/operator policies.
3. Queue/exchange definitions đã restore, dữ liệu còn hay không.
4. App image/config, Spring AMQP version và RabbitAdmin behavior.
5. Feature flags/queue type compatibility và supported upgrade path.

Không sửa database files trong RabbitMQ data directory hoặc chạy `force_reset` để đổi metadata; hãy chọn migration có kiểm soát.

## 17. Runbook sản xuất: khắc phục mà không mất dữ liệu

### Giai đoạn A — Phát hiện và cô lập

1. Alert theo `406` hoặc consumer startup failures. Ghi **cluster, vhost, resource kind/name, mismatched property, received/current**.
2. Xác định phạm vi: một app release, tất cả replicas hay nhiều services? Có rolling deploy không?
3. Đánh dấu change/deployment đang gây lỗi, cân nhắc **pause rollout**, không liên tục redeploy thêm instances với schema sai.
4. Kiểm tra actual broker state bằng **read-only** CLI/HTTP, queue Ready/Unacked/Total và DLQ.
5. Thu thập declaration sources: Spring beans, Java Client, GitOps/Topology Operator, definitions/policy và version.
6. Ghi lại nguồn sự thật, owner, release đang đúng và thời điểm lỗi bắt đầu.

### Giai đoạn B — Ra quyết định

**Khi broker actual thuộc tính đang đúng business contract:**

- Sửa khai báo phía app/CR sai; rollback app release hoặc patch declaration.
- Kiểm tra **mọi** producers/consumers có sử dụng đúng contract.
- Redeploy sau khi đã test trên broker có resource tương đương, không tạo queue mới ngầm.

**Khi business contract cần thuộc tính immutable khác:**

- Chuẩn bị migration resource version mới, old queue còn nguyên.
- Dùng outbox/replay/Shovel với confirms/ACK, bản đồ routing và owner rõ.
- Đo sự kiện đến destination và idempotent side effects.
- Chỉ retire old queue khi đã drain/đối soát và có approval.

**Khi thuộc tính có thể thay qua policy:**

- Thay policy có scope/version/priority phù hợp sau kiểm thử.
- Xác minh client hardcoded x-arguments không còn conflict.
- Kiểm tra TTL/DLX/overflow tác động tới **messages đang tồn tại**.
- Theo dõi rollout và có plan khôi phục policy.

### Giai đoạn C — Khôi phục dịch vụ

1. Kiểm tra lần declare mới trả `queue.declare-ok` hoặc `exchange.declare-ok`.
2. Confirm không còn `406` trên tất cả pods, các admins/Operators reconciliation healthy.
3. Kiểm tra consumers subscribe đúng queue/vhost, Ready/Unacked/ACK rates trở lại.
4. Publish event lab/probe an toàn qua exchange/routing key thực với **mandatory returns + publisher confirms**.
5. Với quorum queue, kiểm tra queue type, leader/members/quorum status; đừng chỉ dựa Pods Ready.
6. Theo dõi publisher UNKNOWN attempts từ rollout, outbox pending, DLQ/retry backlog.
7. Đối soát unique eventIds giữa source outbox và downstream inbox/DB.

### Giai đoạn D — Postmortem và ngăn tái phát

1. Ghi root cause: owner tranh chấp, code drift, accidental queue type change, import definitions, DQT hay policy.
2. Lưu exact error code/property/value và mapping sang service release.
3. Bổ sung CI seeded-topology equivalence tests; cảnh báo declaration failure.
4. Quy định ownership “platform manages topology” hoặc “app manages topology” cho mỗi resource.
5. Đặt migration review gate cho mọi thay đổi durable/exclusive/autoDelete/type/immutable arguments.
6. Cập nhật runbook, dashboard và production release checklist.

### Dừng lại và xin phê duyệt khi...

- Queue có Ready/Unacked messages nhưng đề xuất giải pháp là `delete/purge`.
- Cần thay classic→quorum/stream hoặc exchange direct→topic.
- Có nhiều producers chưa chắc đã đổi routing/binding.
- Không có durable outbox/replay hoặc consumer idempotency.
- Đề xuất thay `x-message-ttl`, overflow hoặc DLX có thể khiến messages expire/drop.
- Có dấu hiệu broker quorum unavailable hoặc data volume đang lỗi.

**Thông điệp cốt lõi:** 406 là tín hiệu “topology contract không nhất quán”. Khôi phục đúng contract trước; nếu phải đổi contract, migrate có kiểm soát. **Không coi xóa tài nguyên là sửa lỗi cấu hình.**

## 18. Checklist triển khai và xử lý production

### Topology và ownership

- [ ] Mỗi resource có **một owner** rõ ràng (application/Topology Operator/IaC), không có nhiều sources-of-truth khác nhau.
- [ ] Có inventory theo **cluster/vhost/resource kind/name**, không chỉ queue name.
- [ ] Exchange type, durable, autoDelete, internal và optional arguments được review.
- [ ] Queue durable, exclusive, autoDelete và immutable arguments được kiểm chứng.
- [ ] Queue type (classic/quorum/stream) là contract có migration review gate.
- [ ] DQT/default_queue_type và relaxed equivalence checks được ghi nhận theo version, không coi là công cụ migration.
- [ ] Chỉ dùng policies cho những keys mà RabbitMQ hỗ trợ update động; kiểm tra client x-arguments precedence.
- [ ] Thống nhất exchange/binding/routing key, TTL/DLX/overflow và producer mandatory returns.
- [ ] Topology Operator CR version/schema/deletionPolicy được kiểm tra trước apply; không xóa CR như cách “update” queue.
- [ ] Spring `RabbitAdmin`, `@Bean Queue`, `@Bean Exchange` và multiple admins được cấu hình scope đúng.

### Khi có PRECONDITION_FAILED

- [ ] Giữ log `reply-code=406`, `reply-text`, class/method, current/received.
- [ ] Phân biệt 406 với `404 NOT_FOUND`, `403 ACCESS_REFUSED`, `405 RESOURCE_LOCKED`.
- [ ] Không gọi declare thử nhiều combinations trên tài nguyên production.
- [ ] Không reuse channel đã bị broker đóng.
- [ ] Không retry 406 liên tục như network transient error.
- [ ] Dùng CLI/HTTP read-only để lấy actual arguments/type/policy, không kết luận từ app config một phía.
- [ ] Kiểm tra Ready/Unacked/Total, consumers, DLQ và quorum trước bất kỳ thao tác phá hủy.
- [ ] Có thể **pause rollout** và rollback app declaration nếu broker đang giữ contract đúng.
- [ ] Không bật `ignoreDeclarationExceptions` như giải pháp cố định cho mismatch nghiêm trọng.
- [ ] Không dùng `missingQueuesFatal=false` hay tăng retry để che lỗi config.

### Migration và data integrity

- [ ] Với immutable change, tạo **versioned queue/exchange mới**, có cutover plan và rollback window.
- [ ] Không xóa/purge queue cũ nếu còn messages hoặc outbox/inbox chưa đối soát.
- [ ] Có kiểm soát overlap dual-binding/Shovel để tránh duplicate routing không dự tính.
- [ ] Publisher dùng confirms và mandatory returns, retry UNKNOWN cùng business eventId.
- [ ] Consumer ACK sau business commit, inbox idempotency và DLQ/retry bounded.
- [ ] Chuyển backlog với confirm destination trước ACK source và theo dõi unknown outcomes.
- [ ] Với strict ordering, có barrier/single-writer hoặc giao kèo ordering khác.
- [ ] Migration được kiểm tra trên môi trường có **resource persisted từ release cũ**, không chỉ broker rỗng.
- [ ] So sánh unique eventId set source/destination, không chỉ queue depth=0.
- [ ] Xác nhận rollout không sinh thêm 406, channel churn hoặc consumer startup failures.

### Monitoring, CI và bảo mật

- [ ] Có alert cho declaration failures, consumer failed-to-start và Topology Operator reconcile errors.
- [ ] Log được service version, resource identity, mismatched field, received/current mà không lộ credentials.
- [ ] Metrics labels cardinality hữu hạn; không dùng eventId/orderId/message payload.
- [ ] CI có seeded-topology tests, property equivalence tests và migration compatibility gate.
- [ ] Java Client/Spring AMQP/RabbitMQ/Operator versions được pin/test tương thích.
- [ ] App user có least-privilege `configure/write/read`; không mở admin credentials để “né” 403.
- [ ] Runbook có on-call, ownership, stop condition và escalation cho thao tác xóa/migration.
- [ ] Sau sự cố, đối soát outbox/inbox/DLQ/ACK/confirm và cập nhật topology contracts.

## 19. Câu hỏi tự kiểm tra

1. AMQP 0-9-1 `PRECONDITION_FAILED` có reply code bao nhiêu?
2. Khi queue đã tồn tại với properties giống declaration, RabbitMQ trả gì?
3. Vì sao `queue.declare` không phải update resource?
4. `406` thường đóng **channel** hay chắc chắn đóng toàn bộ connection?
5. Tại sao client không thể tiếp tục dùng channel đã nhận 406?
6. Trong log `received false, current true`, bên nào là mong muốn của client hiện tại?
7. Vì sao cùng queue name nhưng vhost khác là resources khác nhau?
8. Những queue properties nào cần kiểm tra ngoài `durable`?
9. Một exchange hiện type `direct` có thể được đổi sang `topic` bằng declare lại không?
10. Queue classic có thể biến thành quorum chỉ bằng `x-queue-type` hay policy không?
11. `default_queue_type` có ảnh hưởng gì với queue đã tồn tại?
12. Relaxed property equivalence của `x-queue-type` có chuyển dữ liệu/type không?
13. `x-max-priority` có phải thuộc tính đổi được động qua policy không?
14. Khi nào nên dùng broker-named exclusive reply queues thay vì fixed name?
15. Phân biệt `405 RESOURCE_LOCKED` và `406 PRECONDITION_FAILED`?
16. `rabbitmqctl list_queues` cần có những fields nào để chẩn đoán?
17. `rabbitmqctl list_exchanges` giúp xác minh gì?
18. Management API path `/api/queues/%2Forders/...` có ý nghĩa gì?
19. `queueDeclarePassive` có thể so sánh toàn bộ x-arguments không?
20. Vì sao thay code từ hardcoded `x-message-ttl` sang policy chưa chắc giải quyết hết mọi declaration conflicts?
21. User policy và operator policy có thứ tự ưu tiên thế nào so với client x-arguments?
22. `RabbitAdmin` tự động declare resources ở thời điểm nào?
23. `DeclarationExceptionEvent` cung cấp những dữ liệu gì?
24. Vì sao bật `ignoreDeclarationExceptions(true)` có thể gây nguy cơ data safety?
25. `missingQueuesFatal=false` có giải quyết 406 khi queue type sai không?
26. Nếu Spring producer và consumer cùng sở hữu `@Bean Queue` nhưng khai báo khác nhau, lỗi có thể lặp thế nào trong rolling deploy?
27. Messaging Topology Operator khác Cluster Operator về loại resources quản lý như thế nào?
28. Vì sao xóa Queue CR ở Kubernetes có thể khiến RabbitMQ queue/data bị xóa?
29. Khi nào nên đặt `deletionPolicy: retain`, và có phải nó tự migration dữ liệu không?
30. Nếu muốn classic→quorum, những bước tạo/migrate/verify quan trọng nhất là gì?
31. Khi có Shovel và binding dual-route cùng lúc, duplicate xuất hiện bằng cách nào?
32. Vì sao ACK source phải đến sau khi destination publish được xác nhận?
33. Publisher confirm ACK có tự chứng minh message đã route đến đúng queue không?
34. Nếu channel đóng trước publisher confirm, trạng thái pending attempts là gì?
35. Vì sao phải giữ business eventId khi retry?
36. Khi consumer redelivery sau channel loss, làm sao tránh duplicate DB side effect?
37. RabbitMQ 406 có nghĩa RabbitMQ broker down hoặc memory/disk alarm không?
38. Vì sao integration test chỉ chạy trên broker rỗng có thể bỏ sót 406 ở production?
39. Nêu ba tình huống phải pause rollout/escale trước khi can thiệp resource.
40. Điều kiện nào cho phép xác nhận sự cố đã phục hồi hoàn toàn, ngoài việc không còn log 406?

## 20. Tài liệu tham khảo

Các tài liệu chính thức dưới đây hỗ trợ những quy tắc về property equivalence, queue/exchange declarations, policies, Spring RabbitAdmin, Kubernetes Operator và migration. Đối chiếu **đúng RabbitMQ/Java Client/Spring AMQP/Operator version** đang triển khai:

- [RabbitMQ — Queues: Declaration and Property Equivalence](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Exchanges: Properties and Optional Arguments](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Quorum Queues: Declaring and Equivalence](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Virtual Hosts and Default Queue Type](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — Optional Arguments and Policies](https://www.rabbitmq.com/docs/parameters)
- [RabbitMQ — Queue Length Limits](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Time-to-Live](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Clustering and Reliability](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — Management HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Migrating Classic to Quorum Queues](https://www.rabbitmq.com/blog/2023/03/02/quorum-queues-migration)
- [RabbitMQ — Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/)
- [Spring AMQP — Broker Configuration / RabbitAdmin](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — DeclarationExceptionEvent API](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/core/DeclarationExceptionEvent.html)
- [Spring AMQP — Sending Messages with RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring Boot — RabbitMQ AMQP Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Kubernetes Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ — Messaging Topology Operator](https://www.rabbitmq.com/kubernetes/operator/using-topology-operator)
- [RabbitMQ — Messaging Topology Operator API](https://github.com/rabbitmq/messaging-topology-operator/blob/main/docs/api/rabbitmq.com.ref.asciidoc)
- [Kubernetes — Custom Resources and Controllers](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/)
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/)
