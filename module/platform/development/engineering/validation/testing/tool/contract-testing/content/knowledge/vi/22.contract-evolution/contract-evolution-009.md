# Đổi payload sự kiện khi còn consumer dùng phiên bản cũ

Trong hệ thống hướng sự kiện, producer và consumer thường được triển khai độc lập. Inventory Service có thể phát sự kiện `ReservationCreated`, trong khi Order Service, Shipping Service và Billing Service nhận sự kiện ở các thời điểm khác nhau. Khi producer muốn đổi cấu trúc payload, không phải mọi consumer đều được nâng cấp cùng lúc. Một số pod vẫn chạy phiên bản cũ, một consumer khác có thể đang trong đợt rollout, và message cũ còn nằm trong broker để replay.

Vì vậy, **đổi payload sự kiện là một quá trình chuyển đổi hợp đồng giữa nhiều phiên bản ứng dụng**, không chỉ là sửa một DTO Java. Producer mới phải tiếp tục đáp ứng những consumer cũ còn được hỗ trợ; consumer mới phải có kế hoạch xử lý message đang tồn tại và message do producer cũ phát; hệ thống kiểm thử phải phát hiện breaking change trước khi rollout làm gián đoạn tích hợp.

Bài học tập trung vào cách tiến hóa event payload an toàn trong Java/Spring, sử dụng Pact message contracts, Pact Broker và các kiểm thử phù hợp với Spring Cloud Contract khi cần. Nội dung đi từ nhận diện consumer đang hoạt động, chọn chiến lược thay đổi, triển khai theo giai đoạn, kiểm tra tương thích đến rollback và replay. Các tên service, event và version trong ví dụ là dữ liệu minh họa.

## 1. Tình huống: producer muốn thay đổi ReservationCreated

Inventory Service hiện phát payload v1:

```json
{
  "eventId": "evt-801",
  "eventType": "ReservationCreated",
  "eventVersion": 1,
  "reservationId": "res-801",
  "orderId": "ord-801",
  "sku": "SKU-801",
  "quantity": 2
}
```

Order Service v1 đọc `reservationId`, `orderId` và `quantity`. Shipping Service v1 đọc `reservationId` và `sku` để chuẩn bị xử lý. Cả hai đang chạy production.

Nhóm Inventory muốn tổ chức dữ liệu thành object lồng nhau và đổi tên field:

```json
{
  "eventId": "evt-801",
  "eventType": "ReservationCreated",
  "eventVersion": 2,
  "occurredAt": "2026-12-12T10:30:00Z",
  "reservation": {
    "id": "res-801",
    "orderId": "ord-801",
    "productCode": "SKU-801",
    "reservedUnits": 2
  }
}
```

Payload mới có cấu trúc khác. Consumer cũ đang tìm `reservationId`, `sku` và `quantity` ở cấp gốc; nếu producer thay ngay payload v1 bằng v2, các consumer đó có thể parse lỗi hoặc nhận giá trị null.

Một triển khai đồng thời của producer và tất cả consumer có thể làm thay đổi này đơn giản hơn, nhưng trong microservice thực tế, **không thể giả định mọi consumer được nâng cấp cùng lúc**. Consumer có thể được sở hữu bởi các đội khác nhau, có lịch phát hành riêng hoặc bị trì hoãn bởi quy trình kiểm soát production.

## 2. Xác định chính xác ai còn dùng hợp đồng cũ

Trước khi thay payload, phải biết các consumer nào vẫn cần v1. Không thể chỉ nhìn Git branch hoặc hỏi đội gần nhất.

Một danh sách inventory có thể gồm:

| Consumer | Phiên bản đang deployed | Field đang dùng | Khả năng hỗ trợ v2 |
|---|---|---|---|
| OrderService | O-41 | `reservationId`, `orderId`, `quantity` | Chưa |
| ShippingService | S-18 | `reservationId`, `sku` | Chưa |
| BillingService | B-27 | `reservationId`, `quantity` | Đã có adapter thử nghiệm |
| AnalyticsService | A-12 | Toàn bộ payload thô | Cần kiểm tra schema |

Thông tin này nên được đối chiếu từ deployment inventory, consumer ownership, Pact Broker và log/telemetry thực tế. Một consumer có thể không có traffic gần đây nhưng vẫn còn deployed, hoặc vẫn cần đọc message cũ từ retention/DLQ.

Các câu hỏi phải trả lời:

- Consumer nào đang chạy ở production, staging và các môi trường liên quan?
- Có nhiều version/pod của cùng consumer trong một rolling deployment không?
- Consumer nào đã được release cho khách hàng hoặc nhóm khác tự triển khai?
- Consumer có đọc lại message cũ từ topic, outbox hoặc DLQ không?
- Có consumer chưa được đăng ký trong contract workflow nhưng vẫn subscribe topic không?
- Ai là owner xác nhận consumer có thể ngừng hỗ trợ v1?

**Không có danh sách consumer đầy đủ thì chưa thể tuyên bố payload v2 an toàn để thay thế v1.**

## 3. Tương thích có hai chiều thời gian

Khi thay đổi event schema, cần xét cả hai hướng:

1. **Producer mới → consumer cũ:** consumer đang chạy có đọc được message do producer mới phát không?
2. **Producer cũ hoặc message cũ → consumer mới:** consumer vừa nâng cấp có đọc được message v1 còn trong broker hoặc được replay không?

```mermaid
flowchart TD
    A[Producer v1] --> C[Broker retention / replay]
    B[Producer v2] --> C
    C --> D[Consumer v1]
    C --> E[Consumer v2]
    D --> F{Đọc được v1 và v2?}
    E --> G{Đọc được v1 và v2?}
```

