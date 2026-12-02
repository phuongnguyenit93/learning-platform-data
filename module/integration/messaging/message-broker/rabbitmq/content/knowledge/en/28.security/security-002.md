# Tạo tài khoản theo ứng dụng và nguyên tắc cấp quyền tối thiểu

## Mục tiêu bài học

Sau bài này, bạn có thể:

1. Phân biệt **authentication** (xác định danh tính) và **authorization** (cấp quyền) của RabbitMQ.
2. Thiết kế **service account riêng theo ứng dụng và môi trường** với virtual host và nguyên tắc *least privilege*.
3. Sử dụng `rabbitmqctl add_user`, `set_permissions`, `list_user_permissions`, `clear_permissions` và `delete_user` để quản lý tài khoản.
4. Hiểu chính xác ba quyền `configure`, `write`, `read` và ánh xạ chúng với `exchange.declare`, `queue.declare`, `queue.bind`, `basic.publish`, `basic.consume`.
5. Tách **tài khoản provision topology** khỏi tài khoản publisher/consumer khi ứng dụng không cần tự tạo exchange, queue hoặc binding.
6. Kiểm thử cả các thao tác **được phép** và **bị từ chối**, bảo vệ secret/TLS, xoay vòng mật khẩu và thu hồi quyền.

Đây là bài thuộc chương **Bảo mật** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module tập trung xây dựng hệ thống nhắn tin bất đồng bộ bằng RabbitMQ: exchange, queue, binding, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgement, retry, dead-letter, quorum queue và vận hành cụm. Những cơ chế đó chỉ an toàn khi mỗi thành phần **chỉ có các quyền RabbitMQ cần để thực hiện nhiệm vụ của mình**.

**Tình huống:** Orders phát sự kiện `order.created` vào một exchange; Inventory đọc các sự kiện ấy từ queue. Một pipeline triển khai riêng tạo exchange, queue và binding. Nếu cả ba cùng dùng tài khoản administrator, lỗi trong Inventory có thể xóa exchange của Orders hoặc đọc queue thuộc dịch vụ khác. Chúng ta sẽ tách quyền theo từng vai trò.

> **Phạm vi:** Bài dùng RabbitMQ **AMQP 0-9-1** với internal user database và công cụ `rabbitmqctl` để minh họa. RabbitMQ còn có LDAP, OAuth 2, TLS client certificates và các backend khác; nguyên tắc least privilege giữ nguyên, nhưng cách cấp danh tính/permission có thể thay đổi theo backend.

## 1. Hai lớp kiểm soát: xác thực kết nối và quyền trên tài nguyên

Khi client Java hoặc Spring AMQP kết nối RabbitMQ:

1. Ứng dụng đưa thông tin chứng thực (ví dụ username/password; cũng có thể là token hoặc chứng chỉ tùy backend).
2. RabbitMQ xác minh **đây là ai**.
3. Client mở connection đến một **virtual host** (`vhost`). Broker kiểm tra danh tính có quyền truy cập vhost này.
4. Khi client publish, consume, declare hoặc bind, broker kiểm tra quyền tương ứng trên **tên exchange/queue**.

~~~mermaid
flowchart TD
    A["Orders / Inventory service"] --> B["TLS + credentials"]
    B --> C{"Authentication thành công?"}
    C -->|Không| X["Từ chối connection"]
    C -->|Có| D{"Có quyền vào vhost?"}
    D -->|Không| X
    D -->|Có| E["AMQP operation: publish, consume, declare, bind"]
    E --> F{"Resource permission cho operation?"}
    F -->|Không| G["ACCESS_REFUSED; thường đóng channel"]
    F -->|Có| H["Operation được thực hiện"]
~~~

**Tạo user không tự cấp permission.** Một tài khoản có mật khẩu chính xác vẫn có thể bị broker từ chối ở bước `connection.open` nếu chưa được cấp quyền trong vhost yêu cầu.

### Virtual host là lớp phân tách đầu tiên

Các exchange, queue, bindings và resource permissions nằm trong phạm vi vhost. Hai queue trùng tên trong hai vhost vẫn là hai tài nguyên khác nhau:

~~~text
RabbitMQ cluster
├── vhost: shop-dev
│   ├── svc_orders_pub_dev
│   └── svc_inventory_cons_dev
├── vhost: shop-staging
│   ├── svc_orders_pub_staging
│   └── svc_inventory_cons_staging
└── vhost: shop-prod
    ├── svc_orders_pub_prod
    └── svc_inventory_cons_prod
~~~

Không tái sử dụng user và password của development cho production. Vhost là **soft isolation**: tất cả vhost trong cùng cluster vẫn chia sẻ RAM, CPU, disk, metadata store và một số giới hạn tài nguyên. Khi tenant có mức độ tin cậy khác nhau hoặc cần hard isolation, cân nhắc các cluster riêng thay vì chỉ tạo vhost riêng.

