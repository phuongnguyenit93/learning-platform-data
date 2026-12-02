# Routing key của lần publish khác binding key như thế nào?

## 1. Mục tiêu và tình huống mở đầu

Trong RabbitMQ, một publisher có thể gửi message mang routing key `order.payment.failed`. Một service kiểm toán nhận tất cả sự kiện đơn hàng; một service giám sát nhận mọi sự kiện kết thúc bằng `failed`. Cả hai service cùng nhận được **một lần publish**, dù publisher không gọi tên bất cứ queue nào.

Điều này có thể xảy ra vì **routing key** và **binding key** làm hai việc khác nhau:

- **Routing key**: một chuỗi do publisher truyền **trong từng lệnh publish** để biểu thị tuyến/loại message.
- **Binding key**: một chuỗi do bên quản lý **topology** cung cấp khi **gắn queue với exchange**. Với direct/topic exchange, nó xác định những routing key nào được chấp nhận bởi binding đó.

Bài thuộc chương **Topology và định tuyến** của module RabbitMQ. Hiểu rõ hai khái niệm là nền tảng để thiết kế **exchange, queue, binding, routing**, lập trình Java/Spring AMQP, đồng thời tránh nhầm lẫn trong publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, quản lý tải và phân quyền.

Sau bài học, bạn có thể:

1. Xác định chủ thể tạo và thời điểm sử dụng routing key so với binding key.
2. Dự đoán các queue đích với direct, topic, fanout, headers và default exchange.
3. Đọc sơ đồ topology và phân biệt **một lần publish**, **nhiều queue nhận** và **nhiều consumer cạnh tranh**.
4. Khai báo exchange/binding và publish bằng RabbitMQ Java Client hoặc Spring AMQP.
5. Phân biệt publisher confirm, mandatory return và acknowledgement của consumer.
6. Phát hiện message không được route vì sai exchange, routing key, binding hoặc vhost.
7. Thiết kế quy ước đặt tên routing key có thể mở rộng, đo đạc và bảo mật.

## 2. Nhìn tổng thể: publisher đưa khóa, topology quyết định đích

~~~mermaid
flowchart LR
    P["Publisher Order Service"] -->|"basic.publish<br/>exchange=commerce.events<br/>routingKey=order.payment.failed"| X["Topic exchange<br/>commerce.events"]
    X -->|"bindingKey=order.#"| A["Queue audit.orders"]
    X -->|"bindingKey=order.payment.*"| F["Queue finance.payments"]
    X -->|"bindingKey=#.failed"| M["Queue monitor.failures"]
    A --> CA["Audit consumer"]
    F --> CF["Finance consumer"]
    M --> CM["Monitoring consumer"]
~~~

Trong sơ đồ:

1. Publisher phát **một message** với `exchange=commerce.events` và `routingKey=order.payment.failed`.
2. Exchange có **ba binding** dẫn đến ba queue khác nhau.
3. Cả ba binding đều khớp routing key nên **ba queue nhận các bản phân phối độc lập**.
4. Publisher không cần biết tên `audit.orders`, `finance.payments` hay `monitor.failures`.

Một thông điệp khác có key `order.created` chỉ vào queue audit, vì hai binding còn lại không khớp.

### 2.1. Bốn thành phần cốt lõi

| Thành phần | Ai cung cấp/quản lý? | Ví dụ | Vai trò |
| --- | --- | --- | --- |
| **Exchange name** | Publisher chỉ định khi publish; topology phải có exchange tương ứng | `commerce.events` | Xác định exchange xử lý định tuyến |
| **Routing key** | Publisher, **theo từng message** | `order.payment.failed` | Giá trị được so khớp với các binding có liên quan |
| **Binding key** | Ứng dụng khai báo topology hoặc quản trị broker | `order.payment.*` | Điều kiện nối exchange tới queue, tùy **loại exchange** |
| **Queue name** | Ứng dụng/broker khi tạo queue | `finance.payments` | Tài nguyên lưu message để consumer đọc |

**Điểm quan trọng:** Cả routing key và binding key là các chuỗi, nhưng chúng thuộc **hai API khác nhau**: một nằm trong thao tác `basic.publish`, một nằm trong thao tác `queue.bind` (hoặc binding giữa exchange với exchange).

## 3. Khác nhau về thời điểm, quyền sở hữu và ý nghĩa

### 3.1. Routing key được truyền khi publish

Trong RabbitMQ Java Client:

~~~java
channel.basicPublish(
    "commerce.events",          // Tên exchange
    "order.payment.failed",      // Routing key của lần publish này
    properties,
    body
);
~~~

Lời gọi kế tiếp có thể dùng **cùng exchange nhưng routing key khác**:

~~~java
channel.basicPublish(
    "commerce.events",
    "order.shipping.created",
    properties,
    anotherBody
);
~~~

Publisher không phải khai báo lại exchange/binding khi đổi routing key sang một giá trị được topology hiện tại hỗ trợ. Nhiệm vụ của publisher là **tuân theo hợp đồng naming/routing**, còn broker dùng topology để quyết định đích.

### 3.2. Binding key được truyền khi gắn queue với exchange

~~~java
channel.queueBind(
    "finance.payments",        // Queue đích
    "commerce.events",        // Exchange nguồn
    "order.payment.*"         // Binding key/pattern
);
~~~

Một binding gồm **exchange nguồn, queue đích, binding key và optional arguments**. Đối với topic exchange, binding key có thể là một pattern. Một queue có thể có **nhiều binding**, và một exchange có thể có binding đến **nhiều queue**.

Binding thường được thiết lập khi khởi động ứng dụng hoặc trong quy trình provisioning, nhưng **không bắt buộc chỉ tạo một lần mãi mãi**: một ứng dụng có quyền cũng có thể thêm/bỏ binding lúc runtime. Do vậy cần quản lý thay đổi topology có kiểm soát.

### 3.3. So sánh trực diện