Một consumer mới có thể được triển khai trước producer để chuẩn bị schema, nhưng sau khi triển khai, nó vẫn có thể nhận message v1. Ngược lại, producer mới có thể phát payload mở rộng trong lúc một số consumer chưa được nâng cấp.

Do đó, từ “backward compatible” hoặc “forward compatible” phải luôn nêu rõ **đối tượng và chiều tương thích**. Quy tắc tương thích của JSON Schema, Avro hoặc Protobuf cũng phụ thuộc format, compatibility mode và cách code consumer parse dữ liệu; không nên suy ra chỉ từ việc một field mới là optional.

## 4. Phân loại thay đổi payload

Không phải mọi thay đổi đều có cùng mức rủi ro.

| Thay đổi | Ví dụ | Rủi ro với consumer cũ |
|---|---|---|
| Thêm field optional | Thêm `occurredAt` | Thường thấp nếu consumer bỏ qua field lạ |
| Thêm field bắt buộc theo nghiệp vụ | Consumer phải dùng `warehouseId` | Consumer cũ có thể thiếu thông tin |
| Xóa field | Bỏ `sku` | Cao nếu consumer còn đọc field |
| Đổi tên field | `sku` thành `productCode` | Cao nếu không giữ alias/cũ |
| Đổi kiểu | integer `quantity` thành string | Cao, có thể lỗi deserialize |
| Đổi cấu trúc | Đưa field gốc vào `reservation` | Cao với consumer đang dùng đường dẫn cũ |
| Đổi đơn vị | `quantity` thành số kiện thay vì đơn vị | Có thể vẫn parse nhưng sai nghiệp vụ |
| Đổi ý nghĩa | `ReservationCreated` nghĩa là request đã nhận thay vì đã giữ hàng | Rất cao, schema có thể không phát hiện |
| Đổi event type | `ReservationCreated` thành `ReservationAccepted` | Consumer routing có thể bỏ qua event |
| Đổi encoding | JSON sang Avro/Protobuf | Consumer cũ có thể không giải mã được |

Đặc biệt, **semantic breaking change** có thể nguy hiểm hơn thay đổi kiểu. Field `amount` vẫn là number nhưng đổi từ VND sang USD; payload vẫn parse thành công nhưng nghiệp vụ sai. Contract test cần bảo vệ các giá trị/ngữ nghĩa mà consumer dựa vào, không chỉ cấu trúc JSON.

## 5. Chiến lược 1: thêm field theo kiểu additive

Nếu consumer cũ bỏ qua field không biết, producer có thể thêm field mới mà vẫn giữ nguyên field cũ:

```json
{
  "eventId": "evt-801",
  "eventType": "ReservationCreated",
  "eventVersion": 1,
  "reservationId": "res-801",
  "orderId": "ord-801",
  "sku": "SKU-801",
  "quantity": 2,
  "occurredAt": "2026-12-12T10:30:00Z",
  "reservation": {
    "id": "res-801",
    "orderId": "ord-801",
    "productCode": "SKU-801",
    "reservedUnits": 2
  }
}
```

Consumer cũ vẫn có thể đọc các field cũ; consumer mới có thể chuyển sang object `reservation`. Tuy nhiên, chiến lược này chỉ an toàn nếu:

- Consumer cũ cho phép unknown fields.
- Deserializer không được cấu hình strict theo cách từ chối field mới.
- Payload size và giới hạn schema vẫn được đáp ứng.
- Producer giữ đúng ý nghĩa của các field cũ.
- Các field cũ và mới được sinh từ cùng một nguồn dữ liệu, tránh lệch giá trị.

Nếu consumer cũ dùng JSON parser strict, thêm field cũng có thể làm nó fail. Cần kiểm tra hành vi deserialization thật, không dựa vào giả định rằng mọi Jackson configuration đều bỏ qua unknown properties.

### 5.1. Tránh dual field lệch nhau

Ví dụ producer phát:

```json
{
  "sku": "SKU-801",
  "reservation": {
    "productCode": "SKU-999"
  }
}
```

Payload có thể hợp lệ về cú pháp nhưng mâu thuẫn về nghiệp vụ. Nếu duy trì field cũ và mới song song, hãy ánh xạ cả hai từ cùng một domain value và có test xác nhận chúng tương đương trong giai đoạn chuyển đổi.

## 6. Chiến lược 2: giữ field cũ, bổ sung field mới và deprecate

Đây là một cách chuyển đổi an toàn khi có thể giữ cả hai tên trong một thời gian.

**Giai đoạn A — mở rộng:** producer thêm field mới, vẫn phát field cũ.

```json
{
  "reservationId": "res-801",
  "id": "res-801",
  "sku": "SKU-801",
  "productCode": "SKU-801",
  "quantity": 2,
  "reservedUnits": 2
}
```

**Giai đoạn B — chuyển consumer:** mỗi consumer nâng cấp để đọc field mới, nhưng trong thời gian chuyển tiếp vẫn có thể fallback về field cũ nếu cần.

**Giai đoạn C — quan sát:** đo số consumer/version còn đọc field cũ qua telemetry hoặc thông tin runtime có thể tin cậy. Contract Broker giúp nhận diện những consumer có Pact cũ; telemetry bổ sung bằng chứng về hành vi thật.

**Giai đoạn D — ngừng field cũ:** chỉ sau khi tất cả consumer còn được hỗ trợ đã chuyển đổi, message cũ không còn cần field cũ hoặc có cơ chế upcast, và chủ sở hữu API chấp thuận deprecation.

