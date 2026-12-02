# Lập bảng kiểm định tuyến trước khi triển khai RabbitMQ

Trong hệ thống nhắn tin bất đồng bộ, cấu hình RabbitMQ **có thể hợp lệ về cú pháp nhưng sai về nghiệp vụ**: exchange tồn tại, các queue đều được tạo, publisher nhận confirm, tuy nhiên sự kiện thanh toán lại không đến queue đối soát; hoặc một binding quá rộng khiến dịch vụ nhận cả những sự kiện không có quyền xử lý. Những lỗi này thường khó phát hiện bằng cách chỉ nhìn sơ đồ hoặc thử publish một message duy nhất.

**Bảng kiểm định tuyến (routing verification matrix)** biến yêu cầu “message nào phải đến đâu, không được đến đâu” thành các trường hợp thử nghiệm có thể kiểm chứng trước khi triển khai. Bài thuộc chương **Topology và định tuyến** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, sử dụng kiến thức exchange, queue, binding, routing key, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retry/dead-letter, giới hạn tải, bảo mật và vận hành cluster.

> **Phạm vi:** Chủ yếu dùng AMQP 0-9-1 với direct, topic, fanout và headers exchange. Bảng kiểm định tuyến mô tả **queue đích của một lần publish theo topology đã biết**, không tự chứng minh toàn bộ quá trình xử lý nghiệp vụ đạt exactly-once. Mọi thử nghiệm có thao tác publish/consume nên chạy trên **broker hoặc vhost kiểm thử được cách ly**, không làm thay đổi dữ liệu thật.

## 1. Vì sao cần bảng kiểm định tuyến?

Giả sử dịch vụ `orders-api` phát `order.paid` đến exchange `orders.events` và đội vận hành kỳ vọng ba nhóm nhận được:

- **Billing:** tạo hóa đơn.
- **Fulfillment:** chuẩn bị giao hàng.
- **Audit:** ghi lại sự kiện phục vụ kiểm toán.

Một publisher gọi `basic.publish` thành công không đủ để xác nhận cả ba queue đã được cấu hình đúng. Chẳng hạn binding của Audit bị xóa trong quá trình deploy nhưng hai queue còn lại vẫn khớp; message không bị coi là **hoàn toàn unroutable**, nên `mandatory=true` không nhất thiết tạo returned message. Publisher confirm cũng **không** báo danh sách các queue nghiệp vụ được kỳ vọng.

```mermaid
flowchart LR
    P[Orders API] -->|order.paid| X["Topic exchange<br/>orders.events"]
    X -->|order.paid| B["billing.jobs"]
    X -->|order.paid| F["fulfillment.jobs"]
    X -->|order.#| A["audit.jobs"]
    X -->|order.eu.*| E["europe.jobs"]
    B --> BC[Billing consumer]
    F --> FC[Fulfillment consumer]
    A --> AC[Audit consumer]
    E --> EC[EU consumer]
```

Nếu routing key là `order.paid`, queue `europe.jobs` **không** được nhận; nếu là `order.eu.paid`, `europe.jobs` và `audit.jobs` mới là những queue phù hợp trong sơ đồ này.

Một bảng kiểm định tuyến tốt trả lời đồng thời:

1. **Đầu vào:** exchange nào, type nào, vhost nào, routing key và headers nào?
2. **Đầu ra bắt buộc:** những queue nào **phải** nhận một bản sao cho một lần publish?
3. **Đầu ra bị cấm:** những queue nào **không được** nhận?
4. **Trường hợp không có tuyến:** liệu message phải bị trả lại, đi alternate exchange hay được phép bỏ?
5. **Điều kiện triển khai:** topology hiện tại, version, quyền và cấu hình nào phải được xác minh trước khi chạy producer?

## 2. Đầu tiên phải ghi lại hợp đồng topology

Trước khi lập các hàng test, cần **chụp lại topology mong muốn**. Tối thiểu gồm exchange, queue và binding trong đúng vhost. Không suy đoán topology từ tên thư mục, tên bean hay từ hành vi của một consumer đang chạy.

### 2.1. Bảng exchange

| Vhost | Exchange | Type | Durable | Auto-delete | Vai trò |
| --- | --- | --- | --- | --- | --- |
| `/orders` | `orders.events` | `topic` | `true` | `false` | Sự kiện vòng đời đơn hàng |
| `/orders` | `payments.commands` | `direct` | `true` | `false` | Lệnh thanh toán có routing key chính xác |
| `/orders` | `system.broadcast` | `fanout` | `true` | `false` | Thông báo chung tới các nhóm nhận |

Ví dụ các bảng này là **topology giả định dùng trong bài**, không phải định nghĩa có sẵn của RabbitMQ. Khi triển khai thật còn cần kiểm tra `internal`, `arguments` (đặc biệt alternate exchange) và chính sách cấu hình theo môi trường.

### 2.2. Bảng binding nguồn–đích

| Source exchange | Destination queue | Binding key | Ý định nghiệp vụ |
| --- | --- | --- | --- |
| `orders.events` (topic) | `billing.jobs` | `order.paid` | Billing xử lý thanh toán |
| `orders.events` (topic) | `billing.jobs` | `order.refunded` | Billing xử lý hoàn tiền |
| `orders.events` (topic) | `fulfillment.jobs` | `order.paid` | Fulfillment bắt đầu chuẩn bị hàng |
| `orders.events` (topic) | `audit.jobs` | `order.#` | Audit theo dõi mọi sự kiện thuộc nhóm order |
| `orders.events` (topic) | `audit.jobs` | `order.*` | Binding **chồng lấn**, dùng để thử dedup routing |
| `orders.events` (topic) | `europe.jobs` | `order.eu.*` | Xử lý các sự kiện đơn hàng khu vực EU |
| `payments.commands` (direct) | `capture.jobs` | `payment.capture` | Xử lý lệnh capture |
| `system.broadcast` (fanout) | `service-a.notice` | _(bỏ qua key)_ | Nhận thông báo toàn hệ thống |
| `system.broadcast` (fanout) | `service-b.notice` | _(bỏ qua key)_ | Nhận thông báo toàn hệ thống |

Trong bảng, `order.#` và `order.*` cùng trỏ tới `audit.jobs`. Khi hai binding cùng khớp một message, RabbitMQ vẫn đưa **một bản sao vào queue đó cho lần publish tương ứng**, không phải hai bản sao vì có hai đường binding. Binding chồng lấn thường là dấu hiệu cần xem lại, nhưng có thể đưa vào test để đảm bảo không hiểu sai định tuyến.

### 2.3. Những metadata đi kèm hợp đồng