| Câu hỏi | Routing key | Binding key |
| --- | --- | --- |
| Được truyền ở đâu? | `basic.publish` / `RabbitTemplate.convertAndSend` | `queue.bind` / `BindingBuilder` |
| Ai quyết định? | Publisher theo hợp đồng event/command | Chủ sở hữu topology hoặc subscriber/quản trị |
| Tồn tại khi nào? | Gắn với **mỗi lần publish** | Gắn với **binding** đang tồn tại ở broker |
| Có thể đổi liên tục? | Có, mỗi message có thể khác | Có thể cập nhật topology nhưng không cần mỗi publish |
| Liên quan đến consumer? | Consumer nhận thông tin key gốc trong delivery envelope | Consumer không bắt buộc biết pattern đã route message |
| Trong direct exchange | Giá trị so khớp chính xác | Khóa chính xác |
| Trong topic exchange | Giá trị cụ thể, phân đoạn bởi dấu chấm | Pattern dùng `*` và `#` |
| Trong fanout exchange | Bị bỏ qua khi định tuyến | Không được dùng để quyết định đường đi |
| Trong headers exchange | Bị bỏ qua khi định tuyến | Headers/binding arguments quyết định; binding key không phải bộ lọc chính |

**Một cách nhớ:** Publisher “gắn nhãn đường đi”, còn topology “đăng ký điều kiện nhận”. Đừng xem binding key như một trường publisher bắt buộc tự gửi sang RabbitMQ trong mỗi message.

## 4. Direct exchange: binding key so khớp routing key chính xác

Với **direct exchange**, một binding phù hợp khi **binding key bằng routing key**. Không có wildcard matching kiểu topic.

Ví dụ:

~~~text
Exchange: payments.direct (type=direct)

payments.direct --[payment.created]--> billing.created
payments.direct --[payment.failed ]--> billing.failed
payments.direct --[payment.failed ]--> audit.failed
~~~

| Routing key của publisher | Queue nhận | Vì sao |
| --- | --- | --- |
| `payment.created` | `billing.created` | Binding key bằng chính xác key |
| `payment.failed` | `billing.failed`, `audit.failed` | Có hai queue bind đúng key |
| `payment.completed` | Không queue nào trong topology này | Không có binding khớp |
| `Payment.failed` | Không queue nào trong topology này | Khác chữ hoa/thường |

**Đừng nhầm:** Binding key `payment.*` đặt trên **direct exchange** không có nghĩa “mọi loại payment”. Nó chỉ so khớp routing key **đúng chuỗi `payment.*`**. Khi muốn `*` đại diện một đoạn, exchange phải có type **topic**.

### 4.1. Một routing key có thể tới nhiều queue

Đối với `payment.failed`, một lần `basicPublish` có thể định tuyến vào cả `billing.failed` và `audit.failed`. Việc hai queue cùng nhận **không** cần publisher gửi hai lần. Tác dụng này rất hữu ích khi một event được nhiều bounded context/subscriber xử lý độc lập.

### 4.2. Nhiều key có thể trỏ vào một queue

~~~text
payments.direct --[payment.created]--> billing.all
payments.direct --[payment.failed ]--> billing.all
~~~

Một queue có thể nhận từ nhiều binding exact-match. Nhưng nó không tự trở thành hai queue; cùng một lần publish chỉ tạo **một bản phân phối logic vào queue đó**, kể cả khi có nhiều binding trùng khớp trong một topology.

## 5. Topic exchange: routing key cụ thể, binding key là pattern

**Topic exchange** so khớp các đoạn ngăn nhau bằng dấu chấm `.`. Ký tự đại diện thuộc **binding key**:

- `*` thay thế **đúng một đoạn**.
- `#` thay thế **0 hoặc nhiều đoạn**.

Ví dụ:

~~~text
Publisher routingKey = order.payment.failed

Binding A = order.#
Binding B = order.payment.*
Binding C = #.failed
Binding D = order.*.changed
~~~

Kết quả: **A, B, C khớp**, D không khớp.

### 5.1. Bảng so khớp chi tiết

| Binding key/pattern | `order` | `order.created` | `order.payment.failed` | `order.shipping.address.changed` |
| --- | :---: | :---: | :---: | :---: |
| `order.*` | ❌ | ✅ | ❌ | ❌ |
| `order.#` | ✅ | ✅ | ✅ | ✅ |
| `order.payment.*` | ❌ | ❌ | ✅ | ❌ |
| `order.*.failed` | ❌ | ❌ | ✅ | ❌ |
| `order.#.failed` | ❌ | ❌ | ✅ | ❌ |
| `#.changed` | ❌ | ❌ | ❌ | ✅ |
| `#` | ✅ | ✅ | ✅ | ✅ |

Lưu ý: `order.#` **khớp cả `order`**, vì `#` có thể nhận **0 đoạn**. Trong khi đó, `order.*` không khớp `order`. Đây là nguồn lỗi rất phổ biến khi thiết kế event key có độ sâu không ổn định.

### 5.2. Wildcard trên routing key không phát broadcast

Publisher nên gửi key cụ thể:

~~~text
order.payment.failed
~~~

Không nên publish key `order.*` với mong muốn RabbitMQ tự chọn tất cả subscriber của nhóm order. Đó **không phải** yêu cầu wildcard routing. Các dấu `*`/`#` trên **binding pattern** mới là các toán tử đặc biệt của topic matching.

### 5.3. Binding không có wildcard hoạt động như exact match

Binding topic `order.created` sẽ khớp routing key `order.created`, tương tự direct exchange. Vì vậy topic exchange có thể chứa cùng lúc binding chính xác và binding wildcard.

Cần quản lý naming contract: khi publisher đổi `order.payment.failed` thành `order.payment.gateway.failed`, binding `order.payment.*` **không còn khớp** vì routing key mới có thêm một đoạn.

## 6. Fanout, headers và default exchange: binding key có còn quan trọng?

Không thể trả lời “binding key so với routing key” mà **không xét loại exchange**, bởi mỗi loại có thuật toán routing riêng.

| Exchange type | Routing key publisher | Binding key/arguments | Quy tắc đích |
| --- | --- | --- | --- |
| **Direct** | Có ý nghĩa | Binding key exact | So khớp **bằng nhau** |
| **Topic** | Có ý nghĩa | Binding pattern | So khớp các segment với `*`/`#` |
| **Fanout** | Có thể truyền nhưng bị bỏ qua khi route | Binding key bị bỏ qua | Gửi đến mọi queue được bind |
| **Headers** | Bị bỏ qua khi route | Binding **arguments** chứa các điều kiện header | So khớp các header theo `x-match` |
| **Default exchange** | **Tên queue đích** | Binding mặc định tự động theo tên queue | Direct exchange đặc biệt với tên exchange `""` |

