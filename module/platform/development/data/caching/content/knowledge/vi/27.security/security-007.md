# Giảm rủi ro giải tuần tự hóa dữ liệu không tin cậy

> **Chương:** Bảo mật  
> **Module:** `DATA_CACHING`

## 1. Một cache hit có thể trở thành điểm thực thi dữ liệu độc hại

Một hệ thống Spring Boot sử dụng Redis để giảm tải database. Service lấy bản ghi sản phẩm:

```text
HTTP GET /api/products/P42
    → Spring Cache / Redis lookup
    → Đọc bytes từ Redis
    → Deserialize bytes thành object
    → Trả DTO cho client
```

Trong trạng thái bình thường, chuỗi trên giúp giảm độ trễ. Nhưng khi Redis key/value bị ghi sai bởi một service khác, một tài khoản Redis bị lộ, một admin import dữ liệu không đáng tin hoặc ứng dụng tự lưu dữ liệu do người dùng điều khiển, **bytes đọc từ cache không nhất thiết được tạo bởi code hiện tại và với schema hiện tại**.

Nếu deserializer cho phép khôi phục **kiểu Java tùy ý** từ payload, dùng gadget classes của các thư viện trên classpath, hoặc cấp phát tài nguyên không giới hạn, một cache hit có thể gây:

- **Từ chối dịch vụ (DoS):** parser tốn CPU, heap tăng vọt, stack sâu, thread/connection exhaustion.
- **Tạo đối tượng sai kiểu hoặc sai ngữ cảnh:** dữ liệu vượt validation hoặc chứa giá/role/tenant không hợp lệ.
- **Đọc/ghi nhầm dữ liệu:** payload cache bị đầu độc được dùng như nguồn đáng tin.
- **Rủi ro thực thi mã hoặc side effects** ở các cơ chế deserialization có thể kích hoạt phương thức trên object graph; khả năng cụ thể phụ thuộc runtime, classpath và cấu hình.
- **Rò rỉ thông tin:** error/log chứa payload, secrets hoặc chi tiết lớp nội bộ.

Mục tiêu bài này **không** phải tạo payload khai thác. Chúng ta tập trung vào thiết kế, code, test và vận hành để **giảm bề mặt tấn công và tác động khi dữ liệu cache không đáng tin**.

Trong module **DATA_CACHING**, cache key, TTL, eviction, invalidation, chống stampede, Caffeine, Redis và Spring Cache đều nhằm giảm độ trễ/tải nguồn mà vẫn giữ **tính đúng đắn, độ mới và dung lượng**. Ở đây có thêm yêu cầu: **tính toàn vẹn và an toàn của quá trình chuyển bytes ↔ objects**, ngay cả khi Redis nằm trong private network.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **serialization**, **deserialization**, **data validation** và **authorization**.
2. Xác định mọi **trust boundary** của cache payload trong môi trường nhiều service/JVM.
3. Mô tả vì sao `ObjectInputStream` và deserialization đa hình không kiểm soát có rủi ro.
4. Chọn định dạng DTO/schema cụ thể thay vì khôi phục object graph tùy ý.
5. Giới hạn kích thước bytes, nesting depth, string length, field count và thời gian xử lý.
6. Kiểm tra schema version, tenant, resource identity, business invariants và freshness sau khi parse.
7. Sử dụng Redis, Caffeine và Spring Cache mà không cho cache hit vượt authorization.
8. Biết khi nào cần kiểm tra integrity/authenticity bằng MAC/AEAD và bảo vệ khóa mật mã.
9. Thiết kế cache miss/fallback khi payload sai; chống cache poisoning và miss storm.
10. Viết kiểm thử defensively với JUnit/Spring, quan sát và xử lý sự cố serializer.

## 2. Định nghĩa và sự khác biệt quan trọng

**Serialization** biến một object/record thành chuỗi bytes hoặc một định dạng trao đổi:

```text
ProductView(id="P42", price=250000, version=8)
         ↓ serialize
{"id":"P42","price":250000,"version":8}
         ↓ encode UTF-8
Byte array / Redis value
```

**Deserialization** đọc bytes và tái tạo cấu trúc dữ liệu:

```text
Redis value bytes
  → UTF-8 decoder / JSON parser
  → typed DTO
  → business validation
  → trusted-enough value for this use case
```

**Validation** kiểm tra dữ liệu vừa parse có đúng schema, business invariants, scope và freshness. JSON parse thành công **không chứng minh dữ liệu đúng**.

**Authorization** trả lời caller có được thực hiện hành động hay không. Payload DTO đúng schema vẫn **không tự cấp quyền**; cache hit tuyệt đối không thay kiểm tra authentication/authorization.

### 2.1. Bảng phân biệt

| Vấn đề | Câu hỏi | Công cụ phù hợp |
| --- | --- | --- |
| Serialization | Object được mã hóa thế nào? | JSON/CBOR/Protobuf, schema, serializer |
| Deserialization safety | Parser có thể khôi phục kiểu nào, cấp phát bao nhiêu? | Typed DTO, allowlist, resource bounds |
| Integrity | Bytes có bị sửa, nhầm namespace hoặc hỏng không? | ACL, checksum/MAC, AEAD khi cần |
| Schema validation | Fields/types/limits có hợp lệ không? | Validator, schema version, constraints |
| Business correctness | ID/tenant/price/version có khớp nguồn và request không? | Invariants, sourceVersion, domain rules |
| Freshness | Entry còn hợp lệ sau DB write không? | TTL, invalidation, version verification |
| Authorization | Caller có quyền đọc/sửa resource không? | Spring Security/PEP/PDP |

Một bộ parser an toàn **không** sửa được stale permission `ALLOW`; một MAC hợp lệ **không** làm giá v7 thành giá v8. Mỗi tính chất cần cơ chế riêng.

### 2.2. “Không tin cậy” là một giả định thiết kế, không phải kết luận Redis đã bị xâm nhập

Chúng ta **không khẳng định** Redis luôn do attacker kiểm soát. Trong một hệ phân tán, dữ liệu có thể trở nên không đáng tin với reader vì:

- Dịch vụ khác được phép ghi cùng Redis nhưng chạy serializer/schema cũ.
- Redis snapshot/import đến từ môi trường hoặc thời điểm khác.
- Ứng dụng ghi payload từ HTTP/Kafka mà thiếu validation.
- Key collision khiến tenant A đọc entry của tenant B.
- ACL Redis/credentials bị cấu hình quá rộng.
- Một deployment lỗi ghi JSON sai/khổng lồ.
- Debug/admin job sửa key thủ công.
- Payload bị stale hoặc không đồng bộ sau failover.

**Chuyển từ “cache do mình quản lý” sang “bytes này đủ điều kiện tái tạo object và phục vụ request” luôn là một trust boundary cần xác minh.**

## 3. Vẽ đường đi của dữ liệu và nơi phải kiểm soát

```mermaid
flowchart TD
    U[Untrusted request / event] --> VALID[Validate & authorize write]
    VALID --> DB[(Authoritative database)]
    DB --> PROJ[Build approved DTO]
    PROJ --> S[Typed serializer]
    S --> REDIS[(Redis value bytes)]
    REDIS --> R[Bounded byte read]
    R --> P[Strict typed deserializer]
    P --> SCHEMA[Schema & domain validation]
    SCHEMA --> SCOPE[Tenant/resource/version check]
    SCOPE --> L1[Caffeine L1 - typed DTO]
    L1 --> AUTH[Authorization at request boundary]
    AUTH --> RESP[Response / business operation]
    REDIS -. Redis ACL / credentials / network controls .-> SEC[Infrastructure controls]
    P -->|Invalid payload| INV[Evict/quarantine + metric + safe fallback]
    SCHEMA -->|Invalid| INV
    SCOPE -->|Invalid| INV
```

Sơ đồ mang tính khái niệm. Trong triển khai thực, **authorization thường phải xảy ra trước khi truy cập dữ liệu nhạy cảm**, kể cả trên đường Caffeine hit; không suy rằng thứ tự sơ đồ cho phép trì hoãn auth đến sau khi đã đọc content nhạy cảm. Điều quan trọng là **mọi đường trả dữ liệu** đều đi qua guard phù hợp và dữ liệu Redis không đi thẳng vào domain objects mà thiếu kiểm soát.

### 3.1. Các trust boundaries

1. **Request → service:** người dùng có thể điều khiển path/query/body, không tự tin userId/tenantId.
2. **Service → shared Redis:** nhiều writers, serializers, namespaces, deployments.
3. **Redis bytes → Java object:** parser/class loading/allocation; điểm chính của bài học.
4. **DTO → quyết định nghiệp vụ:** phải validate domain/freshness/version.
5. **Object cache → caller:** authorization và phân quyền theo tenant/action.
6. **Snapshot/backup/import → Redis:** dữ liệu cũ/ngoài nguồn có thể đi vào cache.

Kiểm soát đủ ở mỗi ranh giới thường hiệu quả hơn việc tin “private network nên bytes chắc an toàn”.

## 4. Mô hình đe dọa cho Redis/Caffeine/Spring Cache

| Nguồn dữ liệu | Khả năng bị kiểm soát hoặc sai | Rủi ro chính | Kiểm soát trọng tâm |
| --- | --- | --- | --- |
| HTTP input → cache | Caller tự gửi JSON/ID/filters | Key collision, cache poisoning | Validation, trusted scope, canonical key |
| DB entity → DTO | Database record có field không hợp lệ/schema cũ | Object graph hoặc business inconsistency | Projection, DTO constraints |
| Redis shared keyspace | Service khác ghi, key bị sửa/import | Untrusted bytes, schema mismatch | Namespaces, Redis ACL, typed parser |
| Redis persisted snapshot | Entry cũ trước revoke/migration | Stale authorization/value | Version/invalidation, payload schema |
| Caffeine L1 | Java object mutable bị reuse | Cross-request mutation/data leakage | Immutable DTO, no shared mutable entities |
| Spring Cache provider | Default serializer không được rà soát | Native deserialization/polymorphic typing | Explicit serializer config, tests |
| Pub/Sub/Kafka refresh | Event payload bị hỏng/giả mạo | Cache poisoning qua background loader | Authenticate producer, schema validate |
| Admin scripts | Khả năng ghi rộng | Poisoning hàng loạt keys | Restricted operations/audit |

**Dữ liệu cache là không đáng tin về mặt an toàn parse trừ khi đã có cơ sở kiểm tra cụ thể.** Ngay cả một payload được MAC hợp lệ vẫn có thể sai business version hoặc thuộc tenant khác nếu người ký có lỗi.

### 4.1. Tài sản cần bảo vệ

- Quy trình và quyền của application process.
- Các dữ liệu/hành động tại backend (file, network, DB) mà process có thể truy cập.
- JVM heap, CPU, thread pools và DB/Redis connections.
- Confidentiality của user/tenant.
- Correctness của giá, quota, policy, inventory, phiên bản DTO.
- Audit trail và khả năng khôi phục khi phát hiện payload không hợp lệ.

### 4.2. Mục tiêu bảo mật

Một cache read thất bại có kiểm soát phải có thể trở thành **miss/fallback hoặc một lỗi tường minh**, không:

- thực thi logic từ class type do payload chọn;
- cấp quyền từ cached `ALLOW` không đáng tin;
- deserialize một object graph vô hạn;
- chiếm hết nguồn vì retry/quarantine loop;
- trả dữ liệu của tenant khác;
- che lỗi serializer thành `NOT_FOUND` chính thức.

## 5. Java native serialization: một bề mặt đặc biệt rủi ro

Java có cơ chế serialization qua `Serializable` và `ObjectInputStream`. Nó là một công nghệ có use cases và compatibility semantics riêng, nhưng **không nên dùng làm định dạng trao đổi cho payload không đáng tin**.

### 5.1. Vì sao khác với đọc một DTO JSON?

Java native deserialization có thể khôi phục **object graph** gồm nhiều types; trong quá trình khôi phục, runtime và lớp trên classpath có thể thực thi hooks như `readObject`/`readResolve` hoặc logic liên quan. Một số classes/libraries có side effects không phù hợp nếu payload quyết định object graph.

Tùy classpath và version, kiểu deserialization không kiểm soát có thể tạo rủi ro nghiêm trọng, **không chỉ lỗi parse**.

**Không cần chạy thử một gadget chain để xác nhận vấn đề:** chính việc cho bytes bên ngoài điều khiển kiểu/đồ thị đối tượng đã vượt trust boundary.

### 5.2. Mẫu không được dùng với dữ liệu không tin cậy

```java
// ANTI-PATTERN - KHÔNG sử dụng với payload Redis / HTTP không đáng tin.
Object object = new ObjectInputStream(inputStream).readObject();
```

Việc cast sau khi `readObject()` hoàn tất **không bảo vệ được đoạn thực thi deserialization trước cast**:

```java
// Cast không biến native deserialization thành an toàn:
ProductView value = (ProductView) stream.readObject();
```

Tính toán type check sau cùng không loại rủi ro của quá trình reconstruct object.

### 5.3. `ObjectInputFilter` chỉ là lớp phòng thủ bổ sung

