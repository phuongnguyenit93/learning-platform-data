# Khai báo stream, retention theo thời gian và dung lượng

Trong RabbitMQ, **stream** là một nhật ký thông điệp (append-only log) được lưu bền vững trên đĩa. Producer ghi tiếp dữ liệu vào cuối stream; consumer đọc theo vị trí (**offset**) và có thể đọc lại những thông điệp còn được lưu. Vì việc đọc không xóa thông điệp, stream cần **retention** để loại bỏ dữ liệu cũ trước khi đĩa đầy.

Bài học thuộc chương **Streams** của module RabbitMQ, tập trung vào cách tạo stream và điều khiển thời gian, dung lượng lưu giữ. Những kiến thức này là nền tảng để xây dựng hệ thống nhắn tin bất đồng bộ, lưu sự kiện, xử lý nhiều nhóm consumer và phát lại dữ liệu khi cần.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Khai báo một RabbitMQ stream bằng AMQP 0-9-1 Java client hoặc RabbitMQ Stream Java Client.
2. Giải thích chính xác các tham số `x-queue-type`, `x-max-age`, `x-max-length-bytes` và `x-stream-max-segment-size-bytes`.
3. Kết hợp retention theo thời gian và dung lượng; hiểu vì sao dữ liệu được xóa theo **segment**, không theo từng thông điệp.
4. Dùng policy để cập nhật retention của stream đang tồn tại và kiểm tra kết quả trong RabbitMQ Management.
5. Dự toán dung lượng, nhận diện các lỗi khai báo và tránh mất khả năng replay vì giữ dữ liệu quá ngắn.

## 1. Vì sao stream cần retention?

Một classic queue thường xóa thông điệp khi consumer xử lý và ACK thành công. Stream lại giữ thông điệp sau khi consumer đọc; nhiều consumer có thể bắt đầu ở các offset khác nhau. Về lưu trữ, stream gồm các **segment file** được nối theo thứ tự; mỗi segment chứa nhiều thông điệp.

```mermaid
flowchart LR
    P["Producer"] -->|Ghi tiếp| S1["Segment cũ"]
    S1 --> S2["Segment kế tiếp"]
    S2 --> S3["Segment đang ghi"]
    S1 -.->|Có thể bị xóa bởi retention| R["Giải phóng dung lượng"]
    C1["Consumer A: replay"] -->|Đọc từ offset còn tồn tại| S1
    C2["Consumer B: đọc mới"] -->|Đọc gần cuối log| S3
```

Retention xác định **dữ liệu cũ nhất nào còn được giữ**, dựa vào một hoặc cả hai điều kiện:

- **Theo thời gian:** giữ dữ liệu tối đa theo tuổi được cấu hình, ví dụ `7D` (7 ngày).
- **Theo dung lượng:** giới hạn dung lượng mục tiêu của log, ví dụ `10_000_000_000` byte (10 GB theo hệ thập phân).

Khi cả hai điều kiện được đặt, **điều kiện nào khiến segment cũ đủ điều kiện xóa trước thì có thể làm dữ liệu mất trước**. Do đó `7D` không có nghĩa là chắc chắn mọi thông điệp đều được giữ đủ 7 ngày nếu stream đồng thời chạm giới hạn dung lượng.

> **Phân biệt quan trọng:** Retention của stream không phải message TTL của classic/quorum queue; cũng không phải giới hạn số thông điệp (`x-max-length`). Stream không xóa riêng một thông điệp ngay lúc nó hết hạn.

## 2. Chuẩn bị môi trường thực hành

Ví dụ dùng RabbitMQ chạy cục bộ và Java. Nếu đã có broker, có thể bỏ qua bước Docker.

```bash
docker run -d --rm --name rabbitmq-streams-lab \
  -p 5672:5672 -p 5552:5552 -p 15672:15672 \
  -e RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS='-rabbitmq_stream advertised_host localhost' \
  rabbitmq:4-management

docker exec rabbitmq-streams-lab \
  rabbitmq-plugins enable rabbitmq_stream rabbitmq_stream_management
```

Các cổng sử dụng:

| Cổng | Chức năng |
|---|---|
| `5672` | AMQP 0-9-1: khai báo queue kiểu stream, binding, publish/consume qua Java AMQP client |
| `5552` | RabbitMQ Stream protocol: dùng với thư viện `com.rabbitmq:stream-client` |
| `15672` | Giao diện RabbitMQ Management; môi trường local thường dùng `guest/guest` |

Stream là một **kiểu queue** trong RabbitMQ. Muốn khai báo bằng AMQP 0-9-1, phải truyền `x-queue-type = stream` ngay khi tạo. Nếu dùng Stream protocol, cần bật plugin `rabbitmq_stream`. Trong Management UI, vào **Queues and Streams → Add a new queue**, chọn loại **Stream** trước khi tạo.

Stream luôn durable; ví dụ AMQP phải dùng `durable=true`, `exclusive=false` và `autoDelete=false`. Trong cụm nhiều node, stream có cơ chế leader/replica và yêu cầu quorum; retention là cấu hình **cho từng stream**, không thay thế kế hoạch dung lượng cho các replica.

## 3. Các tham số khai báo cần nhớ

| Queue argument khi khai báo | Policy key | Ý nghĩa | Ví dụ |
|---|---|---|---|
| `x-queue-type` | Không áp dụng qua policy | Chọn kiểu queue, cố định từ lúc tạo | `stream` |
| `x-max-age` | `max-age` | Tuổi tối đa mong muốn của dữ liệu | `7D` |
| `x-max-length-bytes` | `max-length-bytes` | Dung lượng tối đa mong muốn của log, theo byte | `10000000000` |
| `x-stream-max-segment-size-bytes` | `stream-max-segment-size-bytes` | Kích thước mục tiêu của một segment file | `100000000` |

**Giá trị mặc định:** `x-max-age` và `x-max-length-bytes` không được đặt sẵn; nếu bỏ cả hai, log có thể tăng tới khi hết đĩa. Kích thước segment mặc định theo tài liệu RabbitMQ là `500000000` byte.

Định dạng thời gian của `x-max-age` có phân biệt chữ hoa/chữ thường: `Y` (năm), `M` (tháng), `D` (ngày), `h` (giờ), `m` (phút), `s` (giây). Ví dụ `7D`, `12h`, `30m`. Không dùng `7d` thay `7D`.

> **Lưu ý khi cấu hình:** `x-stream-max-segment-size-bytes` ảnh hưởng trực tiếp đến độ mịn của việc xóa dữ liệu. Nên xác định lúc tạo stream; thay đổi qua policy trên stream đã tồn tại không làm thay đổi kích thước segment thực tế. Các khóa retention `max-age` và `max-length-bytes` thì có thể được cập nhật động qua policy.

## 4. Khai báo stream bằng AMQP 0-9-1 Java client

Đây là cách thuận tiện nếu hệ thống đã dùng thư viện `com.rabbitmq:amqp-client` hoặc Spring AMQP với AMQP 0-9-1. Ví dụ khai báo stream `orders.events.stream`, giữ tối đa 7 ngày hoặc khoảng 10 GB và chọn segment khoảng 100 MB.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.HashMap;
import java.util.Map;

public class DeclareOrderStream {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            Map<String, Object> arguments = new HashMap<>();
            arguments.put("x-queue-type", "stream");
            arguments.put("x-max-age", "7D");
            arguments.put("x-max-length-bytes", 10_000_000_000L);
            arguments.put("x-stream-max-segment-size-bytes", 100_000_000);

            channel.queueDeclare(
                "orders.events.stream",
                true,   // durable
                false,  // exclusive
                false,  // autoDelete
                arguments
            );

            System.out.println("Stream declared: orders.events.stream");
        }
    }
}
```

Giải thích:

1. `x-queue-type` phải có giá trị `stream` khi khai báo lần đầu; không thể đổi classic/quorum queue hiện hữu sang stream bằng một policy.
2. `10_000_000_000L` là `long`; cần hậu tố `L` để tránh tràn giới hạn số nguyên `int` trong Java.
3. Stream có thể được bind vào exchange và nhận thông điệp qua routing giống các queue khác khi sử dụng AMQP 0-9-1.
4. Khai báo lại với **tham số không tương thích** có thể gây `PRECONDITION_FAILED` và đóng channel. Muốn điều chỉnh retention của stream đang chạy, hãy dùng policy thay vì liên tục khai báo lại với các `x-arguments` khác.

## 5. Khai báo bằng RabbitMQ Stream Java Client

RabbitMQ có client riêng dùng **Stream protocol** ở cổng `5552`. API này phù hợp khi ứng dụng cần đọc theo offset, replay, stream producer/consumer hiệu năng cao hoặc các khả năng đặc thù của stream.

Thêm thư viện `com.rabbitmq:stream-client` vào Maven (ví dụ phiên bản `1.11.0`):

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>stream-client</artifactId>
    <version>1.11.0</version>
</dependency>
```