**Giai đoạn E — loại bỏ:** tạo một thay đổi contract/version mới cho việc bỏ field cũ, xác minh tất cả consumer liên quan và triển khai theo compatibility gate.

Không nên bỏ field cũ chỉ vì consumer main branch mới đã chuyển đổi. Một consumer cũ vẫn deployed hoặc một consumer ngoài tổ chức có thể còn phụ thuộc vào nó.

## 7. Chiến lược 3: phát event type/version mới

Nếu thay đổi quá lớn, hoặc semantics khác, có thể phát event type mới thay vì sửa payload v1 tại chỗ.

Ví dụ:

```text
ReservationCreatedV1
ReservationCreatedV2
```

Hoặc dùng event type ổn định cùng schema version tách biệt:

```json
{
  "eventType": "ReservationCreated",
  "schemaVersion": 2
}
```

Hai cách đặt version có trade-off. Version trong tên event khiến routing rõ ràng nhưng có thể tạo nhiều event types; version trong envelope giúp giữ domain event name nhưng mọi consumer cần hiểu version. Quan trọng là contract phải xác định rõ **version thuộc event type, envelope hay schema registry subject**.

### 7.1. Phát song song hai event

Producer có thể phát cả v1 và v2 trong thời gian chuyển tiếp:

```text
Inventory Service
   |-- ReservationCreated v1 --> topic reservation.created.v1
   |-- ReservationCreated v2 --> topic reservation.created.v2
```

Cách này cô lập schema cho từng consumer group, nhưng có chi phí:

- Hai luồng publication cần nhất quán về event identity và thời điểm.
- Consumer có thể nhận cả hai và tạo side effect trùng.
- Outbox cần lưu hai representation hoặc một domain event được chuyển thành hai contract.
- Ordering giữa hai topic không được broker bảo đảm chung.
- Monitoring, retention, DLQ và replay phải quản lý cả hai luồng.
- Phải xác định thời điểm dừng v1 và owner xác nhận không còn subscriber.

Nếu dùng cùng một event ID ở hai version, consumer vẫn cần biết hai message là hai representation của cùng một event để tránh xử lý nghiệp vụ hai lần.

## 8. Chiến lược 4: adapter/upcaster cho message cũ

Một consumer mới có thể nhận cả payload v1 và v2, sau đó chuyển chúng về một internal model thống nhất.

Ví dụ Java:

```java
record ReservationEventV1(
    String eventId,
    String reservationId,
    String orderId,
    String sku,
    int quantity
) {}

record ReservationData(
    String id,
    String orderId,
    String productCode,
    int reservedUnits
) {}

final class ReservationEventMapper {

    ReservationData fromV1(ReservationEventV1 event) {
        return new ReservationData(
            event.reservationId(),
            event.orderId(),
            event.sku(),
            event.quantity()
        );
    }
}
```

Consumer có thể có một envelope decoder đọc `eventVersion`, rồi gọi mapper tương ứng:

```java
ReservationData decode(JsonNode payload) {
    int version = payload.path("eventVersion").asInt();

    return switch (version) {
        case 1 -> mapV1(payload);
        case 2 -> mapV2(payload);
        default -> throw new UnsupportedEventVersion(version);
    };
}
```

Đây là ví dụ minh họa; `mapV1`/`mapV2` cần triển khai deserialize và validate đầy đủ. Không dùng `asInt()` mà không phân biệt field thiếu/sai kiểu nếu version là dữ liệu bắt buộc. Consumer phải có chính sách cho version không hỗ trợ: retry, DLQ, cảnh báo hoặc dừng xử lý tùy nghiệp vụ.

**Upcaster** thường chuyển dữ liệu cũ sang dạng nội bộ mới mà không sửa message lưu trong broker. Nhờ đó consumer mới có thể replay lịch sử v1 bằng logic hiện tại. Nhưng việc upcast không thể tự suy ra dữ liệu chưa từng có trong v1; field mới bắt buộc cần default hợp lệ hoặc một nguồn enrichment đáng tin cậy.

## 9. Không nhầm event version với application version

Một payload có `eventVersion=2` không có nghĩa Inventory Service là application version 2. Đây là hai lớp version khác nhau:

| Version | Ví dụ | Quản lý |
|---|---|---|
| Event/schema version | `eventVersion: 2` | Producer/consumer contract và schema policy |
| Producer application version | `I-302` hoặc commit SHA | Build/deployment pipeline |
| Consumer application version | `O-110` | Build/deployment pipeline |
| Pact content/version identity | Contract interaction và matching rules | Pact Broker |
| SCC stub artifact version | `inventory-service:4.2.0:stubs` | Artifact repository |
| API/domain version | `v2` nếu được công bố riêng | API governance |

Một producer build mới có thể vẫn phát event v1; một producer build cũ hơn có thể đã hỗ trợ v2 qua feature flag. Không suy schema version từ image tag.

## 10. Lập ma trận tương thích trước rollout

Trước khi chọn chiến lược, hãy lập ma trận giữa producer và các consumer versions còn dùng:

| Producer payload | Consumer O-41 | Consumer S-18 | Consumer B-27 |
|---|---|---|---|
| V1 hiện tại | PASS | PASS | PASS |
| V2 thay thế trực tiếp | FAIL | FAIL | Có thể PASS |
| V1 mở rộng thêm field | Phải xác minh unknown fields | Phải xác minh | PASS theo giả định |
| V1 + V2 song song | PASS nếu vẫn nhận v1 | PASS nếu topic v1 giữ nguyên | Cần chống duplicate |
| V2 qua adapter | Chưa áp dụng | Chưa áp dụng | PASS nếu decoder hỗ trợ |

