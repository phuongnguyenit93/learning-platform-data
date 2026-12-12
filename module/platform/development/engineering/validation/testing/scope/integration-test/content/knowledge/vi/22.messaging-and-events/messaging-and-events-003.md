# Serialization, schema, header và correlation ID của message

> **Chương:** Messaging và sự kiện  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài học sử dụng JUnit, Spring TestContext, Kafka Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ integration test ổn định trong CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **domain event**, **Kafka record**, **serialization**, **deserialization**, **schema** và **message headers**; biết mỗi lớp có hợp đồng kiểm thử riêng.
2. Thiết kế sự kiện có **event ID, aggregate ID, request ID, correlation ID**, và giải thích vai trò khác nhau của từng định danh.
3. Kiểm tra key, payload bytes, `content-type`, `event-type`, `schema-version`, `X-Correlation-Id` và `traceparent` trên **record thật đi qua Kafka broker**.
4. Xác định rủi ro khi thay đổi cấu trúc JSON, Avro hoặc Protobuf: field bắt buộc, type, enum, default, writer/reader schema và tương thích giữa producer/consumer khác phiên bản.
5. Viết integration test bằng JUnit, Spring Boot, Spring Kafka và Kafka Testcontainers với serializer thực, consumer độc lập, polling có deadline và key riêng cho mỗi test.
6. Phân biệt kiểm tra **message schema hợp lệ** với **ý nghĩa nghiệp vụ đúng**: số tiền, aggregate ID, loại sự kiện, thứ tự và trạng thái database.
7. Kiểm tra propagation của correlation/trace context và phát hiện message chứa metadata sai, mất header, rò secret hoặc gắn nhầm request.
8. Kết hợp transactional outbox PostgreSQL, at-least-once delivery và idempotent consumer mà không khẳng định sai về exactly-once hoặc commit xuyên hệ thống.
9. Phân loại lỗi deserialization, poison message, schema mismatch, DLQ/DLT và cách tổ chức CI có khả năng tái lập.

## 1. Vì sao một message “được gửi thành công” vẫn có thể sai?

Giả sử `Order API` tạo đơn hàng qua HTTP. Sau khi service ghi PostgreSQL, nó ghi `OrderCreated` vào transactional outbox. Relay phát event lên Kafka để `Invoice Service` và `Reporting Service` xử lý.

```text
POST /orders
    -> OrderController
    -> OrderService
         -> PostgreSQL: orders + outbox_events
    -> OutboxRelay
         -> Kafka topic: orders.events
    -> InvoiceConsumer / ReportingConsumer
         -> read model / ledger
```

Producer có thể log “Kafka send success” nhưng vẫn có các lỗi:

- Payload gửi là **Java object serialization** thay vì JSON/Avro/Protobuf mà consumer mong đợi.
- JSON hợp lệ nhưng `amountMinor` là `1500` thay vì `3000` cho hai sản phẩm giá `1500` mỗi đơn vị.
- Producer gửi đúng payload nhưng Kafka **key** dùng `customerId` thay vì `orderId`, làm đổi partitioning và thứ tự theo đơn hàng.
- Header `event-type` có giá trị `OrderCancelled` dù payload là `OrderCreated`.
- `X-Correlation-Id` bị sinh mới ở relay nên log không liên kết được với HTTP request.
- `traceparent` bị sao chép sai qua hop, hoặc payload chứa access token không nên lan truyền.
- Consumer mới đọc được event V2, nhưng không đọc được event V1 đang lưu trong topic.
- Consumer xử lý cùng event hai lần và tạo hai invoice do có retry/rebalance.

**Bài test chỉ gọi `kafkaTemplate.send(...)` và nhận future thành công chưa đủ.** Nó có thể chứng minh broker xác nhận record theo ack policy, nhưng chưa chứng minh consumer giải mã được, nội dung đúng nghiệp vụ, metadata được propagate hoặc downstream commit thành công.

## 2. Bốn lớp của hợp đồng message

| Lớp | Thứ cần kiểm tra | Ví dụ lỗi |
| --- | --- | --- |
| **Transport/record** | Topic, partitioning key, timestamp, headers, broker acknowledgement, offset | Key sai khiến event cùng order đi vào các partition khác nhau |
| **Serialization/schema** | Bytes, encoding, serializer/deserializer, schema ID/version, required/type/enum | Consumer dùng Avro nhưng producer phát JSON text |
| **Semantic/domain** | Event ID, order ID, tiền, trạng thái, quan hệ giữa các field, dữ liệu DB | `amountMinor` vẫn là integer nhưng tính sai |
| **Delivery/consumer effect** | Retry, duplicate, order, commit offset, idempotency, projection, DLT | Consumer xử lý trùng do at-least-once |

Cần chọn **phạm vi quan sát**. Một test wire-level có thể kiểm tra cả Kafka key, headers và JSON bytes; nhưng chỉ khi chạy consumer business và quan sát database/read model sau commit mới chứng minh downstream effect.

### 2.1. Phân biệt event, message và record

- **Domain event**: sự kiện nghiệp vụ đã xảy ra hoặc trạng thái được công bố, ví dụ “đơn hàng đã được tạo”.
- **Message payload**: representation của event, có thể là JSON, Avro, Protobuf hoặc định dạng khác.
- **Kafka record**: tổ hợp `topic`, `key`, `value`, `headers`, partition/offset/timestamp được broker xử lý.
- **Consumer handler**: code nhận record, deserialize, validate và thay đổi business state.

Không nên coi tên Java class `OrderCreatedEvent` là một hợp đồng wire ổn định. Class có thể đổi package/tên trong một lần refactor, trong khi message contract cần hỗ trợ consumer thuộc nhiều ngôn ngữ và version.

## 3. Thiết kế một hợp đồng `OrderCreated` có thể kiểm chứng

Giả sử mỗi đơn hàng chỉ có một dòng sản phẩm để minh họa. SKU `BOOK-1` có giá authoritative `1500` minor units, khách đặt `quantity=2`, nên tổng đúng là `3000`.

### 3.1. Kafka key, payload, headers

| Vị trí | Trường | Ví dụ | Vai trò |
| --- | --- | --- | --- |
| Kafka topic | `orders.events` | — | Kênh giao tiếp được version/ownership quản lý |
| Kafka **key** | `orderId` | UUID | Gom các event của cùng order vào cùng partition trong một topic khi partitioning ổn định |
| Payload | `eventId` | UUID | Định danh lần phát sinh event, hỗ trợ idempotency |
| Payload | `orderId` | UUID | Định danh aggregate; phải khớp record key |
| Payload | `requestId` | UUID | Business idempotency key của command tạo order |
| Payload | `sku` | `BOOK-1` | Sản phẩm liên quan |
| Payload | `quantity` | `2` | Số lượng đã được xác nhận |
| Payload | `amountMinor` | `3000` | Tổng tiền theo minor units và chính sách tính giá |
| Payload | `currency` | `USD` | Tiền tệ, không suy đoán từ region |
| Payload | `schemaVersion` | `1` | Phiên bản representation, nếu contract yêu cầu |
| Payload | `occurredAt` | ISO-8601 UTC | Thời điểm event nghiệp vụ được tạo |
| Header | `event-type` | `OrderCreated` | Định tuyến/chẩn đoán theo loại event |
| Header | `schema-version` | `1` | Metadata version nếu protocol quy định |
| Header | `content-type` | `application/json` | Gợi ý content encoding/representation |
| Header | `X-Correlation-Id` | `it-flow-123` | Liên hệ HTTP command, log, outbox và consumer |
| Header tùy chọn | `traceparent` | W3C Trace Context | Distributed trace context do instrumentation quản lý |

**Đây là hợp đồng minh họa**, không phải định dạng bắt buộc của Kafka. Một tổ chức có thể dùng schema registry ID thay `schema-version`, CloudEvents headers, trace context chuẩn hóa hoặc đặt correlation ID trong payload. Điều quan trọng là **chốt hợp đồng và kiểm thử thống nhất**.

### 3.2. JSON payload minh họa

```json
{
  "eventId": "045a219a-aef2-4b3b-895c-5f44fe98de81",
  "orderId": "15ae96af-b41d-48a7-b4cb-06949c841f3a",
  "requestId": "d1f0b344-4cac-4d8f-b849-38779a080062",
  "sku": "BOOK-1",
  "quantity": 2,
  "amountMinor": 3000,
  "currency": "USD",
  "schemaVersion": 1,
  "occurredAt": "2026-12-12T08:30:00Z"
}
```

Một record Kafka tương ứng về mặt ý nghĩa:

```text
topic = orders.events
key   = 15ae96af-b41d-48a7-b4cb-06949c841f3a
value = UTF-8 bytes của JSON payload

headers:
  event-type       = UTF-8("OrderCreated")
  schema-version   = UTF-8("1")
  content-type     = UTF-8("application/json")
  X-Correlation-Id = UTF-8("it-order-412")
```

Kafka record headers mang **bytes**, không phải tự động là Java `String`. Producer và consumer phải thống nhất encoding. Với ứng dụng hỗn hợp Java, Go, Node.js và Python, UTF-8 cho các giá trị văn bản là lựa chọn phổ biến nhưng vẫn cần công bố.

### 3.3. Header trùng với payload phải nhất quán

Nếu payload có `schemaVersion=1` mà header `schema-version=2`, consumer có thể:

- Chọn nhầm schema/decoder.
- Route vào handler khác.
- Ghi sai telemetry hoặc DLQ reason.

