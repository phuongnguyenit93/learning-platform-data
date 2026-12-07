# Kiểm tra hợp đồng kiểu, schema và cổng kết nối

Một dataflow graph chỉ thực thi đúng khi dữ liệu đi qua từng cổng có đúng hình dạng và ý nghĩa mà operator kế tiếp mong đợi. Hai node có thể nối được về mặt kỹ thuật nhưng vẫn sai về nghiệp vụ: producer gửi `amount` theo đơn vị đồng trong khi consumer hiểu là đơn vị nghìn đồng; source phát timestamp theo processing time nhưng window downstream lại giả định event time; hoặc producer thêm enum value mới khiến consumer cũ không xử lý được.

Vì vậy, kiểm thử dataflow cần xác minh nhiều lớp hợp đồng:

- **Type contract:** kiểu dữ liệu đầu vào/đầu ra mà compiler hoặc runtime có thể kiểm tra.
- **Schema contract:** tên field, kiểu field, required/optional, nullability, default, enum và version.
- **Port contract:** điều kiện để output port của producer nối hợp lệ với input port của consumer.
- **Connector contract:** cách source/sink serialize, deserialize, acknowledge, retry, partition, ordering và quản lý thời gian.
- **Semantic contract:** đơn vị đo, key, timezone, timestamp, null/error semantics và các invariant nghiệp vụ.

Bài này thuộc chương **Kiểm thử** của module `DATAFLOW_PROGRAMMING`. Chúng ta sẽ thiết kế các hợp đồng đó, kiểm tra tính tương thích trước khi chạy graph, kiểm tra dữ liệu tại boundary, và xây dựng contract test, schema test, property test cùng integration test để phát hiện lỗi kết nối sớm.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt type, schema, port, connector và semantic contract.
2. Xác định điều kiện tương thích giữa output port và input port.
3. Kiểm tra schema version, required/optional field, nullability, default và enum.
4. Đánh giá backward/forward compatibility khi schema tiến hóa.
5. Kiểm tra serialization/deserialization và round-trip ở connector boundary.
6. Xác minh key, partition, timestamp, unit, ordering, delivery và error semantics.
7. Thiết kế static graph validation và runtime validation.
8. Viết contract, negative, property-based và end-to-end tests cho graph.

## 1. Vì sao hợp đồng kiểu và schema quan trọng?

Xét graph nhận event đơn hàng, chuyển đổi rồi ghi vào read model:

```mermaid
flowchart LR
    S["Order source"] --> P["Input port: OrderCreated"]
    P --> V["Validate schema and semantics"]
    V --> T["Transform order"]
    T --> Q["Output port: OrderView"]
    Q --> K["Read-model sink"]
```

Nếu source phát `OrderCreated` thiếu `orderId`, transformer không thể tạo key ổn định. Nếu sink yêu cầu `OrderViewV2` nhưng producer chỉ phát `OrderViewV1`, graph có thể lỗi khi deserialize hoặc âm thầm bỏ field. Nếu `amount` là `double`, hai bên có thể compile nhưng vẫn diễn giải khác đơn vị hoặc rounding.

Một hợp đồng tốt trả lời:

- Dữ liệu có cấu trúc nào và phiên bản nào?
- Field nào bắt buộc, field nào có thể vắng mặt hoặc null?
- Giá trị nào hợp lệ theo miền nghiệp vụ?
- Producer có thể phát schema/version nào?
- Consumer đọc được schema/version nào?
- Hai port có tương thích về type, schema, key, time và error semantics không?
- Connector có bảo toàn dữ liệu qua serialization và transport không?

### Type safety không đồng nghĩa semantic safety

Compiler có thể xác nhận `long` nối với `long`, nhưng không thể tự biết hai giá trị có cùng đơn vị. Ví dụ `durationMillis` và `amountMinorUnits` đều có thể là `long`; nối nhầm vẫn compile.

Dùng domain type/record để biểu diễn ý nghĩa:

```java
record DurationMillis(long value) {}
record MoneyMinor(long value, String currency) {}
record OrderId(String value) {}
```

Kiểu riêng giúp API khó dùng sai hơn và làm hợp đồng dễ đọc. Tuy nhiên, vẫn cần validate miền giá trị như duration không âm, currency hợp lệ và ID không rỗng.

## 2. Type contract và port contract

### Type contract

Type contract xác định kiểu compile-time mà một stage nhận và trả. Với function dataflow đơn giản:

```java
Function<OrderCreated, OrderView> transform = this::toView;
Predicate<OrderCreated> accepted = this::isValid;
```

Compiler có thể kiểm tra `transform` nhận `OrderCreated` và trả `OrderView`. Nếu ghép một `Function<Customer, Invoice>` vào vị trí cần `Function<OrderCreated, OrderView>`, lỗi kiểu được phát hiện khi compile.

Generic type giúp kiểm tra cấu trúc ở compile-time, nhưng Java type erasure làm một số thông tin generic không còn sẵn ở runtime. Ví dụ `List<Order>` và `List<Customer>` đều có runtime class là `List.class`; nếu graph được cấu hình động, chỉ truyền `Class<?>` là chưa đủ để kiểm tra kiểu phần tử bên trong collection.

### Port contract

Một port là điểm vào hoặc điểm ra của operator. Hợp đồng port thường cần nhiều hơn một Java class:

| Thành phần | Nội dung cần mô tả |
| --- | --- |
| Payload type | Java type hoặc logical type của record. |
| Schema identity | Schema ID/name và version. |
| Nullability | Port có chấp nhận null hoặc field nullable không? |
| Cardinality | Một input, nhiều input, một output hay nhiều output? |
| Key/partition | Key expression và partitioning strategy. |
| Time semantics | Event time, processing time, timezone, watermark contract. |
| Delivery | At-most-once, at-least-once hoặc guarantee cụ thể của connector. |
| Error channel | Exception, side output, dead-letter hoặc fail graph. |
| Flow control | Demand, buffer capacity, batch size và concurrency. |

Hai port chỉ tương thích khi mọi điều kiện bắt buộc của consumer được producer đáp ứng. Type assignability là một điều kiện, không phải toàn bộ kết luận.

### Điều kiện nối port

Một graph validator có thể kiểm tra theo thứ tự:

1. Output type của producer có thể được consumer input type chấp nhận không?
2. Schema writer có tương thích với schema reader theo policy của hệ thống không?
3. Producer có thể phát null/field vắng mặt mà consumer không chấp nhận không?
4. Key và partitioning có đáp ứng yêu cầu của keyed state/join không?
5. Timestamp, timezone, event-time domain và watermark có tương thích không?
6. Serialization format/codec có được hai connector hỗ trợ không?
7. Delivery, ordering, retry và error semantics có đáp ứng yêu cầu downstream không?
8. Cardinality/topology của port có đúng số nhánh hoặc số input cần thiết không?

```mermaid
flowchart TD
    O["Producer output port"] --> T{"Type compatible?"}
    T -->|"No"| E1["Reject graph"]
    T -->|"Yes"| S{"Schema compatible?"}
    S -->|"No"| E2["Reject or require adapter"]
    S -->|"Yes"| M{"Semantic and connector contracts match?"}
    M -->|"No"| E3["Require mapping/configuration"]
    M -->|"Yes"| C["Connection accepted"]
```

### Compile-time và runtime validation

Nếu graph được khai báo bằng Java generic types và wiring tĩnh, compiler có thể phát hiện nhiều lỗi type. Nếu graph được nạp từ YAML/JSON, plugin hoặc schema registry khi ứng dụng chạy, validator phải kiểm tra lại metadata ở runtime.

Không nên dựa vào unchecked cast để ép hai port không tương thích thành cùng type. Nếu cần chuyển đổi, khai báo adapter/mapper có input/output schema rõ ràng và test adapter như một operator độc lập.

## 3. Schema contract: cấu trúc và quy tắc dữ liệu

Schema mô tả cách biểu diễn record và những constraint mà producer/consumer cùng hiểu. Một schema tốt xác định ít nhất:

- Tên schema, namespace hoặc subject và version.
- Tên field ổn định, kiểu dữ liệu và nullability.
- Required/optional, default value và cách biểu diễn field vắng mặt.
- Enum symbols và hành vi khi gặp giá trị chưa biết.
- Logical types như timestamp, decimal, UUID hoặc duration.
- Constraint có thể kiểm tra như min/max, pattern, range và format.
- Quy tắc unknown fields và metadata mở rộng.


Ví dụ JSON Schema rút gọn:

```json
{
  "type": "object",
  "properties": {
    "eventId": { "type": "string", "minLength": 1 },
    "orderId": { "type": "string", "minLength": 1 },
    "sequence": { "type": "integer", "minimum": 0 },
    "amountMinor": { "type": "integer", "minimum": 0 },
    "currency": { "type": "string", "pattern": "^[A-Z]{3}$" },
    "occurredAt": { "type": "string", "format": "date-time" }
  },
  "required": ["eventId", "orderId", "sequence", "amountMinor", "currency", "occurredAt"],
  "additionalProperties": false
}
```

Ở đây `amountMinor` lưu số tiền theo đơn vị nhỏ nhất của currency bằng integer, tránh dùng floating-point cho tiền. `currency` có pattern định dạng ba chữ cái; nếu cần chỉ chấp nhận một tập currency nhất định, schema có thể dùng `enum` hoặc business validation.

Lưu ý JSON Schema `format` có thể chỉ là annotation nếu validator không bật format assertion. Test cần cấu hình validator để kiểm tra `date-time` thực sự, hoặc bổ sung parse/validation ở application boundary.

### Optional khác nullable

Hai khái niệm thường bị nhầm:

- **Optional/absent:** field không xuất hiện trong payload.
- **Nullable:** field xuất hiện nhưng giá trị có thể là `null`.

Trong JSON Schema, field không nằm trong `required` có thể vắng mặt; muốn chấp nhận null, type phải cho phép `null`, ví dụ `{"type": ["string", "null"]}`. Một field có thể optional nhưng non-nullable khi xuất hiện, hoặc required và nullable. Cần test cả bốn tình huống.

### Default value cần semantics rõ

Default có thể được áp dụng khi deserialize field vắng mặt, tùy format/serializer. Không được mặc định rằng field vắng mặt và field null đều nhận cùng default. Hãy kiểm tra serializer thực tế và viết test riêng cho absent/null/default.

### Unknown fields

`additionalProperties: false` giúp phát hiện payload có field ngoài schema, nhưng có thể làm rollout producer mới và consumer cũ khó tương thích. Cho phép unknown field có thể hỗ trợ mở rộng additive, nhưng consumer vẫn phải quyết định có bỏ qua hay lưu lại metadata. Chính sách này cần thống nhất giữa schema validator và serializer.

## 4. Schema evolution và compatibility

Schema thay đổi theo thời gian. Một producer mới có thể phát version mới trong khi consumer cũ vẫn đang chạy; do đó, kiểm tra schema không chỉ là so sánh hai file schema có giống nhau hay không.

### Ba hướng tương thích thường gặp

