# Quản lý topology: ứng dụng tự khai báo hay hạ tầng cấp phát trong RabbitMQ?

## 1. Mục tiêu và bài toán

Trong một hệ thống nhắn tin bất đồng bộ, **topology RabbitMQ** là tập hợp tài nguyên và quan hệ định tuyến giúp message đi từ publisher đến đúng consumer. Khi triển khai microservice, nhóm phát triển thường gặp câu hỏi:

> Ai nên tạo exchange, queue, binding và policy: chính ứng dụng Java/Spring AMQP lúc khởi động, hay hạ tầng qua pipeline cấu hình/IaC trước khi ứng dụng chạy?

Không có một câu trả lời phù hợp cho mọi trường hợp. Khác biệt nằm ở **quyền sở hữu, vòng đời, quy mô triển khai, khả năng kiểm soát thay đổi và phục hồi**.

Bài thuộc chương **Topology và định tuyến** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Các ví dụ dựa trên AMQP 0-9-1 và RabbitMQ Java client/Spring AMQP; quyết định topology là nền cho publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Sau bài này, bạn sẽ có thể:

1. Phân biệt **application-declared topology**, **infrastructure-provisioned topology** và **mô hình kết hợp**.
2. Xác định ai sở hữu exchange, queue, binding, policy và quyền AMQP.
3. Mô tả tính lặp lại (idempotence) của lệnh declare, lỗi `PRECONDITION_FAILED` và rủi ro drift.
4. Tổ chức thứ tự provisioning để publisher không phát sự kiện khi chưa có đường định tuyến cần thiết.
5. Viết ví dụ Java client và Spring AMQP cho cả hai chiến lược.
6. Thiết kế pipeline thay đổi topology, migration queue type/tên queue, rollback và giám sát.
7. Lựa chọn cách quản lý phù hợp cho lab, dịch vụ nhỏ, microservice nhiều đội và môi trường production chịu yêu cầu kiểm soát.

> **Giới hạn phạm vi:** Bài tập trung vào topology **AMQP 0-9-1**. Các API và thuộc tính tương ứng của Stream Protocol, AMQP 1.0, MQTT có khác biệt; không xem chúng như các phép khai báo hoàn toàn tương đương.

## 2. Thế nào là topology và vì sao phải quản lý?

Topology tối thiểu gồm:

- **Exchange:** nhận publish, chọn các đường đi; ví dụ `orders.events` (topic exchange).
- **Queue:** giữ và giao message; ví dụ `billing.order-created.q`.
- **Binding:** quy tắc nối exchange với queue bằng routing key; ví dụ `orders.created`.
- **Vhost:** không gian riêng của tên tài nguyên và quyền truy cập; ví dụ `/shop-prod`.

Các cơ chế liên quan mà hệ thống thường cũng phải quản lý:

- **Queue type:** classic hoặc quorum, xác định khi khai báo.
- **Độ bền và vòng đời:** durable, auto-delete, exclusive.
- **Queue arguments/policies:** TTL, max-length, dead-letter exchange, delivery limit phù hợp.
- **User, permissions, limits:** `configure`, `write`, `read`, giới hạn connection/channel.
- **Runtime configuration, TLS, secrets, cluster/backup:** thường thuộc trách nhiệm hạ tầng, không phải mỗi message publisher.

Ví dụ:

```mermaid
flowchart LR
    O["Order Service<br/>publisher"] -->|"exchange=orders.events<br/>routingKey=orders.created"| X["Topic exchange<br/>orders.events"]
    X -->|"binding orders.created"| B["Queue<br/>billing.order-created.q"]
    X -->|"binding orders.created"| A["Queue<br/>audit.order-created.q"]
    B --> BC["Billing consumer(s)"]
    A --> AC["Audit consumer(s)"]
    B -. "dead-letter khi lỗi" .-> DLX["Billing DLX"]
    DLX --> DLQ["billing.order-created.dlq"]
```

**Một event, nhiều subscriber:** Nếu Billing và Audit phải cùng nhận mọi sự kiện, mỗi nhóm cần **queue riêng** có binding phù hợp. Nếu hai replica Billing cùng xử lý công việc, chúng thường consume **cùng queue** như competing consumers.

**Đừng nhầm điều kiện publish và điều kiện xử lý thành công:** Exchange tồn tại không có nghĩa queue đã tồn tại; queue tồn tại không bảo đảm binding đúng; publish được broker confirm không đồng nghĩa consumer đã xử lý. Topology là tuyến vận chuyển, còn độ tin cậy cần thêm confirms, returns, acks, persistence và idempotency.

## 3. Hai chiến lược chính

### 3.1. Ứng dụng tự khai báo (application-declared)

Khi ứng dụng khởi động hoặc tạo AMQP connection, nó thực hiện các thao tác như:

```text
exchange.declare("orders.events", type=topic, durable=true)
queue.declare("billing.order-created.q", durable=true, exclusive=false)
queue.bind("billing.order-created.q", "orders.events", "orders.created")
basic.consume("billing.order-created.q")
```

Trong Java client, các lệnh này được gọi trực tiếp trên `Channel`. Trong Spring AMQP, các bean `Exchange`, `Queue`, `Binding` có thể được `RabbitAdmin` tự khai báo khi kết nối được mở.

**Ưu điểm:**

- Dễ chạy local/dev/test; clone ứng dụng và mở broker trống vẫn tạo được topology.
- Cấu hình và code của một dịch vụ ở gần nhau; thay đổi tính năng có thể đi cùng thay đổi binding/queue.
- Phù hợp các tài nguyên **tạm theo phiên** như anonymous/exclusive reply queue.
- Có thể khôi phục topology bị mất trong một số tình huống, nếu cơ chế recovery phù hợp và quyền cho phép.

**Nhược điểm/rủi ro:**

- Runtime service phải được cấp quyền `configure` và đôi khi quyền binding vượt nhu cầu xử lý thông điệp.
- Nhiều replica có thể cùng declare; nếu tham số không nhất quán, sẽ có lỗi lúc startup.
- Thay đổi chính sách queue bằng code có thể tạo hardcoded `x-arguments` khó điều chỉnh lúc vận hành.
- Nếu publisher tự khai báo cả queue của consumer, publisher bị phụ thuộc vào topology nội bộ của service khác.
- Khó kiểm soát **thứ tự triển khai** khi publisher chạy trước subscriber/binding.
- Nếu app tự “sửa” topology bất ngờ, sự khác biệt với tài liệu/IaC có thể bị che giấu.

