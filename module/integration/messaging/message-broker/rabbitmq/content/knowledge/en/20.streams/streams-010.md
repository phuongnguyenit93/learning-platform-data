# Thứ tự trong partition và xử lý nhiều consumer với RabbitMQ Streams

## Mục tiêu bài học

Sau bài học, bạn có thể:

1. Giải thích ý nghĩa của **thứ tự trong một partition** và vì sao super stream không cung cấp thứ tự toàn cục giữa các partition.
2. Chọn **partition key** đúng để các sự kiện của cùng một thực thể nghiệp vụ đi đến cùng một partition.
3. Phân biệt hai mô hình nhiều consumer: **mỗi consumer đều nhận dữ liệu** và **các instance cùng một nhóm chia nhau partition**.
4. Kết hợp **super stream** với **Single Active Consumer (SAC)** trong RabbitMQ Stream Java Client.
5. Thiết kế xử lý song song, lưu offset, failover và idempotency mà không làm sai thứ tự cập nhật nghiệp vụ.
6. Đọc log, kiểm thử phân vùng và chẩn đoán những tình huống consumer trùng dữ liệu, dừng chờ hoặc xử lý sai thứ tự.

**Bối cảnh:** Module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** đi từ exchange, queue, binding, routing và Java/Spring AMQP đến publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, bảo mật và vận hành cluster. Trong chương **Streams**, việc chia một dòng sự kiện thành nhiều partition giúp tăng năng lực lưu trữ và xử lý. Đổi lại, ứng dụng phải xác định rõ phạm vi thứ tự và cơ chế phối hợp giữa các consumer.

## 1. Bắt đầu từ mô hình dữ liệu: stream, super stream và partition

Một **stream** trong RabbitMQ là nhật ký bản tin được ghi nối tiếp (append-only log), có thể đọc lại theo **offset**. Một **super stream** là đối tượng logic gồm nhiều stream con, gọi là **partition**. Ví dụ super stream `orders` có ba partition:

```text
                         Super stream: orders
                  routing key = orderId (ổn định)
                                |
                    hash/orderId routing
                     /          |          \
                    v           v           v
              orders-0      orders-1     orders-2
              --------      --------     --------
              O-100:A       O-200:A      O-300:A
              O-100:B       O-200:B      O-300:B
              O-100:C       O-200:C      O-300:C
                |             |            |
             offset riêng  offset riêng  offset riêng
```

Trong sơ đồ, `A` là sự kiện được tạo, `B` là cập nhật, `C` là hoàn thành. Tất cả sự kiện của `O-100` đi vào `orders-0` **nếu** producer dùng cùng `orderId` làm routing key và giữ cách định tuyến nhất quán. Tương tự, `O-200` có thể nằm trong `orders-1`.

**Quy tắc cốt lõi:** RabbitMQ duy trì thứ tự của các bản ghi **trong một partition** theo vị trí chúng được ghi vào stream. Không có một offset hay thứ tự chung duy nhất bao trùm `orders-0`, `orders-1`, `orders-2`.

> **Chú ý:** Routing không cam kết ba mã đơn hàng trong sơ đồ rơi vào ba partition khác nhau. Đó chỉ là ví dụ minh họa. Hash có thể đưa nhiều key vào cùng một partition.

### 1.1. Vì sao “đúng thứ tự” cần được định nghĩa rõ?

Xét nghiệp vụ:

```text
Đơn O-100: CREATED -> PAID -> SHIPPED
Đơn O-200: CREATED -> CANCELLED
```

Yêu cầu nghiệp vụ thông thường là `PAID` của **O-100** không được áp dụng trước `CREATED` của chính **O-100**. Nhưng `CANCELLED` của **O-200** có thể được xử lý đồng thời với `SHIPPED` của **O-100**. Khi định tuyến theo `orderId`, bạn có thể bảo toàn thứ tự **trong từng đơn hàng**, đồng thời cho các đơn hàng ở partition khác nhau chạy song song.

| Khái niệm | RabbitMQ bảo đảm / hỗ trợ gì? | Ứng dụng còn phải làm gì? |
| --- | --- | --- |
| Thứ tự lưu trong một partition | Mỗi message được đặt vào một vị trí (offset) trong stream tương ứng | Publisher phải gửi sự kiện nghiệp vụ theo trình tự mong muốn |
| Thứ tự giữa nhiều partition | Không tồn tại thứ tự toàn cục do super stream tự tạo | Tránh giả định A ở partition 0 luôn xảy ra trước B ở partition 1 |
| Thứ tự callback trong cùng partition | Consumer nhận dữ liệu theo thứ tự stream, với một active consumer cho group | Không xử lý song song rồi commit kết quả theo thứ tự hoàn thành ngẫu nhiên |
| Thứ tự sau failover/replay | Consumer mới có thể tiếp tục từ offset/checkpoint của partition | Chống xử lý trùng và không bỏ qua message chưa xử lý thành công |
| Thứ tự theo thời gian nghiệp vụ | Offset phản ánh vị trí ghi, không phải global event time | Nếu cần sắp xếp theo thời gian thực, thiết kế bổ sung version/sequence/timestamp |