Nếu bị ràng buộc bởi dữ liệu Java serialized **đã có từ hệ thống legacy**, JDK cung cấp `ObjectInputFilter` để giới hạn types, depth, references, bytes/array sizes theo cấu hình. Nhưng cần:

- **Allowlist types thật sự cần** và deny phần còn lại.
- Limit maximum depth/references/bytes/array length.
- Test với object graphs thực, inheritance/proxy/collections.
- Cập nhật filter khi thư viện/schema thay đổi.
- Xác định filter áp dụng ở đâu: từng stream, factory/global config theo JDK.

**Filter không phải giấy phép deserialize mọi payload untrusted**: cấu hình sai/không đầy đủ, unexpected types hoặc resource use vẫn có thể xảy ra. Đường ưu tiên là **migrate sang định dạng dữ liệu cụ thể, typed**.

### 5.4. Java class version và cache compatibility

JDK serialized payload phụ thuộc strongly vào class identity, serialVersionUID/structure và graph. Rollout thay đổi model có thể gây `InvalidClassException`/`ClassNotFoundException`, biến toàn bộ cache thành misses và đè nguồn.

Cache cần chịu được **schema evolution**; định dạng explicit DTO (JSON/Protobuf với versioning) thường thuận lợi hơn lưu Java object graph qua deployment.

## 6. Polymorphic JSON: chỗ nguy hiểm là ai được chọn kiểu

JSON không tự thực thi code. Rủi ro xuất hiện khi deserializer **đọc type metadata do payload cung cấp** để khởi tạo bất kỳ Java class nào theo một cơ chế không được hạn chế đúng.

### 6.1. Mẫu có rủi ro

```json
{
  "@class": "some.package.TypeSelectedByPayload",
  "field": "value"
}
```

Nếu một generic deserializer tin vào `@class`/type id từ bên ngoài và classpath chứa types có side effects, dữ liệu có thể điều khiển quá trình tái tạo object vượt mục đích “đọc product DTO”.

Không có quy tắc “mọi @class luôn dẫn tới RCE”: mức nguy hiểm phụ thuộc **serializer configuration, library version, allowed types và attack surface**. Tuy nhiên đây là cấu trúc không nên tự bật rộng cho data cache untrusted.

### 6.2. Những cấu hình phải xem lại

- Jackson default typing bật cho `Object`/unbounded abstract types.
- `@JsonTypeInfo(use = Id.CLASS)` hoặc type id được parse trực tiếp từ payload rộng.
- Generic serializers có type hint để lưu trữ các objects đa kiểu.
- Deserializers sử dụng class name từ field không được allowlist.
- Custom modules cho phép construct types có constructors/hooks nguy hiểm.

**Đừng copy code bật default typing cho toàn application ObjectMapper chỉ để Redis khôi phục object không rõ kiểu.** Mỗi use case cần một typed target/schema rõ ràng.

### 6.3. Khi buộc dùng polymorphism

Ví dụ một event domain có đúng 3 variants được thiết kế trước. Có thể dùng:

- **Discriminator do ứng dụng kiểm soát** (`kind = PRODUCT|CATEGORY|ORDER`) và switch tới một tập DTO fixed.
- `JsonTypeInfo` với **logical names** (`Id.NAME`) và danh sách subtype cố định (`@JsonSubTypes`) khi phù hợp.
- `PolymorphicTypeValidator` allowlist nghiêm ngặt cho các use cases bắt buộc; không dùng broad allow-all.
- Separate readers/cache regions per type thay vì một `Object` bucket.

Ngay cả khi allowlist, các DTO phải có **constructor/mutability safety**, size limits và validation. Không đọc `Class.forName(payloadType)` để xây một converter tự chế.

### 6.4. Generic Redis serializer cần được đánh giá riêng

Một số phiên bản/cấu hình của Spring Data Redis cung cấp generic Jackson JSON serializers có type metadata để đọc các giá trị `Object` đa kiểu. Cần kiểm tra cấu hình default typing/type validator thực tế của **phiên bản đang triển khai** và trust level của cache data; không mặc định **generic JSON = safe** chỉ vì không phải JDK serialization.

Với mỗi cache region có một DTO rõ, ưu tiên **typed serializer** thay vì metadata Java class trong Redis payload.

## 7. Thiết kế DTO nhỏ, có schema và không chứa hành vi

Thay vì cache domain entity, Hibernate proxy hay arbitrary Java object graph, hãy cache một **value DTO** ít fields và immutable:

```java
package example.cache;

import java.math.BigDecimal;

public record ProductCacheDto(
    int schemaVersion,
    String tenantId,
    String productId,
    String displayName,
    BigDecimal price,
    long sourceVersion,
    long sourceUpdatedAtEpochMillis
) {}
```

**Các fields là dữ liệu, không chứa executable class name, callback, expression/script hoặc Java object graph**. Java record không tự khiến dữ liệu tin cậy; nó chỉ làm type cố định, rõ và dễ validate.

### 7.1. Những điều nên thể hiện trong schema

| Field | Mục đích | Validation |
| --- | --- | --- |
| `schemaVersion` | Cho biết dạng payload | Chính xác version được reader hỗ trợ |
| `tenantId` | Scope dữ liệu | Khớp trusted tenant trong lookup key |
| `productId` | Identity | Khớp resource key, format/length hợp lệ |
| `displayName` | Text hiển thị | Non-null, không quá dài; output encoding |
| `price` | Dữ liệu nghiệp vụ | Trong range hợp lệ, không âm nếu domain yêu cầu |
| `sourceVersion` | Chống stale fill/version mix | Từ nguồn tin cậy, monotonic theo entity |
| `sourceUpdatedAtEpochMillis` | Freshness/audit | Không future bất thường, giới hạn hard age |

**Giữ dữ liệu tối thiểu** giúp giảm bề mặt parse, kích thước Redis, chi phí network và rủi ro cache poisoning.

### 7.2. Không cache JPA entity trực tiếp

Lưu Hibernate entity hoặc lazy collection qua Redis có thể dẫn đến:

- Proxy/implementation-specific types và serializer issues.
- Biểu đồ quan hệ đệ quy, payload lớn hoặc recursion.
- Mutable managed/detached state bị chia sẻ ngoài unit-of-work.
- Version stale và tenant isolation sai.
- Generic polymorphic deserializer cần nhận nhiều types hơn.

Tốt hơn: map entity → immutable DTO **trước khi cache**; khi cache hit đọc lại DTO, không tự `merge` vào persistence context.

### 7.3. Chọn định dạng cho cross-language readers

JSON là lựa chọn dễ debug và liên thông; Protobuf/Avro/CBOR có thế mạnh riêng về schema/binary size. **Không định dạng nào tự bảo vệ khỏi payload quá lớn, sai scope hoặc chưa được xác thực.** Cần decoder/schema validation và resource limits tương ứng.

## 8. Không parse từ bytes không giới hạn

Ngay cả JSON typed DTO không cho khởi tạo class tùy ý vẫn có thể tạo DoS nếu bytes/strings/nesting/số phần tử quá lớn.

### 8.1. Giới hạn đề xuất theo cấp

```text
Redis maximum value bytes per cache region
  ↓
Parser limits: nesting depth, string length, number length
  ↓
Typed DTO fields and enums
  ↓
Business validation: field length, list count, allowed range
  ↓
Request deadline / memory / concurrency budget
```

**Tất cả con số là workload-specific**. Một product view 4 KiB có thể đặt cap 32 KiB; một báo cáo JSON 2 MiB phải có policy khác, không thể dùng chung một global cap tùy tiện.

### 8.2. Giới hạn raw bytes trước parser

```java
private static final int MAX_CACHE_BYTES = 32 * 1024;

static void checkLength(byte[] raw) {
    if (raw == null || raw.length == 0
            || raw.length > MAX_CACHE_BYTES) {
        throw new InvalidCachePayloadException("invalid payload size");
    }
}
```

Đoạn này kiểm tra bytes **đã được Redis client materialize vào heap**. Nó giúp không cấp phát/parse object graph quá lớn sau đó, nhưng không giới hạn network bytes ban đầu hoặc memory do client buffer. Đối với trust boundary nghiêm ngặt cần giới hạn cả **upstream writes, Redis max value sizing policy, connection buffer/deadline và request concurrency**.

### 8.3. JSON depth và duplicate fields

Payload nested rất sâu có thể gây stack/CPU pressure. JSON với keys trùng như `{"role":"viewer","role":"admin"}` có thể bị các parsers/validators diễn giải khác nhau; nếu policy phụ thuộc vào field, nên cấu hình reject duplicates hoặc xây schema/decoder xử lý đúng.

Giới hạn **depth/array elements/string length** trước hoặc trong parse; với Jackson, sử dụng `StreamReadConstraints` khi phiên bản hỗ trợ và kiểm thử mức giới hạn thực tế. Khi parse trên HTTP threads, đừng để một payload độc hại chiếm request thread vô thời hạn.

## 9. Jackson: tạo ObjectMapper riêng cho cache DTO

Một ứng dụng có thể dùng `ObjectMapper` riêng cho data cache, với các giới hạn chặt hơn so với JSON REST API. Đường đi này cố tình **không** bật Jackson default typing và **không** deserialize vào `Object.class`.

Ví dụ dựa trên Jackson phiên bản hỗ trợ `StreamReadConstraints` (các API được giới thiệu ở những phiên bản Jackson hiện đại; kiểm tra BOM của Spring Boot đang dùng):

```java
package example.cache;

import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;
import com.fasterxml.jackson.databind.ObjectWriter;

public final class ProductCacheCodec {
    public static final int MAX_BYTES = 32 * 1024;

    private final ObjectMapper mapper;
    private final ObjectReader reader;
    private final ObjectWriter writer;

    public ProductCacheCodec() {
        JsonFactory jsonFactory = JsonFactory.builder()
            .streamReadConstraints(StreamReadConstraints.builder()
                .maxNestingDepth(16)
                .maxStringLength(16_384)
                .maxNumberLength(64)
                .build())
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build();

        mapper = new ObjectMapper(jsonFactory)
            .configure(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, true)
            .configure(
                DeserializationFeature.FAIL_ON_TRAILING_TOKENS, true);

        reader = mapper.readerFor(ProductCacheDto.class);
        writer = mapper.writerFor(ProductCacheDto.class);
    }

    public ProductCacheDto decode(byte[] data) {
        if (data == null || data.length == 0 ||
                data.length > MAX_BYTES) {
            throw new InvalidCachePayloadException(
                "cache bytes outside allowed range");
        }
        try {
            ProductCacheDto dto = reader.readValue(data);
            if (dto == null) {
                throw new InvalidCachePayloadException(
                    "null cache DTO not allowed");
            }
            return dto;
        } catch (com.fasterxml.jackson.core.JsonProcessingException ex) {
            throw new InvalidCachePayloadException(
                "invalid product cache JSON", ex);
        } catch (java.io.IOException ex) {
            throw new InvalidCachePayloadException(
                "cannot decode product cache JSON", ex);
        }
    }

    public byte[] encode(ProductCacheDto dto) {
        try {
            byte[] bytes = writer.writeValueAsBytes(dto);
            if (bytes.length > MAX_BYTES) {
                throw new InvalidCachePayloadException(
                    "serialized cache DTO too large");
            }
            return bytes;
        } catch (com.fasterxml.jackson.core.JsonProcessingException ex) {
            throw new InvalidCachePayloadException(
                "cannot serialize product DTO", ex);
        }
    }
}
```

Với Java, `JsonProcessingException` trong một số Jackson versions là nhánh của `JacksonException`/`IOException`; nếu sử dụng catch multiple branches, trình biên dịch và API phiên bản thật phải được xác minh. Có thể gộp catch `IOException` cho các đường đọc, và `JsonProcessingException` cho write nếu signature phù hợp. **Ví dụ cần chạy unit test với BOM thực**, đặc biệt khi framework nâng cấp Jackson major.

### 9.1. Exception phân loại cache payload

```java
package example.cache;

public final class InvalidCachePayloadException
        extends RuntimeException {

    public InvalidCachePayloadException(String message) {
        super(message);
    }

    public InvalidCachePayloadException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
```

Không đưa **raw JSON, token, class name từ payload hoặc PII** vào message/metric label. Log có thể giữ cache region, hash của key không nhạy cảm, error type và correlation ID; dữ liệu payload cần xử lý riêng trong khu vực kiểm soát truy cập nếu bắt buộc forensic.

### 9.2. Vì sao giới hạn trong JsonFactory hữu ích?

- `maxNestingDepth` làm parser từ chối JSON quá sâu.
- `maxStringLength` giới hạn string content length; cần hiểu giới hạn theo code unit và Jackson version.
- `maxNumberLength` giới hạn chuỗi ký tự dùng để biểu diễn số.
- `STRICT_DUPLICATE_DETECTION` phát hiện duplicate JSON object field names ở parser.
- `FAIL_ON_UNKNOWN_PROPERTIES` tránh âm thầm bỏ qua fields lạ với DTO cố định.
- `FAIL_ON_TRAILING_TOKENS` tránh chấp nhận token dư phía sau payload hợp lệ.