Test nên assert **hai nguồn khớp nhau** khi cả hai được công bố. Nếu hệ thống đã chọn một nguồn sự thật duy nhất (ví dụ schema registry schema ID), không cần nhân bản version vô ích; càng nhiều bản sao cùng metadata, càng có nguy cơ drift.

### 3.4. Correlation ID khác event ID

`X-Correlation-Id` có thể được dùng cho nhiều event trong **cùng một workflow**, còn `eventId` phải nhận diện **một event cụ thể**. Không sinh `eventId` mới mỗi lần **retry publish cùng một logical event**, nếu consumer dựa vào event ID để deduplicate. Tương tự, khi retry HTTP command cùng `requestId`, idempotency phải được bảo toàn theo contract.

## 4. Phân biệt các loại ID dùng trong messaging

| Định danh | Nó đại diện cho | Khi nào giữ nguyên? | Cạm bẫy |
| --- | --- | --- | --- |
| `eventId` | Một logical event | Khi relay retry cùng event | Sinh ID mới trên retry làm consumer không deduplicate được |
| `orderId` / aggregate ID | Entity/aggregate nghiệp vụ | Qua mọi event của cùng order | Gửi Kafka key khác làm mất locality/ordering theo aggregate |
| `requestId` / idempotency key | Một lệnh nghiệp vụ từ caller | Khi caller retry cùng intent | Retry với key mới dẫn tới duplicate order |
| `correlationId` | Một luồng xử lý hoặc hành trình liên quan | Qua các hop thuộc cùng luồng theo policy | Relay tạo mới làm đứt truy vết |
| `causationId` | Event/command trực tiếp gây ra event hiện tại | Có thể là ID của event cha | Nhầm với correlation ID của toàn workflow |
| `traceId` | Distributed trace | Các spans thuộc cùng trace | Dùng làm business idempotency key là sai |
| `spanId` | Một span riêng | Thường thay đổi qua các hop | Assert outbound span ID bằng inbound gây false fail |
| Kafka offset | Vị trí trong một topic partition | Bền theo log/retention cụ thể | Offset không phải business event ID |

Một hệ thống có thể gộp hoặc đặt tên khác một số ID, nhưng phải viết rõ quan hệ. Ví dụ một saga có `correlationId` chung, nhiều `eventId` khác nhau và nhiều `causationId` liên kết theo cây.

### 4.1. Minh họa qua nhiều hop

```mermaid
sequenceDiagram
    participant H as HTTP / Order API
    participant DB as PostgreSQL / Outbox
    participant R as Relay
    participant K as Kafka
    participant I as Invoice Consumer
    H->>DB: POST /orders, requestId=R, correlationId=C
    Note over DB: Order ID=O, event ID=E
    DB->>R: Outbox E, order O, correlation C
    R->>K: key=O, eventId=E, correlation=C
    K-->>I: eventId=E, correlation=C
    I->>I: Deduplicate E, update read model
    Note over R,K: Retry publish cùng E nếu ack không chắc
```

Nếu relay không nhận được acknowledgement do network timeout, record có thể đã được broker nhận. Retry với **cùng eventId** giúp consumer phân biệt việc giao lại với logical event mới. Kafka producer idempotence có thể giúp tránh một số duplicate khi retry tại producer trong một session, nhưng **không thay thế** business event ID và consumer idempotency xuyên relay restart/replay.

## 5. Serialization: từ Java object sang bytes trên broker

### 5.1. Thứ tự đường đi

```text
Java OrderCreatedEvent
    -> Kafka value Serializer
    -> byte[]
    -> Kafka broker/topic
    -> byte[]
    -> Kafka value Deserializer
    -> Consumer object
    -> business handler
```

Lỗi có thể nằm ở **bất kỳ bước** nào. Một test Mockito xác minh `kafkaTemplate.send(event)` chỉ thấy đối tượng Java trước khi serialize; nó không chứng minh codec thực được cấu hình đúng.

### 5.2. Các lựa chọn phổ biến

| Định dạng | Ưu điểm | Nguy cơ cần test |
| --- | --- | --- |
| JSON UTF-8 | Dễ đọc và debug, nhiều runtime hỗ trợ | Field/type drift, numeric precision, unknown fields, strictness, date/time |
| Avro | Writer/reader schema resolution, phù hợp registry | Default, union, field rename, subject strategy, registry availability |
| Protobuf | Binary gọn, field number ổn định | Reuse number, unknown enum, presence, mapping JSON/Proto khác nhau |
| Java native serialization | Dễ với object Java trong phạm vi hẹp | Phụ thuộc class/version, rủi ro security, **không thích hợp làm hợp đồng liên service mặc định** |
| Plain String / bytes | Ít abstraction | Application phải tự quản lý schema, charset, error handling |

Không có “JSON luôn tốt nhất” hay “Avro luôn đúng”. Chọn codec theo số lượng consumer, nhu cầu versioning, tooling, payload size, compatibility policy và khả năng vận hành.

### 5.3. Spring Kafka `JsonSerializer` và type headers

Spring Kafka có `JsonSerializer` và `JsonDeserializer`. Một cấu hình có thể thêm header nội bộ như `__TypeId__` để mô tả **Java class name** của payload. Điều này tiện khi các service chia sẻ cùng type mapping, nhưng **không nên mặc định công bố tên package Java làm schema cross-language**.

Ví dụ một producer refactor `com.example.order.OrderCreatedEvent` thành package khác, consumer dùng type header cũ có thể bị lỗi dù JSON fields không đổi.

Các chiến lược:

- Cố định type mapping aliases theo policy giữa producer và consumer.
- Tắt Java type-info header ở boundary công khai và cấu hình consumer với **target event type** rõ ràng.
- Dùng Avro/Protobuf cùng schema registry/IDL phù hợp nếu hệ thống nhiều runtime.
- Test **bytes thực, headers thực và consumer decoder thực**, không chỉ `ObjectMapper.writeValueAsString`.

### 5.4. Key serializer khác value serializer

Producer thường cần:

```text
key.serializer   = StringSerializer
value.serializer = JsonSerializer<OrderCreatedEvent>
```

Nếu consumer dùng `StringDeserializer` cho value, nó có thể nhận JSON text nhưng **không phải đã decode thành event DTO**. Nếu producer đổi value sang Avro binary trong khi consumer vẫn JSON, record được Kafka broker chấp nhận nhưng consumer deserialization sẽ fail.

Để test wire contract đáng tin, có thể cho consumer đọc **raw bytes** bằng `ByteArrayDeserializer` rồi chạy parser/schema validator đúng định nghĩa. Cách này tách lỗi **producer serialize** khỏi lỗi **consumer deserialize**.

## 6. Schema: cấu trúc đúng chưa đủ ngữ nghĩa đúng

### 6.1. JSON Schema minh họa cho `OrderCreated`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderCreatedV1",
  "type": "object",
  "required": [
    "eventId", "orderId", "requestId", "sku",
    "quantity", "amountMinor", "currency",
    "schemaVersion", "occurredAt"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "format": "uuid"
    },
    "orderId": {
      "type": "string",
      "format": "uuid"
    },
    "requestId": {
      "type": "string",
      "format": "uuid"
    },
    "sku": {
      "type": "string",
      "minLength": 1
    },
    "quantity": {
      "type": "integer",
      "minimum": 1
    },
    "amountMinor": {
      "type": "integer",
      "minimum": 0
    },
    "currency": {
      "type": "string",
      "enum": ["USD"]
    },
    "schemaVersion": {
      "type": "integer",
      "const": 1
    },
    "occurredAt": {
      "type": "string",
      "format": "date-time"
    }
  }
}
```

Schema có thể bác bỏ thiếu field, sai type, quantity âm hoặc schemaVersion sai. **Tùy validator**, `format` có thể chỉ là annotation nếu chưa bật kiểm tra format. Khi cần bảo đảm UUID/date-time, test phải chọn validator/config phù hợp hoặc parse bằng API chuyên dụng.

JSON Schema trên **không** tự biết giá authoritative `1500` mỗi sản phẩm, hay row PostgreSQL của order đã commit. `amountMinor=1500` vẫn là integer không âm, dù đúng phải là `2 × 1500 = 3000`.

### 6.2. Các bất biến semantic đi kèm schema

| Bất biến | Cách quan sát |
| --- | --- |
| `record.key == event.orderId` | Đọc Kafka record thật; so key với payload |
| `amountMinor == quantity × unitPriceMinor` | Oracle từ fixture/catalog authoritative |
| `event.orderId` tồn tại trong DB sau commit | Query PostgreSQL theo orderId |
| `event.requestId` trùng command idempotency key | HTTP request ↔ outbox ↔ Kafka |
| `header.schema-version == payload.schemaVersion` | Header + body |
| `header.event-type == "OrderCreated"` | Header + event contract |
| `correlationId` giữ qua relay | HTTP/log/outbox header metadata |
| Event chỉ phát sau order commit theo policy | Outbox commit + relay/consumer test |
| Duplicate event không duplicate invoice | Consumer idempotency + read model |
| Các event cùng order được xử lý đúng thứ tự yêu cầu | Kafka key, partition/order và consumer state |

**Không chỉ so event với row DB nếu cả hai lấy cùng một giá trị sai.** Test cần một oracle độc lập từ business fixture, ví dụ `unitPriceMinor=1500` và `quantity=2`.

### 6.3. Schema evolution không phải chỉ tăng version

Khi producer V2 thêm `promotionCode` optional, consumer V1 cần chính sách unknown fields. Nếu producer đổi `amountMinor` từ minor units sang major units mà giữ JSON integer, schema validator có thể tiếp tục pass nhưng ledger consumer sai.

Vì vậy mỗi thay đổi cần:

1. Structural compatibility: field/type/default/enum/reader-writer.
2. Semantic compatibility: đơn vị, ý nghĩa, idempotency, ordering.
3. Operational compatibility: schema registry, topic routing, rolling deployment và dữ liệu cũ còn trong topic.
4. Consumer effect compatibility: read model, ledger, projection sau deserialize.

## 7. Avro và Protobuf: reader/writer khác phiên bản

### 7.1. Avro writer/reader schema resolution

Schema V1:

```json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "example.events",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amountMinor", "type": "long"},
    {"name": "currency", "type": "string"}
  ]
}
```

V2 thêm field optional có default:

```json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "example.events",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amountMinor", "type": "long"},
    {"name": "currency", "type": "string"},
    {"name": "promotionCode", "type": ["null", "string"],
     "default": null}
  ]
}
```

Với schema resolution phù hợp:

- **Reader V2 đọc writer V1**: có thể dùng default `null` cho `promotionCode` chưa tồn tại.
- **Reader V1 đọc writer V2**: có thể bỏ qua writer field không được reader yêu cầu, theo Avro resolution rules.
- Điều này **không** bảo đảm consumer V1 hiểu đúng một `amountMinor` đã đổi ý nghĩa.

Nếu dùng schema registry, bài compatibility test phải dùng **serializer/deserializer thực** và registry schema ID/subject strategy phù hợp; không giả định một số `schemaVersion` trong JSON tương đương schema registry validation.

### 7.2. Protobuf field numbers

```proto
syntax = "proto3";

