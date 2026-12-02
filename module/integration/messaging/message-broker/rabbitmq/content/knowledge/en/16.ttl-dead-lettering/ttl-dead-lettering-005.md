# Dead letter routing key và đường đi tới queue xử lý lỗi

Trong RabbitMQ, một message không phải lúc nào cũng được consumer xử lý thành công. Message có thể bị từ chối, hết **time-to-live (TTL)** trong queue hoặc bị loại do giới hạn tải. Khi queue được cấu hình **dead-letter exchange (DLX)**, RabbitMQ có thể **publish lại message** tới một exchange khác thay vì loại bỏ trực tiếp. Exchange ấy định tuyến message theo **routing key** tới một hay nhiều queue chuyên dùng cho xử lý lỗi.

Một cấu hình sai nhỏ cũng có thể khiến luồng xử lý lỗi hỏng: source queue đã đặt `x-dead-letter-exchange`, nhưng **dead-letter routing key không khớp binding của queue xử lý lỗi**; hoặc DLX chưa tồn tại, DLQ bị xóa, queue đích không sẵn sàng. Khi ấy, message có thể **không được giữ ở DLQ**, dù publisher trước đó đã nhận confirm ACK cho lần publish ban đầu.

Bài thuộc chương **TTL và dead lettering** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: xây dựng hệ thống nhắn tin bất đồng bộ qua exchange–queue–binding–routing, Java client hoặc Spring AMQP, cùng publisher confirms, consumer acknowledgements, retry, quorum queue, giới hạn tải, bảo mật và vận hành cluster.

> **Quy tắc chính:** Dead-lettering là **một lần định tuyến lại qua exchange**. `x-dead-letter-exchange` chọn **exchange đích**; `x-dead-letter-routing-key` (nếu có) chỉ định **routing key dùng khi dead-letter**; **binding của DLX tới DLQ** mới quyết định message có vào queue xử lý lỗi hay không. Bật DLX **không tự tạo DLQ**, không bảo đảm lưu được mọi message lỗi và không đồng nghĩa retry an toàn.

## 1. Ba lớp trên đường đi: source queue → DLX → DLQ

Ví dụ dịch vụ Đơn hàng phát sự kiện `order.created` tới queue xử lý chính `orders.work`. Consumer nhận message nhưng phát hiện payload không thể xử lý và gọi `basicReject(tag, false)`.

```mermaid
flowchart LR
    P["Orders publisher"] -->|"basic.publish key=order.created"| X["Exchange orders.events<br/>direct"]
    X -->|"binding: order.created"| Q["Queue orders.work<br/>source queue"]
    Q -->|"Reject requeue=false / TTL / maxlen ..."| DX["Dead-letter exchange<br/>orders.dlx (direct)"]
    DX -->|"routing key=orders.failed<br/>binding: orders.failed"| DQ["Queue orders.failed<br/>dead-letter queue"]
    DQ --> H["Error handler / triage / re-drive"]
```

**Ở tuyến chính:** publisher đặt `routingKey=order.created`, exchange `orders.events` đối chiếu binding và đưa message vào `orders.work`.

**Ở tuyến dead-letter:** chính **source queue `orders.work`** áp dụng cấu hình dead-letter:

```text
dead-letter-exchange:      orders.dlx
dead-letter-routing-key: orders.failed
```

Khi một điều kiện dead-letter xảy ra, RabbitMQ publish lại message tới exchange `orders.dlx` với routing key `orders.failed`. Vì DLX là **direct exchange**, DLQ `orders.failed` chỉ nhận message nếu tồn tại binding phù hợp, ví dụ:

```text
source exchange: orders.dlx
destination queue: orders.failed
binding key:       orders.failed
```

**Kết luận:** tên của queue đích và routing key **có thể trùng nhau vì cách đặt tên**, nhưng đây là hai đối tượng khác nhau. Không có quy tắc RabbitMQ nào nói `x-dead-letter-routing-key` tự động được hiểu là tên queue, trừ trường hợp đặc biệt dùng **default exchange**.

### Bốn thực thể có trách nhiệm riêng

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Source queue | `orders.work` | Giữ delivery chính; xác định điều kiện và cấu hình dead-letter áp dụng |
| Dead-letter exchange (DLX) | `orders.dlx` | **Định tuyến lại** message đã dead-letter |
| Dead-letter routing key | `orders.failed` | Giá trị broker dùng để route message qua DLX khi đã cấu hình |
| Dead-letter queue (DLQ) | `orders.failed` | Lưu message lỗi đã route tới nó; có consumer/retention/quy trình riêng |

**DLX là exchange, DLQ là queue.** Exchange thông thường không lưu backlog chờ xử lý. Chỉ khai báo DLX mà không có DLQ/binding hợp lệ **không hoàn thành đường đi xử lý lỗi**.

## 2. Điều kiện nào khiến message trở thành dead letter?

RabbitMQ có thể dead-letter một message khi source queue có DLX và xảy ra một trong những điều kiện được hỗ trợ:

| Điều kiện | Ví dụ | Dead-letter reason thường thấy | Lưu ý |
| --- | --- | --- | --- |
| Consumer từ chối không requeue | `basicReject(tag, false)` hoặc `basicNack(tag, false, false)` | `rejected` | Không áp dụng khi `requeue=true` |
| Message hết TTL | Per-message TTL hoặc TTL của source queue | `expired` | Không bảo đảm sẽ thấy message chuyển ngay tại đúng thời điểm đồng hồ đạt TTL |
| Queue vượt giới hạn dung lượng | Chính sách `max-length`/overflow thích hợp | `maxlen` | Hành vi cụ thể phụ thuộc queue type và overflow policy |
| Quorum queue vượt delivery limit | Message bị giao lại nhiều lần và chạm giới hạn theo cấu hình | `delivery_limit` | Liên quan semantics quorum queue/version |

Ngoài các điều kiện trên, không phải mọi exception trong code consumer đều tự dead-letter. Ví dụ một listener throw nhưng container cấu hình **requeue vô hạn**, message có thể quay lại source queue mãi thay vì tới DLQ.

### 2.1. Reject/NACK khác nhau ở `requeue`

```java
channel.basicReject(deliveryTag, false);
// từ chối một delivery; nếu có DLX phù hợp, có thể dead-letter

channel.basicNack(deliveryTag, false, false);
// từ chối một delivery; nếu có DLX phù hợp, có thể dead-letter

channel.basicNack(deliveryTag, false, true);
// yêu cầu requeue về queue hiện tại, KHÔNG phải yêu cầu gửi tới DLX
```

`basicReject` không có đối số `multiple`. `basicNack` có thể từ chối nhiều outstanding deliveries nếu `multiple=true`, cần cực kỳ thận trọng khi xử lý song song. `deliveryTag` chỉ hợp lệ trên **consuming channel** đã nhận delivery ấy; ACK/NACK trùng hoặc sai channel có thể dẫn tới `406 PRECONDITION_FAILED`.

### 2.2. TTL: message hết hạn trong source queue

Nếu queue có `message-ttl`, message không được consumer lấy trước khi hết hạn có thể bị dead-letter. Khi source queue đã có DLX, RabbitMQ thực hiện publish nội bộ sang DLX theo cấu hình.

```text
orders.work:
  message-ttl = 60000 ms
  dead-letter-exchange = orders.dlx
  dead-letter-routing-key = orders.failed

Message chờ quá TTL theo semantics queue
       ↓
Dead-letter tới orders.dlx, key=orders.failed
       ↓
Binding khớp → queue orders.failed
```

Không nhầm **message TTL** với **queue expiration** (`x-expires`): queue bị xóa do hết thời gian không sử dụng **không phải một cam kết dead-letter toàn bộ message của queue**. Cũng không nhầm TTL với thời gian timeout của HTTP request, RabbitMQ consumer ACK timeout hay deadline nghiệp vụ.

### 2.3. Thời gian chết và thời gian quan sát không luôn trùng nhau

Việc loại bỏ/dead-letter message hết TTL có thể bị ảnh hưởng bởi vị trí của message trong queue, queue type và thời điểm broker kiểm tra expiration. Vì vậy, **không dùng TTL queue như một scheduler chính xác đến từng mili giây**. Nếu cần delay chính xác hơn hoặc nhiều lịch khác nhau, đánh giá thêm scheduler/delayed delivery phù hợp và kiểm thử theo phiên bản broker.

### 2.4. Quorum delivery limit là một đường dead-letter khác

Quorum queue có thể giới hạn số lần giao lại không thành công. Khi vượt giới hạn, message có thể bị dead-letter với reason `delivery_limit` nếu DLX được cấu hình. Điều này **không có nghĩa mọi message bị NACK đều đi ngay vào DLQ**: `requeue=true`, delivery count, leader recovery và chính sách giới hạn cần được xem cùng nhau.

## 3. `x-dead-letter-exchange`: chỉ định exchange, không chỉ định queue

Source queue cần biết tên exchange RabbitMQ sẽ sử dụng khi một message phải dead-letter:

```text
x-dead-letter-exchange = orders.dlx
```

Exchange `orders.dlx` cần tồn tại và có type/bindings phù hợp **vào thời điểm broker thực hiện dead-lettering**. Nếu DLX không tồn tại hoặc không có đường tới queue nào, message có thể không được đưa tới nơi xử lý lỗi mong muốn; không được giả định broker tự tạo exchange hoặc tự giữ message vô thời hạn để chờ DLX xuất hiện.

### 3.1. Khai báo DLX như một exchange bình thường

```java
channel.exchangeDeclare(
        "orders.dlx",
        com.rabbitmq.client.BuiltinExchangeType.DIRECT,
        true); // durable exchange
```

**Durable exchange** là độ bền **định nghĩa exchange** qua restart, không có nghĩa exchange giữ message đang chờ. Để giữ message lỗi qua broker restart phù hợp, DLQ cũng cần độ bền/type thích hợp và message retention được thiết kế rõ ràng.

### 3.2. Có thể dùng nhiều loại exchange làm DLX

| DLX type | Dead-letter routing key tác động thế nào? | Trường hợp phù hợp |
| --- | --- | --- |
| `direct` | Binding key phải **bằng** routing key | Một hoặc vài tuyến lỗi định danh rõ |
| `topic` | So khớp `*`/`#` với routing key | Phân nhóm lỗi theo domain hoặc workload |
| `fanout` | Không dùng routing key để chọn đích theo cách direct/topic | Fanout dead letters tới các queue đã bind |
| `headers` | So khớp binding headers theo semantics | Trường hợp có hợp đồng headers rõ ràng |

Nếu mục tiêu là **một DLQ cụ thể cho một source queue**, `direct` với một routing key ổn định thường dễ kiểm toán. Nếu muốn phân loại theo domain, `topic` có thể hữu ích nhưng cần test đầy đủ pattern để tránh dead letters đến nhiều queue ngoài ý muốn.

### 3.3. `DLX` không phải tính năng dành riêng cho retry

Sự kiện lỗi có thể được **đưa vào DLQ để triage thủ công**, không phải gửi trở lại queue chính. Retry cần một **quyết định riêng**: lỗi có khắc phục được không, số lần thử tối đa, backoff, độ ưu tiên, thứ tự theo key và hành vi khi DLQ đầy.

## 4. `x-dead-letter-routing-key`: thay đổi routing key ở lần dead-letter

Source queue có thể chỉ định routing key cho lần dead-letter:

```text
x-dead-letter-exchange    = orders.dlx
x-dead-letter-routing-key = orders.failed
```

Khi có `x-dead-letter-routing-key`, RabbitMQ dùng **giá trị này** để định tuyến message qua DLX thay vì giữ các routing keys ban đầu theo hành vi mặc định. Đây là cấu hình của **queue nguồn**, không phải thuộc tính publisher bắt buộc cung cấp.

### 4.1. Ví dụ đổi key

```text
Publisher:
  exchange   = orders.events
  routingKey = order.created

Source queue orders.work:
  DLX        = orders.dlx
  DLRK       = orders.failed

DLX orders.dlx (direct):
  binding key = orders.failed
  destination = orders.failed [queue]
```

Message vào queue chính theo `order.created` rồi **dead-letter với key `orders.failed`**. Không cần đặt `order.created` làm binding của DLQ trong mô hình này.

### 4.2. Khi KHÔNG cấu hình dead-letter routing key

Nếu source queue chỉ định DLX nhưng **không** chỉ định `dead-letter-routing-key`, RabbitMQ sẽ sử dụng **routing key hoặc các routing keys ban đầu** của message khi dead-letter, theo semantics áp dụng:

```text
Publisher routingKey=order.created
orders.work: DLX=orders.dlx, KHÔNG có dead-letter-routing-key
orders.dlx: direct exchange

Muốn vào DLQ:
  orders.dlx binding key = order.created
```

Nếu chỉ bind `orders.dlx → orders.failed` bằng key `orders.failed` trong khi message dead-letter giữ key `order.created`, **không có binding khớp**, nên message không tới DLQ như mong đợi.

Đối với trường hợp một message có nhiều routing keys hoặc sử dụng `CC`/exchange topology phức tạp, RabbitMQ có thể lưu và sử dụng **tập routing keys ban đầu** theo semantics của nó. Đừng xây tính đúng đắn dựa vào giả định chỉ có đúng một routing key nếu publisher/topology có khả năng sử dụng nhiều keys; thử nghiệm trên broker version thực tế.

