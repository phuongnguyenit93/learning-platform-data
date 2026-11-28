# Cấu trúc thông báo với định danh sự kiện, thời điểm và phiên bản

Một hệ thống quản lý đơn hàng chạy tác vụ xuất báo cáo bất đồng bộ. Khi báo cáo hoàn tất, service gửi webhook tới ứng dụng đối tác. Mạng chập chờn khiến cùng thông báo được gửi hai lần. Trong lúc đó, một sự kiện `order.updated` mới có thể đến trước một sự kiện cũ vì broker giao lại không theo thứ tự. Nếu consumer chỉ nhìn chuỗi `"Đơn hàng đã thay đổi"` mà không biết **sự kiện nào**, **xảy ra khi nào**, **thuộc phiên bản nào** và **đối tượng nào**, nó khó phân biệt bản sao với sự kiện mới và có thể cập nhật dữ liệu sai.

Một **thông báo sự kiện** có cấu trúc không chỉ chứa dữ liệu nghiệp vụ; nó còn cần một **envelope (phần bao thông tin)** mô tả danh tính, ngữ cảnh và hợp đồng của sự kiện. Bài này tập trung vào ba nhóm thông tin đặc biệt quan trọng:

1. **Định danh sự kiện:** nhận diện *một sự kiện cụ thể*, giữ ổn định qua mọi lần phát lại và giao lại.
2. **Thời điểm:** diễn đạt *khi nào nghiệp vụ diễn ra* và tách bạch với lúc thông báo được ghi, gửi hoặc nhận.
3. **Phiên bản:** phân biệt *phiên bản schema* với *phiên bản trạng thái tài nguyên / thứ tự thay đổi*; không lấy timestamp thay thế version.

Bài thuộc chương **Tác vụ dài, bất đồng bộ và webhook** của module `INTEGRATION_API_FUNDAMENTALS`, nơi API được xem như **hợp đồng giao tiếp giữa các hệ thống**. Thiết kế envelope cần kết hợp HTTP request-response, schema dữ liệu, tương thích giữa producer/consumer, bảo mật webhook, idempotency, độ tin cậy, hiệu năng và khả năng quan sát.

Các domain `example.test`, event type, header và schema minh họa dưới đây chỉ là **quy ước của API giả định**. Khi nhắc đến CloudEvents, bài sẽ chỉ rõ thành viên thuộc đặc tả CloudEvents; các extension tự thiết kế không được ngộ nhận là thuộc chuẩn.

## 1. Phân biệt tác vụ, sự kiện, thông báo và lần giao

Bốn khái niệm có liên quan nhưng không đồng nhất:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Job / task** | Tài nguyên thể hiện công việc có vòng đời riêng | `job_72` xuất báo cáo đơn hàng |
| **Domain event** | Một sự thật nghiệp vụ đã xảy ra | Báo cáo `job_72` hoàn tất |
| **Event notification** | Biểu diễn sự kiện gửi qua broker/webhook | JSON chứa `eventId`, `type`, `occurredAt` và `data` |
| **Delivery attempt** | Một lần thử truyền thông báo tới consumer | Webhook gửi lúc 10:02, retry lúc 10:03 |

Một job có thể tạo nhiều event: `job.queued`, `job.started`, `job.completed`. **Mỗi sự kiện khác nhau phải có định danh sự kiện khác nhau**. Ngược lại, cùng một event `job.completed` có thể được giao ba lần qua webhook; **cả ba deliveries phải tham chiếu cùng event ID** nếu chúng là bản gửi lại của một sự kiện.

```mermaid
flowchart TD
    J["Job job_72"] --> E1["Event evt_001: job.queued"]
    J --> E2["Event evt_002: job.started"]
    J --> E3["Event evt_003: job.completed"]
    E3 --> D1["Delivery attempt 1: timeout"]
    E3 --> D2["Delivery attempt 2: HTTP 503"]
    E3 --> D3["Delivery attempt 3: HTTP 204"]
```

Đặc điểm quan trọng là **event ID bền vững qua delivery retry**; `jobId` cũng bền vững nhưng có chức năng **định danh job**, không định danh lần thay đổi. Delivery attempt có thể có ID riêng để theo dõi vận hành, nhưng không được thay thế event ID.

## 2. Vì sao chỉ có tên sự kiện và payload là chưa đủ?

Giả sử một webhook chỉ có:

```json
{
  "event": "order.shipped",
  "orderId": "ord_2048"
}
```

Consumer không biết:

- Đây là lần đầu thấy sự kiện hay là webhook retry?
- `ord_2048` thuộc tenant và source nào?
- “Shipped” được ghi nhận lúc nào? Khi nào thông báo được phát?
- Có sự kiện `order.delivered` mới hơn đã xử lý trước đó hay không?
- Payload đang theo phiên bản schema nào?
- Định dạng dữ liệu thay đổi có làm consumer cũ hiểu nhầm không?
- Có cần lấy trạng thái hiện tại từ API thay vì tin một event đến muộn không?

Một **envelope nhất quán** giúp giải quyết những câu hỏi này. Tuy nhiên, envelope **không tự bảo đảm an toàn**: consumer vẫn phải xác minh webhook, kiểm tra quyền dữ liệu, chống duplicate và xử lý sai thứ tự theo hợp đồng.

## 3. Envelope đề xuất: metadata tách khỏi data

Ví dụ sự kiện một đơn chuyển sang trạng thái shipped:

```json
{
  "eventId": "evt_8f76a6d2",
  "source": "order-service",
  "type": "order.shipped",
  "subject": "orders/ord_2048",
  "occurredAt": "2026-11-27T08:10:04.125Z",
  "publishedAt": "2026-11-27T08:10:04.310Z",
  "schemaVersion": "1.0",
  "resourceVersion": 18,
  "correlationId": "corr_checkout_2048",
  "tenantId": "tenant_A",
  "data": {
    "orderId": "ord_2048",
    "status": "shipped",
    "shipmentId": "shp_501",
    "carrierCode": "carrier_example"
  }
}
```

Đây là **schema ứng dụng tự định nghĩa**, không phải một JSON chuẩn bắt buộc. Những tên như `eventId`, `publishedAt`, `resourceVersion` và `tenantId` phải được tài liệu hóa cụ thể.

### Nhóm trường và chức năng

| Trường | Ví dụ | Dùng cho |
|---|---|---|
| `eventId` | `evt_8f76a6d2` | Nhận diện event duy nhất trong scope, chống xử lý lại |
| `source` | `order-service` | Nguồn phát / namespace danh tính |
| `type` | `order.shipped` | Ý nghĩa nghiệp vụ của event |
| `subject` | `orders/ord_2048` | Đối tượng mà event nói tới |
| `occurredAt` | RFC 3339 timestamp | Thời điểm sự kiện nghiệp vụ được ghi nhận |
| `publishedAt` | RFC 3339 timestamp | Thời điểm producer/relay phát message theo policy |
| `schemaVersion` | `1.0` | Phiên bản **cấu trúc thông điệp** |
| `resourceVersion` | `18` | Phiên bản trạng thái/chuỗi thay đổi của resource |
| `correlationId` | `corr_checkout_2048` | Liên kết event với luồng nghiệp vụ |
| `tenantId` | `tenant_A` | Ngữ cảnh phân vùng dữ liệu, không tự cấp quyền |
| `data` | Object sự kiện | Dữ liệu nghiệp vụ của loại event đó |

Nếu consumer chỉ xử lý `order.shipped` để bật nút “Theo dõi vận chuyển”, nó cần `type` và `data`. Nếu consumer lưu projection trạng thái đơn, nó còn cần **ID, version và quy tắc thứ tự**. Nếu consumer nhận lại cùng webhook, nó cần **event ID để dedupe**.

**Không đưa trạng thái giao nhận (`deliveryAttempt`, `deliveredAt`) vào định danh logic của sự kiện** theo cách khiến mỗi lần retry trở thành “event mới”. Có thể đưa những trường đó vào envelope vận chuyển riêng, header hoặc log giao nhận, nhưng phải giữ tính bất biến của event gốc.

## 4. Định danh sự kiện: eventId, source và tính duy nhất

Một `eventId` cần nhận diện **một occurrence cụ thể**. Không có một kiểu ID bắt buộc: producer có thể dùng UUID ngẫu nhiên, ULID hoặc ID từ kho sự kiện, miễn phù hợp hợp đồng và tính duy nhất.

### Phạm vi duy nhất

Hai lựa chọn thiết kế thường gặp:

1. **Global event ID:** mọi event trong một nền tảng có ID duy nhất toàn cục.
2. **Unique trong từng source:** cặp **`(source, eventId)`** duy nhất.

Cả hai có thể hoạt động nếu producer/consumer thống nhất. Với CloudEvents, yêu cầu danh tính là **`source + id`** xác định một event duy nhất trong phạm vi nguồn. Với envelope tự định nghĩa, không được mặc định tất cả hệ thống đối tác dùng cùng scope.

### Ba trường hợp phải phân biệt

| Tình huống | `eventId` | `subject` | Cách hiểu |
|---|---|---|---|
| Webhook retry cùng `order.shipped` | **Giữ nguyên** | `orders/ord_2048` | Bản giao lại cùng event |
| `order.shipped` rồi `order.delivered` | **Khác nhau** | Có thể **giống nhau** | Hai sự kiện nghiệp vụ khác |
| Hai đơn cùng chuyển shipped | **Khác nhau** | **Khác nhau** | Hai đối tượng và hai sự kiện |

**Không dùng `orderId` làm `eventId`**. Một đơn có nhiều lần thay đổi; dùng ID đơn để dedupe sẽ khiến consumer bỏ sót các sự kiện hợp lệ đến sau.

### Có thể dùng hash payload làm eventId không?

Không nên mặc định. Hai sự kiện khác nhau có thể có payload giống nhau (ví dụ hai lần cảnh báo cùng nội dung); cùng sự kiện có thể được serialization khác whitespace hoặc định dạng JSON. Nếu dùng content-based ID phải có **ngữ nghĩa và canonicalization rõ ràng**. Một event ID được producer phát ra và giữ ổn định thường dễ hiểu hơn.

