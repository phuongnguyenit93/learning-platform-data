# Đối chiếu producer, consumer và hợp đồng dùng chung

## 1. Vấn đề: cùng một thông điệp nhưng hai phía hiểu khác nhau

Một hệ thống đặt hàng có thể có hai dịch vụ độc lập:

- **Ordering Service** là *producer*: sau khi đơn hàng được xác nhận, dịch vụ phát sự kiện `OrderPlaced` vào Kafka.
- **Fulfillment Service** là *consumer*: đọc `OrderPlaced` để tạo yêu cầu chuẩn bị hàng và cập nhật trạng thái xử lý.

Producer có thể chạy xanh với unit test chỉ kiểm tra `kafkaTemplate.send(...)` được gọi. Consumer cũng có thể chạy xanh khi nhận một JSON do chính consumer tự tạo. Nhưng hai dịch vụ vẫn không tích hợp được nếu producer thực tế phát `order_id` trong khi consumer đợi `orderId`, hoặc producer gửi số tiền dưới đơn vị đồng còn consumer diễn giải là xu.

Một lỗi khác khó phát hiện hơn: JSON vẫn parse được, các field đều có mặt, nhưng consumer dùng `eventId` làm idempotency key trong khi producer tạo lại `eventId` mỗi lần retry cùng một sự kiện. Dữ liệu hợp lệ về cú pháp nhưng **hợp đồng nghiệp vụ đã bị phá vỡ**.

Vì vậy, kiểm thử hợp đồng không chỉ đặt câu hỏi “định dạng JSON này có hợp lệ không?”, mà còn hỏi:

> Producer có thực sự tạo ra thông điệp thỏa hợp đồng đã thống nhất, consumer có thực sự đọc và xử lý được thông điệp ấy, và thay đổi phiên bản có giữ được những consumer cần hỗ trợ hay không?

Bài thuộc chương **Dữ liệu và hợp đồng** trong module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Module hướng tới thiết kế integration test xác minh tương tác thực giữa API, service, database, messaging và các phụ thuộc bên ngoài, với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trên CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt hợp đồng **schema**, **ngữ nghĩa**, **transport**, **vòng đời** và **chính sách lỗi**.
2. Xác định vai trò của producer, consumer và nguồn hợp đồng chung, tránh “test cùng một giả định sai ở cả hai phía”.
3. Thiết kế JSON event contract có định danh, timestamp, key, version và unit rõ ràng.
4. Kiểm tra producer xuất đúng bytes, headers, key, topic và event payload thật.
5. Kiểm tra consumer deserialize một payload chuẩn độc lập, xử lý đúng dữ liệu và commit state.
6. Dùng JSON Schema, Avro/Protobuf, OpenAPI hoặc Pact đúng phạm vi; không suy diễn schema validation bằng chứng minh nghiệp vụ.
7. Phân tích backward/forward compatibility khi thêm, đổi tên, bỏ field hoặc đổi meaning.
8. Xây dựng integration test Spring Kafka + PostgreSQL Testcontainers và fixture theo `eventId` riêng.
9. Thiết lập contract gate trong CI để thay đổi breaking bị phát hiện trước khi triển khai.
10. Nhận biết các rủi ro redelivery, idempotency, schema registry, consumer lag và rollout nhiều phiên bản.

## 2. Producer, consumer và “hợp đồng dùng chung” là những gì?

**Producer** là bên tạo hoặc trả dữ liệu qua một ranh giới: Kafka publisher, HTTP API provider, outbox publisher, file exporter hoặc service phát event.

**Consumer** là bên phụ thuộc vào dữ liệu đó: Kafka listener, HTTP client, downstream worker hoặc hệ thống đọc file. Một service có thể vừa là consumer của một API, vừa là producer của một event khác.

**Hợp đồng (contract)** là tập yêu cầu mà hai phía cùng phải đáp ứng tại ranh giới tích hợp. Contract không đồng nhất với một Java class được đưa vào thư viện dùng chung: class chỉ mô tả một phần kiểu dữ liệu, còn HTTP status, broker topic, header, transaction timing, ordering và cách hiểu số tiền có thể nằm ngoài nó.

### 2.1. Những lớp hợp đồng cần đối chiếu

| Lớp hợp đồng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Cấu trúc/schema** | Field nào bắt buộc, kiểu gì, được null không? | `orderId: UUID string`, `amountMinor: integer` |
| **Ngữ nghĩa** | Giá trị mang ý nghĩa gì, đơn vị nào? | `amountMinor` là đơn vị tiền nhỏ nhất của currency, không phải float |
| **Transport/envelope** | Gửi ở đâu, key/header/content type thế nào? | Topic `orders.placed.v1`, Kafka key bằng `orderId` |
| **Thời điểm/vòng đời** | Khi nào event được phát và có thể quan sát? | Chỉ phát sau khi order transaction commit theo thiết kế outbox |
| **Tương thích phiên bản** | Phiên bản cũ/mới có đọc được nhau? | Consumer v1 vẫn xử lý được event v2 thêm field tùy chọn |
| **Chính sách lỗi** | Khi nhận payload sai hoặc xử lý lỗi thì làm gì? | Retry có giới hạn, DLT, không commit offset trước DB state |
| **Năng lực vận hành** | Có thể truy vết/điều tra không? | `eventId`, `correlationId`, schema ID/version, logs |
| **Bảo mật/dữ liệu** | Ai được nhận dữ liệu và dữ liệu nhạy cảm nào bị cấm? | Không gửi token/PII không cần thiết trong event |

Một schema pass không chứng minh tất cả các hàng còn lại. Test cần tách mức bằng chứng cho phù hợp.

### 2.2. Hình dung đường đi

~~~mermaid
flowchart LR
    A[Ordering API] --> DB[(PostgreSQL)]
    DB --> OB[Outbox publisher]
    OB --> K[(Kafka: orders.placed.v1)]
    K --> FC[Fulfillment consumer]
    FC --> FDB[(Fulfillment database)]
    CC[[Shared contract: schema + semantics + topic/key]] -. verify .-> OB
    CC -. verify .-> FC
    VT[Contract verification in CI] -. gate .-> CC
~~~

Hợp đồng được dùng để **đối chiếu cả hai phía**; nó không tự biến một integration test thành end-to-end test. Khi cần xác nhận rằng dữ liệu thật đi xuyên Kafka đến database của consumer, phải có thêm một bài broker integration.

## 3. Một ví dụ hợp đồng cụ thể: `OrderPlaced` v1

Giả sử Ordering Service phát sự kiện sau khi đơn hàng được commit. Một message payload điển hình:

~~~json
{
  "eventId": "b33be727-2459-4ea1-bd09-186e1845be54",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "occurredAt": "2026-12-12T03:00:00Z",
  "correlationId": "it-req-7b93",
  "orderId": "625c36bd-aa6a-41f7-9e50-4ddd876d1313",
  "currency": "VND",
  "amountMinor": 259900,
  "items": [
    {
      "sku": "BOOK-001",
      "quantity": 2,
      "unitPriceMinor": 129950
    }
  ]
}
~~~

Đây là **event ví dụ** của hệ thống giả định, không phải một chuẩn chung bắt buộc cho mọi doanh nghiệp.

### 3.1. Contract transport đi kèm payload

| Thành phần | Quy ước được thống nhất | Lý do |
| --- | --- | --- |
| Kafka topic | `orders.placed.v1` | Người dùng và broker định tuyến được event |
| Kafka key | `orderId` dạng chuỗi UUID | Các event cùng order thường vào cùng partition nếu số partition/key strategy không đổi |
| Value serialization | UTF-8 JSON | Producer/consumer dùng cùng encoding/format |
| Header `event-type` | `OrderPlaced` | Cho hệ thống trung gian phân loại nếu cần |
| Header `content-type` | `application/json` | Khai báo representation |
| Header `schema-version` | `1` hoặc schema identifier thống nhất | Hỗ trợ route/diagnostics; không thay thế validation |
| Event ID | UUID ổn định cho cùng sự kiện nghiệp vụ được phát lại | Hỗ trợ idempotency |
| Correlation ID | Từ request/trace gây ra nghiệp vụ | Tìm chuỗi xử lý qua các service |
| Timestamp | RFC 3339 UTC instant | Tránh ambiguity timezone |

**Lưu ý Kafka ordering:** cùng key thường được partitioner gán cùng partition trong điều kiện cấu hình/partition count tương thích, và Kafka bảo toàn thứ tự record **trong một partition** theo log. Không có thứ tự toàn cục giữa nhiều partitions; thay đổi partition count hoặc producer configuration có thể làm thay đổi mapping key → partition. Không dùng một Kafka key như bằng chứng thứ tự tuyệt đối trên toàn topic.

