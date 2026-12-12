# Định nghĩa payload, metadata và quy tắc khớp

Trong một hệ thống giao tiếp bất đồng bộ, `orders-service` có thể phát sự kiện `order.confirmed` sau khi đơn hàng được xác nhận; `shipping-service` nhận sự kiện đó để tạo yêu cầu vận chuyển. Hai service không gọi HTTP trực tiếp vào nhau, nhưng vẫn có **hợp đồng tích hợp**: consumer phải hiểu nội dung thông điệp và producer phải thực sự phát được thông điệp đáp ứng những kỳ vọng ấy.

Kiểm thử hợp đồng thông điệp (*message contract testing*) với Pact giúp kiểm tra ba nhóm thông tin thường bị trộn lẫn: **payload** (nội dung nghiệp vụ), **metadata** (thông tin đi kèm thông điệp) và **matching rules** (quy tắc xác định thế nào là tương thích). Nếu chỉ so sánh toàn bộ một JSON mẫu bằng equality, test sẽ giòn vì timestamp/UUID thay đổi. Nếu thay mọi field bằng matcher “bất kỳ chuỗi nào”, test có thể xanh ngay cả khi producer gửi sai loại sự kiện hoặc trạng thái đơn hàng.

Bài thuộc chương **Pact thông điệp** của module contract testing Java/Spring. Ta sẽ định nghĩa một contract cho message, giải thích matcher theo mục đích nghiệp vụ, minh họa Pact JVM/JUnit và provider verification, quản lý dữ liệu test, phát hiện breaking change và tích hợp Pact Broker/CI/CD. Phạm vi chủ yếu là **nội dung một thông điệp**; không nhầm kiểm chứng payload với kiểm tra đầy đủ delivery, ordering, retry hay vận hành Kafka/RabbitMQ.

## 1. Hợp đồng thông điệp bảo vệ điều gì?

Trong giao tiếp HTTP, một interaction thường có request và response. Trong giao tiếp sự kiện, interaction thường mô tả **một message** mà producer phát ra và consumer xử lý được. Hợp đồng có thể bao gồm:

- Loại message hoặc tên interaction: `an order was confirmed`.
- Payload bytes và định dạng cần giải mã, chẳng hạn JSON.
- Những field, kiểu dữ liệu và giá trị bắt buộc trong payload.
- Metadata gắn với thông điệp như content type, event type hoặc schema version.
- Provider state, ví dụ “đơn `ord-42` đang ở trạng thái CONFIRMED”, để provider verification tạo nội dung phù hợp.
- Các matching rules cho payload và — khi Pact specification, DSL và verifier hỗ trợ — metadata.

```mermaid
flowchart LR
    A["Producer: orders-service"] -->|"Phát order.confirmed"| B["Message broker: Kafka/RabbitMQ"]
    B -->|"Delivery"| C["Consumer: shipping-service"]
    C --> D["Giải mã metadata + payload"]
    D --> E["Tạo yêu cầu vận chuyển"]

    F["Consumer Pact message test"] --> G["Consumer Pact artifact"]
    G --> H["Pact Broker"]
    I["Producer message verification"] --> H
```

Sơ đồ gồm **hai luồng khác nhau**. Luồng trên là đường dữ liệu production. Luồng dưới là đường kiểm chứng hợp đồng. Consumer Pact test và producer message verification có thể chạy mà **không cần tạo broker Kafka/RabbitMQ thật**, bởi chúng thường kiểm tra nội dung message trong bộ nhớ. Đây là ưu điểm về tốc độ/cô lập nhưng cũng là giới hạn quan trọng: một Pact message PASS **không tự chứng minh message đã được publish tới đúng topic, partition, có retry hoặc được xử lý exactly-once**.

## 2. Ví dụ xuyên suốt: shipping-service cần sự kiện order.confirmed

Giả sử `orders-service` sở hữu thông tin đơn hàng. Khi thanh toán thành công, nó phát một sự kiện cho `shipping-service`. Consumer cần biết đơn nào, trạng thái nào, địa chỉ nhận hàng và số lượng từng dòng hàng.

**Payload JSON minh họa:**

```json
{
  "eventId": "evt-8f2d",
  "eventType": "order.confirmed",
  "occurredAt": "2026-10-01T10:15:30Z",
  "order": {
    "id": "ord-42",
    "status": "CONFIRMED",
    "shipping": {
      "recipient": "Example Receiver",
      "city": "Da Nang"
    },
    "items": [
      {
        "sku": "SKU-RED-1",
        "quantity": 2
      }
    ]
  }
}
```

**Metadata minh họa ở mức contract:**

```json
{
  "contentType": "application/json",
  "eventType": "order.confirmed",
  "schemaVersion": "1"
}
```

Hai object này được **trình bày tách biệt** để dễ học, không có nghĩa production nhất thiết gửi hai JSON độc lập. Ở Kafka, body có thể là byte array, metadata có thể tương ứng với một số record headers; ở RabbitMQ, body và properties/headers được ánh xạ theo quy ước; trong CloudEvents, metadata có thể nằm ở event attributes hoặc được mã hóa cùng body tùy chế độ structured/binary.

Consumer ở ví dụ này cần:

| Field | Ý nghĩa sử dụng | Điều kiện contract |
|---|---|---|
| `eventType` | Xác định đúng loại sự kiện | Chính xác `order.confirmed` |
| `eventId` | Khóa idempotency/deduplication | Chuỗi không rỗng hoặc format đã công bố |
| `occurredAt` | Dấu mốc thời gian xảy ra nghiệp vụ | Chuỗi thời gian theo định dạng đã thống nhất |
| `order.id` | Định danh đơn được vận chuyển | Chuỗi, có thể có format ID |
| `order.status` | Không tạo vận chuyển khi đơn chưa xác nhận | Giá trị chính xác `CONFIRMED` |
| `order.shipping.city` | Dữ liệu tạo vận đơn | String, business validation riêng |
| `order.items` | Các mặt hàng sẽ gửi | Mảng đối tượng, có cardinality phù hợp |
| `items[].quantity` | Số lượng hàng | Integer; dương là ràng buộc nghiệp vụ bổ sung |
| Metadata `contentType` | Chọn JSON decoder | Chính xác media type đã thống nhất |
| Metadata `schemaVersion` | Kiểm soát định dạng hợp đồng | Version theo chính sách tương thích |