package events;

message OrderCreated {
  string order_id = 1;
  int64 amount_minor = 2;
  string currency = 3;

  optional string promotion_code = 4;
}
```

Để tiến hóa an toàn:

- Không tái sử dụng **field number** đã dùng cho nghĩa khác.
- Khi loại bỏ field đã phát hành, đánh dấu number (và tên nếu cần) là `reserved` theo lịch sử.
- Xác định presence/default và unknown enum behavior của **generated code** ở các phiên bản cần hỗ trợ.
- Cẩn thận khi message đi qua gateway JSON hoặc DTO chuyển đổi, vì unknown fields có thể không được bảo toàn.
- Không kết luận tương thích chỉ vì binary parser không throw; semantic/ordering vẫn cần test.

### 7.3. Kafka schema registry compatibility modes

Các registry có thể hỗ trợ `BACKWARD`, `FORWARD`, `FULL` và dạng `*_TRANSITIVE` theo schema type và version. **Mode được kiểm ở phạm vi version nào phải được xác định cụ thể**.

Một test nên có fixture “writer V1 / reader V2” và “writer V2 / reader V1” khi rollout cho phép hai chiều. Nếu Kafka giữ event V1 nhiều tháng, consumer V2 còn phải **replay được V1**, không chỉ đọc event mới trong ngày deploy.

## 8. Header: metadata hữu ích nhưng không được tin vô điều kiện

### 8.1. Kafka headers là nhiều cặp key → byte[]

Kafka record có thể có **nhiều header cùng tên**. API như `headers().lastHeader(name)` trả header cuối theo tên, trong khi `headers().headers(name)` trả tập các giá trị.

Điều này đặt ra câu hỏi contract:

- Chỉ cho phép **một** `event-type` hay chấp nhận nhiều?
- Nếu trùng `X-Correlation-Id`, lấy first/last hay từ chối?
- Header `content-type` lấy từ producer hay từ proxy?
- Schema ID/version được quyết định bởi payload/registry hay header bên ngoài?

Đừng mặc định “header có tên đúng” là đủ; cần kiểm tra **số lượng, encoding, giá trị và chính sách xử lý trùng** đối với các trường quan trọng.

### 8.2. Đừng tin header như nguồn authorization

Correlation ID, event-type, tenant ID hoặc traceparent có thể bị producer không tin cậy giả mạo. Chúng **không phải** access token, không chứng minh user được quyền tạo order.

Nếu consumer xử lý message đa tenant:

- Xác thực/kiểm soát producer qua Kafka ACL/SASL/mTLS hoặc cơ chế tin cậy tương ứng.
- Kiểm tra domain tenant/aggregate/owner trong dữ liệu authoritative.
- Không dựa vào `X-Correlation-Id` hoặc `traceparent` để quyết định quyền.
- Không forward raw JWT, API key, refresh token hoặc PII vào Kafka headers để “tiện debug”.

### 8.3. W3C `traceparent` và correlation ID

Một W3C Trace Context header dạng:

```text
traceparent = 00-2c10db8f39bb4f07a198a4de156de21b-04857201d1c8a978-01
```

Header này mô tả trace context, không thay thế `eventId` hoặc `requestId`. Khi Kafka producer tạo outbound span, `trace-id` có thể giữ nguyên còn span ID/parent ID đổi theo hop. Vì vậy test không nên assert **byte-for-byte** outbound `traceparent` bằng inbound `traceparent` khi tracing instrumentation được bật.

Nếu dùng Micrometer Tracing/OpenTelemetry, ưu tiên inject/extract trace context bằng propagator thay vì tự nối chuỗi lấy từ request header chưa validate. Với consumer, trace context nên được phục hồi theo instrumentation và trust policy. Test có thể kiểm tra trace ID và mối quan hệ span trong collector/test tracer khi mục tiêu bao gồm distributed tracing.

### 8.4. Correlation ID nên đi qua outbox

Nếu ứng dụng dùng transactional outbox, `correlation_id` nên được lưu cùng event hoặc metadata outbox trong **transaction tạo order**. Relay phát lại từ DB vẫn có thể khôi phục correlation ID, không cần truy cập `ThreadLocal/MDC` của HTTP request đã kết thúc.

MDC là ngữ cảnh ghi log theo thread và có thể bị mất khi qua scheduler, Kafka listener hay executor. **Không trông chờ MDC tự lan qua broker.** Luồng propagation phải được thiết kế ở message/header hoặc tracing infrastructure.

## 9. Spring Kafka: ví dụ contract và cấu hình serializer

### 9.1. Java event DTO dùng trong ví dụ

```java
import java.util.UUID;

public record OrderCreatedEvent(
        String eventId,
        String orderId,
        String requestId,
        String sku,
        int quantity,
        long amountMinor,
        String currency,
        int schemaVersion,
        String occurredAt
) {}
```

Trong production có thể dùng `UUID`, `Instant` và schema/IDL rõ ràng; ví dụ dùng chuỗi để JSON wire shape dễ quan sát. **Không** chọn Java DTO tự phát triển này làm schema duy nhất khi có consumer nhiều ngôn ngữ; cần schema/contract file được quản lý phiên bản.

### 9.2. Producer gửi key và headers rõ ràng

```java
import java.nio.charset.StandardCharsets;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.springframework.kafka.core.KafkaTemplate;

public class OrderEventPublisher {

    private final KafkaTemplate<String, OrderCreatedEvent> kafka;

    public OrderEventPublisher(
            KafkaTemplate<String, OrderCreatedEvent> kafka) {
        this.kafka = kafka;
    }

    public void publish(
            OrderCreatedEvent event, String correlationId) {
        ProducerRecord<String, OrderCreatedEvent> record =
                new ProducerRecord<>(
                        "orders.events",
                        event.orderId(),
                        event);

        record.headers().add(
                "event-type",
                "OrderCreated".getBytes(StandardCharsets.UTF_8));
        record.headers().add(
                "schema-version",
                Integer.toString(event.schemaVersion())
                    .getBytes(StandardCharsets.UTF_8));
        record.headers().add(
                "content-type",
                "application/json".getBytes(StandardCharsets.UTF_8));
        record.headers().add(
                "X-Correlation-Id",
                correlationId.getBytes(StandardCharsets.UTF_8));

        kafka.send(record);
    }
}
```

**Lưu ý:** Method trên chưa đợi broker acknowledgement, chưa xử lý send failure và chưa kết hợp outbox. Nó chỉ minh họa **cách tạo ProducerRecord**. Trong service production, phải quản lý future/error callback, retry, idempotency và commit/ack policy. Nếu chỉ gọi `send(...)` rồi trả HTTP 201, không được kết luận record đã đến broker.

### 9.3. Serializer config phải đúng với hợp đồng

Producer dùng `StringSerializer` cho key và `JsonSerializer` cho value. Nếu muốn tránh leak Java class metadata:

```java
JsonSerializer<OrderCreatedEvent> eventSerializer =
        new JsonSerializer<OrderCreatedEvent>().noTypeInfo();
