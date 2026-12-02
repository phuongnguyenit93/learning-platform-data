# Serializer cho khóa, giá trị và rủi ro không tương thích định dạng

## 1. Cùng một key Redis nhưng Java không đọc được: chuyện gì đã xảy ra?

Một dịch vụ Java dùng Jedis ghi:

~~~redis
SET order-summary:v2:TENANT-A:O-108 "{\"status\":\"PAID\",\"version\":8}" EX 300
~~~

Nhưng một dịch vụ Spring Data Redis truy vấn chính chuỗi `order-summary:v2:TENANT-A:O-108` lại nhận `null`. Một lần khác, `redis-cli GET` tìm thấy dữ liệu nhưng Java báo lỗi giải mã; hoặc một service Java mới triển khai khiến service cũ không thể đọc các giá trị trong cache.

Trong nhiều trường hợp, Redis **không mất key**. Hai bên chỉ không thống nhất **biểu diễn trên đường truyền**:

- Client A dùng chuỗi UTF-8 làm key, client B dùng Java native serialization cho key. Những byte Redis nhìn thấy **khác nhau**, mặc dù object Java `String` có nội dung giống nhau.
- Cả hai dùng cùng key nhưng A lưu JSON, B cố đọc bằng JDK serialization hoặc một codec nhị phân khác.
- JSON hợp lệ nhưng field `totalMinor` bị đổi từ số sang chuỗi, `updatedAt` đổi từ ISO-8601 sang epoch seconds, hoặc enum `PAID` đổi thành `paid`.
- Một client dùng `GET` với Redis String; client khác tưởng cùng key là Redis Hash và gọi `HGET`, dẫn đến `WRONGTYPE`.
- Dữ liệu được nén hoặc mã hóa nhưng không có metadata chỉ rõ định dạng, version và cách giải mã.

Chương **Java và Redis** trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** hướng dẫn cách ứng dụng Java truy cập các mô hình lưu trữ NoSQL (document, key–value, wide-column và graph) bằng MongoDB, Redis, Cassandra, Neo4j; đồng thời đánh giá driver, mô hình đọc/ghi, index, nhất quán, giao dịch, mở rộng và xử lý lỗi. Bài này tập trung vào **hợp đồng serialize/deserialize giữa Java và Redis**, một điểm nối quan trọng khi dữ liệu cần được chia sẻ giữa nhiều service hoặc khôi phục sau deployment.

Sau bài, bạn có thể:

1. Giải thích Redis nhìn thấy **byte của key/value**, không nhìn thấy generic type Java.
2. Phân biệt key serializer, value serializer, hash-key/hash-value serializer và dữ liệu cấu trúc của Redis.
3. Chọn chiến lược String UTF-8, JSON có schema, binary codec hoặc Redis Hash theo trường hợp sử dụng.
4. Cấu hình Jedis và Spring Data Redis để những client sử dụng cùng quy tắc wire format.
5. Nhận diện vấn đề của Java native serialization, Jackson polymorphic typing, UUID, số lớn, ngày giờ và thay đổi schema.
6. Thiết kế key version, payload version, dual-read migration, TTL và xử lý dữ liệu không giải mã được.
7. Kiểm thử tương thích xuyên phiên bản, xuyên ngôn ngữ và hiệu năng của codec trước khi triển khai.

> **Nguyên tắc:** Dạng biểu diễn trong Redis phải là một **hợp đồng dữ liệu được phiên bản hóa**. Không được xem “đọc/ghi được trên cùng một máy, cùng một class” là bằng chứng nhiều service và nhiều lần nâng cấp đều tương thích.

## 2. Redis lưu key và value dưới dạng gì?

### 2.1. Key là chuỗi byte, không phải object Java

Về mặt giao thức, Redis nhận key dưới dạng chuỗi byte (*binary-safe string*). Phần mềm Java quyết định cách chuyển một `String`, `UUID` hay domain key thành các byte đó. Redis không tự áp đặt mọi key phải là UTF-8 và cũng không tự giải mã Java object.

~~~text
Java domain object
    |
    v
KeySerializer / ValueSerializer
    |
    v
byte[] theo wire format đã chọn
    |
    v
Redis: key bytes -> Redis value type và value bytes / cấu trúc dữ liệu
    |
    v
Decoder ở client khác PHẢI hiểu cùng định dạng
~~~

Ví dụ ba cách biểu diễn key logic `cart:v1:U-19`:

| Serializer | Kết quả khái niệm | Tác động |
|---|---|---|
| UTF-8 String | Byte tương ứng với chữ `cart:v1:U-19` | `redis-cli GET cart:v1:U-19` tìm đúng key |
| JDK native serialization của String | Byte stream có header Java serialization (thường bắt đầu `AC ED 00 05`) | Key **khác** byte UTF-8; `redis-cli GET cart:v1:U-19` không tìm thấy |
| Codec riêng có prefix/length/binary | Dãy byte do codec định nghĩa | Chỉ các client cùng quy tắc có thể tìm đúng key |

Vì thế, nếu thay `RedisTemplate` dùng serializer khác mà không đổi/migrate key cũ, các key có thể trông như “biến mất” dù vẫn còn trong Redis. Hiện tượng này khác với việc key hết TTL.

### 2.2. Redis data type khác với kiểu dữ liệu do ứng dụng serialize

Một Redis **String** có thể chứa văn bản UTF-8, JSON, số thập phân dưới dạng ASCII, MessagePack hoặc dữ liệu nén. Redis chỉ biết đó là kiểu `string`, không biết payload là `OrderSummaryV2`.

~~~redis
SET order:v2:T-A:O-108 "{\"status\":\"PAID\",\"version\":8}"
TYPE order:v2:T-A:O-108
GET order:v2:T-A:O-108
~~~

Một Redis **Hash** lại gồm nhiều field-value; đây là kiểu cấu trúc **khác**, không phải String chứa JSON:

~~~redis
HSET order-hash:v2:T-A:O-108 status PAID version 8
TYPE order-hash:v2:T-A:O-108
HGET order-hash:v2:T-A:O-108 status
~~~

Gọi `GET` trên key Hash đang tồn tại sẽ gây lỗi `WRONGTYPE`, không phải một lỗi JSON parser. Ngược lại, gọi `HGET` trên key String cũng sai kiểu.

### 2.3. Cần phân biệt bốn tầng kiểu

| Tầng | Ví dụ | Người chịu trách nhiệm |
|---|---|---|
| **Kiểu nghiệp vụ Java** | `OrderSummary`, `UUID`, `Instant` | Domain/application |
| **Wire format** | UTF-8 JSON v2, CBOR, MessagePack, JDK serialization | Codec và hợp đồng giữa service |
| **Kiểu Redis** | String, Hash, Set, Sorted Set, Stream | Thiết kế data model và Redis command |
| **Response API** | JSON gửi cho web/mobile | HTTP DTO/serializer; có thể khác wire format Redis |

Không buộc API JSON và Redis JSON có cùng schema. Payload API có thể cần che field nhạy cảm hoặc đổi tên trường, trong khi Redis cache cần version/tenant metadata riêng. Sử dụng trực tiếp cùng một POJO ở cả hai nơi dễ tạo thay đổi ngoài ý muốn.

## 3. Serializer cho key: ưu tiên ổn định, định danh và khả năng truy vết

### 3.1. Một key tốt là kết quả của hàm xác định

Giả sử application lưu cache chi tiết đơn:

~~~text
order-summary:v2:<tenant-segment>:<order-segment>
~~~

Một hàm key cần có các tính chất:

- **Deterministic:** cùng tenant, order ID và version schema sinh cùng byte.
- **Unambiguous:** hai cặp (tenant, order) khác nhau không tạo cùng key.
- **Scoped:** luôn gồm tenant/domain/operation nếu cần để tránh truy cập chéo và collision.
- **Bounded:** giới hạn chiều dài từng thành phần và số key sinh ra từ request.
- **Stable:** không phụ thuộc `toString()` của object, locale máy chủ, thứ tự field JSON hoặc class name bị refactor.
- **Non-secret:** tên key có thể xuất hiện trong log/monitoring, không nhét access token, mật khẩu và dữ liệu cá nhân nhạy cảm.

### 3.2. Bẫy nối trực tiếp các thành phần có dấu phân cách

Giả sử ứng dụng ghép:

~~~java
String key = "order:" + tenantId + ":" + orderId;
~~~

Nếu hai trường được phép chứa dấu `:`, có thể xảy ra đụng khóa:

~~~text
tenant="a:b", order="c" -> order:a:b:c
tenant="a",   order="b:c" -> order:a:b:c
~~~

Trong hệ có ID theo format cố định, giải pháp đơn giản là **validate danh sách ký tự** và cấm delimiter. Nếu ID có thể chứa Unicode hoặc ký tự phân cách, dùng encoding có thể giải mã và không chứa delimiter, ví dụ Base64URL cho từng thành phần.

### 3.3. Java: key codec rõ ràng với UTF-8 và Base64URL

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Objects;

