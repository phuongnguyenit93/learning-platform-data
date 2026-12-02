# Đánh giá định dạng tuần tự hóa và tránh giải tuần tự hóa dữ liệu không tin cậy

## 1. Vì sao bảo mật truy cập phải xét đến tuần tự hóa?

Trong ứng dụng Java, **tuần tự hóa** (serialization) biến đối tượng hoặc cấu trúc dữ liệu thành một dạng có thể truyền hay lưu trữ, chẳng hạn JSON, BSON, byte array hoặc bản tin Protobuf. **Giải tuần tự hóa** (deserialization) biến dữ liệu đó thành giá trị/đối tượng mà chương trình sử dụng. Hai thao tác hiện diện ở hầu hết đường truy cập NoSQL: request HTTP → DTO → document MongoDB, giá trị Redis → đối tượng Java, hàng Cassandra → bản ghi nghiệp vụ, kết quả Cypher → mô hình graph, hoặc sự kiện → cập nhật dữ liệu.

Vấn đề bảo mật xuất hiện khi ứng dụng giải mã **dữ liệu có thể bị bên không tin cậy chi phối** với quyền hoặc cơ chế dựng đối tượng quá rộng. Ví dụ:

- API nhận JSON do người dùng gửi, rồi dùng nội dung trong JSON để quyết định tên lớp Java cần tạo.
- Cache Redis được chia sẻ bởi nhiều dịch vụ; một dịch vụ ghi dữ liệu lỗi hoặc credential bị lộ làm dữ liệu cache thay đổi. Service Java khác dùng native Java deserialization để đọc giá trị đó.
- Document trong MongoDB được nhập từ nguồn bên ngoài. Ứng dụng map trực tiếp các trường như `@class`, `type`, `role` vào mô hình đối tượng dùng để ra quyết định truy cập.
- Một bản tin được tiêu thụ từ queue sau khi người gửi hoặc luồng đồng bộ dữ liệu bị xâm phạm. Deserializer nhận cấu trúc có độ sâu rất lớn gây tốn CPU/bộ nhớ, dù không tạo đối tượng nguy hiểm nào.

**Không được đồng nhất dữ liệu nằm trong database với dữ liệu đáng tin tuyệt đối.** Database, cache và message broker có thể nhận dữ liệu từ client, job ETL, import, dịch vụ khác, dữ liệu cũ hoặc bản ghi bị chỉnh sửa trái phép. TLS và quyền database bảo vệ các lớp khác; chúng không bảo đảm rằng giá trị được giải tuần tự hóa phù hợp với schema, kiểu hoặc quyền nghiệp vụ của caller.

Bài này thuộc chương **Bảo mật truy cập** của module Java truy cập NoSQL (MongoDB, Redis, Cassandra, Neo4j). Mục tiêu là biết chọn định dạng tuần tự hóa, giữ ranh giới tin cậy khi giải mã và tránh việc dữ liệu đầu vào được quyền chọn class, hành vi hoặc phạm vi dữ liệu.

## 2. Mô hình đe dọa: từ byte không tin cậy đến tác động trong ứng dụng

```mermaid
flowchart TD
    A[HTTP / queue / cache / database record] --> B[Byte hoặc document chưa tin cậy]
    B --> C{Kiểm tra giới hạn kích thước và định dạng?}
    C -- Không hợp lệ --> X[Từ chối, ghi nhận lỗi phù hợp]
    C -- Hợp lệ --> D[Parser với schema và kiểu đích cố định]
    D --> E{Cấu trúc, kiểu, phiên bản, trường và giá trị hợp lệ?}
    E -- Không --> X
    E -- Có --> F[DTO / record dữ liệu]
    F --> G{Kiểm tra quyền nghiệp vụ và phạm vi dữ liệu?}
    G -- Không --> X
    G -- Có --> H[Xử lý và lưu / trả dữ liệu]
```

Có bốn nhóm rủi ro cần tách biệt:

| Nhóm rủi ro | Ví dụ | Điều kiện gây ra |
| --- | --- | --- |
| **Thực thi mã ngoài ý muốn** | Deserializer gọi mã trong các class có sẵn trên classpath (gadget chain). | Cơ chế dựng đồ thị đối tượng linh hoạt hoặc native Java serialization xử lý byte do đối thủ kiểm soát. |
| **Nhầm kiểu và lạm dụng thuộc tính** | Dữ liệu tự chỉ định `@class`, `type` để tạo subtype chứa quyền cao hơn; trường `isAdmin` bị ghi ngoài ý muốn. | Polymorphic deserialization quá rộng, mass assignment, ánh xạ thẳng vào entity nhạy cảm. |
| **Từ chối dịch vụ (DoS)** | JSON lồng nhau hàng nghìn cấp, chuỗi rất lớn, hàng triệu phần tử, nhiều tham chiếu. | Không giới hạn kích thước, độ sâu, độ phức tạp và tài nguyên parser. |
| **Sai lệch dữ liệu và vượt phạm vi truy cập** | Tải bản ghi của tenant B, map DTO rồi sử dụng như dữ liệu tenant A; dữ liệu import giả mạo `ownerId`. | Không kiểm tra scope nguồn dữ liệu và giá trị nghiệp vụ sau giải mã. |