### 4.3. Hai cấu hình nhìn giống nhau nhưng kết quả khác nhau

| Source DLX | Source DLRK | DLX direct binding | Publisher routing key | Kết quả khi dead-letter |
| --- | --- | --- | --- | --- |
| `orders.dlx` | `orders.failed` | `orders.failed` → DLQ | `order.created` | **Route tới DLQ** |
| `orders.dlx` | *không đặt* | `orders.failed` → DLQ | `order.created` | **Không khớp binding** |
| `orders.dlx` | *không đặt* | `order.created` → DLQ | `order.created` | **Route tới DLQ** |
| `orders.dlx` | `orders.fail` | `orders.failed` → DLQ | `order.created` | **Không khớp binding** |
| *không đặt DLX* | `orders.failed` | Có DLX/DLQ ở nơi khác | `order.created` | **Không có tuyến dead-letter được chỉ định** |

**Điểm dễ sai:** dead-letter routing key chỉ có tác dụng **khi đã có DLX được cấu hình**. Nó không phải một chỉ thị chuyển message trực tiếp vào queue có tên trùng key.

## 5. Source queue và DLQ cần thuộc topology hoàn chỉnh

Một bài kiểm tra topology tối thiểu phải xác minh **cả tuyến chính và tuyến xử lý lỗi**:

```mermaid
flowchart TB
    X["orders.events<br/>direct"] -->|"order.created"| Q["orders.work"]
    Q -->|"DLX=orders.dlx<br/>DLRK=orders.failed"| DX["orders.dlx<br/>direct"]
    DX -->|"binding orders.failed"| DQ["orders.failed<br/>durable DLQ"]
    DQ --> T["Triage/monitoring<br/>hoặc re-drive có kiểm soát"]
```

| Thực thể | Bắt buộc kiểm tra | Ví dụ |
| --- | --- | --- |
| Exchange chính | Tồn tại, type, durability, quyền publish | `orders.events` / direct |
| Source queue | Tồn tại, type, TTL/overflow/consumer, DLX/DLRK | `orders.work` |
| Binding chính | Routing key source hợp lệ | `order.created` |
| Dead-letter exchange | Tồn tại khi dead-letter, type, durability, quyền | `orders.dlx` / direct |
| Dead-letter routing key | Khớp điều kiện định tuyến DLX | `orders.failed` |
| Binding DLQ | Nối đúng DLX và queue đích | `orders.failed` → `orders.failed` |
| Dead-letter queue | Tồn tại, durable/type, retention/consumers | `orders.failed` |
| Xử lý lỗi | Có owner, quy trình triage/retry, giới hạn dữ liệu | Error processor |

**Cùng vhost:** exchange, source queue và DLQ trong ví dụ nằm trong cùng **RabbitMQ virtual host**. Không được viết `dead-letter-exchange` là URL hoặc tên exchange ở vhost khác rồi mong RabbitMQ tự chuyển vhost; muốn chuyển dữ liệu xuyên vhost cần cơ chế/ứng dụng chủ động riêng.

## 6. Cấu hình DLX/DLRK bằng policy hay `x-arguments`?

RabbitMQ cho phép cấu hình dead-letter exchange/routing key qua **policy** hoặc các **optional arguments của queue**. Về vận hành, **policy thường được ưu tiên** vì có thể thay đổi cấu hình mà không cần xóa/redeclare queue chứa backlog.

### 6.1. Cấu hình bằng policy (khuyến nghị khi platform quản lý topology)

Ví dụ với vhost `/rabbitmq-lab`, chỉ áp dụng cho queue tên chính xác `orders.work`:

```bash
rabbitmqctl set_policy -p /rabbitmq-lab ORDERS_DLX '^orders\.work$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"orders.failed"}' \
  --apply-to queues
```

Sau đó kiểm tra:

```bash
rabbitmqctl list_policies -p /rabbitmq-lab
rabbitmqctl list_queues -p /rabbitmq-lab \
  name arguments policy effective_policy_definition
```

Tùy phiên bản RabbitMQ, tên trường CLI hoặc hiển thị policy có thể thay đổi; có thể dùng Management UI/API để kiểm tra cấu hình hiệu lực. Dấu `\` ở cuối dòng trong ví dụ là cú pháp shell POSIX; trên PowerShell hãy đặt lệnh trên một dòng và điều chỉnh cách quote JSON cho shell tương ứng.

**Phân biệt hai lớp dữ liệu cấu hình:**

- `x-dead-letter-exchange` và `x-dead-letter-routing-key`: **queue arguments** dùng ở AMQP declaration.
- `dead-letter-exchange` và `dead-letter-routing-key`: **keys trong RabbitMQ policy definition**.

Không đem nguyên một object JSON policy có tên key không có `x-` đặt vào `queueDeclare(args)` rồi mặc định broker hiểu như nhau.

### 6.2. Cấu hình trực tiếp bằng queue arguments

```java
Map<String, Object> arguments = Map.of(
        "x-dead-letter-exchange", "orders.dlx",
        "x-dead-letter-routing-key", "orders.failed");

channel.queueDeclare(
        "orders.work",
        true, false, false,
        arguments);
```

Ví dụ trên hợp lệ khi ứng dụng **sở hữu hoàn toàn** queue từ đầu và deployment kiểm soát nhất quán. Tuy nhiên, các queue arguments được khai báo cứng có thể **không thay đổi được bằng cách redeclare cùng tên** với giá trị khác. RabbitMQ có thể trả `406 PRECONDITION_FAILED` do declaration không tương đương.

### 6.3. Độ ưu tiên cấu hình và thay đổi sau deploy

| Cơ chế | Ưu điểm | Hạn chế |
| --- | --- | --- |
| **Policy** | Có thể đổi cấu hình áp dụng cho queue phù hợp mà không redeclare queue | Cần quyền quản trị policy, chọn pattern chính xác và kiểm tra hiệu lực |
| **Hardcoded queue arguments** | Cấu hình đi sát code/IaC declaration, dễ thấy trong bài demo | Khó đổi trên queue đã tồn tại; có thể xung đột khi nhiều service cùng declare |
| **Operator policy** | Platform đặt giới hạn/điều kiện an toàn ở tầng vận hành | Có semantics ưu tiên riêng; phải xem cấu hình hiệu lực, không tự coi override tùy ý |

**Cảnh báo precedence:** đối với một khóa có cấu hình cả trong client-provided `x-arguments` và user policy, **giá trị argument do client khai báo thường được ưu tiên**. Vì vậy tạo policy mới có thể **không đổi** DLX/DLRK thực tế của queue vốn đã khai báo cứng. Kiểm tra **effective arguments/policy** trên queue, không chỉ xem lệnh `set_policy` báo thành công.

Đối với operator policies, các quy tắc ưu tiên/phối hợp phụ thuộc loại thiết lập và phiên bản. Không dùng giả định “mọi policy đều override mọi argument”.

### 6.4. Thứ tự triển khai topology

Một thứ tự dễ kiểm soát:

1. Tạo durable **DLX** `orders.dlx`.
2. Tạo durable **DLQ** `orders.failed`.
3. Bind `orders.failed` vào `orders.dlx` với key `orders.failed`.
4. Tạo exchange chính và source queue/binding.
5. Áp policy DLX/DLRK cho source queue, **hoặc** khai báo source queue với `x-arguments` đúng nếu dùng cách đó.
6. Kiểm tra cấu hình hiệu lực rồi thử **một message giả được reject**.

Thứ tự trên giúp tránh cửa sổ source queue đã dead-letter message nhưng DLX/queue đích chưa được khai báo. Nếu vì yêu cầu hạ tầng phải tạo source trước, cần một kế hoạch bảo vệ message lỗi phát sinh trong lúc topology chưa đầy đủ.

## 7. Java client: khai báo topology hoàn chỉnh và thử dead-letter

Ví dụ dùng **RabbitMQ Java client** với một **direct exchange chính**, một source queue, DLX, DLQ và các bindings tương ứng. Chỉ chạy trong vhost **development/test** do bạn sở hữu.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

public class DeadLetterRouteLab {
    private static final String MAIN_EXCHANGE = "orders.events";
    private static final String WORK_QUEUE = "orders.work";
    private static final String MAIN_KEY = "order.created";
    private static final String DLX = "orders.dlx";
    private static final String DLQ = "orders.failed";
    private static final String DEAD_KEY = "orders.failed";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/rabbitmq-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection =
                     factory.newConnection("orders-dlx-lab-publisher");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    MAIN_EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(DLX, BuiltinExchangeType.DIRECT, true);

            // Queue xử lý lỗi được tạo và bind trước.
            channel.queueDeclare(DLQ, true, false, false, null);
            channel.queueBind(DLQ, DLX, DEAD_KEY);

            // LAB: dùng queue arguments. Production thường dùng policy.
            Map<String, Object> arguments = Map.of(
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", DEAD_KEY);

            channel.queueDeclare(
                    WORK_QUEUE, true, false, false, arguments);
            channel.queueBind(WORK_QUEUE, MAIN_EXCHANGE, MAIN_KEY);

            String eventId = UUID.randomUUID().toString();
            String json = "{\"eventId\":\"" + eventId
                    + "\",\"type\":\"ORDER_CREATED\"}";
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .build();

            channel.confirmSelect();
            channel.basicPublish(
                    MAIN_EXCHANGE, MAIN_KEY, true,
                    props, json.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(10_000);

            System.out.println(
                    "Broker confirmed initial publish: " + eventId);
        }
    }
}
```

Sau khi chạy, message **ở source queue `orders.work`**, chưa tự đi DLQ vì nó chưa bị reject/hết TTL/vượt giới hạn. Đó là điểm cần ghi nhớ: `x-dead-letter-exchange` **không tự động chuyển mọi message mới publish** sang DLQ.

**Yêu cầu chạy:** vhost `/rabbitmq-lab` tồn tại, tài khoản có quyền cần thiết, các tài nguyên trùng tên không có arguments xung đột; queue test không có consumer khác tranh lấy message. Mã là **lab**, chưa xử lý returned messages, retry/outbox, bảo mật TLS và mọi lỗi channel. Trong production, cần publisher confirms **và** returned-message/routing handling khi dùng `mandatory=true` để kết luận lần publish ban đầu đã đến đúng queue.

### 7.1. Consumer test cố ý reject để quan sát DLQ

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

public class RejectIntoDlqLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/rabbitmq-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection =
                     factory.newConnection("orders-dlx-lab-consumer");
             Channel channel = connection.createChannel()) {

            // Chỉ kiểm queue có tồn tại, không khai báo lại khác arguments.
            channel.queueDeclarePassive("orders.work");
            GetResponse delivery = channel.basicGet("orders.work", false);
            if (delivery == null) {
                System.out.println("Source queue is empty");
                return;
            }

            long tag = delivery.getEnvelope().getDeliveryTag();
            String eventId = delivery.getProps().getMessageId();
            System.out.println("Reject test event " + eventId);

            // requeue=false: broker áp DLX/DLRK của source queue.
            channel.basicReject(tag, false);
        }
    }
}
```

Sau đó dùng Management UI của **DLQ test** hoặc một DLQ consumer test để kiểm tra `eventId`, **message body**, **dead-letter headers** và số message ready.

**Không dùng `basicGet` trên queue production chỉ để thử DLQ.** `basicGet` thực sự lấy delivery khỏi queue; gọi reject có thể đưa một message nghiệp vụ thật sang DLQ.

### 7.2. Vì sao `basicReject` không cần tham số routing key?

`basicReject` chỉ gửi **delivery tag** và quyết định **requeue hay không**. Routing key của lần dead-letter được broker chọn theo **cấu hình source queue**, không phải theo một tham số tùy ý của `basicReject`.

```text
Consumer: basicReject(tag=17, requeue=false)
RabbitMQ: tra source queue DLX=orders.dlx, DLRK=orders.failed
RabbitMQ: republish nội bộ qua orders.dlx
RabbitMQ: direct binding khớp → orders.failed queue
```

Nếu muốn **tùy từng loại lỗi** mà gửi tới các queue lỗi khác nhau, một source queue có DLX/DLRK cố định thường **không đủ**. Có thể tách source queues theo loại nghiệp vụ, dùng DLX/topic routing theo hợp đồng đã thiết kế, hoặc **ứng dụng chủ động publish một message lỗi mới** với metadata/route riêng. Khi chủ động republish và ACK input, phải xử lý cửa sổ lỗi bằng confirms/outbox/idempotency.

## 8. Kiểm tra kết quả trong dead-letter queue

Sau khi source consumer reject `requeue=false`, hãy kiểm tra:

| Cần đối chiếu | Kỳ vọng trong ví dụ | Vì sao quan trọng |
| --- | --- | --- |
| Source queue | `orders.work` không còn delivery đó ở ready/unacked sau reject thành công | Xác định message đã rời luồng chính |
| Dead-letter exchange | `orders.dlx` tồn tại, `direct` | Broker có nơi định tuyến lại |
| Dead-letter routing key | `orders.failed` trong source queue | Không dùng key `order.created` khi đã override |
| DLX binding | Key `orders.failed` tới queue `orders.failed` | Có tuyến phù hợp |
| DLQ | Message chứa cùng `eventId` xuất hiện nếu dead-letter thành công | Xác nhận dữ liệu đã đến nơi xử lý lỗi |
| Header lịch sử | Có thông tin dead-letter reason/source queue khi broker bổ sung | Phân tích vì sao message tới DLQ |
| Business processing | Chưa được xem là thành công | DLQ là nơi chờ xử lý lỗi, không phải completion |

Nếu DLQ rỗng, **không kết luận ngay** rằng RabbitMQ làm mất message. Cần kiểm tra source đã thật sự reject `requeue=false` chưa, queue nào nhận delivery, TTL/consumer state, DLX/DLRK/policy hiệu lực, binding và có **một DLQ consumer khác** đã đọc/ACK message quá nhanh hay không.

## 9. Spring AMQP: khai báo DLX, DLQ và listener xử lý lỗi

Trong Spring Boot/Spring AMQP, topology có thể được quản lý bằng `DirectExchange`, `Queue`, `Binding` beans rồi khai báo qua `RabbitAdmin`, nếu framework được cấu hình cho phép. Đây vẫn là các **thực thể RabbitMQ**; cấu hình bean không biến DLX thành một cơ chế tự động bắt mọi exception của ứng dụng.

### 9.1. Topology Spring dùng queue arguments

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderDeadLetterTopology {
    @Bean
    DirectExchange ordersEvents() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    DirectExchange ordersDlx() {
        return new DirectExchange("orders.dlx", true, false);
    }

    @Bean
    Queue ordersFailedQueue() {
        return QueueBuilder.durable("orders.failed").build();
    }

    @Bean
    Binding ordersFailedBinding(
            @Qualifier("ordersFailedQueue") Queue dlq,
            @Qualifier("ordersDlx") DirectExchange dlx) {
        return BindingBuilder.bind(dlq).to(dlx).with("orders.failed");
    }

    @Bean
    Queue ordersWorkQueue() {
        return QueueBuilder.durable("orders.work")
                .withArgument("x-dead-letter-exchange", "orders.dlx")
                .withArgument("x-dead-letter-routing-key", "orders.failed")
                .build();
    }

    @Bean
    Binding ordersWorkBinding(
            @Qualifier("ordersWorkQueue") Queue work,
            @Qualifier("ordersEvents") DirectExchange events) {
        return BindingBuilder.bind(work).to(events).with("order.created");
    }
}
```

