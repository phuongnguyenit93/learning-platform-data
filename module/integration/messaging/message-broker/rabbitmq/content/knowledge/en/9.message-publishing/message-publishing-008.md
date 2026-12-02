# Giới hạn lượng thông điệp đang gửi để kiểm soát bộ nhớ trong RabbitMQ

## 1. Vì sao publisher có thể hết bộ nhớ dù RabbitMQ vẫn đang chạy?

Một dịch vụ đặt hàng phát sự kiện `OrderCreated` mỗi khi giao dịch thành công. Khi tải thấp, Java hoặc Spring AMQP gửi message nhanh, broker định tuyến qua exchange/binding vào queue, rồi phản hồi **publisher confirm**. Nhưng khi có đợt tải đột biến, broker bận ghi đĩa, quorum queue phải nhân bản dữ liệu hoặc kết nối mạng chậm, xác nhận có thể đến muộn.

Nếu publisher **tiếp tục tạo và giữ không giới hạn các message chờ xác nhận**, bộ nhớ ứng dụng sẽ tăng. Không nhất thiết là RabbitMQ bị lỗi: có thể chính service publisher tích lũy hàng trăm nghìn đối tượng payload, correlation data, futures, retry tasks hoặc message trong một `BlockingQueue` không giới hạn. Hậu quả có thể là GC kéo dài, độ trễ tăng, `OutOfMemoryError`, kết nối bị đóng và kết quả publish không chắc chắn.

Đối với hệ thống RabbitMQ bất đồng bộ dùng Java/Spring AMQP, một nguyên tắc quan trọng là **bounded publishing**: chỉ cho phép tối đa một số message hoặc byte chưa được xác nhận, và truyền tín hiệu giảm tốc trở lại nguồn sinh sự kiện khi đã đầy.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt message **đang chờ gửi trong ứng dụng**, message **đã publish nhưng chưa confirm**, message **đang nằm trong queue** và delivery **chưa được consumer ack**.
2. Ước lượng bộ nhớ publisher theo cả **số message** và **kích thước payload**.
3. Thiết kế **in-flight window** có giới hạn bằng `Semaphore` hoặc cơ chế credit tương đương.
4. Xử lý publisher confirm `ack`/`nack`, cờ `multiple`, timeout và connection recovery mà không giải phóng permit hai lần.
5. Áp dụng ví dụ RabbitMQ Java Client và Spring AMQP; bổ sung publisher returns, retry, outbox và quan sát tải.
6. Phân biệt backpressure phía client với queue length limits, broker flow control và consumer prefetch.

## 2. Nhận diện bốn nhóm message khác nhau

```mermaid
flowchart LR
    S["Nguồn dữ liệu<br/>API / outbox / batch"] --> A["Ứng dụng publisher<br/>chờ slot / chờ gửi"]
    A -->|"basic.publish"| I["Client in-flight<br/>chờ publisher confirm"]
    I -->|"TCP + AMQP"| B["RabbitMQ exchange"]
    B -->|"binding/routing"| Q[("Queue<br/>Ready")]
    Q -->|"basic.deliver"| U["Consumer<br/>Unacked"]
    B -.->|"publisher ack/nack"| I
    U -.->|"consumer basic.ack"| Q
```

| Nhóm | Nằm ở đâu? | Khi nào được giải phóng? | Cơ chế kiểm soát |
|---|---|---|---|
| **Đầu vào chờ publish** | Executor queue, bộ nhớ ứng dụng, batch hoặc outbox | Khi ứng dụng lấy ra gửi hoặc từ chối/ghi bền | Bounded queue, admission control, rate limit, outbox |
| **Publisher in-flight** | Trạng thái theo dõi ở client: sequence number, message ID, correlation/future và có thể cả payload | Khi nhận confirm, timeout được xử lý hoặc đóng/reconcile kết nối | **Semaphore/credit window**, publisher confirms |
| **Message Ready** | RabbitMQ queue, chờ giao | Khi broker giao, hết TTL, bị loại theo policy hoặc thao tác quản trị | Consumer capacity, TTL, queue limits, broker alarms |
| **Message Unacked** | Delivery đã giao consumer nhưng chưa ack | Khi consumer ack/nack hoặc connection đóng và broker xử lý redelivery | Consumer prefetch, concurrency, manual ack |

Đừng nhầm **publisher confirm** với **consumer acknowledgement**: publisher confirm báo broker đã nhận trách nhiệm đối với lần publish theo semantics của exchange/queue; consumer ack báo broker có thể hoàn tất một delivery đã xử lý. Confirm **không có nghĩa** consumer đã xử lý xong.

### 2.1. Vì sao chỉ giới hạn queue length chưa đủ?

Đặt `x-max-length=10000` trên queue sẽ ảnh hưởng đến backlog **tại broker**, nhưng publisher có thể đã tạo một hàng đợi nội bộ một triệu đối tượng Java trước khi gọi `basicPublish`. Queue limit không tự dọn bộ nhớ này.

Tương tự, RabbitMQ có thể kích hoạt memory/disk alarms hoặc `connection.blocked` để giảm lưu lượng publish. Nếu ứng dụng phản ứng bằng cách **đưa thêm message vào một queue không giới hạn trong RAM**, nó chỉ chuyển điểm nghẽn từ broker sang ứng dụng.

**Quy tắc:** khi không còn slot in-flight, publisher phải **chờ có giới hạn**, **từ chối sớm**, **giảm tốc nguồn**, hoặc **ghi công việc vào nơi lưu bền có giới hạn/quota**. Không tạo thêm một backlog vô hạn trong bộ nhớ để tránh chặn thread.

## 3. Ước lượng ngân sách bộ nhớ

### 3.1. Giới hạn theo số message

Giả sử một publisher giữ tối đa `W` message chưa confirm; mỗi message cần khoảng `S` byte payload cùng `H` byte đối tượng/correlation metadata:

\[
M_{\text{publisher}} \approx W \times (S + H).
\]

Nếu `W=1000`, `S=64\,\text{KiB}`, chưa tính overhead thì riêng payload có thể chiếm khoảng **62,5 MiB**. Nếu payload lên tới `2\,\text{MiB}`, cùng một window 1000 đã tương ứng gần **1,95 GiB** payload: số lượng message giống nhau nhưng rủi ro bộ nhớ hoàn toàn khác.

Một ước lượng nhanh:

| Window tối đa | Kích thước payload trung bình | Payload có thể tồn tại nếu giữ toàn bộ |
|---:|---:|---:|
| 64 message | 4 KiB | 256 KiB |
| 256 message | 32 KiB | 8 MiB |
| 1.000 message | 64 KiB | Khoảng 62,5 MiB |
| 1.000 message | 2 MiB | Khoảng 1,95 GiB |

Đây là **ước lượng thô**, không phải tổng heap chính xác. Java objects, mã hóa UTF-8, serialization, TLS/native buffers, event-loop/network buffers, retry queues và garbage collector cũng tiêu thụ tài nguyên.

### 3.2. Giới hạn cả số lượng lẫn tổng byte