public final class RedisKeyCodec {
    private RedisKeyCodec() {}

    private static String segment(String raw) {
        Objects.requireNonNull(raw, "key segment");
        if (raw.isBlank()) {
            throw new IllegalArgumentException("blank key segment");
        }
        byte[] utf8 = raw.getBytes(StandardCharsets.UTF_8);
        if (utf8.length > 80) {
            throw new IllegalArgumentException("key segment too long");
        }
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(utf8);
    }

    public static String orderSummary(
            String authenticatedTenantId, String orderId
    ) {
        // authenticatedTenantId phải đến từ server auth context.
        return "order-summary:v2:t:" + segment(authenticatedTenantId)
                + ":o:" + segment(orderId);
    }
}
~~~

Một tên key chứa Base64URL vẫn là **chuỗi ASCII được truyền bằng UTF-8**; nó không phải bí mật vì Base64 có thể giải mã. Nếu cần che PII hoặc identifier nhạy cảm, dùng thiết kế ID không nhạy cảm hoặc HMAC với chính sách vòng đời khóa rõ ràng, không coi Base64 là mã hóa.

Hàm trên **không tự canonicalize** case/Unicode. Với username mà nghiệp vụ không phân biệt hoa thường, phải chuẩn hóa trước khi tạo key theo một hợp đồng chung. Với opaque ID cần phân biệt hoa–thường, không được tự lowercase. Nếu áp Unicode normalization, chọn dạng và quy tắc áp dụng nhất quán giữa Java, JavaScript và các ngôn ngữ khác. Các key minh họa bằng chữ trực tiếp trong ví dụ Redis CLI ở những mục khác được viết rút gọn cho dễ đọc; chúng **không đồng nhất về byte** với key đã Base64URL-encode của `RedisKeyCodec`. Khi kết nối các ví dụ thành một hệ thống, mọi writer/reader phải gọi cùng key codec.

### 3.4. Redis Cluster hash tag và giới hạn đa key

Trong Redis Cluster, các lệnh/script đa key thường yêu cầu các key nằm cùng hash slot. Phần trong `{...}` của key có thể được dùng làm **hash tag** theo quy tắc Redis Cluster:

~~~text
cart:{tenantA-user19}:state
cart:{tenantA-user19}:version
~~~

Hai key này thường được định tuyến cùng slot. Tuy nhiên:

- Không lấy nguyên identifier không tin cậy với dấu `{`/`}` rồi ghép vào hash tag mà chưa validate/encode.
- Một user/hot tenant có thể làm slot nóng nếu gom quá nhiều key chung tag.
- Hash tag chỉ hỗ trợ đặt key cùng slot; nó không tạo transaction phân tán với MongoDB/Cassandra/Neo4j.
- Thay key serializer có thể thay byte hash tag, kéo theo **thay đổi vị trí slot** và khả năng script gặp lỗi `CROSSSLOT`.

## 4. Serializer cho value: chọn theo dữ liệu và hệ sinh thái

### 4.1. Các định dạng phổ biến

| Định dạng | Điểm mạnh | Giới hạn/rủi ro |
|---|---|---|
| UTF-8 String đơn giản | Đọc được bằng `redis-cli`, dễ chia sẻ nhiều ngôn ngữ | Chỉ thích hợp khi dữ liệu thật sự là chuỗi |
| JSON có schema version | Dễ debug, hỗ trợ Java/JS/Python, tương thích tiến hóa có kiểm soát | Kích thước/CPU parser, ngày giờ/number/null/enum cần quy ước |
| Redis Hash field-value | Thay đổi/đọc một vài field bằng `HSET`/`HGET` | Field/value vẫn cần encoding; schema của Hash khác JSON |
| MessagePack/CBOR | Payload nhị phân gọn trong nhiều trường hợp | Khó đọc bằng CLI, cần thống nhất codec và version |
| Protobuf/Avro | Schema rõ, có chiến lược compatibility | Quản lý schema, generated classes, field numbering/registry |
| JDK native serialization | Tiện khi object Java cùng lớp/phiên bản | Khó tương tác khác ngôn ngữ, lệ thuộc class, rủi ro deserialize code không tin cậy |
| Nén/mã hóa payload | Tiết kiệm mạng trong một số workload, bảo vệ confidentiality nếu đúng | Metadata/keys/CPU, lỗi khi rotate, decompression bombs |

Không có codec tốt nhất cho mọi trường hợp. Với một cache tài liệu nhỏ và nhiều service Java + một consumer Python, **JSON UTF-8 với DTO ổn định và schema version** thường dễ vận hành. Với throughput lớn, schema ổn định và nhiều byte, có thể benchmark codec nhị phân. Với bộ đếm Redis cần `INCR`, giá trị nên tuân theo biểu diễn số mà lệnh Redis xử lý được, **không phải JSON object**.

### 4.2. Redis không lưu thông tin Java generic type giúp bạn

~~~java
// Hai POJO có thể đều thành JSON có vẻ hợp lệ.
record OrderSummary(String status, long totalMinor) {}
record CustomerSummary(String status, long totalMinor) {}
~~~

Khi lưu `{"status":"PAID","totalMinor":1000}`, Redis không biết byte đó dành cho `OrderSummary` hay `CustomerSummary`. Decoder cần biết schema từ **key namespace, bản tin có version/type cố định, hoặc metadata có kiểm soát**.

Không nên chọn kiểu Java cần deserialize từ một chuỗi class name do cache/untrusted input cung cấp. Điều này làm dữ liệu phụ thuộc triển khai và có thể mở rủi ro bảo mật.

## 5. Thiết kế hợp đồng JSON cache theo version

### 5.1. Envelope làm rõ phiên bản và dữ liệu

Ví dụ key `order-summary:v2:...` mang giá trị:

~~~json
{
  "schemaVersion": 2,
  "payload": {
    "tenantId": "TENANT-A",
    "orderId": "O-108",
    "status": "PAID",
    "version": 8,
    "totalMinor": 255000,
    "updatedAt": "2026-11-29T10:02:00Z"
  }
}
~~~

Hai loại version **khác nhau**:

- `schemaVersion=2`: version của **cách biểu diễn**; ví dụ đổi tên `total` thành `totalMinor`.
- `payload.version=8`: version **nghiệp vụ** của đơn hàng; dùng để kiểm soát stale cache, read-your-writes hoặc thứ tự cập nhật.

Không dùng `schemaVersion` làm version chống lost update; hai document cùng schema v2 có thể thuộc những lần ghi nghiệp vụ khác nhau. Ngược lại, khi version nghiệp vụ tăng lên 9, wire schema có thể vẫn là v2.

### 5.2. Quy ước cho từng field

| Field | Biểu diễn được chọn | Vì sao |
|---|---|---|
| `tenantId`, `orderId` | JSON String, format được định nghĩa | Không trộn String với ObjectId/BSON binary của MongoDB |
| `status` | Enum bằng chuỗi uppercase có tập giá trị cố định | Tránh ordinal 0/1 phụ thuộc thứ tự enum |
| `version` | Số nguyên dương có thứ tự nghiệp vụ | Dùng read barrier/fencing theo thực thể |
| `totalMinor` | Số nguyên đơn vị tiền nhỏ nhất | Tránh sai số `double` |
| `updatedAt` | ISO-8601 UTC offset/`Z` | Khác timestamp không rõ seconds/milliseconds |
| `schemaVersion` | Số nguyên trong envelope | Decoder biết nhánh schema phải đọc |

Đối với integer quá lớn phải dùng chung với JavaScript, JSON number có thể vượt giới hạn chính xác của `Number` (thường 2^53-1). Khi đó định nghĩa **chuỗi thập phân** hoặc cấu trúc số được công bố thay vì ép mọi bên dùng IEEE-754 và mất chính xác.

### 5.3. Cách thay đổi schema có thể tương thích hoặc phá vỡ

| Thay đổi | Mức rủi ro | Cách làm an toàn |
|---|---|---|
| Thêm field tùy chọn `currencyCode` | Thường có thể tương thích | Reader cũ bỏ qua field lạ theo policy; reader mới có default hợp lệ |
| Thay `totalMinor` thành `total` | **Breaking change** | Viết codec v1→v2 hoặc đổi key namespace |
| Đổi `updatedAt` từ ISO String sang epoch seconds | **Breaking change** | Giữ format cũ đến khi hết TTL hoặc version hóa payload |
| Đổi `version` Long thành String | Có thể breaking | Thống nhất kiểu/giới hạn số, migrate có kiểm soát |
| Thêm enum `REFUNDED` | Reader cũ có thể không biết | Unknown-enum policy rõ: invalidate/fallback, không tự biến thành PAID |
| Đổi tên class Java khi dùng JDK serialization | Có thể không decode được | Tránh native serialization cho cache chia sẻ |
| Bật compression nhưng không có header | Reader cũ đọc byte nén như JSON | Dùng key v3 hoặc envelope có codec ID rõ |
| Đổi Redis String thành Hash | **Breaking ở cấp Redis type** | Đổi key prefix/version và migrate reader/writer |