**Quan trọng:** Spring bean chỉ làm broker có các exchange/queue/binding nếu có `RabbitAdmin` phù hợp chạy việc declaration với quyền và connection/vhost đúng. Nếu platform sử dụng **policy** cho DLX/DLRK, thay `ordersWorkQueue()` bằng queue durable **không khai báo cứng hai x-arguments**, rồi để policy quản lý cấu hình hiệu lực; **không phối trộn hai cơ chế một cách vô thức**.

Nếu queue `orders.work` tồn tại với arguments khác, khai báo lại có thể gây `406 PRECONDITION_FAILED`. Không xóa queue production để ứng dụng khởi động lại. Hãy dùng policy/migration theo topology owner.

### 9.2. Spring `AcknowledgeMode.AUTO` và reject không requeue

Với `@RabbitListener` và container được cấu hình ở **Spring `AcknowledgeMode.AUTO`**, container thường ACK khi handler trả về thành công; khi handler ném exception thì container áp dụng error/requeue policy.

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private final OrderService service;

    public OrderCreatedListener(OrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public void onOrderCreated(OrderCreatedEvent event) {
        if (event.eventId() == null || event.eventId().isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                    "Missing eventId");
        }

        // Giả định service commit dữ liệu và chống trùng theo eventId.
        service.applyOnce(event.eventId(), event.orderId());
    }
}
```

`OrderCreatedEvent` và `OrderService` là các **kiểu/hợp đồng nghiệp vụ cần tự cài đặt**. Ví dụ giả định message converter tương thích và Spring listener container đang ở `AcknowledgeMode.AUTO`. Ném `AmqpRejectAndDontRequeueException` là cách thông báo container từ chối delivery **không requeue** theo xử lý exception của Spring; khi source queue có DLX/DLRK, broker có thể dead-letter message.

**Các điều kiện phải kiểm tra:**

- Retry interceptor, error handler và transaction configuration có thể ảnh hưởng lúc/như thế nào exception được chuyển thành reject.
- Với exception khác, default requeue behavior có thể dẫn tới **requeue lặp nóng** nếu không cấu hình retry/backoff rõ ràng.
- `AcknowledgeMode.AUTO` của Spring **khác** AMQP `autoAck=true`. Không tự `basicAck` trong listener AUTO rồi để container ACK thêm lần nữa.
- Một lỗi parsing/conversion có thể xảy ra **trước khi vào method listener**; cần kiểm tra default error handler và policy reject/requeue của container để không bỏ sót đường này.
- Không coi một exception bất kỳ là lỗi **vĩnh viễn**: timeout DB có thể retryable, còn payload sai schema có thể cần quarantine.

### 9.3. Consumer DLQ: ghi nhận lỗi trước khi ACK

Một queue xử lý lỗi cần **chủ thể sở hữu**: service triage, hệ thống ticket/quarantine hoặc worker có cơ chế lưu log nghiệp vụ. DLQ không chỉ là nơi message “biến mất khỏi queue chính”.

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class FailedOrderTriageListener {
    private final DeadLetterCaseService cases;

    public FailedOrderTriageListener(DeadLetterCaseService cases) {
        this.cases = cases;
    }

    @RabbitListener(queues = "orders.failed")
    public void onFailedMessage(Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        Object deaths = message.getMessageProperties()
                .getHeaders().get("x-death");

        // Phải lưu case bền vững, idempotent và bảo vệ payload.
        cases.recordOnce(eventId, message.getBody(), deaths);

        // Với Spring AUTO, container ACK DLQ delivery sau khi method
        // return bình thường. Không ACK trước khi lưu case thành công.
    }
}
```

`DeadLetterCaseService` là service **cần tự cài đặt** với transaction, permission, retention và idempotency. Một số message có thể thiếu `messageId`; trong production cần hợp đồng event ID hoặc một cơ chế quarantine an toàn, không coi `null` là khóa chung để dedupe tất cả messages. `x-death` được broker cung cấp theo semantics/version của nó, cần kiểm tra kiểu dữ liệu thực tế thay vì ép cast mù quáng.

Nếu triage service gặp lỗi và container requeue liên tục trong DLQ, **DLQ cũng có thể bị quá tải**. Nên áp dụng retry hữu hạn, error handling và alert riêng cho DLQ consumer.

### 9.4. Publish thành công không chứng minh dead-letter thành công

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Cấu hình này giúp **publisher của ứng dụng** nhận correlated confirms/returns cho lần publish ban đầu. Nó **không biến** việc broker tự dead-letter từ source queue qua DLX thành một publisher callback mà publisher ban đầu có thể chờ để kết luận “message đã vào DLQ”. Muốn biết DLQ đã nhận message, cần **kiểm tra DLX/bindings/queue và quan sát message/metrics tại DLQ**.

## 10. Metadata sau dead-letter: `x-death` và thông tin nguồn

Khi RabbitMQ dead-letter một message, broker có thể bổ sung/cập nhật các **headers mô tả lịch sử dead-letter**, thường gồm `x-death` và các trường `x-first-death-*`/`x-last-death-*` theo phiên bản.

Ví dụ minh họa về **ý nghĩa**, không phải JSON đúng nguyên dạng AMQP table wire:

```yaml
messageId: evt-42
headers:
  x-death:
    - queue: orders.work
      exchange: orders.events
      reason: rejected
      count: 1
      routing-keys: [order.created]
  x-first-death-queue: orders.work
  x-first-death-reason: rejected
```

### Những thông tin hữu ích trong lịch sử

| Trường | Ý nghĩa thường gặp | Cần thận trọng |
| --- | --- | --- |
| `reason` | `rejected`, `expired`, `maxlen`, `delivery_limit` | Đừng suy ra lỗi nghiệp vụ chi tiết chỉ từ reason |
| `queue` | Source queue tại một lần dead-letter | Một message có thể đi qua nhiều queues |
| `exchange` | Exchange liên quan tới lần message được nhận/định tuyến | Không phải luôn là DLX cuối cùng |
| `routing-keys` | Routing keys liên quan tới tuyến trước | Không mặc định là DLRK mới |
| `count` | Số lần dead-letter được tổng hợp theo cơ chế broker | Không đồng nhất với số lần handler thực thi |
| `time` hoặc thông tin thời điểm | Dấu thời gian lịch sử khi có | Chú ý encoding/type và thay đổi version |

RabbitMQ có thể **nén các lần dead-letter lặp lại theo queue/reason**, thay vì thêm một object lịch sử cho mỗi lần chuyển. Vì vậy `x-death` không phải một audit log bất biến với thứ tự mà ứng dụng tự đoán; và **`x-death.count` không phải một bộ đếm retry nghiệp vụ đáng tin cậy trong mọi thiết kế**.

### 10.1. `x-death` không phải message ID

Một message được publish hai lần sau timeout có thể mang cùng `eventId` nhưng là **hai publish attempts khác nhau** và có lịch sử dead-letter độc lập. Dùng `eventId`/business key ổn định và idempotency ở database để tránh xử lý trùng; `x-death` chỉ là **tín hiệu chẩn đoán vòng đời message**.

### 10.2. TTL và original expiration

Khi dead-letter do TTL, RabbitMQ có thể xử lý lại thuộc tính expiration của message và bổ sung lịch sử nguồn để tránh việc cùng TTL ban đầu làm message **hết hạn tức thì** tại queue kế tiếp. Đừng tự giả định message đến DLQ vẫn có `expiration` giống khi publisher gửi. Nếu cần retention của DLQ, **cấu hình TTL riêng cho DLQ** theo SLO và kiểm thử thực tế.

### 10.3. Metadata dùng để phân loại lỗi, không thay thế error schema

`reason=rejected` chỉ cho biết consumer yêu cầu từ chối không requeue, không phân biệt chắc chắn **invalid JSON**, **business validation** hay **lỗi tạm thời bị phân loại sai**. Một hệ thống cần triage chi tiết nên có:

- `eventId`, `correlationId`, `schemaVersion`, `eventType`.
- Một **error code** được lưu bền vững bởi application/triage service.
- Thời điểm phát sinh lỗi, service version, queue/source, attempt correlation.
- Quy tắc redrive/retry dựa trên phân loại chính thức, không chỉ số `x-death.count`.

**Bảo mật:** không log nguyên body dữ liệu cá nhân hoặc token vào error logs. Header có thể chứa dữ liệu do publisher cung cấp; cần validate và hạn chế quyền truy cập. Thông tin do RabbitMQ ghi thêm được dùng để quan sát, không phải chứng thư xác thực nghiệp vụ.

## 11. DLX routing còn tuân theo exchange type và binding

Dead-letter routing key **không trực tiếp chỉ định queue**. DLX xử lý message như một lần publish tới exchange và có thể:

- Route tới **một queue** nếu một binding khớp.
- Route tới **nhiều queue** nếu nhiều bindings của các queue khác nhau khớp.
- **Không route tới queue nào** nếu thiếu binding hoặc DLX không tồn tại/không khả dụng.

### 11.1. Direct DLX: một key, một DLQ dự kiến

```text
DLX orders.dlx (type=direct)

  binding orders.failed  → orders.failed   [DLQ]
  binding billing.failed → billing.failed  [DLQ]

Source orders.work:  DLRK=orders.failed
Source billing.work: DLRK=billing.failed
```

Mỗi queue nguồn có thể dùng **cùng DLX** nhưng DLRK khác để định tuyến tới DLQ tương ứng. Tên `orders.failed` đặt vừa cho routing key vừa cho queue chỉ là **quy ước**; tính đúng đắn dựa vào binding.

### 11.2. Topic DLX: phân loại lỗi theo nhóm

```text
DLX errors.dlx (type=topic)

  binding orders.#   → errors.orders
  binding billing.#  → errors.billing
  binding #.critical → errors.critical

Source orders.work:  DLRK=orders.validation
Source billing.work: DLRK=billing.payment.critical
```

Với `orders.validation`, queue `errors.orders` có binding khớp. Với `billing.payment.critical`, các bindings `billing.#` **và** `#.critical` có thể cùng khớp → **hai queue khác nhau** nhận bản sao của một lần dead-letter. Đây có thể là thiết kế có chủ đích, nhưng nếu đội vận hành tưởng message lỗi chỉ vào **một** DLQ, sẽ dễ tạo xử lý lặp.

**Chú ý:** một source queue có DLRK cố định `orders.validation` không thể tự biến nó thành `orders.payment.critical` dựa theo loại exception trong consumer. Nếu muốn phân loại theo error class, cần một thiết kế routing khác, ví dụ source queues riêng hoặc ứng dụng phát **error event** có classification được kiểm soát.

### 11.3. Fanout DLX bỏ qua mục tiêu chọn queue bằng key