### 1.2. Thứ tự ghi khác thứ tự hoàn tất xử lý

Giả sử consumer thấy ba message của `O-100` lần lượt:

```text
offset 10: CREATED   -- xử lý mất 500 ms
offset 11: PAID      -- xử lý mất  20 ms
offset 12: SHIPPED   -- xử lý mất  30 ms
```

Nếu callback đưa cả ba message vào thread pool không ràng buộc, `PAID` và `SHIPPED` có thể **hoàn tất trước** `CREATED` dù stream lưu đúng thứ tự 10 → 11 → 12. SAC ngăn **nhiều consumer cùng active cho một partition trong cùng group**, nhưng SAC **không tự sửa lỗi xử lý bất đồng bộ trong code**.

Với state machine, ledger và các hệ thống yêu cầu tính nhất quán theo thực thể, hãy xử lý tuần tự cho từng key; chỉ xác nhận tiến độ sau khi công việc trước đó đã thành công.

## 2. Partition key quyết định phạm vi thứ tự

### 2.1. Chọn key theo thực thể phải giữ thứ tự

| Nghiệp vụ | Partition key phù hợp | Lý do | Key nên tránh |
| --- | --- | --- | --- |
| Vòng đời đơn hàng | `orderId` | CREATED/PAID/SHIPPED của cùng đơn đi cùng partition | `eventId` ngẫu nhiên |
| Dòng giao dịch tài khoản | `accountId` | Biến động cùng tài khoản được xử lý tuần tự | `transactionId` khác nhau theo giao dịch |
| Thay đổi tồn kho theo SKU | `skuId` hoặc `warehouseId:skuId` | Các cập nhật cùng đơn vị tồn kho giữ thứ tự | Round-robin không xét SKU |
| Trạng thái thiết bị IoT | `deviceId` | Mỗi thiết bị có chuỗi trạng thái nhất quán | Timestamp của message |
| Theo dõi phiên người dùng | `sessionId` | Các bước trong phiên được giữ cùng luồng | UUID mới trên từng sự kiện |

Nếu chọn `eventId` ngẫu nhiên làm key, các sự kiện của một đơn có thể đi tới nhiều partition và bị xử lý cạnh tranh. Nếu chọn `country` cho hệ thống toàn cầu, mọi bản tin của quốc gia có lưu lượng lớn có thể dồn vào một partition và gây **hot partition**.

### 2.2. Điều kiện để cùng key tiếp tục đi cùng partition

- Producer phải rút đúng **cùng một key logic** từ mọi sự kiện liên quan. `orderId = "O-100"` và `"o-100"` thường bị xem là hai key khác nhau.
- Dùng nhất quán chiến lược định tuyến (ví dụ cùng hash, cùng tập partition và cấu hình), đặc biệt nếu có producer viết bằng nhiều ngôn ngữ.
- Khi đổi số lượng partition hoặc thay thuật toán hash, ánh xạ `key -> partition` **có thể thay đổi**. Đừng mặc định việc tăng partition từ 3 lên 6 vẫn giữ toàn bộ key cũ ở đúng partition cũ. Cần lập kế hoạch chuyển đổi, version hóa định tuyến hoặc kiểm soát producer trong giai đoạn migration.
- Cùng key đến cùng partition chỉ giúp giữ **thứ tự ghi**. Nếu hai publisher độc lập phát sự kiện `PAID` và `CREATED` đồng thời, broker không tự suy luận thứ tự nghiệp vụ; thứ tự sẽ phụ thuộc trình tự ghi thực tế. Để đảm bảo đúng chuỗi nghiệp vụ cần có một nguồn tuần tự, phiên bản sự kiện hoặc điều phối nhất quán ở tầng producer.
- Kiểm soát retry/publisher confirm: retry có thể tạo message trùng hoặc gây thay đổi thứ tự nếu không quản lý thứ tự publish và publishing ID. Cần gắn `eventId` và `entityVersion` cho kiểm tra nghiệp vụ.

### 2.3. Một ví dụ quan trọng về thứ tự liên partition

```text
orders-0:  [O-100 CREATED] [O-100 PAID] [O-100 SHIPPED]
orders-1:  [O-200 CREATED] [O-200 CANCELLED]

Thời điểm xử lý tại ứng dụng:
           O-200 CREATED → O-100 CREATED → O-200 CANCELLED → O-100 PAID...
```

Trật tự xen kẽ khi in log là bình thường. Bạn chỉ nên kết luận **sai thứ tự** nếu hai sự kiện của cùng một thực thể được áp dụng ngược phiên bản, hoặc nếu hệ thống công bố một yêu cầu thứ tự liên partition nhưng không có cơ chế đáp ứng yêu cầu đó.