## 2. Ba quyền: configure, write, read

RabbitMQ biểu diễn quyền tài nguyên dưới dạng **ba regular expressions trên từng vhost**:

~~~text
rabbitmqctl set_permissions -p VHOST USER CONFIGURE_REGEX WRITE_REGEX READ_REGEX
~~~

| AMQP 0-9-1 operation | Quyền bắt buộc | Resource cần match |
| --- | --- | --- |
| `exchange.declare`, `exchange.delete` | `configure` | Tên **exchange** |
| `queue.declare`, `queue.delete` | `configure` | Tên **queue** |
| `basic.publish` | `write` | Tên **exchange** đích |
| `basic.consume`, `basic.get` | `read` | Tên **queue** |
| `queue.purge` | `read` | Tên **queue** |
| `queue.bind` hoặc `queue.unbind` | `write` trên queue đích, `read` trên exchange nguồn | **Cả hai tài nguyên** |
| `exchange.bind` hoặc `exchange.unbind` | `write` trên exchange đích, `read` trên exchange nguồn | **Cả hai exchanges** |

**Điểm dễ nhầm:** một consumer đọc `shop.inventory.orders.q` chỉ cần `read` trên **queue** để `basic.consume`; không cần `read` trên exchange nguồn chỉ vì message đi qua exchange. Nhưng nếu ứng dụng tự gọi `queue.bind` thì cần `write` trên **queue** và `read` trên **exchange**.

Khi khai báo queue có `x-dead-letter-exchange`, RabbitMQ còn kiểm tra `configure` và `read` trên queue, cùng `write` trên DLX. Tương tự, exchange có alternate exchange có các kiểm tra bổ sung. Vì thế tài khoản **khai báo topology** thường cần quyền rộng hơn tài khoản dùng topology lúc runtime.

### Những regular expression thường dùng

| Regex | Ý nghĩa | Khi nào sử dụng |
| --- | --- | --- |
| `.*` | Match mọi tên resource | Hầu như không dùng cho tài khoản ứng dụng |
| `^$` | Không match tên resource thông thường | Dùng khi không cần loại quyền tương ứng |
| `^shop\.orders\.events\.x$` | Chỉ đúng tên exchange này | Publisher chỉ được publish vào một exchange |
| `^shop\.inventory\.orders\.q$` | Chỉ đúng tên queue này | Consumer chỉ được đọc một queue |
| `^shop\.inventory\..*` | Mọi tên có tiền tố `shop.inventory.` | Chỉ dùng nếu dịch vụ thật sự sở hữu cả namespace |
| `^(shop\.orders\.events\.x|shop\.inventory\.orders\.q)$` | Một trong hai tên | Tài khoản triển khai topology |

**Luôn escape dấu chấm**: trong regex, `.` có nghĩa ký tự bất kỳ, còn `\.` mới là dấu chấm thực. Anchors `^` và `$` tránh trường hợp quyền bị match trên tiền tố/hậu tố bất ngờ.

### Default exchange và queue do broker sinh tên

Khi ứng dụng publish vào AMQP default exchange `""`, RabbitMQ ánh xạ tên này thành **`amq.default`** trong bước kiểm tra permission. Vì vậy regex `^shop\.orders\.events\.x$` **không** cho phép gửi qua default exchange. Nếu cần default exchange, chỉ bổ sung `amq.default` sau khi phân tích những queue có thể bị định tuyến tới.

Các queue được broker sinh tên có tiền tố `amq.gen`. Khi một ứng dụng thật sự sử dụng exclusive temporary queues, cần cân nhắc regex đủ cho tên này, nhưng không mở quyền `amq.gen.*` bừa bãi cho những service không cần.

## 3. Chia danh tính theo trách nhiệm

Ví dụ trong **vhost `shop-security-lab`**:

- Exchange `shop.orders.events.x` loại **direct**, routing key `order.created`.
- Queue `shop.inventory.orders.q` nhận sự kiện qua một binding.
- Pipeline deploy tạo topology; Orders runtime chỉ publish; Inventory runtime chỉ consume.

| Danh tính | Vai trò | Configure | Write | Read |
| --- | --- | --- | --- | --- |
| `svc_orders_pub` | Orders chỉ publish | `^$` | `^shop\.orders\.events\.x$` | `^$` |
| `svc_inventory_cons` | Inventory chỉ consume | `^$` | `^$` | `^shop\.inventory\.orders\.q$` |
| `svc_shop_topology` | Khai báo exchange, queue và binding | `^(shop\.orders\.events\.x\|shop\.inventory\.orders\.q)$` | `^shop\.inventory\.orders\.q$` | `^shop\.orders\.events\.x$` |

Ký hiệu `\|` trong bảng là phép **hoặc** của regex, biểu diễn bằng ký tự `|` trong lệnh CLI ở phần sau. Ba user được cấp quyền **chỉ trong vhost test này**, không phải toàn cluster.

