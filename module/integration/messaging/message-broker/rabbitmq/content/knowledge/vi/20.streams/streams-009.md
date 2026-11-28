# Super stream, partition và định tuyến theo khóa

Trong hệ thống nhắn tin bất đồng bộ với RabbitMQ, một stream đơn lẻ có thể xử lý lượng dữ liệu lớn, nhưng vẫn có giới hạn về khả năng ghi, đọc và lưu trữ của các node đang phục vụ stream. **Super stream** giúp phân phối tải bằng cách gom nhiều stream vật lý thành một thực thể logic, trong đó mỗi stream vật lý là một **partition**. Producer chọn partition dựa trên **routing key** của thông điệp; consumer có thể đọc nhiều partition song song.

Bài học thuộc chương **Streams** của module RabbitMQ. Các khái niệm exchange, queue và binding đã quen thuộc từ AMQP 0-9-1 tiếp tục xuất hiện trong *topology* của super stream; tuy nhiên việc truyền dữ liệu bằng **RabbitMQ Stream protocol** sử dụng cơ chế riêng của stream client. Chủ đề cốt lõi của bài là cách thiết kế partition key để mở rộng throughput mà vẫn duy trì thứ tự xử lý cho từng đối tượng nghiệp vụ.

## Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Phân biệt stream thường, super stream, partition, routing key và binding key.
2. Tạo super stream nhiều partition bằng CLI và RabbitMQ Stream Java Client.
3. Viết producer định tuyến theo khóa bằng hash hoặc theo binding cụ thể.
4. Giải thích ranh giới đảm bảo thứ tự: **trong một partition**, không có thứ tự toàn cục giữa các partition.
5. Tổ chức consumer và single active consumer để chia tải xử lý, theo dõi offset riêng cho từng partition.
6. Đánh giá skew (lệch tải), hot key, retention, mở rộng số partition và các sự cố định tuyến thường gặp.

## 1. Stream thường và super stream khác nhau thế nào?

RabbitMQ stream là log bền vững, ghi tiếp dữ liệu vào cuối và cho phép đọc lại theo offset. Một **super stream** là tập hợp nhiều stream như vậy, được stream client biểu diễn thành một luồng logic.

Giả sử hệ thống cần nhận sự kiện đơn hàng từ hàng trăm khách hàng:

```mermaid
flowchart TB
  P["Producer: order events"] -->|"key = customerId"| S["Super stream: orders.events"]
  S --> R{"Chọn partition"}
  R --> A["orders.events-0\nStream vật lý"]
  R --> B["orders.events-1\nStream vật lý"]
  R --> C["orders.events-2\nStream vật lý"]
  A --> CA["Consumer xử lý partition 0"]
  B --> CB["Consumer xử lý partition 1"]
  C --> CC["Consumer xử lý partition 2"]
```

Trong ví dụ này:

- `orders.events` là **tên super stream**, dùng trong API producer và consumer.
- `orders.events-0`, `orders.events-1`, `orders.events-2` là **ba stream thực sự lưu thông điệp**, mỗi stream có offset, retention, tài nguyên và replica của riêng mình.
- Một thông điệp được định tuyến tới một partition bằng chiến lược hash mặc định. Hai thông điệp có cùng `customerId` sẽ vào cùng partition nếu topology và hàm hash không đổi.
- Các partition có thể được phân bố trên nhiều node để tăng khả năng ghi, đọc và chia tải lưu trữ. Số partition **không tương đương** số node hay số replica.

| Tiêu chí | Stream đơn | Super stream |
|---|---|---|
| Cấu trúc | Một stream vật lý | Nhiều stream vật lý hợp thành một tên logic |
| Phân phối tải | Phụ thuộc tài nguyên cho một stream | Phân phối lưu lượng trên các partition |
| Vị trí đọc | Một dãy offset | **Offset riêng cho từng partition** |
| Thứ tự | Thứ tự trong stream | Thứ tự trong từng partition; không có thứ tự toàn cục |
| Routing | Ghi vào tên stream | Client xác định partition theo khóa/chiến lược |
| Khả năng replay | Trong dữ liệu còn retention | Replay theo các partition còn retention |
| Độ phức tạp | Thấp hơn | Cần lựa chọn khóa, quan sát phân phối tải và điều phối consumer |

