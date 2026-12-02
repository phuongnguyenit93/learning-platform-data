# Offset và lựa chọn vị trí bắt đầu đọc trong RabbitMQ Streams

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích offset đại diện cho điều gì trong RabbitMQ Stream và vì sao offset khác với delivery tag, số thứ tự bản tin hay acknowledgement của queue truyền thống.
- Phân biệt chính xác `first`, `last`, `next`, offset số và timestamp khi khởi tạo consumer.
- Chọn vị trí đọc cho dịch vụ chạy thời gian thực, xử lý lại dữ liệu lịch sử, khôi phục sau sự cố và truy vấn theo khoảng thời gian.
- Dùng RabbitMQ Stream Java Client để đặt vị trí đọc, lưu tiến độ và tiếp tục sau khi consumer khởi động lại.
- Nhận diện các trường hợp dễ gây mất dữ liệu hoặc xử lý trùng: retention, checkpoint trễ, tên consumer, chunk, timestamp và super stream.

**Ngữ cảnh:** Module RabbitMQ xây dựng hệ thống nhắn tin bất đồng bộ từ exchange, queue, binding và routing đến Java/Spring AMQP, acknowledgement, retry, dead-letter, quorum queue và vận hành. Với **Streams**, ứng dụng đọc một nhật ký bản tin có thể được giữ lại và đọc nhiều lần. Vì vậy, quyết định *đọc từ đâu* trở thành một phần của thiết kế nghiệp vụ, không chỉ là cấu hình kết nối.

## 1. Offset trong stream là gì?

Một RabbitMQ Stream lưu các bản ghi theo thứ tự trong một nhật ký chỉ ghi nối tiếp (append-only log). Mỗi bản ghi có **offset**, tức vị trí logic của nó trong *stream cụ thể*. Khi consumer đăng ký, broker cần biết **vị trí bắt đầu gửi dữ liệu**. Khi consumer xử lý xong, ứng dụng có thể lưu một **checkpoint** (offset đã xử lý) để lần chạy sau tiếp tục.

Ví dụ, stream `orders-stream` chứa những sự kiện:

| Offset minh họa | Sự kiện | Ý nghĩa |
| ---: | --- | --- |
| 0 | `OrderCreated(O-01)` | Đơn hàng được tạo |
| 1 | `PaymentReceived(O-01)` | Đã nhận thanh toán |
| 2 | `OrderCreated(O-02)` | Đơn hàng tiếp theo |
| 3 | `OrderShipped(O-01)` | Đã giao hàng cho bên vận chuyển |
| 4 | `OrderCancelled(O-02)` | Đơn hàng bị hủy |

Một consumer báo cáo đơn hàng có thể đọc từ offset 0 để dựng lại số liệu. Một consumer cảnh báo thời gian thực có thể chỉ cần đọc từ dữ liệu mới xuất hiện. Cả hai cùng đọc stream mà không yêu cầu bản tin phải biến mất ngay sau khi đọc.

> **Lưu ý về mô hình:** Offset là **vị trí trong một stream**, không phải mã nghiệp vụ như `orderId`. Offset của *message* không được bảo đảm liên tiếp 0, 1, 2, 3 trong mọi tình huống: stream còn có các loại entry nội bộ như bản ghi lưu checkpoint. Vì vậy không dùng `offset + 1` để suy ra số lượng message thực tế hay dùng `offset % N` để xử lý đúng mỗi N message.

### 1.1. Offset, vị trí đọc và checkpoint là ba khái niệm liên quan nhưng khác nhau

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| **Offset của message** | Message này nằm ở đâu trong stream? | `context.offset() == 320` |
| **Vị trí bắt đầu đọc** | Lần đăng ký này cần đọc từ đâu? | `OffsetSpecification.first()` |
| **Checkpoint đã lưu** | Ứng dụng đã ghi nhận tiến độ đến đâu? | Consumer `billing-v1` lưu offset 320 |