### 3.2. Hạ tầng cấp phát trước (infrastructure-provisioned)

Pipeline nền tảng hoặc đội vận hành tạo exchange, queue, binding, vhost, policy và quyền trước khi triển khai ứng dụng. Công cụ có thể là:

- RabbitMQ **definitions import** (JSON definitions).
- RabbitMQ HTTP Management API hoặc `rabbitmqadmin`.
- `rabbitmqctl` cho các thao tác được hỗ trợ.
- Terraform/IaC, Kubernetes operator/CRD hoặc pipeline cấu hình có logic đối soát.

Khi chạy, ứng dụng chỉ **publish/consume** từ tài nguyên đã tồn tại, không tự tạo tài nguyên lâu dài.

**Ưu điểm:**

- Thay đổi được review, phân quyền, kiểm toán và triển khai theo thứ tự rõ ràng.
- Runtime publisher/consumer có thể dùng quyền tối thiểu, giảm blast radius.
- Dễ quản lý chung vhost, quotas, policies, queue type, DLQ và quy ước tên.
- Hạn chế drift giữa các instance khi cùng khởi động.
- Có thể kiểm tra topology trước khi mở lưu lượng sản xuất.

**Nhược điểm/chi phí:**

- Dịch vụ cần một bước provisioning; dễ lỗi khi pipeline hạ tầng chưa hoàn thành.
- Tăng số quy trình phối hợp giữa đội ứng dụng và đội nền tảng.
- Tài nguyên tạm/đặt tên ngẫu nhiên không phù hợp để ghi cứng trong definitions.
- Nếu không đối soát sau deploy, việc import thành công có thể không đủ để phát hiện tài nguyên cũ hoặc thay đổi ngoài luồng.

### 3.3. Bảng so sánh

| Tiêu chí | Ứng dụng khai báo | Hạ tầng cấp phát |
| --- | --- | --- |
| Nơi lưu ý định cấu hình | Code/config ứng dụng | IaC/definitions/config repository |
| Thời điểm tạo | Khởi động hoặc khi cần | Trước khi ứng dụng nhận traffic |
| Quyền runtime | Thường cần `configure`/binding | Có thể chỉ `write` publisher và `read` consumer |
| Phát triển local | Thuận tiện | Cần pipeline/bootstrap môi trường |
| Nhiều replica | Có thể cùng declare, phải đồng nhất | Cùng truy cập tài nguyên đã provision |
| Review/approval | Theo review code của service | Theo thay đổi topology tập trung |
| Queue/binding tạm | Rất phù hợp | Khó quản lý tên/vòng đời |
| Queue quan trọng chung nhiều đội | Cần governance chặt | Phù hợp khi topology ổn định và chịu kiểm soát |
| Recovery topology | Client/framework có thể redeclare | Pipeline/definitions/operator tái cấp phát |
| Nguy cơ nổi bật | Cạnh tranh declare, cấu hình xung đột, quyền rộng | Phụ thuộc thứ tự deploy, drift nếu thiếu reconciliation |

**Tóm lại:** Không phải “app-declared luôn sai” hay “IaC luôn đúng”. Hãy chọn **owner, nguồn sự thật, quyền thực thi và vòng đời** nhất quán cho từng nhóm tài nguyên.

## 4. Một topology, một owner và một nguồn sự thật

### 4.1. Ai quyết định, ai thực thi?

Cần tách hai vai trò:

- **Logical owner:** đội chịu trách nhiệm mục đích và cấu hình của tài nguyên.
- **Provisioner:** công cụ/đội thực hiện khai báo vật lý với broker.

Ví dụ:

| Tài nguyên/quyết định | Logical owner gợi ý | Provisioner phù hợp |
| --- | --- | --- |
| Sự kiện `orders.created` và schema | Order Service | Pipeline phát hành schema |
| Public exchange `orders.events` | Order domain + platform | IaC/platform |
| Queue `billing.order-created.q` | Billing Service | Billing deployment hoặc IaC |
| Binding `orders.events` → Billing queue | Billing Service, theo hợp đồng Order | Billing deployment hoặc IaC |
| Queue `audit.order-created.q` | Audit Service | Audit deployment hoặc IaC |
| Retry/DLQ của Billing | Billing Service phối hợp platform | Policy/IaC/Billing deployment |
| Vhost, user, TLS, quotas | Platform/security | Platform/IaC |
| Anonymous RPC reply queue | Requester instance | Ứng dụng tại runtime |

**“Platform provision” không có nghĩa platform trở thành owner xử lý backlog Billing.** Platform chịu trách nhiệm công cụ, bảo mật và khả năng vận hành; Billing vẫn phải xử lý lỗi nghiệp vụ/poison message và SLA của queue.

### 4.2. Tránh hai nguồn sự thật cùng sửa một tài nguyên

Ví dụ **không nên**:

- Terraform khai báo `billing.order-created.q` với `x-queue-type=quorum`.
- Spring `RabbitAdmin` cùng lúc khai báo lại queue đó thành classic hoặc truyền `x-arguments` khác.
- Một ứng dụng khác sửa TTL/DLX bằng code.

Kết quả có thể là **`PRECONDITION_FAILED`**, queue được tạo với thông số không mong muốn, hoặc thay đổi policy khó kiểm soát.

Có thể cho nhiều bên **lặp lại khai báo cùng tài nguyên với thuộc tính tương thích**, nhưng không nên lấy điều đó làm mô hình ownership chính trong production. Nguồn sự thật phải cho biết **ai có quyền thay đổi** và **thay đổi theo quy trình nào**.

### 4.3. Chọn theo vòng đời tài nguyên

Một chính sách thực tế:

1. **Shared/durable topology:** exchange sự kiện dùng chung, queue lâu dài, DLX, quorum queue, policy, vhost, permissions → ưu tiên provisioning có review và kiểm soát.
2. **Subscriber-specific topology:** queue/binding của một service → app-declared có thể hợp lý nếu service thật sự là owner và được cấp quyền phù hợp; với môi trường nghiêm ngặt, vẫn chuyển sang IaC.
3. **Session-scoped topology:** anonymous/exclusive/auto-delete reply queue → ứng dụng tạo tại runtime, tự dọn theo vòng đời connection.
4. **Default exchange `""`:** RabbitMQ cung cấp sẵn; không cần IaC hay ứng dụng khai báo.