Super stream có từ **RabbitMQ 3.11**. Nó bổ sung giải pháp partition cho stream; không phải thay thế hoàn toàn stream đơn.

## 2. Topology: exchange, stream queue và binding

RabbitMQ dùng tài nguyên theo mô hình AMQP 0-9-1 để mô tả topology của super stream:

1. Một **exchange** đại diện cho super stream logic.
2. Mỗi partition là một **queue kiểu stream**.
3. **Binding** nối exchange với các stream partition và xác định cách ánh xạ routing key.

Ví dụ tạo super stream `orders.events` với ba partition sẽ có exchange `orders.events` và các stream `orders.events-0`, `orders.events-1`, `orders.events-2`. Các binding cho phép client khám phá cấu trúc và định tuyến.

> **Điểm dễ nhầm:** Khi sử dụng RabbitMQ Stream Java Client qua cổng `5552`, client lấy metadata về topology rồi gửi thông điệp đến các stream partition thích hợp. Exchange/binding biểu diễn cấu trúc định tuyến; chúng không nhất thiết là đường vận chuyển AMQP 0-9-1 của từng thông điệp.

Để quan sát trực tiếp, mở RabbitMQ Management: xem exchange ứng với super stream, các queue có loại `stream` và binding liên quan trong cùng vhost. Việc khai báo topology thủ công bằng AMQP có thể thực hiện được, nhưng nên dùng Java Stream Client hoặc lệnh CLI chuyên dụng để tránh thiếu binding hoặc sai cấu hình.

## 3. Chọn partition key trước khi viết producer

**Partition key** là thông tin nghiệp vụ dùng để quyết định thông điệp thuộc partition nào. Chọn key phù hợp là phần quan trọng nhất của thiết kế super stream.

| Partition key | Kết quả | Đánh giá |
|---|---|---|
| `customerId` | Mọi sự kiện của một khách hàng thường cùng partition | Phù hợp nếu cần xử lý tuần tự theo khách hàng |
| `orderId` | Các cập nhật cho cùng đơn hàng thường cùng partition | Phù hợp nếu bất biến thứ tự nằm ở một đơn hàng |
| `region` | Các sự kiện của một vùng cùng partition | Hợp lý cho phân vùng theo địa lý, nhưng ít giá trị có thể gây lệch tải |
| `eventId` duy nhất | Gần như mọi sự kiện có một khóa riêng | Phân phối đều nhưng mất lợi ích bảo toàn thứ tự theo khách hàng/đơn |
| Một hằng số như `"default"` | Gần như toàn bộ lưu lượng vào một partition | Trở thành nút nghẽn, phá mục tiêu chia tải |

Chọn key dựa trên **đối tượng cần tuần tự hóa**, rồi kiểm tra độ phân bố thực tế. Với `customerId`, các sự kiện `Customer-17: Created → Paid → Shipped` có thể nằm trong cùng partition, trong khi sự kiện của `Customer-25` xử lý độc lập ở partition khác.

**Cần phân biệt hai loại khóa:**

- **Routing key**: chuỗi producer trả về cho stream client khi gửi *từng thông điệp*, ví dụ `"customer-17"`.
- **Binding key**: khóa đã được khai báo trên binding giữa exchange và partition, ví dụ `"apac"`. Routing theo binding sẽ dò khóa này thay vì tính hash mặc định.

Chỉ cần có `customerId` trong payload JSON **chưa đủ**. Producer phải chủ động trích xuất nó trong hàm `routing(...)`.

## 4. Tạo môi trường thử nghiệm