Ma trận phải dựa trên test thật, không chỉ đánh giá bằng mắt. Consumer cũ có thể có cấu hình Jackson, deserializer Avro hoặc logic switch event type khiến hành vi khác dự đoán.

Thêm vào đó, kiểm tra **producer mới → consumer cũ** và **message cũ → consumer mới**. Hai hướng có thể có kết quả khác nhau.

## 11. Consumer-driven Pact message contracts

Pact cho phép mỗi consumer mô tả loại message và nội dung mà nó cần xử lý. Ví dụ Order Service yêu cầu message v1:

```json
{
  "eventType": "ReservationCreated",
  "eventVersion": 1,
  "reservationId": "res-801",
  "orderId": "ord-801",
  "quantity": 2
}
```

Shipping Service có thể có Pact riêng chỉ yêu cầu `reservationId` và `sku`. Không cần ép mọi consumer dùng một contract duy nhất nếu nhu cầu khác nhau.

Ở consumer side, Pact message test cần đưa message mẫu qua decoder/handler thực của ứng dụng. Nếu test chỉ parse JSON tự tạo ngoài Pact, contract có thể không phản ánh đúng nhu cầu consumer.

Ở producer side, provider verification cần gọi code mapping/serialization thật để tạo message và so với các Pact consumer đã công bố. Không trả JSON hardcode chỉ để verifier pass.

### 11.1. Ví dụ consumer handler test

```java
@Test
void handlesReservationCreatedV1() throws Exception {
    String pactMessage = """
        {
          "eventType": "ReservationCreated",
          "eventVersion": 1,
          "reservationId": "res-801",
          "orderId": "ord-801",
          "sku": "SKU-801",
          "quantity": 2
        }
        """;

    ReservationEventHandler handler =
        new ReservationEventHandler(objectMapper, projection);

    handler.handle(pactMessage);

    assertEquals("res-801",
        projection.reservationFor("ord-801"));
}
```

Đây là minh họa logic handler; trong Pact consumer test, `pactMessage` nên được cấp bởi Pact message interaction fixture theo API Pact JVM đã chọn. Test assert side effect có ý nghĩa với consumer, không chỉ xác nhận parser không ném exception.

### 11.2. Provider verification cho nhiều consumer

Inventory Service cần verify các Pact còn được hỗ trợ:

- OrderService O-41 có thể yêu cầu v1.
- ShippingService S-18 có thể yêu cầu v1.
- BillingService B-27 có thể yêu cầu v2 hoặc một tập field mở rộng.

Provider CI nên lấy Pact theo selectors phù hợp với main branch và các consumer versions đang deployed/released. Khi producer đổi payload, một Pact của consumer cũ fail là tín hiệu cần giữ tương thích hoặc phối hợp nâng consumer trước khi bỏ contract cũ.

## 12. Pact Broker giúp phát hiện consumer cũ như thế nào?

Pact Broker liên kết pacticipants, application versions, Pact content và provider verification results. Để dùng thông tin này khi đổi event:

1. Mỗi consumer có pacticipant name ổn định.
2. Consumer CI publish Pact từ version bất biến cùng branch metadata.
3. Provider CI chọn Pact của consumer main branch và các version đang deployed/released theo policy.
4. Provider verification chạy trên code producer thật.
5. Kết quả được publish theo provider application version.
6. Trước khi deploy consumer/provider mới, chạy `can-i-deploy` với đúng version và environment.

Một lệnh minh họa:

```bash
pact-broker can-i-deploy \
  --pacticipant "OrderService" \
  --version "<immutable-consumer-version>" \
  --to-environment "production"
```

Lệnh đánh giá compatibility evidence mà Broker biết cho version và môi trường. Nó không tự kiểm tra Kafka topic, partition, retention, delivery hoặc schema registry nếu các yếu tố đó chưa được kiểm tra riêng.

**Không được xóa Pact cũ chỉ để provider verification xanh.** Nếu consumer version cũ vẫn được ghi nhận deployed/released và còn được hỗ trợ, contract của nó vẫn là bằng chứng cần bảo vệ.

### 12.1. Thiếu deployment record có thể che consumer cũ

Nếu consumer O-41 vẫn chạy production nhưng pipeline không record deployment, provider selector dựa trên deployed versions có thể không chọn nó như mong đợi. Cần duy trì deployment inventory chính xác. Pact Broker chỉ biết dữ liệu được publish/record, không tự khám phá mọi pod đang subscribe broker.

Do đó, kết hợp Broker với runtime inventory, consumer group observability và owner confirmation khi deprecate consumer.

## 13. Spring Cloud Contract và event payload

Spring Cloud Contract có thể mô tả contract cho HTTP và messaging theo DSL cùng các tích hợp tương ứng. Với event, provider team có thể quản lý contract source, sinh provider verification tests và stub/message fixtures theo workflow được cấu hình.

SCC phù hợp khi tổ chức muốn provider-owned contracts hoặc generated tests/stubs từ contract DSL. Khi payload đổi:

- Cập nhật contract source theo chiến lược versioning.
- Giữ contract cũ trong giai đoạn consumer cũ còn được hỗ trợ nếu cần.
- Sinh và chạy provider tests cho từng message version.
- Kiểm tra consumer dùng stub/message fixture tương ứng.
- Quản lý artifact version và provenance của contract revision.

Pact và SCC không tự động chia sẻ một compatibility matrix. Nếu dùng cả hai, xác định rõ contract nào được quản lý ở đâu, ai là owner và pipeline nào là nguồn bằng chứng cho quyết định deploy. Không giả định Pact Broker tự đọc SCC contract source hoặc tự tổng hợp kết quả SCC nếu chưa có integration riêng.