Đừng cho vào Pact mọi trường producer có thể phát nếu consumer không sử dụng. Contract theo consumer nên biểu đạt **sự phụ thuộc thực**, không phải bản sao hoàn chỉnh của database entity.

## 3. Payload, metadata và transport properties khác nhau thế nào?

### 3.1. Payload: nội dung mà consumer giải mã

Payload có thể là JSON, text, binary, Avro hoặc Protobuf. Với Pact message interactions, cách mô tả content và matching rules tùy Pact specification và plugin; JSON là ví dụ dễ học nhất.

Đối với JSON, thường cần xem:

- **Presence:** field có bắt buộc xuất hiện không?
- **Nullability:** field được phép `null` không?
- **JSON type:** object, array, string, number, boolean hay null?
- **Value:** khi nào phải bằng chính xác `CONFIRMED` hoặc `order.confirmed`?
- **Format:** ID, timestamp, mã tiền tệ hoặc loại enum.
- **Cấu trúc lồng nhau:** `order.shipping.city` phải nằm đúng đường dẫn.
- **Collection semantics:** số lượng item, kiểu từng phần tử, thứ tự có ý nghĩa không?

Một mismatch payload không đồng nghĩa với lỗi delivery của Kafka. Producer có thể publish thành công lên topic nhưng JSON đã thay đổi khiến consumer không đọc được.

### 3.2. Metadata: ngữ cảnh để nhận diện và giải mã message

Message metadata của Pact là các thuộc tính đi kèm nội dung thông điệp trong **contract model**. Ví dụ:

- `contentType=application/json`.
- `eventType=order.confirmed`.
- `schemaVersion=1`.
- `tenantId` khi consumer thực sự cần định tuyến theo tenant và cách bảo vệ dữ liệu đã được xác định.
- `traceId` khi contract chỉ yêu cầu kiểu/format hợp lệ, không yêu cầu cố định một trace ID cụ thể.

Không mặc định mọi key là chuẩn toàn cầu. `contentType`, `content-type`, Kafka header `content_type` và AMQP basic property `contentType` **không tự nhiên tương đương** nếu code mapping không chuyển đổi. Nhóm cần một quy ước rõ: field nào là thuộc tính Pact, field nào trong broker record, và adapter Java/Spring chuyển đổi giữa chúng như thế nào.

### 3.3. Transport properties: hành vi của broker và consumer group

Một Kafka record có `topic`, `partition`, `offset`, `key`, timestamp và headers. RabbitMQ có exchange, routing key, queue bindings, acknowledgment và redelivery. Những khái niệm này **không mặc định được xác minh chỉ vì Pact message payload pass**.

Ví dụ shipping cần mọi sự kiện cùng `order.id` đi vào một partition theo Kafka key để giữ thứ tự. Đó là một hợp đồng/tính chất **routing/ordering** cần test riêng trên adapter hoặc tích hợp broker. Pact có thể diễn đạt metadata có ích cho consumer, nhưng không thay thế việc kiểm tra partitioner, topic configuration và consumer group semantics.

| Câu hỏi | Pact message contract phù hợp? | Kiểm thử bổ sung thường cần |
|---|---|---|
| Payload có `order.id` là string? | Có | Không nhất thiết nếu test producer/consumer tốt |
| Consumer đọc được JSON theo schema? | Có, qua consumer test | Test mapper chuyên biệt khi có cấu hình phức tạp |
| Metadata `eventType` có đúng giá trị? | Có khi adapter/specification hỗ trợ | Test mapping giữa header/attribute và contract metadata |
| Producer gửi tới topic `orders.events.v1`? | Không tự mặc định | Producer adapter/Kafka integration test |
| Message có được retry và vào DLQ? | Không | Broker/consumer integration test |
| Event được xử lý đúng một lần? | Không | Idempotency, transaction, delivery semantics tests |
| Các event cùng order giữ đúng thứ tự? | Không | Partition/key/ordering tests |
| Consumer có tương thích với payload version mới? | Có, trong phạm vi contract | End-to-end hoặc compatibility migration tests |

## 4. Thiết kế payload: ràng buộc đủ mạnh nhưng không giòn

### 4.1. Trường bắt buộc, tùy chọn và null

Ba response body minh họa:

```json
{"order": {"shipping": {"city": "Da Nang"}}}
```

```json
{"order": {"shipping": {"city": null}}}
```

```json
{"order": {"shipping": {}}}
```

Tình huống đầu có city string; tình huống thứ hai có key nhưng giá trị null; tình huống cuối thiếu key. Nếu shipping-service dùng `city` trực tiếp để tạo vận đơn, hai tình huống cuối có thể không chấp nhận được. Một matcher string trong Pact message content không nên bị nới tùy tiện để “null cũng pass”.

Ngược lại, nếu `shipping.apartment` là tùy chọn và consumer có xử lý khi thiếu, không nên mô tả nó bắt buộc trong mọi interaction. Có thể tạo test cho hai tình huống nếu cả hai nằm trong hợp đồng mà consumer thực sự dùng. Việc hỗ trợ trường optional/null phức tạp phụ thuộc Pact DSL/specification; không bịa ra cú pháp `nullable` không có trong phiên bản đã chọn.

### 4.2. JSON number so với string

Hai payload khác nhau:

```json
{"quantity": 2}
```

```json
{"quantity": "2"}
```

Nếu DTO phía shipping là `int quantity` hoặc áp dụng toán học lên quantity, contract nên yêu cầu JSON integer. Việc producer đổi thành chuỗi số có thể là breaking change dù mắt người thấy đều là “2”.

Tương tự `amount: 199.50` và `amount: "199.50"` khác JSON type. Quy tắc kiểm thử nên dựa vào kiểu đã thỏa thuận và serializer thực tế, không dựa vào việc một mapper linh hoạt nào đó tình cờ ép kiểu thành công.

### 4.3. Timestamp, UUID và ví dụ động

`eventId` và `occurredAt` thường thay đổi qua từng lần phát message. Không nên dùng equality với một UUID/timestamp cụ thể nếu consumer chỉ cần ID/format. Nhưng `stringType` cũng có thể quá rộng: nó chấp nhận một chuỗi bất kỳ, kể cả giá trị không theo định dạng đã cam kết.