Cùng một binding key nhưng khác **exchange type** sẽ có hành vi khác: direct match đúng chuỗi, topic match từng từ và wildcard, fanout bỏ qua key. Do đó phải lưu kèm:

- **Vhost:** cùng một exchange name ở hai vhost là hai tài nguyên khác nhau.
- **Exchange type:** direct/topic/fanout/headers và arguments liên quan.
- **Binding target:** queue hay exchange đích; nếu có exchange-to-exchange binding phải tính cả đường đi gián tiếp.
- **Binding key/arguments:** topic patterns, header matching, alternate exchange.
- **Queue properties:** type, durable, auto-delete/exclusive, DLX, TTL, max-length hoặc policies có thể ảnh hưởng khả năng quan sát.
- **Chủ sở hữu:** team nào chịu trách nhiệm quản lý exchange, queue và binding, phiên bản topology nào đang được deploy.

Chỉ khi các thông tin này rõ ràng, bảng kiểm định tuyến mới có đủ dữ liệu để tính kết quả đúng.

## 3. Tạo routing matrix có kết quả mong đợi cụ thể

Quy ước trong bảng dưới đây: chữ **✓** nghĩa là *queue phải nhận đúng một message cho một lần publish*; dấu **—** nghĩa là *queue không được nhận message từ lần publish đó*. Mỗi hàng kiểm tra **một lần gửi**, không tính retry và redelivery.

### 3.1. Ma trận cho topic exchange `orders.events`

| Test ID | Routing key | `billing.jobs` | `fulfillment.jobs` | `audit.jobs` | `europe.jobs` | Ghi chú |
| --- | --- | :---: | :---: | :---: | :---: | --- |
| T01 | `order.paid` | ✓ | ✓ | ✓ | — | Audit khớp **hai** binding nhưng vẫn chỉ có một bản sao |
| T02 | `order.refunded` | ✓ | — | ✓ | — | Fulfillment không xử lý hoàn tiền |
| T03 | `order.shipped` | — | — | ✓ | — | Audit nhận mọi `order.#` |
| T04 | `order.eu.paid` | — | — | ✓ | ✓ | `order.*` không khớp ba từ |
| T05 | `order.eu.shipped` | — | — | ✓ | ✓ | EU route theo `order.eu.*` |
| T06 | `order.eu.paid.extra` | — | — | ✓ | — | `*` khớp **một** từ, không phải hai |
| T07 | `order` | — | — | ✓ | — | `#` có thể khớp **không từ bổ sung** |
| T08 | `payment.paid` | — | — | — | — | Không binding nào khớp: hoàn toàn unroutable |
| T09 | `orderline.paid` | — | — | — | — | Tránh nhầm prefix chuỗi với từ `order` |

Ma trận này đã bao gồm:

- **Happy paths:** T01, T02.
- **Đường đi chọn lọc:** T03–T05.
- **Biên wildcard:** T06, T07, T09.
- **Trường hợp âm tính:** T08.
- **Binding chồng lấn:** T01 và T02 tại `audit.jobs`.

Không tạo test bằng cách chỉ so sánh chuỗi `startsWith("order")`: topic exchange chia routing key theo **dấu chấm**, `order.*` và `order.#` không tương đương một phép prefix match tùy ý.

### 3.2. Viết tập queue đích như một hợp đồng

Bảng có thể biểu diễn ngắn bằng tập đích:

```text
T01  order.paid           -> {billing.jobs, fulfillment.jobs, audit.jobs}
T02  order.refunded       -> {billing.jobs, audit.jobs}
T03  order.shipped        -> {audit.jobs}
T04  order.eu.paid        -> {audit.jobs, europe.jobs}
T05  order.eu.shipped     -> {audit.jobs, europe.jobs}
T06  order.eu.paid.extra  -> {audit.jobs}
T07  order               -> {audit.jobs}
T08  payment.paid         -> {}
T09  orderline.paid       -> {}
```

Ký hiệu `{}` nghĩa là **không queue nào** thuộc topology được xét nhận message, giả định **không có alternate exchange** hay đường routing phụ khác. Nếu tồn tại alternate exchange, phải mở rộng bảng tới những queue nhận thông qua nó.

**Vì sao kiểm cả queue không được nhận?** Một bảng chỉ kiểm tra Billing **có** nhận `order.paid` có thể bỏ sót việc `analytics.jobs` vô tình nhận cả dữ liệu thanh toán nhạy cảm do binding quá rộng. Kiểm thử negative paths giúp phát hiện **over-routing** cũng như **under-routing**.

## 4. Ma trận phải xét đúng loại exchange

### 4.1. Direct exchange: khớp chính xác

Với `payments.commands` (direct) và binding `payment.capture` → `capture.jobs`:

| Routing key | `capture.jobs` phải nhận? | Diễn giải |
| --- | :---: | --- |
| `payment.capture` | ✓ | Khớp chính xác |
| `payment.capture.eu` | — | Direct không khớp theo prefix |
| `payment.*` | — | Dấu `*` trong routing key không tự trở thành wildcard |
| `payment.cancel` | — | Không có binding cùng key |

### 4.2. Fanout exchange: bỏ qua routing key

Với `system.broadcast` có bindings tới `service-a.notice` và `service-b.notice`:

| Routing key khi publish | `service-a.notice` | `service-b.notice` |
| --- | :---: | :---: |
| Chuỗi rỗng `""` | ✓ | ✓ |
| `anything` | ✓ | ✓ |
| `order.paid` | ✓ | ✓ |

Fanout dùng **binding nào tồn tại** để chọn queue đích và **không lọc theo routing key**. Nếu một queue thứ ba chưa được bind, nó không tự nhận message chỉ vì thuộc cùng vhost.

### 4.3. Headers exchange: phải kiểm cả message properties

Với headers exchange, điều kiện routing đến từ **headers** và các binding arguments như `x-match=all` hoặc `x-match=any` theo cấu hình. Ví dụ:

```text
Exchange: documents.headers (headers)

Binding tới reports.pdf:
  x-match = all
  documentType = report
  format = pdf

Binding tới reports.any:
  x-match = any
  documentType = report
  format = pdf
```

| Headers của message | `reports.pdf` (`all`) | `reports.any` (`any`) |
| --- | :---: | :---: |
| `documentType=report`, `format=pdf` | ✓ | ✓ |
| `documentType=report`, `format=csv` | — | ✓ |
| `documentType=invoice`, `format=pdf` | — | ✓ |
| `documentType=invoice`, `format=csv` | — | — |