## 14. Schema Registry và compatibility mode

Nếu dùng Avro, Protobuf hoặc JSON Schema với Schema Registry, hãy kiểm tra compatibility mode của subject/schema thực tế. Các chế độ thường gặp có ý nghĩa như:

- **Backward:** consumer/schema mới có thể đọc dữ liệu được tạo theo schema cũ, theo quy tắc của registry/format.
- **Forward:** consumer/schema cũ có thể đọc dữ liệu được tạo theo schema mới, theo quy tắc tương ứng.
- **Full:** kiểm tra cả hai chiều theo định nghĩa của registry.
- **Transitive variants:** kiểm tra tương thích với nhiều phiên bản lịch sử, không chỉ version liền kề.

Tên và semantics cụ thể phụ thuộc registry, serializer và schema format. Ví dụ, thêm field có default có thể được chấp nhận theo một chế độ nhưng đổi tên field cần alias/default hoặc migration khác.

Schema Registry kiểm tra schema-level compatibility. Nó không chứng minh consumer code thực sự xử lý đúng ý nghĩa nghiệp vụ, side effect, ordering hay retry. Kết hợp schema checks với Pact/SCC và integration tests.

### 14.1. JSON không có registry vẫn cần version policy

Nếu dùng JSON tự do qua Kafka/RabbitMQ mà không có Schema Registry, producer và consumer vẫn cần schema governance:

- Event type và version được xác định ở envelope.
- Field required/optional được mô tả rõ.
- Null, absent và default có semantics thống nhất.
- Consumer xử lý unknown fields/version có chính sách.
- Breaking changes có owner, review và rollout plan.
- Contract test được publish và verify trong CI.

Không có registry không có nghĩa schema không tồn tại; nó chỉ có nghĩa nhóm phải quản trị schema qua một cơ chế khác.

## 15. Rollout an toàn theo mô hình expand-contract

Một chiến lược phổ biến khi có consumer cũ:

```mermaid
flowchart TD
    A[Hiện tại: Producer v1, Consumers v1] --> B[Producer phát payload mở rộng, vẫn giữ field v1]
    B --> C[Deploy Consumers hiểu cả v1 và v2]
    C --> D[Quan sát adoption và version cũ]
    D --> E{Còn consumer v1?}
    E -->|Có| D
    E -->|Không, đã xác nhận| F[Ngừng field/event v1 theo kế hoạch]
    F --> G[Verify contract v2 và rollout ổn định]
```

Trình tự chi tiết:

**Bước 1 — Mở rộng producer.** Thêm field mới hoặc phát cả hai representation, nhưng giữ v1 đủ để consumer cũ hoạt động.

**Bước 2 — Kiểm tra producer.** Provider contract tests phải xác minh cả các contract cũ còn được hỗ trợ và contract mới. Nếu additive payload làm consumer strict fail, thay chiến lược bằng event type/topic riêng hoặc adapter.

**Bước 3 — Nâng consumer.** Consumer mới đọc được cả v1 và v2 trong giai đoạn chuyển tiếp. Có thể deploy theo từng nhóm, theo tenant hoặc consumer group.

**Bước 4 — Theo dõi.** Dùng metrics, logs đã loại PII, consumer version inventory, broker subscription và deployment records để xác nhận consumer cũ đã ngừng hoạt động.

**Bước 5 — Deprecate.** Công bố thời điểm ngừng v1, thông báo owner và xử lý consumer không thể nâng cấp.

**Bước 6 — Loại bỏ.** Chỉ bỏ field/topic/schema cũ sau khi không còn consumer được hỗ trợ cần nó, message cũ đã được xử lý hoặc có upcaster, và rollback window đã đóng.

Không rút ngắn bước theo dõi chỉ vì main branch consumer mới đã xanh. Production runtime và message retention mới quyết định có thể ngừng v1 hay chưa.

## 16. Thứ tự deploy: consumer trước hay producer trước?

Không có một thứ tự cố định cho mọi thay đổi. Chọn theo khả năng tương thích trong giai đoạn chuyển tiếp.

| Điều kiện | Thứ tự thường phù hợp |
|---|---|
| Consumer mới đọc được cả v1 và v2; producer v1 chưa phát v2 | Deploy consumer trước, sau đó producer |
| Producer mới giữ field v1 và thêm field v2; consumer cũ bỏ qua field lạ | Có thể deploy producer trước, rồi consumer |
| Consumer cũ strict reject field lạ | Không phát payload mở rộng trên cùng luồng; dùng event type/topic version riêng hoặc nâng consumer trước |
| V2 cần field mới producer chưa có | Deploy consumer với fallback/default hợp lệ trước, rồi producer bổ sung field |
| V2 đổi semantics không thể fallback | Cần event type/version mới và rollout phối hợp rõ ràng |
| Consumer bên ngoài không thể nâng cấp theo lịch | Giữ v1 lâu hơn hoặc cung cấp compatibility adapter |

Điều kiện tiên quyết là **mọi trạng thái trung gian đều an toàn**. Nếu producer mới phát v2 trước khi consumer mới deploy xong, consumer cũ phải đọc được. Nếu consumer mới deploy trước producer, nó phải xử lý message v1 còn tồn tại.

## 17. Dual publish cần bảo vệ tính nhất quán

Khi phát v1 và v2 song song, tránh tự tạo hai event độc lập từ hai code path khác nhau:

```java
ReservationCreatedV1 v1 = mapper.toV1(domainEvent);
ReservationCreatedV2 v2 = mapper.toV2(domainEvent);

outbox.save(OutboxMessage.of(
    domainEvent.eventId(),
    "ReservationCreatedV1",
    serialize(v1)
));

outbox.save(OutboxMessage.of(
    domainEvent.eventId(),
    "ReservationCreatedV2",
    serialize(v2)
));
```