Khi kích thước message biến động, nên áp dụng đồng thời:

```text
inFlightMessageCount <= MAX_IN_FLIGHT_MESSAGES
inFlightEstimatedBytes <= MAX_IN_FLIGHT_BYTES
singlePayloadBytes    <= MAX_PAYLOAD_BYTES
```

Ví dụ:

```text
MAX_IN_FLIGHT_MESSAGES = 200
MAX_IN_FLIGHT_BYTES    = 32 MiB
MAX_PAYLOAD_BYTES      = 1 MiB
```

Publisher chỉ được gửi khi **cả ba** điều kiện được đáp ứng. Nếu message có payload lớn hơn mức cho phép, phải từ chối hoặc thiết kế cách truyền dữ liệu khác (chẳng hạn gửi một tham chiếu tới object storage an toàn thay vì nhồi file nhiều MiB vào RabbitMQ).

Lưu ý về thiết kế: một `Semaphore(200)` chỉ giới hạn **số message**, không tự giới hạn **byte**. Nếu muốn giới hạn byte, cần một bộ cấp phát theo trọng số (weighted permits) hoặc bộ đếm byte có điều kiện chờ/timeout, đồng thời chú ý tránh việc callback xác nhận bị chặn khi đang giải phóng slot.

### 3.3. Chọn window theo throughput và confirm latency

Theo nguyên lý Little's Law, lượng publish đang chờ xác nhận trong trạng thái ổn định có thể ước lượng:

\[
L \approx \lambda \times W_{\text{confirm}},
\]

trong đó `L` là số message chưa confirm, `λ` là tốc độ publish (message/giây) và `W_confirm` là độ trễ confirm trung bình (giây).

Ví dụ publish `2000 message/giây` và confirm latency trung bình `0,05 giây` tương ứng khoảng `100 message` đang chờ confirm. Nhưng **dùng p95/p99 confirm latency và kích thước message thực tế** khi thiết kế window an toàn, vì sự cố đĩa, leader election của quorum queue hoặc congestion có thể làm độ trễ tăng đột biến.

Window quá nhỏ gây nhàn rỗi đường truyền và throughput thấp; window quá lớn tăng bộ nhớ, độ trễ và số kết quả chưa rõ khi mạng đứt. Phải đo thực nghiệm với workload của chính hệ thống.

## 4. Những chiến lược publish và giới hạn tải

| Chiến lược | Cách hoạt động | Ưu điểm | Điểm yếu / khi áp dụng |
|---|---|---|---|
| Publish rồi bỏ qua confirm | Gửi liên tục, không theo dõi kết quả | Code ngắn | Không đáp ứng bài toán gửi tin cậy, dễ tích tụ dữ liệu trước socket |
| Confirm đồng bộ từng message | Gửi một message, gọi `waitForConfirms` | Đơn giản, giới hạn outstanding rất nhỏ | Throughput có thể thấp vì chờ mỗi confirm |
| Confirm đồng bộ theo batch | Gửi tối đa N message rồi chờ batch confirm | Dễ giới hạn window | Nếu một message nack/timeout, khó xác định từng message; batch dừng khi chờ |
| **Async confirms + bounded window** | Gửi tối đa N pending, giải phóng slot trong callback confirm | Có pipeline, dùng bộ nhớ có giới hạn | Cần map sequence number, xử lý `multiple`/timeout/recovery đúng |
| Durable outbox + bounded dispatcher | Ghi sự kiện cần gửi bền vững, đọc tuần tự theo hạn mức | Hấp thụ burst có kiểm soát, phù hợp transaction nghiệp vụ | Tăng độ phức tạp DB/worker và quy trình dọn dữ liệu |

Không có chiến lược nào làm publisher “miễn nhiễm” với tốc độ nguồn dữ liệu cao hơn năng lực broker. Nếu đầu vào có 10.000 sự kiện/giây nhưng broker bền vững chỉ nhận 2.000 sự kiện/giây, ứng dụng phải **giảm nhận đầu vào, xếp hàng bền vững theo quota hoặc tăng capacity**, không thể chỉ tăng buffer vô hạn.

### 4.1. Admission control ở ngay điểm vào

```mermaid
flowchart TD
    A["Cần publish một event"] --> V{"Payload hợp lệ<br/>và dưới giới hạn byte?"}
    V -->|Không| R["Reject / tách payload"]
    V -->|Có| C{"Còn slot window?"}
    C -->|Có| P["Publish + đăng ký pending confirm"]
    C -->|Không| B["Chờ có timeout / giảm tốc nguồn<br/>hoặc ghi outbox có quota"]
    B --> C
    P --> F{"Publisher confirm / timeout"}
    F -->|Ack và route hợp lệ| S["Hoàn tất trạng thái gửi"]
    F -->|Nack / return / chưa rõ| E["Ghi trạng thái lỗi, reconcile / retry an toàn"]
```

Trong HTTP API, hết slot có thể dẫn đến phản hồi overload thích hợp hoặc ghi vào outbox rồi trả về trạng thái đã tiếp nhận bền vững. Với batch job, có thể tạm dừng nguồn đọc. Với message consumer làm publisher cho sự kiện tiếp theo, cần cân nhắc **transactional outbox** để không ack input trước khi đầu ra đã được bảo đảm.

## 5. Publisher confirms là tín hiệu giải phóng in-flight

### 5.1. Confirm sequence number và cờ `multiple`

Khi bật confirm mode bằng `channel.confirmSelect()`, RabbitMQ Java Client có thể lấy **sequence number** của lần publish kế tiếp qua `channel.getNextPublishSeqNo()`. Broker phản hồi publisher `basic.ack` hoặc `basic.nack` kèm **delivery tag** (sequence number publish trên channel) và cờ `multiple`.

| Phản hồi broker | Ý nghĩa cho pending map |
|---|---|
| `ack(tag=42, multiple=false)` | Hoàn tất message có sequence 42. |
| `ack(tag=42, multiple=true)` | Hoàn tất **mọi sequence chưa được xác nhận ≤ 42** trên channel. |
| `nack(tag=43, multiple=false)` | Message 43 chưa được broker xác nhận thành công; cần xử lý thất bại. |
| `nack(tag=50, multiple=true)` | Nhiều sequence chưa hoàn tất ≤ 50 bị nack, cần xử lý từng pending entry. |

Sequence number **chỉ có phạm vi trên channel**; không dùng thay cho `eventId` nghiệp vụ. Khi channel/connection được tạo mới hoặc recovery, sequence numbers không phải ID bền vững để đối chiếu mọi lần retry.

Với callback nhận `multiple=true`, nếu chỉ giải phóng **một** permit theo `deliveryTag`, window sẽ bị “kẹt” dù nhiều message đã confirm. Nếu release permit **cả với sequence đã xử lý**, window có thể vượt giới hạn. Do đó chỉ giải phóng khi **xóa được pending entry chính xác một lần**.

### 5.2. `mandatory` và returned messages là tín hiệu khác