**Lưu ý:** Không phải mọi thư viện hoặc định dạng đều dẫn đến thực thi mã khi đọc dữ liệu. Nguy cơ phụ thuộc cơ chế thư viện, kiểu đích, cách cấu hình polymorphism, gadget có mặt trên classpath và nguồn dữ liệu thực tế. Tối ưu bảo mật cần xem **cấu hình và trust boundary**, không chỉ tên định dạng.

## 3. Đánh giá các định dạng tuần tự hóa thường dùng

| Định dạng / cơ chế | Ưu điểm | Nguy cơ cần xem xét | Gợi ý lựa chọn |
| --- | --- | --- | --- |
| **JSON** với Jackson/Gson | Dễ đọc, tích hợp HTTP, Redis, document, hệ sinh thái lớn. | Dynamic typing/polymorphism không kiểm soát; payload lớn/lồng sâu; kiểu dữ liệu sai; trường dư hoặc bị bỏ qua. | Phù hợp dữ liệu từ client/cache nếu deserialize vào DTO cố định, giới hạn parser và validate schema. |
| **BSON** của MongoDB | Hỗ trợ kiểu document và giá trị đặc thù của MongoDB; codec chính thức. | Mapping tùy ý sang POJO, Extended JSON bị nhầm với JSON thông thường, field không mong muốn, sai kiểu/scope. | Dùng codec và model có schema rõ, filter + projection ở query, kiểm tra kiểu trước khi sử dụng. |
| **CBOR / MessagePack** | Nhị phân nhỏ gọn, nhanh, diễn đạt cấu trúc dạng cây. | Không tự chống DoS, schema drift hay dynamic type; khó kiểm tra bằng mắt. | Chọn khi có nhu cầu hiệu năng/băng thông, giữ DTO cố định và giới hạn kích thước/độ sâu. |
| **Protocol Buffers** | Schema mạnh, mã sinh theo định nghĩa `.proto`, tương thích tiến hóa có quy tắc. | Bản tin lớn, nesting/decode lặp, unknown fields, nhầm semantics/authorization. | Tốt cho service-to-service; giới hạn bytes, kiểm tra trường bắt buộc về nghiệp vụ và phiên bản. |
| **Avro** | Schema rõ, hỗ trợ schema evolution; hay dùng trong event/data pipeline. | Sai reader/writer schema, schema được chọn thiếu tin cậy, union quá rộng, tải payload lớn. | Tốt cho sự kiện hoặc đồng bộ dữ liệu; quản lý schema registry và chính sách tương thích. |
| **Java native serialization** (`Serializable`, `ObjectInputStream`) | Dễ lưu một đồ thị object Java nếu các lớp tương thích. | Có thể kích hoạt gadget chain khi giải mã dữ liệu không tin cậy; gắn chặt mã Java/phiên bản/classpath. | **Không dùng cho dữ liệu không tin cậy**; tránh làm định dạng trao đổi hoặc cache mới. |
| **Kryo / FST / serializer đồ thị object khác** | Hỗ trợ object graph, hiệu năng trong một số trường hợp. | Có thể tạo class theo metadata hoặc gọi constructor/hook; điều kiện rủi ro tùy thư viện/cấu hình. | Chỉ dùng sau đánh giá thiết lập class registration, nguồn dữ liệu và threat model. |
| **YAML / XML** | Dễ cấu hình, biểu diễn tài liệu phong phú. | Tag/object construction, thực thể ngoài hoặc DTD (XML), cấu trúc phức tạp. | Nếu phải nhập từ nguồn không tin cậy, dùng safe loader, vô hiệu hóa tính năng nguy hiểm, giới hạn resource. |

**Quy tắc chọn:** ưu tiên định dạng biểu diễn **dữ liệu** với schema hoặc kiểu đích rõ ràng, hạn chế khả năng dựng đối tượng tùy ý. Một định dạng “nhị phân” không mặc nhiên an toàn hơn JSON; một định dạng “có schema” cũng không tự giải quyết phân quyền hay giới hạn tải.

Khi đánh giá thư viện, cần hỏi cụ thể: dữ liệu có được chứa thông tin tên class không? Parser có thể tạo loại đối tượng nào? Có hook/callback được gọi khi giải mã? Có giới hạn kích thước/độ sâu? Mặc định có cho phép polymorphic type hay không? Trường không nhận biết được xử lý ra sao? Thư viện có đang được cập nhật và quản lý phiên bản không?

## 4. Ranh giới tin cậy và quy trình giải tuần tự hóa

Một luồng xử lý có thể dùng các bước tuần tự sau:

1. **Xác định nguồn và danh tính:** HTTP principal, service identity, namespace cache, tenant trong token hoặc đơn vị phát bản tin. Các thuộc tính xác thực phải được lấy từ nguồn đáng tin cậy.
2. **Giới hạn dữ liệu trước parser:** kích thước raw bytes, giới hạn đọc/stream, độ dài message, số phần tử hoặc thời gian xử lý. Đừng parse tài liệu rất lớn rồi mới kiểm tra.
3. **Chọn định dạng và kiểu đích do ứng dụng quyết định:** server chọn DTO/schema từ endpoint hoặc event type cho phép, không làm theo class name do payload tự cung cấp.
4. **Parse an toàn:** dùng thư viện được duy trì, hạn chế nesting/chuỗi/số lớn, vô hiệu hóa cơ chế dựng class tùy ý. Lỗi parse phải dừng xử lý.
5. **Validate cấu trúc và giá trị:** trường bắt buộc, kiểu, enum, độ dài, khoảng giá trị, tập giá trị hợp lệ, version, quan hệ giữa các trường; không chỉ tin rằng parse thành công.
6. **Authorize sau khi biết đối tượng nhưng trước hành động có tác động:** kiểm tra tenant/owner/role và phạm vi dữ liệu, không cho dữ liệu tự khai làm nguồn quyết định quyền.
7. **Chuyển sang domain model có kiểm soát:** copy từng trường được phép; tránh map tất cả field của JSON/document vào entity quản trị, object cấu hình hay command.
8. **Giám sát và xử lý lỗi:** trả lỗi có kiểm soát, ghi số liệu/correlation ID, không log nguyên payload chứa mật khẩu/token/PII.

Đặc biệt, validation là điều kiện **cần nhưng chưa đủ**. Ví dụ DTO `TransferRequest` có thể hợp lệ về mặt định dạng và số tiền nhưng vẫn không được quyền chuyển tiền từ tài khoản không thuộc caller.

## 5. Java native deserialization: vì sao cần tránh trên dữ liệu không tin cậy?

Đoạn mã sau nguy hiểm nếu bytes đến từ request, Redis, database, file import hoặc bất kỳ nguồn mà đối thủ có thể tác động:

```java
// KHÔNG dùng mô hình này với dữ liệu không tin cậy.
byte[] bytes = getBytesFromExternalSource();

try (ObjectInputStream input =
         new ObjectInputStream(new ByteArrayInputStream(bytes))) {
    Object value = input.readObject();  // Có thể kích hoạt mã khi đọc.
    OrderEvent event = (OrderEvent) value;
    process(event);
}
```

`ObjectInputStream.readObject()` có thể thực thi các cơ chế khôi phục đối tượng và phương thức đặc biệt của class trong quá trình đọc **trước khi** đến câu lệnh ép kiểu `(OrderEvent)`. Vì thế, ép kiểu sau khi giải mã không phải rào chắn. Việc “chỉ chấp nhận Object thuộc class mình muốn” cũng không hiệu quả nếu bạn đã gọi `readObject()` với byte đối thủ kiểm soát.

Các dấu hiệu cần rà soát trong mã Java:

- `ObjectInputStream`, `readObject()` và việc lưu/đọc đối tượng `Serializable` từ nguồn ngoài.
- `JdkSerializationRedisSerializer` hoặc `RedisTemplate` đang cấu hình serializer mặc định theo Java serialization cho các giá trị cache có thể bị tác động.
- Serializer hỗ trợ tên class trong dữ liệu (`@class`, `javaClass` hoặc kiểu tương đương), có thể nạp subtype theo metadata không được kiểm soát.
- Các cache/message cũ được lưu ở định dạng object Java và tiêu thụ bởi nhiều dịch vụ với classpath khác nhau.

**Biện pháp chính:** đổi định dạng thành JSON/Protobuf/Avro hoặc dạng dữ liệu có schema cố định và đọc qua kiểu DTO cụ thể. Với luồng kế thừa chưa thể chuyển đổi ngay, dùng `ObjectInputFilter` của Java để giới hạn loại class, độ sâu, tham chiếu và bytes (JEP 290) như **biện pháp phòng thủ bổ sung**, không coi filter là đảm bảo an toàn cho mọi gadget/cấu hình.

Không nên đưa vào tài liệu hoặc codebase một helper kiểu `deserializeAnything(byte[])` nhận byte tùy ý rồi trả về `Object`; nó tạo đường vòng rất dễ bị sử dụng sai về sau.

## 6. Jackson: deserialize JSON vào DTO cố định

### 6.1. Sai lầm với polymorphic typing

Ví dụ cấu hình không phù hợp cho dữ liệu do client hoặc cache không tin cậy kiểm soát:

```java
// Ví dụ cần TRÁNH; không sử dụng trong production.
ObjectMapper mapper = new ObjectMapper();
mapper.activateDefaultTyping(
    permissiveValidator,
    ObjectMapper.DefaultTyping.NON_FINAL
);

Object object = mapper.readValue(untrustedJson, Object.class);
```

