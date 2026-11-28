# Gửi tới default exchange và gửi tới exchange tự khai báo

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả đường đi của một lần **publish** trong RabbitMQ: publisher → exchange → binding → queue → consumer.
- Giải thích **default exchange** là gì, tại sao tên AMQP 0-9-1 của nó là chuỗi rỗng `""` và routing key phải bằng **tên queue** cần gửi đến.
- Tạo một **named exchange** (exchange tự khai báo), binding các queue vào exchange và publish theo routing key nghiệp vụ.
- So sánh khi nào nên gửi qua default exchange và khi nào nên sử dụng **direct/topic/fanout exchange** có tên.
- Thực hành với **RabbitMQ Java Client** và **Spring AMQP**; hiểu rõ `basicPublish`, `RabbitTemplate.send`, message body/properties, `mandatory`, publisher confirms và returned message.
- Chẩn đoán các lỗi như queue chưa tồn tại, exchange chưa tồn tại, sai binding, thiếu quyền với `amq.default` và nhầm publisher confirm với consumer acknowledgement.

## 1. Khi publish, message thực sự đi đến đâu?

Giả sử một dịch vụ Order Service đã tạo đơn hàng và muốn gửi thông điệp cho Billing Service. Phía Java có thể tạo JSON như sau:

```json
{
  "eventId": "evt-101",
  "orderId": "ord-9001",
  "schemaVersion": 1,
  "totalVnd": 125000
}
```

RabbitMQ nhận **body dạng byte** (ví dụ JSON mã hóa UTF-8), **message properties** và những tham số của lệnh publish: **exchange name** cùng **routing key**.

```mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"basic.publish<br/>exchange + routing key + body"| E{"Exchange"}
    E -->|"so khớp binding"| Q[("Queue")]
    Q --> C["Billing Service<br/>Consumer"]
```

**Exchange làm nhiệm vụ định tuyến**, không phải nơi consumer trực tiếp lấy message. Consumer nhận delivery từ **queue**. Dù API đôi khi khiến ta có cảm giác “gửi thẳng vào queue”, cơ chế AMQP 0-9-1 vẫn gửi qua exchange ở phía broker.

Một số khái niệm cần phân biệt:

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Exchange name | `""` hoặc `lab.publish.events` | Chọn bảng quy tắc định tuyến |
| Routing key | `lab.publish.billing` hoặc `commerce.order.created.v1` | Nhãn publisher dùng khi publish |
| Binding | Queue `lab.publish.billing` gắn với exchange theo key/pattern | Quy tắc để exchange chọn queue |
| Message body | JSON UTF-8 dạng `byte[]` | Dữ liệu nghiệp vụ được chuyển |
| Message properties | `contentType`, `messageId`, `deliveryMode` | Metadata mô tả thông điệp |
| Queue | `lab.publish.billing` | Lưu và giao message cho consumer |

**Routing key không nằm tự động trong JSON body**, và broker không tự đọc `orderId` trong JSON để chọn queue. Exchange được chọn theo **lời gọi publish** và các binding đang tồn tại.

## 2. Gửi qua default exchange: dùng tên queue làm routing key

RabbitMQ cung cấp **default exchange** đặc biệt trong mỗi virtual host. Đây là một **direct exchange không có tên công khai** ở AMQP 0-9-1, được broker **khai báo sẵn**.

Các đặc điểm chính:

1. Tên khi gửi qua AMQP 0-9-1 là **chuỗi rỗng `""`**; không phải Java `null`, không phải chuỗi `"default"` và không phải tên queue.
2. Khi một queue được tạo, RabbitMQ **tự binding** queue đó với default exchange bằng **routing key chính là tên queue**.
3. Publisher có thể gửi message đến queue đã có chỉ bằng cách gọi publish với `exchange=""` và `routingKey=queueName`.
4. Default exchange **không dùng làm exchange tự khai báo/binding tùy ý**; nếu cần binding riêng, hãy tạo một named exchange.

```mermaid
flowchart LR
    P["Producer"] -->|"exchange = \"\"<br/>routing key = lab.publish.billing"| D{"Default exchange<br/>direct, tên rỗng"}
    D -->|"binding tự động<br/>key = lab.publish.billing"| Q[("lab.publish.billing")]
    Q --> C["Billing consumer"]
```

### 2.1. Một ví dụ ngắn bằng Java Client

```java
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;

// Giả định channel đã mở và có quyền tạo/publish.
String queueName = "lab.publish.billing";

channel.queueDeclare(queueName, true, false, false, null);

byte[] body = "invoice job #101"
        .getBytes(StandardCharsets.UTF_8);

// Chuỗi rỗng là DEFAULT EXCHANGE.
// Routing key phải trùng tên queue mà ta muốn gửi.
channel.basicPublish("", queueName, null, body);
```

Trong ví dụ, `queueDeclare` tạo queue nếu chưa tồn tại (hoặc kiểm tra khai báo tương đương nếu đã tồn tại). RabbitMQ tự tạo default binding cho queue đó. **Không cần `queueBind`**.

Đây là một lần publish qua default exchange, **không phải gửi dữ liệu trực tiếp vào socket của consumer**.

### 2.2. Điều gì xảy ra khi routing key không phải tên queue?

Giả sử broker chỉ có queue `lab.publish.billing`, nhưng publisher gửi:

```java
channel.basicPublish(
        "", "lab.publish.unknown", null,
        "test".getBytes(StandardCharsets.UTF_8));
```

Default exchange không tìm thấy queue có tên `lab.publish.unknown` nên message **không được định tuyến**. Nó **không tự tạo queue mới** chỉ vì publisher dùng một tên mới làm routing key.

- Nếu publish với `mandatory=false` và không có đường thay thế phù hợp, broker có thể loại message mà publisher không nhận được returned-message.
- Nếu dùng `mandatory=true` và xử lý callback `basic.return`, publisher có thể phát hiện không có queue nhận theo cơ chế định tuyến áp dụng.
- **Publisher confirm**, nếu được bật, không tự chứng minh message đã tới queue nghiệp vụ mong muốn; message bị trả về vẫn có thể được broker xác nhận publish.

Muốn nhận đúng queue, hãy kiểm tra **queue đã tồn tại trong đúng virtual host** và tên routing key **khớp tuyệt đối**; RabbitMQ không tự sửa tên hoặc bỏ qua sự khác biệt chữ hoa/chữ thường.

### 2.3. Khi nào default exchange phù hợp?

Default exchange thuận tiện khi:

- Một producer cần gửi **một job tới một queue đã biết tên**.
- Ứng dụng nhỏ hoặc lab muốn gửi/nhận tối giản, chưa cần routing topology tùy chỉnh.
- Producer và queue thuộc cùng ranh giới trách nhiệm, việc biết chính xác tên queue là chấp nhận được.
- Một job cần được **một trong các worker của queue** xử lý; worker có thể cạnh tranh đọc từ cùng queue.

Hạn chế quan trọng: producer **phụ thuộc trực tiếp tên queue**. Nếu sau này Notification và Analytics cũng cần nhận sự kiện đơn hàng độc lập, việc tiếp tục gửi vào tên queue Billing qua default exchange sẽ **không tự tạo bản sao cho họ**.

Tạo thêm consumer trên cùng queue không giải quyết bài toán pub/sub: họ trở thành **competing consumers** và chia nhau delivery. Muốn các nhóm nhận bản sao độc lập, cần **queue riêng cùng các binding** vào một exchange phù hợp.

## 3. Một điểm bảo mật đặc biệt: default exchange và `amq.default`

Đây là tình huống thực hành dễ gặp nếu bạn đã tạo tài khoản `lab_student` trong bài lab với quyền regex chỉ bao phủ những tài nguyên tên `lab.*`.

Khi RabbitMQ **kiểm tra quyền** đối với default exchange, tên rỗng `""` được ánh xạ thành tên logic **`amq.default`**. Do đó:

- Publisher vẫn gọi `basicPublish("", queueName, ...)`.
- Nhưng quyền **write** của tài khoản cần cho phép truy cập tài nguyên `amq.default`.
- Regex `^lab[.].*` **không** khớp `amq.default`; một publisher có thể bị `ACCESS_REFUSED` khi publish tới default exchange dù có quyền cấu hình/đọc queue `lab.publish.billing`.
- Mở rộng quyền **chỉ ở phạm vi cần thiết**, thay vì cấp `.*` cho tất cả tài nguyên.

Ví dụ quản trị **chỉ dành cho vhost lab `rabbitmq_lab`**:

```powershell
# Chạy khi quản trị một container RabbitMQ lab có tên rabbitmq-lab.
# Phạm vi: configure lab.*, write lab.* HOẶC amq.default, read lab.*.
docker exec rabbitmq-lab rabbitmqctl set_permissions -p rabbitmq_lab lab_student "^lab[.].*" "^(lab[.].*|amq[.]default)$" "^lab[.].*"

# Xác minh ba regex configure / write / read sau khi thay đổi.
docker exec rabbitmq-lab rabbitmqctl list_user_permissions lab_student
```

**Không chạy lệnh quản trị này trên broker sản xuất hoặc vhost dùng chung** chỉ để phục vụ bài học. Lệnh `set_permissions` đặt lại bộ ba regex của user trên vhost, vì vậy quản trị viên phải so sánh cấu hình hiện tại và bảo đảm không vô tình mất quyền cần thiết của ứng dụng khác. Nếu không có quyền quản trị, hãy nhờ người phụ trách lab cấp quyền hoặc thực hành phần named exchange trong phạm vi `lab.*` trước.

Tài liệu RabbitMQ về quyền truy cập giải thích cách ánh xạ này và cách regex tài nguyên được kiểm tra. Việc điều chỉnh user permissions có thể cần **kết nối lại** trước khi thay đổi được client nhận đầy đủ, do RabbitMQ có thể cache kết quả kiểm tra quyền.

## 4. Named exchange: tách publisher khỏi tên queue

Một **named exchange** là exchange được ứng dụng hoặc hạ tầng khai báo bằng một tên rõ ràng, ví dụ:

```text
lab.publish.events
```

Publisher gửi sự kiện đến exchange này với **routing key theo nghĩa nghiệp vụ**, chẳng hạn `commerce.order.created.v1`. Broker dùng các binding để quyết định những queue nào nhận message.

```mermaid
flowchart LR
    P["Order Service"] -->|"exchange=lab.publish.events<br/>key=commerce.order.created.v1"| E{"Topic exchange<br/>lab.publish.events"}
    E -->|"commerce.order.created.v1"| B[("lab.publish.billing")]
    E -->|"commerce.order.*.v1"| N[("lab.publish.notification")]
    E -->|"commerce.#"| A[("lab.publish.analytics")]
    B --> BC["Billing"]
    N --> NC["Notification"]
    A --> AC["Analytics"]
```

Đây là **một lần publish** nhưng có thể có **ba queue nhận bản sao logical** vì cả ba binding đều khớp routing key. Mỗi queue có consumer, acknowledgement và backlog riêng.

### 4.1. Trình tự đúng khi khai báo exchange tự tạo

1. **Declare exchange** với tên và loại xác định, ví dụ `topic`, `direct` hoặc `fanout`.
2. **Declare queue** cho từng nhóm nhận (hoặc xác nhận queue đã được hạ tầng tạo).
3. **Bind queue vào exchange** bằng routing key/pattern thích hợp.
4. Publisher gọi publish với **tên exchange đó**, routing key thích hợp và body/properties.
5. Consumer đọc từ **queue của nhóm**, không đọc trực tiếp exchange.

Ví dụ ngắn:

```java
import com.rabbitmq.client.BuiltinExchangeType;

channel.exchangeDeclare(
        "lab.publish.events", BuiltinExchangeType.TOPIC, true);
channel.queueDeclare(
        "lab.publish.billing", true, false, false, null);
channel.queueBind(
        "lab.publish.billing",
        "lab.publish.events",
        "commerce.order.created.v1");

channel.basicPublish(
        "lab.publish.events",          // Named exchange đã khai báo
        "commerce.order.created.v1",   // Routing key theo sự kiện
        null,
        "event payload".getBytes(StandardCharsets.UTF_8));
```

**Điểm mấu chốt:** tên queue `lab.publish.billing` **không xuất hiện trong lời gọi publish tới named exchange**. Publisher chỉ cần biết hợp đồng exchange/routing key; bên sở hữu topology có thể thay đổi queue đích/binding mà không bắt publisher đổi tên queue.

### 4.2. Chọn loại exchange cho yêu cầu cụ thể

| Loại | Cách so khớp | Khi nào phù hợp | Ví dụ |
|---|---|---|---|
| **Direct** | Routing key **bằng** binding key | Gửi job/command theo nhãn chính xác | `invoice.issue` |
| **Topic** | Pattern các từ, `*` đúng một từ và `#` không/nhiều từ | Các nhóm đăng ký những họ sự kiện khác nhau | `commerce.order.*.v1` |
| **Fanout** | Bỏ qua routing key, gửi tới mọi queue được bind | Mọi nhóm đăng ký cần cùng một thông báo | Maintenance notification |
| **Headers** | So khớp AMQP header theo binding arguments | Nhiều điều kiện metadata độc lập | `format=json` và `priority=high` |

