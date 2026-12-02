# Thông điệp gửi khi mất kết nối và trách nhiệm lưu, gửi lại của ứng dụng

> **Chương:** RabbitMQ Java Client  
> **Phạm vi:** Producer dùng RabbitMQ Java Client và giao thức AMQP 0-9-1; quản lý thông điệp trước và sau khi mất kết nối, nhận publisher confirm, lưu bền vững và gửi lại có kiểm soát.

## 1. Vấn đề cần giải quyết

Giả sử dịch vụ đặt hàng vừa ghi đơn hàng `ORD-1024` vào cơ sở dữ liệu rồi phát sự kiện `order.created` qua RabbitMQ. Đúng lúc gọi `channel.basicPublish(...)`, mạng giữa dịch vụ và broker bị ngắt. Khi kết nối được khôi phục, ứng dụng phải trả lời được ba câu hỏi:

1. Sự kiện đã thực sự được RabbitMQ nhận và chịu trách nhiệm hay chưa?
2. Nếu chưa có xác nhận, nội dung sự kiện còn nằm ở đâu để gửi lại?
3. Nếu gửi lại trong khi broker thực ra đã nhận lần đầu, hệ thống ngăn tác động nghiệp vụ bị thực hiện hai lần bằng cách nào?

Lỗi kết nối có thể xảy ra **trước khi ghi vào socket**, **khi dữ liệu đang truyền**, hoặc **sau khi broker đã nhận nhưng trước khi publisher nhận được phản hồi**. Hai trường hợp cuối có thể không phân biệt được chỉ bằng lỗi I/O. Vì vậy, lời gọi `basicPublish` thành công không tương đương với việc broker đã nhận và lưu thông điệp.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt khả năng **tự phục hồi kết nối/topology** của Java Client với trách nhiệm **lưu và gửi lại dữ liệu** của ứng dụng.
- Giải thích trạng thái *chưa biết kết quả* khi mất kết nối và lý do gửi lại có thể tạo bản sao.
- Thiết kế luồng phát sự kiện đáng tin cậy bằng **publisher confirms**, **mandatory return**, **transactional outbox**, **retry có giới hạn** và **consumer idempotency**.
- Xây dựng phương án kiểm thử mất mạng, broker ngừng hoạt động, ứng dụng khởi động lại và thông điệp không có tuyến đến queue.

## 2. `basicPublish` thực sự bảo đảm điều gì?

Với AMQP 0-9-1, `Channel.basicPublish(...)` gửi các frame một cách bất đồng bộ. Việc phương thức trả về bình thường **không phải biên nhận từ RabbitMQ**. Ngay cả khi các byte đã được ghi vào bộ đệm TCP, chúng vẫn có thể chưa đến broker, chưa được định tuyến hoặc chưa được lưu đủ bền vững.

| Mốc trong vòng đời thông điệp | Điều biết được | Điều chưa thể kết luận |
| --- | --- | --- |
| Đã tạo payload trong ứng dụng | Có dữ liệu để gửi ở thời điểm hiện tại | Sau khi process chết, dữ liệu có còn không? |
| `basicPublish` trả về | Java Client đã xử lý lời gọi gửi mà không báo lỗi ngay | Broker có nhận, định tuyến và lưu thông điệp không? |
| Broker trả `basic.return` khi `mandatory=true` | Thông điệp không định tuyến được đến queue theo điều kiện return | Không được đánh dấu là gửi thành công chỉ vì có confirm tiếp theo |
| Broker trả **publisher `basic.ack`** | Broker đã chấp nhận trách nhiệm theo cơ chế publisher confirms | Consumer đã thực thi nghiệp vụ thành công chưa? |
| Consumer trả **consumer `basic.ack`** | Consumer báo cho broker rằng delivery đã được xử lý | Publisher có nhất thiết nhận được thông báo về kết quả nghiệp vụ không? |

**Publisher confirm** và **consumer acknowledgement** là hai cơ chế độc lập. Với thông điệp persistent được định tuyến vào durable queue, điều kiện confirm liên quan đến việc broker đã bảo đảm ghi nhận theo cơ chế của loại queue; với quorum queue, confirm gắn với việc quorum replica đã chấp nhận thông điệp. Confirm không chứng minh tác vụ phía consumer đã hoàn thành.