### 6.1. Fanout exchange

~~~text
Exchange: system.broadcast (type=fanout)

Q_A <- binding
Q_B <- binding
Q_C <- binding

Publish routingKey="anything"
=> Q_A, Q_B, Q_C
~~~

Với fanout, routing key không quyết định queue nào nhận. Binding chỉ nối queue vào exchange. Đừng cố dùng binding key `order.created` trên fanout để lọc event; nó không đem lại ngữ nghĩa exact-match.

### 6.2. Headers exchange

Với headers exchange, binding có thể chứa arguments:

~~~text
Exchange: documents.headers (type=headers)

Binding tới queue billing.pdf:
  x-match      = all
  documentType = invoice
  format       = pdf

Message headers:
  documentType = invoice
  format       = pdf
~~~

Các header phù hợp thì message được route; publisher có thể truyền routing key bất kỳ mà không làm thay đổi phép so khớp headers. `x-match=all` thường yêu cầu các cặp điều kiện đều khớp; `x-match=any` yêu cầu ít nhất một điều kiện phù hợp.

**Chú ý:** Với headers exchange, gọi chuỗi binding key là “bộ lọc chính” là sai. Điều kiện nằm ở **binding arguments**, không phải chính routing key.

### 6.3. Default exchange là trường hợp đặc biệt

RabbitMQ luôn có **default exchange** tên rỗng `""`, loại direct. Mỗi queue tự động có binding đến exchange này bằng **tên của chính queue**.

~~~java
channel.queueDeclare("orders.commands", true, false, false, null);

channel.basicPublish(
    "",                 // Default exchange
    "orders.commands",  // Routing key = tên queue
    null,
    body
);
~~~

Publisher gửi message tới queue mà không cần tự khai báo exchange/binding riêng. Tuy nhiên:

- Điều này **không** có nghĩa routing key và queue name luôn phải giống nhau.
- Nó là quy tắc **đặc biệt của default exchange**, không phải quy tắc của direct/topic exchange tùy ý.
- Việc gắn/bỏ binding mặc định không được quản lý giống các binding do ứng dụng tự tạo.

## 7. Ví dụ routing đầy đủ: một publish có thể đến nhiều queue

Giả sử các service trao đổi sự kiện qua topic exchange `commerce.events` với bốn queue:

~~~text
Queue audit.orders        binding key = order.#
Queue finance.payments    binding key = order.payment.*
Queue monitor.failures    binding key = #.failed
Queue shipping.events     binding key = order.shipping.*
~~~

~~~mermaid
flowchart LR
    PUB["Order / Payment publishers"] --> EX["Topic exchange<br/>commerce.events"]
    EX -->|"order.#"| Q1["audit.orders"]
    EX -->|"order.payment.*"| Q2["finance.payments"]
    EX -->|"#.failed"| Q3["monitor.failures"]
    EX -->|"order.shipping.*"| Q4["shipping.events"]
~~~

### 7.1. Bảng dự đoán từng message

| Routing key | `audit.orders` | `finance.payments` | `monitor.failures` | `shipping.events` |
| --- | :---: | :---: | :---: | :---: |
| `order.created` | ✅ | ❌ | ❌ | ❌ |
| `order.payment.authorized` | ✅ | ✅ | ❌ | ❌ |
| `order.payment.failed` | ✅ | ✅ | ✅ | ❌ |
| `order.shipping.created` | ✅ | ❌ | ❌ | ✅ |
| `order.shipping.address.updated` | ✅ | ❌ | ❌ | ❌ |
| `payment.failed` | ❌ | ❌ | ✅ | ❌ |
| `inventory.stock.changed` | ❌ | ❌ | ❌ | ❌ |

Nếu publish **một message cho mỗi dòng** và ban đầu các queue trống, không có consumer hay TTL/giới hạn ảnh hưởng:

| Queue | Số message nhận được |
| --- | ---: |
| `audit.orders` | **5** |
| `finance.payments` | **2** |
| `monitor.failures` | **2** |
| `shipping.events` | **1** |

Số lượng ở trên là **dự đoán routing của topology đã cho**. Khi chạy thật, số `Ready` có thể khác nếu consumer đã nhận, queue đã có message cũ, publish gặp lỗi, policy giới hạn queue hoặc tồn tại các binding khác.

### 7.2. Một message đi vào nhiều queue có phải được publish nhiều lần?

Không. Publisher chỉ gửi **một lệnh publish**. Exchange xác định **tập các queue đích** và broker tạo các bản phân phối logic phù hợp. Mỗi queue có consumer, backlog, ACK, retry và dead-letter riêng.

Khi dữ liệu lớn hoặc có rất nhiều queue cùng khớp, fanout logic làm tăng chi phí truyền/ghi/lưu. Nếu queue là quorum queue, replication làm chi phí tăng thêm. Đừng bind quá rộng nếu subscriber không cần những sự kiện đó.

### 7.3. Hai binding cùng khớp một queue có tạo message trùng?

Không từ cùng một lần publish. Ví dụ `audit.orders` bind cả `order.#` lẫn `order.payment.*`. Khi publish `order.payment.failed`, cùng queue đó chỉ nhận **một bản logic** từ lần publish ấy.

Điều này khác hoàn toàn với **redelivery do chưa ACK** hoặc **publisher tự retry** khi mất confirm: những tình huống đó có thể khiến ứng dụng gặp message lặp ở các thời điểm khác nhau. Vì vậy idempotency vẫn cần thiết.

## 8. Quan hệ giữa queue và consumer: cạnh tranh hay bản sao riêng?

Một lỗi tư duy phổ biến là đồng nhất “nhiều consumer” với “nhiều queue”.

~~~mermaid
flowchart TB
    E["Exchange"] -->|"Một binding"| Q["Queue orders.work"]
    Q --> C1["Worker instance A"]
    Q --> C2["Worker instance B"]
    Q --> C3["Worker instance C"]
~~~

Với **một queue** có nhiều consumer, RabbitMQ thường phân phối mỗi delivery cho một consumer theo cơ chế chia việc. Đây là **competing consumers**; không phải mỗi instance đều nhận một bản sao mỗi event.

Ngược lại:

~~~text
commerce.events
  ├── queue billing.events   → Billing Service
  ├── queue audit.events     → Audit Service
  └── queue shipping.events  → Shipping Service
~~~

Mỗi service có **queue riêng** và binding phù hợp thì có thể nhận một bản phân phối độc lập. Cách đặt routing key/binding key xác định **queue đích**, không tự quyết định logic xử lý trong consumer.

## 9. Java Client: dựng topology rồi gửi các routing key

Ví dụ này chạy với RabbitMQ Java Client (`com.rabbitmq:amqp-client`), broker lab ở `localhost:5672`, và biến môi trường `RABBITMQ_USER`, `RABBITMQ_PASSWORD`. Mã minh họa **một lần chạy kiểm thử**, không phải kiến trúc mở/đóng connection cho từng message trong production.

### 9.1. Chương trình đầy đủ

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class RoutingKeyVsBindingKeyLab {
    private static final String EX = "lab.routing.events";

    private static final String AUDIT = "lab.routing.audit.orders";
    private static final String FINANCE = "lab.routing.finance.payments";
    private static final String FAILURES = "lab.routing.monitor.failures";
    private static final String SHIPPING = "lab.routing.shipping.events";

    private static final String[] ROUTING_KEYS = {
        "order.created",
        "order.payment.authorized",
        "order.payment.failed",
        "order.shipping.created",
        "order.shipping.address.updated",
        "payment.failed",
        "inventory.stock.changed"
    };

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Cau hinh RABBITMQ_USER va RABBITMQ_PASSWORD truoc");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        try (Connection connection = factory.newConnection("routing-lab");
             Channel channel = connection.createChannel()) {

            // 1. Khai bao topology: exchange, queues, bindings.
            channel.exchangeDeclare(EX, BuiltinExchangeType.TOPIC, true);

            channel.queueDeclare(AUDIT, true, false, false, null);
            channel.queueDeclare(FINANCE, true, false, false, null);
            channel.queueDeclare(FAILURES, true, false, false, null);
            channel.queueDeclare(SHIPPING, true, false, false, null);

            channel.queueBind(AUDIT, EX, "order.#");
            channel.queueBind(FINANCE, EX, "order.payment.*");
            channel.queueBind(FAILURES, EX, "#.failed");
            channel.queueBind(SHIPPING, EX, "order.shipping.*");

            // 2. Dang ky thong bao cho message unroutable.
            channel.addReturnListener(returned -> {
                System.out.println(
                    "UNROUTABLE key=" + returned.getRoutingKey() +
                    ", reason=" + returned.getReplyText());
            });

            // 3. Publish cac routing key cu the.
            channel.confirmSelect();
            for (String routingKey : ROUTING_KEYS) {
                byte[] body = ("event:" + routingKey)
                    .getBytes(StandardCharsets.UTF_8);

                channel.basicPublish(
                    EX,
                    routingKey,                         // Publish routing key
                    true,                               // mandatory
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    body
                );
            }

            channel.waitForConfirmsOrDie(5_000);

            // 4. Doc queue de kiem chung (lab only, auto-ack).
            printAndDrain(channel, AUDIT);
            printAndDrain(channel, FINANCE);
            printAndDrain(channel, FAILURES);
            printAndDrain(channel, SHIPPING);
        }
    }

    private static void printAndDrain(Channel channel, String queue)
            throws Exception {
        int count = 0;
        GetResponse response;

        while ((response = channel.basicGet(queue, true)) != null) {
            count++;
            System.out.println(queue + " <- " +
                response.getEnvelope().getRoutingKey());
        }
        System.out.println(queue + " count=" + count);
    }
}
~~~

**Kỳ vọng với các queue ban đầu rỗng và không có consumer khác:**

~~~text
UNROUTABLE key=inventory.stock.changed, reason=NO_ROUTE

lab.routing.audit.orders count=5
lab.routing.finance.payments count=2
lab.routing.monitor.failures count=2
lab.routing.shipping.events count=1
~~~

Đầu ra thực tế có thể có các dòng liệt kê từng message trước số đếm, và thời điểm các callback in ra phụ thuộc lịch thực thi. Điều quan trọng là **số đếm theo topology** và callback cho key không được route.

### 9.2. Điểm cần học từ Java API

| Lệnh | Tham số key | Thuộc trách nhiệm |
| --- | --- | --- |
| `exchangeDeclare(EX, TOPIC, true)` | Không có routing key | Tạo exchange |
| `queueDeclare(name, ...)` | Queue name | Tạo queue |
| `queueBind(queue, EX, "order.#")` | **Binding key** | Tạo quy tắc routing |
| `basicPublish(EX, "order.created", ...)` | **Routing key** | Publish một message |
| `basicGet(queue, true)` | Không dùng binding key để nhận | Đọc từ queue đã chọn |
| `getEnvelope().getRoutingKey()` | Routing key của delivery | Quan sát key gốc broker giao |

Một message vào queue không có nghĩa consumer biết binding key **nào** đã dẫn message đến đó khi có nhiều binding khớp; delivery envelope mang thông tin như exchange và routing key, chứ không phải một trường “matched binding key” chuẩn.

### 9.3. Giới hạn của smoke test

- `basicGet(..., true)` dùng **AMQP auto-ack**: broker coi message đã được nhận mà không cần consumer gửi ACK sau khi xử lý. Chỉ dùng để quan sát trong lab; không phù hợp với công việc cần xử lý chắc chắn.
- `waitForConfirmsOrDie` chờ **publisher confirm**: broker xác nhận publish; không chứng minh consumer đã xử lý.
- `mandatory=true` và return callback giúp phát hiện message không route vào queue phù hợp, trừ những cấu hình routing thay thế như alternate exchange. Phải đọc **cả return lẫn confirm** khi thiết kế hệ thống.
- Mã demo dùng cùng channel một cách tuần tự, không chia sẻ một `Channel` Java Client cho nhiều thread publish đồng thời.
- Đừng thử trên queue đang được sử dụng thực tế; ví dụ **drain** các queue và ACK ngay.

## 10. Spring AMQP: binding khai báo một nơi, routing key truyền khi gửi

Với Spring Boot và dependency `spring-boot-starter-amqp`, có thể mô tả topology bằng bean `Declarables`.