RabbitMQ còn có các loại exchange mở rộng theo plugin/phiên bản. Với mô hình sự kiện nhiều dịch vụ và routing key theo cấu trúc, **topic exchange** là lựa chọn dễ minh họa và quản lý.

**Lưu ý:** `*` và `#` là wildcard ở **binding của topic exchange**, không có ý nghĩa wildcard ở direct exchange. Fanout không đọc routing key để quyết định queue nhận; headers exchange so khớp **AMQP headers**, không tự parse JSON body.

### 4.3. Sự khác biệt khi đổi topology

Với default exchange:

```text
Publisher → exchange "" + routing key "lab.publish.billing"
          → queue lab.publish.billing
```

Với topic exchange tự khai báo:

```text
Publisher → exchange "lab.publish.events"
          + routing key "commerce.order.created.v1"
          → binding(s) → one or more queues
```

Đổi tên queue Billing trong topology named exchange có thể chỉ cần thay binding và consumer, miễn hợp đồng routing giữ ổn định; còn khi dùng default exchange, **publisher phải đổi routing key** nếu tên queue thay đổi.

### 4.4. Exchange tự khai báo chưa chắc đã có queue nhận

`exchangeDeclare` chỉ tạo exchange. Nếu chưa có binding tới queue, một lần publish vẫn có thể **không được định tuyến**. Vì vậy cần kiểm tra **cả ba**: exchange tồn tại, queue tồn tại, binding khớp routing key.

Không nhầm **exchange durable** với **message durable**. Exchange durable là thuộc tính của chính exchange; tính bền vững của dữ liệu còn phụ thuộc queue, message persistence, confirms và cơ chế lưu trữ.

## 5. So sánh nhanh default exchange và named exchange

| Tiêu chí | Default exchange | Exchange tự khai báo |
|---|---|---|
| Giá trị `exchange` khi publish | `""` | Ví dụ `"lab.publish.events"` |
| Có cần ứng dụng declare exchange? | **Không**, broker đã tạo | **Có**, hoặc hạ tầng đã tạo trước |
| Routing key thông thường | **Đúng tên queue** | Tùy loại exchange và hợp đồng nghiệp vụ |
| Queue có binding tự động? | **Có**, bằng tên queue khi tạo | **Không**, cần binding phù hợp |
| Có thể thêm binding tùy ý vào exchange? | **Không** dùng như exchange thường | **Có**, theo đặc tính loại exchange |
| Một publish có thể tới nhiều queue không? | Đích theo tên queue trong vhost | **Có**, khi nhiều binding/queue khớp |
| Độ phụ thuộc của publisher | Gắn với **tên queue** | Gắn với **exchange + routing key** |
| Khi queue không tồn tại hoặc không khớp | Unroutable | Unroutable nếu không có đường phù hợp |
| Khi exchange không tồn tại | Không xảy ra với default exchange sẵn có | Broker có thể đóng channel với `404 NOT_FOUND` |
| Quyền với exchange | Kiểm tra `amq.default` | Kiểm tra tên exchange thực, ví dụ `lab.publish.events` |

**Không có lựa chọn “tốt nhất” cho mọi ứng dụng.** Nếu producer xử lý một công việc gắn với đúng queue, default exchange đơn giản và đủ dùng. Nếu nhiều dịch vụ cần các tập sự kiện độc lập, named exchange giúp giảm phụ thuộc vào tên queue và mở rộng topology có kiểm soát.

## 6. Thực hành Java Client: cùng một ứng dụng gửi theo hai cách

Bài lab sử dụng Java 17+ và dependency **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`), giả sử:

- Broker có listener AMQP 0-9-1 tại `localhost:5672`.
- Virtual host `rabbitmq_lab` tồn tại.
- User `lab_student` có quyền `configure/read/write` đối với tài nguyên tên bắt đầu bằng `lab.`.
- **Riêng phần default exchange**, write permission còn cần cho phép `amq.default` như phần 3. Nếu chưa có quyền, không chạy phép publish đó mà yêu cầu quản trị viên lab cấp đúng quyền.
- Biến môi trường `RABBITMQ_PASSWORD` có giá trị hợp lệ.

Để tránh đè lên topology của các bài trước, ví dụ sử dụng named exchange `lab.publish.events` và các queue riêng. **Không chạy trên queue production có dữ liệu quan trọng.**

### 6.1. Chương trình Java minh họa

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class PublishToTwoExchangesLab {
    private static final String EXCHANGE = "lab.publish.events";
    private static final String BILLING = "lab.publish.billing";
    private static final String NOTIFICATION = "lab.publish.notification";
    private static final String ANALYTICS = "lab.publish.analytics";
    private static final String EVENT_KEY = "commerce.order.created.v1";

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(20);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // A. Queue dành cho default exchange.
            channel.queueDeclare(BILLING, true, false, false, null);
            // RabbitMQ tự bind BILLING vào default exchange bằng tên queue.

            // B. Named topic exchange và các binding.
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                    NOTIFICATION, true, false, false, null);
            channel.queueDeclare(
                    ANALYTICS, true, false, false, null);

            channel.queueBind(BILLING, EXCHANGE, EVENT_KEY);
            channel.queueBind(
                    NOTIFICATION, EXCHANGE, "commerce.order.*.v1");
            channel.queueBind(
                    ANALYTICS, EXCHANGE, "commerce.#");

            // Xử lý trường hợp mandatory publish không có route.
            channel.addReturnListener(
                    (replyCode, replyText, exchange, routingKey,
                     properties, body) ->
                            System.err.printf(
                                    "RETURN code=%d exchange='%s'"
                                    + " key='%s' reason=%s%n",
                                    replyCode, exchange, routingKey,
                                    replyText));

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .deliveryMode(2)
                            .messageId("evt-101")
                            .type("commerce.order.created.v1")
                            .build();

            byte[] payload = """
                    {"eventId":"evt-101",
                     "orderId":"ord-9001",
                     "schemaVersion":1,
                     "totalVnd":125000}
                    """.getBytes(StandardCharsets.UTF_8);

            channel.confirmSelect();

            // C. Default exchange: queue name CHÍNH LÀ routing key.
            channel.basicPublish(
                    "", BILLING, true, props, payload);

            // D. Named topic exchange: routing key theo sự kiện.
            channel.basicPublish(
                    EXCHANGE, EVENT_KEY, true, props, payload);

            // E. Thử sai route trên exchange đã tồn tại.
            channel.basicPublish(
                    EXCHANGE, "warehouse.stock.low.v1",
                    true, props, payload);

            // F. Thử gửi qua default exchange tới queue không tồn tại.
            channel.basicPublish(
                    "", "lab.publish.queue-not-found",
                    true, props, payload);

            // Publisher confirms KHÁC với basic.return.
            channel.waitForConfirmsOrDie(10_000);
            System.out.println("Publish batch da duoc broker confirm");
        }
    }
}
```

