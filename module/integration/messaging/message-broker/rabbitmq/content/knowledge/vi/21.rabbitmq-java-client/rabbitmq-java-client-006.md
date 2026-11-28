# Xử lý mandatory returns và publisher confirms bất đồng bộ

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt **không định tuyến được message** (`mandatory return`) với **broker chưa xác nhận đã tiếp nhận publish** (`publisher confirm`).
- Dùng RabbitMQ Java Client đăng ký `ReturnCallback` và cặp `ConfirmCallback` cho ACK/NACK bất đồng bộ.
- Ánh xạ sequence number của từng lần publish với message tương ứng, xử lý `multiple=true` và kết hợp kết quả trả về với confirm.
- Thiết kế retry, timeout, backpressure và phục hồi khi connection/channel bị đóng mà không tạo vòng gửi lại vô hạn.
- Kiểm thử cả trường hợp publish thành công, unroutable nhưng được ACK, NACK và kết quả không rõ sau mất kết nối.

Trong module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, hệ thống bất đồng bộ sử dụng exchange, queue, binding và routing để chuyển sự kiện từ Java/Spring đến các dịch vụ khác. Để publisher đáng tin cậy, ứng dụng phải trả lời **hai câu hỏi khác nhau**:

1. Exchange có chuyển được message tới **ít nhất một queue phù hợp** không?
2. RabbitMQ đã **xác nhận xử lý lần publish** theo cơ chế của loại queue đích hay chưa?

Hai câu hỏi này lần lượt cần `mandatory`/`basic.return` và `publisher confirms`. Nếu chỉ xử lý ACK của publisher, ứng dụng có thể báo “gửi thành công” dù message bị loại vì không có binding.

## 1. Cơ chế hai tín hiệu

### 1.1. Mandatory return

Với AMQP 0-9-1, khi gọi:

~~~java
channel.basicPublish(exchange, routingKey, true, properties, body);
//                                      ^^^^ mandatory
~~~

`mandatory=true` yêu cầu broker trả về message nếu sau quá trình định tuyến không có queue nào nhận được nó. Trong RabbitMQ Java Client, đăng ký `channel.addReturnListener(...)` để nhận `basic.return`, chứa:

- `replyCode` và `replyText` (thường là `312 NO_ROUTE` khi không có queue đích).
- `exchange`, `routingKey` được publish.
- `properties` và `body` của message bị trả về.

Nếu `mandatory=false` (mặc định trong overload không có cờ), message không định tuyến được sẽ bị loại bỏ hoặc được xử lý bởi **alternate exchange**, nếu có cấu hình. **Return không xảy ra chỉ vì queue không có consumer**: một queue được bind hợp lệ vẫn có thể lưu message chờ consumer.

Điều kiện quan trọng khác:

- Publish đến exchange **không tồn tại** là lỗi giao thức làm **đóng channel**, không phải một lần `basic.return` thông thường. Cần khai báo exchange trước và theo dõi channel shutdown.
- Một alternate exchange có thể định tuyến message sang queue dự phòng. Kết luận “không có return” phải đặt trong ngữ cảnh **toàn bộ đường định tuyến**, không nhất thiết là queue nghiệp vụ mong muốn.
- `mandatory` là **tham số của `basicPublish`**, không phải trường `BasicProperties` hay thuộc tính của queue.

### 1.2. Publisher confirm bất đồng bộ

Publisher confirms là cơ chế phản hồi từ broker về các lần publish trên **một channel đã bật confirm mode**:

~~~java
channel.confirmSelect();
channel.addConfirmListener(
    (deliveryTag, multiple) -> { /* publisher ACK */ },
    (deliveryTag, multiple) -> { /* publisher NACK */ }
);
~~~

Sau `confirmSelect()`, publisher lấy `channel.getNextPublishSeqNo()` **trước** mỗi lần `basicPublish`. Đó là thứ tự publish trên **channel này**, bắt đầu từ 1 sau khi bật confirms. ACK/NACK từ broker chứa `deliveryTag` tương ứng, kèm cờ `multiple`:

| Phản hồi | Ý nghĩa |
| --- | --- |
| `basic.ack(tag, false)` | Publish với sequence number `tag` đã được broker xác nhận. |
| `basic.ack(tag, true)` | Xác nhận **tất cả lần publish đang chờ** có sequence number không vượt quá `tag`. |
| `basic.nack(tag, false)` | Broker không thể xử lý thành công publish tương ứng; phải xử lý lỗi. |
| `basic.nack(tag, true)` | Tất cả publish **đang chờ** tới `tag` bị NACK. |

Đừng nhầm `deliveryTag` trong publisher confirm với **delivery tag của consumer** dùng cho `channel.basicAck(...)` khi tiêu thụ message. Cả hai đều là số trên channel nhưng biểu diễn hai luồng nghiệp vụ độc lập.

Broker không cam kết ACK theo đúng thứ tự publish, cũng không cam kết độ trễ cố định. Với persistent message tới durable queue, xác nhận thường đến sau khi broker đạt điều kiện lưu bền vững; với quorum queue, cần điều kiện xác nhận của quorum. **ACK không chứng minh consumer đã nhận hoặc xử lý** message.

### 1.3. Tại sao có thể nhận cả RETURN và ACK?

Giả sử publisher gửi tới direct exchange `orders.x` với routing key `orders.unknown` nhưng không queue nào có binding tương ứng. Khi `mandatory=true` và publisher confirms bật:

~~~mermaid
sequenceDiagram
    participant P as Java Publisher
    participant E as RabbitMQ Exchange
    P->>E: basic.publish(mandatory=true, key=orders.unknown)
    E-->>P: basic.return(312 NO_ROUTE, message)
    E-->>P: basic.ack(publishSeqNo)
    Note over P: RETURN = không có queue đích
    Note over P: ACK = broker đã xử lý lần publish
~~~

Theo RabbitMQ, khi message không định tuyến được và `mandatory=true`, broker **gửi `basic.return` trước `basic.ack`** (hoặc `basic.nack` nếu xảy ra lỗi xác nhận). Vì vậy RETURN và ACK **không mâu thuẫn**.

| Định tuyến | Confirm | Kết luận phía publisher |
| --- | --- | --- |
| Không có RETURN | ACK | Broker xác nhận lần publish; không có tín hiệu không định tuyến được. |
| Có RETURN (`NO_ROUTE`) | ACK | Broker đã xử lý publish **nhưng message không vào queue đích**. |
| Có hoặc không có RETURN | NACK | Publish thất bại ở phía broker; cần đánh giá retry. |
| Không có confirm trước hạn / channel chết | Chưa biết | **Trạng thái không xác định**; message có thể đã tới broker dù publisher không nhận phản hồi. |

Không có RETURN **không** thay thế ACK. Ngược lại, ACK **không** thay thế kiểm tra RETURN.

## 2. Thiết lập ví dụ Java

Bài lab chạy RabbitMQ trên `localhost:5672` với user `guest/guest` chỉ dành cho môi trường local. Dự án Java 17+ khai báo dependency `com.rabbitmq:amqp-client` phiên bản 5.x tương thích broker, chẳng hạn:

~~~xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.28.0</version>
</dependency>
~~~

Ví dụ tạo **direct exchange** `orders.demo.x` và **durable queue** `orders.demo.q` chỉ bind routing key `orders.created`. Chương trình cố ý publish:

1. `orders.created`: có binding nên được route vào queue.
2. `orders.missing`: không có binding, nên bị RETURN nhưng vẫn có thể nhận publisher ACK.

Mỗi message mang `messageId` duy nhất. Vì `basic.return` **không mang publish sequence number**, ta tương quan hai luồng phản hồi bằng cách:

- `pendingBySeqNo`: sequence number → `messageId` để ghép publisher ACK/NACK.
- `returnedByMessageId`: `messageId` → lý do RETURN để đánh dấu không định tuyến được.
- `confirmedByMessageId`: `messageId` → ACK hoặc NACK.

## 3. Ví dụ Java hoàn chỉnh: mandatory + asynchronous confirms