Một tình huống hay bị bỏ sót: thông điệp gửi tới exchange có tồn tại nhưng không khớp binding nào. Khi `mandatory=false` (mặc định), nó có thể bị loại bỏ (hoặc xử lý bởi alternate exchange nếu đã cấu hình), **dù publisher vẫn nhận `basic.ack`**. Khi nghiệp vụ yêu cầu có ít nhất một queue nhận, cần bật `mandatory=true` và xử lý `basic.return`.

## 3. Java Client tự khôi phục những gì khi mất kết nối?

RabbitMQ Java Client hỗ trợ **automatic connection recovery** và **topology recovery**. Tính năng automatic recovery được bật mặc định từ Java Client 4.0.0; có thể khai báo rõ để người đọc code biết chủ đích. Khi nhận ra kết nối hỏng (chẳng hạn do lỗi I/O, socket timeout hoặc heartbeat bị lỡ), thư viện sẽ thử kết nối lại. Mặc định các lần thử cách nhau khoảng 5 giây và có thể cấu hình.

```java
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory factory = new ConnectionFactory();
factory.setHost("localhost");
factory.setPort(5672);
factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(true);
factory.setNetworkRecoveryInterval(5_000); // mili giây

// factory.newConnection() có thể thất bại ngay ở lần kết nối đầu tiên.
// Ứng dụng cần có cơ chế retry khởi tạo riêng.
```

Khi phục hồi, thư viện có thể mở lại connection/channel, phục hồi listeners, chế độ publisher confirms, QoS, exchanges, queues, bindings và consumers đã được theo dõi trong topology cache. Các thao tác trên **channel bị đóng do lỗi cấp channel** (ví dụ publish tới exchange không tồn tại) không tự nhiên được chữa bằng network recovery.

Tuy nhiên, **Java Client không tạo hàng đợi lưu thông điệp đang gửi trong lúc mất kết nối và không tự gửi lại chúng sau khi kết nối phục hồi**:

- Trong khoảng thời gian kết nối đã hỏng nhưng client chưa phát hiện, lời gọi gửi có thể vẫn ghi dữ liệu vào socket; broker có thể nhận hoặc không.
- Trong trạng thái đang recovery, các lời gọi publish mới thường bị từ chối bằng exception; không có outbound buffer tự động chờ recovery.
- Thư viện khôi phục đường truyền và topology, **không** có đủ thông tin nghiệp vụ để tái tạo payload, quyết định thời điểm retry hay nhận biết sự kiện trùng.
- Nếu lần `factory.newConnection()` đầu tiên thất bại, cơ chế automatic recovery chưa có connection nào để khôi phục. Ứng dụng phải tự retry việc khởi tạo kết nối.

> **Quy tắc:** Kết nối được phục hồi chỉ có nghĩa đường giao tiếp sẵn sàng trở lại. Nó **không** chứng minh các thông điệp trong lúc mất kết nối đã được gửi lại.

## 4. Các trạng thái không thể suy ra chỉ từ ngoại lệ

```mermaid
sequenceDiagram
    participant A as Ứng dụng / Java Client
    participant B as RabbitMQ broker
    A->>B: basic.publish(eventId=evt-42)
    Note over A,B: Mạng đứt tại một thời điểm bất kỳ
    alt Broker chưa nhận thông điệp
        Note over B: Không có evt-42
    else Broker đã nhận, confirm thất lạc
        B--xA: publisher basic.ack
        Note over B: evt-42 đã được chấp nhận
    end
    Note over A: Không nhận được confirm => kết quả chưa biết
    A->>B: Gửi lại evt-42 sau recovery
    Note over A,B: Có thể cần gửi lại để tránh mất dữ liệu; consumer phải chống xử lý trùng
```

| Hiện tượng | Có thể kết luận? | Cách ứng dụng xử lý |
| --- | --- | --- |
| Exception ngay khi gọi `basicPublish` | Không có cơ sở bảo đảm broker đã nhận | Giữ bản ghi chưa xác nhận, chuẩn bị retry |
| Đã gọi publish, chờ confirm rồi timeout | **Không biết** broker đã nhận hay chưa | Giữ thông điệp, gửi lại với cùng `eventId` |
| Kết nối đứt sau khi broker xác nhận nhưng confirm thất lạc | Broker đã nhận, ứng dụng **không biết** | Retry có thể sinh duplicate; consumer idempotent |
| Nhận publisher `basic.nack` | Broker không nhận trách nhiệm đối với thông điệp tương ứng | Lên lịch gửi lại; điều tra nếu lặp lại |
| Nhận publisher `basic.ack`, không bị `basic.return` | Thành công ở lớp publish/routing trong điều kiện đã cấu hình | Có thể đánh dấu thông điệp outbox là đã gửi |
| Nhận `basic.return` với `mandatory=true` | Exchange không định tuyến được theo kỳ vọng | Không đánh dấu gửi thành công; kiểm tra binding/routing hoặc sửa cấu hình |