Cần RabbitMQ 3.11 trở lên, bật plugin `rabbitmq_stream` và mở cổng Stream protocol `5552`. Ví dụ RabbitMQ chạy Docker trên máy cá nhân:

```bash
docker run -d --name rabbitmq-superstream-lab \
  -p 5672:5672 -p 5552:5552 -p 15672:15672 \
  -e RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS='-rabbitmq_stream advertised_host localhost' \
  rabbitmq:4-management

docker exec rabbitmq-superstream-lab \
  rabbitmq-plugins enable rabbitmq_stream rabbitmq_stream_management
```

- `5672`: AMQP 0-9-1.
- `5552`: Stream protocol; **Java Stream Client** kết nối ở đây.
- `15672`: RabbitMQ Management (mặc định local thường dùng `guest/guest`).

Trong Docker hoặc Kubernetes, cần cấu hình **advertised host/address** phù hợp để stream client kết nối được đến node thực sự chứa leader/replica. Tùy cách triển khai, port mapping riêng lẻ chưa đủ.

### Cách A — Tạo super stream bằng CLI

Lệnh chính thức `rabbitmq-streams` tự tạo các stream partition và topology cần thiết:

```bash
docker exec rabbitmq-superstream-lab \
  rabbitmq-streams add_super_stream orders.events --partitions 3
```

Kết quả: tạo super stream `orders.events` gồm ba partition với hậu tố `-0`, `-1`, `-2`. Dùng `rabbitmq-streams add_super_stream --help` để xem tham số phù hợp với phiên bản broker. Nếu tạo bằng Java theo mục tiếp theo, dùng một tên khác hoặc chỉ chọn **một trong hai cách**.

### Cách B — Tạo bằng RabbitMQ Stream Java Client

Thêm dependency Maven:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>stream-client</artifactId>
    <version>1.13.1</version>
</dependency>
```

Java 11 trở lên được hỗ trợ bởi phiên bản client này. Đoạn mã sau tạo super stream gồm ba partition (nếu bạn chưa chạy cách A):

```java
import com.rabbitmq.stream.Environment;

public class CreateSuperStream {
    public static void main(String[] args) {
        try (Environment environment = Environment.builder()
                .host("localhost")
                .port(5552)
                .build()) {

            environment.streamCreator()
                    .name("orders.events")
                    .superStream()
                    .partitions(3)
                    .creator()
                    .create();

            System.out.println("Created orders.events (3 partitions)");
        }
    }
}
```

Chú ý chuỗi method `.name(...).superStream().partitions(...).creator().create()`. Phương thức tạo một stream đơn `.stream(name).create()` **không** tạo ra super stream.

## 5. Định tuyến theo hash: khóa giống nhau, partition giống nhau

Với cách tạo bằng `partitions(3)`, Java Stream Client có chiến lược **hash** mặc định. Producer lấy routing key từ message, dùng hàm hash để chọn một trong ba partition. Client mặc định sử dụng **MurmurHash3 32-bit** và phép chia lấy dư cho danh sách partition.

```text
routingKey = "customer-17"
         |
         v
  MurmurHash3 + modulo 3
         |
         v
  orders.events-{0,1,2}