## 3. Nhiều consumer: đăng ký độc lập hay chia việc?

Ở RabbitMQ Streams, chỉ tạo thêm consumer **không tự biến chúng thành competing consumers** như cách thường hình dung với classic/quorum queue.

### 3.1. Hai consumer đọc độc lập từ cùng một stream

```text
         orders-0 (append-only)
          A -> B -> C -> D
            |          |
            v          v
   Consumer Analytics  Consumer Search
     A B C D              A B C D
```

Mỗi consumer có thể đọc lại cùng dữ liệu, giữ tiến độ offset riêng, và không xóa message của consumer khác. Đây là cơ chế phù hợp để nhiều **dịch vụ khác nghiệp vụ** cùng nhận sự kiện: một dịch vụ xây báo cáo, một dịch vụ cập nhật tìm kiếm, một dịch vụ ghi audit.

Nếu chạy hai bản sao **cùng một service** bằng cách tạo hai consumer bình thường (không SAC), cả hai có thể xử lý **cùng message**. Nếu chúng cùng ghi vào một bảng kết quả mà không chống trùng, kết quả bị cộng đôi.

### 3.2. Single Active Consumer (SAC) cho một stream

SAC trên stream (RabbitMQ từ phiên bản 3.11) cho phép nhiều consumer instance chia sẻ **cùng tên consumer** trên **cùng stream**, nhưng chỉ **một instance active** trong group đó tại một thời điểm:

```text
           stream: orders-0
                  |
          group name: billing-v1
                  |
              [ACTIVE] ──> instance A (nhận message)
                  |
              [IDLE]   ──> instance B (standby)
                  |
              [IDLE]   ──> instance C (standby)

    Nếu A mất kết nối: B hoặc C có thể được kích hoạt.
```

Tên consumer là danh tính group và cũng là mốc tham chiếu khi tracking offset. Một consumer group khác, ví dụ `analytics-v1`, có thể có **một active riêng** trên cùng stream và độc lập xử lý toàn bộ message phục vụ nghiệp vụ khác.

**Giới hạn:** Một stream + một SAC group = **tối đa một active consumer** tại một thời điểm. Chạy thêm 10 instance không biến một stream thành 10 luồng xử lý đồng thời cho cùng group; các instance dư đóng vai trò chờ failover.

### 3.3. SAC trên super stream: một active **cho mỗi partition**

Khi dùng super stream, client tạo **composite consumer**: một consumer logic đại diện cho nhiều consumer con, mỗi consumer con đọc một partition.

Giả sử super stream có 3 partition và 3 instance JVM chạy cùng code, cùng `name("order-projector-v1")` và đều bật `singleActiveConsumer()`:

```text
                         Group: order-projector-v1
                            (3 app instances)
                              A     B     C
orders-0                 -> [A]   (B)   (C)
orders-1                 -> (A)   [B]   (C)
orders-2                 -> (A)   (B)   [C]

[X] = active của partition; (X) = standby của partition
```

Đây là **một phương án phân bổ minh họa**, không phải thuật toán phân bổ cố định hoặc cam kết lúc nào cũng cân bằng hoàn toàn. Trong ví dụ có **3 × 3 = 9 consumer con**, nhưng chỉ **3 active** cùng lúc đối với một group: mỗi partition đúng một active. Client và broker có thể tái phân bổ khi instance rời nhóm.

Nếu chỉ có **2 partition** và bạn chạy **5 instance** cùng group, số consumer con active nhiều nhất vẫn là **2**. Muốn tăng parallelism hữu ích, cần có thêm partition phù hợp với thiết kế key và tải.

### 3.4. So sánh nhanh các mô hình

| Cấu hình | Ai nhận message? | Có chia tải trong một group? | Phù hợp |
| --- | --- | --- | --- |
| Một stream, 2 consumer thường | Cả 2 cùng có thể nhận mọi message theo offset của mình | Không | Hai hệ thống độc lập |
| Một stream, 3 consumer SAC cùng tên | Một active, hai standby | Không song song trên stream ấy | Đòi hỏi thứ tự nghiêm ngặt trên một luồng |
| Super stream 3 partition, 2 consumer thường | Mỗi composite consumer đọc cả 3 partition | Không; dễ xử lý trùng | Hai ứng dụng nghiệp vụ khác nhau |
| Super stream 3 partition, 3 SAC instance cùng tên | Tổng 3 active, mỗi partition 1 active | Có, theo partition | Scale out mà giữ thứ tự trong partition |
| Super stream, 2 tên group khác nhau | Mỗi group có active của riêng mình trên mỗi partition | Trong từng group, có | Ví dụ `billing-v1` và `analytics-v1` cùng chạy |

**Đừng nhầm tên group với partition key:** `name("billing-v1")` xác định **nhóm nhận**, còn `orderId` định tuyến **message nào vào partition nào**. Cả hai đều cần đúng để scale và giữ thứ tự.

## 4. Thực hành với RabbitMQ Stream Java Client