Các giới hạn này **không** giới hạn tổng bytes khi Redis client đã nhận value, số elements trong mọi collections của domain hoặc số tasks parse đồng thời. Cần kết hợp raw length check, DTO constraints và bulkhead.

### 9.3. Jackson default typing cố ý không được bật

Đường decode chỉ dùng:

```java
reader = mapper.readerFor(ProductCacheDto.class);
```

Payload không được chọn `java.util.*` hoặc một class tùy ý chỉ bằng một field `@class`. Khi DTO có các trường interface/`Object` mà cần polymorphic decoding, hãy thiết kế lại schema với explicit variants; **đừng bật default typing trên global ObjectMapper** như giải pháp nhanh.

### 9.4. Nếu cần Java Time và custom modules?

DTO dùng epoch milliseconds để ví dụ tối giản. Nếu dùng `Instant`/`OffsetDateTime` trực tiếp, có thể cần `jackson-datatype-jsr310` và `JavaTimeModule` theo BOM. Chỉ đăng ký modules được kiểm soát; custom deserializer có thể có side effects hoặc mở rộng types được construct.

## 10. Kiểm tra business invariants sau khi parse

Một typed record vẫn có thể chứa:

```json
{
  "schemaVersion": 3,
  "tenantId": "tenantB",
  "productId": "P42",
  "displayName": "Bàn học",
  "price": -99999999,
  "sourceVersion": -1,
  "sourceUpdatedAtEpochMillis": 4102444800000
}
```

JSON này có thể parse thành Java record đúng type, nhưng **không hợp lệ** cho một request đang truy cập `tenantA`.

### 10.1. Validator nhận trusted lookup context

```java
package example.cache;

import java.time.Clock;
import java.time.Duration;
import java.util.Objects;

public final class ProductCacheValidator {
    private static final int SUPPORTED_SCHEMA = 3;
    private static final java.math.BigDecimal MAX_DISPLAY_PRICE =
        new java.math.BigDecimal("999999999999.99");
    private static final Duration HARD_AGE = Duration.ofSeconds(30);
    private static final Duration CLOCK_SKEW = Duration.ofSeconds(5);

    private final Clock clock;

    public ProductCacheValidator(Clock clock) {
        this.clock = clock;
    }

    public void validate(ProductCacheDto dto, ProductLookupKey expected) {
        if (dto == null || dto.schemaVersion() != SUPPORTED_SCHEMA) {
            throw new InvalidCachePayloadException("schema not supported");
        }
        if (!Objects.equals(dto.tenantId(), expected.tenantId())
                || !Objects.equals(dto.productId(), expected.productId())) {
            throw new InvalidCachePayloadException("cache scope mismatch");
        }
        if (dto.tenantId() == null || dto.tenantId().isBlank()
                || dto.productId() == null || dto.productId().isBlank()
                || dto.displayName() == null
                || dto.displayName().length() > 256) {
            throw new InvalidCachePayloadException("invalid DTO fields");
        }
        if (dto.price() == null || dto.price().signum() < 0
                || dto.price().compareTo(MAX_DISPLAY_PRICE) > 0
                || dto.price().precision() > 19
                || dto.price().scale() > 2
                || dto.sourceVersion() < 0) {
            throw new InvalidCachePayloadException("invalid numeric fields");
        }

        long now = clock.millis();
        long updated = dto.sourceUpdatedAtEpochMillis();
        if (updated <= 0
                || updated > now + CLOCK_SKEW.toMillis()
                || now - updated > HARD_AGE.toMillis()) {
            throw new InvalidCachePayloadException("cache age invalid");
        }
    }
}
```

`ProductLookupKey`:

```java
package example.cache;

public record ProductLookupKey(
    String tenantId,
    String productId
) {}
```

**HARD_AGE 30 giây chỉ là ví dụ cho data class này.** Nếu `sourceUpdatedAt` là thời điểm sản phẩm thực sự thay đổi, một sản phẩm ổn định trong nhiều ngày không nên bị từ chối chỉ vì `updatedAt` cũ; khi đó **phải phân biệt `sourceUpdatedAt` với `validatedAt/cacheCreatedAt` và dùng sourceVersion/TTL phù hợp**. Mẫu validator trên cố ý thể hiện giới hạn tuổi nghiêm ngặt, không phải semantics mặc định cho mọi product catalog.

### 10.2. Khi nào clock là input untrusted?

Giá trị `sourceUpdatedAtEpochMillis` trong payload có thể bị sửa bởi writer không đáng tin. Kiểm tra độ lệch thời gian giúp loại giá trị vô lý nhưng **không chứng minh payload còn fresh**. Một attacker có quyền ghi có thể đặt timestamp “now” cho dữ liệu cũ. Cần nguồn version/ACL hoặc integrity verification theo hợp đồng.

### 10.3. Giá không âm không có nghĩa giá đúng

`price = 250000` có thể đúng range nhưng khác giá đã chốt ở DB. Cache DTO nên dùng cho **display/read model** nếu policy cho phép; thao tác thanh toán phải xác minh giá/stock/quota ở authoritative boundary.

### 10.4. Tenant scoping sau parse là bắt buộc

Cache key bị xây sai có thể trả payload `tenantB` cho tenantA. Validator so `dto.tenantId` với **trusted tenant** từ authentication context là một defense-in-depth tốt, nhưng **không thay thế authorization**: người dùng tenantA vẫn có thể không được đọc P42.

## 11. Redis: dùng byte serializer và decode typed DTO

Để kiểm tra `byte[]` **trước khi JSON parse**, có thể dùng `RedisTemplate<String, byte[]>` với một value serializer giữ nguyên bytes. Ví dụ cấu hình Spring Data Redis:

```java
package example.cache;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.data.redis.serializer.RedisSerializer;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration
public class TypedProductRedisConfiguration {
    @Bean("productBytesRedisTemplate")
    public RedisTemplate<String, byte[]> productBytesRedisTemplate(
            RedisConnectionFactory connectionFactory) {
        RedisTemplate<String, byte[]> template = new RedisTemplate<>();
        template.setConnectionFactory(connectionFactory);
        template.setKeySerializer(new StringRedisSerializer());
        template.setValueSerializer(RedisSerializer.byteArray());
        template.setHashKeySerializer(new StringRedisSerializer());
        template.setHashValueSerializer(RedisSerializer.byteArray());
        template.afterPropertiesSet();
        return template;
    }
}
```

`RedisSerializer.byteArray()` là factory API có ở các phiên bản Spring Data Redis thích hợp; kiểm tra BOM của project trước khi copy. Với version không có API này, dùng serializer bytes tương đương được framework hỗ trợ; **đừng để default value serializer quay về JDK serialization** chỉ vì thiếu cấu hình.

### 11.1. Khoanh vùng namespace/version

```text
productView:v3:tenantA:P42
productView:v3:tenantB:P42
```

Key ở ví dụ mang tính minh họa. Production phải canonicalize/escape tenant/product IDs để tránh collision nếu IDs chứa `:` hoặc các ký tự phân cách; không dùng tenant do client tự khai.

Một helper đơn giản:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

static String encodeSegment(String value) {
    if (value == null || value.isBlank() || value.length() > 128) {
        throw new IllegalArgumentException("invalid cache-key segment");
    }
    return Base64.getUrlEncoder().withoutPadding()
        .encodeToString(value.getBytes(StandardCharsets.UTF_8));
}

static String key(ProductLookupKey lookup) {
    return "productView:v3:"
        + encodeSegment(lookup.tenantId()) + ":"
        + encodeSegment(lookup.productId());
}
```

Đây là một cách tạo **unambiguous segments**, không phải cơ chế mã hóa bảo mật. Base64URL có thể decode lại ID; không đưa secrets vào key. Với IDs Unicode, normalization/canonical form phải thống nhất giữa writers/readers.

### 11.2. Đường đọc qua codec và validator

```java
package example.cache;

import java.time.Duration;
import java.util.Optional;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductRedisCache {
    private final RedisTemplate<String, byte[]> redis;
    private final ProductCacheCodec codec;
    private final ProductCacheValidator validator;

    public ProductRedisCache(
            @Qualifier("productBytesRedisTemplate")
            RedisTemplate<String, byte[]> redis,
            ProductCacheCodec codec,
            ProductCacheValidator validator) {
        this.redis = redis;
        this.codec = codec;
        this.validator = validator;
    }

    public Optional<ProductCacheDto> get(ProductLookupKey lookup) {
        byte[] bytes = redis.opsForValue().get(key(lookup));
        if (bytes == null) {
            return Optional.empty();
        }
        try {
            ProductCacheDto dto = codec.decode(bytes);
            validator.validate(dto, lookup);
            return Optional.of(dto);
        } catch (InvalidCachePayloadException bad) {
            // Metric + safe eviction/quarantine (với concurrency guard).
            // KHÔNG trả DTO vừa parse bị lỗi.
            return Optional.empty();
        }
    }

    public void put(ProductLookupKey lookup, ProductCacheDto dto) {
        validator.validate(dto, lookup);
        byte[] bytes = codec.encode(dto);
        redis.opsForValue().set(key(lookup), bytes, Duration.ofSeconds(30));
    }
}
```

**Phạm vi code:** `key(lookup)` là helper ở trên (đưa vào class/utility theo project thực). Ví dụ bỏ qua auto-evict để không vô tình xóa value mới trong lúc race; phần 17 sẽ phân tích eviction atomic. `ProductCacheCodec` và `ProductCacheValidator` cần được đăng ký làm Spring beans hoặc inject từ configuration.

### 11.3. Không catch hết lỗi rồi giả rằng cache miss

Trong mẫu code, chỉ `InvalidCachePayloadException` được map thành miss. Redis timeout/connection lỗi sẽ **propagate** để tầng trên quyết định fallback theo source budget/security policy. Không dùng:

```java
// ANTI-PATTERN: che mọi lỗi thành cache miss và spam DB.
catch (Exception ignored) {
    return Optional.empty();
}
```

Một retry storm cache misses từ Redis outage có thể làm database sập. Cần phân biệt:

- Cache miss hợp lệ.
- Payload invalid/corrupted.
- Serializer incompatible.
- Redis transport timeout.
- Source DB error.
- Authorization error.

Mỗi loại có hành vi, metrics và retry policy khác nhau.

### 11.4. `Optional.empty()` không là source `NOT_FOUND`

Nếu value cache bị hỏng, return empty nghĩa **cache lookup miss**, không chứng minh sản phẩm không tồn tại. Loader tiếp theo phải truy vấn source có thẩm quyền khi được phép; **không negative-cache 404** chỉ vì JSON parse lỗi.

## 12. Spring Cache: kiểm tra default serializer và thứ tự advice

Khi sử dụng `RedisCacheManager` với Spring Cache, cần xác định **value serialization thực tế**. Tùy phiên bản và cấu hình, Redis cache defaults có thể sử dụng **JDK serialization cho values**; không nên dựa vào giả định “có Spring Cache nghĩa là JSON an toàn”.

### 12.1. Hai lớp không nên trộn

```text
@Cacheable("productViews")
   → Spring Cache abstraction
   → CacheManager / cache region
   → Redis value serializer hoặc Caffeine object reference
```

`@Cacheable` quyết định khi nào method được gọi. Nó **không tự** đảm bảo reader sẽ giới hạn payload bytes, không bật polymorphic typing, validate tenant/schema hoặc xử lý cache corruption.

### 12.2. Mỗi region nên có type/schema rõ

Với:

```text
productView:v3    → ProductCacheDto
categoryView:v2   → CategoryCacheDto
searchSummary:v4  → SearchResultDto
```

Tách serializers/cache regions có thể giảm nhu cầu serializer generic khôi phục `Object`. Nếu một `CacheManager` chung dùng generic serializer, phải xem type metadata/default typing/allowlist thực tế và khả năng đọc payload do những writers khác tạo.

**Tùy chọn thực tế:** Với dữ liệu cần kiểm soát chặt, sử dụng dedicated repository/RedisTemplate có **typed codec + validation** rõ như phần 11; Spring Cache `@Cacheable` chỉ phù hợp nếu serializer/validation/error handler có thể đảm bảo tất cả ranh giới.

### 12.3. Method cache có thể bỏ qua authorization trong body

```java
// ANTI-PATTERN:
@Cacheable(cacheNames = "productView", key = "#p0")
public ProductCacheDto read(String productId) {
    checkCurrentUserCanRead(productId); // Cache hit có thể bỏ qua method body.
    return repository.load(productId);
}
```

Đặt authentication/authorization ở boundary chạy trên **mọi request**, bên ngoài data-cache lookup, và kiểm thử cache hit với user không có quyền. Một DTO đúng schema vẫn có thể là dữ liệu nhạy cảm của tenant khác.

### 12.4. Lưu ý Spring AOP ordering

Nếu vừa gắn `@PreAuthorize` và `@Cacheable` trên cùng method, kết quả thực thi có thể phụ thuộc advisor ordering/proxy configuration; **đừng suy chắc permission check chạy trên cache hit** nếu chưa test. Tách method protected ở ngoài method cached, hoặc dùng kiến trúc enforcement khác rõ ràng.

## 13. Caffeine: không có byte deserialization nhưng vẫn có trust boundary

Caffeine local cache thường giữ **Java values đã được tạo trong JVM**, không deserialize Redis bytes ở chính thao tác cache hit. Điều đó giảm một nhóm rủi ro, **không làm Caffeine tự động an toàn**.

### 13.1. Caffeine value phải được xác thực trước khi đưa vào cache

```text
Redis raw bytes
    → validate typed JSON
    → ProductCacheDto
    → Caffeine.put(key, dto)