Cấu hình trên làm quá rộng tập class có thể được biểu diễn; mức độ rủi ro thực tế phụ thuộc vào `PolymorphicTypeValidator`, các subtype, thư viện và classpath. Đặc biệt nguy hiểm là validator chấp nhận tùy ý hoặc cơ chế dựa vào class name trong payload. Tương tự, tránh dùng `@JsonTypeInfo(use = JsonTypeInfo.Id.CLASS)` trên kiểu nhận dữ liệu không tin cậy.

Nếu business thực sự cần đa hình, ưu tiên **discriminator dạng enum hoặc string có tập giá trị cho phép** (ví dụ `ORDER_CREATED`, `ORDER_CANCELLED`) rồi ánh xạ tường minh đến các record cố định. Nếu bắt buộc dùng polymorphism của Jackson, chỉ cho phép subtype xác định trước (ví dụ `JsonTypeInfo.Id.NAME` với subtype khai báo rõ), giới hạn quyền mỗi subtype và đánh giá lại mỗi khi bổ sung class.

### 6.2. Cấu hình mapper có giới hạn

Ví dụ sau minh họa Java 17+, Jackson 2.15+ và Jakarta Bean Validation. Ứng dụng chọn một DTO cố định, giới hạn số byte **trước khi parse**, giới hạn độ sâu/độ dài khi parse, từ chối field dư và kiểm tra giá trị nghiệp vụ:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

import java.io.IOException;
import java.util.Set;

record UserPreferencesV1(
    @NotBlank @Size(max = 80) String displayName,
    @NotNull @Min(1) @Max(100) Integer pageSize,
    @NotNull Boolean emailNotifications
) {}

final class UserPreferencesParser {
    private static final int MAX_PAYLOAD_BYTES = 16 * 1024;
    private final Validator validator;
    private final ObjectMapper mapper;

    UserPreferencesParser(Validator validator) {
        this.validator = validator;

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(StreamReadConstraints.builder()
                .maxNestingDepth(24)
                .maxStringLength(8_192)
                .maxNumberLength(128)
                .build())
            .build();

        this.mapper = new ObjectMapper(factory)
            .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
    }

    UserPreferencesV1 parse(byte[] payload) throws IOException {
        if (payload == null || payload.length == 0
                || payload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("Invalid payload size");
        }

        // Kiểu đích do code quyết định; không đọc tên class từ payload.
        UserPreferencesV1 value =
            mapper.readValue(payload, UserPreferencesV1.class);

        Set<ConstraintViolation<UserPreferencesV1>> violations =
            validator.validate(value);
        if (!violations.isEmpty()) {
            throw new IllegalArgumentException("Invalid preferences");
        }
        return value;
    }
}
```

Điểm cốt lõi:

- `readValue(payload, UserPreferencesV1.class)` chỉ định **kiểu đích cố định**. DTO không chứa logic truy cập filesystem/network trong constructor hoặc setter.
- `MAX_PAYLOAD_BYTES` chặn document quá lớn trước khi parser cấp phát đáng kể; `StreamReadConstraints` chặn một phần hành vi lồng sâu, số hoặc chuỗi vượt giới hạn khi giải mã.
- `FAIL_ON_UNKNOWN_PROPERTIES` là lựa chọn **fail closed** cho endpoint yêu cầu schema chính xác; nếu cần hỗ trợ schema mới/cũ, phải thiết kế chính sách version rõ ràng, tránh tắt toàn bộ validation chỉ vì có field mới.
- Bean Validation kiểm tra các ràng buộc giá trị sau khi parse. Với kiểu nested, có thể dùng `@Valid` tại trường tương ứng; cần giới hạn collection cả về schema lẫn số phần tử.
- Bài này không thay thế việc kiểm soát kích thước HTTP request tại reverse proxy/server, timeouts, quota theo caller và giới hạn message của broker. Cần kết hợp các lớp.

**Phân biệt giới hạn parser và phân quyền:** Sau khi tạo `UserPreferencesV1` hợp lệ, service vẫn phải biết nó thuộc người dùng và tenant nào, kiểm tra quyền đọc/ghi trước khi dùng dữ liệu cho tác động nghiệp vụ.

### 6.3. Event đa loại: dùng bảng ánh xạ cho phép thay cho class name

Đối với sự kiện lưu vào NoSQL hoặc message broker, hãy cho phép code chọn loại event theo một mã nghiệp vụ đóng:

```java
record EventEnvelope(int schemaVersion, String eventType,
                     JsonNode payload) {}

sealed interface OrderEvent permits OrderCreated, OrderCancelled {}

record OrderCreated(String orderId, String tenantId)
    implements OrderEvent {}

record OrderCancelled(String orderId, String reason)
    implements OrderEvent {}