Nếu exchange tồn tại nhưng không có queue khớp binding, RabbitMQ có thể gửi publisher confirm `ack` dù message **không được route**. Khi yêu cầu biết message có đến queue nào hay không, dùng `mandatory=true` và xử lý `basic.return`/publisher returns.

**Không dùng `basic.return` như publisher confirm:** return báo không route được, nhưng vòng đời confirm vẫn cần kết thúc/được xử lý riêng. Trong mã mẫu ở dưới, permit được giải phóng khi **confirm** đến; listener return chỉ đánh dấu lỗi đường định tuyến. Với ứng dụng nhiều message đồng thời, phải ghép returned message và confirm qua ID/correlation thích hợp.

### 5.3. Callback phải nhanh và không chặn luồng I/O

Confirm/return callbacks của RabbitMQ Java Client được chạy trong ngữ cảnh dispatch của client. Callback nên **cập nhật trạng thái pending, metric và release permits nhanh**, không `sleep`, không gọi API mạng chậm hoặc publish lại đồng bộ trên cùng channel.

Tránh cố dùng `Semaphore.acquire()` trong callback vì khi đã hết slot, callback bị chặn sẽ không giải phóng được slot và có nguy cơ đình trệ. Nếu cần retry, **đưa công việc sang một executor/queue có giới hạn** hoặc ghi trạng thái vào outbox; không tạo `new Thread` vô hạn từ callback.

## 6. Java Client: publisher confirm bất đồng bộ với cửa sổ tối đa 64 message

Ví dụ dùng RabbitMQ Java Client (`com.rabbitmq:amqp-client`, API 5.x) và Java 17+. Chuẩn bị môi trường lab có RabbitMQ, vhost/user có quyền tạo exchange, queue, binding và publish. Biến `RABBITMQ_URI` cung cấp thông số kết nối; không ghi credentials vào source.

Mã demo tạo `1000` sự kiện nhỏ theo vòng lặp, nhưng **tối đa 64 message được đăng ký chờ confirm tại một thời điểm**. Một thread gửi message; callback hoàn tất nhanh, xóa entry và giải phóng permit. Đây là một mẫu minh họa cho **single publishing thread / one channel**, không phải một publisher multi-thread dùng chung `Channel` tùy tiện.

### 6.1. Code hoàn chỉnh

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class BoundedPublisherDemo {
    private static final int TOTAL = 1000;
    private static final int MAX_IN_FLIGHT = 64;
    private static final String EXCHANGE = "lab.orders.x";
    private static final String QUEUE = "lab.orders.created.q";
    private static final String KEY = "orders.created";

    private static void settle(
        long tag,
        boolean multiple,
        boolean nack,
        ConcurrentNavigableMap<Long, String> pending,
        Semaphore slots,
        CountDownLatch completed,
        AtomicInteger nackCount
    ) {
        // multiple=true xác nhận mọi sequence chưa hoàn tất <= tag.
        Collection<Long> ids = multiple
            ? new ArrayList<>(pending.headMap(tag, true).keySet())
            : List.of(tag);

        for (Long sequence : ids) {
            String eventId = pending.remove(sequence);
            if (eventId != null) {
                if (nack) {
                    nackCount.incrementAndGet();
                    // Production: ghi metric/trạng thái cần reconcile;
                    // không retry blocking trong callback.
                }
                slots.release();      // mỗi pending entry đúng một lần
                completed.countDown();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);
        factory.setConnectionTimeout(10_000);
        // Demo: dừng khi connection lỗi để không nhầm confirm
        // cũ với connection/channel được tự động tạo lại.
        factory.setAutomaticRecoveryEnabled(false);

        Semaphore slots = new Semaphore(MAX_IN_FLIGHT);
        ConcurrentNavigableMap<Long, String> pending =
            new ConcurrentSkipListMap<>();
        CountDownLatch completed = new CountDownLatch(TOTAL);
        AtomicInteger nacks = new AtomicInteger();
        AtomicInteger returns = new AtomicInteger();

        try (Connection connection =
                 factory.newConnection("bounded-publisher-demo");
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true
            );
            channel.queueDeclare(
                QUEUE, true, false, false, null
            );
            channel.queueBind(QUEUE, EXCHANGE, KEY);

            channel.confirmSelect();
            channel.addConfirmListener(
                (tag, multiple) -> settle(
                    tag, multiple, false,
                    pending, slots, completed, nacks
                ),
                (tag, multiple) -> settle(
                    tag, multiple, true,
                    pending, slots, completed, nacks
                )
            );
            channel.addReturnListener(returned -> {
                returns.incrementAndGet();
                // Không ghi body/secret ra log.
                // Production: ghép messageId/correlation để xử lý.
            });

            for (int i = 1; i <= TOTAL; i++) {
                // Chặn có thời hạn: không tích lũy vô hạn khi broker chậm.
                if (!slots.tryAcquire(15, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Hết slot, publish đã quá timeout"
                    );
                }

                String id = "evt-" + i;
                String json = """
                    {"eventId":"%s","eventType":"OrderCreated"}
                    """.formatted(id);
                byte[] body = json.getBytes(StandardCharsets.UTF_8);
                AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                        .messageId(id)
                        .deliveryMode(2)
                        .contentType("application/json")
                        .build();

                // Chỉ thread này chạm các thao tác publish của channel.
                long sequence = -1;
                boolean registered = false;
                try {
                    sequence = channel.getNextPublishSeqNo();
                    pending.put(sequence, id);
                    registered = true;
                    channel.basicPublish(
                        EXCHANGE, KEY, true, props, body
                    );
                } catch (Exception error) {
                    // Kết quả của lần publish có thể CHƯA RÕ nếu
                    // exception xảy ra sau khi frame đã được gửi.
                    if (!registered) {
                        slots.release();
                    } else if (pending.remove(sequence) != null) {
                        slots.release();
                    }
                    throw error; // dừng demo, không retry mù
                }
            }

            if (!completed.await(30, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Confirm timeout; pending=" + pending.size()
                );
            }
            if (nacks.get() != 0 || returns.get() != 0) {
                throw new IllegalStateException(
                    "nacks=" + nacks.get() +
                    ", unroutable=" + returns.get()
                );
            }
            System.out.println(
                "Đã confirm " + TOTAL +
                " publish; max in-flight=" + MAX_IN_FLIGHT
            );
        }
    }
}
```

### 6.2. Vì sao ví dụ này giới hạn được bộ nhớ?

1. **Trước khi publish:** `slots.tryAcquire(...)` yêu cầu một permit; hết permit thì thread publish tạm ngừng hoặc timeout.
2. **Trước khi gửi:** `getNextPublishSeqNo()` và `pending.put(sequence, eventId)` ghi nhận message đang chờ confirm. Phải đăng ký **trước `basicPublish`** để tránh confirm về nhanh hơn thao tác ghi pending.
3. **Khi nhận confirm:** callback tìm sequence tương ứng (hoặc tất cả sequence chưa hoàn tất đến `tag` khi `multiple=true`), xóa entry rồi mới `release()`.
4. **Nếu nack:** vẫn phải giải phóng permit của attempt đã hoàn tất, nhưng ghi nhận trạng thái không thành công để workflow khác quyết định retry/reconcile.
5. **Nếu timeout/mất connection:** demo phát hiện lỗi và **không khẳng định đã gửi thành công**; hệ thống production cần quản lý trạng thái chưa xác định, không mặc định mọi pending message đều chưa tới broker.

Một bất biến cần duy trì:

```text
0 <= pending.size() <= MAX_IN_FLIGHT
0 <= availablePermits <= MAX_IN_FLIGHT
```

Đối với code demo chỉ có một thread gửi, mỗi lần publish mới phải lấy permit trước. Callback có thể chạy đồng thời, nhưng `ConcurrentSkipListMap` và việc `remove(...)` chỉ trả về giá trị một lần giúp không release lặp cho cùng sequence.

**Giới hạn của ví dụ:** semaphore chỉ giới hạn **số message đang đợi confirm**, không giới hạn byte do payload lớn; vòng lặp tạo message nhỏ và không nạp sẵn toàn bộ `TOTAL` message vào RAM. Với hệ thống thật phải bổ sung hạn mức byte và giới hạn hàng đợi đầu vào. Code không hiện thực một durable retry/outbox, không quản lý callback shutdown để giải phóng tất cả trạng thái pending và không là triển khai exactly-once; hãy xem các phần sau.

### 6.3. Lỗi phổ biến trong code confirm bất đồng bộ

| Sai sót | Hậu quả | Cách làm đúng |
|---|---|---|
| Gọi `basicPublish` rồi mới ghi pending | Confirm có thể đến trước, entry không được xóa | Lấy sequence và đăng ký pending trước khi publish |
| Mỗi confirm chỉ release 1 permit | Confirm có `multiple=true` làm nhiều pending bị kẹt | Hoàn tất toàn bộ sequence chưa confirm ≤ delivery tag |
| Release permit dù pending đã bị xóa | Window vượt giới hạn, memory cap mất hiệu lực | Chỉ release khi `pending.remove` thực sự thành công |
| Dùng một `Channel` cho nhiều publisher threads | Race trong publish/sequence/frame ordering | Mỗi publisher worker có channel riêng hoặc serialize publish qua một thread |
| Retry ngay trong confirm callback | Block dispatch/I/O và có thể deadlock | Ghi trạng thái, giao retry cho luồng khác có giới hạn |
| Giữ toàn bộ body lớn trong map không giới hạn | Heap tăng theo payload và confirm latency | Bounded count + bytes, chỉ giữ correlation metadata khi đủ |
| Coi confirm timeout là broker chưa nhận | Retry tạo bản trùng khi confirm bị mất | Dùng event ID, outbox/inbox, idempotent consumer |

## 7. Mở rộng giới hạn theo byte thay vì chỉ theo số message

### 7.1. Weighted semaphore theo đơn vị KiB

Đối với payload thay đổi mạnh, một cách là dùng thêm `Semaphore` biểu diễn ngân sách byte theo **đơn vị 1 KiB**, và luôn kiểm tra giới hạn kích thước một message. Ví dụ:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final int MAX_BYTES = 32 * 1024 * 1024;  // 32 MiB
final int UNIT = 1024;                   // mỗi permit xấp xỉ 1 KiB
Semaphore byteSlots = new Semaphore(MAX_BYTES / UNIT);

int payloadBytes = encodedMessage.length;
int estimatedOverheadBytes = 512; // ví dụ; phải đo thực tế
long requiredLong =
    ((long) payloadBytes + estimatedOverheadBytes + UNIT - 1) / UNIT;
if (requiredLong < 1 || requiredLong > MAX_BYTES / UNIT) {
    throw new IllegalArgumentException("Message vượt ngân sách byte");
}
int permits = (int) requiredLong;
if (!byteSlots.tryAcquire(permits, 5, TimeUnit.SECONDS)) {
    throw new IllegalStateException("Byte budget đã đầy");
}
// Gửi message với byte budget đã giữ.
// Khi confirm/attempt hoàn tất: byteSlots.release(permits)
// CHỈ MỘT LẦN và phải xử lý trường hợp exception/timeout an toàn.
```

