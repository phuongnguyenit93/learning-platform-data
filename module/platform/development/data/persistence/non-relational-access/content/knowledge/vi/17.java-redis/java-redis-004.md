# Đọc ghi đối tượng qua Hash hoặc giá trị đã tuần tự hóa

Một ứng dụng Java muốn cache thông tin khách hàng trong Redis. Đối tượng Java có các thuộc tính **customerId**, **displayName**, **loyaltyPoints** và **updatedAt**. Có ít nhất hai cách lưu phổ biến: đưa từng thuộc tính vào các field của **Redis Hash**, hoặc tuần tự hóa toàn bộ object thành **JSON** rồi ghi vào một **Redis String**. Hai cách đều có thể đọc lại được, nhưng khác hẳn về cách cập nhật từng field, chi phí truyền dữ liệu, version schema, TTL và an toàn khi nhiều request cùng ghi.

Ví dụ, khi người dùng chỉ đổi tên hiển thị, cách lưu Hash có thể dùng **HSET** để đổi đúng field **display_name**; cách lưu JSON thường phải đọc, chuyển thành object, sửa và ghi lại toàn bộ JSON. Nếu hai worker cùng đọc JSON cũ rồi ghi kết quả khác nhau, một thay đổi có thể mất. Ngược lại, nếu Hash lưu thiếu field hoặc mỗi service dùng một serializer khác nhau, document Java cũng có thể bị dựng sai.

Bài thuộc chương **Java và Redis** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, trong chương trình khảo sát cách Java truy cập các mô hình NoSQL document, key-value, wide-column và graph, gồm MongoDB, Redis, Cassandra và Neo4j. Trọng tâm ở đây là Redis: mô hình hóa object trong một key, sử dụng Spring Data Redis, cân nhắc cách serialize và giới hạn bảo đảm của bộ nhớ đệm so với một nguồn dữ liệu bền vững.

Sau bài học, bạn có thể:

- Phân biệt **Redis Hash**, **Redis String chứa JSON**, kiểu dữ liệu Java và serializer dùng để chuyển đổi.
- Thực hiện đọc/ghi Hash qua **StringRedisTemplate** và **HashOperations**, cập nhật nhiều field hoặc chỉ một field.
- Đọc/ghi object đã tuần tự hóa bằng Jackson và cấu hình **RedisTemplate** với value serializer rõ ràng.
- Chọn cách xử lý null, enum, số nguyên, timestamp, schema version và dữ liệu cũ.
- Hiểu TTL gắn với key, khoảng hở giữa ghi và đặt TTL, và cách dùng một lệnh hoặc Lua script khi cần.
- Tránh lost update, ghi đè dữ liệu mới, **WRONGTYPE**, deserialize không an toàn và retry ghi không idempotent.
- Viết contract/integration test để xác nhận **dữ liệu byte thật** trong Redis thay vì chỉ kiểm tra mock Java.

## 1. Redis lưu key và value, không tự hiểu class Java

Redis có các kiểu dữ liệu như **String**, **Hash**, **List**, **Set**, **Sorted Set** và **Stream**. Chúng không phải đối tượng Java. Để lưu **CustomerCacheValue**, ứng dụng phải chọn một biểu diễn trên Redis rồi định nghĩa cách biến đổi **Java → Redis → Java**.

~~~mermaid
flowchart LR
    A["CustomerCacheValue ở Java"] --> B{"Chọn biểu diễn"}
    B --> H["Redis Hash: nhiều field"]
    B --> J["JSON / bytes đã serialize"]
    H --> RH["HSET, HGET, HMGET, HGETALL"]
    J --> RS["SET, GET"]
    RH --> D["Tái tạo object Java"]
    RS --> D
~~~

Với cùng đối tượng:

~~~java
import java.time.Instant;

public record CustomerCacheValue(
    int schemaVersion,
    String tenantId,
    String customerId,
    String displayName,
    long loyaltyPoints,
    Instant updatedAt
) {}
~~~

Giả sử dữ liệu:

~~~text
schemaVersion = 2
tenantId      = org-42
customerId    = customer-100
displayName   = Mai Tran
loyaltyPoints = 150
updatedAt     = 2026-11-29T09:00:00Z
~~~

Hai biểu diễn có thể như sau:

~~~text
Redis key = lp:prod:customers:v2:tenant:<t>:customer:<id>

Cách A - Hash:
  HGETALL <key>
    schema_version -> "2"
    tenant_id      -> "org-42"
    customer_id    -> "customer-100"
    display_name   -> "Mai Tran"
    loyalty_points -> "150"
    updated_at     -> "2026-11-29T09:00:00Z"

Cách B - String:
  GET <key>
    {"schemaVersion":2,"tenantId":"org-42",
     "customerId":"customer-100","displayName":"Mai Tran",
     "loyaltyPoints":150,"updatedAt":"2026-11-29T09:00:00Z"}
~~~

**<t>** và **<id>** là các token định danh đã được encode theo quy ước key của hệ thống, không phải ký tự thật phải gửi lên Redis. Dù dữ liệu có vẻ giống nhau, **Redis TYPE** của key ở cách A là **hash**, ở cách B là **string**. Không thể dùng **HGETALL** trên String hoặc **GET** trên Hash.

### Quy tắc lựa chọn đầu tiên

| Câu hỏi | Hash thường thuận lợi | Serialized String thường thuận lợi |
| --- | --- | --- |
| Cần cập nhật một vài thuộc tính thường xuyên? | Có, HSET/HINCRBY theo field | Cần đọc-sửa-ghi hoặc cơ chế update khác |
| Cấu trúc nhiều cấp, mảng, object phức tạp? | Phải flatten hoặc lưu JSON ở field | JSON mô tả lồng nhau tự nhiên hơn |
| Cần đọc đúng vài thuộc tính? | HGET/HMGET | GET toàn payload; tự parse/lấy field |
| Cần object snapshot đồng nhất của một lần ghi? | Có thể ghi nhiều field bằng một HSET | SET toàn JSON trong một command |
| Muốn trao đổi dữ liệu với công cụ/ngôn ngữ khác? | Có, nếu thống nhất tên field và cách mã hóa giá trị | Có, nếu dùng JSON/schema chuẩn |
| Cần giữ nhiều thuộc tính ở cùng TTL? | Key-level TTL | Key-level TTL |
| Muốn migration từng field dễ dàng? | Có thể dễ hơn nhưng phải xử lý field cũ | Thường cần version và codec/backfill |
| Dữ liệu nhỏ, luôn đọc toàn object? | Có thể dùng | Thường đơn giản hơn |

**Không có lựa chọn luôn nhanh hơn.** Hiệu năng phụ thuộc số field, độ lớn value, kiểu serializer, số lần round-trip, tần suất cập nhật và mức độ tải. Hãy đo thay vì quyết định chỉ dựa trên cú pháp.

## 2. Thiết kế key, tenant và quyền truy cập trước khi thiết kế value

Cả Hash và JSON đều nằm dưới một **Redis key**. Trước khi ghi object, cần quyết định key thuộc **môi trường, service, tenant, loại tài nguyên và phiên bản** nào.

~~~text
lp:prod:customers:v2:tenant:<encodedTenantId>:customer:<encodedCustomerId>
~~~

Trong ví dụ Java dưới đây, ta giả định một factory đã xác thực/encode ID:

~~~java
public interface CustomerRedisKeys {
    String customer(String tenantId, String customerId);
}
~~~

**CustomerRedisKeys** là một interface minh họa. Bản triển khai production cần đặt prefix cố định từ cấu hình, encode các thành phần động không nhập nhằng, giới hạn chiều dài và tránh dấu phân cách hoặc hash tag do user chèn. Không tự dùng email, số điện thoại, token bí mật làm Redis key.

**TenantId phải xuất phát từ ngữ cảnh đã được xác thực/ủy quyền.** Việc Redis key có prefix **tenant:org-42** không tự ngăn một client có quyền GET đọc khóa đó. Redis ACL/network isolation và application authorization vẫn cần thiết.