Các ví dụ dùng **native Stream Java Client**, kết nối tới RabbitMQ stream protocol (mặc định thường là TCP 5552), thay vì listener AMQP 0-9-1 trên cổng 5672. Giả định plugin Streams, network, quyền truy cập và dependency `com.rabbitmq:stream-client` đã được cấu hình.

### 4.1. Tạo super stream ba partition

Chạy một lần khi thiết lập hạ tầng:

```java
import com.rabbitmq.stream.Environment;

Environment environment = Environment.builder()
    .host("localhost")
    .port(5552)
    .build();

environment.streamCreator()
    .name("orders")
    .superStream()
    .partitions(3)
    .creator()
    .create();

// Các stream con thường được đặt tên: orders-0, orders-1, orders-2.
// Đóng environment khi ứng dụng quản trị kết thúc.
environment.close();
```

Super stream có topology tương ứng exchange, partition streams và bindings; Stream Java Client tự lấy metadata để tìm các partition và định tuyến. Không cần tự mở một connection riêng cho từng partition khi dùng composite client.

### 4.2. Producer: tất cả sự kiện cùng đơn hàng đi về cùng partition

Đoạn mã này minh họa producer sử dụng **`orderId` làm routing key**, còn `eventId` là mã sự kiện duy nhất. Giả định `orders` đã được tạo, dùng cùng `Environment` hợp lệ như mục trước:

```java
import com.rabbitmq.stream.Message;
import com.rabbitmq.stream.Producer;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

Producer producer = environment.producerBuilder()
    .superStream("orders")
    .routing(message -> {
        Object key = message.getApplicationProperties().get("orderId");
        if (key == null) {
            throw new IllegalArgumentException("Message thiếu orderId");
        }
        return key.toString();
    })
    .producerBuilder()
    .build();

// Gọi tuần tự với cùng orderId để giữ thứ tự nghiệp vụ.
String orderId = "O-100";
String[] states = {"CREATED", "PAID", "SHIPPED"};

for (int version = 0; version < states.length; version++) {
    String eventId = UUID.randomUUID().toString();
    String state = states[version];

    Message message = producer.messageBuilder()
        .applicationProperties()
            .entry("orderId", orderId)
            .entry("eventId", eventId)
            .entry("version", version + 1)
        .messageBuilder()
        .addData(state.getBytes(StandardCharsets.UTF_8))
        .build();

    producer.send(message, status -> {
        if (!status.isConfirmed()) {
            // Ví dụ: ghi log/đưa vào luồng retry có kiểm soát.
            // Production phải đảm bảo retry không làm đảo thứ tự nghiệp vụ.
            System.err.println("Publisher confirm thất bại: " + eventId);
        }
    });
}

// Chỉ đóng producer sau khi đã xử lý/xác nhận các publish còn chờ.
// producer.close();
```

**Điều cần quan sát:** ba message có `orderId=O-100` luôn đi qua cùng thuật toán hash và cùng topology, vì vậy được route về một partition. `eventId` khác nhau không ảnh hưởng lựa chọn partition. Không dùng `eventId` ngẫu nhiên làm partition key nếu muốn giữ thứ tự theo `orderId`.

Đoạn code phát các lệnh `send` liên tiếp; callback publisher confirm chạy bất đồng bộ. Nó **không** bảo đảm mọi message đều đã được broker xác nhận trước khi kết thúc vòng lặp. Khi xây publisher production, phải xử lý retry, timeout và in-flight message để giữ đúng thứ tự, nhất là nếu có nhiều producer cùng ghi cho một `orderId`. Với stream, publisher confirm cho biết tiến độ ghi; consumer checkpoint là tiến độ đọc, hai cơ chế khác nhau.

### 4.3. Consumer: nhiều instance cùng group, mỗi partition chỉ một active

Chạy đoạn ứng dụng sau trên **ba process/JVM**, sử dụng cùng tên `order-projector-v1`. Mỗi process tạo một composite consumer:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import java.nio.charset.StandardCharsets;

Environment environment = Environment.builder()
    .host("localhost")
    .port(5552)
    .build();

Consumer consumer = environment.consumerBuilder()
    .superStream("orders")
    .name("order-projector-v1")           // cùng một group trên mọi instance
    .singleActiveConsumer()              // một active cho mỗi partition
    .offset(OffsetSpecification.first())  // khi chưa có offset đã lưu
    .messageHandler((context, message) -> {
        String partition = context.stream();  // orders-0 / orders-1 / orders-2
        long offset = context.offset();        // offset riêng của partition
        String orderId = String.valueOf(
            message.getApplicationProperties().get("orderId"));
        String state = new String(
            message.getBodyAsBinary(), StandardCharsets.UTF_8);

        // Ví dụ đơn giản: xử lý đồng bộ, tuần tự trong handler.
        // Production: cập nhật state + chống trùng theo eventId/version.
        System.out.printf(
            "partition=%s offset=%d order=%s state=%s%n",
            partition, offset, orderId, state);
    })
    .build();