Đoạn này là **mảnh ghép minh họa**, không phải chương trình hoàn chỉnh: `encodedMessage` phải là byte array đã serialize, còn `permits` cần được lưu kèm từng pending entry để callback biết giải phóng bao nhiêu. Trong ứng dụng thực tế, kết hợp **count semaphore + byte semaphore** và xử lý rollback nếu chỉ lấy được một loại permit. Đặt timeout/stop flag để tránh một publisher treo vô hạn khi broker mất kết nối.

Byte budget xấp xỉ này **không bao phủ toàn bộ heap/native memory** (ví dụ TLS buffers, Jackson objects, framework channel cache, thread stacks, database cache). Số byte overhead phải được đo qua heap/profile và có hệ số an toàn.

### 7.2. Chặn có giới hạn ở đầu vào

Nếu có 1.000 HTTP requests đồng thời, tất cả đang chờ lấy semaphore thì tuy đã giới hạn message in-flight, ứng dụng vẫn có thể giữ 1.000 request object, thread hoặc payload trong RAM. Vì vậy cần **admission control trước khi deserialize hoặc giữ payload lớn**:

- Bounded thread pool/queue và timeout có kiểm soát.
- Giới hạn payload size ở HTTP gateway và service.
- Rate limit theo user/tenant và ưu tiên theo loại workload khi có SLA khác nhau.
- Với luồng batch, chỉ đọc record tiếp theo khi còn credit.
- Với outbox, chỉ fetch một trang nhỏ từ database, gửi có window rồi đánh dấu kết quả theo confirm.

**Backpressure phải truyền ngược tới nguồn sinh message**, không chỉ đặt một `Semaphore` ở tầng cuối sau khi toàn bộ backlog đã nằm trong heap.

## 8. Spring AMQP: giới hạn publisher pending confirm

Trong Spring Boot/Spring AMQP, `RabbitTemplate` và `CachingConnectionFactory` có thể giúp gửi message, lấy publisher confirms và publisher returns. Nhưng **framework không tự biết ngân sách heap, kích thước payload hay SLA của ứng dụng**, nên bạn vẫn phải đặt giới hạn cho các tác vụ đang gửi/chờ xác nhận.

### 8.1. Bật publisher confirms và returns