**Tại sao đây là hai cách publish khác nhau?**

| Lệnh | `exchange` | `routingKey` | Cơ chế chọn queue |
|---|---|---|---|
| C | `""` | `lab.publish.billing` | Default binding theo **tên queue** |
| D | `lab.publish.events` | `commerce.order.created.v1` | Các binding của **topic exchange** |
| E | `lab.publish.events` | `warehouse.stock.low.v1` | Không khớp binding mẫu; dự kiến returned |
| F | `""` | `lab.publish.queue-not-found` | Không có queue tên đó; dự kiến returned |

Nếu lab sạch, chưa có message cũ và không có consumer đang chạy:

- Queue Billing nhận **hai message** từ C và D. Đây là **hai lần publish riêng**, dù body/`messageId` trong ví dụ giống nhau. RabbitMQ **không tự deduplicate theo `messageId`**.
- Queue Notification nhận **một message** từ D.
- Queue Analytics nhận **một message** từ D.
- Lệnh E và F không có đích, nên callback return có thể ghi nhận hai message không định tuyến được, giả sử không có binding/alternate exchange khác trong topology.

Kết quả thực tế có thể khác nếu queue đã có message, binding khác đang tồn tại hoặc consumer đang xử lý. Không nên dùng tổng số message trong queue làm phép kiểm duy nhất khi môi trường không sạch.

### 6.2. Hiểu từng bước trong mã

**`exchangeDeclare`** chỉ cần cho named exchange. Không viết `exchangeDeclare("", ...)` để “tạo” default exchange: nó đã được RabbitMQ khai báo sẵn và có tính chất đặc biệt.

**`queueDeclare`** được gọi trước publish nhằm bảo đảm queue đích đã tồn tại. Với default exchange, publisher **không cần gọi `queueBind`**; với named exchange, phải có binding đúng key/pattern.

**`basicPublish(exchange, routingKey, mandatory, properties, body)`** dùng chung API cho cả hai đường đi. Không có API riêng bắt buộc chỉ để “gửi trực tiếp queue”; sự khác biệt là **giá trị của tham số `exchange` và `routingKey`**.

**`mandatory=true`** yêu cầu returned message khi exchange không thể định tuyến tới queue theo cơ chế áp dụng. Callback nhận thông tin như exchange, routing key, mã trả về và lý do; ứng dụng thực tế phải **tổ chức lưu/ghi nhận hoặc retry có kiểm soát**, chứ không chỉ in log.

**`confirmSelect` + `waitForConfirmsOrDie`** cho phép publisher chờ broker xác nhận publish. Xác nhận có thể xảy ra ngay cả khi message đã được trả về vì không có route. Không được diễn giải dòng “broker confirm” là bằng chứng rằng Billing đã xử lý xong message.

**Lưu ý về dữ liệu trùng:** bài lab cố ý gửi cùng payload hai lần để minh họa kết quả. Nếu ứng dụng nghiệp vụ gửi lại sự kiện khi chưa nhận confirm, cần dùng `eventId` ổn định và xử lý idempotent ở consumer; không giả định broker bỏ message thứ hai vì `messageId` trùng.

### 6.3. Kiểm tra bằng RabbitMQ CLI

Nếu container RabbitMQ lab tên `rabbitmq-lab` và bạn có quyền sử dụng `rabbitmqctl`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name destination_kind routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name messages_ready messages_unacknowledged consumers
docker exec rabbitmq-lab rabbitmqctl list_user_permissions lab_student
```

Trong kết quả, hãy tìm:

- **Default exchange:** tên rỗng và type direct trong vhost.
- **Named exchange:** `lab.publish.events` có type topic.
- **Default binding:** một binding từ default exchange đến `lab.publish.billing` với routing key bằng tên queue.
- **Custom bindings:** ba binding của `lab.publish.events` đến Billing, Notification và Analytics.
- **Quyền `write`:** có cho phép `amq.default` khi thực hành default exchange không?
- **Queue depth:** sau publish, tổng `messages_ready` theo bảng dự đoán nếu chưa có consumer và không có dữ liệu cũ.

RabbitMQ Management UI cũng hỗ trợ xem topology nếu plugin quản trị được bật. Không nên dùng chức năng “Get messages” với chế độ ack/requeue thiếu cân nhắc trên queue đang phục vụ ứng dụng; việc đọc có thể thay đổi trạng thái delivery hoặc ảnh hưởng dữ liệu thực.

### 6.4. Gửi đến queue được broker đặt tên tự động

Một trường hợp đặc biệt: ứng dụng yêu cầu RabbitMQ sinh tên queue. Khi đó **không thể đoán tên để publish qua default exchange**; phải lấy tên trả về từ `queueDeclare`:

```java
// Ví dụ độc lập; cần quyền với queue server-named và default exchange.
String generatedQueue = channel.queueDeclare(
        "", false, true, true, null).getQueue();

channel.basicPublish(
        "", generatedQueue, null,
        "hello".getBytes(StandardCharsets.UTF_8));
```

Queue này là queue tạm (`exclusive=true` và `autoDelete=true`), được thiết kế cho một vòng đời connection/consumer cụ thể chứ không phải queue công việc bền vững. Việc dùng queue server-generated còn cần quyền phù hợp với tên dạng `amq.gen-...` và `amq.default`; regex chỉ cho phép `lab.*` có thể không đủ.

## 7. Cấu hình Spring AMQP theo cùng nguyên tắc

Spring Boot với dependency `spring-boot-starter-amqp` hỗ trợ `RabbitTemplate` để publish. Dù API che bớt việc làm việc trực tiếp với `Channel`, quy tắc vẫn giống nhau:

- Default exchange: gửi với `exchange=""`, routing key là **tên queue**.
- Named exchange: gửi với **tên exchange tự khai báo** và routing key nghiệp vụ, broker dùng **binding** để chọn queue.

### 7.1. Khai báo topology bằng Spring

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PublishLabTopology {
    @Bean
    Declarables eventTopology() {
        TopicExchange events =
                new TopicExchange("lab.publish.events", true, false);

        Queue billing =
                QueueBuilder.durable("lab.publish.billing").build();
        Queue notification =
                QueueBuilder.durable("lab.publish.notification").build();
        Queue analytics =
                QueueBuilder.durable("lab.publish.analytics").build();

        return new Declarables(
                events, billing, notification, analytics,
                BindingBuilder.bind(billing)
                        .to(events).with("commerce.order.created.v1"),
                BindingBuilder.bind(notification)
                        .to(events).with("commerce.order.*.v1"),
                BindingBuilder.bind(analytics)
                        .to(events).with("commerce.#")
        );
    }
}
```