## 5. Event ID khác request ID, delivery ID và business operation ID

Ví dụ một thao tác đặt hàng:

```text
HTTP request ID:       req_71
Business operation ID: checkout_2048
Resource ID:           ord_2048
Event ID:              evt_8f76a6d2
Webhook delivery ID:   del_991
Trace ID:              73b2c5... (theo tracing system)
```

Các ID trả lời những câu hỏi khác nhau:

- **Request ID:** lần gọi HTTP nào được ghi log?
- **Business operation ID:** ý định nghiệp vụ nào cần idempotency xuyên nhiều request?
- **Resource ID:** tài nguyên nào được tạo hoặc thay đổi?
- **Event ID:** sự kiện nào đã xảy ra?
- **Delivery ID:** lần thử gửi notification nào?
- **Trace ID:** các span kỹ thuật nào thuộc cùng một chuỗi thực thi?

Một request có thể tạo **nhiều event**. Một event có thể được gửi qua **nhiều deliveries** tới **nhiều subscriber**. **Không lấy request ID để dedupe event**: request có thể tạo nhiều thay đổi; event có thể được phát lại sau khi request ban đầu kết thúc rất lâu.

## 6. Type và subject: “điều gì xảy ra” và “với ai”

`type` nên diễn đạt một **sự kiện quá khứ đã xảy ra**, ví dụ:

```text
order.created
order.shipped
order.cancelled
payment.capture.succeeded
report.export.completed
report.export.failed
```

Tên type cần có ngữ nghĩa rõ: `order.shipped` nên thể hiện trạng thái đã được xác nhận theo domain, không phải chỉ “đã gửi lệnh tới hãng vận chuyển”. Nếu sự kiện chỉ diễn đạt ý định hoặc lệnh, tên và contract phải thể hiện điều đó, ví dụ `shipping.requested`.

### Không dùng event type cho tất cả trạng thái

**Không tốt:** dùng duy nhất `order.changed` rồi yêu cầu consumer đoán từ một số field tùy ý.

**Hợp lý khi phù hợp:** dùng loại event rõ cho nghiệp vụ quan trọng, hoặc một event `order.updated` có payload mô tả **bản thay đổi/phiên bản** được chuẩn hóa. Trọng tâm là consumer biết **đây là fact hay command**, có thể suy ra trạng thái nào và phải cập nhật ra sao.

### Subject không phải quyền truy cập

`subject: "orders/ord_2048"` giúp nhận diện đối tượng nhưng **không chứng minh subscriber có quyền xem đơn đó**. Producer phải giới hạn subscription theo tenant, event type và trường dữ liệu; receiver cần xác thực nguồn và xử lý dữ liệu theo phạm vi được cấp.

## 7. Thời điểm: occurredAt, recordedAt, publishedAt, receivedAt

Một event có thể trải qua nhiều mốc thời gian:

```mermaid
flowchart LR
  A["Nghiệp vụ xảy ra<br/>occurredAt"] --> B["Ghi event/outbox<br/>recordedAt"]
  B --> C["Relay phát message<br/>publishedAt"]
  C --> D["Consumer nhận<br/>receivedAt"]
  D --> E["Consumer xử lý xong<br/>processedAt"]
```

Không phải mọi API đều cần công bố tất cả mốc. Tuy nhiên phải tránh gộp một trường `timestamp` mơ hồ khi consumer cần phân biệt.

| Mốc | Ai xác lập | Ý nghĩa | Có nên để trong event body? |
|---|---|---|---|
| `occurredAt` | Domain/producer | Thời điểm sự kiện nghiệp vụ được ghi nhận | Thường có ích |
| `recordedAt` | Event store/DB | Khi event được ghi bền vững | Tùy kiến trúc |
| `publishedAt` | Producer/relay | Khi lần phát được ghi nhận | Tùy hợp đồng; nếu per-delivery thì nên để metadata giao nhận |
| `deliveredAt` | Delivery infrastructure | Khi một attempt gửi tới subscriber | Thường nằm trong delivery logs/metadata |
| `receivedAt` | Consumer | Khi receiver nhận event | Consumer tự ghi, không tin producer |
| `processedAt` | Consumer | Khi event đã được xử lý bền vững | Consumer tự ghi |

**Quan trọng:** nếu `publishedAt` thay đổi sau mỗi retry, việc đặt nó trong **event body bất biến** sẽ làm payload không còn bất biến. Hãy quyết định `publishedAt` là “lần publish đầu tiên của event” và giữ ổn định, hoặc di chuyển timestamp theo attempt sang **delivery metadata** riêng.

### Độ trễ giao nhận

Giả sử:

```text
occurredAt:  2026-11-27T08:10:04.125Z
recordedAt:  2026-11-27T08:10:04.180Z
publishedAt: 2026-11-27T08:10:04.310Z
receivedAt:  2026-11-27T08:10:06.140Z
processedAt: 2026-11-27T08:10:06.300Z
```

Từ đó có thể tính latency phát và xử lý để giám sát. Nhưng phép trừ timestamp từ **hai máy khác nhau** có thể bị sai nếu đồng hồ không đồng bộ; cần đo bằng clock đáng tin, lưu nhận định về độ lệch và không coi một kết quả âm là “sự kiện quay ngược thời gian”.

## 8. Định dạng timestamp: ISO 8601 / RFC 3339 và múi giờ

Đối với API trao đổi thời điểm tuyệt đối, nên dùng định dạng **RFC 3339 date-time** có offset rõ ràng, thường chuẩn hóa về UTC:

```text
2026-11-27T08:10:04Z
2026-11-27T08:10:04.125Z
2026-11-27T15:10:04+07:00
```

Ba giá trị ví dụ có thể biểu diễn cùng thời điểm nếu quy đổi đúng. Tránh chuỗi thiếu timezone:

```text
2026-11-27 08:10:04
27/11/2026 08:10
```

Các chuỗi này phụ thuộc cách hiểu khu vực và có thể gây sai trong consumer quốc tế.

### Quy tắc hợp đồng nên xác định

1. **Timezone:** UTC với hậu tố `Z` hoặc offset rõ ràng.
2. **Precision:** giây, mili giây hay microsecond; không giả định `.123` luôn có.
3. **Ý nghĩa thời gian:** xảy ra, được ghi hay được gửi?
4. **Khoảng chấp nhận:** timestamp tương lai/quá cũ có hợp lệ cho loại event này không?
5. **Cách parse:** dùng thư viện chuẩn; không so sánh chuỗi tùy ý khi format/offset khác nhau.
6. **Hiển thị:** consumer có thể chuyển sang múi giờ người dùng, nhưng không được làm mất giá trị máy.

**Timestamp không bảo đảm thứ tự nhân quả**. Hai service có đồng hồ lệch; hai event có cùng timestamp; relay cũng có thể gửi event sau trước event trước.

## 9. Ba loại “version” phải tách biệt

Một trường `version` không có định nghĩa là nguồn gây lỗi phổ biến. Có ít nhất ba lớp:

| Loại phiên bản | Ví dụ | Trả lời câu hỏi | Ai quản lý |
|---|---|---|---|
| **Schema version** | `schemaVersion: "1.0"` | Envelope/payload này phải được parse theo cấu trúc nào? | Producer + schema contract |
| **Resource / aggregate version** | `resourceVersion: 18` | Đây là thay đổi thứ mấy của đơn này theo mô hình versioning? | Domain/state store |
| **Protocol/specification version** | CloudEvents `specversion: "1.0"` | Message theo phiên bản **chuẩn envelope** nào? | Đặc tả giao thức |

Ngoài ra còn có `apiVersion` (phiên bản public REST API), `businessRuleVersion` (nếu nghiệp vụ thật sự cần) và `trace/span version`. **Chúng không tự đồng nhất**.

### SchemaVersion không quyết định thứ tự

Hai event:

```json
{"eventId":"evt_101","subject":"orders/ord_2048","schemaVersion":"2.0","resourceVersion":17}
```

```json
{"eventId":"evt_102","subject":"orders/ord_2048","schemaVersion":"1.0","resourceVersion":18}
```

Có thể producer phát bản schema 1.0 cho subscriber cũ ở thay đổi mới hơn; **resourceVersion 18 mới hơn 17**, dù `schemaVersion` lại nhỏ hơn. Consumer không được so sánh schemaVersion để quyết định trạng thái đơn nào mới hơn.

### ResourceVersion không thay thế eventId

Hai event khác type có thể tham chiếu cùng resource version nếu chính sách producer phát nhiều facts từ một transaction. Nếu hệ thống cần một thứ tự **từng event** trên aggregate, phải định nghĩa `aggregateSequence` riêng và quy tắc cấp số duy nhất. Không giả định mỗi event luôn làm tăng `resourceVersion` đúng một đơn vị trừ khi contract cam kết như vậy.

## 10. Sequence / resourceVersion và thông báo sai thứ tự

Giả sử order state được cập nhật:

```text
Resource ord_2048
version 17: confirmed
version 18: shipped
version 19: delivered
```

Producer phát:

```json
{
  "eventId":"evt_ship_18",
  "type":"order.shipped",
  "subject":"orders/ord_2048",
  "resourceVersion":18,
  "data":{"status":"shipped"}
}
```

```json
{
  "eventId":"evt_deliver_19",
  "type":"order.delivered",
  "subject":"orders/ord_2048",
  "resourceVersion":19,
  "data":{"status":"delivered"}
}
```

Broker có thể giao version 19 **trước** version 18. Nếu consumer cập nhật projection mỗi lần thấy event mà không kiểm tra phiên bản, trạng thái sẽ bị **lùi từ delivered về shipped**.

### Snapshot event và delta event cần cách xử lý khác

