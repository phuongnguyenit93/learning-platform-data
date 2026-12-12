# Backward compatibility và forward compatibility của dữ liệu

## 1. Vì sao tương thích dữ liệu là một phần cốt lõi của integration test?

Trong hệ thống có nhiều service, việc thay đổi code không đồng nghĩa các thành phần đồng loạt chạy cùng một phiên bản. API server mới có thể nhận request từ mobile app cũ; Kafka producer mới có thể phát sự kiện cho consumer chưa triển khai; một consumer vừa nâng cấp có thể đọc lại các event lưu từ nhiều tháng trước; Spring Boot service mới có thể sử dụng PostgreSQL schema đã được migration trong khi các pod cũ vẫn đang xử lý request.

Một integration test chỉ chạy **phiên bản hiện tại với dữ liệu hiện tại** có thể xanh nhưng không phát hiện lỗi triển khai cuốn chiếu (*rolling deployment*). Ví dụ: thêm trường `correlationId` vào `OrderCreated` sẽ an toàn nếu consumer cũ bỏ qua trường lạ, nhưng có thể làm consumer cũ chết khi nó dùng JSON parser được cấu hình từ chối mọi unknown property.

Bài thuộc chương **Dữ liệu và hợp đồng** của mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Chúng ta tập trung xác minh tương tác thật giữa API, service, database, messaging và dependency bên ngoài, áp dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để bộ test hoạt động ổn định trong CI.

**Mục tiêu học tập:**

1. Định nghĩa chính xác **backward compatibility** và **forward compatibility** theo chiều *producer → consumer*, không nhầm với “triển khai trước hay sau”.
2. Phân tích thay đổi đối với JSON, HTTP request/response, Avro/Protobuf event và PostgreSQL schema.
3. Phân biệt **tương thích cú pháp/schema** với **tương thích ngữ nghĩa/nghiệp vụ**.
4. Viết JUnit contract tests sử dụng dữ liệu mẫu theo phiên bản và kiểm tra cả hai chiều.
5. Dùng PostgreSQL Testcontainers xác minh các câu lệnh cũ/mới cùng hoạt động sau migration.
6. Thiết kế rollout kiểu `expand → migrate → contract`, có bằng chứng và tiêu chí gỡ bỏ tương thích cũ.
7. Đưa bài kiểm tra contract vào CI cùng các test API, transaction, outbox và Kafka cần thiết.

## 2. Từ vựng nền tảng: producer, consumer và phiên bản

**Producer** là thành phần tạo dữ liệu; **consumer** là thành phần đọc/diễn giải dữ liệu. Dữ liệu có thể là HTTP JSON, Kafka record, bản ghi lưu trong database, file hoặc phản hồi từ một dịch vụ khác.

Ví dụ với event `OrderCreated`:

- `P1`: producer phiên bản cũ tạo payload theo schema V1.
- `P2`: producer phiên bản mới tạo payload theo schema V2.
- `C1`: consumer cũ được viết theo contract V1.
- `C2`: consumer mới được viết theo contract V2.

### 2.1. Hai định nghĩa phải nhớ

**Backward compatibility (tương thích ngược):** **consumer mới đọc/hiểu được dữ liệu do producer cũ tạo**. Trong ma trận minh họa, `C2 ← P1` phải hoạt động.

**Forward compatibility (tương thích xuôi):** **consumer cũ đọc/hiểu được dữ liệu do producer mới tạo**. Trong ma trận, `C1 ← P2` phải hoạt động.

**Full compatibility (tương thích hai chiều)** yêu cầu cả hai hướng trên hoạt động trong phạm vi các phiên bản đã cam kết. Một định nghĩa hợp đồng có thể có phạm vi tương thích với phiên bản liền trước, hoặc với **tất cả phiên bản được hỗ trợ** (transitive); đừng đánh đồng hai mức này.

| Producer | Consumer | Ý nghĩa | Mục tiêu kiểm chứng |
| --- | --- | --- | --- |
| P1 | C1 | Baseline cũ → cũ | Hành vi đã tồn tại |
| P1 | C2 | **Backward** | Consumer mới đọc dữ liệu lịch sử |
| P2 | C1 | **Forward** | Producer mới không làm hỏng consumer chưa nâng cấp |
| P2 | C2 | Baseline mới → mới | Chức năng sau nâng cấp |

**Quy tắc ghi nhớ:** *Backward = reader mới đọc writer cũ; Forward = reader cũ đọc writer mới*. Hãy viết mũi tên nguồn dữ liệu → thành phần đọc trên từng test để tránh nhầm định nghĩa trong tài liệu nhiều nhóm.

### 2.2. Ma trận xanh không đồng nghĩa mọi kết quả nghiệp vụ đều đúng

Một consumer có thể deserialize JSON thành công mà vẫn tính sai đơn hàng. Ví dụ: trước đây `totalMinor` nghĩa là **tổng tiền đã gồm phí**, nhưng ở V2 producer giữ nguyên field/type và âm thầm đổi thành **tổng chưa gồm phí**. Cả hai parser đều đọc được, nhưng consumer cũ sẽ hạch toán sai.

Vì thế, compatibility cần hai lớp:

- **Structural compatibility:** dữ liệu parse được, field/type/schema vẫn giải được.
- **Semantic compatibility:** ý nghĩa, đơn vị, điều kiện bắt buộc, side effect, idempotency và các invariant không bị thay đổi theo cách phá hợp đồng.

## 3. Một ví dụ xuyên suốt: sự kiện OrderCreated

Giả sử hệ thống đặt hàng lưu order và outbox trong PostgreSQL; publisher chuyển outbox thành Kafka event `OrderCreated`; Billing consumer ghi sổ, Fulfillment consumer chuẩn bị giao hàng.

V1:

~~~json
{
  "eventId": "evt-101",
  "orderId": "ord-101",
  "totalMinor": 250000
}
~~~

V2 **thêm** trường correlation ID tùy chọn:

~~~json
{
  "eventId": "evt-102",
  "orderId": "ord-102",
  "totalMinor": 250000,
  "correlationId": "req-2026-a"
}
~~~

Contract nghiệp vụ:

- `eventId` xác định event riêng để consumer có thể deduplicate.
- `orderId` xác định order đã tạo.
- `totalMinor` là số nguyên biểu diễn đơn vị tiền nhỏ nhất trong một loại tiền **đã được thống nhất ngoài ví dụ**. Nếu hệ thống nhiều currency, contract phải có currency hoặc tham chiếu được kiểm chứng; không tự đoán đơn vị.
- `correlationId` là metadata phục vụ tracing, **không quyết định giá trị thanh toán**.
- C1 **được phép bỏ qua** các field chưa biết; C2 **cho phép không có** `correlationId` và sử dụng fallback hợp lý.

Với các điều kiện trên:

| Cặp | Dữ liệu | Kỳ vọng |
| --- | --- | --- |
| P1 → C2 | Thiếu `correlationId` | C2 đọc event, không từ chối chỉ vì field mới vắng |
| P2 → C1 | Có `correlationId` | C1 bỏ qua field lạ và vẫn xử lý order đúng |
| P2 → C2 | Đủ field V2 | C2 dùng correlation ID khi ghi log |
| P1 → C1 | Field V1 | Hành vi cũ không đổi |

**Cảnh báo:** nếu C1 từ chối unknown JSON properties thì P2 → C1 **không** forward-compatible. Nếu C2 coi correlation ID là required thì P1 → C2 **không** backward-compatible. Việc một field được gọi là “additive” không tự bảo đảm hai chiều.

## 4. Compatibility là thuộc tính của cặp producer/consumer

Không thể chỉ nhìn schema V2 rồi kết luận “tương thích” mà không biết consumer đọc dữ liệu thế nào.

~~~mermaid
flowchart LR
    P1["Producer V1"] --> C1["Consumer V1"]
    P1 -->|"Backward check"| C2["Consumer V2"]
    P2["Producer V2"] -->|"Forward check"| C1
    P2 --> C2
    R["Old events trên Kafka / outbox / storage"] --> C2
    C1 --> A["Business effect / DB / external HTTP"]
    C2 --> A
~~~

Một thay đổi có thể an toàn cho consumer A nhưng phá consumer B, ví dụ:

- Billing C1 dùng serializer tolerant, còn Analytics C1 dùng JSON Schema validator từ chối additional properties.
- Consumer cũ có danh sách enum đóng và không biết giá trị `PARTIALLY_FULFILLED` mới.
- Consumer mới đọc field không có với mặc định sai, ví dụ coi `discountMinor=null` là “không giới hạn giảm giá”.
- Một consumer đã lưu checkpoint ở offset cũ và sẽ đọc lại record P1 sau khi được deploy V2.

Vì vậy, cần **danh sách consumer thực tế**, từ service trực tuyến đến batch job, DLQ replay tool, integration đối tác và kho phân tích. Registry schema chỉ kiểm tra quy tắc được cấu hình; nó không biết mọi consumer hay hành vi nghiệp vụ.

## 5. HTTP API: chiều tương thích thay đổi theo request và response

Đối với HTTP, vai trò producer/consumer **đảo chiều theo hướng dữ liệu**:

| Dòng dữ liệu | Producer | Consumer | Ví dụ backward | Ví dụ forward |
| --- | --- | --- | --- | --- |
| HTTP request | API client | API server | Server mới nhận request từ client cũ | Server cũ nhận request từ client mới |
| HTTP response | API server | API client | Client mới đọc response server cũ | Client cũ đọc response server mới |
| Webhook callback | Service gửi webhook | Đối tác nhận webhook | Đối tác mới đọc callback cũ | Đối tác cũ đọc callback mới |

Nếu endpoint `POST /orders` trong V2 bổ sung field `couponCode` **tùy chọn**, server mới vẫn phải chấp nhận request V1 không có field đó: đây là backward compatibility theo vai trò reader mới. Nhưng client mới gửi `couponCode` sang server cũ có thể bị từ chối nếu server cũ validate JSON theo schema đóng: forward compatibility **không được tự động bảo đảm**.

### 5.1. Thay đổi response có vẻ nhỏ vẫn có thể phá client

Giả sử response V1:

~~~json
{
  "orderId": "ord-101",
  "status": "CREATED"
}
~~~

V2:

~~~json
{
  "orderId": "ord-101",
  "status": "CREATED",
  "trackingUrl": "https://tracking.example.test/ord-101"
}
~~~

C1 có thể bỏ qua `trackingUrl` thì ổn. Nhưng nếu client dùng parser strict hoặc kiểm tra chính xác số trường, nó có thể fail. Tương tự, thêm một enum mới như `SPLIT_SHIPMENT` vào `status` có thể khiến code `switch` cũ không có nhánh xử lý. Thêm field và thêm enum value là **hai loại thay đổi khác nhau**.

### 5.2. Hợp đồng request và response phải độc lập

- **Request:** kiểm tra các trường bắt buộc, giá trị mặc định, behavior của field vắng, null, empty, unknown property và giới hạn độ dài.
- **Response:** kiểm tra mã HTTP, JSON shape, kiểu dữ liệu, field/path và behavior khi server mới trả thêm thông tin.
- **Error:** mã lỗi và cấu trúc `ProblemDetail`/envelope cũng là dữ liệu có version. Thêm field `violations` thường có thể chấp nhận; đổi `code` hoặc ý nghĩa HTTP status có thể là breaking change.
- **Header:** `Idempotency-Key`, `ETag`, `Location`, pagination tokens và media type cũng là hợp đồng. Một thay đổi server bắt buộc header mà client cũ không gửi là breaking change đối với request cũ.

**Không nhầm tolerant reader với permissive writer hoặc input validation lỏng.** Với request từ Internet, cho phép mọi unknown property có thể che lỗi chính tả hoặc mở nguy cơ mass assignment khi bind vào entity. Có thể chọn strict input và version endpoint rõ, trong khi response/event consumer tolerant hơn. Chính sách nào cũng phải được công bố và kiểm tra.

## 6. Các thay đổi thường an toàn và các thay đổi dễ phá hợp đồng

| Thay đổi | Backward: C2 đọc P1? | Forward: C1 đọc P2? | Điểm cần xét |
| --- | --- | --- | --- |
| Thêm field **optional** V2, có fallback ở reader mới | Thường có | Nếu reader cũ bỏ qua unknown | Có consumer strict không? |
| Thêm field **required** không có default | Thường **không** | Tùy reader cũ | Dữ liệu lịch sử thiếu field |
| Bỏ field V1 | Tùy reader mới | Thường không nếu reader cũ cần field | Contract ngữ nghĩa và validation |
| Đổi tên field mà không alias | Thường không | Thường không | Rename thường là remove + add |
| Đổi `int` thành `string` | Không bảo đảm | Không bảo đảm | JSON coercion không phải cam kết |
| Đổi unit từ đồng sang xu hay ngược lại | Parser có thể vẫn pass | Parser có thể vẫn pass | **Semantic breaking change** |
| Thêm enum value | Tùy reader mới | C1 có thể fail | Policy unknown enum |
| Thêm HTTP error code mới | Tùy client | Tùy client | Behavior retry/client fallback |
| Chuyển optional sang required | P1 thiếu field có thể bị C2 từ chối | P2 vẫn có field | Backward rủi ro |
| Đổi `null` thành “không tồn tại field” | Tùy binding | Tùy binding | Null/missing/default semantics |
| Thêm DB column nullable | Thường thuận lợi | Thường thuận lợi | Old INSERT, query mapping, ORM behavior |
| Drop/rename DB column khi old app còn chạy | Rủi ro cao | Rủi ro cao | SQL/ORM cũ có thể vỡ |

