# Thông điệp thiếu trường, sai kiểu và chính sách từ chối dữ liệu

**Chương:** Cấu trúc thông điệp  
**Phạm vi:** RabbitMQ, thông điệp AMQP 0.9.1, Java client và Spring AMQP; liên hệ với publisher confirm, consumer acknowledgement, retry, dead-letter, giới hạn tải, bảo mật và vận hành.

Trong một hệ thống dùng RabbitMQ, việc broker đã nhận được message **không có nghĩa** nội dung của message hợp lệ với nghiệp vụ. Publisher có thể gửi sự kiện thiếu `orderId`, truyền `quantity` là chuỗi thay vì số, dùng phiên bản schema không được hỗ trợ, hoặc gửi payload bị cắt dở. Nếu consumer xử lý mà không kiểm tra, dữ liệu sai có thể đi vào database, làm lệch số lượng hàng tồn, phát sinh yêu cầu thanh toán sai hoặc khiến một message bị retry mãi.

Bài học tập trung vào ba quyết định: **kiểm tra dữ liệu gì và ở đâu**, **phân biệt lỗi dữ liệu với lỗi tạm thời như thế nào**, và **chọn chính sách ack/reject/dead-letter ra sao để giữ nguyên tính đúng đắn của hệ thống**.

> **Nguyên tắc:** message không hợp lệ về cấu trúc hoặc hợp đồng dữ liệu thường là lỗi **không thể tự hết khi retry cùng payload**. Lưu lại đủ dấu vết để điều tra, từ chối xử lý nghiệp vụ, và tránh vòng lặp requeue vô hạn.

## 1. Mục tiêu học tập

Sau khi học xong, bạn có thể:

- Phân biệt metadata/properties AMQP với nội dung payload và các quy tắc nghiệp vụ.
- Thiết kế một **message contract** nêu rõ trường bắt buộc, kiểu dữ liệu, phạm vi giá trị, phiên bản và cách xử lý trường tùy chọn.
- Nhận diện message **thiếu trường**, `null`, **sai kiểu**, sai định dạng, sai phiên bản, vượt kích thước và vi phạm ràng buộc giữa các trường.
- Giải thích vì sao RabbitMQ thường định tuyến và lưu message như dữ liệu opaque, còn consumer phải tự validate hợp đồng.
- Thiết kế chính sách **ack**, **reject/nack không requeue**, **retry có giới hạn**, **dead-letter queue (DLQ)** theo từng loại lỗi.
- Triển khai kiểm tra chặt chẽ bằng Java/Jackson và bắt lỗi phù hợp trong Spring AMQP với manual acknowledgement.
- Quan sát, kiểm thử và xử lý message không hợp lệ trong môi trường thực hành mà không mất dữ liệu nghiệp vụ.

## 2. Message đi qua những lớp nào?

Message AMQP 0.9.1 gồm dữ liệu của message và các properties; publisher gửi kèm **exchange/routing key** trong lệnh publish. Broker dùng topology để định tuyến, còn consumer chịu trách nhiệm diễn giải payload.

```mermaid
flowchart LR
    P["Publisher"] -->|"exchange, routing key, properties, body"| X{"RabbitMQ exchange"}
    X -->|"binding"| Q[("Queue")]
    Q --> C["Consumer"]
    C --> V{"Validate message contract"}
    V -->|"Hợp lệ"| B["Xử lý nghiệp vụ"]
    B -->|"Commit thành công"| A["ACK"]
    V -->|"Sai cấu trúc/kiểu"| R["Reject: requeue=false"]
    R -.->|"DLX đã cấu hình"| D[("DLQ / quarantine")]
    B -->|"Lỗi tạm thời"| T["Retry có giới hạn"]
```

Cần phân biệt rõ:

| Lớp | Ví dụ | Ai chịu trách nhiệm? |
|---|---|---|
| **Routing** | Exchange `orders.events`, routing key `order.created` | Broker áp dụng exchange/binding; publisher phải chọn routing chính xác |
| **Message properties** | `contentType`, `contentEncoding`, `messageId`, `type`, `correlationId`, `deliveryMode` | Publisher đặt; consumer kiểm tra ý nghĩa và tính nhất quán nếu cần |
| **Headers** | `schema-version`, `tenant-id`, `traceparent` | Ứng dụng/hệ thống trung gian quy ước và kiểm tra |
| **Payload/body** | JSON event chứa `eventId`, `orderId`, `items` | Consumer parse, validate cấu trúc và kiểu |
| **Ràng buộc nghiệp vụ** | Số lượng lớn hơn 0, mã sản phẩm tồn tại, đơn có thể chuyển trạng thái | Consumer và domain service |
| **Delivery state** | Ready, Unacked, ACK, redelivery | Broker và consumer theo acknowledgement semantics |

RabbitMQ **không mặc định kiểm tra** xem JSON có đúng schema `OrderCreated`, `quantity` là số nguyên hay `orderId` có trong database hay không. Broker có thể chấp nhận và lưu một chuỗi không phải JSON nếu topology, quyền và kích thước/giao thức đều cho phép. Bởi vậy **publisher validate trước khi gửi** là hữu ích, nhưng **consumer vẫn phải validate trước khi tạo tác động nghiệp vụ**.

### 2.1. Payload hợp lệ không đồng nghĩa giao hàng thành công

Một JSON hoàn toàn hợp lệ vẫn có thể gặp:

- Không có binding nên không được định tuyến vào queue.
- Broker từ chối publish do tài nguyên hoặc lỗi giao thức.
- Consumer đang ngừng hoạt động nên message tiếp tục chờ.
- Consumer xử lý xong nhưng mất kết nối trước khi ACK, dẫn tới redelivery.

Đó là các vấn đề thuộc **đường truyền và độ tin cậy**, được giải quyết bằng publisher confirm, mandatory return, acknowledgement, topology, retry và idempotency. **Schema validation** chỉ giải quyết câu hỏi “message có đúng định dạng và hợp đồng để xử lý không?”.

## 3. Xây dựng message contract rõ ràng

Giả sử dịch vụ đơn hàng phát sự kiện `OrderCreated`. Consumer kho cần biết mã đơn, thời điểm, danh sách sản phẩm và số lượng.

Một thông điệp **hợp lệ theo hợp đồng ví dụ**:

```json
{
  "eventId": "3a55bf60-fad5-4acc-a827-4b956067e011",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ORD-10025",
  "occurredAt": "2026-11-28T08:00:00Z",
  "items": [
    { "sku": "BOOK-101", "quantity": 2 },
    { "sku": "PEN-005", "quantity": 1 }
  ]
}
```

Message properties khi publish có thể là:

```text
exchange        = orders.events
routingKey      = order.created
contentType     = application/json
contentEncoding = UTF-8
type            = OrderCreated
messageId       = 3a55bf60-fad5-4acc-a827-4b956067e011
correlationId   = req-7f89
deliveryMode    = 2 (persistent)
```

Bảng hợp đồng phiên bản 1:

| Trường JSON | Kiểu yêu cầu | Bắt buộc? | Ràng buộc minh họa |
|---|---|---|---|
| `eventId` | String | Có | UUID hợp lệ, dùng để nhận biết sự kiện và chống xử lý trùng |
| `eventType` | String | Có | Bằng `OrderCreated` |
| `schemaVersion` | Integer | Có | Bằng `1` trong consumer ví dụ |
| `orderId` | String | Có | Không rỗng, tối đa 64 ký tự |
| `occurredAt` | String | Có | Thời điểm ISO-8601 UTC parse được, ví dụ hậu tố `Z` |
| `items` | Array | Có | Có ít nhất một phần tử, tối đa 100 phần tử trong ví dụ |
| `items[].sku` | String | Có | Không rỗng, tối đa 40 ký tự |
| `items[].quantity` | Integer | Có | Lớn hơn 0 |
| `correlationId` | String (optional) | Không | Có thể đặt ở message property; nếu có phải tuân thủ quy ước tracing |