RabbitMQ sẽ tự tạo **default binding** cho mỗi queue khi chúng được khai báo. Những lệnh `BindingBuilder` ở ví dụ trên là **binding bổ sung vào named exchange**, không phải binding default exchange.

Nếu Spring AMQP tự khai báo topology qua `RabbitAdmin`, mọi ứng dụng khai báo cùng tên tài nguyên phải thống nhất các thuộc tính. Nếu `lab.publish.events` đã tồn tại là **direct exchange** nhưng code yêu cầu **topic**, RabbitMQ có thể trả `PRECONDITION_FAILED` và đóng channel. Không đổi type của exchange đang hoạt động bằng cách declare lại cùng tên; cần migration với exchange mới.

### 7.2. Publisher dùng `RabbitTemplate.send`

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class PublishLabService {
    private final RabbitTemplate template;

    PublishLabService(RabbitTemplate template) {
        this.template = template;
    }

    void sendToDefaultExchange(String eventId, String json) {
        Message message = toJsonMessage(eventId, json);
        template.send("", "lab.publish.billing", message);
    }

    void sendToNamedExchange(String eventId, String json) {
        Message message = toJsonMessage(eventId, json);
        template.send(
                "lab.publish.events",
                "commerce.order.created.v1",
                message);
    }

    private Message toJsonMessage(String eventId, String json) {
        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding("utf-8");
        props.setMessageId(eventId);
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        return new Message(
                json.getBytes(StandardCharsets.UTF_8), props);
    }
}
```

Hai lời gọi khác nhau ở **exchange và routing key**; body byte/properties có thể giữ nguyên. Ví dụ nhận chuỗi JSON đầu vào để minh họa cách gửi: trong ứng dụng thực, cần **serialize DTO bằng JSON library** như Jackson, validate schema và không ghép JSON thủ công từ input chưa escape/kiểm soát.

Ngoài `send`, `RabbitTemplate.convertAndSend` có thể dùng một **MessageConverter** để tạo body. Nhưng converter chỉ xử lý mã hóa/đối tượng, **không tự thay** việc lựa chọn exchange, routing key và binding. Nếu gửi DTO dưới dạng JSON, phải cấu hình JSON converter phù hợp thay vì mặc nhiên cho rằng mọi object đều được chuyển thành JSON.

### 7.3. Cấu hình kết nối và xác nhận publish

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Các thuộc tính này thể hiện ý đồ **bật publisher confirms**, **cho phép returned message** và gửi theo chế độ `mandatory` qua `RabbitTemplate`. Để thực sự sử dụng tín hiệu này, ứng dụng phải đăng ký và xử lý **confirm callback/returns callback** hoặc dùng cơ chế tương đương của framework:

- `RabbitTemplate.setConfirmCallback(...)` để nhận trạng thái publisher confirm theo cấu hình.
- `RabbitTemplate.setReturnsCallback(...)` để nhận thông điệp bị trả về khi không có route theo `mandatory`.
- Trong môi trường nhiều publish đồng thời, dùng **CorrelationData** hoặc cơ chế tương quan phù hợp để biết kết quả của **từng lần publish**, không chỉ quan sát một log chung.

Khi cần cấu hình callback trong ứng dụng Spring Boot, hãy làm **một lần tại thành phần quản lý `RabbitTemplate`** để tránh các bean khác cùng thay callback gây xung đột. Nếu sử dụng template chung cho nhiều workflow, cần kiểm tra chính sách cấu hình callback/correlation theo phiên bản Spring AMQP.

**Cùng một cảnh báo như Java Client:** message không route được vẫn có thể được broker xác nhận thao tác publish; ứng dụng phải xử lý **cả returns và confirms**, và không xem hai tín hiệu này là consumer acknowledgement.

### 7.4. Consumer vẫn đọc từ queue, không đọc exchange

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class BillingEventConsumer {
    @RabbitListener(queues = "lab.publish.billing")
    public void handle(Message message) {
        String text = new String(
                message.getBody(), StandardCharsets.UTF_8);
        // Demo: production cần parse JSON, validate, xử lý idempotent.
        System.out.println("Billing received: " + text);
    }
}
```

Consumer Billing đọc cùng một queue, bất kể message đến đó qua **default exchange** hay **named exchange**. Để phân biệt chính xác nguồn, ứng dụng có thể xem thêm thông tin delivery envelope/headers/tracing khi thiết kế hợp đồng; nhưng **không nên dựa vào cách message được định tuyến** để bỏ qua validation schema hoặc idempotency.

Ở chế độ acknowledgement `AUTO` của Spring listener container, container thường ack khi listener hoàn thành thành công theo cấu hình. Nó **không đồng nghĩa** với AMQP `autoAck=true` gửi ack tức thì. Khi consumer lỗi, cần cấu hình retry/DLQ và phân biệt lỗi tạm thời với payload vĩnh viễn không hợp lệ.

## 8. Các lỗi thường gặp khi gửi message

### 8.1. Gửi tới default exchange nhưng queue không tồn tại

**Triệu chứng:** producer không gặp exception rõ ràng, nhưng consumer không nhận message. Nếu bật `mandatory`, có thể thấy return với lý do không có route.

**Nguyên nhân:** default exchange **không tự tạo queue theo routing key**. Không có queue `lab.publish.billing` thì lệnh:

```java
channel.basicPublish("", "lab.publish.billing", true, props, body);
```

không thể tự biến thành lệnh tạo queue. Kiểm tra tên queue, virtual host và thời điểm khai báo. Nếu queue có TTL hoặc auto-delete, nó có thể đã bị xóa trước khi publish.

### 8.2. Gửi vào named exchange chưa được khai báo

**Triệu chứng:** channel có thể đóng với lỗi `404 NOT_FOUND` khi publish tới tên exchange không tồn tại.

Ví dụ publisher gửi:

```java
channel.basicPublish(
        "lab.publish.missing-exchange",
        "commerce.order.created.v1",
        true,
        props,
        body);
```

Ở đây vấn đề khác với “exchange có tồn tại nhưng không có binding phù hợp”. Trong trường hợp **không có exchange**, broker không có đích publish hợp lệ và có thể đóng **channel**. Trong trường hợp **exchange đã có nhưng không định tuyến được**, returned-message handling mới là tín hiệu trọng tâm.