### 3.2. Contract ngữ nghĩa quan trọng hơn tên field

- `eventId` định danh một sự kiện nghiệp vụ; khi retry gửi lại **cùng sự kiện**, giữ nguyên event ID, không tạo mới mỗi lần publish.
- `orderId` định danh đơn hàng đã được tạo; consumer không tự hiểu nó là `customerId`.
- `occurredAt` là thời điểm sự kiện xảy ra theo contract, không phải thời điểm consumer nhận.
- `amountMinor` là số nguyên đơn vị tiền nhỏ nhất; khi `currency=VND`, phải định nghĩa chính xác đơn vị và chính sách làm tròn. Không dùng float để biểu diễn tiền.
- `items[].quantity` là số lượng nguyên dương; `unitPriceMinor` có đơn vị nhất quán với `currency`.
- Với event này, giả sử `amountMinor` bằng tổng `quantity × unitPriceMinor` sau điều chỉnh đã được định nghĩa trong business policy. Nếu có discount/tax/shipping, contract phải mô tả cách tính thay vì tự suy ra.
- `schemaVersion=1` chỉ biểu diễn phiên bản payload theo quy ước này; không có nghĩa consumer tự được cập nhật code khi trường tăng version.

**Điểm kiểm thử:** hai phía có thể đồng ý field `amountMinor: integer` nhưng vẫn sai nếu một bên gửi “đồng” và bên kia đọc “xu”. Schema không diễn đạt đầy đủ những semantics đó.

## 4. Định nghĩa một JSON Schema làm hiện thực hóa một phần contract

Ví dụ dưới đây dùng JSON Schema 2020-12 cho payload ở mục trước:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderPlacedV1",
  "type": "object",
  "required": [
    "eventId",
    "eventType",
    "schemaVersion",
    "occurredAt",
    "orderId",
    "currency",
    "amountMinor",
    "items"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "format": "uuid"
    },
    "eventType": {
      "const": "OrderPlaced"
    },
    "schemaVersion": {
      "const": 1
    },
    "occurredAt": {
      "type": "string",
      "format": "date-time"
    },
    "correlationId": {
      "type": "string",
      "minLength": 1
    },
    "orderId": {
      "type": "string",
      "format": "uuid"
    },
    "currency": {
      "type": "string",
      "pattern": "^[A-Z]{3}$"
    },
    "amountMinor": {
      "type": "integer",
      "minimum": 0
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["sku", "quantity", "unitPriceMinor"],
        "properties": {
          "sku": {
            "type": "string",
            "minLength": 1
          },
          "quantity": {
            "type": "integer",
            "minimum": 1
          },
          "unitPriceMinor": {
            "type": "integer",
            "minimum": 0
          }
        },
        "additionalProperties": true
      }
    }
  },
  "additionalProperties": true
}
~~~

### 4.1. Vì sao cho phép field bổ sung?

`"additionalProperties": true` thể hiện chiến lược **consumer có thể nhận thêm field** mà schema hiện tại không liệt kê, hữu ích cho tiến hóa *additive*. Tuy vậy, nó **không ép Jackson hay consumer code thực tế phải bỏ qua field lạ**. Consumer có thể cấu hình deserialize strict và vẫn từ chối payload mới; đây là lý do cần test consumer thực chứ không chỉ test schema.

Một dự án có thể chọn `additionalProperties: false` cho contract rất chặt. Đánh đổi là event thêm field sẽ phá hợp đồng cũ nếu vẫn dùng cùng schema ID/version. Quyết định này phải gắn với chính sách versioning và consumer rollout.

### 4.2. Những ràng buộc mà schema này chưa chứng minh

JSON Schema trên chưa bảo đảm:

- `amountMinor` đúng bằng tổng các line items sau taxes/discounts.
- `eventId` có tính ổn định qua retry và không tái sử dụng cho event khác.
- `orderId` thật sự tồn tại trong database của producer.
- `occurredAt` xảy ra sau/sát transaction commit theo rule nghiệp vụ.
- Kafka record có key bằng `orderId` và được phát ở đúng topic.
- Consumer xử lý hai delivery cùng event ID chỉ một lần.
- Schema registry cho phép version mới theo đúng compatibility policy.

Ngoài ra, trong JSON Schema 2020-12, việc một validator **assert** `format` như `uuid` hoặc `date-time` còn phụ thuộc cấu hình/vocabulary hỗ trợ. Không mặc định mọi validator đều bác bỏ chuỗi `not-a-date` chỉ vì có khai báo `format`. Kiểm tra behavior của validator/phiên bản thư viện dùng trong CI.

### 4.3. Nguồn dữ liệu hợp đồng phải có chủ sở hữu

Một cấu trúc quản lý contract có thể trông như:

~~~text
contracts/
└── events/
    └── ordering/
        └── OrderPlaced/
            ├── v1.schema.json
            ├── example-valid-v1.json
            ├── example-invalid-missing-order-id.json
            └── README-semantics.md
~~~

Đây chỉ là sơ đồ minh họa cấu trúc có thể sử dụng, **không phải đường dẫn tệp của module đang được chỉnh sửa**.

Contract cần có owner, review process, version, consumer support window và cách phát hành. Không nên coi bản JSON đầu tiên một người tự tạo trong test là “sự thật” nếu chưa đối chiếu với consumer thật.

## 5. Hai mô hình hợp đồng: shared schema và consumer-driven contract

### 5.1. Shared/schema-first contract

Hai bên cùng dùng một tài liệu/hợp đồng trung tâm như:

- JSON Schema cho event JSON.
- Avro hoặc Protobuf schema cho message serialization.
- OpenAPI cho HTTP endpoints.
- AsyncAPI cho tài liệu interface/event-driven APIs.
- Tài liệu semantics/compatibility policy kèm ví dụ payload.

Ưu điểm: có điểm chuẩn được version, review và chia sẻ. Nhược điểm: một schema được thiết kế từ producer có thể **không chứa những kỳ vọng nghiệp vụ thật của consumer**, hoặc hai bên chỉ validate cùng một schema yếu nên đều pass nhưng vẫn không hiểu nhau.

### 5.2. Consumer-driven contract

Consumer công bố các tương tác mà nó thực sự cần: path/header/status/body hoặc một dạng message payload/metadata. Producer/provider chạy **provider verification** để chứng minh implementation hiện tại đáp ứng kỳ vọng ấy.

Một hệ sinh thái thường nhắc đến là **Pact**:

1. Consumer test tạo và xuất contract từ các kỳ vọng thực sự được sử dụng.
2. Contract artifact được công bố vào nơi chia sẻ (ví dụ broker/repository).
3. Producer/provider verification chạy trên implementation thật với các provider states phù hợp.
4. CI/deployment gate kiểm tra các consumer/provider versions dự kiến sẽ cùng tồn tại.

Pact không thay thế cần thiết cho schema registry hoặc integration test broker. Với HTTP, provider verification thường tập trung vào HTTP interactions; với asynchronous messages, cách dựng verifier và message provider cần theo khả năng của phiên bản thư viện đang dùng.

### 5.3. Chọn mô hình nào?

| Nhu cầu | Shared schema | Consumer-driven contract |
| --- | --- | --- |
| Nhiều service dùng cùng event schema | Rất phù hợp | Có thể bổ sung |
| Mạnh về kiểu payload và evolution rules | Schema registry/compatibility hữu ích | Thể hiện subset consumer cần |
| Kiểm tra path/status/header của một HTTP API | OpenAPI kết hợp conformance tests | Pact phù hợp cho tương tác consumer cụ thể |
| Phát hiện producer bỏ field consumer thật sự cần | Cần schema và rule được quản lý chặt | Thường là thế mạnh của consumer-driven contract |
| Kiểm tra DB transaction và Kafka delivery thật | Không đủ một mình | Không đủ một mình |
| Kiểm tra idempotency, retry, ordering | Cần behavioral tests bổ sung | Cần behavioral tests bổ sung |

Thực tiễn tốt thường **kết hợp**: schema cho định dạng và khả năng tiến hóa, consumer-driven checks cho yêu cầu sử dụng thật, integration test cho wiring/runtime và business-state assertions.

## 6. Bẫy: dùng cùng một Java DTO ở cả hai phía rồi tưởng đã kiểm tra contract

Một thư viện nội bộ có:

~~~java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        long amountMinor) {}
~~~

Producer và consumer cùng import class này. Các unit tests của hai bên cùng serialize/deserialize một object từ class đó. Khi nhóm producer đổi field Java thành `totalAmount` rồi nâng phiên bản dependency, test của hai phía có thể cùng được sửa, vẫn pass, trong khi **consumer đang triển khai phiên bản cũ** vẫn đợi `amountMinor`.