**Chú ý:** giới hạn độ dài, số item, kiểu UUID và cách đặt tên là **quy ước cho bài học**, không phải RabbitMQ tự đặt ra cho mọi message. Các đội phát triển phải xác định và công bố hợp đồng của mình.

### 3.1. Phân biệt thiếu trường, null và giá trị rỗng

Ba payload sau đều có vấn đề đối với trường bắt buộc `orderId`, nhưng lỗi không giống nhau:

**Thiếu khóa:**

```json
{
  "eventId": "3a55bf60-fad5-4acc-a827-4b956067e011",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T08:00:00Z",
  "items": [{ "sku": "BOOK-101", "quantity": 2 }]
}
```

**Khóa có giá trị null:**

```json
{ "orderId": null }
```

**Khóa có chuỗi rỗng hoặc chỉ có khoảng trắng:**

```json
{ "orderId": "   " }
```

Nếu `orderId` bắt buộc và không được rỗng thì cả ba đều phải bị **từ chối ở bước validation**. Không tự thay bằng mã đơn mặc định như `UNKNOWN`: giá trị đó có thể tạo dữ liệu sai hoặc ghi nhầm vào đơn khác.

### 3.2. Sai kiểu dữ liệu

Những payload sau có thể **hợp lệ về cú pháp JSON** nhưng **không hợp lệ theo contract**:

```json
{ "quantity": "2" }
```

```json
{ "quantity": 2.5 }
```

```json
{ "items": { "sku": "BOOK-101", "quantity": 2 } }
```

Theo hợp đồng:

- `"2"` là **String**, không phải Integer.
- `2.5` là **Number thập phân**, không phải số nguyên.
- `items` là **Object**, không phải Array.

Một số JSON binding libraries có khả năng tự ép kiểu `"2"` thành `2`. Nếu hợp đồng yêu cầu **phân biệt chính xác kiểu JSON**, hãy tắt coercion không mong muốn hoặc validate node type trước khi mapping vào DTO.

### 3.3. Đúng kiểu nhưng sai giá trị

```json
{
  "items": [
    { "sku": "BOOK-101", "quantity": 0 }
  ]
}
```

`quantity=0` có kiểu số nguyên đúng nhưng vi phạm ràng buộc **phải dương**. Tương tự, một chuỗi thời điểm có thể đúng kiểu String nhưng không parse được thành timestamp, hoặc một `eventId` đúng kiểu String nhưng không phải UUID. Validation cần đủ cả **kiểu**, **định dạng** và **ràng buộc giá trị**.

### 3.4. JSON lỗi cú pháp và sai mã hóa

```text
{ "orderId": "ORD-10025", "items": [
```

Ví dụ trên không phải JSON hoàn chỉnh. Consumer phải bắt lỗi parse có kiểm soát. Nếu contract yêu cầu UTF-8, byte sequence không hợp lệ cũng phải bị từ chối; không dùng cơ chế thay thế ký tự lỗi khi điều đó có thể làm thay đổi mã sản phẩm hoặc mã đơn.

### 3.5. Không nên xem content-type là bằng chứng dữ liệu đúng

Publisher có thể gắn `contentType=application/json` nhưng gửi dữ liệu không phải JSON. Ngược lại, dữ liệu có thể là JSON hợp lệ nhưng thiếu content type. Consumer nên có **chính sách rõ ràng**: yêu cầu `application/json`, hỗ trợ một tập media type được phép, hoặc áp dụng fallback có giám sát để tương thích với producer cũ.

**Không tin tuyệt đối headers do producer gửi** nếu nội dung thiếu kiểm tra. Những giá trị như tenant ID, event type hoặc quyền xử lý phải được đối chiếu với nguồn xác thực và quy tắc nghiệp vụ phù hợp, đặc biệt khi nhiều ứng dụng cùng truy cập một vhost.

## 4. Tách validation thành các tầng

Validation nên xảy ra theo trình tự để phát hiện lỗi sớm, có mã lỗi rõ ràng và tránh tiêu tốn tài nguyên cho message không thể xử lý:

```mermaid
flowchart TD
    A["Nhận delivery"] --> S{"Kích thước/body hợp lệ?"}
    S -->|"Không"| Q["INVALID_SIZE"]
    S -->|"Có"| P{"Content type / UTF-8 / JSON hợp lệ?"}
    P -->|"Không"| J["INVALID_FORMAT"]
    P -->|"Có"| V{"Đúng version và cấu trúc?"}
    V -->|"Không"| X["INVALID_SCHEMA"]
    V -->|"Có"| C{"Đúng kiểu và phạm vi giá trị?"}
    C -->|"Không"| Y["INVALID_VALUE"]
    C -->|"Có"| D{"Ràng buộc nghiệp vụ?"}
    D -->|"Vi phạm có thể phản hồi nghiệp vụ"| B["Business outcome"]
    D -->|"Hợp lệ"| H["Xử lý idempotent"]
    Q --> DL["Reject / DLQ"]
    J --> DL
    X --> DL
    Y --> DL
    H --> ACK["Commit rồi ACK"]
    B --> ACK
```

| Tầng | Mục tiêu | Ví dụ |
|---|---|---|
| **Envelope** | Giới hạn kích thước, media type, encoding, version ở properties/headers | Body vượt 64 KiB, `contentType=text/plain` |
| **Syntax** | Decode UTF-8 và parse JSON | JSON thiếu ngoặc, escape sai |
| **Shape/schema** | Object/Array/String/Integer và trường bắt buộc | Thiếu `items`, `orderId` là Number |
| **Semantic** | Ràng buộc giá trị và nhất quán nội bộ | `quantity <= 0`, `eventType` sai |
| **Business** | Kiểm tra trạng thái/domain hiện tại | Không đủ hàng, đơn đã bị hủy |
| **Processing** | Ghi database, gọi dịch vụ khác, phát sự kiện tiếp theo | Database timeout, lỗi mạng |

Không nên lẫn **lỗi contract** với **lỗi nghiệp vụ bình thường**. Ví dụ:

- `quantity=-1` trong `OrderCreated`: payload sai hợp đồng → invalid message.
- `quantity=2`, nhưng kho thực tế chỉ còn 1: payload có thể **hoàn toàn hợp lệ**; kết quả nghiệp vụ là “không đủ hàng”, cần ghi trạng thái hoặc phát sự kiện từ chối giữ hàng.
- Payload đúng, nhưng database tạm thời không kết nối được: lỗi vận hành **tạm thời**, phù hợp với retry có giới hạn.

Phân loại đúng giúp tránh việc một nghiệp vụ “không đủ hàng” bị retry 100 lần dù dữ liệu chẳng thay đổi.

## 5. Chính sách từ chối dữ liệu theo loại lỗi

Consumer AMQP 0.9.1 điều khiển vòng đời delivery qua ack/reject/nack:

| Tình huống | Nhóm lỗi | Hướng xử lý thường phù hợp |
|---|---|---|
| JSON không parse được | Lỗi dữ liệu không tự sửa | Log mã lỗi an toàn; `basicReject(tag, false)` → DLQ nếu đã cấu hình |
| Thiếu `orderId` bắt buộc | Lỗi schema | Reject không requeue; giữ bản sao trong DLQ/quarantine |
| `quantity` là String thay vì Integer | Lỗi kiểu | Reject không requeue; thông báo producer sửa contract |
| `schemaVersion` chưa hỗ trợ | Sai phiên bản contract | Định tuyến đến consumer phù hợp hoặc quarantine; không retry nóng |
| Message vượt giới hạn body của contract | Dữ liệu vượt giới hạn | Reject/quarantine; điều tra publisher và ngưỡng an toàn |
| Không đủ hàng | Kết quả nghiệp vụ dự kiến | Lưu trạng thái từ chối, phát event kết quả phù hợp rồi ACK |
| Database/network timeout | Lỗi xử lý tạm thời | Retry có backoff và giới hạn; DLQ khi vượt ngưỡng |
| Lỗi khóa ngoại do message tới trước dữ liệu liên quan | Cần phân loại theo luồng nghiệp vụ | Nếu dữ liệu sẽ xuất hiện sau: retry có giới hạn; nếu bất khả thi: quarantine |
| Message đã được xử lý (`eventId` trùng) | Delivery lặp | Bỏ qua tác động đã thực hiện, ACK delivery mới |
| Lỗi không rõ nguyên nhân | Chưa phân loại | Ghi nhận context và vận hành theo chính sách lỗi; không requeue vô hạn |

### 5.1. ACK: công việc đã hoàn tất an toàn

`basicAck(tag, false)` thông báo broker có thể bỏ delivery tương ứng khỏi queue. Với message hợp lệ, ACK **sau khi** thay đổi nghiệp vụ đã commit và các bước cần thiết hoàn tất.

**Không ACK trước khi validate** hoặc trước khi commit nếu hệ thống cần bảo đảm không mất công việc. Nếu crash sau ACK nhưng trước commit, broker sẽ không tự giao lại message để bạn hoàn tất giao dịch.

Trong hệ thống có idempotency, một message đã xử lý trước đó nhưng bị redeliver có thể được ACK mà không lặp tác động nghiệp vụ.

### 5.2. Reject/nack không requeue: từ chối message không hợp lệ

`basicReject(tag, false)` hoặc `basicNack(tag, false, false)` yêu cầu broker **không đưa delivery trở lại queue nguồn**. Với queue có DLX phù hợp, message có thể được dead-letter sang queue xử lý lỗi; nếu không có tuyến dead-letter hợp lệ, message có thể bị loại bỏ.

**Đừng mặc định rằng reject đồng nghĩa “đã lưu vào DLQ”.** Cần kiểm tra DLX, routing key/binding, permissions và trạng thái queue đích.

### 5.3. Nack với requeue=true: cẩn trọng vòng lặp nóng

`basicNack(tag, false, true)` có thể đưa message vào lại queue để giao lại. Nếu payload luôn sai kiểu, các lần xử lý sau vẫn lỗi như cũ:

```text
deliver → parse error → nack(requeue=true)
        → deliver → parse error → nack(requeue=true)
        → ... vô hạn
```

Vòng lặp này làm tăng CPU, network, delivery rate, log và gây nghẽn message hợp lệ.

**Chính sách thực dụng:** lỗi dữ liệu xác định rõ → **không requeue**; lỗi tạm thời → retry với giới hạn và backoff; lỗi nghiệp vụ dự kiến → ghi nhận kết quả nghiệp vụ và ACK.

### 5.4. DLQ lưu bằng chứng, nhưng không giải quyết lỗi

DLQ là queue được thiết kế để chứa message bị dead-letter, phục vụ điều tra hoặc phát lại có kiểm soát. Khi RabbitMQ dead-letter một message, broker có thể cập nhật metadata như `x-death` để phản ánh lịch sử dead-letter.

Tuy nhiên:

- `x-death` nêu **lý do ở mức broker** (chẳng hạn `rejected`), không tự biết chi tiết “`quantity` sai kiểu”.
- Nếu cần mã validation lỗi, log/metrics có `messageId` hoặc `eventId` và correlation ID; muốn giữ thông tin kiểm tra chi tiết trong kho quarantine, cần xây quy trình riêng an toàn.
- Nếu DLX không được cấu hình, không có binding đích hoặc gặp lỗi ở luồng dead-letter, message có thể không xuất hiện trong DLQ như mong đợi.
- Một DLQ không có consumer/quy trình triage có thể tăng không giới hạn; cần cảnh báo và giới hạn lưu trữ.

### 5.5. Không nhầm broker reject với HTTP 400

Với HTTP đồng bộ, server có thể trả `400 Bad Request` hoặc `422 Unprocessable Content` ngay cho caller. Trong messaging bất đồng bộ, thời điểm consumer phát hiện invalid có thể **sau** khi publisher đã nhận publisher confirm và bên gửi đã hoàn tất luồng.

Consumer không thể “trả HTTP 400 ngược thời gian” thông qua `basicReject`. Nếu producer hoặc nghiệp vụ cần biết message bị bác bỏ, hãy thiết kế **kênh phản hồi lỗi** riêng (sự kiện kết quả, status store, thông báo cho hệ thống phát) với correlation ID và điều kiện bảo mật phù hợp.

## 6. Mẫu hợp đồng JSON với chính sách strict

Một contract đơn giản có thể được mô tả bằng JSON Schema (minh họa dựa trên JSON Schema draft 2020-12). Schema giúp publisher/consumer có chung kỳ vọng, nhưng broker không tự kiểm tra schema này.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderCreatedV1",
  "type": "object",
  "required": [
    "eventId", "eventType", "schemaVersion",
    "orderId", "occurredAt", "items"
  ],
  "properties": {
    "eventId": { "type": "string", "format": "uuid" },
    "eventType": { "const": "OrderCreated" },
    "schemaVersion": { "const": 1 },
    "orderId": { "type": "string", "minLength": 1, "maxLength": 64 },
    "occurredAt": { "type": "string", "format": "date-time" },
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 100,
      "items": {
        "type": "object",
        "required": ["sku", "quantity"],
        "properties": {
          "sku": { "type": "string", "minLength": 1, "maxLength": 40 },
          "quantity": { "type": "integer", "minimum": 1 }
        },
        "additionalProperties": false
      }
    }
  },
  "additionalProperties": false
}
```

**Lưu ý khi dùng JSON Schema:**

1. `required` chỉ nói **có mặt key**; các ràng buộc `type` và `minLength` mới bổ sung kiểm tra null, kiểu và độ dài.
2. Các keyword `format` (như `uuid`, `date-time`) có thể là **annotation** nếu validator không bật/không hỗ trợ cơ chế format assertion. Không mặc định chúng đã được kiểm tra chặt chỉ vì có trong schema.
3. `additionalProperties=false` cho phép phát hiện trường không được khai báo, phù hợp khi muốn strict; nhưng có thể gây lỗi tương thích khi producer thêm field mới. Quyết định này cần nằm trong **chính sách tiến hóa schema**.
4. `minLength` trong JSON Schema đếm độ dài chuỗi theo quy tắc của chuẩn, nhưng không tự loại bỏ chuỗi toàn khoảng trắng. Nếu `orderId="   "` không được phép, cần thêm `pattern` hoặc validation tùy chỉnh.
5. Schema chỉ kiểm tra phần **nội dung JSON**. Các tính chất như user/vhost, quyền truy cập, routing, idempotency và tồn tại của order vẫn cần kiểm tra riêng.

Có thể kiểm tra schema tự động trong pipeline CI hoặc consumer, nhưng không buộc tất cả message phải có JSON: hệ thống dùng Avro, Protobuf, AMQP 1.0 hoặc binary payload cần contract tương ứng.

## 7. Ví dụ Java: kiểm tra dữ liệu trước khi xử lý

Dưới đây là parser Java dùng Jackson để kiểm tra **kiểu JSON thực tế**, tránh nhận chuỗi `"2"` như số `2`. Ví dụ yêu cầu:

- Java phù hợp với phiên bản Jackson của dự án.
- Jackson `jackson-databind`.
- Body là UTF-8, content type đúng `application/json` theo contract lab.
- Giới hạn body **64 KiB**, tối đa 100 item.
- Mã lỗi có thể quan sát và không in toàn bộ payload ra log.

Để tránh lệ thuộc hành vi tự ép kiểu của DTO binding, ví dụ đọc `JsonNode` rồi kiểm tra từng trường.

### 7.1. Định nghĩa dữ liệu sau khi validate

```java
import java.time.Instant;
import java.util.List;