Tương thích tiến hóa không chỉ là JSON parser “không ném lỗi”. Nếu reader cũ bỏ qua field `discountApplied` mới và tính lại giá sai, dữ liệu có thể đọc được nhưng **nghĩa nghiệp vụ đã hỏng**. Cần kiểm tra semantics bằng test.

## 6. Java Jackson: codec cụ thể, không serialize tùy tiện mọi class

Ví dụ sau dùng Java 17 và Jackson 2.x có module hỗ trợ `java.time`. Tập trung vào **một** DTO cache, không serialize trực tiếp mọi entity/domain object bằng default typing.

### 6.1. DTO bất biến với kiểm tra bất biến cơ bản

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public record OrderSummary(
        String tenantId,
        String orderId,
        String status,
        long version,
        long totalMinor,
        Instant updatedAt
) {
    public OrderSummary {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(status);
        Objects.requireNonNull(updatedAt);

        if (tenantId.isBlank() || orderId.isBlank()) {
            throw new IllegalArgumentException("missing identity");
        }
        if (!Set.of("PENDING", "PAID", "CANCELLED")
                .contains(status)) {
            throw new IllegalArgumentException("unknown status");
        }
        if (version < 1 || totalMinor < 0) {
            throw new IllegalArgumentException("invalid numeric fields");
        }
    }
}
~~~

Ví dụ kiểm tra enum bằng tập chuỗi là hợp đồng đơn giản. Trong ứng dụng lớn, có thể dùng enum có cơ chế xử lý giá trị chưa biết; **không tự ánh xạ trạng thái lạ thành một trạng thái “an toàn” mà chưa có quyết định nghiệp vụ**.

### 6.2. Envelope và JSON codec

~~~java
public record OrderCacheEnvelope(
        int schemaVersion,
        OrderSummary payload
) {}
~~~

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

import java.nio.charset.StandardCharsets;
import java.util.Objects;

public final class OrderJsonCodec {
    private static final int SCHEMA_VERSION = 2;
    private static final int MAX_VALUE_BYTES = 64 * 1024;

    private final ObjectMapper mapper = new ObjectMapper()
            .registerModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
            .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

    public String encode(OrderSummary value) {
        Objects.requireNonNull(value);
        try {
            String result = mapper.writeValueAsString(
                    new OrderCacheEnvelope(SCHEMA_VERSION, value));
            if (result.getBytes(StandardCharsets.UTF_8).length
                    > MAX_VALUE_BYTES) {
                throw new IllegalArgumentException(
                        "cache value too large");
            }
            return result;
        } catch (JsonProcessingException e) {
            throw new IllegalArgumentException(
                    "cannot encode order cache", e);
        }
    }

    public OrderSummary decode(
            String json,
            String expectedTenantId,
            String expectedOrderId
    ) {
        Objects.requireNonNull(json);
        if (json.getBytes(StandardCharsets.UTF_8).length
                > MAX_VALUE_BYTES) {
            throw new IllegalArgumentException(
                    "cache value too large");
        }
        try {
            JsonNode root = mapper.readTree(json);
            if (root == null || !root.isObject()
                    || !root.path("schemaVersion").isIntegralNumber()
                    || root.path("schemaVersion").asInt()
                            != SCHEMA_VERSION
                    || !root.path("payload").isObject()) {
                throw new IllegalArgumentException(
                        "unsupported cache envelope");
            }

            OrderSummary value = mapper.treeToValue(
                    root.path("payload"), OrderSummary.class);
            if (!expectedTenantId.equals(value.tenantId())
                    || !expectedOrderId.equals(value.orderId())) {
                throw new IllegalArgumentException(
                        "cache identity mismatch");
            }
            return value;
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException(
                    "invalid cache JSON", ex);
        }
    }
}
~~~

**Điểm quan trọng:**

- Codec tường minh ánh xạ **chỉ** `OrderSummary`, không tự deserialize class name lấy từ JSON.
- `JavaTimeModule` giúp dùng `Instant`; `WRITE_DATES_AS_TIMESTAMPS` tắt để thống nhất chuỗi ISO-8601 thay vì mảng/numeric timestamp.
- Field lạ được bỏ qua để hỗ trợ **thêm optional field**; nhưng schema version **không được lờ đi** và các field nghiệp vụ thiết yếu vẫn phải validate.
- Giới hạn 64 KiB là **chính sách ví dụ của cache**, không phải giới hạn Redis. Production có thể thêm giới hạn độ sâu JSON/parser, bảo vệ khỏi payload độc hại và kiểm tra value size trước khi allocate.
- Kiểm tra tenant/order bên trong payload giúp phát hiện key-value ghép sai; **quyền truy cập thực sự** phải được kiểm tra trước khi gọi repository.
- Không dùng JSON cache làm dữ liệu có thẩm quyền cho thanh toán hoặc quyền truy cập nếu MongoDB/hệ nguồn mới là nơi quyết định.

**Lưu ý cấu trúc mã:** các snippet `OrderSummary`, `OrderCacheEnvelope`, `OrderJsonCodec` là các file Java cùng package (hoặc có import tương ứng). Dependency Jackson `jackson-databind` và `jackson-datatype-jsr310` phải được cấu hình tương thích; không nên dùng một tên package hay phiên bản giả định cho mọi dự án.

## 7. Jedis: dùng String codec rõ ràng thay vì phụ thuộc implicit object mapping

Jedis cho phép gọi lệnh Redis bằng String hoặc byte array tùy API. Với payload JSON UTF-8, lựa chọn String có thể rất dễ kiểm tra qua `redis-cli`, miễn các service đồng ý trên cùng wire contract.

### 7.1. Repository cache với JedisPool

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

import java.util.Objects;
import java.util.Optional;

public final class RedisOrderCache {
    private final JedisPool pool;
    private final OrderJsonCodec codec;

    public RedisOrderCache(JedisPool pool, OrderJsonCodec codec) {
        this.pool = Objects.requireNonNull(pool);
        this.codec = Objects.requireNonNull(codec);
    }

    public Optional<OrderSummary> read(
            String authenticatedTenantId,
            String orderId,
            long minimumVersion
    ) {
        if (minimumVersion < 0) {
            throw new IllegalArgumentException("invalid version floor");
        }
        String key = RedisKeyCodec.orderSummary(
                authenticatedTenantId, orderId);

        try (Jedis redis = pool.getResource()) {
            String storedJson = redis.get(key);
            if (storedJson == null) {
                return Optional.empty(); // Cache miss.
            }

            try {
                OrderSummary value = codec.decode(
                        storedJson, authenticatedTenantId, orderId);
                if (value.version() < minimumVersion) {
                    return Optional.empty(); // Cache không đủ mới.
                }
                return Optional.of(value);
            } catch (IllegalArgumentException malformed) {
                // Cache sai định dạng, không phải lỗi dữ liệu nguồn.
                redis.del(key);
                return Optional.empty();
            }
        }
    }

    public void put(OrderSummary value) {
        String key = RedisKeyCodec.orderSummary(
                value.tenantId(), value.orderId());
        String json = codec.encode(value);

        try (Jedis redis = pool.getResource()) {
            redis.setex(key, 300L, json);
        }
    }
}
~~~

**Phạm vi và giới hạn của ví dụ:**

- `JedisPool` được tạo/quản lý cùng ứng dụng; `Jedis` lấy từ pool phải được đóng/trả lại pool. Không chia sẻ một resource Jedis mutable qua nhiều luồng.
- `read` trả cache miss khi payload lỗi hoặc version dưới ngưỡng; caller **phải fallback về nguồn** có thẩm quyền nếu API hứa dữ liệu đầy đủ.
- Redis `GET`/`SETEX` có thể ném lỗi mạng và `WRONGTYPE`: không được coi mọi exception là “đơn không tồn tại”.
- `redis.del(key)` cũng có thể lỗi hoặc xóa giá trị mới do writer khác vừa ghi thay key; trong code production nên dùng xóa có điều kiện/version hoặc key/schema migration có kiểm soát.
- `put` không ngăn một loader cũ ghi đè version mới; đọc với `minimumVersion` chỉ bảo vệ caller mang mốc. Muốn monotonic reads cho mọi caller, cần conditional cache fill/read barrier hoặc định tuyến nguồn đúng.
- TTL 300 giây là chính sách cache; ghi lại cùng key có thể làm TTL được đặt lại. Không lấy cache làm nguồn lưu sự kiện lịch sử.

### 7.2. Có cần dùng `byte[]` không?

Khi lưu binary codec, client nên gọi các API Redis hỗ trợ `byte[]` với key/value byte đúng định dạng, thay vì tạo String qua encoding mặc định của hệ điều hành hoặc `new String(binaryBytes)`.

~~~java
import java.nio.charset.StandardCharsets;

byte[] keyBytes = "order-summary:v2:T-A:O-108"
        .getBytes(StandardCharsets.UTF_8);