Nếu contract cần dạng ISO 8601 UTC giản lược, một regex minh họa:

```text
^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$
```

Regex này chỉ bảo vệ **hình dạng**, không xác nhận tháng/ngày/giờ có giá trị lịch hợp lệ; consumer vẫn nên parse datetime bằng thư viện thời gian. Nếu business logic cần so thời gian hết hạn hoặc ordering, cần test hành vi nghiệp vụ riêng.

### 4.4. Enum và giá trị nghiệp vụ

Ví dụ event `order.confirmed` phải chứa `order.status = CONFIRMED`. Dùng matcher kiểu string chung cho `status` có thể vô tình chấp nhận `CANCELLED` hoặc `PENDING`, khiến shipping tạo vận đơn sai.

Ngược lại, nếu `order.id` được sinh động và consumer không quan tâm ID chính xác, equality `ord-42` sẽ tạo false failure.

**Quy tắc ngắn:** khóa **giá trị có nghĩa nghiệp vụ**, nới **dữ liệu mẫu biến thiên**, nhưng giữ ràng buộc **kiểu và định dạng mà consumer cần**.

## 5. Metadata: chọn cái nào đưa vào hợp đồng?

Metadata nên tập trung vào những thuộc tính quyết định cách consumer **nhận diện, giải mã hoặc xử lý** thông điệp.

### 5.1. Các trường nên được xem xét

| Metadata | Khi nên có trong contract | Matcher gợi ý | Ghi chú |
|---|---|---|---|
| `contentType` | Consumer chọn JSON/Avro decoder | Giá trị đã chuẩn hóa, ví dụ `application/json` | Phân biệt representation và header trên broker |
| `eventType` | Một topic chứa nhiều loại event | Giá trị chính xác `order.confirmed` | Có thể lặp trong payload nếu hệ thống dùng envelope |
| `schemaVersion` | Consumer chọn schema/parser theo version | Giá trị/format theo policy | SemVer hay số nguyên phải thỏa thuận |
| `correlationId` | Consumer cần liên kết workflow | Matcher kiểu/format hợp lệ | Không khóa correlation ID ngẫu nhiên |
| `tenantId` | Consumer xử lý theo tenant | Kiểu/format hoặc giá trị khi thật sự cần | Không dùng tenant/customer ID thật trong pact |
| `traceId` | Tracing/observability | Chỉ contract khi consumer phụ thuộc | Không biến tracing thành coupling không cần thiết |
| `messageKey` | Business routing theo key nằm trong adapter | Cần định nghĩa phạm vi riêng | Không suy ra Kafka key đã được Pact verify |

Không đưa tất cả Kafka headers vào Pact chỉ vì chúng tồn tại. Thêm các header ngẫu nhiên như `traceparent`, retry count, delivery attempt, timestamp broker có thể làm contract giòn và buộc provider thực hiện những điều consumer không thật sự cần.

### 5.2. Metadata ở Pact không đồng nghĩa payload envelope

Một số hệ thống đưa `eventType` trong payload; số khác đưa vào broker header; số khác dùng cả hai. Nếu cả payload và metadata cùng có `eventType`, cần xác định:

- Trường nào là **nguồn chân lý**?
- Có bắt buộc hai giá trị bằng nhau không?
- Consumer lấy event type từ đâu?
- Adapter thay đổi vị trí field có phải breaking change không?

Pact không tự kiểm tra quan hệ “metadata.eventType phải bằng payload.eventType” chỉ vì tên field giống nhau. Nếu quan hệ quan trọng, nên test adapter/handler hoặc thiết kế message generator bảo đảm tính nhất quán.

### 5.3. Metadata và CloudEvents

CloudEvents có các attributes như `id`, `source`, `type`, `specversion`, `time` và `datacontenttype`. Trong **structured mode**, những attributes có thể xuất hiện cùng `data` trong body có định dạng CloudEvents. Trong **binary mode**, event context được ánh xạ vào transport metadata/header, còn payload dữ liệu nằm riêng.

Nếu hệ thống dùng CloudEvents, phải quyết định rõ Pact contract đang mô tả **CloudEvent hoàn chỉnh**, **giá trị data bên trong**, hay **message sau khi adapter Spring đã chuyển đổi**. Không thể lấy một ví dụ metadata tùy biến `contentType` rồi mặc nhiên coi nó tương đương chuẩn CloudEvents `datacontenttype`.

## 6. Matching rules: không phải mọi field đều equality

Một Pact message thường mang **giá trị mẫu** để consumer test có dữ liệu xử lý, và **quy tắc so khớp** để verifier biết điều gì có thể thay đổi hợp lệ.

| Mục đích | Hình thức khái niệm | Ví dụ |
|---|---|---|
| Equality | Giá trị phải giống mẫu | `eventType = order.confirmed` |
| Type | Kiểu dữ liệu phải đúng | `order.id` là string |
| Number/integer | Phải là JSON number/integer | `quantity` là integer |
| Regex | Chuỗi phải đúng định dạng đã cam kết | `eventId` theo prefix `evt-` |
| Each-like | Mỗi phần tử array có shape phù hợp | `items[].sku` là string |
| Cardinality | Array phải có số item tối thiểu/tối đa theo DSL hỗ trợ | Sự kiện confirmed có ít nhất 1 item |
| Metadata matching | Metadata value được đối chiếu theo các quy tắc công cụ hỗ trợ | `contentType` chính xác hoặc kiểu/format cho correlation ID |

Sự khác biệt giữa **matching của body** và **matching của metadata** rất quan trọng. Một số API cổ điển cho message Pact DSL cung cấp metadata như map các giá trị cố định; các khả năng matcher/generator trên metadata có thể phụ thuộc Pact specification (ví dụ Pact V4) và phiên bản triển khai. Không được suy luận một body DSL method sẽ tự áp dụng cho mọi metadata key.

### 6.1. Equality: giữ đúng ngữ nghĩa

Với `eventType`, equality giúp producer không đổi tên event tùy tiện:

```java
.stringValue("eventType", "order.confirmed")
```