Bảng là **heuristic**, không phải lời bảo đảm độc lập với schema format hoặc consumer code. Ví dụ Protobuf, Avro, Jackson và JSON Schema có quy tắc khác nhau; phải dùng hợp đồng và tool thực tế để kết luận.

## 7. JUnit: kiểm tra dữ liệu cũ/mới bằng Jackson

Đây là bài kiểm tra component-level dễ thực hiện trước khi tích hợp Kafka: dùng một mẫu JSON V1 và V2 như **golden fixtures**, rồi deserialize bằng reader đại diện cho hai thế hệ. Mã sử dụng Java records, Jackson, JUnit Jupiter và AssertJ.

### 7.1. Contract sample và DTO đọc

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class OrderEventCompatibilityTest {

    // Hai payload được lưu/chốt như contract fixtures.
    private static final String EVENT_V1 = """
        {
          "eventId":"evt-v1",
          "orderId":"ord-1",
          "totalMinor":250000
        }
        """;

    private static final String EVENT_V2 = """
        {
          "eventId":"evt-v2",
          "orderId":"ord-2",
          "totalMinor":250000,
          "correlationId":"req-2"
        }
        """;

    // Snapshot DTO đại diện consumer V1.
    record OrderCreatedV1(
        String eventId, String orderId, Long totalMinor
    ) {}

    // Contract mà consumer V2 phải hỗ trợ.
    record OrderCreatedV2(
        String eventId,
        String orderId,
        Long totalMinor,
        String correlationId
    ) {}

    // Tolerance được cấu hình có chủ đích cho consumer event.
    private final ObjectMapper oldConsumer =
        new ObjectMapper()
            .configure(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
                false
            );

    private final ObjectMapper newConsumer =
        new ObjectMapper()
            .configure(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
                false
            );

    @Test
    void backward_newReaderAcceptsOldWriterPayload()
            throws Exception {
        var event = newConsumer.readValue(
            EVENT_V1, OrderCreatedV2.class
        );

        assertThat(event.eventId()).isEqualTo("evt-v1");
        assertThat(event.orderId()).isEqualTo("ord-1");
        assertThat(event.totalMinor()).isEqualTo(250000L);
        assertThat(event.correlationId()).isNull();
        // Consumer V2 phải có chính sách fallback khi thiếu metadata.
    }

    @Test
    void forward_oldReaderAcceptsNewWriterPayload()
            throws Exception {
        var event = oldConsumer.readValue(
            EVENT_V2, OrderCreatedV1.class
        );

        assertThat(event.eventId()).isEqualTo("evt-v2");
        assertThat(event.orderId()).isEqualTo("ord-2");
        assertThat(event.totalMinor()).isEqualTo(250000L);
        // correlationId không có trong V1, nhưng event vẫn được xử lý.
    }

    @Test
    void missingBusinessFieldMustNotSilentlyBecomeZero()
            throws Exception {
        var invalid = newConsumer.readValue(
            """
            {"eventId":"evt-x","orderId":"ord-x"}
            """,
            OrderCreatedV2.class
        );

        // Jackson record binding không thay thế domain validation.
        assertThat(invalid.totalMinor()).isNull();
    }
}
~~~

**Giới hạn bắt buộc nêu rõ:**

1. Hai record là **mô hình reader đại diện**, không phải minh chứng các binary service V1/V2 thật đã chạy.
2. Cấu hình bỏ qua unknown properties là **quyết định riêng của event consumer**. Đừng mặc định mọi `ObjectMapper` hoặc mọi API client đều đã bật cùng quy tắc; Spring Boot và Jackson version/cấu hình có thể khác nhau.
3. Sử dụng `Long` thay `long` để field thiếu có thể hiện rõ là `null`. Nếu dùng primitive, tùy binding, một giá trị thiếu có thể thành `0` và tạo bug ngữ nghĩa.
4. Test thứ ba cố ý chỉ kiểm tra điều gì xảy ra ở deserialization; production consumer cần **validate invariant** (ví dụ `totalMinor != null`, giá trị hợp lệ và currency rõ) trước khi tạo tác dụng phụ.
5. Để test tương thích thật, cần giữ golden fixtures đã được tạo bởi **serializer phiên bản P1/P2 thật**, và chạy thêm bộ test với consumer binary/adapter phiên bản tương ứng. Không chỉ tự viết JSON mẫu mới rồi tuyên bố phiên bản cũ đã được xác minh.

### 7.2. Một test strict consumer cho thấy forward compatibility thất bại

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

ObjectMapper strictOldReader = new ObjectMapper()
    .configure(
        DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, true
    );

assertThatThrownBy(() ->
    strictOldReader.readValue(EVENT_V2, OrderCreatedV1.class)
).isInstanceOf(
    com.fasterxml.jackson.databind.exc.UnrecognizedPropertyException.class
);
~~~

Đoạn mã này đặt trong method test hoặc test harness có thể truy cập `EVENT_V2` và `OrderCreatedV1`. Nó là bằng chứng rằng chỉ thêm một field V2 **có thể phá** C1 nếu policy reader cũ strict.

### 7.3. Tại sao chỉ deserialize chưa đủ?

Một consumer có thể parse V2 rồi **bỏ qua toàn bộ record vì validation/business rule**. Contract test cần tiếp tục kiểm tra:

- Event được chấp nhận hay đưa vào DLQ?
- `eventId` được dùng để ngăn xử lý trùng ra sao?
- `totalMinor` có cùng ý nghĩa và currency không?
- Dữ liệu thiếu metadata có được xử lý không, hay phát sinh `NullPointerException`?
- Output database, HTTP request hoặc message tiếp theo có đúng không?

Ở cấp integration test, giữ consumer handler thật và dùng PostgreSQL/Kafka Testcontainers cùng HTTP stub để kiểm tra tác dụng phụ, không chỉ dùng Mockito verify một lần gọi.

## 8. Avro, Protobuf và Schema Registry: có cơ chế riêng

Dù tên “backward/forward” giống nhau, từng định dạng có quy tắc schema evolution khác nhau.

### 8.1. Avro writer schema và reader schema

Avro đọc dữ liệu bằng cơ chế **schema resolution giữa writer và reader**. Khi producer viết dữ liệu theo writer schema cũ và consumer dùng reader schema mới:

- Một field được thêm trong **reader schema mới** cần có **default hợp lệ** nếu writer cũ không chứa field, hoặc phải được xử lý theo cách mà định dạng/schema cho phép.
- Field tồn tại ở writer nhưng reader không cần có thể được bỏ qua theo cơ chế resolution.
- Rename, type promotion, union và enum có quy tắc cụ thể; không dùng kinh nghiệm JSON parser để đoán.

Ví dụ V2 thêm `correlationId` với default:

~~~json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "example.contract",
  "fields": [
    {"name": "eventId", "type": "string"},
    {"name": "orderId", "type": "string"},
    {"name": "totalMinor", "type": "long"},
    {
      "name": "correlationId",
      "type": ["null", "string"],
      "default": null
    }
  ]
}
~~~

