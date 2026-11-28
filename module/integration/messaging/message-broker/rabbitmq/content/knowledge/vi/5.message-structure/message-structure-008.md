# Phiên bản hợp đồng dữ liệu và khả năng tương thích người gửi, người nhận

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **hợp đồng thông điệp** trong hệ thống bất đồng bộ gồm những gì, vì sao JSON hợp lệ chưa chắc là thông điệp hợp lệ về nghiệp vụ.
- Phân biệt **backward compatibility**, **forward compatibility** và **full compatibility** theo chiều **publisher → consumer**.
- Xác định thay đổi nào thường tương thích, thay đổi nào phá vỡ hợp đồng, đặc biệt với trường bắt buộc, tên trường, kiểu dữ liệu, đơn vị đo và ý nghĩa nghiệp vụ.
- Thiết kế **schema version**, quy tắc định tuyến và cách đọc song song nhiều phiên bản cho RabbitMQ Java Client hoặc Spring AMQP.
- Lập kế hoạch triển khai producer/consumer theo thứ tự, kiểm thử ma trận tương thích và xử lý thông điệp không được hỗ trợ mà không tạo vòng lặp retry.

## 1. Vì sao phải quản lý phiên bản message?

Giả sử hệ thống thương mại điện tử dùng RabbitMQ để tích hợp ba dịch vụ:

1. **Order Service** phát sự kiện `order.created` sau khi tạo đơn hàng.
2. **Billing Service** đọc sự kiện để lập chứng từ.
3. **Notification Service** đọc sự kiện để gửi email hoặc thông báo.

Ban đầu, publisher gửi body dạng JSON UTF-8:

```json
{
  "eventId": "evt-1001",
  "orderId": "ord-9001",
  "schemaVersion": 1,
  "totalVnd": 125000
}
```

Billing Service phiên bản đầu tiên đọc `totalVnd` như số tiền nguyên, đơn vị Việt Nam đồng. Sáu tháng sau, hệ thống bắt đầu nhận đơn hàng thanh toán bằng ngoại tệ. Order Service muốn đổi thành:

```json
{
  "eventId": "evt-1001",
  "orderId": "ord-9001",
  "schemaVersion": 2,
  "amountMinor": 125000,
  "currency": "VND"
}
```

Hai JSON đều hợp lệ. RabbitMQ có thể định tuyến cả hai qua exchange và queue như bình thường. Nhưng consumer cũ đọc `totalVnd` sẽ gặp dữ liệu thiếu hoặc diễn giải sai. Nếu consumer tự gán giá trị mặc định 0, hóa đơn thậm chí có thể được lập **sai mà không báo lỗi**.

Vấn đề này không thuộc giao thức AMQP hay broker: **publisher và consumer không còn thống nhất hợp đồng dữ liệu**.

Trong hệ thống tích hợp bất đồng bộ, rủi ro còn lớn hơn vì:

- Các dịch vụ thường triển khai **không cùng lúc**.
- Queue có thể còn message **phiên bản cũ** sau khi producer đã nâng cấp.
- Một sự kiện có thể được đưa tới **nhiều queue** để nhiều nhóm consumer đọc độc lập.
- Message có thể được **retry, redeliver hoặc replay** sau khi code của consumer đã thay đổi.
- Một dịch vụ quay lại phiên bản cũ (*rollback*) có thể phải đọc message do producer mới tạo ra.

Do đó, mỗi loại message cần một **hợp đồng có phiên bản và quy tắc tương thích**.

## 2. Hợp đồng dữ liệu gồm những gì?

Hợp đồng message không chỉ là danh sách trường JSON. Nó định nghĩa cách hai phía hiểu **cấu trúc**, **ý nghĩa** và **vòng đời** của thông điệp.

| Thành phần | Ví dụ | Câu hỏi cần thống nhất |
|---|---|---|
| Tên sự kiện/lệnh | `order.created` | Đây là sự kiện đã xảy ra hay lệnh yêu cầu thực hiện? |
| Kiểu payload | JSON UTF-8 | Byte body được mã hóa và giải mã bằng gì? |
| Phiên bản schema | `schemaVersion: 1` | Phiên bản nào được producer phát và consumer chấp nhận? |
| Trường bắt buộc | `eventId`, `orderId`, `totalVnd` | Trường nào không được thiếu hoặc `null`? |
| Kiểu dữ liệu | `totalVnd` là số nguyên | Có cho phép chuỗi `"125000"` thay số hay không? |
| Ý nghĩa và đơn vị | `totalVnd` là VND | Là tổng trước thuế hay sau thuế? Có dùng đơn vị nhỏ nhất không? |
| Ràng buộc | `totalVnd >= 0` | Miền giá trị hợp lệ là gì? |
| Trường tùy chọn | `note` có thể thiếu | Khi thiếu phải hiểu như thế nào? |
| Định danh và thời gian | `eventId`, `occurredAt` | Phục vụ idempotency, audit, thứ tự theo nghĩa nào? |
| Routing | Exchange `orders.events`, key `order.created` | Consumer nhận từ queue nào, sự kiện nào được route tới đâu? |
| Cách thay đổi | Cho phép thêm field tùy chọn | Khi thay kiểu/đổi nghĩa phải làm gì? |
| Cách xử lý lỗi | Unsupported version → DLQ/nhánh điều tra | Bao lâu retry, khi nào ngừng retry? |

RabbitMQ lưu và chuyển **byte body**, message properties/headers và metadata delivery theo giao thức. Nó **không tự kiểm tra schema JSON, ý nghĩa `totalVnd` hay khả năng tương thích của consumer**. Việc đó thuộc ứng dụng và công cụ kiểm thử/quản lý schema mà các nhóm triển khai.

### Body, properties và routing không phải một thứ