Với `fanout`, routing key không quyết định chọn queue như direct/topic. Nếu hai DLQs đều bind vào fanout DLX, một dead letter có thể được route tới cả hai. **Không dùng fanout DLX** khi yêu cầu rõ ràng “chỉ một DLQ xử lý lỗi và một retry owner”.

### 11.4. Default exchange (`""`) là trường hợp đặc biệt

Default exchange của RabbitMQ có tên chuỗi rỗng `""` và route trực tiếp dựa trên **tên queue**, qua các binding tự động do broker quản lý. Một số topology có thể cấu hình dead-letter-exchange là `""` và DLRK bằng **tên queue lỗi**:

```text
Source queue x-dead-letter-exchange    = ""              [default exchange]
Source queue x-dead-letter-routing-key = "orders.failed"
Queue orders.failed tồn tại trong cùng vhost
```

Trong trường hợp này, tên queue và routing key có quan hệ đặc biệt **do semantics của default exchange**. Với exchange `orders.dlx` tự khai báo, **không có auto-binding cùng tên queue** như vậy; vẫn phải khai báo binding rõ ràng.

**Không nhầm “chuỗi rỗng `""`” với “không cấu hình DLX”**. Đây là hai trạng thái khác nhau và phải thể hiện rõ ở YAML/Java/policy. Với một dự án cần audit topology, một **named DLX** thường dễ quan sát và phân quyền hơn.

### 11.5. Những điều kiện routing dễ bỏ sót

| Sự kiện | Có thể xảy ra | Hướng kiểm tra |
| --- | --- | --- |
| DLX type bị đổi | Binding cũ không còn cùng semantics | Kiểm type/arguments thực tế |
| DLRK thiếu một dấu chấm hoặc sai chữ | Direct/topic không match | So khớp đúng byte/case |
| Queue đích khác vhost | Không tự route xuyên vhost | Vhost của DLX/source/DLQ |
| DLQ chưa bind | DLX không có tuyến đích | `list_bindings`, UI Bindings |
| Hai DLQ bindings khớp | Hai queue nhận message lỗi | Xác định có thật sự cần fanout/dual processing không |
| Source queue dùng DLRK cũ sau deploy | Message đi nhầm queue hoặc unroutable | Policy/arguments hiệu lực và migration |
| Có consumer DLQ tự ACK ngay | DLQ depth nhanh về 0 | Kiểm DB/ticket system của DLQ handler |
| DLQ quá hạn TTL | Message lỗi hết hạn trước khi triage | Retention, oldest age và DLQ policy |

## 12. Độ tin cậy của dead-lettering không giống publisher confirm ban đầu

Đây là phần quyết định cho dữ liệu nghiệp vụ quan trọng. Một producer đã nhận **publisher confirm ACK** cho publish vào `orders.work`; **sau đó**, consumer `basicReject(requeue=false)`. Đó là **hai thời điểm/tuyến độc lập**:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant M as orders.events
    participant Q as orders.work
    participant C as Consumer
    participant D as orders.dlx
    participant F as orders.failed
    P->>M: publish evt-42
    M->>Q: Route evt-42
    M-->>P: Publisher confirm ACK
    Q->>C: Deliver evt-42
    C->>Q: basic.reject(requeue=false)
    Q->>D: Broker internal dead-letter republish
    D->>F: Routing key orders.failed
    Note over P: Confirm ban đầu không chứng minh F đã lưu được evt-42
```

### 12.1. Những điểm có thể hỏng trong đường DLX

1. **DLX không tồn tại** vào thời điểm dead-letter.
2. **DLRK không khớp binding**, message không tới DLQ.
3. **Queue đích bị xóa** hoặc không khả dụng.
4. **DLQ đầy**, giới hạn length/overflow/policies làm đường đi không thể lưu như mong đợi.
5. **Quorum queue đích thiếu quorum majority**.
6. Broker/node mất kết nối, lỗi disk hoặc điều kiện bất thường khi republish.
7. DLQ consumer nhận rồi ACK sai hoặc ACK trước khi lưu kết quả.

Trong nhiều cấu hình **dead-lettering mặc định (at-most-once)**, RabbitMQ có thể loại message khỏi source queue mà **không có publisher confirms nội bộ đảm bảo an toàn hoàn chỉnh** cho lần publish sang DLX. Nếu DLX/queue đích không nhận được, **message có thể mất**. Đó là lý do cần quan sát DLQ và thiết kế cơ chế phục hồi, không chỉ cấu hình x-arguments.

### 12.2. Quorum queue và at-least-once dead-lettering

Các phiên bản RabbitMQ hỗ trợ cơ chế **at-least-once dead-lettering cho quorum queue** theo cấu hình phù hợp. Mục tiêu là **giữ dead-letter ở source quorum queue cho tới khi broker nhận đủ publisher confirms cho việc chuyển sang đích theo semantics cơ chế đó**, thay vì mặc định bỏ nguồn ngay khi republish.

Ví dụ **policy minh họa** (cần xác nhận khả năng hỗ trợ trên RabbitMQ version đang chạy):

```bash
rabbitmqctl set_policy -p /rabbitmq-lab ORDERS_QUORUM_DLQ \
  '^orders\.quorum\.work$' \
  '{"dead-letter-exchange":"orders.dlx",
    "dead-letter-routing-key":"orders.failed",
    "dead-letter-strategy":"at-least-once",
    "overflow":"reject-publish"}' \
  --apply-to queues
```

**Những điều kiện cần xem trước khi áp dụng:**

- Source queue là **quorum queue** có khả năng hỗ trợ at-least-once dead-lettering trong phiên bản đó.
- `dead-letter-strategy=at-least-once` và overflow policy phù hợp, ví dụ **`reject-publish`**, theo tài liệu phiên bản.
- DLX/bindings/queue đích tồn tại và có khả năng **acknowledge internal republish** theo yêu cầu.
- Dữ liệu dead-letter chờ chuyển có thể **tiếp tục chiếm dung lượng source quorum queue**; cần budget và giám sát.
- **Duplicate delivery tới DLQ vẫn có thể xảy ra** khi broker retry các lần chuyển chưa rõ kết quả; DLQ handler phải idempotent.
- Việc thay đổi policy từ at-least-once sang at-most-once hoặc thay overflow có thể ảnh hưởng các dead letters đang chờ; cần kế hoạch triển khai và kiểm thử.

Không áp một policy như trên vào **classic queue** rồi mặc định nó có cùng cơ chế an toàn. Cũng không nói “at-least-once dead-letter” là **exactly-once business processing**.

### 12.3. Khi nào dùng at-least-once?

**Phù hợp hơn** khi message lỗi là dữ liệu nghiệp vụ không được phép mất, source nằm trên quorum queue và đội vận hành chấp nhận chi phí retention/replication và backlog khi DLQ đích gặp sự cố.

**Có thể không cần** với telemetry/drop-acceptable data, nơi một cơ chế at-most-once kèm metrics/retention hợp lý đủ đáp ứng hợp đồng. Quyết định phải dựa trên **RPO, độ quan trọng dữ liệu, SLO, capacity và khả năng đối soát**, không chọn vì tên nghe “an toàn hơn” mà không xem giá thành.

### 12.4. Publisher confirm ở đâu trong việc re-drive?

Khi một **DLQ worker chủ động phát lại** message lỗi về exchange chính, đây là **một publish mới của ứng dụng**. Worker nên dùng publisher confirms/returns tương ứng, sau đó mới ACK delivery từ DLQ khi việc chuyển giao đã được chấp nhận theo hợp đồng. Hai hành động **không phải một transaction phân tán tự động**; sự cố giữa confirm và ACK DLQ có thể tạo duplicate → cần `eventId` idempotent.

## 13. Retry queue và DLQ: hai mục tiêu phải được phân biệt

**Dead-letter queue** thường là nơi lưu message **không xử lý được theo policy hiện hành**, cần triage/re-drive hoặc xử lý thủ công. **Retry queue** giữ message **tạm thời** trước khi đưa về luồng xử lý chính. Cả hai có thể dùng DLX để định tuyến, nhưng **hợp đồng khác nhau**.

### 13.1. Mẫu retry có trễ và DLQ cuối

Một kiến trúc dễ giải thích:

```mermaid
flowchart TB
    P["Publisher"] --> X["orders.events"]
    X -->|"order.created"| W["orders.work"]
    W -->|"Reject/expired/maxlen<br/>DLX=orders.dlx<br/>DLRK=orders.failed"| D["orders.dlx"]
    D -->|"orders.failed"| DLQ["orders.failed<br/>triage queue"]
    DLQ --> TRIAGE["Triage service<br/>classification + retry budget"]
    TRIAGE -->|"Retryable, publish + confirm"| RX["orders.retry.exchange"]
    RX -->|"orders.retry"| RQ["orders.retry.delay<br/>TTL=30s"]
    RQ -->|"TTL expired, DLX=orders.events<br/>DLRK=order.created"| X
    TRIAGE -->|"Permanent / retries exceeded"| CASE["Quarantine case / alert"]
```

Triage service phải xác định **retryable hay permanent**, ghi nhận attempt count bền vững, và chỉ ACK DLQ delivery sau khi **có kết quả chuyển giao an toàn**. Nếu không có một service xử lý DLQ, đừng giả định message sẽ tự quay lại queue chính.

### 13.2. Retry delay queue dùng TTL và DLX

Ví dụ queue `orders.retry.delay` nhận message bằng key `orders.retry`, có TTL cố định **30.000 ms** và DLX ngược về exchange chính:

```java
channel.exchangeDeclare(
        "orders.retry.exchange",
        com.rabbitmq.client.BuiltinExchangeType.DIRECT,
        true);

Map<String, Object> retryArgs = Map.of(
        "x-message-ttl", 30_000,
        "x-dead-letter-exchange", "orders.events",
        "x-dead-letter-routing-key", "order.created");

channel.queueDeclare(
        "orders.retry.delay", true, false, false, retryArgs);
channel.queueBind(
        "orders.retry.delay",
        "orders.retry.exchange",
        "orders.retry");
```

**Điều kiện:** exchange `orders.events` và binding `order.created → orders.work` đã tồn tại; message được publish vào `orders.retry.exchange` với routing key `orders.retry`. Sau TTL theo semantics queue, broker có thể dead-letter lại tới exchange chính.

Một **delay queue có TTL không phải timer chính xác** và không cho phép vô hạn retry với cùng một message. Hãy đặt `maxAttempts`, deadline và chính sách **quarantine cuối cùng** để tránh vòng lặp `work → retry → work` mãi.

### 13.3. Vì sao không nên cho source DLX trỏ thẳng về source queue?

```text
orders.work → DLX=orders.events, DLRK=order.created → orders.work
```

Đây là một **chu kỳ dead-letter**. RabbitMQ có cơ chế phát hiện một số chu kỳ dead-letter và có thể **loại message** khi phát hiện cycle mà không có rejection theo điều kiện phù hợp; việc dựa vào cycle để retry cũng dễ tạo hot loop, tăng CPU/I/O và vượt delivery limit.

Vì thế:

- Tránh DLX trỏ thẳng về chính source queue nếu không có **một bước delay/quyết định retry hữu hạn**.
- Dùng một retry queue có TTL/binding rõ ràng, hoặc application retry scheduler có deadline.
- Phân biệt **retry tạm thời** với **poison message** cần quarantine.
- Kiểm thử không có vòng `work → DLX → work` lặp vô hạn khi handler lỗi vĩnh viễn.

### 13.4. Retry bằng `requeue=true` không giống delay retry

`basicNack(tag, false, true)` yêu cầu broker requeue vào source queue, **không bắt message đi qua DLX để chờ TTL**. Nếu consumer liên tục fail và requeue ngay, cùng message có thể được giao lại rất nhanh, gây **retry storm**.

Với lỗi tạm thời, chọn retry policy có **backoff, max attempts, quarantine và khả năng quan sát**. Chỉ dùng requeue ngay khi thực sự có lý do tin rằng thử lại tức thời là hợp lý và không làm quá tải dịch vụ.

### 13.5. Thứ tự nghiệp vụ có thể bị đảo sau retry

```text
order-42 v1 → v2 → v3 tới orders.work
               |
               v2 lỗi, chuyển retry.delay 30s

orders.work có thể xử lý v3 trước v2 quay lại.
```

SAC/prefetch ở source queue **không tự giữ lại v3** khi v2 đã rời queue để retry. Nếu thứ tự theo `orderId` là bắt buộc, cần **version gating**, per-key hold/inbox hoặc mô hình retry không cho apply version N+1 trước N. Không giải quyết ordering bằng cách cố ACK sớm chỉ để queue chính trông trống.

## 14. Re-drive từ DLQ về queue chính mà không làm mất dấu công việc

**Re-drive** là hành động có chủ đích đưa một message đang nằm trong DLQ trở lại luồng xử lý chính hoặc retry. Nó cần **owner, điều kiện, ngân sách retries và bằng chứng chuyển giao**, không đơn giản là đọc DLQ rồi `basicAck` ngay.

### 14.1. Trình tự an toàn ở mức ứng dụng

```mermaid
sequenceDiagram
    participant DLQ as orders.failed DLQ
    participant T as Triage worker
    participant EX as orders.events
    participant Q as orders.work
    DLQ->>T: Deliver evt-42, DLQ tag=7
    T->>T: Validate eventId, reason, attempt budget
    T->>EX: Publish retry(evt-42), mandatory=true
    EX->>Q: Route order.created
    EX-->>T: Publisher confirm ACK
    Note over T: Check returned message / routing contract
    T->>DLQ: Consumer basic.ack(tag=7) on DLQ channel