Một **key dùng đúng một kiểu Redis** cho mỗi version schema. Nếu v1 lưu JSON String còn v2 lưu Hash, hãy đổi prefix/version hoặc triển khai migration được kiểm soát. Nếu cùng key bị hai writer dùng GET và HSET, lỗi **WRONGTYPE** có thể xảy ra.

## 3. Redis Hash: một key chứa nhiều field/value

Hash là một map field → value do Redis quản lý. Những command tiêu biểu:

| Redis command | Ý nghĩa | Điểm cần lưu ý |
| --- | --- | --- |
| **HSET key field value** | Ghi một field hoặc nhiều cặp field/value | Một command có semantics nguyên tử trong Redis |
| **HGET key field** | Đọc một field | Có thể trả nil nếu field hoặc key không tồn tại |
| **HMGET key f1 f2** | Đọc nhiều field được chỉ định | Có thể trả nil cho từng field |
| **HGETALL key** | Lấy toàn bộ field và value | Chi phí tăng theo số field và kích thước Hash |
| **HDEL key field** | Xóa field | Không đồng nghĩa xóa toàn bộ key nếu còn field khác |
| **HEXISTS key field** | Kiểm tra field tồn tại | Kết quả tại thời điểm thực thi, không khóa các writer khác |
| **HLEN key** | Số field | Không phải số object Java |
| **HINCRBY key field n** | Tăng số nguyên trong field | Tránh read-modify-write cho một bộ đếm số nguyên |
| **HSCAN key cursor** | Duyệt field theo cursor | COUNT là gợi ý, có thể lặp/không là snapshot |

Ví dụ thao tác:

~~~text
HSET customer:100 schema_version 2 tenant_id org-42 customer_id customer-100 display_name "Mai Tran" loyalty_points 150
HGET customer:100 display_name
HMGET customer:100 display_name loyalty_points
HINCRBY customer:100 loyalty_points 5
HGETALL customer:100
~~~

**Lệnh HSET nhiều cặp field/value** thực thi như một command, tránh trạng thái trung gian giữa từng HSET riêng lẻ mà các client khác có thể nhìn thấy. Nhưng việc cập nhật ba field cùng lúc vẫn có thể ghi đè dữ liệu mới hơn nếu không kiểm soát version/đồng thời.

### 3.1. Kiểu dữ liệu của field cần định nghĩa ở adapter

Redis Hash không lưu đối tượng Java kiểu **Instant** hay **long** dưới metadata Java. Với **StringRedisTemplate**, ta thường biểu diễn:

- **schema_version**: chuỗi số nguyên theo contract, ví dụ **"2"**.
- **loyalty_points**: chuỗi số nguyên base 10, không dùng Double cho số đếm/ngân sách cần chính xác.
- **updated_at**: ISO-8601 UTC như **2026-11-29T09:00:00Z**.
- **display_name**: UTF-8 String theo serializer.
- **null**: phải quy định là thiếu field, chuỗi rỗng, sentinel hay không hợp lệ. Không ngầm coi **"null"** là Java null.

Khi parse, lỗi **NumberFormatException**, lỗi timestamp và field thiếu là lỗi dữ liệu/contract, không phải lý do tự retry kết nối Redis vô hạn.

## 4. Java: ghi Hash qua StringRedisTemplate

**StringRedisTemplate** được Spring Data Redis thiết kế để dùng key/value/hash field dưới dạng chuỗi với serializer thích hợp. Ở tầng ứng dụng, inject một template được cấu hình bởi Spring và dùng chung; không mở **RedisConnection** riêng cho từng thuộc tính.

~~~java
import java.time.Duration;
import java.util.Map;
import java.util.Objects;

import org.springframework.data.redis.core.HashOperations;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisCustomerHashStore {
    private static final Duration CACHE_TTL =
        Duration.ofMinutes(15);

    private final StringRedisTemplate redis;
    private final CustomerRedisKeys keys;

    public RedisCustomerHashStore(
            StringRedisTemplate redis, CustomerRedisKeys keys) {
        this.redis = Objects.requireNonNull(redis);
        this.keys = Objects.requireNonNull(keys);
    }

    public void put(CustomerCacheValue customer) {
        Objects.requireNonNull(customer);
        if (customer.schemaVersion() != 2) {
            throw new IllegalArgumentException("Schema không hỗ trợ");
        }

        String key = keys.customer(
            customer.tenantId(), customer.customerId());

        Map<String, String> fields = Map.of(
            "schema_version", "2",
            "tenant_id", customer.tenantId(),
            "customer_id", customer.customerId(),
            "display_name", customer.displayName(),
            "loyalty_points",
                Long.toString(customer.loyaltyPoints()),
            "updated_at", customer.updatedAt().toString()
        );

        HashOperations<String, String, String> hashes =
            redis.opsForHash();
        hashes.putAll(key, fields);
        redis.expire(key, CACHE_TTL);
    }
}
~~~

Trong ví dụ, **HashOperations.putAll** dùng operation ghi nhiều field trong một lần gọi Redis phù hợp, sau đó **expire** đặt TTL cho **key**. Nhưng hai lời gọi Java **không phải một transaction**: nếu HSET thành công mà client crash trước EXPIRE, key có thể tồn tại không có TTL. Đây là điểm cần sửa khi chính sách yêu cầu mọi cache phải tự hết hạn.

**Map.of(...)** không cho key/value null. Đối tượng đưa vào cần được validate trước khi ghi: tenantId, customerId, displayName và updatedAt không null; loyaltyPoints phải trong phạm vi nghiệp vụ. Không nên bắt NullPointerException phát sinh từ Map.of rồi chuyển thành lỗi mạng.

Ngoài ra, **putAll không xóa những field cũ** đang có trong Hash. Nếu v1 từng ghi **legacy_name** và v2 không còn field đó, gọi putAll theo v2 sẽ không tự loại legacy_name. Khi cần thay toàn bộ object theo một schema, phải có chiến lược cleanup/version hoặc một operation thay thế có ranh giới nguyên tử thích hợp.

## 5. Java: đọc Hash và tái tạo object có kiểm tra

~~~java
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Map;
import java.util.Optional;

import org.springframework.data.redis.core.HashOperations;

public Optional<CustomerCacheValue> get(
        String tenantId, String customerId) {

    String key = keys.customer(tenantId, customerId);
    HashOperations<String, String, String> hashes =
        redis.opsForHash();
    Map<String, String> fields = hashes.entries(key);

    if (fields == null || fields.isEmpty()) {
        return Optional.empty(); // Key không tồn tại hoặc hết hạn.
    }

    try {
        if (!"2".equals(fields.get("schema_version"))) {
            throw new IllegalArgumentException(
                "Phiên bản Hash không được hỗ trợ");
        }

        String storedTenant =
            require(fields, "tenant_id");
        String storedCustomer =
            require(fields, "customer_id");

        if (!storedTenant.equals(tenantId)
                || !storedCustomer.equals(customerId)) {
            throw new IllegalStateException(
                "Key và payload không cùng định danh");
        }

        return Optional.of(new CustomerCacheValue(
            2,
            storedTenant,
            storedCustomer,
            require(fields, "display_name"),
            Long.parseLong(require(fields, "loyalty_points")),
            Instant.parse(require(fields, "updated_at"))
        ));
    } catch (NumberFormatException
            | DateTimeParseException failure) {
        throw new IllegalStateException(
            "Hash có dữ liệu sai kiểu", failure);
    }
}

private static String require(
        Map<String, String> data, String field) {
    String value = data.get(field);
    if (value == null) {
        throw new IllegalStateException(
            "Thiếu field bắt buộc: " + field);
    }
    return value;
}
~~~

Đoạn này là **hai method minh họa đặt trong RedisCustomerHashStore** ở phần trước; các field **redis/keys** đã được định nghĩa trong class đó. Không copy riêng hai method bên ngoài class mà mong biên dịch độc lập.

**Phân biệt cache miss và dữ liệu hỏng:** Hash rỗng thường biểu thị key không tồn tại; Hash có field sai schema/kiểu là một lỗi hợp đồng dữ liệu, cần metrics và fallback có kiểm soát. Không âm thầm trả Optional.empty cho mọi lỗi parse, vì như vậy có thể che mất một bug serializer hoặc writer đang ghi sai.