Sau khi xảy ra lỗi, **không thể lấy một câu trả lời chắc chắn từ TCP, `isOpen()` hay số lần gọi publish** để quyết định thông điệp đã đến broker hay chưa. Trạng thái phù hợp của thông điệp thiếu confirm là *UNKNOWN / chưa xác nhận*; cách làm an toàn khi cần tránh mất sự kiện là giữ lại và retry, rồi xử lý trùng ở phía consumer.

## 5. Chọn mức bảo đảm phù hợp với nghiệp vụ

| Mục tiêu | Cách triển khai thường gặp | Đánh đổi |
| --- | --- | --- |
| **At most once** – chấp nhận mất một số thông điệp | Gửi một lần; không giữ bản sao để retry | Ít xử lý nhưng có thể mất sự kiện khi lỗi |
| **At least once** – ưu tiên không mất sự kiện | Lưu bền vững, chỉ xóa/đánh dấu đã gửi sau confirm, retry khi chưa xác nhận | Có thể nhận trùng; cần idempotency |
| **Exactly once ở cấp hiệu ứng nghiệp vụ** | At-least-once kết hợp định danh sự kiện, ràng buộc duy nhất và transaction tại nơi xử lý | Phức tạp hơn; không tự có chỉ nhờ RabbitMQ |

Với sự kiện tạo đơn, ghi nhận thanh toán, cập nhật tồn kho hay thông báo bắt buộc, chiến lược phổ biến là **at-least-once + consumer idempotent**. Một producer riêng lẻ không thể biết chắc trường hợp "broker đã nhận nhưng confirm bị mất"; vì thế lời hứa "gửi đúng một lần" chỉ từ retry và network recovery là không đúng.

## 6. Publisher confirms: biết lúc nào RabbitMQ đã nhận trách nhiệm

Trên từng channel dùng để gửi thông điệp quan trọng, gọi `channel.confirmSelect()` **một lần** trước khi publish. RabbitMQ sau đó trả publisher `basic.ack` hoặc `basic.nack` cho các publish sequence number trên channel. `multiple=true` nghĩa là xác nhận một nhóm sequence number tới và bao gồm số được gửi trong callback.

Ví dụ tối giản với một thông điệp mỗi lần chờ:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;

// channel đã được tạo trên một connection đang hoạt động.
channel.confirmSelect(); // Cấu hình một lần cho channel

String eventId = "evt-42"; // Giữ nguyên qua mọi lần retry
byte[] body = "{\"orderId\":\"ORD-1024\"}"
        .getBytes(StandardCharsets.UTF_8);

AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
        .messageId(eventId)
        .contentType("application/json")
        .deliveryMode(2) // persistent; cần đi cùng queue phù hợp
        .build();

channel.basicPublish("orders.events", "order.created", true, props, body);
channel.waitForConfirmsOrDie(10_000);