```

Sau confirm ACK và kết quả routing phù hợp, worker mới ACK **delivery từ DLQ**. Nếu publish lỗi hoặc timeout, worker **không nên ACK DLQ chỉ để queue depth giảm**. Tuy nhiên, ngay cả trình tự “publish confirmed rồi ACK DLQ” cũng **không nguyên tử**: nếu process chết giữa hai bước, event có thể tồn tại **cả ở queue chính và DLQ**. Consumer cần idempotency theo `eventId`.

### 14.2. Java lab: một lần re-drive có publisher confirms

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.util.concurrent.atomic.AtomicBoolean;

public class OneMessageRedriveLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/rabbitmq-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        // Separate physical connections: tránh phụ thuộc ACK của DLQ
        // vào connection publisher đang blocked.
        try (Connection sourceConnection =
                     factory.newConnection("dlq-lab-consumer");
             Connection publisherConnection =
                     factory.newConnection("dlq-lab-redriver");
             Channel source = sourceConnection.createChannel();
             Channel publisher = publisherConnection.createChannel()) {

            source.queueDeclarePassive("orders.failed");
            GetResponse item = source.basicGet("orders.failed", false);
            if (item == null) {
                System.out.println("DLQ test is empty");
                return;
            }

            long dlqTag = item.getEnvelope().getDeliveryTag();
            String eventId = item.getProps().getMessageId();
            if (eventId == null || eventId.isBlank()) {
                // Không ACK một event không định danh được; triage thủ công.
                throw new IllegalStateException("Missing messageId");
            }

            // LAB: giả định đã xác minh event là retryable và còn budget.
            // Tạo properties mới; không chép mù quáng x-death/expiration.
            AMQP.BasicProperties retryProps =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .contentType(item.getProps().getContentType())
                            .build();

            AtomicBoolean returned = new AtomicBoolean(false);
            publisher.addReturnListener(
                    (code, reason, exchange, key, props, body) -> {
                        returned.set(true);
                    });
            publisher.confirmSelect();

            publisher.basicPublish(
                    "orders.events",
                    "order.created",
                    true,  // mandatory
                    retryProps,
                    item.getBody());
            publisher.waitForConfirmsOrDie(10_000);

            if (returned.get()) {
                throw new IllegalStateException(
                        "Re-drive publish was unroutable");
            }

            // Chỉ ACK DLQ sau confirm + routing thành công.
            source.basicAck(dlqTag, false);
            System.out.println("Re-driven eventId=" + eventId);
        }
    }
}
```

Đây là **một thí nghiệm trong vhost độc lập**, không phải một công cụ re-drive production. Giới hạn chủ ý:

- Chỉ **một** message outstanding trên publishing channel; `AtomicBoolean returned` chỉ an toàn để minh họa trong phiên gửi đơn. Với nhiều publish đồng thời phải correlate return/confirm theo attempt ID.
- Chưa có **attempt budget**, idempotent triage store, audit log, lease hoặc kiểm tra schema/business state. Không chạy trên queue production.
- `waitForConfirmsOrDie` thất bại/timeout **không chứng minh message chưa tới broker**. DLQ delivery có thể redeliver và lần re-drive sau tạo duplicate.
- Nếu publisher confirmed nhưng `source.basicAck` mất do connection lỗi, event còn có thể được giao lại từ DLQ. Đây là một cửa sổ duplicate chấp nhận được **khi consumer idempotent**.
- Cần kiểm message `expiration`/headers/business correlation và chính sách bảo mật; không copy mọi RabbitMQ internal header sang một publish mới như thể đó là metadata do ứng dụng sở hữu.

Với dữ liệu nhạy cảm hoặc số lượng lớn, hãy thay `basicGet` bằng **DLQ consumer + workflow/transactional outbox** có phân loại lỗi, quota và audit; re-drive có thể đi vào retry lane thay vì queue chính ngay.

### 14.3. Khi nào nên để message ở quarantine thay vì re-drive?

| Tình trạng | Quyết định điển hình |
| --- | --- |
| Downstream timeout, retry budget còn | Retry có backoff và idempotency |
| Payload sai schema nhưng có migration/reprocessor | Quarantine chờ sửa parser, replay có kiểm soát |
| Event đã được xử lý thành công từ nguồn khác | Đối soát, không tạo side effect mới; đánh dấu resolved |
| Event thiếu business key quan trọng | Không tự re-drive hàng loạt; cần xử lý dữ liệu |
| Rủi ro trừ tiền/gửi thông báo trùng | Cần kiểm tra destination idempotency và approval |
| DLQ chứa nhiều event cùng aggregate lệch version | Sắp xếp/gate theo version và trạng thái domain |
| Vượt số retries, lỗi vĩnh viễn | `FAILED_FINAL`/quarantine, alert owner |

**Đừng coi DLQ là “nơi retry tất cả mọi thứ”.** Nó là một **kho công việc thất bại cần quyết định**. Một lần re-drive sai có thể tái tạo poison message, tạo loop hoặc làm message lỗi đến nhiều queue khác ngoài ý muốn.

## 15. Routing loops, retry storms và nguy cơ nhân bản side effect

Một dead-letter route có thể tạo **chu trình** khi message đi từ source queue qua DLX rồi quay lại cùng queue, hoặc qua nhiều queue và quay lại điểm cũ. RabbitMQ có cơ chế phát hiện một số chu kỳ dead-letter để tránh lặp không giới hạn, nhưng **không được dùng cơ chế đó làm chiến lược retry**.

### 15.1. Mô hình dễ tạo vòng lặp

```mermaid
flowchart LR
    Q1["orders.work<br/>DLX=orders.retry.exchange"] --> RX["orders.retry.exchange"]
    RX --> Q2["orders.retry<br/>TTL=0 / rất thấp"]
    Q2 --> PX["orders.events"]
    PX --> Q1
```

Nếu handler luôn reject, retry queue TTL quá thấp và không có `maxAttempts`, message có thể quay đi quay lại nhanh, tiêu tốn publish/queue I/O, tăng `x-death` và khiến downstream chịu retry storm. Việc broker phát hiện cycle cũng có thể dẫn đến **drop** thay vì đúng yêu cầu xử lý.

### 15.2. Rào chắn tối thiểu

1. **Giới hạn retries theo event ID** ở nguồn bền vững có owner, không chỉ dựa trên một header.
2. Có **backoff và jitter**, không đặt retry TTL bằng 0 cho lỗi tạm thời kéo dài.
3. Có đường **quarantine cuối** khi vượt budget.
4. Chặn **re-drive cùng eventId đồng thời** bằng lease/claim/transaction khi có nhiều workers.
5. Gắn `attemptId`, `eventId` và `causationId` để trace publish attempts/replay.
6. Đảm bảo consumer chính **idempotent** khi duplicate đến sau crash/retry.
7. Kiểm soát **ordering scope** khi event lỗi quay lại muộn.
8. Có metric retry rate, oldest DLQ age, drops/unroutable và business completion lag.

### 15.3. Đưa message từ DLQ vào exchange gốc có thể ảnh hưởng queue khác

```mermaid
flowchart LR
    P["Original order.paid"] --> X["orders.events<br/>topic"]
    X --> B["billing.jobs"]
    X --> A["audit.jobs"]
    A --> DLQ["audit.failed"]
    DLQ --> R["Re-drive"]
    R --> X
```

Nếu chỉ **Audit** thất bại nhưng operator re-drive bằng cách publish `order.paid` vào exchange gốc, **Billing** có thể nhận lại bản sao của event đã thành công. Không nên tự gọi đây là “retry riêng cho Audit”. Cách giảm tác động:

- **Tuyến retry riêng** chỉ dành cho Audit, hoặc publish trực tiếp qua exchange/binding đích đã thiết kế.
- Consumer Billing/Audit đều idempotent theo business event ID.
- Nếu re-drive là sửa dữ liệu, dùng **event mới có business semantics rõ**, không lặng lẽ thay body cũ mà giữ cùng ID.
- Ghi audit rằng event đã được re-drive khi nào, bởi ai, theo release/policy nào.

### 15.4. DLQ nhiều message không có nghĩa cùng một nguyên nhân lỗi

Một DLQ chung có thể chứa `rejected`, `expired`, `maxlen` và `delivery_limit`. Nếu consumer DLQ auto re-drive **tất cả** vào source, những message hết TTL vì quá cũ có thể thành công việc không còn hợp lệ về thời gian. Phải dựa vào **reason + hợp đồng nghiệp vụ + thời hạn còn hiệu lực**, không chỉ “queue có message”.

## 16. Bảo mật, quyền truy cập và vòng đời dữ liệu trong DLQ

Dead-lettering đi qua **exchange và queue có ACL**, không bỏ qua cơ chế phân quyền RabbitMQ:

- Tài khoản khai báo source queue cần quyền `configure` phù hợp; khi cấu hình DLX, RabbitMQ cũng cần kiểm tra các **quyền liên quan**, bao gồm quyền đọc source queue và quyền ghi tới DLX, theo semantics/version.
- DLQ consumer chỉ cần quyền **read** trên queue xử lý lỗi; re-drive publisher cần quyền **write** trên exchange mà nó publish lại.
- Platform/topology owner quản lý policies, queue declarations, binding và retention; không cấp quyền thay đổi/xóa topology rộng cho mọi business consumer.
- DLX/source/DLQ phải thuộc **vhost phù hợp**. Không dùng routing key làm cơ chế xác thực: key chỉ là dữ liệu định tuyến, không thay thế authorization.

### 16.1. DLQ thường chứa payload khó xử lý và có thể nhạy cảm

Một message lỗi có thể chứa thông tin mà code parser chưa xử lý được; nếu chuyển vào DLQ **rồi giữ lâu**, rủi ro bảo mật/lưu trữ tăng lên. Cần:

1. Xác định **retention tối đa**, quota, TTL và điều kiện xóa theo chính sách dữ liệu.
2. Bảo vệ Management UI/API, TLS, quyền truy cập, encryption at rest nếu môi trường yêu cầu.
3. Không dump raw body vào application logs, Slack/issue/ticket không kiểm soát.
4. Mask hoặc chỉ lưu `eventId`, schema, error classification ở metrics/logs công khai.
5. Khi re-drive, validate payload và schema version để tránh chuyển tiếp dữ liệu không tin cậy.
6. Có quy trình **xóa/anonymize có kiểm soát**, không purge toàn bộ DLQ để giải phóng disk mà không đối soát.

### 16.2. DLQ không phải kho lưu trữ vĩnh viễn

Một queue durable không có nghĩa mọi message lỗi sẽ tồn tại vô hạn hoặc an toàn tuyệt đối. TTL, max-length/overflow, queue deletion, node/disk failure và xử lý từ DLQ consumer đều có thể làm backlog thay đổi.

Nếu phải **bảo toàn sự kiện lỗi lâu dài**, cân nhắc một **error case store/audit database** có transaction, retention và backup được quản lý; DLQ là **nguồn đưa việc** cho triage, không thay thế hệ thống lưu trữ nghiệp vụ.

### 16.3. Giới hạn tải lan truyền sang DLQ

DLQ có thể trở thành bottleneck mới: source queue liên tục dead-letter, DLQ consumer ngừng hoạt động và disk tăng nhanh. Theo dõi:

- Tốc độ dead-letter từ source và tốc độ xử lý/quarantine tại DLQ.
- DLQ `messages_ready`, `messages_unacknowledged` và **oldest age**.
- Dung lượng body/replication của DLQ, quorum health nếu dùng quorum.
- Lỗi `return`, route không khớp, target DLQ bị delete/unavailable.
- Quota outbox/error store, retry attempts và số case chưa có owner.

Khi DLQ đầy, **đừng chỉ tăng TTL/queue length vô hạn**. Phải quay lại thiết kế admission/backpressure, thời gian giữ lỗi và khả năng xử lý của service triage.

## 17. Quan sát đường dead-letter bằng Management UI, CLI và HTTP API

Điều quan trọng nhất khi chẩn đoán DLQ rỗng là **theo dấu từng bước của tuyến**. Không có một cột duy nhất “DLX configured” nào chứng minh message đã đến DLQ và được giữ ở đó.

### 17.1. RabbitMQ Management UI

Trong **RabbitMQ Management**, chọn đúng vhost:

1. Ở **Queues and Streams**, tìm `orders.work`; kiểm tra **arguments** (`x-dead-letter-exchange`, `x-dead-letter-routing-key`) và/hoặc **effective policy**.
2. Ở **Exchanges**, tìm `orders.dlx`; kiểm tra **type**, durable và các **bindings** trỏ đến queue lỗi.
3. Tìm `orders.failed`; kiểm tra queue type/durability, **ready/unacked**, consumers và message age khi có metric.
4. So sánh publish/deliver/ack/reject/dead-letter rates theo nguồn broker/ứng dụng.
5. Đối chiếu `eventId` trong log source handler và dữ liệu lưu bởi DLQ triage.
6. Nếu DLQ có consumer đang chạy, xác minh consumer không **ACK trước khi case/error store commit**.