Tạo file `MandatoryAsyncConfirmDemo.java`:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class MandatoryAsyncConfirmDemo {
    private static final String EXCHANGE = "orders.demo.x";
    private static final String QUEUE = "orders.demo.q";

    // ACK/NACK callback có thể báo về một publish hoặc một dải publish.
    private static void settle(
            ConcurrentNavigableMap<Long, String> pending,
            ConcurrentMap<String, Boolean> confirms,
            CountDownLatch latch,
            long sequenceNumber,
            boolean multiple,
            boolean ack) {

        if (multiple) {
            pending.headMap(sequenceNumber, true).forEach((seq, id) -> {
                // remove(key, value) bảo đảm mỗi publish chỉ hoàn tất một lần.
                if (pending.remove(seq, id)) {
                    confirms.put(id, ack);
                    latch.countDown();
                }
            });
        } else {
            String id = pending.remove(sequenceNumber);
            if (id != null) {
                confirms.put(id, ack);
                latch.countDown();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(EXCHANGE, "direct", true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "orders.created");

            // Confirm mode thuộc channel, cần bật trước khi publish.
            channel.confirmSelect();

            ConcurrentNavigableMap<Long, String> pendingBySeqNo =
                new ConcurrentSkipListMap<>();
            ConcurrentMap<String, String> returnedByMessageId =
                new ConcurrentHashMap<>();
            ConcurrentMap<String, Boolean> confirmedByMessageId =
                new ConcurrentHashMap<>();
            CountDownLatch confirmations = new CountDownLatch(2);

            // Đăng ký return listener TRƯỚC khi gửi bất kỳ message nào.
            channel.addReturnListener(returned -> {
                String id = returned.getProperties().getMessageId();
                if (id != null) {
                    returnedByMessageId.put(
                        id,
                        returned.getReplyCode() + " " + returned.getReplyText()
                    );
                }
            });

            channel.addConfirmListener(
                (tag, multiple) -> settle(
                    pendingBySeqNo, confirmedByMessageId,
                    confirmations, tag, multiple, true),
                (tag, multiple) -> settle(
                    pendingBySeqNo, confirmedByMessageId,
                    confirmations, tag, multiple, false)
            );

            // Map này chỉ được ghi/đọc trong main thread.
            Map<String, String> routingKeyByMessageId = new LinkedHashMap<>();

            for (String key : new String[]{
                    "orders.created", "orders.missing"}) {

                String messageId = UUID.randomUUID().toString();
                byte[] body = ("OrderCreated:" + messageId)
                    .getBytes(StandardCharsets.UTF_8);

                AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .messageId(messageId)
                    .contentType("text/plain")
                    .deliveryMode(2) // persistent message
                    .build();

                // Một publishing thread duy nhất sở hữu channel này.
                long seqNo = channel.getNextPublishSeqNo();
                pendingBySeqNo.put(seqNo, messageId);
                routingKeyByMessageId.put(messageId, key);

                try {
                    channel.basicPublish(
                        EXCHANGE, key, true, props, body);
                } catch (Exception ex) {
                    pendingBySeqNo.remove(seqNo, messageId);
                    // Trạng thái sau lỗi I/O có thể không xác định.
                    throw ex;
                }
            }

            if (!confirmations.await(15, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Timeout: chưa nhận đủ publisher confirms; "
                    + "cần giữ và đối soát các message còn pending");
            }

            for (Map.Entry<String, String> entry :
                    routingKeyByMessageId.entrySet()) {

                String id = entry.getKey();
                String key = entry.getValue();
                Boolean ack = confirmedByMessageId.get(id);
                String returned = returnedByMessageId.get(id);

                String result;
                if (Boolean.FALSE.equals(ack)) {
                    result = "NACK: broker không xác nhận publish";
                } else if (returned != null) {
                    result = "RETURNED + ACK: " + returned;
                } else if (Boolean.TRUE.equals(ack)) {
                    result = "ACK, không có RETURN";
                } else {
                    result = "UNKNOWN";
                }
                System.out.printf("key=%s id=%s -> %s%n",
                    key, id, result);
            }
        }
    }
}
~~~

Kết quả kỳ vọng khi exchange, queue và binding được khai báo đúng, RabbitMQ khỏe mạnh:

~~~text
key=orders.created id=<UUID-1> -> ACK, không có RETURN
key=orders.missing id=<UUID-2> -> RETURNED + ACK: 312 NO_ROUTE
~~~

Thứ tự dòng trong ví dụ được quyết định bởi `LinkedHashMap`; thứ tự **thực tế các callback** có thể khác. `UUID` thay đổi mỗi lần chạy. Nếu có alternate exchange được khai báo sẵn cho `orders.demo.x` hoặc topology khác trong môi trường, kết quả routing có thể khác; hãy dùng vhost lab và tên exchange mới.

### Tại sao mẫu code lại dùng ba map?

**Map pending theo sequence number** giải quyết ACK/NACK: broker trả về `deliveryTag` là **số thứ tự publish trên channel**, không phải `messageId`. Vì callback chạy bất đồng bộ, cần ghi ánh xạ **trước** `basicPublish` để tránh confirm đến khi chưa có entry. `ConcurrentSkipListMap` có `headMap(seqNo, true)` giúp hoàn tất một dải khi `multiple=true`.

**Map returned theo messageId** giải quyết `basic.return`: gói RETURN không chứa publish sequence number; nếu có nhiều message bay cùng lúc, không thể ghép RETURN với ACK chỉ dựa trên routing key (nhiều message có thể dùng cùng key). Đặt `messageId` duy nhất trên từng message và đọc lại thuộc tính này từ RETURN.

**Map confirmed theo messageId** giữ kết quả độc lập với routing. Code chỉ in kết luận sau khi đã nhận các publisher confirm. RabbitMQ gửi RETURN trước confirm tương ứng trên cùng channel, vì thế khi chạy theo trình tự callback chuẩn, dấu RETURN đã có để tổng hợp kết quả. Ở production, nên đóng gói trạng thái cho từng message và xử lý đồng bộ hóa/serial hóa sự kiện callback phù hợp với cách triển khai client.

**Giới hạn của ví dụ:** để học rõ cơ chế, chương trình chỉ gửi hai message, chờ tối đa 15 giây, sau đó đóng connection. Nếu xảy ra exception, channel shutdown hoặc timeout, ứng dụng production cần **lưu lại** trạng thái các publish chưa xác định, có cơ chế phục hồi và không bỏ mất dữ liệu chỉ vì tiến trình kết thúc. Ví dụ không phải một implementation outbox hoàn chỉnh.

## 4. Theo dõi vòng đời publish đúng cách

~~~mermaid
flowchart TD
    A["Tạo eventId/messageId duy nhất"] --> B["Lưu pending theo publish sequence number"]
    B --> C["basicPublish(mandatory=true)"]
    C --> D{"Có RETURN?"}
    D -->|Có| E["Đánh dấu UNROUTABLE theo messageId"]
    D -->|Không| F["Chờ publisher confirm"]
    E --> F
    F --> G{"Kết quả confirm"}
    G -->|ACK + RETURN| H["Sửa routing/topology, đưa vào kênh xử lý lỗi"]
    G -->|ACK, không RETURN| I["Ghi nhận broker đã tiếp nhận"]
    G -->|NACK| J["Đưa vào hàng đợi retry có kiểm soát"]
    G -->|Timeout hoặc mất kết nối| K["UNKNOWN, tra cứu/đối soát, retry idempotent"]
~~~

Một state machine tối thiểu cho ứng dụng:

| Trạng thái | Tín hiệu kích hoạt | Hành động thường dùng |
| --- | --- | --- |
| `PENDING` | Đã gọi `basicPublish`, chưa có confirm | Giữ body, properties, destination, timestamp và event ID. |
| `UNROUTABLE_PENDING_CONFIRM` | Nhận `basic.return` | Lưu lý do, không xem publish là thành công nghiệp vụ. |
| `CONFIRMED_ROUTED` | ACK, không có RETURN | Hoàn tất phần trách nhiệm của publisher; tiếp tục giám sát consumer riêng. |
| `CONFIRMED_UNROUTABLE` | Có RETURN và ACK | Đưa vào kênh xử lý routing sai/parking; không retry vô hạn cùng routing key. |
| `NACKED` | NACK | Thử lại có backoff và giới hạn, không giữ vĩnh viễn trạng thái pending. |
| `UNKNOWN` | Timeout, mất channel/connection trước confirm | Message có thể đã tới broker; retry phải chống trùng. |

### Đặc điểm của publisher ACK

Với message được route tới **nhiều queue**, publisher ACK thể hiện broker đã xử lý xong theo điều kiện xác nhận cần thiết đối với các queue đó. Nếu có ít nhất một queue nhận được message, `mandatory` không yêu cầu trả message về. Nếu một queue sau đó hết hạn TTL, bị purge hoặc consumer xử lý lỗi, điều đó nằm **ngoài** phạm vi publisher confirms.

Kết quả ACK của publisher cũng không thay cho consumer ack. Consumer cần xử lý và tự `basicAck` hoặc `basicNack` theo chính sách riêng; đây là hai chiều tín hiệu khác nhau.

## 5. Retry, timeout và backpressure trong production

### 5.1. Không publish lại ngay trong callback

RabbitMQ Java Client gọi confirm callback từ luồng do client sở hữu. Không nên gọi `basicPublish` hay thực hiện tác vụ chặn lâu bên trong callback. Phương án thông thường:

~~~java
// Ví dụ ý tưởng, không phải lớp hoàn chỉnh
ConcurrentLinkedQueue<RetryCommand> retryQueue =
    new ConcurrentLinkedQueue<>();

channel.addConfirmListener(
    (tag, multiple) -> markConfirmed(tag, multiple),
    (tag, multiple) -> {
        // Tách các message bị NACK khỏi pending.
        // Chỉ enqueue dữ liệu cần gửi lại.
        retryQueue.addAll(markNacked(tag, multiple));
    }
);

// Một publishing thread riêng:
// lấy RetryCommand, đợi backoff rồi basicPublish trên channel nó sở hữu.
~~~

`RetryCommand`, `markConfirmed` và `markNacked` là tên giả lập để minh họa kiến trúc; ví dụ **biên dịch đầy đủ** nằm ở phần 3. Trong triển khai thật, lưu payload/headers/routing key và event ID để dựng lại publish.

Với RETURN, **lỗi routing thường không tự hết**. Nếu binding sai, retry ngay cùng routing key chỉ tạo thêm RETURN. Hãy ghi nhận destination, reply code và triển khai một trong các cách: sửa topology, sửa routing key, chuyển sang queue parking hoặc báo lỗi lên upstream. Nếu ứng dụng mong muốn không có queue đích (ví dụ pub/sub mà không subscriber), có thể cố ý publish với `mandatory=false` theo yêu cầu nghiệp vụ.

### 5.2. Trạng thái không rõ khi mất connection

Ví dụ:

1. Producer gửi event `evt-123` đến quorum queue.
2. Broker nhận và ghi bền vững nhưng TCP đứt **trước khi ACK đến producer**.
3. Producer nhìn thấy timeout; không biết broker đã nhận hay chưa.
4. Retry có thể đưa **bản sao thứ hai** của `evt-123` vào queue.

Do đó `retry` cần:

- **Stable event ID** qua mọi lần gửi lại (đừng tạo ID mới khi retry cùng sự kiện).
- **Consumer idempotency**: dùng unique key trên `eventId` hoặc ghi kết quả trong transaction có kiểm soát trùng lặp.
- **Durable outbox** nếu mất publish là không chấp nhận được: ghi event trong cùng database transaction với thay đổi nghiệp vụ, sau đó worker publish và đánh dấu sau confirm/đối soát.
- **Giới hạn retry**, exponential backoff có jitter và nơi lưu failure bền vững. Với NACK hoặc channel lỗi không xác định, không spin gửi lại liên tục.

Đừng dùng `deliveryTag` của channel cũ để theo dõi message sau reconnect: confirm sequence number là **cục bộ theo channel**, có thể bắt đầu lại khi channel được tạo lại. Khi recovery xảy ra, phải tái tạo trạng thái pending và sequence mapping theo channel đang hoạt động, giữ nguyên event ID.

### 5.3. Giới hạn số publish chưa xác nhận

Async confirm giúp tăng throughput vì publisher không chờ từng ACK, nhưng nếu gửi vô hạn sẽ giữ quá nhiều payload trong RAM khi broker chậm hoặc resource alarm xảy ra.

~~~java
// Ý tưởng: publisher thread tự lấy permit trước mỗi lần publish.
Semaphore inFlight = new Semaphore(1000);

inFlight.acquire();
// Trong critical section của publishing thread:
//   seq = channel.getNextPublishSeqNo();
//   pending.put(seq, message);
//   channel.basicPublish(...);
//
// Khi ACK/NACK: với mỗi entry thực sự được remove khỏi pending,
// callback release() đúng một permit.
// Khi lỗi publish: rollback entry tương ứng và release permit.
~~~

Điểm quan trọng là **mỗi pending entry chỉ trả một permit**; với `multiple=true` phải release theo số entry thực sự được xác nhận, không chỉ một permit cho cả dải. Semaphore chỉ kiểm soát memory/in-flight, không làm thay trách nhiệm lưu pending sau khi process chết.

### 5.4. Thread safety và shutdown

- **Không share `Channel` để nhiều thread publish đồng thời.** Mỗi publishing thread sở hữu một channel hoặc mọi đoạn `getNextPublishSeqNo() + pending.put() + basicPublish()` được điều phối trên một luồng duy nhất. Chỉ đồng bộ hóa quanh riêng `basicPublish` mà không quanh lấy sequence number có thể ghép nhầm confirm.
- Callback có thể chạy đồng thời với publisher: dùng concurrent collection và thao tác remove nguyên tử. Tránh thao tác I/O chậm trong callback, đặc biệt khi cần xử lý một ACK `multiple=true` lớn.
- Lắng nghe shutdown của channel/connection. Khi connection bị mất, các entry chưa nhận confirm là **unknown** và phải chuyển vào cơ chế phục hồi/đối soát; đừng để latch hoặc Future chờ mãi.
- Khi dừng ứng dụng có kiểm soát: ngừng nhận publish mới, cho pending hoàn tất trong thời gian hữu hạn, lưu những event chưa xác nhận rồi đóng channel và connection.

## 6. Kiểm thử các trường hợp quan trọng

| Thử nghiệm | Cách tạo tình huống | Kỳ vọng |
| --- | --- | --- |
| Route hợp lệ | Queue bind vào `orders.created` | Không RETURN, có publisher ACK khi broker khỏe mạnh. |
| Route không hợp lệ | Gửi `orders.missing` với `mandatory=true` | `basic.return(312 NO_ROUTE)` rồi ACK; ghi `CONFIRMED_UNROUTABLE`. |
| Không bật mandatory | Gửi `orders.missing` với `mandatory=false` | Không có RETURN; vẫn có thể ACK dù message bị bỏ. |
| Không tồn tại exchange | Publish tới exchange chưa khai báo | Channel bị đóng với lỗi giao thức; không xử lý như `NO_ROUTE`. |
| Confirm gộp | Gửi nhiều message liên tiếp | Kiểm tra `multiple=true` xóa tất cả pending đến sequence number trả về. |
| NACK | Mô phỏng bằng unit test cho `settle(..., ack=false)` | Mỗi message bị NACK được đưa vào quy trình retry, không ghi thành công. |
| Mất connection | Ngắt network trong lab trước khi confirm tới | Pending chuyển `UNKNOWN`; retry có thể sinh message trùng. |
| Alternate exchange | Cấu hình alternate exchange có queue nhận | Message có thể đi tới queue dự phòng và không RETURN; kiểm tra đường đi thực tế. |

Không nên cố ép broker production tạo NACK hoặc làm chết node để kiểm thử. Có thể unit test callback logic bằng input giả lập và dùng RabbitMQ test riêng để kiểm tra thời gian/độ bền của connection.

### Các câu hỏi tự kiểm tra

1. Tại sao một message có `RETURN 312 NO_ROUTE` lại còn nhận được `basic.ack`?
2. `multiple=true` trong confirm khác gì `multiple=true` trong consumer acknowledgement?
3. Vì sao không thể dùng routing key để ghép từng RETURN với từng ACK nếu có nhiều message cùng routing key?
4. Sau timeout, có thể khẳng định broker chưa lưu message không? Vì sao?
5. Nếu message đã route tới durable queue và publisher đã ACK, có thể khẳng định consumer đã ghi database thành công không?
6. Nếu queue đã bind nhưng không có consumer, `mandatory=true` có làm message bị trả lại không?

## 7. Quan sát và xử lý sự cố

| Triệu chứng | Cách kiểm tra |
| --- | --- |
| Không bao giờ nhận RETURN dù routing key sai | Đã truyền `mandatory=true` chưa? Có alternate exchange hoặc binding khác đang route message không? Có return listener được đăng ký trước publish không? |
| Có RETURN nhưng ứng dụng vẫn ghi “SUCCESS” | Logic chỉ đọc publisher ACK; cần phân loại thêm trạng thái RETURN theo `messageId`. |
| Có ACK nhưng queue không có message | Exchange không route; message có thể được gửi alternate exchange, đã bị consumer lấy, TTL/purge, hoặc bị loại khi `mandatory=false`. |
| Pending map tăng mãi | Kiểm tra confirm mode, callback, xử lý `multiple`, lỗi đóng channel, broker resource alarm và timeout. |
| Confirm đến nhưng không tìm thấy sequence | Có publish chung channel từ nhiều thread, mapping tạo sau `basicPublish` hoặc đã reset channel sau recovery không? |
| RETURN không ghép được message | Quên `messageId`, dùng trùng message ID, hoặc xóa state trước khi return callback xử lý. |
| Message bị xử lý hai lần sau retry | Confirm bị mất trên đường về publisher; cần event ID ổn định và consumer idempotent. |
| App không gửi được đến exchange | Exchange chưa tồn tại, quyền `write` thiếu hoặc channel bị đóng; kiểm tra shutdown cause. |

Theo dõi trong metrics/log:

- Tỷ lệ `returned / published` theo exchange, routing key, reply code.
- Tỷ lệ `nacked / published` và số `confirm timeout`.
- Số `outstanding confirms`, thời gian từ publish đến ACK (p50/p95/p99).
- Số lần reconnect/channel shutdown, số retry và số event chuyển parking.
- ID tương quan xuyên suốt: `eventId`/`messageId`, exchange, routing key, publish sequence number **kèm định danh channel**.

Không log body có thông tin nhạy cảm; với dữ liệu đơn hàng nên log event ID và metadata cần thiết.

## 8. Tóm tắt và tài liệu tham khảo

Publisher đủ tin cậy phải quan sát **cả routing và confirm**. `basic.return` cho biết message không tới queue phù hợp, còn `basic.ack` của publisher cho biết broker đã xử lý lần publish. Một `RETURN + ACK` là kết quả hoàn toàn hợp lệ và phải được phân loại là **unroutable**, không phải publish thành công cho nghiệp vụ cần queue đích.

Asynchronous confirms mang lại throughput tốt hơn chờ ACK từng message, nhưng đòi hỏi map sequence number, xử lý ACK/NACK gộp, giới hạn in-flight và retry idempotent khi kết quả không rõ. Trong production, ghép các cơ chế này với durable outbox và monitoring để tránh mất hoặc xử lý trùng sự kiện.

Tài liệu chính thức:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm mode, ACK/NACK, thứ tự RETURN và confirm, điều kiện xác nhận message.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): `mandatory`, alternate exchange, confirm bất đồng bộ và reliability.
- [RabbitMQ — Java Tutorial 7: Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java): `ConfirmCallback`, `getNextPublishSeqNo`, `ConcurrentSkipListMap`, `multiple`.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicPublish`, channel concurrency, threading và lifecycle.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): pending confirm khi kết nối lỗi, publish lại và khả năng phát sinh duplicate.

> **Ghi nhớ:** `mandatory=true` bảo vệ **định tuyến**, publisher confirms bảo vệ **trách nhiệm của broker với lần publish**. Cần xử lý cả hai tín hiệu, vì ACK không đồng nghĩa đã tìm được queue đích và cũng không đồng nghĩa consumer đã xử lý xong.