OrderEvent decode(EventEnvelope envelope, ObjectMapper mapper)
        throws JsonProcessingException {
    if (envelope.schemaVersion() != 1) {
        throw new IllegalArgumentException("Unsupported event version");
    }

    return switch (envelope.eventType()) {
        case "ORDER_CREATED" ->
            mapper.treeToValue(envelope.payload(), OrderCreated.class);
        case "ORDER_CANCELLED" ->
            mapper.treeToValue(envelope.payload(), OrderCancelled.class);
        default ->
            throw new IllegalArgumentException("Unknown event type");
    };
}
```

Các import, validation và giới hạn kích thước của ví dụ parser trước được lược bớt cho dễ đọc. Đừng để `eventType` trở thành tên Java class như `com.example.SomeClass` và tự gọi `Class.forName(...)`. Sau khi decode, cần xác thực nguồn sự kiện và kiểm tra `tenantId`/quyền của subject với tài nguyên; giá trị `tenantId` trong bản tin chỉ là dữ liệu cần kiểm tra, không phải bằng chứng về quyền.

Với bản tin có phiên bản, giữ ánh xạ rõ ràng `(schemaVersion, eventType) → decoder/schema`, xử lý unknown version bằng từ chối hoặc đưa vào hàng cách ly để phân tích, không âm thầm giải mã như kiểu cũ. Không nên tái sử dụng entity database chứa quyền nội bộ làm DTO tiếp nhận từ bên ngoài.

## 7. Redis: tránh serializer dựng object graph

### 7.1. Vì sao cache cũng là nguồn không tin cậy?

Redis thường lưu session, token metadata, cache dữ liệu, hàng đợi và kết quả tính toán. Dữ liệu Redis có thể tồn tại lâu hơn một phiên bản ứng dụng, được chia sẻ giữa service hoặc bị thay đổi khi một credential bị lộ. Nếu giá trị được đọc bằng `JdkSerializationRedisSerializer`, service đang biến byte trong cache thành đối tượng Java có hành vi, mở rộng hậu quả của sự cố cache.

Đối với cache dữ liệu nghiệp vụ, thường dễ kiểm soát hơn khi lưu JSON/Protobuf có schema hoặc lưu dạng string/hash. Ví dụ dùng `StringRedisTemplate` cùng parser DTO an toàn:

```java
@Service
final class PreferencesCache {
    private final StringRedisTemplate redis;
    private final UserPreferencesParser parser;

    PreferencesCache(StringRedisTemplate redis, UserPreferencesParser parser) {
        this.redis = redis;
        this.parser = parser;
    }

    Optional<UserPreferencesV1> find(String trustedTenantId,
                                    String trustedUserId) throws IOException {
        String key = "prefs:v1:tenant:" + canonicalId(trustedTenantId)
                   + ":user:" + canonicalId(trustedUserId);
        String rawJson = redis.opsForValue().get(key);

        if (rawJson == null) {
            return Optional.empty();
        }

        // Cache chứa dữ liệu; class đích luôn được code chỉ định.
        return Optional.of(parser.parse(
            rawJson.getBytes(StandardCharsets.UTF_8)));
    }
}
```

`canonicalId(...)` là hàm chuẩn hóa/kiểm tra ID ứng dụng phải triển khai, không phải API có sẵn của Spring. Các `trustedTenantId`/`trustedUserId` phải được suy ra từ principal/quyết định phân quyền đáng tin cậy; không lấy từ chuỗi khóa tùy ý do client gửi. `StringRedisTemplate` lưu chuỗi thay vì byte native Java serialization. Khi triển khai, cần xử lý cache miss, TTL, xóa cache hỏng và telemetry theo chính sách vận hành.

**Cảnh báo:** một số serializer JSON tổng quát để cache object đa kiểu có thể thêm metadata class như `@class`. Xem cấu hình thực tế của `GenericJackson2JsonRedisSerializer` và các custom `ObjectMapper`, tránh dùng cơ chế này để giải mã nội dung cache không tin cậy mà không giới hạn subtype. Đổi tên serializer sang “JSON” không tự làm an toàn nếu vẫn chấp nhận class metadata tùy ý.

### 7.2. Phân biệt schema cache và schema domain

Giá trị cache nên là dữ liệu phục vụ use case, ví dụ `CachedProductView` hoặc `UserPreferencesV1`, không phải toàn bộ entity JPA/Mongo hay đối tượng chứa authentication context, quyền quản trị, connection hoặc callback. Khi thay đổi cấu trúc, đặt version vào key hoặc envelope (`prefs:v1:...`) và có chiến lược hết hạn/invalidate. Không nên lấy bất kỳ value đọc từ Redis làm căn cứ duy nhất để nâng quyền nếu quyền có thể bị thu hồi hoặc thay đổi nhanh.

## 8. MongoDB/BSON: document có cấu trúc vẫn cần giới hạn mapping

MongoDB Java Driver giải mã BSON qua các codec thành `Document`, `BsonDocument` hoặc POJO tùy cấu hình. BSON là định dạng truyền/lưu tài liệu và chứa các kiểu như ObjectId, date, binary, array, embedded document. **BSON parser không mặc nhiên chạy mã Java tùy ý**, nhưng ứng dụng vẫn có thể tạo rủi ro nếu dùng dữ liệu trong document để chọn class, cấu hình hoặc quyền.

Ví dụ dùng một mô hình rõ ràng:

```java
@Document("user_preferences")
record UserPreferencesDocument(
    @Id String id,
    String tenantId,
    int schemaVersion,
    String displayName,
    Integer pageSize,
    Boolean emailNotifications
) {}