Bởi vậy cần tách hai câu hỏi:

- **Compile-time shared model:** code đang build được với version dependency nào?
- **Wire contract:** bytes thực trên Kafka/HTTP có tương thích với những consumer đang chạy không?

### 6.1. Tránh xác minh vòng tròn (*tautological tests*)

Không nên chỉ có bài:

~~~java
OrderPlaced event = sampleEvent();
String json = mapper.writeValueAsString(event);
OrderPlaced decoded = mapper.readValue(json, OrderPlaced.class);
assertThat(decoded).isEqualTo(event);
~~~

Test trên chủ yếu chứng minh mapper có thể round-trip **một kiểu Java của cùng phiên bản**. Nó không bảo đảm producer và consumer deploy khác version vẫn tương thích, hay topic/key/header đúng.

Các nguồn bằng chứng độc lập hơn:

1. Contract artifact đã version, được review ngoài implementation producer cụ thể.
2. Bộ **wire examples** dạng raw JSON/Avro bytes đại diện cho version cũ và mới.
3. Test producer gửi thực tế; lấy record và validate bằng validator đọc contract artifact.
4. Test consumer nhận raw wire example độc lập qua broker/client; assert behavior cuối.
5. Compatibility check giữa schema versions.
6. Khi cần, Pact verification giữa các service versions sẽ cùng tồn tại.

### 6.2. Tránh cập nhật cả fixture lẫn implementation trong cùng một PR mà không review semantics

Nếu producer đổi `amountMinor` thành `amount` và test “fix” bằng cách đổi fixture tương ứng, test mới có thể pass nhưng breaking change đã bị chấp nhận mà không có migration plan.

Reviewer cần xem **diff contract** và danh sách consumer đang sử dụng, không chỉ màu xanh của unit tests.

## 7. Producer verification: xác minh đúng thông điệp được phát ra

### 7.1. Mục tiêu của bài test producer

Producer test nên xác minh:

- Khi nghiệp vụ tạo order thành công, outbox/publisher phát **đúng loại event**.
- Event payload có fields bắt buộc, type, encoding, semantics theo schema.
- Kafka key, topic và headers đúng contract.
- `eventId`/`orderId` và trace được liên hệ với transaction gốc.
- Nếu retry publish cùng event, event ID không đổi.
- Event **không phát sớm** khi transaction nghiệp vụ rollback, nếu thiết kế bảo đảm bằng transactional outbox.

Test không nên tự dựng một JSON mong đợi rồi chỉ kiểm tra gọi `kafkaTemplate.send` cùng đúng string đó bằng mock, vì nó bỏ qua broker, serializer và path thật.

### 7.2. Hai cấp độ test producer

| Cấp | Cách kích hoạt | Điều được xác minh |
| --- | --- | --- |
| Serializer/contract test | Gọi mapper của producer với event domain | Raw bytes tuân schema, field names, formats |
| Broker integration test | Kích hoạt hành vi publisher thật, dùng Kafka Testcontainers và một probe consumer | Topic, key, headers, serializer và bytes thực trên broker |

Thêm PostgreSQL Testcontainers nếu cần kiểm tra transactional outbox và chỉ phát event từ record đã commit.

### 7.3. Ví dụ kiểu event Java

~~~java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

public record OrderPlacedV1(
        UUID eventId,
        String eventType,
        int schemaVersion,
        Instant occurredAt,
        String correlationId,
        UUID orderId,
        String currency,
        long amountMinor,
        List<LineItem> items) {

    public record LineItem(
            String sku,
            int quantity,
            long unitPriceMinor) {}
}
~~~

Kiểu này cần Jackson `JavaTimeModule` để xử lý `Instant`, thường được Spring Boot quản lý qua Jackson auto-configuration. Việc dùng cùng class ở producer và consumer **không thay thế được** độc lập kiểm thử wire payload.

### 7.4. Contract validator trong test

Ví dụ mã khung:

~~~java
String rawJson = objectMapper.writeValueAsString(actualEvent);

// schemaValidator là wrapper của một thư viện JSON Schema
// đã được cấu hình hỗ trợ JSON Schema dialect tương ứng.
Set<String> violations = schemaValidator.validate(
        "OrderPlaced/v1.schema.json", rawJson);

assertThat(violations).isEmpty();
~~~

`schemaValidator` là abstraction minh họa, **không phải tên API chuẩn của Spring**; triển khai bằng thư viện JSON Schema được nhóm chọn. Test phải dùng **schema artifact** độc lập đã version, không tạo schema động chỉ từ `OrderPlacedV1.class` rồi lại validate output của chính class đó.

Thêm các assertion semantics:

~~~java
assertThat(actualEvent.eventType()).isEqualTo("OrderPlaced");
assertThat(actualEvent.schemaVersion()).isEqualTo(1);
assertThat(actualEvent.orderId()).isEqualTo(expectedOrderId);
assertThat(actualEvent.eventId()).isEqualTo(outboxEventId);
assertThat(actualEvent.amountMinor()).isEqualTo(259900L);
~~~

### 7.5. Thu record thật từ Kafka mà không giành message của application consumer

Trong broker integration test, một **probe KafkaConsumer** nên có `group.id` riêng thay vì dùng chung group của application listener. Có thể sử dụng `StringDeserializer` để lấy raw JSON, trong khi production consumer có thể dùng một deserializer riêng.

Khung Java JUnit:

~~~java
Map<String, Object> props = new HashMap<>();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
          kafkaBootstrapServers);
props.put(ConsumerConfig.GROUP_ID_CONFIG,
          "contract-probe-" + UUID.randomUUID());
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
          StringDeserializer.class);
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
          StringDeserializer.class);

try (KafkaConsumer<String, String> probe =
        new KafkaConsumer<>(props)) {
    probe.subscribe(List.of("orders.placed.v1"));

    // Poll tới khi có partition assignment trước khi kích hoạt
    // producer, hoặc dùng seek/offset strategy chủ động.
    await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() -> {
                probe.poll(Duration.ofMillis(100));
                assertThat(probe.assignment()).isNotEmpty();
            });

    // Kích hoạt production publisher/application action tại đây.

    // Poll bounded, lọc record theo eventId/orderId của test;
    // không mặc định record đầu tiên thuộc về scenario của mình.
}
~~~

Đây là **khung thiết lập probe**, không phải toàn bộ executable test: các imports, `kafkaBootstrapServers` và bước kích hoạt publisher phải được cung cấp trong dự án; cần thiết kế vòng polling đúng deadline và xử lý record theo correlation ID.

Sau khi thu record của chính test, assert:

~~~java
assertThat(record.topic()).isEqualTo("orders.placed.v1");
assertThat(record.key()).isEqualTo(expectedOrderId.toString());

JsonNode body = objectMapper.readTree(record.value());
assertThat(body.path("eventType").asText())
        .isEqualTo("OrderPlaced");
assertThat(body.path("eventId").asText())
        .isEqualTo(expectedEventId.toString());

// Validate raw record.value() với shared schema artifact.
~~~

Với headers, dùng `record.headers().lastHeader("...")` và decode bytes theo encoding được thống nhất. Khi topic chứa record của test khác, **không** khẳng định `getSingleRecord` sẽ luôn thuộc scenario của mình.

### 7.6. Kiểm tra publisher sau commit

Nếu nghiệp vụ dùng **transactional outbox**:

~~~mermaid
sequenceDiagram
    participant T as Integration Test
    participant API as Ordering Service
    participant DB as PostgreSQL
    participant PUB as Outbox Publisher
    participant K as Kafka

    T->>API: Create Order X
    API->>DB: TX: INSERT order + outbox(E)
    DB-->>API: Commit successful
    PUB->>DB: Read committed outbox(E)
    PUB->>K: Publish OrderPlaced(E, X)
    K-->>PUB: Broker acknowledgement
    PUB->>DB: Mark outbox(E) delivered
    T->>K: Probe raw record by E
~~~

Một test rollback âm nên gây lỗi trong transaction service rồi xác minh:

- Không tồn tại order X.
- Không tồn tại outbox E được commit.
- Không có event “OrderPlaced(E,X)” hợp lệ đã phát từ transaction rollback, theo thiết kế outbox.

Lưu ý test “không xuất hiện message” vốn khó xác minh tuyệt đối bằng một timeout ngắn; kết hợp assertion transaction/outbox với kiến trúc publisher chỉ đọc committed rows, và một khoảng quan sát có deadline khi cần. Không chỉ đợi một giây rồi kết luận rằng hệ thống sẽ **không bao giờ** phát message.