| Compatibility | Câu hỏi | Tình huống triển khai |
| --- | --- | --- |
| **Backward** | Reader dùng schema mới có đọc được dữ liệu được ghi theo schema cũ không? | Deploy consumer mới đọc dữ liệu cũ còn trong topic. |
| **Forward** | Reader cũ có đọc được dữ liệu do schema mới ghi không? | Deploy producer mới trong khi consumer cũ chưa nâng cấp. |
| **Full** | Hai hướng trên đều được bảo đảm theo policy. | Producer/consumer được nâng cấp độc lập trong rolling deployment. |

Ý nghĩa chính xác phụ thuộc format (Avro, Protobuf, JSON Schema), schema registry và cấu hình compatibility. Không nên suy ra chỉ từ tên policy; cần test bằng đúng serializer/deserializer và phiên bản schema thực tế.

### Các thay đổi và rủi ro

| Thay đổi | Rủi ro | Cách tiếp cận an toàn thường dùng |
| --- | --- | --- |
| Thêm field optional | Consumer cũ có thể từ chối unknown field nếu strict | Cho phép/ignore unknown field hoặc rollout theo policy đã kiểm chứng. |
| Thêm field required | Consumer cũ không gửi field; reader mới có thể không đọc được record cũ | Thêm optional/default trước, rồi mới yêu cầu sau khi producer đã nâng cấp. |
| Xóa field | Consumer cũ vẫn có thể cần field; dữ liệu lịch sử còn field | Ngừng sử dụng trước, chờ hết retention/consumer cũ rồi mới xóa. |
| Đổi tên field | Thường tương đương xóa + thêm; mapping cũ có thể mất | Duy trì alias/dual-read hoặc adapter trong giai đoạn chuyển đổi. |
| Đổi type hẹp sang rộng | Có thể an toàn ở một số format nhưng không phải mọi consumer | Kiểm tra promotion rule của format và runtime target type. |
| Đổi type rộng sang hẹp | Có nguy cơ overflow/truncation hoặc deserialize failure | Không thực hiện nếu chưa chứng minh miền giá trị và migration. |
| Thêm enum symbol | Consumer cũ có thể gặp symbol chưa biết | Có unknown/default handling hoặc rollout consumer trước producer. |
| Thay đổi meaning/unit | Schema có thể vẫn validate nhưng business result sai | Dùng field/type mới hoặc version mới; không đổi nghĩa âm thầm. |

### Quy tắc rollout

Một quy trình phổ biến:

1. Nâng cấp consumer để chấp nhận schema cũ và mới (dual-read).
2. Nâng cấp producer để phát schema mới hoặc dual-write trong thời gian chuyển tiếp.
3. Theo dõi tỷ lệ record theo version và lỗi deserialize/validation.
4. Chờ consumer cũ và dữ liệu cũ hết vòng đời theo retention policy.
5. Loại bỏ compatibility code sau khi xác minh không còn reader/writer cũ.

Với thay đổi không tương thích, dùng versioned topic/port hoặc adapter/upcaster. Không đổi nghĩa của một field mà vẫn giữ nguyên tên/version vì consumer có thể parse thành công nhưng diễn giải sai.

## 5. Connector contract ở source và sink

Connector là ranh giới giữa graph và hệ thống bên ngoài như Kafka, database, HTTP API, file hoặc object storage. Type/schema validation cần đi cùng kiểm tra giao thức của connector.

### Source contract

Source contract nên mô tả:

- Record format và schema/version được deserialize.
- Hành vi khi payload sai định dạng, thiếu field hoặc schema không tương thích.
- Event ID, key, partition và offset/sequence.
- Timestamp nào được dùng: event time hay ingestion/processing time.
- Delivery semantics và thời điểm acknowledgement/offset commit.
- Retry, poison record, dead-letter và replay.
- Cách source phản ứng khi downstream backpressure hoặc graph bị cancel.

### Sink contract

Sink contract nên mô tả:

- Schema/version và serialization format được chấp nhận.
- Key/partition hoặc unique constraint dùng để ghi dữ liệu.
- Commit/ack được xác định ở thời điểm nào.
- Ghi idempotent hay có thể tạo duplicate khi retry.
- Batch size, transaction boundary và ordering guarantee.
- Timeout, retryable/permanent error và dead-letter policy.
- Cách xử lý partial batch failure và kết quả commit không xác định.

### Acknowledgement không đồng nghĩa với processing success

Một connector có thể acknowledge khi record đã vào buffer, khi đã gửi tới broker, khi broker xác nhận, hoặc khi sink transaction đã commit. Các thời điểm này có guarantee khác nhau. Hợp đồng cần ghi rõ ack đại diện cho điều gì để tránh commit source offset quá sớm.

Ví dụ, nếu source commit offset ngay sau khi enqueue vào một queue in-memory rồi process crash trước khi sink ghi xong, record có thể bị mất. Nếu source chỉ commit sau khi sink commit, replay có thể xảy ra khi sink đã ghi nhưng acknowledgement bị mất; sink cần idempotency để tránh duplicate effect.

### Connector compatibility matrix

| Source/producer | Sink/consumer | Cần kiểm tra |
| --- | --- | --- |
| JSON source | JSON sink | Field mapping, null, number precision, date/time format. |
| Avro source | Java record operator | Schema resolution, logical type, enum evolution. |
| Kafka source | Database sink | Key/offset, transaction/ack boundary, idempotent upsert. |
| HTTP source | Reactive processor | Request cancellation, response schema, timeout và demand. |
| File source | Object storage sink | Encoding, delimiter, partial file, atomic rename/commit. |

## 6. Semantic contract: ý nghĩa vượt ra ngoài schema