Khi chỉ cần tên khách hàng, tránh lấy toàn bộ Hash:

~~~java
String key = keys.customer("org-42", "customer-100");
String name = redis.<String, String>opsForHash()
    .get(key, "display_name");
~~~

Khi cần vài field, dùng **multiGet**:

~~~java
import java.util.List;
import org.springframework.data.redis.core.HashOperations;

HashOperations<String, String, String> hashes =
    redis.opsForHash();
List<String> values = hashes.multiGet(
    key, List.of("display_name", "loyalty_points"));
// Cần kiểm tra phần tử null nếu field không tồn tại.
~~~

**HGET/HMGET** tiết kiệm payload khi Hash lớn và caller chỉ cần vài field. **HGETALL** có độ phức tạp tăng theo số field, nên tránh cho Hash cực lớn hoặc API chỉ dùng một phần nhỏ.

## 6. TTL: Redis Hash hết hạn theo key, không chỉ theo object Java

Thông thường Redis **EXPIRE** áp cho **cả key**, bất kể key chứa String hay Hash:

~~~text
HSET customer:100 name "Mai Tran" points 150
EXPIRE customer:100 900
TTL customer:100
HSET customer:100 name "Mai Nguyen"
TTL customer:100
~~~

**HSET** thay field trên key đang tồn tại thường **giữ TTL của key**, không tự gia hạn. Nếu business muốn sliding expiry, phải có thao tác gia hạn theo policy. Trái lại, **SET** thay toàn giá trị String thông thường sẽ đặt lại cách xử lý TTL nếu không truyền EX/PX hoặc KEEPTTL.

Redis phiên bản mới có tính năng **hash field expiration** (chẳng hạn HEXPIRE/HPEXPIRE trong các phiên bản hỗ trợ), nhưng không nên mặc định mọi cụm Redis và mọi Spring Data Redis client đều có API cho tính năng đó. Trong thiết kế portable, hãy xem **TTL của key** là đơn vị vòng đời cơ bản và kiểm tra tính năng theo version nếu cần TTL riêng từng field.

### 6.1. Tránh khoảng hở giữa HSET và EXPIRE

Với cache bắt buộc có TTL, thực thi hai lệnh độc lập:

~~~text
HSET key f1 v1 f2 v2
-- ứng dụng crash tại đây --
EXPIRE key 900
~~~

có thể tạo key không hết hạn. Có một số hướng:

- Sử dụng **Lua script/Redis Function** để HSET và EXPIRE trong một lượt thực thi ở server.
- Dùng **MULTI/EXEC** cho các lệnh thích hợp và hiểu rằng Redis không rollback lệnh đã thành công nếu lệnh khác lỗi runtime.
- Đặt chính sách cleanup/reconciliation phát hiện key thiếu TTL; không coi đó là thay thế cho thao tác ghi đúng.

Ví dụ Java với Spring Data Redis chạy một script **HSET + EXPIRE** trên một key:

~~~java
import java.time.Duration;
import java.util.List;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class AtomicHashWriter {
    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> writeScript;

    public AtomicHashWriter(StringRedisTemplate redis) {
        this.redis = redis;
        this.writeScript = new DefaultRedisScript<>();
        this.writeScript.setResultType(Long.class);
        this.writeScript.setScriptText("""
            redis.call('HSET', KEYS[1],
                'schema_version', ARGV[1],
                'tenant_id', ARGV[2],
                'customer_id', ARGV[3],
                'display_name', ARGV[4],
                'loyalty_points', ARGV[5],
                'updated_at', ARGV[6])
            redis.call('EXPIRE', KEYS[1], tonumber(ARGV[7]))
            return 1
            """);
    }

    public void put(
            String key, CustomerCacheValue customer,
            Duration ttl) {
        if (ttl == null || ttl.getSeconds() < 1
                || ttl.compareTo(Duration.ofDays(1)) > 0) {
            throw new IllegalArgumentException("TTL không hợp lệ");
        }

        Long result = redis.execute(
            writeScript,
            List.of(key),
            Integer.toString(customer.schemaVersion()),
            customer.tenantId(),
            customer.customerId(),
            customer.displayName(),
            Long.toString(customer.loyaltyPoints()),
            customer.updatedAt().toString(),
            Long.toString(ttl.getSeconds())
        );
        if (!Long.valueOf(1).equals(result)) {
            throw new IllegalStateException(
                "Redis script không xác nhận thành công");
        }
    }
}
~~~

Script thực thi các thao tác với một key trong một đơn vị không bị các lệnh client khác chen vào. Nó có ích để **HSET và EXPIRE đi cùng nhau** khi các đối số đã hợp lệ. Tuy nhiên, **Redis Lua không cung cấp rollback kiểu SQL nếu một lệnh trong script bị lỗi sau khi lệnh trước đã chạy**. Production phải validate dữ liệu/trạng thái key trước mutation, kiểm soát kiểu Redis, quyền ACL, timeout, kích thước script và cách xử lý lỗi. Script trên **không kiểm tra version** hoặc ngăn một writer cũ ghi đè dữ liệu mới, nên chưa giải quyết concurrency.

Trong Redis Cluster, script nhiều key phải thỏa giới hạn hash slot. Ví dụ trên chỉ dùng **một key**, nên không có vấn đề CROSSSLOT giữa nhiều key, miễn key được định tuyến đúng cụm.

## 7. Serialized value: lưu toàn object thành JSON String

Cách thứ hai là chuyển object Java thành JSON và gọi **SET**. Ứng dụng có thể dùng:

- **StringRedisTemplate** với JSON tự encode/decode qua **ObjectMapper**.
- **RedisTemplate<K,V>** với value serializer được cấu hình cụ thể.
- Một bộ mã hóa riêng như CBOR, MessagePack hoặc Protobuf nếu team quản lý schema/compatibility thích hợp.

Bài tập trung vào JSON do dễ đọc bằng công cụ, thuận lợi khi service khác ngôn ngữ và giảm phụ thuộc vào chi tiết class Java.

Ví dụ lệnh:

~~~text
SET customer:100 '{"schemaVersion":2,"tenantId":"org-42","customerId":"customer-100","displayName":"Mai Tran","loyaltyPoints":150,"updatedAt":"2026-11-29T09:00:00Z"}' EX 900
GET customer:100
TYPE customer:100
TTL customer:100
~~~

Một lệnh **SET ... EX 900** ghi JSON và TTL cùng nhau, tránh khoảng hở giữa **SET** và **EXPIRE**. Với Redis String, **SET** là một lệnh nguyên tử về thay toàn giá trị của key; không có trạng thái JSON được ghi một nửa mà client khác đọc được. Nhưng điều này **không ngăn lost update** nếu hai request cùng đọc dữ liệu cũ rồi SET giá trị mới khác nhau.

### So sánh trường hợp cập nhật

~~~text
Hash:
  HSET customer:100 display_name "Mai Nguyen"
  -> chỉ field display_name thay đổi.

JSON String:
  GET customer:100
  -> deserialize object
  -> đổi displayName trong object Java
  -> serialize toàn object
  SET customer:100 new-json EX 900
  -> ghi lại toàn payload, có thể ghi đè thay đổi song song.
~~~

Hash không tự tạo sự nhất quán nghiệp vụ cho mọi field; nếu hai field cần thay đổi cùng điều kiện version, phải thực hiện nguyên tử/conditional update. JSON không nhất thiết sai: nếu object nhỏ, toàn bộ payload luôn được ghi cùng lúc và cần snapshot thống nhất, nó có thể là lựa chọn đơn giản.

## 8. Java: JSON codec với Jackson ObjectMapper

Một cách an toàn, dễ kiểm soát là serialize một kiểu Java **được chỉ định rõ**, thay vì bật polymorphic deserialization tùy ý theo tên class do dữ liệu Redis cung cấp.

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

public final class CustomerJsonCodec {
    private final ObjectMapper mapper;

    public CustomerJsonCodec() {
        this.mapper = new ObjectMapper()
            .registerModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
    }