```mermaid
flowchart LR
    P["Publisher\nDTO → JSON UTF-8 byte[]"] --> E{"Exchange\norders.events"}
    E -->|"routing key: order.created"| Q1[("Queue billing")]
    E -->|"routing key: order.created"| Q2[("Queue notification")]
    Q1 --> C1["Billing consumer\nschema V1/V2"]
    Q2 --> C2["Notification consumer\nschema V1/V2"]
```

Một thông điệp AMQP 0-9-1 có thể mang:

```text
Exchange       : orders.events
Routing key    : order.created
Properties     : contentType=application/json
                 contentEncoding=utf-8
                 type=order.created
                 messageId=evt-1001
Headers        : schemaVersion=1
Body (UTF-8)   : {"eventId":"evt-1001", ...}
```

Routing key quyết định đường đi theo exchange/binding; `schemaVersion` cho consumer chọn cách đọc body. **Đặt version vào header không bắt RabbitMQ tự chuyển đổi payload**, cũng không làm consumer cũ hiểu được phiên bản mới.

## 3. Ba kiểu tương thích: xác định rõ ai đọc ai

Thuật ngữ tương thích đôi khi được dùng không nhất quán giữa công cụ hoặc nhóm phát triển. Bài này quy ước rõ:

| Kiểu tương thích | Điều kiện | Câu hỏi minh họa |
|---|---|---|
| **Backward compatible (reader mới đọc dữ liệu cũ)** | **Consumer mới** hiểu message do **publisher cũ** phát | Consumer V2 có đọc được payload V1 đang nằm trong queue? |
| **Forward compatible (reader cũ đọc dữ liệu mới)** | **Consumer cũ** hiểu message do **publisher mới** phát | Consumer V1 có xử lý đúng payload V2 không? |
| **Full compatible** | Cả hai chiều trên đều đúng | Consumer V1 và V2 đều đọc đúng message V1 và V2? |

Đây là cách mô tả theo **chiều reader/writer** thường gặp trong hệ sinh thái quản lý schema. Khi trao đổi giữa các nhóm, nên ghi cụ thể “consumer V1 đọc payload V2” thay vì chỉ nói “có backward compatibility” mà không nói góc nhìn.

### 3.1. Ma trận tương thích

| Publisher → Consumer | Consumer V1 | Consumer V2 |
|---|---|---|
| **Publisher V1** | Trường hợp gốc, phải hoạt động | Kiểm tra **backward** |
| **Publisher V2** | Kiểm tra **forward** | Trường hợp mới, phải hoạt động |

**Hai ô chéo là nơi thường phát sinh lỗi khi nâng cấp lệch phiên bản.** Một phép kiểm thử producer V2 + consumer V2 đi qua thành công không chứng minh quá trình triển khai an toàn cho production.

### 3.2. Tương thích cấu trúc khác tương thích ngữ nghĩa

Ví dụ một consumer cũ bỏ qua trường lạ `currency` nên có thể parse JSON V2. Điều đó **chưa đủ** nếu nó vẫn mặc định mọi đơn hàng dùng VND. Khi publisher bắt đầu gửi `currency=USD`, consumer cũ có thể tính sai, dù parser không báo lỗi.

Tương thích phải được đánh giá đồng thời ở ba tầng:

1. **Wire/codec:** Byte có được giải mã đúng charset/JSON/Protobuf không?
2. **Schema:** Tên trường, kiểu, bắt buộc/tùy chọn và version có đọc được không?
3. **Semantics:** Consumer có **hiểu và thực thi đúng ý nghĩa nghiệp vụ** không?

Hợp đồng chỉ an toàn nếu cả ba tầng phù hợp.

## 4. Những thay đổi nào có thể tương thích?

Các nhận định dưới đây giả định JSON với consumer **có chủ đích** hỗ trợ bỏ qua trường chưa biết và xử lý trường tùy chọn. Nếu consumer parse nghiêm ngặt hoặc validate version bằng so sánh bằng tuyệt đối, kết quả có thể khác.

| Thay đổi payload | Khả năng tương thích | Điều kiện/rủi ro |
|---|---|---|
| Thêm trường **tùy chọn**, có ý nghĩa mặc định rõ | Thường tương thích hai chiều | Consumer cũ bỏ qua trường mới; consumer mới xử lý được khi trường thiếu |
| Thêm trường **bắt buộc** | Thường phá vỡ việc reader mới đọc dữ liệu cũ | Payload cũ không có giá trị bắt buộc, trừ khi có default được quy định |
| Xóa trường đã được consumer dùng | Thường phá vỡ consumer cũ | Consumer cũ vẫn đòi trường đó |
| Đổi tên `orderId` → `id` | Thường phá vỡ | Cần alias/chuyển đổi có kế hoạch hoặc phiên bản mới |
| Đổi kiểu `long` → `String` | Có nguy cơ phá vỡ | Parser cũ có thể từ chối hoặc chuyển đổi không mong muốn |
| Thay `totalVnd` bằng `amountMinor` + `currency` | Phá vỡ hợp đồng cũ nếu không giữ tương thích | Đổi cả cấu trúc lẫn ý nghĩa/đơn vị |
| Đổi đơn vị VND → đồng/cents tùy currency mà giữ tên cũ | **Phá vỡ về ngữ nghĩa** | Có thể âm thầm tạo sai số liệu |
| Thêm giá trị mới vào enum `status` | Tùy consumer | Consumer cũ có thể không biết giá trị mới |
| Thay ý nghĩa của sự kiện `order.created` | Có thể phá vỡ nghiêm trọng | Dù cấu trúc JSON không đổi |
| Thêm header mới | Thường tương thích nếu không làm thay đổi xử lý | Consumer cũ có thể bỏ qua, nhưng cần kiểm tra |
| Đổi routing key hoặc tên exchange | Có thể phá vỡ định tuyến | Message không còn đến queue đang binding theo tên cũ |