Ví dụ `application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST}
    port: 5672
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: orders
    requested-heartbeat: 30s
    connection-timeout: 10s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Giả định broker có vhost `orders` và tài khoản đã được cấp quyền. Các placeholder lấy từ môi trường hoặc secret manager; **không đưa password cố định vào Git**. Khi dùng TLS, phải cấu hình SSL, CA/truststore và hostname verification phù hợp (không chỉ thay port).

`publisher-confirm-type: correlated` cho phép theo dõi confirm gắn với `CorrelationData`. `publisher-returns: true` và `template.mandatory: true` phục vụ phát hiện message không route được. Chúng **không tự cài rate limiter, xử lý retry hay giới hạn in-flight**.

### 8.2. Mẫu publisher có semaphore và CorrelationData

Ví dụ Spring AMQP tương thích với các phiên bản cung cấp `CorrelationData.getFuture()` dạng `CompletableFuture` và Java 17+. Bean `RabbitTemplate` đã được Spring Boot cấu hình như trên. Đoạn code giữ tối đa 100 attempt đang chờ confirm **tại một thời điểm**, không đưa công việc chưa được cấp permit vào queue không giới hạn.

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class BoundedSpringPublisher {
    private static final int MAX_PENDING = 100;

    private final RabbitTemplate rabbitTemplate;
    private final Semaphore pendingSlots = new Semaphore(MAX_PENDING);
    private final AtomicInteger failures = new AtomicInteger();
    private final AtomicBoolean accepting = new AtomicBoolean(true);

    public BoundedSpringPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishOrderCreated(
        String json, String eventId
    ) throws InterruptedException {
        if (!accepting.get()) {
            throw new IllegalStateException("Publisher chưa phục hồi");
        }
        if (!pendingSlots.tryAcquire(3, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Quá nhiều publish chưa được xác nhận"
            );
        }
        if (!accepting.get()) {
            pendingSlots.release();
            throw new IllegalStateException("Publisher đang bị tạm dừng");
        }

        CorrelationData data = new CorrelationData(eventId);
        AtomicBoolean released = new AtomicBoolean(false);
        Runnable releaseOnce = () -> {
            if (released.compareAndSet(false, true)) {
                pendingSlots.release();
            }
        };

        // Đăng ký callback trước khi gửi, để không bỏ lỡ confirm nhanh.
        data.getFuture()
            .orTimeout(15, TimeUnit.SECONDS)
            .whenComplete((confirm, error) -> {
                boolean ack = error == null &&
                    confirm != null && confirm.isAck();
                boolean routed = data.getReturned() == null;

                if (!ack || !routed) {
                    failures.incrementAndGet();
                    // Production: ghi nhận eventId để reconcile/outbox,
                    // không retry blocking ngay trong callback.
                }
                if (error != null) {
                    // Timeout không chứng minh broker chưa nhận.
                    // Dừng nhận publish mới; cần reset/reconcile channel
                    // và pending attempts trước khi cho chạy trở lại.
                    accepting.set(false);
                }
                releaseOnce.run();
            });

        try {
            rabbitTemplate.convertAndSend(
                "orders.events",
                "orders.created",
                json,
                message -> {
                    var p = message.getMessageProperties();
                    p.setContentType("application/json");
                    p.setMessageId(eventId);
                    p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                data
            );
        } catch (RuntimeException error) {
            // Gửi ném exception vẫn có thể là trạng thái không chắc chắn.
            accepting.set(false);
            failures.incrementAndGet();
            releaseOnce.run();
            throw error;
        }
    }
}
```

**Ý nghĩa và giới hạn của mã:**

- `tryAcquire(3, TimeUnit.SECONDS)` chặn có thời hạn khi đang có tối đa 100 publish attempts chờ confirm. Cần **giới hạn cả số request đồng thời** ở tầng ingress để không giữ vô hạn các request đang đợi permit.
- Callback của `CorrelationData` giải phóng permit **một lần** nhờ `AtomicBoolean`. Nếu gửi ném exception và callback vẫn chạy sau đó, code không release permit hai lần.
- `confirm.isAck()` báo broker đã confirm; `getReturned()!=null` giúp nhận biết message không route được khi returns/mandatory được cấu hình đúng. Trạng thái này **không thay thế** business acknowledgement.
- **Timeout là trạng thái không chắc chắn**, không phải nack. Ví dụ đặt `accepting=false` để ngừng nhận thêm publish khi timeout, tránh tiếp tục mở rộng cửa sổ trong lúc những attempt cũ chưa được phân xử. Việc phục hồi/reconcile và đặt `accepting=true` phải được triển khai ở supervisor riêng **sau khi quản lý lại connection/channel và pending state**, không bật lại tùy tiện.
- Đoạn code không lưu bền danh sách `eventId` lỗi và không có cơ chế restart supervisor; do đó **chỉ là thành phần minh họa**, chưa phải giải pháp production hoàn chỉnh. Nếu yêu cầu gửi không mất, dùng outbox để có nơi đối soát và replay.
- Số `MAX_PENDING` mới giới hạn **attempt count**. Cần thêm byte budget/payload limit như phần 7.

**Một bẫy quan trọng:** gọi `orTimeout` trên future làm future hoàn tất lỗi khi quá hạn, nhưng **không chứng minh broker đã hoàn tất attempt**. Không được vừa release slot rồi tiếp tục publish vô hạn trên cùng channel chỉ vì timer đã hết; phải có trạng thái tạm dừng và quy trình khôi phục có kiểm soát.

### 8.3. Vì sao không chỉ dùng hàng đợi Executor?

Ví dụ `Executors.newFixedThreadPool(4)` mặc định có thể dùng một hàng đợi công việc **không giới hạn**. Dù chỉ 4 thread gửi AMQP, một đợt 100.000 request có thể giữ 100.000 `Runnable` và payload trong RAM.