Không chỉ kiểm routing key với headers exchange; test phải truyền **headers thực tế** theo kiểu dữ liệu phù hợp (string, number, boolean...). Kiểu giá trị và cách biểu diễn có thể làm hai header không khớp dù log nhìn tương tự nhau.

## 5. Xác định phạm vi và tiêu chí PASS/FAIL

Một test tuyến nên lưu ít nhất:

| Trường test case | Ví dụ | Tại sao cần? |
| --- | --- | --- |
| ID | `T01` | Dễ truy vết khi CI thất bại |
| Vhost | `/orders` | Không kiểm nhầm môi trường |
| Source exchange/type | `orders.events` / `topic` | Xác định thuật toán routing |
| Routing key + headers | `order.paid` | Đầu vào của định tuyến |
| `messageId`/`eventId` | `routing-test-T01-...` | Phân biệt message kiểm thử và message khác |
| Expected destinations | Billing, Fulfillment, Audit | Queue **phải** nhận |
| Forbidden destinations | Europe | Queue **không được** nhận |
| Unroutable expected? | Không | Kiểm tra `basic.return` khi `mandatory=true` |
| Expected count per queue | `1` hoặc `0` | Phát hiện routing chồng lấn bị hiểu sai |
| Test setup/cleanup | Vhost và queue tạm riêng | Tránh làm bẩn production |

Tiêu chí **PASS** cho một lần publish trong môi trường kiểm thử cách ly:

1. Broker chấp nhận publish theo publisher confirm, hoặc báo tình trạng phù hợp với ca lỗi đang thử.
2. **Mỗi queue kỳ vọng** có đúng một bản sao của message mang `eventId`/`messageId` đó.
3. **Mỗi queue không kỳ vọng** không có message mang định danh đó.
4. Trường hợp không có tuyến nhận được `basic.return` khi bật `mandatory=true`, **nếu không có alternate exchange** và giao thức hỗ trợ cách kiểm tra này.
5. Sau test, queue không còn dữ liệu test tồn đọng và topology test được dọn theo quyền kiểm thử.

Trong hệ thống thật, **publisher confirm không đồng nghĩa toàn bộ consumer đã xử lý xong**. Chỉ so sánh số bản sao routing trong kiểm thử chưa đủ để đảm bảo idempotency, tính toàn vẹn của payload, retry hay bảo mật của ứng dụng.

## 6. Thiết kế bộ kiểm thử routing trước khi deploy

Một **routing contract test** có hai tầng bổ sung cho nhau:

1. **Kiểm tra tĩnh (static topology check):** so sánh định nghĩa exchange, queue, binding mong muốn với topology thực tế hoặc với file khai báo dùng trong pipeline triển khai. Mục tiêu là phát hiện sai type, thiếu binding, dư binding, sai vhost hoặc tham số.
2. **Kiểm tra tích hợp (broker routing test):** trên RabbitMQ test, tạo topology, publish message có định danh riêng và kiểm tra queue đích. Mục tiêu là kiểm chứng **hành vi định tuyến thực sự**, bao gồm các trường hợp khớp/chồng lấn và không khớp.

Hai tầng không thay thế nhau. Kiểm tra tĩnh có thể phát hiện **thiếu queue Audit** dù message vẫn route tới Billing; kiểm thử publish/consume xác nhận broker diễn giải `*`, `#` và binding đúng như hợp đồng.

### 6.1. Quy trình tích hợp an toàn

```mermaid
flowchart TD
    A[Chuẩn bị routing matrix] --> B[Khởi tạo broker/vhost test cách ly]
    B --> C[Khai báo exchange, queue và bindings]
    C --> D[Kiểm tra thuộc tính topology]
    D --> E[Publish một case với messageId duy nhất]
    E --> F[Chờ publisher confirm, ghi nhận returned message]
    F --> G[Đọc message từ từng queue test]
    G --> H{Tập queue và số bản sao đúng?}
    H -->|Có| I[PASS case, chạy case tiếp]
    H -->|Không| J[FAIL và xuất diff expected/actual]
    I --> K{Còn case?}
    K -->|Có| E
    K -->|Không| L[Dọn topology test, xuất báo cáo]
```

**Không chạy các bước `basicGet`, purge hoặc delete trên queue production** chỉ để kiểm routing. `basicGet` thực sự có thể lấy message ra khỏi queue, còn purge/delete có thể xóa dữ liệu nghiệp vụ. Bộ test nên sử dụng **vhost cô lập, exchange/queue riêng hoặc broker/container test được cấp quyền**, và không có consumer nghiệp vụ cạnh tranh lấy message thử.

### 6.2. Tránh kết quả sai do dữ liệu test cũ

Mỗi ca cần một `messageId`/`eventId` duy nhất. Có thể dùng một trong hai chiến lược:

- **Tạo topology mới cho từng lần chạy** bằng hậu tố ngẫu nhiên; không để message từ lần chạy cũ trong queue.
- **Dùng topology cô lập cố định** và bảo đảm tất cả queue đã rỗng trước test, sau đó kiểm tra message bằng ID. Không dùng cách này khi những ứng dụng khác có thể publish vào cùng queue.

Chờ **publisher confirm** giúp biết broker đã chấp nhận publish theo cơ chế tương ứng, nhưng không nên dùng `Thread.sleep(100)` rồi coi queue không có message là bằng chứng mạnh. Kiểm tra queue phải dựa trên **sự đồng bộ phù hợp**, timeout hợp lý, snapshot topology và việc không có consumer khác tranh chấp.

### 6.3. Phân biệt kiểm tra một bản sao và kiểm tra xử lý nghiệp vụ

Trong test định tuyến, có thể kiểm tra qua `basic.get` khi queue test không có consumer. Sau khi nhận đúng payload/ID, test **ACK** để dọn queue. Ở môi trường production, consumer có thể nhận và ACK nhanh làm `messages_ready` bằng 0, dù routing hoàn toàn đúng; khi đó phải dùng tracing, event ID, consumer metrics và log kết quả nghiệp vụ thay vì so độ sâu queue.

## 7. Ví dụ Java client: kiểm tra nhiều queue và binding chồng lấn

Đoạn code dưới đây là ví dụ **routing contract test có thể chạy trên một vhost thử nghiệm đã được tạo sẵn**. Nó tạo các queue và exchange riêng cho một lần chạy, **không chạm vào topology production**. Vhost test phải có tài khoản được phép configure/write/read.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