Đây là pseudocode: outbox implementation phụ thuộc ứng dụng. Ý tưởng là hai representation xuất phát từ **cùng domain event và cùng transaction boundary**, để tránh một event v1 được publish nhưng v2 không được ghi hoặc mang dữ liệu khác.

Consumer cần xử lý duplicate nếu cùng một nghiệp vụ được phát ở cả hai version. Có thể dùng event ID gốc, idempotency key hoặc bảng processed-events có uniqueness phù hợp.

Không dựa vào timestamp để suy ra hai message là cùng một event; timestamp có thể trùng hoặc khác do serialization. Identity cần được thiết kế minh thị.

## 18. Transactional outbox, retry và replay trong lúc chuyển schema

Trong hệ thống dùng transactional outbox, thay đổi payload có thể ảnh hưởng tới:

- Schema lưu trong outbox table.
- Publisher đọc record cũ và serialize khi publish.
- Retry của event phát thất bại trước thời điểm rollout.
- Outbox record được tạo bởi producer v1 nhưng publish bởi publisher v2.
- Message đã vào broker trước khi consumer nâng cấp.
- DLQ chứa payload cũ được replay sau khi v1 đã bị loại bỏ.

Nếu outbox chỉ lưu payload bytes đã serialize, record cũ giữ schema v1. Nếu lưu domain data rồi serialize tại thời điểm publish, publisher mới có thể vô tình biến event cũ thành v2. Cần quyết định behavior mong muốn và test rõ.

Replay phải được xem là một đường vào chính thức. Consumer mới nên xử lý các schema còn trong retention hoặc có quy trình chuyển đổi/replay. Không xóa hỗ trợ v1 chỉ vì traffic realtime đã chuyển sang v2 nếu DLQ/archive vẫn chứa message v1 có thể được phát lại.

## 19. Kiểm thử các giai đoạn chuyển đổi

Một bộ kiểm thử đủ tin cậy nên chia thành nhiều lớp:

| Lớp | Câu hỏi | Công cụ/cách làm |
|---|---|---|
| Consumer message contract | Handler có xử lý message v1/v2 mà consumer công bố không? | Pact message test, JUnit Jupiter |
| Producer verification | Producer có tạo đúng payload cho từng contract còn hỗ trợ không? | Pact provider verification hoặc SCC generated tests |
| Schema compatibility | Schema mới có được registry chấp nhận theo mode không? | Schema Registry compatibility check |
| Serialization integration | Serializer/deserializer thật có trao đổi đúng bytes/headers không? | Kafka/RabbitMQ test container hoặc broker test |
| Stateful/idempotency | Duplicate/replay/out-of-order có gây side effect sai không? | Integration tests với dữ liệu cô lập |
| Deployment compatibility | Version sắp deploy có tương thích với versions đang chạy không? | Pact Broker `can-i-deploy` và deployment inventory |

Một Pact test xanh không chứng minh topic, partition, retry, retention hoặc DLQ. Một schema registry check xanh không chứng minh consumer business logic đúng. Một broker integration test xanh không thay thế việc xác minh các consumer versions đang deployed.

### 19.1. Ma trận test cho v1/v2

Với hai payload versions và hai consumer versions:

| Input message | Consumer v1 | Consumer v2 |
|---|---|---|
| Event v1 | PASS | PASS nếu có decoder/upcaster |
| Event v2 | PASS chỉ khi tương thích hoặc adapter hỗ trợ | PASS |
| Event version không hỗ trợ | Có chính sách reject/DLQ | Có chính sách reject/DLQ |
| Event v1 replay từ DLQ | PASS nếu v1 còn trong support window | PASS nếu upcaster hỗ trợ |

Chạy test trên đúng handler/decoder của ứng dụng, không tạo một parser giản lược khác với production configuration.

## 20. Provider state và dữ liệu kiểm thử phải cô lập

Provider verification có thể cần trạng thái như “reservation đã được tạo” hoặc “SKU có đủ hàng”. Dữ liệu phải được dựng riêng cho từng test và có thể tái lập.

Ví dụ fixture:

```java
@BeforeEach
void resetFixture() {
    reservationRepository.deleteAllForContractTests();
    inventoryRepository.replaceStock("SKU-801", 5);
}

@State("reservation res-801 exists")
void reservationExists() {
    reservationRepository.save(
        Reservation.reserved("res-801", "ord-801", "SKU-801", 2)
    );
}
```

Đây là minh họa; tên repository và state binding do dự án tự xây. Không chạy provider contract tests trên production database hoặc dùng tenant thật. Parallel tests cần namespace dữ liệu riêng để tránh test này ghi đè state của test khác.

Khi xác minh v1 và v2, fixture có thể cần cùng domain state nhưng hai serializer/mapping khác nhau. Tránh viết fixture riêng tạo hai dữ liệu nghiệp vụ khác nhau, vì test khi đó không còn so hai representation của cùng cam kết.

## 21. Quan sát consumer adoption trước khi bỏ v1

Pact Broker cung cấp bằng chứng contract theo version và deployment metadata nếu pipeline publish/record đầy đủ. Nhưng Broker không tự khám phá mọi consumer group trên Kafka. Kết hợp nhiều nguồn:

- Pact Broker: consumer versions, Pact content, verification và deployment records.
- Kubernetes/runtime inventory: pod/build versions đang chạy.
- Kafka/RabbitMQ metrics: consumer groups, subscription, lag và routing.
- Application telemetry: event type/version đã xử lý, được tổng hợp không chứa dữ liệu nhạy cảm.
- DLQ/archive inventory: schema versions còn tồn tại và có thể replay.
- Owner confirmation: các ứng dụng ngoài tổ chức hoặc consumer triển khai riêng.

Một consumer không phát traffic trong vài ngày chưa chắc đã ngừng dùng event; nó có thể chạy theo batch hoặc chỉ nhận sự kiện hiếm. Cần biết cadence nghiệp vụ trước khi tuyên bố v1 không còn được dùng.

### 21.1. Không dùng telemetry thay cho contract

Telemetry cho biết hành vi đã quan sát; contract mô tả cam kết cần duy trì. Một consumer có thể không đọc field trong sample traffic nhưng code vẫn phụ thuộc field đó trong một nhánh hiếm. Trước khi bỏ field, xác nhận cả contract/test và owner, không chỉ tìm kiếm log.

## 22. Rollback khi producer đã phát payload mới

Rollback producer code không thu hồi các message đã phát. Nếu I-302 đã publish event v2 rồi quay lại I-298 phát v1, consumer có thể nhận xen kẽ v2 và v1.

Trước rollback cần xác định:

- Consumer versions hiện tại có xử lý cả hai payload không?
- Message v2 còn trong topic/queue, outbox hoặc DLQ không?
- Producer cũ có thể đọc/ghi schema database hiện tại không?
- Event ID/sequence có bảo đảm ordering/idempotency không?
- Có cần giữ consumer v2 adapter ngay cả sau khi producer rollback?
- Có thể roll forward hotfix an toàn hơn rollback không?

Không bỏ decoder v2 khỏi consumer ngay khi producer quay lại v1; message v2 đã phát có thể còn được giao hoặc replay. Chỉ ngừng hỗ trợ v2 sau khi retention/replay window và dữ liệu vận hành đã được xem xét.

## 23. CI/CD gate cho tiến hóa event

Một pipeline có thể tổ chức như sau:

```mermaid
flowchart TD
    A[Consumer thay đổi handler/contract] --> B[Run Pact message consumer tests]
    B --> C[Publish Pact với consumer version]
    C --> D[Provider CI chọn Pact cũ + mới liên quan]
    D --> E[Verify producer serializer/message]
    E --> F[Schema compatibility checks]
    F --> G[Broker integration and replay tests]
    G --> H[Publish verification results]
    H --> I[can-i-deploy cho version đích]
    I --> J[Deploy theo rollout plan]
    J --> K[Record deployment và theo dõi adoption]
    K --> L[Deprecate payload cũ khi đủ điều kiện]
```

Các gate có vai trò khác nhau:

- Consumer test bảo vệ cách consumer sử dụng message.
- Provider verification bảo vệ payload producer tạo ra.
- Schema check bảo vệ quy tắc format/registry.
- Integration test bảo vệ broker mapping và delivery path.
- `can-i-deploy` kiểm tra bằng chứng tương thích giữa application versions đã biết.
- Runtime monitoring xác nhận adoption sau triển khai.

Không bỏ qua Pact cũ khỏi provider selector chỉ để build xanh khi consumer cũ vẫn deployed. Không publish verification PASS bằng JSON hardcode hoặc stub thay cho producer implementation.

## 24. Khi nào nên giữ v1, tạo v2 hay chuyển adapter?

| Điều kiện | Phương án thường phù hợp |
|---|---|
| Chỉ thêm field optional, consumer cũ tolerant | Additive change, giữ payload v1-compatible |
| Đổi tên một vài field, consumer cũ còn hoạt động | Dual field trong thời gian deprecation |
| Cấu trúc mới lớn, nhiều field chuyển vị trí | Event/schema version mới hoặc adapter |
| Ngữ nghĩa event thay đổi | Event type mới, không tái sử dụng tên cũ với nghĩa khác |
| Consumer cũ không thể nâng cấp sớm | Giữ v1 hoặc phát song song |
| Nhiều năm message lịch sử cần replay | Consumer upcaster hoặc versioned decoder |
| Cần tách consumer theo khả năng rollout | Topic/event version riêng, có routing policy |
| Không thể duy trì hai representation an toàn | Roll forward theo release train có phối hợp, không thay đột ngột |

Lựa chọn nên giảm số trạng thái trung gian và giúp xác định được khi nào v1 có thể ngừng hỗ trợ. Không duy trì dual payload vô thời hạn mà không có owner, deadline và tiêu chí deprecation.

## 25. Các lỗi tiến hóa payload thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Đổi tên field và bỏ field cũ ngay | Consumer cũ không parse được | Dual field hoặc event version mới |
| Chỉ kiểm tra consumer main branch | Bỏ sót consumer cũ đang production | Xét deployed/released versions |
| Giả định unknown fields luôn được bỏ qua | Strict deserializer có thể fail | Test cấu hình thật của consumer |
| Thêm field nhưng đổi semantics field cũ | Parse thành công nhưng sai nghiệp vụ | Contract mô tả giá trị/đơn vị/ngữ nghĩa |
| Chỉ version hóa DTO Java | Envelope/message không mang thông tin cần thiết | Chốt event/schema version convention |
| Deploy producer v2 trước khi consumer hỗ trợ | Consumer cũ nhận payload không đọc được | Rollout theo trạng thái trung gian tương thích |
| Xóa v1 sau khi traffic realtime giảm | DLQ/replay vẫn có message v1 | Xét retention và replay window |
| Dual publish không có idempotency | Consumer xử lý cùng nghiệp vụ hai lần | Dùng event ID và deduplication |
| Chỉ test JSON fixture tự tạo | Không bảo vệ Pact/producer thật | Consumer Pact và provider verification |
| Dùng schema registry như bằng chứng end-to-end | Bỏ sót business logic và delivery | Bổ sung handler/broker integration tests |
| Rollback producer và xóa v2 decoder | Message v2 đã phát bị lỗi khi replay | Giữ decoder theo retention/support policy |
| Xóa Pact cũ để bỏ mismatch | Che consumer còn được hỗ trợ | Chỉ retire contract sau xác nhận deployment/owner |
| Không record deployment | Broker selector thiếu version đang chạy | Cập nhật deployment inventory chính xác |