## 8. Consumer verification: chứng minh consumer hiểu hợp đồng, không chỉ parse JSON

### 8.1. Hướng kiểm tra

Consumer test cần xuất phát từ **wire payload đã version** thuộc contract, chứ không phải DTO tự serialize bằng serializer của chính consumer.

Cấp độ cơ bản:

1. Đọc raw payload JSON từ fixture/contract artifact độc lập.
2. Deserialize bằng chính code hoặc Spring Kafka deserializer của consumer.
3. Assert mapping/ngữ nghĩa: ID, currency, amount, timestamp và line items.
4. Gọi handler/service với dữ liệu đó.
5. Assert business state sau transaction, idempotency và error handling.

Cấp độ broker integration:

1. Start Kafka + PostgreSQL Testcontainers.
2. Start consumer listener thật cùng configuration cần kiểm tra.
3. Publish raw wire payload lên đúng topic/key/header.
4. Chờ consumer readiness và kết quả nghiệp vụ theo eventId.
5. Assert database state đã commit và chính sách retry/offset.

### 8.2. Không để test fixture che trường hợp khác biệt version

Một consumer DTO hiện tại:

~~~java
public record OrderPlacedV1(
        UUID eventId,
        String eventType,
        int schemaVersion,
        Instant occurredAt,
        String correlationId,
        UUID orderId,
        String currency,
        long amountMinor,
        List<LineItem> items) {}
~~~

Nếu test chỉ gọi `objectMapper.writeValueAsString(new OrderPlacedV1(...))` rồi parse lại, nó không phát hiện producer đang gửi `occurred_at` hoặc consumer triển khai phiên bản cũ bị lỗi khi có field mới.

Hãy giữ một bộ raw examples của các version được hỗ trợ. Có thể dùng các event chứa `eventId` và `orderId` thay thế bằng UUID riêng trong test trước khi publish, nhưng phải tránh **thay đổi schema và semantics mà fixture đang có nhiệm vụ cố định**.

### 8.3. Ví dụ một Kafka listener giả định

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class FulfillmentOrderListener {

    private final ObjectMapper mapper;
    private final FulfillmentService service;

    public FulfillmentOrderListener(
            ObjectMapper mapper, FulfillmentService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @KafkaListener(
            topics = "orders.placed.v1",
            groupId = "fulfillment-service")
    public void handle(ConsumerRecord<String, String> record)
            throws JsonProcessingException {

        OrderPlacedV1 event =
                mapper.readValue(record.value(), OrderPlacedV1.class);

        if (!event.orderId().toString().equals(record.key())) {
            throw new IllegalArgumentException(
                    "Kafka key must equal orderId");
        }

        service.createTaskIdempotently(event);
    }
}
~~~

Trong ví dụ, `FulfillmentService` dùng database thật và một transaction phù hợp để tạo task/idempotency ledger. Đừng nuốt exception rồi trả thành công nếu chính sách mong muốn Kafka retry. Spring Kafka acknowledgement/error handling **phụ thuộc listener container configuration**; không mặc định exception ném ra sẽ có retry vô hạn hoặc offset luôn được commit đúng theo ý muốn.

### 8.4. Broker integration test của consumer

Giả sử Spring test đã cấu hình Kafka/PostgreSQL Testcontainers, listener đang chạy và migration tạo bảng `fulfillment_tasks`. Một test có thể:

~~~java
@Test
void consumesContractV1AndCreatesExactlyOneTask() throws Exception {
    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    String wireJson = """
            {
              "eventId": "%s",
              "eventType": "OrderPlaced",
              "schemaVersion": 1,
              "occurredAt": "2026-12-12T03:00:00Z",
              "correlationId": "it-contract-consumer",
              "orderId": "%s",
              "currency": "VND",
              "amountMinor": 259900,
              "items": [
                {
                  "sku": "BOOK-001",
                  "quantity": 2,
                  "unitPriceMinor": 129950
                }
              ]
            }
            """.formatted(eventId, orderId);

    // Có thể validate raw wireJson bằng shared schema trước khi publish.
    kafkaTemplate.send(
            "orders.placed.v1",
            orderId.toString(),
            wireJson).get(10, TimeUnit.SECONDS);

    await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            Integer tasks = jdbc.queryForObject(
                    """
                    SELECT COUNT(*)
                    FROM fulfillment_tasks
                    WHERE source_event_id = ?
                    """,
                    Integer.class,
                    eventId);

            assertThat(tasks).isEqualTo(1);
        });
}
~~~

Đây là **phần thân JUnit test minh họa**: cần `KafkaTemplate<String,String>`, `JdbcTemplate`, Testcontainers, imports, schema và listener setup theo dự án. Để tránh lỗi khi test startup race, cần chờ listener container thực sự được gán partitions hoặc có chiến lược offset phù hợp **trước khi gửi**.

**Chưa đủ** để chứng minh idempotency nếu mới gửi một event. Cần test gửi lại cùng `eventId` rồi đợi cả hai delivery được xử lý theo policy, sau đó assert số tác động vẫn bằng một.

### 8.5. Consumer không được phụ thuộc thứ tự chạy các test

- Mỗi scenario có `orderId` và `eventId` riêng.
- Test consumer không trông chờ producer integration test đã chạy trước.
- Consumer probe không dùng chung Kafka group với application listener.
- Assert `WHERE source_event_id = ?` thay vì `COUNT(*)` toàn bảng.
- Cleanup theo fixture ownership và đợi async processing hoàn tất.
- Không reset toàn topic hoặc truncate database khi suite chạy song song.

## 9. Tương thích phiên bản: backward, forward và full

Hai service không luôn được deploy cùng thời điểm. Khi producer version mới xuất hiện, consumer có thể vẫn ở version cũ; khi consumer mới ra mắt, producer có thể vẫn phát event cũ. Contract testing phải xét **tập phiên bản cùng tồn tại**.

### 9.1. Các định nghĩa cần dùng nhất quán

Đặt schema/data phiên bản cũ là **V1**, mới là **V2**:

- **Backward compatibility:** consumer/reader dùng V2 đọc được dữ liệu được viết theo V1.
- **Forward compatibility:** consumer/reader dùng V1 đọc được dữ liệu được viết theo V2.
- **Full compatibility:** cả hai chiều trên đều được đáp ứng.

Đây là cách mô tả theo hướng *reader/writer schema evolution* phổ biến. Khi dùng một schema registry cụ thể, các chế độ `BACKWARD`, `FORWARD`, `FULL` cùng hậu tố `_TRANSITIVE` có semantics kiểm tra giữa schema versions theo công cụ đó; phải đọc chính sách đang cấu hình.

### 9.2. Minh họa ma trận

| Dữ liệu được phát | Consumer V1 | Consumer V2 |
| --- | --- | --- |
| Producer V1 → wire V1 | Trường hợp gốc, phải pass | Bài test backward |
| Producer V2 → wire V2 | Bài test forward | Trường hợp mới, phải pass |

Một rollout an toàn phụ thuộc vào **ô nào trong ma trận phải được hỗ trợ**. Ví dụ:

- Deploy consumer V2 trước để nó đọc cả V1 và V2.
- Sau đó deploy producer V2.
- Khi không còn consumer V1 trong thời gian hỗ trợ, mới cân nhắc bỏ đường tương thích cũ.

Không coi `schemaVersion` trong payload là cơ chế tự xử lý compatibility. Consumer thực tế phải có code/decoder cho version mà nó nhận.

### 9.3. Các thay đổi điển hình

| Thay đổi từ V1 sang V2 | Có thể gây breaking? | Phân tích |
| --- | --- | --- |
| Thêm field tùy chọn `shippingPriority` | Có thể an toàn | Consumer cũ cần chấp nhận unknown fields; schema/serializer compatible |
| Thêm field mới **bắt buộc** không có default | Thường rủi ro | Consumer mới có thể không đọc được dữ liệu V1 |
| Đổi `amountMinor` thành `amount` | Thường breaking | Consumer cũ mất field bắt buộc hoặc semantics |
| Đổi type từ integer sang string | Có thể breaking | Parser và numeric validation khác |
| Thay đơn vị từ minor sang major mà giữ tên | Breaking ngữ nghĩa | Schema có thể vẫn pass khi type giống |
| Thêm enum value mới | Có thể breaking | Consumer cũ có thể không xử lý nhánh mới |
| Đổi timestamp từ UTC instant sang local datetime | Breaking ngữ nghĩa | Timezone/ordering và parser khác |
| Bỏ field consumer đang dùng | Breaking | Consumer cũ không còn dữ liệu cần thiết |
| Đổi Kafka topic hoặc key | Breaking transport | Consumer có thể không nhận hoặc mất ordering theo key |
| Đổi cách tạo event ID khi retry | Breaking behavior | Idempotency/ledger có thể sai |
| Đổi Avro schema với default phù hợp | Tùy policy | Cần schema resolution thực và compatibility check |