public class RoutingMatrixContractTest {
    record Case(String routingKey, Set<String> expected) {}

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/routing-test"); // Vhost chỉ dùng cho kiểm thử
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("routing-ci-test");
             Channel channel = connection.createChannel()) {
            String suffix = UUID.randomUUID().toString();
            String exchange = "rt.orders." + suffix;
            Map<String, String> queues = Map.of(
                    "billing", "rt.billing." + suffix,
                    "fulfillment", "rt.fulfillment." + suffix,
                    "audit", "rt.audit." + suffix,
                    "europe", "rt.europe." + suffix);

            try {
                channel.exchangeDeclare(
                        exchange, BuiltinExchangeType.TOPIC, false);
                for (String queue : queues.values()) {
                    channel.queueDeclare(queue, false, false, false, null);
                }
                channel.queueBind(queues.get("billing"), exchange, "order.paid");
                channel.queueBind(queues.get("billing"), exchange, "order.refunded");
                channel.queueBind(queues.get("fulfillment"), exchange, "order.paid");
                channel.queueBind(queues.get("audit"), exchange, "order.#");
                channel.queueBind(queues.get("audit"), exchange, "order.*");
                channel.queueBind(queues.get("europe"), exchange, "order.eu.*");

                // Callback được gọi theo luồng nhận phản hồi của Java client.
                Set<String> returnedIds = ConcurrentHashMap.newKeySet();
                channel.addReturnListener(
                        (replyCode, replyText, ex, key, props, body) ->
                                returnedIds.add(props.getMessageId()));
                channel.confirmSelect();

                List<Case> cases = List.of(
                        new Case("order.paid",
                                Set.of("billing", "fulfillment", "audit")),
                        new Case("order.refunded", Set.of("billing", "audit")),
                        new Case("order.eu.paid", Set.of("audit", "europe")),
                        new Case("order", Set.of("audit")),
                        new Case("payment.paid", Set.of()));

                for (Case test : cases) {
                    String id = UUID.randomUUID().toString();
                    AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                            .messageId(id)
                            .contentType("text/plain")
                            .build();
                    channel.basicPublish(
                            exchange, test.routingKey(), true, props,
                            id.getBytes(StandardCharsets.UTF_8));
                    channel.waitForConfirmsOrDie(10_000);

                    // Với mandatory=true, return đến trước confirm tương ứng.
                    boolean returned = returnedIds.contains(id);
                    if (returned != test.expected().isEmpty()) {
                        throw new AssertionError("Unexpected return: " + test);
                    }

                    for (var entry : queues.entrySet()) {
                        String label = entry.getKey();
                        GetResponse got = channel.basicGet(entry.getValue(), false);
                        boolean shouldReceive = test.expected().contains(label);
                        if ((got != null) != shouldReceive) {
                            throw new AssertionError(
                                    "Route mismatch: " + test.routingKey()
                                    + " -> " + label);
                        }
                        if (got != null) {
                            String receivedId = got.getProps().getMessageId();
                            if (!id.equals(receivedId)) {
                                throw new AssertionError("Wrong messageId");
                            }
                            channel.basicAck(
                                    got.getEnvelope().getDeliveryTag(), false);
                            // Kiểm tra không có bản sao thứ hai của cùng lần publish.
                            GetResponse duplicate = channel.basicGet(
                                    entry.getValue(), false);
                            if (duplicate != null) {
                                throw new AssertionError(
                                        "Duplicate delivery in test queue: " + label);
                            }
                        }
                    }
                }
                System.out.println("Routing matrix: PASS");
            } finally {
                // Chỉ xóa các tài nguyên vừa tạo trong vhost kiểm thử.
                for (String queue : queues.values()) {
                    if (channel.isOpen()) {
                        channel.queueDelete(queue);
                    }
                }
                if (channel.isOpen()) {
                    channel.exchangeDelete(exchange);
                }
            }
        }
    }
}
```

**Giải thích các bước quan trọng:**

1. Test tạo **exchange và bốn queue duy nhất** trong vhost `/routing-test`.
2. Nó khai báo sáu binding, bao gồm hai binding `order.#` và `order.*` chồng lấn về `audit`.
3. `basicPublish(..., mandatory=true, ...)` phát **một message mỗi test case** với `messageId` riêng.
4. Publisher confirm kiểm tra broker xử lý publish; return callback giúp kiểm tra ca hoàn toàn không có queue đích.
5. `basicGet(queue, false)` quan sát từng queue test, kiểm định có/không và ID, sau đó `basicAck` để dọn delivery.
6. Cuối cùng test xóa **các tài nguyên của chính nó**, không purge queue dùng chung.

**Giới hạn và lưu ý:** Đây là minh họa một phép thử **tuần tự**, không có consumer khác và chỉ gửi một message đang xét tại một thời điểm. Nó không xử lý đầy đủ reconnect, lỗi node hay rollback khi bước khai báo/cleanup thất bại; framework test thực tế cần cleanup ở cấp môi trường thử nghiệm, deadline tổng và báo cáo chi tiết từng hàng. Nếu bất kỳ queue nào chứa message ngoài ID đang kiểm thử, test phải **FAIL** thay vì vô tình ACK message không thuộc mình; chỉ chạy trong môi trường cô lập. Kiểm tra không có message trùng sau redelivery/publish lặp phải là **một nhóm test độ tin cậy riêng**.

Ví dụ sử dụng các API của RabbitMQ Java client; cần thêm dependency và cấu hình TLS nếu môi trường test yêu cầu. Không mở connection mới cho mỗi message trong ứng dụng production chỉ vì ví dụ làm việc với vài ca kiểm thử.

## 8. Khai báo và kiểm tra routing với Spring AMQP

Với Spring Boot/Spring AMQP, một cách thuận tiện là tạo `Exchange`, `Queue` và `Binding` thành **Spring beans**. Trong bộ kiểm thử tích hợp, đặt tên tài nguyên theo môi trường test để tránh đụng vào topology của ứng dụng thật.