## 26. Bài thực hành: chuyển ReservationCreated từ v1 sang v2

Giả sử producer Inventory Service muốn đổi:

```text
v1:
  reservationId
  orderId
  sku
  quantity

v2:
  reservation.id
  reservation.orderId
  reservation.productCode
  reservation.reservedUnits
  occurredAt
```

Production hiện có OrderService O-41 và ShippingService S-18 chỉ đọc v1; BillingService B-27 đang hỗ trợ cả hai.

**Bước 1 — Inventory contract.** Thu thập Pact/message contracts và deployment versions của cả ba consumer. Xác nhận có consumer nào ngoài Broker.

**Bước 2 — Chọn chiến lược.** Vì O-41 và S-18 còn dùng v1, không thay payload trực tiếp. Chọn additive/dual-field nếu consumer tolerant; nếu không, phát event v2 riêng hoặc dùng adapter.

**Bước 3 — Consumer readiness.** Cập nhật consumer để đọc v1/v2, test cả message mới và message cũ bằng Pact fixtures hoặc integration fixtures phù hợp.

**Bước 4 — Producer compatibility.** Cập nhật producer mapping để tạo representation đúng. Provider verification phải tiếp tục PASS với các Pact v1 còn hỗ trợ và Pact v2 đã được chấp nhận.

**Bước 5 — Rollout.** Deploy consumer adapters trước hoặc theo thứ tự đã chứng minh các trạng thái trung gian an toàn. Sau đó bật producer v2 qua cấu hình/feature flag hoặc rollout có kiểm soát.

**Bước 6 — Observe.** Theo dõi event version đã xử lý, consumer versions, DLQ, lag và lỗi parse. Xác nhận O-41/S-18 đã được nâng cấp hoặc ngừng deployed.

**Bước 7 — Deprecate.** Công bố hạn ngừng v1, kiểm tra retention/replay và yêu cầu owner xác nhận.

**Bước 8 — Remove.** Khi đủ điều kiện, ngừng phát field/event v1, cập nhật contract version và giữ decoder lịch sử nếu message cũ vẫn có thể replay.

Kết quả mong đợi không phải chỉ là tất cả test pass trên branch mới, mà là **mọi version đang chạy và mọi message còn được hỗ trợ đều có đường xử lý xác định**.

## 27. Checklist trước khi thay payload event

- [ ] Đã xác định producer, event type, schema version và owner.
- [ ] Đã liệt kê tất cả consumer versions đang deployed/released.
- [ ] Đã kiểm tra consumer groups, batch consumers và subscriber ngoài tổ chức.
- [ ] Đã xác định message cũ còn trong retention, outbox, archive hoặc DLQ.
- [ ] Đã phân loại thay đổi additive, breaking về cấu trúc hay breaking về ngữ nghĩa.
- [ ] Đã xét tương thích producer mới → consumer cũ.
- [ ] Đã xét tương thích message cũ → consumer mới.
- [ ] Đã chọn giữ field cũ, dual payload, event version mới hoặc adapter/upcaster.
- [ ] Consumer Pact message tests chạy qua handler/decoder thật.
- [ ] Provider verification dùng code producer/serializer thật.
- [ ] Pact Broker selectors bao phủ consumer versions còn được hỗ trợ.
- [ ] Deployment records phản ánh đúng versions đang chạy.
- [ ] Schema Registry compatibility mode được kiểm tra nếu có sử dụng.
- [ ] Serialization/deserialization và broker headers được kiểm tra ở integration layer.
- [ ] Dual publish có event identity và idempotency rõ ràng.
- [ ] Ordering, retry, DLQ và replay có test phù hợp.
- [ ] Provider state và dữ liệu test được cô lập, lặp lại được.
- [ ] CI gắn contract result với application versions bất biến.
- [ ] `can-i-deploy` được chạy cho version và environment đích.
- [ ] Có kế hoạch rollback/roll forward và tương thích database/outbox.
- [ ] Có telemetry/owner confirmation trước khi deprecate v1.
- [ ] Không xóa contract hoặc decoder cũ khi consumer/message cũ còn được hỗ trợ.
- [ ] Có deadline và tiêu chí rõ ràng để kết thúc giai đoạn chuyển tiếp.

**Kết luận:** khi còn consumer dùng phiên bản cũ, producer không thể thay payload sự kiện theo kiểu đổi DTO rồi triển khai ngay. Hãy kiểm kê consumer và message lịch sử, chọn chiến lược additive/dual-field/event-version/upcaster, triển khai qua những trạng thái trung gian tương thích và xác minh từng consumer/provider version bằng contract tests. Pact Broker giúp theo dõi các hợp đồng và bằng chứng giữa application versions; Schema Registry bảo vệ schema-level compatibility; broker integration và telemetry kiểm tra delivery/adoption thực tế. Chỉ loại bỏ payload cũ sau khi consumer cũ đã ngừng được hỗ trợ, message cũ không còn cần xử lý hoặc có đường chuyển đổi, và quyết định đó được xác nhận trong quy trình rollout.