```

Nếu một loader đưa unvalidated object vào Caffeine trước khi check tenant/price/schema, các cache hits tiếp theo có thể bỏ qua toàn bộ validation. Tốt nhất **validate trước fill**, và nếu dữ liệu từ Redis có signature/version thì kiểm tra trước khi đưa vào L1.

### 13.2. Không cache Java object mutable chia sẻ giữa requests

```java
record ProductView(String id, String name, long version) {}
```

Immutable DTO ít nguy cơ bị thread khác sửa state bất ngờ hơn `Map<String,Object>` hoặc domain entity mutable. Nhưng immutable record vẫn có thể chứa reference tới `List`/`Map` mutable nếu không defensively copy.

### 13.3. Serialization nằm ở đường warm/refresh

Caffeine `AsyncLoadingCache` hoặc background refresh có thể gọi Redis/source và parse payload trên executor; errors/resource budgets vẫn phải được kiểm soát. Dùng bounded executor và bulkhead để một loạt entries lỗi không chiếm hết worker threads hoặc heap.

## 14. Validation trước cache put và sau cache read đều cần thiết

### 14.1. Write-time validation

Khi service lấy DB row, map sang DTO rồi cache:

```text
Database record / event
    → business mapping
    → validate DTO
    → serialize typed
    → enforce max value bytes
    → Redis SET with bounded TTL
```

Điều này giúp tránh self-poisoning. Nhưng service khác có thể ghi bypass hoặc Redis có data cũ, vì vậy **reader-side validation vẫn cần**.

### 14.2. Read-time validation

```text
Redis GET
    → check bytes
    → constrained typed parse
    → schema/domain/scope verification
    → freshness/version if required
    → optional L1 fill
```

Nếu cache hit ở Caffeine L1 đã được validate trước đó, không nhất thiết parse lại, nhưng **freshness/authorization** vẫn cần được enforce theo contract mới; một user vừa bị revoke không được tự động được cấp quyền từ body cache hit.

### 14.3. Vấn đề TOCTOU

Một entry `P42 v7` có thể hợp lệ tại thời điểm parse nhưng DB commit v8 ngay sau đó. Validation tại `t1` không bảo đảm dữ liệu còn mới ở `t2`. Với payment/stock/security-critical action, phải check source/transaction gần điểm thực thi, không chỉ dựa vào validation cache.

### 14.4. Boundary nên trả type có semantics

Không để một service nhận raw `Object`/`Map` từ Redis rồi tự cast:

```java
Object value = redisCache.get(key);
ProductCacheDto dto = (ProductCacheDto) value;
```

Với use case cần kiểm soát, endpoint nên nhận `ValidatedProductView` hoặc typed DTO sau khi đã đi qua codec/validator. Kết quả cache invalid là **MISS/INVALID**, không là một instance bị ép kiểu bất kỳ.

## 15. Integrity và authenticity: khi nào cần MAC hoặc AEAD?

Một cache payload có thể được đọc đúng kiểu, hợp lệ schema nhưng bị **một writer không được ủy quyền** thay đổi. Redis ACL, TLS, network segmentation và auth application là lớp bảo vệ đầu tiên; trong một số threat models còn cần xác minh **ai đã phát hành payload**.

### 15.1. Checksum không phải authentication

| Cơ chế | Kiểm tra được | Không tự bảo đảm |
| --- | --- | --- |
| CRC/checksum | Lỗi bit/hỏng ngẫu nhiên trong dữ liệu | Không chống chỉnh sửa có chủ đích |
| Hash SHA-256 không khóa | Payload có khớp hash đã lưu không | Attacker sửa được cả hash và payload |
| **HMAC** dùng secret key | Authenticity/integrity với bên không giữ key | Không bảo mật nội dung, không ngăn replay |
| **AEAD** (mã hóa có xác thực) | Bảo mật nội dung và integrity khi dùng nonce/key đúng | Không tự chứng minh business version còn mới |
| Redis ACL/TLS | Kiểm soát truy cập và bảo vệ đường truyền | Không xác minh mọi payload do writer hợp lệ đều đúng |

Không gắn HMAC vào mọi cache entry một cách máy móc: nó có chi phí key management, rotation, bytes và CPU. Dùng khi **threat model thực sự có người/ứng dụng có thể sửa cache nhưng không được phép phát hành dữ liệu cho reader**, và cơ chế authorization/ACL đơn thuần chưa đủ.

### 15.2. MAC phải bao phủ cả context

Một envelope minh họa:

```text
header:
  schemaVersion=3
  namespace=productView
  tenant=tenantA
  cacheKey=productView:v3:tenantA:P42
  keyId=active-2026-12
payload:
  {typed ProductCacheDto JSON}
tag:
  HMAC-SHA256(secret, canonical(header || payload))
```

**Canonical encoding** ở đây rất quan trọng: nếu app A và B khác cách sắp fields/escape Unicode, có thể verify fail dù dữ liệu tương đương. Hoặc dùng envelope định dạng binary có length-prefix rõ để tránh ambiguity. Không tự nối strings bằng `:` nếu các segments có thể chứa dấu phân cách.

Trước khi dùng payload:

1. Kiểm tra **raw envelope size cap**.
2. Xác định `keyId` chỉ từ một danh sách khóa hợp lệ, không cho payload chọn đường file/URL để tải khóa.
3. Verify MAC bằng comparison constant-time thích hợp.
4. Ràng buộc cache namespace/tenant/key từ **trusted lookup context** với những giá trị trong MAC.
5. Decode typed DTO, validate schema/domain/freshness/sourceVersion.

**Chống replay:** HMAC hợp lệ cho v7 vẫn hợp lệ sau khi DB commit v8. Cần revision/epoch, hard age và invalidation/source verification nếu freshness quan trọng.

### 15.3. AEAD nếu cần giữ bí mật dữ liệu trong cache

Nếu Redis do một nhóm vận hành khác quản trị hoặc snapshots được sao lưu ở nơi cần giảm khả năng đọc plaintext, có thể dùng envelope encryption/AEAD. Thiết kế phải bảo đảm:

- Nonce uniqueness theo thuật toán/key.
- Authenticated associated data (AAD) chứa scope/namespace/schema/key ID.
- Khóa nằm trong KMS/secret management, không hardcode source code.
- Rotation và hỗ trợ đọc old keys trong một khoảng migration.
- Không reuse nonce trong AES-GCM hay viết crypto primitive tùy tiện.

Mã hóa không thay authorization: người dùng cuối không được đọc `tenantB` ngay cả khi backend giải mã được payload bằng key hợp lệ.

### 15.4. Khi payload do chính writer hợp lệ tạo nhưng vẫn sai

Một service có Redis write permission và HMAC key có thể ghi cache `tenantA/P42` với price cũ hoặc không đúng schema. MAC verify thành công chứng minh payload do **một chủ thể có key** phát ra, không bảo đảm nghiệp vụ đúng. Đây là lý do vẫn cần type/schema/domain/version validation và kiểm thử writer.

## 16. Redis ACL, network, key namespaces và blast radius

Không nên xem Redis là “private nên mặc định tin cậy”. Trong một cụm dùng chung, nhiều services/teams có thể dùng cùng database/cluster.

### 16.1. Nguyên tắc quyền tối thiểu

Một ứng dụng đọc product DTO không cần quyền:

- `FLUSHALL`/`FLUSHDB` toàn instance.
- Sửa ACL/CONFIG hoặc quản lý replication.
- Ghi mọi namespace của tenant khác.
- Dùng Lua/functions/admin commands không cần thiết.

Trong Redis phiên bản hỗ trợ ACL key patterns và command permissions, cấu hình account theo service/namespace/nhóm commands; kiểm tra thực tế trên Redis version/Cluster topology và automation.

### 16.2. Không lấy prefix làm bảo mật duy nhất

`productView:v3:tenantA:P42` là namespace logic, **không tự tạo isolation**. Redis permissions cần được giới hạn ở server/ACL/network, và ứng dụng phải xây key từ trusted tenant:

```text
Authenticated tenant = tenantA
HTTP request says tenantB
→ Reject cross-tenant request
→ Không tra Redis key tenantB
```

Nếu application có quyền đọc toàn bộ Redis vì là backend quản trị, càng cần guard ở application để ngăn client chọn namespace bằng tham số.

### 16.3. Cùng Redis cluster, serializer khác nhau

Một service dùng JDK serializer với prefix `product:`, service khác dùng JSON serializer cũng dùng `product:`: key collision làm reader parse dữ liệu sai kiểu. **Schema/namespace version nên là một phần contract**; không rely vào class name runtime nằm trong payload.

### 16.4. Quyền ghi là một bề mặt an ninh

Một service có Redis `SET` trên namespace authorization decision có thể vô tình hoặc cố ý tạo `ALLOW`. Phân vùng quyền Redis giữa:

- Cache dữ liệu công khai.
- Cache dữ liệu theo tenant/user.
- Session/token/revocation state.
- Authorization decisions/policy facts.

Không đặt các secrets/tokens raw vào keys hoặc observability labels; Redis key names có thể bị truy vấn bởi những tool vận hành có quyền hạn khác nhau.

### 16.5. TLS và secret rotation

TLS bảo vệ dữ liệu trong transit khi topology yêu cầu, còn Redis AUTH/ACL kiểm soát client; cả hai cần secret rotation, connection timeout và audit. Không dùng credentials mặc định/hardcoded trong YAML example hoặc tài liệu đào tạo.

## 17. Payload hỏng: evict thế nào mà không xóa dữ liệu mới?

Giả sử request A đọc bytes xấu v3. Trong khi A đang parse:

```text
t1  A GET key → malformed payload X
t2  Writer B SET key → valid payload Y
t3  A bắt exception và DEL key
```

**DEL không có điều kiện sẽ xóa Y hợp lệ** do writer B vừa ghi. Lỗi “tự chữa cache poisoning” có thể tạo cache miss storm và phá reliability.

### 17.1. Lựa chọn an toàn hơn

- **Đánh dấu/đếm invalid** và bỏ qua payload cho request hiện tại, không nhất thiết xóa ngay.
- Nếu cần evict, **xóa có điều kiện** khi value/currentVersion/etag còn trùng bytes đã đọc; thao tác so và xóa phải atomic theo Redis semantics.
- Có thể dùng key generation mới (schema v4) thay vì delete hàng loạt.
- Giới hạn invalidation rate, dùng bounded repair workers.
- Quarantine thông tin tối thiểu có ACL/retention, không copy raw secrets vào log.

### 17.2. Atomic compare-and-delete minh họa

```lua
-- KEYS[1] = exact Redis cache key
-- ARGV[1] = raw value originally observed (bounded size)
-- Chỉ dùng cho Redis STRING values nhỏ, đã được giới hạn.
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

Với payload lớn, gửi bytes xấu lần thứ hai trong `ARGV` có chi phí network/buffer; có thể dùng version/etag/generation hoặc hash có kiểm soát khi threat model cho phép. Lua trên Redis Cluster phải thao tác key được khai báo đúng slot; không tự giả định atomic multi-key xuyên cluster.

**Giới hạn:** compare-delete tránh xóa một giá trị đã thay trong cùng key, nhưng **không bảo đảm ngăn ABA** nếu Y quay lại đúng bytes X, và không sửa nguồn bị đầu độc. Nếu cache là nguồn quyền/thanh toán, phải có validation/version gate riêng.

### 17.3. Quarantine không được trở thành “kho payload độc hại” công khai

Nếu cần lưu mẫu để forensic, dùng bucket có access policy, encryption/retention/quota và redaction phù hợp. Không viết toàn bộ payload Redis vào `WARN` logs, APM spans hoặc Slack notifications; đó có thể là dữ liệu cá nhân hoặc byte pattern gây lỗi parser/tool khác.

### 17.4. Không làm request tự sửa Redis bằng vô hạn retry

Nếu N requests cùng thấy value hỏng, chúng không nên đồng loạt:

```text
GET invalid
DEL
GET
fallback DB
SET
GET invalid again
...
```

Giữ repair side effects idempotent, per-key single-flight và limit theo dependency; quá nhiều “tự chữa” là một dạng cache stampede.

## 18. Cache miss fallback không được tạo thành source overload

Nếu hàng triệu keys không đọc được sau deploy serializer v3, tất cả readers cùng map “decode error → miss → DB query”, hệ thống nguồn có thể sập dù Redis còn UP.

### 18.1. Đếm các nguồn miss riêng

```text
MISS_ABSENT:           key không tồn tại
MISS_EXPIRED:          TTL hết (nếu nhận biết được)
MISS_SCHEMA:           payload schema cũ/không hỗ trợ
MISS_CORRUPT:          malformed/size/depth error
MISS_SCOPE:            tenant/resource mismatch
MISS_VERSION:          stale sourceVersion
ERROR_TRANSPORT:       Redis timeout/network
ERROR_POLICY:          không thể xác minh quyền
```