// Đến đây publisher confirm đã thành công; còn phải bảo đảm không có
// basic.return (mandatory=true) trước khi coi sự kiện được định tuyến.
```

`waitForConfirmsOrDie(timeout)` là cách dễ học nhưng giới hạn throughput vì chờ đồng bộ. Khi timeout, `nack` hoặc connection lỗi, không được coi thông điệp là đã mất chắc chắn hay đã thành công chắc chắn; cần áp dụng chính sách lưu và gửi lại. Giá trị timeout phải phù hợp với độ trễ thực tế, heartbeat và tình trạng tải của broker.

Với lưu lượng lớn, dùng `addConfirmListener(ackCallback, nackCallback)` và `channel.getNextPublishSeqNo()` trước khi publish để ánh xạ **sequence number trên channel → outbox event ID**. Một callback `multiple=true` phải cập nhật đúng toàn bộ nhóm sequence number liên quan. Confirm callback chạy trong luồng do thư viện quản lý, nên callback chỉ nên cập nhật trạng thái/đẩy công việc cho worker khác; **không nên publish lại trực tiếp từ callback**. Sau khi channel/connection lỗi, những sequence chưa được confirm phải được trả về trạng thái cho phép retry; sequence number thuộc phạm vi từng channel và không được dùng như event ID nghiệp vụ.

### `mandatory` và `basic.return` bổ sung cho confirms

Với một sự kiện bắt buộc có người nhận, gọi `basicPublish(..., true, ...)` và đăng ký `ReturnListener` (hoặc API callback tương ứng với phiên bản client đang dùng). `basic.return` chỉ báo rằng thông điệp **không route được**; publisher `basic.ack` có thể vẫn đến sau đó. Bởi vậy, quyết định `SENT` phải dựa trên **confirm thành công và không có return tương ứng**.

```java
channel.addReturnListener((replyCode, replyText, exchange, routingKey,
                           properties, returnedBody) -> {
    String eventId = properties.getMessageId();
    // Tra eventId trong bản ghi outbox; đánh dấu UNROUTABLE để xử lý.
    // Callback này cần liên kết với messageId khi có nhiều publish đồng thời.
    System.err.printf("Unroutable event=%s, reply=%d %s%n",
            eventId, replyCode, replyText);
});
```

Nếu publish tới **exchange không tồn tại**, broker đóng channel bằng lỗi giao thức; đây không phải một trường hợp `basic.return` thông thường. Cần kiểm tra lại cấu hình exchange, topology và quyền truy cập, thay vì retry vô hạn theo cùng cấu hình sai.

## 7. Ứng dụng phải lưu thông điệp ở đâu?

Giữ payload trong `List`, `BlockingQueue` hoặc `ConcurrentHashMap` chỉ giúp phục hồi tạm thời khi **process vẫn còn sống**. Nếu ứng dụng crash, deploy lại, máy chủ mất điện hoặc bị hệ điều hành hủy, hàng đợi trong RAM mất theo. Bảo đảm at-least-once qua cả việc ứng dụng khởi động lại thường cần **bản ghi bền vững** trong database, log bền vững hoặc storage tương đương.

Đối với nghiệp vụ đã dùng cơ sở dữ liệu quan hệ, **transactional outbox** giải quyết thêm một vấn đề: cập nhật nghiệp vụ thành công nhưng sự kiện chưa kịp publish. Ứng dụng ghi thay đổi nghiệp vụ và một outbox event **trong cùng transaction của cùng database**:

```mermaid
flowchart TD
    A[Nhận yêu cầu tạo đơn] --> B[BEGIN transaction]
    B --> C[Ghi đơn hàng]
    C --> D[Ghi outbox event cùng transaction]
    D --> E[COMMIT]
    E --> F[Outbox worker lấy event PENDING]
    F --> G[Publish với eventId cố định]
    G --> H{Confirm ACK và không bị return?}
    H -->|Có| I[Đánh dấu SENT trong database]
    H -->|Không, timeout, mất kết nối| J[Giữ event và lên lịch retry]
    J --> F
```

Ở đây, **lưu trong outbox xảy ra trước** thao tác gửi qua RabbitMQ. Việc publish chỉ đổi trạng thái của bản ghi sau khi có bằng chứng đủ tin cậy. Nếu lỗi khi lưu trạng thái `SENT` sau khi broker đã nhận, lần chạy tiếp theo có thể publish lại; điều này vẫn an toàn khi downstream có idempotency.

Ví dụ cấu trúc bảng PostgreSQL minh họa:

```sql
CREATE TABLE message_outbox (
    event_id UUID PRIMARY KEY,
    aggregate_id VARCHAR(100) NOT NULL,
    exchange_name VARCHAR(255) NOT NULL,
    routing_key VARCHAR(255) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempt_count INT NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    locked_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at TIMESTAMPTZ
);

CREATE INDEX idx_outbox_ready
    ON message_outbox (status, next_attempt_at);