interface UserPreferencesRepository
        extends MongoRepository<UserPreferencesDocument, String> {

    Optional<UserPreferencesDocument> findByIdAndTenantId(
        String id, String tenantId
    );
}
```

Trong service, hãy lấy tenant từ authentication context, truy vấn bằng `id AND tenantId`, kiểm tra `schemaVersion` và map từng trường cần dùng vào DTO. Các ràng buộc số lượng, kiểu và giá trị cần được kiểm tra khi document được nhập từ nguồn có thể không đáng tin cậy.

Với driver mức thấp:

```java
Document doc = collection.find(Filters.and(
        Filters.eq("_id", requestedId),
        Filters.eq("tenantId", trustedTenantId)))
    .projection(Projections.include(
        "tenantId", "schemaVersion", "displayName",
        "pageSize", "emailNotifications"))
    .first();

if (doc == null) {
    throw new NoSuchElementException("Preference not found");
}
```

Các import/định nghĩa collection được lược bớt. `projection` giảm lượng dữ liệu đọc và giới hạn các field mà ứng dụng xử lý; nó không thay thế validation. Không nạp toàn bộ document rồi lấy `document.get("@class")` hoặc `document.get("type")` để gọi `Class.forName(...)`. Nếu dùng Extended JSON, hãy xác định rõ các kiểu mở rộng như `$date`, `$numberLong` và `$binary` được parser xử lý ra sao; không coi JSON do client gửi là đối tượng truy vấn MongoDB có thể chạy trực tiếp.

**Phân biệt hai lỗi:** unsafe deserialization là cách byte/document được dựng thành object; **NoSQL injection** xuất hiện khi cấu trúc query được tạo trực tiếp từ input không tin cậy. Ví dụ dùng toàn bộ JSON request làm query filter thay vì bind các giá trị đã xác nhận vào query cố định là vấn đề khác, nhưng cũng cần tránh.

## 9. Cassandra và Neo4j: ánh xạ kết quả có kiểm soát

### 9.1. Cassandra: type và schema của hàng dữ liệu

Cassandra lưu dữ liệu theo bảng và kiểu CQL rõ ràng như `text`, `uuid`, `timestamp`, `list`, `map`, `set` và user-defined types. Java Driver dùng codec để chuyển CQL value thành Java value. Mặc dù tập kiểu giúp giảm nhu cầu giải mã object tùy ý, ứng dụng vẫn cần kiểm tra dữ liệu import, collection kích thước lớn, sai phiên bản và giá trị nghiệp vụ.

Ví dụ:

```java
PreparedStatement ps = session.prepare(
    "SELECT tenant_id, user_id, display_name, page_size "
  + "FROM user_preferences "
  + "WHERE tenant_id = ? AND user_id = ?");

Row row = session.execute(ps.bind(trustedTenantId, trustedUserId))
                 .one();