~~~mermaid
flowchart LR
    T["svc_shop_topology<br/>configure + bind"] -->|provision| X{"shop.orders.events.x"}
    T -->|provision| Q[("shop.inventory.orders.q")]
    P["svc_orders_pub<br/>write exchange"] -->|basic.publish| X
    X -->|"order.created"| Q
    Q -->|basic.consume| C["svc_inventory_cons<br/>read queue"]
    P -. "KHÔNG read / configure" .-> DENY["ACCESS_REFUSED"]
    C -. "KHÔNG write / configure" .-> DENY
~~~

### Vì sao tách provisioner?

Khi Spring Boot dùng `Declarables`/`RabbitAdmin` để khai báo exchange, queue và binding lúc startup, ứng dụng có thể đòi quyền `configure`. Với topology đã được provision trước bởi CI/CD hoặc một công cụ vận hành, runtime publisher/consumer **không cần quyền đó**.

Tách provisioner cho phép:

- Một pipeline chịu trách nhiệm tên/loại/durability/arguments của tài nguyên.
- Runtime account hạn chế quyền và giảm tác động khi lỗi hoặc lộ credential.
- Tránh nhiều service cùng redeclare queue shared với thuộc tính khác nhau gây `PRECONDITION_FAILED`.
- Rotation và thu hồi độc lập cho từng service.

Không có một chính sách bắt buộc mọi hệ thống phải tách provisioner: nếu mỗi microservice tự quản queue/exchange của riêng mình, có thể cấp quyền configure **đúng tên resource** cần thiết. Điều quan trọng là *giải thích được vì sao mỗi permission được cấp*.

## 4. Tạo user và cấp quyền bằng rabbitmqctl

> **Chỉ thực hiện trên broker/vhost thử nghiệm.** Lệnh `rabbitmqctl` cần quyền quản trị node; không chạy xóa user/vhost production để học. Không đưa password thật vào bài học, shell history hoặc log CI.

### 4.1. Tạo vhost test

~~~bash
rabbitmqctl add_vhost shop-security-lab
rabbitmqctl list_vhosts
~~~

Tạo vhost không đồng nghĩa cấp permission cho user đã tồn tại. Một số triển khai có cấu hình **default user permissions** khi tạo vhost; nếu dùng, phải rà soát để không vô tình cấp quyền ngoài dự kiến.

### 4.2. Tạo ba service accounts

~~~bash
# rabbitmqctl hỏi nhập password khi chạy tương tác.
rabbitmqctl add_user svc_orders_pub
rabbitmqctl add_user svc_inventory_cons
rabbitmqctl add_user svc_shop_topology

# User mới mặc định không có tags.
# Lệnh này xóa mọi tag đang có, nếu muốn bảo đảm service không có UI tags.
rabbitmqctl set_user_tags svc_orders_pub
rabbitmqctl set_user_tags svc_inventory_cons
rabbitmqctl set_user_tags svc_shop_topology
~~~

**Bảo vệ mật khẩu:** các lệnh truyền password dưới dạng command-line arguments có thể bị lộ qua shell history hoặc process listings. RabbitMQ hỗ trợ password qua interactive prompt/standard input hoặc salted password hash. Trong production, dùng secret manager và automation tránh ghi secret vào logs; không commit password literal hoặc connection URI chứa userinfo.

### 4.3. Cấp quyền cho Orders publisher

~~~bash
rabbitmqctl set_permissions -p shop-security-lab \
  svc_orders_pub \
  '^$' \
  '^shop\.orders\.events\.x$' \
  '^$'
~~~

Thứ tự **configure → write → read**. User này được `basic.publish` lên `shop.orders.events.x`, nhưng không thể declare exchange/queue hoặc consume `shop.inventory.orders.q`. Nó cũng không được publish lên `shop.payments.events.x`.

### 4.4. Cấp quyền cho Inventory consumer

~~~bash
rabbitmqctl set_permissions -p shop-security-lab \
  svc_inventory_cons \
  '^$' \
  '^$' \
  '^shop\.inventory\.orders\.q$'
~~~

User này đọc từ queue Inventory, không có quyền publish hay declare resource. **Giới hạn của mô hình ba quyền:** `queue.purge` cũng được RabbitMQ kiểm tra bằng `read` trên queue. Do vậy tài khoản được consume từ một queue cũng có thể có khả năng purge **chính queue đó**, nếu gọi API tương ứng. Bộ ba `configure/write/read` không cung cấp quyền “consume nhưng cấm purge” riêng biệt cho cùng queue; cần thêm kiểm soát ở code, API, audit và ranh giới tổ chức nếu rủi ro này quan trọng.

### 4.5. Cấp quyền cho pipeline khai báo topology