Không bắt buộc public API phải phơi các mã này; internal metrics/logs giúp phân biệt nguồn gốc và phản ứng.

### 18.2. Bulkhead và retry budget

Một cache miss vì payload hỏng chỉ nên gọi source nếu **còn deadline và capacity**. Khi không còn budget:

- Trả lỗi có kiểm soát theo API contract.
- Không tự tạo thread mới vô hạn.
- Không retry Redis/DB lồng nhau.
- Không serve stale cho security-critical data.
- Không negative-cache `NOT_FOUND` từ một lỗi parse/timeout.

Ví dụ cấu trúc:

```text
Cache read
  ├─ HIT_VALID             → return DTO
  ├─ MISS / INVALID        → try acquire source bulkhead
  │                          ├─ success: authoritative read → validate → fill
  │                          └─ reject/timeout: controlled error
  └─ REDIS_TRANSPORT_ERROR → circuit/fallback theo dependency policy
```

### 18.3. Giới hạn việc “thử lại cùng bad key”

Nếu lỗi do serializer mismatch, một key sẽ tiếp tục decode lỗi cho tới khi bị migrate/expire. Có thể dùng:

- Per-key bounded failure counters với TTL nhỏ.
- Quarantine/skip-and-repair queue có admission limit.
- Schema-version namespace migration.
- Fault flag để dừng sử dụng region bị hỏng có hệ thống.

Không giữ một mutable Java object chứa payload xấu trong Caffeine như “failure cache” không giới hạn; nó làm tăng heap và có thể tạo rò dữ liệu.

## 19. Schema evolution: rollout v2 → v3 không kích hoạt deserialization storm

Một deployment có application readers v2 và v3 chạy song song. Nếu v3 đổi cấu trúc DTO nhưng dùng chung key, các requests qua v2 có thể lỗi decode hoặc đọc sai fields.

### 19.1. Version namespace minh họa

```text
productView:v2:tenantA:P42
productView:v3:tenantA:P42
```

Kế hoạch có thể là:

1. Deploy v3 reader/writer sử dụng namespace v3, vẫn có đường đọc nguồn authoritative.
2. Stagger rollout để tránh đồng loạt cold misses.
3. Warm một **hot subset có kiểm soát** vào v3, bảo vệ DB bằng quotas.
4. Các pods cũ tiếp tục namespace v2 trong thời gian compatibility.
5. Quan sát v3 parse failures/hit rate/source QPS.
6. Sau khi ổn định và hết nhu cầu rollback, cho v2 expire/cleanup theo budget.

**Không** đồng loạt `FLUSHALL` hoặc preload mọi key chỉ để khớp serializer.

### 19.2. Reader chấp nhận nhiều versions?

Đôi khi có thể xây explicit migration:

```text
switch schemaVersion:
  2 → decode V2 DTO, validate V2, map sang V3
  3 → decode V3 DTO, validate V3
  other → invalid/unsupported
```

Nhưng parser vẫn phải biết một envelope **có giới hạn bytes/fields/depth** trước khi chọn codec; không biến `schemaVersion` thành Java class name. Mỗi version có validator và migration tests riêng.

### 19.3. Không decode “lenient rồi cast đại”

`FAIL_ON_UNKNOWN_PROPERTIES=false` có thể là lựa chọn có chủ đích cho một số forward-compatible payloads, nhưng với security-sensitive data nó có thể **bỏ qua fields quan trọng**. Quyết định chấp nhận unknown fields phải được chứng minh theo schema, không bật lenient toàn bộ để chặn lỗi deploy.

### 19.4. Rollback phải được tính trước

Nếu v3 writer ghi vào key v2 mà v2 reader không hiểu, rollback app có thể làm cache hỏng hàng loạt. Namespace/schema version và canary traffic giúp tách hai deployments; nhớ tính Redis memory khi v2/v3 cùng tồn tại.

## 20. Compression, decompression bombs và resource bounds

Một payload Redis có thể được nén để tiết kiệm bytes. Tuy nhiên **1 KiB compressed không đồng nghĩa 1 KiB sau giải nén**.

### 20.1. Không chỉ kiểm tra compressed bytes

```text
Redis bytes (compressed):  20 KiB
Decompressed JSON:        100 MiB
Parser working memory:    còn lớn hơn
```

Khi dùng compression:

- Giới hạn compressed input bytes.
- Giới hạn **decompressed output bytes** trong stream.
- Giới hạn expansion ratio khi phù hợp.
- Có decompression deadline/concurrency control.
- Sau decompression, tiếp tục JSON depth/field/DTO validation.

Đừng giải nén toàn bộ vào `ByteArrayOutputStream` không giới hạn rồi mới kiểm tra size; khi kiểm tra thì heap đã tiêu hết.

### 20.2. Server-side Redis limits khác application limits

Redis có những giới hạn kỹ thuật riêng theo version/kiểu dữ liệu, nhưng **một giới hạn tối đa của Redis STRING không phải quota hợp lý cho DTO 4 KiB**. Application cần cap thấp hơn nhiều theo use case và không để caller vô hạn bơm keys/large values.

### 20.3. Không bỏ qua collection cardinality

Một JSON có array 1.000.000 phần tử nhỏ có thể vẫn lọt qua giới hạn string length và nesting depth. Typed DTO nên có `maxItems` logic hoặc dùng streaming parser cắt khi vượt hạn mức; `List<?>` không giới hạn có thể gây OOM.

### 20.4. Budget theo throughput

Giả sử:

```text
1.000 concurrent requests cùng parse payload 32 KiB
→ Ít nhất ~31,25 MiB raw payload buffers,
   chưa tính Java objects, strings, Redis client buffers
```

Thêm parser allocations, GC và thread stacks có thể làm memory peak lớn. Giới hạn **parse concurrency**, cache stampede và inbound rate; cap bytes per item không bảo vệ toàn bộ heap khi số items đồng thời vô hạn.

## 21. Invalidation và TTL: payload đúng schema vẫn có thể stale

Rủi ro cache gồm ít nhất ba chiều riêng:

1. **Unsafe deserialization:** parser/type/object graph có thể bị lợi dụng hoặc gây DoS.
2. **Cache poisoning:** giá trị sai nghiệp vụ/tenant/key được đưa vào cache.
3. **Staleness:** dữ liệu từng đúng nhưng không còn đúng sau write/revoke.

Ví dụ:

```text
Cache ProductCacheDto tenantA/P42 v7
Source DB commit tenantA/P42 v8
JSON v7 hoàn toàn đúng schema và có HMAC hợp lệ
→ Nhưng response vẫn stale
```

### 21.1. Versioned fills và race condition

```mermaid
sequenceDiagram
    participant R as Cache loader
    participant C as Redis
    participant DB as DB
    participant W as Writer
    R->>DB: Load P42 v7
    DB-->>R: DTO v7
    W->>DB: Commit P42 v8
    W->>C: Invalidate P42
    R->>C: Put DTO v7 after invalidation
    Note over C: Typed JSON, vẫn stale!
```

Thêm `sourceVersion`, generation/key revision và atomic conditional write để không nhận writer cũ khi floor đã tăng. **Nếu key bị evict và floor mất**, cần nguồn revision có độ tin cậy cao hơn hoặc check trực tiếp DB. Serialization an toàn **không** giải quyết race này.

### 21.2. TTL hard upper bound

TTL Redis/Caffeine phải phù hợp freshness SLA. Với dữ liệu có TTL 30s, một app có thể vẫn đọc DTO stale do L1 TTL 5 phút nếu các tầng không phối hợp. Không để lớp cache dài hơn làm mất hiệu lực của một hard freshness bound.

### 21.3. Quyền truy cập là trường hợp đặc biệt

Một `ALLOW` cached trước khi revoke vẫn có thể là một JSON record hoàn toàn hợp lệ và signed. Điều đó **không cho phép** bỏ kiểm tra authorization revision/session epoch trên requests mới. Với nghiệp vụ nhạy cảm, online/source check tại điểm thực thi vẫn có thể cần.

## 22. Kiểm thử một typed codec bằng JUnit 5

Khi xây decoder có giới hạn, test phải chứng minh **từ chối đúng**, không chỉ xác nhận một JSON hợp lệ có thể đọc được. Ví dụ dưới đây dùng `ProductCacheCodec` và `ProductCacheDto` ở phần 7–9.

### 22.1. Round-trip đúng kiểu

```java
package example.cache;

import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ProductCacheCodecTest {
    private final ProductCacheCodec codec = new ProductCacheCodec();

    @Test
    void roundTripFixedDtoWithoutRuntimeClassMetadata() {
        ProductCacheDto input = new ProductCacheDto(
            3, "tenantA", "P42", "Bàn học",
            new BigDecimal("250000.00"), 8, 1781511000000L);

        byte[] encoded = codec.encode(input);
        ProductCacheDto decoded = codec.decode(encoded);

        assertEquals(input, decoded);
        String json = new String(encoded,
            java.nio.charset.StandardCharsets.UTF_8);
        assertFalse(json.contains("@class"));
    }
}
```

**Điều test chứng minh:** payload bình thường khôi phục đúng immutable DTO, không cần lưu tên Java class trong JSON. Nó **không** chứng minh tất cả inputs độc hại đều vô hại hoặc schema được bảo vệ khỏi modification; cần các test bên dưới.

**Cách sử dụng các đoạn test tiếp theo:** Các khối `@Test` ở mục 22.2–22.6 là **các method bổ sung bên trong class `ProductCacheCodecTest`**; dùng chung biến `codec` và imports ở 22.1, không đặt method đứng riêng ngoài class Java.

### 22.2. Từ chối quá giới hạn bytes

```java
@Test
void rejectOversizedBytesBeforeJsonParsing() {
    byte[] tooLarge = new byte[ProductCacheCodec.MAX_BYTES + 1];
    assertThrows(InvalidCachePayloadException.class,
        () -> codec.decode(tooLarge));
}
```

Test không cố tạo một payload có side effects. Nó chỉ xác minh code **không đưa một buffer vượt quota vào parser**. Đường Redis client vẫn có thể đã materialize buffer vào heap, cần memory/network budgets ở lớp ngoài.

### 22.3. Từ chối duplicate fields

```java
@Test
void rejectDuplicateJsonKeys() {
    String json = """
        {"schemaVersion":3,"schemaVersion":4,
         "tenantId":"tenantA","productId":"P42"}
        """;

    assertThrows(InvalidCachePayloadException.class,
        () -> codec.decode(json.getBytes(
            java.nio.charset.StandardCharsets.UTF_8)));
}
```

Điểm kiểm tra là parser đã bật `STRICT_DUPLICATE_DETECTION`. JSON chứa duplicate fields có thể bị một số parsers đọc theo "first wins" hoặc "last wins"; với dữ liệu an ninh, không nên để hai tầng đưa ra hai kết luận khác nhau.

### 22.4. Từ chối unknown fields

```java
@Test
void rejectUnexpectedJsonField() {
    String json = """
        {"schemaVersion":3,"tenantId":"tenantA",
         "productId":"P42","displayName":"Bàn học",
         "price":250000,"sourceVersion":8,
         "sourceUpdatedAtEpochMillis":1781511000000,
         "unexpectedFlag":true}
        """;
    assertThrows(InvalidCachePayloadException.class,
        () -> codec.decode(json.getBytes(
            java.nio.charset.StandardCharsets.UTF_8)));
}
```

Nếu có yêu cầu forward compatibility, thay chính sách "deny unknown" bằng một **schema evolution policy explicit**, không tắt mọi validation.

### 22.5. Từ chối non-JSON và trailing content

```java
@Test
void rejectMalformedAndTrailingPayloads() {
    assertThrows(InvalidCachePayloadException.class,
        () -> codec.decode("{not-json".getBytes(
            java.nio.charset.StandardCharsets.UTF_8)));

    String trailing = """
        {"schemaVersion":3,"tenantId":"tenantA",
         "productId":"P42","displayName":"X",
         "price":1,"sourceVersion":1,
         "sourceUpdatedAtEpochMillis":1781511000000} true
        """;
    assertThrows(InvalidCachePayloadException.class,
        () -> codec.decode(trailing.getBytes(
            java.nio.charset.StandardCharsets.UTF_8)));
}
```

### 22.6. Test quá sâu

Không cần một chuỗi lớn hoặc payload khai thác:

```java
@Test
void rejectOverlyDeepJson() {
    String deep = "[".repeat(25) + "1" + "]".repeat(25);
    assertThrows(InvalidCachePayloadException.class,
        () -> codec.decode(deep.getBytes(
            java.nio.charset.StandardCharsets.UTF_8)));
}
```

Mẫu này kiểm tra một parser cap `maxNestingDepth=16`. Nó có thể bị từ chối thêm vì top-level DTO yêu cầu object, nhưng mục đích là **parser không được cố nạp cấu trúc vượt ngưỡng**; test thêm exception cause/class hoặc parser-specific unit test nếu muốn chứng minh chính xác giới hạn depth được kích hoạt.