Để tránh lỗi khởi động, cần khai báo exchange trước hoặc để **hạ tầng tạo topology** rồi mới cho publisher hoạt động.

### 8.3. Có exchange và queue nhưng không có binding

**Triệu chứng:** named exchange được tạo và queue cũng tồn tại, publisher có thể nhận confirms nhưng message không vào queue dự kiến.

**Nguyên nhân:** thiếu binding, binding sai routing key hoặc exchange type khác so với giả định. Ví dụ với topic exchange:

```text
Publisher routing key : commerce.order.created.v2
Billing binding key   : commerce.order.created.v1
Kết quả               : Không khớp
```

Sửa bằng cách kiểm tra cả **exchange, queue, binding key, routing key và version hợp đồng**. Không tự ý thay binding thành `#` nếu consumer chưa hỗ trợ mọi loại message mà binding rộng có thể nhận.

### 8.4. `mandatory` không chứng minh mọi nhóm đã nhận đủ

Giả sử named exchange có ba queue Billing, Notification và Analytics. Một sự cố làm mất riêng binding Billing, nhưng hai queue còn lại vẫn có binding khớp.

Lúc này message được route tới **ít nhất một queue**, nên `mandatory=true` **không trả về message chỉ vì Billing bị thiếu**. Publisher confirm cũng không kiểm tra danh sách các consumer group mà ứng dụng mong đợi.

Muốn bảo đảm topology phù hợp hợp đồng, cần có **kiểm thử binding, giám sát queue/consumer, quy trình quản lý topology và cảnh báo khi thiếu subscription**. Không thể suy ra “mọi bên nhận đủ sự kiện” chỉ từ một confirm và không có basic.return.

### 8.5. Sai tên exchange/routing key

Các lỗi phổ biến:

- Gõ `"default"` thay vì `""`: RabbitMQ tìm **named exchange** `default`, không phải default exchange.
- Truyền `null` làm tên exchange: API không coi đó là cách chỉ default exchange; cần dùng **chuỗi rỗng** đúng giao thức.
- Gửi routing key `"commerce.order.created.v1"` vào **default exchange** trong khi queue có tên `lab.publish.billing`: không có tác dụng định tuyến vào queue Billing.
- Gửi routing key `lab.publish.billing` vào **topic exchange** nhưng chỉ có binding `commerce.order.created.v1`: không có queue khớp.
- Publisher/consumer kết nối **hai virtual host khác nhau**: các queue và exchange trùng tên ở hai vhost là các tài nguyên khác nhau.
- Khai báo exchange loại `direct` ở một service và `topic` ở service khác với **cùng tên**: có thể gặp `PRECONDITION_FAILED`.

### 8.6. `ACCESS_REFUSED` ở default exchange

**Triệu chứng:** queue `lab.publish.billing` tồn tại, user có `write` cho tên `lab.*`, nhưng publish qua `""` bị từ chối.

**Cách kiểm tra:** RabbitMQ sử dụng tên `amq.default` trong permission checks cho default exchange. User cần write permission bao phủ `amq.default`; đây là quyền khác với write permission cho named exchange `lab.publish.events`. Việc cấp quyền nên thực hiện bởi quản trị viên trong đúng virtual host và với phạm vi tối thiểu.

### 8.7. Publisher confirm báo thành công nhưng dữ liệu nghiệp vụ chưa được xử lý

Publisher confirm thể hiện xác nhận ở phía broker về thao tác publish theo cơ chế RabbitMQ. Nó **không đồng nghĩa**:

- Consumer đã được giao message.
- Consumer đã parse đúng JSON/schema.
- Consumer đã commit transaction dữ liệu.
- Mọi dịch vụ quan tâm đều đã xử lý.

Để kiểm tra xử lý nghiệp vụ, cần quan sát **consumer ack, kết quả nghiệp vụ, retry/DLQ và idempotency**. Một consumer có thể ack quá sớm hoặc xử lý xong nhưng mất kết nối trước ack, dẫn tới dữ liệu chưa hoàn tất hoặc redelivery.

## 9. Độ tin cậy khi publish theo hai cách

Việc chọn default hay named exchange chỉ thay đổi **đường định tuyến**, không tự giải quyết tính bền vững và xử lý trùng.

| Cơ chế | Mục đích | Có phụ thuộc loại exchange không? |
|---|---|---|
| **Exchange durable** | Exchange tự khai báo tồn tại qua restart phù hợp | Default exchange đã tồn tại; named exchange cần cấu hình |
| **Queue durable** | Tài nguyên queue có đặc tính bền vững | Không quyết định bởi tên exchange |
| **Message persistent** | Yêu cầu lưu message theo chế độ persistent của AMQP | Dùng properties khi publish qua cả hai cách |
| **Publisher confirms** | Broker xác nhận publish theo cơ chế confirm | Áp dụng cho cả default và named exchange |
| **`mandatory` / basic.return** | Phát hiện publish không có queue đích theo điều kiện áp dụng | Áp dụng cho cả hai đường |
| **Consumer acknowledgement** | Consumer xác nhận delivery theo chính sách | Diễn ra ở queue, không phụ thuộc exchange đã dùng |
| **Retry/dead-letter** | Xử lý lỗi tạm thời hoặc lỗi cần điều tra | Thiết kế ở queue/consumer và topology DLX |
| **Idempotency** | Tránh tác dụng phụ trùng khi gửi lại/redelivery | Trách nhiệm ứng dụng, không do exchange tự thực hiện |

### 9.1. Vì sao gửi lại có thể tạo message trùng?

Một trường hợp điển hình:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    participant C as Consumer
    P->>R: basic.publish (eventId=evt-101)
    Note over R: Broker nhận và có thể route vào queue
    R--xP: Confirm không tới do mất kết nối
    Note over P: Publisher không biết publish đã thành công chưa
    P->>R: Retry cùng eventId=evt-101
    R->>C: Delivery thứ nhất
    R->>C: Delivery thứ hai
    Note over C: Chống trùng trước khi tạo tác dụng phụ