Các lần gửi cùng key => cùng partition
(khi số/thứ tự partition và thuật toán không đổi)
```

Trong Stream Java Client, ta cung cấp logic lấy khóa qua `routing(message -> ...)`. Đoạn mã sau gửi bốn sự kiện, trong đó ba sự kiện thuộc cùng khách hàng.

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.Message;
import com.rabbitmq.stream.Producer;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class PublishCustomerEvents {
    private static void send(
            Producer producer,
            String customerId,
            String event,
            CountDownLatch confirms,
            AtomicInteger failures) {

        Message message = producer.messageBuilder()
                .applicationProperties()
                    .entry("customerId", customerId)
                .messageBuilder()
                .addData(event.getBytes(StandardCharsets.UTF_8))
                .build();

        producer.send(message, confirmation -> {
            if (!confirmation.isConfirmed()) {
                failures.incrementAndGet();
                System.err.println("Publish not confirmed: " + event);
            }
            confirms.countDown();
        });
    }

    public static void main(String[] args) throws Exception {
        try (Environment environment = Environment.builder()
                .host("localhost").port(5552).build()) {

            Producer producer = environment.producerBuilder()
                    .superStream("orders.events")
                    .routing(message -> {
                        Object key = message.getApplicationProperties()
                                .get("customerId");
                        if (key == null) {
                            throw new IllegalArgumentException(
                                    "Missing customerId routing key");
                        }
                        return key.toString();
                    })
                    .producerBuilder()
                    .build();

            try {
                CountDownLatch confirms = new CountDownLatch(4);
                AtomicInteger failures = new AtomicInteger();

                send(producer, "customer-17", "order-created", confirms, failures);
                send(producer, "customer-17", "payment-confirmed", confirms, failures);
                send(producer, "customer-25", "order-created", confirms, failures);
                send(producer, "customer-17", "order-shipped", confirms, failures);

                if (!confirms.await(15, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Timed out waiting for confirms");
                }
                if (failures.get() > 0) {
                    throw new IllegalStateException("Some publishes were not confirmed");
                }
            } finally {
                producer.close();
            }
        }
    }
}
```

**Phân tích kết quả:** các sự kiện của `customer-17` được gửi đến **cùng một stream partition**. Điều đó tạo cơ sở bảo đảm thứ tự theo khách hàng khi producer gửi theo đúng thứ tự và consumer xử lý tuần tự. Sự kiện của `customer-25` có thể nằm ở partition khác hoặc tình cờ cùng partition; hash không bảo đảm các khóa *khác nhau* luôn vào các partition khác nhau.

Không nên dùng `messageId` duy nhất của từng sự kiện làm routing key khi muốn duy trì thứ tự theo khách hàng. Nếu nhiều ứng dụng cùng publish, chúng cũng cần thống nhất cách chuẩn hóa key (chữ hoa/thường, kiểu dữ liệu, encoding) và thuật toán chọn partition.

## 6. Định tuyến theo binding key: phân vùng theo giá trị nghiệp vụ

Hash phù hợp với tập khóa lớn như `customerId`. Đối với các giá trị hữu hạn có ý nghĩa rõ, chẳng hạn khu vực `apac`, `emea`, `amer`, có thể khai báo **binding keys** để kiểm soát partition đích.

Tạo một super stream khác tên `orders.by-region`:

```java
environment.streamCreator()
        .name("orders.by-region")
        .superStream()
        .bindingKeys("apac", "emea", "amer")
        .creator()
        .create();
```

Topology tạo ra ba partition: `orders.by-region-apac`, `orders.by-region-emea` và `orders.by-region-amer`. Để producer sử dụng binding, gọi `.key()` trên routing configuration:

```java
Producer producer = environment.producerBuilder()
        .superStream("orders.by-region")
        .routing(message -> {
            Object region = message.getApplicationProperties().get("region");
            if (region == null) {
                throw new IllegalArgumentException("Missing region");
            }
            return region.toString();
        })
        .key() // resolve bằng binding, thay cho hash mặc định
        .producerBuilder()
        .build();

// Ví dụ một message gửi vào khu vực APAC
Message message = producer.messageBuilder()
        .applicationProperties().entry("region", "apac")
        .messageBuilder()
        .addData("order-created".getBytes(StandardCharsets.UTF_8))
        .build();
producer.send(message, confirmation -> {
    if (!confirmation.isConfirmed()) {
        System.err.println("Publish APAC failed");
    }
});
```