// Giữ ứng dụng chạy; đóng consumer và environment khi shutdown.
// consumer.close();
// environment.close();
```

Ý nghĩa của các cấu hình:

1. `.superStream("orders")` tạo composite consumer và đọc thông tin các partition.
2. `.name("order-projector-v1")` định danh cùng group và cho phép theo dõi offset.
3. `.singleActiveConsumer()` yêu cầu RabbitMQ chỉ kích hoạt một consumer con cho mỗi partition ở group này.
4. `.offset(first())` là điểm bắt đầu khi group chưa có offset lưu. Khi đã có checkpoint, client có thể tiếp tục từ offset đã lưu thay vì phát lại từ đầu.
5. `context.stream()` và `context.offset()` là **cặp định danh vị trí** để log/checkpoint. Không lưu mỗi offset rồi áp dụng chung cho tất cả partition.

**Đừng kết luận sai khi đọc console:** các dòng của `orders-0` và `orders-1` có thể xen kẽ vì partition được xử lý song song. Thứ tự cần kiểm tra là thứ tự offset và version nghiệp vụ **trong cùng partition/cùng orderId**.

### 4.4. Consumer không bật SAC thì sao?

Nếu thay `.name(...).singleActiveConsumer()` bằng một consumer thường:

```java
Consumer auditConsumer = environment.consumerBuilder()
    .superStream("orders")
    .offset(OffsetSpecification.first())
    .messageHandler((context, message) -> {
        System.out.println(context.stream() + "@" + context.offset());
    })
    .build();
```

Mỗi process chạy code trên đều có thể đọc tất cả partition từ vị trí đã chọn. Đây là cách hợp lý cho các **dịch vụ độc lập** muốn replay, nhưng sẽ **xử lý trùng** nếu bạn kỳ vọng nhiều bản sao của cùng một service tự chia phần công việc.

## 5. Offset/checkpoint: một vị trí cho mỗi partition

Ví dụ nhóm `order-projector-v1` đã xử lý:

| Partition | Offset cuối đã xử lý và lưu | Tác dụng khi khởi động lại |
| --- | ---: | --- |
| `orders-0` | 120 | Có thể resume ngay sau tiến độ của `orders-0` |
| `orders-1` | 450 | Không lấy 120 của `orders-0` áp cho `orders-1` |
| `orders-2` | 87 | Tiếp tục độc lập theo checkpoint của `orders-2` |

Trong Stream Java Client, consumer có tên mặc định dùng **automatic offset tracking**; client định kỳ lưu tiến độ. Với composite consumer trên super stream, cơ chế tracking thực hiện theo các partition tương ứng. Nếu muốn quản lý ngoài broker, hãy lưu khóa dạng `(consumerGroup, partitionName, lastSuccessfullyProcessedOffset)`.

### 5.1. Automatic tracking và giới hạn của handler async

Automatic tracking thích hợp khi `messageHandler` hoàn thành xử lý đồng bộ, bởi client có thể lưu offset sau khi callback thực thi. Nếu callback chỉ gọi `executor.submit(...)` rồi trả về ngay, checkpoint có thể tiến lên **trước** khi tác vụ nền cập nhật database thành công.

```java
// MẪU CÓ RỦI RO - không dùng cho nghiệp vụ cần checkpoint chính xác:
.messageHandler((ctx, msg) -> {
    executor.submit(() -> updateDatabase(msg));
    // Callback kết thúc, nhưng updateDatabase có thể vẫn chạy hoặc đã thất bại.
})
```

Nếu cần xử lý async, nên áp dụng một trong các thiết kế sau:

- Một worker tuần tự cho mỗi partition/key; chỉ lưu offset khi mọi message **đến offset đó** đã xử lý thành công.
- Dùng cơ chế completion barrier: theo dõi trạng thái các tác vụ đang chạy và không commit vượt qua offset còn dang dở.
- Nếu nghiệp vụ không thể đảm bảo commit cùng transaction với checkpoint, ghi **eventId + version** vào storage để chống xử lý lặp.

### 5.2. Manual tracking cho consumer nhiều partition

Java Stream Client hỗ trợ `.manualTrackingStrategy()` và `context.storeOffset()`. Với composite consumer của super stream, dùng **`context.storeOffset()`**, không gọi `consumer.store(offset)` trên composite consumer: một offset số không đủ để nhận diện partition.

```java
Consumer consumerWithManualCheckpoint = environment.consumerBuilder()
    .superStream("orders")
    .name("order-projection-manual-v1")
    .singleActiveConsumer()
    .manualTrackingStrategy()
    .builder()
    .messageHandler((context, message) -> {
        applyEventIdempotently(message); // hàm nghiệp vụ tự triển khai
        context.storeOffset();           // ví dụ dễ hiểu, nhưng ghi mỗi message khá tốn
    })
    .build();