Với `order.status`, equality giúp không nhầm confirmed với cancelled:

```java
.stringValue("status", "CONFIRMED")
```

Không thay hai matcher này thành `stringType` chỉ để provider verification pass khi producer đã thay đổi giá trị.

### 6.2. Type: tránh ràng buộc dữ liệu ví dụ

Với `order.id`, nếu chỉ cần một string:

```java
.stringType("id", "ord-42")
```

Giá trị `ord-42` là ví dụ; rule quyết định mức chấp nhận. Nếu cần format, sử dụng matcher format/regex. Với `quantity`:

```java
.integerType("quantity", 2)
```

Nếu consumer thật sự yêu cầu số nguyên dương, type matcher đơn lẻ **không chứng minh quantity lớn hơn 0**. Cần thêm ràng buộc phù hợp với công cụ hoặc test nghiệp vụ/producer logic.

### 6.3. Regex: định dạng có giới hạn

Ví dụ `eventId` có tiền tố `evt-` và suffix gồm chữ/số/dấu gạch ngang:

```java
.stringMatcher("eventId", "^evt-[A-Za-z0-9-]+$", "evt-8f2d")
```

Nếu producer sử dụng UUID chuẩn mà không có prefix, regex phải phản ánh đúng thỏa thuận. Không sao chép regex quá chặt từ dữ liệu mẫu khiến hợp đồng thất bại với ID hợp lệ.

### 6.4. Array matcher: shape, cardinality và thứ tự

`items` cần chứa nhiều dòng hàng, mỗi dòng có `sku` string và `quantity` integer. Pact JVM hỗ trợ các DSL như `eachLike` hoặc `minArrayLike` trong những phiên bản phù hợp. Ví dụ minh họa về **ý định**, không phải đoạn có thể ghép máy móc vào mọi Pact DSL:

```text
items: array gồm >= 1 phần tử
  mỗi phần tử:
    sku: string
    quantity: integer
```

Nếu consumer cần các mặt hàng luôn được sắp xếp hoặc số lượng phần tử khớp `itemCount`, hãy viết test nghiệp vụ/fixture bổ sung; matcher “mỗi item có đúng shape” không tự chứng minh quan hệ giữa số lượng hay thứ tự theo domain rule.

## 7. Viết message Pact bằng Java: payload và metadata

Với Pact JVM, có API message contract dùng `MessagePactBuilder` và `MessagePact` trong các dòng phiên bản hỗ trợ. Đoạn sau minh họa luồng consumer-driven message contract theo style Pact message DSL; tên import/adapter và các API JUnit 5 phải được ghim theo phiên bản project.

```java
@Pact(consumer = "shipping-service")
MessagePact orderConfirmedMessage(MessagePactBuilder builder) {
    return builder
        .given("order ord-42 is confirmed")
        .expectsToReceive("an order confirmed event")
        .withMetadata(Map.of(
            "contentType", "application/json",
            "eventType", "order.confirmed",
            "schemaVersion", "1"
        ))
        .withContent(new PactDslJsonBody()
            .stringMatcher("eventId", "^evt-[A-Za-z0-9-]+$", "evt-8f2d")
            .stringValue("eventType", "order.confirmed")
            .stringType("occurredAt", "2026-10-01T10:15:30Z")
            .object("order")
                .stringType("id", "ord-42")
                .stringValue("status", "CONFIRMED")
                .object("shipping")
                    .stringType("city", "Da Nang")
                .closeObject()
            .closeObject())
        .toPact();
}
```

Đoạn trên tập trung vào **nội dung và matching rule**; nó chưa đưa `items` vào DSL để giữ ví dụ ngắn. Hợp đồng thực của `shipping-service` cần bổ sung các trường mà handler sử dụng, đặc biệt `items` và `quantity`, với matcher array phù hợp. Không nên cắt field thật sự cần khỏi Pact chỉ để code ví dụ dễ viết.

### 7.1. Đọc từng thành phần

- `@Pact(consumer = "shipping-service")` xác định **consumer logic**. Provider name do cấu hình `@PactTestFor` hoặc nguồn metadata của test đảm nhiệm.
- `.given(...)` mô tả provider state mà producer verification phải chuẩn bị. Nó **không** chạy logic order confirmation trong consumer test.
- `.expectsToReceive(...)` đặt tên interaction, thường tương ứng với handler/loại message.
- `.withMetadata(...)` mô tả metadata mà consumer phụ thuộc.
- `.withContent(...)` đặt payload ví dụ kèm matching rules.
- `.toPact()` tạo contract object từ DSL; consumer test vẫn cần được thực thi để tạo bằng chứng hành vi consumer.

Message Pact API trong Pact JVM đã thay đổi qua các dòng phiên bản, đặc biệt giữa message contract kiểu trước đây và **asynchronous/synchronous message interactions trong Pact V4**. Một số phương thức/annotation/target có thể không áp dụng nguyên vẹn nếu project dùng Pact V4 builder. Hãy xác nhận DSL được dependency hỗ trợ, không trộn kiểu V3-style `MessagePact` với V4 asynchronous message builder trong một ví dụ chưa chuyển đổi.

### 7.2. Một tương tác message được kiểm thử phía consumer như thế nào?

Consumer test cần thực sự đưa **message do Pact tạo** vào code giải mã/handler của ứng dụng. Một flow tiêu biểu:

```text
Pact message interaction được dựng
  -> test nhận nội dung message mẫu và metadata
  -> adapter test gọi OrderConfirmedHandler.handle(payload, metadata)
  -> handler deserialize OrderConfirmedEvent
  -> assert đơn ord-42 được đưa vào quy trình shipping
  -> Pact file được ghi khi test/interaction đạt
```

Ví dụ code xử lý message của consumer:

```java
final class OrderConfirmedHandler {
    private final ObjectMapper mapper;
    private final ShippingApplicationService shipping;

    OrderConfirmedHandler(
            ObjectMapper mapper,
            ShippingApplicationService shipping) {
        this.mapper = mapper;
        this.shipping = shipping;
    }

    void handle(byte[] payload, Map<String, String> metadata)
            throws IOException {

        if (!"application/json".equals(metadata.get("contentType"))) {
            throw new IllegalArgumentException("Unsupported content type");
        }

        if (!"order.confirmed".equals(metadata.get("eventType"))) {
            return; // Chính sách bỏ qua loại event khác của ví dụ.
        }

        OrderConfirmedEvent event =
            mapper.readValue(payload, OrderConfirmedEvent.class);

        shipping.createShipmentIfAbsent(
            event.eventId(), event.order().id(),
            event.order().shipping().city()
        );
    }
}
```