// UTF-8 là contract; không dùng new String(bytes)
// với default charset, nhất là với payload binary.
String keyText = new String(keyBytes, StandardCharsets.UTF_8);
~~~

**Không** chuyển byte của Protobuf/MessagePack/nội dung nén thành Java String rồi chuyển lại để gửi Redis: quá trình decode/encode UTF-8 có thể thay byte không hợp lệ. Dùng byte array từ đầu đến cuối với binary commands.

## 8. Spring Data Redis: bốn serializer phải được xét riêng

Trong Spring Data Redis, `RedisTemplate<K,V>` sử dụng các serializer tại những vị trí khác nhau:

| Serializer | Dùng cho | Ví dụ sai cấu hình |
|---|---|---|
| `keySerializer` | Key chính của Redis | Jedis ghi key UTF-8, template mã hóa key bằng JDK serialization → cache miss |
| `valueSerializer` | Value của Redis String | Jedis ghi JSON, template đọc theo JDK serialization → decode fail |
| `hashKeySerializer` | Tên field trong Redis Hash | `HGET "status"` không tìm thấy vì field key bị mã hóa kiểu khác |
| `hashValueSerializer` | Giá trị field trong Redis Hash | `HGETALL` trả field nhưng client ép value sang kiểu sai |

**Không đoán default serializer** của một `RedisTemplate` vì nó có thể bị thay đổi theo cấu hình framework/bean, cách khởi tạo và phiên bản. Hãy khai báo tường minh và test **byte thực của key/value** nếu có nhiều client.

### 8.1. Config dùng String cho cả key và JSON value

Đoạn cấu hình Spring Data Redis minh họa sử dụng UTF-8 String serializer rõ ràng; dữ liệu `OrderSummary` được codec ở mục 6 chuyển thành JSON String trước khi ghi.

~~~java
import java.nio.charset.StandardCharsets;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration
public class RedisCacheConfig {

    @Bean("orderCacheStringTemplate")
    public RedisTemplate<String, String> orderCacheStringTemplate(
            RedisConnectionFactory factory
    ) {
        var template = new RedisTemplate<String, String>();
        template.setConnectionFactory(factory);

        var utf8 = new StringRedisSerializer(
                StandardCharsets.UTF_8);
        template.setKeySerializer(utf8);
        template.setValueSerializer(utf8);
        template.setHashKeySerializer(utf8);
        template.setHashValueSerializer(utf8);
        return template;
    }
}
~~~

Spring quản lý lifecycle/initialization cho bean này; kết nối, TLS, auth, timeout và Redis standalone/Sentinel/Cluster do `RedisConnectionFactory` của deployment cung cấp. `RedisTemplate` được dùng chung; không tự tạo connection factory mới cho từng request.

Ghi/đọc:

~~~java
import java.time.Duration;

// Giả sử template đã được Spring inject và codec đã được tạo.
String key = RedisKeyCodec.orderSummary(tenantId, orderId);
String json = codec.encode(summary);

template.opsForValue().set(key, json, Duration.ofMinutes(5));
String raw = template.opsForValue().get(key);

if (raw != null) {
    OrderSummary decoded = codec.decode(raw, tenantId, orderId);
    // Kiểm tra business version trước khi dùng kết quả.
}
~~~

Vì cả `Jedis` String API và template ở ví dụ trên gửi key/value dưới UTF-8 String, chúng có thể đọc cùng wire format nếu **thống nhất chính xác namespace, payload schema và Redis type**. Không tự suy ra chúng tương thích chỉ vì cả hai cùng dùng Java.

### 8.2. Có nên gắn thẳng JSON serializer vào `RedisTemplate<String, OrderSummary>`?

Có thể, nhưng phải chọn một serializer có contract rõ: DTO type cố định, Jackson `ObjectMapper` có module/format được cấu hình, không dùng class name tùy ý từ payload và bảo đảm tương thích khi nâng phiên bản Spring/Jackson. Một số constructor hoặc hành vi của JSON serializer trong Spring Data Redis khác nhau theo phiên bản; kiểm tra đúng API của dependency dự án trước khi dùng.

Lợi ích là repository thao tác trực tiếp `OrderSummary`; bất lợi là tương tác CLI/service khác đòi hiểu format chính xác do serializer tạo. Với nhiều ngôn ngữ, một **JSON String tường minh** thường dễ kiểm thử hơn vì có thể lấy raw value và so với schema contract mà không phụ thuộc cấu hình mặc định của Spring.

### 8.3. Vì sao hai `RedisTemplate` không thay thế nhau?

Giả sử template A:

~~~text
key: StringRedisSerializer (UTF-8)
value: StringRedisSerializer (UTF-8 JSON)
~~~

Template B:

~~~text
key: JdkSerializationRedisSerializer
value: JdkSerializationRedisSerializer
~~~

Gọi `opsForValue().get("order-summary:v2:T-A:O-108")` trên hai template **không gửi cùng key bytes**. Nếu chỉ thay value serializer nhưng giữ key UTF-8, key có thể tìm thấy rồi decode thất bại. Nếu cả hai dùng key cũ mà schema mới là Hash thay vì String, sẽ nhận `WRONGTYPE`. Phân biệt rõ lỗi **không cùng key**, **không cùng format value** và **không cùng Redis type**.

## 9. Rủi ro bảo mật: JDK native serialization và polymorphic JSON

### 9.1. Không mặc định deserialize Java object từ Redis là an toàn

JDK native serialization (qua `ObjectInputStream` hoặc serializer dựa trên nó) có các vấn đề:

- Wire format gắn chặt với tên class, cấu trúc object graph và `serialVersionUID`/cơ chế compatibility của Java.
- Rất khó chia sẻ với JavaScript, Python hoặc service Java dùng model khác.
- Khi class đổi package/constructor/field hoặc dependency không còn, dữ liệu cũ có thể không đọc được.
- **Deserialization của dữ liệu không tin cậy có thể kích hoạt hành vi nguy hiểm** qua những class/gadget hiện diện trên classpath. Redis không phải nguồn tin cậy tuyệt đối nếu key có thể bị ghi sai, bị khai thác hoặc bị lây từ dữ liệu bên ngoài.

Với cache chia sẻ và dữ liệu từ nhiều nguồn, nên ưu tiên DTO + codec không hỗ trợ tạo object tùy ý. Java serialization filters/allowlists có thể là lớp phòng vệ bổ sung cho trường hợp legacy bắt buộc, **không phải lý do để dùng raw JDK deserialization làm giao thức mặc định**.

### 9.2. Jackson default typing và class metadata

Một payload kiểu:

~~~json
{
  "@class": "com.example.internal.OrderEntity",
  "orderId": "O-108"
}
~~~

cho thấy định dạng phụ thuộc tên class Java nội bộ. Nếu cấu hình Jackson bật polymorphic typing rộng và cho phép payload chọn loại class để dựng object, rủi ro bảo mật/tương thích tăng lên.

**Quy tắc:** dùng DTO xác định sẵn và schema version; nếu cần polymorphism hợp lệ, dùng discriminator kiểu nghiệp vụ từ **allowlist** và cấu hình validator chặt, không cho client/cache tùy ý chỉ định class Java. Tránh nhúng package/class name nội bộ làm contract lâu dài.

### 9.3. Redis ACL, TLS và quyền ghi dữ liệu cache

Ngay cả khi codec an toàn, phải kiểm soát:

- Quyền ghi/đọc key namespace của ứng dụng; không cấp quyền admin Redis không cần thiết.
- Authentication, TLS và cách quản lý secrets; không log URL chứa mật khẩu.
- Giới hạn byte/depth khi parse JSON hoặc decompress binary payload.
- Không nhúng token/password/PII nguyên văn trong key prefix dễ bị lộ qua log và công cụ vận hành.
- Phân quyền tenant trước truy cập; key chứa tenant không tự là một ACL.
- Tác vụ điều tra cache lỗi không được dump dữ liệu nhạy cảm vào metrics/log.

Nếu một payload được nén, attacker hoặc bug có thể đưa dữ liệu nén nhỏ nhưng bung ra rất lớn. Đặt ngưỡng **đầu vào và đầu ra sau giải nén**, cùng giới hạn thời gian/CPU/độ sâu giải mã.

## 10. Các vấn đề kiểu dữ liệu thường phá tương thích âm thầm

### 10.1. Int32, Int64, Decimal128 và JavaScript Number

MongoDB giữ Int32/Int64/Decimal128 với BSON type. Redis String JSON lại không giữ cùng BSON type nếu chỉ có JSON number:

~~~json
{
  "totalMinor": 9007199254740993,
  "updatedAt": "2026-11-29T10:02:00Z"
}
~~~

Giá trị `9007199254740993` lớn hơn giới hạn integer chính xác của JavaScript `Number`. Java `long` vẫn chứa được, nhưng một consumer JavaScript nếu parse vào Number có thể làm tròn. Nếu cần liên thông ngôn ngữ với số nguyên lớn, có thể dùng:

~~~json
{
  "totalMinor": "9007199254740993",
  "totalMinorEncoding": "int64-decimal-string"
}
~~~

Đây là **một thay đổi schema** phải được cả writer lẫn reader đồng ý, không tự đổi trong một deployment mà không version hóa.

Redis `INCR`/`DECRBY` yêu cầu một giá trị có biểu diễn số nguyên Redis hiểu được. Một JSON object chứa trường `count` **không** thể được tăng trực tiếp bằng `INCR key`. Nếu dùng Redis String làm counter, hãy thống nhất ghi bằng lệnh số và đọc theo hợp đồng số; không trộn JSON codec vào cùng key.

### 10.2. Instant, LocalDateTime và timezone

Ba biểu diễn sau **không đồng nghĩa** nếu không có hợp đồng:

~~~json
{ "updatedAt": "2026-11-29T10:02:00Z" }
~~~

~~~json
{ "updatedAt": 1795946520 }
~~~

~~~json
{ "updatedAt": 1795946520000 }
~~~

Ví dụ thứ hai có thể là **epoch seconds**, thứ ba **epoch milliseconds**. Chỉ một chữ số `0` khác cũng có thể khiến toàn bộ thời gian lệch hàng chục năm nếu reader đoán sai đơn vị.

Chọn ISO-8601 có timezone/`Z` hoặc số epoch với đơn vị khai báo rõ, giữ tương thích theo version. `LocalDateTime` không chứa timezone/offset; không tự coi nó là UTC. Nếu ứng dụng cần thời gian nghiệp vụ ở khu vực cụ thể, lưu metadata về zone khi cần.

### 10.3. Enum, null, missing và default

Giả sử schema v1 không có `currencyCode`, schema v2 thêm `currencyCode="VND"`. Reader v2 có thể gán default cho **v1 theo quy tắc lịch sử**, nhưng không nên mặc định mọi field thiếu đều là giá trị mặc định hiện tại.

Phân biệt:

- **Missing:** field không có trong JSON.
- **Null:** field hiện diện nhưng có giá trị `null`.
- **Empty:** chuỗi `""`, mảng `[]` hoặc số `0` là một giá trị thực.

Nếu thay `PAID` bằng `SETTLED`, reader cũ có thể từ chối status mới; đây là lỗi **ngữ nghĩa**, không phải Redis mất dữ liệu. Cần kế hoạch rollout cho producer/consumer và fallback an toàn.

### 10.4. UUID/ObjectId và nhầm lẫn với Redis key

MongoDB có BSON ObjectId; Cassandra có UUID; Redis chỉ thấy byte hoặc chuỗi theo codec. Nếu key Redis chứa `orderId` từ MongoDB, chọn biểu diễn rõ, ví dụ 24 hex lowercase cho ObjectId sau khi xác thực format.

Không lưu UUID binary bằng một codec rồi cho service khác đọc như chuỗi UTF-8. Với Redis, không có BSON subtype/UUID representation tự động giống hệ lưu trữ khác; phía client phải thống nhất string canonical hay byte layout. Đối với key chia sẻ nhiều ngôn ngữ, chuỗi UUID chuẩn và UTF-8 thường dễ kiểm tra.

## 11. Version hóa key và payload: hai lớp bảo vệ khác nhau

### 11.1. Vì sao chỉ có `schemaVersion` trong value chưa đủ?

Giả sử service cũ đọc JSON v1 và service mới ghi JSON v2 vào **cùng key**. Trong lúc rolling deployment:

~~~text
Service V1 GET order:O-108 -> JSON v1, OK.
Service V2 SET order:O-108 -> JSON v2, OK.
Service V1 GET order:O-108 -> không decode được / hiểu sai.
~~~

Một `schemaVersion=2` cho phép V1 phát hiện khác format, nhưng không buộc V1 tự hiểu v2. Nếu hệ cần **old và new cùng chạy**, có thể cần key namespace mới:

~~~text
order-summary:v1:T-A:O-108  -> payload v1
order-summary:v2:T-A:O-108  -> payload v2
~~~

Mỗi service đọc version được hỗ trợ. TTL của cache cũ giúp nó tự biến mất sau khi không còn reader cũ.

### 11.2. Khi nào cần payload version bên trong key v2?

Ngay cả key có `:v2:`, payload version vẫn hữu ích để:

- Phát hiện một writer dùng nhầm codec khi ghi vào namespace v2.
- Phân biệt v2.0/v2.1 nếu chính sách hỗ trợ minor version.
- Giúp đọc dữ liệu khi cần extract/archive hoặc di trú dữ liệu.
- Kiểm tra dữ liệu corruption thay vì đoán schema dựa vào tên key.

Tuy vậy, đừng tạo hai version độc lập không có quy tắc quan hệ. Tài liệu cần ghi rõ key v2 cho phép những `schemaVersion` nào và đường xử lý khi mismatch.

### 11.3. Phải phân biệt namespace version và business revision

~~~text
Key: order-summary:v2:t:<tenant>:o:<order>
JSON: schemaVersion=2
Payload: version=8
~~~

Hai chữ `v2` nói về serialization contract; số 8 nói về **đơn hàng đã sửa 8 lần** (theo quy tắc nguồn). Dùng nhầm chúng trong read barrier gây đọc stale mà không phát hiện.

## 12. Di trú cache mà không làm gián đoạn rolling deployment

### 12.1. Quy trình expand → migrate → contract

Một chiến lược migration từ key JSON v1 sang v2:

1. **Định nghĩa contract v2**: key UTF-8, payload schema, enum, số tiền, thời gian, quyền tenant, TTL và byte limit.
2. **Triển khai reader v2 có fallback**: thử v2; nếu miss hoặc không hợp lệ, đọc v1 bằng codec v1 chuyên dụng; nếu không được nữa, đọc nguồn MongoDB và tạo v2.
3. **Chuyển writer sang v2**: chỉ ghi theo contract mới. Nếu bắt buộc dual-write trong giai đoạn chuyển đổi, giới hạn thời gian và có metric để biết hai định dạng lệch nhau.
4. **Giám sát**: cache hit v1/v2, decode errors, fallback, stale hits, số key v1 còn được dùng và độ trễ.
5. **Chờ hết thời gian sử dụng v1**: xét TTL tối đa và client/service cũ đã ngừng hoạt động.
6. **Loại bỏ reader v1**: chỉ khi đã xác nhận không còn phụ thuộc; dọn key v1 theo chính sách mà không dùng `KEYS prefix*` trên production.

~~~mermaid
flowchart TD
    A["Đọc key v2"]
    B{"Có và decode v2 OK?"}
    C["Trả dữ liệu đã kiểm tra version/tenant"]
    D["Đọc key v1 bằng codec v1"]
    E{"Có thể chuyển v1 → v2 an toàn?"}
    F["Kiểm tra nguồn MongoDB"]
    G["Encode v2 và SET với TTL"]
    H["Trả dữ liệu nguồn"]
    A --> B
    B -->|"Có"| C
    B -->|"Không"| D --> E
    E -->|"Có"| G --> C
    E -->|"Không"| F --> G --> H
~~~

Sơ đồ mang tính chiến lược, cần kiểm tra riêng trường hợp v1 cũ hơn dữ liệu hiện hành. **Không tự chuyển v1→v2 rồi coi nó đủ mới** nếu endpoint hứa read-your-writes và mốc phiên bản nghiệp vụ đang cao hơn.

### 12.2. Không ghi đè cache v1 theo format mới khi reader v1 còn chạy

Sai trong rolling deployment:

~~~text
GET order-summary:v1:...  -> JSON v1
SET order-summary:v1:...  -> JSON v2  (writer mới)
Reader V1 sẽ gặp payload lạ ngay ở key mà nó đã hỗ trợ trước đây.
~~~

Tốt hơn là sử dụng key mới `:v2:` hoặc một chiến lược compatibility ngược được kiểm thử với **phiên bản ứng dụng cũ nhất vẫn còn chạy**.

### 12.3. TTL khi migrate: `SET` có thể thay đổi vòng đời key

Trong Redis, `SET key newValue` thông thường loại bỏ thời hạn hết hạn hiện có trừ khi dùng tùy chọn phù hợp. Vì vậy:

~~~redis
SET old-key value EX 60
SET old-key newValue
TTL old-key
~~~

Sau lệnh `SET` thứ hai, key thông thường **không còn TTL**. Khi chuyển đổi payload tại chỗ, cần đặt TTL rõ hoặc dùng `SET ... KEEPTTL` nếu Redis/command version hỗ trợ và nghiệp vụ muốn giữ expiry hiện tại.

Trong migration cache, nhiều khi **không nên giữ TTL cũ**: viết key v2 với TTL đầy đủ theo policy riêng là đơn giản hơn. Nếu thực sự cần giữ thời gian hết hạn còn lại, tránh mô hình `PTTL old-key` → đọc/ghi key rời rạc mà bỏ qua race; các thao tác có thể được update/expire giữa hai lệnh.