## 23. Kiểm thử validator: parse thành công vẫn phải từ chối dữ liệu sai

Thử tenant mismatch với một DTO hoàn toàn hợp lệ kiểu Java:

```java
package example.cache;

import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ProductCacheValidatorTest {
    private final Clock clock = Clock.fixed(
        Instant.parse("2026-12-05T10:00:00Z"), ZoneOffset.UTC);
    private final ProductCacheValidator validator =
        new ProductCacheValidator(clock);

    private ProductCacheDto dto(String tenant, String product, long version) {
        return new ProductCacheDto(
            3, tenant, product, "Bàn học",
            new BigDecimal("250000.00"), version,
            clock.millis() - 1_000L);
    }

    @Test
    void rejectCrossTenantCacheEntry() {
        ProductCacheDto fromTenantB = dto("tenantB", "P42", 8);
        assertThrows(InvalidCachePayloadException.class,
            () -> validator.validate(
                fromTenantB, new ProductLookupKey("tenantA", "P42")));
    }

    @Test
    void rejectWrongResourceIdentity() {
        ProductCacheDto fromP43 = dto("tenantA", "P43", 8);
        assertThrows(InvalidCachePayloadException.class,
            () -> validator.validate(
                fromP43, new ProductLookupKey("tenantA", "P42")));
    }

    @Test
    void rejectUnsupportedSchemaVersion() {
        ProductCacheDto wrong = new ProductCacheDto(
            999, "tenantA", "P42", "Bàn học",
            new BigDecimal("250000.00"), 8, clock.millis());
        assertThrows(InvalidCachePayloadException.class,
            () -> validator.validate(
                wrong, new ProductLookupKey("tenantA", "P42")));
    }

    @Test
    void rejectNegativeBusinessValue() {
        ProductCacheDto negativePrice = new ProductCacheDto(
            3, "tenantA", "P42", "Bàn học",
            new BigDecimal("-1.00"), 8, clock.millis());
        assertThrows(InvalidCachePayloadException.class,
            () -> validator.validate(
                negativePrice, new ProductLookupKey("tenantA", "P42")));
    }
}
```

### 23.1. Test với Clock cố định

Inject `Clock` giúp kiểm tra hard-age/future-skew có tính quyết định, tránh `Thread.sleep` và trôi thời gian của CI.

```java
@Test
void rejectExpiredValidationTimestamp() {
    ProductCacheDto old = new ProductCacheDto(
        3, "tenantA", "P42", "Bàn học",
        new BigDecimal("250000.00"), 8,
        clock.millis() - java.time.Duration.ofMinutes(2).toMillis());

    assertThrows(InvalidCachePayloadException.class,
        () -> validator.validate(
            old, new ProductLookupKey("tenantA", "P42")));
}
```

Trong một hệ thực, nên dùng `validatedAt` hoặc `cacheEntryCreatedAt` để đo tuổi cache nếu đó là hợp đồng; `sourceUpdatedAt` có thể rất cũ cho dữ liệu ít thay đổi. Đừng dùng test này để biện minh reject mọi product chưa sửa trong 30 giây.

### 23.2. Không quên “semantic schema”

Các test đáng có:

- `sourceVersion` lớn/âm/đột nhiên giảm sau restart/failover.
- `price` có quá nhiều digits/scale hoặc overflow khi tính toán downstream.
- `displayName` cực dài, Unicode edge cases và output escaping.
- Enum values không được hỗ trợ; `null` cho fields bắt buộc.
- Vài resource IDs khác nhau cùng canonical key do normalize sai.
- Tenant ID giống nhưng caller có role/action khác.
- Fields khác nhau giữa schema versions.
- Timestamp trong tương lai hoặc lệch clock.

Không chỉ assert `JsonParseException`; phải assert **application không dùng result sai**.

## 24. Integration test Redis/Spring Cache: lưu bytes sai có kiểm soát

Một test environment có Redis riêng có thể mô phỏng:

```text
1. Cache valid DTO v3 under tenantA/P42.
2. Reader decodes + validates → HIT_VALID.
3. Test writer overwrites same key with malformed JSON bytes.
4. Reader returns MISS_INVALID and records metric.
5. Source fallback reads authoritative P42 under quota.
6. Reader does not return prior malformed data as Product DTO.
7. Cache repair does not delete a newer good value concurrently.
```

### 24.1. Không thực hiện trên Redis dùng chung production

Thử nghiệm ghi payload không hợp lệ có thể gây downtime nếu dùng sai namespace. Dùng Testcontainers/Redis test instance hoặc namespace riêng, credentials giới hạn và test data giả.

### 24.2. Test framework thực sự nhận đúng value serializer

Nếu `RedisCacheManager` dùng default JDK serializer trong cấu hình mà nhóm tưởng là typed JSON, unit test gọi trực tiếp `ProductCacheCodec` **không phát hiện** điều đó. Cần integration test:

- Spring context inject đúng `CacheManager`/RedisTemplate beans.
- Redis value bytes có định dạng dự kiến.
- Một payload Java serialization legacy không được đi qua typed parser như object hợp lệ.
- Type metadata bất ngờ không được cho phép tạo arbitrary types.
- Error path không trả `ALLOW` cho endpoint nhạy cảm.
- PII không xuất hiện trong logs khi decode lỗi.

### 24.3. Cache hit phải được kiểm tra authorization

Test hai users:

```text
User A được phép đọc D42
→ GET D42 lần đầu, cache body được fill

User B không được phép đọc D42
→ GET D42, body cache hit
→ MUST DENY theo chính sách
```

Đây là lỗi thuộc **Spring cache advice/authorization boundary**, không chỉ parser. Payload DTO hợp lệ không khiến B có quyền.

### 24.4. Test bị đầu độc bởi cùng key

```text
tenantA / P42: valid payload for tenantA
tenantB / P42: valid payload for tenantB
```

Kiểm tra:

- Keys khác nhau theo trusted tenant.
- Nếu cố tình chèn bytes tenantB vào key tenantA, validator từ chối.
- Không dùng caller-supplied tenant để bypass.
- Không log toàn bộ payload trong error.
- Source fallback truy vấn đúng tenant, không leak.

## 25. Ma trận kiểm thử bảo mật và độ ổn định

| Tình huống | Đường thử | Kết quả mong đợi |
| --- | --- | --- |
| Typed DTO bình thường | Encode/decode roundtrip | Đúng type và fields |
| Null/empty raw bytes | Cache read | MISS_INVALID, không parse |
| Byte buffer vượt cap | Decode | Reject trước parser |
| JSON sai syntax | Decode | Reject, metric invalid |
| Duplicate JSON keys | Parser strict | Reject, không có “first/last wins” ambiguity |
| Unknown field | Typed DTO strict | Reject hoặc explicit version policy |
| Extra trailing JSON token | Parser strict | Reject |
| Nested JSON sâu | Parse constraints | Reject trong bound |
| String cực dài | Parser/validator | Reject, tránh memory explosion |
| Huge array | Domain max-items | Reject, không OOM |
| Number length lớn | Parse constraints | Reject |
| Polymorphic `@class` | Typed DTO reader | Không khôi phục arbitrary Java class |
| JDK serialized bytes | Typed JSON cache | Reject, không gọi ObjectInputStream |
| Wrong tenant in value | Validator | Reject, không leak cross-tenant |
| Wrong resource ID | Validator | Reject, không trả nhầm object |
| Unsupported schema version | Validator | MISS_SCHEMA/controlled migration |
| Negative price/version | Business constraints | Reject |
| Value stale sau source update | Version/freshness check | Không coi stale là valid |
| Auth revoked giữa cache hits | Security guard | DENY dù body còn cache |
| Redis timeout | Redis client | Phân loại transport error; không ALLOW mù |
| 1.000 invalid keys cùng lúc | Bulkhead/load test | Origin QPS trong budget |
| Redis key overwritten lúc invalid delete | Compare-delete | Không xóa value mới |
| Snapshot import legacy | Migration | Không deserialize native graph |
| 2 app versions đọc cùng key | Staged rollout | Namespace/schema không conflict |
| Caffeine L1 giữ DTO cũ | Version/TTL enforcement | Không vượt freshness SLA |
| Cross-JVM cache invalidation | Concurrent writes | Không stale overwrite |
| Redis ACL user test | Least privilege | Không được ghi ngoài namespace |
| Replay old signed payload | Version check | MAC đúng nhưng stale bị từ chối |
| Compression ratio bất thường | Streaming decompressor | Giới hạn output bytes/CPU |
| Secret trong cache key/error | Log inspection | Không rò token/PII |
| Rollback serializer | Test mixed readers | Không miss storm quá source capacity |

### 25.1. Đặt tiêu chí nghiệm thu có thể đo

Không chỉ nói “deserialize an toàn”. Ví dụ:

```text
Product DTO encoded bytes:            <= 32 KiB
JSON nesting depth:                   <= 16
Known schema versions:                3 (hoặc migration explicit)
Invalid payload to backend:           không tạo value được dùng
Cross-tenant mismatch:                0 cache hit được phục vụ
Unbounded retry on invalid payload:   không có
Data cache hit bypassing authz:       không có
Origin calls on a cold region:        theo source bulkhead/quota
```

Đó là **ví dụ tiêu chí dành cho bài thực hành**. Production phải chọn limits dựa trên legitimate payload distributions, load test và risk assessment.

### 25.2. Fuzz/property-based testing

Có thể sinh input ngẫu nhiên có giới hạn:

- Random UTF-8 bytes, truncated JSON.
- Fields null, duplicate, unknown, out-of-range.
- Deep nesting ở sát ngưỡng cho phép.
- List length boundary: `MAX_ITEMS-1`, `MAX_ITEMS`, `MAX_ITEMS+1`.
- Schema/version combinations.

Fuzzer cần **giới hạn thời gian/bộ nhớ và không dùng payload tấn công thực tế**. Assert decoder không gây indefinite hang, không leak exceptions chứa raw bytes, không trả value chưa validate, và cleanup resources đúng.

## 26. Observability: phân biệt lỗi serializer với cache miss thông thường

### 26.1. Metrics đề xuất

```text
cache_deserialize_total{cache_name,outcome=ok|invalid|error}
cache_payload_bytes{cache_name}
cache_schema_unsupported_total{cache_name,schema_version}
cache_scope_mismatch_total{cache_name}
cache_integrity_verify_total{cache_name,outcome}
cache_payload_repair_total{cache_name,outcome}
cache_read_transport_error_total{cache_name}
cache_fallback_total{dependency,reason}
cache_fallback_rejected_total{dependency,reason}
cache_source_load_duration_seconds{dependency}
cache_source_inflight{dependency}
cache_source_bulkhead_rejected_total{dependency}
cache_hit_total{cache_name,tier}
cache_eviction_total{cache_name,reason}
cache_stale_reject_total{cache_name}
cache_cache_poisoning_alert_total{region}
api_request_duration_seconds{route}
```

Đây là **tên metric tự đề xuất**, không phải Spring/Redis tự tạo toàn bộ. Chọn labels cardinality thấp; **không** gắn raw Redis key, tenant/user ID nhạy cảm, access token hoặc payload JSON vào nhãn.

### 26.2. Alert theo tỷ lệ và tác động

| Tín hiệu | Ý nghĩa có thể | Hành động đầu tiên |
| --- | --- | --- |
| Deserialize invalid tăng đột ngột | Schema mismatch, poisoning hoặc rollout lỗi | Kiểm tra region/version/release |
| Scope mismatch | Key collision, bug routing, cross-tenant attempt | Xử lý như security incident |
| Parser p99 tăng | Payload lớn, CPU/heap pressure | Throttle, kiểm tra caps và worker pool |
| Cache miss+DB QPS cùng tăng | Serializer rollout gây cold region | Bật source gate, pause warm |
| Unknown schema tăng một region | Mixed app versions hoặc legacy data | Namespace migration/rollback |
| Redis ACL denied commands | Quyền client sai hoặc suspicious activity | Kiểm tra credentials và audit |
| Valid HMAC nhưng stale version | Replay/cache race hoặc invalidation lag | Source/version reconciliation |
| Too many invalidations | Thao tác repair cạnh tranh | Rate limit/quarantine |

### 26.3. Log có cấu trúc nhưng không phơi payload

```text
event=cache_deserialize_rejected
cache_region=productView_v3
reason=SCHEMA_UNSUPPORTED
safe_key_fingerprint=...
correlation_id=...
payload_bytes=...
release_version=...
```

`safe_key_fingerprint` cần xây từ HMAC/opaque identifier có key phù hợp nếu key chứa dữ liệu nhạy cảm; một hash không khóa của ID dễ đoán có thể bị brute-force. Không log tên Java classes do payload tự cung cấp dưới dạng unescaped string vào dashboard.

### 26.4. Không lấy “zero errors” làm bằng chứng chắc chắn an toàn

Không thấy `deserialize_invalid_total` có thể vì metric chưa instrument đường RedisTemplate khác, Spring Cache interceptor swallowed exceptions hoặc dữ liệu chưa gặp payload lạ. Cần test mọi cache regions/serializers và review permissions theo version.