## 5. Vì sao `declare` có thể gọi lặp lại nhưng không phải `ALTER`?

AMQP 0-9-1 cho phép khai báo một exchange/queue đã tồn tại. Khi các thuộc tính khai báo **tương thích**, lệnh có thể hoàn thành mà không tạo đối tượng thứ hai. Đây là cơ sở để ứng dụng khởi động lặp lại mà không tạo queue trùng.

Ví dụ:

```java
// Lần đầu: tạo queue.
// Lần sau với cùng thuộc tính: xác nhận queue đang tồn tại.
channel.queueDeclare(
    "billing.order-created.q",
    true,   // durable
    false,  // exclusive
    false,  // autoDelete
    null
);
```

Nếu queue thực tế được tạo với `durable=false`, còn code gọi `durable=true`, RabbitMQ không “nâng cấp” queue. Broker thường gửi **channel-level exception `PRECONDITION_FAILED (406)`** và đóng channel vi phạm.

```mermaid
flowchart TD
    A["Ứng dụng gọi queue.declare"] --> B{"Queue đã tồn tại?"}
    B -->|"Chưa"| C["Tạo queue theo thuộc tính yêu cầu"]
    B -->|"Rồi"| D{"Thuộc tính có tương thích?"}
    D -->|"Có"| E["Declare thành công<br/>không tạo queue mới"]
    D -->|"Không"| F["PRECONDITION_FAILED (406)<br/>channel bị đóng"]
```

Những thay đổi dễ gây xung đột:

- `durable`, `exclusive`, `autoDelete` khác với queue đã tồn tại.
- Queue type `classic`/`quorum` hoặc tham số queue không tương thích.
- Exchange type hoặc cờ `durable`/`autoDelete`/`internal` khác khai báo hiện hữu.
- Một số `x-arguments` cố định thay đổi, chẳng hạn kiểu queue hoặc thuộc tính không hỗ trợ cập nhật sau khai báo.

**Lưu ý:** RabbitMQ có khả năng cấu hình **relaxed equivalence** cho một số trường hợp (đặc biệt default queue type). Vì thế hãy ghi nhận **queue type thực tế** trên broker và phiên bản sử dụng; đừng dựa vào giả định rằng mọi môi trường kiểm tra giống nhau.

### 5.1. Thay đổi TTL, dead-letter, max-length bằng policy khi hỗ trợ

RabbitMQ khuyên dùng **policies** cho nhiều tùy chọn có thể đổi trong thời gian vận hành (TTL, DLX, max-length...), thay vì hardcode tất cả `x-arguments` vào client. Một số trường như `x-queue-type` là **bất biến ở thời điểm khai báo**, không thể sửa bằng policy.

Thứ tự ưu tiên liên quan:

- Client-provided `x-arguments` có thể **ưu tiên hơn user policy** cho cùng khóa.
- **Operator policy** đặt guardrail tài nguyên, có ưu tiên cao hơn; với giới hạn số, giá trị nhỏ hơn có thể có hiệu lực.
- Muốn platform có thể đổi TTL/DLX mà không redeploy code, tránh hardcode các khóa tương ứng trong service nếu policy là nguồn sự thật.

### 5.2. Lỗi declare là tín hiệu thiết kế, không nên che giấu

Nếu Spring `RabbitAdmin` gặp exception khi khai báo, ứng dụng có thể không khởi tạo listener thành công. Đặt `ignoreDeclarationExceptions=true` có thể khiến admin tiếp tục với những declaration khác, nhưng **không sửa tài nguyên không tương thích**. Chỉ dùng khi đã hiểu hậu quả; không xem là cách tắt lỗi cấu hình production.

## 6. Lựa chọn 1 — Java client tự khai báo topology

Kịch bản: một dịch vụ Billing nhỏ quản lý queue của mình và đã được cấp quyền `configure`, `write` trên queue để bind, `read` trên exchange nguồn để tạo binding, và các quyền runtime cần thiết.