~~~bash
rabbitmqctl set_permissions -p shop-security-lab \
  svc_shop_topology \
  '^(shop\.orders\.events\.x|shop\.inventory\.orders\.q)$' \
  '^shop\.inventory\.orders\.q$' \
  '^shop\.orders\.events\.x$'
~~~

Provisioner có `configure` trên đúng hai tài nguyên; `write` trên queue đích và `read` trên exchange nguồn để `queue.bind`. Nó không có quyền declare các queue khác như `shop.payments.secret.q`, cũng không phải một tài khoản `administrator` toàn cluster.

Khi mở rộng topology có DLX, alternate exchange, exchange-to-exchange binding hoặc server-named queue, ma trận quyền phải được cập nhật tương ứng. **Đừng sửa permission thành `.* .* .*` chỉ để hết lỗi startup** mà chưa xác định AMQP operation đang bị từ chối.

### 4.6. Xác minh kết quả

~~~bash
rabbitmqctl list_users
rabbitmqctl list_permissions -p shop-security-lab
rabbitmqctl list_user_permissions svc_orders_pub
rabbitmqctl list_user_permissions svc_inventory_cons
rabbitmqctl list_user_permissions svc_shop_topology
~~~

`list_users` hiển thị user và tags, **không** chứng minh được user có quyền truy cập vhost. `list_user_permissions` cho biết từng vhost user được cấp; mỗi service account của bài lab chỉ nên có một entry `shop-security-lab`.

## 5. Provision topology với Java Client

Chạy lớp `ProvisionShopTopology.java` dưới đây bằng `svc_shop_topology` trong một **deployment job có kiểm soát**. Cần RabbitMQ Java Client `com.rabbitmq:amqp-client`; ví dụ sử dụng AMQP 0-9-1.

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class ProvisionShopTopology {
    static final String EXCHANGE = "shop.orders.events.x";
    static final String QUEUE = "shop.inventory.orders.q";

    static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing secret: " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(
            System.getenv().getOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setVirtualHost("shop-security-lab");
        factory.setUsername("svc_shop_topology");
        factory.setPassword(required("RMQ_TOPOLOGY_PASSWORD"));

        try (Connection connection =
                 factory.newConnection("shop-topology-provision");
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "order.created");
            System.out.println("Topology declared");
        }
    }
}
~~~

**Bảng kiểm tra quyền của lớp trên:**

| Operation | Resource | Permission |
| --- | --- | --- |
| `exchangeDeclare` | `shop.orders.events.x` | Configure exchange |
| `queueDeclare` | `shop.inventory.orders.q` | Configure queue |
| `queueBind` | Exchange nguồn và queue đích | Read exchange + write queue |

Lớp không tự quản trị user; thao tác tạo user/vhost/ACL trước đó vẫn do người có quyền quản trị RabbitMQ thực hiện.

Nếu queue đã tồn tại với durability, queue type hoặc arguments khác, `queueDeclare` có thể thất bại bằng `PRECONDITION_FAILED`. Không giải quyết bằng cách xóa queue production đang chứa message; phải có kế hoạch migration topology phù hợp.

## 6. Publisher Java chỉ có quyền write

Tạo `OrdersPublisher.java`:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class OrdersPublisher {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RMQ_ORDERS_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing publisher secret");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(
            System.getenv().getOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setVirtualHost("shop-security-lab");
        factory.setUsername("svc_orders_pub");
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("orders-publisher");
             Channel channel = connection.createChannel()) {
            channel.confirmSelect();
            channel.basicPublish(
                "shop.orders.events.x", "order.created",
                MessageProperties.PERSISTENT_TEXT_PLAIN,
                "ORD-1001".getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker confirmed publish");
        }
    }
}
~~~

Code trên **không gọi `exchangeDeclare` hoặc `queueDeclare`** vì publisher runtime không có `configure`. Nó chỉ publish vào exchange đã provision và nhận confirm. Ví dụ chưa bật mandatory returns: publisher confirm ACK **không** chứng minh message đã route tới queue; với ứng dụng cần độ tin cậy cao, bật mandatory và xử lý return callback bên cạnh confirms.

### Lưu ý passive declaration

Từ RabbitMQ **4.3.1**, `exchange.declare` và `queue.declare` khi **passive=true** chỉ đòi user có ít nhất một trong `configure`, `write`, `read` trên resource, trong khi khai báo thông thường vẫn cần `configure`. Vì vậy **không dùng passive declare làm bằng chứng user có configure**; hãy test operation yêu cầu configure trên môi trường lab nếu cần xác nhận ACL.

## 7. Consumer Java chỉ có quyền read

Tạo `InventoryConsumer.java`:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;