    public String encode(CustomerCacheValue value)
            throws JsonProcessingException {
        if (value == null || value.schemaVersion() != 2) {
            throw new IllegalArgumentException(
                "Không thể serialize schema này");
        }
        return mapper.writeValueAsString(value);
    }

    public CustomerCacheValue decode(String json)
            throws JsonProcessingException {
        CustomerCacheValue value =
            mapper.readValue(json, CustomerCacheValue.class);
        if (value == null || value.schemaVersion() != 2) {
            throw new IllegalArgumentException(
                "Schema JSON không được hỗ trợ");
        }
        return value;
    }
}
~~~

**JavaTimeModule** cho phép xử lý **Instant** theo cấu hình Jackson phù hợp. Tùy dependency/version, module được cấu hình qua Spring Boot ObjectMapper, nhưng **không được đoán**: cần test round-trip. Khi dùng Spring Boot, có thể inject ObjectMapper đã được cấu hình chung, thay vì tự tạo nhiều instance với các quy tắc thời gian khác nhau.

**Đừng bật Jackson default typing không giới hạn trên dữ liệu không tin cậy.** JSON chứa metadata class tùy ý, hoặc Java native serialization từ nguồn bị thao túng, có thể tạo rủi ro deserialize kiểu không mong muốn. Ưu tiên kiểu đích rõ và JSON schema/validator do service kiểm soát.

## 9. Java: lưu và đọc JSON bằng StringRedisTemplate

~~~java
import java.time.Duration;
import java.util.Optional;

import com.fasterxml.jackson.core.JsonProcessingException;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisCustomerJsonStore {
    private static final Duration CACHE_TTL =
        Duration.ofMinutes(15);

    private final StringRedisTemplate redis;
    private final CustomerRedisKeys keys;
    private final CustomerJsonCodec codec;

    public RedisCustomerJsonStore(
            StringRedisTemplate redis,
            CustomerRedisKeys keys,
            CustomerJsonCodec codec) {
        this.redis = redis;
        this.keys = keys;
        this.codec = codec;
    }

    public void put(CustomerCacheValue customer)
            throws JsonProcessingException {
        String key = keys.customer(
            customer.tenantId(), customer.customerId());
        String json = codec.encode(customer);

        // Một SET với TTL, không có HSET/EXPIRE tách rời.
        redis.opsForValue().set(key, json, CACHE_TTL);
    }

    public Optional<CustomerCacheValue> get(
            String tenantId, String customerId)
            throws JsonProcessingException {

        String key = keys.customer(tenantId, customerId);
        String json = redis.opsForValue().get(key);
        if (json == null) {
            return Optional.empty();
        }

        CustomerCacheValue value = codec.decode(json);
        if (!tenantId.equals(value.tenantId())
                || !customerId.equals(value.customerId())) {
            throw new IllegalStateException(
                "JSON chứa sai tenantId/customerId");
        }
        return Optional.of(value);
    }
}
~~~

Mẫu này có những ưu điểm:

- **GET/SET** rõ ràng; Redis không cần biết field Java bên trong JSON.
- **SET với Duration** đặt TTL cùng lượt ghi.
- Có schemaVersion và kiểm tra tenantId/customerId để không chấp nhận một JSON bị ghi nhầm key.
- Có thể kiểm tra dữ liệu bằng Redis CLI hoặc công cụ quản trị như một chuỗi JSON.

Và những giới hạn:

- Cập nhật một field phải encode và ghi lại **toàn JSON**, trừ khi dùng RedisJSON hoặc một giải pháp update khác được triển khai riêng.
- Nếu object lớn, mỗi lần ghi có thêm chi phí serialize, network và tạo chuỗi/byte mới.
- Nếu schema đổi, decoder cũ có thể không hiểu field/enum mới. Phải có versioning và migration.
- **JsonProcessingException** là lỗi mapping/payload, không nên được biến thành “cache miss” hoặc retry mạng vô hạn.
- Khi Redis không phải nguồn dữ liệu chính, một cache miss/corruption có thể fallback tới dữ liệu nguồn với rate limit và metrics; không trả dữ liệu tenant khác chỉ vì codec parse được.

## 10. RedisTemplate: serializer của key, value, hashKey và hashValue là độc lập

Spring Data Redis cho phép dùng **RedisTemplate<K,V>** với serializer riêng. Bốn khái niệm cần phân biệt:

| Thành phần | Thực chất được serialize | Ví dụ lựa chọn |
| --- | --- | --- |
| **keySerializer** | Tên Redis key | StringRedisSerializer |
| **valueSerializer** | Giá trị của Redis String và cấu trúc tương ứng theo API | JSON serializer có kiểu cụ thể |
| **hashKeySerializer** | Tên field trong Redis Hash | StringRedisSerializer |
| **hashValueSerializer** | Giá trị của field trong Redis Hash | StringRedisSerializer, JSON serializer hoặc serializer có schema |

**Thay valueSerializer không tự đổi hashValueSerializer.** Nếu một service cấu hình chỉ key và value, sau đó gọi HashOperations, dữ liệu hash field có thể được encode theo serializer mặc định/khác mong đợi. Dấu hiệu là HGETALL trả chuỗi byte không đọc được hoặc một service đọc field bằng StringRedisTemplate không thấy đúng tên.

### 10.1. Một RedisSerializer kiểu cụ thể

Thay vì serialize object bằng Java native binary, có thể định nghĩa serializer JSON theo kiểu **CustomerCacheValue**:

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.data.redis.serializer.RedisSerializer;
import org.springframework.data.redis.serializer.SerializationException;