Đặt `first()` không tự động có nghĩa là sẽ lưu checkpoint. Ngược lại, đã lưu checkpoint không có nghĩa là stream sẽ xóa những bản tin trước đó. Chính sách retention của stream quyết định dữ liệu còn được lưu giữ trong bao lâu/dung lượng bao nhiêu.

### 1.2. Stream được vận chuyển theo chunk

RabbitMQ nhóm message thành **chunk** để lưu trữ và truyền tải. Giả sử tại một thời điểm có hai chunk:

```text
Chunk A                          Chunk B
┌─────┬─────┬─────┬─────┬─────┐  ┌─────┬─────┬─────┐
│  0  │  1  │  2  │  3  │  4  │  │  5  │  6  │  7  │
└─────┴─────┴─────┴─────┴─────┘  └─────┴─────┴─────┘
  ↑                 ↑              ↑                 ↑
first            offset(3)        last              next
```

Đây là sơ đồ **minh họa**, không giả định offset thực tế luôn liền nhau. Điểm đáng chú ý: `last` chọn **chunk cuối**, nên có thể trả về nhiều message đã tồn tại; `next` đợi những message được ghi sau khi consumer đăng ký. Nhầm hai chế độ này dễ khiến một chương trình theo dõi thời gian thực phát lại dữ liệu cũ ngoài dự kiến.

## 2. Các cách chọn vị trí bắt đầu đọc

### 2.1. Bảng lựa chọn nhanh

| Lựa chọn | Cách đọc | Tình huống phù hợp | Cần chú ý |
| --- | --- | --- | --- |
| `first` | Từ **offset sớm nhất còn tồn tại** | Dựng lại read model, nạp dữ liệu ban đầu, kiểm tra lịch sử | Retention có thể đã xóa phần đầu |
| `last` | Từ **chunk cuối hiện có** | Muốn nhận một phần dữ liệu gần cuối và tiếp tục theo dõi | Có thể đọc lại nhiều message cũ trong chunk |
| `next` | Chỉ từ những message **ghi mới sau khi đăng ký** | Dashboard, subscriber mới chỉ quan tâm tương lai | Không đọc backlog đang tồn tại |
| Offset số, ví dụ `5000` | Từ vị trí được chỉ định | Resume từ checkpoint, replay theo vị trí | Không phải số đếm message; phải tính đến retention |
| Timestamp | Từ chunk phù hợp với thời điểm broker nhận message | Replay sau sự cố vào một mốc giờ, backfill theo thời gian | Gần đúng ở ranh giới chunk; có thể nhận message sớm hơn mốc |
| Interval, ví dụ `"1h"` | Từ khoảng thời gian tương đối so với hiện tại | Chỉ đọc dữ liệu khoảng một giờ gần đây | Dùng với đối số `x-stream-offset` của AMQP 0-9-1; **không** có factory `interval()` trong `OffsetSpecification` của Java Stream Client |

Với **RabbitMQ Stream Java Client**, consumer không đặt offset sẽ mặc định dùng `next`. Với **AMQP 0-9-1**, không khai báo `x-stream-offset` cũng bắt đầu tại vị trí `next`. Tuy nhiên, nếu dùng **consumer có tên và đã từng lưu offset**, checkpoint do broker lưu có thể được ưu tiên hơn offset đặt khi tạo consumer; xem mục 4.

### 2.2. `first`: đọc lại toàn bộ phần dữ liệu còn giữ

`first` phù hợp khi một dịch vụ triển khai mới cần xây dựng trạng thái từ lịch sử. Ví dụ dịch vụ báo cáo doanh thu đọc lại tất cả `OrderPaid` để tính doanh thu từng ngày.

- Nếu stream chưa bị cắt bởi retention/truncation, phần đầu thường có offset 0.
- Nếu các segment cũ đã hết hạn, `first` bắt đầu từ **bản ghi sớm nhất còn lưu**, không khôi phục được dữ liệu đã bị xóa.
- Replay dài có thể tạo lượng đọc/CPU/network lớn; cần lập kế hoạch tài nguyên và kiểm soát consumer lag.

### 2.3. `last`: đọc chunk cuối, không đồng nghĩa “chỉ một message”