Với `key()`, client truy vấn broker để resolve danh sách partition tương ứng binding key (có cache kết quả). Nó có thể tìm thấy **nhiều partition hoặc không partition nào** tùy topology. Ngược lại, chiến lược hash chuẩn chọn đúng **một partition**. Nếu producer gửi `"asia"` nhưng bạn chỉ khai báo `"apac"`, không nên mặc định thông điệp sẽ tự được chuyển sang APAC: hãy xác thực giá trị key và xử lý trường hợp route rỗng.

| Tình huống | Chiến lược |
|---|---|
| Nhiều khách hàng/đơn hàng, cần phân phối tương đối đều | Hash theo `customerId` hoặc `orderId` |
| Có miền khóa cố định như `apac`, `emea`, `amer` | Binding keys và `.key()` |
| Cần một thông điệp đi tới nhiều partition hoặc không có partition nào | Custom `RoutingStrategy`, chỉ khi đã hiểu rõ semantics |

**Không nhầm hai cơ chế:** `.routing(...)` chỉ trích xuất khóa; `.key()` quyết định dùng binding lookup. Nếu không gọi `.key()`, producer dùng hash mặc định trên routing key.

## 7. Bảo toàn thứ tự: theo partition, không theo toàn bộ super stream

Super stream không có một chuỗi offset chung để sắp xếp mọi thông điệp trên tất cả partition. Ví dụ:

| Thời điểm gửi | Routing key | Partition ví dụ | Ý nghĩa |
|---|---|---|---|
| T1 | `customer-17` | `orders.events-1` | `order-created` |
| T2 | `customer-25` | `orders.events-2` | `order-created` |
| T3 | `customer-17` | `orders.events-1` | `payment-confirmed` |
| T4 | `customer-25` | `orders.events-2` | `order-cancelled` |
| T5 | `customer-17` | `orders.events-1` | `order-shipped` |

*Đây là ví dụ minh họa cách phân vùng; số partition cụ thể trong bảng không phải kết quả hash được tính từ các chuỗi trên.*

Trong partition `orders.events-1`, consumer có thể quan sát thứ tự các sự kiện `customer-17` như broker ghi nhận. **Không có bảo đảm** consumer xử lý T2 trước T3 chỉ vì T2 được publish trước trên đồng hồ: hai partition được đọc song song.

Đảm bảo thứ tự nghiệp vụ yêu cầu đồng thời:

1. Các thông điệp của cùng thực thể được định tuyến nhất quán về **một partition**.
2. Producer phát các thông điệp của thực thể theo trình tự đúng; nhiều producer cùng ghi cần có cơ chế phối hợp, version hoặc sequence trong payload.
3. Consumer xử lý tuần tự các thông điệp liên quan trong partition; tránh tự đẩy từng message sang nhiều thread rồi cập nhật cùng thực thể không theo thứ tự.
4. Thiết kế consumer **idempotent** vì sự kiện có thể bị xử lý lại sau reconnect, retry hoặc chuyển quyền consumer.

Nếu nghiệp vụ cần một **thứ tự toàn cục** của mọi sự kiện trên toàn hệ thống, việc chia nhiều partition thường không phù hợp; có thể cần một luồng tuần tự hóa riêng hay cơ chế sequence toàn cục bên ngoài.

## 8. Consumer của super stream và single active consumer

Super stream consumer là **composite consumer**: nó tìm các partition rồi tạo consumer con để đọc từng partition. Nếu hai instance cùng subscribe mà không có cơ chế phối hợp, cả hai có thể đọc **trùng toàn bộ dữ liệu** từ những partition đó.

Ví dụ sau dùng **single active consumer** và cùng tên nhóm `order-projection-v1` để có tối đa một consumer chủ động cho mỗi partition, nhờ đó các instance có thể chia tải:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import java.nio.charset.StandardCharsets;