### 8.1. Ví dụ khai báo fixtures với `Declarables`

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RoutingTestTopology {
    @Bean
    Declarables routingTestDeclarables() {
        TopicExchange exchange =
                new TopicExchange("test.orders.events", false, false);
        Queue billing = new Queue("test.billing.jobs", false, false, false);
        Queue audit = new Queue("test.audit.jobs", false, false, false);

        return new Declarables(
                exchange,
                billing,
                audit,
                BindingBuilder.bind(billing).to(exchange).with("order.paid"),
                BindingBuilder.bind(billing).to(exchange).with("order.refunded"),
                BindingBuilder.bind(audit).to(exchange).with("order.#"),
                BindingBuilder.bind(audit).to(exchange).with("order.*"));
    }
}
```

`RabbitAdmin` có thể khai báo các tài nguyên này khi ConnectionFactory được khởi tạo và tính năng automatic declaration hoạt động. **Chỉ nên nạp cấu hình này vào profile test và vhost cô lập**, không để nó tự khai báo các queue mang tên `test.*` trong vhost production. Nếu có nhiều `RabbitAdmin`/ConnectionFactory, hãy xác minh admin nào khai báo lên broker nào.

### 8.2. Kiểm thử hành vi trong Spring

Ví dụ minh họa thao tác tích hợp, giả định topology phía trên đã được khai báo và **không có listener nào đang đọc hai queue test**:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import java.util.UUID;

public class SpringRoutingProbe {
    private final RabbitTemplate template;

    public SpringRoutingProbe(RabbitTemplate template) {
        this.template = template;
    }

    public void verifyPaid() {
        String id = UUID.randomUUID().toString();
        template.convertAndSend(
                "test.orders.events",
                "order.paid",
                "contract-test",
                message -> {
                    message.getMessageProperties().setMessageId(id);
                    return message;
                });

        Message billing = template.receive("test.billing.jobs", 2_000);
        Message audit = template.receive("test.audit.jobs", 2_000);

        if (billing == null || audit == null
                || !id.equals(billing.getMessageProperties().getMessageId())
                || !id.equals(audit.getMessageProperties().getMessageId())) {
            throw new AssertionError("Routing mismatch for order.paid");
        }
    }
}
```

Ví dụ chỉ kiểm tra **hai queue bắt buộc**. Trong bộ test đầy đủ, phải kiểm tra **mọi queue bị cấm**, negative cases, returned messages và publisher confirms theo danh sách kỳ vọng. `RabbitTemplate.receive` lấy message khỏi queue test để kiểm tra, nên **không sử dụng trên queue nghiệp vụ**. Đối với kiểm thử có listener thật, hãy quan sát kết quả bằng một test sink có `eventId` và thời hạn thay vì `receive` cạnh tranh với listener.

Phương thức trên chưa cấu hình publisher confirm hoặc cleanup, và `convertAndSend` trả về bình thường không chứng minh đã có xác nhận bền vững. Có thể tích hợp `CorrelationData`, callbacks/futures, JUnit và Testcontainers tùy stack hiện tại, nhưng các điều kiện quan sát phải luôn phân biệt **routing**, **publish confirmation** và **consumer processing**.

### 8.3. Không nhầm test bằng Spring với test logic thuần Java

- **Unit test** của hàm sinh routing key có thể phát hiện mapping `order.paid` thành `orders.paid` do lỗi code, không cần broker.
- **Static topology test** phát hiện binding sai, thiếu hoặc thừa trong khai báo cấu hình.
- **Integration test qua RabbitMQ thật** phát hiện cách broker match wildcard, headers, default/alternate exchange và cách message được đưa vào queue.
- **End-to-end test** kiểm tra consumer có đọc, ack và tạo đúng hiệu ứng nghiệp vụ hay không.

Không có một loại test duy nhất thay thế được cả bốn. Những logic quan trọng nên được kiểm tra ở cấp phù hợp để CI vừa chạy nhanh vừa phát hiện lỗi thực tế.

## 9. Đối chiếu topology mong muốn với broker trước khi triển khai

Ngoài việc gửi message test, cần kiểm tra **metadata** của topology chuẩn với bản đang triển khai. Mục tiêu là phát hiện drift: ai đó đã tạo binding thủ công, một queue bị đổi type, hoặc môi trường staging có cấu hình khác production.

### 9.1. Kiểm tra bằng RabbitMQ CLI

Trên môi trường có quyền vận hành, với vhost `/orders`:

```bash
rabbitmqctl list_exchanges -p /orders name type durable auto_delete arguments
rabbitmqctl list_queues -p /orders name type durable auto_delete consumers
rabbitmqctl list_bindings -p /orders \
  source_name source_kind destination_name destination_kind routing_key arguments
```

Ví dụ sử dụng dấu `\` nối dòng theo shell POSIX; trong PowerShell, đặt toàn bộ tham số của từng lệnh trên một dòng. Các trường mà CLI hỗ trợ có thể thay đổi theo phiên bản, cần đối chiếu `rabbitmqctl help` của broker đang chạy.

So sánh dữ liệu trả về với **hợp đồng exchange/queue/binding** đã phê duyệt, không chỉ xem “exchange có tồn tại hay không”. Với topic exchange, một binding thừa như `order.#` có thể làm queue nhận nhiều event hơn dự định dù không có lỗi giao thức.

### 9.2. Kiểm tra bằng Management UI và HTTP API

Trong RabbitMQ Management UI:

1. Mở **Exchanges** và kiểm tra `orders.events` có đúng vhost, type và arguments.
2. Mở chi tiết exchange, đối chiếu mọi **binding nguồn → đích**, key và arguments.
3. Mở **Queues and Streams**, xác minh queue đích tồn tại, đúng loại, trạng thái và consumers.
4. Xem dashboard/metric nếu đã có traffic, nhưng **không** coi `messages_ready=0` là bằng chứng queue không nhận event (consumer có thể ACK rất nhanh).

HTTP Management API có thể được dùng để đọc topology:

```http
GET /api/exchanges/%2Forders             # Các exchange ở vhost /orders
GET /api/queues/%2Forders                # Các queue ở vhost /orders
GET /api/bindings/%2Forders              # Các binding ở vhost /orders
```

Trong ví dụ, `%2Forders` là URL-encoded vhost `/orders`; cần xử lý URL encoding theo HTTP client thực tế, xác thực và phân quyền API. Với tự động hóa, **đọc** topology trước khi triển khai rồi xuất diff:

```text
EXPECTED:
  orders.events(topic) --[order.paid]--> billing.jobs
  orders.events(topic) --[order.paid]--> fulfillment.jobs
  orders.events(topic) --[order.#]-----> audit.jobs

ACTUAL:
  orders.events(topic) --[order.paid]--> billing.jobs
  orders.events(topic) --[order.#]-----> audit.jobs

DIFF:
  MISSING binding: orders.events --[order.paid]--> fulfillment.jobs
RESULT: FAIL deployment gate
```

**Không tự động sửa mọi drift bằng cách xóa những binding không mong đợi.** Một binding ngoài bảng có thể thuộc dịch vụ khác đã được phê duyệt. Cần xác định owner, phạm vi quản lý và phiên bản hợp đồng; chỉ sửa hoặc xóa tài nguyên trong phạm vi công cụ được ủy quyền.

### 9.3. Thêm tình huống alternate exchange, exchange-to-exchange và DLX

Bảng kiểm định tuyến đơn giản giả định một exchange route trực tiếp đến queue. Trong topology nâng cao:

- **Alternate exchange (AE):** có thể nhận message khi exchange chính không route tới queue. Khi đó `expectedDestinations` phải xét cả đường AE; không suy luận một message không khớp binding chính chắc chắn bị returned.
- **Exchange-to-exchange binding:** message có thể đi qua exchange trung gian rồi đến queue; cần tính **mọi đường dẫn hợp lệ**, tránh chỉ nhìn binding trực tiếp.
- **Dead-letter exchange (DLX):** chỉ xuất hiện **sau khi message rời queue vì điều kiện dead-letter**, ví dụ reject không requeue, hết TTL hoặc vượt giới hạn theo cơ chế queue. DLX không tự động là một queue đích của lần publish ban đầu.
- **Default exchange `""`:** là direct exchange đặc biệt có binding tự động theo tên queue; test publish với `exchange=""`, routing key bằng tên queue khi topology sử dụng cách này.

Với những tuyến nâng cao, lập **hai ma trận** nếu cần: ma trận publish ban đầu và ma trận xử lý lỗi/retry/DLX. Không dùng một bảng duy nhất rồi vô tình đếm message DLQ như một bản sao của routing ban đầu.

## 10. Chuyển routing matrix thành cổng kiểm tra CI/CD

Một quy trình trước triển khai có thể gồm:

```mermaid
flowchart TD
    A[Pull request thay đổi topology hoặc routing key] --> B[Lint tên, schema, ownership]
    B --> C[Unit test sinh routing key / headers]
    C --> D[Static compare expected topology]
    D --> E[Integration routing matrix trên RabbitMQ test]
    E --> F[Thử negative paths, returns, confirms]
    F --> G{Tất cả trường hợp PASS?}
    G -->|Không| H[Chặn deploy và xuất báo cáo diff]
    G -->|Có| I[Approve migration / staging smoke test]
    I --> J[Triển khai có kiểm soát]
    J --> K[Đọc lại topology, quan sát từng queue]
```

**Các mức gate nên phân biệt:**

| Giai đoạn | Phép kiểm | Khi thất bại |
| --- | --- | --- |
| Trước PR merge | Routing-key mapping và schema conventions | Không merge code sai hợp đồng |
| CI trên broker test | Routing matrix dương tính/âm tính/biên | Chặn build/deploy |
| Staging | Topology giống hợp đồng, integration và consumer smoke test | Không phát hành production |
| Pre-deploy production | **Read-only drift check** trên vhost đúng, quyền đúng | Dừng rollout, điều tra drift |
| Canary/rolling rollout | Publisher errors/returns/confirm latency, routing tới queue và consumer results | Dừng mở rộng rollout, triển khai biện pháp hồi phục |
| Sau deploy | Theo dõi queue depth, ACK, DLQ và lỗi nghiệp vụ | Cảnh báo, rollback/migration có kiểm soát |

Trong các môi trường quản lý bằng Infrastructure as Code, routing matrix nên được **version cùng định nghĩa topology**. Hợp đồng dữ liệu/routing key của publisher cũng cần được kiểm thử cùng phiên bản; nếu thay một phía mà không thay phía kia, CI phải báo khác biệt trước khi ứng dụng chạy.

Không nên cài bộ test publish vào vhost production rồi tự tạo một queue quan sát tạm và coi đó là vô hại: thêm binding hoặc queue có thể thay đổi tập đích, tăng traffic và tạo tác động ngoài ý muốn. Nếu cần canary thật, phải có **tuyến thử nghiệm dành riêng**, được thiết kế và cho phép bởi đội vận hành.

## 11. Thay đổi topology: thứ tự rollout và rollback

Routing matrix cần đi cùng **kế hoạch thay đổi**, đặc biệt khi một sự kiện được nhiều dịch vụ phụ thuộc. Cấu hình mới có thể đúng về mặt test nhưng vẫn gây lỗi nếu publisher chạy trước khi queue/binding của consumer được tạo.

### 11.1. Trường hợp thêm một queue đích

Ví dụ `order.paid` cần thêm queue `fraud.review` mà trước đó chỉ có Billing, Fulfillment và Audit:

1. **Xác nhận hợp đồng:** `fraud.review` sẽ nhận những event nào? Có cần tất cả event trong quá khứ hay chỉ từ khi bắt đầu dùng?
2. **Provision queue và binding** trên đúng vhost trước khi publisher gửi sự kiện mới theo kỳ vọng.
3. **Khởi chạy/kiểm tra consumer** hoặc xác nhận queue có thể giữ backlog an toàn cho đến khi consumer bắt đầu.
4. **Cập nhật routing matrix:** T01 thêm `fraud.review`; các hàng khác vẫn phải có kết quả dự kiến.
5. **Triển khai rồi quan sát:** kiểm tra queue, consumer ACK, retry/DLQ và số lượng event thực tế trong giai đoạn đầu.

**Quan trọng:** một queue vừa bind hôm nay **không tự nhận lại các event đã publish trước khi binding có hiệu lực**. Nếu cần dữ liệu lịch sử, phải thiết kế backfill/replay từ nguồn dữ liệu đáng tin cậy, không dựa vào RabbitMQ exchange như một kho lưu trữ sự kiện.

### 11.2. Trường hợp đổi exchange type hoặc routing key

Giả sử đang dùng direct exchange `orders.events` và muốn chuyển sang topic để hỗ trợ `order.eu.*`. Không redeclare cùng tên từ `direct` thành `topic` trong production: RabbitMQ thường trả `406 PRECONDITION_FAILED` nếu định nghĩa exchange hiện có không tương thích.

Một chiến lược chuyển đổi:

- Tạo **exchange version mới**, ví dụ `orders.events.v2` với type `topic`.
- Khai báo các queue/binding mới phù hợp; chạy routing matrix với v2 trong test/staging.
- Chuyển publisher từng bước, có thể sử dụng bridge/dual-publish **chỉ khi** đã thiết kế xử lý message trùng.
- Kiểm tra tất cả consumer và tiến độ backlog trong giai đoạn chuyển.
- Loại bỏ phiên bản cũ sau khi không còn publisher/consumer phụ thuộc và có phê duyệt cleanup.

Nếu dual-publish cùng một sự kiện vào v1 và v2, một queue được nối với cả hai đường có thể nhận **hai bản sao từ hai lần publish**. Quy tắc “nhiều binding khớp vẫn chỉ một bản sao trong một queue” **không loại bỏ** duplication từ hai thao tác publish riêng biệt.

### 11.3. Trường hợp rollback