### 10.1. Khai báo exchange, queue và binding

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RoutingTopologyConfiguration {
    @Bean
    Declarables routingTopology() {
        TopicExchange exchange =
            new TopicExchange("lab.routing.events", true, false);

        Queue audit = new Queue("lab.routing.audit.orders", true);
        Queue finance = new Queue("lab.routing.finance.payments", true);
        Queue failures = new Queue("lab.routing.monitor.failures", true);
        Queue shipping = new Queue("lab.routing.shipping.events", true);

        return new Declarables(
            exchange, audit, finance, failures, shipping,
            BindingBuilder.bind(audit).to(exchange).with("order.#"),
            BindingBuilder.bind(finance).to(exchange)
                .with("order.payment.*"),
            BindingBuilder.bind(failures).to(exchange).with("#.failed"),
            BindingBuilder.bind(shipping).to(exchange)
                .with("order.shipping.*")
        );
    }
}
~~~

Các lời gọi `BindingBuilder.bind(...).to(exchange).with(...)` tạo **binding key**. Đây là cấu hình topology; chúng không được gọi lại mỗi lần gửi một event.

### 10.2. Publisher truyền routing key ở thời điểm phát message

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class CommerceEventPublisher {
    private final RabbitTemplate rabbit;

    CommerceEventPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void orderPaymentFailed(String json) {
        rabbit.convertAndSend(
            "lab.routing.events",      // Tên exchange
            "order.payment.failed",    // Routing key CUA LAN PUBLISH
            json
        );
    }
}
~~~

`RabbitTemplate.convertAndSend(exchange, routingKey, object)` chỉ định **exchange và routing key**. Nó không biết subscriber đã tạo bao nhiêu queue hay binding nào sẽ khớp.

Nếu exchange/queue/binding được Spring RabbitAdmin tự khai báo, user kết nối phải có đủ quyền configure/write/read. Với ứng dụng nhiều instance, việc khai báo topology cần **nhất quán**; một queue/exchange cùng tên nhưng thuộc tính khác có thể gây `PRECONDITION_FAILED`.

### 10.3. Consumer đọc theo tên queue, không theo binding key

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class CommerceEventListeners {
    @RabbitListener(queues = "lab.routing.audit.orders")
    public void onAudit(String payload) {
        System.out.println("AUDIT: " + payload);
    }

    @RabbitListener(queues = "lab.routing.finance.payments")
    public void onFinance(String payload) {
        System.out.println("FINANCE: " + payload);
    }
}
~~~

Listener consume bằng **queue name**. Nó không truyền `order.#` hay `order.payment.*` vào `@RabbitListener(queues=...)`. Binding key đã được khai báo riêng trong topology.

Với Spring listener container ở `acknowledge-mode=AUTO`, framework thường ACK khi xử lý thành công theo cấu hình; đây **không đồng nghĩa** với `autoAck=true` của AMQP, và ACK không ảnh hưởng ngược lại quy tắc topic matching.

### 10.4. Phát hiện unroutable với Spring

Cấu hình tham khảo:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: labpass-change-me
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Đây là **môi trường lab**, không nên commit mật khẩu thật. Để ứng dụng **quan sát và xử lý** publisher returns, cần cài đặt `RabbitTemplate.ReturnsCallback`, đồng thời dùng `ConfirmCallback` hoặc correlation-data future theo API phiên bản Spring AMQP. Bật các properties trên **chưa tự động tạo chính sách xử lý thất bại**.

Ví dụ cấu hình callback cho `RabbitTemplate` đã tồn tại:

~~~java
rabbitTemplate.setReturnsCallback(returned -> {
    System.err.println("Unroutable exchange=" +
        returned.getExchange() +
        ", routingKey=" + returned.getRoutingKey() +
        ", replyText=" + returned.getReplyText());
});

rabbitTemplate.setConfirmCallback((correlation, ack, cause) -> {
    if (!ack) {
        System.err.println("Broker NACK: " + cause);
    }
});
~~~

Các callback thuộc cơ chế khởi tạo bean; **không đăng ký mới ở mỗi request**. Cần giữ mapping theo `CorrelationData` khi có nhiều publish đang đợi kết quả, và xử lý bất đồng bộ, retry/idempotency theo nghiệp vụ.

## 11. Message không được route: lỗi ở đâu?

Một publish có thể hợp lệ dù **không có queue nào khớp**. Khi routing key là `inventory.stock.changed` nhưng mọi binding đều lọc nhóm `order` hoặc `failed`, exchange không có đường đi đến queue.

~~~mermaid
flowchart TD
    P["basic.publish"] --> X["Exchange"]
    X --> A{"Có queue khớp binding?"}
    A -->|"Có"| Q["Đưa message vào queue tương ứng"]
    A -->|"Không"| ALT{"Có alternate exchange?"}
    ALT -->|"Có"| AE["Thử route qua alternate exchange"]
    ALT -->|"Không"| MAN{"mandatory=true?"}
    MAN -->|"Có"| RET["Trả về basic.return: unroutable"]
    MAN -->|"Không"| DROP["Message không được đưa vào queue"]
~~~

Sơ đồ mô tả luồng logic thông thường; alternate exchange có thể định tuyến tiếp hoặc vẫn không đến queue. Chi tiết return còn phụ thuộc alternate exchange và việc message đã được route vào queue nào.

### 11.1. Publisher confirm không bảo đảm route tới queue

Publisher confirm ACK cho biết broker xác nhận thao tác publish ở cấp tương ứng. **Nó không đồng nghĩa consumer đã ACK**, cũng không luôn đồng nghĩa đã có queue nhận. Một message không thể route vẫn có thể được broker confirm ACK.

Khi cần phát hiện **unroutable**, sử dụng `mandatory=true` và xử lý publisher return, hoặc alternate exchange/queue giám sát theo yêu cầu. Cả hai cách **không thay thế consumer business acknowledgement**.

### 11.2. Các trạng thái cần phân biệt

| Hiện tượng | Ý nghĩa có thể | Cần kiểm tra |
| --- | --- | --- |
| `basicPublish` gọi thành công | Client đã gửi yêu cầu, chưa có bằng chứng consumer xử lý | Confirm/return |
| Publisher nhận confirm ACK | Broker xác nhận publish | Queue đích, mandatory return, consumer |
| Publisher nhận `basic.return` | Message không được route theo cơ chế mandatory | Exchange, routing key, binding, AE |
| Queue `Ready > 0` | Message còn chờ consumer | Consumer count, xử lý |
| Queue `Unacked > 0` | Đã giao nhưng chưa được consumer ACK | Prefetch, handler, lỗi |
| Consumer gửi ACK | Delivery được xác nhận trong kênh consumer | Idempotency/transaction nghiệp vụ nếu cần |
| Consumer NACK/reject | Message có thể requeue hoặc DLX/drop theo cờ và policy | Retry/DLQ |