Hai record có cùng Java class và cùng schema vẫn có thể không tương thích về semantics. Các quy tắc sau cần được viết thành contract và test.

### Key và partition

- Producer và consumer phải hiểu cùng key expression.
- Key null hoặc key thay đổi có thể làm record chuyển partition, ảnh hưởng ordering và keyed state.
- Repartition có thể đổi thứ tự tương đối giữa các partition; chỉ cam kết ordering trong phạm vi đã xác định.
- Join cần xác định key normalization, equality và hành vi khi một phía không có match.

### Time semantics

- Xác định timestamp là event time, ingestion time hay processing time.
- Xác định đơn vị epoch (seconds/milliseconds/microseconds), timezone và precision.
- Xác định timestamp null/invalid, event quá muộn và watermark policy.
- Kiểm tra window boundary, daylight saving/timezone conversion và clock skew nếu có.

### Units và numeric semantics

- Tiền tệ phải mang currency và unit (minor unit/major unit); tránh dùng floating-point cho amount cần chính xác.
- Duration cần ghi rõ millis/seconds/nanos.
- Kiểm tra overflow, rounding mode, scale của decimal và precision khi serialize.
- Không chỉ dựa vào tên field như `amount`, `time` hoặc `value` để suy ra đơn vị.

### Null, missing và error semantics

- Phân biệt null, absent, empty string, empty collection và zero.
- Xác định record sai schema bị reject, route sang side output hay fail toàn graph.
- Error envelope cần giữ event ID, stage, error code, retryability và correlation ID.
- Consumer cần biết fallback/default có phải business value thật hay không.

### Delivery, ordering và idempotency

- Xác định at-most-once, at-least-once hoặc exactly-once effect trong phạm vi cụ thể.
- Xác định ordering global, per-partition, per-key hoặc unordered.
- Retry có thể làm record xuất hiện lại; event ID và sink idempotency phải phù hợp.
- Không suy ra exactly-once chỉ từ schema compatibility hoặc connector type.

## 7. Static graph validation trước khi chạy

Graph validator kiểm tra cấu trúc và hợp đồng trước khi scheduler bắt đầu thực thi. Đây là nơi phù hợp để từ chối cấu hình sai sớm, với lỗi chỉ rõ producer port, consumer port và điều kiện không tương thích.

### Các bước kiểm tra

1. **Resolve node/port:** mọi node và port ID trong graph đều tồn tại.
2. **Check cardinality:** input bắt buộc có đủ connection; output có đúng số subscriber theo policy.
3. **Check type:** output type assignable tới input type.
4. **Check schema:** writer schema tương thích reader schema theo direction và registry policy.
5. **Check nullability:** producer không phát null nếu consumer không chấp nhận.
6. **Check semantics:** key, partition, timestamp, unit, ordering và delivery đáp ứng yêu cầu.
7. **Check codec:** serializer/deserializer và logical type được hỗ trợ ở cả hai đầu.
8. **Check capabilities:** connector có hỗ trợ transaction, replay, cancellation, backpressure hoặc batch semantics mà graph yêu cầu không.
9. **Check topology:** cycle chỉ được phép khi runtime hỗ trợ feedback loop và có điều kiện tiến triển; không được để cycle vô tình gây deadlock.
10. **Emit diagnostics:** báo lỗi có node ID, port name, schema/version và cách khắc phục.

### Diagnostic tốt

Thông báo `type mismatch` quá chung chung. Nên báo cụ thể:

```text
Connection rejected:
  producer: order-source.output
  writer type: OrderCreatedV1
  writer schema: order-created-v1
  consumer: invoice-builder.input
  reader type: InvoiceRequested
  reason: payload types are not assignable
  suggestion: add an OrderCreatedV1 -> InvoiceRequested adapter
```

Nếu schema tương thích nhưng semantic contract không khớp, diagnostic nên nêu rõ field và domain: ví dụ `amountMinor` là integer VND nhưng consumer yêu cầu `MoneyMinor<USD>`; hoặc producer phát processing timestamp còn window yêu cầu event timestamp.

## 8. Java 17: biểu diễn và kiểm tra port contract

Ví dụ sau mô tả port có payload type, schema ID và nullability. Generic type giúp phát hiện mismatch khi wiring tĩnh; validator động kiểm tra metadata khi graph được cấu hình từ file hoặc registry.

```java
import java.util.Objects;

public class PortContractDemo {
    record Port<T>(String name, Class<T> payloadType,
                   String schemaId, boolean nullable) {
        Port {
            Objects.requireNonNull(name);
            Objects.requireNonNull(payloadType);
            Objects.requireNonNull(schemaId);
        }
    }

    static <T> void connect(Port<? extends T> output, Port<T> input) {
        validateDynamic(output, input);
    }

    static void validateDynamic(Port<?> output, Port<?> input) {
        if (!input.payloadType().isAssignableFrom(output.payloadType())) {
            throw new IllegalArgumentException("incompatible payload types: "
                    + output.payloadType().getName() + " -> "
                    + input.payloadType().getName());
        }
        if (output.nullable() && !input.nullable()) {
            throw new IllegalArgumentException("nullable output connected to non-null input");
        }
        if (!schemaCompatible(output.schemaId(), input.schemaId())) {
            throw new IllegalArgumentException("incompatible schema: "
                    + output.schemaId() + " -> " + input.schemaId());
        }
    }

    static boolean schemaCompatible(String writer, String reader) {
        return writer.equals(reader)
                || (writer.equals("order-created-v1")
                    && reader.equals("order-created-v2"));
    }

    public static void main(String[] args) {
        Port<OrderCreated> output = new Port<>(
                "orders", OrderCreated.class, "order-created-v1", false);
        Port<OrderCreated> input = new Port<>(
                "invoice-input", OrderCreated.class, "order-created-v2", false);

        connect(output, input);

        Port<Integer> wrongInput = new Port<>(
                "wrong-input", Integer.class, "integer-v1", false);
        try {
            validateDynamic(output, wrongInput);
        } catch (IllegalArgumentException expected) {
            System.out.println(expected.getMessage());
        }
    }

    record OrderCreated(String orderId, long amountMinor) {}
}
```