public record OrderLine(String sku, int quantity) { }

public record OrderCreated(
        String eventId,
        String orderId,
        Instant occurredAt,
        List<OrderLine> items
) { }
```

Chỉ tạo các record sau khi payload đã qua validation. Việc Java có kiểu `int` không có nghĩa Jackson mặc định luôn từ chối chuỗi `"2"` ở đầu vào; vì thế cần policy chuyển đổi kiểu rõ ràng.

### 7.2. Validation có phân loại lỗi

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

public final class OrderCreatedValidator {
    private static final ObjectMapper MAPPER = new ObjectMapper()
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
    private static final int MAX_BODY_BYTES = 64 * 1024;

    public OrderCreated parse(byte[] body, String contentType) {
        if (body == null || body.length == 0 ||
                body.length > MAX_BODY_BYTES) {
            throw new InvalidPayloadException("INVALID_SIZE",
                    "Body rỗng hoặc vượt 64 KiB");
        }

        // Lab áp dụng chính xác media type này; production có thể
        // parse media type kèm charset rồi chuẩn hóa trước khi so sánh.
        if (!"application/json".equalsIgnoreCase(contentType)) {
            throw new InvalidPayloadException("UNSUPPORTED_CONTENT_TYPE",
                    "Contract yêu cầu application/json");
        }

        final JsonNode root;
        try {
            String json = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(body)).toString();

            root = MAPPER.readTree(json);
        } catch (IOException exception) {
            throw new InvalidPayloadException("INVALID_JSON",
                    "UTF-8 hoặc cú pháp JSON không hợp lệ", exception);
        }

        if (root == null || !root.isObject()) {
            throw new InvalidPayloadException("INVALID_SCHEMA",
                    "Message root phải là object");
        }

        int schemaVersion = positiveInt(root, "schemaVersion");
        if (schemaVersion != 1) {
            throw new InvalidPayloadException("UNSUPPORTED_VERSION",
                    "Chỉ hỗ trợ schemaVersion=1");
        }

        String eventType = requiredText(root, "eventType", 50);
        if (!"OrderCreated".equals(eventType)) {
            throw new InvalidPayloadException("INVALID_EVENT_TYPE",
                    "eventType không đúng");
        }

        String eventId = requiredText(root, "eventId", 64);
        try {
            UUID.fromString(eventId);
        } catch (IllegalArgumentException exception) {
            throw new InvalidPayloadException("INVALID_EVENT_ID",
                    "eventId phải là UUID", exception);
        }

        String orderId = requiredText(root, "orderId", 64);

        final Instant occurredAt;
        try {
            occurredAt = Instant.parse(
                    requiredText(root, "occurredAt", 40));
        } catch (DateTimeParseException exception) {
            throw new InvalidPayloadException("INVALID_TIMESTAMP",
                    "occurredAt không phải thời điểm ISO-8601",
                    exception);
        }

        JsonNode itemsNode = root.path("items");
        if (!itemsNode.isArray() ||
                itemsNode.size() == 0 || itemsNode.size() > 100) {
            throw new InvalidPayloadException("INVALID_ITEMS",
                    "items phải là array với 1-100 phần tử");
        }

        List<OrderLine> lines = new ArrayList<>();
        for (JsonNode item : itemsNode) {
            if (!item.isObject()) {
                throw new InvalidPayloadException("INVALID_ITEMS",
                        "Mỗi item phải là object");
            }

            String sku = requiredText(item, "sku", 40);
            int quantity = positiveInt(item, "quantity");
            lines.add(new OrderLine(sku, quantity));
        }

        return new OrderCreated(
                eventId, orderId, occurredAt, List.copyOf(lines));
    }

    private static String requiredText(
            JsonNode object, String field, int maxLength) {

        JsonNode value = object.get(field);
        if (value == null || !value.isTextual()) {
            throw new InvalidPayloadException("INVALID_FIELD_TYPE",
                    "Thiếu hoặc sai kiểu String ở " + field);
        }

        String text = value.textValue();
        if (text.isBlank() || text.length() > maxLength) {
            throw new InvalidPayloadException("INVALID_FIELD_VALUE",
                    field + " rỗng hoặc quá dài");
        }
        return text;
    }

    private static int positiveInt(JsonNode object, String field) {
        JsonNode value = object.get(field);
        if (value == null ||
                !value.isIntegralNumber() ||
                !value.canConvertToInt()) {
            throw new InvalidPayloadException("INVALID_FIELD_TYPE",
                    "Thiếu hoặc sai kiểu Integer ở " + field);
        }

        int result = value.intValue();
        if (result <= 0) {
            throw new InvalidPayloadException("INVALID_FIELD_VALUE",
                    field + " phải lớn hơn 0");
        }
        return result;
    }
}

final class InvalidPayloadException extends RuntimeException {
    private final String code;

    InvalidPayloadException(String code, String message) {
        super(message);
        this.code = code;
    }

    InvalidPayloadException(
            String code, String message, Throwable cause) {
        super(message, cause);
        this.code = code;
    }

    public String code() {
        return code;
    }
}
```

Ở mức cấu trúc, mã trên đã từ chối **thiếu khóa**, **null**, **sai kiểu JSON**, **sai version**, **số lượng không dương** và **body vượt giới hạn**. Nhờ kiểm tra `JsonNode.isIntegralNumber()`, giá trị `"2"` và `2.5` không được tự động đổi thành số nguyên.

**Giới hạn có chủ ý của ví dụ:** chương trình chưa từ chối **mọi trường không khai báo**, chưa kiểm tra thứ tự/khả năng trùng `sku`, chưa kiểm tra quyền tenant, và chưa giới hạn độ sâu JSON ở cấp parser. Nếu contract trong Mục 6 là **strict hoàn toàn**, production cần tích hợp JSON Schema validator với chế độ xử lý `format` tương ứng, hoặc bổ sung kiểm tra unknown fields/nesting và các ràng buộc ứng dụng.

Ví dụ sử dụng API **Jackson 2.x** (`com.fasterxml.jackson.*`). Nếu dự án sử dụng Jackson 3.x với namespace/API mới, hãy dùng biến thể tương ứng và để BOM của nền tảng quản lý dependency. Trong mọi trường hợp, cần kiểm tra bằng test rằng parser từ chối cả nội dung thừa sau một JSON hợp lệ, JSON lồng quá sâu và những field trùng tên theo chính sách contract.

Với dữ liệu nghiệp vụ lớn hoặc nhiều phiên bản, nên dùng công cụ sinh/schema validation được kiểm thử và quản lý hợp đồng tập trung, thay vì để từng consumer viết logic validation riêng không nhất quán.

### 7.3. Tránh ghi payload lỗi vào log công khai

Khi validation thất bại, log dạng:

```text
consumer=inventory-reservation
messageId=3a55bf60-fad5-4acc-a827-4b956067e011
correlationId=req-7f89
errorCode=INVALID_FIELD_TYPE
field=items[0].quantity
action=REJECT_TO_DLQ
```

Thông tin trong log trên là ví dụ định dạng; parser cần bổ sung đường dẫn trường cụ thể nếu muốn hiển thị `items[0].quantity`. Không ghi trọn body vào log vì message có thể chứa địa chỉ email, số điện thoại, token hoặc dữ liệu nhạy cảm. DLQ cũng cần ACL, thời gian giữ và chính sách xử lý dữ liệu riêng.