Ví dụ Java 17 với RabbitMQ Java client (`com.rabbitmq:amqp-client`). Giả định RabbitMQ ở `localhost:5672`; trong lab có thể dùng `guest/guest` trên loopback nếu broker cho phép. Trong production sử dụng service accounts riêng và secret management.

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class BillingAppDeclaredTopology {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setUsername(
            System.getenv().getOrDefault("RABBITMQ_USER", "guest"));
        factory.setPassword(
            System.getenv().getOrDefault("RABBITMQ_PASSWORD", "guest"));

        try (Connection connection = factory.newConnection("billing-setup");
             Channel channel = connection.createChannel()) {

            // Dùng exchange đã thống nhất với publisher Order.
            // Trong môi trường app-owned có thể tự khai báo:
            channel.exchangeDeclare(
                "orders.events",
                BuiltinExchangeType.TOPIC,
                true   // durable
            );

            // Queue lâu dài của Billing.
            channel.queueDeclare(
                "billing.order-created.q",
                true,  // durable
                false, // non-exclusive
                false, // non-auto-delete
                null
            );

            // Binding do Billing sử dụng để nhận orders.created.
            channel.queueBind(
                "billing.order-created.q",
                "orders.events",
                "orders.created"
            );

            System.out.println("Topology declared");
        }
    }
}
```

**Giải thích:**

1. Broker tạo exchange/queue khi chưa tồn tại.
2. Nếu chúng đã tồn tại với thông số tương thích, declare có thể chạy lại.
3. `queueBind` thiết lập đường đi từ event `orders.created` tới queue Billing; nhiều lần bind với cùng tập thuộc tính không tạo vô hạn bản copy của cùng binding.
4. Việc queue durable **chưa đủ** để bảo đảm message sống sót: publisher cần persistent message và confirms, consumer cần ack/idempotency.
5. Kết thúc chương trình không xóa queue durable, non-exclusive, non-auto-delete.

**Rủi ro ownership của ví dụ:** Nếu `orders.events` là exchange do platform sở hữu, Billing **không nên** gọi `exchangeDeclare` với tài khoản runtime chỉ có quyền consume. Khi đó hạ tầng tạo exchange trước, Billing chỉ tạo queue/binding của mình (nếu mô hình quyền cho phép).

### 6.1. Tự khai báo lúc nào?

- Trong startup có bước chuẩn bị topology rõ ràng, trước khi bật listener/publish.
- Trong một provisioning component riêng chạy bằng account có `configure`, thay vì mọi replica mang quyền rộng.
- Với anonymous reply queue/temporary queue cần tạo động.
- Khi topology là của riêng service và không xung đột với source of truth khác.

**Không tạo/destroy queue cho mỗi message** trong đường nóng. Mở channel/declare liên tục làm tăng tải broker; việc lặp lại declare chỉ nên phục vụ khởi tạo và recovery đúng vòng đời.

## 7. Lựa chọn 2 — Hạ tầng import definitions trước khi chạy ứng dụng

RabbitMQ hỗ trợ **definitions JSON** để nhập các tài nguyên và cấu hình như vhost, exchange, queue, binding, policy, user/permissions tùy phạm vi file. Có thể lưu một definitions file đã review như một artifact triển khai.

Ví dụ JSON **rút gọn**, minh họa tài nguyên trong vhost `/shop-prod`:

```json
{
  "vhosts": [
    { "name": "/shop-prod" }
  ],
  "exchanges": [
    {
      "name": "orders.events",
      "vhost": "/shop-prod",
      "type": "topic",
      "durable": true,
      "auto_delete": false,
      "internal": false,
      "arguments": {}
    }
  ],
  "queues": [
    {
      "name": "billing.order-created.q",
      "vhost": "/shop-prod",
      "durable": true,
      "auto_delete": false,
      "arguments": {
        "x-queue-type": "quorum"
      }
    }
  ],
  "bindings": [
    {
      "source": "orders.events",
      "vhost": "/shop-prod",
      "destination": "billing.order-created.q",
      "destination_type": "queue",
      "routing_key": "orders.created",
      "arguments": {}
    }
  ]
}
```

**Lưu ý:**

- Đây là ví dụ **tài liệu** cho việc provision topology, không phải tệp bắt buộc của project. Không bổ sung password/secret vào Git chỉ vì definitions hỗ trợ user records.
- Chọn queue type `quorum` ở đây nhằm minh họa quyết định triển khai từ đầu. Production cần đánh giá số node/replica, quorum majority, dung lượng disk và vận hành cluster.
- Tùy RabbitMQ version, definitions export có thêm các trường. Cách ít lỗi nhất để tạo mẫu chuẩn của phiên bản đang dùng là **export từ broker kiểm thử**, sau đó review và tối giản theo tài liệu.
- Nếu vhost đã tồn tại và broker có DQT/policies khác, cần kiểm tra queue thực tế và tính tương thích với khai báo.

### 7.1. Import definitions

Trong môi trường vận hành được cấp quyền và đã đưa file vào đúng node/container:

```bash
# Import qua CLI RabbitMQ trên node; không yêu cầu Management plugin.
rabbitmqctl import_definitions /path/to/topology-definitions.json

# Hoặc qua rabbitmqadmin v2 nếu Management API được bật và có quyền.
rabbitmqadmin definitions import --file /path/to/topology-definitions.json
```

Các lựa chọn khác gồm Management HTTP API hoặc cơ chế import definitions khi node khởi động. Cần chọn cách phù hợp với môi trường triển khai và tính sẵn sàng của broker.

**Import definitions không đồng nghĩa “GitOps reconciliation đầy đủ”.** Không được giả định rằng xóa một queue khỏi file JSON sẽ tự động xóa queue đó khỏi broker. Muốn xóa tài nguyên phải có thao tác và quy trình thay đổi riêng, xem backlog và quyền sở hữu trước khi thực hiện. Công cụ IaC/controller có thể có cơ chế reconcile/delete riêng; hãy đọc ngữ nghĩa của công cụ thực tế.

### 7.2. Phân loại cấu hình nên đưa vào hạ tầng

| Nhóm | Ví dụ | Khuyến nghị |
| --- | --- | --- |
| Topology bền vững | Public exchange, quorum/classic queue, DLX, bindings | Lưu trong definitions/IaC, có review |
| Policies động | Message TTL, max-length, dead-letter route | Áp qua policy khi phù hợp; tránh x-arguments hardcode |
| Bảo mật | Vhost, service account, permissions, TLS | Platform/security quản lý, secrets ngoài repo |
| Guardrails | Connection/channel/user limits, resource alarms | Platform quản lý và đo tải |
| Topology tạm | Exclusive reply queue, anonymous queue | Ứng dụng tạo runtime; không ghi trong definitions |
| Data recovery | Message contents/backlog, DB idempotency state | Cần kế hoạch **dữ liệu** riêng; definitions chỉ là topology |

### 7.3. Trình tự triển khai

Một trình tự đáng tin cậy:

```mermaid
flowchart TD
    A["1. Tạo vhost + quyền, cấu hình broker"] --> B["2. Tạo exchange, queue, DLX"]
    B --> C["3. Tạo bindings/policies; kiểm tra routing"]
    C --> D["4. Bật consumer/listener"]
    D --> E["5. Bật publisher traffic"]
    E --> F["6. Theo dõi returns, confirms, Ready/Unacked, DLQ"]
```

**Vì sao không bật publisher ngay sau khi tạo exchange?** Exchange có thể nhận publish khi chưa có binding tới queue. Publisher confirm ACK không tự chứng minh message đã tới một queue; message có thể bị drop khi unroutable. Với luồng bắt buộc có đích, hãy kiểm tra binding trước khi mở traffic và theo dõi `mandatory=true`/returns.

Nếu thêm subscriber mới sau khi hệ thống đã chạy, queue mới **chỉ nhận những publish được route tới nó từ khi binding có hiệu lực**. Exchange không giữ toàn bộ lịch sử để tự backfill.

## 8. Spring AMQP: khai báo tự động và cách tránh xung đột với IaC

### 8.1. Chế độ app-declared với `RabbitAdmin`

Với `spring-boot-starter-amqp` và cơ chế `RabbitAdmin` tự động đang bật, các bean `Exchange`, `Queue`, `Binding` có thể được khai báo lên broker khi connection được mở.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("app-declares-topology")
public class BillingAppTopology {

    @Bean
    TopicExchange ordersEvents() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable("billing.order-created.q").build();
    }

    @Bean
    Binding billingBinding(Queue billingQueue,
                           TopicExchange ordersEvents) {
        return BindingBuilder.bind(billingQueue)
                .to(ordersEvents)
                .with("orders.created");
    }
}
```