-- Ghi lệnh cập nhật nghiệp vụ + INSERT outbox trong CÙNG transaction.
BEGIN;
INSERT INTO orders (id, status) VALUES (:order_id, 'CREATED');
INSERT INTO message_outbox (
    event_id, aggregate_id, exchange_name, routing_key, payload
) VALUES (
    :event_id, :order_id, 'orders.events', 'order.created',
    CAST(:json_payload AS jsonb)
);
COMMIT;
```

Các cột và bảng `orders` chỉ để minh họa; khi triển khai thực tế, khóa, serialization, transaction và schema phải phù hợp ứng dụng. Nên lưu payload/metadata cần thiết để **tái tạo cùng một sự kiện**, không đọc lại trạng thái mới nhất rồi tạo ra nội dung khác trong lúc retry.

### Mô hình trạng thái của outbox

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| `PENDING` | Đã lưu bền vững, chưa có confirm hợp lệ | Worker có thể claim và publish |
| `IN_FLIGHT` | Worker đang nắm lease để publish/chờ confirm | Giới hạn thời gian; lease hết hạn thì cho phép retry |
| `SENT` | Confirm thành công, không có return tương ứng | Giữ để kiểm toán hoặc dọn theo retention |
| `RETRY` | Chưa xác nhận / lỗi tạm thời | Chờ `next_attempt_at`, rồi claim lại |
| `FAILED` | Hết ngân sách retry hoặc lỗi cấu hình phải can thiệp | Cảnh báo, sửa lỗi và cho phép thao tác phát lại có kiểm soát |

Khi nhiều instance cùng chạy, cần **claim nguyên tử** bằng row lock/`SKIP LOCKED`, lease có hạn hoặc cơ chế tương đương để tránh hai worker lấy cùng bản ghi liên tục. Lease cần được gia hạn hoặc làm mới đúng cách nếu publish/confirm mất nhiều thời gian. Sau crash, bản ghi `IN_FLIGHT` hết hạn phải trở lại diện xử lý; đừng để nó kẹt vĩnh viễn.

## 8. Luồng gửi lại trong ứng dụng Java

Pseudo-code dưới đây cố tình tách trách nhiệm RabbitMQ Client và kho dữ liệu outbox. Các hàm như `claimReady`, `markSent`, `scheduleRetry`, `markUnroutable` là hành vi phải hiện thực bằng transaction database; không phải API có sẵn của RabbitMQ Java Client.

```java
// Chạy trong outbox worker, dùng một channel publisher chuyên dụng.
// Trường hợp một worker chỉ gửi một message tại một thời điểm trên channel.
void publishPending(Channel channel, OutboxStore store) throws Exception {
    channel.confirmSelect(); // Chỉ cần cấu hình một lần khi tạo channel

    while (running) {
        OutboxEvent event = store.claimReady(); // Có lease và cơ chế retry sau crash
        if (event == null) {
            waitForNextPollingCycle();
            continue;
        }

        // eventId và payload không đổi qua các lần gửi.
        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .messageId(event.eventId())
                .deliveryMode(2)
                .contentType("application/json")
                .build();

        try {
            // ReturnListener được đăng ký khi khởi tạo channel và ghi nhận
            // eventId nhận từ basic.return vào outbox/cơ chế đồng bộ tương ứng.
            channel.basicPublish(event.exchange(), event.routingKey(),
                    true, props, event.payload());

            channel.waitForConfirmsOrDie(10_000);

            if (store.wasReturned(event.eventId())) {
                store.markUnroutable(event.eventId());
            } else {
                store.markSent(event.eventId());
            }
        } catch (Exception error) {
            // Chưa biết chắc broker đã nhận hay chưa. Giữ nguyên eventId.
            store.scheduleRetry(event.eventId(), error);
            // Khi channel không còn sử dụng được, phải tạo/đợi channel
            // hợp lệ trước lượt publish tiếp theo.
            if (!channel.isOpen()) {
                break;
            }
        }
    }
}
```

Đây là **khung thuật toán**, chưa phải một lớp Java hoàn chỉnh có thể copy chạy ngay: `OutboxStore`, `OutboxEvent`, bộ lập lịch và vòng đời channel là các abstraction do ứng dụng triển khai. Khi hiện thực, phải xử lý race giữa callback `basic.return`, publisher confirm và transaction cập nhật outbox để một return không bị bỏ sót. Cách đơn giản nhất khi học là **một publish đang chờ xác nhận trên một channel**, lưu dấu return ứng với `messageId`, rồi chốt trạng thái sau khi xử lý đủ hai tín hiệu. Trong hệ thống tải cao, dùng map sự kiện đang chờ theo ID, quản lý sequence number của confirms và một luồng cập nhật trạng thái tuần tự/có đồng bộ.

Kết nối và channel nên được tái sử dụng phù hợp với vòng đời ứng dụng, thay vì tạo TCP connection mới cho từng thông điệp. Tránh chia sẻ cùng một `Channel` để publish đồng thời từ nhiều thread: Java Client cảnh báo nguy cơ trộn frame, sai thứ tự và làm hỏng xử lý confirms. Dùng channel chuyên dụng cho publisher hoặc phân chia channel theo luồng phù hợp.

### Trật tự thao tác bắt buộc

1. **Ghi bền vững** business event trước khi báo nghiệp vụ hoàn tất.
2. **Claim** một nhóm outbox record tới hạn, giới hạn số record đang gửi.
3. **Publish** với `eventId`/`messageId` bất biến, persistent delivery khi phù hợp.
4. **Chờ hoặc theo dõi confirm**, đồng thời bắt `basic.return` cho các trường hợp cần route.
5. **Đánh dấu `SENT`** chỉ khi confirm hợp lệ và không bị return; còn lại giữ để retry/điều tra.
6. **Khởi động lại/recovery:** tìm record chưa `SENT` và có thể xử lý, tiếp tục publish với cùng ID.

**Lưu ý về ranh giới giao dịch:** `COMMIT` vào database ứng dụng và publisher confirm từ RabbitMQ không tạo thành một transaction phân tán nguyên tử. Outbox giải quyết mất sự kiện giữa hai hệ thống thông qua lưu trước, gửi lại và idempotency; nó không xóa bỏ khả năng duplicate.

## 9. Retry có kiểm soát: khi nào gửi lại, gửi lại ra sao?

Không nên dùng vòng lặp `while(true) basicPublish(...)` ngay khi gặp exception. Lúc broker mất mạng, retry liên tục chỉ tạo tải CPU/network và spam log; khi broker trở lại, lượng thông điệp dồn có thể đẩy hệ thống vào quá tải.

Chính sách tối thiểu nên có:

- **Exponential backoff với jitter:** ví dụ các khoảng nền 1, 2, 4, 8, 16, 30 giây, thêm ngẫu nhiên nhẹ để các instance không gửi đồng loạt; giới hạn mức tối đa.
- **Giới hạn thông điệp in-flight:** điều tiết số record đang chờ confirm, tốc độ gửi theo khả năng broker; nếu dùng outbox database, đặt ngưỡng backlog và tuổi record.
- **Phân loại lỗi:** mất kết nối, timeout hoặc broker tạm quá tải có thể retry; sai tên exchange, quyền truy cập, binding hoặc schema phải được sửa trước khi lặp lại vô hạn.
- **Tách ngân sách retry và giữ dữ liệu:** hết số lần tự động retry thì chuyển sang `FAILED` để cảnh báo/điều tra, **không âm thầm xóa** sự kiện quan trọng.
- **Giới hạn thời gian thao tác và hủy đúng cách:** nếu nhận tín hiệu dừng, dừng claim mới, xử lý/chốt các in-flight trong giới hạn rồi dựa vào outbox để phục hồi sau restart.
- **Quan sát flow control:** resource alarm của RabbitMQ có thể làm publish bị chặn; timeout và backpressure phải phản ánh tình trạng broker, không coi mọi publish chậm là lỗi mạng.

Ví dụ công thức đơn giản (giả sử `attempt` bắt đầu từ 1):

```text
baseDelay = min(30 giây, 1 giây * 2^(attempt - 1))
retryDelay = baseDelay + random(0 .. 25% * baseDelay)
nextAttemptAt = now + retryDelay
```

Thông điệp có SLA nghiêm ngặt nên có cơ chế đánh dấu và xử lý quá hạn riêng; việc tự động retry sau nhiều giờ có thể không còn phù hợp ngữ cảnh nghiệp vụ. Nếu thứ tự của các sự kiện trên cùng đơn hàng là quan trọng, phải thiết kế một chiến lược serialization theo `aggregateId` hoặc luồng xử lý có kiểm soát: một event cũ bị retry có thể bị một event mới vượt qua nếu các worker publish độc lập.

## 10. Gửi lại đồng nghĩa phải chống xử lý trùng ở consumer

Xét hai lượt publish cùng `eventId = evt-42`:

1. Lượt đầu đã được broker lưu và phân phối nhưng `basic.ack` cho publisher bị rơi do mất mạng.
2. Producer thấy timeout, giữ outbox event ở `RETRY`.
3. Sau recovery, producer gửi lại chính `evt-42`.
4. Consumer có thể thấy hai delivery dù producer chỉ có một sự kiện nghiệp vụ.

Consumer phải xử lý theo định danh sự kiện **bền vững và bất biến** (`messageId` hoặc ID đặt trong payload), không dựa duy nhất vào cờ `redelivered`. Cờ này mô tả delivery được broker phát lại; nó **không** đảm bảo phát hiện hai lần publish độc lập của cùng một event.

Một cách phổ biến là có bảng `processed_events` với khóa duy nhất `(consumer_name, event_id)` và cập nhật business state trong **cùng transaction**:

```sql
BEGIN;