- **Snapshot / state-after event:** nếu event chứa **trạng thái đầy đủ có đủ ý nghĩa** tại `resourceVersion`, consumer có thể áp dụng phiên bản mới hơn, bỏ phiên bản cũ hơn, tùy contract.
- **Delta event:** event chứa “tăng số lượng tồn kho thêm 3”, “chuyển +1 lượt sử dụng”. Nếu thiếu version 18 mà nhận version 19, consumer **không thể an toàn bỏ qua delta 18**; cần buffer, replay/rebuild hoặc truy vấn trạng thái authoritative.

Chỉ dùng:

```typescript
if (incoming.resourceVersion > stored.resourceVersion) {
  stored.status = incoming.data.status;
}
```

là hợp lý cho **một số state-after projection**, nhưng **không hợp lệ mặc định cho mọi event delta**.

### Khi cần phát hiện gap

Nếu producer cam kết sequence liên tục theo aggregate, consumer có thể:

```text
expected = lastAppliedSequence + 1

incoming == expected  -> áp event
incoming <= last       -> duplicate/out-of-order cũ; kiểm tra event ID
incoming > expected    -> còn gap, cần buffer/replay/resync
```

Nếu hệ thống không cam kết mỗi thay đổi phát một event hoặc có filter theo subscription, **gap có thể hợp lệ**. Phải tài liệu hóa mô hình sequence và projection trước khi dùng gap detection.

## 11. Timestamps không phải khóa sắp xếp đáng tin cậy

Một lỗi thường thấy:

```typescript
if (event.occurredAt > current.lastEventTime) {
  apply(event);
}
```

Đoạn này có thể sai khi:

- Hai event có cùng timestamp do precision thấp.
- Đồng hồ của hai producer lệch nhau.
- Event được ghi sau nhưng `occurredAt` nói đến thời điểm nghiệp vụ trước đó.
- Relay publish muộn hoặc retry.
- Một bước trong saga tạo event với thời điểm khác thứ tự commit.
- Consumer nhận snapshot mới từ nguồn khác.

**Nếu thứ tự ảnh hưởng tính đúng**, nên có sequence/version **được cấp bởi một nguồn có trách nhiệm cho phạm vi thứ tự đó**, ví dụ transaction trên aggregate, log offset có phạm vi partition được công bố, hoặc vector/version thích hợp cho hệ đa chủ. Timestamp dùng cho **ngữ nghĩa thời gian và quan sát**, không tự bảo đảm causal order.

Không lấy **Kafka offset của một partition** để suy ra thứ tự toàn bộ hệ thống nếu event nằm nhiều partition. Nếu cần thứ tự per-order, cần cấu hình partition/key hoặc versioning phù hợp và hiểu rằng redelivery vẫn có thể xảy ra.

## 12. Phân biệt event schema với cấu trúc giao nhận

Một webhook gửi JSON có thể được chia thành:

```mermaid
flowchart TB
  A["HTTP delivery envelope"] --> H["Method POST, URL, headers, signature, attempt"]
  A --> B["Event envelope (ổn định)"]
  B --> C["eventId, source, type, subject"]
  B --> D["occurredAt, schemaVersion, resourceVersion"]
  B --> E["data: payload nghiệp vụ"]
```

- **HTTP delivery metadata:** request URL, signature, timestamp ký, delivery attempt, retry schedule, HTTP status.
- **Event envelope:** danh tính/sự kiện; nên giữ bất biến khi retry.
- **Event payload (`data`):** dữ liệu cụ thể của event type.

Tách ba lớp giúp consumer **dedupe theo event ID**, kiểm tra chữ ký theo **delivery request**, và chọn schema parser dựa vào **event type + schema version**, không trộn thông tin vận chuyển vào model nghiệp vụ.

## 13. CloudEvents: một chuẩn envelope phổ biến

**CloudEvents 1.0** là một đặc tả giúp trao đổi event metadata nhất quán. Những thuộc tính context **bắt buộc** trong CloudEvents gồm:

| Thuộc tính | Vai trò |
|---|---|
| `specversion` | Phiên bản CloudEvents, ví dụ `"1.0"` |
| `id` | ID duy nhất của event trong phạm vi `source` |
| `source` | URI-reference mô tả nguồn của sự kiện |
| `type` | Loại sự kiện |

Các thuộc tính **không bắt buộc** gồm `subject`, `time`, `datacontenttype` và `dataschema`. `data` là nội dung event nếu có. CloudEvents không yêu cầu mọi event luôn có payload.

### Structured JSON mode

```http
POST /webhooks/events HTTP/1.1
Content-Type: application/cloudevents+json
X-Webhook-Timestamp: 1795767004
X-Webhook-Signature: <signature-value>

{
  "specversion": "1.0",
  "id": "evt_8f76a6d2",
  "source": "/services/order",
  "type": "com.example.order.shipped",
  "subject": "orders/ord_2048",
  "time": "2026-11-27T08:10:04.125Z",
  "datacontenttype": "application/json",
  "dataschema": "https://api.example.test/event-schemas/order-shipped/1-0.json",
  "data": {
    "orderId": "ord_2048",
    "status": "shipped",
    "resourceVersion": 18
  }
}
```

Ví dụ trên là **CloudEvents structured mode** với media type `application/cloudevents+json`; header `X-Webhook-*` là **quy ước chữ ký của hệ thống ví dụ**, không phải trường bắt buộc của CloudEvents.

**Lưu ý quan trọng:** `specversion: "1.0"` là phiên bản **đặc tả CloudEvents**, không phải version schema của sự kiện `order.shipped`. `dataschema` có thể chỉ tới tài liệu schema riêng; `resourceVersion` ở đây là **field nghiệp vụ bên trong `data`**. Nếu hệ thống cần `schemaVersion` riêng, có thể định nghĩa nó trong hợp đồng phù hợp; không được gọi đó là thuộc tính bắt buộc CloudEvents.

### Binary mode (metadata trong header)

CloudEvents cũng có cách bind HTTP khác: đặt metadata trong `ce-*` headers, body là event data:

```http
POST /webhooks/events HTTP/1.1
Content-Type: application/json
ce-specversion: 1.0
ce-id: evt_8f76a6d2
ce-source: /services/order
ce-type: com.example.order.shipped
ce-subject: orders/ord_2048
ce-time: 2026-11-27T08:10:04.125Z

{"orderId":"ord_2048","status":"shipped","resourceVersion":18}
```

Trong binary mode, `Content-Type` mô tả **body data**, còn metadata CloudEvents nằm ở headers. Khi nhận webhook, consumer phải biết **binding/mode được hỗ trợ**; không áp parser structured JSON vào binary body hoặc ngược lại.

**Không bắt buộc dùng CloudEvents** cho mọi API; một envelope riêng cũng hợp lệ khi có contract rõ. Nếu chọn CloudEvents, hãy tuân thủ semantics của các trường chuẩn thay vì đổi nghĩa `id`, `source` hoặc `time`.

## 14. Chọn giữa envelope tự định nghĩa và CloudEvents

| Tiêu chí | Envelope riêng | CloudEvents |
|---|---|---|
| Tên trường | Tự chọn `eventId`, `occurredAt`... | Dùng `id`, `source`, `type`, `specversion`... |
| Khả năng dùng công cụ chung | Phụ thuộc hệ thống tích hợp | Có hệ sinh thái tooling/bindings phù hợp |
| Kiểm soát quy tắc domain | Linh hoạt | Domain extensions/payload vẫn do producer định nghĩa |
| Trách nhiệm schema | Phải tự công bố, kiểm thử | **Vẫn** phải công bố schema của `data` và evolution |
| Rủi ro | Quy ước không nhất quán giữa services | Dùng sai đặc tả hoặc cho rằng chuẩn tự giải quyết nghiệp vụ |
| Mức nỗ lực triển khai | Có thể thấp nếu hệ nhỏ | Có thể thuận lợi nếu đa ngôn ngữ/hệ sinh thái |

**Điều quan trọng hơn hình thức là hợp đồng đầy đủ**: ID ổn định, nguồn, loại event, thời điểm có ý nghĩa, schema, version/thứ tự nếu cần và chính sách retry/idempotency/bảo mật.

Tránh dùng **nửa CloudEvents, nửa custom** mà không nói rõ: ví dụ khai `specversion: "1.0"` nhưng dùng `id` làm job ID và cấp mới mỗi lần webhook retry là sai ý nghĩa CloudEvents event identity.

## 15. Schema version: consumer phải hiểu đúng payload

Một event `order.shipped` ban đầu có:

```json
{
  "schemaVersion": "1.0",
  "data": {
    "orderId": "ord_2048",
    "status": "shipped"
  }
}
```

Sau đó producer muốn thêm `shipmentId` và `carrierCode`:

```json
{
  "schemaVersion": "1.1",
  "data": {
    "orderId": "ord_2048",
    "status": "shipped",
    "shipmentId": "shp_501",
    "carrierCode": "carrier_example"
  }
}
```

Đây **có thể** là thay đổi bổ sung tương thích, nhưng điều đó phụ thuộc consumer:

- Nếu consumer cho phép field chưa biết, field mới thường không gây lỗi.
- Nếu consumer dùng schema `additionalProperties: false` hoặc giải mã nghiêm ngặt, field mới có thể **làm vỡ**.
- Nếu producer đổi ý nghĩa `status` mà giữ tên trường, đó là thay đổi **ngữ nghĩa**, không chỉ cú pháp.
- Nếu consumer ngầm định enum có hai giá trị, việc thêm enum mới cũng có thể phá logic.

### Quy tắc tương thích nên được thỏa thuận