Khi chạy với profile `app-declares-topology` và có `RabbitAdmin` phù hợp, Spring phát các lệnh khai báo. Cần tài khoản được cấp `configure` exchange/queue, `write` trên queue và `read` trên source exchange để bind theo yêu cầu RabbitMQ.

**Giới hạn:** Đừng mặc định mọi bean trong `ApplicationContext` đều luôn được khai báo bằng cùng admin trong mọi thiết lập. Có thể có nhiều connection factory/admin, conditional declarations, hoặc auto-declare bị tắt. Hãy kiểm tra cấu hình Spring phiên bản đang dùng.

### 8.2. Chế độ infra-declared: ứng dụng chỉ dùng queue có sẵn

Khi hạ tầng đã cấp phát đầy đủ, **không bật profile khai báo topology**. Runtime consumer chỉ cần biết tên queue:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    @RabbitListener(queues = "billing.order-created.q")
    public void onOrderCreated(String payload) {
        // Validate schema, đảm bảo idempotency, ghi database.
        // Chỉ return bình thường sau khi xử lý nghiệp vụ thành công.
        System.out.println("Billing received: " + payload);
    }
}
```

`@RabbitListener(queues = "...")` tham chiếu một queue **đã tồn tại**; khác với các dạng annotation như `queuesToDeclare` hoặc `bindings`, đoạn này **không yêu cầu tự tạo queue mới**.

Nếu hạ tầng chưa cấp phát queue, listener có thể gặp lỗi thiếu queue và retry khởi tạo theo cấu hình container. Không nên giải quyết bằng cách cấp quyền `configure=.*` cho mọi runtime app; tốt hơn là sửa thứ tự provisioning hoặc readiness gate.

### 8.3. Dùng runtime publisher không phụ thuộc queue của consumer

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate template;

    public OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void orderCreated(String eventJson) {
        template.convertAndSend(
                "orders.events",
                "orders.created",
                eventJson
        );
    }
}
```

Code publisher chỉ cần exchange và routing key đã công bố, không tạo `billing.order-created.q`. Nếu Audit muốn nhận cùng event, Audit/platform tạo queue và binding riêng mà không bắt Order thay code.

Để bảo đảm phát hiện lỗi, cấu hình publisher confirms/returns (`publisher-confirm-type=correlated`, `publisher-returns=true`, `template.mandatory=true` khi phù hợp) và xử lý callback kết quả. Message gửi qua exchange tồn tại vẫn có thể unroutable.

### 8.4. Cảnh báo `RabbitAdmin` âm thầm tái khai báo

Khi `RabbitAdmin` quản lý các bean declarables, nó có thể redeclare exchange/queue/binding sau khi kết nối được thiết lập lại. Đây là hành vi hữu ích với app-owned topology, nhưng dễ gây **drift và xung đột** nếu platform là owner.

Khi chọn infra-declared:

- Không đăng ký bean `Queue`/`Exchange`/`Binding` chỉ để đọc tên tài nguyên nếu không kiểm soát chuyện auto-declare.
- Không dùng `queuesToDeclare` và `@QueueBinding` trong listener ngoài chủ đích provisioning.
- Nếu vẫn cần bean declarable cho mục đích khác, dùng cơ chế `shouldDeclare=false` hoặc conditional `RabbitAdmin`/`explicitDeclarationsOnly` theo phiên bản phù hợp.
- Không dùng `ignoreDeclarationExceptions=true` như biện pháp che đi mismatch giữa IaC và app.

### 8.5. Mô hình kết hợp qua owner

Một cấu hình hybrid có thể là:

```text
Platform / IaC:
  vhost /shop-prod
  exchange orders.events (topic, durable)
  policy, DLX, security, limits

Billing owner / provisioning job:
  queue billing.order-created.q (durable, quorum)
  binding orders.events + orders.created → queue
  DLQ, alerting

Order runtime:
  publish only to orders.events

Billing runtime:
  consume only from billing.order-created.q
```

Điểm quan trọng không phải mỗi tài nguyên được khai báo bằng công cụ nào, mà là **chỉ một nơi chịu trách nhiệm tạo/sửa nó trong mỗi môi trường**. Nếu Billing muốn tự khai báo queue bằng code, hãy thực hiện trong bước provisioning có quyền, không phải ngầm sửa khi bất kỳ replica nào bắt đầu xử lý message.

## 9. Quyền RabbitMQ theo vai trò: runtime khác provisioner

RabbitMQ kiểm tra quyền **`configure`**, **`write`**, **`read`** trên tên tài nguyên trong từng **vhost**. Một deployment có thể dùng ba service accounts riêng:

| Vai trò | Configure | Write | Read |
| --- | --- | --- | --- |
| Platform provisioner | Exchange/queue/binding theo phạm vi | Quyền cần để bind và khai báo DLX | Quyền cần để bind exchange |
| Order publisher runtime | **Không cần** trên queue Billing | `orders.events` | Không cần trên queue Billing |
| Billing consumer runtime | **Không cần** cho queue đã provision | Không cần nếu chỉ consume | `billing.order-created.q` |

Một số thao tác cần quyền ngược với trực giác:

- `exchange.declare` → `configure` trên exchange.
- `queue.declare` → `configure` trên queue.
- `basic.publish` → `write` trên exchange.
- `basic.consume`/`basic.get` → `read` trên queue.
- `queue.bind` → `write` trên queue đích **và** `read` trên exchange nguồn.
- Khai báo queue có DLX có thêm kiểm tra `read` trên queue và `write` trên DLX tại thời điểm declare.

Quyền thực tế còn phụ thuộc các tài nguyên/kiểu thao tác khác; hãy kiểm tra RabbitMQ Access Control documentation theo phiên bản broker.

### Tách tài khoản giúp gì?

- Runtime bị lộ credential không thể tùy ý xóa hoặc khai báo lại topology của dịch vụ khác.
- Một service không thể can thiệp vào policy, queue type hoặc permissions của nhiều team.
- Sự cố `PRECONDITION_FAILED` từ declare sai sẽ không xuất hiện ở runtime **vì runtime không gọi declare**.
- Quản trị viên có thể review việc thay đổi topology và audit ai là người tạo/xóa.