Nếu cần executor riêng, dùng `ThreadPoolExecutor` có **bounded queue**, chính sách từ chối/đẩy tải ngược ra upstream được thiết kế và thêm in-flight window cho publisher confirms:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor publisherWorkers = new ThreadPoolExecutor(
    2, 2,
    0, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.AbortPolicy()
);
```

`AbortPolicy` ném `RejectedExecutionException` khi pool và queue đã đầy; phía gọi phải quyết định trả overload, giảm tốc hoặc ghi outbox. Việc đổi sang `CallerRunsPolicy` có thể truyền backpressure qua thread gọi nhưng cũng có thể làm chậm HTTP/consumer threads; phải xem toàn bộ chuỗi phụ thuộc và tránh deadlock.

**Bounded executor queue và bounded pending confirms giải quyết hai kho chứa khác nhau.** Nếu chỉ có một trong hai, hệ thống vẫn có thể tích backlog ở nơi còn lại.

## 9. Phục hồi lỗi: không để window bị kẹt hoặc mở quá rộng

### 9.1. Bảng các kết quả một publish attempt

| Kết quả | Có thể khẳng định gì? | Giải phóng window thế nào? | Xử lý nghiệp vụ |
|---|---|---|---|
| Publisher confirm `ack`, không bị return | Broker đã nhận trách nhiệm theo cơ chế xác nhận; có route phù hợp nếu mandatory/returns được cấu hình đúng | Xóa pending và giải phóng một lần | Đánh dấu publish accepted; **không** coi consumer đã xử lý |
| Publisher confirm `nack` | Broker không xác nhận attempt thành công | Xóa pending và giải phóng một lần | Đánh dấu failure, retry có kiểm soát |
| `basic.return` | Message không tới queue đích nào trong điều kiện mandatory | Ghi nhận trạng thái return; vẫn quản lý confirm tương ứng | Kiểm tra exchange, binding và routing key |
| Timeout confirm | **Không biết chắc** broker đã nhận chưa | Tạm dừng channel/generation; reconcile/reset pending có kiểm soát | Retry với `eventId` ổn định, idempotency |
| Connection/channel bị đóng | Confirm pending có thể chưa có kết quả | Đóng generation cũ, dọn cấu trúc pending khi supervisor khởi tạo generation mới | Reconcile outbox, tránh lẫn sequence number qua channel |
| Publisher bị chặn do resource alarm | Confirm latency tăng, permit có thể bị dùng hết | Giữ giới hạn; đừng thêm queue RAM không giới hạn | Giảm tốc, đo memory/disk broker và báo overload |

### 9.2. Automatic recovery không thay thế outbox

RabbitMQ Java Client có automatic connection recovery/topology recovery trong những điều kiện phù hợp. Framework Spring AMQP cũng có cơ chế quản lý kết nối của riêng nó. Tuy vậy:

- Publisher **không được giả định những message chưa nhận confirm sẽ tự được phát lại chính xác một lần**.
- Khi kết nối/channels được tạo lại, publish sequence number thuộc generation cũ không nên được trộn với generation mới.
- Consumer có thể được giao lại message đã xử lý nhưng ack bị mất; idempotency cần áp dụng ở **consumer**, không chỉ publisher.
- Khi service process crash, bất kỳ pending state chỉ nằm trong RAM đều mất. Nếu business transaction đã commit nhưng event chưa được gửi bền vững, cần transactional outbox hoặc cơ chế tương đương.

**Một phương án có kiểm soát:**

1. Tạm ngừng nhận attempt mới nếu phát hiện channel lỗi hoặc confirm timeout.
2. Đánh dấu những message pending theo generation cũ là **unknown**, không tự coi là failed.
3. Đóng/khôi phục connection/channel theo chính sách, đăng ký lại confirm/return callbacks và tạo window state mới.
4. Reconcile durable outbox; chỉ retry event phù hợp với chính sách, giữ nguyên `eventId`.
5. Consumer dedup và ack sau commit. Chỉ khi đường publish mới khỏe mới mở lại admission control.

### 9.3. Transactional outbox cho tác vụ không thể bị bỏ

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as Application DB + Outbox
    participant D as Bounded dispatcher
    participant R as RabbitMQ
    participant C as Consumer
    API->>DB: Commit order + outbox event trong cùng transaction
    D->>DB: Đọc tối đa N sự kiện chưa gửi
    D->>R: Publish với in-flight credits
    R-->>D: Publisher confirm
    D->>DB: Đánh dấu outbox đã được broker nhận
    R->>C: Deliver message
    C->>C: Idempotent business commit
    C-->>R: Consumer acknowledgement
```

Outbox giúp dữ liệu cần gửi không phụ thuộc vào việc giữ vô hạn trong RAM, nhưng chính **outbox dispatcher** cũng phải có batch size và pending window hữu hạn. Khi DB có backlog, cần quota/dung lượng/retention phù hợp và cảnh báo về tuổi bản ghi chưa gửi. Đánh dấu một outbox row thành “đã gửi” dựa trên kết quả publish **được xác nhận**, không dựa đơn thuần vào việc gọi `convertAndSend`.

## 10. Thực hành kiểm soát in-flight và quan sát backpressure

### 10.1. Chuẩn bị lab an toàn

Chuẩn bị RabbitMQ **môi trường lab riêng** có management plugin, account được cấp quyền trên đúng vhost và một Java project dùng `com.rabbitmq:amqp-client`. Management UI thường truy cập bằng `http://localhost:15672` nếu bật port local; Java AMQP client dùng listener AMQP (thường `5672`, hoặc listener TLS thích hợp), **không** dùng port UI.

Cấu hình một URI đã được percent-encode đúng, ví dụ **hình thức**:

```text
amqp://<user>:<encoded-password>@localhost:5672/%2F
```

`%2F` biểu diễn vhost mặc định `/`. Ví dụ chỉ minh họa cú pháp, không phải credential có thể dùng ngay. Đặt `RABBITMQ_URI` qua cơ chế secret an toàn và tránh ghi nó vào log hoặc commit. Tạo queue/exchange tên riêng của bài, không chạy thử phá hủy tài nguyên production.

Mã `BoundedPublisherDemo` ở phần 6 tự khai báo exchange direct `lab.orders.x`, durable queue `lab.orders.created.q` và binding `orders.created`. Nếu trùng với tài nguyên khác có type/arguments không tương đương, dùng vhost hoặc tên lab riêng để tránh `PRECONDITION_FAILED`.

### 10.2. Kịch bản A — Broker khỏe, xác nhận bình thường

1. Chạy Java publisher với `TOTAL=1000`, `MAX_IN_FLIGHT=64`.
2. Mở RabbitMQ Management UI, quan sát số publish/confirm, queue `Ready` và tình trạng connection `bounded-publisher-demo` trong lúc chương trình hoạt động.
3. Xác nhận sau khi chương trình kết thúc thành công, mọi attempt đã nhận publisher confirm và không có return/nack theo kiểm tra của demo.
4. Nếu chưa có consumer, queue có thể chứa 1000 message **Ready**; điều này không có nghĩa publisher vẫn đang giữ 1000 pending entries trong RAM.
5. Nếu có consumer chạy nhanh, queue có thể trống dù toàn bộ message đã được route/consume; dùng metric deliver/ack để phân biệt.

Để dễ quan sát window, có thể ghi **metric số pending và max pending** trong ứng dụng (không log toàn bộ payload). Trong ví dụ, `pending.size()` không vượt 64 nếu giữ nguyên logic và không dùng channel từ các thread khác.

**Kết quả kỳ vọng:** chương trình có thể gửi 1000 message qua thời gian, nhưng không có lúc nào nó tự theo dõi 1000 pending confirms cùng một lúc. Đây là sự khác biệt giữa **tổng công việc** và **số công việc in-flight**.

### 10.3. Kịch bản B — Confirm đến chậm

Chỉ trên **lab cô lập** và có kiểm soát, tạo workload khiến publisher confirm latency tăng (ví dụ kiểm thử với dữ liệu lớn hơn vừa phải, quorum queue có nhiều replica hoặc điều kiện I/O giả lập). Không cần cố tình làm đầy đĩa/memory của cluster đang được nhóm khác sử dụng.

Quan sát:

- Khi pending đạt `MAX_IN_FLIGHT`, publisher **ngừng gọi thêm** `basicPublish` cho tới khi có permit.
- Các callback confirm giải phóng slot, publisher mới gửi tiếp.
- Nếu confirm không quay lại trong thời gian cấu hình, `tryAcquire` hoặc `await` sẽ báo timeout; không được tự khẳng định các message đang chờ chưa được broker nhận.
- Nếu tăng window từ 64 lên 256 mà throughput không tăng, có thể bottleneck đã nằm ở broker/I/O/network; tăng thêm chỉ làm tăng số attempt chưa rõ khi có sự cố.