Đây là một **schema V2 minh họa**, với giả định V1 có ba field đầu tiên. Khi đọc dữ liệu V1, reader V2 có thể sử dụng default `null` cho field không được writer ghi. Tuy nhiên, validator tương thích phải chạy với **writer/reader schemas đúng** và policy của registry; không chỉ grep thấy chuỗi `"default": null`.

### 8.2. Protobuf: ổn định field number là then chốt

Protobuf nhận diện field trên wire bằng **field number**. Ví dụ:

~~~proto
syntax = "proto3";

message OrderCreated {
  string event_id = 1;
  string order_id = 2;
  int64 total_minor = 3;
  string correlation_id = 4; // field mới trong V2
}
~~~

Những điều cần nhớ:

- Thêm field với **field number mới** thường thuận lợi cho binary wire compatibility, vì reader cũ có thể bỏ qua unknown fields.
- **Không tái sử dụng** field number của field đã xóa. Nên đánh dấu `reserved` cho number/name đã bỏ nếu sử dụng schema Protobuf.
- Đổi số field, đổi ý nghĩa hoặc đổi kiểu theo cách không tương thích có thể làm dữ liệu bị giải mã sai.
- Giá trị default trong proto3 có các sắc thái về *field presence*; không được coi “không có field” và “có field = 0” luôn phân biệt được trong mọi khai báo.
- Unknown enum values và JSON mapping của Protobuf cần test riêng, vì compatibility ở binary wire **không đồng nghĩa** JSON representation/behavior giống nhau.

### 8.3. Schema Registry không thay thế integration test

Một registry có thể được cấu hình kiểm tra `BACKWARD`, `FORWARD`, `FULL` hoặc các biến thể `_TRANSITIVE`, tùy sản phẩm và policy. Về nguyên tắc:

| Chế độ thường gặp | Quan hệ mà bộ kiểm tra muốn bảo đảm |
| --- | --- |
| BACKWARD | Reader mới tương thích dữ liệu writer cũ |
| FORWARD | Reader cũ tương thích dữ liệu writer mới |
| FULL | Cả backward và forward |
| BACKWARD_TRANSITIVE | Reader mới tương thích tất cả schema cũ trong phạm vi |
| FORWARD_TRANSITIVE | Các reader cũ tương thích writer mới trong phạm vi |
| FULL_TRANSITIVE | Hai chiều trên toàn bộ lịch sử cần hỗ trợ |

**Không nên suy diễn** rằng “Registry FULL ⇒ mọi consumer nghiệp vụ đều đúng”. Registry không thể biết đơn vị tiền có đổi, request key có còn unique, consumer có ném lỗi khi gặp status mới, hoặc response HTTP có còn đáp ứng contract của mobile app. Bộ kiểm tra schema là **một lớp**, contract integration test là lớp tiếp theo.

## 9. Kafka: deploy cuốn chiếu, replay và side effect

Một thay đổi event phải xem xét ít nhất ba thời điểm:

1. **Trước rollout:** P1 và C1 chạy, broker chứa record V1.
2. **Trong rollout:** có thể còn C1, đã có C2; có thể đã có P2 và record V2 được publish.
3. **Sau rollout hoặc replay:** C2 có thể đọc lại V1 từ topic, DLQ, object storage hoặc outbox lịch sử.

~~~mermaid
sequenceDiagram
    participant P1 as Producer V1
    participant P2 as Producer V2
    participant K as Kafka topic
    participant C1 as Consumer V1
    participant C2 as Consumer V2
    P1->>K: OrderCreated V1
    K-->>C1: V1 baseline
    K-->>C2: V1 (backward check)
    Note over C1,C2: Rolling deployment: hai consumer version có thể cùng tồn tại
    P2->>K: OrderCreated V2
    K-->>C1: V2 (forward check)
    K-->>C2: V2 baseline
~~~

Trong Kafka, không nên chỉ bật một consumer mới tại offset mới nhất rồi nói nó tương thích với dữ liệu lịch sử. Nếu mục tiêu là replay compatibility, phải chủ động tạo/đọc V1 record và kiểm tra hành vi sau khi consume.

### 9.1. Hợp đồng cần bao phủ những gì?

| Ranh giới | Điều cần kiểm tra |
| --- | --- |
| Producer → serializer | Schema ID/version, key, topic, encoding, header |
| Broker → consumer | Deserialize V1/V2, policy unknown fields/enum |
| Consumer → DB | Upsert/insert đúng, không làm sai kiểu tiền hoặc trạng thái |
| Consumer → HTTP API ngoài | Header, JSON body, retry và mã lỗi đúng |
| Error path | DLQ/parking lot có dữ liệu đủ truy vết, không vòng lặp |
| Replay/duplicate | `eventId` idempotency, không tạo side effect trùng |
| Correlation | `correlationId` optional mới không làm mất khả năng xử lý record cũ |

Với Testcontainers, Kafka broker thật giúp phát hiện lỗi serialization, topic/offset/consumer group hoặc message headers. Dùng `eventId` và consumer group riêng cho test để không đọc nhầm message từ case khác. Khi cần kiểm chứng payload của P1 thật, lưu fixture là **bytes do P1 serializer tạo** hoặc chạy binary/adapter P1 trong bài test tương thích.

### 9.2. Không đổi nghĩa event cũ vì tiện cho model mới

Nếu event V1 là “OrderCreated khi giao dịch đã commit”, không được âm thầm biến V2 thành “OrderCreated khi request mới được tiếp nhận” mà giữ nguyên tên và fields: consumer cũ có thể phát email hoặc lập hóa đơn cho đơn chưa commit.

Khi semantic contract thay đổi đáng kể, cân nhắc:

- Event type mới, ví dụ `OrderAccepted` khác `OrderCreated`.
- Topic/subject mới hoặc explicit version có contract và adapter chuyển đổi.
- Giai đoạn dual publish/dual consume có deduplication rõ.
- Kiểm tra idempotency, ordering và cutover trước khi dừng version cũ.

## 10. PostgreSQL: expand–migrate–contract cho schema dùng chung

Database là **data contract** giữa application version và storage. Rolling deployment có thể đồng thời chạy application V1 và V2 với cùng PostgreSQL schema. Migration phá khóa cột V1 đang sử dụng sẽ gây lỗi dù code V2 đã pass mọi test của nó.

### 10.1. Ba pha an toàn

**Expand:** mở rộng schema theo cách mà application V1 vẫn hoạt động, ví dụ thêm cột nullable, thêm index, thêm bảng, hoặc cấu trúc mới bên cạnh cột cũ.

**Migrate:** triển khai V2 hỗ trợ cả format cũ và mới; backfill dữ liệu lịch sử; nếu cần, dual-write và kiểm tra đối chiếu trong giai đoạn chuyển tiếp.