`last` đôi khi bị hiểu sai là “bản tin cuối cùng”. Thực tế, điểm bắt đầu là **chunk cuối cùng đã ghi**. Nếu chunk này chứa 500 message, consumer có thể nhận những message thuộc chunk đó rồi tiếp tục nhận dữ liệu mới.

Tình huống hữu ích: giao diện giám sát muốn hiển thị một lát cắt rất gần hiện tại trước khi chuyển sang luồng trực tiếp. Nếu yêu cầu nghiệp vụ là **không nhận bất kỳ message cũ nào**, dùng `next`.

### 2.4. `next`: chỉ theo dõi những message xuất hiện từ bây giờ

`next` là lựa chọn dễ dùng cho consumer mới chỉ quan tâm sự kiện phát sinh sau lúc đăng ký. Nếu stream đã có 2 triệu message trước khi consumer kết nối, consumer `next` không phải đọc lại 2 triệu message ấy.

Một consumer `next` có thể tạm thời **không in ra dòng nào** nếu chưa có producer ghi thêm. Đây là hành vi bình thường, không đủ để kết luận rằng consumer bị lỗi.

Điểm cần quyết định rõ: nếu một consumer thuộc nghiệp vụ cần xử lý **mọi** đơn hàng, lần đầu chạy bằng `next` có thể bỏ qua những đơn hàng xuất hiện trước lúc nó khởi động. Việc bỏ qua backlog phải là quyết định có chủ đích.

### 2.5. Offset số: đọc từ vị trí đã biết

`OffsetSpecification.offset(5000)` yêu cầu bắt đầu tại offset 5000 trong *stream đó*. Trường hợp điển hình là tiến độ xử lý đã được lưu trong cơ sở dữ liệu, khi khởi động lại ta chọn vị trí tương ứng.

Hai cách dùng thường gặp:

1. **Cố ý phát lại:** chỉ định offset của message cần xử lý lại; chấp nhận khả năng xử lý trùng.
2. **Tiếp tục sau checkpoint:** nếu bên ngoài lưu “offset cuối cùng đã xử lý thành công” là `k`, có thể yêu cầu từ `k + 1` để bỏ qua message đã hoàn tất. Cần hiểu ý nghĩa checkpoint, tránh cộng 1 hai lần hoặc nhầm với cơ chế server-side tracking.

Giá trị `k + 1` là một **vị trí bắt đầu hợp lệ**, dù không nhất thiết tồn tại message ngay đúng vị trí ấy vì offset có thể có khoảng trống.

Nếu số offset nằm ngoài đoạn còn giữ, broker có thể điều chỉnh về đầu/cuối đoạn khả dụng. Tuy nhiên, không nên dựa vào việc điều chỉnh này để thay thế logic kiểm tra retention: **không có cấu hình offset nào đọc lại được message đã hết hạn**.

### 2.6. Timestamp: đọc quanh thời điểm broker tiếp nhận

Timestamp dùng trong offset specification được so với **thời điểm message đến broker/được ghi vào stream**, không phải trường `createdAt` trong JSON của nghiệp vụ. RabbitMQ xác định chunk thích hợp theo mốc thời gian; do chunk có timestamp chung, consumer có thể nhận một số message cũ hơn thời điểm yêu cầu.

Ví dụ bạn cần replay đơn hàng từ 09:00:

```text
08:59:58   08:59:59   09:00:00   09:00:01   09:00:02
   |---------- chunk X ---------|------ chunk Y -----|
                     ^
           Yêu cầu bắt đầu 09:00
```

Consumer có thể bắt đầu ở chunk X và đọc cả những message từ 08:59:58. Nếu nghiệp vụ cần đúng `eventTime >= 09:00`, phải **lọc thêm bằng timestamp nghiệp vụ ở phía ứng dụng** (và cân nhắc sự kiện đến muộn, lệch đồng hồ).