### 4.1. Thêm trường tùy chọn: khi nào thực sự an toàn?

Giả sử chỉ thêm `note` cho đơn hàng:

**Schema gốc:**

```json
{
  "eventId": "evt-1001",
  "orderId": "ord-9001",
  "schemaVersion": 1,
  "totalVnd": 125000
}
```

**Dữ liệu mới vẫn theo hợp đồng V1, với trường tùy chọn:**

```json
{
  "eventId": "evt-1002",
  "orderId": "ord-9002",
  "schemaVersion": 1,
  "totalVnd": 99000,
  "note": "Giao giờ hành chính"
}
```

Nếu hợp đồng V1 **cho phép mở rộng trường tùy chọn** và consumer cũ bỏ qua thuộc tính lạ, consumer cũ vẫn xử lý được. Consumer mới phải chịu được trường hợp `note` vắng mặt.

Tuy nhiên, một consumer Java dùng Jackson mặc định có thể **ném lỗi khi gặp thuộc tính chưa biết**, tùy cấu hình `ObjectMapper` và framework. Cũng có hệ thống từ chối mọi message có `schemaVersion` không đúng bằng version đã khai báo, nên ngay cả thay đổi có vẻ nhỏ cũng cần hợp đồng và test xác nhận.

### 4.2. Trường mặc định phải có ý nghĩa nghiệp vụ

Thêm `currency` với giá trị mặc định `"VND"` chỉ an toàn nếu **mọi message cũ thật sự là VND**, và publisher chưa phát các loại tiền mà consumer cũ không thể hiểu. Gán mặc định `"VND"` cho message mới có `USD` bị consumer cũ bỏ qua là lỗi nghiệp vụ.

Đừng dùng default chỉ để parser ngừng báo lỗi nếu default làm sai nội dung. Khi ý nghĩa thay đổi, hãy dùng hợp đồng mới và kế hoạch chuyển đổi rõ ràng.

## 5. Chiến lược quản lý phiên bản

Không có một vị trí đặt version nào luôn tốt nhất. Điều quan trọng là định nghĩa **một nguồn sự thật, phạm vi thay đổi và quy tắc kiểm tra**.

### 5.1. Đặt version ở đâu?

| Phương án | Ví dụ | Ưu điểm | Điểm cần cân nhắc |
|---|---|---|---|
| Trong body | `"schemaVersion": 2` | Quan sát độc lập với transport; thuận tiện khi lưu/replay body | Consumer phải đọc/parse một phần body để chọn schema |
| Trong AMQP header | `headers["schemaVersion"]=2` | Đọc version trước khi parse body | Header vẫn là dữ liệu do publisher cung cấp; không tự bảo đảm đúng với body |
| Trong event type/routing key | `order.created.v2` | Có thể dùng binding phân luồng theo version | Tăng topology, consumer phải đăng ký đúng route |
| Trong schema identifier | `schemaId=...` | Trỏ tới schema được quản lý tập trung | Cần registry và chính sách tương thích |

Một thiết kế có thể dùng **body + header**, nhưng phải kiểm tra chúng khớp. Ví dụ header nói V1 trong khi body mang cấu trúc V2 thì không nên âm thầm chọn một trong hai.

**Đề xuất trong bài lab:** mỗi event có `eventId` và `schemaVersion` trong body; property `contentType=application/json`, `messageId`, header `schemaVersion`, cùng quy tắc kiểm tra nhất quán. Khi có thay đổi phá vỡ, dùng version major rõ ràng (V2) và nếu cần thì route `order.created.v2`.

### 5.2. Phân biệt phiên bản schema và phiên bản ứng dụng

- **Schema version:** phiên bản định dạng/ý nghĩa mà consumer phải hiểu.
- **Application version:** phiên bản deploy của dịch vụ, ví dụ `order-service 2.6.1`.
- **Event revision:** thay đổi mở rộng tương thích trong một hợp đồng; có thể được ghi trong registry mà không bắt buộc đổi major.
- **Broker/RabbitMQ version:** phiên bản phần mềm broker, độc lập với schema nghiệp vụ.

Một Order Service bản 2.6 vẫn có thể phát schema V1 để giữ tương thích với consumer chưa nâng cấp. Không gán `schemaVersion=2` chỉ vì bạn vừa tăng version của ứng dụng lên 2.

### 5.3. Quy ước đặt tên

Ví dụ:

```text
Exchange       : orders.events
Routing key V1 : order.created.v1
Routing key V2 : order.created.v2
Content-Type   : application/json
Body           : {"schemaVersion": 1 hoặc 2, ...}
Message ID     : eventId ổn định cho cùng sự kiện nghiệp vụ
```

Có thể chọn giữ routing key `order.created` qua các thay đổi tương thích; với thay đổi phá vỡ, tách `order.created.v2` để hệ thống cũ không vô tình nhận payload mà nó không hiểu. Khi chọn chiến lược này, phải đồng bộ exchange/binding với producer và consumer: routing key mới **không tự động** vào queue cũ.

## 6. Ví dụ nâng cấp từ V1 sang V2

### 6.1. Schema V1: tất cả giá trị tiền đều là VND

```json
{
  "eventId": "evt-1001",
  "eventType": "order.created.v1",
  "schemaVersion": 1,
  "orderId": "ord-9001",
  "totalVnd": 125000,
  "occurredAt": "2026-11-28T03:00:00Z"
}
```

Quy ước:

- `eventId` định danh một lần sự kiện nghiệp vụ được phát, dùng cho idempotency.
- `orderId` định danh đơn hàng, không đồng nghĩa với `eventId`.
- `totalVnd` là số nguyên với đơn vị VND.
- `occurredAt` là thời điểm sự kiện xảy ra theo ISO 8601 UTC.