if (row != null) {
    String displayName = row.getString("display_name");
    int pageSize = row.getInt("page_size");

    // Kiểm tra chiều dài/giới hạn nghiệp vụ và tạo DTO rõ ràng.
}
```

Đoạn mã minh họa CQL row mapping với driver Java 4.x, giả định bảng được thiết kế để truy vấn theo tenant và user. Prepared statement giảm nguy cơ nối truy vấn tùy ý; **quyền truy cập bản ghi** vẫn phải được kiểm tra độc lập. Khi sử dụng custom codec cho UDT/blob, tránh biến blob tùy ý thành native Java serialized object; nếu blob chứa JSON/Protobuf, áp dụng lại cùng giới hạn parse/schema/version.

### 9.2. Neo4j: Record và Value là dữ liệu, không phải lệnh

Neo4j Java Driver trả `Record` và `Value` với các kiểu primitive, list, map, node, relationship hoặc path. Chỉ lấy những trường cần thiết:

```cypher
MATCH (u:User {id: $userId, tenantId: $tenantId})
RETURN u.id AS id, u.displayName AS displayName
```

`$userId` và `$tenantId` phải được kiểm tra từ ngữ cảnh đáng tin cậy và truyền bằng parameter. Trong Java, đọc `record.get("displayName").asString()` rồi validate theo quy tắc nghiệp vụ. Đừng cho property của node, label hay relationship type trong dữ liệu lựa chọn một Java class để nạp và thực thi. Không tự động chuyển mọi thuộc tính node thành command có quyền thay đổi trạng thái hệ thống.

Nếu lưu JSON/blob trong Neo4j properties hoặc xuất graph sang định dạng khác, áp dụng chính sách parsing/serialization của định dạng đó. Một node lấy từ graph không trở nên “trusted” chỉ vì Cypher chạy thành công.

## 10. Schema evolution và tính tương thích an toàn

NoSQL cho phép nhiều cấu trúc cùng tồn tại: document MongoDB có trường tùy chọn, giá trị cache Redis từ phiên bản cũ, sự kiện Avro/Protobuf qua nhiều producer, hoặc UDT Cassandra thay đổi theo thời gian. Nếu không quản lý version, lập trình viên dễ khắc phục lỗi bằng việc tắt validation hoặc chuyển sang deserializer đa kiểu quá rộng.

Một envelope dữ liệu có thể tổ chức như sau:

```json
{
  "schemaVersion": 1,
  "kind": "USER_PREFERENCES",
  "data": {
    "displayName": "Lan",
    "pageSize": 25,
    "emailNotifications": true
  }
}
```

Luồng đọc an toàn:

1. Giới hạn bytes và parse envelope thành kiểu nhỏ, schema cố định.
2. Kiểm tra `kind` và `schemaVersion` thuộc tập cho phép.
3. Chọn decoder đã đăng ký trước theo version/type, **không** tự động nạp Java class được ghi trong payload.
4. Parse dữ liệu vào DTO của version tương ứng, validate ràng buộc và chuyển đổi sang domain model hiện hành bằng mã chuyển đổi rõ ràng.
5. Với version không hỗ trợ: từ chối, xử lý bằng đường chuyển đổi đã kiểm thử, hoặc chuyển hàng đợi cách ly; không tự động bỏ qua schema không nhận biết.

Với Protobuf, quy tắc giữ số field/tag, bổ sung field an toàn và xử lý unknown fields hỗ trợ tương thích kỹ thuật; ứng dụng vẫn cần kiểm tra điều kiện nghiệp vụ bắt buộc. Với Avro, việc dùng schema registry có quản trị, xác minh schema ID và kiểm tra compatibility rất quan trọng; không tải schema tùy ý từ một URL do payload chỉ định rồi thực thi resolver ngoài kiểm soát.

## 11. Áp dụng phòng thủ nhiều lớp trong ứng dụng Java

| Lớp kiểm soát | Cách triển khai thực tế | Kết quả mong muốn |
| --- | --- | --- |
| **Đầu vào** | Giới hạn HTTP body, Redis/cache value, broker payload, thời gian/bytes đọc; quota theo caller. | Payload quá lớn bị chặn trước khi cấp phát nhiều. |
| **Parser** | Thư viện đã cập nhật, ràng buộc depth/string/number/collection, không dynamic class loading từ input. | Dữ liệu bất thường bị từ chối nhất quán. |
| **Kiểu và schema** | DTO/record cố định, version rõ, allowlist event type, validator theo nghiệp vụ. | Không tạo object ngoài thiết kế hoặc âm thầm chấp nhận trường thừa. |
| **Truy vấn NoSQL** | Parameter/codec chuẩn, lọc tenant/owner, projection, hạn chế dữ liệu trả về. | Bản ghi ngoài scope không lọt vào luồng xử lý. |
| **Thực thi nghiệp vụ** | Kiểm tra authentication/authorization, hạn chế field cập nhật, không tin metadata quyền trong payload. | Deserialize hợp lệ vẫn không đồng nghĩa được quyền tác động. |
| **Hạ tầng** | Credential database/cache ít quyền, TLS, phân đoạn mạng, rotate secret, khóa truy cập từ service không liên quan. | Hạn chế khả năng sửa hoặc đầu độc dữ liệu. |
| **Vận hành** | Theo dõi lỗi parse, schema version không hỗ trợ, payload size, đột biến cache miss/quarantine. | Phát hiện sớm đầu vào xấu và sai lệch tương thích. |

Tùy trust boundary, có thể cô lập parser của định dạng phức tạp trong tiến trình/service quyền hạn thấp, giới hạn CPU/memory, dùng sandbox vận hành. Cách này đặc biệt hữu ích cho tác vụ import batch tài liệu khối lượng lớn hoặc định dạng cũ khó thay ngay. Tuy vậy, phân tách tiến trình không thay thế việc hạn chế loại object và xác thực dữ liệu.

Một quy tắc quan trọng khi vận hành: **lỗi parse phải dừng xử lý của bản ghi hiện tại**. Đừng tự động fallback từ JSON lỗi sang Java native deserialization để “cứu” cache cũ; fallback có thể tạo thêm đường tấn công. Di trú định dạng cần quy trình chuyển đổi riêng, kiểm soát nguồn, có thể rollback và đo lường dữ liệu chưa được chuyển.

## 12. Kiểm thử và chẩn đoán

Tạo bộ kiểm thử với một payload hợp lệ cơ sở, rồi biến đổi từng điều kiện. Đối với API, cần thử qua cả controller và service; đối với Redis/document/queue, cần đưa dữ liệu không hợp lệ vào đúng điểm đọc mà ứng dụng thật sự sử dụng.

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| JSON đúng schema và giá trị hợp lệ | Deserialize được thành DTO cố định, tiếp tục kiểm tra quyền rồi xử lý. |
| JSON có field lạ như `isAdmin`, `@class` | Bị từ chối theo schema nghiêm ngặt; không tạo class mới, không nâng quyền. |
| Event có `kind`/`schemaVersion` ngoài allowlist | Từ chối hoặc quarantine, không tự nạp class hoặc gán kiểu mặc định. |
| JSON có nesting sâu, chuỗi dài, document quá giới hạn bytes | Bị từ chối theo giới hạn trước/ở parser, không gây tăng tài nguyên không kiểm soát. |
| Giá trị sai kiểu, thiếu field bắt buộc, số ngoài miền | Validation thất bại, không ghi vào database. |
| Dữ liệu Java serialized gửi vào endpoint/cache chỉ nhận JSON | Bị từ chối, không được chuyển sang `ObjectInputStream`. |
| Bản ghi MongoDB ở tenant khác nhưng ID hợp lệ | Truy vấn giới hạn scope không trả về dữ liệu; không để DTO lộ sang tenant gọi. |
| Cache Redis bị ghi giá trị không đúng schema | Cache bị coi là hỏng và xử lý theo policy (miss/invalidate/quarantine); không trả kết quả giả. |
| Thay đổi version app khi cache cũ còn tồn tại | Hỗ trợ chuyển đổi đã định nghĩa hoặc bỏ qua dữ liệu cũ an toàn, không nới lỏng parser. |
| Payload chứa dữ liệu cá nhân và parser thất bại | Log chỉ có metadata lỗi cần thiết, không ghi nguyên payload/token/PII. |

### Ví dụ kiểm thử đơn giản với JUnit 5

```java
@Test
void rejectsUnknownProperties() {
    byte[] payload = """
        {
          "displayName": "Lan",
          "pageSize": 20,
          "emailNotifications": true,
          "@class": "com.example.UnexpectedType"
        }
        """.getBytes(StandardCharsets.UTF_8);

    assertThrows(JsonProcessingException.class,
        () -> parser.parse(payload));
}