**Không nhầm consumer chậm với confirm chậm.** Publisher confirm xác nhận broker nhận trách nhiệm với publish; một consumer chậm có thể khiến queue backlog tăng, nhưng broker vẫn có thể confirm publish nhanh cho tới khi tài nguyên bị ảnh hưởng. Hãy xem cả confirm latency lẫn queue Ready/Unacked.

### 10.4. Kịch bản C — Payload lớn khiến count limit chưa đủ

Trong **lab**, thử chuyển payload từ vài KiB lên vài trăm KiB, giữ nguyên `MAX_IN_FLIGHT=64`. So sánh heap, thời gian GC và xác nhận của broker. Sau đó thêm **byte budget** theo phần 7, với mức `MAX_IN_FLIGHT_BYTES` phù hợp heap của ứng dụng.

| Điều thay đổi | Nếu chỉ giới hạn số message | Khi có count + byte budget |
|---|---|---|
| Payload trung bình tăng gấp 50 | 64 pending vẫn có thể giữ rất nhiều byte | Số pending giảm theo kích thước message |
| Một message lớn hơn mức cho phép | Có thể tạo buffer rất lớn và tăng GC | Từ chối/đưa payload vào storage ngoài |
| Broker chậm, backlog upstream tăng | Có thể tồn ở executor queue không giới hạn | Cần thêm bounded ingress/executor/outbox |

Đừng chỉ đo `pending.size()`; ghi thêm `estimatedInFlightBytes`, heap usage và số request/record chờ ở nguồn.

### 10.5. Kịch bản D — Mất kết nối hoặc confirm timeout

Trong lab riêng, tạo sự cố **có kiểm soát** khi đang publish. Mục tiêu không phải ép một kết quả tuyệt đối (mạng đứt đúng thời điểm là tình huống không xác định), mà là kiểm tra:

1. Publisher dừng hoặc giảm nhận attempt mới khi connection không khỏe.
2. Thread không treo vô hạn trên `Semaphore.acquire` hay tương đương.
3. Các message chưa confirm được ghi nhận là **unknown/pending reconciliation**, không bị âm thầm xóa khỏi outbox.
4. Sau phục hồi, chỉ một supervisor có quyền tạo channel/generation mới và mở lại admission control.
5. Consumer nhận các retry/redelivery an toàn nhờ `eventId` và idempotency.

Không kiểm thử bằng cách tắt node thật trong cluster production; điều đó có thể ảnh hưởng các ứng dụng khác hoặc mất quorum.

## 11. Giám sát số lượng pending và bộ nhớ

### 11.1. Metric tối thiểu ở publisher

| Metric | Điều cần biết | Tín hiệu cảnh báo |
|---|---|---|
| `publisher.inflight.count` | Số attempt đã gửi nhưng chưa confirm | Sát giới hạn kéo dài |
| `publisher.inflight.bytes` | Tổng byte ước lượng đang giữ/chờ confirm | Gần budget byte |
| `publisher.confirm.latency` | Phân phối p50/p95/p99 của thời gian từ publish tới confirm | p99 tăng, kéo theo backlog |
| `publisher.confirm.ack.rate` | Số attempt được broker xác nhận | Thấp bất thường so với publish rate |
| `publisher.confirm.nack.rate` | Attempt bị nack | Tăng đột biến |
| `publisher.return.rate` | Message mandatory không route được | Tăng sau đổi binding/routing |
| `publisher.slot.wait.time` | Thời gian chờ lấy permit | Đầu vào đang vượt capacity |
| `publisher.slot.timeout.count` | Số lượt bị timeout/admission reject | Overload hoặc broker chậm |
| `publisher.input.backlog` | Số công việc chờ trước tầng publish | Backpressure có truyền tới nguồn không? |
| `publisher.connection.blocked` | Kết nối bị broker chặn khi báo resource alarm | Cần điều tra memory/disk alarms |
| JVM heap/GC và native memory | Chi phí thực tế của ứng dụng | GC pause dài, heap gần giới hạn |

Tên metric trong bảng là **đề xuất thiết kế telemetry của ứng dụng**, không khẳng định RabbitMQ hoặc Spring đã xuất mọi metric đúng nguyên văn tên này. Gắn tag như service/queue/channel/tenant một cách có kiểm soát; tránh tạo một time series cho mỗi `eventId` vì cardinality sẽ bùng nổ.

Một chỉ số hữu ích:

```text
window_utilization = in_flight_count / max_in_flight_count
estimated_byte_utilization = in_flight_bytes / max_in_flight_bytes
```

Ví dụ window utilization thường xuyên trên 90% và confirm p99 tăng cho biết publisher đang tiến gần ngưỡng giới hạn. Nhưng **không nên tự động tăng window** nếu heap đã cao hoặc broker đang memory/disk alarm; trước tiên xác định điểm nghẽn.

### 11.2. RabbitMQ Management UI và cluster metrics

Ở phía broker, kiểm tra đồng thời:

- Exchange: publish rate, routing/unroutable khi công cụ giám sát cung cấp.
- Queue: `messages_ready`, `messages_unacknowledged`, consumer count, deliver/ack rate, TTL/queue limits.
- Connections/channels: số lượng, churn, connection blocked, throughput, reconnect.
- Broker node: memory alarms, disk free alarms, CPU, network và khả năng xử lý confirm.
- Quorum queue: leader/replica, quorum health, replication load và các đợt leader election.

Khi một connection bị RabbitMQ **blocked** vì resource alarm, client Java có thể đăng ký listener:

```java
import com.rabbitmq.client.BlockedListener;
import java.util.concurrent.atomic.AtomicBoolean;

AtomicBoolean blocked = new AtomicBoolean(false);
connection.addBlockedListener(new BlockedListener() {
    @Override
    public void handleBlocked(String reason) {
        blocked.set(true);
        // Phát metric và tạm ngừng nguồn publish, không block callback.
    }

    @Override
    public void handleUnblocked() {
        blocked.set(false);
        // Supervisor có thể xem xét mở lại admission control.
    }
});
```

Đoạn này giả định đã có `Connection connection`. Không phải mọi kiểu chậm confirm đều phát tín hiệu `connection.blocked`; cần theo dõi confirm latency và window saturation độc lập. Cũng không nên tự mở lại tốc độ tối đa ngay khi unblocked nếu queue/cluster vẫn còn backlog lớn.

### 11.3. Đánh giá throughput thay vì tăng window theo cảm tính

Một thử nghiệm hợp lý là giữ nguyên loại queue, kích thước message, consumer, số node và publisher count, rồi đo:

| Window | Confirm p99 | Throughput bền vững | In-flight bytes p99 | Heap/GC | Nhận định |
|---:|---|---|---|---|---|
| 16 | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Có thể thiếu pipeline |
| 64 | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Mốc khởi đầu để so |
| 128 | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Kiểm tra lợi ích tăng |
| 256 | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế | Dừng tăng nếu throughput không còn cải thiện |