| Thay đổi | Rủi ro | Gợi ý |
|---|---|---|
| Thêm field tùy chọn | Thường thấp, nhưng không chắc chắn | Consumer chịu được field chưa biết |
| Thêm field bắt buộc trong producer payload | Có thể làm consumer mới/cũ khác cách hiểu | Đánh giá quy tắc required/default và lịch rollout |
| Đổi tên field | Cao | Hỗ trợ chuyển tiếp hoặc version/type mới |
| Đổi kiểu `amount` từ integer sang string | Cao | Tránh đổi âm thầm; dùng version tương thích |
| Đổi đơn vị `amount` từ đồng sang xu | Rất cao | Tạo contract mới, giữ metadata về đơn vị |
| Thêm event type | Consumer cũ có thể chưa biết | Có default ignore/dead-letter an toàn |
| Xóa field đang được dùng | Cao | Deprecation + migration |
| Đổi `eventId` khi retry | Phá idempotency | Không được coi là schema migration thông thường |
| Đổi quy tắc `resourceVersion` | Có thể phá ordering | Versioning/đổi consumer strategy rõ |
| Đổi ý nghĩa `occurredAt` thành `sentAt` | Phá semantics thời gian | Tách trường, công bố thay đổi |

**Không có luật “tăng minor luôn tương thích” tự động** nếu producer/consumer không thống nhất cách parse và ý nghĩa. Định dạng `1.0`, `1.1` hay URI schema chỉ giúp định danh contract, không thay kiểm thử compatibility.

## 16. JSON Schema cho event envelope

Một JSON Schema minh họa (JSON Schema Draft 2020-12) cho envelope tùy biến:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://api.example.test/event-schemas/order-shipped/1-0.json",
  "title": "OrderShippedEventV1",
  "type": "object",
  "required": [
    "eventId",
    "source",
    "type",
    "subject",
    "occurredAt",
    "schemaVersion",
    "resourceVersion",
    "data"
  ],
  "properties": {
    "eventId": {"type": "string", "minLength": 1, "maxLength": 128},
    "source": {"type": "string", "minLength": 1},
    "type": {"const": "order.shipped"},
    "subject": {"type": "string", "minLength": 1},
    "occurredAt": {"type": "string", "format": "date-time"},
    "publishedAt": {"type": "string", "format": "date-time"},
    "schemaVersion": {"const": "1.0"},
    "resourceVersion": {"type": "integer", "minimum": 1},
    "correlationId": {"type": "string"},
    "tenantId": {"type": "string"},
    "data": {
      "type": "object",
      "required": ["orderId", "status", "shipmentId"],
      "properties": {
        "orderId": {"type": "string"},
        "status": {"const": "shipped"},
        "shipmentId": {"type": "string"},
        "carrierCode": {"type": "string"}
      },
      "additionalProperties": true
    }
  },
  "additionalProperties": true
}
```

Các điểm cần hiểu:

- `required` thể hiện những trường producer cam kết có; optional fields được bỏ qua theo policy.
- `format: "date-time"` định nghĩa định dạng mong muốn, nhưng **việc validator thực sự kiểm tra format** phụ thuộc cấu hình/bộ thư viện; không nên chỉ dựa vào annotation.
- `additionalProperties: true` là lựa chọn hướng **forward compatibility**. Không có nghĩa consumer tự được dùng field lạ để quyết định nghiệp vụ.
- Nếu API cần hạn chế thông điệp quá lớn, phải có **HTTP body size cap**, giới hạn depth/array và validation thực thi; JSON Schema không thay thế resource protection.
- Đây là schema **riêng cho `order.shipped` phiên bản 1.0**; không thể tự áp cho mọi `type`.
- Một schema không thể tự bảo đảm ID thực sự duy nhất hoặc resourceVersion tăng atomically: đó là **bất biến vận hành/domain**.

### Phân phối schema

Có thể công bố schema dưới URL/version bất biến hoặc schema registry. Nếu một URI `.../1-0.json` đã được công bố, **không được sửa ý nghĩa phá tương thích** rồi giữ cùng URI nếu consumer dùng cache/kiểm tra checksum. Nếu cần sửa breaking semantics, cung cấp phiên bản hoặc event type mới và kế hoạch migration.

## 17. Event payload nên chứa snapshot, delta hay reference?

Ba kiểu thông báo phổ biến:

| Kiểu | Ví dụ | Ưu điểm | Đánh đổi |
|---|---|---|---|
| **Snapshot/state-after** | `{"orderId":"...","status":"shipped","version":18}` | Consumer cập nhật projection đơn giản; có thể bỏ stale version | Payload lớn, nguy cơ lộ field |
| **Delta** | `{"field":"status","from":"confirmed","to":"shipped"}` | Gọn, diễn đạt thay đổi | Cần thứ tự/gap handling và state trước |
| **Notification/reference** | `{"orderId":"...","resourceVersion":18}` | Ít dữ liệu nhạy cảm, consumer GET trạng thái | Thêm network call, có thể nhận trạng thái mới hơn |

Với webhook gửi đối tác, **reference-only** hữu ích khi quyền dữ liệu nhạy cảm hoặc representation thay đổi nhanh; consumer sau đó GET API dưới authorization của mình. Nhưng cần nói rõ **event nói về trạng thái tại thời điểm nào** và GET có thể trả **resourceVersion mới hơn**.

Ví dụ `order.shipped` xảy ra ở v18; khi consumer nhận notification thì order đã delivered ở v19. GET trả v19 là hoàn toàn có thể. Consumer không nên coi GET phản hồi v19 là mâu thuẫn với event v18.

### Đừng truyền bí mật không cần thiết

Ngay cả khi webhook có chữ ký, consumer không nhất thiết được nhận token thanh toán, địa chỉ đầy đủ, email hoặc hồ sơ cá nhân. Hãy giới hạn payload theo **mục đích subscription, tenant, event type và field authorization**, không serialize nguyên database entity.

## 18. Webhook HTTP: delivery contract rõ ràng

Một request webhook custom:

```http
POST /webhooks/orders HTTP/1.1
Host: partner.example.test
Content-Type: application/json
User-Agent: Example-Events/1.0
X-Webhook-Event-ID: evt_8f76a6d2
X-Webhook-Delivery-ID: del_991
X-Webhook-Timestamp: 1795767004
X-Webhook-Signature: <signature-value>

{
  "eventId": "evt_8f76a6d2",
  "source": "order-service",
  "type": "order.shipped",
  "subject": "orders/ord_2048",
  "occurredAt": "2026-11-27T08:10:04.125Z",
  "schemaVersion": "1.0",
  "resourceVersion": 18,
  "data": {
    "orderId": "ord_2048",
    "status": "shipped",
    "shipmentId": "shp_501"
  }
}
```

**Lưu ý:** `X-Webhook-*` hoàn toàn là các header **minh họa theo hợp đồng riêng**, không phải header được HTTP hoặc CloudEvents bắt buộc định nghĩa.

Receiver trả nhanh sau khi đã xử lý hoặc **lưu bền vững** để xử lý nền:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store
```

Phản hồi `2xx` ở đây chỉ có ý nghĩa **acknowledgment theo delivery contract**. Nó không tự chứng minh công việc downstream đã chạy xong hoặc đơn hàng đã được xử lý bởi tất cả consumer. Nếu hệ thống ACK sau khi đưa vào bộ nhớ chưa lưu bền vững, crash có thể làm mất thông báo dù producer không retry nữa.

### Retry chính webhook

Nếu delivery attempt `del_991` timeout, producer có thể thử lại:

```http
POST /webhooks/orders HTTP/1.1
X-Webhook-Event-ID: evt_8f76a6d2
X-Webhook-Delivery-ID: del_992
X-Webhook-Timestamp: <new-delivery-timestamp>
X-Webhook-Signature: <new-signature>

{...same-logical-event...}
```

- `eventId` **không đổi**.
- `deliveryId` có thể đổi theo attempt.
- Timestamp/chữ ký giao nhận có thể được tạo lại, vì chữ ký cần chống replay và gắn với request cụ thể.
- Body event nên giữ **ngữ nghĩa và danh tính bất biến**; không cần mỗi byte metadata HTTP giữa các attempts giống nhau.
- Producer và consumer phải thống nhất retry schedule, timeout, retention và hành vi khi hết hạn.

**Không có quy định HTTP chung rằng webhook 4xx/5xx nào sẽ được retry**: mỗi webhook provider cần mô tả chính sách rõ. Thông thường `2xx` được coi là ACK; nhiều provider retry khi timeout/5xx, nhưng 4xx và 429 có thể được xử lý khác nhau.

## 19. Bảo mật webhook: chữ ký và raw bytes

Webhook nhận từ Internet cần bảo vệ nguồn phát và tính toàn vẹn. TLS giúp bảo vệ kết nối; **chữ ký request** bổ sung cơ chế xác minh nội dung đã ký theo hợp đồng.

Ví dụ hợp đồng chữ ký riêng:

```text
signedBytes = UTF8(timestamp + ".") || rawHTTPBodyBytes
signature  = HMAC-SHA256(webhookSecret, signedBytes)
header     = X-Webhook-Signature: <hex-HMAC>
```

Cách nối này chỉ là **quy ước ví dụ**; receiver phải triển khai **đúng thuật toán và canonicalization của producer**. Không được áp dụng công thức HMAC từ API này sang Stripe/GitHub/nhà cung cấp khác nếu họ dùng cách ký khác.

### Pseudocode TypeScript/Node cho xác minh

```typescript
import { createHmac, timingSafeEqual } from "node:crypto";

function verifyWebhook(
  rawBody: Buffer,
  timestampHeader: string,
  signatureHex: string,
  secret: Buffer,
  nowSeconds: number
): boolean {
  if (!/^[0-9]{10,}$/.test(timestampHeader)) return false;
  if (!/^[0-9a-fA-F]{64}$/.test(signatureHex)) return false;

  const timestamp = Number(timestampHeader);
  if (!Number.isSafeInteger(timestamp)) return false;
  if (Math.abs(nowSeconds - timestamp) > 300) return false;

  const signedBytes = Buffer.concat([
    Buffer.from(timestampHeader + ".", "utf8"),
    rawBody
  ]);

  const expected = createHmac("sha256", secret)
    .update(signedBytes)
    .digest();
  const provided = Buffer.from(signatureHex, "hex");

  return provided.length === expected.length &&
    timingSafeEqual(provided, expected);
}
```