Trong **Java Stream Client**, tham số `OffsetSpecification.timestamp(long)` là thời gian Unix tính bằng **mili giây**. Trong **AMQP 0-9-1**, có thể truyền một `java.util.Date` vào `x-stream-offset`; biểu diễn POSIX timestamp trên giao thức có độ chính xác một giây. Đừng lẫn giá trị epoch **giây** với **mili giây** khi chuyển giữa API.

## 3. Thực hành với RabbitMQ Stream Java Client

Ví dụ sau giả định RabbitMQ đã bật stream protocol, có một stream tên `orders-stream`, và ứng dụng có dependency `com.rabbitmq:stream-client` tương thích với broker. Kết nối stream protocol mặc định thường dùng cổng **5552** (khác cổng AMQP 0-9-1 là 5672).

### 3.1. Đặt vị trí khi tạo consumer

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;

import java.time.Duration;
import java.time.Instant;

// Stream "orders-stream" đã được tạo từ trước.
Environment environment = Environment.builder()
    .host("localhost")
    .port(5552)
    .build();

// Đổi một dòng sau để thử các chế độ bắt đầu đọc.
OffsetSpecification startAt = OffsetSpecification.first();
// OffsetSpecification startAt = OffsetSpecification.last();
// OffsetSpecification startAt = OffsetSpecification.next();
// OffsetSpecification startAt = OffsetSpecification.offset(5000L);
// OffsetSpecification startAt = OffsetSpecification.timestamp(
//     Instant.now().minus(Duration.ofHours(1)).toEpochMilli());

Consumer consumer = environment.consumerBuilder()
    .stream("orders-stream")
    .offset(startAt)
    .messageHandler((context, message) -> {
        long position = context.offset();
        byte[] body = message.getBodyAsBinary();
        System.out.printf("received offset=%d bytes=%d%n", position, body.length);
        // Thực hiện xử lý nghiệp vụ đồng bộ tại đây.
    })
    .build();

// Giữ tiến trình sống để callback tiếp tục nhận message.
// Khi ứng dụng dừng: consumer.close(); environment.close();
```

Giải thích:

1. `environment.consumerBuilder()` cấu hình consumer của **stream protocol**.
2. `.stream("orders-stream")` xác định nhật ký cần đọc.
3. `.offset(startAt)` chỉ định điểm bắt đầu **lúc đăng ký**, với consumer mới chưa có checkpoint cũ.
4. `context.offset()` cho biết offset thực của message vừa được đưa vào callback; dùng giá trị này cho log, kiểm toán hoặc checkpoint.
5. Consumer tồn tại liên tục và xử lý message trong callback; đóng consumer và environment khi ứng dụng shutdown.

**Thử nghiệm:** chạy lần đầu với `first` để thấy dữ liệu cũ; đổi sang `next`, khởi động lại và quan sát consumer chờ; publish message mới và xác nhận callback bắt đầu được gọi. Sau đó dùng `last` để kiểm chứng rằng kết quả có thể bao gồm nhiều message trong chunk cuối.

### 3.2. Replay từ một giờ trước

```java
long oneHourAgoMillis = Instant.now()
    .minus(Duration.ofHours(1))
    .toEpochMilli();

Consumer replay = environment.consumerBuilder()
    .stream("orders-stream")
    .offset(OffsetSpecification.timestamp(oneHourAgoMillis))
    .messageHandler((context, message) -> {
        // Có thể nhận message thuộc chunk được ghi trước mốc một giờ.
        // Nếu cần lọc chính xác, kiểm tra eventTime trong payload.
        processReplay(message); // hàm nghiệp vụ do ứng dụng tự triển khai
    })
    .build();