**Không nên xem tiền tố tên queue là cơ chế bảo mật.** `billing.` giúp người đọc suy ra owner, nhưng chỉ vhost permissions và xác thực/TLS mới quyết định quyền broker.

## 10. Quản lý drift và kiểm tra topology đã triển khai

**Drift** là khi trạng thái broker thực tế khác với nguồn sự thật, ví dụ:

- IaC khai báo `orders.events` là `topic` nhưng ứng dụng khai báo `direct`.
- Queue được tạo thủ công là `classic` trong khi YAML/definitions muốn `quorum`.
- Binding `orders.created` bị xóa ngoài quy trình.
- Policy TTL/DLX bị thay đổi làm message hết hạn hoặc chuyển DLQ ngoài dự kiến.
- Cùng tên queue nhưng nằm ở **vhost khác**.
- Queue cũ đã không còn được ứng dụng dùng nhưng backlog vẫn nằm lại.

### 10.1. Kiểm tra trên broker

Tại node/container có quyền quản trị:

```bash
# Exchange và thuộc tính routing.
rabbitmqctl list_exchanges -p /shop-prod name type durable auto_delete internal

# Queue, loại queue, trạng thái backlog.
rabbitmqctl list_queues -p /shop-prod name type durable auto_delete \
  messages_ready messages_unacknowledged consumers

# Binding từ source exchange tới queue.
rabbitmqctl list_bindings -p /shop-prod \
  source_name destination_name destination_kind routing_key

# Quyền service account trong vhost.
rabbitmqctl list_permissions -p /shop-prod
```

Số cột/khả năng CLI có thể thay đổi theo phiên bản; nếu lệnh không hỗ trợ một trường, đọc `rabbitmqctl help` của môi trường tương ứng hoặc dùng Management API/UI. Không tự kết luận tài nguyên thiếu chỉ vì câu lệnh dùng một cột không có sẵn.

### 10.2. Export definitions và đối chiếu có kiểm soát

```bash
# Export definitions trên node; file có thể chứa dữ liệu nhạy cảm.
rabbitmqctl export_definitions /secure/path/current-definitions.json
```

**Cảnh báo:** Export definitions toàn cụm có thể gồm tài khoản, password hashes, permissions và thông tin hạ tầng. Giữ file trong kho bảo mật, không tự đẩy vào Git hoặc gửi log. RabbitMQ cũng hỗ trợ công cụ export có biến đổi để loại bỏ/che thông tin người dùng theo nhu cầu.

Quy trình đối chiếu:

1. Lấy **desired state** từ IaC/definitions đã review.
2. Lấy **actual state** từ API/CLI/Management UI.
3. So sánh theo **vhost + resource type + name**, rồi type, durable, auto-delete, internal, arguments, binding, policy.
4. Phân loại drift: an toàn có thể áp dụng bổ sung, thay đổi cần migration, hay tài nguyên cũ còn backlog.
5. Chỉ xóa/đổi sau khi owner xác nhận phạm vi ảnh hưởng và số message đang chờ.

**Không áp dụng “delete mọi resource không có trong Git” một cách mù quáng.** Queue bỏ lại có thể còn message cần xử lý; việc xóa queue sẽ mất dữ liệu chứa trong queue đó.

## 11. Thứ tự startup, sức khỏe dịch vụ và failover

### 11.1. Không để publisher chạy trước binding cần thiết

Có thể xảy ra:

```text
T0: Platform tạo exchange orders.events.
T1: Order Service bắt đầu publish.
T2: Billing mới tạo queue và binding.
```

Các message publish tại **T1** có thể không có tuyến tới Billing queue và bị drop/return tùy exchange, `mandatory` và alternate-exchange. Exchange không tự lưu lịch sử để phát lại sau T2.

Vì vậy:

- Provision exchange, queue, binding và policies **trước khi bật traffic**.
- Kiểm tra đường đi bằng một canary publish thích hợp hoặc passive/introspection checks được phép.
- Khi quan trọng, theo dõi `mandatory` returns và publisher confirms riêng.
- Tách **readiness của ứng dụng** khỏi “TCP connection mở được”: RabbitMQ có thể reachable nhưng topology cần thiết chưa sẵn sàng.

### 11.2. Consumer không nhận được message không luôn là lỗi topology

Ngay cả khi queue/binding đúng, message có thể ở các trạng thái khác:

- Đã được consumer khác trong cùng nhóm nhận và ack.
- Đang `messages_unacknowledged` vì consumer xử lý chậm.
- Đã hết TTL hoặc bị max-length policy loại bỏ/dead-letter.
- Đang retry/DLQ theo policy.
- Quorum queue chưa đủ điều kiện sẵn sàng, node failover, alarm tài nguyên hoặc quyền chặn.

Đừng tự động redeclare hay xóa queue để “sửa” sự cố. Trước tiên xem message Ready/Unacked, consumers, permissions, routing, resource alarms và broker logs.

### 11.3. Recovery sau broker restart

- **Durable exchange/queue/binding đủ điều kiện** có thể được RabbitMQ khôi phục từ metadata.
- **Transient/exclusive/auto-delete topology** có thể biến mất theo vòng đời; Java client/Spring có cơ chế recovery nếu được cấu hình.
- **Definitions/IaC** có thể cấp phát lại tài nguyên bị thiếu, nhưng không thay thế khôi phục dữ liệu message, quorum hoặc backup.
- Một publisher/consumer đã kết nối lại cần xác nhận topology đã sẵn sàng theo đúng nguồn sự thật trước khi chuyển traffic trở lại.

Nếu cả **Java client automatic recovery** và **Spring RabbitAdmin** cùng quản lý recovery, hiểu rõ trách nhiệm mỗi lớp để tránh hai tác nhân tạo/sửa một topology tạm theo cách xung đột.

## 12. Thay đổi topology, migration và rollback

Một lỗi phổ biến là đổi queue `billing.order-created.q` thành `billing.orders.v2.q` bằng cách sửa code rồi xóa queue cũ. Trong RabbitMQ không có phép **rename queue in-place** theo AMQP; tạo tên khác nghĩa là tạo **queue mới** với backlog mới.

### 12.1. Quy trình thay đổi được khuyến nghị