@Test
void rejectsOversizedPayload() {
    byte[] payload = new byte[16 * 1024 + 1];

    assertThrows(IllegalArgumentException.class,
        () -> parser.parse(payload));
}
```

Giả định `parser` là `UserPreferencesParser` ở phần trước với `Validator` đã khởi tạo. Trong môi trường thực tế, bổ sung kiểm thử tích hợp Redis/MongoDB/Cassandra/Neo4j, kiểm tra không có ghi dữ liệu khi payload bị từ chối và kiểm tra quyền theo tenant. Không cố gắng “thử khai thác bằng gadget” trên hệ thống sản xuất; các ca âm tính được thiết kế để xác minh hành vi từ chối của parser và ứng dụng.

## 13. Bài tập thực hành

**Bối cảnh:** Một dịch vụ Java dùng MongoDB lưu hồ sơ người dùng, Redis cache hồ sơ, Cassandra lưu sự kiện đồng bộ và Neo4j quản lý quan hệ tài khoản. Phiên bản cũ dùng `RedisTemplate<String, Object>` với Java native serialization cho cache. Phiên bản mới cần dùng DTO an toàn và tương thích dữ liệu hiện có.

Hãy thực hiện các yêu cầu:

1. Vẽ luồng bytes/document từ API, Redis, Cassandra, MongoDB và Neo4j đến domain model. Chỉ rõ đâu là đầu vào do client/service khác có thể chi phối.
2. Lập bảng chọn định dạng cho mỗi luồng (JSON, BSON, CQL types, Neo4j Value hoặc Protobuf/Avro nếu dùng event), nêu schema, parser, type allowlist và giới hạn bytes/depth.
3. Thay cache native Java serialization bằng JSON DTO cố định hoặc định dạng có schema; thiết kế key/version/TTL và quy trình di trú không tạo fallback `ObjectInputStream` cho byte không tin cậy.
4. Viết service chỉ đọc hồ sơ của tenant từ principal đã xác thực, sử dụng query filter phù hợp rồi map sang response DTO có đúng các field được phép.
5. Tạo bộ kiểm thử cho unknown class metadata, schema sai, input quá lớn, phiên bản cũ, cache bị đầu độc và truy cập chéo tenant.
6. Giải thích tại sao `(ExpectedType) objectInput.readObject()` không giải quyết nguy cơ deserialization và vì sao parse thành công không đồng nghĩa dữ liệu được ủy quyền sử dụng.

**Tiêu chí hoàn thành:** Định dạng và schema được chọn dựa trên nguồn dữ liệu; mã Java không cho dữ liệu không tin cậy tự quyết định class cần tạo; parser có giới hạn tài nguyên, DTO có validation; mọi thao tác dữ liệu tuân thủ quyền theo người gọi; dữ liệu lỗi được từ chối/ghi nhận an toàn và có kiểm thử chứng minh các trường hợp trên.