```

Đây là điểm khởi đầu để đọc dữ liệu tương đối gần theo thời gian, **không bảo đảm lọc chính xác từng message theo timestamp**. Nếu chạy replay định kỳ, nên xác định mốc thời gian cố định cho mỗi đợt thay vì liên tục dùng `Instant.now()`, giúp kết quả tái lập và dễ kiểm toán.

## 4. Khi khởi động lại: offset chỉ định và checkpoint tương tác thế nào?

Điều quan trọng trong production không chỉ là *bắt đầu từ đâu ở lần đầu*, mà còn là *tiếp tục ở đâu sau khi ứng dụng chết, bị deploy lại hoặc mất kết nối*.

RabbitMQ Stream hỗ trợ **server-side offset tracking**: broker giữ offset được consumer lưu. Với Java Stream Client, ứng dụng phải gán **tên consumer** bằng `.name(...)` để dùng tính năng này.

### 4.1. Automatic tracking

```java
Consumer billingConsumer = environment.consumerBuilder()
    .stream("orders-stream")
    .name("billing-processor-v1")
    .offset(OffsetSpecification.first()) // vị trí khởi đầu khi chưa có checkpoint
    .autoTrackingStrategy()
        .messageCountBeforeStorage(5_000)
        .flushInterval(Duration.ofSeconds(5))
    .builder()
    .messageHandler((context, message) -> {
        applyBillingRule(message); // hoàn tất xử lý trước khi callback trả về
    })
    .build();
```

Trong ví dụ này, client định kỳ lưu tiến độ theo số message hoặc thời gian. Khi consumer tên `billing-processor-v1` kết nối lại, **offset đã lưu trên broker (nếu có) sẽ được ưu tiên hơn `first()` cấu hình ban đầu**. Nhờ đó ứng dụng không phải tự quét toàn bộ stream mỗi lần triển khai.

Client cũng tự động bật tracking khi gán `.name(...)` mà không cấu hình chiến lược; mặc định của Java Stream Client là lưu khoảng mỗi **10.000 message** và kiểm tra flush khoảng **5 giây**. Các con số là giá trị mặc định của client, có thể thay đổi theo phiên bản hoặc cấu hình.

### 4.2. Manual tracking

Khi muốn tự quyết định thời điểm lưu checkpoint, dùng manual tracking:

```java
import java.util.concurrent.atomic.AtomicLong;

AtomicLong processedCount = new AtomicLong();

Consumer batchConsumer = environment.consumerBuilder()
    .stream("orders-stream")
    .name("billing-manual-v1")
    .offset(OffsetSpecification.first())
    .manualTrackingStrategy()
    .builder()
    .messageHandler((context, message) -> {
        applyBillingRule(message); // phải thành công trước khi ghi checkpoint

        // Đếm message thực đã xử lý, không dùng phép chia modulo trên offset.
        if (processedCount.incrementAndGet() % 1_000 == 0) {
            context.storeOffset();
        }
    })
    .build();