```

Đây là ví dụ ngắn để thấy vị trí gọi API. Trong tải thực tế, lưu offset theo lô/thời gian phù hợp để giảm I/O, giữ checkpoint của từng partition và bảo đảm xử lý thành công trước khi lưu. Nếu handler ném exception, phải có chính sách retry/replay và tuyệt đối tránh vô tình ghi checkpoint vượt sự kiện lỗi.

### 5.3. Chuyển quyền active khi một consumer chết

Đường đi thường gặp:

```mermaid
sequenceDiagram
    participant A as Instance A (active orders-0)
    participant R as RabbitMQ
    participant B as Instance B (standby orders-0)
    participant DB as Database
    R->>A: Giao offset 101
    A->>DB: Áp dụng event 101
    Note over A,R: A ngắt kết nối trước khi checkpoint mới được lưu
    R-->>B: Kích hoạt B cho orders-0
    B->>R: Lấy vị trí resume/checkpoint
    R->>B: Có thể giao lại offset 101
    B->>DB: Kiểm tra eventId/version, bỏ qua nếu đã áp dụng
```

SAC hỗ trợ **continuity** bằng cách chuyển active sang instance khác. Tuy nhiên, nếu database đã commit mà offset chưa kịp lưu, consumer kế tiếp **có thể thấy lại message cũ**. Đây là cơ chế xử lý ít nhất một lần trong các thiết kế phổ biến; không được kết luận “có SAC là exactly once”.

Đối với **manual tracking** và SAC, client không thể tự biết offset nào đã được ứng dụng xử lý thành công khi một partition bị chuyển đi. Cần thiết kế `consumerUpdateListener` hoặc một cơ chế checkpoint tương đương: lúc active thì đọc checkpoint phù hợp; lúc inactive thì lưu mốc **đã xử lý xong** của chính partition đó. Callback có `context.stream()` để phân biệt partition. Với automatic tracking và handler đồng bộ, client hỗ trợ quá trình chuyển active và lưu tiến độ theo cơ chế tracking của nó.

## 6. Giữ thứ tự nghiệp vụ khi cần nhiều luồng xử lý

### 6.1. Cách đúng: song song giữa partition, tuần tự trong partition

```text
orders-0:  O-100 v1 -> O-100 v2 -> O-100 v3     Worker partition 0
orders-1:  O-200 v1 -> O-200 v2                 Worker partition 1
orders-2:  O-300 v1 -> O-300 v2 -> O-300 v3     Worker partition 2

        Ba worker có thể chạy đồng thời.
        Mỗi worker áp dụng sự kiện theo thứ tự đã lưu của partition.