-- Khóa duy nhất ngăn cùng consumer áp dụng một event hai lần.
INSERT INTO processed_events (consumer_name, event_id)
VALUES ('billing-service', :event_id)
ON CONFLICT DO NOTHING;

-- Nếu INSERT đã tồn tại: bỏ qua side effect và COMMIT.
-- Nếu INSERT mới thành công: thực hiện cập nhật nghiệp vụ ở đây,
-- cùng transaction với processed_events.

COMMIT;
```

Sau **khi commit thành công**, consumer mới gửi `basicAck` cho delivery đang xử lý. Nếu commit thành công nhưng ack bị mất, broker có thể redeliver và thao tác idempotent sẽ bỏ qua tác động trùng. Các side effect bên ngoài database như gọi API thanh toán hay gửi email đòi hỏi thêm idempotency key của dịch vụ đích hoặc một outbox khác; chỉ ràng buộc SQL không đủ để ngăn tác động bên ngoài được gọi hai lần.

## 11. Thí nghiệm xử lý mất kết nối

Có thể chạy RabbitMQ trong môi trường lab, tạo một producer với outbox lưu vào database và consumer ghi `eventId` đã nhận. Với mỗi kịch bản, ghi lại `eventId`, số lần publish, publisher ack/nack/return, trạng thái outbox và số hiệu ứng nghiệp vụ thật tại consumer.

| Kịch bản | Cách thực hiện | Điều cần quan sát |
| --- | --- | --- |
| Broker không chạy khi ứng dụng khởi động | Dừng broker trước `newConnection()` | Lần kết nối đầu thất bại; ứng dụng phải có retry khởi tạo riêng; outbox không mất |
| Mạng mất trước khi publish | Chặn kết nối hoặc dừng broker rồi gọi publish | Publish thất bại/chưa xác nhận; event vẫn có mặt trong outbox |
| Mất mạng lúc đang chờ confirm | Gửi event rồi ngắt đường mạng trước khi nhận ack | Event ở trạng thái chưa chắc chắn, sau đó retry với cùng `eventId` |
| Broker phục hồi | Mở lại mạng và chờ recovery | Kết nối trở lại; chỉ outbox worker chủ động phát lại event chưa `SENT` |
| Producer bị crash | Dừng process sau khi commit outbox nhưng trước khi mark `SENT` | Khởi động lại vẫn tìm được event để gửi |
| Routing key sai, `mandatory=true` | Gửi tới exchange có tồn tại nhưng không có binding khớp | Nhận `basic.return`; không đánh dấu `SENT` dù có thể có publisher ack |
| Exchange không tồn tại | Gửi với tên exchange sai | Channel error; sửa cấu hình trước khi retry |
| Nhận duplicate | Cố ý gửi cùng `eventId` hai lần | Consumer chỉ áp dụng cập nhật nghiệp vụ một lần |

**Kết quả đạt yêu cầu:** khi hệ thống hoạt động lại, mọi sự kiện quan trọng đã commit vào outbox hoặc ở `SENT` hoặc đang chờ một cách quan sát được; không biến mất trong im lặng. Việc số delivery có thể lớn hơn số event gốc là hợp lệ, miễn số side effect nghiệp vụ được kiểm soát.

## 12. Quan sát và vận hành

Một hệ thống retry đáng tin cậy cần nhìn thấy **tình trạng sự kiện** chứ không chỉ trạng thái TCP connection. Những chỉ số hữu ích:

| Chỉ số / cảnh báo | Giá trị sử dụng |
| --- | --- |
| `outbox_pending_count`, `outbox_retry_count`, `outbox_failed_count` | Nhìn backlog và các bản ghi cần can thiệp |
| `oldest_unsent_age_seconds` | Phát hiện sự kiện mắc kẹt dù tổng lượng gửi thấp |
| `publisher_confirm_latency`, `publisher_nack_total` | Đo độ trễ và độ tin cậy xác nhận của broker |
| `publisher_return_total` theo exchange/routing key | Phát hiện sai cấu hình route |
| `connection_recovery_total`, `connection_down_duration` | Xác định sự cố kết nối kéo dài |
| `publish_retry_total`, `consumer_duplicate_total` | Đánh giá retry và hành vi idempotent |

Log nên mang theo `eventId`, `aggregateId`, attempt, exchange, routing key, confirm state và nguyên nhân lỗi; không log payload có dữ liệu nhạy cảm. Cảnh báo theo **tuổi sự kiện chưa gửi**, tỷ lệ `FAILED`, `basic.return` và độ trễ confirm sẽ phản ánh chất lượng giao sự kiện thực tế tốt hơn chỉ số "RabbitMQ đang mở kết nối".

## 13. Sai lầm thường gặp

| Sai lầm | Hậu quả | Điều chỉnh |
| --- | --- | --- |
| Nghĩ `automaticRecoveryEnabled(true)` sẽ gửi lại mọi `basicPublish` | Mất thông điệp khi kết nối đứt | Lưu outbox và quản lý retry tại ứng dụng |
| Xóa event ngay khi `basicPublish` không ném exception | Broker có thể chưa nhận hoặc chưa lưu | Chờ publisher confirm và kiểm tra routing |
| Chỉ dùng confirm, không kiểm tra return | Event không vào queue nhưng vẫn có confirm | Dùng `mandatory=true` và return handler nếu yêu cầu phải route |
| Timeout thì tạo event ID mới để retry | Consumer khó nhận ra trùng | Giữ nguyên ID nghiệp vụ của event |
| Dùng queue trong RAM làm nguồn duy nhất | Mất dữ liệu khi ứng dụng restart | Dùng kho bền vững/outbox |
| Publish lại trực tiếp bên trong confirm callback | Làm nghẽn luồng xử lý I/O/callback | Đưa nhiệm vụ retry cho worker riêng |
| Nhiều thread chia sẻ một channel và publish đồng thời | Hỏng frame hoặc liên kết sequence confirm | Dùng channel chuyên dụng/phân luồng, đồng bộ khi bắt buộc |
| Không có hạn mức backlog hoặc retry | Broker hồi phục rồi quá tải tiếp | Backoff, jitter, max in-flight, giám sát backlog |
| Consumer không idempotent | Cập nhật đơn, trừ tiền, gửi email hai lần | Unique event ID và transaction/ idempotency key |

## 14. Tự kiểm tra và bài tập thực hành

**Câu hỏi 1.** `basicPublish` trả về bình thường, nhưng một giây sau ứng dụng phát hiện mất mạng. Có được đánh dấu event là `SENT` không? Hãy giải thích bằng publisher confirm.

**Câu hỏi 2.** Tại sao `mandatory=true` cần được kết hợp với return handler, trong khi publisher confirms đã bật?

**Câu hỏi 3.** Một service đã ghi đơn hàng vào database rồi crash trước khi publish sự kiện. Outbox xử lý điểm lỗi này bằng transaction nào?

**Câu hỏi 4.** Broker lưu thông điệp và gửi publisher ack, nhưng ack bị thất lạc. Producer sẽ làm gì và consumer cần có bảo đảm gì?

**Bài tập:** Tạo producer Java với outbox bền vững, publisher confirms và `mandatory=true`. Tạo `eventId` UUID duy nhất cho mỗi sự kiện nghiệp vụ. Cố ý tắt RabbitMQ sau khi commit outbox, sau đó bật lại. Kiểm tra event được gửi sau recovery, dữ liệu outbox không mất qua khởi động lại và một lần retry không khiến consumer áp dụng cùng nghiệp vụ hai lần. Bổ sung metric `oldest_unsent_age_seconds` và cảnh báo khi event quá hạn.

### Ghi nhớ

Ứng dụng phải chủ động **lưu trước, xác nhận sau, và gửi lại những gì chưa được xác nhận**. RabbitMQ Java Client có thể khôi phục connection/channel và topology, nhưng không giữ hộ outbound message để phát lại sau lỗi. Với sự kiện quan trọng, phương án thực tế là **transactional outbox + publisher confirms + kiểm tra return + retry có kiểm soát + idempotent consumer**.

## Tài liệu tham khảo chính thức

- [RabbitMQ Java Client API Guide – Automatic Recovery và Effects on Publishing](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ – Publishers](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ Tutorial #7 (Java) – Reliable Publishing with Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