**Contract:** chỉ xóa cột/đường code cũ sau khi đã xác nhận không còn application V1, batch job, trigger, report hoặc consumer nào phụ thuộc nó, và backfill đã hoàn tất.

~~~mermaid
flowchart LR
    A["Schema V1 + App V1"] --> B["Expand: thêm cột/feature tương thích"]
    B --> C["App V1 và V2 cùng tồn tại"]
    C --> D["Migrate/backfill + verify dữ liệu"]
    D --> E["Tắt đường đọc/ghi cũ sau cutover"]
    E --> F["Contract: xóa schema cũ"]
~~~

Ví dụ ban đầu:

~~~sql
CREATE TABLE orders (
    id VARCHAR(36) PRIMARY KEY,
    total_minor BIGINT NOT NULL
);
~~~

V2 muốn thêm correlation ID:

~~~sql
-- Giai đoạn expand: V1 vẫn INSERT hai cột cũ được.
ALTER TABLE orders
ADD COLUMN correlation_id VARCHAR(64);
~~~

Trong giai đoạn V1 và V2 cùng chạy, cột mới **nullable** vì code V1 không biết phải điền nó. Không nên thêm ngay:

~~~sql
-- Cẩn trọng: có thể phá INSERT của ứng dụng V1 và dữ liệu lịch sử.
ALTER TABLE orders
ADD COLUMN correlation_id VARCHAR(64) NOT NULL;
~~~

Nếu sau cùng correlation ID là bắt buộc, phải xác định giá trị hợp lệ cho row cũ, backfill, kiểm tra dữ liệu, bảo đảm tất cả writer còn sống đều cung cấp giá trị rồi mới áp constraint — và vẫn phải xét use case đọc/replay từ dữ liệu cũ.

### 10.2. Đổi tên cột là một tình huống khó hơn

Giả sử đổi `customer_id` thành `buyer_id`. Rename trực tiếp làm SQL của V1 vỡ. Chiến lược an toàn hơn:

1. Expand: thêm `buyer_id` cạnh `customer_id`.
2. V2 đọc tương thích dữ liệu cũ, hỗ trợ ghi cả hai cột trong một khoảng thời gian nếu cần.
3. Backfill `buyer_id` từ `customer_id` theo batch, kiểm tra nhất quán và hiệu năng.
4. Deploy toàn bộ reader/writer mới; giám sát mọi workload chưa nâng cấp.
5. Contract: bỏ đường cũ và drop `customer_id` ở migration riêng.

**Cẩn thận về dual-write:** code V1 vẫn có thể chỉ ghi `customer_id`, nên V2 phải tiếp tục fallback khi đọc row do V1 tạo. Nếu V2 ghi cả hai và V1 sửa một giá trị cũ, có thể xuất hiện divergence; cần quyết định source of truth, trigger hoặc chiến lược đồng bộ rõ.

### 10.3. Tương thích cấu trúc chưa đủ: transaction và constraint

Một migration thêm cột có thể pass SQL basic test nhưng:

- Một ORM V1 dùng native query `SELECT *` và mapping theo vị trí có thể vỡ.
- Một trigger thay đổi side effect hoặc default mới làm dữ liệu V1 ghi có nghĩa khác.
- Check constraint mới chặn lệnh INSERT cũ.
- Dữ liệu V2 đọc không đúng khi cột mới null.
- Backfill chạy cùng traffic tạo lock, timeout hoặc race.
- Event outbox ghi trong cùng transaction mang schema V2 mà consumer C1 chưa đọc được.

Vì vậy, test cần cả **DDL/DML khả thi** lẫn behavior application/transaction và message flow.

## 11. PostgreSQL Testcontainers: một contract test cho giai đoạn expand

Ví dụ dưới đây chạy PostgreSQL thật qua Testcontainers và thực hiện cả câu lệnh SQL theo giả định V1 lẫn V2 sau migration. Nó minh họa cách xác minh một **hợp đồng database có thể triển khai cuốn chiếu**, nhưng **không thay thế** việc chạy binary application V1/V2 thật.

Dependency cần có: JUnit Jupiter, AssertJ, PostgreSQL JDBC driver, Testcontainers PostgreSQL và JUnit Jupiter integration; Docker/container runtime phải sẵn sàng.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class OrdersSchemaCompatibilityIT {

    @Container
    static final PostgreSQLContainer<?> pg =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void expandedSchemaSupportsOldAndNewSql() throws Exception {
        try (var connection = DriverManager.getConnection(
                pg.getJdbcUrl(),
                pg.getUsername(),
                pg.getPassword());
             Statement sql = connection.createStatement()) {

            // Schema và writer V1 ban đầu.
            sql.execute("""
                CREATE TABLE orders (
                    id VARCHAR(36) PRIMARY KEY,
                    total_minor BIGINT NOT NULL
                )
                """);
            sql.execute("""
                INSERT INTO orders(id, total_minor)
                VALUES ('ord-v1', 1000)
                """);

            // Expand schema theo cách V1 vẫn sống được.
            sql.execute("""
                ALTER TABLE orders
                ADD COLUMN correlation_id VARCHAR(64)
                """);

            // Writer V1 vẫn ghi sau migration.
            sql.execute("""
                INSERT INTO orders(id, total_minor)
                VALUES ('ord-old', 2000)
                """);

            // Writer V2 dùng trường mới.
            sql.execute("""
                INSERT INTO orders(
                    id, total_minor, correlation_id
                )
                VALUES ('ord-new', 3000, 'req-new')
                """);

            // Reader V1 vẫn SELECT hai cột cũ.
            try (ResultSet rows = sql.executeQuery("""
                SELECT id, total_minor
                FROM orders
                ORDER BY id
                """)) {
                int count = 0;
                while (rows.next()) {
                    assertThat(rows.getLong("total_minor"))
                        .isPositive();
                    count++;
                }
                assertThat(count).isEqualTo(3);
            }

            // Reader V2 phải xử lý row do writer V1 tạo:
            // correlation_id vắng, được thể hiện bằng SQL NULL.
            try (ResultSet row = sql.executeQuery("""
                SELECT correlation_id
                FROM orders
                WHERE id = 'ord-old'
                """)) {
                assertThat(row.next()).isTrue();
                assertThat(row.getString("correlation_id")).isNull();
            }

            // Reader V2 nhận giá trị mới khi writer V2 cung cấp.
            try (ResultSet row = sql.executeQuery("""
                SELECT correlation_id
                FROM orders
                WHERE id = 'ord-new'
                """)) {
                assertThat(row.next()).isTrue();
                assertThat(row.getString("correlation_id"))
                    .isEqualTo("req-new");
            }
        }
    }
}
~~~

### Điều bài test đã chứng minh