### 6.2. Schema V2: hỗ trợ tiền tệ

```json
{
  "eventId": "evt-1001",
  "eventType": "order.created.v2",
  "schemaVersion": 2,
  "orderId": "ord-9001",
  "amountMinor": 125000,
  "currency": "VND",
  "occurredAt": "2026-11-28T03:00:00Z"
}
```

Ở V2, `amountMinor` biểu diễn **đơn vị nhỏ nhất** của đơn vị tiền tệ (ví dụ VND không có phần thập phân thông dụng; USD thường dùng cent). Cần có quy tắc áp dụng theo ISO 4217 và hợp đồng nghiệp vụ; không suy luận mọi currency đều có cùng số chữ số thập phân.

**Đây là thay đổi phá vỡ:** consumer V1 cần `totalVnd`, không tự hiểu `amountMinor` + `currency`. Với một số loại tiền, không thể quy đổi ý nghĩa mà không có tỷ giá và thời điểm quy đổi. Cách xử lý an toàn là triển khai consumer hiểu V2 trước khi phát V2 tới queue của nó, hoặc tách định tuyến theo version.

### 6.3. Sơ đồ quá trình chuyển đổi

```mermaid
flowchart LR
    P["Order Service"] --> E{"orders.events"}
    E -->|"order.created.v1"| Q1[("Queue: billing.v1")]
    E -->|"order.created.v2"| Q2[("Queue: billing.v2")]
    Q1 --> C1["Consumer cũ: chỉ hiểu V1"]
    Q2 --> C2["Consumer mới: hiểu V1/V2 hoặc chỉ V2"]
```

Sơ đồ thể hiện phương án **hai luồng riêng** trong giai đoạn di chuyển. Không phải mọi hệ thống cần đồng thời hai queue. Nếu chỉ một nhóm consumer đã hỗ trợ cả V1 và V2, có thể dùng một queue với hai binding, miễn consumer thật sự có thể đọc cả hai phiên bản và việc xử lý trùng được kiểm soát.

**Không nên phát V1 và V2 đồng thời vào cùng queue của một tác vụ không idempotent** rồi hy vọng consumer sẽ chỉ xử lý một lần. Nếu bắt buộc dual-publish cho một sự kiện nghiệp vụ, các phiên bản phải có định danh tương quan thống nhất và consumer/nhóm đích cần quy tắc loại trùng, chọn phiên bản hoặc tách trách nhiệm rõ ràng.

## 7. Java và Spring AMQP: giải mã đúng theo version

Spring AMQP có thể chuyển đổi đối tượng bằng `MessageConverter`, nhưng không thể tự phát hiện và sửa mọi thay đổi schema. Để minh họa, ví dụ dưới nhận body dưới dạng `byte[]`, kiểm tra header/body version rồi ánh xạ sang DTO tương ứng.

**Giả định môi trường:** Java 17+, Spring Boot với `spring-boot-starter-amqp` và Jackson Databind; bean `ObjectMapper` có sẵn hoặc được ứng dụng cấu hình; exchange/queue/binding đã khai báo. Các class/record dưới đây nằm trong package ứng dụng Java phù hợp.

### 7.1. Định nghĩa DTO cho hai phiên bản

```java
record OrderCreatedV1(
        String eventId,
        String eventType,
        String orderId,
        int schemaVersion,
        long totalVnd,
        String occurredAt
) {}

record OrderCreatedV2(
        String eventId,
        String eventType,
        String orderId,
        int schemaVersion,
        long amountMinor,
        String currency,
        String occurredAt
) {}
```

Chúng là hai DTO riêng để code phải xử lý version **có chủ đích**. Với schema phá vỡ, không nên cố ép mọi biến thể vào một DTO với nhiều field tùy ý rồi suy luận giá trị thiếu là an toàn.