Không thể kết luận một thay đổi an toàn chỉ dựa vào tên gọi “additive”. Nên chạy compatibility check **và** kiểm tra consumer implementation thật.

## 10. JSON Schema, Avro và Protobuf khác nhau ở điểm nào?

### 10.1. JSON + JSON Schema

- Payload dạng JSON text.
- Schema mô tả structure/constraints.
- Có thể cho phép additional fields để hỗ trợ evolution.
- Producer/consumer thường dùng Jackson hoặc JSON codec khác; cấu hình decoder có thể strict hơn schema.
- Schema registry có thể hỗ trợ JSON Schema nhưng cần đúng encoding/conventions của serializer nếu muốn schema ID được truyền trên wire.

### 10.2. Avro

- Schema mô tả types, fields, union/default.
- Reader/writer schema resolution là trọng tâm tương thích.
- Thay đổi field/default/union cần xét compatibility theo Avro rules và registry policy.
- Khi dùng registry-backed serializer, wire format có thể chứa schema ID/magic bytes theo provider; consumer không thể đọc “plain JSON” như thể đó là Avro record.

### 10.3. Protobuf

- Dựa trên message definitions và field numbers.
- Giữ ổn định field numbers; không tái sử dụng số của field đã xóa theo cách phá evolution, có thể dùng `reserved`.
- Thay đổi type, field presence, enum values hoặc oneof semantics cần kiểm tra compatibility.
- Binary bytes không tự mang đầy đủ business meaning; contract cần mô tả đơn vị, timezone, idempotency và transport.

### 10.4. Schema Registry không thay thế end-to-end verification

Một registry compatibility check có thể xác minh V2 tuân rule **ở schema level**, nhưng không chứng minh:

- Producer thực tế dùng schema V2 khi gửi event.
- Consumer config có đúng registry URL/credentials và deserializer.
- Consumer không fail khi gặp enum value mới.
- Business mapping từ DTO sang database vẫn đúng.
- Kafka key, topic và headers được giữ.
- Retry/idempotency và offset policy đúng.

Registry là một tầng bảo vệ, không phải toàn bộ chiến lược kiểm thử.

## 11. HTTP contracts: một biến thể quan trọng ngoài messaging

Một producer không nhất thiết phát event. Với HTTP:

- **Provider** là API server.
- **Consumer** là client gọi API.
- Contract bao gồm method, path, headers, request body, status, response headers/body, pagination/error model, authentication và retry semantics.

Ví dụ hợp đồng `GET /api/orders/{orderId}`:

~~~http
GET /api/orders/625c36bd-aa6a-41f7-9e50-4ddd876d1313 HTTP/1.1
Accept: application/json
Authorization: Bearer <test-token>
~~~

Response giả định:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "625c36bd-aa6a-41f7-9e50-4ddd876d1313",
  "status": "CREATED",
  "currency": "VND",
  "amountMinor": 259900
}
~~~

Consumer có thể cần `status` và `amountMinor`, trong khi provider có thể bổ sung một trường mới. Một consumer-driven contract bảo vệ **các field consumer thật sự phụ thuộc**, không nhất thiết khóa toàn bộ response JSON.

### 11.1. Consumer HTTP test

Có thể dùng `WebClient`/`RestClient`/`RestTemplate` phù hợp với ứng dụng để gọi một HTTP stub server thực (WireMock hoặc MockWebServer). Assert:

- Method/path/query encoding.
- Headers như `Accept` và `Authorization` theo contract.
- Deserialization và mapping response.
- Behavior với `400`, `404`, `409`, `429`, `500` hoặc timeout khi tương ứng.
- Retry chỉ với lỗi cho phép, có idempotency key cho thao tác nguy hiểm.

Không chỉ mock fluent interfaces của `WebClient`; điều đó có thể bỏ qua JSON codec, header encoding và socket behavior.

### 11.2. Provider verification

Provider verification phải chạy **trên implementation API provider**, có những provider states/fixtures tương ứng với các interaction đã được consumer công bố. Ví dụ:

~~~text
Given: order X tồn tại với status CREATED.
When:  GET /api/orders/X; Accept: application/json.
Then: 200, content-type JSON, body có orderId, status,
      currency và amountMinor đúng contract.
~~~

Nếu provider state không được thiết lập, một provider test có thể fail vì 404 dù serialization đúng, hoặc pass giả vì đọc một order cũ. Cần fixture rõ và độc lập.

### 11.3. OpenAPI và Pact phối hợp thế nào?

- OpenAPI mô tả API contract khá rộng; schema/document compliance test có thể phát hiện response không khớp.
- Pact mô tả **những tương tác consumer kỳ vọng**; provider verification cho biết implementation provider có đáp ứng những tương tác đó không.
- HTTP integration test qua Testcontainers/DB thật xác minh producer side effects và query thực.
- Security/performance/network proxy/TLS test là những phạm vi bổ sung khi yêu cầu có chúng.

Không mặc định OpenAPI document tự phản ánh code đang deploy; cần generate/verify hoặc kiểm tra conformance, và không mặc định Pact đã xác minh toàn bộ endpoint chưa được consumer mô tả.

## 12. Hợp đồng lỗi: đừng chỉ test đường thành công

### 12.1. Producer phát payload sai schema

Ví dụ thiếu `orderId`:

~~~json
{
  "eventId": "b33be727-2459-4ea1-bd09-186e1845be54",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "amountMinor": 259900
}
~~~

Test schema validator phải fail theo `required`. Consumer cũng cần policy khi gặp event không hợp lệ: log correlation, reject/DLT/quarantine hoặc error handler có giới hạn, không commit offset theo cách mất dữ liệu nếu policy yêu cầu xử lý lại.

### 12.2. Unknown enum value

Producer V2 phát `fulfillmentStatus="PARTIAL"`; consumer V1 chỉ hiểu `NEW`, `READY`.

Cách xử lý phải có contract rõ:

- Chấp nhận unknown và map vào fallback có kiểm soát.
- Reject và đưa vào DLT/quarantine.
- Bảo đảm producer chưa phát enum mới trong compatibility window.

**Không** dùng fallback “thành công” cho một trạng thái mà consumer chưa thực sự xử lý. Điều này dễ che lỗi business.

### 12.3. Error response HTTP thay đổi

Provider đổi:

~~~json
{"code":"ORDER_NOT_FOUND","message":"Missing"}
~~~

thành:

~~~json
{"error":"NOT_FOUND","detail":"Missing"}
~~~

Dù status `404` vẫn giữ nguyên, consumer dùng `code` để quyết định fallback có thể bị hỏng. Contract test phải có error interactions và body assertions nếu đó là phần consumer phụ thuộc.

### 12.4. Thông điệp không thể deserialize (*poison pill*)

Nếu Kafka listener ném exception ngay từ deserializer trước khi vào method `@KafkaListener`, error handler của listener method có thể không thấy object domain. Cần hiểu cơ chế Spring Kafka deserialization error handling (ví dụ `ErrorHandlingDeserializer` hoặc cấu hình tương thích), retries và dead-letter strategy.

Đừng cấu hình consumer mãi lặp ở cùng một partition mà không có observability/limit. Đồng thời, không auto-commit offset trước khi xử lý hợp đồng/lỗi theo policy được thống nhất.

## 13. Idempotency, ordering và transaction là phần của hợp đồng hành vi

### 13.1. Một message có thể được deliver nhiều lần

Trong hệ event-driven, producer retry hoặc consumer redelivery có thể khiến cùng event được xử lý nhiều lần. Một consumer chỉ kiểm tra “có một Kafka record” hoặc “số dòng tasks tăng” chưa chứng minh idempotency.

Một contract hành vi có thể yêu cầu:

> Với mọi `eventId`, Fulfillment Service tạo nhiều nhất một fulfillment task và ghi nhận processing state bền vững; gửi lại cùng event ID không tạo tác động thứ hai.

### 13.2. Bảo vệ bằng database constraint

Có thể sử dụng một bảng xử lý sự kiện:

~~~sql
CREATE TABLE processed_events (
    event_id UUID PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE fulfillment_tasks (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    source_event_id UUID NOT NULL UNIQUE,
    status VARCHAR(30) NOT NULL
);
~~~

Trong **một database transaction**:

1. Thử insert `eventId` vào `processed_events` với cơ chế atomic/conflict handling phù hợp.
2. Nếu event đã xử lý, không tạo task thứ hai.
3. Nếu mới, tạo task cho order.
4. Commit transaction.
5. Chỉ sau commit thành công mới acknowledge/commit Kafka offset theo policy.

Ví dụ PostgreSQL:

~~~sql
INSERT INTO processed_events(event_id, processed_at)
VALUES (:eventId, now())
ON CONFLICT (event_id) DO NOTHING
RETURNING event_id;
~~~

Nếu trả về một row, transaction này giành quyền xử lý lần đầu theo quy tắc DB; nếu không có row, event đã được ghi nhận theo unique key. **Không** dùng chuỗi `SELECT xem tồn tại` rồi `INSERT` tách biệt không có constraint, vì nhiều consumers có thể race.

### 13.3. Offset commit không phải business commit

- Kafka record được poll: chỉ chứng minh broker đã deliver cho client.
- DB update thành công nhưng chưa commit: business state chưa bền vững.
- DB commit: side effect trong database đã được lưu.
- Kafka offset commit: broker/group ghi nhận vị trí tiêu thụ.
- Hai commit này thuộc **hai hệ thống**; không tự trở thành một distributed transaction nguyên tử.

Vì vậy thiết kế thực tế thường chấp nhận khả năng redelivery và làm consumer **idempotent**. Kafka “exactly-once” trong một số phạm vi Kafka transaction không tự bảo đảm exactly-once đối với một database hoặc HTTP provider ngoài Kafka.

### 13.4. Thứ tự theo order và event version

Nếu producer phát `OrderPlaced` rồi `OrderCancelled`, consumer cần biết contract ordering:

- Kafka key bằng `orderId` giúp đặt các record cùng order vào cùng partition theo partitioner hoạt động.
- Không giả định tất cả event trong toàn topic có thứ tự.
- Có thể thêm `aggregateVersion` hoặc business sequence để phát hiện event cũ/đảo thứ tự nếu contract cần.
- Consumer phải quyết định bỏ qua, đợi, retry hoặc reconcile khi gặp event out of order.

Schema validation riêng không phát hiện thứ tự nghiệp vụ sai.

## 14. Fixture hợp đồng: test độc lập ở hai phía

Một bộ fixture tốt nên bao gồm:

| Fixture | Producer test dùng để | Consumer test dùng để |
| --- | --- | --- |
| `OrderPlaced-v1-valid.json` | So sánh semantics/output theo schema | Deserialize raw bytes và xử lý bình thường |
| `OrderPlaced-v1-with-extra-field.json` | Không nhất thiết phát ở V1 | Xác minh unknown-field policy khi evolution |
| `OrderPlaced-v1-missing-orderId.json` | Validator phải từ chối | Error handling/DLT behavior |
| `OrderPlaced-v1-duplicate-event.json` | Retry giữ eventId | Idempotency với hai deliveries |
| `OrderPlaced-v2-valid.json` | Verify producer V2 | Consumer V1/V2 compatibility theo support matrix |
| `OrderPlaced-v1-invalid-amount.json` | Semantic validator phải bắt nếu có rule | Consumer không tạo side effects sai |

Khi cần thay UUID theo test run, có thể giữ **template** hoặc builder áp vào những field được phép biến đổi. Test vẫn phải validate wire payload sau khi render để bảo đảm fixture cuối có đúng schema.

### 14.1. Dữ liệu tham chiếu chung và dữ liệu test riêng

Một order event có thể tham chiếu đến SKU `BOOK-001` dùng chung chỉ khi SKU đó là **reference data bất biến** trong ngữ cảnh test. Nếu consumer trừ tồn kho của SKU này, nó đã trở thành state mutable và có thể gây tranh chấp với test khác; cần product/warehouse/tenant fixture riêng.

Event ID và order ID thuộc **riêng mỗi scenario**. Không dùng eventId cố định cho mọi lớp integration test.

### 14.2. Vì sao fixture của consumer không được copy từ producer test lúc runtime?

Nếu consumer test lấy chính JSON mà producer test vừa tạo trong cùng suite, kết quả có thể phụ thuộc thứ tự chạy và cùng che một breaking change. Cần test hai mặt độc lập:

- Producer test tự kích hoạt production producer và validate record qua contract artifact.
- Consumer test dùng known wire examples đã được version hoặc contract tương ứng.
- Một broker end-to-end test bổ sung khi cần chắc chắn producer và consumer thực tế phối hợp.

Điều này tạo các bằng chứng **độc lập và bổ sung** thay vì hai test lặp lại cùng một đường code.

## 15. Testcontainers cho message contract integration

### 15.1. Dependency thật nào cần được chạy?

Giả sử muốn bảo vệ Kafka consumer → PostgreSQL:

- Kafka broker thật trong Testcontainers (hoặc test broker tương đương, cấu hình version rõ).
- PostgreSQL thật qua Testcontainers để kiểm tra constraint/transaction/idempotency.
- Spring Kafka listener container và deserializer configuration thật.
- Migration tạo `processed_events` và `fulfillment_tasks`.
- Raw event JSON tuân contract đã version.
- JUnit test publisher/probe và các bước chờ bounded.

Không cần khởi động toàn bộ Ordering Service trong **consumer contract test** nếu đã có một raw wire fixture chuẩn. Ngược lại, **producer broker contract test** không bắt buộc phải chạy Fulfillment Service.

### 15.2. Readiness đúng nghĩa

Broker container started **chưa** bảo đảm Kafka topic đã tạo, listener đã subscribe và partition assignment hoàn tất. Với Spring Kafka test utilities có thể chờ assignment của listener container khi có access tương ứng. Hoặc dùng readiness/probe rõ ràng có timeout. Không dựa vào `Thread.sleep(5000)` rồi giả định listener đã ready.

PostgreSQL started không bảo đảm migration đã chạy. Phải để application context/migration hoàn tất và fixture cần thiết đã commit trước khi consumer đọc.

### 15.3. Quyền sở hữu topic, consumer group và dữ liệu

| Tài nguyên | Có thể chia sẻ? | Cách cô lập |
| --- | --- | --- |
| Kafka broker container | Có thể theo lớp/JVM | Hạn chế startup, nhưng quản lý offset/topic |
| Kafka topic contract | Có thể nếu test phân biệt event | Event ID/key riêng, không xóa topic khi test khác chạy |
| Application consumer group | Theo contract của service | Không tùy ý dùng group probe |
| Probe consumer group | Nên độc lập | Group ID riêng, đóng consumer sau test |
| PostgreSQL schema | Có thể nếu dữ liệu được tách | Transaction, event ID/tenant riêng, cleanup scoped |
| HTTP stub server | Có thể nếu mapping không xung đột | Correlation riêng hoặc server per-test |
| Spring TestContext | Cache theo cấu hình | Container phải sống đủ lâu, không stale URL |

Lưu ý khi dùng `@Container` static per-class và Spring context cache qua nhiều lớp: context có thể giữ connection tới container đã stop. Dùng lifecycle nhất quán, ví dụ container bean theo context hoặc singleton per-test-JVM khi phù hợp.

## 16. CI/CD: contract gate phải bảo vệ các phiên bản cùng tồn tại

### 16.1. Một pipeline kiểm chứng nhiều tầng

~~~mermaid
flowchart TD
    PR[Producer hoặc consumer PR] --> SC[Schema lint + diff + compatibility]
    SC --> PC[Producer contract tests]
    SC --> CC[Consumer contract tests]
    PC --> PV[Broker integration: producer raw record]
    CC --> CV[Broker integration: consumer + DB]
    PV --> M[Version compatibility matrix]
    CV --> M
    M --> G{Có hỗ trợ mọi version cần coexist?}
    G -- Không --> F[BLOCK MERGE / RELEASE]
    G -- Có --> D[Cho phép release theo policy]
~~~

Đây là cấu trúc mục tiêu; một tổ chức có thể chia các bước thành CI jobs riêng. Không nhất thiết tất cả tests phải chạy mỗi lần edit tài liệu, nhưng breaking change tác động tới service phải được phát hiện ở gate phù hợp.

### 16.2. Ma trận consumer/provider versions

Ví dụ cụ thể:

| Producer đang hoặc sắp deploy | Consumer đang hoặc sắp deploy | Phép kiểm chứng |
| --- | --- | --- |
| Ordering 1.3 → event V1 | Fulfillment 2.0 đọc V1 | Baseline |
| Ordering 1.4 → event V2 | Fulfillment 2.0 đọc V1 only | Forward compatibility hoặc cần chặn rollout |
| Ordering 1.3 → event V1 | Fulfillment 2.1 đọc V1/V2 | Backward compatibility |
| Ordering 1.4 → event V2 | Fulfillment 2.1 đọc V1/V2 | Target mới |

Nếu consumer 2.0 chưa đọc được V2 và vẫn còn được triển khai, producer V2 không nên tự được coi là safe chỉ vì schema registry chấp nhận V2 theo backward compatibility. Phải kiểm tra **chiều tương thích đúng với thứ tự rollout**.

### 16.3. Các gate cần có

1. **Schema check:** JSON Schema/Avro/Protobuf parse và compatibility pass.
2. **Golden examples:** raw payload của các version cần hỗ trợ đều được validate.
3. **Producer verification:** implementation producer tạo đúng payload/topic/key/header.
4. **Consumer verification:** implementation consumer parse và tạo business state đúng.
5. **Behavioral tests:** idempotency, retry, DLQ/error handling, transaction.
6. **Matrix/version gate:** producer version mới còn tương thích các consumer đang hoạt động.
7. **Artifact traceability:** version contract/commit được ghi trong build/deploy metadata.

Nếu CI “xanh” nhưng chỉ chạy schema parser trên một fixture do producer vừa generate, kết quả đó **không tương đương** toàn bộ các gate trên.

### 16.4. Phát hành contract thay đổi có kiểm soát

Một quy trình thường an toàn:

1. Đề xuất thay đổi schema/semantics và xác định breaking hay additive.
2. Xác định consumer versions và owners chịu ảnh hưởng.
3. Thêm fixture V2 cùng cases tương thích V1/V2.
4. Cập nhật consumer để đọc cả dữ liệu cũ và mới nếu rollout yêu cầu.
5. Verify consumer mới trên payload V1 và V2.
6. Triển khai consumer trước nếu chiến lược cần backward reader.
7. Triển khai producer V2 và quan sát metrics/schema errors.
8. Chỉ loại bỏ support V1 sau khi consumer versions cũ đã hết thời hạn hỗ trợ.

Với breaking change lớn, tạo topic/endpoint V2 riêng và triển khai song song đôi khi rõ ràng hơn so với âm thầm đổi meaning dưới cùng một contract identifier.

## 17. Debug contract failure bằng dấu vết có cấu trúc

| Triệu chứng | Khả năng nguyên nhân | Bằng chứng cần lấy |
| --- | --- | --- |
| Producer test pass nhưng consumer ném JSON mapping exception | Field rename/type, format, unknown-field strictness | Raw record bytes, schema ID, consumer Jackson config |
| Consumer test pass nhưng production không nhận event | Topic/key/header, group, ACL, serialization khác | Kafka metadata, logs, probe record |
| JSON valid nhưng tổng tiền sai | Unit/rounding/semantic mismatch | Raw `amountMinor`, currency, line items, business rules |
| Event bị xử lý hai lần | Retry/redelivery, eventId thay đổi, thiếu unique constraint | Event IDs, ledger, duplicate records, offset history |
| Consumer chờ mãi | Listener chưa assigned hoặc message không vào đúng topic | Assignment, topic/partition/offset, group ID |
| Một update làm consumer cũ lỗi | Forward compatibility chưa kiểm tra | Version matrix, V1 reader test với V2 wire |
| New consumer không đọc lịch sử event | Backward compatibility chưa kiểm tra | V2 reader test với V1 fixtures |
| Kafka decode lỗi trước khi vào listener | Deserializer/schema registry config | Error handler logs, schema ID, raw bytes |
| Test đỏ chỉ khi chạy suite | Fixture collision, cleanup toàn cục, consumer group dùng chung | Correlation IDs, CI parallel logs, DB/query |
| Producer phát trước commit rồi rollback | Thiếu outbox/transaction boundary | DB transaction/outbox trace, emitted event ID |
| Một HTTP consumer nhận sai field sau release | Contract drift, server serialization khác | Pact/OpenAPI verification, HTTP response wire |
| Schema registry pass nhưng business fail | Semantic contract chưa được test | Domain assertions, currency/timestamp policy |

### 17.1. Không chỉ đọc object đã deserialize

Khi consumer không parse được, hãy giữ (với redaction phù hợp):

- Topic, partition, offset.
- Key và headers cần thiết.
- Schema identifier/`schemaVersion`.
- Raw bytes hoặc một dạng biểu diễn đã bảo vệ thông tin nhạy cảm.
- Consumer/service version, contract version.
- Correlation ID, eventId.
- Root exception class/stack trace.
- Kết quả state DB trước/sau khi xử lý.

Đừng log toàn bộ payload chứa PII/token vào CI hay production nếu chính sách dữ liệu không cho phép. Dùng test payload nhân tạo, không dùng dữ liệu nhạy cảm thật.

## 18. Những phản mẫu thường gặp

| Phản mẫu | Vì sao nguy hiểm? | Cải thiện |
| --- | --- | --- |
| Dùng một DTO class trong cả producer/consumer test rồi chỉ round-trip | Cả hai có thể cùng sai so với wire contract cũ | Raw independent fixtures và contract artifact versioned |
| Producer mock `kafkaTemplate.send` là bằng chứng duy nhất | Không kiểm tra topic/serializer/broker thực | Broker integration probe lấy raw record |
| Consumer tự serialize fixture rồi lại deserialize | Kiểm tra vòng tròn, không phát hiện đổi field name | Raw payload đã version, validate độc lập |
| Chỉ test happy path | Thiếu contract cho 4xx, malformed, retry/duplicate | Negative/error interactions và behavior tests |
| Thêm required field không default rồi coi “additive” là safe | New reader có thể không đọc event cũ | Backward compatibility matrix |
| Thay đơn vị tiền mà giữ type integer | Schema pass nhưng business sai | Semantic examples và unit assertions |
| Đổi enum value không báo consumers | Reader cũ có thể fail/fallback sai | Consumer compatibility tests |
| Lấy record đầu tiên từ topic dùng chung | Có thể là record test khác | Correlation/eventId matching, probe group riêng |
| Commit offset trước DB transaction | Record có thể mất nếu DB fail | Ack/commit sau business success, idempotency |
| `SELECT then INSERT` để dedupe mà không có unique constraint | Race khi nhiều consumers | Atomic DB upsert + constraint |
| Coi Kafka exactly-once tự bao gồm DB ngoài Kafka | Side effects bên ngoài vẫn có thể trùng | Outbox/inbox/idempotency |
| `Thread.sleep` để đợi listener/consumer | Flaky và chậm | Assignment readiness + bounded business polling |
| Đổi contract và fixture cùng lúc không review | Che breaking change | Schema diff + owner/version review |
| Chỉ kiểm tra latest producer với latest consumer | Bỏ sót coexistence giữa rollout | Compatibility matrix |
| Schema registry pass rồi bỏ runtime test | Không kiểm tra config/serializer/DB behavior | Broker + consumer/producer integration |
| Một contract mô tả quá nhiều fields consumer không dùng | Coupling giữa services tăng | Consumer-driven subset hoặc hợp đồng gọn, semantics rõ |

## 19. Quy trình thiết kế một bộ contract test mới

Giả sử có tính năng “OrderPlaced → Fulfillment”:

1. **Liệt kê các bên:** Ordering Service phát, Fulfillment Service nhận; có consumer phụ khác không?
2. **Xác định sự kiện:** là fact đã xảy ra hay command yêu cầu làm gì? `OrderPlaced` không được đổi semantics thành “có thể đặt đơn”.
3. **Chốt wire contract:** topic, key, encoding, version, required fields, headers, timestamp, currency/amount units.
4. **Chốt behavior:** emission sau commit, retry event ID, consumer idempotency/offset/error policy.
5. **Lưu artifact versioned:** schema + raw valid/invalid examples + semantic notes.
6. **Test producer:** kích hoạt code thật, bắt record thật và validate raw bytes/key/headers.
7. **Test consumer:** gửi known wire example độc lập, assert DB business state.
8. **Test negative:** thiếu field, enum lạ, duplicate, DB failure, re-delivery, unknown fields.
9. **Test version matrix:** V1↔V2 theo thứ tự rollout và thời hạn hỗ trợ.
10. **Chạy trong CI:** schema diff, tests, contract verification/broker integration, collect reports.
11. **Quan sát runtime:** schema errors, DLT, consumer lag, duplicates, version distribution.
12. **Chỉ deprecate version cũ** sau khi có bằng chứng mọi consumer bị ảnh hưởng đã chuyển.

### 19.1. Bảng thiết kế Given–When–Then

~~~text
Contract:
  Event type: OrderPlaced
  Producer: Ordering
  Consumer: Fulfillment
  Version: V1
  Topic: orders.placed.v1
  Key: orderId
  Serialization: UTF-8 JSON

Given:
  Order X tồn tại và đã commit.
  Event E của order X chưa từng được xử lý.
  Schema/consumer V1 đã được cấu hình và ready.

When:
  Producer phát payload đúng contract V1 lên broker.
  Consumer nhận record theo key X.

Then:
  Raw record có eventId E, orderId X và đúng headers.
  Consumer tạo đúng một fulfillment task.
  Database transaction đã commit.
  Offset được xử lý theo policy sau business success.
  Publish lại E không tạo task thứ hai.

Finally:
  Đợi processing hoàn tất rồi cleanup theo X/E.
  Không reset broker/schema/DB của test khác.
~~~

## 20. Bài tập thực hành

### Bài 1 — Cùng kiểu dữ liệu nhưng sai ngữ nghĩa

Producer gửi:

~~~json
{"currency":"VND","amountMinor":100000}
~~~

Consumer cho rằng `amountMinor` là “số cent Mỹ” và quy đổi sang VND.

**Câu hỏi:** vì sao JSON Schema vẫn có thể pass và cần bổ sung gì vào contract?

**Gợi ý:** schema chỉ kiểm tra integer/string; cần định nghĩa đơn vị tiền, currency interpretation, rounding và semantic example có kết quả mong đợi.

### Bài 2 — Producer test xanh, consumer deployed version cũ lỗi

V1:

~~~json
{"orderId":"...","amountMinor":50000}
~~~

V2:

~~~json
{"orderId":"...","totalAmountMinor":50000}
~~~

**Câu hỏi:** đây có phải additive change không? Ma trận version nào phát hiện sớm?

**Gợi ý:** rename/bỏ field V1 là breaking với V1 reader. Test V1 consumer đọc payload V2; cân nhắc giữ cả field trong migration window hoặc tạo version/topic mới.

### Bài 3 — Thêm một trường tùy chọn

V2 thêm:

~~~json
{"shippingPriority":"EXPRESS"}
~~~

**Câu hỏi:** khi nào việc này an toàn với consumer V1?

**Gợi ý:** chỉ khi wire/schema policy và deserializer consumer cũ chấp nhận field lạ, không đổi semantics các field cũ; phải verify V1 consumer trên payload V2.

### Bài 4 — Duplicate delivery

Producer gặp timeout sau Kafka send thành công và retry cùng một order. Lần retry tạo một `eventId` mới.

**Câu hỏi:** vì sao consumer idempotency theo event ID không còn bảo vệ được nghiệp vụ? Sửa ở đâu?

**Gợi ý:** cùng business event phải có event ID ổn định qua retry; dùng outbox record ID/bền vững, consumer unique constraint và test publish retry.

### Bài 5 — Kafka offset commit trước DB commit

Consumer:

~~~text
poll record E
commit offset E
INSERT fulfillment_task(E) vào PostgreSQL
DB connection fail
~~~

**Câu hỏi:** điều gì có thể xảy ra khi process restart?

**Gợi ý:** offset đã tiến nhưng DB không có task, record có thể không được xử lý lại theo group position. Thiết kế commit sau business success + idempotency.

### Bài 6 — Schema Registry pass nhưng deployment lỗi

Schema V2 được registry chấp nhận ở mode `BACKWARD`; producer V2 được deploy khi consumer V1 vẫn chạy.

**Câu hỏi:** tại sao vẫn có thể breaking?

**Gợi ý:** backward thường xác minh **reader V2 đọc writer V1**, không nhất thiết V1 reader đọc V2 writer. Cần forward compatibility hoặc consumer V1 test theo coexistence matrix.

### Bài 7 — Consumer test tự tạo JSON bằng DTO hiện tại

Một consumer test dùng:

~~~java
String json = mapper.writeValueAsString(
        new OrderPlacedV2(...));
assertThat(mapper.readValue(json, OrderPlacedV2.class))
        .isNotNull();
~~~

**Câu hỏi:** test thiếu bằng chứng nào và thay bằng gì?

**Gợi ý:** raw V1/V2 wire examples độc lập, consumer deserializer thật, broker integration, assert business state và contract schema validation.

### Bài 8 — Thiết kế contract cho HTTP

Fulfillment gọi `GET /api/orders/{id}` và cần `status` cùng `amountMinor`. Producer API thêm `shippingAddress` và đổi lỗi 404 từ `{"code":"ORDER_NOT_FOUND"}` thành `{"error":"NOT_FOUND"}`.

**Câu hỏi:** thay đổi nào có thể an toàn, thay đổi nào có thể breaking?

**Gợi ý:** thêm field response có thể an toàn nếu consumer bỏ qua unknown; đổi error body có thể breaking nếu client dựa vào `code`. Cần Pact/OpenAPI conformance tests cho happy và error paths.

### Bài 9 — Tối ưu CI mà không giảm bằng chứng

Suite có 200 consumer tests, mỗi test khởi động Kafka+PostgreSQL mới. Nhóm muốn chia sẻ hai container theo JVM.

**Câu hỏi:** điều kiện nào cần đáp ứng?

**Gợi ý:** eventId/orderId riêng, cleanup scoped, consumer readiness, group/offset isolation phù hợp, không reset toàn topic/schema, context/container lifecycle nhất quán; đo runtime và flaky rate trước/sau.

## 21. Checklist review contract producer/consumer

- [ ] Đã nêu rõ producer, consumer và owner của contract.
- [ ] Hợp đồng gồm schema **và** semantics, không chỉ DTO class.
- [ ] Đã version contract artifact và lưu raw valid/invalid wire examples.
- [ ] Required/optional/null/default/unknown fields có quy ước rõ.
- [ ] Currency/amount units, timestamp/timezone và ID semantics được ghi rõ.
- [ ] Topic/path, Kafka key, headers, encoding và event type chính xác.
- [ ] Producer test kích hoạt implementation thật và kiểm tra raw bytes được phát.
- [ ] Consumer test dùng raw wire fixture độc lập với serializer đang thử.
- [ ] Có test các mã lỗi/poison pill/unknown enum hoặc field theo policy.
- [ ] Schema validator dialect/format assertion được cấu hình phù hợp.
- [ ] Nếu dùng Avro/Protobuf, đã kiểm tra schema resolution/field numbering/defaults.
- [ ] Nếu dùng registry, compatibility mode phù hợp với **thứ tự rollout thật**.
- [ ] Đã kiểm tra backward/forward matrix cho các version sẽ coexist.
- [ ] Không chỉ dựa vào producer/consumer latest versions.
- [ ] Event ID ổn định qua retry; consumer có idempotency theo contract.
- [ ] Business DB commit hoàn tất trước offset acknowledgement theo policy.
- [ ] Producer outbox phát từ committed data và không double-publish sai semantics.
- [ ] Consumer error handling/retry/DLT không âm thầm bỏ qua record.
- [ ] Kafka listener/topic/partition readiness được xác minh trước scenario.
- [ ] Fixture dùng eventId/orderId riêng, query và cleanup theo ownership.
- [ ] Không reset toàn topic/cache/database khi tests chạy song song.
- [ ] Spring TestContext và Testcontainers sống đủ lâu cho các clients sử dụng.
- [ ] Pact/OpenAPI/AsyncAPI được dùng đúng vai trò; không coi tài liệu là test runtime tự động.
- [ ] CI có schema diff, producer/consumer verification, integration và version gate.
- [ ] Reports/logs có correlation ID, contract/schema ID, service versions và diagnostics đủ dùng.
- [ ] Không đưa dữ liệu nhạy cảm hoặc token thật vào wire fixture/log.

## 22. Tổng kết

**Đối chiếu producer, consumer và hợp đồng dùng chung là kiểm tra hai chiều, không phải chỉ chia sẻ một DTO.** Producer phải tạo được thông điệp thật với đúng schema, semantics, topic/key/headers và thời điểm phát; consumer phải đọc được payload độc lập, xử lý đúng business state, chịu được retry/redelivery và phản ánh lỗi theo policy.

JSON Schema, Avro/Protobuf, Schema Registry, OpenAPI và Pact cung cấp những tầng bảo vệ khác nhau. Không công cụ đơn lẻ nào thay thế được **producer verification + consumer verification + integration tests trên Kafka/HTTP/PostgreSQL thật** tại những ranh giới có rủi ro quan trọng.

Khi contract được version, compatibility matrix bám vào các phiên bản triển khai thật, fixture tách biệt từng scenario và CI kiểm tra cả thay đổi schema lẫn hành vi, hệ thống có thể phát triển producer và consumer độc lập mà vẫn bảo vệ được dữ liệu, giao tiếp và độ tin cậy của integration suite.