public class InventoryConsumer {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RMQ_INVENTORY_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing consumer secret");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(
            System.getenv().getOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setVirtualHost("shop-security-lab");
        factory.setUsername("svc_inventory_cons");
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("inventory-consumer");
             Channel channel = connection.createChannel()) {
            channel.basicQos(10);
            DeliverCallback callback = (tag, delivery) -> {
                String orderId = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
                try {
                    // Trong sản xuất: validate và commit idempotent tại đây.
                    System.out.println("Update inventory for " + orderId);
                } catch (RuntimeException ex) {
                    // Chỉ minh họa; không requeue vô hạn poison message.
                    channel.basicNack(
                        delivery.getEnvelope().getDeliveryTag(),
                        false, true);
                    return;
                }
                // ACK nằm ngoài catch: nếu chính basicAck lỗi do mất
                // kết nối, KHÔNG gửi NACK lần hai trên delivery tag cũ.
                channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
            };
            channel.basicConsume(
                "shop.inventory.orders.q", false, callback,
                tag -> System.err.println("Consumer cancelled: " + tag));
            System.out.println("Listening; ENTER to stop");
            System.in.read();
        }
    }
}
~~~

Consumer cần read trên queue để `basicConsume`, nhưng không cần `configure` trên queue hoặc `read` trên exchange nguồn. Nó dùng manual ACK sau khi xử lý thành công; ACK không tự bảo đảm exactly-once, bởi khi DB commit thành công nhưng ACK mất, RabbitMQ có thể giao lại. Với lỗi thực tế, cần retry có giới hạn, backoff, DLX/DLQ và idempotency thay vì `requeue=true` vô hạn.

## 8. Spring Boot: runtime account không nên tự provision

Với RabbitMQ AMQP 0-9-1, Spring Boot 3.x/4.0–4.1 thường dùng `spring-boot-starter-amqp`; Boot 4.2+ dùng `spring-boot-starter-rabbitmq`. `RabbitTemplate` và `@RabbitListener` vẫn cần đúng vhost và credential của service.

~~~yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:shop-security-lab}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    dynamic: false
~~~

Trong deployment Orders, secrets cung cấp `RABBITMQ_USERNAME=svc_orders_pub` và password tương ứng. Trong deployment Inventory, dùng `svc_inventory_cons`, không tái sử dụng credential.

**`spring.rabbitmq.dynamic=false`** tắt cơ chế tạo `AmqpAdmin` qua auto-configuration mặc định của Boot. Nếu code tự tạo `RabbitAdmin` hoặc chủ động gọi `queueDeclare`, nó vẫn có thể yêu cầu configure và gây `ACCESS_REFUSED`. Chỉ tạo topology bằng workflow được cấp quyền riêng, rồi mới chạy runtime app:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class OrderEventPublisher {
    private final RabbitTemplate template;

    OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void publish(String orderId) {
        template.convertAndSend(
            "shop.orders.events.x", "order.created", orderId);
    }
}
~~~

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class InventoryListener {
    @RabbitListener(queues = "shop.inventory.orders.q")
    void onOrder(String orderId) {
        // Thực thi đồng bộ/commit trước khi return để Spring AUTO ACK.
        System.out.println("Received: " + orderId);
    }
}
~~~

Nếu listener container chưa thấy queue vì topology chưa được provision, hãy sửa quy trình deployment/binding hoặc vhost, không mở `configure=.*` cho consumer chỉ để hết lỗi startup.

### Vận hành secrets và TLS

- Không commit password vào Git, Docker image, log hoặc metrics. Tránh connection URI có username/password trong stack trace.
- Dùng secret manager hoặc Kubernetes Secret được bảo vệ bằng RBAC/encryption at rest và quy trình rotate.
- Sử dụng TLS cho AMQP connection, xác minh CA và hostname; cân nhắc mTLS/X.509 khi backend hỗ trợ. TLS bảo vệ **truyền dữ liệu**, không thay thế authorization.
- Hạn chế truy cập network đến port AMQP và Management UI, không expose `5672`/`15672` ra Internet nếu không được kiểm soát.
- Mỗi ứng dụng/môi trường có credentials độc lập và một chủ sở hữu vận hành được ghi rõ.

## 9. Topic permissions: giới hạn routing key khi cần

Bộ ba `configure/write/read` dùng regex trên **tên exchange/queue**, không trên routing key. Nếu publisher có quyền write trên một **topic exchange**, tùy cấu hình nó có thể publish nhiều routing keys khác nhau. RabbitMQ hỗ trợ **topic permissions** theo user, vhost, exchange và regex routing key để hạn chế thêm.

Ví dụ **riêng cho topic exchange** `shop.orders.topic.x` (khác direct exchange của lab chính):

~~~bash
# Phải cấp resource write permission cho shop.orders.topic.x trước.
# Tiếp đó chỉ cho phép publish order.created trên topic exchange này:
rabbitmqctl set_topic_permissions -p shop-security-lab \
  svc_orders_pub shop.orders.topic.x \
  '^order\.created$' '^$'