Rollback code publisher mà không rollback topology có thể chấp nhận được nếu **hợp đồng cũ còn được hỗ trợ**. Nhưng rollback bằng cách xóa binding mới có thể khiến message mới không còn tới consumer đang chạy.

Runbook rollback nên trả lời:

1. Phiên bản publisher nào đang phát routing key nào?
2. Binding cũ và mới có tồn tại đồng thời được không?
3. Có queue mới đã nhận message chưa? Ai xử lý backlog nếu dừng rollout?
4. Có phát sinh duplicate khi chuyển trở lại đường cũ không?
5. Bằng chứng nào cho thấy rollback thành công: queue đích, confirm/return, ACK và trạng thái nghiệp vụ?

Không coi **xóa exchange/queue** là thao tác rollback mặc định; xóa queue có thể xóa message chưa xử lý. Cân nhắc giữ nguyên dữ liệu và dùng migration/cấu hình tương thích để quay lại an toàn.

## 12. Bảng mẫu có thể sao chép cho dự án thực tế

Khi bắt đầu một module tích hợp, lập ba bảng: **topology**, **ma trận routing**, **tiêu chí nghiệm thu**. Đội backend, QA, SRE và chủ sở hữu nghiệp vụ nên cùng duyệt.

### Mẫu A — Kiểm kê topology

| Vhost | Source exchange/type | Destination type/name | Binding key / headers | Owner | Mục đích |
| --- | --- | --- | --- | --- | --- |
| `/demo` | `example.events` / topic | Queue `service-a.jobs` | `entity.created` | Team A | Xử lý sự kiện tạo mới |
| `/demo` | `example.events` / topic | Queue `service-b.jobs` | `entity.#` | Team B | Theo dõi mọi trạng thái |

### Mẫu B — Ma trận bắt buộc/không được nhận

| ID | Exchange | Routing key + headers | Queue **phải nhận** | Queue **không được nhận** | Kỳ vọng return | Ghi chú |
| --- | --- | --- | --- | --- | --- | --- |
| R01 | `example.events` | `entity.created` | A, B | Không có | Không | Happy path |
| R02 | `example.events` | `entity.deleted` | B | A | Không | Loại trừ nhóm A |
| R03 | `example.events` | `entity.invalid` | B | A | Không | Được phép audit toàn nhóm |
| R04 | `example.events` | `other.created` | Không có | A, B | Có* | Không khớp topology |

`*` Kỳ vọng return chỉ áp dụng khi bật `mandatory=true`, không có alternate exchange giúp route và không có tuyến khác ngoài bảng.

### Mẫu C — Điều kiện phát hành

| Kiểm tra | Kỳ vọng PASS | Người chịu trách nhiệm |
| --- | --- | --- |
| Exchange type và vhost | Khớp cấu hình được phê duyệt | Infrastructure/SRE |
| Tập binding và routing keys | Không thiếu/dư tuyến trong phạm vi quản lý | Backend + owner các queue |
| Positive routing tests | Đến đủ queue bắt buộc, đúng số bản sao | QA/Backend |
| Negative routing tests | Không vào queue cấm, biết khi nào message unroutable | QA/Backend |
| Publisher confirms/returns | Được bật/xử lý theo SLO gửi message | Backend publisher |
| Consumer ACK, retry, DLQ | Hoàn tất đúng và idempotent | Backend consumer |
| Capacity/quorum | Queue có dung lượng và khả năng chịu lỗi theo yêu cầu | SRE |
| Rollback/recovery | Có kế hoạch xử lý event đang tồn đọng | Owner nghiệp vụ + SRE |

Lưu các bảng ở định dạng có thể review và version-control, chẳng hạn Markdown/YAML trong repository của **hợp đồng topology**. Không nhất thiết phải biến mọi hàng thành mã kiểm thử ngay từ đầu, nhưng **mỗi thay đổi binding quan trọng** cần kèm test và expected destinations tương ứng.

## 13. Sai lầm thường gặp khi lập và dùng routing matrix

| Sai lầm | Vì sao nguy hiểm? | Cách tránh |
| --- | --- | --- |
| Chỉ liệt kê queue **phải** nhận | Không thấy over-routing vào queue ngoài ý muốn | Ghi cả tập queue **không được** nhận |
| Không ghi vhost và exchange type | Cùng tên nhưng khác môi trường hoặc semantics | Khóa định danh bằng vhost + exchange/type |
| Đếm số binding thành số message | Một queue có hai pattern cùng khớp bị kỳ vọng nhận hai bản sao | Kỳ vọng **một bản sao/queue/lần publish** |
| Coi fanout cần key khớp | Bỏ sót những queue fanout nhận dù key khác | Kiểm fanout theo binding, không theo routing key |
| Dùng `startsWith` để mô phỏng topic | Bỏ qua quy tắc `*` một từ, `#` không hoặc nhiều từ | Kiểm bằng broker hoặc matcher được chứng minh đúng |
| Coi confirm ACK là bằng chứng đủ mọi queue | Thiếu một queue nhưng vẫn route tới queue khác | Đối chiếu topology và kiểm từng queue |
| Chỉ kiểm queue depth | Consumer có thể xử lý quá nhanh khiến depth luôn 0 | Sử dụng event ID, deliver/ack rates và logs |
| Test trên queue production | Có thể consume, ACK, purge hoặc làm lẫn dữ liệu thật | Dùng môi trường/vhost cách ly |
| Không kiểm replay/DLQ | Re-drive vào exchange gốc phát lại sang nhóm đã thành công | Thử đường retry riêng và idempotency |
| Không version routing key/schema | Consumer cũ không hiểu event mới hoặc nhận nhầm | Lập kế hoạch tương thích và rollout theo giai đoạn |
| Test “PASS” chỉ vì code không ném exception | Có thể không có queue nhận message | Kiểm returned message và expected queue set |
| Coi event trùng là bug binding | Trùng có thể do publisher gửi lại hoặc redelivery | Đối chiếu `eventId`, publish attempts, delivery tags |

### Tín hiệu dễ gây hiểu lầm

**“Exchange còn tồn tại nên routing đúng.”** Không đúng. Cần kiểm tra bindings, kiểu exchange và queue đích.

**“`mandatory=true` không return nên đủ tất cả queue.”** Không đúng. Chỉ chứng minh message không hoàn toàn bị bỏ tuyến theo ngữ nghĩa áp dụng; không xác nhận mọi nhóm mong đợi.

**“Mỗi queue có ít nhất một consumer nên hoàn tất nghiệp vụ.”** Không đúng. Consumer có thể lỗi, chưa ACK, retry hoặc đang ở trạng thái downstream chậm.