Pseudocode này minh họa **cách kiểm tra cho một định dạng chữ ký giả định**. Trong production:

- Xác minh **raw body bytes trước khi parse/transform JSON**; không `JSON.stringify` lại để ký, vì whitespace/thứ tự trường có thể khác.
- Lấy secret từ kho an toàn, hỗ trợ rotation theo key ID hoặc danh sách khóa hợp lệ có kiểm soát.
- Giới hạn kích thước request trước khi giữ raw body trong bộ nhớ.
- Giới hạn chênh lệch thời gian chống replay; có chính sách cho clock skew.
- Dùng so sánh constant-time cho MAC có cùng độ dài, tránh so chuỗi thông thường.
- Không ghi secret, chữ ký hay payload nhạy cảm vào log không được bảo vệ.
- Với webhook retry sau thời gian dài, producer nên tạo **delivery timestamp/chữ ký mới** theo giao thức để receiver có thể kiểm tra cửa sổ thời gian.

**Chữ ký hợp lệ không đồng nghĩa event được xử lý lần đầu**, và cũng không chứng minh payload được quyền dùng cho bất kỳ tenant nào. Sau xác minh vẫn cần dedupe, tenant mapping, schema validation và business authorization.

## 20. Chống replay và duplicate: hai lớp riêng

Một receiver có thể nhận một HTTP request có chữ ký đúng nhưng là bản phát lại. Hai biện pháp giải quyết các vấn đề khác nhau:

1. **Timestamp/signature window:** hạn chế khả năng kẻ tấn công phát lại một HTTP request cũ sau một khoảng thời gian.
2. **Event inbox dedupe:** hạn chế **cùng sự kiện hợp lệ** gây hiệu ứng nghiệp vụ nhiều lần, kể cả khi provider retry và ký lại request bằng timestamp mới.

### Kịch bản

| Kịch bản | Signature/timestamp | Inbox eventId | Kết quả mong muốn |
|---|---|---|---|
| Delivery đầu hợp lệ | Pass | Chưa có | Xử lý/lưu bền vững |
| Retry hợp lệ, chữ ký mới | Pass | Đã xử lý | ACK nhưng không tạo effect mới |
| Request bị sửa body | Fail | Không tin ID | Từ chối |
| Request rất cũ bị gửi lại nguyên bytes | Có thể fail do timestamp | Không cần xét ID trước | Từ chối |
| Hai event khác ID, cùng business transaction | Đều pass | Đều mới | Business dedupe theo transaction ID |
| Đổi `eventId` rồi gửi lại payload đã bị giả mạo | Fail chữ ký | Không tin ID mới | Từ chối |

**Không lấy `X-Webhook-Delivery-ID` làm khóa duy nhất chống hiệu ứng nghiệp vụ**, vì lần retry có delivery ID mới. Và **không dùng `occurredAt` làm thời điểm ký request**, vì nó có thể rất cũ dù một retry hợp lệ đang diễn ra bây giờ.

## 21. Inbox: xử lý at-least-once mà không nhân đôi hiệu ứng

Webhook và message broker thường có mô hình **at-least-once delivery**, nên consumer phải sẵn sàng nhận trùng.

Một bảng inbox minh họa:

```sql
CREATE TABLE event_inbox (
  source TEXT NOT NULL,
  event_id TEXT NOT NULL,
  event_type TEXT NOT NULL,
  subject TEXT NOT NULL,
  schema_version TEXT NOT NULL,
  payload_digest TEXT NOT NULL,
  status TEXT NOT NULL,
  received_at TIMESTAMPTZ NOT NULL,
  processed_at TIMESTAMPTZ,
  PRIMARY KEY (source, event_id)
);
```

Giả sử receiver đã xác minh chữ ký và validate JSON, có thể **atomic claim** cặp `(source,eventId)` bằng INSERT với unique constraint.

### Những kết quả khi claim

| Tình huống | Ý nghĩa | Xử lý |
|---|---|---|
| Insert mới thành công | Event chưa được nhận dưới scope này | Lưu bền vững, xử lý hoặc đưa vào queue durable |
| Conflict, record `PROCESSED` | Event đã hoàn tất | ACK, không nhân đôi side effect |
| Conflict, record `IN_PROGRESS` | Event đang xử lý hoặc từng crash | Chờ, tiếp tục recovery hay ACK theo durable policy |
| Conflict, **digest khác** | Cùng ID có nội dung khác | Sự cố tính toàn vẹn/contract, không âm thầm ghi đè |
| Event chưa biết version/type | Không thể xử lý an toàn ngay | DLQ/quarantine hoặc policy ignore có kiểm soát |

**Không nên** dùng `if (!exists) { process(); insert(); }` tách rời vì hai worker có thể cùng thấy chưa có và cùng chạy. Unique constraint và transaction/claim nguyên tử mới chống race đáng tin.

### Pseudocode consumer

```typescript
async function receiveWebhook(req: WebhookRequest) {
  const raw = req.rawBody;
  verifySignatureOrReject(raw, req.headers);
  const event = parseAndValidateEvent(raw);

  const subscriber = resolveAuthorizedSubscription(
    event.source, event.tenantId, req.webhookEndpointId
  );

  // Transaction/unique constraint quyết định một claimant.
  const claim = await claimInboxAtomically(
    subscriber.id, event.source, event.eventId, hash(raw)
  );

  if (claim.kind === "ALREADY_PROCESSED") {
    return { httpStatus: 204 };
  }
  if (claim.kind === "SAME_ID_DIFFERENT_BODY") {
    throw securityOrContractIncident();
  }

  // Nếu đã enqueue vào durable queue và có recovery, có thể ACK.
  await persistForDurableProcessing(claim, event);
  return { httpStatus: 204 };
}
```

Đây là pseudocode, không phải handler có thể copy chạy. **Phải gộp claim inbox và lưu công việc durable trong một transaction/atomic boundary phù hợp**; nếu claim xong mà enqueue thất bại rồi vẫn trả 204, event có thể mất. Nếu consumer xử lý đồng bộ, có thể ACK sau khi commit nghiệp vụ; khi đó phải có timeout/retry handling tương ứng.

## 22. Event dedupe chưa đủ khi có hai event ID cho một business effect

Một payment provider có thể phát:

```json
{
  "eventId": "evt_pay_1",
  "type": "payment.succeeded",
  "data": {"providerTransactionId": "txn_900", "amount": 250000}
}
```

sau đó:

```json
{
  "eventId": "evt_pay_2",
  "type": "payment.succeeded",
  "data": {"providerTransactionId": "txn_900", "amount": 250000}
}
```

Inbox thấy hai ID khác nhau nên cả hai event được ghi nhận. Nhưng business ledger phải bảo đảm **giao dịch `txn_900` chỉ được ghi nhận một lần** theo scope:

```sql
CREATE UNIQUE INDEX uq_provider_transaction
ON payment_ledger (provider_id, merchant_id, provider_transaction_id);
```

**Event identity** bảo vệ delivery duplication; **business operation identity** bảo vệ hiệu ứng nghiệp vụ. Hai lớp phải phối hợp. Với domain cho phép nhiều partial captures, key nghiệp vụ cần phân biệt từng capture operation hợp lệ.

## 23. Producer: event ID phải được tạo một lần khi commit

Nếu order service cập nhật đơn và gửi webhook, một thiết kế sai là:

```typescript
// SAI: mỗi lần relay retry lại tạo event ID mới.
async function publish(order) {
  await sendWebhook({
    eventId: randomId(),
    type: "order.shipped",
    data: { orderId: order.id }
  });
}
```

Sau khi timeout, relay tạo ID mới, khiến receiver tưởng đây là sự kiện mới; idempotency của inbox mất tác dụng.

### Transactional outbox

Một mô hình đúng hơn:

1. Trong cùng database transaction, cập nhật order và **insert một outbox event có eventId cố định**.
2. Commit order + outbox atomically.
3. Relay đọc outbox, gửi webhook với **đúng event ID và event payload** đã lưu.
4. Khi delivery thất bại/không rõ kết quả, relay retry theo chính sách, nhưng **không tái tạo event gốc**.
5. Receiver dùng inbox và business uniqueness để xử lý redelivery.

```mermaid
sequenceDiagram
    participant O as Order service
    participant DB as Database
    participant R as Outbox relay
    participant W as Webhook receiver
    O->>DB: Transaction: update order v18 + insert evt_8f76a6d2
    DB-->>O: Commit
    R->>DB: Read pending outbox event
    DB-->>R: Stable eventId/type/version/body
    R->>W: POST eventId=evt_8f76a6d2 (delivery 1)
    W--xR: Timeout after receiver may have stored event
    R->>W: POST same eventId (delivery 2)
    W->>W: Inbox dedupe
    W-->>R: 204 No Content
```

**Outbox bảo vệ ý định phát event khi DB commit**; nó **không** tự bảo đảm chỉ một delivery hoặc một side effect ngoài. Relay có thể gửi trùng sau crash; vì thế inbox vẫn cần thiết.

### Version được cấp lúc nào?

Nếu `resourceVersion` được dùng để theo dõi thay đổi, nó nên được cấp **nhất quán với transaction cập nhật resource**. Không nên gán version khi relay gửi webhook vài phút sau, bởi lúc đó resource có thể đã lên version mới, khiến event cũ mang version sai.

## 24. Job bất đồng bộ: event hoàn tất khác job resource

Một export job có lifecycle:

```text
queued -> running -> completed
                  -> failed
                  -> cancelled (theo quy tắc cho phép)
```

Client tạo job:

```http
POST /v1/order-export-jobs HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: export-ord-2026-11-a

{
  "from": "2026-11-01",
  "to": "2026-12-01",
  "format": "csv"
}
```

API có thể trả `201 Created` khi đã tạo job resource hoặc `202 Accepted` theo hợp đồng về việc tiếp nhận xử lý. Ví dụ đã tạo job resource:

```http
HTTP/1.1 201 Created
Location: /v1/order-export-jobs/job_72
Content-Type: application/json

{
  "id": "job_72",
  "status": "queued",
  "version": 1,
  "statusUrl": "/v1/order-export-jobs/job_72"
}
```

Khi hoàn tất, service phát event:

```json
{
  "eventId": "evt_export_72_3",
  "source": "report-service",
  "type": "report.export.completed",
  "subject": "order-export-jobs/job_72",
  "occurredAt": "2026-11-27T08:15:30.000Z",
  "schemaVersion": "1.0",
  "resourceVersion": 3,
  "data": {
    "jobId": "job_72",
    "status": "completed",
    "resultAvailable": true
  }
}
```

- `job_72` vẫn là **ID của công việc**, dùng để GET status hoặc tải kết quả.
- `evt_export_72_3` là **ID của một lần chuyển trạng thái**; retry webhook không thay ID này.
- `resourceVersion: 3` mô tả phiên bản trạng thái job trong hợp đồng này, **không phải schema version**.
- `occurredAt` là lúc job hoàn tất được ghi nhận, không nhất thiết lúc subscriber nhận webhook.
- `resultAvailable: true` chỉ báo có kết quả theo hợp đồng; không nên mặc nhiên kèm signed download URL dài hạn.

### Webhook là tín hiệu, status API là nguồn đối soát

Consumer có thể nhận event muộn, trùng hoặc không nhận được trong một sự cố. Nếu cần trạng thái đáng tin:

```http
GET /v1/order-export-jobs/job_72 HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "job_72",
  "status": "completed",
  "version": 3,
  "completedAt": "2026-11-27T08:15:30Z",
  "result": {
    "available": true,
    "expiresAt": "2026-11-28T08:15:30Z"
  }
}
```

**Webhook không thay thế hoàn toàn status/polling API** khi consumer cần đối soát, nhất quán hay tải artifact. Việc tải file cần xác thực và phân quyền riêng; không coi có event ID hoặc job ID là quyền truy cập.

## 25. Correlation và causation: truy vết chuỗi sự kiện

Giả sử checkout tạo đơn, đơn hoàn tất thanh toán, sau đó phát lệnh đóng gói:

```text
HTTP request req_71
  -> Event evt_order_1 (order.created)
    -> Event evt_payment_2 (payment.succeeded)
      -> Event evt_shipment_3 (shipment.created)
```

Hai trường thường hữu ích:

- **`correlationId`:** nhận diện **một chuỗi nghiệp vụ lớn hơn**, ví dụ checkout transaction.
- **`causationId`:** nhận diện operation/event nào đã trực tiếp gây ra sự kiện hiện tại.

Ví dụ:

```json
{
  "eventId": "evt_shipment_3",
  "type": "shipment.created",
  "correlationId": "checkout_2048",
  "causationId": "evt_payment_2",
  "data": {"shipmentId": "shp_501"}
}
```

**Correlation/causation không phải event identity** và không dùng làm khóa dedupe. Nhiều sự kiện trong cùng checkout có thể chia sẻ `correlationId`; nhiều hậu quả trực tiếp có thể chia sẻ một `causationId`. Với hệ nhiều tenant, không dùng correlation ID để suy ra quyền truy cập.

Trace context như `traceparent` có thể được truyền và ghi phục vụ quan sát, nhưng cần kiểm soát nguồn tin cậy và dữ liệu nhạy cảm. Một business workflow kéo dài nhiều giờ cũng có thể trải qua **nhiều tracing spans/traces**; không ép một HTTP trace ID thành định danh nghiệp vụ vĩnh viễn.

## 26. Kiểm soát ordering và concurrency ở consumer

Một consumer cập nhật projection của order cần xử lý các trường hợp:

1. **Event đã xử lý:** dedupe theo source + eventId.
2. **Event cũ đến muộn:** không ghi đè state mới hơn.
3. **Event mới đến trước:** kiểm tra sequence/gap theo contract.
4. **Hai worker xử lý cùng resource:** cập nhật projection với compare-and-swap hoặc database transaction.
5. **Event có schema khác:** parse theo đúng type/version, không giả định hình dạng giống.
6. **Event không có quyền/tenant sai:** từ chối xử lý hoặc quarantine theo policy.

Ví dụ SQL cho **state-after event**:

```sql
UPDATE order_projection
SET status = :new_status,
    resource_version = :incoming_version
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND resource_version < :incoming_version;
```

Nếu update 0 rows, có thể do event cũ/trùng, resource chưa tồn tại hoặc thiếu quyền/dữ liệu. Cần đọc lại/insert có điều kiện theo policy, không tự kết luận “duplicate” từ số rows bằng 0.

Nếu event là **delta** bắt buộc nhận liên tục, update cần ràng buộc:

```sql
UPDATE inventory_projection
SET quantity = quantity + :delta,
    aggregate_sequence = :incoming_seq
WHERE tenant_id = :tenant_id
  AND sku_id = :sku_id
  AND aggregate_sequence = :incoming_seq - 1;
```

Đây là ví dụ đơn giản; khi không cập nhật được do gap phải đưa vào pending/replay hoặc resync, chứ không bỏ delta một cách âm thầm. Cả hai hướng cần transaction bảo vệ inbox + projection để tránh “đánh dấu processed rồi crash trước khi áp state”.

## 27. Subscriber version support và chiến lược triển khai

Producer và consumer có thể triển khai độc lập. Khi producer muốn nâng schema:

1. **Công bố** sự kiện/type/version mới và trường nào thay đổi.
2. **Đánh giá người tiêu thụ hiện có**: parser strict, enum handling, khả năng bỏ unknown fields.
3. **Tạo contract tests** trên các event thực tế hợp lệ.
4. **Deploy consumer trước** nếu cần hiểu cả version cũ và mới.
5. **Producer phát version mới** theo rollout/dual-publish phù hợp.
6. **Quan sát lỗi decode và DLQ**, không chỉ HTTP webhook delivery 2xx.
7. **Ngừng version cũ** sau khi có kế hoạch migration, retention và replay tương ứng.

### Dual-publish có thể tạo hai sự kiện?

Nếu producer phát cả schema 1.0 và 2.0 để phục vụ hai subscriber, cần quyết định:

- **Cùng logical event** với hai representations? Consumer subscription nên nhận **một representation** thích hợp hoặc biết cách dedupe theo logical event ID.
- **Hai event type độc lập**? Không gộp thành một transaction nếu đó là hai facts khác.
- Nếu mỗi bản có ID khác mà cùng subscriber nhận cả hai, inbox chỉ dedupe theo ID sẽ không ngăn **double effect**; phải có business identity và contract rõ.

**Không mặc định tạo event ID mới chỉ vì serializer được nâng version** nếu đó chỉ là một representation khác của cùng occurrence. Nhưng khi mapping qua hệ thống ngoài yêu cầu ID mới, cần một `originalEventId`/logical identity và semantics công bố để subscriber không xử lý trùng.

### Consumer chưa biết event type

Nếu nhận `type` mới:

- **Không giả định success nghiệp vụ** hoặc áp payload vào parser loại khác.
- Có thể **ignore** nếu subscription đã thỏa thuận unknown event type được bỏ qua và ACK hợp lệ.
- Có thể **quarantine/DLQ** nếu unknown type báo lỗi hợp đồng cần điều tra.
- Nếu gửi 5xx mãi cho unknown type không thể xử lý, producer có thể retry vô hạn; cần chiến lược terminal failure rõ.

## 28. Mã lỗi, ACK và retry webhook

Một webhook receiver có thể phản hồi nhiều loại HTTP status. Nhưng **quy tắc retry là hợp đồng giữa sender và receiver**, không được suy từ status một cách máy móc.

| Phản hồi | Ý nghĩa HTTP thường gặp | Hành vi giao nhận cần công bố |
|---|---|---|
| `200 OK` hoặc `204 No Content` | Receiver chấp nhận request | Sender có thể coi là ACK; phải rõ mức bền vững |
| `202 Accepted` | Đã nhận để xử lý sau | Chỉ dùng nếu sender coi 202 là ACK và receiver lưu durable |
| `400 Bad Request` | Payload/cú pháp không hợp lệ | Thường không tự sửa được bằng retry nguyên bytes |
| `401/403` | Xác thực/chữ ký hoặc quyền không hợp lệ | Cần sửa cấu hình/secret, không retry nóng |
| `409 Conflict` | Xung đột theo hợp đồng | Có thể xử lý duplicate/in-progress khác nhau |
| `413 Content Too Large` | Payload quá lớn | Cần thay cách gửi, không retry nguyên payload |
| `429 Too Many Requests` | Receiver giới hạn lưu lượng | Backoff, `Retry-After` nếu được cung cấp và sender hỗ trợ |
| `500/502/503` | Lỗi server/downstream | Có thể retry có giới hạn và jitter |
| Timeout/network reset | Outcome **chưa rõ** | Retry cùng event ID; receiver dedupe |

### Khi nào ACK trước xử lý nghiệp vụ?

Hai thiết kế đều có thể đúng:

- **Synchronous processing:** verify → validate → transaction nghiệp vụ/inbox → commit → `2xx`.
- **Durable enqueue:** verify → validate → atomically lưu inbox + job trong durable queue → `2xx` → xử lý async.

**Không nên** parse rồi trả 204 trước khi lưu sự kiện an toàn vào nơi có thể khôi phục. Nếu process crash ngay sau response, sender tưởng giao thành công mà consumer mất thông điệp.

### Khi nào cần DLQ?

Event signature sai, payload vi phạm schema hoặc type không được hỗ trợ có thể là lỗi **vĩnh viễn**. Thay vì retry vô hạn, hệ thống có thể quarantine/DLQ với mã lý do, alert và cơ chế replay sau khi sửa; ACK semantics phải thống nhất với sender. Không trả 2xx cho dữ liệu chưa được lưu bền vững chỉ để giảm số lần retry.

## 29. Privacy, tenant isolation và quyền subscription

Một cấu trúc event tốt cũng phải bảo vệ dữ liệu:

- **Subscription authorization:** tenant A chỉ được subscribe những loại event/tài nguyên mà tenant A được quyền.
- **Field-level minimization:** không gửi nguyên hồ sơ khách hàng nếu chỉ cần `orderId` và `status`.
- **Không dùng eventId như bearer token:** đoán được event ID không được phép truy cập endpoint đọc event/đơn hàng.
- **Tenant metadata đáng tin:** lấy từ domain/service context, không chỉ từ input do client cung cấp.
- **Webhook endpoint ownership:** khi subscriber đăng ký callback URL, phải xác minh quyền quản lý subscription và secret.
- **Data retention:** event logs, inbox/outbox và payload nhạy cảm có thời hạn lưu hợp lệ, tránh tràn storage.
- **Observability:** log ID/metadata có kiểm soát, không đưa raw email, order IDs, event IDs làm metric labels cardinality cao.
- **Schema evolution:** thêm trường nhạy cảm mới không được tự động phát ra mọi webhook subscriber.
- **Response body:** lỗi webhook không cần tiết lộ stack trace, secret hoặc chi tiết tenant khác.

### Callback URL và SSRF

Nếu producer cho khách hàng tự đăng ký URL nhận webhook, producer có thể bị lợi dụng làm **SSRF** bằng cách gửi request tới địa chỉ nội bộ/cloud metadata hoặc theo redirect tới vùng cấm. Thiết kế cần validate URL, dùng HTTPS, chặn IP nội bộ/link-local/metadata theo chính sách, kiểm tra DNS resolution và revalidation khi kết nối, hạn chế redirect, cổng, timeout, response size và số lần retry.

Đây là **bảo vệ producer khi gửi webhook**, khác với việc receiver xác minh chữ ký. Một endpoint callback được cung cấp bởi user không tự nhiên là nơi producer có thể gửi mọi thông tin nhạy cảm.

## 30. Observability: theo dõi event, delivery và nghiệp vụ riêng biệt

Một event được giao 5 lần không đồng nghĩa xảy ra 5 lần nghiệp vụ. Cần phân biệt:

| Chỉ số | Câu hỏi |
|---|---|
| `events_created_total` | Producer tạo bao nhiêu event nghiệp vụ? |
| `outbox_pending` | Có bao nhiêu event chưa phát? |
| `deliveries_attempted_total` | Tổng attempts gửi webhook? |
| `deliveries_succeeded_total` | Bao nhiêu lần nhận ACK? |
| `deliveries_retried_total` | Bao nhiêu attempt do retry? |
| `inbox_duplicate_total` | Consumer gặp bao nhiêu event IDs đã xử lý? |
| `business_effects_applied_total` | Bao nhiêu thay đổi nghiệp vụ thực được áp? |
| `event_lag_seconds` | Chênh lệch hợp lệ giữa occurred/received/processed, với giới hạn clock skew? |
| `schema_validation_failed_total` | Bao nhiêu payload không đúng schema? |
| `unsupported_event_version_total` | Bao nhiêu event type/version không được hỗ trợ? |
| `out_of_order_events_total` | Bao nhiêu event đến sau phiên bản mới hơn? |
| `sequence_gap_total` | Bao nhiêu gap theo scope có cam kết thứ tự? |
| `dlq_events_total` | Bao nhiêu event được cách ly? |
| `signature_verification_failed_total` | Bao nhiêu webhook không qua xác thực? |

Tên metric là **ví dụ**, không phải tiêu chuẩn chung. Nên dùng labels có cardinality thấp như `eventType`, `schemaVersion`, nhóm tenant, route, result code; tránh đưa `eventId`, `jobId`, raw URL hoặc secret vào metric label.

### Tracing từng delivery

Một event có thể có một ID ổn định nhưng mỗi delivery có trace/request ID riêng:

```json
{
  "eventId": "evt_8f76a6d2",
  "deliveryId": "del_992",
  "attemptNumber": 2,
  "eventType": "order.shipped",
  "schemaVersion": "1.0",
  "result": "accepted",
  "elapsedMs": 83
}
```

Đây là **delivery log**, không phải nội dung event nghiệp vụ; `attemptNumber` có thể bắt đầu từ 1 theo policy. Tách hai luồng audit giúp phân tích retry storm mà không nhân số lượng event thật.

## 31. Ví dụ tích hợp end-to-end

Một luồng hoàn chỉnh từ order service đến subscriber:

```mermaid
sequenceDiagram
    participant C as API client
    participant O as Order service
    participant DB as DB + outbox
    participant R as Webhook relay
    participant S as Subscriber + inbox
    C->>O: POST /orders/ord_2048/ship
    O->>O: Authenticate, authorize, validate state
    O->>DB: Atomic update order to v18 + event evt_8f76a6d2
    DB-->>O: Commit
    O-->>C: 200 status shipped
    R->>DB: Load outbox event (stable ID)
    DB-->>R: eventId/type/time/version/data
    R->>S: POST webhook + signed timestamp (attempt 1)
    S->>S: Verify signature, parse, claim inbox
    S->>S: Persist event for durable processing
    S--xR: ACK lost over network
    R->>S: POST same eventId (attempt 2)
    S->>S: Event already in inbox; no duplicate effect
    S-->>R: 204 ACK
    S->>S: Apply state with version/sequence policy
    Note over S: Nếu nhận v19 trước v18,<br/>xử lý stale/gap đúng semantics
```

Cần lưu ý thứ tự bên subscriber: khi ACK sau durable enqueue, consumer có thể **chưa áp projection ngay**. Bước "claim inbox" và lưu công việc phải nguyên tử theo implementation, còn worker áp dụng nghiệp vụ trong transaction và đánh dấu processed an toàn. Nếu không, có thể vừa ACK vừa mất event.

### Những bất biến xuyên suốt

1. **Một domain occurrence → một event identity**, không cấp lại ID khi retry.
2. **Một event → có thể nhiều deliveries**, mỗi delivery được xác thực.
3. **Một event ID xử lý at-most-once về mặt effect**, nhờ inbox và transaction; delivery có thể at-least-once.
4. **Business operation uniqueness** vẫn cần khi hai events khác ID cùng một giao dịch.
5. **Thời gian** mô tả mốc xảy ra/giao nhận, không thay sequence.
6. **Schema version** cho parsing; **resourceVersion** cho áp state.
7. **Quyền và dữ liệu** được kiểm soát tại producer, subscription, receiver và endpoint đọc tài nguyên.

## 32. Kiểm thử hợp đồng và khả năng phục hồi

Một test chỉ xác minh “webhook trả 200” là chưa đủ. Cần kiểm tra **định danh, thời gian, version, ordering, retry và effect cuối**.

### Ma trận test

| Tình huống | Kết quả mong đợi |
|---|---|
| Producer phát một `order.shipped` | Có `eventId`, `source`, `type`, `subject`, `occurredAt`, schema version đúng |
| Event thiếu field bắt buộc | Schema validation phát hiện |
| Time không có timezone | Từ chối theo contract timestamp |
| Event diễn ra và đến chậm 10 phút | Xử lý đúng khi hợp lệ; không lấy `receivedAt` làm `occurredAt` |
| Hai deliveries cùng event ID | Chỉ một business effect, ACK retry theo policy |
| Cùng `(source,eventId)` nhưng payload khác | Báo sự cố/đưa vào quarantine, không ghi đè |
| Hai events khác ID cùng `providerTransactionId` | Ledger unique bảo vệ business effect |
| Event version 19 đến trước 18 | Projection state-after không bị lùi; delta phát hiện gap |
| Hai event cùng timestamp | Không suy thứ tự chỉ từ timestamp |
| Resource v18/v19 cùng schema 1.0 | Parse một schema; ordering theo version |
| Schema v1.1 thêm field | Consumer cũ có chiến lược unknown fields |
| Schema v2 thay kiểu field | Consumer không áp nhầm parser v1 |
| CloudEvents `specversion=1.0` và dataschema v2 | Không nhầm hai phiên bản |
| Structured mode vs binary mode | Parser đọc đúng content-type/binding |
| Webhook thiếu/chữ ký sai | Từ chối trước khi tin event fields |
| Signature timestamp quá cửa sổ | Chặn replay theo policy |
| Retry sau 1 giờ có chữ ký timestamp mới | Có thể xác thực delivery mới; event ID vẫn cũ |
| Inbox worker crash sau claim | Recovery được, không mất event do ACK quá sớm |
| Relay crash sau publish trước ghi ACK | Giao lại cùng event ID; dedupe |
| Job completed webhook mất | GET job status vẫn đối soát được |
| Job download URL hết hạn | Chặn truy cập; không dùng event ID thay quyền |
| Tenant A subscribe event tenant B | Không phát dữ liệu ngoài quyền |
| Callback URL trỏ IP nội bộ | SSRF protection từ chối |
| Poison event type chưa biết | Ignore/quarantine/DLQ theo policy, không retry nóng vô hạn |
| Event payload lớn/deep | Body size/depth budget bảo vệ receiver |
| Resource quyền thay đổi trước xử lý | Consumer recheck theo policy, không lộ dữ liệu |

### Fault injection

Cần thử lỗi ở các điểm:

1. Sau commit domain nhưng trước ghi outbox — nếu dùng cùng transaction thì phải rollback hoặc có cả hai.
2. Sau publish webhook nhưng trước relay ghi delivered.
3. Sau receiver verify nhưng trước inbox insert.
4. Sau inbox insert nhưng trước enqueue durable.
5. Sau ACK nhưng trước worker xử lý.
6. Sau business transaction commit nhưng trước đánh dấu inbox processed.
7. Khi event v19 đến trước v18.
8. Khi subscription/secret bị thu hồi giữa các retries.

**Điều kiện thành công** không chỉ là response status: hệ thống phải không làm mất event được ACK, không nhân business effect, không lùi state và không gửi dữ liệu ngoài quyền.

## 33. Bài tập tình huống