**Không** dùng `KEYS order-summary:*` để quét và rewrite hàng triệu key ngay trong đường phục vụ API. Với migration vận hành, dùng scan có giới hạn, checkpoint và quyền/slot phù hợp; `SCAN` không phải snapshot nhất quán và có thể trả lại key lặp trong quá trình duyệt.

### 12.4. Dữ liệu có TTL có nên migrate không?

Cache có thể tái tạo được từ MongoDB đôi khi **không cần migrate từng key**: đơn giản triển khai key namespace mới và để v1 expire tự nhiên, chấp nhận tăng cache miss trong một khoảng. Đây thường là lựa chọn ít rủi ro hơn so với quét/sửa toàn Redis.

Ngược lại, Redis authoritative state không thể tùy tiện bỏ key v1: phải bảo toàn đầy đủ, đối soát theo ID/version, thiết kế RPO/backup và phương án rollback.

## 13. Tương thích Redis String, Hash, Sorted Set và Stream

### 13.1. Chuyển Redis type là thay đổi phá vỡ contract

Giả sử v1 giữ JSON String:

~~~redis
SET cart:v1:T-A:U-19 "{\"BOOK-01\":2}"
GET cart:v1:T-A:U-19
~~~

V2 muốn dùng Redis Hash:

~~~redis
HSET cart:v2:T-A:U-19 BOOK-01 2
HGET cart:v2:T-A:U-19 BOOK-01
~~~

Không sử dụng cùng key cũ cho hai Redis types trong lúc service v1 và v2 cùng chạy. `GET`/`HGET` của hai version không hoán đổi được; lỗi `WRONGTYPE` không thể sửa bằng cách “chọn Jackson serializer khác”.

### 13.2. Hash field và value cũng cần serializer

Trong Spring Data Redis:

~~~text
Redis key:           cart:v2:T-A:U-19       <- keySerializer
Redis Hash field:    BOOK-01                <- hashKeySerializer
Redis Hash value:    2                      <- hashValueSerializer
~~~

Nếu `hashValueSerializer` viết JSON String `"2"` (bao gồm dấu quote JSON) còn consumer khác đọc field với `HINCRBY`, Redis có thể không hiểu đó là integer Redis; ngược lại, ghi `2` kiểu chuỗi numeric Redis rồi giải bằng codec JSON cho một class phức tạp có thể sai nghĩa.

Chọn serializer theo **lệnh dữ liệu thật sự sử dụng**. Với các field được thao tác bởi `HINCRBY` hoặc `INCR`, cần định nghĩa numeric encoding được Redis hiểu. Với payload object, JSON/codec riêng phù hợp hơn.

### 13.3. Sorted Set score và ý nghĩa số học

Sorted Set dùng score được Redis xử lý như số thực theo mô hình lệnh tương ứng; không lấy nó làm sổ kế toán đòi phép cộng thập phân chính xác với số lớn. Member của Sorted Set là byte string, vẫn cần quy tắc encode. Nếu service A dùng member `user:19` UTF-8 và service B dùng JDK serialization của chuỗi tương tự, Redis coi đó là **hai members khác nhau**.

### 13.4. Streams field-value và schema event

~~~redis
XADD order-events:v2 * type OrderPaid orderId O-108 version 8
~~~

Các field như `type`, `orderId`, `version` trong Stream entry cần có schema/encoding được mọi consumer hiểu. Thay tên `orderId` thành `order_id` có thể làm consumer cũ mất field. Với event có thể tồn tại lâu hơn cache TTL, cần chiến lược tương thích dài hơn: event schema registry/compatibility policy, consumer version, retention, retry, pending recovery và idempotency.

Streams không tự chuyển object Java thành event có schema bền vững; Redis chỉ lưu các field-value theo bytes được gửi.

## 14. Rủi ro khi nhiều service hoặc nhiều driver dùng chung Redis

### 14.1. Jedis, Lettuce và Spring Data Redis

Jedis và Lettuce là client/driver Java; Spring Data Redis là lớp abstraction có thể dùng một driver bên dưới. **Client nào cũng có thể làm việc với cùng key nếu gửi đúng byte và command**, không phải vì chúng cùng tên `String`/`Hash` ở code.

Một ma trận tương thích cần có trước khi triển khai:

| Producer | Consumer | Điều bắt buộc kiểm tra |
|---|---|---|
| Jedis String `SET` | Spring `StringRedisTemplate GET` | Key UTF-8, value UTF-8, namespace giống nhau |
| Spring `RedisTemplate` dùng JDK serializer | `redis-cli GET key` | Key khác bytes: cần inspect, không kết luận Redis mất |
| Spring JSON value serializer | Python JSON parser | Có class/type metadata không? Date/decimal/enum encode thế nào? |
| Java viết Hash | Node.js dùng `HGETALL` | Hash field/value đều là byte/text theo contract |
| Java `ZADD` member UUID | Rust/Python Sorted Set reader | UUID string hay binary? Quy tắc score/đơn vị |
| Java Streams producer | Consumer Java/Python | Schema version, field names, numeric/time encoding, dedup |

### 14.2. Đừng dựa vào `toString()`

~~~java
// Sai: toString() của POJO không phải serialization contract.
redis.set(key, someOrder.toString());
~~~

`toString()` có thể đổi khi refactor class, thay đổi thứ tự fields, chứa thông tin nhạy cảm hoặc không thể parse để dựng object. Nếu dùng JSON, dùng ObjectMapper có DTO/schema ổn định. Nếu cần binary, dùng codec có version/định nghĩa chặt chẽ.

### 14.3. Khi nào đổi serializer làm mất dữ liệu thật?

Đổi key serializer chủ yếu làm client **không nhìn thấy** key cũ. Nhưng nếu hệ sau đó:

- chạy một cleanup xóa nhầm,
- tạo key mới rồi không còn phục hồi trạng thái authoritative,
- ghi nhầm kiểu/format vào cùng key,
- để key cũ expire khi chưa có dữ liệu tương đương,

thì tình huống đã vượt khỏi lỗi đọc: có thể gây **mất dữ liệu nghiệp vụ**. Với cache tái dựng được, chủ yếu là giảm hit rate. Với authoritative state, phải có migration/backup/reconcile nghiêm ngặt.

## 15. Tính nhất quán và idempotency nằm ngoài codec

Serializer cho value có thể làm bạn đọc đúng `version=8`, nhưng **không bảo đảm version 8 là trạng thái mới nhất**. Một cache loader chậm có thể ghi version 7 sau writer đã cache version 8; nếu code dùng `SET` không điều kiện, Redis chấp nhận payload cũ hợp lệ về schema.

~~~mermaid
sequenceDiagram
    participant A as Java loader A
    participant M as MongoDB source
    participant B as Writer B
    participant R as Redis cache
    A->>M: Read order version 7
    B->>M: Commit order version 8
    B->>R: SET cache v8
    A->>R: SET cache v7 (valid JSON v2)
    Note over R: Codec đúng, nhưng dữ liệu đã lùi version!
~~~

Giải pháp tùy hợp đồng:

- **Read barrier:** nếu một phiên đã ghi version 8, không trả cache version dưới 8.
- **Conditional cache fill:** dùng thao tác nguyên tử/phiên bản tại Redis để từ chối phiên bản thấp hơn đang tồn tại.
- **Fallback source:** đọc kho có thẩm quyền khi dữ liệu cache thiếu, lỗi schema hoặc quá cũ.
- **Outbox/event và idempotent consumer:** duy trì projection có thứ tự, không lấy Redis làm trọng tài bất biến ở MongoDB.

**Giới hạn:** nếu key chứa version 8 bị xóa/expire, một loader cũ có thể điền version 7 lại vì không còn mốc so sánh. Codec và Lua chỉ đủ khi kết hợp với đúng hợp đồng phiên bản và nguồn thông tin đã ghi nhận. Không xem JSON có `schemaVersion` là “tự đồng bộ”.

Tương tự, Redis `INCR` hoặc `HINCRBY` sau timeout có thể đã được áp dụng; retry mù quáng sẽ đếm hai lần. Serialization không tạo idempotency. Phải dùng request ID/ledger hoặc thiết kế hiệu ứng có thể lặp lại khi cần.

## 16. Chi phí CPU, RAM, mạng và khả năng quan sát

### 16.1. Codec cần benchmark theo workload

Một value cache nhỏ:

~~~json
{"schemaVersion":2,"payload":{"orderId":"O-108","status":"PAID"}}
~~~

có thể đủ nhẹ để dùng JSON String. Nhưng một payload hàng trăm KiB nhân với hàng triệu request/giây có thể làm chi phí serialize/deserialize, GC và network tăng đáng kể.

Khi benchmark, tách:

1. **Kích thước raw value** trước/sau codec và compression.
2. **CPU encode/decode** ở p50/p95/p99, không chỉ thời gian trung bình.
3. **Heap allocations/GC** do ObjectMapper, byte array, String và DTO.
4. **Bytes qua Redis network** với compression/TLS và data shape thực tế.
5. **Redis memory usage** (payload + key overhead + allocator) theo số key.
6. **Latency read/write** gồm connection pool wait, command, retry và giải mã.

Binary codec không mặc nhiên nhanh hơn JSON trong mọi payload nhỏ; nén cũng có thể làm chậm workload vì CPU/latency. Quyết định theo benchmark và khả năng tương thích, không chỉ theo tên công nghệ.

### 16.2. Vì sao key length cũng có chi phí?

Mỗi Redis key giữ cả bytes của tên key và overhead dữ liệu, nên tên key rất dài có thể tăng RAM đáng kể khi có hàng triệu key. Nhưng tên key quá ngắn không có namespace lại dẫn đến collision, khó kiểm tra và mất ranh giới tenant.

Chọn format đủ dễ vận hành, có prefix/version ổn định, giới hạn length và tránh ID nhạy cảm. Không dùng `hashCode()` Java làm key lâu dài vì collision và không phải định danh ổn định xuyên ngôn ngữ/phiên bản.

### 16.3. Metric và log cần phản ánh loại lỗi, không làm lộ value

Đề xuất nhóm metric:

| Metric | Ý nghĩa |
|---|---|
| `redis_cache_hit_total{schema="v2"}` | Số lần cache v2 đọc được |
| `redis_cache_miss_total{reason="not_found"}` | Key không có |
| `redis_decode_failure_total{reason="unsupported_schema"}` | Payload có version không được hỗ trợ |
| `redis_decode_failure_total{reason="invalid_json"}` | Hỏng cú pháp/format |
| `redis_decode_failure_total{reason="identity_mismatch"}` | Payload không khớp key/tenant |
| `redis_wrongtype_total` | Reader dùng sai Redis command/data type |
| `redis_cache_stale_total` | Business version dưới mức yêu cầu |
| `redis_value_bytes` histogram | Phân bố payload bytes |
| `redis_fallback_source_total` | Số lần cache không dùng được, đọc nguồn |
| `redis_migration_v1_read_total` | Reader còn dùng format v1 |

Các metric chỉ là **tên minh họa**, không bắt buộc có sẵn trong Redis/Jedis. Không đưa raw key, user ID, order ID, JWT hoặc payload JSON vào label có cardinality lớn. Dùng trace/correlation ID đã được kiểm soát và che dữ liệu nhạy cảm khi debug.

## 17. Cách chẩn đoán lỗi codec trong môi trường kiểm thử

### 17.1. Kiểm tra Redis type và thời gian sống

~~~redis
TYPE order-summary:v2:T-A:O-108
TTL order-summary:v2:T-A:O-108
STRLEN order-summary:v2:T-A:O-108
GET order-summary:v2:T-A:O-108
~~~

`TYPE` phân biệt `string`, `hash`, `none`,...; `TTL` cho biết key còn expiry không; `STRLEN` hữu ích với Redis String. Không gọi `GET` trên key Hash và coi `WRONGTYPE` là lỗi UTF-8. Trong sản phẩm thật phải kiểm soát quyền và tránh dump raw value chứa PII khi điều tra.

### 17.2. Chẩn đoán key serializer mismatch

Giả sử application Java báo đã ghi key `cart:v1:U-19` nhưng `redis-cli GET cart:v1:U-19` trả `nil`:

1. Xác nhận app và CLI kết nối **cùng Redis deployment, database logical, cluster topology và quyền**.
2. Kiểm tra key có hết TTL, bị evict, sai prefix/version hoặc thuộc tenant khác không.
3. Kiểm tra `keySerializer` đang dùng, không chỉ field value serializer.
4. Trên test environment, so sánh **byte key thực** từ client hoặc instrument codec; nếu JDK serialization sẽ không phải UTF-8 literal.
5. Chỉ sau khi xác định nguyên nhân mới lên kế hoạch sửa writer/reader hoặc di trú. Không quét/xóa toàn keyspace để “reset lỗi serializer”.

Khi Redis Cluster hoạt động, key serializer đổi có thể khiến key nằm shard/slot khác. Không kết luận `MGET`/Lua đa key lỗi chỉ vì Redis thiếu key; có thể do hash slot.

### 17.3. Chẩn đoán value format mismatch

Nếu key tồn tại và `TYPE` là String:

- Có JSON hợp lệ không? Nếu dùng binary/compressed, đừng ép `GET` output thành UTF-8 rồi sửa bằng tay.
- Có envelope `schemaVersion`? Có trùng version mà reader hỗ trợ?
- `updatedAt` là ISO String hay số epoch? Đơn vị là giây hay mili giây?
- `totalMinor` là JSON number, String decimal hay object kiểu metadata?
- Có dấu hiệu class name, Java serialization magic bytes hoặc JSON polymorphic type không?
- Có thiếu field thiết yếu, enum mới, field bị rename hoặc null trong vị trí không cho phép?
- Payload có vượt byte limit hoặc có JSON nesting quá sâu không?

Khi cache malformed nhưng có thể dựng lại, invalidate một cách có điều kiện/fallback nguồn theo chính sách. Nếu value Redis là authoritative, **không xóa dữ liệu gốc** chỉ vì reader mới không decode được: cần backup, forensic, migration và đối soát.

## 18. Ma trận kiểm thử serializer và schema evolution

| Test | Thiết lập | Kết quả phải kiểm tra |
|---|---|---|
| Key UTF-8 đồng nhất | Jedis ghi, Spring StringRedisTemplate đọc | Cùng key bytes, đúng value |
| Key serializer khác | Một client dùng JDK key serialization | Client UTF-8 miss; phát hiện đúng nguyên nhân |
| Unicode và delimiter | Tenant/order có `:`, Unicode, case khác | Key codec không collision và có quy tắc canonical rõ |
| Binary value | Codec trả byte không phải UTF-8 | Không qua `new String(binary)` làm hỏng dữ liệu |
| JSON v2 round-trip | Encode rồi decode `OrderSummary` | Field, kiểu và `Instant` giữ đúng theo độ chính xác đã chọn |
| Unknown schema | Value `schemaVersion=99` | Không parse liều; báo unsupported và fallback policy |
| Thêm optional field | Reader v2 thấy field mới ngoài schema | Hoạt động theo policy compatibility đã công bố |
| Bỏ field bắt buộc | Payload thiếu `orderId` | Reject, không tạo object mặc định sai |
| Sai tenant/order trong payload | Key đúng nhưng payload khác scope | Reject, không trả nhầm tài nguyên |
| Int64 quá ngưỡng JS | Consumer Node.js đọc số lớn | Không silent rounding theo hợp đồng; dùng decimal string nếu cần |
| Enum lạ | Status `REFUNDED` với reader cũ | Không biến thành PAID/PENDING sai |
| JSON timestamp khác đơn vị | seconds vs milliseconds | Decoder theo schema, không đoán dựa vào độ dài số |
| Redis Hash vs String | `GET` trên Hash, `HGET` trên String | Phát hiện `WRONGTYPE` rõ |
| Hash serializer khác | Jedis `HSET field="status"`, Spring khác hashKey serializer | Không nhầm missing field với thiếu dữ liệu nguồn |
| TTL sau `SET` | Key có expiry, writer ghi đè | Chính sách expiry được giữ/đặt lại có chủ ý |
| Rolling deployment | Reader v1/v2 và writer v2 cùng hoạt động | Không phá reader v1, fallback và metric hợp lệ |
| Stale cache | MongoDB version 9, Redis version 8 | API cần read barrier không trả bản 8 |
| Cache corrupted vs Redis unavailable | Payload sai schema vs lỗi network | Phân loại khác nhau, không trả `404` sai |
| Value quá lớn/nesting quá sâu | Payload vượt giới hạn | Reject/limit parser trước khi quá tải |
| Cluster hash slot | Script dùng hai key cùng/khác tag | Xác minh quy tắc multi-key phù hợp |

### 18.1. Unit test Java cho codec

~~~java
import org.junit.jupiter.api.Test;
import java.time.Instant;

import static org.junit.jupiter.api.Assertions.*;

public class OrderJsonCodecTest {
    private final OrderJsonCodec codec = new OrderJsonCodec();

    @Test
    void roundTrip() {
        var original = new OrderSummary(
                "TENANT-A", "O-108", "PAID",
                8L, 255_000L,
                Instant.parse("2026-11-29T10:02:00Z"));

        String json = codec.encode(original);
        OrderSummary decoded =
                codec.decode(json, "TENANT-A", "O-108");

        assertEquals(original, decoded);
        assertTrue(json.contains("\"schemaVersion\":2"));
    }

    @Test
    void rejectsUnknownVersion() {
        String raw = "{\"schemaVersion\":99,\"payload\":{}}";
        assertThrows(IllegalArgumentException.class,
                () -> codec.decode(raw, "TENANT-A", "O-108"));
    }