## 8. Khai báo DLX và DLQ cho message không hợp lệ

Để minh họa cụ thể, tạo một queue đầu vào và một queue chứa message bị từ chối:

```mermaid
flowchart LR
    P["Publisher"] -->|"default exchange: routing key orders.validation.incoming"| IN[("orders.validation.incoming")]
    IN --> C["Validation consumer"]
    C -->|"ACK nếu xử lý thành công"| OK["Done"]
    C -->|"Reject(requeue=false)"| DLX{"orders.invalid.dlx"}
    DLX -->|"orders.invalid"| DLQ[("orders.invalid")]
```

> **Mô hình lab:** dùng queue đơn giản và DLX trực tiếp. Ở production, RabbitMQ khuyến nghị ưu tiên cấu hình DLX qua **policy** để có thể đổi routing mà không phải xóa/khai báo lại queue; các `x-arguments` dưới đây dùng để làm rõ topology trong ví dụ mã.

Ví dụ Java client AMQP 0.9.1:

```java
import com.rabbitmq.client.Channel;
import java.util.HashMap;
import java.util.Map;

public final class InvalidMessageTopology {
    public static void declare(Channel channel) throws Exception {
        channel.exchangeDeclare("orders.invalid.dlx", "direct", true);

        channel.queueDeclare(
                "orders.invalid", true, false, false, null);
        channel.queueBind(
                "orders.invalid", "orders.invalid.dlx", "orders.invalid");

        Map<String, Object> args = new HashMap<>();
        args.put("x-dead-letter-exchange", "orders.invalid.dlx");
        args.put("x-dead-letter-routing-key", "orders.invalid");

        channel.queueDeclare(
                "orders.validation.incoming",
                true, false, false, args);
    }
}
```

Giải thích:

1. Publisher gửi vào queue `orders.validation.incoming` qua default exchange hoặc exchange khác được bind phù hợp.
2. Consumer nhận message, chạy parser/schema validation.
3. Nếu payload sai và consumer gửi `basicReject(tag, false)`, broker áp dụng DLX của queue đầu vào.
4. Direct exchange `orders.invalid.dlx` dùng routing key `orders.invalid` để chuyển message sang queue `orders.invalid`.
5. Đội vận hành quan sát DLQ, điều tra lỗi contract, liên hệ producer và phát lại có kiểm soát khi đã sửa nguyên nhân.

**Cảnh báo topology:** nếu queue `orders.validation.incoming` đã tồn tại với arguments khác, lệnh `queueDeclare` có thể gặp `406 PRECONDITION_FAILED`. Với lab, sử dụng vhost/tên queue mới; không tự xóa queue đang chứa dữ liệu thật để đổi DLX. Ở production, dùng policy phù hợp với loại queue và quy trình thay đổi cấu hình.

**Lưu ý:** DLX là cơ chế routing của RabbitMQ; đường truyền dead-letter còn phụ thuộc đích nhận và điều kiện lưu dữ liệu. Quorum queue có tùy chọn at-least-once dead-lettering khi cấu hình đúng và đáp ứng các điều kiện cụ thể; không suy rằng **mọi** cấu hình DLX đều bảo đảm message được chuyển và lưu bền trong mọi failure mode.

## 9. Java consumer: validate trước, ack/reject sau

Mẫu xử lý ở cấp AMQP 0.9.1:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;

public final class ValidatingConsumer {
    private final OrderCreatedValidator validator =
            new OrderCreatedValidator();
    private final OrderService orderService;

    public ValidatingConsumer(OrderService orderService) {
        this.orderService = orderService;
    }

    public void start(Channel channel) throws Exception {
        channel.basicQos(10);

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();

            try {
                String contentType =
                        delivery.getProperties().getContentType();

                OrderCreated event = validator.parse(
                        delivery.getBody(), contentType);

                // Phải commit tác động nghiệp vụ và dấu idempotency
                // trước khi ACK. Hàm do ứng dụng triển khai.
                orderService.applyOnce(event);
                channel.basicAck(tag, false);

            } catch (InvalidPayloadException invalid) {
                System.err.println(
                        "Rejected invalid message: " + invalid.code());
                channel.basicReject(tag, false);

            } catch (TransientProcessingException transientFailure) {
                // Đây là chiến lược lab: chuyển lỗi tạm thời sang
                // luồng xử lý lỗi; production nên có retry/backoff.
                channel.basicNack(tag, false, false);
            }
        };

        channel.basicConsume(
                "orders.validation.incoming",
                false, callback, consumerTag -> { });
    }
}
```

Trong ví dụ, `OrderService` và `TransientProcessingException` là thành phần **do ứng dụng tự định nghĩa**; chỉ trình bày luồng xử lý. Người học cần viết logic idempotency và phân loại ngoại lệ theo nghiệp vụ thực.

**Vì sao dùng `autoAck=false`?** Vì consumer cần quyền quyết định: dữ liệu hợp lệ và xử lý thành công thì ACK, dữ liệu invalid thì reject không requeue, lỗi tạm thời thì theo retry policy. Nếu để broker `autoAck=true`, delivery có thể bị đánh dấu hoàn tất ngay khi gửi cho consumer, trước cả validation và lưu dữ liệu.

**Không dùng catch-all rồi ACK** cho mọi lỗi. Nếu handler xảy ra `NullPointerException` không được phân loại mà bạn ACK, một tác vụ hợp lệ có thể mất mà không được xử lý. Ngược lại, nếu catch-all rồi `nack(requeue=true)`, lỗi lập trình có thể tạo vòng lặp nóng. Cần có **chính sách lỗi không xác định**, báo động và kiểm soát số lần thử.

**Lưu ý vòng đời channel:** delivery tag thuộc channel nhận message. Không gọi `basicAck` trên channel khác; lỗi tag có thể đóng channel. Nếu bạn điều phối xử lý sang thread pool, phải giữ ranh giới channel, thứ tự và `multiple=false` đúng; việc dùng một `Channel` đồng thời cho nhiều thread có rủi ro về thread safety.

## 10. Spring AMQP: listener với acknowledgement thủ công

Với Spring AMQP cho RabbitMQ AMQP 0.9.1, listener có thể lấy `Message` và `Channel`, validate payload rồi chọn hành động.

### 10.1. Listener phân loại dữ liệu

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private final OrderCreatedValidator validator;
    private final OrderService orderService;

    public OrderCreatedListener(
            OrderCreatedValidator validator,
            OrderService orderService) {
        this.validator = validator;
        this.orderService = orderService;
    }

    @RabbitListener(
            queues = "orders.validation.incoming",
            ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            OrderCreated event = validator.parse(
                    message.getBody(),
                    message.getMessageProperties().getContentType());

            orderService.applyOnce(event); // Commit + idempotency.
            channel.basicAck(tag, false);

        } catch (InvalidPayloadException invalid) {
            System.err.println(
                    "Invalid event, code=" + invalid.code());
            channel.basicReject(tag, false);

        } catch (TransientProcessingException transientFailure) {
            // Chuyển đến luồng lỗi/DLQ của lab.
            // Production có thể dùng bounded retry + backoff.
            channel.basicNack(tag, false, false);
        }
    }
}
```

`@RabbitListener(ackMode="MANUAL")` cho phép listener chủ động xác nhận bằng channel. Trong cấu hình tương ứng, đừng bật broker `autoAck=true` vì khi đó message không còn chờ manual acknowledgement.