**“Cùng `eventId` ở hai queue là duplication cần loại bỏ.”** Không đúng nếu hai nhóm độc lập đều phải nhận sự kiện đó. Deduplication cần xét **tại từng nghiệp vụ/consumer group**, không xóa bản sao hợp lệ ở nhóm khác.

## 14. Bài tập tự kiểm tra và case study

### Bài 1 — Tính ma trận topic

Một topic exchange `shipments.events` có các binding:

```text
shipping.jobs      <- shipment.created
warehouse.jobs     <- shipment.*
audit.jobs         <- shipment.#
audit.jobs         <- shipment.*
europe.jobs        <- shipment.eu.*
```

Hãy lập bảng với các routing key `shipment.created`, `shipment.cancelled`, `shipment.eu.created`, `shipment.eu`, `shipment`. Với mỗi hàng, liệt kê tập queue đích và số bản sao tại `audit.jobs`.

**Gợi ý:** `shipment.eu.created` có ba từ; `shipment.*` khớp hai từ; `shipment.#` có thể khớp từ 0 trở lên sau `shipment`.

### Bài 2 — Phát hiện thiếu binding mà `mandatory` không bắt được

Một event `order.paid` cần vào Billing, Audit và Risk. Trên staging, Risk binding đã mất nhưng hai queue còn lại vẫn nhận. Publisher nhận confirm ACK và không thấy returned message.

Hãy giải thích vì sao điều này **không mâu thuẫn** với RabbitMQ, viết hàng test T01 cho ba queue và đề xuất tối thiểu hai phép kiểm trước rollout production.

### Bài 3 — Fanout và competing consumers

Một fanout exchange được bind vào hai queue `email.notifications` và `push.notifications`; queue Email có ba consumer. Một lần publish `notification.created` sẽ tạo bao nhiêu bản sao được định tuyến? Có phải cả ba Email consumer đều nhận một bản sao không?

**Gợi ý:** đếm **queue đích**, không đếm số consumer.

### Bài 4 — Headers với `all` và `any`

Một headers exchange có hai queue:

- `pdf.reports`: `x-match=all`, `kind=report`, `format=pdf`.
- `all.pdf`: `x-match=any`, `kind=report`, `format=pdf`.

Viết ma trận 4 hàng tương ứng `report/pdf`, `report/csv`, `invoice/pdf`, `invoice/csv`. Ghi rõ headers đi trong **message properties**, không phải routing key.

### Bài 5 — Thử migration từ direct sang topic

Một exchange `catalog.events` đang là direct, còn đội phát triển muốn route `catalog.eu.item-created` tới một nhóm mới dùng wildcard. Hãy vẽ kế hoạch chuyển sang exchange phiên bản mới, viết ma trận trước/sau và nêu nguy cơ duplicate nếu dual-publish.

### Bài 6 — Replay một message từ DLQ

Billing xử lý `order.paid` thành công, Audit thất bại và đưa message vào DLQ. Người vận hành re-drive nó vào `orders.events` với cùng routing key. Điều gì có thể xảy ra với Billing? Hãy đề xuất tuyến retry chỉ cho Audit và điều kiện idempotency.

### Bài 7 — Thiết kế bản báo cáo CI thất bại

Hãy định nghĩa một bản báo cáo FAIL gồm: `testId`, `vhost`, `exchange`, `routingKey`, `messageId`, `expectedQueues`, `actualQueues`, `unexpectedQueues`, `missingQueues`, confirm/return outcome, timestamp và phiên bản topology. Đề xuất cách log **không làm lộ payload nhạy cảm**.

## 15. Checklist trước khi cấp quyền triển khai

| Kiểm tra | Hoàn thành khi |
| --- | --- |
| Hợp đồng topology có owner và version? | Đã có và được review |
| Exchange name/type/vhost chính xác? | So khớp khai báo trên broker và source of truth |
| Tất cả bindings được kiểm kê? | Có key, arguments, loại destination |
| Có matrix dương tính và âm tính? | Bao phủ case bình thường, biên, không có tuyến |
| Có ca topic wildcard chồng lấn? | Xác minh một message cho một queue/lần publish |
| Có test cho direct/fanout/headers nếu đang dùng? | Có, đúng quy tắc từng exchange |
| Có nhận diện alternate/DLX/đường exchange trung gian? | Có bảng riêng nếu cần |
| Kiểm thử broker không đụng dữ liệu thật? | Chạy trong broker/vhost cách ly |
| Publisher confirms/returns được theo dõi? | Đã phân biệt acceptance và routing |
| Kiểm tra từng consumer group? | Có ACK, retry/DLQ, idempotency theo yêu cầu |
| Có kế hoạch migrations và rollback? | Có điều kiện dừng và xử lý backlog |
| Có giám sát sau deploy? | Queue metrics, errors, returned messages và kết quả nghiệp vụ |

## 16. Tổng kết

**Lập bảng kiểm định tuyến trước khi triển khai** là cách biến sơ đồ RabbitMQ thành **hợp đồng có thể kiểm thử**. Với mỗi exchange/routing key/headers, cần biết chính xác **tập queue phải nhận, tập queue không được nhận và hành vi khi không có tuyến**. Dựng ma trận theo từng loại exchange giúp phát hiện binding thiếu, binding quá rộng, wildcard nhầm, over-routing hoặc mất queue đích.

Trong thực hành Java/Spring AMQP, dùng **kiểm tra tĩnh topology** kết hợp **kiểm thử tích hợp có `messageId`** trên môi trường cách ly, so expected/actual từng queue, rồi bổ sung publisher confirms/returns và consumer ACK/retry theo từng chặng. Không dùng confirm ACK hoặc kết quả `mandatory` đơn lẻ để khẳng định mọi consumer đã nhận đúng event. Khi đưa thay đổi vào CI/CD, hãy duy trì ma trận cùng version topology, kiểm tra drift, rollout và rollback có kiểm soát.

### Tài liệu tham khảo

- [RabbitMQ – Exchanges](https://www.rabbitmq.com/docs/exchanges): loại exchange, binding và routing.
- [RabbitMQ – Tutorial 4, Routing (Java)](https://www.rabbitmq.com/tutorials/tutorial-four-java): định tuyến direct và binding key.
- [RabbitMQ – Tutorial 5, Topics (Java)](https://www.rabbitmq.com/tutorials/tutorial-five-java): topic pattern, `*` và `#`.
- [RabbitMQ – Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): phân biệt xác nhận publish và xử lý delivery.
- [RabbitMQ – Management HTTP API](https://www.rabbitmq.com/docs/http-api-reference): đọc exchanges, queues và bindings.
- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `Declarables`, `RabbitAdmin`, exchange, queue và binding.