public class ConsumeOrderSuperStream {
    public static void main(String[] args) throws Exception {
        try (Environment environment = Environment.builder()
                .host("localhost").port(5552).build()) {

            Consumer consumer = environment.consumerBuilder()
                    .superStream("orders.events")
                    .name("order-projection-v1")
                    .singleActiveConsumer()
                    .offset(OffsetSpecification.first())
                    .messageHandler((context, message) -> {
                        String payload = new String(
                                message.getBodyAsBinary(),
                                StandardCharsets.UTF_8);
                        System.out.printf("partition=%s offset=%d payload=%s%n",
                                context.stream(), context.offset(), payload);

                        // Trong ứng dụng thật: xử lý idempotent,
                        // bảo đảm kết quả đã lưu trước khi xác nhận tiến độ.
                    })
                    .build();

            try {
                Thread.sleep(30_000); // Chỉ để demo có thời gian nhận message
            } finally {
                consumer.close();
            }
        }
    }
}
```

Chạy **hai hoặc ba instance** của chương trình trên với cùng tên `order-projection-v1`. Khi tất cả cùng hoạt động, mỗi partition có một consumer active thuộc nhóm, các instance còn lại có thể standby cho partition đó. Khi một instance dừng, consumer khác có thể nhận tiếp trách nhiệm; cùng một instance có thể giữ nhiều partition.

Với **ba partition**, số luồng xử lý active tối đa theo mô hình single active consumer thường là **ba** cho một nhóm consumer. Thêm nhiều instance hơn số partition không tự tạo thêm phân vùng xử lý.

**Offset theo partition:** mỗi stream lưu vị trí đọc riêng. `context.stream()` và `context.offset()` chỉ đúng partition đang nhận message. Không thể dùng một số offset toàn cục như `offset = 100` cho mọi partition và cho rằng tiến độ giống nhau. Với super stream, khi lưu offset thủ công, dùng `context.storeOffset()`; thao tác `Consumer#store(long)` không biểu diễn được partition đích và không phù hợp cho super stream consumer.

**Lưu ý về replay:** `OffsetSpecification.first()` áp dụng khi không có offset đã lưu; named consumer sử dụng server-side tracking có thể tiếp tục từ vị trí đã lưu thay vì đọc lại từ đầu. Muốn replay độc lập để kiểm tra, tạo consumer name riêng hoặc tách riêng cơ chế theo dõi offset.

## 9. Thiết kế partition để tránh lệch tải và hot key

Số partition không đồng nghĩa throughput sẽ tăng tuyến tính. Một số vấn đề thường gặp:

- **Hot key:** một khách hàng hoặc tenant phát sinh phần lớn sự kiện; tất cả tập trung vào một partition, những partition khác nhàn rỗi.
- **Low cardinality:** dùng key `status` với chỉ ba giá trị `NEW/PAID/DONE` cho 16 partition; nhiều partition có thể nhận rất ít hoặc không có dữ liệu.
- **Skew do phân bố thực tế:** hash đồng đều trên tập giá trị key nhưng tổng lưu lượng mỗi key không đều; partition vẫn có thể lệch tải.
- **Consumer chậm:** một partition bị chậm hoặc backpressure; tăng consumer của partition khác không tự xử lý backlog tại partition đó.

Ví dụ 1.000 khách hàng, nhưng 1 khách hàng chiếm 60% sự kiện. Hash `customerId` vẫn đẩy toàn bộ 60% đó vào một partition. Nếu nghiệp vụ cho phép xử lý song song một số thao tác của khách hàng, có thể xem xét key tinh hơn như `orderId`. Tuy nhiên đổi key có thể làm mất tính tuần tự theo khách hàng; phải quyết định theo invariants nghiệp vụ.

Lựa chọn ban đầu:

1. Xác định aggregate cần bảo toàn thứ tự (khách hàng, đơn hàng, giỏ hàng...).
2. Lấy thống kê số key, tần suất/key và kích thước thông điệp.
3. Chọn số partition dựa trên throughput dự kiến, CPU, I/O, số consumer active mong muốn và khả năng cluster.
4. Đo tốc độ publish/consume, lag và đĩa **theo từng partition**, không chỉ xem tổng của super stream.
5. Khi key quá nóng, cân nhắc thay đổi phân ranh nghiệp vụ hoặc chuyển xử lý đặc biệt thay vì chỉ tăng số partition.