```java
import com.rabbitmq.stream.ByteCapacity;
import com.rabbitmq.stream.Environment;
import java.time.Duration;

public class DeclareNativeStream {
    public static void main(String[] args) {
        try (Environment environment = Environment.builder()
                .host("localhost")
                .port(5552)
                .build()) {

            environment.streamCreator()
                    .stream("orders.events.native")
                    .maxAge(Duration.ofDays(7))
                    .maxLengthBytes(ByteCapacity.GB(10))
                    .maxSegmentSizeBytes(ByteCapacity.MB(100))
                    .create();

            System.out.println("Native stream created");
        }
    }
}
```

`StreamCreator.create()` có tính idempotent khi stream đã tồn tại. Mỗi ví dụ tạo một **tên stream khác nhau** để có thể thực hành độc lập. Lưu ý `ByteCapacity.GB(10)` theo quy ước dung lượng của thư viện; nếu cần kiểm soát giới hạn đúng số byte cụ thể, hãy đối chiếu đơn vị với cấu hình và số liệu quan sát thực tế.

## 6. Retention hoạt động theo segment, không phải từng message

Giả sử tạo stream với:

```text
max-age                  = 7D
max-length-bytes         = 10,000,000,000 byte
max-segment-size-bytes   = 100,000,000 byte
```

RabbitMQ ghi dữ liệu vào segment hiện tại. Khi segment đạt kích thước mục tiêu, nó được đóng và segment mới được tạo. Khi retention cần thu gọn log, RabbitMQ **xóa các segment cũ nguyên khối**, không cắt bớt một phần segment để khớp chính xác với số byte hoặc mốc thời gian.

Hệ quả thực tế:

- **Giới hạn dung lượng là giới hạn retention, không phải hạn mức cứng từng byte.** Tổng dung lượng có thể cao hơn ngưỡng cấu hình một thời gian, do segment hiện tại và độ trễ thu dọn.
- **Giới hạn tuổi không đảm bảo xóa chính xác tới giây.** Việc xoay segment và dọn segment ảnh hưởng đến thời điểm xóa; stream ít lưu lượng có thể giữ dữ liệu quá thời gian mong muốn.
- **Ít nhất một segment còn thông điệp sẽ được giữ lại.** Ngay cả khi nó vượt mốc tuổi hoặc dung lượng, RabbitMQ không xóa sạch segment cuối cùng chỉ để thỏa điều kiện retention.
- Khi nhiều consumer có offset khác nhau, segment cũ bị retention xóa thì **không thể phát lại** dữ liệu nằm trong segment đó. ACK hoặc vị trí đọc của consumer không khóa giữ segment cũ.

Ví dụ log có các segment A, B, C, D; khi tổng dung lượng vượt mức và segment A bị xóa, offset sớm nhất có thể đọc sẽ chuyển sang segment B. Một consumer muốn replay từ A phải khôi phục dữ liệu từ hệ thống lưu trữ ngoài nếu có; retention không thể hoàn tác.

### Khi đặt đồng thời hai giới hạn

| Tình huống | Kết quả mong đợi |
|---|---|
| Dữ liệu chưa quá 7 ngày nhưng tổng log vượt 10 GB | Các segment cũ có thể bị xóa vì giới hạn dung lượng |
| Log mới 3 GB nhưng một số segment đã quá 7 ngày | Các segment cũ có thể bị xóa vì giới hạn thời gian |
| Cả hai giới hạn đều chưa chạm | Dữ liệu tiếp tục được giữ |
| Chỉ còn segment đang chứa thông điệp | Segment đó vẫn có thể được giữ, dù một giới hạn đã vượt |