rabbitmqctl list_user_topic_permissions svc_orders_pub
~~~

Hai regex cuối lần lượt kiểm soát topic **write** và topic **read**. Với AMQP 0-9-1, publisher chịu cả resource write check trên exchange và topic key check. Topic read permission có thể được kiểm tra khi tạo binding đến topic exchange; consumer AMQP 0-9-1 bình thường vẫn consume từ queue dựa trên resource read.

Ở backend authorization mặc định, nếu **không khai báo topic permissions**, routing keys thường được cho phép khi resource permissions đã thỏa. Đừng hiểu rằng chỉ cấp quyền `write` trên exchange là tự động chặn các routing keys khác.

| Loại biểu thức | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Resource permission | `^shop\.orders\.topic\.x$` | Regex trên **tên exchange** |
| Topic permission | `^order\.created$` | Regex trên **routing key** |
| Topic exchange binding | `order.*` | Pattern AMQP: `*` khớp một từ, `#` khớp nhiều từ |

**Không nhầm regex với binding wildcard**: `order.*` trong AMQP routing pattern có nghĩa khác với `order.*` trong regular expression.

## 10. User tags quản trị khác với resource permission

RabbitMQ sử dụng các user tags như `management`, `monitoring`, `policymaker` và `administrator` để điều khiển quyền truy cập/khả năng qua Management UI/HTTP API khi management plugin được bật.

- Runtime publisher/consumer không cần `administrator` chỉ để kết nối AMQP.
- User không có tag vẫn có thể gửi/nhận qua AMQP nếu đã có vhost/resource permissions phù hợp.
- Một user có management tag **không tự có mọi resource permission trong tất cả vhost**; hai lớp quyền phải được kiểm tra riêng.
- Tài khoản monitoring nên được cấp tag/quyền cần thiết theo chức năng quan sát, không dùng chung với account ghi nghiệp vụ.

~~~bash
rabbitmqctl list_users

# Xóa các tags của service nếu bị cấp nhầm.
rabbitmqctl set_user_tags svc_orders_pub

# KHÔNG cần cho publisher runtime:
# rabbitmqctl set_user_tags svc_orders_pub administrator
~~~

Lệnh `set_user_tags` **thay thế toàn bộ tập tags** của user, không phải thêm một tag vào tập cũ. Với tài khoản quản trị đang sử dụng, kiểm tra tác động trước khi sửa.

## 11. Kiểm thử quyền tích cực và tiêu cực

**ACL đúng không chỉ là thao tác hợp lệ chạy được; thao tác ngoài phạm vi cũng phải bị từ chối.**

| Case | Account | Operation | Kết quả |
| --- | --- | --- | --- |
| A1 | `svc_orders_pub` | Publish `shop.orders.events.x` | **Cho phép** |
| A2 | `svc_orders_pub` | Publish `shop.payments.events.x` | **Từ chối**, thiếu write |
| A3 | `svc_orders_pub` | Declare `shop.orders.events.x` | **Từ chối**, thiếu configure |
| A4 | `svc_orders_pub` | Consume `shop.inventory.orders.q` | **Từ chối**, thiếu read |
| B1 | `svc_inventory_cons` | Consume `shop.inventory.orders.q` | **Cho phép** |
| B2 | `svc_inventory_cons` | Publish `shop.orders.events.x` | **Từ chối**, thiếu write |
| B3 | `svc_inventory_cons` | Declare/xóa `shop.inventory.orders.q` | **Từ chối**, thiếu configure |
| C1 | `svc_shop_topology` | Declare exchange/queue và bind | **Cho phép** |
| C2 | `svc_shop_topology` | Declare `shop.payments.secret.q` | **Từ chối**, ngoài regex |
| V1 | User lab | Mở vhost `shop-prod` không được cấp quyền | **Từ chối connection** |

### Negative test nên tạo channel/connection riêng

Khi một operation thiếu quyền, RabbitMQ thường trả `ACCESS_REFUSED` (reply code **403**) và **đóng channel**; đừng tiếp tục dùng channel đó để chạy assertion khác.

Ví dụ JUnit 5 minh họa một negative case trên **broker test**:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class RabbitPermissionsIT {
    static ConnectionFactory factory(
            String user, String password) {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost("localhost"); // Thay bằng Testcontainers host khi chạy CI.
        f.setVirtualHost("shop-security-lab");
        f.setUsername(user);
        f.setPassword(password);
        return f;
    }

    @Test
    void publisherCannotDeclareExchange() throws Exception {
        try (Connection connection = factory(
                 "svc_orders_pub",
                 System.getenv("RMQ_ORDERS_PASSWORD")).newConnection();
             Channel channel = connection.createChannel()) {

            assertThrows(Exception.class, () ->
                channel.exchangeDeclare(
                    "shop.orders.events.x", "direct", true));
            // Sau ACCESS_REFUSED channel đã có thể bị đóng.
            // Không dùng lại channel này để kiểm thử publish hợp lệ.
        }
    }
}
~~~