## 10. Thêm partition, thay đổi khóa và giữ tương thích

Định tuyến hash phụ thuộc vào **số lượng và thứ tự partition**. Nếu phép ánh xạ dựa trên `hash(key) mod N` thì đổi `N` có thể chuyển một khóa cũ sang partition mới. Khi đó lịch sử của một khách hàng có thể nằm ở partition cũ, còn các thông điệp mới ở partition khác; logic đọc lại và thứ tự liên partition có thể bị ảnh hưởng.

Vì vậy:

- Không giả định việc tăng số partition sẽ tự động giữ nguyên key-to-partition mapping.
- Xem số partition và thuật toán hash như một phần của **hợp đồng dữ liệu** giữa các producer.
- Nếu cần tăng partition lớn hoặc thay đổi key, xây dựng kế hoạch cutover: tạo topology phiên bản mới, chuyển producer theo mốc nghiệp vụ, cho consumer hoàn tất backlog cũ, theo dõi hai phiên bản trong giai đoạn chuyển tiếp.
- Không thay đổi cách mã hóa khóa (ví dụ từ `customerId=17` sang `customerId=00017`) nếu chưa đánh giá hậu quả phân vùng.
- Với chiến lược binding key, cần kiểm soát mapping khi thêm/xóa binding; cùng một khóa có thể resolve nhiều partition, gây nhân bản bản ghi nếu không chủ đích.

**Retention cũng diễn ra theo từng partition.** Dữ liệu cũ của một partition có thể đã hết thời gian/dung lượng retention trong khi partition khác vẫn còn. Muốn replay lịch sử super stream, cần kiểm tra ranh giới dữ liệu còn lại ở tất cả partition liên quan.

## 11. Thực hành: kiểm chứng định tuyến và thứ tự

Thực hành theo các bước:

1. Tạo super stream `orders.events` có ba partition (mục 4).
2. Chạy producer ở mục 5. Producer gửi 3 sự kiện với `customer-17` và 1 sự kiện với `customer-25`.
3. Chạy consumer mục 8. Quan sát `partition` và `offset` được in cho từng message.
4. Xác minh ba sự kiện của `customer-17` xuất hiện ở **cùng partition**; hai key khác nhau không nhất thiết nằm ở hai partition khác nhau.
5. Chạy hai instance consumer cùng `name("order-projection-v1")` để quan sát hoạt động single active consumer theo partition; tắt một instance và quan sát instance còn lại nhận partition khi có failover.
6. Tạo `orders.by-region` với ba binding keys, đổi producer sang `.key()` và thử gửi hai sự kiện có `region="apac"`. Kiểm tra chúng được đưa vào `orders.by-region-apac`.

**Bài tập mở rộng:** Nêu hai cách phân vùng cho hệ thống giao nhận 50.000 tài xế, nơi mỗi tài xế gửi GPS mỗi giây. Một phương án ưu tiên thứ tự tọa độ theo tài xế; phương án còn lại ưu tiên truy vấn dữ liệu theo khu vực. Hãy giải thích chi phí và rủi ro skew của từng phương án.