- DDL mở rộng chạy trên PostgreSQL thực.
- Câu `INSERT` kiểu V1 vẫn hoạt động sau khi thêm cột nullable.
- Câu `INSERT` kiểu V2 ghi được correlation ID.
- Query V1 vẫn lấy được các trường cũ; query V2 có thể thấy `null` từ writer V1.
- Dữ liệu thử được cô lập trong một container class-scoped của Testcontainers.

### Điều bài test **chưa** chứng minh

- Hibernate/JPA hoặc R2DBC mapping của binary application V1/V2 thực.
- Giao dịch nhiều bảng `orders + outbox` có commit/rollback đúng.
- V1 code sử dụng `SELECT *`, ORM schema validation hoặc native SQL tùy biến còn hoạt động.
- Migration trong Flyway/Liquibase của dự án có chạy đúng thứ tự.
- Các migration lock/concurrency/backfill trên khối dữ liệu lớn có an toàn.
- Kafka consumer cũ đọc sự kiện V2.

Với phạm vi tích hợp đầy đủ hơn, tạo fixture theo schema V1, chạy migration phiên bản thật bằng Flyway/Liquibase trong PostgreSQL Testcontainers, rồi sử dụng application V1/V2 hoặc adapter persistence thực để thực hiện read/write. Cần giữ **mẫu dữ liệu lịch sử**, không chỉ tạo database mới từ schema V2.

## 12. Spring Boot và Spring TestContext trong compatibility tests

Một integration test Spring Boot có thể dùng `@SpringBootTest` và `@DynamicPropertySource` để truyền JDBC URL động của PostgreSQL Testcontainers:

~~~java
@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderApiCompatibilityIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    // Bài test thực tế cần:
    // - migration/fixture V1 được nạp đúng scope;
    // - TestRestTemplate/WebTestClient gửi request V1/V2;
    // - assert response, DB và outbox sau commit;
    // - cleanup theo ID hoặc bỏ DB test riêng.
}
~~~

Đây là **khung tích hợp**, chưa phải lớp test có thể chạy độc lập: cần import, Spring Boot application, schema/migration và các test method phù hợp. Với `RANDOM_PORT`, request HTTP chạy ở server thread/transaction riêng; `@Transactional` trên method JUnit **không tự rollback** dữ liệu server đã commit. Dùng cleanup theo request key hoặc tài nguyên mới để cô lập.

Trong lớp thực tế, kiểm tra:

1. Request body **phiên bản client V1** vẫn được controller/service mới chấp nhận.
2. Response V2 được **client adapter V1** giải mã được, không chỉ assert HTTP `200`.
3. Một row tạo trước migration vẫn được repository V2 đọc đúng.
4. Writer V1 (nếu vẫn còn pod cũ) có thể ghi qua schema đã expand.
5. Một operation lỗi rollback `orders` và `outbox_events` theo transaction thật.
6. Outbox payload sau commit tuân theo Kafka contract mà consumer cũ/mới cần hỗ trợ.

Đừng cố dùng một Spring context đã cache để thay đổi schema hoặc endpoint ngầm giữa các test class. Container lifecycle phải tương thích với Spring TestContext cache; nếu context sống lâu hơn container class-scoped đã dừng, lớp khác có thể giữ datasource URL lỗi thời. Cân nhắc `@DirtiesContext(AFTER_CLASS)` hoặc một container chung có vòng đời phù hợp.

## 13. Kiểm thử tương thích ở ranh giới HTTP, Kafka, DB và phụ thuộc ngoài

Một thay đổi thực tế có thể lan nhiều hợp đồng. Ví dụ bổ sung `correlationId` trong HTTP request, order row và Kafka event:

~~~mermaid
flowchart TD
    A["Client V1 hoặc V2"] --> B["Spring MVC API"]
    B --> C["OrderService + PostgreSQL"]
    C --> D["Outbox event writer"]
    D --> E["Kafka topic"]
    E --> F["Consumer V1 / Consumer V2"]
    F --> G["External HTTP API / data store"]
    H["Golden fixtures V1/V2"] --> I["Contract test matrix"]
    I -. "HTTP response/request" .-> B
    I -. "Schema và transaction" .-> C
    I -. "Event decode/replay" .-> F
    I -. "Side effect" .-> G
~~~

| Ranh giới | Test tối thiểu | Test tương tác thật khi cần |
| --- | --- | --- |
| HTTP request | V2 controller chấp nhận request V1, kiểm tra default/null | `MockMvc` hoặc HTTP client thật qua `RANDOM_PORT` |
| HTTP response | V1 client parse response V2 có field mới | Consumer-driven contract/client adapter test |
| PostgreSQL | V1 SQL sống được sau expand; V2 đọc row V1 | Testcontainers + migration thật + repository |
| Service transaction | Field optional không đổi invariants | Spring bean thật, rollback/commit sau HTTP |
| Outbox | Event viết đúng payload/version | DB thật, đọc committed outbox |
| Kafka | C1 đọc V2 và C2 đọc V1 | Testcontainers Kafka với serializer/consumer thật |
| HTTP outbound | Adapter mới còn phục vụ contract đối tác cũ | HTTP stub/WireMock kiểm tra body, header, status |
| Dữ liệu lịch sử | Event/row đã persist trước rollout còn đọc được | Snapshot/golden fixture và replay có kiểm soát |

**Quan trọng:** cùng một bộ test không nhất thiết khởi động mọi service. Hãy chia theo ranh giới, nhưng bảo đảm có ít nhất một số bài end-to-end/contract integration đại diện cho đường nghiệp vụ quan trọng để không bỏ trống tương tác giữa các lớp.

## 14. Tổ chức golden fixtures và ma trận phiên bản trong CI

### 14.1. Dữ liệu mẫu phải đại diện version thật

Một golden fixture nên chứa:

- Payload hoặc bytes thật do version producer tương ứng tạo.
- Tên event/API/subject, phiên bản schema, encoding và các header cần thiết.
- Trường hợp **happy path**, thiếu optional field, enum chưa biết, default, null và error path.
- Expected business result được xác định độc lập, không chép ngược kết quả thực.
- Thông tin provenance/version, không phải dữ liệu nhạy cảm từ production.

Nếu fixture là JSON text, format có thể dễ đọc; nếu là Protobuf/Avro binary, cần lưu bytes/schema thích hợp và tránh chuyển qua JSON rồi bỏ qua vấn đề wire format. Không dùng thông tin người dùng thật, secret hay bản ghi production chưa được xử lý bảo mật.

### 14.2. Ma trận hợp đồng cần chạy

~~~text
contract/
  events/
    order-created/
      v1.json    # Golden payload từ producer V1
      v2.json    # Golden payload từ producer V2
  http/
    orders/
      request-v1.json
      response-v1.json
      response-v2.json
~~~

Cây thư mục này chỉ là **mẫu thiết kế logical**, không yêu cầu tạo các file ngoài hai file được giao trong bài học này.

Một pipeline nên có bước:

1. Validate schema/protocol khi PR thay đổi contract.
2. Chạy reader V2 với fixture P1 (**backward**).
3. Chạy reader V1 với fixture P2 (**forward**) nếu còn consumer V1 cần hỗ trợ.
4. Chạy producer/serializer V2 tạo payload thực và so schema/behavior.
5. Chạy integration tests với PostgreSQL/Kafka Testcontainers trên các luồng quan trọng.
6. Kiểm tra side effect và idempotency, không chỉ parse.
7. Ghi kết quả ma trận và blocker version trước rollout.

### 14.3. Cẩn thận với bài test chỉ giữ DTO cũ trong source code mới

Một Java record `OrderCreatedV1` tự khai báo trong test suite mới có thể **không phản ánh** serializer/parser/validation của binary C1 thực từng được deploy. Để có độ tin cậy cao hơn:

- Chạy consumer V1 artifact trong pipeline compatibility khi khả thi, hoặc dùng consumer-driven contract từ phiên bản V1.
- Lưu contract test fixtures được tạo và phê duyệt từ P1/C1.
- Đặt giới hạn version hỗ trợ rõ (ví dụ N và N−1); không để những client cũ không còn tồn tại ngăn thay đổi vô thời hạn.
- Đối với hệ thống có replay dài hạn, mở rộng phạm vi tới toàn bộ event schema vẫn có trong topic/archive.

## 15. Rollout an toàn: không chỉ chọn ai deploy trước

Nếu V2 **chỉ backward-compatible**, tức C2 đọc P1 nhưng C1 không đọc P2, đường an toàn thường là **triển khai tất cả consumer cần thiết lên C2 trước**, sau đó mới bắt đầu phát P2. Tuy nhiên, vẫn phải xét consumer chưa quản lý, batch job hoặc client đối tác.

Nếu V2 **forward-compatible**, C1 có thể đọc P2 và rollout producer trước dễ hơn, nhưng vẫn phải xét dữ liệu cũ khi C2 đọc lịch sử.

Nếu cả hai chiều được hỗ trợ, độ linh hoạt lớn hơn nhưng vẫn cần kiểm soát business semantics.

| Trạng thái triển khai | Có thể xảy ra | Điều cần chứng minh |
| --- | --- | --- |
| Cũ hoàn toàn | P1 + C1 | Regression test |
| Consumer mới trước | P1 + C1/C2 | **Backward**, C2 xử lý event lịch sử |
| Producer mới trước | P1/P2 + C1 | **Forward**, C1 xử lý V2 |
| Rolling hỗn hợp | P1/P2 + C1/C2 | Full compatibility trong cửa sổ coexistence |
| Sau nâng cấp | P2 + C2 | Hành vi V2 đúng |
| Replay/DLQ từ quá khứ | P1 data + C2 | Backward theo retention/history |
| Rollback app sau migration | App V1 + expanded schema | Schema vẫn hỗ trợ V1 |

**Một migration đã chạy không phải lúc nào cũng rollback được** bằng cách chạy bản binary cũ. Nếu đã xóa cột, dữ liệu không tự quay về. Vì vậy, giai đoạn expand nên độc lập và tương thích V1; các thao tác drop/contract phải nằm sau cutover đủ an toàn.

### Tiêu chí rời giai đoạn migrate

- Không còn traffic/consumer hoặc scheduled job dùng field cũ theo phạm vi đo được.
- Data backfill đã đầy đủ, đối chiếu số liệu/constraint đạt.
- V2 xử lý row/event cũ còn trong retention.
- Consumer C1 không còn nằm trong phạm vi bắt buộc hỗ trợ trước khi thay đổi phá forward.
- Có phương án xử lý DLQ/replay và dữ liệu cũ trong archive.
- CI chạy pass các test compatibility và regression; giám sát production không báo spike deserialize/error.
- Đã đánh giá rollback thực tế của application lẫn schema.

## 16. Schema evolution và security/data validation

Compatibility không đồng nghĩa “chấp nhận mọi thứ để không lỗi”:

### 16.1. Unknown input fields

Nếu server bỏ qua mọi unknown request field, client gửi nhầm `disocuntCode` thay vì `discountCode` vẫn nhận HTTP `201` nhưng không áp mã giảm giá. Trong một API công khai, schema validation chặt hoặc version rõ có thể là lựa chọn đúng. Với Kafka consumer, bỏ qua unknown field thường hữu ích hơn vì producer/consumer không nâng cấp cùng lúc. Chính sách phải phân biệt **trusted internal events** và **untrusted external input**.

### 16.2. Missing, null, empty và default

Bốn trạng thái này không luôn tương đương:

| Trạng thái | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| Missing | Không có khóa `correlationId` | Reader mới dùng fallback gì? |
| Explicit null | `"correlationId": null` | Có cho phép hay cần báo validation? |
| Empty | `"correlationId": ""` | Có được xem là thiếu không? |
| Default | `"correlationId": "unknown"` | Có làm sai analytics hoặc trùng ID không? |

Một default tiện lợi về mặt parser có thể phá invariant nghiệp vụ. Ví dụ mặc định `totalMinor=0` khi field thiếu khiến consumer ghi giao dịch sai; thay vào đó hãy fail validation và đưa record vào đường lỗi có chủ đích.

### 16.3. Unknown enum và phép xử lý an toàn

Khi `OrderStatus` xuất hiện một giá trị mới, không phải mọi consumer cũ đều có cách diễn giải hợp lệ. Có thể dùng giá trị `UNKNOWN` để giữ khả năng deserialize, nhưng consumer cần quyết định: hiển thị thông tin tổng quát, bỏ qua event, retry/DLQ hay chặn side effect. **Không** tự biến `UNKNOWN` thành `PAID` hoặc `DELIVERED`.

### 16.4. Không phá dữ liệu bảo mật khi thêm trường

Một field mới có thể chứa PII, token hoặc dữ liệu nhạy cảm. Tương thích schema không quyết định quyền truy cập. Cần đánh giá:

- Có nên serialize trường mới vào event broadcast cho tất cả consumer không?
- Những service cũ có log nguyên payload không?
- Data retention và quyền xóa dữ liệu có thay đổi không?
- Header tracing có thể bị giả mạo để trộn log hay không?
- Một HTTP request field mới có mở đường mass assignment vào entity không?

Các yêu cầu này cần test bảo mật và review riêng bên cạnh compatibility tests.