`schemaCompatible` trong ví dụ là policy minh họa cho một cặp version cụ thể, không phải thuật toán tổng quát. Hai port dùng cùng domain type `OrderCreated` vì codec/upcaster đã chuẩn hóa schema V1 và V2 về một kiểu nội bộ trước khi vào graph. Nếu consumer dùng domain type khác, cần adapter có contract riêng. Production validator cần gọi schema registry/format-specific resolver hoặc adapter đã được version hóa. `Class<T>` cũng không mô tả generic type lồng nhau; nếu port mang `List<OrderCreated>` hay `Map<String, Money>`, cần `Type`, `TypeToken`, schema ID hoặc descriptor riêng.

### Kiểm tra generic ở compile-time

Với hai port có type cụ thể, `connect(Port<? extends T>, Port<T>)` cho phép output có kiểu con của kiểu input, nhưng vẫn từ chối các kiểu không liên quan như `Port<OrderCreated>` nối với `Port<Integer>`. Nếu graph được nạp động qua raw type, reflection hoặc plugin registry, cần runtime validation như `validateDynamic` và không được bỏ qua unchecked warning.

## 9. Serialization và deserialization contract

Một graph có thể type-safe bên trong JVM nhưng nhận dữ liệu từ bytes bên ngoài. Serialization boundary cần test cả encode lẫn decode vì lỗi có thể xuất hiện do field name, enum mapping, number precision, charset, timestamp format hoặc schema version.

### Round-trip test

Với payload mà format hỗ trợ round-trip lossless, kiểm tra:

```java
interface Codec<T> {
    byte[] encode(T value) throws IOException;
    T decode(byte[] bytes) throws IOException;
}

OrderCreated original = new OrderCreated("O-100", 250_000L);
byte[] bytes = codec.encode(original);
OrderCreated decoded = codec.decode(bytes);

assertEquals(original, decoded);
```

Round-trip equality cần được định nghĩa theo semantics. Với timestamp có precision thấp hơn ở wire format, so sánh có thể phải normalize precision; với map không đảm bảo iteration order, so sánh theo key/value thay vì byte-for-byte.

### Golden payload và compatibility fixture

Lưu một số payload đại diện theo từng schema version để test:

- Payload hợp lệ nhỏ nhất và payload đầy đủ field.
- Field optional vắng mặt, field nullable bằng null và default được áp dụng.
- Enum symbol cũ và symbol mới.
- Timestamp có timezone/offset và timestamp ở boundary.
- Số tiền lớn, số âm bị cấm, decimal scale và overflow boundary.
- Payload từ version cũ cần được reader hiện tại giải mã.

Golden fixture phải có provenance/schema version rõ ràng; khi cập nhật schema, không được sửa fixture cũ để làm test pass nếu mục đích là bảo vệ backward compatibility.

### Kiểm tra dữ liệu không hợp lệ

Test deserialize cần xác minh lỗi có thể chẩn đoán: schema ID/version, field/path, error category và event ID nếu có. Không log toàn bộ payload chứa secret hoặc dữ liệu nhạy cảm chỉ để hỗ trợ debugging.

## 10. Runtime validation tại boundary

Static validation phát hiện lỗi graph trước khi chạy; runtime validation bảo vệ khi dữ liệu thực tế đi vào từ connector, plugin hoặc hệ thống ngoài. Không cần lặp lại toàn bộ schema validation ở mọi operator nếu graph đã type-safe và không có boundary mới.

Các boundary nên validate:

- Source ingress: bytes -> decoded record -> schema/semantic validation.
- Dynamic adapter: chuyển schema/type version cũ sang type nội bộ chuẩn.
- External service response: payload từ HTTP/database/plugin.
- Sink egress: output có thỏa schema và constraint mà sink yêu cầu không.

### Fail fast hay quarantine?

| Loại vi phạm | Hành vi phù hợp thường gặp |
| --- | --- |
| Schema không parse được | Reject/quarantine record; giữ metadata lỗi. |
| Thiếu required field hoặc sai type | Reject; không cho record đi vào business operator. |
| Semantic value sai (amount âm, currency không hỗ trợ) | Business rejection hoặc error side output. |
| Schema version không tương thích | Dừng deploy/graph activation hoặc route sang compatibility adapter. |
| Một record poison lặp lại | DLQ/quarantine có retry budget; không để partition bị kẹt vô hạn. |

Validation error cần phân biệt với infrastructure error. Payload sai không nên retry vô hạn; network timeout có thể retry theo policy. Phân loại đúng giúp giữ liveness và tránh làm backlog tăng.

### Validation không nên biến thành silent coercion

Không tự động chuyển `"123"` thành integer, đổi currency hoặc thay null bằng zero nếu contract không cho phép. Coercion có thể che giấu producer bug và tạo dữ liệu sai nhưng vẫn qua được schema. Nếu cần migration/coercion, đặt nó trong adapter có version, metric và test rõ ràng.

## 11. Các lớp kiểm thử hợp đồng