```

Publisher phải có chính sách retry phù hợp, giới hạn tải và ghi nhận trạng thái chưa rõ kết quả. Consumer cần dùng **eventId** hoặc khóa nghiệp vụ đáng tin cậy để xử lý idempotent. Không nên tạo event ID hoàn toàn mới mỗi lần retry cho cùng một sự kiện nếu cơ chế chống trùng đang dựa vào ID đó.

### 9.2. Queue type và độ bền

Classic queue, quorum queue và stream có đặc tính lưu trữ/tiêu thụ khác nhau. Nếu cần chịu lỗi node cho tác vụ quan trọng, cân nhắc **quorum queue** trên cluster có đủ replica; nếu cần retention/replay theo offset, cân nhắc **stream**. **Không thể suy luận “default exchange kém bền hơn topic exchange”**: mức bảo đảm phụ thuộc cả cấu hình queue, publisher, consumer và broker/cluster.

### 9.3. Backpressure và giới hạn tải

Một named topic exchange định tuyến tới nhiều queue có thể tăng tổng lượng enqueue và dung lượng backlog so với một lần publish qua default exchange đến một queue. Mỗi queue chậm có thể giữ message riêng; tuy nhiên tất cả queue vẫn có thể chia sẻ CPU, RAM, disk và giới hạn tài nguyên trên cùng broker.

Để vận hành:

1. Đo publish rate, confirm latency, basic.return rate và lỗi publish.
2. Theo dõi `messages_ready`, `messages_unacknowledged`, consumer ack rate và số lần redelivery của từng queue.
3. Dùng prefetch, số consumer phù hợp, queue limits, backpressure và DLX theo nhu cầu.
4. Đừng dùng TTL/max-length như biện pháp “xóa bớt cho nhẹ” nếu nghiệp vụ yêu cầu không mất message.
5. Khi broker phát tín hiệu flow control hoặc memory/disk alarms, publisher cần tôn trọng giới hạn và xử lý trạng thái gửi có kiểm soát.

## 10. Chuyển từ default exchange sang named exchange an toàn

Ban đầu, Order Service gửi thẳng queue Billing:

```java
channel.basicPublish(
        "", "lab.publish.billing", props, payload);
```

Khi Notification và Analytics cũng cần sự kiện, thay vì để ba dịch vụ đọc cạnh tranh trên queue Billing, có thể chuyển dần sang named topic exchange.

### Các bước đề xuất

1. **Xác định hợp đồng sự kiện**: ví dụ `commerce.order.created.v1`, JSON UTF-8 và `eventId` ổn định.
2. **Tạo exchange mới** `lab.publish.events` loại topic, với các thuộc tính phù hợp.
3. **Khai báo queue riêng** cho Billing, Notification, Analytics; bind các queue vào named exchange với các pattern mỗi nhóm hỗ trợ.
4. **Kiểm thử đường mới** bằng event lab riêng, quan sát message ở từng queue và returns/confirms.
5. **Chuyển publisher** từ `exchange=""` và key bằng tên queue sang `exchange="lab.publish.events"` cùng routing key nghiệp vụ.
6. **Theo dõi chuyển tiếp**: backlog, tình trạng consumer, duplicates và message ở DLQ; xác định producer nào còn publish đường cũ.
7. **Ngừng đường cũ có kế hoạch**, sau khi xác nhận không còn producer/consumer phụ thuộc và dữ liệu tồn đọng đã được xử lý.

```mermaid
flowchart TD
    A["Ban đầu: default exchange → Billing queue"] --> B["Tạo topic exchange và các queue/binding"]
    B --> C["Kiểm thử định tuyến, hợp đồng và quyền"]
    C --> D["Chuyển publisher sang named exchange"]
    D --> E["Theo dõi confirms, returns, queue depth, DLQ"]
    E --> F["Loại bỏ phụ thuộc đường cũ khi an toàn"]