Test ở trên chỉ chứng minh có exception. Một integration test chặt chẽ phải kiểm tra **shutdown reason và reply code 403** trong exception/broker log để loại khả năng fail vì sai password hoặc broker không chạy. Với `basicPublish`, lệnh gửi có thể trở về trước khi broker thông báo lỗi quyền; cần theo dõi **channel shutdown/confirm** với timeout hữu hạn, không suy kết luận từ việc method không ném ngay.

### Lưu ý cache khi thay đổi permission

RabbitMQ có thể cache các kết quả authorization theo connection/channel. Vì vậy thay đổi `set_permissions` khi ứng dụng đang kết nối **không bảo đảm mọi thao tác trên connection cũ chịu chính sách mới ngay lập tức**. Khi kiểm tra sau thay đổi quyền, tạo connection mới và xem broker logs; khi cần thu hồi khẩn cấp, thực hiện quy trình đóng connection hoặc xóa tài khoản thích hợp.

## 12. Quản lý vòng đời secrets, rotation và revoke

### Cấp phát

Quy trình đề xuất:

1. Ghi nhận owner, môi trường, vhost, danh sách tài nguyên và operation cần.
2. Tạo account riêng và password mạnh từ secret manager, không truyền password ra ticket/chat/log.
3. Provision topology bằng danh tính triển khai thích hợp.
4. Cấp đúng ba regex; topic permissions nếu nghiệp vụ yêu cầu.
5. Kiểm thử positive/negative rồi triển khai runtime service.
6. Ghi nhận thời hạn rotate, owner, contact và chính sách thu hồi.

### Rotation

Với backend nội bộ, có thể cập nhật password bằng CLI/API được bảo vệ:

~~~text
# Cú pháp rabbitmqctl; NEW_PASSWORD là tham số bắt buộc.
# Không dán secret thật vào terminal có lưu shell history/log.
rabbitmqctl change_password USERNAME NEW_PASSWORD
~~~

**Đổi password không nhất thiết đóng các connection đã mở.** Ứng dụng đã được xác thực có thể tiếp tục trên session cũ. Cần phối hợp secret mới, reconnect/restart workload hoặc dùng `rabbitmqctl close_all_user_connections` khi cần buộc reconnect.

Một phương án zero/low downtime là **tạo tài khoản mới** `svc_orders_pub_v2` có cùng **quyền hẹp**, chuyển dần pod/application sang account mới, kiểm tra traffic, sau đó **xóa tài khoản cũ**. Giữ danh sách tài khoản tạm để không quên dọn dẹp.

### Thu hồi

~~~bash
# Gỡ quyền user ở vhost lab:
rabbitmqctl clear_permissions -p shop-security-lab svc_orders_pub

# Xóa user thuộc internal authentication backend:
rabbitmqctl delete_user svc_orders_pub
~~~

`clear_permissions` chỉ gỡ permission ở một vhost, không đảm bảo chấm dứt ngay mọi connection đang hoạt động vì cơ chế cache. Với internal backend, `delete_user` đóng các connection hiện có của user và là một cách thu hồi tài khoản hiệu quả hơn khi credential bị lộ. Với LDAP/OAuth 2, việc vô hiệu tài khoản/token cần làm ở backend tương ứng; RabbitMQ CLI không quản lý user bên ngoài theo cùng cách.

**Không dùng lệnh thu hồi với user production chỉ để thử nghiệm.** Với sự cố lộ credential, dùng incident response, ghi lại quyền/vhost bị ảnh hưởng, thu hồi và cắt connections, thay secrets, rà soát broker logs, kiểm tra message có thể bị đọc/publish trái phép.