Các con số window **chỉ là phương án thử nghiệm**, không phải giá trị tối ưu sẵn có. Thử cả lúc bình thường và khi confirm latency tăng. Đặt ngưỡng an toàn theo heap budget và SLA, không chỉ dựa vào throughput cực đại.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Vì sao nguy hiểm? | Cách khắc phục |
|---|---|---|
| Dùng `LinkedBlockingQueue` mặc định không giới hạn cho publisher | Burst dồn toàn bộ payload vào heap | Dùng bounded queue, reject/backpressure hoặc durable outbox |
| Chỉ giới hạn `pending count`, bỏ qua kích thước body | Vài trăm message rất lớn vẫn có thể gây OOM | Thêm byte budget và payload size limit |
| Tăng in-flight window mỗi khi broker chậm | Tăng bộ nhớ và số publish có kết quả chưa rõ | Đo confirm latency, kiểm tra broker, giữ giới hạn an toàn |
| Release permit ngay sau `basicPublish` | Window chỉ giới hạn lúc gọi method, không giới hạn pending confirm | Release khi confirm/attempt được xử lý theo trạng thái |
| Không xử lý confirm `multiple=true` | Permits bị kẹt, publisher cuối cùng không thể gửi | Xóa tất cả pending entries chưa confirm trong khoảng tag |
| Release permit hai lần khi timeout rồi ack đến | Vượt max in-flight, phá budget | State machine/generation + release once |
| Retry đồng bộ trong confirm callback | Có thể chặn dispatch và gây deadlock | Dùng executor bounded hoặc outbox dispatcher |
| Coi `basic.return` là confirm nack | Định tuyến và broker responsibility là hai cơ chế khác | Theo dõi returns và confirms riêng, ghép correlation |
| Coi confirm timeout là message chưa gửi | Retry có thể tạo trùng nếu ack thất lạc | Dùng `eventId`, outbox/reconcile và consumer idempotent |
| Gửi từ nhiều thread trên cùng channel không kiểm soát | Race frame/sequence number, ảnh hưởng confirm mapping | Một publisher thread/channel hoặc cơ chế quản lý channel đúng |
| Coi `x-max-length` là giới hạn RAM ở client | Queue limit ở broker không chặn buffer ứng dụng | Admission control ở producer và giới hạn executor |
| Coi consumer prefetch là giới hạn publisher | Prefetch chỉ kiểm soát delivery chưa ack phía consumer | Tạo producer in-flight window riêng |
| Ghi log toàn bộ payload/URI khi bị overload | Lộ dữ liệu nhạy cảm và làm log/heap tăng | Chỉ log eventId, trạng thái, số byte, không log secret |

### Khi nào cần tách connection publish/consume?

Nếu một service vừa nhận vừa phát message, nên cân nhắc **publisher connection** riêng với **consumer connection** khi workload publish có thể bị blocked/backpressure, để giảm ảnh hưởng của đường gửi tới việc nhận/ack. Hai channel trên cùng một TCP connection chưa tạo cách ly transport hoàn toàn.

Tách connection **không tạo thêm RAM/đĩa cho broker**, không giới hạn pending messages tự động và không giải quyết transaction nghiệp vụ. Vẫn cần semaphore/byte budget cho publisher, prefetch cho consumer, resource monitoring và chính sách HA/quorum phù hợp.

## 13. Câu hỏi tự đánh giá và checklist

### 13.1. Câu hỏi

1. Publisher gửi tổng cộng 1 triệu message, nhưng chỉ cho tối đa 64 message chờ confirm cùng lúc. Tổng message và in-flight window khác nhau thế nào?
2. Nếu mỗi message 2 MiB, `MAX_IN_FLIGHT=1000` có còn an toàn khi heap service chỉ 1 GiB không?
3. RabbitMQ trả `ack(tag=200, multiple=true)`: callback phải xử lý bao nhiêu sequence?
4. Tại sao không release permit ngay sau khi `basicPublish` trả về?
5. Confirm `ack` có đủ để kết luận `orders.created` đã vào queue mong muốn không?
6. Vì sao confirm timeout không cho phép retry “một lần chắc chắn không trùng”?
7. Nếu executor queue không giới hạn và pending window chỉ có 20 slot, ứng dụng vẫn có thể OOM không?
8. Consumer prefetch 10 có đồng nghĩa publisher chỉ được gửi 10 message không?

**Đáp án:**

1. **Một triệu** là tổng số lần gửi trong cả đợt; **64** là số attempt chưa confirm tối đa tại một thời điểm. Đợt lớn vẫn có thể được xử lý dần.
2. Không. Chỉ payload đã có thể gần 2 GiB, chưa tính overhead. Cần count và byte budget.
3. Mọi sequence **chưa được xác nhận** có số thứ tự **≤ 200** trên channel, không chỉ sequence 200.
4. Vì `basicPublish` trở về không phải publisher confirm; release sớm làm window mất tác dụng.
5. Chưa. Phải xét routing key, binding, `mandatory`/returns và lỗi channel khi cần phát hiện unroutable.
6. Broker có thể đã nhận message nhưng confirm bị mất. Retry sẽ có nguy cơ tạo bản trùng.
7. Có. Backlog có thể tích tụ trong executor queue trước khi đến pending window.
8. Không. Prefetch giới hạn delivery chưa ack ở consumer; publisher phải tự giới hạn số publish outstanding.

### 13.2. Checklist triển khai

- [ ] Có **giới hạn số message in-flight** theo publisher channel/connection phù hợp, không chỉ giới hạn số consumer.
- [ ] Có **giới hạn byte/payload**, kể cả serialization buffers và nguồn dữ liệu đầu vào.
- [ ] Producer/executor queue có kích thước tối đa, timeout hoặc cách phản hồi overload rõ ràng.
- [ ] Confirm `ack`/`nack`, `multiple` và publisher returns được xử lý, giải phóng permit đúng một lần.
- [ ] Timeout, channel shutdown và connection recovery được xử lý bằng trạng thái **unknown + reconcile**, không retry mù.
- [ ] Mỗi publish có `eventId` ổn định; consumer có idempotency và ack sau khi commit.
- [ ] Outbox/batch dispatcher có số record fetch và số attempt đang gửi hữu hạn.
- [ ] Có giám sát pending count/bytes, confirm latency p95/p99, slot wait, returns, queue Ready/Unacked và broker resource alarms.
- [ ] Có tài khoản/vhost permissions tối thiểu, TLS khi cần và không ghi secret/payload nhạy cảm vào log.
- [ ] Đã kiểm thử cả bình thường, overload và mất kết nối **trên môi trường lab riêng**.

**Ghi nhớ:** muốn tránh publisher RabbitMQ làm đầy bộ nhớ, không thể chỉ đặt queue length hay tăng capacity broker. Cần **giới hạn lượng message và byte chưa được confirm ngay tại ứng dụng**, truyền backpressure về nguồn, quản lý confirm/return/timeout an toàn và không tạo hàng đợi RAM vô hạn ở tầng khác. Kết hợp giới hạn này với durable outbox, publisher confirms, consumer acknowledgements, retry/DLQ, quorum queue và giám sát để hệ thống vừa chịu tải vừa giữ được tính đúng đắn khi xảy ra sự cố.