Không có một loại test duy nhất bao phủ hết lỗi kiểu, schema và connector. Nên phân lớp để mỗi lỗi được phát hiện ở nơi gần nguyên nhân nhất.

| Lớp test | Đối tượng | Lỗi được phát hiện |
| --- | --- | --- |
| Compile-time/type test | Generic type, function signature, port API | Nối sai Java type, mapper/handler sai chữ ký. |
| Schema compatibility test | Writer schema và reader schema theo version | Field/type/enum evolution không tương thích. |
| Port/graph validation test | Kết nối output/input và topology | Sai type/schema/nullability/key/time/capability. |
| Serialization contract test | Codec và payload fixture | Encode/decode sai field, precision, timestamp hoặc version. |
| Connector contract test | Source/sink adapter | Ack, retry, offset, key, partition, ordering và error mapping sai. |
| Property-based test | Nhiều record sinh tự động | Invariant bị phá ở boundary value hoặc tổ hợp dữ liệu. |
| Integration test | Graph với connector thật hoặc test container | Wiring, protocol, backpressure và side effect xuyên hệ thống. |
| End-to-end test | Source đến sink | Hành vi quan sát được không đúng với contract toàn graph. |

### Contract test theo producer và consumer

Producer contract xác nhận mọi output phát ra đều tuân schema và semantic rules đã công bố. Consumer contract xác nhận consumer chấp nhận tất cả payload mà producer được phép phát theo version/compatibility policy.

Một ma trận test nên gồm:

| Writer | Reader | Kết quả mong đợi |
| --- | --- | --- |
| Schema hiện tại | Reader hiện tại | Accept payload hợp lệ. |
| Schema cũ | Reader mới | Accept nếu backward compatibility được cam kết. |
| Schema mới | Reader cũ | Accept nếu forward compatibility được cam kết. |
| Schema không tương thích | Reader hiện tại | Reject trước khi chạy business transformation. |
| Payload sai required field | Reader hiện tại | Validation failure có field/path cụ thể. |
| Payload có unknown enum | Reader hiện tại | Default/unknown handling hoặc reject theo policy. |

### Consumer-driven contract

Khi consumer có yêu cầu riêng, consumer có thể công bố contract test: field/key/time/ordering/error semantics mà nó dựa vào. Producer chạy bộ contract đó trước release. Cách này hữu ích khi nhiều team phát triển độc lập, nhưng cần tránh biến mọi implementation detail thành contract; chỉ khóa các guarantee mà consumer thực sự cần.

## 12. Ví dụ Java 17: kiểm tra payload tại ingress

Ví dụ sau kiểm tra event ngay sau khi deserialize. Type của record giúp cấu trúc rõ ràng; validator kiểm tra invariant nghiệp vụ mà Java type không thể biểu đạt.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class OrderContractValidation {
    record OrderCreated(
            String eventId,
            String orderId,
            long sequence,
            long amountMinor,
            String currency) {}

    record ValidationResult<T>(T value, List<String> errors) {
        boolean valid() { return errors.isEmpty(); }
    }

    static ValidationResult<OrderCreated> validate(OrderCreated event) {
        List<String> errors = new ArrayList<>();
        if (event == null) {
            errors.add("event is required");
            return new ValidationResult<>(null, List.copyOf(errors));
        }
        if (event.eventId() == null || event.eventId().isBlank()) {
            errors.add("eventId is required");
        }
        if (event.orderId() == null || event.orderId().isBlank()) {
            errors.add("orderId is required");
        }
        if (event.sequence() < 0) {
            errors.add("sequence must be non-negative");
        }
        if (event.amountMinor() < 0) {
            errors.add("amountMinor must be non-negative");
        }
        if (event.currency() == null || !event.currency().matches("[A-Z]{3}")) {
            errors.add("currency must be a three-letter uppercase code");
        }
        return new ValidationResult<>(event, List.copyOf(errors));
    }

    static OrderCreated requireValid(OrderCreated event) {
        ValidationResult<OrderCreated> result = validate(event);
        if (!result.valid()) {
            throw new IllegalArgumentException(String.join("; ", result.errors()));
        }
        return Objects.requireNonNull(result.value());
    }
}
```

Trong production, `currency` có thể cần kiểm tra theo danh mục currency được hỗ trợ thay vì chỉ kiểm tra pattern. Nếu schema validator đã kiểm tra cấu trúc ở ingress, hàm này tập trung vào business invariants; tránh parse và validate cùng một payload lặp lại không cần thiết ở mọi stage.

## 13. Property-based và boundary-value testing

Example-based test kiểm tra các trường hợp đã chọn. Property-based test sinh nhiều input để xác minh invariant trên cả miền dữ liệu rộng hơn.

### Property cần kiểm tra

- Mọi event được chấp nhận đều có `eventId` và `orderId` không rỗng.
- `amountMinor` không âm và currency thuộc tập hỗ trợ.
- Encode rồi decode giữ nguyên logical value theo precision contract.
- Adapter từ schema V1 sang V2 bảo toàn event ID, key, amount và timestamp.
- Port validator không chấp nhận nullable output nối vào non-null input.
- Record có cùng key được đưa vào cùng partition theo partitioning strategy đã công bố.
- Reject một record không làm thay đổi state/offset của record khác ngoài contract.

Ví dụ property ở dạng giả mã:

```text
forAll(validOrderCreatedEvents):
    decoded = codec.decode(codec.encode(event))
    assert equivalentByContract(decoded, event)

forAll(invalidOrderCreatedEvents):
    assert validate(event).valid == false