## 12. Chẩn đoán các lỗi thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| `Connection refused` ở `5552` | Stream plugin chưa bật hoặc listener chưa mở | Bật `rabbitmq_stream`, kiểm tra port và Docker/network |
| Client kết nối thành công nhưng không publish được partition | Broker advertised hostname không truy cập được từ client | Cấu hình advertised host/port đúng với mạng của ứng dụng |
| Sự kiện cùng khách hàng vào nhiều partition | Key không đồng nhất, thay đổi thuật toán hoặc topology, dùng eventId | Chuẩn hóa key; cố định chiến lược và kiểm tra cutover |
| Lệnh khai báo tạo stream đơn thay vì super stream | Dùng `streamCreator().stream(...)` | Dùng `name(...).superStream()...creator().create()` |
| Sự kiện region không thấy ở partition dự kiến | Chưa gọi `.key()` hoặc binding không khớp chính xác | Kiểm tra `routing(...)`, khóa binding và effective topology |
| Một partition quá tải còn partition khác rảnh | Hot key, key có ít giá trị hoặc phân bố lệch | Đo lưu lượng/key, cân nhắc key hoặc aggregate hợp lý |
| Nhiều instance cùng xử lý trùng dữ liệu | Chưa bật single active consumer; mỗi consumer đều đọc tất cả partition | Dùng cùng `name` + `singleActiveConsumer()` cho một nhóm |
| Thấy message cũ được xử lý lại sau restart | Offset tracking mới lưu định kỳ; retry/failover | Xử lý idempotent, cấu hình offset và replay đúng yêu cầu |
| Consumer báo không có dữ liệu | Offset mặc định `next`; chưa có message mới hoặc partition đã retention | Chọn `OffsetSpecification.first()` khi replay; kiểm tra dữ liệu còn lưu |

## 13. Câu hỏi tự kiểm tra

1. Tại sao super stream cần cả exchange, stream partition và binding trong topology?
2. Vì sao hash theo `eventId` khó bảo toàn thứ tự xử lý theo `orderId`?
3. Hash routing và binding key routing khác nhau về cách chọn partition như thế nào?
4. Ba partition và sáu instance consumer có thể có bao nhiêu active consumer trong **cùng nhóm** khi bật single active consumer?
5. Một khách hàng chiếm 70% số sự kiện: tại sao tăng từ 3 lên 12 partition có thể không giải quyết được tắc nghẽn?
6. Vì sao không thể lấy `offset=250` của partition 0 để suy ra vị trí xử lý của partition 2?

**Đáp án gợi ý:** (1) để mô tả thực thể logic và ánh xạ sang các stream vật lý; (2) các cập nhật cùng order có thể bị phân tán; (3) hash tính toán một partition, binding resolve theo khóa khai báo và có thể nhiều/không partition; (4) tối đa ba partition active; (5) cùng hot key vẫn đổ về một partition; (6) offset chỉ có nghĩa trong stream partition của chính nó.

## Tóm tắt

- **Super stream** là một tập các stream partition, mở rộng quy mô khi stream đơn trở thành nút nghẽn.
- **Partition key** quyết định thông điệp đi đâu; chọn key dựa trên thực thể cần thứ tự xử lý.
- Chiến lược **hash mặc định** trong Java Stream Client dùng MurmurHash3 và chọn một partition; chiến lược **binding key** dùng `.key()` và topology do broker resolve.
- Thứ tự được duy trì **trong partition**, không tồn tại thứ tự toàn cục giữa các partition.
- **Single active consumer** giúp nhiều instance trong cùng nhóm chia nhau việc xử lý các partition; offset vẫn là của từng partition.
- Giám sát skew, hot key, replay và retention, và lên kế hoạch chuyển đổi khi đổi số partition hoặc routing key.

## Tài liệu tham khảo

- [RabbitMQ — Streams and Superstreams (Partitioned Streams)](https://www.rabbitmq.com/docs/streams): kiến trúc, topology và phạm vi áp dụng.
- [RabbitMQ Stream Java Client — Reference Guide, Super Streams](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/#super-streams): tạo super stream, hash routing, binding key routing, consumer và single active consumer.
- [RabbitMQ Stream Java Client — ProducerBuilder API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/com/rabbitmq/stream/ProducerBuilder.html): cấu hình `routing(...)`, `key()` và hash.
- [RabbitMQ Stream Java Client — RoutingStrategy API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/com/rabbitmq/stream/RoutingStrategy.html): chiến lược định tuyến tùy chỉnh.