**Không dùng “DLQ ready = 0” làm bằng chứng tuyến sai** khi một DLQ consumer đang nhận/ACK rất nhanh. Ngược lại, source queue ready giảm không chứng minh message đã đến DLQ; nó có thể đã được ACK, expire, drop hoặc dead-letter thất bại.

### 17.2. CLI đọc-only

Ví dụ RabbitMQ vhost `/rabbitmq-lab`:

```bash
# Kiểm tra exchange chính và DLX.
rabbitmqctl list_exchanges -p /rabbitmq-lab \
  name type durable auto_delete

# Kiểm tra queue, message counters và khai báo.
rabbitmqctl list_queues -p /rabbitmq-lab \
  name type durable consumers messages_ready messages_unacknowledged arguments

# Kiểm tra mọi binding; tìm source=orders.dlx, routing_key=orders.failed.
rabbitmqctl list_bindings -p /rabbitmq-lab \
  source_name destination_name destination_kind routing_key arguments

# Kiểm tra policy; đặc biệt dead-letter-exchange và dead-letter-routing-key.
rabbitmqctl list_policies -p /rabbitmq-lab

# Kiểm tra node alarms khi queue/DLX không tiến triển.
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
```

Dấu `\` là nối dòng shell POSIX; với PowerShell, nhập mỗi lệnh một dòng, dùng quoting phù hợp. Một số field/cách hiển thị thay đổi theo RabbitMQ version; dùng `rabbitmqctl help` và UI/API của broker thực tế. Các lệnh này **không xóa/di chuyển message**.

### 17.3. HTTP Management API

Endpoint ví dụ (vhost `/rabbitmq-lab` phải được URL-encode thành `%2Frabbitmq-lab`):

```http
GET /api/exchanges/%2Frabbitmq-lab/orders.dlx
GET /api/queues/%2Frabbitmq-lab/orders.work
GET /api/queues/%2Frabbitmq-lab/orders.failed
GET /api/bindings/%2Frabbitmq-lab
GET /api/policies/%2Frabbitmq-lab
```

Cần dùng TLS và tài khoản được cấp quyền. API trả metadata topology/metrics, không phải luôn cung cấp nguyên lịch sử từng message. Không mở endpoint đọc message body cho người không có quyền; khi debug production, ưu tiên **structured logs, metrics và error case store**.

### 17.4. Bộ metrics ba phía

| Lớp | Metric cần theo dõi | Câu hỏi trả lời |
| --- | --- | --- |
| Source queue | Ready/unacked, reject/nack rates, expirations, maxlen | Vì sao message rời source? |
| DLX routing | Binding/topology changes, unroutable/drop indications nếu có | DLX có route tới đích đúng không? |
| DLQ | Ready/unacked, oldest message age, consumer count | Message lỗi đã đến/chờ triage bao lâu? |
| DLQ consumer | Triage commit success/failure, retry attempts, quarantine count | Có xử lý được lỗi hay chỉ ACK bỏ? |
| Publisher/relay | Initial publish confirms/returns, retry publish results | Lần publish nào đã được xác nhận? |
| Quorum | Member/quorum availability, DLX transfer backlog, target confirms theo metric hỗ trợ | Chuyển DLX có đang bị kẹt không? |
| Nghiệp vụ | Event ID processed, terminal failure, recovery time | Công việc đã được phục hồi/thất bại cuối chưa? |

Các tên metric ở đây là **khái niệm cần thu thập**, không phải lời cam kết mọi phiên bản RabbitMQ có sẵn cùng tên chỉ số. Bổ sung **application metrics** nếu broker không cung cấp đủ thông tin theo event/reason.

### 17.5. Log với correlation hữu ích

```text
INFO  event-published eventId=evt-42 exchange=orders.events
      routingKey=order.created confirm=ACK
ERROR source-handler-rejected eventId=evt-42 queue=orders.work
      errorCode=INVALID_SCHEMA action=REJECT_NO_REQUEUE
INFO  dlq-message-received eventId=evt-42 queue=orders.failed
      sourceQueue=orders.work reason=rejected
INFO  triage-case-committed eventId=evt-42 caseId=dlq-case-42
INFO  dlq-delivery-acked eventId=evt-42
```

Các dòng là log **ứng dụng minh họa**, RabbitMQ không tự bảo đảm log mọi event ID qua DLX. Khi cần debug, ghi structured logging với **eventId, queue, reason, routing key, trace ID và deployment version**, không dump body nhạy cảm. **Publisher confirm đầu tiên** không phải bằng chứng DLQ đã nhận được message ở dòng cuối.

## 18. Runbook: “Consumer đã reject nhưng DLQ không có message”

Mục tiêu là tìm **điểm đứt của tuyến** thay vì purge/redeclare queue. Thu thập `eventId`, thời gian và cấu hình hiệu lực trước khi thay đổi tài nguyên.

```mermaid
flowchart TD
    A["DLQ không thấy event"] --> B{"Source đã reject(requeue=false)<br/>hoặc TTL/maxlen/delivery-limit thật chưa?"}
    B -->|Chưa/không rõ| C["Kiểm handler, ACK mode,<br/>retry interceptor, expiration"]
    B -->|Có| D{"Source queue có DLX hiệu lực?"}
    D -->|Không| E["Kiểm policy/x-arguments/precedence"]
    D -->|Có| F{"DLX có tồn tại đúng vhost/type?"}
    F -->|Không| G["Khai báo đúng DLX, điều tra dữ liệu cũ"]
    F -->|Có| H{"DLRK hoặc original key<br/>có khớp binding?"}
    H -->|Không| I["Sửa route, test message mới"]
    H -->|Có| J{"DLQ còn tồn tại/sẵn sàng?"}
    J -->|Không| K["Khôi phục queue/quorum/capacity"]
    J -->|Có| L["Kiểm consumer DLQ, TTL,<br/>overflow, transfer semantics"]
```

### Bước 1 — Xác nhận message đã đi vào source queue

- Có publisher confirm ACK cho lần publish ban đầu không?
- Exchange chính/binding source có đúng không?
- Source queue `messages_ready`/`unacknowledged` và consumer logs có `eventId` không?
- Có publisher return vì unroutable trước khi message vào source không?

Nếu source queue **chưa từng nhận message**, DLX của source không thể tạo lại công việc từ hư không. Khắc phục routing tuyến chính hoặc replay từ outbox/source of truth.

### Bước 2 — Xác nhận nguyên nhân dead-letter thật sự xảy ra

- Consumer gọi `basicReject(tag, false)` hoặc `basicNack(tag, false, false)` **thật** chưa?
- Spring listener đang `AUTO`/`MANUAL`/`NONE` gì? `AmqpRejectAndDontRequeueException` có được error handler xử lý như mong đợi không?
- Có catch chung gọi `basicNack(..., requeue=true)` khiến message quay về source không?
- TTL có áp dụng cho **source queue** và message thực sự hết hạn theo cơ chế queue chưa?
- Source queue type/overflow/delivery limit có tạo điều kiện dead-letter như dự kiến không?

Không suy đoán từ **application exception** rằng broker chắc chắn đã nhận một reject không requeue.

### Bước 3 — Đọc cấu hình dead-letter **hiệu lực** của source queue

Kiểm:

```text
Queue          = orders.work
DLX            = orders.dlx
DLRK           = orders.failed
Queue arguments= ...
Matching policy= ...
```

Phân biệt `x-dead-letter-routing-key` trong queue arguments với `dead-letter-routing-key` trong policy. Nếu client arguments và policy xung đột, kiểm precedence và hiệu lực thay vì giả định policy mới đã thay đổi hành vi.

### Bước 4 — Xác nhận DLX và binding có match

Với direct DLX:

```text
DLX name       = orders.dlx
DLX type       = direct
Actual key     = orders.failed (nếu source có override)
DLQ binding    = orders.failed → orders.failed
```

Nếu source không có DLRK, phải kiểm **original routing key** (ví dụ `order.created`). Đừng thấy DLQ tên `orders.failed` rồi tự kết luận broker sẽ route tới đó.

### Bước 5 — Xác nhận queue đích và độ tin cậy của lần chuyển

- DLQ có tồn tại và đúng vhost không?
- Nó có capacity/retention phù hợp, có quorum khi là quorum queue không?
- Nó có consumer tự ACK/purge/drop message không?
- Có disk/memory alarm hoặc target unavailable khiến internal DLX republish gặp vấn đề không?
- Source queue đang dùng **at-most-once mặc định** hay **at-least-once dead-lettering trên quorum** với các điều kiện phù hợp?

**Quan trọng:** đối với đường at-most-once, nếu DLQ chưa tồn tại khi dead-letter diễn ra, không thể mặc định “sau khi tạo DLQ, message cũ sẽ tự xuất hiện”. Muốn phục hồi cần **nguồn dữ liệu còn lưu** như database/outbox/backup, nếu có.

### Bước 6 — Dùng message test mới, không đụng dữ liệu thật

Sau khi sửa topology:

1. Tạo `eventId=lab-reject-...` trong **vhost/queue test** hoặc một tuyến test được chủ sở hữu cho phép.
2. Publish message với confirms và kiểm route vào source.
3. Reject `requeue=false` hoặc để TTL hết một cách có kiểm soát.
4. Kiểm tra DLQ có đúng message ID/headers/reason.
5. Kiểm tra DLQ triage lưu case trước ACK.
6. Chỉ sau đó mới quyết định replay các event nghiệp vụ bị ảnh hưởng.

**Không re-drive hàng loạt ngay** khi source of truth chưa được đối soát: có thể một phần dữ liệu đã xử lý thành công hoặc một phần đã được chuyển tới DLQ trước khi lỗi cấu hình xuất hiện.

### Bước 7 — Khôi phục nghiệp vụ và đóng incident

- Ghi nhận **cửa sổ thời gian** topology sai và các event IDs bị ảnh hưởng.
- Đối soát từ DB/outbox của publisher và trạng thái xử lý downstream.
- Replay **idempotent** những event còn cần xử lý, giữ business key và một ID ổn định.
- Bổ sung topology contract test và alert khi DLX/DLQ/binding bị thay đổi ngoài kế hoạch.
- Xác nhận **business completion** hoặc quarantine/terminal failure theo hợp đồng; không kết luận incident đã xong chỉ vì DLQ depth tăng.

## 19. Ma trận lỗi và ảnh hưởng đến đường dead-letter

| Tình huống | Kết quả điển hình | Điều tra/sửa |
| --- | --- | --- |
| `basicReject(requeue=true)` (API này dùng cờ `requeue` true) | Delivery quay lại source, **không** DLX | Phân loại lỗi, dùng false nếu muốn DLQ |
| `basicNack(tag,false,true)` | Requeue source; có thể retry nóng | Retry policy/backoff |
| `basicReject(tag,false)` và DLX hợp lệ | Broker cố dead-letter | Kiểm DLX, DLRK và binding |
| Source có DLX nhưng không có DLRK | Dùng routing key(s) ban đầu | Bind DLX theo original key |
| Source DLRK `orders.fail`, binding `orders.failed` | Không khớp direct exchange | Sửa đúng chuỗi key |
| Không có DLX tại thời điểm dead-letter | Có thể mất dead letter | Provision order, test và đối soát |
| DLX có nhưng không queue đích | Unroutable; có thể mất message | Tạo/bind DLQ phù hợp |
| DLQ đã bị xóa | Không tự được tái tạo bởi DLX | Quản trị topology và retention |
| DLQ có TTL thấp | Message lỗi có thể hết hạn trước triage | TTL/retention theo SLO |
| DLQ đầy hoặc overflow | Route/lưu phụ thuộc policy/type; có nguy cơ mất | Backpressure, capacity, at-least-once khi hỗ trợ |
| Quorum DLQ thiếu quorum | Dead-letter transfer có thể bị kẹt/lỗi | Phục hồi members/quorum |
| Triage tự ACK trước DB commit | DLQ message mất dù nghiệp vụ lỗi chưa lưu | Commit/handoff trước ACK |
| `x-death.reason=expired` | TTL làm message rời source | Kiểm TTL và thời gian chờ, không gắn nhầm parser failure |
| `x-death.reason=rejected` | Consumer chủ động không requeue | Kiểm handler/business error code |
| Quorum `delivery_limit` | Message bị giao lại vượt giới hạn | Xem attempts/requeue/poison handler |
| Re-drive vào exchange gốc có nhiều bindings | Nhiều consumer groups có thể nhận lại | Route retry đúng scope, idempotency |
| DLX cycle `work → work` | Có thể loop hoặc broker drop theo cycle detection | Retry lane có TTL, budget và quarantine |
| Publisher confirm ACK ban đầu | Chỉ xác nhận publish vào broker theo semantics | Không chứng minh DLQ đã nhận |
| Same `eventId` re-drive nhiều lần | Duplicate business work có thể xảy ra | Dedupe/idempotent downstream |

*Lưu ý:* `basicReject(tag, true)` là một lệnh hợp lệ yêu cầu requeue; bảng dùng nó để phân biệt với `basicReject(tag, false)`, không phải một hướng dẫn đưa lỗi vào DLQ.

## 20. Bộ bài thực hành kiểm chứng dead-letter routing

**Môi trường bắt buộc:** RabbitMQ development/test hoặc container/cluster cô lập, một vhost riêng, queue chứa toàn **message giả**. Các bài cố ý tạo route lỗi hoặc dead-lettering có thể làm mất message test. Không xóa queue, thay policy, hạ quorum, purge DLQ hoặc re-drive trên production.

### Bài 1 — Dead-letter routing key khớp với direct DLX

1. Tạo `orders.events` và binding `order.created → orders.work`.
2. Tạo `orders.dlx` loại direct, DLQ `orders.failed`, binding key `orders.failed`.
3. Cấu hình source queue `DLX=orders.dlx`, `DLRK=orders.failed`.
4. Publish persistent event `lab-dlx-01` vào `orders.work`, chờ publisher confirm.
5. Dùng consumer test `basicReject(tag, false)`.
6. Kiểm tra `orders.failed` nhận event với cùng `eventId`; xem header reason thường là `rejected`.

**PASS:** event rời source và được định tuyến tới DLQ dự kiến qua key **mới**, không phải key `order.created`.

### Bài 2 — Không đặt dead-letter routing key

1. Tạo source queue test khác có `dead-letter-exchange=orders.dlx` nhưng **không có DLRK**.
2. DLX vẫn có binding duy nhất `orders.failed`.
3. Publish message với original key `order.created`, reject không requeue.
4. Kiểm tra DLQ không nhận event như giả định sai; đối chiếu event ID để tránh nhầm message.
5. Tạo một **queue/binding test khác** hoặc điều chỉnh binding của DLX sang `order.created` trong lab.
6. Publish một event ID mới và reject; quan sát tuyến khớp.

**PASS:** giải thích được khi không có DLRK, routing dựa vào **key ban đầu**, vì sao một binding chỉ có `orders.failed` không khớp.

**Lưu ý:** bài thử này có thể khiến dead-letter đầu tiên bị mất trong đường at-most-once; đó là một thí nghiệm **cố ý, chỉ dùng dữ liệu giả**.

### Bài 3 — Sai một ký tự trong DLRK

1. Source queue test dùng `x-dead-letter-routing-key=orders.fail`.
2. DLX direct chỉ bind DLQ bằng `orders.failed`.
3. Publish và reject một message giả.
4. Quan sát kết quả thực tế, đọc effective arguments và bindings.
5. Sửa routing key bằng **policy** nếu phù hợp, hoặc dùng queue test tên mới khi config hardcoded.
6. Test lại một event ID mới, xác minh đã vào DLQ.

**PASS:** tìm được lỗi **mismatch chính xác giá trị routing key**, không sửa bằng cách tăng TTL/consumer count.

### Bài 4 — Topic DLX có hai bindings cùng khớp

1. Tạo `errors.dlx` loại topic.
2. Bind `errors.orders` với `orders.#` và `errors.critical` với `#.critical`.
3. Cho một source queue dead-letter bằng key `orders.payment.critical`.
4. Reject message test `lab-topic-04`.
5. Kiểm tra **hai queue** nhận bản sao từ cùng một lần dead-letter khi cả hai bindings khớp.
6. Thảo luận ai có quyền xử lý, ai chỉ audit, và chống duplicate side effect bằng cách nào.