## 12. Vì sao message không tới queue như dự kiến?

### 12.1. Sai exchange

Publisher gửi vào `commerce.events`, nhưng binding được tạo ở `commerce.commands`. Dù routing key trùng nhau, message vẫn không route theo binding của exchange khác.

Nếu exchange **không tồn tại**, broker có thể đóng channel với lỗi `404 NOT_FOUND` thay vì âm thầm bỏ message. Phân biệt exchange sai nhưng có tồn tại với exchange hoàn toàn thiếu.

### 12.2. Sai routing key hoặc số đoạn

Binding topic là `order.payment.*`. Publisher gửi `order.payment.gateway.failed`: **không khớp**, vì phía sau `order.payment` có **hai đoạn** chứ không phải một.

Binding `order.#` sẽ khớp cả `order.payment.gateway.failed`, nhưng đó có thể là quá rộng theo nghiệp vụ. Cần quyết định dựa trên contract chứ không đổi mọi pattern thành `#` chỉ để “chữa lỗi”.

### 12.3. Nhầm direct với topic

Binding `order.*` trên **direct exchange** chỉ là một chuỗi exact-match, không khớp `order.created`. Kiểm tra type của exchange trong Management UI trước khi sửa pattern.

### 12.4. Sai virtual host hoặc quyền

Exchange/binding/queue ở vhost `/team-a` sẽ không mặc nhiên xuất hiện trong vhost `/team-b`. Publisher đăng nhập đúng broker nhưng dùng sai vhost có thể thấy topology khác và không route được.

Mặt khác, user có thể thiếu quyền publish, bind hoặc consume. Phân biệt lỗi quyền `ACCESS_REFUSED` với tình huống hợp lệ nhưng không có binding khớp.

### 12.5. Queue đang bị consumer lấy ngay

Queue đích có thể đã nhận nhưng message `Ready` trở về 0 rất nhanh do consumer xử lý/ACK. Hãy xem số consumer, tốc độ deliveries/acks, `Unacked` và log ứng dụng. Không kết luận “routing key không khớp” chỉ vì không thấy message đang chờ.

### 12.6. TTL, max-length, dead-letter hoặc queue không còn tồn tại

Message có thể đến queue rồi bị hết hạn TTL, bị drop-head/reject theo queue length policy, hoặc bị NACK và dead-letter. Queue exclusive/auto-delete cũng có thể biến mất theo vòng đời consumer/connection. Khi kiểm tra routing, hãy xác minh **tồn tại queue, binding, chính sách và consumer** tại thời điểm publish.

## 13. Binding là topology: cần quản lý thay đổi rõ ràng

Routing key là một phần của hợp đồng giữa producer và subscriber. Đổi key có thể làm một nhóm subscriber ngừng nhận sự kiện.

### 13.1. Thiết kế quy ước routing key

Ví dụ:

~~~text
<domain>.<component>.<event>

order.payment.authorized
order.payment.failed
order.shipping.created
inventory.stock.changed
~~~

Lợi ích:

- Mỗi đoạn có ý nghĩa ổn định.
- Binding topic dễ đọc và dự đoán.
- Thêm event mới có thể giữ tương thích với các consumer quan tâm theo miền.
- Giám sát theo loại message và các queue đã chọn thuận tiện.

Hãy thống nhất chữ thường, dấu chấm và độ sâu, tránh nhúng PII/secret vào routing key. AMQP 0-9-1 giới hạn routing key trong **255 byte**. Đổi `order.payment.failed` thành `order.payment.gateway.failed` không phải thay đổi vô hại nếu consumer đang dùng binding `order.payment.*`.

### 13.2. Ai được quyền sửa binding?

Trong hệ thống lớn, subscriber thường sở hữu **queue và binding** của mình, còn platform team kiểm soát quy tắc exchange/vhost. Nhưng cách chia quyền có thể khác theo tổ chức. Điều cần giữ là:

- Có mô tả contract chính thức.
- Topology được quản lý qua ứng dụng cấu hình nhất quán hoặc IaC.
- Hạn chế tạo/bỏ binding tùy tiện trên production.
- Kiểm tra tác động khi thay pattern hoặc đổi tên routing key.
- Giữ quyền tối thiểu với các operation configure/write/read.

Một binding mới `#` có thể làm queue nhận toàn bộ lưu lượng của exchange, gây backlog và lộ dữ liệu không cần thiết cho subscriber. **Binding không phải cơ chế xác thực hay phân quyền dữ liệu theo tenant.**

### 13.3. Exchange-to-exchange binding

RabbitMQ còn hỗ trợ **exchange-to-exchange bindings**. Khi đó routing có thể đi qua nhiều exchange trước khi tới queue. Dù topology phức tạp hơn, nguyên tắc cơ bản vẫn là: publisher gửi routing key **tại lần publish**, còn các binding trong graph định nghĩa các tuyến có thể nhận.

Không nên giả định chỉ có một binding thẳng từ exchange tới queue khi phân tích hệ thống production; hãy xem toàn bộ graph topology.

## 14. Dead-letter routing key và retry có thể tạo lần route mới

Khi consumer NACK/reject message với `requeue=false`, message có thể được dead-letter sang **dead-letter exchange (DLX)** nếu queue đã cấu hình. DLX xử lý việc định tuyến **như một exchange**, với routing key dùng cho lần dead-letter.

Ví dụ:

~~~text
Publisher:
  exchange = orders.commands
  routingKey = order.reserve

Work queue:
  orders.reserve.work
  DLX = orders.dead-letter
  dead-letter routing key = order.reserve.failed