Đây là **mã miền minh họa**, các record DTO và `ShippingApplicationService` do dự án định nghĩa. Trong ứng dụng thực, quyết định bỏ qua message sai event type, đưa vào DLQ hay báo lỗi phải theo chính sách đã thỏa thuận. Không đặt toàn bộ logic routing production trong Pact DSL; hợp đồng diễn đạt những trường mà handler cần và test consumer xác minh handler sử dụng được chúng.

Một ca test Pact messaging hợp lệ cần lấy payload/metadata từ **Pact message test harness của phiên bản đó**, sau đó gọi handler hoặc adapter thật, thay vì chỉ tạo một JSON hardcode hoàn toàn độc lập với contract. Cơ chế JUnit 5 cấp đối tượng `Message` vào phương thức test khác nhau giữa integration/version; cần đối chiếu API cụ thể, không giả định mock HTTP server có thể thay thế trực tiếp bộ test message.

## 8. Pact JSON message contract và matching rules được lưu thế nào?

Một Pact artifact cho messaging thường ghi participant names, message description, content, metadata, matching rules và Pact specification metadata. Ví dụ **khái niệm, rút gọn**:

```json
{
  "consumer": {"name": "shipping-service"},
  "provider": {"name": "orders-service"},
  "messages": [
    {
      "description": "an order confirmed event",
      "providerStates": [
        {"name": "order ord-42 is confirmed"}
      ],
      "contents": {
        "eventId": "evt-8f2d",
        "eventType": "order.confirmed",
        "order": {
          "id": "ord-42",
          "status": "CONFIRMED"
        }
      },
      "metadata": {
        "contentType": "application/json",
        "eventType": "order.confirmed",
        "schemaVersion": "1"
      }
    }
  ]
}
```

Đây **không** phải một Pact JSON được bảo đảm hợp lệ cho mọi Pact specification. Pact message V3/V4 có hình dạng interaction/contents/metadata/matchingRules khác nhau; V4 có thể dùng trường `interactions` với loại asynchronous/synchronous. Khi xem tệp thật, hãy đọc **metadata specification version** và các `matchingRules` tương ứng. Body JSON mẫu **không thể hiện đầy đủ** matcher type/regex nếu ta lược chúng khỏi đoạn minh họa.

Quan trọng: ví dụ `eventId=evt-8f2d` có thể chỉ là dữ liệu mẫu, còn matcher regex cho phép ID khác. Đừng nhìn nội dung ví dụ rồi kết luận mọi producer message phải có cùng ID. Ngược lại, `eventType=order.confirmed` và `status=CONFIRMED` có thể là giá trị được khóa chính xác.

### 8.1. Định nghĩa metadata matching một cách có chủ đích

Tùy Pact JVM và Pact specification, metadata có thể được khai báo như map giá trị cụ thể; trong những integration/version khác có hỗ trợ metadata matching rules mạnh hơn. Nếu code đang dùng map equality, việc producer thêm một correlation ID động **không nên kéo theo việc đưa correlation ID cố định vào contract** chỉ để dễ viết test.

Khi cần matcher metadata nâng cao, hãy xác minh phiên bản toolchain hỗ trợ và provider verification có thực sự so metadata. Nếu adapter chỉ trả payload bytes mà không đưa metadata vào target, metadata contract có thể bị thiếu bằng chứng kiểm tra. Đó là vấn đề **verification adapter**, không phải lý do bỏ metadata quan trọng khỏi hợp đồng.

## 9. Provider message verification: xác minh producer tạo đúng payload và metadata

Ở phía producer `orders-service`, bài kiểm tra quan trọng không phải “Pact consumer test đã sinh JSON chưa?” mà là:

> Với trạng thái “order ord-42 is confirmed”, logic của orders-service có thể tạo một thông điệp có nội dung/metadata đáp ứng message Pact đã publish hay không?

Một workflow Pact JVM provider message verification có thể dùng:

- `@Provider("orders-service")` để khớp participant name.
- `@PactBroker` để tải Pact từ consumer versions liên quan.
- `@State("order ord-42 is confirmed")` để chuẩn bị fixture/test state.
- `MessageTestTarget` (hoặc message target được phiên bản hỗ trợ) để xác minh nội dung message thay vì gọi HTTP endpoint.
- `@PactVerifyProvider("an order confirmed event")` để liên kết message description với factory method/hành vi tạo message thật.
- `@TestTemplate` + `PactVerificationInvocationContextProvider` để chạy verification invocations.

Khung Java minh họa:

```java
@SpringBootTest
@Provider("orders-service")
@PactBroker
class OrderEventProviderPactTest {

    @Autowired
    OrderRepository orders;

    @Autowired
    OrderEventFactory factory;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new MessageTestTarget());
    }

    @State("order ord-42 is confirmed")
    void confirmedOrder() {
        // Chỉ làm việc với database test cô lập.
        orders.deleteAll();
        orders.save(orderFixture("ord-42", "CONFIRMED"));
    }

    @PactVerifyProvider("an order confirmed event")
    byte[] confirmedOrderMessage() throws Exception {
        // Trả bytes được tạo bởi serializer của ứng dụng.
        return factory.confirmedOrderPayload("ord-42");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là **skeleton**, cần import, helper, Pact broker config và dependency đúng version. Đặc biệt, nếu contract quy định **metadata**, một phương thức chỉ trả `byte[]` chưa cung cấp metadata để verifier so khớp. Cần dùng cơ chế trả **message content kèm metadata** hoặc provider adapter tương ứng mà Pact JVM version đang dùng hỗ trợ, và kiểm tra result thực sự verify những key cần thiết. Không được báo “metadata verified” chỉ vì payload test pass.

### 9.1. Vì sao không nhất thiết phải khởi động Kafka khi verify message contract?

Pact message provider verification chủ yếu kiểm tra **khả năng tạo message** của provider theo contract. Test có thể gọi serializer/factory mà ứng dụng dùng thật và so nội dung sinh ra. Broker transport không bắt buộc phải tham gia.

Ưu điểm: nhanh, ít flaky, dễ cô lập fixture. Giới hạn: nếu code test gọi factory đúng nhưng Kafka producer adapter ánh xạ topic/key/headers sai, Pact content test có thể vẫn PASS. Do đó nên có thêm integration tests để chứng minh factory đó thật sự được adapter sử dụng và các thuộc tính vận chuyển được gắn đúng.

### 9.2. Provider state và dữ liệu xác định

Provider state `order ord-42 is confirmed` nên đảm bảo:

1. Đơn `ord-42` tồn tại trong database test.
2. Trạng thái là `CONFIRMED`.
3. Dữ liệu shipping/items phù hợp để tạo event.
4. Clock, event ID generator được cố định hoặc matcher không khóa dữ liệu ngẫu nhiên.
5. Mỗi verification có thể chạy độc lập, không phụ thuộc thứ tự.
6. Không dùng database production, customer PII hoặc external messaging credentials thật.

Nếu producer phát `status=PENDING` vì fixture chưa cập nhật, đó có thể là lỗi state, không phải vấn đề matcher. Cần sửa fixture/logic trước khi “nới” contract.

## 10. Khi metadata sống trong Spring Kafka headers

Trong ứng dụng Spring Kafka, một listener thường nhận body cùng headers/record metadata. Ví dụ minh họa adapter:

```java
@KafkaListener(topics = "orders.events.v1")
void onMessage(
        String json,
        @Header(name = "eventType", required = false) String eventType) {

    if (!"order.confirmed".equals(eventType)) {
        return;
    }

    shippingHandler.handleJson(json);
}
```

Code này cố tình lược các trường vận hành như consumer group, exception handler, retry, DLQ và acknowledgment. Tên header `eventType` là **quy ước của ví dụ**, không phải Kafka header chuẩn tự có. Nếu Pact metadata dùng `eventType`, publisher adapter phải map thuộc tính đó thành Kafka header/representation phù hợp.

Mức contract test và adapter test khác nhau:

| Kiểm tra | Phần cần test | Công cụ/khung phù hợp |
|---|---|---|
| Consumer đọc JSON thành DTO | Payload shape/field values | Pact message consumer test |
| Consumer xử lý đúng `eventType` | Metadata + handler behavior | Pact test cùng adapter metadata, thêm unit test |
| Producer sinh đúng JSON | Serialization/business event | Pact provider message verification |
| Publisher gắn đúng Kafka header | Mapping contract metadata → broker headers | Spring Kafka adapter integration test |
| Topic, key và partition đúng | Routing/ordering semantics | Embedded Kafka/Testcontainers hoặc broker integration |
| Retry và DLQ hoạt động | Delivery/operations | Broker integration/end-to-end test |

Một số team dùng Kafka key là `order.id` để các message của cùng đơn vào cùng partition. Đây là chính sách vận hành quan trọng nhưng **không được bảo vệ chỉ bởi matcher `order.id` trong JSON**. Phải test code tạo Kafka key và cấu hình partitioner riêng.

## 11. Breaking changes trong payload và metadata

### 11.1. Thay đổi thường không phá vỡ

Provider thêm trường `promotionCode` vào object `order` mà shipping-service không sử dụng. Với Pact response/message matching thông thường, key bổ sung thường không làm thất bại khi những trường consumer cần vẫn tồn tại đúng loại; tuy nhiên JSON decoder của shipping phải chịu được trường mới nếu nó được cấu hình strict.

Ví dụ:

```json
{
  "order": {
    "id": "ord-42",
    "status": "CONFIRMED",
    "shipping": {"city": "Da Nang"},
    "promotionCode": "PROMO-A"
  }
}
```

Không cần thêm `promotionCode` vào consumer Pact chỉ vì producer bổ sung nó. Nếu consumer về sau sử dụng trường này, hãy thêm kỳ vọng bằng một Pact interaction/version mới.

### 11.2. Thay đổi có nguy cơ breaking

| Thay đổi | Vì sao có thể phá vỡ | Phản ứng hợp lý |
|---|---|---|
| Xóa `order.shipping.city` | Consumer cần city để tạo vận đơn | Giữ field hoặc chuyển consumer theo versioned rollout |
| Đổi `quantity` number thành string | Parser/logic quantity phụ thuộc integer | Giữ kiểu cũ; nếu cần đổi, thiết kế contract mới |
| Đổi `order.status=CONFIRMED` thành `PAID` trong cùng event | Đổi ý nghĩa nghiệp vụ | Xem lại event semantics, không nới matcher bừa |
| Đổi metadata `eventType` thành `order.paid` | Consumer có thể không route event đúng | Giữ alias hoặc chuyển đổi có điều phối |
| Bỏ `schemaVersion` khi consumer dùng để chọn parser | Không còn thông tin phân biệt schema | Duy trì header/attribute hoặc đổi cách version hóa có kế hoạch |
| Đổi `contentType` JSON thành Avro | Consumer decoder không còn phù hợp | Xem xét topic/event version và consumer migration |
| Đổi `items` array thành object | Sai shape | Giữ cấu trúc hoặc tạo message contract mới |
| Siết quy tắc yêu cầu field mà consumer cũ không cung cấp | Đặc biệt khi consumer cũng là producer trong luồng message | Phối hợp compatibility theo đúng hướng producer/consumer |

Tương thích không chỉ phụ thuộc payload; một thay đổi metadata có thể làm consumer không nhận diện được event dù body vẫn hoàn toàn giống cũ.

### 11.3. Thay đổi ví dụ nhưng không đổi contract

Thay `eventId=evt-8f2d` thành `evt-901a` trong dữ liệu Pact mẫu không nhất thiết là thay đổi hành vi API khi matcher chỉ yêu cầu đúng format. Không nên tạo những diff/contract versions giả chỉ vì random event ID hoặc timestamp test không ổn định. Dùng fixture ổn định và matcher phù hợp.

## 12. Quy trình quản lý schema version và triển khai an toàn

Một producer có thể phát song song nhiều định dạng hoặc đổi một topic theo chiến lược versioning. Điều quan trọng là phối hợp contract versions theo **ứng dụng đang triển khai**.

Ví dụ chuyển từ `schemaVersion=1` sang `schemaVersion=2`:

1. Xác định các consumer version hiện dùng V1, gồm shipping, analytics hoặc billing.
2. Thiết kế V2 sao cho giữ compatibility hoặc tách sự kiện/topic nếu breaking.
3. Viết consumer tests cho V2 và publish Pact tương ứng.
4. Producer cập nhật factory/serializer/metadata và verify các Pact có liên quan.
5. Nếu V1 còn chạy production, tiếp tục phát V1 hoặc dùng chuyển đổi tương thích trong giai đoạn chuyển tiếp.
6. Chỉ dừng V1 sau khi dữ liệu deployment cho thấy không còn consumer cần V1 và hệ thống đã xử lý backlog/replay cũ.

**Backlog khiến messaging khác HTTP.** Ngay cả khi consumer version mới đã deploy, broker có thể còn lưu các message V1. Consumer mới phải xử lý được message cũ còn tồn tại hoặc có quy trình migration/retention rõ ràng. Pact Broker tracking application versions hỗ trợ đánh giá hợp đồng, nhưng **không tự biết mọi message cũ còn trong topic**. Đây là một yêu cầu test chiến lược ngoài Pact content matching.

## 13. Đọc lỗi khớp message: xác định sửa ở đâu

Một báo cáo minh họa:

```text
Interaction: an order confirmed event
Provider state: order ord-42 is confirmed
Mismatch at: $.contents.order.items[0].quantity
Expected: integer
Actual: "2" (string)
```

Cách chẩn đoán:

1. Xác định **message interaction nào** và provider version nào đang verify.
2. Tìm path cụ thể: body `order.items[0].quantity`, không nhầm với metadata hoặc Kafka header.
3. Xác định matcher: integer type hay equality?
4. Kiểm tra payload thực mà producer factory/serializer tạo.
5. Xem DTO handler có cần integer không.
6. Nếu API cam kết integer, sửa serializer/producer; không nới matcher thành string.
7. Re-run consumer test và provider verification liên quan, publish bằng chứng đúng version.

Bảng phân loại:

| Mismatch | Nguyên nhân có thể | Cần xem trước khi sửa |
|---|---|---|
| Missing `order.shipping.city` | Producer bỏ field, fixture thiếu shipping | Consumer dependency và provider state |
| `quantity` string thay integer | Serializer thay đổi kiểu | DTO contract, producer serialization |
| `eventType` sai giá trị | Producer phát sai event hoặc adapter map sai header | Routing và event semantics |
| `contentType` mismatch | Content metadata map khác chuẩn | Header representation và decoder |
| `eventId` khác mẫu | Matcher equality quá chặt hoặc state sai | ID có phải dynamic không? |
| `items` rỗng | Fixture thiếu items hoặc quy tắc cardinality sai | Event confirmed có cho phép empty không? |
| Extra field trong body | Provider bổ sung dữ liệu | Client decoder và matching mode |
| Provider result không thấy metadata | Target chỉ trả body bytes | Adapter/message-and-metadata mechanism |
| Không thấy Pact trên Broker | Publish/participant/version/selectors sai | CI metadata, không phải JSON matcher |

Một lựa chọn sửa có căn cứ phải trả lời **consumer thật sự phụ thuộc điều gì**. Không biến mọi mismatch thành matcher kiểu string/anything vì như vậy contract không còn phát hiện lỗi tích hợp.

## 14. CI/CD: từ Pact message test đến bằng chứng trên Broker

Giống HTTP Pact, thông điệp cũng cần hai loại kiểm chứng:

- **Consumer test:** code consumer nhận/giải mã/xử lý message hợp đồng mẫu.
- **Provider verification:** code producer tạo message thực phù hợp content/metadata contract.

Một pipeline minh họa:

```mermaid
sequenceDiagram
    participant S as Shipping CI
    participant B as Pact Broker
    participant O as Orders CI
    participant D as Deploy CI
    S->>S: Consumer Pact message tests
    S->>B: Publish Pact + shipping version/branch
    O->>B: Lấy Pact của versions liên quan
    O->>O: Setup @State, tạo message, verify payload/metadata
    O->>B: Publish verification + orders version
    D->>B: can-i-deploy cho environment đích
    B-->>D: Bằng chứng tương thích hoặc thiếu bằng chứng