**PASS:** biết DLX có thể route **một message tới nhiều queue**; thiết kế không tự coi DLQ là độc nhất nếu topology fanout/topic cho phép.

### Bài 5 — TTL trên source và reason `expired`

1. Tạo source queue test có `x-message-ttl=5000`, DLX/DLRK hợp lệ.
2. Publish một persistent message với `eventId=lab-ttl-05`, chờ publisher confirm.
3. **Không chạy consumer của source**.
4. Quan sát message có thể expire và tới DLQ theo semantics queue, không đòi chính xác từng mili giây.
5. Đọc `x-death.reason` và thông tin source queue.
6. So sánh với reject không requeue (`reason=rejected`).

**PASS:** phân biệt TTL expiration với consumer reject, và không xem `x-death.count` là business retry count.

### Bài 6 — `requeue=true` không đi DLQ

1. Tạo source queue DLX/DLRK đúng.
2. Consumer nhận một message test với `autoAck=false`.
3. Gọi `basicNack(tag, false, true)` rồi dừng consumer để tránh hot loop.
4. Kiểm tra message được **requeue** theo semantics queue, không tự sang DLQ.
5. Dùng một delivery mới của cùng message, lần này `basicNack(tag, false, false)`.
6. Kiểm tra DLQ nhận message và lịch sử dead-letter.

**PASS:** phân biệt requeue của delivery và publish lại qua DLX. Không chạy vòng `nack(true)` liên tục.

### Bài 7 — DLX/DLQ bị thiếu tại thời điểm dead-letter

1. Tạo một source queue **riêng chỉ cho lab**, cấu hình DLX chưa tồn tại hoặc DLX chưa có binding hợp lệ.
2. Publish event test và reject không requeue.
3. Quan sát message **có thể không được lưu ở DLQ** trong cấu hình at-most-once.
4. Tạo DLX/queue/binding đầy đủ sau đó.
5. Kiểm tra message cũ **không được giả định tự xuất hiện**; phải dùng source of truth nếu muốn replay.
6. Publish event test mới, reject và xác nhận tuyến đã hoạt động.

**PASS:** biết cấu hình DLX **không** tự bảo đảm backup. Chỉ thực hiện với message không có giá trị thật.

### Bài 8 — Spring AMQP và `AmqpRejectAndDontRequeueException`

1. Tạo Spring Boot test với `QueueBuilder.durable("orders.work")` có DLX/DLRK.
2. Tạo DLX, binding, DLQ bằng beans trong cùng vhost.
3. Listener `AcknowledgeMode.AUTO` ném `AmqpRejectAndDontRequeueException` với payload test invalid.
4. Kiểm tra result ở DLQ; không tự `basicAck` cùng delivery trong listener AUTO.
5. Thử một transient exception thông thường với cấu hình retry/requeue test và quan sát sự khác biệt.
6. Bảo đảm DLQ listener lưu case bền vững rồi mới được container ACK.

**PASS:** phân biệt exception của Java code với lệnh reject/nack thực tế do container thực hiện; không tạo vòng requeue nóng.

### Bài 9 — Retry delay queue rồi quay về source

1. Tạo `orders.retry.exchange`, `orders.retry.delay` với `message-ttl=30000`.
2. Retry queue cấu hình `DLX=orders.events`, `DLRK=order.created`.
3. Publish một event test vào retry exchange với key `orders.retry`.
4. Quan sát event ở retry queue, sau khoảng TTL được dead-letter trở về source queue.
5. Kiểm tra routing key trở về đúng, không đi DLQ lỗi cuối ngoài ý muốn.
6. Tạo attempt budget và quarantine để tránh vòng retry vô hạn.

**PASS:** có đường đi **retry** riêng, DLRK của retry queue **khác** DLRK lỗi của source, và message không được retry mãi.

### Bài 10 — Re-drive không nguyên tử và idempotency

1. Tạo message `lab-redrive-10` trong DLQ test.
2. DLQ worker publish lại vào exchange chính, chờ confirm ACK + kiểm return.
3. **Cố ý đóng connection DLQ trước khi gửi consumer ACK**, trong môi trường lab.
4. Theo dõi DLQ message có thể được giao lại, trong khi queue chính đã nhận một bản sao.
5. Implement dedupe theo `eventId` để bảo đảm business side effect không nhân đôi.
6. Retry re-drive có backoff và audit, không xóa DLQ message khi publish kết quả chưa rõ.

**PASS:** giải thích được cửa sổ **confirmed republish → mất DLQ ACK** và vì sao phải idempotent.

### Bài 11 — Quorum at-least-once dead-lettering có điều kiện

1. Trên **cluster test** hỗ trợ tính năng, tạo source quorum queue và DLX/DLQ phù hợp.
2. Áp policy `dead-letter-strategy=at-least-once`, `overflow=reject-publish` theo version được thử.
3. Dead-letter một event test khi DLQ khả dụng; quan sát message tới đúng đích.
4. Trong **lab cô lập**, mô phỏng DLQ/quorum đích tạm không sẵn sàng, **không xóa dữ liệu thật**.
5. Quan sát dữ liệu chưa chuyển thành công có thể còn giữ ở source theo semantics at-least-once, và capacity/metrics thay đổi.
6. Phục hồi đích; quan sát retry/confirm và khả năng duplicate, kiểm DLQ consumer idempotent.

**PASS:** phân biệt at-most-once DLX mặc định và at-least-once quorum transfer, hiểu **giá phải trả về retention/capacity** và điều kiện hỗ trợ.

### Bài 12 — Đổi policy nhưng queue vẫn dùng x-argument cũ

1. Tạo source queue lab với `x-dead-letter-routing-key=orders.fail`.
2. Đặt một policy khớp queue có `dead-letter-routing-key=orders.failed`.
3. Đọc **effective configuration** trên queue.
4. Gửi event test rồi reject; quan sát routing theo cấu hình có hiệu lực, không theo giả định policy luôn thắng.
5. Thử source queue khác **không có hardcoded DLRK**, áp policy và kiểm đường đi.
6. Ghi lại phương án migration đúng khi source queue production đã có arguments cố định.

**PASS:** hiểu precedence **client-provided x-arguments so với user policy**, không thay đổi/đánh mất backlog để thử.

### Bảng nghiệm thu thực hành

| Nhóm | Dấu hiệu đạt |
| --- | --- |
| DLX/DLRK route | Exact matching với direct, pattern matching với topic |
| Fallback key | Không có DLRK thì dùng routing keys cũ theo semantics |
| Reject vs requeue | Chỉ đường không requeue/expiration mới kích hoạt dead-letter tương ứng |
| TTL | Có `expired`, không dựa vào timer chính xác |
| Metadata | Biết đọc `x-death` mà không nhầm với event ID |
| Missing topology | Nhận biết nguy cơ mất dead letters trong đường at-most-once |
| Spring container | Không double ACK; reject policy có kiểm chứng |
| Retry | Có delay, budget, terminal quarantine |
| Re-drive | Confirm + routing trước ACK DLQ, duplicate-safe |
| Quorum | At-least-once có điều kiện và có capacity budget |
| Policies | Đọc configuration hiệu lực thay vì chỉ xem file config |
| Vận hành | Không đụng production; mọi lab có trace theo event ID |

## 21. Case study: source consumer reject đúng nhưng DLQ vẫn rỗng

Một hệ thống Order Processing dùng direct exchange `orders.events` và durable queue `orders.work` để xử lý `order.created`. Khi payload thiếu `customerId`, consumer Spring ném `AmqpRejectAndDontRequeueException` để chuyển message vào DLQ. Đội phát triển đã tạo `orders.dlx` và DLQ `orders.failed`, nhưng quên **dead-letter routing key**.

### Topology ban đầu

```text
MAIN:
  orders.events (direct)
    binding order.created → orders.work

SOURCE QUEUE:
  orders.work
    x-dead-letter-exchange    = orders.dlx
    x-dead-letter-routing-key = [KHÔNG CẤU HÌNH]

DLX:
  orders.dlx (direct)
    binding orders.failed → orders.failed

DLQ:
  orders.failed
```

### Timeline lỗi

```text
10:00:00  Publisher gửi evt-42, routingKey=order.created
10:00:00  RabbitMQ route tới orders.work; publisher nhận confirm ACK
10:00:02  Consumer phát hiện payload invalid, reject không requeue
10:00:02  Source queue dead-letter sang orders.dlx
10:00:02  Không có override DLRK → dùng original key order.created
10:00:02  orders.dlx chỉ bind orders.failed → không có queue match
10:00:03  orders.work ready giảm, orders.failed ready vẫn bằng 0
10:05:00  Dashboard thấy “source queue trống”, operator tưởng đã xử lý
```

**Phân tích:** publisher confirm ACK lúc 10:00:00 **không sai**: broker đã tiếp nhận publish vào queue chính. Sau đó message rời source do **consumer reject**, nhưng lần internal republish qua DLX **không tìm được binding**. Trong cơ chế at-most-once, message có thể không còn ở source và không có trong DLQ. Không thể khôi phục message ấy chỉ bằng cách thêm binding sau đó nếu không có bản lưu khác.

### Vì sao đã có DLQ mà không được nhận?

Vì cùng một cái tên `orders.failed` đã được dùng cho **queue** và **binding key**, đội triển khai tưởng broker sẽ tự biết routing key phải là `orders.failed`. Thực tế DLRK **không được cấu hình**, nên RabbitMQ dùng **original routing key `order.created`**.

```mermaid
flowchart LR
    Q["orders.work"] -->|"Dead-letter<br/>original key=order.created"| X["orders.dlx<br/>direct"]
    X -. "Không khớp" .-> B["binding orders.failed"]
    B -. "Không có message" .-> DLQ["orders.failed DLQ"]
```