```mermaid
flowchart TD
    A["Review thiết kế<br/>owner, vhost, routing, queue type"] --> B["Provision tài nguyên mới"]
    B --> C["Kiểm tra permissions, bindings, confirms/returns"]
    C --> D["Chọn cutover + idempotency strategy"]
    D --> E["Chuyển traffic có kiểm soát"]
    E --> F["Đo Ready, Unacked, DLQ, lỗi"]
    F --> G{"Queue cũ hết backlog<br/>và không còn phụ thuộc?"}
    G -->|"Chưa"| F
    G -->|"Rồi"| H["Gỡ binding cũ; xóa tài nguyên cũ theo approval"]
```

Các điểm bắt buộc phải có trong kế hoạch:

1. **Xác định owner:** ai phê duyệt queue type, binding và thời điểm xóa.
2. **Thống kê trạng thái trước đổi:** queue Ready/Unacked, consumer count, DLQ, publisher confirm latency.
3. **Tạo topology mới song song** nếu cần, nhưng đánh giá kỹ khi cả hai queue cùng bind một routing key.
4. **Chọn cách chuyển dữ liệu:** drain cũ, tạm dừng producer hoặc thực hiện bridge consumer → publisher có confirm + ack.
5. **Chống trùng nghiệp vụ:** dual-binding có thể tạo hai bản message cho hai consumer; bridge crash sau publish trước ack có thể phát trùng.
6. **Có bước rollback:** có thể chuyển binding/consumer trở lại mà không xóa nguồn dữ liệu quan trọng.
7. **Chỉ dọn tài nguyên cũ khi đã chứng minh an toàn**, không dựa trên cảm giác “đã deploy v2 thành công”.

### 12.2. Ví dụ thay classic queue thành quorum queue

Queue type là một thuộc tính **không đổi trực tiếp bằng redeclare**. Nếu `billing.order-created.q` đã là classic, thay code thành:

```java
Map<String, Object> args = Map.of("x-queue-type", "quorum");
channel.queueDeclare(
    "billing.order-created.q", true, false, false, args);
```

không tự động biến queue cũ thành quorum. Tùy tương thích cấu hình, broker có thể trả `PRECONDITION_FAILED`.

Thay vào đó:

- Tạo queue mới, ví dụ `billing.orders.quorum.q` với `x-queue-type=quorum`.
- Tạo binding/routing đúng kế hoạch.
- Cutover consumer và xử lý backlog cũ có kiểm soát.
- Theo dõi tải/quorum members, disk, redeliveries và dead letters.
- Chỉ xóa classic queue cũ sau khi đã có bằng chứng đã xử lý hết dữ liệu cần giữ.

**Không dùng policy để biến trực tiếp classic thành quorum.** Queue type được chọn khi tạo queue, không phải policy động cho queue đã tồn tại.

### 12.3. Đổi ownership giữa hai đội

Giả sử Billing chia thành Invoice Service và Reconciliation Service:

- Nếu hai dịch vụ cần cùng nhận mọi event, tạo **hai queue** với hai binding, không chia chung một queue chỉ vì cùng nguồn event.
- Nếu các replica cùng thực hiện **một việc**, chúng consume cùng queue để chia tải.
- Ghi owner mới cho retry, DLQ, permissions, cảnh báo và runbook.
- Thực hiện cutover sao cho không xử lý trùng đơn hàng/hóa đơn.

**Hệ thống bất đồng bộ không có “exactly once” tự động chỉ từ topology.** Consumer cần idempotency theo business key/event ID.

## 13. Mô hình triển khai tham khảo theo quy mô

| Bối cảnh | Chiến lược hợp lý | Điều kiện bổ sung |
| --- | --- | --- |
| Tutorial/localhost | App-declared | Tài khoản lab, không làm lẫn dữ liệu production |
| Một service quản lý một queue riêng, ít ràng buộc | App-declared hoặc provisioning job của service | Có owner và thuộc tính khai báo nhất quán |
| Nhiều microservice chia sẻ public exchange | **Hybrid** hoặc IaC | Producer không khai báo queue consumer, owner rõ |
| Nhiều đội, yêu cầu kiểm toán/tuân thủ | Infrastructure-provisioned | RBAC, phê duyệt, drift detection, migration |
| Queue quorum và DLX quan trọng | IaC/provisioning có kiểm soát | Quorum size, backlog, capacity, disaster recovery |
| Anonymous/exclusive reply queue | App-declared runtime | Chấp nhận mất reply khi client disconnect; timeout |
| Thiết lập cluster/vhost/user/TLS/limits | Platform/IaC | Secrets management, policy, giám sát |

### Một quy ước vận hành gợi ý

```text
Publisher team:
  - Sở hữu schema và hợp đồng exchange + routing key.
  - Không khai báo queue private của subscriber.
  - Bật confirms/returns và theo dõi unroutable.

Subscriber team:
  - Sở hữu tên queue, queue type, binding, backlog, retry/DLQ.
  - Có consumer idempotent và kế hoạch migration.
  - Đề xuất topology qua pipeline hoặc provisioning job.

Platform/security:
  - Sở hữu vhost, ACL, secrets, TLS, resource quotas.
  - Chạy pipeline definitions/IaC, đối soát drift và quản lý cluster.
  - Bảo vệ deletion khi queue còn backlog.
```

Nguồn sự thật có thể là một repository IaC chung, một thư mục cấu hình của mỗi service được pipeline gom lại, hoặc service catalog có deployment workflow. Quan trọng nhất là **quy trình quyết định trách nhiệm**, không phải tên công cụ.

## 14. Bài tập tình huống

**Câu 1.** Order Service đang publish thành công vào `orders.events`. Billing mới deploy và tạo queue/binding 10 phút sau. Những event trong 10 phút đầu có tự xuất hiện trong Billing queue không?

**Đáp án:** Không. Exchange không lưu lịch sử; các publish không có binding phù hợp có thể không route đến Billing. Cần provisioning trước traffic hoặc cơ chế event replay/backfill riêng.

**Câu 2.** Terraform tạo `billing.order-created.q` là quorum. Một Spring Boot app có bean `new Queue("billing.order-created.q", true)` và `RabbitAdmin` tự khai báo. Có thể xảy ra vấn đề gì?

**Đáp án:** Hai nguồn cấu hình có thể tạo queue type/arguments không nhất quán. Tùy default queue type và quy tắc tương thích của broker, có thể có `PRECONDITION_FAILED` hoặc hành vi phụ thuộc môi trường. Nên chọn một source of truth, hoặc dùng listener chỉ tham chiếu queue đã có.