## 27. Sự cố cache poisoning: runbook 12 bước

**Bước 1 — Xác định blast radius.** Region/namespace nào, Redis instance nào, app versions nào, những tenants/resources/actions nào bị ảnh hưởng?

**Bước 2 — Phân loại tác động.** Có dấu hiệu RCE/DoS, cross-tenant data leak, unauthorized ALLOW hay chỉ schema migration lỗi? Không tự gọi mọi parse error là “bị tấn công”.

**Bước 3 — Bảo vệ quyền và dữ liệu.** Với action nhạy cảm, chuyển sang authoritative verification/fail-closed theo policy, ngăn dùng affected cache region khi chưa xác minh.

**Bước 4 — Giới hạn tải.** Khi bypass cache, source QPS có thể tăng mạnh. Bật bulkhead, request deadlines, load shedding, tắt prewarm và hạn chế retries.

**Bước 5 — Chặn writer xấu.** Thu hồi/đổi Redis credentials bị lộ, khóa write path hoặc tắt deployment/feature gây sai; làm theo incident process của tổ chức.

**Bước 6 — Thu thập bằng chứng an toàn.** Ghi metrics/logs/safe fingerprints/correlation IDs, giới hạn truy cập forensic payload và tránh deserialize thêm dữ liệu độc hại bằng tool không phù hợp.

**Bước 7 — Kiểm tra serializer thật.** Spring Cache/RedisTemplate hiện dùng loại nào, có `ObjectInputStream`/default typing/custom type resolver không?

**Bước 8 — Xác minh dữ liệu nguồn.** Kiểm tra DB/source facts và sourceVersion, không tái fill từ cache copy chưa đáng tin.

**Bước 9 — Khoanh vùng cache keys.** Xóa có điều kiện hoặc chuyển namespace generation; không `FLUSHALL` Redis shared nếu chưa có kế hoạch tải.

**Bước 10 — Khôi phục theo đợt.** Dùng typed codec, limits, validation, canary và bounded warm-up; so tỷ lệ invalid, source QPS, p99, schema mismatch.

**Bước 11 — Đánh giá bảo mật.** Nếu có bằng chứng payload dẫn tới unauthorized access/execution, kích hoạt security incident response, credential rotation và phân tích hệ thống liên quan.

**Bước 12 — Ngăn tái diễn.** Thêm unit/integration regression tests, serializer contract tests, Redis ACL, schema version, code ownership và alerting theo region.

### 27.1. Vì sao không xóa sạch cache rồi mở mọi requests ngay?

Một region lớn mất cache đồng loạt có thể làm source nhận hàng nghìn misses/s; nếu source không chịu được, quá trình “chữa serializer” sẽ gây outage thứ hai. Khôi phục theo **staged rollout, bounded loader và hot-set warm** chỉ sau khi data contract đã được sửa.

### 27.2. Cache hỏng có thể là bằng chứng xâm nhập

Đừng sửa/overwrite mọi key trước khi triage nếu có dấu hiệu attacker ghi được Redis. Nhưng cũng không giữ payload độc hại ở vị trí phục vụ production. Cần tách **forensic preservation** có quyền truy cập thích hợp khỏi **operational quarantine/eviction**.

## 28. Bài thực hành: chuyển một cache Java object sang typed DTO

### 28.1. Bối cảnh

Một ứng dụng có:

```text
Spring Boot API
Spring Cache + Redis shared
Caffeine local cache
ProductView read model
Multi-tenant data
PostgreSQL source
```

Ứng dụng legacy cache Java entities bằng một serializer generic, chưa có schema version, chưa kiểm tra tenant trong payload và xử lý mọi Redis exception như `cache miss`. Khi rollout hoặc có bytes lỗi, DB tăng tải đột biến.

Mục tiêu là tạo **typed cache region v3**, với validation rõ ràng và khôi phục có kiểm soát.

### 28.2. Các bước triển khai

1. **Khảo sát writers/readers thực tế:** endpoint, scheduled job, Spring Cache, RedisTemplate, manual scripts, version đang chạy.
2. **Chọn DTO cố định:** `ProductCacheDto` với những fields tối thiểu, không lưu JPA proxy/domain entity.
3. **Chọn schema version:** namespace `productView:v3`, document compatibility/rollback.
4. **Xác định trust boundary:** khi nào request input có thể vào key hoặc value; trusted tenant lấy ở đâu.
5. **Cấu hình typed Jackson codec:** không default typing, limit bytes/depth/string/number, reject unexpected fields.
6. **Cấu hình RedisTemplate value bytes:** không dựa vào default JDK serialization.
7. **Viết validator:** schema, price, productId, tenantId, sourceVersion, hard age theo domain.
8. **Đặt authorization guard:** cache body hit không thể vượt quyền người dùng.
9. **Xử lý errors phân loại:** MISS, INVALID, TIMEOUT, SOURCE_ERROR, DENY.
10. **Nguồn read có bulkhead:** tránh decode failures biến thành DB stampede.
11. **Cache writer:** validate trước put; serializer encode có byte cap và TTL.
12. **Phòng stale fill:** dùng sourceVersion/min generation, compare/write atomic nếu cần.
13. **Kiểm thử Redis ACL:** account ứng dụng không được sửa namespace/session/admin commands ngoài quyền.
14. **Dùng test Redis riêng:** inject JSON malformed, oversized, tenant mismatch và legacy bytes.
15. **Chạy rollout canary:** không chuyển mọi pods/caches cùng lúc; quan sát Redis error/p99 và source QPS.
16. **Kiểm tra rollback:** v2/v3 không dùng chung keys gây decode errors.
17. **Tạo incident playbook:** kill switch region, quarantine và bounded recovery.

### 28.3. Tiêu chí nghiệm thu

| Hạng mục | Điều kiện đạt |
| --- | --- |
| Typed reader | Không khôi phục Java class theo type id payload |
| Resource bounds | Bytes/depth/string/collection count có giới hạn |
| Schema | Version không hỗ trợ bị từ chối/migrate explicit |
| Scope | DTO sai tenant/resource không bao giờ được trả |
| Business rules | Price/version/timestamps hợp lệ theo domain |
| Authorization | User không có quyền bị từ chối dù data cache hit |
| Error handling | Parse error khác Redis timeout; không auto ALLOW |
| Load control | 1.000 corrupted keys không làm source vượt quota |
| Concurrency | Repair không xóa một newer valid value |
| Redis security | Least privilege, TLS/secrets và namespace isolation |
| Observability | Invalid causes, source fallback, p99 và stale tracked |
| Rollout | Canaries và mixed versions hoạt động theo contract |
| Recovery | Có kill switch, staged warm và audit của incident |

### 28.4. Bài tập suy luận

Giả sử:

```text
Incoming requests:           3.000/s
Cache hit normally:          96%
Source read budget:          500/s
Deploy thay serializer:
  60% cache entries không decode được
```

Nếu bỏ qua cache-layer nuances, số source reads trước rollout:

\[
3.000 \times (1 - 0{,}96) = 120 \text{ reads/s}
\]

Sau deploy, **không thể chỉ nhân 60% của requests thành source reads một cách vô điều kiện**: cần biết phần keys hỏng có nằm trong 96% hits, tần suất lặp lại, khi nào repair thành công và single-flight hoạt động không. Nhưng nếu phần lớn hot hits bỗng thành invalid, source demand có thể **vượt 500/s**, nên phải lên kế hoạch rollout/bulkhead trước.

**Câu hỏi:** Nếu code `catch(Exception) -> cache miss`, điều gì xảy ra khi Redis network timeout trên cả 12 instances?

*Đáp án định hướng:* requests có thể đồng loạt fallback DB, lặp retries và tạo source overload; cần phân loại transport vs invalid, circuit/bulkhead, retry budget và controlled errors.

### 28.5. Không trộn correctness test với security exploit test

Để chứng minh data path an toàn, **không cần dựng gadget chain/RCE payload**. Thay vào đó:

- Chứng minh decoder **không** dùng unbounded native deserialization.
- Kiểm tra ObjectMapper đã cấu hình typed DTO, no arbitrary type selection.
- Fuzz malformed/deep/oversized payloads với resource limits.
- Integration test boundary Redis/Spring/cache hit/authz.
- Kiểm tra library inventory và security advisories trong quy trình QA.

Nếu nhóm security có chương trình pentest riêng, test nâng cao phải nằm trong môi trường được cho phép và có quy trình xử lý sự cố, không đưa payload nguy hiểm vào Redis production.

## 29. Checklist an toàn trước khi bật Redis cache trong production

- [ ] **Trust boundary:** Xác định mọi writer, reader và nguồn bytes của mỗi cache region.
- [ ] **Serializer inventory:** Không còn JDK native deserialization không kiểm soát ở đường Redis untrusted.
- [ ] **Polymorphism:** Không dùng Jackson default typing/unbounded `Object.class` để đọc type ids từ payload.
- [ ] **DTO:** Các regions có schema/DTO cố định và không dùng JPA entity/proxy tùy tiện.
- [ ] **Limits:** Có max bytes, nesting depth, string/number length, collection count và parse concurrency.
- [ ] **Validation:** Fields, enums, business ranges, schemaVersion và canonical IDs được kiểm tra.
- [ ] **Tenant:** Cache key và DTO được so với trusted tenant/resource/request scope.
- [ ] **Authz:** Cache hit vẫn phải đi qua permission guard, không phụ thuộc cache method body.
- [ ] **Freshness:** TTL, sourceVersion, invalidation và hard stale bound phù hợp.
- [ ] **Integrity:** Nếu threat model cần HMAC/AEAD, key management và replay control đã được thiết kế.
- [ ] **Redis access:** ACL/credentials/network/TLS được giới hạn theo service và namespace.
- [ ] **Error taxonomy:** Invalid payload, Redis timeout, source unavailable và business NOT_FOUND không bị trộn.
- [ ] **Fallback:** Có source bulkhead, timeout, single-flight và retry budget.
- [ ] **Repair:** Conditional delete/quarantine không xóa một value mới do race.
- [ ] **Migration:** Namespace schema-versioned, canary, rollback và source capacity đã tính.
- [ ] **Tests:** Có JUnit typed codec, validator, Redis integration, cross-tenant, cache-hit authz.
- [ ] **Observability:** Counters/alerts invalid payload, schema mismatch, security scope mismatch và source QPS.
- [ ] **Secrets:** Không ghi payload/raw token/PII vào logs, metrics labels hoặc Redis keys dễ bị liệt kê.
- [ ] **Operations:** Có incident runbook và cách dừng/shed vùng cache bị poisoning.
- [ ] **Review:** Các dependency/parser/JDK versions được theo dõi và cập nhật security fixes theo quy trình.

**Checklist không thay thế code review hoặc security assessment.** Một typed JSON DTO và 32 KiB cap là khởi đầu hợp lý cho ví dụ sản phẩm, nhưng không thể coi là bảo đảm tuyệt đối trước mọi lỗi parser/provider.

## 30. Những sai lầm thường gặp

**Sai lầm 1: “Redis nằm trong VPC nên mọi bytes đều đáng tin.”** Internal jobs, shared services, credentials, imports và bugs vẫn có thể tạo dữ liệu không mong đợi.

**Sai lầm 2: “Đọc `ObjectInputStream` rồi cast về DTO là an toàn.”** Side effects/deserialization xảy ra trước cast.

**Sai lầm 3: “`Serializable` nghĩa là đúng chuẩn cho Redis.”** Java native serialization mang object graph/class compatibility và rủi ro riêng.

**Sai lầm 4: “ObjectInputFilter cho phép deserialize mọi input từ Internet.”** Filter là defense-in-depth; ưu tiên typed DTO/schema.

**Sai lầm 5: “JSON không thể gây bất kỳ lỗi bảo mật nào.”** JSON parser và polymorphic type selection vẫn có thể tạo DoS hoặc object types ngoài ý muốn.

**Sai lầm 6: “Bật default typing toàn ObjectMapper là cách sửa Redis deserialize tốt nhất.”** Type id từ payload có thể mở rộng attack surface; không chọn arbitrary types.

**Sai lầm 7: “Có `@class` trong JSON thì chắc chắn server RCE.”** Tác động phụ thuộc config/classpath; phải tránh unbounded type selection nhưng không thổi phồng bằng kết luận không được chứng minh.

**Sai lầm 8: “`GenericJackson2JsonRedisSerializer` luôn an toàn hoặc luôn nguy hiểm.”** Phải kiểm tra phiên bản, type metadata, validator và trust boundary thực tế.

**Sai lầm 9: “Record immutable nghĩa payload đã được xác thực.”** Record có thể có giá âm, tenant sai, timestamp future hoặc null.

**Sai lầm 10: “Parse JSON thành công nghĩa dữ liệu business đúng.”** Type parsing khác schema/domain/source validation.

**Sai lầm 11: “Chỉ validate trước cache put, không cần khi get.”** Redis có nhiều writers và có thể chứa legacy/corrupt payload.

**Sai lầm 12: “Chỉ validate sau JSON parse, không cần byte cap.”** Large payload có thể làm parser cấp phát/CPU quá nhiều.