### 7.2. Publisher đưa version vào body và header

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class VersionedOrderPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper mapper;

    VersionedOrderPublisher(RabbitTemplate rabbitTemplate,
                            ObjectMapper mapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.mapper = mapper;
    }

    void publishV1(OrderCreatedV1 event)
            throws JsonProcessingException {
        if (event.schemaVersion() != 1
                || !"order.created.v1".equals(event.eventType())) {
            throw new IllegalArgumentException("Expected schema V1");
        }
        send("order.created.v1", 1, event.eventId(), event);
    }

    void publishV2(OrderCreatedV2 event)
            throws JsonProcessingException {
        if (event.schemaVersion() != 2
                || !"order.created.v2".equals(event.eventType())) {
            throw new IllegalArgumentException("Expected schema V2");
        }
        send("order.created.v2", 2, event.eventId(), event);
    }

    private void send(String routingKey, int version, String eventId,
                      Object event) throws JsonProcessingException {
        byte[] body = mapper.writeValueAsBytes(event);

        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding("utf-8");
        props.setMessageId(eventId);
        props.setType(routingKey);
        props.setHeader("schemaVersion", version);

        rabbitTemplate.send(
                "orders.events", routingKey, new Message(body, props));
    }
}
```

Với `RabbitTemplate.send(...)`, ứng dụng đã serialize JSON thành byte và tạo `MessageProperties`. Nếu dùng `convertAndSend(...)` với object, cần cấu hình converter và type mapping phù hợp; việc thay API không xóa yêu cầu quản lý schema version.

Ví dụ **chưa cấu hình publisher confirms và xử lý unroutable**. Ở hệ thống thực, cần bật confirms, xử lý return khi bắt buộc, đặt timeout và giải quyết trạng thái publish chưa rõ kết quả. `messageId` hỗ trợ truy vết và chống trùng nếu ứng dụng triển khai, còn RabbitMQ không tự deduplicate mọi message chỉ vì ID giống nhau.

### 7.3. Consumer mới có thể đọc cả V1 và V2

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class VersionedOrderConsumer {
    private final ObjectMapper mapper;

    VersionedOrderConsumer(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @RabbitListener(queues = "billing.orders")
    public void consume(Message message) throws Exception {
        MessageProperties props = message.getMessageProperties();
        if (!"application/json".equals(props.getContentType())
                || !"utf-8".equalsIgnoreCase(props.getContentEncoding())) {
            throw new IllegalArgumentException("Unsupported content format");
        }

        Object headerVersion = props.getHeaders().get("schemaVersion");
        if (!(headerVersion instanceof Number)) {
            throw new IllegalArgumentException("Missing schemaVersion header");
        }
        int version = ((Number) headerVersion).intValue();
        if (!("order.created.v" + version).equals(props.getType())) {
            throw new IllegalArgumentException("Unexpected event type");
        }

        JsonNode json = mapper.readTree(message.getBody());
        if (json == null || !json.isObject()
                || json.path("schemaVersion").asInt(-1) != version) {
            throw new IllegalArgumentException("Schema version mismatch");
        }

        switch (version) {
            case 1 -> {
                OrderCreatedV1 oldEvent =
                        mapper.treeToValue(json, OrderCreatedV1.class);
                requireId(oldEvent.eventId(), oldEvent.orderId());
                if (!"order.created.v1".equals(oldEvent.eventType())
                        || oldEvent.occurredAt() == null
                        || oldEvent.occurredAt().isBlank()
                        || oldEvent.totalVnd() < 0) {
                    throw new IllegalArgumentException("Invalid totalVnd");
                }
                // Hợp đồng V1 quy định đơn vị là VND.
                process(oldEvent.eventId(), oldEvent.orderId(),
                        oldEvent.totalVnd(), "VND");
            }
            case 2 -> {
                OrderCreatedV2 newEvent =
                        mapper.treeToValue(json, OrderCreatedV2.class);
                requireId(newEvent.eventId(), newEvent.orderId());
                if (!"order.created.v2".equals(newEvent.eventType())
                        || newEvent.occurredAt() == null
                        || newEvent.occurredAt().isBlank()
                        || newEvent.amountMinor() < 0
                        || newEvent.currency() == null
                        || newEvent.currency().isBlank()) {
                    throw new IllegalArgumentException("Invalid amount/currency");
                }
                process(newEvent.eventId(), newEvent.orderId(),
                        newEvent.amountMinor(), newEvent.currency());
            }
            default ->
                throw new IllegalArgumentException(
                        "Unsupported schema version: " + version);
        }
    }

    private void requireId(String eventId, String orderId) {
        if (eventId == null || eventId.isBlank()
                || orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing identifiers");
        }
    }

    private void process(String eventId, String orderId,
                         long amountMinor, String currency) {
        // Demo: xử lý đồng nhất, chưa triển khai database/idempotency.
        System.out.printf("event=%s order=%s amount=%d %s%n",
                eventId, orderId, amountMinor, currency);
    }
}
```

**Những điểm quan trọng của ví dụ:**

- Consumer đọc `schemaVersion` cả từ header và body, từ chối message nếu hai nơi mâu thuẫn.
- DTO V1 và V2 được parse **theo đúng version**, tránh diễn giải thiếu trường thành giá trị mặc định sai.
- Khi nhận V1, consumer mới chuyển đổi sang dạng nội bộ chuẩn hóa với currency `VND` vì hợp đồng V1 bảo đảm điều đó.
- Khi nhận V2, consumer kiểm tra thêm `currency` và `amountMinor`.
- `process(...)` chỉ là minh họa. Ứng dụng thực tế cần kiểm tra currency được hỗ trợ, quy tắc đơn vị, giới hạn số và lưu trạng thái chống trùng.
- Việc ném exception để báo version không hỗ trợ phải gắn với **chính sách xử lý lỗi của listener container**. Nếu để requeue ngay vô hạn, một message không thể parse có thể gây vòng lặp mãi.

**Lưu ý về Jackson:** mặc định/cấu hình xử lý trường chưa biết thay đổi tùy cách tạo `ObjectMapper` và framework. Với message có version rõ ràng, consumer nên **kiểm tra version trước**, rồi parse DTO theo đúng quy tắc. Nếu cần bỏ qua field mới để duy trì tương thích, cấu hình có chủ đích (ví dụ `@JsonIgnoreProperties(ignoreUnknown = true)` trên DTO được phép mở rộng), kèm contract test để tránh vô tình bỏ qua field mang ý nghĩa quan trọng.

### 7.4. Thông điệp V2 không tự chạy được trên consumer V1

Giả sử Billing Service cũ chỉ có:

```java
OrderCreatedV1 event =
        mapper.readValue(message.getBody(), OrderCreatedV1.class);
// Dùng event.totalVnd() để lập hóa đơn.
```

Nếu đưa thẳng payload V2 đến consumer này, có thể gặp lỗi parse do field lạ, hoặc `totalVnd` nhận giá trị mặc định 0 nếu parse được nhưng không validate đầy đủ. **Một bản tin “đọc được” mà tính sai tiền nguy hiểm hơn lỗi parse rõ ràng.**

Vì vậy, khi thay đổi phá vỡ, cần triển khai consumer mới, chọn queue/binding thích hợp hoặc dùng giai đoạn tương thích chuyển đổi có kiểm soát trước khi producer bắt đầu phát V2.

## 8. Triển khai không đồng thời: nâng cấp theo thứ tự nào?

### 8.1. Trường hợp reader mới tương thích với dữ liệu cũ

Đối với một queue đang chứa V1 và cần chuyển dần sang V2:

1. **Chuẩn bị hợp đồng V2:** xác định trường/đơn vị mới, tạo schema và phép ánh xạ V1 → dạng nội bộ.
2. **Nâng cấp consumer trước:** triển khai phiên bản có thể xử lý cả V1 và V2; kiểm tra với dữ liệu V1 đang lưu trong queue.
3. **Kiểm tra tất cả consumer liên quan:** mỗi queue, mỗi nhóm nghiệp vụ có thể có bản deploy và tiến độ riêng.
4. **Chuyển producer sang V2:** chỉ khi tất cả nhóm sẽ nhận V2 đã sẵn sàng; bật routing phù hợp nếu dùng key mới.
5. **Theo dõi:** tỷ lệ message theo version, schema errors, consumer redelivery, backlog, DLQ.
6. **Ngừng hỗ trợ V1 có kế hoạch:** chỉ khi producer cũ đã ngừng và backlog/retry/replay V1 được xử lý hoặc có chính sách rõ ràng.

```mermaid
flowchart TD
    A["1. Định nghĩa & kiểm thử V2"] --> B["2. Consumer mới đọc V1 + V2"]
    B --> C["3. Kiểm tra các nhóm consumer/queue"]
    C --> D["4. Producer bắt đầu phát V2"]
    D --> E["5. Theo dõi version, retry, DLQ"]
    E --> F["6. Ngừng V1 sau cửa sổ tương thích"]
```

Đây là chiến lược **consumer-first** khi consumer mới vẫn đọc được message cũ. Không nên nâng publisher trước rồi chờ consumer cập nhật nếu thay đổi V2 làm consumer cũ mất khả năng đọc.

### 8.2. Tách route khi phải chạy V1 và V2 song song

Nếu Billing V1 chưa thể nâng cấp nhưng Analytics đã dùng V2, có thể duy trì **hai hợp đồng độc lập** và định tuyến đến queue phù hợp:

```text
Exchange: orders.events (topic hoặc direct)
  routing: order.created.v1 → queue billing.v1
  routing: order.created.v2 → queue analytics.v2
```

Các queue phải được khai báo và binding đúng; producer và consumer cần thống nhất luồng. Nếu một producer phát cả V1 lẫn V2 cho **cùng một sự kiện nghiệp vụ**, hãy xác định nhóm nào tiêu thụ bản nào và cách tránh tạo hai hóa đơn, hai email hoặc hai hành động thanh toán.

Không xóa route V1 chỉ vì không còn producer V1 trong vài phút: message cũ có thể còn trong queue, DLQ, công cụ retry hoặc nguồn replay. Cần xác định **cửa sổ lưu giữ và khả năng phát lại** trước khi loại bỏ code V1.

### 8.3. Rollback cũng là một hướng tương thích cần thử

Nếu producer đã phát V2 và consumer mới cần rollback về code V1, queue có thể chứa thông điệp V2. Đưa consumer V1 trở lại ngay có thể làm hỏng xử lý.

Trước khi triển khai, hãy quy định:

- Khi rollback consumer, hệ thống có xử lý an toàn được message mới nhất còn tồn tại không?
- Có phải dừng producer V2 trước khi rollback không?
- Có đường xử lý message V2 qua bộ chuyển đổi được kiểm soát không?
- Có cần giữ cả hai version consumer hoạt động trong một giai đoạn không?

Rollback là **bài toán đọc lại dữ liệu mới bằng code cũ**, không chỉ là thao tác đổi phiên bản container.

## 9. Kiểm thử hợp đồng giữa publisher và consumer

Một bài kiểm thử “publisher gửi được, broker nhận được” chưa đủ để chứng minh tích hợp đúng. Cần kiểm thử **payload mẫu và hành vi nghiệp vụ** theo các phiên bản.

### 9.1. Ma trận test tối thiểu

| Test | Publisher | Consumer | Kết quả mong đợi |
|---|---|---|---|
| T1 | V1 | V1 | Xử lý đúng dữ liệu gốc |
| T2 | V1 | V2 | Consumer mới hiểu dữ liệu cũ |
| T3 | V2 | V2 | Xử lý đúng trường và nghĩa mới |
| T4 | V2 | V1 | **Từ chối có kiểm soát hoặc tương thích có chứng minh**; không âm thầm tạo kết quả sai |
| T5 | V2 với `schemaVersion=99` | V2 | Không xử lý như version đã biết; gửi nhánh lỗi phù hợp |
| T6 | Header V1, body V2 | V2 | Phát hiện metadata mâu thuẫn |
| T7 | JSON thiếu `orderId` | V1/V2 | Validation thất bại, có dấu vết |
| T8 | Body không phải JSON nhưng content type là JSON | V1/V2 | Phát hiện lỗi codec; không retry vô hạn |
| T9 | Một `eventId` bị redeliver | V1/V2 | Không tạo thêm tác dụng phụ nếu đã xử lý |
| T10 | Consumer rollback sau khi producer đổi version | V1 | Được bảo vệ bằng kế hoạch chuyển đổi/định tuyến, không tính sai |

Nên lưu các payload mẫu này thành **golden messages** trong bộ kiểm thử hợp đồng. Khi publisher đổi schema, chạy lại test với tất cả consumer còn được hỗ trợ; khi consumer đổi logic, chạy với cả message cũ còn trong retention.

### 9.2. Kiểm thử với JSON Schema hoặc schema registry