```

Để quyết định deploy, cần bảo đảm:

1. Pact được publish bởi `shipping-service` với **consumer application version bất biến**.
2. Provider `orders-service` dùng **đúng Pact message interactions** tương ứng consumer versions cần bảo vệ.
3. Message provider verification chạy trên build cần triển khai và xác minh đúng **payload cùng metadata trong phạm vi contract**.
4. Verification results được publish theo **provider version bất biến**; local test PASS không tự tạo Broker evidence.
5. `can-i-deploy` được gọi với participant, version và environment đích; khi đủ dữ liệu mới kết luận.
6. Sau deployment thành công, ghi nhận trạng thái deployment để Broker biết version nào đang chạy.

Một lệnh minh họa cho release gate provider:

```bash
pact-broker can-i-deploy --pacticipant orders-service --version "$ORDERS_SHA" --to-environment production --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

Đây là ví dụ, không phải lệnh chạy trong bài. `PACT_BROKER_TOKEN` là CI secret, không đưa vào source code, payload hay log. Đồng thời, với message brokers có retention/backlog, deployability từ Pact cần được kết hợp với test replay/rolling upgrade nếu nhiều schema versions còn lưu trong hàng đợi.

## 15. Spring Cloud Contract và message contracts khác Pact thế nào?

Spring Cloud Contract (SCC) có khả năng viết contract DSL và sinh provider tests/stubs; một số tích hợp hỗ trợ messaging. Tuy nhiên, **Pact message contract** và **SCC messaging DSL** không phải cùng một định dạng hoặc cơ chế bằng chứng.