## 13. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân nghi ngờ | Hướng xử lý |
| --- | --- | --- |
| `access to vhost refused` | User hợp lệ nhưng thiếu quyền vhost | `list_user_permissions`, kiểm tra `virtual-host` và cấp quyền tối thiểu |
| `guest` remote login bị từ chối | User mặc định chỉ được login loopback | Tạo service account; không bật remote guest |
| Orders chỉ publish được nhưng startup fail khi declare exchange | Tài khoản không có configure nhưng app vẫn dùng RabbitAdmin | Provision exchange trước; runtime không declare |
| Consumer không nhận dữ liệu dù có read queue | Queue/binding chưa tồn tại hoặc routing key/vhost sai | Sửa topology, không cấp toàn bộ quyền cho consumer |
| `queue.bind` bị từ chối | Thiếu write queue hoặc read exchange | Cấp đúng hai quyền cho provisioner |
| User có tag administrator nhưng AMQP operation fail | Tags UI khác resource permissions | Kiểm tra quyền trên vhost/tài nguyên |
| Topic exchange nhận cả routing key không mong muốn | Chưa cấu hình topic permissions | Bổ sung topic write regex theo backend |
| Quyền mới chưa hiện trên connection cũ | Authorization cache theo connection/channel | Reconnect và kiểm tra log broker |
| Password mới nhưng connection cũ vẫn chạy | Session đã authenticated | Đóng user connections hoặc chuyển user v2 rồi xóa user cũ |
| Consumer có read mà vẫn purge được queue | `queue.purge` được kiểm tra bằng read | Bổ sung application/process controls, không có quyền purge riêng trong ba quyền |
| `basicPublish` không ném lỗi mà channel bị đóng | Permission error trả bất đồng bộ | Theo dõi channel shutdown và broker logs |
| `PRECONDITION_FAILED` trên queue | Queue tồn tại khác type/arguments | Sửa migration topology, không nhầm với lỗi ACL |
| Password xuất hiện trong source/log | Secret literal hoặc connection URI leak | Rotate, thay cách cung cấp secret, kiểm tra lịch sử lộ lọt |

### Phân biệt lỗi xác thực và phân quyền

- **Authentication failure:** username/password hoặc token/chứng chỉ không hợp lệ; broker từ chối connection trước khi chạy nghiệp vụ.
- **Authorization failure:** danh tính hợp lệ nhưng thiếu vhost access hoặc resource permissions; broker từ chối mở vhost hoặc đóng channel khi nhận operation.

Tìm nguyên nhân bằng server logs (user, vhost, operation, resource), không tự nâng toàn bộ quyền lên `.* .* .*`. Không log passwords hoặc body chứa dữ liệu nhạy cảm khi điều tra.

## 14. Bài thực hành

1. Tạo `shop-security-lab`, ba tài khoản riêng và các regex permissions của phần 4.
2. Chạy `ProvisionShopTopology` bằng `svc_shop_topology`, xác nhận exchange, queue, binding tồn tại.
3. Chạy `OrdersPublisher` bằng `svc_orders_pub` và `InventoryConsumer` bằng `svc_inventory_cons`, xác minh gửi/nhận `ORD-1001`.
4. Thử declare exchange/consume queue bằng user publisher trên **các channel riêng**; quan sát `ACCESS_REFUSED` và reply code 403.
5. Thử publish từ user consumer hoặc declare queue khác bằng provisioner, xác nhận đều bị từ chối.
6. Trên Spring Boot, thử runtime `spring.rabbitmq.dynamic=false` với topology đã provision, đảm bảo listener không cần configure.
7. Kiểm tra `list_user_permissions` mỗi user: chỉ đúng vhost và regex được phê duyệt.
8. Trên topology topic exchange **khác**, cấu hình `set_topic_permissions` và thử routing key được phép/bị chặn.
9. Thực hành rotate sang `svc_orders_pub_v2` trong môi trường lab rồi xóa user cũ; xác nhận connection cũ bị đóng khi delete user.
10. Viết bảng inventory tài khoản: owner, environment, vhost, resource permissions, topic permissions, lần rotate kế tiếp, cách thu hồi.

**Tiêu chí hoàn thành:** chọn đúng configure/write/read theo operation, cấp account riêng cho ứng dụng/môi trường, không cho runtime tự quản topology nếu không cần, kiểm thử cả **cho phép lẫn từ chối** và biết bảo vệ, thay đổi, thu hồi credentials.

## 15. Tài liệu tham khảo

- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): user, vhost, bảng quyền AMQP 0-9-1, topic permissions, tags và credential rotation.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `add_user`, `set_permissions`, `list_user_permissions`, `set_topic_permissions`, `clear_permissions` và `delete_user`.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): vhost boundaries, soft isolation và cân nhắc hard isolation bằng cluster khác.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): user tags và khả năng quản trị qua UI/HTTP API.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): TLS và xác minh chứng chỉ ở broker/client.
- [RabbitMQ — Production Checklist](https://www.rabbitmq.com/docs/production-checklist): tài khoản, giới hạn truy cập mạng, bảo vệ secrets.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): quản lý users, permissions và topic permissions qua HTTP API.
- [RabbitMQ Java Client — API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `ConnectionFactory`, publishers, consumers và acknowledgements.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, `Declarables` và khai báo topology.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): `RabbitTemplate`, `@RabbitListener`, properties.

> **Ghi nhớ:** Một service account chỉ cần **đúng vhost, đúng resource, đúng operation**. Publisher thường cần `write` trên exchange; consumer cần `read` trên queue; provisioner cần `configure` và quyền phụ cho binding/DLX. Đừng cấp `.* .* .*` hoặc tag `administrator` để che lỗi startup: hãy tách trách nhiệm topology, dùng secrets/TLS, kiểm thử trường hợp bị chặn và quản lý vòng đời tài khoản.