    @Test
    void rejectsWrongIdentity() {
        var value = new OrderSummary(
                "TENANT-A", "O-108", "PAID",
                8L, 255_000L,
                Instant.parse("2026-11-29T10:02:00Z"));
        String raw = codec.encode(value);
        assertThrows(IllegalArgumentException.class,
                () -> codec.decode(raw, "TENANT-B", "O-108"));
    }
}
~~~

Đây là ví dụ JUnit 5; trong dự án thực cần cấu hình dependency phù hợp. **Unit test không chứng minh** Jedis và Spring gửi cùng Redis bytes: cần integration test với Redis thật (hoặc môi trường tương thích) để kiểm tra key/TTL/type và cách driver truyền dữ liệu.

### 18.2. Integration test giữa hai client

Một kịch bản:

1. Tạo một Redis instance thử, cô lập namespace.
2. Dùng Jedis ghi key `RedisKeyCodec.orderSummary(...)` với JSON `OrderJsonCodec.encode(...)` và TTL 300 giây.
3. Dùng Spring template UTF-8 đã cấu hình đọc đúng key; so raw JSON và giải mã qua cùng codec.
4. Kiểm tra `TYPE=string`, `TTL` còn thời gian, và byte length theo policy.
5. Thử thay `keySerializer` bằng JDK serialization ở test riêng: key trở thành byte khác, không được coi là cache hit.
6. Thử giữ key UTF-8 nhưng thay value serializer; xác minh decode fail được phát hiện, không âm thầm trả null.
7. Khởi động reader v1 và v2 song song, ghi v2 rồi kiểm tra từng reader chỉ đọc namespace mà mình hỗ trợ.
8. Giả lập Redis restart/failover/cache miss: nếu Redis là cache, nguồn có thẩm quyền vẫn phục vụ dữ liệu theo chính sách.

## 19. Bài tập tình huống có đáp án định hướng

### Bài tập 1 — Một key, hai serializer

Dịch vụ A dùng `StringRedisTemplate` lưu key `profile:v1:U-19`. Dịch vụ B dùng `RedisTemplate<Object,Object>` với JDK key serialization để đọc đúng chuỗi đó và nhận `null`. Redis có xóa dữ liệu không?

**Gợi ý:** Chưa có cơ sở kết luận. Byte của key khác nhau vì serializer. B phải dùng UTF-8 String key serializer, hoặc đọc namespace cũ bằng đúng codec rồi migrate. Kiểm tra cùng Redis instance/DB và TTL trước khi nói dữ liệu mất.

### Bài tập 2 — Java record đổi tên field

V1 lưu JSON `{"amount":1000}`; V2 dùng record field `totalMinor`. Có thể đổi class rồi đọc JSON cũ với default `totalMinor=0` không?

**Gợi ý:** Không an toàn: số 0 có thể mang ý nghĩa nghiệp vụ sai. Cần schema version và upcaster/compatibility adapter rõ ràng hoặc key v2 mới; test bản cũ bằng fixture thực.

### Bài tập 3 — Đổi JSON Date

Producer Java ghi `"updatedAt":"2026-11-29T10:02:00Z"`. Consumer mới coi `updatedAt` là epoch milliseconds. Điều gì xảy ra?

**Gợi ý:** Decoder không đúng format có thể ném lỗi hoặc diễn giải sai. Chọn một format nhất quán, version hóa khi đổi và kiểm tra cả timezone/độ chính xác.

### Bài tập 4 — Redis Hash và String

V1 lưu cart bằng `SET cart:U-19 JSON`; V2 chuyển sang `HSET cart:U-19 item qty` và một service khác vẫn gọi `GET cart:U-19`. Cần làm gì?

**Gợi ý:** Redis type đã thay đổi. Dùng key namespace mới và migration/dual-reader rõ; thay JSON serializer không xử lý được `WRONGTYPE`.

### Bài tập 5 — Payload JSON hợp lệ nhưng stale

MongoDB đã commit order version 9, Redis chứa JSON schema v2 với business version 8. Vì sao decode thành công chưa đủ để trả ngay cho người dùng vừa thanh toán?

**Gợi ý:** Serializer chỉ xác minh biểu diễn; tính nhất quán yêu cầu mốc business version. Dùng read barrier/fallback nguồn hoặc cache fill theo version.

### Bài tập 6 — Dữ liệu số lớn và JavaScript

Java lưu `9007199254740993L` thành JSON number trong Redis. Node.js đọc và so khớp số này. Có thể sai ở đâu?

**Gợi ý:** Số lớn hơn ngưỡng chính xác của JavaScript Number. Cần hợp đồng số nguyên dưới dạng string thập phân hoặc decoder hỗ trợ BigInt/kiểu chính xác khác; đây là thay đổi schema cần version.

### Bài tập 7 — TTL bị mất khi nâng cấp

Key v1 có TTL 60 giây, job upgrade đọc raw value rồi gọi `SET same-key newJson`. Sau đó `TTL` trả `-1`. Đây là lỗi codec hay lifecycle?

**Gợi ý:** Do semantics ghi Redis; `SET` thông thường làm mất TTL. Cần dùng namespace v2/TTL mới theo policy, hoặc tùy chọn giữ TTL trên phiên bản phù hợp, và kiểm thử race.

### Bài tập 8 — JDK deserialization với dữ liệu bên ngoài

Một ứng dụng nhận Base64 từ client, decode thành byte và lưu vào Redis; service khác dùng `ObjectInputStream` để dựng object. Vì sao nguy hiểm?

**Gợi ý:** Deserialization không tin cậy có thể thực thi hành vi nguy hiểm tùy classpath/gadget. Không dùng Java object graph serialization làm giao thức cho input không tin cậy; thay bằng DTO + schema/codec allowlist và validation.

### Bài tập 9 — Chuyển cache JSON sang binary codec

Dịch vụ muốn nén/đổi sang MessagePack để giảm network, nhưng nhiều ứng dụng Java cũ và Python đang đọc JSON v2. Cách rollout?

**Gợi ý:** Định nghĩa định dạng v3 và key namespace v3; triển khai reader có fallback/dual-read, đo bytes/CPU, dừng writers cũ trước khi bỏ v2. Không ghi binary vào key v2 rồi để reader cũ hiểu là JSON.

## 20. Checklist trước khi đưa serializer vào production

1. **Key format:** mọi client có dùng cùng byte encoding, delimiter/canonicalization, tenant prefix, schema version và quy tắc Redis Cluster hash tag không?
2. **Redis type:** một key chỉ dùng String/Hash/Set/Sorted Set/Stream đúng hợp đồng; không trộn `GET` với `HGET`?
3. **Value format:** JSON/binary nào, schema version ở đâu, DTO typed hay class metadata động?
4. **Kiểu dữ liệu:** Long/decimal, ISO time, UUID/ObjectId, enum, null/missing có quy tắc rõ và test nhiều ngôn ngữ?
5. **Bảo mật:** có tránh JDK deserialization của untrusted data, Jackson default typing rộng, log PII, payload nén độc hại?
6. **Spring serializers:** `key`, `value`, `hashKey`, `hashValue` đã được cấu hình tường minh và integration test với Jedis/Lettuce?
7. **Schema evolution:** reader cũ có hiểu writer mới không; thay đổi nào phá vỡ hợp đồng; có key v2/v3, upcaster và fixture?
8. **Migration:** có dual-read/fallback, TTL/cửa sổ rollout, metric và kế hoạch rollback; không quét/xóa toàn Redis tùy tiện?
9. **Failure handling:** cache miss khác decode error, unsupported schema, `WRONGTYPE`, Redis unavailable và stale version chưa?
10. **Consistency:** payload version nghiệp vụ có được kiểm tra khi cần RYW/monotonic reads; codec không bị dùng như cơ chế khóa?
11. **Performance:** đã đo bytes, CPU, heap/GC, memory Redis và p95/p99 trên dữ liệu thật?
12. **Ownership:** Redis là cache có thể tái tạo hay store authoritative? Nếu authoritative, migration/lỗi decode không được khiến dữ liệu bị xóa hoặc mất khi TTL.

**Kết luận:** Serializer là một phần của **giao thức dữ liệu giữa Java và Redis**, không chỉ là lựa chọn của framework. Redis nhận đúng **byte** của key, value và các field cấu trúc; vì vậy String UTF-8, JDK serialization, JSON, Hash và binary codec tạo ra những hợp đồng khác nhau. Thiết kế tốt sử dụng key deterministic có namespace/version, DTO và value schema rõ, xử lý đúng số/thời gian/Unicode, tránh deserialize object không tin cậy, kiểm thử giữa nhiều client và di trú bằng versioned keys cùng fallback. Còn việc Redis có phải nguồn dữ liệu có thẩm quyền, liệu cache có quá cũ, hoặc retry có làm thay đổi nghiệp vụ hai lần là những quyết định **nằm ngoài serializer** và phải được bảo vệ bằng hợp đồng dữ liệu/đọc ghi riêng.