```

`context.storeOffset()` yêu cầu lưu offset của message hiện tại. Đây là ví dụ đơn giản cho handler xử lý tuần tự. Với xử lý bất đồng bộ/nhiều luồng, **không** ghi checkpoint vượt quá message chưa hoàn tất: cần quản lý thứ tự hoàn thành và chỉ commit đến đoạn đã xử lý liên tục. Đồng thời phải tính đến việc lưu checkpoint khi dừng có kiểm soát và khi lưu cuối cùng thất bại.

Không nên lưu offset sau *mỗi* message ở hệ thống lưu lượng cao: entry theo dõi offset cũng được ghi vào stream, làm tăng chi phí lưu trữ. Ngược lại, lưu quá thưa làm tăng số message có thể bị xử lý lại sau khi tiến trình gặp sự cố.

### 4.3. Ví dụ sự cố và hệ quả

Giả sử:

- Checkpoint gần nhất được lưu là offset 1000.
- Ứng dụng xử lý thành công thêm các message đến offset 1070.
- Tiến trình gặp sự cố **trước khi lưu checkpoint mới**.
- Lần khởi động sau tiếp tục từ checkpoint phía broker.

Các message từ khoảng 1000 đến 1070 **có thể được giao lại**, tùy cơ chế resume. Đây là lý do dịch vụ cần thiết kế **idempotent**: ví dụ ghi vào bảng `processed_event` theo ID sự kiện duy nhất, dùng khóa duy nhất hoặc upsert, chỉ cập nhật số dư/đơn hàng khi event chưa từng được áp dụng.

Checkpoint là dấu mốc tiến độ, **không phải transaction gắn nguyên tử với cơ sở dữ liệu nghiệp vụ**. Nếu ghi checkpoint trước khi ghi DB thành công, ứng dụng có nguy cơ bỏ qua công việc chưa hoàn tất. Nếu ghi DB thành công nhưng chưa lưu checkpoint, ứng dụng có nguy cơ xử lý trùng. Quy trình xử lý lỗi, idempotency và quan sát tiến độ phải được thiết kế cùng nhau.

### 4.4. Muốn replay từ `first` nhưng consumer cứ tiếp tục giữa stream?

Nguyên nhân thường gặp là consumer dùng **cùng tên** đã từng lưu checkpoint. Khi đó offset lưu trữ có thể ghi đè lựa chọn `first` lúc tạo consumer.

Đối với một tác vụ replay độc lập, đặt **tên consumer riêng** (ví dụ `rebuild-report-2026-11`) hoặc chạy consumer không bật server-side tracking nếu chỉ đọc thử nghiệm. Không tự tiện xóa checkpoint của consumer đang phục vụ production. Các consumer có cùng tên không được broker cưỡng chế duy nhất; chạy hai consumer cùng tên và cùng stream có thể làm checkpoint bị ghi xen kẽ khó dự đoán.

## 5. Đọc qua AMQP 0-9-1 và Spring AMQP

RabbitMQ có thể cho phép đọc stream qua giao diện **AMQP 0-9-1** ngoài stream protocol. Khi đó, chọn vị trí bằng đối số consumer `x-stream-offset`. Với Java AMQP client, ví dụ:

```java
// Giả sử "channel" là com.rabbitmq.client.Channel đã mở
// và "orders-stream" là queue kiểu stream đã khai báo từ trước.
channel.basicQos(100); // AMQP 0-9-1 stream consumer cần QoS/prefetch