```

Ví dụ này sử dụng API Spring Kafka ở những phiên bản hỗ trợ `noTypeInfo()`. Với version khác, có thể cấu hình `JsonSerializer.ADD_TYPE_INFO_HEADERS=false`. Đừng tắt Java type headers khi consumer đang phụ thuộc chúng mà chưa di chuyển contract.

Nếu Kafka consumer muốn giải mã thành `OrderCreatedEvent`, hãy cấu hình target type/serializer đúng; không dựa vào Java class name được nhúng ngẫu nhiên từ producer mới.

## 10. Bài integration test: JUnit + Spring Boot + Kafka Testcontainers

Mục tiêu là kiểm tra **wire behavior thật**, không mock KafkaTemplate hoặc ConsumerFactory:

1. Spring tạo KafkaTemplate với `JsonSerializer`.
2. Test gửi `ProducerRecord` có key và headers được công bố.
3. Kafka broker thật nhận record qua Testcontainers.
4. Một `KafkaConsumer<String, byte[]>` độc lập đọc **raw payload bytes**.
5. Test kiểm tra bytes parse được thành JSON, field/schema, business oracle, key và headers.
6. Không sử dụng `Thread.sleep`; poll theo deadline hữu hạn và correlation ID.

### 10.1. Dependencies minh họa

Spring Boot 3.x, Java 17+ và Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.kafka:spring-kafka")
    implementation("org.springframework.boot:spring-boot-starter-json")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.springframework.kafka:spring-kafka-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:kafka")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

**Lưu ý tương thích Testcontainers:** Tên artifact/package của Kafka module đã thay đổi giữa các major version. Ví dụ lớp bên dưới dùng `org.testcontainers.containers.KafkaContainer` với Kafka image Confluent tương thích với dòng Testcontainers hỗ trợ lớp này. Trong các bản mới dùng `org.testcontainers.kafka.KafkaContainer`, hãy chỉnh import/dependency theo chính version của dự án; không trộn API của các major version.

### 10.2. Ví dụ lớp test đầy đủ về wire contract

```java
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.header.Header;
import org.apache.kafka.common.header.Headers;
import org.apache.kafka.common.serialization.ByteArrayDeserializer;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.StringSerializer;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.kafka.config.TopicBuilder;
import org.springframework.kafka.core.DefaultKafkaProducerFactory;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.serializer.JsonSerializer;
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(
    classes = OrderKafkaWireIT.TestBootApp.class,
    webEnvironment = SpringBootTest.WebEnvironment.NONE)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderKafkaWireIT {

    static final String TOPIC = "it.orders.events";

    @Container
    static final KafkaContainer kafka =
            new KafkaContainer(
                    DockerImageName.parse(
                        "confluentinc/cp-kafka:7.6.1"));

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add(
                "spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
    }

    // Ứng dụng test tối thiểu: không scan ngẫu nhiên services
    // khác hoặc kết nối database ngoài phạm vi wire test.
    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import(KafkaTestBeans.class)
    static class TestBootApp {
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class KafkaTestBeans {

        @Bean
        NewTopic orderEventsTopic() {
            return TopicBuilder.name(TOPIC)
                    .partitions(1)
                    .replicas(1)
                    .build();
        }

        @Bean("orderEventsTemplate")
        KafkaTemplate<String, OrderCreatedEvent> orderEventsTemplate() {
            Map<String, Object> props = Map.of(
                ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
                kafka.getBootstrapServers(),
                ProducerConfig.ACKS_CONFIG, "all");

            var factory =
                new DefaultKafkaProducerFactory<
                        String, OrderCreatedEvent>(
                    props,
                    new StringSerializer(),
                    new JsonSerializer<
                            OrderCreatedEvent>().noTypeInfo());

            return new KafkaTemplate<>(factory);
        }
    }

    @Autowired
    @Qualifier("orderEventsTemplate")
    KafkaTemplate<String, OrderCreatedEvent> kafkaTemplate;

    @Autowired ObjectMapper mapper;

    // Đọc custom header UTF-8. null giúp assert rõ khi thiếu.
    private static String header(
            Headers headers, String name) {
        Header found = headers.lastHeader(name);
        return found == null
                ? null
                : new String(found.value(), StandardCharsets.UTF_8);
    }

    @Test
    void serializesPayloadAndPreservesKeyAndHeaders()
            throws Exception {
        String orderId = UUID.randomUUID().toString();
        String eventId = UUID.randomUUID().toString();
        String requestId = UUID.randomUUID().toString();
        String correlationId = "it-flow-" + UUID.randomUUID();

        OrderCreatedEvent event = new OrderCreatedEvent(
            eventId,
            orderId,
            requestId,
            "BOOK-1",
            2,
            3000L,
            "USD",
            1,
            Instant.now().toString());

        // Group riêng để không đụng offset/assignment test khác.
        Properties consumerProps = new Properties();
        consumerProps.put(
                ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
                kafka.getBootstrapServers());
        consumerProps.put(
                ConsumerConfig.GROUP_ID_CONFIG,
                "wire-" + UUID.randomUUID());
        consumerProps.put(
                ConsumerConfig.AUTO_OFFSET_RESET_CONFIG,
                "earliest");
        consumerProps.put(
                ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG,
                "false");
        consumerProps.put(
                ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class);
        consumerProps.put(
                ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                ByteArrayDeserializer.class);

        try (KafkaConsumer<String, byte[]> consumer =
                     new KafkaConsumer<>(consumerProps)) {
            consumer.subscribe(List.of(TOPIC));

            ProducerRecord<String, OrderCreatedEvent> outbound =
                    new ProducerRecord<>(
                            TOPIC, orderId, event);

            outbound.headers().add(
                    "event-type",
                    "OrderCreated".getBytes(
                            StandardCharsets.UTF_8));
            outbound.headers().add(
                    "schema-version",
                    "1".getBytes(StandardCharsets.UTF_8));
            outbound.headers().add(
                    "content-type",
                    "application/json".getBytes(
                            StandardCharsets.UTF_8));
            outbound.headers().add(
                    "X-Correlation-Id",
                    correlationId.getBytes(
                            StandardCharsets.UTF_8));

            // Acknowledgement từ broker theo acks=all.
            kafkaTemplate.send(outbound)
                    .get(10, TimeUnit.SECONDS);

            ConsumerRecord<String, byte[]> observed = null;
            JsonNode observedBody = null;

            // Poll broker thật với deadline, không Thread.sleep.
            long deadline =
                    System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(15);

            while (System.nanoTime() < deadline
                    && observed == null) {
                ConsumerRecords<String, byte[]> batch =
                        consumer.poll(Duration.ofMillis(250));

                for (ConsumerRecord<String, byte[]> record : batch) {
                    JsonNode candidate =
                            mapper.readTree(record.value());

                    // Correlation bằng business key từ PAYLOAD,
                    // không lấy record đầu tiên thấy trong topic.
                    if (requestId.equals(
                            candidate.path("requestId").asText())) {
                        observed = record;
                        observedBody = candidate;
                        break;
                    }
                }
            }

            assertThat(observed)
                    .as("event for requestId=" + requestId)
                    .isNotNull();
            assertThat(observedBody).isNotNull();

            // A. Kafka record metadata và key.
            assertThat(observed.topic()).isEqualTo(TOPIC);
            assertThat(observed.key()).isEqualTo(orderId);
            assertThat(observed.value()).isNotEmpty();

            // B. Custom headers: bytes thực được đọc lại.
            assertThat(header(
                    observed.headers(), "event-type"))
                    .isEqualTo("OrderCreated");
            assertThat(header(
                    observed.headers(), "schema-version"))
                    .isEqualTo("1");
            assertThat(header(
                    observed.headers(), "content-type"))
                    .isEqualTo("application/json");
            assertThat(header(
                    observed.headers(), "X-Correlation-Id"))
                    .isEqualTo(correlationId);

            // Không leak Java class name trong __TypeId__.
            assertThat(observed.headers().lastHeader(
                    "__TypeId__")).isNull();

            // C. JSON type/schema assertions ở wire boundary.
            assertThat(observedBody.isObject()).isTrue();
            assertThat(observedBody.path("eventId").isTextual())
                    .isTrue();
            assertThat(observedBody.path("orderId").isTextual())
                    .isTrue();
            assertThat(observedBody.path("quantity")
                    .isIntegralNumber()).isTrue();
            assertThat(observedBody.path("amountMinor")
                    .isIntegralNumber()).isTrue();

            // D. Ý nghĩa nghiệp vụ và correlation phải đúng.
            assertThat(observedBody.path("eventId").asText())
                    .isEqualTo(eventId);
            assertThat(observedBody.path("orderId").asText())
                    .isEqualTo(orderId);
            assertThat(observedBody.path("requestId").asText())
                    .isEqualTo(requestId);
            assertThat(observedBody.path("quantity").asInt())
                    .isEqualTo(2);
            assertThat(observedBody.path("amountMinor").asLong())
                    .isEqualTo(2 * 1500L);
            assertThat(observedBody.path("currency").asText())
                    .isEqualTo("USD");
            assertThat(observedBody.path("schemaVersion").asInt())
                    .isEqualTo(1);

            // E. Round-trip DTO qua chính payload bytes.
            OrderCreatedEvent reloaded = mapper.treeToValue(
                    observedBody, OrderCreatedEvent.class);
            assertThat(reloaded.orderId()).isEqualTo(orderId);
            assertThat(reloaded.requestId()).isEqualTo(requestId);
        }
    }
}
```

### 10.3. Cách đọc kết quả theo mức bằng chứng

- **Kafka thật**: Producer và consumer thực trao đổi record qua broker của Testcontainers, không mock `KafkaTemplate`.
- **Serializer thật**: Producer dùng `JsonSerializer`; consumer đọc raw bytes do Kafka chuyển, không lấy Java object cũ từ bộ nhớ.
- **Key/header thật**: Test xác minh Kafka key và custom headers qua `ConsumerRecord`.
- **Schema-level**: Kiểm tra các field và JSON types quan trọng. Đây là **một phần** schema assertions, không thay một JSON Schema validator đầy đủ nếu contract quy định thêm enum/pattern/required/unknown-field rules.
- **Semantic-level**: So `amountMinor` với oracle riêng `2 × 1500`, so `orderId` với Kafka key và `requestId` với fixture.
- **DTO-level**: Parse lại thành `OrderCreatedEvent` để bắt mismatch Jackson mapping.

**Điều chưa chứng minh:** Consumer business thực đã commit read model, Kafka message được publish từ **outbox** theo đúng transaction, schema registry compatibility, hoặc Kafka cluster/TLS/ACL production. Những điều đó cần bài test tương ứng.

### 10.4. Vì sao nhóm consumer bắt đầu bằng `earliest`?

Nhóm consumer dùng `group.id` mới chưa có committed offset. `auto.offset.reset=earliest` giúp đọc từ đầu partition khi group chưa có offset, ngay cả khi consumer được assign sau khi producer gửi record. Trong suite chia sẻ topic, điều này có thể đọc cả message cũ; vì vậy bài test **lọc theo `requestId` riêng** và có deadline.

Nếu muốn test chỉ đọc những event mới sau một mốc, có thể tạo partition assignment/seek hoặc cơ chế consumer test phù hợp; đừng dùng một group ID cố định với committed offset cũ rồi suy rằng message mới đã mất.

### 10.5. Vì sao không assert đúng một record trong Kafka?

Kafka có thể giao lại record khi consumer rebalance/retry; hệ thống outbox relay cũng có thể publish lại khi ack không chắc chắn. Một bài wire test đơn gửi đúng một event có thể assert số record quan sát được theo phạm vi, nhưng **“exactly one message tồn tại vĩnh viễn”** không phải bảo đảm nghiệp vụ phổ quát.

Khi kiểm tra pipeline at-least-once, nên assert **một logical event ID**, consumer idempotency và **một business effect cuối**. Nếu contract yêu cầu không publish duplicate trong một tình huống cụ thể, có thể thêm test count/bounded window và điều kiện rõ ràng.

### 10.6. Điều chỉnh theo phiên bản Spring/Kafka

- `NewTopic` được KafkaAdmin tạo trong app context; nếu ứng dụng tắt auto-admin, cần quản lý topic riêng trước test.
- `@DynamicPropertySource` trỏ Spring đến bootstrap servers của Kafka container; không hardcode `localhost:9092` trong CI.
- `JsonSerializer.noTypeInfo()` tránh header class name nội bộ; nếu version Spring Kafka dùng API khác, cấu hình producer tương đương và kiểm chứng bằng raw consumer.
- `KafkaContainer` import khác nhau giữa một số phiên bản Testcontainers; dùng version bộ dependency thống nhất.
- Code test ở trên dùng **topic cố định trong container riêng theo class**. Nếu suite dùng shared broker, topic/group phải được namespace riêng theo run/test để không phụ thuộc dữ liệu khác.
- `@DirtiesContext(AFTER_CLASS)` giúp tránh Spring context cache tái sử dụng producer trỏ vào container đã dừng sau class, đổi lại thời gian startup.
- Dòng `implementation("...")` minh họa cho project sử dụng Gradle Kotlin DSL, không phải yêu cầu chạy build trong bước soạn tài liệu.

## 11. Đưa consumer thật vào phép kiểm thử

Bài mục 10 đọc bytes để xác định producer wire contract. Muốn chứng minh **consumer application thực**:

1. Đăng ký `@KafkaListener` với đúng topic, consumer group và deserializer.
2. Phát message V1 và V2 theo những contract được hỗ trợ.
3. Consumer validate event, key/header và invariant nghiệp vụ.
4. Consumer ghi projection/read model vào PostgreSQL qua transaction.
5. Bài test query DB theo `eventId` hoặc `orderId` bằng **polling có deadline**.
6. Phát lại cùng eventId, xác minh không phát sinh business effect thứ hai.

### 11.1. Deserializer đúng kiểu

Nếu producer không phát Java `__TypeId__` header, listener nên chọn DTO/schema rõ:

```java
Map<String, Object> consumerProps = Map.of(
    ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
    bootstrapServers,
    ConsumerConfig.GROUP_ID_CONFIG,
    "order-projection",
    ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class,
    ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    JsonDeserializer.class,
    JsonDeserializer.VALUE_DEFAULT_TYPE,
    "com.example.events.OrderCreatedEvent",
    JsonDeserializer.USE_TYPE_INFO_HEADERS,
    false
);
```

**Đây là phác thảo cấu hình**: `bootstrapServers` là giá trị môi trường, và `com.example.events.OrderCreatedEvent` phải là **class có thật** trong ứng dụng. Bản Spring Kafka khác có thể yêu cầu API/cấu hình tương ứng. Không bỏ qua trusted packages hoặc type validation; input Kafka không đáng tin vẫn có thể là bề mặt tấn công.

### 11.2. Một listener nên kiểm tra cả header và aggregate

```java
import java.nio.charset.StandardCharsets;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.common.header.Header;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class OrderCreatedListener {

    private final OrderProjectionService projection;

    OrderCreatedListener(OrderProjectionService projection) {
        this.projection = projection;
    }

    @KafkaListener(
        topics = "orders.events",
        groupId = "order-projection")
    void onMessage(
            ConsumerRecord<String, OrderCreatedEvent> record) {
        OrderCreatedEvent event = record.value();

        Header typeHeader = record.headers()
                .lastHeader("event-type");
        Header correlationHeader = record.headers()
                .lastHeader("X-Correlation-Id");

        if (event == null
                || typeHeader == null
                || correlationHeader == null) {
            throw new IllegalArgumentException(
                    "Missing event or required header");
        }

        String eventType = new String(
            typeHeader.value(), StandardCharsets.UTF_8);
        String correlationId = new String(
            correlationHeader.value(), StandardCharsets.UTF_8);

        if (!"OrderCreated".equals(eventType)
                || !event.orderId().equals(record.key())
                || correlationId.isBlank()) {
            throw new IllegalArgumentException(
                    "Event metadata/payload mismatch");
        }

        projection.applyOnce(event, correlationId);
    }
}
```

**Đây là skeleton**, cần `OrderProjectionService`, Kafka consumer deserializer, error handler/DLT và Spring context phù hợp. Khi một message bị lỗi, không bắt exception rồi âm thầm coi đã xử lý; phải có chính sách retry, DLT hoặc quarantine. Nếu message có thể gây side effect, tính idempotency phải nằm ở **tầng xử lý nghiệp vụ/DB**, không chỉ trong memory của listener.

### 11.3. Kiểm tra state cuối qua polling

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        Integer processed = jdbc.queryForObject("""
            SELECT COUNT(*)
            FROM processed_events
            WHERE event_id = ?
            """, Integer.class, eventId);

        assertThat(processed).isEqualTo(1);

        Long amount = jdbc.queryForObject("""
            SELECT amount_minor
            FROM order_projection
            WHERE order_id = ?
            """, Long.class, orderId);
        assertThat(amount).isEqualTo(3000L);
    });
```

Đoạn trên là **method body minh họa** cho test Spring Boot đã inject `JdbcTemplate`, dùng Awaitility và hai bảng projection đã được migration tạo. Không được kết luận consumer “chắc chắn không xử lý” chỉ vì query ngay sau send trả 0 — Kafka listener là bất đồng bộ.

### 11.4. DB transaction và Kafka offset không phải cùng transaction

Khi listener xử lý:

```text
Kafka poll
    -> deserialize
    -> domain validation
    -> PostgreSQL transaction: projection + processed_events
    -> commit DB
    -> commit/ack Kafka offset theo container policy
```

Có thể xảy ra: DB commit xong nhưng consumer crash trước khi commit offset. Khi restart, Kafka giao lại cùng event. Nếu DB có `UNIQUE(event_id)` và handler thiết kế idempotent, lần hai sẽ không tạo effect trùng.

Kafka “exactly-once processing” trong phạm vi Kafka transactions/Streams **không tự mở rộng** thành một transaction distributed bảo đảm exactly-once cho PostgreSQL, email, payment provider hoặc dịch vụ ngoài.

## 12. Idempotent consumer: eventId là chìa khóa, không phải offset

### 12.1. Schema tối giản

```sql
CREATE TABLE processed_events (
    event_id      UUID PRIMARY KEY,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_projection (
    order_id      UUID PRIMARY KEY,
    amount_minor  BIGINT NOT NULL,
    currency      CHAR(3) NOT NULL,
    last_event_id UUID NOT NULL
);
```

Tùy mô hình, cần version/ordering field, tenant ID, last processed version và domain-specific constraints bổ sung. Đây chỉ là ví dụ để minh họa deduplication.

### 12.2. Ghi dấu processed và projection trong một transaction

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderProjectionService {

    private final JdbcTemplate jdbc;

    OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(
            OrderCreatedEvent event, String correlationId) {
        UUID eventId = UUID.fromString(event.eventId());
        UUID orderId = UUID.fromString(event.orderId());

        int inserted = jdbc.update("""
            INSERT INTO processed_events(event_id)
            VALUES (?)
            ON CONFLICT (event_id) DO NOTHING
            """, eventId);

        if (inserted == 0) {
            return; // Cùng logical event đã áp dụng.
        }

        if (event.amountMinor() < 0
                || event.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid order event");
        }

        jdbc.update("""
            INSERT INTO order_projection(
                order_id, amount_minor, currency, last_event_id)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (order_id) DO UPDATE SET
                amount_minor = EXCLUDED.amount_minor,
                currency = EXCLUDED.currency,
                last_event_id = EXCLUDED.last_event_id
            """,
            orderId, event.amountMinor(),
            event.currency(), eventId);
    }
}
```

Vì `processed_events` và projection dùng **một PostgreSQL transaction**, exception sẽ rollback cả hai ghi. Retry sau crash có thể chạy lại an toàn hơn so với lưu eventId trong `HashSet` của process.

**Giới hạn:** Ví dụ chỉ minh họa cùng một event bị giao lại, không giải quyết hoàn toàn **out-of-order updates**. Nếu event `OrderUpdated` có version 3 đến trước version 2, một lệnh upsert đơn giản có thể ghi đè trạng thái mới bằng cũ. Cần aggregate version, expected sequence hoặc policy conflict phù hợp để bảo vệ thứ tự.

### 12.3. Kafka key không thay idempotency

Kafka key `orderId` quyết định partitioning theo partitioner hiện hành, nhưng:

- Nhiều event khác nhau có thể chia sẻ cùng key.
- Một event có thể bị retry và nhận nhiều offsets.
- Offset có thể thay đổi khi republish.
- Khi số partition tăng, mapping key → partition có thể thay đổi theo partitioner, ảnh hưởng giả định ordering liên phiên.

Vì vậy dùng **eventId** làm deduplication key của logical event và **orderId** làm aggregate correlation/ordering key; không dùng một offset để định danh nghiệp vụ vĩnh viễn.

## 13. Transactional outbox: đưa message qua ranh giới database → broker

### 13.1. Bài toán dual-write

Nếu OrderService trực tiếp làm:

```text
1. INSERT orders vào PostgreSQL
2. kafkaTemplate.send(OrderCreated)
```

hai hệ thống không tự nằm trong một transaction:

- DB commit thành công, Kafka publish fail → order không có event.
- Kafka publish thành công, DB rollback → consumer thấy order không tồn tại.
- Timeout làm không biết publish đã đến broker hay chưa.

Transactional outbox giảm vấn đề bằng cách ghi **order + outbox row trong một DB transaction**, rồi relay phát outbox sang Kafka bất đồng bộ.

### 13.2. Schema outbox gợi ý

```sql
CREATE TABLE orders (
    id           UUID PRIMARY KEY,
    request_id   UUID NOT NULL UNIQUE,
    sku          VARCHAR(100) NOT NULL,
    quantity     INTEGER NOT NULL CHECK (quantity > 0),
    amount_minor BIGINT NOT NULL CHECK (amount_minor >= 0),
    currency     CHAR(3) NOT NULL
);

CREATE TABLE outbox_events (
    event_id       UUID PRIMARY KEY,
    aggregate_id   UUID NOT NULL REFERENCES orders(id),
    event_type     VARCHAR(100) NOT NULL,
    schema_version INTEGER NOT NULL,
    correlation_id VARCHAR(160) NOT NULL,
    payload        JSONB NOT NULL,
    published_at   TIMESTAMPTZ
);
```

Trong transaction tạo order:

- Tạo `orderId` và `eventId` **một lần**.
- Lưu `orders` và `outbox_events` bằng cùng transaction.
- Payload, aggregate ID, correlation ID và schema version được ghi cùng nhau.
- Sau commit, relay lấy row chưa publish và tạo Kafka record.
- Nếu relay retry, giữ **eventId/correlationId** từ row gốc.
- `published_at` hoặc trạng thái phát chỉ phản ánh relay policy, không tự chứng minh consumer downstream đã xử lý.

### 13.3. Đường test tích hợp

```mermaid
flowchart LR
    HTTP["POST /orders<br/>requestId=R"] --> TX["OrderService<br/>DB transaction"]
    TX --> DB[("orders")]
    TX --> OB[("outbox_events<br/>E, R, C")]
    OB --> RELAY["Outbox relay"]
    RELAY --> K["Kafka record<br/>key=orderId"]
    K --> CON["Consumer"]
    CON --> PROJ[("projection + processed_events")]
    T["JUnit Test"] -. "assert after commit" .-> DB
    T -. "assert metadata" .-> K
    T -. "await deadline" .-> PROJ
```

Các assertion nên tách theo ranh giới:

1. HTTP response đúng status, order ID/request ID.
2. Sau response, PostgreSQL có **order + outbox** đúng correlation/eventId.
3. Kafka record cùng `eventId/orderId/requestId`, schema/version/headers đúng.
4. Consumer đọc message và projection hội tụ đúng; duplicate cùng eventId không tạo effect mới.
5. Khi OrderService rollback, không được có order/outbox mới theo business key. Nếu relay asynchronous, test cần quan sát đủ lâu theo contract hoặc dừng relay một cách kiểm soát để chứng minh negative condition.

Đừng ghi “Order API HTTP 201 ⇒ Kafka consumer xong” nếu kiến trúc thực sử dụng outbox bất đồng bộ.

## 14. Negative tests: message sai format, sai schema và sai metadata

### 14.1. Ma trận lỗi

| Case | Input/record | Kết quả mong đợi |
| --- | --- | --- |
| N01 | Value không phải JSON hợp lệ | Deserializer/error handler phân loại; không cập nhật projection |
| N02 | JSON thiếu `eventId` bắt buộc | Schema/domain validation fail; quarantine/DLT theo policy |
| N03 | `amountMinor` từ number thành string | Contract test fail nếu type yêu cầu integer |
| N04 | `schema-version` header khác payload | Consumer reject/log lỗi, không âm thầm chọn decoder sai |
| N05 | Header `event-type=OrderCancelled` với payload OrderCreated | Không route như OrderCreated |
| N06 | Kafka key không khớp `orderId` | Consumer reject hoặc quarantine theo contract |
| N07 | Thiếu `X-Correlation-Id` | Fail hoặc tạo tracking theo fallback policy, không tự tin rằng đã propagate |
| N08 | Hai header correlation cùng tên khác nhau | Phát hiện ambiguity theo policy |
| N09 | Event có `amountMinor=1500` nhưng đúng phải 3000 | Semantic assertion fail dù JSON Schema pass |
| N10 | Event V2 thêm field | Consumer V1 đọc được hoặc fail theo version contract |
| N11 | Consumer V2 replay event V1 | Reader/schema resolution đúng, missing/default có semantics rõ |
| N12 | Cùng eventId gửi hai lần | Projection/idempotency effect chỉ áp dụng một lần |
| N13 | Event version 3 đến trước version 2 | Không ghi đè state mới bằng state cũ |
| N14 | Relay crash sau Kafka ack nhưng trước đánh dấu published | Retry cùng eventId; consumer an toàn |
| N15 | Token/secret bị nhét vào header/tracing baggage | Bài test redaction/security fail |
| N16 | DLT message không còn thông tin truy vết an toàn | DLT policy test phát hiện metadata mất |

### 14.2. Poison message và retry vô hạn

Nếu consumer không deserialize được, một Kafka listener có thể lặp lại cùng record mãi nếu error handler chỉ retry không giới hạn, chặn tiến trình của partition.

Cần có chính sách:

- **Phân loại**: transient (database unavailable, dependency timeout) vs permanent (schema invalid, missing required field).
- **Retry budget/backoff** hữu hạn cho transient errors.
- **Dead-letter topic (DLT)** hoặc quarantine sau khi vượt hạn, với metadata đủ để điều tra.
- **Không commit thành công giả** cho message sai.
- **Không đưa raw PII/secrets** vào error header/log/DLT khi trái chính sách.
- **Không mất business event** khi chuyển DLT: cần hướng xử lý lại và ownership cụ thể.

Spring Kafka có `DefaultErrorHandler`, `DeadLetterPublishingRecoverer` và `ErrorHandlingDeserializer` cho nhiều cấu hình phù hợp, nhưng các API/behavior cần được cấu hình đúng phiên bản và test với broker thật. Đừng cho rằng annotation `@KafkaListener` tự mang retry/DLT policy mong muốn.

### 14.3. Deserialization thất bại có thể xảy ra trước listener

Nếu value deserializer ném lỗi khi `poll()`, method `@KafkaListener` chưa được gọi. Một `try/catch` chỉ bên trong listener không bắt được trường hợp đó.

`ErrorHandlingDeserializer` của Spring Kafka có thể giúp đưa thông tin deserialization exception vào record/header để container error handler xử lý theo policy. Test cần gửi **bytes sai thật** qua Kafka và quan sát record vào DLT/quarantine, không chỉ gọi trực tiếp method listener bằng Java object thiếu field.

### 14.4. DLT cũng có contract

Khi chuyển record lỗi sang DLT, cần xác định:

- Destination topic, key, value bytes và khả năng replay.
- Exception classification/error code (không leak stacktrace hoặc secret nếu policy cấm).
- Original topic/partition/offset được giữ ở metadata phù hợp.
- Correlation ID/eventId có còn truy vết được?
- Consumer DLT/quarantine có tránh tạo business side effect không?

Đừng giả định producer DLT có thể dùng cùng JsonSerializer với một record vốn **không parse được JSON**; serializer cho DLT phải hỗ trợ representation lỗi dự kiến (ví dụ raw bytes).

## 15. Headers trong Spring Kafka và tracing: những điểm dễ nhầm

### 15.1. Custom headers khác Kafka built-in metadata

Topic, partition, offset và record timestamp là **record metadata**, không phải tự động hiện thành các header `topic`/`offset` tùy ý. Spring Kafka có thể ánh xạ một số metadata sang `KafkaHeaders` khi dùng method arguments/Spring Messaging `Message<?>`, nhưng đây là **adapter layer**.

Không viết test so `headers().lastHeader("offset")` rồi xem đó là broker offset nếu contract không hề thêm header tên offset.

### 15.2. `KafkaHeaders.CORRELATION_ID` không phải luôn là business correlation ID

Spring Kafka có header/phương thức liên quan request/reply correlation. Một workflow dùng `ReplyingKafkaTemplate` có thể sử dụng correlation ID phục vụ matching reply, không nhất thiết là cùng ID do HTTP gateway gán.

Nên phân biệt:

- **Request/reply correlation** cho một tương tác messaging đồng bộ giả lập.
- **Business correlation** để nối toàn bộ order workflow.
- **Distributed trace context** để quan sát spans.

Nếu reuse cùng header name, phải công bố semantics và test các thành phần tương ứng, tránh một interceptor ghi đè ID của tầng khác.

### 15.3. Header duplicate và trust boundary

Một producer có thể thêm hai `X-Correlation-Id`. Kafka API cho phép nhiều values cho cùng key. Nếu consumer dùng `lastHeader` mà đầu vào đến từ producer không đáng tin, kết quả có thể bị kiểm soát bằng thứ tự append.

Với header quan trọng, chọn policy: **reject duplicate**, hoặc quy định rõ cách ưu tiên và kiểm provenance. Test gửi hai giá trị khác nhau để xác minh không route nhầm event hoặc log chéo tenant.

### 15.4. Tránh đưa secret vào traces

Một HTTP request có Bearer JWT, nhưng Kafka event chỉ cần actor ID được chuẩn hóa theo domain/audit policy và correlation ID. Không tự forward `Authorization`, cookie, refresh token, email hay card number qua Kafka `headers`, `baggage` hoặc `tracestate`.

Kafka có retention/replay, nhiều consumer groups và tooling quan sát; thông tin nhạy cảm bị đưa vào event có thể tồn tại lâu hơn một HTTP request rất nhiều.

## 16. Ordering, replay và versioning: key đúng vẫn cần domain rules

### 16.1. Ordering chỉ có phạm vi

Kafka cung cấp thứ tự record **trong cùng partition** theo offset. Nó không cung cấp total order giữa nhiều partitions của topic, cũng không bảo đảm handler processing theo business order khi ứng dụng làm thêm concurrency/async bên ngoài.

Nếu `orderId` là key và partition count/partitioner ổn định, event cùng order thường về cùng partition, giúp giữ thứ tự theo producer append. Nhưng:

- Multiple producers có thể race.
- Relay/outbox có thể xuất event không theo sequence nếu không kiểm soát claim/order.
- Tăng số partitions có thể thay mapping key → partition.
- Consumer handler có thể dispatch async và xử lý completion trái thứ tự.

Nếu nghiệp vụ yêu cầu `OrderCreated → OrderPaid → OrderShipped`, cần aggregate sequence/version hoặc state machine validation, không chỉ assert key đúng.

### 16.2. Replayed old messages vẫn cần được đọc

Khi consumer mới deploy, Kafka retention có thể giữ event được ghi bằng schema V1. Bài test chỉ publish V2 và đọc V2 sẽ bỏ qua một đường quan trọng.

Một compatibility test cần:

1. Fixture bytes/schema của producer V1 đã được phát hành.
2. Consumer V2 thật.
3. Kafka Testcontainers và group ID riêng, offset bắt đầu phù hợp.
4. Assert deserialization đúng field/default và projection đúng semantic.
5. Nếu không hỗ trợ V1, routing/retention/deprecation policy phải loại bỏ khả năng replay V1 có chủ đích.

### 16.3. Schema registry và content-type không thay business validation

Một Kafka record mang header `content-type=application/json` nhưng bytes là Avro không có nghĩa broker sẽ tự từ chối. Kafka lưu bytes; chính consumer/contract checker phải decode và xử lý lỗi. Tương tự, schema registry compatibility có thể pass khi một integer vẫn là integer dù business meaning đổi.

Cần test **hành vi thật**, không chỉ metadata được đặt một cách đẹp mắt.

## 17. Lập kế hoạch CI và mức cô lập

### 17.1. Các lớp test nên có

| Tầng | Công cụ | Kiểm chứng | Nhận xét |
| --- | --- | --- | --- |
| Serializer/DTO test | Jackson/Avro/Protobuf codec | Object ↔ bytes, field/type/default | Nhanh, không chứng minh broker |
| Producer wire test | Spring Kafka + Kafka Testcontainers | Key, bytes, headers, ack, schema | Ví dụ mục 10 |
| Consumer wire test | Kafka Testcontainers + real listener | Decode, validation, error mapping | Cần cấu hình error handler |
| Producer/consumer compatibility | Old/new schemas/compiled artifacts | Writer/reader matrix, replay V1 | Fixture phải độc lập với implementation mới |
| Outbox integration | PostgreSQL Testcontainers + relay | Transaction, eventId/correlation, publish retry | Không thay consumer effect |
| End-to-end projection | API + DB + Kafka + consumer | State sau commit/hội tụ | Đắt, nên chọn critical flows |
| Security/ACL/TLS | Kafka có SASL/mTLS hoặc sandbox | Auth, producer permissions, network | Broker local không thay toàn bộ production |
| Failure/retry/DLT | Kafka + controlled faulty consumer | Poison handling, DLT, replay | Có bounded retries/deadline |

Không nhất thiết chạy tất cả trong mọi PR. Nhưng một thay đổi vào serializer, event schema, header naming hoặc consumer mapping phải có **ít nhất một bài kiểm tra tương ứng** trên ranh giới có rủi ro.

### 17.2. Topic và consumer group isolation

- Dùng **Kafka container riêng** cho những test cần topic cố định đơn giản.
- Nếu dùng broker dùng chung, tạo topic/namespace theo run và consumer group riêng.
- Mỗi test có `eventId`/`orderId`/`requestId`/`correlationId` riêng.
- Không tin record đầu tiên trong topic là record của test; lọc theo business key.
- Với group ID mới và `earliest`, có thể gặp event cũ; có deadline và giới hạn.
- Không xóa topic của runner khác hoặc sửa ACL của broker chung để dọn test.
- Không dùng một static `BlockingQueue` chung cho nhiều tests mà không lọc/cleanup.

### 17.3. Polling thay `Thread.sleep`

Vì consumer bất đồng bộ, nên:

- Poll hoặc Awaitility với **deadline hữu hạn**, ví dụ 10–30 giây tùy SLA/test environment.
- Điều kiện dựa trên **eventId/correlationId cụ thể**.
- Không lặp nhanh mỗi 1ms gây tải broker/database.
- Không nuốt mọi exception hạ tầng rồi chờ đến hết deadline mới in lỗi chung chung.
- Phân biệt **broker readiness** và **message processing deadline**.
- Khi test khẳng định “không có event”, thiết kế quan sát có cửa sổ, hoặc tắt relay/consumer một cách có kiểm soát và chứng minh outbox không có row; không coi “poll một lần không thấy” là bằng chứng tuyệt đối.

### 17.4. Spring context cache và container lifecycle

`static @Container` thường sống theo test class. Spring TestContext có thể cache context lâu hơn, khiến `KafkaTemplate` hoặc consumer factory của class sau trỏ vào bootstrap server container đã dừng.

Có thể dùng `@DirtiesContext(AFTER_CLASS)` như ví dụ; hoặc thiết kế shared Kafka container với vòng đời rõ ràng và namespace riêng. Không trộn lifecycle để rồi chữa `Connection refused` bằng `Thread.sleep`.

### 17.5. Chẩn đoán failure

Một báo cáo CI hữu ích:

```text
Test: OrderKafkaWireIT.serializesPayloadAndPreservesKeyAndHeaders
Topic: it.orders.events
Producer serializer: JsonSerializer, no Java type-info header
Consumer deserializer: ByteArrayDeserializer
Event type: OrderCreated
Event ID: <synthetic UUID>
Order ID / Kafka key: <synthetic UUID>
Request ID: <synthetic UUID>
Correlation ID: <synthetic safe ID>
Expected schema version: 1
Expected amountMinor: 3000
Observed: <redacted summary>
Deadline: 15s
Failure category: topic / serializer / schema / header /
                  correlation / business invariant / timeout
```

Log các định danh synthetic và trạng thái an toàn; không dump JWT, API key, PII hoặc toàn bộ payload nhạy cảm. Nếu lỗi chỉ xuất hiện trên CI, đính kèm **version Kafka/serializer/schema và configuration nguồn**, không cần full secrets.

## 18. Bài tập: `EnrollmentCreated` qua API, outbox và Kafka

**Bối cảnh:** Một nền tảng học tập nhận `POST /enrollments`. Sau khi PostgreSQL commit enrollment, transactional outbox relay phát `EnrollmentCreated`. Consumer cập nhật read model.

### 18.1. Hợp đồng sự kiện

```json
{
  "eventId": "621cd0a1-bc93-43ca-803c-026bccdfba29",
  "enrollmentId": "7b81d100-ea61-4ca2-a025-bc85f2f669aa",
  "learnerId": "learner-it-42",
  "courseId": "course-it-7",
  "state": "ENROLLED",
  "schemaVersion": 1,
  "occurredAt": "2026-12-12T08:30:00Z"
}
```

Kafka record:

```text
topic = enrollments.events
key   = enrollmentId

headers:
  event-type       = EnrollmentCreated
  schema-version   = 1
  content-type     = application/json
  X-Correlation-Id = it-enrollment-flow-42
```

### 18.2. Test matrix

| Case | Hành động | Expected |
| --- | --- | --- |
| E01 | POST hợp lệ, outbox relay phát | Key bằng enrollmentId; payload/header/correlation đúng |
| E02 | JSON có đúng type, nhưng learnerId khác DB | Semantic assertion fail |
| E03 | Header `event-type` không khớp body | Consumer reject/quarantine |
| E04 | Thiếu correlation ID | Fail hoặc fallback được thiết kế; không giả định trace hoàn chỉnh |
| E05 | Duplicate cùng eventId | Projection chỉ update một logical lần |
| E06 | Retry relay với cùng eventId | Không double-count enrollment |
| E07 | Consumer V2 đọc event V1 | Default/unknown field policy đúng |
| E08 | JSON malformed | DLT/error handler chạy; không commit projection sai |
| E09 | Kafka key khác enrollmentId | Reject hoặc báo lỗi định danh aggregate |
| E10 | Event V2 thêm `completionDeadline` | Consumer V1 đọc được theo compatibility policy |
| E11 | Event `EnrollmentCancelled` đến sau Created | State machine cập nhật đúng thứ tự/aggregate |
| E12 | Consumer crash sau DB commit trước offset ack | Replay không duplicate effect |
| E13 | Event chứa raw bearer token trong header | Security/redaction test fail |
| E14 | Two concurrent tests trên một broker | Topic/group/key isolation, không lẫn event |
| E15 | HTTP 201 nhưng relay chưa gửi | Outbox có row; không assert consumer xong quá sớm |

### 18.3. Nhiệm vụ thực hiện

1. Viết JSON Schema V1 hoặc Avro/Protobuf tương ứng, kèm tiêu chí required/type/version.
2. Tạo PostgreSQL + Kafka Testcontainers; migration tạo `enrollments`, `outbox_events` và projection tables.
3. Sinh `eventId`, `enrollmentId`, `requestId` và correlation ID khác nhau cho mỗi test.
4. Gọi HTTP `POST /enrollments` bằng server thật; query DB sau commit.
5. Dùng Spring Kafka producer/relay thật để phát record với key/headers được công bố.
6. Dùng consumer đọc raw bytes rồi chạy deserializer/validator; assert key, schema và header.
7. Dùng listener thật để ghi projection; poll DB theo `eventId` bằng deadline.
8. Gửi lại event có cùng ID; kiểm tra processed-events uniqueness và projection không tăng trùng.
9. Thử message sai định dạng; xác minh DLT và cleanup theo ownership.
10. Thử V1/V2 producer–consumer matrix; ghi rõ version chưa được hỗ trợ.
11. Kiểm tra không forward access token hoặc PII qua message/tracing baggage.
12. So sánh expected từ fixture authoritative, không chỉ đối chiếu hai bản sao payload sai.

### 18.4. Lời giải gợi ý

```text
Producer:
  enrollmentId = E
  eventId      = EV
  correlationId= C
  topic        = enrollments.events
  key          = E
  value        = serialized EnrollmentCreatedV1
  headers      = event-type, schema-version, content-type,
                 X-Correlation-Id=C

Wire test:
  Kafka consumer nhận raw bytes theo unique group
  validate header UTF-8 + required JSON fields
  assert key == payload.enrollmentId
  assert header.version == payload.schemaVersion
  assert payload IDs == fixture IDs
  assert no Authorization/refresh token in headers

Consumer test:
  read event V1 with correct decoder
  verify learnerId/courseId match business state
  BEGIN PostgreSQL TRANSACTION
    INSERT processed_events(eventId) ON CONFLICT DO NOTHING
    nếu insert mới: UPSERT projection theo domain rules
  COMMIT DB
  commit Kafka offset theo container policy
  replay EV -> no duplicate business effect
```

### Câu hỏi tự đánh giá

1. **Tại sao KafkaTemplate send success chưa chứng minh consumer xử lý?** Nó chỉ xác nhận bước publish/ack theo config, không bảo đảm decode/DB commit downstream.
2. **Kafka key và `eventId` khác nhau ra sao?** Key dùng partitioning/aggregate locality, eventId định danh logical event để deduplicate.
3. **Tại sao header là byte[]?** Kafka header API lưu bytes; producer/consumer phải thống nhất charset/encoding.
4. **Vì sao JsonSerializer `__TypeId__` có thể gây rủi ro?** Consumer cross-language hoặc Java package refactor có thể không hiểu class name.
5. **JSON Schema pass có chứng minh amountMinor đúng không?** Không; cần oracle nghiệp vụ từ giá/quantity.
6. **Tại sao không dùng correlation ID để cấp quyền?** Nó là định danh truy vết, có thể bị giả mạo; không phải credential.
7. **Vì sao `traceparent` không phải `requestId`?** Trace context mô tả spans; requestId định danh business command/replay.
8. **Vì sao consumer V2 phải đọc event V1?** Kafka retention/replay có thể đưa dữ liệu lịch sử vào consumer mới.
9. **Event trùng có thể có offset khác không?** Có; retry/republish tạo record khác dù cùng logical eventId.
10. **Kafka exactly-once có tự bảo đảm PostgreSQL exactly-once không?** Không; cần idempotency/transaction ở DB.
11. **Vì sao deserializer exception có thể xảy ra trước listener?** Decode xảy ra trong consumer poll/container trước khi handler Java chạy.
12. **Tại sao không assert record đầu tiên?** Topic có thể có message từ test khác hoặc offset cũ; phải lọc theo business key.
13. **Vì sao 401 HTTP không liên quan trực tiếp đến Kafka ACL?** HTTP token và broker authorization là các trust boundaries khác nhau.
14. **Tại sao một field mới kiểu integer vẫn có thể breaking?** Ý nghĩa/đơn vị/default có thể thay đổi dù binary/JSON type hợp lệ.
15. **Khi nào cần DLT?** Khi message không thể xử lý sau policy retry, cần quarantine/diagnosis/replay rõ.

## 19. Checklist trước khi hoàn thành messaging integration test

- [ ] Tôi định nghĩa ranh giới: producer wire, consumer deserializer, outbox, broker hay end-to-end projection.
- [ ] Event có schema/version contract; không chỉ dùng Java class name làm giao thức.
- [ ] Kafka key được chọn theo aggregate/ordering policy, không ngẫu nhiên.
- [ ] Event ID khác requestId và correlation ID theo semantics đã công bố.
- [ ] Correlation ID đi qua HTTP → DB/outbox → Kafka → consumer, không tự sinh lại khi retry cùng workflow.
- [ ] Custom headers có tên, encoding UTF-8/value và duplicate-header policy rõ.
- [ ] Không dựa vào `KafkaHeaders.CORRELATION_ID` khi đang cần business correlation mà chưa quy định semantics.
- [ ] `traceparent` do instrumentation/propagator quản lý và không bị assert sai parent-child relation.
- [ ] Producer dùng serializer thật và test kiểm raw bytes qua broker thật.
- [ ] Consumer dùng deserializer đúng schema/type; JSON Schema/Avro/Protobuf compatibility được kiểm tra riêng.
- [ ] Nếu dùng JsonSerializer, đã có quyết định rõ về Java `__TypeId__` headers/type mappings.
- [ ] Field required/type/enum/default được validate theo schema version.
- [ ] Semantic invariants kiểm bằng oracle độc lập: aggregate ID, amount, status, DB state, không chỉ type.
- [ ] Header `event-type`/`schema-version` nhất quán với payload/registry khi contract yêu cầu.
- [ ] Event V1 vẫn được consumer V2 đọc nếu còn khả năng replay.
- [ ] Key/topic/partitioning/version changes được xem xét về ordering và rollout.
- [ ] Kafka broker ack không bị nhầm với consumer commit hoặc PostgreSQL transaction.
- [ ] Outbox ghi cùng business row trong một DB transaction, relay retry giữ eventId.
- [ ] Consumer áp dụng idempotency bằng durable store, không chỉ `HashSet` trong memory.
- [ ] Replay cùng eventId không nhân đôi side effects; out-of-order events có rule riêng.
- [ ] Message lỗi được phân loại transient/permanent và có bounded retries/DLT policy.
- [ ] Deserialization failure được kiểm ngay ở consumer container, không chỉ catch trong listener.
- [ ] Không log/propagate JWT, API key, refresh token, PII trong header/payload/tracing nếu không được phép.
- [ ] JUnit test có topic/group/event IDs riêng hoặc container isolation; không xóa dữ liệu dùng chung.
- [ ] Consumer polling có deadline, lọc theo request/eventId, không dùng `Thread.sleep` cố định.
- [ ] Spring TestContext cache và Testcontainers lifecycle không khiến producer/consumer trỏ vào broker đã dừng.
- [ ] Nếu test PostgreSQL, fixture được commit trước HTTP, và cleanup chỉ xóa rows thuộc quyền test.
- [ ] Báo cáo CI nêu serializer/schema version/topic/key/correlation/error category mà không lộ secret.
- [ ] Kết luận ghi rõ đã kiểm **bytes, metadata, schema, semantics và downstream effects** ở mức nào.

## Ghi nhớ

**Một Kafka message không chỉ là payload Java object.** Nó có **key, value bytes, schema, headers và delivery semantics** cần được xác minh qua broker thực. `eventId` dùng để nhận diện và deduplicate logical event; `orderId` làm aggregate key; `requestId` nhận diện business command; `correlationId` nối log/workflow; `traceparent` dành cho distributed tracing. Các ID này có thể liên quan nhưng không nên bị dùng thay nhau. Serialization/schema đúng chưa bảo đảm **số tiền, trạng thái hay dữ liệu DB đúng**, và Kafka acknowledgement chưa bảo đảm **consumer đã commit**. Hãy kết hợp **JUnit, Spring Kafka, Testcontainers, PostgreSQL/outbox, schema compatibility tests và polling có deadline**, cùng fixture riêng và tiêu chí no-secret/no-duplicate, để bảo vệ toàn bộ ý nghĩa message trong CI.