JSON Schema có thể biểu diễn các ràng buộc như:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["eventId", "orderId", "schemaVersion", "totalVnd"],
  "properties": {
    "eventId": {"type": "string", "minLength": 1},
    "orderId": {"type": "string", "minLength": 1},
    "schemaVersion": {"const": 1},
    "totalVnd": {"type": "integer", "minimum": 0},
    "note": {"type": "string"}
  },
  "additionalProperties": true
}
```

Ví dụ `additionalProperties: true` cho phép mở rộng trường tùy chọn. Nó **không bảo đảm** mọi consumer thực tế sẽ bỏ qua trường lạ. Nếu dùng `additionalProperties: false`, validator sẽ chặn các trường chưa khai báo, nên việc bổ sung field có thể yêu cầu nâng schema/consumer tương ứng.

Schema registry hoặc công cụ quản lý hợp đồng có thể giúp lưu phiên bản và kiểm tra mức độ tương thích của cấu trúc, nhất là với Avro/Protobuf. Tuy nhiên, công cụ **không tự hiểu** trường `amountMinor` có đúng ý nghĩa tiền tệ hay một consumer cũ có vô tình lập hóa đơn sai. Những quy tắc ngữ nghĩa cần kiểm thử nghiệp vụ riêng.

### 9.3. Test cả luồng RabbitMQ, không chỉ DTO

Các trường hợp cần kiểm tra khi kết nối tới broker lab:

- Exchange/binding có đưa đúng version đến đúng queue không?
- Consumer có đọc đúng `contentType`, `contentEncoding`, `schemaVersion` và `messageId` không?
- Với phiên bản lỗi, listener ack/reject/requeue thế nào? DLX/DLQ có được cấu hình không?
- Khi consumer V2 khởi động sau nhiều giờ ngừng hoạt động, nó có xử lý được message V1 còn trong queue không?
- Khi message bị redeliver sau mất connection, ứng dụng có xử lý trùng hay không?
- Khi tăng tải, các nhánh xử lý V1/V2 có làm queue tích lũy backlog khác nhau không?

Đặt một tên test dễ đọc, ví dụ `shouldReadLegacyOrderCreatedV1AfterConsumerUpgrade`, giúp người bảo trì thấy rõ **hành vi tương thích cần giữ**.

## 10. Lỗi version là lỗi vĩnh viễn hay tạm thời?

Hệ thống RabbitMQ thường có retry và dead-letter để xử lý sự cố. Nhưng **không phải lỗi nào cũng có ích khi retry**.

| Lỗi | Có nên retry nguyên message ngay? | Cách xử lý gợi ý |
|---|---|---|
| Database tạm thời mất kết nối | Có thể, với giới hạn/backoff | Retry có khoảng nghỉ |
| API ngoài timeout | Có thể, nếu tác vụ idempotent | Retry có giới hạn và giám sát |
| Schema version không được consumer hỗ trợ | **Thường không** | Gửi DLQ/nhánh điều tra; cập nhật consumer hoặc chuyển đổi hợp đồng |
| JSON sai cú pháp | **Thường không** | Reject/dead-letter, truy vết publisher |
| Thiếu trường bắt buộc | **Thường không** | Reject/điều tra hoặc logic tương thích có kiểm soát |
| Header và body báo version khác nhau | **Thường không** | Reject/điều tra dữ liệu không nhất quán |
| Consumer đã commit nghiệp vụ nhưng mất ack | Có thể phát lại | Chống trùng theo `eventId` |

**Dead-letter không tự xảy ra chỉ vì listener ném lỗi.** RabbitMQ/Spring AMQP cần chính sách acknowledgement, reject/requeue và dead-letter exchange/queue phù hợp. `basicReject(requeue=false)` chỉ chuyển message đến DLX khi queue có cấu hình DLX; nếu không có, message có thể bị loại.

Tránh vòng lặp: message V99 đến consumer chỉ hiểu V1/V2, bị requeue ngay, nhận lại, tiếp tục lỗi… Trong khi không đổi code, retry 1.000 lần cũng không giúp V99 được hiểu. Nên gắn thông tin hỗ trợ điều tra như `messageId`, `schemaVersion`, `eventType`, tên queue và nguyên nhân; không log body có dữ liệu nhạy cảm một cách tùy tiện.

### 10.1. Khả năng gửi lặp và tính nhất quán nghiệp vụ

Publisher confirm, consumer acknowledgement và schema version giải quyết **những câu hỏi khác nhau**:

- **Publisher confirm:** broker đã xác nhận thao tác publish ở ranh giới tương ứng hay chưa.
- **Consumer acknowledgement:** broker đã nhận xác nhận delivery từ consumer hay chưa.
- **Schema version:** message cần được giải mã và hiểu theo hợp đồng nào.
- **Idempotency:** nếu cùng sự kiện được xử lý lần nữa, có tạo tác dụng phụ trùng hay không.

Ví dụ consumer ghi hóa đơn thành công rồi mất kết nối trước khi ack. Message có thể được redeliver khi connection/consumer khác tiếp tục nhận. Dù cả hai lần đều đọc đúng V2, hệ thống vẫn cần khóa chống trùng dựa trên `eventId` hoặc khóa nghiệp vụ.

Nếu publisher cập nhật database rồi phát message trong hai thao tác không nguyên tử, sự kiện có thể thiếu hoặc không khớp dữ liệu. **Transactional outbox** là một mẫu thiết kế hữu ích khi cần đảm bảo tiến trình phát event phù hợp với commit dữ liệu.

## 11. Quan sát và vận hành quá trình chuyển version

Trước và sau khi đưa hợp đồng mới vào sử dụng, nên theo dõi:

- Số message theo `eventType` và `schemaVersion` qua các publisher/queue/consumer.
- Tỷ lệ deserialize/schema validation errors, đặc biệt phiên bản không hỗ trợ.
- Số message đi DLQ theo loại lỗi và version.
- Queue depth, ready/unacked, consumer lag tương ứng mô hình queue/stream.
- Tỷ lệ redelivery, retry và độ trễ từ lúc publish tới khi xử lý thành công.
- Các phiên bản ứng dụng hiện đang phát/đọc V1 và V2, kể cả bản còn hoạt động trong batch job hoặc hệ thống đối tác.

**Thời điểm gỡ hỗ trợ V1** không nên dựa đơn thuần vào việc “producer mới triển khai xong”. Cần tính thời gian giữ message, retry delay, DLQ reprocessing, backup/replay nếu có và khả năng rollback. Một message V1 có thể xuất hiện nhiều ngày sau lần publish cuối cùng.

Khi dùng RabbitMQ cluster/quorum queue, bản thân tính bền vững của queue và sự thay đổi schema là hai lớp thiết kế khác nhau. Quorum queue có thể giúp chịu một số lỗi node, nhưng **không chuyển đổi V1 thành V2** hay làm consumer cũ hiểu dữ liệu mới. Cấu hình kết nối, heartbeat, giới hạn tải và phân quyền vẫn phải được vận hành riêng.

## 12. Bài tập thực hành

### Bài 1 — Phân loại mức độ tương thích

Với hợp đồng V1 có `eventId`, `orderId` và `totalVnd`, hãy phân loại các thay đổi:

1. Thêm `note` tùy chọn; nếu thiếu thì hiểu là không có ghi chú.
2. Xóa `orderId` vì “đã có eventId”.
3. Đổi `totalVnd` từ số nguyên thành chuỗi.
4. Giữ tên `totalVnd` nhưng chuyển ý nghĩa sang cent.
5. Thêm enum trạng thái mới `REFUNDED` khi consumer cũ chỉ hiểu `NEW`, `PAID`.

**Gợi ý:** (1) có thể tương thích với điều kiện cụ thể; (2)–(4) thường phá vỡ; (5) phụ thuộc chính sách xử lý enum không biết trước, không được mặc nhiên coi an toàn.

### Bài 2 — Xây dựng ma trận triển khai

Có Order Service V1/V2 và Billing Service V1/V2. Hãy lập bảng bốn cặp và nêu cặp nào an toàn khi V2 thay `totalVnd` bằng `amountMinor + currency`. Đề xuất thứ tự triển khai để Billing V2 nhận được thông điệp V1 còn tồn trong queue.

**Gợi ý:** cần consumer V2 đọc được V1; publisher V2 đến consumer V1 không an toàn nếu không có chuyển đổi hoặc route cách ly.

### Bài 3 — Kiểm thử xử lý thông điệp không hỗ trợ

Thử phát body chứa `schemaVersion=99`, header `schemaVersion=99` và metadata `contentType=application/json`. Sau đó thử trường hợp header là V1, body là V2.

**Kết quả kỳ vọng:** consumer từ chối có kiểm soát, ghi nhận nguyên nhân, áp dụng chính sách DLQ/reject phù hợp thay vì xử lý âm thầm hoặc requeue vô hạn.

### Bài 4 — Thiết kế thêm currency

Hệ thống V1 chỉ có VND nhưng V2 cần VND và USD. Hãy viết hợp đồng cho `amountMinor`, `currency` và quy tắc đơn vị, rồi giải thích vì sao không thể cho consumer cũ tính tiền USD dựa trên giá trị mặc định VND.

**Gợi ý:** phải kiểm tra **tương thích ngữ nghĩa**, không chỉ khả năng parse; có thể tách V2 route và nâng cấp consumer trước.

## 13. Câu hỏi ôn tập nhanh

**Câu 1.** Consumer V2 đọc được mọi message V1 nhưng consumer V1 không đọc được V2. Theo quy ước bài học, tương thích theo chiều nào?

**Đáp án:** Backward compatible theo chiều *reader mới đọc dữ liệu cũ*, chưa đạt forward/full compatibility.

**Câu 2.** Thêm trường JSON tùy chọn luôn là thay đổi an toàn?

**Đáp án:** Không. Phải xét khả năng bỏ qua field lạ, version validation và ý nghĩa nghiệp vụ của trường mới.

**Câu 3.** RabbitMQ có tự kiểm tra `schemaVersion` và đổi format body không?

**Đáp án:** Không. Broker chuyển message và định tuyến theo cấu hình; ứng dụng hoặc thành phần chuyển đổi do hệ thống triển khai mới làm việc với schema.

**Câu 4.** Tại sao nên triển khai consumer V2 trước producer V2 khi consumer V2 hỗ trợ cả V1 và V2?

**Đáp án:** Để consumer đang chạy đọc được message mới ngay khi producer chuyển đổi, đồng thời vẫn xử lý backlog V1.

**Câu 5.** Tại sao không requeue ngay vô hạn một message có schema version không hỗ trợ?

**Đáp án:** Vì lỗi thường không tự mất đi khi retry; nó có thể gây vòng lặp tiêu thụ, tăng tải và trì hoãn message hợp lệ.

**Câu 6.** Versioning có thay thế publisher confirm, consumer ack hoặc idempotency không?

**Đáp án:** Không. Versioning bảo đảm cách hiểu payload; confirm/ack phản ánh trạng thái trao đổi message, còn idempotency kiểm soát tác dụng phụ khi xử lý lặp.

## 14. Tổng kết

Trong RabbitMQ, **hợp đồng dữ liệu có phiên bản** giúp publisher và consumer hiểu cùng một message dù được triển khai ở những thời điểm khác nhau. Khả năng tương thích phải được kiểm tra theo **chiều ai viết, ai đọc** và ở cả mức **codec, schema và ngữ nghĩa nghiệp vụ**.

Khi thay đổi tương thích, có thể mở rộng trường tùy chọn nếu consumer cũ thực sự chịu được; khi thay đổi phá vỡ như đổi tên/đơn vị tiền, phải thiết kế **V2 rõ ràng, thứ tự nâng cấp, routing phù hợp, hỗ trợ đọc message cũ và rollback**. Kết hợp contract tests, giám sát version/DLQ, publisher confirms, consumer acknowledgements, retry có kiểm soát, idempotency và các cơ chế vận hành RabbitMQ để hệ thống tích hợp bất đồng bộ tiến hóa an toàn.