channel.basicConsume(
    "orders-stream",
    false, // manual acknowledgement trong AMQP 0-9-1
    java.util.Map.of("x-stream-offset", "first"),
    (consumerTag, delivery) -> {
        // Thực hiện xử lý và xây dựng nhánh lỗi thích hợp trong ứng dụng.
        processOrderBytes(delivery.getBody());
        channel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
    },
    consumerTag -> { }
);
```

Giá trị `x-stream-offset` hỗ trợ `"first"`, `"last"`, `"next"`, offset số, timestamp, và khoảng thời gian như `"1h"`. Ví dụ offset số là `Map.of("x-stream-offset", 5000L)`; theo timestamp là `Map.of("x-stream-offset", new java.util.Date(...))`. Với Spring AMQP, ý tưởng tương tự là cấu hình consumer arguments cho stream queue khi dùng listener tương ứng; API cấu hình cụ thể phụ thuộc phiên bản Spring AMQP và kiểu listener.

Phân biệt hai giao diện để tránh lỗi:

| Khía cạnh | Stream Java Client (cổng stream protocol) | AMQP 0-9-1 / Spring AMQP dùng stream queue |
| --- | --- | --- |
| Đặt vị trí bắt đầu | `.offset(OffsetSpecification.*)` | Consumer argument `x-stream-offset` |
| Hoàn thành xử lý | Tracking offset/tiến độ của consumer | `basicAck` cho delivery theo AMQP |
| Offset tracking tích hợp | Consumer có tên, auto/manual tracking | Không dùng cùng API tracking của native client |
| `last` | Bắt đầu từ chunk cuối | Bắt đầu từ chunk cuối |
| `next` | Đợi message mới | Đợi message mới |

**Không nhầm `deliveryTag` của AMQP với stream offset.** `basicAck` là thao tác của channel AMQP để xác nhận delivery; nó không biến stream thành queue xóa message theo từng ack. Stream vẫn tuân theo chính sách retention.

## 6. Chọn offset theo bài toán thực tế

| Bài toán | Vị trí gợi ý | Cách kiểm soát |
| --- | --- | --- |
| Dịch vụ phân tích vừa xuất hiện và phải xử lý dữ liệu lịch sử | `first` | Xác minh retention đủ dài, idempotent khi chạy lại |
| Dashboard chỉ hiện biến động sau khi người dùng mở trang | `next` | Chấp nhận bỏ qua dữ liệu cũ, ghi nhận thời điểm subscribe |
| Màn hình vừa cần thông tin gần đây vừa theo dõi live | `last` | Chấp nhận nhận lại chunk cuối, lọc nếu cần |
| Khôi phục dịch vụ thanh toán từ checkpoint | Checkpoint đã lưu của **consumer có tên** | Chỉ commit sau khi công việc thành công; chống trùng |
| Sửa lỗi logic báo cáo từ một mốc giờ | `timestamp(t)` | Dùng mốc cố định và lọc timestamp nghiệp vụ ở ứng dụng |
| Tái chạy chọn lọc từ điểm đã xác định | `offset(k)` | Ghi lại stream, offset, phiên bản logic và phạm vi dữ liệu |
| Đọc dữ liệu một giờ gần đây qua AMQP 0-9-1 | `x-stream-offset = "1h"` | Xem đây là khoảng thời gian tương đối, kiểm tra retention |

### 6.1. Quy trình phục hồi có thể kiểm toán

Ví dụ hệ thống tính tồn kho phát hiện lỗi xử lý trong khoảng 09:00–10:00:

1. Xác định **stream/partition**, thời điểm lỗi, chính sách retention và danh sách service bị ảnh hưởng.
2. Tạo job replay riêng, dùng tên consumer riêng và offset timestamp bắt đầu *sớm hơn một chút* so với 09:00 để tránh bỏ lỡ message tại ranh giới chunk.
3. Trong code, lọc theo điều kiện nghiệp vụ, phiên bản sự kiện và khoảng thời gian mong muốn; không lấy timestamp broker làm nguồn thời gian nghiệp vụ duy nhất.
4. Dùng upsert hoặc ID sự kiện để tránh áp dụng cập nhật tồn kho hai lần.
5. Theo dõi tốc độ đọc, lỗi, số lượng sự kiện được áp dụng và thời điểm job đã bắt kịp; lưu checkpoint riêng nếu job kéo dài.
6. Đối soát kết quả với dữ liệu nguồn, sau đó kết thúc job replay. Không thay đổi offset của consumer production khi chưa có kế hoạch vận hành rõ ràng.

### 6.2. Khi consumer đọc không như dự kiến

| Hiện tượng | Khả năng cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Consumer đứng yên dù stream đã có dữ liệu | Đang dùng `next`, không có message mới | Thử publish message mới hoặc chọn `first` khi cần backlog |
| Đặt `first` nhưng vẫn bắt đầu ở giữa | Consumer có tên và broker đã lưu checkpoint | Dùng tên riêng cho replay hoặc kiểm tra cấu hình tracking |
| Chạy `last` nhưng thấy nhiều message cũ | `last` là **chunk cuối** | Dùng `next` nếu chỉ muốn nhận message phát sinh sau khi đăng ký |
| Đặt timestamp 09:00 nhưng thấy 08:59 | Timestamp được chọn theo chunk | Lọc tiếp theo timestamp nghiệp vụ ở consumer |
| Đọc `first` không còn thấy bản tin cũ | Retention đã xóa segment | Kiểm tra chính sách retention, bổ sung lưu trữ/backup bên ngoài |
| Sau restart có bản tin lặp | Checkpoint lưu trễ hoặc DB đã commit trước checkpoint | Xử lý idempotent và theo dõi độ trễ checkpoint |
| Đếm message bằng chênh lệch offset cho kết quả sai | Offset message có thể không liên tục | Dùng bộ đếm message thực nhận/xử lý |

## 7. Những giới hạn phải nhớ khi vận hành

### Retention và khả năng replay

Stream giữ message theo chính sách dung lượng và/hoặc thời gian. Replay `first`, `offset(k)` và `timestamp(t)` chỉ truy cập dữ liệu **còn tồn tại**. Nếu tổ chức cần tái dựng lịch sử trong 90 ngày nhưng stream chỉ giữ 7 ngày, phải bổ sung hệ thống lưu trữ dài hạn hoặc điều chỉnh retention **trước khi** cần replay. Đặt offset sớm không thể khôi phục đoạn đã bị xóa.

### Checkpoint và vị trí đã xử lý thành công

Để giảm rủi ro, ghi checkpoint sau khi hoàn tất tác vụ nghiệp vụ tương ứng. Với handler bất đồng bộ, không nên để thư viện tự hiểu việc *callback đã trả về* là *toàn bộ xử lý nền đã hoàn thành*. Cần quản lý completion, flow control và commit theo thứ tự.

### Super stream

Super stream gồm nhiều stream/partition. **Offset có ý nghĩa bên trong từng partition**, không có một offset toàn cục duy nhất để đại diện cho tất cả partition. Nếu tự lưu checkpoint bên ngoài, khóa checkpoint nên có ít nhất **consumer identity + stream/partition**; khi replay phải chọn vị trí đọc cho từng partition. Các callback của native client cung cấp thông tin stream tương ứng để tránh trộn offset giữa những partition khác nhau.

### Replay và chi phí vận hành

Replay dữ liệu lớn tiêu thụ disk I/O, network, CPU và có thể làm tăng độ trễ consumer khác. Nên định giới hạn tốc độ, quan sát backlog/lag, thống kê message xử lý thành công và giữ tách biệt consumer replay với consumer phục vụ lưu lượng thật.

## 8. Tình huống kiểm chứng kiến thức

**Tình huống A:** Stream đã có 10.000 message và trong 30 giây tới không có producer nào publish. Một consumer mới được cấu hình `next` sẽ nhận gì? **Không nhận message lịch sử** và chờ các message mới. Nếu chuyển sang `last`, nó có thể đọc lại các message của chunk cuối.

**Tình huống B:** Consumer `invoice-v1` đã lưu checkpoint ở offset 800. Bạn đổi code từ `next` sang `first` nhưng giữ `.name("invoice-v1")`. Điều gì xảy ra? **Checkpoint đã lưu có thể được ưu tiên**; để chạy lại lịch sử độc lập, dùng consumer replay với identity khác.

**Tình huống C:** Consumer tự lưu checkpoint mỗi 1.000 message, đã xử lý đến offset 5.900 nhưng checkpoint gần nhất là 5.200. Ứng dụng crash. Dự báo tình huống? Khi tiếp tục từ checkpoint, **một phần message đã xử lý có thể được giao lại**. Thiết kế idempotent là điều cần thiết.

**Tình huống D:** Replay từ 14:00 theo timestamp lại nhận message có `eventTime = 13:59:59`. Đây có phải lỗi chắc chắn của broker? **Không.** Việc chọn theo chunk có thể bắt đầu sớm hơn timestamp yêu cầu; cần kiểm tra sự khác nhau giữa giờ broker tiếp nhận và giờ sự kiện.

## Ghi nhớ

- `first` = đầu **phần dữ liệu còn lưu**; `last` = **chunk cuối**; `next` = **message mới sau khi đăng ký**.
- `offset(k)` xác định vị trí trong **một stream**, không phải số lượng message và không bảo đảm các offset liên tục.
- `timestamp(t)` chọn gần đúng theo **thời điểm broker ghi/nhận message**, không bảo đảm khớp timestamp nghiệp vụ từng message.
- Consumer **có tên** có thể tiếp tục từ checkpoint đã lưu, vì vậy đổi offset cấu hình ban đầu có thể không làm replay như mong đợi.
- Lưu checkpoint giúp phục hồi tiến độ nhưng không thay cho idempotency, giao dịch nghiệp vụ hoặc retention đủ dài.

## Tài liệu tham khảo

- [RabbitMQ — Streams and Superstreams: Consuming, offset và retention](https://www.rabbitmq.com/docs/streams).
- [RabbitMQ Stream Java Client — Specifying an Offset, Tracking the Offset for a Consumer](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/).
- [RabbitMQ Stream Java Client — `OffsetSpecification` API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/com/rabbitmq/stream/OffsetSpecification.html).