public final class CustomerJsonRedisSerializer
        implements RedisSerializer<CustomerCacheValue> {

    private final ObjectMapper mapper;

    public CustomerJsonRedisSerializer(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public byte[] serialize(CustomerCacheValue value)
            throws SerializationException {
        if (value == null) {
            return null;
        }
        if (value.schemaVersion() != 2) {
            throw new SerializationException(
                "Chỉ hỗ trợ schemaVersion=2");
        }
        try {
            return mapper.writeValueAsBytes(value);
        } catch (JsonProcessingException failure) {
            throw new SerializationException(
                "Không serialize được CustomerCacheValue", failure);
        }
    }

    @Override
    public CustomerCacheValue deserialize(byte[] data)
            throws SerializationException {
        if (data == null) {
            return null;
        }
        try {
            CustomerCacheValue value =
                mapper.readValue(data, CustomerCacheValue.class);
            if (value == null || value.schemaVersion() != 2) {
                throw new SerializationException(
                    "Schema JSON không được hỗ trợ");
            }
            return value;
        } catch (JsonProcessingException failure) {
            throw new SerializationException(
                "JSON Redis không hợp lệ", failure);
        }
    }
}
~~~

Ở đây mapper là một dependency được cấu hình cho **Java records và Instant**. Trong production nên kiểm tra null contract, giới hạn kích thước payload, trường thiếu, payload dữ liệu cũ và xử lý exception theo quy tắc domain. Đoạn code tránh Deserialize vào **Object.class** cùng type name lấy từ dữ liệu tùy ý.

### 10.2. Cấu hình template với serializer tường minh

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration
public class CustomerRedisConfig {

    @Bean("customerValueRedisTemplate")
    public RedisTemplate<String, CustomerCacheValue>
            customerValueRedisTemplate(
                RedisConnectionFactory factory,
                ObjectMapper mapper) {

        RedisTemplate<String, CustomerCacheValue> template =
            new RedisTemplate<>();

        template.setConnectionFactory(factory);
        template.setKeySerializer(new StringRedisSerializer());
        template.setValueSerializer(
            new CustomerJsonRedisSerializer(mapper));
        template.setHashKeySerializer(new StringRedisSerializer());
        template.setHashValueSerializer(new StringRedisSerializer());
        template.afterPropertiesSet();
        return template;
    }
}
~~~

Với **RedisTemplate<String, CustomerCacheValue>**, thao tác **opsForValue().set(key, customer, ttl)** sẽ dùng valueSerializer đã chỉ định. Trong cấu hình trên, hash values vẫn dùng **StringRedisSerializer**, có nghĩa một **HashOperations** sử dụng template đó phải được gọi với giá trị field tương thích String, không phải tự động serialize **CustomerCacheValue** vào từng field.

Ví dụ code tiêu thụ:

~~~java
import java.time.Duration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.redis.core.RedisTemplate;

public final class TypedCustomerCache {
    private final RedisTemplate<String, CustomerCacheValue> redis;

    public TypedCustomerCache(
            @Qualifier("customerValueRedisTemplate")
            RedisTemplate<String, CustomerCacheValue> redis) {
        this.redis = redis;
    }

    public void put(String key, CustomerCacheValue value) {
        redis.opsForValue().set(
            key, value, Duration.ofMinutes(15));
    }

    public CustomerCacheValue find(String key) {
        return redis.opsForValue().get(key);
    }
}
~~~

**Cần tránh phụ thuộc default serializer** khi nhiều service hoặc thư viện cùng truy cập Redis. Đặc biệt, **JdkSerializationRedisSerializer** tạo biểu diễn gắn với Java class và có rủi ro bảo mật khi deserialize dữ liệu không tin cậy; không dùng Java native serialization làm chuẩn trao đổi cross-service. Nếu dự án dùng RedisTemplate mặc định, kiểm tra lại mọi serializer đã được thiết lập trước khi rollout.

## 11. Vì sao hai service cùng dùng RedisTemplate vẫn có thể không đọc được dữ liệu?

Hãy xét hai service:

~~~text
Service A:
  keySerializer       = StringRedisSerializer
  valueSerializer     = JSON UTF-8
  hashKeySerializer   = StringRedisSerializer
  hashValueSerializer = StringRedisSerializer

Service B:
  keySerializer       = JDK binary
  valueSerializer     = JDK binary
  hashKeySerializer   = JDK binary
  hashValueSerializer = JDK binary
~~~

Mặc dù cả hai dùng tên Java logic **customer:100**, tên key trên Redis thực sự có thể là hai dãy byte khác nhau. Service B cũng không tự giải mã JSON mà service A ghi. Vì Redis dùng byte, điều cần tương thích là **wire format**, không phải tên interface Java.

Các lỗi thường gặp:

- **GET** trả null do key được serialize thành bytes khác nhau.
- **WRONGTYPE** khi tưởng String nhưng thực ra key là Hash.
- **SerializationException** khi JSON bị giải bằng JDK serializer hoặc ngược lại.
- **ClassNotFoundException**/không tương thích class trong dữ liệu JDK serialization sau refactor package.
- **Instant** bị diễn giải khác do thiếu JavaTimeModule hoặc cấu hình timestamp.
- Field tên khác do naming policy của Jackson hoặc Redis Hash mapper.
- Một service ghi String **"null"**, service khác nghĩ key bị thiếu.

Để xác minh, dùng Redis CLI hoặc native client xem **TYPE**, **TTL**, **HGETALL**, **GET** và raw bytes trong môi trường kiểm thử. Đừng kết luận cache không có dữ liệu chỉ vì một RedisTemplate khác config đọc ra null.

## 12. Cập nhật đồng thời: Hash và JSON đều cần hợp đồng

Giả sử cùng khách hàng có **loyaltyPoints = 150**. Hai worker cùng xử lý cộng 10 điểm:

~~~text
Worker A: GET -> points = 150
Worker B: GET -> points = 150
Worker A: SET JSON points = 160
Worker B: SET JSON points = 160
Kết quả 160, đáng lẽ 170 nếu có hai giao dịch cộng điểm.
~~~

Nếu lưu Hash và dùng **HINCRBY**, hai phép tăng trên cùng field được server áp theo từng command nguyên tử:

~~~java
String key = keys.customer("org-42", "customer-100");
Long newTotal = redis.<String, String>opsForHash()
    .increment(key, "loyalty_points", 10L);
~~~

**Cảnh báo:** code trên giả định key đã tồn tại với đúng kiểu **Hash**, field có giá trị số nguyên hợp lệ, và nghiệp vụ cho phép tăng điểm. Nếu key đã hết hạn hoặc chưa tồn tại, **HINCRBY** có thể tạo key/field mới, khiến một “object khách hàng” bị thiếu schema, tenant và metadata. Nếu yêu cầu chỉ tăng khi object tồn tại, cần Lua/conditional logic phù hợp.

Ngoài ra, **HINCRBY không idempotent**. Nếu Redis xử lý tăng rồi phản hồi mất, client retry mù có thể cộng điểm hai lần. Dùng operationId/deduplication ở nguồn dữ liệu có bảo đảm phù hợp khi đây là nghiệp vụ quan trọng.

### 12.1. Version field và optimistic update cho Hash

Với workflow cập nhật trạng thái dựa trên version, một script có thể kiểm tra version và cập nhật nhiều field trước khi trả kết quả:

~~~lua
-- KEYS[1] là Redis Hash của một customer.
-- ARGV[1] = expected version hiện tại
-- ARGV[2] = display_name mới
-- ARGV[3] = next version
local current = redis.call('HGET', KEYS[1], 'version')
if not current then
  return -1  -- Hash không tồn tại hoặc thiếu version.
end
if current ~= ARGV[1] then
  return 0   -- Có writer khác đã thay version.
end

redis.call('HSET', KEYS[1],
  'display_name', ARGV[2],
  'version', ARGV[3])
return 1
~~~

Trong Java, caller phải truyền **nextVersion** được tính từ **expectedVersion**, xử lý trạng thái -1/0/1 và kiểm tra đầu vào. Script trên minh họa CAS, không bao gồm ràng buộc schema/tenant trong dữ liệu Hash và không được gọi thành một giao dịch nhiều datastore. Lua không rollback kiểu SQL nếu một thao tác đã chạy rồi thao tác sau lỗi runtime; validate toàn bộ điều kiện quan trọng trước mutation.

**Điều kiện tiên quyết của ví dụ CAS:** Hash phải có field **version** (ví dụ tạo lần đầu với version=1). Các mẫu Hash ở mục trước chỉ ghi **schema_version**, chưa tạo field **version**; đây là hai field khác mục đích. Khi chọn cơ chế optimistic locking, cần bổ sung version vào thao tác tạo mới, luôn tăng nó ở đường cập nhật, và **không gọi putAll vô điều kiện** trên object cũ vì việc đó sẽ bỏ qua CAS.

**HSET chỉ sửa field và thường giữ TTL key đang có**; script này không tự đặt TTL cho Hash thiếu hạn. Nếu nghiệp vụ yêu cầu “mỗi phiên có hard expiry”, việc gia hạn/giữ TTL phải được thêm vào hợp đồng chứ không dựa vào sự tồn tại của version.

### 12.2. JSON read-modify-write cần WATCH hoặc mô hình khác

Với JSON String, **GET → deserialize → sửa → SET** không an toàn khi nhiều writer cạnh tranh. Redis cung cấp **WATCH/MULTI/EXEC** để phát hiện key đổi giữa lúc đọc và lúc thực thi SET; client cần giữ đúng connection và xử lý conflict. Hoặc thiết kế một script/RedisJSON module (nếu được triển khai) với update có điều kiện phù hợp.

Không mặc định Lua của Redis lõi có hàm cập nhật một thuộc tính JSON bên trong String. Nếu script chỉ thao tác byte String, nó cần tự xử lý JSON hoặc nhận payload đã chuẩn bị ở Java; với JSON phức tạp, phương án đọc-sửa-ghi an toàn có thể đắt hoặc không thuận tiện bằng Hash.

Trong cả hai cách, nếu nhiều service cùng sửa state quan trọng, cân nhắc **MongoDB/Cassandra/Neo4j làm nguồn dữ liệu chính** phù hợp với mô hình truy cập, còn Redis giữ cache/projection. Redis cũng có persistence/replication nhưng phải thiết kế đúng nếu được chọn làm nguồn dữ liệu chính, không thể lấy TTL/cache semantics làm bảo đảm giao dịch hay durability.

## 13. Tính nhất quán giữa nhiều field và xung đột writer

Khi ghi **HSET nhiều cặp**, các field trong command đó được cập nhật cùng lượt; nhưng trường hợp sau vẫn có thể xảy ra:

~~~text
Writer A đọc phiên bản v2, loyalty=150.
Writer B tăng loyalty bằng HINCRBY -> 170.
Writer A gọi putAll với object cũ -> loyalty=150.
Kết quả mất cập nhật của B.
~~~

Từ đó:

- Nếu field do nhiều luồng ghi, **không dùng full object putAll vô điều kiện** để update.
- Dùng **HINCRBY** cho counter khi phù hợp; CAS/version cho update phụ thuộc trạng thái hiện tại.
- Tách những field có owner và nhịp cập nhật khác nhau nếu một Hash chung tạo cạnh tranh.
- Nếu cần một snapshot toàn object thuộc transaction logic, cân nhắc một lệnh HSET nhiều field với version check hoặc SET JSON theo CAS; không gộp nhiều lệnh độc lập rồi kỳ vọng chúng all-or-nothing.
- Đối với multi-key operations, Redis Cluster có ràng buộc **hash slot**; nếu cần script nhiều key, đặt hash tags theo phạm vi aggregate phù hợp, tránh dồn mọi key một tenant vào một slot quá nóng.

**Redis MULTI/EXEC không cung cấp rollback đầy đủ nếu một command lỗi runtime.** Không dùng nó như bảo đảm ACID kiểu RDBMS cho giao dịch phức tạp nhiều đối tượng.

## 14. Khi nào chọn Hash, khi nào chọn JSON và khi nào không chọn Redis?

| Tình huống | Lựa chọn khởi đầu | Lý do |
| --- | --- | --- |
| Hồ sơ nhỏ, API luôn đọc cả object | JSON String | Một GET, schema rõ và codec dễ tái sử dụng |
| Một số field số nguyên được cập nhật thường xuyên | Hash | HINCRBY/HSET đúng field, tránh serialize toàn object |
| Lưu session với một số thuộc tính đơn giản | Hash hoặc JSON | Chọn theo pattern đọc/ghi và hard expiry; TTL theo key |
| Object có nhiều nested list/map | JSON String | Giữ cấu trúc tự nhiên, đỡ flatten |
| Cache chỉ dùng vài field từ object lớn | Hash | HGET/HMGET giảm payload, nếu Hash không quá lớn |
| Dữ liệu thay đổi liên tục bởi nhiều writer | Hash + CAS hoặc storage phù hợp khác | Không giải quyết chỉ bằng chọn Hash/JSON |
| Cần tìm kiếm theo thuộc tính đa dạng | MongoDB/Neo4j/Cassandra theo access pattern, hoặc index riêng | Redis GET/HGET cần biết key, không có query engine tổng quát mặc định |
| Cache có thể mất do eviction | Hash hoặc JSON đều được nếu có nguồn phục hồi | Phân biệt cache miss với mất dữ liệu không được phép |
| Ghi giao dịch nhiều đối tượng, cần audit chính xác | Đánh giá nguồn lưu trữ có bảo đảm thích hợp | Không dùng Redis Hash/String thay hợp đồng transaction nghiệp vụ |

### Chi phí mạng và bộ nhớ

- **Hash**: mỗi field/value có chi phí metadata; các Hash nhỏ có thể dùng encoding tiết kiệm bộ nhớ tùy Redis version/config. HGETALL với rất nhiều field sẽ tốn CPU và network.
- **JSON String**: dễ nén hoặc mã hóa theo codec ngoài Redis, nhưng mỗi cập nhật nhỏ thường phải gửi toàn payload; JSON có overhead tên trường lặp lại.
- **Serialization**: JSON parse/encode tốn CPU Java và cấp phát bộ nhớ; Hash cũng cần parse field từ chuỗi và tạo Map/record.
- **Round-trip**: nhiều HGET riêng có thể chậm hơn HMGET hoặc một GET; pipeline có thể giảm round-trip nhưng không tự tạo transaction.
- **TTL**: thay String bằng SET có thể reset TTL; cập nhật field Hash thường giữ TTL, nên cần quyết định muốn gia hạn hay không.

Benchmark phải đo **p50/p95/p99, CPU Redis/Java, bytes sent/received, memory per key, GC, số command và mức cạnh tranh**, dùng dữ liệu cùng kích thước với production.

## 15. Schema version, serializer và quá trình chuyển đổi

Cache không tồn tại độc lập với phiên bản service. Ví dụ v1 có:

~~~json
{
  "customerId": "customer-100",
  "displayName": "Mai Tran"
}
~~~

v2 bổ sung schemaVersion, tenantId, loyaltyPoints và updatedAt. Nếu decoder v2 yêu cầu đầy đủ field nhưng key cũ còn tồn tại, đọc cache có thể lỗi.

Một số chiến lược:

1. **Version trong key:** ví dụ **customers:v2:...**, giúp code mới tránh nhầm payload v1 với v2.
2. **Version trong payload:** **schemaVersion:2** hoặc **schema_version=2** để kiểm tra khi đọc và phục vụ migration.
3. **Dual-read có thời hạn:** thử key v2, nếu thiếu thì đọc v1 theo adapter tương thích, sau đó ghi v2 nếu hợp lệ.
4. **Backfill theo batch:** với dữ liệu phải giữ, chuyển đổi key/value và kiểm soát TTL còn lại, nguồn ghi đồng thời.
5. **Invalidate và warm lại:** nếu Redis chỉ làm cache tái tạo được, có thể đổi prefix rồi để v1 tự expire thay vì chuyển toàn bộ.
6. **Chốt thời điểm bỏ v1:** chỉ khi không còn writer/reader cũ, metric fallback đạt ngưỡng và có kế hoạch rollback.

**Không đổi Hash ↔ JSON ngay trên cùng key trong khi có hai phiên bản service đang chạy.** Writer dùng HSET và writer dùng SET trên cùng key sẽ tạo lỗi WRONGTYPE, mất field hoặc thay kiểu value tùy thứ tự. Dùng key version khác nhau hoặc một giai đoạn chuyển đổi có cơ chế kiểm soát rõ.

### Những rủi ro cụ thể khi chuyển đổi

| Thay đổi | Rủi ro | Biện pháp |
| --- | --- | --- |
| Hash field **display_name** → **name** | Reader cũ không thấy field | Dual-write/dual-read có hạn, backfill |
| JSON enum **ACTIVE** → **ENABLED** | Decoder cũ không nhận giá trị | Versioned enum mapping hoặc compatibility adapter |
| long → int | Tràn hoặc mất chính xác | Xác nhận range, giữ long nếu cần |
| Instant ISO String → epochMillis | Sai đơn vị/giờ và parse lỗi | Schema version, codec riêng, round-trip test |
| JSON String → Hash | WRONGTYPE khi dùng cùng key | Đổi key version, backfill, đo fallback |
| Thay serializer sang Java binary | Dữ liệu cross-language không đọc được | Tránh thay mặc định, đặt codec có định dạng ổn định |
| Cache v1 hết TTL giữa backfill | Read miss, TTL không còn | Chấp nhận và tái tạo từ nguồn, không hồi sinh session |

Với dữ liệu có thời hạn bảo mật (session, OTP), **không tự kéo dài TTL** khi migrate chỉ để phục vụ tương thích. Với khóa mất TTL vô tình, cần phát hiện và dọn đúng policy thay vì giả định sẽ tự expire.

## 16. Null, field thiếu và dữ liệu lỗi: ba trạng thái khác nhau

Một decoder phải biết cách xử lý các trường hợp:

- **Key không tồn tại:** Redis GET trả null; HGETALL thường trả Map rỗng. Đây có thể là cache miss.
- **Hash tồn tại nhưng thiếu field bắt buộc:** lỗi schema, không biến thành object hợp lệ bằng mặc định nguy hiểm.
- **Hash field có giá trị chuỗi rỗng:** khác hẳn không có field; có thể hợp lệ hoặc không theo domain.
- **JSON có field null:** cần phân biệt với field không có; giá trị mặc định của record/class mapper có thể che lỗi.
- **JSON rỗng hoặc hỏng:** parse lỗi; cần metrics và fallback/recovery, không retry cùng bytes mãi.
- **Key khác kiểu:** Redis báo WRONGTYPE, nghĩa là writer/config/key collision hoặc migration có vấn đề.
- **Schema version lạ:** có thể do writer mới hơn; không đoán kiểu rồi cố parse.

Với Redis là cache, chính sách thường là **ghi nhận lỗi decode theo namespace/schema, invalidation có kiểm soát, lấy lại từ nguồn đúng tenant rồi warm cache**. Nhưng cần tránh làm mọi request đồng loạt đánh sập database khi cache hỏng: áp rate limit, single-flight hoặc circuit breaker cho đường fallback.

Với Redis là nguồn dữ liệu chính, không thể đơn giản **DEL key lỗi rồi coi là cache miss**; phải có repair/backup/reconciliation và xử lý nghiệp vụ theo mức độ rủi ro.

## 17. Retry, timeouts và trạng thái ghi chưa rõ

Khi **GET** lỗi vì mất kết nối tạm thời, thử lại có giới hạn/backoff/jitter có thể phù hợp, miễn là còn deadline và yêu cầu nhất quán cho phép. Nhưng khi **SET**, **HSET** hoặc **HINCRBY** timeout, server có thể đã thực hiện thao tác rồi mà client không nhận được phản hồi.

| Thao tác | Retry sau timeout | Ghi chú |
| --- | --- | --- |
| **GET/HGET/HMGET** | Thường có thể nếu được phép đọc lại | Giá trị có thể thay đổi giữa hai lần đọc |
| **SET cùng JSON và cùng TTL** | Hiệu ứng value có thể lặp, nhưng TTL bị đặt lại | Không idempotent tuyệt đối về deadline/trạng thái cạnh tranh |
| **HSET field = giá trị cố định** | Có thể ổn nếu không ghi đè writer mới hơn | Cần version/condition nếu có cạnh tranh |
| **HINCRBY +10** | Không retry mù | Có thể tăng hai lần |
| **SET NX idempotency marker** | Kết quả timeout chưa rõ | Đọc trạng thái marker/operationId và đối soát |
| **Script nhiều thao tác** | Phụ thuộc script và business semantics | Timeout không nói script chưa chạy |

Lưu **operationId** ổn định theo yêu cầu và dùng deduplication tại ranh giới nghiệp vụ đối với tác dụng không lặp được. Không sinh operationId mới trong mỗi attempt. Khi lỗi mapper xảy ra (ví dụ JSON thiếu trường), retry kết nối không sửa được dữ liệu.

**Command timeout ở Java không phải bằng chứng Redis đã rollback.** Với workflow quan trọng, cần một giao thức xác nhận/đối soát rõ.

## 18. Bảo mật dữ liệu đối tượng

Redis key và value có thể chứa dữ liệu cá nhân. Dù Redis thường được dùng như cache trong mạng nội bộ, cần:

- **Không đưa password, access token, OTP, secret hoặc PII trực tiếp vào tên key**. Nếu cần định danh dẫn xuất, dùng opaque ID hoặc cơ chế HMAC có khóa được quản lý.
- **Không log toàn JSON/Hash** ở production khi chứa thông tin nhạy cảm; chỉ log operationId, key namespace đã che và error category.
- **Hạn chế serializer polymorphic không an toàn** và không deserialize Java native object từ dữ liệu có thể bị chỉnh sửa.
- **Giới hạn size** của JSON/field trước khi ghi và sau khi đọc; một value rất lớn có thể gây thiếu heap hoặc chậm Redis.
- **Đặt TTL** theo mục đích và tuân thủ revoke/hard expiry cho session. Không cho cache giữ dữ liệu nhạy cảm lâu hơn chính sách.
- **Kiểm tra tenantId** từ ngữ cảnh đã xác thực và trong key/payload, nhưng không coi payload có tenantId đúng là thay thế authorization.
- **Phân quyền Redis ACL**, hạn chế command nguy hiểm, bảo vệ network/TLS/credential và tách môi trường khi phù hợp.
- **Kiểm soát backup/replication/eviction**: TTL không chứng minh dữ liệu đã bị xóa khỏi mọi bản sao lưu.

Nếu dùng field-level encryption, search/sort/cập nhật từng Hash field có thể bị hạn chế; cần thiết kế key management, version encryption và rotation, không chỉ mã hóa serializer một cách tùy tiện.

## 19. Kiểm thử đúng biểu diễn Redis chứ không chỉ test mock

Mock **StringRedisTemplate** có thể xác nhận service gọi **opsForValue().set**, nhưng không chứng minh JSON serializer, hashKey serializer hoặc TTL hoạt động đúng trên Redis thật. Cần cả **unit test codec** lẫn **integration test** với Redis phù hợp, có thể dùng Testcontainers.

| Trường hợp | Điều phải kiểm tra |
| --- | --- |
| Ghi Hash với customer v2 | Redis TYPE=hash, HGETALL có đúng field/kiểu chuỗi |
| Ghi JSON với cùng customer | Redis TYPE=string, GET là JSON UTF-8 đọc được |
| Round-trip Instant | Giữ đúng thời điểm UTC và độ chính xác đã chọn |
| Enum/null/field thiếu | Decode theo hợp đồng, không che lỗi |
| Hash HGET/HMGET | Field cần lấy đúng; field không có được xử lý rõ |
| Hash HSET một field | Các field khác được giữ; TTL không bị mất ngoài ý muốn |
| JSON SET có TTL | TTL được đặt cùng lượt ghi |
| Crash giữa HSET và EXPIRE (flow tách lệnh) | Test làm lộ nguy cơ key không hết hạn |
| Lua HSET + EXPIRE | Kiểm tra TTL và type đúng khi script thành công |
| Two writers cập nhật từ object cũ | Test phát hiện lost update và kiểm chứng CAS |
| HINCRBY khi key không tồn tại | Không vô tình tạo object thiếu metadata |
| Giá trị JSON hỏng | Không retry vô hạn; metric/fallback hoạt động |
| RedisTemplate serializer khác nhau | Test cho thấy wire format không tương thích |
| Redis String được đọc như Hash | Xử lý WRONGTYPE có phân loại |
| Cache v1 còn tồn tại khi deploy v2 | Dual-read/version hoặc invalidate theo kế hoạch |
| Tenant A/B có cùng customerId | Không va chạm, không truy cập ngoài quyền |
| Redis Cluster, script nhiều key | Hash slot đúng và không dồn hot key quá mức |
| TTL/eviction/failover | Không giả định Redis luôn giữ cache hoặc transaction có durability tuyệt đối |

### 19.1. Unit test Jackson codec

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class CustomerJsonCodecTest {
    private final CustomerJsonCodec codec =
        new CustomerJsonCodec();

    @Test
    void roundTripsKnownCustomer() throws Exception {
        CustomerCacheValue original = new CustomerCacheValue(
            2, "org-42", "customer-100", "Mai Tran",
            150L, Instant.parse("2026-11-29T09:00:00Z"));

        String json = codec.encode(original);
        CustomerCacheValue copy = codec.decode(json);

        assertEquals(original, copy);
        assertTrue(json.contains("\"schemaVersion\":2"));
    }

    @Test
    void rejectsUnknownSchema() {
        assertThrows(
            IllegalArgumentException.class,
            () -> codec.decode("""
                {"schemaVersion":99,
                 "tenantId":"org-42",
                 "customerId":"customer-100",
                 "displayName":"Mai Tran",
                 "loyaltyPoints":150,
                 "updatedAt":"2026-11-29T09:00:00Z"}
                """));
    }
}
~~~

Test này kiểm tra codec ở Java, không kiểm tra RedisSerializer hay byte layout khi template chạy. Tách hai lớp test để định vị lỗi: **codec sai** khác với **cấu hình template/connection sai**.

### 19.2. Integration test TYPE, TTL và field

Một integration test với Redis thật có thể thực hiện:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.springframework.data.redis.connection.DataType;

// Trong một integration test có keys, hashStore và redis được inject:
String key = keys.customer("org-42", "customer-100");

hashStore.put(new CustomerCacheValue(
    2, "org-42", "customer-100", "Mai Tran",
    150L, java.time.Instant.parse("2026-11-29T09:00:00Z")
));

assertEquals(DataType.HASH, redis.type(key));
assertEquals("Mai Tran",
    redis.<String, String>opsForHash()
        .get(key, "display_name"));

Long remaining = redis.getExpire(
    key, java.util.concurrent.TimeUnit.SECONDS);
assertTrue(remaining != null && remaining > 0);
~~~

Đây là fragment giả định các biến **keys**, **hashStore** và **redis** đã được inject trong integration test. Các lời gọi JUnit assertions không phụ thuộc cờ **-ea** của JVM. Dù giá trị TTL dương, phép đo phụ thuộc thời gian nên test cần tolerance và không đòi TTL đúng 900 giây tuyệt đối.

### 19.3. Chạy thử bằng Redis CLI

~~~text
TYPE <key>
HGETALL <key>
HMGET <key> schema_version display_name loyalty_points
TTL <key>
PTTL <key>
GET <json-key>
MEMORY USAGE <key>
~~~

Những placeholder **<key>** và **<json-key>** phải được thay bằng tên thật khi thao tác. Không chạy HGETALL và GET trên cùng key nếu kiểu không phù hợp. Tránh dùng **KEYS \*** trên một Redis production lớn để “tìm hết đối tượng”; dùng SCAN với phạm vi và ngân sách phù hợp.

## 20. Bài tập tình huống

**Tình huống 1 — Chọn cấu trúc.** Cache một khách hàng chỉ được đọc toàn bộ, JSON dài 400 byte, cập nhật mỗi giờ. Nên thử Hash hay serialized String trước, và số liệu nào cần đo?

**Tình huống 2 — Cập nhật field.** Một đối tượng có mười field, nhưng mỗi request chỉ thay đổi **display_name**. Vì sao Hash có thể thuận lợi hơn JSON String?

**Tình huống 3 — TTL.** Code gọi **hashes.putAll(key, fields)** rồi **redis.expire(key, 15 phút)**. Java crash giữa hai lệnh. Trạng thái Redis có thể như thế nào?

**Tình huống 4 — RedisSerializer.** Service A dùng StringRedisTemplate, service B dùng RedisTemplate với JDK key serializer. B đọc cùng tên key Java nhưng nhận null. Có chắc dữ liệu đã hết hạn không?

**Tình huống 5 — WRONGTYPE.** Trước đây key **customer:100** chứa JSON String; bản mới gọi **HGETALL customer:100**. Redis sẽ phản hồi kiểu gì và nên migration ra sao?

**Tình huống 6 — Concurrency.** Hai worker cùng GET JSON của khách hàng có loyaltyPoints=150 rồi SET lại điểm 160. Đâu là lỗi? Hướng sửa bằng Redis Hash?

**Tình huống 7 — Counter.** Code dùng HINCRBY trên key không còn tồn tại vì TTL. Điều gì có thể được tạo ra và làm thế nào ngăn?

**Tình huống 8 — Deserialize.** JSON v1 thiếu schemaVersion, decoder mới yêu cầu v2. Có nên retry GET năm lần để sửa lỗi không?

**Tình huống 9 — Type safety.** Một team bật polymorphic default typing để đọc bất kỳ object class nào được chỉ định trong Redis value. Tại sao cần xem xét rủi ro bảo mật?

**Tình huống 10 — Null.** Hash không có field **display_name**, nhưng Java map sang chuỗi rỗng rồi trả API thành công. Cách xử lý nào đúng hơn nếu field là bắt buộc?

**Tình huống 11 — TTL refresh.** Cache JSON String được SET lại mỗi lần truy cập với EX 900. Người dùng không hoạt động lâu nhưng một background job cứ ghi lại key. Điều gì xảy ra với thời hạn sống?

**Tình huống 12 — Multi-tenant.** Hai tổ chức dùng cùng customerId=100 và một developer bỏ tenantId khỏi key vì cho rằng ID này toàn cục. Những rủi ro nào xuất hiện?

**Tình huống 13 — Partial update.** Hash đã có field **legacy_name** từ v1. Writer v2 gọi HSET các field v2. Legacy_name có tự biến mất không?

**Tình huống 14 — Redis Cluster.** Script cập nhật Hash của customer và một index key ở khác slot. Redis Cluster báo CROSSSLOT. Cần cân nhắc lựa chọn nào?

**Tình huống 15 — Retry ghi.** Java thực hiện HINCRBY +10, server tăng điểm thành công nhưng phản hồi mất; client thử lại. Tại sao kết quả có thể sai và cần operationId ở đâu?

### Gợi ý trả lời

1. JSON String thường là điểm khởi đầu đơn giản nếu luôn đọc cả object nhỏ; benchmark serialize/parse, GET latency, bytes, memory và update throughput để xác minh.
2. **HSET** một field không cần đọc-sửa-ghi toàn JSON, giảm payload và ít rủi ro ghi đè field khác; vẫn cần CAS nếu thay đổi có điều kiện.
3. Hash có thể đã được ghi mà không có TTL, tồn tại lâu hơn chính sách. Dùng Lua/transaction phù hợp và cơ chế phát hiện key thiếu expire.
4. Không. Key serializer khác có thể tạo key byte khác; phải kiểm tra raw key, kiểu serializer, TTL và Redis TYPE.
5. **WRONGTYPE** vì Hash khác String. Dùng namespace/schema version mới, dual-read/backfill nếu cần, không ghi Hash đè trực tiếp vào key đang là String.
6. Lost update do read-modify-write không có khóa/condition. Nếu chỉ cộng điểm, dùng **HINCRBY** trên Hash hợp lệ, đồng thời giải quyết idempotency/timeout.
7. Redis có thể tạo một Hash chỉ chứa field counter, thiếu các field bắt buộc. Dùng Lua/condition kiểm tra key và kiểu trước update hoặc kiểm soát lifecycle.
8. Không. Đây là lỗi schema, không phải lỗi kết nối. Cần decoder tương thích v1, migration, invalidation/fallback hoặc repair theo vai trò Redis.
9. Dữ liệu Redis có thể bị thay đổi hoặc không đáng tin; deserialize type tùy ý có thể kích hoạt hành vi/loại object nguy hiểm. Dùng kiểu đích rõ và hạn chế polymorphism.
10. Báo lỗi schema/validation rõ, log metric và repair/fallback có kiểm soát; không âm thầm tạo object sai.
11. SET với TTL mới mỗi lần có thể kéo dài deadline; nếu cần fixed expiry/hard maximum, phải lưu và chặn việc gia hạn vượt giới hạn.
12. Va chạm, ghi đè, lộ dữ liệu giữa tổ chức, cleanup sai phạm vi. Dùng tenant ID bất biến đã ủy quyền trong key và payload validation.
13. Không. HSET các field mới không xóa legacy_name. Cần migration, HDEL theo kế hoạch hoặc key version mới.
14. Các key dùng trong script nhiều key cần cùng hash slot; cân nhắc hash tag theo aggregate, tách index cập nhật bất đồng bộ/reconcile hoặc thay đổi mô hình dữ liệu; tránh hot slot.
15. **HINCRBY không idempotent**: lệnh thứ hai tăng thêm 10. Cần operationId ổn định và cơ chế dedup/đối soát nguyên tử theo phạm vi nghiệp vụ.

## Ghi nhớ

**Redis Hash và Redis String chứa JSON là hai cách lưu object Java khác nhau.** Hash thuận lợi khi đọc/ghi vài field hoặc dùng HINCRBY, nhưng cần thống nhất tên field, kiểu chuỗi, TTL và version; JSON thuận lợi cho object lồng nhau và một GET/SET toàn payload, nhưng dễ lost update khi đọc-sửa-ghi đồng thời. Trong Spring Data Redis, **keySerializer, valueSerializer, hashKeySerializer và hashValueSerializer là bốn lựa chọn độc lập**. Hãy đặt wire format rõ ràng, validate schema/tenant, sử dụng TTL cùng operation phù hợp, thiết kế CAS/idempotency cho ghi cạnh tranh và kiểm thử TYPE/HGETALL/GET/TTL trên Redis thật. Lựa chọn đúng không chỉ là “lưu đọc được”, mà còn là đọc ghi nhất quán, an toàn và có thể thay đổi schema khi hệ thống Java lớn dần.