Dead-letter exchange (topic):
  orders.dead-letter --[order.#.failed]--> orders.errors
~~~

Ở bước đầu publisher gửi key `order.reserve`. Khi dead-letter, cấu hình `x-dead-letter-routing-key`/policy tương ứng có thể **đặt routing key khác** cho lần republish nội bộ sang DLX. Nếu không có override, broker thường dùng routing key gốc theo cơ chế dead-letter.

**Không nhầm hai giai đoạn:** Routing key của **lần publish ban đầu** và routing key được dùng **khi dead-letter** có thể khác. Bind DLQ phải dựa trên key thực sự đi vào DLX, không dựa trên giả định rằng mọi message lỗi đều có hậu tố `failed`.

### 14.1. Retry queue và TTL

Một mô hình retry dùng queue delay với TTL và DLX để đưa message quay lại work exchange. Trên từng chặng, binding key phải khớp routing key được dùng ở chặng đó. Nếu chuyển sang exchange mới nhưng giữ sai routing key, message có thể không trở lại work queue.

Phải có giới hạn retry, backoff và xử lý DLQ để tránh vòng lặp vô hạn. Publisher confirms và consumer ACK vẫn là cơ chế tin cậy riêng; không phải nhiệm vụ của binding key.

### 14.2. Quorum queue và giới hạn tải

Topic/direct exchange quyết định **queue đích**, không phụ thuộc queue đó là classic hay quorum. Quorum queue có cơ chế nhân bản, chi phí ghi/đọc và giới hạn riêng. Một binding quá rộng kéo nhiều message vào quorum queue không cần thiết có thể tăng replication traffic, disk I/O và confirm latency.

Nếu một message được route đến ba queue, broker phải duy trì các bản phân phối logic của ba queue. Không nên lấy “một lần publish” làm căn cứ cho rằng toàn hệ thống chỉ có chi phí của một bản dữ liệu.

## 15. Quan sát topology và kiểm chứng bằng Management UI/CLI

### 15.1. Management UI

Nếu RabbitMQ Management Plugin chạy ở `http://localhost:15672`:

1. Vào **Exchanges**, xem tên và **type** của exchange bạn định publish.
2. Mở chi tiết exchange, xem các binding đến queue hoặc exchange khác.
3. Vào **Queues and Streams**, kiểm tra queue đích thực sự tồn tại.
4. Publish một message thử với routing key cụ thể tại exchange.
5. Quan sát `Ready`, `Unacked`, consumer count ở các queue và/hoặc dùng **Get messages**.
6. Kiểm tra cả những queue **không** nên nhận message — đây là bước quan trọng để phát hiện binding quá rộng.

Với message có ý nghĩa nghiệp vụ, không dùng **Get messages với auto-ack** tùy tiện trên production; thao tác này có thể làm message bị loại khỏi queue mà không qua consumer thực.

### 15.2. RabbitMQ CLI

Nếu broker chạy bằng Docker Compose với service `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_exchanges name type durable
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
~~~

Kết quả phụ thuộc vhost được chọn; hãy chọn đúng vhost nếu ứng dụng không dùng `/`. Một số tên field/lệnh có thể thay đổi theo phiên bản; xem trợ giúp của `rabbitmqctl` khi cần.

### 15.3. Log có cấu trúc tại publisher và consumer

Publisher nên log **metadata cần thiết**, không log toàn bộ payload:

~~~text
eventId=evt-382
exchange=commerce.events
routingKey=order.payment.failed
messageId=msg-129
correlationId=req-12
publisher=order-service
~~~

Consumer có thể log:

~~~text
queue=finance.payments
receivedExchange=commerce.events
receivedRoutingKey=order.payment.failed
deliveryTag=51
redelivered=false
consumer=finance-worker-2
~~~

**Không có trường “binding đã khớp” mặc định trong delivery envelope.** Nếu cần biết “tại sao message đến queue này”, xem graph binding tại thời điểm nhận hoặc suy luận theo topology/version tương ứng. Các key/correlation ID hỗ trợ trace nhưng không thay thế authentication/authorization.

## 16. Các hiểu nhầm phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Publisher gửi binding key.” | Publisher gửi **routing key**; binding key được khai báo trên topology |
| “Routing key phải bằng tên queue.” | Chỉ trong trường hợp **default exchange** điều này là cách route trực tiếp tới queue |
| “Một routing key chỉ vào một queue.” | Một routing key có thể khớp **nhiều binding** và vào nhiều queue |
| “Một queue có hai binding khớp thì nhận hai bản.” | Một lần publish chỉ tạo **một bản logic** vào cùng queue |
| “Direct exchange hiểu `order.*` như wildcard.” | Direct so khớp **chính xác**; wildcard thuộc topic |
| “Fanout lọc theo binding key.” | Fanout bỏ qua routing/binding key khi quyết định đích |
| “Topic dựa vào body JSON để routing.” | Topic dùng **routing key** và binding pattern |
| “Headers exchange dùng routing key.” | Headers exchange dựa vào **headers và binding arguments** |
| “Publisher confirm ACK chứng minh đã có consumer ACK.” | Đây là **hai kiểu xác nhận khác nhau** |
| “Không thấy Ready thì binding sai.” | Có thể consumer đã lấy, TTL/DLX/overflow đã tác động |
| “Đặt key `*.failed` ở publisher sẽ gửi mọi lỗi.” | Wildcard là cú pháp **binding pattern**, không phải yêu cầu broadcast tại publisher |
| “Đổi routing key chỉ là đổi tên cho đẹp.” | Có thể làm mất tương thích với binding và subscriber |
| “Đổi binding không ảnh hưởng hiệu năng.” | Binding rộng hơn có thể tăng fanout, backlog, disk/network và replication |

## 17. Bài tập thực hành: dự đoán trước, chạy sau

### 17.1. Tình huống

Bạn có topic exchange `lab.routing.events` với bốn binding:

~~~text
Q_A <- order.*
Q_B <- order.#.failed
Q_C <- *.created
Q_D <- #
~~~

Hãy dự đoán các queue nhận mỗi routing key dưới đây:

| Routing key | Q_A | Q_B | Q_C | Q_D |
| --- | :---: | :---: | :---: | :---: |
| `order.created` | ? | ? | ? | ? |
| `order.failed` | ? | ? | ? | ? |
| `order.payment.failed` | ? | ? | ? | ? |
| `inventory.created` | ? | ? | ? | ? |
| `order.payment.created` | ? | ? | ? | ? |

**Đáp án:**

| Routing key | Q_A | Q_B | Q_C | Q_D |
| --- | :---: | :---: | :---: | :---: |
| `order.created` | ✅ | ❌ | ✅ | ✅ |
| `order.failed` | ✅ | ✅ | ❌ | ✅ |
| `order.payment.failed` | ❌ | ✅ | ❌ | ✅ |
| `inventory.created` | ❌ | ❌ | ✅ | ✅ |
| `order.payment.created` | ❌ | ❌ | ❌ | ✅ |

Giải thích: `order.*` có đúng hai đoạn; `order.#.failed` khớp cả `order.failed` vì `#` có thể khớp 0 đoạn; `*.created` khớp đúng hai đoạn; `#` khớp mọi routing key.

### 17.2. Quy trình làm lab

1. Khởi chạy RabbitMQ lab bằng Docker/Compose, không tác động broker production.
2. Tạo topic exchange `lab.routing.events`.
3. Tạo bốn queue riêng (ví dụ `lab.route.A` đến `lab.route.D`), bind theo bảng.
4. Publish mỗi key một message có body chứa chính routing key.
5. Quan sát số message **Ready** ở từng queue khi chưa có consumer.
6. Thử thêm một binding khác cùng khớp vào **Q_A** rồi publish lại; xác minh Q_A không có thêm bản trùng chỉ vì hai binding.
7. Thử publish `unknown.event` với `mandatory=true` trong topology **không có binding `#`** để quan sát return (giữ `#` sẽ khiến mọi key được route).
8. Thử đổi exchange sang direct trong **một exchange lab khác**; xem `order.*` còn match `order.created` không.
9. Ghi lại kết quả; giải thích chênh lệch với dự đoán nếu có consumer, TTL, queue overflow hoặc DLX.

### 17.3. Báo cáo kết quả

| Publish exchange | Routing key | Binding key | Queue được dự đoán | Queue thực tế |
| --- | --- | --- | --- | --- |
| `lab.routing.events` | `order.created` | `order.*` | Q_A | … |
| `lab.routing.events` | `order.payment.failed` | `order.#.failed` | Q_B | … |
| `lab.routing.events` | `inventory.created` | `*.created` | Q_C | … |
| `lab.routing.events` | `order.payment.created` | `#` | Q_D | … |

Không ghi dữ liệu thật, số tài khoản hay secret vào payload khi dùng Management UI để thử nghiệm.

## 18. Câu hỏi tự kiểm tra và checklist

### 18.1. Câu hỏi

1. Routing key được truyền ở thao tác AMQP nào, còn binding key được truyền ở thao tác nào?
2. Nếu hai queue khác nhau bind cùng `payment.failed` trên direct exchange, một lần publish tạo bao nhiêu bản phân phối logic?
3. Vì sao `order.*` có thể match ở topic nhưng không match `order.created` trên direct exchange?
4. Với `order.#`, routing key chỉ có `order` có khớp không?
5. Thêm một binding khác cùng khớp vào **cùng queue** có tạo thêm message trùng không?
6. Tại sao consumer chỉ cần `queues="finance.payments"` chứ không cần truyền `order.payment.*`?
7. Khi nào routing key bằng tên queue sẽ đưa message đến queue mà không cần tự khai báo binding?
8. Có thể kết luận từ publisher confirm ACK rằng message đã được route và consumer đã xử lý chưa?
9. Khi dead-letter, routing key có thể thay đổi theo cấu hình nào?
10. Những rủi ro bảo mật và hiệu năng xuất hiện khi bind queue bằng `#` trên exchange dùng chung?
11. Khi không thấy message Ready, bạn sẽ kiểm tra vhost, loại exchange, binding, consumer, TTL/DLX theo thứ tự nào?
12. Tại sao đổi naming convention của publisher cần phối hợp với subscriber?

### 18.2. Checklist trước production

- [ ] Đã định nghĩa naming contract của **exchange name** và **routing key**.
- [ ] Xác định **chủ sở hữu** từng queue/binding; khai báo topology có kiểm soát.
- [ ] Đã thử cả trường hợp binding **khớp** và **không khớp**.
- [ ] Đã kiểm tra direct/topic/fanout/headers đúng thuật toán mong muốn.
- [ ] Đã đánh giá ảnh hưởng khi một publish route vào nhiều queue, đặc biệt quorum queues.
- [ ] Có chính sách xử lý **unroutable** khi nghiệp vụ yêu cầu.
- [ ] Có publisher confirms, consumer ACK/NACK, retry và DLQ có giới hạn.
- [ ] Có idempotency ở consumer hoặc tầng nghiệp vụ khi retry/redelivery.
- [ ] Theo dõi queue ready/unacked, backlog bytes, publish/ack rate và lỗi channel.
- [ ] Không dùng routing key/binding key làm phương tiện xác thực hoặc che giấu dữ liệu.
- [ ] Khi đổi routing key/binding, đã kiểm thử tương thích và quy trình rollout.

## 19. Tổng kết

**Routing key** là giá trị publisher chọn **trong mỗi lần publish**. **Binding key** là điều kiện được khai báo trong **topology** để kết nối exchange với queue hoặc exchange khác. Exchange sử dụng chúng theo thuật toán của **loại exchange**:

- **Direct:** binding key phải bằng routing key.
- **Topic:** routing key cụ thể được so khớp với binding pattern có `*`, `#`.
- **Fanout:** bỏ qua routing key để gửi tới mọi queue được bind.
- **Headers:** so khớp header theo binding arguments.
- **Default exchange:** một direct exchange đặc biệt dùng **tên queue** làm binding key mặc định.

Một lần publish có thể đi đến **nhiều queue**; consumer đọc message **từ queue**, không từ một binding. Nếu không có queue nào khớp, publisher phải có chính sách xử lý unroutable khi nghiệp vụ yêu cầu. Publisher confirms, consumer acknowledgements, retry, dead-letter, quorum replication và bảo mật là những lớp trách nhiệm riêng, không thể thay thế bằng việc chọn routing key “đúng”.

### Tài liệu tham khảo

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Tutorial 4: Routing (Java)](https://www.rabbitmq.com/tutorials/tutorial-four-java)
- [RabbitMQ — Tutorial 5: Topics (Java)](https://www.rabbitmq.com/tutorials/tutorial-five-java)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [Spring AMQP — Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Reference Documentation](https://docs.spring.io/spring-amqp/reference/)