```

**Cảnh báo về dual-publish:** nếu trong giai đoạn chuyển tiếp publisher gửi cùng event đến **cả default và named exchange**, queue Billing có thể nhận **hai message cùng eventId** (một từ mỗi lần publish). Các queue của những nhóm mới có thể nhận một bản. Phải có idempotency và quy tắc chuyển tiếp trước khi dual-publish.

**Cảnh báo về lịch sử:** tạo queue Notification hôm nay **không tự phát lại** sự kiện mà Billing đã nhận/ack tuần trước. Nếu nghiệp vụ yêu cầu dữ liệu quá khứ, cần backfill từ nguồn có thể replay (event store, outbox hoặc stream retention phù hợp).

### Phương án khi chưa thể chuyển producer

Nếu producer cũ chưa thể sửa ngay, không nên tự suy luận RabbitMQ sẽ chuyển những message từ default exchange đến một fanout/topic exchange. Cần xây dựng một **bridge** có quản lý trạng thái và ack (consumer đọc queue cũ, publish sang exchange mới), hoặc thay đổi kiến trúc theo kế hoạch; bridge cũng cần confirms, idempotency và tránh xử lý lặp với consumer đang nhận queue cũ.

Đây là mô hình migration có nhiều rủi ro hơn chuyển trực tiếp publisher, đặc biệt khi queue cũ đang có worker nghiệp vụ. Phải xác định ai có quyền consume queue cũ và cách đảm bảo không tranh giành delivery sai mục đích.

## 11. Ma trận kiểm thử hai cách publish

| Trường hợp | Điều kiện | Kết quả mong đợi |
|---|---|---|
| Default, queue có tồn tại | `exchange=""`, key đúng tên queue | Queue tương ứng nhận message |
| Default, queue không tồn tại | `exchange=""`, key sai, `mandatory=true` | Message không route được; có `basic.return` theo điều kiện áp dụng |
| Named topic, binding exact | Exchange và queue đã có, key khớp | Queue đã bind nhận message |
| Named topic, ba binding phù hợp | Một key khớp ba queue | Ba queue nhận bản sao logical của lần publish |
| Named topic, không binding khớp | Exchange tồn tại, `mandatory=true` | Message bị returned nếu không có route khác |
| Named exchange không tồn tại | Publisher publish tên sai | Có thể nhận `404 NOT_FOUND` và channel bị đóng |
| Hai binding cùng khớp **một queue** | Một lần publish | Không tạo hai bản sao chỉ vì hai binding khớp |
| Default thiếu quyền `amq.default` | User chỉ được write `lab.*` | Có thể `ACCESS_REFUSED`, cần cấp quyền tối thiểu đúng |
| Publisher bật confirms | Broker ack publish | Không suy ra consumer đã xử lý |
| Dual-publish cùng event | Default và named đều route vào Billing | Có thể tạo hai message, cần deduplicate |
| Named topic thay schema V1 → V2 | Queue chỉ bind V1 | Không nhận V2 nếu không thêm binding phù hợp |
| Sai virtual host | Queue chỉ có ở vhost khác | Không được định tuyến tới queue ở vhost khác |

Khi kiểm thử, ghi nhận **eventId, exchange, routing key, các queue dự kiến, returns, confirms và kết quả nghiệp vụ**. Tránh chỉ nhìn queue depth sau khi consumer đang chạy vì message có thể đã được tiêu thụ/ack.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Default exchange có phải là một exchange mà ứng dụng cần gọi `exchangeDeclare("default", ...)` để tạo?

**Đáp án:** Không. RabbitMQ khai báo sẵn default exchange, có tên rỗng `""` khi publish qua AMQP 0-9-1.

**Câu 2.** Muốn gửi đến queue `lab.publish.billing` qua default exchange, routing key phải là gì?

**Đáp án:** `lab.publish.billing`, trùng **chính xác tên queue**.

**Câu 3.** Khi gửi qua default exchange, có cần `queueBind` không?

**Đáp án:** Không. Queue được tự động bind vào default exchange theo tên queue khi tạo.

**Câu 4.** Một producer có thể gửi một sự kiện đến Billing, Notification và Analytics chỉ bằng một lần publish vào named topic exchange không?

**Đáp án:** Có, nếu ba queue được binding với những key/pattern đều khớp routing key của lần publish đó.

**Câu 5.** Vì sao dùng `mandatory=true` không chứng minh Billing nhận đủ nếu Notification vẫn nhận?

**Đáp án:** Mandatory return chỉ xử lý trường hợp không có queue đích theo cơ chế áp dụng; nếu một queue khác vẫn nhận message, việc thiếu binding Billing không nhất thiết tạo return.

**Câu 6.** Publisher confirm cho biết consumer đã hoàn thành transaction database chưa?

**Đáp án:** Chưa. Confirm và consumer acknowledgement/kết quả nghiệp vụ là các tầng khác nhau.

**Câu 7.** Tài khoản chỉ có write permission theo regex `^lab[.].*` có chắc publish được vào default exchange không?

**Đáp án:** Không. Khi kiểm tra quyền, RabbitMQ dùng tên `amq.default` cho default exchange; regex đó không bao phủ tên này.

**Câu 8.** Một message có `messageId` trùng message trước có chắc bị broker bỏ qua khi publish lần hai không?

**Đáp án:** Không. RabbitMQ không tự deduplicate mọi message theo `messageId`; cần xử lý chống trùng ở tầng ứng dụng/thiết kế chuyên biệt.

**Câu 9.** Vì sao không thể chỉ tạo queue Notification rồi để nó đọc toàn bộ event trước đây?

**Đáp án:** Queue thông thường nhận message được định tuyến **sau khi queue/binding tồn tại**; muốn lịch sử cần nguồn replay/backfill phù hợp.

## 13. Bài tập thực hành

### Bài 1 — Gửi qua default exchange

Tạo queue `lab.publish.work`. Gửi một message `job-001` bằng Java Client với:

```text
exchange    = ""
routingKey  = "lab.publish.work"
body        = "job-001" (UTF-8 bytes)
```

Quan sát queue bằng Management UI hoặc CLI. Thay routing key thành `lab.publish.missing` rồi bật `mandatory` và return callback. **Kết quả kỳ vọng:** lần đầu vào queue; lần thứ hai không có queue đích và có thể bị trả về.

### Bài 2 — Định tuyến theo sự kiện

Tạo topic exchange `lab.publish.events` và ba queue như phần 6. Gửi:

```text
commerce.order.created.v1
commerce.order.cancelled.v1
commerce.payment.failed.v1
```

**Dự đoán:** `created.v1` đến Billing, Notification, Analytics; `cancelled.v1` đến Notification và Analytics; `payment.failed.v1` chỉ đến Analytics.

### Bài 3 — Thử quyền của default exchange

Trong vhost lab cô lập, đối chiếu quyền user chỉ được `^lab[.].*` với user được cấp thêm write cho `amq.default`. Thử publish qua `""` và named exchange `lab.publish.events`. Ghi lại sự khác biệt, **không thay quyền trên broker production**.

**Gợi ý:** tên được kiểm tra quyền khác nhau: `amq.default` cho default exchange và tên exchange thực cho named exchange.

### Bài 4 — Chuyển đổi không làm lập hóa đơn trùng

Thiết kế lộ trình từ `basicPublish("", "lab.publish.billing", ...)` sang `basicPublish("lab.publish.events", "commerce.order.created.v1", ...)`. Xác định lúc nào cần tạo queue/binding, khi nào sửa publisher, có dual-publish không và cách consumer deduplicate theo `eventId`.

**Gợi ý:** nếu cùng event đi vào Billing qua cả hai đường, Billing không được lập hai hóa đơn; cần dedupe ổn định và theo dõi xác nhận xử lý.

### Bài 5 — Phân biệt return, confirm, ack

Thử trong lab:

1. Publish tới exchange có binding khớp.
2. Publish tới exchange có thật nhưng không có binding khớp, bật `mandatory=true`.
3. Publish tới named exchange sai tên.
4. Consumer đọc nhưng không ack và mất kết nối.

**Kết quả kỳ vọng:** (1) broker có thể confirm và queue nhận; (2) callback return báo unroutable khi áp dụng, confirm không đủ; (3) channel có thể bị đóng với `404 NOT_FOUND`; (4) delivery có thể bị redeliver khi consumer/connection thay đổi.

## 14. Tài liệu tham khảo

Để đối chiếu cú pháp và hành vi theo phiên bản RabbitMQ/Spring AMQP đang dùng:

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): default exchange, named exchange và binding.
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts): exchange, queue, routing key và auto-binding.
- [RabbitMQ — Authentication and Authorisation](https://www.rabbitmq.com/docs/access-control): resource permissions và tên `amq.default`.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publisher confirms, unroutable messages và publish handling.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicPublish`, channel và xử lý publisher confirms/returns.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, queue/exchange/binding và publisher confirms/returns.

## 15. Tổng kết

Đối với **default exchange**, publisher truyền `exchange=""` và **routing key bằng tên queue**. RabbitMQ đã tạo sẵn exchange và tự binding các queue theo tên; đây là cách đơn giản để gửi job đến một queue cụ thể, nhưng publisher bị phụ thuộc vào tên queue. Khi làm lab với user có quyền hạn chế, nhớ **quyền write cho `amq.default`** dù API dùng tên exchange rỗng.

Đối với **exchange tự khai báo**, ứng dụng/hạ tầng tạo **named exchange**, queue và **binding**. Publisher gửi bằng **tên exchange và routing key theo hợp đồng nghiệp vụ**; một lần publish có thể tới nhiều queue tùy binding, phù hợp hệ thống tích hợp có nhiều dịch vụ độc lập. Cả hai cách đều cần xử lý publisher confirms và unroutable returns khi thích hợp, đồng thời kết hợp consumer acknowledgements, retry/dead-letter, idempotency, queue type, giới hạn tải, phân quyền và giám sát để xây dựng luồng nhắn tin bất đồng bộ đáng tin cậy.