| Khía cạnh | Pact messaging | Spring Cloud Contract messaging |
|---|---|---|
| Nguồn kỳ vọng thường gặp | Consumer Pact message test | Contract DSL của SCC |
| Payload/metadata | Message content và metadata theo Pact specification | Contract DSL mô tả message body, headers và nguồn/đích tùy integration |
| Consumer validation | Consumer xử lý nội dung message được Pact test cung cấp | Consumer có thể dùng generated stub/message testing workflow phù hợp |
| Provider validation | Message target/producer factory verification với Pact | Generated provider verification tests từ DSL |
| Artifact/version | Pact JSON và Pact Broker relationships | DSL, generated tests/stubs và artifact repository |
| Release compatibility matrix | Pact Broker cùng result/deployment records | Không tự động có ma trận Pact Broker chỉ vì SCC tests PASS |
| Broker delivery semantics | Không tự bao phủ | Cũng cần test transport/integration độc lập |

Một SCC DSL cho output message có thể mô tả `body` và `headers`, nhưng không thể copy trực tiếp DSL đó vào `MessagePactBuilder` rồi kỳ vọng Pact hiểu được. Khi một tổ chức dùng cả hai công cụ, phải thống nhất source of truth và mapping metadata/topic/schema để tránh hai hợp đồng độc lập tự phát triển khác nhau.

## 16. Bài tập thực hành: xem hợp đồng nào đang quá lỏng

**Tình huống A — metadata không được khóa:**

Producer có thể phát `order.confirmed` hoặc `order.cancelled`. Consumer chỉ muốn tạo vận đơn khi nhận `order.confirmed`. Contract lại ghi:

```text
metadata.eventType: string bất kỳ
```

Vấn đề: producer trả `order.cancelled` vẫn đúng kiểu string, nhưng consumer có thể xử lý sai business event. Quyết định: **khóa eventType bằng giá trị chính xác `order.confirmed`**, test handler không tạo shipment khi nhận loại khác.

**Tình huống B — timestamp khóa quá chặt:**

Contract yêu cầu `occurredAt = 2026-10-01T10:15:30Z` trong mọi message. Producer sinh timestamp thật `2026-10-01T10:15:31Z` nên verification fail. Nếu consumer chỉ cần timestamp hợp lệ, nên dùng matcher format/regex và parser test. Nếu event phải có thời điểm cụ thể do provider state cố định, equality có thể đúng; quyết định phải theo semantics.

**Tình huống C — thay payload nhưng metadata không đổi:**

Producer đổi `schemaVersion=1` thành `2` nhưng vẫn giữ content type JSON; body thay `order.shipping.city` thành `order.deliveryCity`. Một consumer version cũ còn đọc đường dẫn cũ. Đây là breaking change; metadata schemaVersion mới **không tự làm consumer cũ tương thích**. Cần cách rollout giữ V1, mapper nâng cấp hoặc topic/event versioning.

**Tình huống D — Pact pass, Kafka test fail:**

Producer factory trả JSON+metadata đúng contract, nhưng Kafka adapter publish vào sai topic và thiếu header `eventType`. Pact provider verification cấp message từ factory vẫn PASS. Đây là lỗi adapter/transport. Bổ sung integration test producer để kiểm tra topic, key, header và serialized bytes, không sửa matcher payload.

## 17. Checklist định nghĩa payload, metadata và matching rules

- [ ] Đã xác định đúng **producer** và **consumer** của message, không đảo chiều theo HTTP request/response.
- [ ] Interaction description thể hiện nghiệp vụ: `an order confirmed event`, không đặt tên mơ hồ.
- [ ] Dữ liệu mẫu trong Pact là fixture giả, không chứa token hoặc dữ liệu khách hàng thật.
- [ ] Payload contract mô tả đầy đủ field mà consumer thực sự đọc.
- [ ] Object và array đúng shape; phân biệt missing, null và empty.
- [ ] Number/integer/string được khóa theo kiểu consumer phụ thuộc, không để mapper tự ép kiểu vô tình.
- [ ] Business enum/event type quan trọng dùng matcher giá trị cụ thể.
- [ ] Timestamp, ID động dùng matcher format/type phù hợp hoặc fixture cố định có lý do.
- [ ] Array matcher thể hiện đúng cardinality; test bổ sung cho ordering/aggregate semantics.
- [ ] Metadata contract chỉ chứa những thuộc tính consumer cần nhận diện/giải mã.
- [ ] Tên và vị trí metadata có quy ước mapping rõ với Kafka/RabbitMQ/CloudEvents.
- [ ] Đã kiểm tra phiên bản Pact JVM/specification hỗ trợ matcher metadata dự định dùng.
- [ ] Consumer test thực sự gọi handler/deserializer với message Pact, không chỉ so JSON hardcode.
- [ ] Provider verification dùng message target/factory, chuẩn bị state cô lập và trả đủ metadata nếu hợp đồng yêu cầu.
- [ ] Không đánh đồng provider message PASS với broker publish, delivery, retry, DLQ hoặc ordering.
- [ ] Các thay đổi breaking của payload và metadata có rollout theo consumer versions và backlog retention.
- [ ] CI publish Pact + verification theo immutable participant versions và quản lý environment.
- [ ] Nếu dùng SCC, đã phân biệt SCC headers/body contract với Pact metadata/payload.
- [ ] Bộ test giữ riêng những ràng buộc broker routing, topic/key/partition, security và delivery semantics.

## Kết luận

**Payload** nói consumer nhận dữ liệu gì; **metadata** nói thông điệp thuộc loại nào và được diễn giải ra sao; **matching rules** xác định điều gì cần cố định và điều gì có thể biến thiên hợp lệ. Một Pact message contract đáng tin không phải bản chụp JSON đầy đủ, cũng không phải một schema mơ hồ chấp nhận mọi giá trị: nó mô tả đúng những phụ thuộc của consumer, có matcher phù hợp với semantics và được kiểm chứng trên cả consumer lẫn producer.

Trong Java/Spring, Pact JVM giúp xây message interactions và so sánh nội dung producer tạo được; Pact Broker lưu kết quả theo participant/version để hỗ trợ CI/CD. Các kiểm thử về Kafka/RabbitMQ routing, ordering, retry, idempotency và message backlog vẫn có vai trò riêng. Tách đúng các lớp đó giúp phát hiện breaking change của payload hoặc metadata sớm mà không tạo cảm giác an toàn giả về delivery trong hệ thống sự kiện.