```

Đây là lựa chọn đơn giản cho state machine theo `orderId`. Nếu các message cùng partition chứa nhiều `orderId`, bạn có thể phân công per-key trong worker, nhưng việc commit checkpoint theo partition vẫn phải đợi mọi message trước offset đã hoàn thành.

### 6.2. Vì sao “cứ tạo thread pool” dễ gây lỗi?

Giả sử:

```text
offset 50: UPDATE balance +100  (tốn 800 ms)
offset 51: UPDATE balance -70   (tốn  20 ms)
```

Một executor chạy song song có thể áp dụng `-70` trước `+100`. Với cập nhật đơn giản có tính giao hoán, kết quả số học có thể trùng hợp đúng, nhưng với kiểm tra hạn mức, khóa tài khoản, chuyển trạng thái, cảnh báo gian lận… thứ tự thay đổi sẽ làm sai nghiệp vụ.

Giải pháp là ràng buộc các event của cùng thực thể về một luồng xử lý tuần tự hoặc kiểm tra version/optimistic locking tại database. Nếu xử lý khác partition mà cùng sửa **một hàng dữ liệu**, partition theo `orderId` có thể chưa đủ; hãy cân nhắc dùng `accountId`, `skuId` hoặc khóa đúng với đối tượng cần cập nhật tuần tự.

### 6.3. Version hóa event để phát hiện sự cố

Ví dụ payload:

```json
{
  "eventId": "evt-8ac2",
  "orderId": "O-100",
  "version": 3,
  "eventType": "OrderShipped",
  "occurredAt": "2026-11-28T06:00:00Z"
}
```

Trong read model, có thể lưu `lastAppliedVersion` theo `orderId`:

1. Nếu `version == lastAppliedVersion + 1`: áp dụng event, cập nhật version.
2. Nếu `version <= lastAppliedVersion`: xem xét bỏ qua event đã áp dụng, kiểm tra `eventId` để xác nhận trùng.
3. Nếu `version > lastAppliedVersion + 1`: dừng xử lý thực thể đó, cảnh báo thiếu event hoặc cơ chế phát hành không đúng thứ tự.

Quy tắc chính xác tùy nghiệp vụ: một số hệ thống có nhiều loại event không tăng version liên tục. Khi đó cần định nghĩa sequence riêng. **Timestamp không thay thế được version** vì có thể bị trùng, lệch đồng hồ hoặc sự kiện đến trễ.

## 7. Scale và vận hành một nhóm consumer

### 7.1. Số partition là giới hạn song song của một SAC group

| Số partition | Số app instance trong cùng SAC group | Số active consumer con tối đa | Điều thực tế cần hiểu |
| ---: | ---: | ---: | --- |
| 1 | 4 | 1 | Ba instance còn lại chủ yếu standby |
| 3 | 1 | 3 | Một instance vẫn có thể xử lý đồng thời ba partition |
| 3 | 3 | 3 | Active có thể phân bổ sang nhiều instance |
| 3 | 8 | 3 | Thêm instance không tăng số partition được xử lý song song |
| 8 | 4 | 8 | Mỗi instance có thể active nhiều partition |

Số active trong bảng là **tối đa** khi hệ thống ổn định và mọi partition có consumer sẵn sàng. Thông lượng thực tế còn phụ thuộc phân bố key, kích thước message, broker, I/O, tốc độ handler và chi phí database. **Một key quá nóng vẫn có thể tạo bottleneck dù thêm partition**, vì tất cả sự kiện của key đó phải đi cùng partition.

### 7.2. Rebalance, failover và các ranh giới cần kiểm soát

- **Instance ngừng hoạt động:** RabbitMQ có thể chọn một consumer standby cho các partition bị ảnh hưởng. Consumer mới tiếp tục theo offset đã lưu hoặc theo chính sách resume.
- **Thêm instance:** hệ thống có thể phân bổ lại các consumer active; không được giả định mỗi instance sẽ luôn sở hữu cùng partition.
- **Đổi tên group:** `order-projector-v2` là danh tính consumer mới; không tự kế thừa checkpoint của `order-projector-v1`. Phải chọn vị trí bắt đầu đọc phù hợp.
- **Mở hai nhóm nghiệp vụ:** `inventory-v1` và `billing-v1` có checkpoint độc lập, cùng đọc các partition để phục vụ mục đích khác nhau.
- **Retention:** checkpoint cũ hơn dữ liệu còn lưu không thể khôi phục các message đã bị loại bỏ khỏi stream.

### 7.3. Nên theo dõi những chỉ số nào?

| Chỉ số / log | Quan sát | Tác dụng |
| --- | --- | --- |
| `groupName`, `partition`, `instanceId` | Ai đang active/standby | Phát hiện phân bổ bất thường hoặc failover liên tục |
| Last received / processed / stored offset **theo partition** | Chênh lệch giữa nhận, xử lý và checkpoint | Phát hiện backlog hoặc commit vượt tiến độ |
| End offset / consumer lag **theo partition** | Partition nào tụt lại | Nhận diện hot partition và xử lý chậm |
| Tốc độ nhận/xử lý message, latency handler | Throughput và thời gian xử lý | Phân tích bottleneck và sizing |
| Số event trùng, sai version, retry, poison event | Lỗi nghiệp vụ hoặc failover | Bảo toàn dữ liệu và điều tra sự cố |
| Publisher confirm timeout/negative confirm | Ghi message chưa chắc thành công | Không bỏ qua lỗi publish; kiểm soát retry |

Khi làm dashboard, tránh cộng trừ offset giữa **các partition khác nhau** để tính thứ tự hay số bản tin. Offset là phạm vi của một partition, có thể có khoảng trống và không nhất thiết đại diện cho số message.

## 8. Các tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Chạy hai app và cả hai cùng xử lý một event | Dùng composite consumer thường, không bật SAC | Nếu muốn chia tải trong cùng service, dùng cùng `name` và bật `singleActiveConsumer()` |
| App thứ tư không có log dù có dữ liệu | Ba partition đã có ba active, app thứ tư standby | Đây có thể là đúng thiết kế SAC; kiểm tra ownership |
| `OrderPaid` cập nhật trước `OrderCreated` | Dùng routing key khác nhau hoặc xử lý async không giữ thứ tự | Cố định key theo `orderId`; xử lý tuần tự/kiểm tra version |
| Sau failover thấy event cũ lặp lại | DB commit trước khi offset được lưu | Idempotency theo `eventId`; kiểm tra checkpoint và chính sách retry |
| Một partition luôn lag lớn | Hot key hoặc nhiều key nóng rơi cùng partition | Phân tích phân bố key, workload và thiết kế phân vùng |
| Thêm nhiều instance nhưng throughput không tăng | Số partition hoặc database là giới hạn | Đo lag/CPU/DB; xem xét partition key và sizing |
| Đổi `name` rồi bị replay hoặc bỏ backlog | Group mới không có checkpoint cũ | Quy định rõ chính sách khởi tạo offset cho group mới |
| Offset 250 của `orders-2` bị áp cho `orders-1` | External checkpoint thiếu partition trong khóa | Lưu `(group, partition, offset)` |
| Scale partition làm key chuyển nơi | Hash mapping thay đổi theo topology | Lập kế hoạch migration/version routing, không tự ý đổi khi yêu cầu thứ tự cao |
| Log tổng bị xen kẽ dù từng đơn hàng đúng | Song song giữa partition | Phân tích theo `orderId`, `partition`, `version`; không sắp xếp dựa trên thứ tự log console |

## 9. Bài thực hành có thể kiểm chứng

**Bước 1: Tạo super stream** `orders` với 3 partition như mục 4.1.

**Bước 2: Publish** `O-100` các event version 1, 2, 3; `O-200` các event version 1, 2. Giữ cùng routing key cho từng order. Ghi `eventId` và `version` vào message để sau đó đối chiếu.

**Bước 3: Mở 2 consumer thường** với `first()`. Quan sát cả hai có thể cùng in ra các message lịch sử từ cả ba partition.

**Bước 4: Chạy 3 instance SAC** cùng tên `order-projector-lab-v1`. Ghi instance, partition, offset và orderId vào log. Kiểm tra tại một thời điểm mỗi partition có tối đa một active thuộc group; các partition có thể được phân bố giữa các instance.

**Bước 5: Cho dừng instance đang active** của một partition và quan sát consumer khác nhận quyền active. Xác minh message tiếp tục được xử lý; chấp nhận khả năng đọc lặp trong trường hợp checkpoint trễ.

**Bước 6: Thử handler bất đồng bộ** trong môi trường kiểm thử: cố tình làm event version 1 chậm hơn version 2 và xem database nhận thứ tự nào. Sau đó sửa bằng cơ chế xử lý tuần tự hoặc kiểm tra version; chạy lại và đối chiếu.

**Bước 7: Kiểm tra checkpoint theo partition**. Ghi riêng offset đã xử lý cho `orders-0`, `orders-1`, `orders-2`; khởi động lại nhóm và xác minh không trộn lẫn checkpoint.

Tiêu chí đạt:

- Các event của **cùng một `orderId`** nhất quán ở cùng partition trong cấu hình test.
- Trình tự version của mỗi đơn được **áp dụng đúng** vào read model.
- Chỉ có **một consumer active cho từng partition trong một SAC group**.
- Việc thêm instance không làm xử lý trùng trong trạng thái vận hành bình thường; khi failover, cơ chế idempotent xử lý được bản tin giao lại.
- Có thể giải thích chính xác vì sao log tổng từ nhiều partition bị xen kẽ.

## 10. Câu hỏi tự kiểm tra

1. **Một super stream có 4 partition, một nhóm SAC chạy 7 instance. Tối đa bao nhiêu consumer con active?** — Tối đa **4**, một trên mỗi partition của group.
2. **Có hai consumer bình thường cùng `first()` đọc super stream. Mỗi message có bị “chia đôi” cho hai consumer không?** — **Không**. Mỗi consumer có thể tự đọc cùng tập dữ liệu.
3. **Tại sao `orderId` thường phù hợp hơn `eventId` làm partition key?** — Để mọi sự kiện của cùng đơn hàng tới cùng partition, giúp duy trì thứ tự theo thực thể.
4. **SAC có bảo đảm `exactly once` với database không?** — **Không**. Sự cố giữa DB commit và checkpoint có thể gây xử lý lại.
5. **Hai partition cùng có offset 100 nghĩa là message của chúng có thứ tự liên quan nhau?** — **Không**. Offset thuộc phạm vi riêng từng partition.
6. **Đã bật SAC nhưng thấy version 3 hoàn tất trước version 2, cần kiểm tra gì?** — Kiểm tra routing key, trình tự producer và cách callback xử lý bất đồng bộ.
7. **Có thể scale vô hạn bằng cách tăng replica dù chỉ một partition?** — **Không**. Một SAC group chỉ có một active cho partition đó.

## Kết luận

- **Thứ tự được xác định theo từng partition**, không có thứ tự toàn cục của super stream.
- **Routing key ổn định theo thực thể nghiệp vụ** giúp các sự kiện liên quan có cơ hội giữ đúng trình tự trong cùng partition.
- **Multiple consumers** mặc định có thể đọc độc lập cùng dữ liệu; muốn nhiều instance của cùng service chia việc theo partition, dùng **Single Active Consumer + cùng consumer name**.
- **Một active/partition/group** giúp giữ thứ tự khi giao nhận nhưng không tự bảo đảm kết quả nghiệp vụ đúng thứ tự nếu handler xử lý song song tùy ý.
- **Offset/checkpoint theo partition, idempotency và version kiểm tra dữ liệu** là những phần cần có khi chạy production và failover.

## Tài liệu tham khảo

- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): stream semantics, super stream, Single Active Consumer.
- [RabbitMQ Stream Java Client — Stable reference](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): Super Streams, routing, consuming, SAC, offset tracking và `consumerUpdateListener`.
- [RabbitMQ Stream Java Client — Java API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/): `ConsumerBuilder`, `MessageHandler.Context`, `ProducerBuilder`, `MessageBuilder`.