**Câu 3.** App có quyền `read` trên Billing queue nhưng không có `configure`. Nếu hạ tầng đã tạo queue và binding, app có cần quyền `configure` để consume không?

**Đáp án:** Không. `basic.consume` cần `read` trên queue; quyền configure phục vụ declare/delete hay các thao tác cấu hình khác. App vẫn cần quyền tương ứng với mọi thao tác bổ sung mà nó thực sự gọi.

**Câu 4.** Tại sao `ignoreDeclarationExceptions=true` không phải giải pháp tốt khi exchange được khai báo `topic` bởi IaC nhưng `direct` bởi code?

**Đáp án:** Vì nó chỉ cho phép admin bỏ qua lỗi/tiếp tục khai báo đối tượng khác, không sửa mismatch. Ứng dụng có thể chạy với topology sai và message không route như mong muốn.

**Câu 5.** Một script import definitions thành công. Có thể khẳng định tất cả queue cũ không còn được định nghĩa trong Git đã bị xóa không?

**Đáp án:** Không. Import definitions không phải bộ đối soát xóa tài nguyên đầy đủ. Phải kiểm tra actual state và thực hiện deletion riêng sau khi owner xác nhận backlog/ảnh hưởng.

**Câu 6.** Billing cần đổi TTL của một số queue. Nên hardcode `x-message-ttl` mới trong mọi app hay dùng policy?

**Đáp án:** Với thuộc tính hỗ trợ cập nhật động, RabbitMQ khuyên dùng policy để vận hành dễ hơn. Nếu client đã hardcode cùng khóa, cần hiểu precedence trước khi áp policy.

**Câu 7.** Hai Billing replica cùng startup và cùng declare queue với thông số giống nhau. Có luôn tạo hai queue không?

**Đáp án:** Không. Cùng vhost và tên queue, declare tương thích là idempotent. Tuy nhiên nếu version của hai replica dùng thuộc tính khác nhau, có thể gây lỗi 406. Nên bảo đảm thứ tự rollout và contract thống nhất.

**Câu 8.** Một tác vụ migration bind đồng thời queue classic cũ và quorum mới vào routing key `orders.created`, và cả hai consumer đều ghi hóa đơn. Có nguy cơ gì?

**Đáp án:** Cùng event có thể tới cả hai queue, cả hai consumer thực hiện cùng nghiệp vụ → xử lý trùng. Cần idempotency, cutover strategy và theo dõi backlog.

**Câu 9.** RabbitMQ broker restart; Spring `RabbitAdmin` redeclare một anonymous queue thành công. Có phải dữ liệu chưa ack trong queue cũ cũng được khôi phục?

**Đáp án:** Không. Queue tạm cũ có thể đã bị xóa khi mất connection; redeclare tạo tài nguyên mới, không phục hồi message đã mất.

**Câu 10.** Platform đã tạo exchange, nhưng publisher vẫn nhận confirm ACK mà Audit không có message. Điều gì cần kiểm tra trước?

**Đáp án:** Exchange/routing key/binding tới Audit queue, vhost, return/mandatory, queue Ready/Unacked, consumer ACK và logs. Confirm ACK không tự chứng minh message đã đến queue Audit hoặc được consumer xử lý.

## 15. Checklist trước khi quyết định mô hình quản lý topology

- **Đã có logical owner** cho từng exchange, queue, binding, policy và DLQ?
- **Đã chỉ định nguồn sự thật**: code runtime, provisioning job hay IaC? Có hai bên cùng sửa một tài nguyên không?
- **Publisher có tách khỏi queue private của consumer** bằng named exchange/routing key chưa?
- **Queue type và cờ khai báo** (durable/exclusive/auto-delete, quorum/classic) được chuẩn hóa và bất biến khi đã tạo chưa?
- **Policies** có được ưu tiên cho TTL/DLX/max-length khi phù hợp, tránh x-arguments hardcode không?
- **Quyền runtime tối thiểu**: publisher write exchange; consumer read queue; provisioning có configure/binding permissions?
- **Thứ tự startup** bảo đảm queue/binding trước traffic và có kiểm tra readiness chưa?
- **Có strategy recovery** cho durable topology và queue tạm, tránh automatic recovery xung đột?
- **Có quan sát thực tế**: exchanges/queues/bindings, Ready/Unacked, returns/confirms, DLQ, alarm và channel exceptions?
- **Có drift detection/approval** trước khi thay đổi hoặc xóa topology không?
- **Có kế hoạch migration/rollback** khi đổi queue name/type, không bỏ backlog, không tạo xử lý trùng?
- **Có xác nhận dữ liệu**: persistent messages, publisher confirms, consumer acks, idempotency và backup/cluster phù hợp?

## 16. Ghi nhớ

**Ứng dụng khai báo topology** thuận tiện cho lab, tài nguyên riêng và queue tạm. **Hạ tầng cấp phát topology** phù hợp tài nguyên lâu dài, quan trọng, dùng chung nhiều đội hoặc yêu cầu review, phân quyền và kiểm toán. **Mô hình kết hợp** thường tốt khi platform quản lý public exchanges/vhosts/policies, còn mỗi subscriber sở hữu queue và binding của mình qua một provisioning workflow rõ ràng.

Ba nguyên tắc cần giữ:

1. **Một owner và một nguồn sự thật cho mỗi tài nguyên trong mỗi môi trường.**
2. **Tạo và kiểm chứng đường định tuyến trước khi phát traffic quan trọng; đừng chỉ dựa vào publisher confirm.**
3. **Declare không phải ALTER/rename.** Khi thuộc tính không tương thích hoặc cần đổi queue type/tên queue, thiết kế migration, idempotency, giám sát và cleanup có kiểm soát.

Các quyết định về topology chỉ là lớp đầu tiên của độ tin cậy RabbitMQ; cần phối hợp với publisher confirms, consumer acknowledgements, retry/dead-letter, quorum queue, giới hạn tải, bảo mật và quản trị cụm.

### Tài liệu tham khảo

- [RabbitMQ — Queues: Declaration, Property Equivalence, Optional Arguments](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions)
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Configuring the Broker (RabbitAdmin)](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Listener Container and Missing Queues](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