### Khắc phục và phòng ngừa

1. **Xác nhận cấu hình hiệu lực**, không chỉ xem file application.yml: source queue có `x-dead-letter-exchange` nhưng thiếu DLRK.
2. Đặt **policy** `dead-letter-routing-key=orders.failed` nếu không có x-arguments xung đột; nếu arguments đã được hardcode, dùng quy trình migration/topology owner.
3. Đảm bảo DLX, DLQ và binding đã được tạo **trước** khi source queue có thể dead-letter.
4. Publish/reject **event giả mới** trong vhost test để chứng minh đường `orders.work → orders.dlx → orders.failed`.
5. Đối soát **event IDs trước khi sửa** từ source-of-truth/outbox và business database để xác định những event nào thật sự chưa hoàn tất.
6. Replay chỉ những event còn cần xử lý, cùng `eventId` bền vững và consumer idempotent.
7. Thêm **topology contract test** khi deploy và alert khi số lượng `reject` tăng nhưng DLQ/triage không có kết quả phù hợp.
8. Xem khả năng dùng **at-least-once dead-lettering trên quorum queue** nếu yêu cầu bảo toàn dữ liệu lỗi và điều kiện hạ tầng phù hợp.

### Bài học rút ra

**Một queue có DLX không đồng nghĩa có đường đến DLQ.** Luồng xử lý lỗi chỉ hoàn chỉnh khi **routing key thực tế của lần dead-letter khớp với binding**, queue đích có thể giữ message và có consumer/triage chịu trách nhiệm. Metrics “source ready giảm” và “publisher confirm ACK” không thay thế xác minh **DLQ + nghiệp vụ**.

## 22. Câu hỏi ôn tập và bài tập thiết kế

1. **DLX và DLQ khác nhau thế nào?** Vì sao chỉ tạo DLX không đủ để giữ message lỗi?
2. `x-dead-letter-exchange` và `x-dead-letter-routing-key` được đặt ở đâu? Có phải message header do publisher tự phát không?
3. Message ban đầu có routing key `order.created`, source cấu hình `DLX=orders.dlx` nhưng **không đặt DLRK**. DLX direct phải có binding key nào để nhận message vào DLQ?
4. Nếu source cấu hình `DLRK=orders.failed`, DLX direct bind `orders.fail`, message có vào DLQ không?
5. `basicReject(tag, false)` khác `basicReject(tag, true)` ở đâu? Vì sao `basicNack(tag,false,true)` không phải lệnh dead-letter?
6. Những điều kiện nào khác `rejected` có thể khiến RabbitMQ dead-letter message?
7. Hết TTL có đồng nghĩa broker sẽ chuyển message vào DLQ **đúng tại mili giây TTL đạt ngưỡng** không?
8. Queue expiration (`x-expires`) khác message TTL thế nào? Có thể coi delete queue do `x-expires` là quy trình dead-letter mọi message không?
9. Một source queue có DLX, nhưng DLX chưa tồn tại. Có thể kết luận message sẽ chờ ở source cho tới khi operator tạo exchange không?
10. Vì sao `dead-letter-exchange` trong policy khác `x-dead-letter-exchange` trong queue declaration?
11. Khi queue có cả hardcoded x-argument và user policy cho DLRK, nên kiểm tra điều gì trước khi tuyên bố policy đã áp dụng?
12. Nếu một topic DLX có hai bindings cùng khớp, một dead letter có thể tới mấy queue?
13. `x-death.reason=expired` và `x-death.reason=rejected` phản ánh hai nguyên nhân gì? Có luôn đủ chi tiết để quyết định retry business không?
14. Vì sao `x-death.count` không luôn tương đương số lần handler đã thử xử lý?
15. Publisher đã nhận confirm ACK lúc publish ban đầu. Vì sao điều đó không chứng minh message đã được chuyển thành công tới DLQ về sau?
16. At-least-once dead-lettering của quorum queue khác cơ chế mặc định ở chỗ nào? Chi phí tài nguyên và yêu cầu cấu hình là gì?
17. Một retry queue có TTL 30 giây và DLX quay về exchange chính. Khi TTL hết, routing key nào quyết định message vào source queue?
18. Vì sao thiết kế `orders.work → orders.events → orders.work` có thể gây dead-letter cycle hoặc retry storm?
19. Re-drive từ DLQ về exchange chính đã có publisher confirm ACK rồi process crash trước DLQ ACK. Điều gì có thể xảy ra?
20. Event `order.paid` tới cả Billing và Audit, chỉ Audit lỗi. Vì sao re-drive về exchange gốc có thể gây Billing xử lý lại?
21. Tại sao một DLQ rỗng **không đủ** để khẳng định dead-lettering thất bại?
22. Nếu DLQ retention TTL thấp hơn thời gian triage, hậu quả gì? Cần đặt alert theo chỉ số nào?
23. Cần thu thập những metadata nào để truy dấu một message từ publisher qua source queue tới DLQ?
24. Một source queue dùng quorum at-least-once dead-lettering, nhưng DLQ đích thiếu quorum. Cần giám sát nguồn nào và làm gì thay vì xóa queue?
25. Nếu business event có `eventId` ổn định nhưng nhiều lần re-drive, có bảo đảm đúng một side effect chỉ nhờ `eventId` trong header không?

**Gợi ý trả lời:**

- (1) DLX định tuyến, DLQ lưu dữ liệu và cần binding.
- (2) Queue arguments/policy trên source queue, không phải routing key của publish ban đầu.
- (3) `order.created` khi không override.
- (4) Không khớp direct binding.
- (5) `false` cho phép dead-letter, `true` requeue về source.
- (6) TTL `expired`, queue length `maxlen`, quorum `delivery_limit`.
- (7) Không; chịu ảnh hưởng semantics expiration/queue.
- (8) Xóa queue do expiration không được coi là dead-letter toàn bộ backlog.
- (9) Không; có nguy cơ mất khi DLX không tồn tại.
- (10) Policy key không có `x-`, client argument có.
- (11) Effective config, precedence và topology owner.
- (12) Có thể nhiều queue khác nhau nếu nhiều bindings match.
- (13) Expiration và reject; cần error classification của nghiệp vụ.
- (14) Lịch sử được tổng hợp theo semantics broker, không phải counter handler.
- (15) Publisher confirm ban đầu khác internal dead-letter republish.
- (16) Source quorum có thể giữ message chờ confirms, cần đủ điều kiện và capacity.
- (17) `x-dead-letter-routing-key` của retry queue hoặc original routing keys nếu không override.
- (18) Không có delay/budget, có thể loop hoặc bị broker drop.
- (19) Duplicate source/re-drive; cần idempotent consumer.
- (20) Exchange gốc route tới cả Billing và Audit.
- (21) DLQ consumer có thể đã xử lý/ACK, hoặc message chưa dead-letter.
- (22) Message lỗi hết hạn trước triage; xem oldest age/retention SLO.
- (23) Event ID, source queue, DLX, DLRK, binding, `x-death`, publish/handler outcomes.
- (24) Kiểm quorum/source dead-letter backlog/target availability, phục hồi đích.
- (25) Không, cần dedupe/transaction/idempotency ở nơi thực hiện side effect.

## 23. Checklist production cho dead-letter routing

| Câu hỏi | Tiêu chí nghiệm thu |
| --- | --- |
| Có owner rõ cho exchange, source queue, DLX, DLQ? | Có, không tự xóa/redeclare trái thẩm quyền |
| Đã chọn đúng DLX type? | Có kiểm thử routing theo direct/topic/fanout như mong muốn |
| Source queue có DLX **hiệu lực**? | Có qua arguments hoặc policy được xác minh |
| Có DLRK hay chủ ý dùng original key? | Có tài liệu và routing matrix rõ |
| DLRK thực tế khớp binding DLX? | Có automated topology test |
| DLX/DLQ tồn tại **trước** khi message lỗi xuất hiện? | Có thứ tự provision/rollout |
| Các tài nguyên ở đúng vhost và có quyền? | Có, không nhầm tên queue với routing key |
| DLQ durable/type phù hợp mức bảo toàn dữ liệu? | Có, classic/quorum được chọn theo RPO/SLO |
| Có kiểm tra hiệu lực khi dùng x-arguments + policies? | Có, không tin rằng policy luôn override |
| Đã kiểm thử `basicReject(false)` và `basicNack(false,false)`? | Có, message tới DLQ đúng |
| Đã kiểm thử `requeue=true` không đi DLQ? | Có, không tạo hot retry loop |
| TTL/maxlen/quorum delivery limit được cấu hình đúng? | Có, biết reason và hành vi từng queue |
| Có biết **at-most-once** dead-lettering có thể mất message? | Có kế hoạch bảo vệ/replay nếu dữ liệu quan trọng |
| Nếu cần at-least-once DLX, cấu hình quorum và overflow hợp lệ? | Có kiểm thử version và target failure |
| Có giới hạn retries và quarantine? | Có, không tạo dead-letter cycle |
| Có thiết kế retry queue với DLRK trở về đúng tuyến? | Có, test cả chiều đi và chiều về |
| Có consumer/triage owner cho DLQ? | Có, không chỉ tạo queue rồi bỏ quên |
| DLQ consumer ACK **sau** khi ghi case bền vững? | Có, không ACK sớm |
| Có xử lý publisher confirm/returns khi re-drive? | Có, phân biệt `ACK`, `RETURN`, `UNKNOWN` |
| Có idempotency theo `eventId` và business key? | Có, chịu được duplicate publish/redelivery |
| Re-drive có tránh tác động consumer groups đã thành công? | Có retry route đúng scope |
| Có xử lý ordering/version sau delayed retry? | Có per-key gate hoặc reconciliation |
| Có retention/quota/alert DLQ và error store? | Có oldest age, ready/unacked, disk/quorum monitoring |
| Có RBAC/TLS và không log payload nhạy cảm? | Có quyền tối thiểu và audit re-drive |
| Có runbook cho DLQ rỗng, thiếu binding, missing DLX? | Có, không purge dữ liệu thật |
| Đã thử mất DLQ/quorum trên broker test độc lập? | Có, hiểu at-most/at-least-once tradeoffs |
| Incident chỉ đóng khi business status đúng? | Có đối soát event ID, completion/terminal failure |

## 24. Tổng kết

Khi RabbitMQ dead-letter một message, broker thực hiện **một lần định tuyến lại qua dead-letter exchange**. `x-dead-letter-exchange` xác định **exchange**; `x-dead-letter-routing-key` (hoặc `dead-letter-routing-key` trong policy) xác định **routing key thay thế**, còn **binding** và khả năng sẵn sàng của queue đích mới quyết định message có đến **DLQ xử lý lỗi** hay không. Nếu không có DLRK, RabbitMQ có thể dùng **routing key(s) ban đầu**; một mismatch nhỏ với direct/topic exchange cũng có thể khiến DLQ không nhận message.

Dead-lettering được kích hoạt bởi những điều kiện như **reject/nack không requeue, TTL expiration, queue length limit hoặc quorum delivery limit**. Nhưng **publisher confirm ACK ban đầu không bảo đảm lần chuyển sang DLQ về sau thành công**. Với dữ liệu quan trọng, phải hiểu **at-most-once mặc định** và khả năng cấu hình **at-least-once dead-lettering cho quorum queue** theo phiên bản/điều kiện phù hợp; đồng thời theo dõi source backlog, target DLQ, retention và capacity.

**DLQ không phải retry tự động.** Để xử lý lỗi an toàn bằng Java/Spring AMQP, hãy thiết kế tuyến chính và tuyến DLX đầy đủ, chính sách retry có backoff/budget/quarantine, DLQ triage lưu kết quả trước ACK, re-drive có publisher confirms/returns, idempotent consumer và quy trình vận hành/kiểm thử trên môi trường cô lập. Bằng chứng cuối cùng là **business result hoặc một terminal failure đã được lưu bền vững**, không phải chỉ số DLQ depth hay một lệnh reject không requeue.

### Tài liệu tham khảo

- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): cơ chế dead-letter, DLX/DLRK, binding, policy, routing, chu kỳ và at-least-once quorum dead-lettering.
- [RabbitMQ – Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): per-message TTL, queue TTL và thời điểm expiration.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): reject/nack, publisher confirms và ranh giới chấp nhận message.
- [RabbitMQ – Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basic.nack`, requeue và negative acknowledgements.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): queue properties, lifecycle và dữ liệu trong queue.
- [RabbitMQ – Exchanges](https://www.rabbitmq.com/docs/exchanges): direct/topic/fanout/default exchange và routing.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, delivery limit và dead-lettering reliability.
- [RabbitMQ – Policies](https://www.rabbitmq.com/docs/parameters#policies): policies, priority và optional queue arguments.
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability): network errors, redelivery và khả năng phục hồi.
- [RabbitMQ – Monitoring](https://www.rabbitmq.com/docs/monitoring): quan sát node, queue, backlog và hiệu suất.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicReject`, `basicNack`, queue declarations, publisher confirms.
- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): Spring beans cho exchange/queue/binding và `RabbitAdmin`.
- [Spring AMQP – Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers, ACK mode và error handling.
- [Spring AMQP – Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `AmqpRejectAndDontRequeueException` và listener errors.