**Sai lầm 13: “Byte cap 32 KiB nghĩa JVM chắc không OOM.”** Nhiều concurrent requests, decompression và object allocations vẫn có thể làm heap tăng.

**Sai lầm 14: “Depth cap 16 tự giới hạn mọi array length.”** Nested depth và collection cardinality khác nhau.

**Sai lầm 15: “JSON duplicate fields không có ảnh hưởng.”** Các parsers có thể giải thích khác nhau, dẫn tới policy confusion.

**Sai lầm 16: “Tắt unknown-field rejection là cách migrate schema an toàn cho mọi region.”** Fields không hỗ trợ cần policy compatibility rõ.

**Sai lầm 17: “Redis value có HMAC hợp lệ nghĩa chắc không stale.”** Old signed payload vẫn có thể bị replay sau DB write.

**Sai lầm 18: “SHA-256 hash không khóa là bằng chứng không ai sửa payload.”** Người có quyền ghi có thể thay cả value và hash.

**Sai lầm 19: “Mã hóa cache làm application không cần authorization.”** Backend vẫn phải enforce scope/action/tenant khi đọc và phục vụ.

**Sai lầm 20: “Redis key prefix là isolation security đầy đủ.”** Key naming không phải ACL; trusted authz và Redis permissions vẫn cần.

**Sai lầm 21: “Dùng RedisTemplate không cấu hình serializer thì chắc là JSON.”** Default phụ thuộc API/version/config; phải kiểm tra đúng serializer.

**Sai lầm 22: “`@Cacheable` tự kiểm tra JSON schema và quyền truy cập.”** Cache abstraction không làm thay validator và security guard.

**Sai lầm 23: “Permission check trong body của `@Cacheable` luôn chạy.”** Cache hit có thể bỏ qua method body.

**Sai lầm 24: “Thấy bad key thì `DEL` ngay, không cần so current value.”** Có race xóa valid value được writer khác ghi sau.

**Sai lầm 25: “Cache decode error = resource NOT_FOUND.”** Parser lỗi không chứng minh nguồn không có record; không negative cache 404 sai.

**Sai lầm 26: “`catch(Exception)` và fallback DB luôn là high availability.”** Nhiều invalid entries/Redis outage có thể tạo source overload.

**Sai lầm 27: “Schema migration cứ dùng chung key version cũ.”** Mixed deployments có thể đọc nhầm bytes, tạo decode errors và mass misses.

**Sai lầm 28: “Import snapshot Redis cũ là refresh nguồn.”** Stale values/versions có thể hồi sinh sau revoke/write.

**Sai lầm 29: “Invalid payload là chắc chắn có attacker.”** Có thể do rollout lỗi, serializer mismatch hoặc corruption; cần điều tra dựa trên bằng chứng.

**Sai lầm 30: “Không log payload thì không thể debug.”** Có thể dùng typed failure code, safe fingerprint, release/schema và correlation IDs.

**Sai lầm 31: “Đổi Redis credentials là đủ nếu code vẫn deserialize generic object graphs.”** Secret rotation xử lý một vector; phải giảm cả parser/type attack surface.

**Sai lầm 32: “Tăng TTL sẽ giảm rủi ro deserialization.”** Nó có thể giảm số lần parse nhưng giữ bad/stale payload lâu hơn; không thay safe decoder.

**Sai lầm 33: “Caffeine hoàn toàn tránh deserialization risk.”** Nếu L1 loader lấy Redis/source untrusted value trước khi put, trust boundary vẫn tồn tại.

**Sai lầm 34: “HMAC key ID từ payload có thể được dùng làm URL để lấy key.”** Key selection phải nằm trong allowlist/KMS policy, không biến type/key metadata thành SSRF.

**Sai lầm 35: “Chỉ cần unit test codec, khỏi test Spring wiring.”** Một CacheManager khác có thể vẫn dùng JDK serializer; integration test là cần thiết.

## 31. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao bytes đọc từ Redis phải được xem là dữ liệu cần kiểm tra dù Redis chỉ ở private network?

*Đáp án gợi ý:* Multiple writers, deploy versions, import/snapshot, bug, misconfigured ACL và compromised credentials có thể tạo payload không đúng hoặc độc hại.

**Câu 2.** Serialization và deserialization khác nhau thế nào?

*Đáp án gợi ý:* Serialization mã hóa giá trị thành bytes/format; deserialization đọc bytes để tái tạo dữ liệu/object.

**Câu 3.** Vì sao cast sau `ObjectInputStream.readObject()` không ngăn unsafe deserialization?

*Đáp án gợi ý:* Object graph và hooks có thể đã được xử lý trước khi cast, do đó kiểm tra type quá muộn.

**Câu 4.** Vai trò của `ObjectInputFilter` là gì và tại sao không coi nó là giải pháp duy nhất?

*Đáp án gợi ý:* Giới hạn classes/depth/refs/bytes khi buộc dùng legacy serialization; cấu hình sai và side effects vẫn có thể tồn tại, typed DTO preferable.

**Câu 5.** JSON có thể có rủi ro deserialization dù không phải Java native format không?

*Đáp án gợi ý:* Có nếu unbounded polymorphic type selection, unsafe custom deserializers hoặc parser/resource limits kém.

**Câu 6.** Rủi ro của Jackson default typing nhận `@class` từ payload là gì?

*Đáp án gợi ý:* Payload có thể quyết định Java classes được tạo, mở rộng attack surface tùy classpath/config.

**Câu 7.** Một cache region chỉ lưu `ProductCacheDto` nên deserialize vào `Object.class` hay `ProductCacheDto.class`?

*Đáp án gợi ý:* DTO class cụ thể cùng schema/validation, không cho payload chọn arbitrary runtime type.

**Câu 8.** Vì sao `ProductCacheDto` là Java record vẫn cần validator?

*Đáp án gợi ý:* Record không kiểm tra tenant, price, allowed values, schema version, freshness hoặc authorization.

**Câu 9.** Nếu parse JSON thành công nhưng `tenantId=tenantB` trong lookup trusted tenantA, nên làm gì?

*Đáp án gợi ý:* Reject cache entry, record scope mismatch, không trả giá trị cho caller; kiểm tra routing/incident.

**Câu 10.** Raw byte cap `32 KiB` bảo vệ chống những gì và không chống những gì?

*Đáp án gợi ý:* Giảm parser work per item; không ngăn Redis client đã materialize bytes, compressed expansion hay hàng nghìn concurrent parsers.

**Câu 11.** Vì sao depth cap 16 chưa đủ cho JSON chứa một million array elements?

*Đáp án gợi ý:* Array dài có nesting nhỏ; cần max-items/total bytes/concurrency limits riêng.

**Câu 12.** Khi gặp hai lần field `"role"` trong JSON, tại sao nên reject duplicates?

*Đáp án gợi ý:* Parsers/validators có thể chọn field đầu/cuối khác nhau, tạo inconsistency về quyền hoặc business logic.

**Câu 13.** `FAIL_ON_UNKNOWN_PROPERTIES` và schemaVersion giúp điều gì?

*Đáp án gợi ý:* Ngăn silent acceptance of unrecognized fields và kiểm soát compatibility/migration có chủ đích.

**Câu 14.** Spring `@Cacheable` có tự làm JSON validation/authorization không?

*Đáp án gợi ý:* Không; nó điều khiển method cache, value serializer/provider và security guard là các lớp khác.

**Câu 15.** Đặt permission check bên trong method `@Cacheable` có rủi ro gì?

*Đáp án gợi ý:* Cache hit có thể trả value mà không gọi method body, khiến permission check bị bypass.

**Câu 16.** RedisCacheManager có chắc dùng JSON cho values khi không cấu hình serialization không?

*Đáp án gợi ý:* Không; kiểm tra defaults của Spring Data Redis/Boot version, CacheManager và serializers được wire thực tế.

**Câu 17.** Vì sao cache Hibernate/JPA entity trực tiếp có rủi ro hơn DTO?

*Đáp án gợi ý:* Lazy proxies, object graphs, mutable state, provider-specific types, serialization và scope/version concerns.

**Câu 18.** HMAC và SHA-256 không khóa khác nhau thế nào trước attacker có quyền sửa Redis?

*Đáp án gợi ý:* HMAC có secret để verify authenticity; attacker sửa cả payload và hash không khóa dễ dàng hơn.

**Câu 19.** HMAC hợp lệ có bảo đảm dữ liệu chưa stale không?

*Đáp án gợi ý:* Không; signed old payload có thể bị replay, cần revision/age/source checks.

**Câu 20.** Tại sao tenant và resource identity nên được ràng buộc vào MAC/AAD nếu dùng cryptographic envelope?

*Đáp án gợi ý:* Ngăn hoán đổi payload hợp lệ giữa keys/scopes mà vẫn qua signature check.

**Câu 21.** Redis key prefix có thay Redis ACL và authorization ở application không?

*Đáp án gợi ý:* Không; prefix chỉ là namespace logic, không phải enforcement boundary đầy đủ.

**Câu 22.** Request A đọc payload X lỗi, writer B ghi payload Y đúng, rồi A `DEL` key. Đây là race gì?

*Đáp án gợi ý:* Repair/invalidation xóa nhầm newer valid entry; cần compare-delete/version guard atomic.

**Câu 23.** Vì sao lỗi Redis timeout không nên bị map tự động thành `NOT_FOUND`?

*Đáp án gợi ý:* Không có bằng chứng resource vắng mặt; negative caching sai sẽ tiếp tục từ chối sau khi Redis/DB phục hồi.

**Câu 24.** Điều gì xảy ra nếu 80% hot cache entries lỗi decoder sau rollout và mọi request fallback DB không giới hạn?

*Đáp án gợi ý:* Cache miss storm/source overload; cần canary, namespace migration, bulkhead, retry budget và staged recovery.

**Câu 25.** Vì sao key namespace v2/v3 giúp giảm lỗi mixed deployments?

*Đáp án gợi ý:* Readers không đọc payload schema không tương thích dưới cùng key, hỗ trợ rollout/rollback theo giai đoạn.

**Câu 26.** Compressed JSON 20 KiB nhưng giải nén thành 100 MiB cần guard ở đâu?

*Đáp án gợi ý:* Trước và trong streaming decompression, giới hạn output bytes/ratio/deadline, rồi parser DTO limits.

**Câu 27.** Nếu value JSON đúng schema nhưng `sourceVersion=7` trong khi DB v8, có dùng làm giá quyết định thanh toán không?

*Đáp án gợi ý:* Không; cần authoritative version/transaction check tùy hợp đồng, serializer an toàn không chữa staleness.

**Câu 28.** Có nên log nguyên raw payload khi deserialize lỗi để dễ debug?

*Đáp án gợi ý:* Không mặc định; tránh PII/token/secrets và dữ liệu có thể gây rủi ro trong logs. Dùng reason, safe fingerprint và forensic channel có ACL.

**Câu 29.** Những test nào phân biệt typed codec được viết đúng và Spring production thật dùng đúng codec?

*Đáp án gợi ý:* Unit test `ProductCacheCodec` cộng integration test CacheManager/RedisTemplate wiring, Redis bytes/schema, mixed versions và cache-hit authorization.

**Câu 30.** Mục tiêu tối ưu cuối cùng của cache an toàn trong DATA_CACHING là gì?

*Đáp án gợi ý:* Giảm latency và tải nguồn nhưng vẫn giữ type/schema/business correctness, freshness, capacity, tenant isolation và authorization; không đổi an toàn lấy hit rate.

## Ghi nhớ

**Giải tuần tự hóa là một trust boundary quan trọng trong hệ thống cache.** Redis value, snapshot hay message từ service khác phải được xem như **bytes cần xác minh**, không tự trở thành object đáng tin vì nằm trong VPC hoặc do cache reader tìm được key. **Tránh `ObjectInputStream` với dữ liệu không đáng tin**, không bật unbounded Jackson polymorphic/default typing để payload chọn Java class, và ưu tiên **DTO bất biến với serializer typed theo cache region**.

**An toàn cần nhiều lớp:** giới hạn raw bytes, JSON depth/string/number/collection length và concurrency; decode vào target type cố định; kiểm tra **schemaVersion, tenant, resource, business invariants và freshness/sourceVersion**; dùng Redis ACL/TLS, key namespace có version, cùng MAC/AEAD khi threat model yêu cầu. Typed JSON hay HMAC hợp lệ **không tự chứng minh** dữ liệu không stale hoặc caller có quyền.

Trong **DATA_CACHING**, Caffeine giữ Java objects local, Redis giữ bytes dùng chung, còn Spring Cache quyết định khi nào method được gọi; **ba tầng không tự phối hợp validation, invalidation và authorization**. Một `@Cacheable` hit không được bỏ qua guard; một payload hỏng không được biến thành `NOT_FOUND` hoặc làm fallback DB vô hạn. Hãy dùng **bounded source loader, conditional repair, staged schema migration, canary, kiểm thử corruption/cross-tenant và metrics theo nguyên nhân**. Mục tiêu không chỉ là cache hit cao mà còn là **không xử lý object không đáng tin, không trả sai quyền/dữ liệu và không làm hệ thống sập khi cache hỏng**.