Giả sử API đơn hàng phát event custom có `eventId`, `source`, `type`, `subject`, `occurredAt`, `schemaVersion`, `resourceVersion` và `data`. Webhook được ký, delivery có ID riêng. Consumer dùng inbox unique theo `(source,eventId)`. Một job export có `jobId` và status endpoint.

**Câu 1.** Cùng webhook `order.shipped` được gửi ba lần do timeout. `eventId` nên giữ hay đổi? `deliveryId` thì sao?

**Câu 2.** Đơn `ord_2048` tạo `order.shipped` rồi `order.delivered`. Có nên dùng `orderId` làm `eventId` không?

**Câu 3.** Hai event có `occurredAt` bằng nhau nhưng `resourceVersion` lần lượt 18 và 19. Có thể lấy timestamp để chọn cái mới hơn không?

**Câu 4.** Producer phát `schemaVersion: "2.0"` cho resourceVersion 17 và `schemaVersion: "1.0"` cho resourceVersion 18. Event nào mô tả trạng thái mới hơn?

**Câu 5.** Một consumer chỉ có `receivedAt` do server tự ghi. Có thể nói đó là thời điểm nghiệp vụ xảy ra không?

**Câu 6.** Webhook đầu chứa `X-Webhook-Delivery-ID: del_1`, lần retry chứa `del_2`. Receiver dedupe theo delivery ID có đủ không?

**Câu 7.** Khi receiver thấy event ID đã xử lý nhưng payload khác, có nên bỏ qua và ACK như duplicate bình thường không?

**Câu 8.** Consumer nhận state-after event v19 `delivered` trước v18 `shipped`. Nên tránh việc lùi projection thế nào?

**Câu 9.** Consumer nhận inventory delta sequence 19 trước 18. Có thể áp ngay delta 19 và bỏ sequence 18 vì cũ không?

**Câu 10.** CloudEvents `specversion: "1.0"` có đồng nghĩa payload `data` của event dùng schema 1.0 không?

**Câu 11.** Webhook có chữ ký hợp lệ. Receiver có thể bỏ qua inbox và không kiểm tra tenant không?

**Câu 12.** Producer ký webhook theo raw bytes. Receiver parse JSON rồi `JSON.stringify` và xác minh HMAC trên chuỗi mới. Có thể lỗi gì?

**Câu 13.** Producer gửi retry sau 60 phút, receiver chỉ chấp nhận chữ ký timestamp lệch tối đa 5 phút. Có thể giải quyết bằng cách nào mà không biến event thành occurrence mới?

**Câu 14.** Job `job_72` hoàn tất và có event `evt_export_72_3`. Client muốn tải CSV. Dùng event ID thay token/quyền tải có được không?

**Câu 15.** Producer thêm field tùy chọn `carrierCode`, nhưng consumer dùng `additionalProperties: false`. Thay đổi có chắc tương thích không?

**Câu 16.** Producer commit trạng thái order rồi crash trước publish webhook. Pattern nào giúp giữ ý định phát?

**Câu 17.** Receiver trả 204 trước khi enqueue event vào queue không bền vững. Crash xảy ra ngay sau đó. Rủi ro gì?

**Câu 18.** Hai webhook event ID khác nhau cùng mô tả provider transaction `txn_900`. Inbox có ngăn ghi hai khoản vào ledger không?

**Câu 19.** Một đối tác đăng ký callback `http://169.254.169.254/...`. Producer có nên gửi webhook tới đó không? Vì sao?

**Câu 20.** Consumer thấy `occurredAt = 08:10:04Z`, `receivedAt = 08:10:03Z`. Điều này có chứng minh event được nhận trước khi xảy ra không?

### Đáp án và giải thích

1. **Giữ nguyên event ID** vì là cùng occurrence; delivery ID có thể đổi cho từng attempt để tracing.
2. **Không.** Một đơn có nhiều event; `orderId` định danh resource chứ không định danh occurrence.
3. **Không.** Timestamp có thể trùng/không bảo đảm thứ tự. Nếu contract định nghĩa, **resourceVersion 19 mới hơn 18**.
4. **ResourceVersion 18** mới hơn về trạng thái; schemaVersion chỉ nói parser/shape.
5. **Không.** `receivedAt` là thời điểm phía consumer nhìn thấy thông báo; phải dùng `occurredAt` có semantics được công bố để biết thời điểm nghiệp vụ.
6. **Không.** Delivery ID thay qua retry. Dedupe theo `(source,eventId)` rồi bảo vệ business effect.
7. **Không nên coi là duplicate bình thường**. Đây là vi phạm danh tính/toàn vẹn hoặc producer contract, cần quarantine/alert và không ghi đè âm thầm.
8. Dùng **resourceVersion và compare-and-swap/conditional update**; với state-after đầy đủ có thể bỏ v18 khi v19 đã áp theo policy.
9. **Không.** Delta phụ thuộc trạng thái trước. Phải phát hiện gap, buffer/replay hoặc resync.
10. **Không.** Đó là phiên bản **CloudEvents envelope spec**; payload có schema riêng, có thể thông qua `dataschema` hoặc field do ứng dụng quy định.
11. **Không.** Chữ ký xác minh nguồn/nội dung theo policy; vẫn cần dedupe, schema và tenant/subscription authorization.
12. **HMAC có thể sai** do whitespace/thứ tự trường/encoding thay đổi. Phải xác minh **raw body bytes** đúng hợp đồng ký.
13. Ký lại **delivery request với timestamp mới**, giữ eventId và payload logic; receiver xác minh timestamp của lần gửi mới và dùng inbox.
14. **Không.** Event ID không cấp quyền. GET job/download API phải xác thực và phân quyền; signed URL nếu có phải có phạm vi/thời hạn.
15. **Không chắc.** Consumer strict parser có thể bị lỗi khi thấy field mới; cần thỏa thuận forward-compatibility/test.
16. **Transactional outbox**: trạng thái và event intent commit cùng transaction, relay gửi sau.
17. Sender coi đã giao xong nhưng receiver có thể **mất event** khi crash. Chỉ ACK sau durable commit hoặc xử lý thành công theo contract.
18. **Không.** Inbox chỉ nhận diện event ID; ledger cần unique **provider transaction/business operation ID** để chống double effect.
19. **Không.** Đây là địa chỉ link-local/cloud metadata điển hình, có nguy cơ **SSRF**. Producer cần validate/giới hạn destination và kiểm tra DNS/network.
20. **Không.** Có thể do clock skew, precision/semantics timestamp hoặc độ tin cậy của các mốc. Cần đồng bộ đồng hồ và đối chiếu source, không kết luận nhân quả từ phép trừ đơn giản.

## 34. Checklist phát hành cấu trúc event/webhook

- [ ] Phân biệt **job/resource ID**, **event ID**, **request ID**, **delivery ID** và business operation ID.
- [ ] Event ID giữ nguyên qua retry và unique trong scope được công bố, ví dụ `source + eventId`.
- [ ] Event `type` rõ nghĩa và mô tả **sự thật đã xảy ra**, không nhập nhằng với command.
- [ ] `subject`/resource ID chỉ mô tả đối tượng, không tự cấp quyền truy cập.
- [ ] Envelope tách metadata khỏi `data`; delivery attempts nằm trong header/log thích hợp.
- [ ] Timestamp dùng RFC 3339 với timezone rõ, định nghĩa `occurredAt` khác `publishedAt`/`receivedAt`.
- [ ] Không dùng timestamp thay thế **sequence/version** cho thứ tự nhân quả.
- [ ] `schemaVersion` tách khỏi `resourceVersion`/`aggregateSequence` và protocol `specversion`.
- [ ] Consumer biết event dạng snapshot, delta hay reference và chính sách gap/out-of-order tương ứng.
- [ ] Event payload theo schema có version; unknown field/enum/type có policy tương thích.
- [ ] Nếu dùng CloudEvents, tuân thủ `id/source/type/specversion` và binding HTTP tương ứng.
- [ ] HTTP webhook định nghĩa method, Content-Type, headers, signature, ACK/timeout và retry schedule.
- [ ] Webhook xác minh raw-body HMAC/signature, timestamp window, secret rotation và tenant mapping.
- [ ] Receiver dùng inbox claim nguyên tử, ACK sau khi xử lý hoặc lưu bền vững.
- [ ] Business uniqueness vẫn được kiểm tra khi hai event ID khác nhau mô tả cùng giao dịch.
- [ ] Producer dùng outbox để commit event cùng thay đổi domain và giữ nguyên event identity khi retry.
- [ ] Subscriber có quy tắc recovery, DLQ, poison event, backoff và chống retry storm.
- [ ] Job completed webhook kèm job ID/version; status API dùng để đối soát và tải artifact theo quyền.
- [ ] Producer giảm thiểu PII trong payload; subscription được giới hạn tenant, field và event type.
- [ ] Callback URL được bảo vệ chống SSRF, HTTPS/secret và giới hạn timeout/response size.
- [ ] Telemetry tách event count, delivery attempts, duplicate, processed effect, schema errors, lag và gaps.
- [ ] Test các tình huống duplicate, out-of-order, same ID/different body, signature sai và crash sau ACK.
- [ ] Thay đổi schema/event type có contract tests, rollout, deprecation và version migration rõ.

**Kết luận:** Một thông báo bất đồng bộ đáng tin cậy cần nhiều hơn nội dung `data`. **Event ID** xác định một sự kiện và phải giữ ổn định qua các lần giao lại; **thời điểm** cần chỉ rõ mốc xảy ra, phát và nhận; **phiên bản schema** giúp consumer hiểu cấu trúc, trong khi **resource version/sequence** giúp xử lý thay đổi đến sai thứ tự. Khi được kết hợp với envelope nhất quán, bảo mật webhook, inbox/outbox, xử lý idempotent, phân quyền subscription và hợp đồng tương thích, các event trở thành một cơ chế giao tiếp API có thể kiểm chứng, mở rộng và phục hồi khi mạng hoặc dịch vụ gặp sự cố.