Khi dùng **acknowledge mode AUTO của Spring container** (khác broker auto-ack), framework thường ACK sau khi phương thức listener thành công và xử lý lỗi theo error handler/requeue policy. Nếu chọn cách đó, hãy cấu hình error handler để **không retry vô hạn những lỗi fatal**, và bảo đảm invalid message đi đúng tuyến DLQ. Không trộn đồng thời quy trình manual ack và một error interceptor tự ACK cùng delivery.

Để Spring có thể inject `OrderCreatedValidator` ở ví dụ, đăng ký bean (nếu ứng dụng chưa có cách đăng ký bean khác):

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ValidationBeans {
    @Bean
    OrderCreatedValidator orderCreatedValidator() {
        return new OrderCreatedValidator();
    }
}
```

`OrderService` và `TransientProcessingException` là các thành phần nghiệp vụ cần do ứng dụng triển khai; đoạn listener chỉ minh họa lựa chọn acknowledgement và policy lỗi.

### 10.2. Trường hợp converter thất bại trước khi gọi listener

Nếu listener có chữ ký:

```java
@RabbitListener(queues = "orders.validation.incoming")
public void handle(OrderCreatedDto dto) {
    // ...
}
```

Spring message converter có thể deserialize payload trước khi phương thức được gọi. Nếu conversion lỗi (JSON hỏng, sai kiểu...), **phương thức listener có thể không chạy**. Vì vậy, try/catch bên trong `handle(...)` **không đủ** để bao phủ mọi lỗi dữ liệu.

Có hai hướng:

- **Nhận raw `Message`**, tự parse/validate và manual ack/reject như ví dụ; phù hợp khi cần kiểm soát phân loại lỗi chi tiết.
- **Dùng converter + error handler của listener container**: khai báo conversion exceptions là non-retryable/fatal, cấu hình requeue/dead-letter đúng và kiểm thử bằng payload sai. Cơ chế như `ConditionalRejectingErrorHandler` và `AmqpRejectAndDontRequeueException` trong Spring Rabbit hỗ trợ từ chối các message không phù hợp, nhưng hành vi phụ thuộc phiên bản và cấu hình; phải đọc reference của phiên bản dự án đang dùng.

Một Java DTO có Bean Validation annotations (`@NotBlank`, `@NotNull`, `@Positive`...) cũng hữu ích, nhưng cần bảo đảm Bean Validation **thực sự được kích hoạt** trên đường message listener; chỉ thêm annotation vào class không làm RabbitMQ hoặc mọi message converter tự kiểm tra.

### 10.3. Chọn cách nào?

| Cách | Ưu điểm | Điều phải kiểm tra |
|---|---|---|
| Raw `Message` + validator + manual ack | Chủ động phân loại lỗi và ghi mã lỗi; dễ chọn reject theo policy | Đảm bảo mọi nhánh xử lý xác nhận đúng một lần, xử lý ngoại lệ ngoài dự kiến |
| DTO converter + container error handler | Ít boilerplate, tích hợp Spring | Lỗi xảy ra trước listener; phải cấu hình non-requeue/retry/DLQ và validator được gọi thật |
| Schema validator tích hợp vào adapter | Contract rõ ràng, có thể chia sẻ giữa các service | Tương thích schema version, hiệu năng, giới hạn payload và cách báo lỗi |
| Quarantine service riêng | Có lịch sử, workflow sửa/replay | Tăng thêm hạ tầng, cần bảo vệ dữ liệu và tránh publish lại trùng |

Trong toàn bộ trường hợp, **kết quả validation phải dẫn đến quyết định delivery rõ ràng**. Để message ở trạng thái Unacked vô thời hạn cũng không phải một chính sách lỗi.

## 11. Publisher cũng phải kiểm tra trước khi gửi

Consumer là tuyến phòng thủ cuối cùng, nhưng producer vẫn có trách nhiệm:

- Tạo message theo hợp đồng đã công bố, kiểm tra required/type/value trước khi publish.
- Điền `contentType`/`contentEncoding` và version chính xác; khi dùng JSON converter, xác minh property thực tế.
- Giữ `eventId` ổn định khi publish lại cùng sự kiện, thay vì tạo ID mới mỗi lần retry.
- Dùng publisher confirms và xử lý mandatory returns khi cần biết message được broker chấp nhận và có tuyến nhận hợp lệ.
- Không phát message quá lớn; tách blob/file lớn sang object storage và chỉ gửi tham chiếu an toàn khi phù hợp.
- Không đưa secret vào body, headers hoặc log; bảo đảm user/vhost/ACL của publisher đúng quyền.

Ví dụ publisher Java AMQP 0.9.1:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;

public final class OrderPublisher {
    public static void publish(
            Channel channel, String eventId, String json)
            throws Exception {

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .type("OrderCreated")
                        .messageId(eventId)
                        .deliveryMode(2)
                        .build();

        channel.confirmSelect();
        channel.basicPublish(
                "", "orders.validation.incoming", true,
                properties, json.getBytes(StandardCharsets.UTF_8));

        // Confirm không thay thế xử lý mandatory return nếu unroutable.
        channel.waitForConfirmsOrDie(5000);
    }
}
```

Trong ví dụ, một ứng dụng chạy thật phải đăng ký **return listener/callback** để xử lý trường hợp publish với `mandatory=true` nhưng không được route. Đồng thời phải xử lý confirm nacks, timeout và lỗi kết nối. Gọi `waitForConfirmsOrDie` chỉ chứng minh một phần đường publish, **không chứng minh consumer đã validate hoặc xử lý nghiệp vụ**.

## 12. Schema evolution: trường mới, kiểu mới và phiên bản mới

Message contract thay đổi theo thời gian; cùng một queue có thể còn message được gửi bằng phiên bản cũ.

### 12.1. Thêm trường tùy chọn

Publisher phiên bản mới thêm `salesChannel`:

```json
{
  "eventId": "3a55bf60-fad5-4acc-a827-4b956067e011",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ORD-10025",
  "occurredAt": "2026-11-28T08:00:00Z",
  "items": [{ "sku": "BOOK-101", "quantity": 2 }],
  "salesChannel": "WEB"
}
```

Nếu consumer dùng `additionalProperties=false`, field mới bị reject. Nếu contract cho phép unknown fields, consumer cũ có thể tiếp tục dùng các field mình hiểu. Lựa chọn **strict vs tolerant** phải được công bố và kiểm thử:

- **Strict:** phát hiện nhanh producer gửi sai hợp đồng, phù hợp với nơi cần thay đổi có kiểm soát.
- **Tolerant với unknown fields:** hỗ trợ tiến hóa không phá vỡ ứng dụng cũ; vẫn phải strict cho **kiểu và giá trị các trường consumer thực sự dùng**.

### 12.2. Đổi kiểu của trường đã tồn tại

Đổi `quantity` từ Integer thành String hoặc `orderId` từ String thành Object thường là **breaking change** với consumer cũ. Không nên xem đó là “thêm tính năng” tương thích ngược.

Lựa chọn an toàn hơn là tạo version mới:

```json
{
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "order": {
    "id": "ORD-10025"
  },
  "items": [
    { "sku": "BOOK-101", "quantity": 2 }
  ]
}
```

Đây chỉ là cấu trúc trích đoạn để minh họa breaking change, **không phải message v2 đầy đủ**. Khi version 2 được phát, cần công bố contract hoàn chỉnh, nâng cấp consumer, cân nhắc chạy song song v1/v2 và định tuyến tương ứng. Consumer v1 không nên tự biến dữ liệu v2 thành v1 bằng các giá trị đoán mò.

### 12.3. Message phiên bản chưa được hỗ trợ

Chính sách có thể là:

1. Nếu hệ thống có consumer hiểu v2, định tuyến sang queue/consumer tương ứng.
2. Nếu chỉ có consumer v1, **quarantine** message v2 để tránh xử lý sai.
3. Phát cảnh báo “UNSUPPORTED_VERSION” tới producer/nhóm sở hữu contract.
4. Sau khi consumer được nâng cấp và kiểm tra, phát lại message theo quy trình replay.

Đừng đặt mọi message v2 vào vòng retry vô hạn của consumer v1; nâng cấp phần mềm mới là hành động sửa nguyên nhân.

## 13. Hạn chế tải và bảo mật khi nhận message

Payload sai không chỉ do bug. Có thể có message chủ đích gây tốn CPU/bộ nhớ:

- JSON cực lớn hoặc lồng nhau quá sâu.
- Mảng `items` có hàng triệu phần tử.
- Chuỗi rất dài gây phình log/DB.
- Payload chứa secret, câu lệnh SQL hoặc ký tự điều khiển trong trường nghiệp vụ.
- Header tự nhận một tenant hoặc vai trò không được phép.

Cần kết hợp các biện pháp:

| Rủi ro | Biện pháp |
|---|---|
| Body quá lớn | Giới hạn kích thước payload ở producer và consumer; dùng broker max-message-size phù hợp khi cần |
| JSON lồng sâu | Giới hạn nesting/parser depth ở JSON library, tránh parse không kiểm soát |
| Item quá nhiều | `maxItems`/ràng buộc tương ứng; validate sớm |
| Thông điệp không hợp lệ gửi liên tục | Giới hạn tốc độ, phân quyền publish, quan sát invalid rate, ngưỡng cảnh báo |
| DLQ tăng không giới hạn | Quota/TTL/lưu trữ, cảnh báo backlog và quy trình triage |
| Dữ liệu nhạy cảm bị leak | Không log body; hạn chế quyền đọc DLQ, mã hóa vận chuyển và chính sách retention |
| Dữ liệu trùng | Idempotency theo `eventId` trong cùng giao dịch với side effect |
| Cross-tenant | Xác thực user/vhost và kiểm tra tenant dựa trên thông tin tin cậy, không chỉ header tự khai |

Hạn chế số consumer, prefetch và tài nguyên xử lý cũng là phần của chính sách này. Một queue có rất nhiều invalid message vẫn có thể chiếm CPU validation, gây áp lực lên broker và làm chậm message tốt. Việc từ chối có kiểm soát giúp không giữ một vòng retry nóng, nhưng không thay thế rate limiting và phân quyền.

## 14. Quan sát và vận hành DLQ

Với message invalid, nên lưu dữ liệu quan sát **đủ để tìm producer và quyết định xử lý**, nhưng không tiết lộ nội dung nhạy cảm.

Các metric gợi ý:

| Metric | Ý nghĩa |
|---|---|
| `messages_validated_total` | Tổng số message đã kiểm tra |
| `messages_invalid_total{reason=...}` | Số message không đạt contract, phân loại theo mã lỗi ổn định |
| `messages_rejected_total` | Số message bị reject/nack không requeue |
| `dlq_messages_ready` | Số message đang chờ trong DLQ |
| `dlq_oldest_age_seconds` | Tuổi message lâu nhất cần điều tra |
| `consumer_redeliveries_total` | Tần suất giao lại message |
| `publisher_unroutable_total` | Message không có tuyến đích, nếu có theo dõi returns |
| `schema_version_total{version=...}` | Xu hướng phiên bản được gửi/nhận |

**Lưu ý nhãn metric:** không gắn `eventId`, `orderId` hoặc message ID vào label của hệ metric dạng time-series; chúng có cardinality cao. Đưa chúng vào log/trace có chính sách truy cập phù hợp.

Vận hành DLQ theo chu trình:

1. **Phát hiện:** cảnh báo số invalid mới tăng hoặc DLQ vượt ngưỡng.
2. **Phân loại:** phân nhóm theo `errorCode`, producer, version, consumer và thời điểm bắt đầu.
3. **Tìm nguyên nhân:** mapping lỗi giữa producer/consumer, deployment mới, schema thay đổi, message converter hoặc data migration.
4. **Khắc phục:** sửa producer, bổ sung consumer hỗ trợ version, sửa contract hoặc dữ liệu nguồn.
5. **Replay có kiểm soát:** chọn message đủ điều kiện, bảo toàn `eventId` để chống trùng, giới hạn tốc độ phát lại, theo dõi confirm và kết quả xử lý.
6. **Đóng sự cố:** xác minh invalid rate giảm, DLQ được xử lý và không còn lặp lỗi.

Không dùng `purge` DLQ để “xóa dấu vết lỗi” trước khi điều tra. Purge sẽ xóa message Ready đang chờ trong queue nhưng không giải quyết nguyên nhân và không tự lưu lại nơi khác.

## 15. Bài thực hành: gửi message hợp lệ và message lỗi

**Yêu cầu:** một RabbitMQ lab riêng có AMQP 0.9.1 (ví dụ image `rabbitmq:4.4.1-management`), Java client và Jackson hoặc ứng dụng Spring AMQP. Dùng đúng queue `orders.validation.incoming` và DLQ `orders.invalid` trong **một vhost dành riêng cho lab**; nếu các tên này đã được dùng trong môi trường khác, chọn tiền tố khác để tránh xung đột.

### 15.1. Chuẩn bị topology

1. Khởi động broker và bảo đảm có connection AMQP.
2. Chạy code `InvalidMessageTopology.declare(channel)` ở Mục 8, hoặc tạo cùng topology qua Management UI.
3. Chạy listener với `autoAck=false`. Xác nhận listener và broker dùng cùng vhost.
4. Kiểm tra `orders.validation.incoming` và `orders.invalid` đều tồn tại.
5. Ghi lại `messages_ready`, `messages_unacknowledged`, `consumers` ở cả hai queue.

### 15.2. Bộ dữ liệu thử

| Test | Thay đổi so với contract hợp lệ | Kỳ vọng validation | Chính sách |
|---|---|---|---|
| T1 | Message `OrderCreated` đầy đủ | **PASS** | Thực hiện nghiệp vụ rồi ACK |
| T2 | Bỏ `orderId` | `INVALID_FIELD_TYPE` | Reject, không requeue |
| T3 | `orderId: null` | `INVALID_FIELD_TYPE` | Reject, không requeue |
| T4 | `orderId: "   "` | `INVALID_FIELD_VALUE` | Reject, không requeue |
| T5 | `items[0].quantity: "2"` | `INVALID_FIELD_TYPE` | Reject, không requeue |
| T6 | `items[0].quantity: 2.5` | `INVALID_FIELD_TYPE` | Reject, không requeue |
| T7 | `items[0].quantity: 0` | `INVALID_FIELD_VALUE` | Reject, không requeue |
| T8 | `items: {}` | `INVALID_ITEMS` | Reject, không requeue |
| T9 | `schemaVersion: 99` | `UNSUPPORTED_VERSION` | Reject/quarantine |
| T10 | JSON bị cắt dở | `INVALID_JSON` | Reject, không requeue |
| T11 | `contentType: text/plain` | `UNSUPPORTED_CONTENT_TYPE` | Reject, không requeue |
| T12 | Payload đúng nhưng `OrderService` báo DB tạm lỗi | Pass validation, lỗi processing | Retry có giới hạn hoặc chuyển luồng lỗi |

**Lưu ý:** bảng phản ánh **parser cụ thể ở Mục 7**, nên `INVALID_FIELD_TYPE` được dùng cho cả trường thiếu hoặc null. Khi xây API lỗi chuẩn của tổ chức, có thể tách thành `MISSING_FIELD`, `NULL_FIELD` và `WRONG_TYPE` nếu việc phân biệt mang lại giá trị.

### 15.3. Publish thử trong Management UI

Từ Management UI:

1. Mở **Exchanges → (AMQP default)** hoặc exchange khác đã có binding phù hợp với queue.
2. Chọn routing key `orders.validation.incoming` nếu dùng default exchange.
3. Đặt property `content_type = application/json` (tên trường trong UI có thể khác theo phiên bản).
4. Dán body JSON theo từng test và publish.
5. Quan sát console/log consumer, queue depth ở nguồn và DLQ.

Nếu bạn gửi JSON từ Java client, dùng `contentType("application/json")` và `UTF-8` giống Mục 11. Đừng lấy mỗi việc UI hiện “publish succeeded” làm bằng chứng message hợp lệ: consumer còn phải chạy validation.

### 15.4. Kết quả cần quan sát

Với T1:

```text
source queue: message được giao, xử lý rồi ACK
DLQ: không có message T1 do validation reject
database: ghi nhận đúng một tác động nghiệp vụ theo eventId
```

Với T2–T11, nếu DLX/binding được cấu hình và hoạt động:

```text
consumer log: có mã lỗi phù hợp
source queue: message invalid không nằm lại để retry vô hạn
DLQ: có message được dead-letter để điều tra
business database: không có tác động nghiệp vụ từ message invalid
```

Với T12, cần kiểm tra chính sách retry/backoff hoặc DLQ của lỗi xử lý tạm thời; đừng quy lỗi DB thành `INVALID_JSON`. Nếu không có cấu hình retry, mã consumer minh họa sẽ `nack(requeue=false)` và chuyển thẳng vào DLQ của lab.

### 15.5. Kiểm tra lỗi DLQ và bảo mật

1. Thử cấu hình DLX không có binding đích trong **lab cô lập** để hiểu tại sao không thể mặc định mọi rejected message được giữ bền.
2. Kiểm tra log không chứa body đầy đủ.
3. Xác nhận user chỉ có quyền cần thiết trên đúng vhost.
4. Thử publish thêm một field không được parser kiểm tra; đối chiếu với JSON Schema strict ở Mục 6 và thảo luận khi nào phải bật từ chối unknown field.
5. Ghi nhận nếu producer sửa lỗi payload rồi publish lại bằng **eventId cũ**, consumer vẫn phải giữ idempotency.

## 16. Câu hỏi tự kiểm tra và tình huống thiết kế

1. Broker đã xác nhận publisher confirm; điều đó chứng minh `quantity` là số nguyên dương chưa? Vì sao?
2. Vì sao `"quantity": "2"` và `"quantity": 2` không tương đương khi contract yêu cầu strict JSON typing?
3. Đâu là khác biệt giữa thiếu field, field null và field rỗng? Khi nào có thể dùng default?
4. Một payload sai schema được `basicNack(tag, false, true)` liên tục. Những rủi ro vận hành nào xuất hiện?
5. Tại sao `basicReject(tag, false)` không tự bảo đảm đã lưu message vào DLQ?
6. Không đủ hàng có nên bị đánh dấu “invalid message” không? Nêu quy trình ghi nhận kết quả nghiệp vụ.
7. Lỗi deserialize xảy ra trước khi vào `@RabbitListener` có được catch trong thân listener không? Cách xử lý phù hợp?
8. Khi publisher thêm một field tùy chọn, contract strict `additionalProperties=false` ảnh hưởng thế nào đến consumer cũ?
9. Mất ACK sau khi commit database có thể dẫn đến điều gì? Idempotency ngăn sai lệch ra sao?
10. Khi DLQ tăng rất nhanh, bạn sẽ kiểm tra metric, log và producer version nào trước?

Tình huống: Một consumer kho nhận `OrderCreated` nhưng `items[0].quantity="3"`. Dev A đề xuất parse chuỗi thành Integer để “không mất đơn”; dev B đề xuất reject vì producer vi phạm contract. Cần trả lời theo **hợp đồng đã công bố** và mức độ kiểm soát dữ liệu: nếu contract yêu cầu integer, ép kiểu ngầm có thể che giấu lỗi producer và tạo tiền lệ sai; nếu cần tương thích có chủ đích, hãy định nghĩa **migration policy theo version**, kiểm thử và đo số message được chuẩn hóa, chứ không âm thầm đổi kiểu ở tất cả consumer.

## 17. Checklist trước khi đưa consumer vào môi trường thật

- [ ] Contract có tên event, version, required fields, kiểu, giới hạn và ý nghĩa nghiệp vụ.
- [ ] Producer và consumer cùng hiểu chính sách unknown fields, null và coercion.
- [ ] Consumer kiểm tra content type, encoding, JSON/schema, phạm vi và quan hệ giữa các trường.
- [ ] Parser có giới hạn size/depth và an toàn với input không tin cậy.
- [ ] Lỗi validation được phân loại khác lỗi nghiệp vụ dự kiến và lỗi hạ tầng tạm thời.
- [ ] Message invalid không bị requeue vô hạn.
- [ ] Reject/nack không requeue đi qua DLX/DLQ đã được cấu hình và kiểm thử.
- [ ] Có cảnh báo và quy trình triage/replay DLQ; retention, quota và quyền truy cập phù hợp.
- [ ] ACK chỉ sau khi xử lý cần thiết thành công; message trùng được xử lý idempotently.
- [ ] Publisher confirm/returns được giám sát, nhưng không bị hiểu nhầm là validation.
- [ ] Log lỗi có mã lỗi và correlation ID, không rò rỉ payload nhạy cảm.
- [ ] CI có contract tests với payload thiếu field, null, sai kiểu, version mới và oversized.
- [ ] Spring listener xử lý cả lỗi message converter trước callback.
- [ ] Đã diễn tập retry, redelivery, message trùng và tình huống DLQ không nhận được.

## 18. Tổng kết và tài liệu tham khảo

**Bốn điều cần ghi nhớ:**

1. **RabbitMQ chuyển thông điệp; ứng dụng kiểm tra hợp đồng dữ liệu.** Exchange, queue và binding không thay thế schema validation.
2. **Thiếu trường, null, sai kiểu, sai version và sai giá trị có thể đều là lỗi contract** nhưng cần mã lỗi phân loại rõ để sửa producer và giám sát.
3. **Invalid message thường phải reject không requeue**, rồi lưu có kiểm soát ở DLQ/quarantine khi đã cấu hình. Lỗi tạm thời cần retry/backoff có giới hạn; lỗi nghiệp vụ bình thường cần kết quả nghiệp vụ riêng.
4. **ACK và publisher confirm thuộc hai giai đoạn khác nhau.** Chúng không chứng minh JSON đúng hay consumer đã xử lý một cách idempotent nếu ứng dụng chưa có kiểm tra tương ứng.

Tài liệu kỹ thuật có thể tra cứu theo đúng phiên bản đang sử dụng:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basicAck`, `basicReject`, `basicNack`, publisher confirm.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): điều kiện dead-letter, DLX, routing và lưu ý về policy.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): properties, consumer callback, acknowledgements và channel.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue lifecycle, message limits và các loại queue.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): poison message handling và dead-lettering của quorum queue.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): lỗi listener, `ConditionalRejectingErrorHandler` và non-requeue exceptions.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `@RabbitListener`, converters và acknowledge modes.
- [JSON Schema Specification](https://json-schema.org/specification): tài liệu chuẩn để định nghĩa và kiểm tra JSON contract.

Một hệ thống nhắn tin bất đồng bộ đáng tin cậy cần cả **đường truyền đúng** và **dữ liệu đúng**. Khi consumer validate nghiêm ngặt, phân loại lỗi chính xác và từ chối message theo chính sách quan sát được, RabbitMQ mới giúp các dịch vụ mở rộng mà không để payload lỗi âm thầm làm hỏng nghiệp vụ.