```

### Boundary values

| Field | Boundary cần test |
| --- | --- |
| `eventId`/`orderId` | null, empty, whitespace, length tối đa, Unicode. |
| `sequence` | 0, 1, giá trị lớn nhất, overflow ở phép tăng. |
| `amountMinor` | 0, 1, giá trị lớn nhất, âm, overflow khi aggregate. |
| `currency` | code hợp lệ, lowercase, sai độ dài, code không hỗ trợ. |
| `occurredAt` | epoch boundary, timezone offset, leap day, precision, invalid format. |
| Optional field | absent, null, empty, default và giá trị bình thường. |

### Metamorphic testing

Có thể kiểm tra một số quan hệ giữa các lần chạy:

- Thêm field optional không được consumer dùng tới không làm thay đổi business output.
- Chạy adapter hai lần không làm thay đổi kết quả sau lần đầu nếu adapter được thiết kế idempotent.
- Thay đổi serialization whitespace/field order không làm thay đổi logical object với format cho phép.
- Thay đổi batch size không làm đổi tập event committed nếu contract không phụ thuộc batch boundary.
- Replay cùng event ID không tạo thêm business effect nếu sink cam kết idempotency.

## 14. Connector contract test

Connector test phải xác minh protocol và thời điểm commit/ack, không chỉ xác minh hàm `serialize()` trả byte array.

### Source test

- Đọc payload hợp lệ và phát record đúng type/schema.
- Payload sai schema được reject/quarantine theo policy.
- Key, partition, offset và timestamp được map đúng.
- Offset không commit trước khi processing/commit boundary mà contract yêu cầu.
- Retry/replay không làm mất record; duplicate được nhận diện theo event ID.
- Cancel/close giải phóng resource và ngừng đọc theo semantics của connector.

### Sink test

- Serialize đúng schema/version và logical type.
- Key/partition/ordering được gửi đúng.
- Ack chỉ xảy ra tại thời điểm commit được định nghĩa.
- Retry sau timeout/ack loss không tạo duplicate effect nếu sink idempotent.
- Partial batch failure được báo rõ record nào commit/thất bại.
- Transaction rollback/commit và close/shutdown có semantics rõ.

### Test failure injection

Chèn lỗi tại các điểm ranh giới:

1. Sau khi source đọc record nhưng trước khi operator xử lý.
2. Sau khi state update nhưng trước khi offset commit.
3. Sau khi sink commit nhưng trước khi acknowledgement quay lại.
4. Giữa các item trong một batch.
5. Khi schema registry/codec tạm thời không truy cập được.
6. Khi downstream queue đầy hoặc connector bị cancel.

Sau mỗi tình huống, kiểm tra state, offset, output và side effect quan sát được. Mục tiêu là chứng minh contract vẫn đúng khi replay hoặc recovery, không chỉ chứng minh process có thể restart.

## 15. Integration và end-to-end graph tests

Integration test kiểm tra các node, port, codec và connector khi được nối thật với nhau. End-to-end test xác minh hành vi từ source đến sink theo hợp đồng toàn graph.

### Test graph wiring

- Graph hợp lệ được compile/activate và có đúng số connection.
- Port type/schema mismatch làm graph activation thất bại trước khi nhận dữ liệu.
- Thiếu input bắt buộc hoặc nối nhầm output bị diagnostic rõ ràng.
- Adapter được chèn đúng vị trí và schema version được chuyển đổi theo contract.
- Feedback cycle chỉ được chấp nhận nếu runtime hỗ trợ và có policy termination/backpressure.

### Test data end-to-end

1. Gửi event fixture vào source connector.
2. Xác minh ingress decode và validate schema.
3. Chạy event qua transformation/filter/join/window cần thiết.
4. Xác minh key, timestamp, ordering và output schema tại sink.
5. Xác minh ack/offset/side effect theo delivery contract.
6. Gửi payload sai và xác minh error side output/DLQ/failure path.
7. Replay event hoặc khởi động lại graph và xác minh idempotency/recovery.

### Test schema rollout

Chạy producer version cũ/mới với consumer version cũ/mới theo ma trận tương thích. Không chỉ test latest producer với latest consumer; nhiều lỗi chỉ xuất hiện trong rolling deployment khi hai version cùng tồn tại.

## 16. Những lỗi kiểm thử thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ test Java class, không test wire schema | Serialization có thể đổi field/type dù unit test pass | Thêm schema fixture và round-trip test. |
| Chỉ so sánh schema version string | Bỏ sót field compatibility, logical type và enum behavior | Dùng format-aware compatibility checker và real serializer. |
| Cho rằng cùng Java type nghĩa là cùng semantics | Unit, timezone, key hoặc timestamp bị hiểu sai | Domain type và semantic contract assertions. |
| Chỉ test producer mới với consumer mới | Rolling deploy có thể làm consumer cũ fail | Test backward/forward matrix theo deployment mode. |
| Không test absent và null riêng | Default/nullability bug xuất hiện production | Test required, optional, nullable và default độc lập. |
| Silent coercion khi deserialize | Producer bug bị che và dữ liệu sai đi sâu vào graph | Reject hoặc adapter có version và metric. |
| Chỉ test happy path | Poison record, replay và partial commit không được phát hiện | Negative test, fault injection và recovery test. |
| Validate ở mọi operator mà không phân biệt boundary | Tăng CPU nhưng không tăng coverage tương ứng | Validate ở ingress, dynamic adapter và egress; kiểm tra invariant nội bộ phù hợp. |
| Bỏ qua acknowledgement semantics | Offset commit sớm gây mất record hoặc retry gây duplicate | Test commit/ack boundary và idempotency. |
| Dùng metric label là record ID | Cardinality tăng không giới hạn | Đưa ID vào trace/log; metric dùng label hữu hạn. |

## 17. Checklist trước khi đưa graph vào vận hành

**Type và port**

- [ ] Mọi node/port ID tồn tại và cardinality đúng.
- [ ] Output type tương thích input type; không có unchecked cast chưa giải thích.
- [ ] Generic payload có descriptor runtime nếu graph được nạp động.
- [ ] Nullability và required input được kiểm tra.

**Schema và semantics**

- [ ] Schema name/version và compatibility direction được xác định.
- [ ] Required, optional, nullable, default, enum và unknown fields có policy rõ.
- [ ] Key, partition, event time, timezone, unit, precision và ordering thống nhất.
- [ ] Semantic change được version hóa hoặc có adapter; không đổi nghĩa field âm thầm.

**Connector và execution**

- [ ] Codec/serializer/deserializer được test với fixture thực tế.
- [ ] Source offset, sink ack, transaction và retry boundary được kiểm chứng.
- [ ] Backpressure, buffer, batch, cancellation và shutdown có giới hạn.
- [ ] Error, quarantine, DLQ, replay và idempotency được định nghĩa.

**Kiểm thử và vận hành**

- [ ] Có compile-time/type test, schema compatibility test và graph validation test.
- [ ] Có round-trip, golden payload, negative và boundary-value tests.
- [ ] Có connector/integration/end-to-end test và failure injection.
- [ ] Có metric cho schema rejection, deserialize failure, connector lag, retry và DLQ.
- [ ] Có kế hoạch rollout/rollback cho schema version mới.

## 18. Bài tập tự kiểm tra

**Câu 1.** Hai port đều có payload type `long`. Vì sao chúng vẫn có thể không tương thích?

**Đáp án:** Vì semantics có thể khác như amount minor units và duration milliseconds. Cần domain type/unit metadata và semantic validation.

**Câu 2.** Optional field khác nullable field thế nào?

**Đáp án:** Optional có thể vắng mặt; nullable có thể xuất hiện với giá trị null. Hai thuộc tính độc lập và cần test riêng.

**Câu 3.** Backward compatibility trả lời câu hỏi gì?

**Đáp án:** Reader/schema mới có thể đọc dữ liệu được ghi theo writer/schema cũ hay không, theo semantics của format/registry.

**Câu 4.** Vì sao thêm enum symbol có thể phá consumer cũ?

**Đáp án:** Consumer/decoder cũ có thể không biết symbol mới và reject payload; cần unknown/default handling hoặc rollout consumer trước producer.

**Câu 5.** Type check bằng `Class<?>` có đủ để xác minh `List<Order>` không?

**Đáp án:** Không. Java type erasure khiến runtime class chỉ là `List`; cần TypeToken/schema descriptor hoặc metadata generic tương đương.

**Câu 6.** Vì sao connector test cần kiểm tra acknowledgement boundary?

**Đáp án:** Ack quá sớm có thể làm mất record khi crash; ack muộn hoặc mất response có thể khiến replay/duplicate. Sink cần commit semantics và idempotency rõ.

**Câu 7.** Khi nào nên dùng adapter thay vì sửa trực tiếp producer và consumer cùng lúc?

**Đáp án:** Khi cần hỗ trợ rolling deployment hoặc nhiều version cùng tồn tại; adapter chuyển schema cũ sang canonical type mới với contract/version/test riêng.

**Câu 8.** Một JSON Schema khai báo `format: date-time` có luôn đảm bảo validator reject timestamp sai không?

**Đáp án:** Không nhất thiết. Một số validator coi format là annotation; phải bật format assertion hoặc validate bằng parser riêng.

**Câu 9.** Property-based test hữu ích gì so với vài example-based test?

**Đáp án:** Nó sinh nhiều tổ hợp input/boundary để tìm invariant bị phá ở trường hợp ít được dự đoán; example test vẫn cần cho các case nghiệp vụ quan trọng.

**Câu 10.** Vì sao không nên đổi ý nghĩa của field nhưng giữ nguyên schema version?

**Đáp án:** Consumer có thể parse thành công nhưng diễn giải sai; cần field/type/version mới hoặc adapter có migration rõ.

## Ghi nhớ

- **Type contract** kiểm tra kiểu compile-time; **schema contract** kiểm tra cấu trúc wire data và version; **port contract** kiểm tra kết nối; **connector contract** kiểm tra giao thức ở source/sink.
- Type-compatible chưa chắc semantic-compatible: unit, currency, key, timestamp, timezone, precision và ordering phải được mô tả.
- Optional/absent khác nullable; default và unknown-field behavior phụ thuộc format/serializer.
- Backward/forward/full compatibility phải được xác minh theo schema format, registry policy và deployment direction.
- Graph validator cần kiểm tra type, schema, nullability, semantics, codec, capability, cardinality và topology trước activation.
- Runtime validation đặt ở ingress, dynamic adapter và egress; tránh silent coercion làm dữ liệu sai lọt sâu vào graph.
- Connector test cần xác minh serialization, key/partition, ack/commit, retry, replay, cancellation và partial failure.
- Kết hợp compile-time, contract, round-trip, golden fixture, property, negative, integration và end-to-end tests.
- Mọi schema evolution cần rollout/rollback plan và observability cho version, rejection, deserialize error và connector lag.

Một graph chỉ thực sự kết nối đúng khi **kiểu dữ liệu, schema, semantics và giao thức connector cùng tương thích**. Kiểm tra các hợp đồng tại thời điểm build/activation và bảo vệ lại ở boundary runtime giúp phát hiện lỗi trước khi chúng biến thành dữ liệu sai hoặc side effect khó phục hồi.