**Không dùng retention như cơ chế đảm bảo khoảng thời gian lưu trữ tối thiểu.** Nếu nghiệp vụ buộc lưu lịch sử đủ 7 ngày, phải cấp đủ dung lượng để giới hạn byte không xóa sớm và cân nhắc lưu trữ dài hạn bên ngoài RabbitMQ.

## 7. Cập nhật retention qua RabbitMQ policy

Đặt `x-arguments` khi khai báo rất phù hợp cho cấu hình ban đầu. Khi cần điều chỉnh retention của các stream đang hoạt động, **policy** linh hoạt hơn. Policy dùng tên khóa **không có tiền tố `x-`** và có thể áp dụng theo regex tên stream, trong phạm vi vhost.

Ví dụ sau chạy trong **shell Linux của container RabbitMQ** (tránh vấn đề escape JSON trong PowerShell):

```bash
docker exec -it rabbitmq-streams-lab sh

# Chạy các dòng sau bên trong container:
rabbitmqctl set_policy order-stream-retention \
  '^orders[.]events[.]' \
  '{"max-age":"7D","max-length-bytes":10000000000}' \
  --apply-to streams \
  --priority 5

rabbitmqctl list_policies
```

Giải thích lệnh:

- `order-stream-retention`: tên policy trong vhost mặc định `/`.
- `^orders[.]events[.]`: regex chỉ khớp các stream bắt đầu với `orders.events.`.
- `--apply-to streams`: không ảnh hưởng classic hoặc quorum queue cùng vhost.
- `--priority 5`: độ ưu tiên khi có nhiều policy trùng mẫu; policy ưu tiên cao nhất sẽ có hiệu lực.

RabbitMQ cho phép **cập nhật** `max-age` và `max-length-bytes` của stream bằng policy, và đối với cấu hình stream, policy có thể ghi đè các queue argument tương ứng. Vì chỉ có **một policy áp dụng thực tế** cho mỗi stream, nếu muốn giữ cả hai giới hạn, hãy đưa cả hai khóa vào cùng định nghĩa policy.

Trong RabbitMQ Management có thể dùng **Admin → Policies** để tạo policy với `Apply to = Streams`, nhập `max-age = 7D` và `max-length-bytes = 10000000000`. Kiểm tra vhost, regex và policy ưu tiên trước khi kết luận cấu hình đã áp dụng.

**Không sử dụng policy để đổi `x-queue-type`.** Loại queue được quyết định lúc tạo. Việc thêm `stream-max-segment-size-bytes` vào policy sau khi stream đã được tạo cũng không khiến kích thước segment của stream đang tồn tại thay đổi.

## 8. Chọn giới hạn phù hợp với lưu lượng

Giả sử có 100 sự kiện/giây, kích thước payload trung bình 1 KiB, cần lưu tối đa 7 ngày:

```text
Dữ liệu thô/ngày
  = 100 sự kiện/s × 1.024 byte × 86.400 s
  = 8.847.360.000 byte ≈ 8,85 GB/ngày

Dữ liệu thô/7 ngày
  ≈ 61,93 GB cho một bản sao stream

Nếu có 3 replica
  ≈ 185,8 GB dữ liệu thô trên toàn cụm
```

Các số trên **chưa tính** phần metadata, segment/index, offset tracking, biến động kích thước thông điệp, không gian trống dự phòng và chi phí hệ thống tệp. Cũng cần tính số replica thực tế và phân bố lưu trữ theo node.

Với lưu lượng này, cấu hình `max-length-bytes = 10 GB` sẽ có nguy cơ xóa dữ liệu cũ sau khoảng hơn một ngày, dù `max-age = 7D`. Cần tăng giới hạn dung lượng, giảm thời gian lưu hoặc lưu trữ sự kiện cũ sang kho dữ liệu khác.

Khi lựa chọn cấu hình:

1. Xác định **mức replay tối đa** mà ứng dụng thực sự cần: 30 phút, 24 giờ, 7 ngày hay lâu hơn.
2. Đo **lưu lượng cực đại** và kích thước thông điệp thực tế, không chỉ giá trị trung bình.
3. Ước tính dung lượng cho mọi replica, thêm dư địa cho segment đang ghi và biến động tải.
4. Chọn kích thước segment hợp lý: segment lớn thường giảm chi phí quản lý file nhưng làm việc thu dọn dữ liệu kém chính xác hơn; segment quá nhỏ có thể tăng overhead.
5. Giám sát mức sử dụng đĩa, dung lượng stream, tốc độ ghi, tuổi dữ liệu cũ nhất và độ trễ consumer để điều chỉnh trước khi dữ liệu cần replay bị xóa.

## 9. Thực hành kiểm tra và xử lý sự cố

**Bài thực hành:** Tạo `orders.events.stream` theo mục 4; mở giao diện `http://localhost:15672`, tìm stream trong **Queues and Streams**, kiểm tra loại `stream` và các arguments đã khai báo. Sau đó áp policy mục 7 và xem policy nào đang có hiệu lực. Dùng publisher ghi nhiều sự kiện và một consumer đọc lại từ offset đầu tiên còn tồn tại; kiểm tra rằng việc đọc không làm giảm log như classic queue.

Để quan sát retention rõ hơn trong môi trường thử nghiệm riêng, có thể tạo một stream tên khác với `x-max-age = "1m"`, `x-max-length-bytes` thấp và segment nhỏ, sau đó ghi đủ dữ liệu để tạo **nhiều** segment. Không mong đợi thông điệp biến mất ngay khi đồng hồ sang phút tiếp theo: tiến trình xóa phụ thuộc segment. Không dùng bài thử này trên stream dữ liệu thật.

| Dấu hiệu | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Khai báo lại báo `PRECONDITION_FAILED` | Cùng tên queue nhưng loại queue hoặc arguments không tương thích | Kiểm tra khai báo cũ; dùng policy để đổi retention thay vì redeclare |
| Không kết nối được cổng `5552` | Chưa bật `rabbitmq_stream` hoặc chưa mở cổng, advertised host sai | Xem plugin, cấu hình listener và host công bố của stream protocol |
| Retention không xóa đúng thời điểm hoặc chính xác 10 GB | Xóa theo segment; stream ít lưu lượng chưa xoay segment | Xem kích thước segment, tốc độ ghi và thời gian quan sát |
| Policy đã tạo nhưng không có tác dụng | Sai vhost, regex, `apply-to` hoặc ưu tiên bị policy khác lấn át | Kiểm tra `list_policies` và effective policy trong Management |
| Consumer không thể replay offset quá cũ | Segment chứa offset đó đã bị retention xóa | Đọc từ offset sớm nhất còn tồn tại hoặc khôi phục từ kho lưu trữ ngoài |
| Đĩa tăng nhanh mặc dù có retention | Giới hạn quá cao, replica nhân dung lượng, backlog lớn hoặc chưa cleanup | Đo dung lượng từng node/replica; kiểm tra giới hạn và tốc độ ghi |

## 10. Những điểm cần ghi nhớ

- Tạo stream bằng `x-queue-type = stream` lúc khai báo hoặc dùng `Environment.streamCreator()` của Java Stream Client.
- `x-max-age` và `x-max-length-bytes` có thể kết hợp; chúng lần lượt tương ứng với `max-age` và `max-length-bytes` trong policy.
- RabbitMQ thu dọn **segment cũ**, vì vậy retention không phải bảo đảm xóa đúng từng giây hay giữ dung lượng đúng từng byte.
- Consumer có thể replay thông điệp còn lưu, nhưng không đọc lại được segment đã bị retention xóa.
- Chọn retention dựa trên nhu cầu replay, lưu lượng, số replica và dung lượng đĩa; theo dõi nó như một phần vận hành RabbitMQ.

## Tài liệu tham khảo

- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): khai báo AMQP, queue arguments, retention và semantics theo segment.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): cách tạo policy, `apply-to streams`, độ ưu tiên và phạm vi vhost.
- [RabbitMQ Stream Java Client — Reference Guide](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): `StreamCreator`, `maxAge`, `maxLengthBytes` và vận hành retention.
- [RabbitMQ Stream Java Client — StreamCreator API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/com/rabbitmq/stream/StreamCreator.html): chữ ký method dùng trong ví dụ Java.