## 17. Lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Sai lầm gốc | Khắc phục |
| --- | --- | --- |
| C2 fail khi replay record V1 | Field mới bị coi là required | Đặt default/fallback đúng, test P1 → C2 |
| C1 fail khi nhận event V2 | Unknown fields/enum bị reject | Test P2 → C1, chọn tolerance hoặc version event |
| JSON parse được nhưng số tiền sai | Đổi unit/semantics mà giữ type | Contract invariant và expected amount độc lập |
| Mobile app cũ fail khi server thêm field | Response consumer strict | Test V1 client adapter với response V2 |
| Server mới reject request client cũ | Field mới bắt buộc | Make optional/default hoặc version API |
| Deploy migration trước làm app V1 lỗi SQL | Rename/drop cột quá sớm | Expand trước, migrate, contract sau |
| Old code `INSERT` fail | Cột mới `NOT NULL` không có default phù hợp | Nullable trong giai đoạn coexistence |
| Consumer mới skip event lịch sử | Test chỉ consume từ latest offset | Golden V1 event + replay test |
| Registry báo FULL nhưng nghiệp vụ sai | Chỉ kiểm tra structural rules | Integration tests xác minh side effect |
| Test dùng DTO V1 tự tạo không sát binary cũ | Mô phỏng thiếu config thực | Artifact/contract fixture từ version thật |
| Test kết quả phụ thuộc thứ tự | DB/topic dùng chung, không cleanup | Request/event ID riêng và Testcontainers |
| SQL pass nhưng app JPA fail | ORM mapping/native query khác giả định | Chạy repository/app artifact thật |
| Rollback app sau DB migration không được | Schema đã contract/drop | Giữ expand compatible đủ lâu |
| Chỉ assert HTTP 200 | Bỏ qua output DB/Kafka | Test invariants và forbidden side effects |

## 18. Bài tập: đánh giá thay đổi OrderCreated V3

Một team đề xuất thay đổi `OrderCreated` từ V2 sang V3:

- Thêm `couponCode` tùy chọn.
- Đổi `totalMinor` thành số thập phân dạng chuỗi `totalAmount`, không giữ field cũ.
- Thêm trạng thái `PARTIALLY_FULFILLED`.
- Bổ sung cột `orders.coupon_code` nhưng muốn đặt `NOT NULL` ngay.
- Producer V3 sẽ deploy trước các consumer cũ.
- Trong Kafka còn các event V1/V2; nhóm vận hành có thể replay một năm dữ liệu.

**Yêu cầu:**

1. Với mỗi thay đổi, phân loại rủi ro backward/forward và semantic compatibility.
2. Đề xuất contract V3 có thể triển khai cuốn chiếu mà không làm C1/C2 đọc sai.
3. Chọn thứ tự rollout producer/consumer; giải thích khi nào producer-first được chấp nhận.
4. Đề xuất migration PostgreSQL theo `expand → migrate → contract`.
5. Thiết kế ít nhất bốn test: JSON schema, consumer cũ đọc event mới, consumer mới đọc event cũ và DB SQL/version coexistence.
6. Thêm kiểm thử Kafka broker thật cho replay/idempotency và HTTP adapter nếu consumer gọi dependency ngoài.
7. Nêu tiêu chí được phép xóa `totalMinor` và áp constraint mới trên `coupon_code`.

### Đáp án gợi ý

| Thay đổi | Đánh giá | Hướng xử lý |
| --- | --- | --- |
| Thêm `couponCode` optional | Có cơ hội tương thích nếu consumer cũ tolerant | Test cả P2→C1 và P1→C2, kiểm tra null/default |
| Bỏ `totalMinor`, thay bằng chuỗi | **Breaking** với consumer cần field cũ | Giữ field cũ một giai đoạn hoặc đổi event type/version rõ |
| Thêm enum value | C1 có thể không xử lý | Unknown-value policy hoặc sự kiện/contract version riêng |
| `coupon_code NOT NULL` ngay | Phá writer V1/V2 không ghi cột | Thêm nullable trước; backfill và xác nhận writer mới trước constraint |
| Producer V3 trước consumer | Nguy hiểm nếu thiếu forward compatibility | Nâng consumer trước, hoặc giữ P3 output tương thích trong giai đoạn chuyển tiếp |
| Replay V1/V2 | C3 phải backward với dữ liệu lịch sử | Golden fixtures, Kafka replay và invariant tests |

Nếu muốn xóa `totalMinor`, phải biết tất cả consumer cần field đó đã ngừng dùng hoặc chuyển sang contract mới; dữ liệu lịch sử và replay pipeline vẫn cần adapter phù hợp. Với `coupon_code`, “mã giảm giá không có” là trạng thái nghiệp vụ hợp lệ trong nhiều hệ thống, nên có thể **không nên bao giờ** áp `NOT NULL` nếu mô hình domain cho phép order không có coupon.

## 19. Checklist trước khi phát hành contract mới

- [ ] Đã ghi rõ producer, consumer và phạm vi phiên bản còn được hỗ trợ.
- [ ] Backward test thực sự kiểm tra **C2 đọc dữ liệu P1**.
- [ ] Forward test thực sự kiểm tra **C1 đọc dữ liệu P2**.
- [ ] Dữ liệu lịch sử, DLQ và replay được xét theo retention.
- [ ] Không đánh đồng JSON parse thành công với nghiệp vụ đúng.
- [ ] Additive fields có optional/default behavior được kiểm chứng.
- [ ] Đã đánh giá missing/null/empty/default và unknown enum.
- [ ] Không đổi unit, ý nghĩa hoặc idempotency của field cũ mà không version contract.
- [ ] HTTP request và response được đánh giá riêng theo chiều producer/consumer.
- [ ] Kafka test bao phủ serializer, schema version, topic, headers và consumer behavior.
- [ ] PostgreSQL migration hỗ trợ giai đoạn hai application version cùng chạy.
- [ ] Expand/backfill/contract chia thành các bước có thể kiểm tra và có tiêu chí cutover.
- [ ] Dữ liệu thử có version rõ, lấy từ artifact/serializer cũ khi có thể.
- [ ] JUnit contract tests chạy cả hai chiều; không chỉ dùng DTO giả định thiếu config.
- [ ] Spring TestContext/Testcontainers được dùng đúng ranh giới để kiểm tra DB/API/message thật.
- [ ] Có assertion trên side effect, rollback, deduplication và dữ liệu đầu ra.
- [ ] Fixture, topic, consumer group và request key được cô lập trong CI.
- [ ] Lỗi tương thích xuất hiện trước rollout, không chỉ sau khi prod deploy.
- [ ] Không đánh đổi validation/security hoặc để lộ dữ liệu mới chỉ vì muốn tolerant reader.
- [ ] Có kế hoạch rollback ứng dụng và giới hạn rollback của schema/database migration.

**Kết luận:** **backward compatibility** là consumer mới đọc được dữ liệu producer cũ; **forward compatibility** là consumer cũ đọc được dữ liệu producer mới. Với hệ thống tích hợp, những khái niệm này phải được kiểm chứng trên **cặp phiên bản thực tế** và trên **hành vi nghiệp vụ**, không chỉ trên tên field. Sử dụng golden fixtures, JUnit contract tests, PostgreSQL/Kafka Testcontainers và rollout `expand–migrate–contract` giúp phát hiện sớm việc thay đổi API, event hoặc database làm hỏng thành phần chưa nâng cấp hay dữ liệu lịch sử trong CI.
