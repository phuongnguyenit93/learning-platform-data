# RedisTemplate, StringRedisTemplate và bộ tuần tự hóa

Redis nhận key, value và các thành phần dữ liệu dưới dạng byte. Trong ứng dụng Spring, các đối tượng như `String`, DTO hoặc số nguyên phải được chuyển sang byte trước khi gửi và được giải mã khi đọc về. Bộ tuần tự hóa, hay serializer, chính là hợp đồng ở ranh giới đó.

`RedisTemplate<String, ProductSnapshot>` giúp biểu diễn ý định trong mã Java, nhưng generic type không tự chọn định dạng lưu trữ. Một key nhìn giống chuỗi trong code có thể trở thành byte của Java native serialization nếu cấu hình khác dự đoán. Một value JSON vẫn là Redis String nếu được ghi bằng `SET`, không tự trở thành Redis Hash.

Bài học giải thích cách chọn template, cấu hình từng serializer, lưu DTO có hợp đồng rõ và thay đổi định dạng mà không làm ứng dụng mất khả năng đọc dữ liệu cũ. Các API Jackson trong ví dụ lấy Spring Data Redis 3.2 với Jackson 2 làm mốc; dòng thư viện khác cần đối chiếu API tương ứng.

## 1. Từ đối tượng Java tới dữ liệu Redis

Một lần ghi thường đi qua:

```mermaid
flowchart LR
    O[Đối tượng Java] --> S[Serializer]
    S --> B[Byte gửi Redis]
    B --> R[Kiểu dữ liệu Redis]
    R --> RB[Byte đọc về]
    RB --> D[Deserializer]
    D --> J[Đối tượng Java được khôi phục]
```

Có hai hệ kiểu khác nhau:

| Hệ kiểu | Ví dụ | Ai quyết định? |
|---|---|---|
| Kiểu Java | String, ProductSnapshot, Long | Mã ứng dụng và deserializer |
| Định dạng byte | UTF-8, JSON, Java native serialization | Serializer |
| Kiểu dữ liệu Redis | String, Hash, List, Set, Sorted Set | Lệnh Redis được gọi |

Ví dụ, `opsForValue().set(key, product)` dùng một Redis String để giữ byte của DTO. Nếu value serializer là JSON, byte đó là tài liệu JSON. Muốn có Redis Hash, cần gọi API Hash phù hợp; Redis không phân tích JSON rồi tự tách field.

Một serializer cũng không tự tạo TTL, mã hóa dữ liệu bí mật, nén payload hoặc versioning nghiệp vụ. Các yêu cầu đó phải được thiết kế riêng nếu cần.

## 2. RedisTemplate và StringRedisTemplate khác nhau ở đâu?

`RedisTemplate<K, V>` là template tổng quát, cung cấp các nhóm thao tác cho nhiều cấu trúc Redis. Nó cần serializer cho các loại thành phần sẽ được gửi đi.

`StringRedisTemplate` là lựa chọn thuận tiện cho key và dữ liệu dạng String. Các serializer của nó được cấu hình cho String, phù hợp khi muốn giữ byte UTF-8 dễ quan sát và có hợp đồng liên ngôn ngữ rõ ràng.

| Nhu cầu | Lựa chọn khởi đầu |
|---|---|
| Giá trị văn bản, token không bí mật, số nguyên dạng chuỗi | StringRedisTemplate |
| JSON được ứng dụng tự encode/decode | StringRedisTemplate cùng ObjectMapper có hợp đồng rõ |
| DTO có kiểu cụ thể trong một namespace | RedisTemplate có typed JSON serializer |
| Nhiều loại object trong cùng một template | Chỉ dùng khi đã định nghĩa cách lưu và nhận diện kiểu |
| Hash chứa field/value dạng chuỗi | StringRedisTemplate với opsForHash |

Trong cấu hình mặc định của RedisTemplate ở mốc thư viện nêu trên, Java native serialization có thể là serializer được dùng nếu không cấu hình khác. Generic `RedisTemplate<String, Object>` không làm key tự trở thành UTF-8 và value tự trở thành JSON.

Với bean do ứng dụng hoặc framework tạo, cần xem cấu hình thực tế. Không suy luận định dạng chỉ từ tên biến `redisTemplate` hoặc từ việc một bean đã inject thành công.

## 3. Template có nhiều vị trí serializer

Các vị trí thường cần thiết lập là:

| Vị trí | Áp dụng cho | Ví dụ |
|---|---|---|
| Key serializer | Tên khóa Redis | `catalog:v1:product:815` |
| Value serializer | Value hoặc phần tử theo loại thao tác | DTO trong String, phần tử List/Set, member Sorted Set |
| Hash key serializer | Tên field trong Hash | `displayName` |
| Hash value serializer | Value của từng field Hash | `Keyboard` hoặc một DTO theo hợp đồng |

Không chỉ đặt value serializer rồi bỏ qua key và Hash serializer. Một template có thể ghi value JSON nhưng key vẫn là byte Java serialization nếu key serializer chưa được thay.

Kiểu generic của Hash operations cũng có thể khác kiểu value của template. Cần chọn serializer theo dữ liệu thực tế được truyền cho API, không dựa vào tên phương thức hoặc một giả định rằng mọi field đều cùng kiểu.

Việc thay serializer sau khi template đã được dùng có thể làm một namespace chứa nhiều định dạng. Cấu hình template hoàn chỉnh trước khi công bố bean, rồi giữ hợp đồng ổn định trong thời gian phục vụ.

## 4. StringRedisTemplate cho dữ liệu chuỗi và số

Ví dụ service đơn giản:

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class LoginAttemptStore {
    private final StringRedisTemplate redis;

    public LoginAttemptStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void remember(String userId, String value) {
        redis.opsForValue().set(
                "login:note:" + userId,
                value,
                Duration.ofMinutes(5));
    }

    public String find(String userId) {
        return redis.opsForValue().get("login:note:" + userId);
    }

    public Long increment(String userId) {
        return redis.opsForValue().increment("login:count:" + userId);
    }
}
```

`increment` là một lệnh tăng số của Redis, không phải Java đọc chuỗi rồi tự cộng và ghi lại. Nếu khóa đang chứa dữ liệu không phải số nguyên hợp lệ cho lệnh, Redis trả lỗi.

Không đưa vào `increment` một khóa vốn được dùng lưu JSON object hoặc Java-serialized Long. Việc Java từng gọi nó là `Long` không làm byte trên Redis tự phù hợp với lệnh số học.

Ví dụ `increment` chưa đặt TTL cho bộ đếm. Nếu yêu cầu là một cửa sổ đếm có thời hạn, cần thiết kế cả bước đặt hạn một cách phù hợp; serializer không tự bổ sung điều đó.

## 5. Dữ liệu giống nhau về ý nghĩa có thể khác byte

Giả sử muốn lưu chữ `Lan`:

| Cách encode | Nội dung byte theo cách dễ hình dung |
|---|---|
| String UTF-8 | `Lan` |
| JSON String | `"Lan"` có dấu nháy trong dữ liệu |
| Java native serialization | Header và mô tả kiểu cùng nội dung chuỗi |

Với số 42:

```text
String serializer nhận chuỗi "42" -> byte 42
JSON serializer nhận chuỗi "42"   -> byte "42", có dấu nháy JSON
JSON serializer nhận số 42        -> có thể là byte 42 theo định dạng đã chọn
```

Các định dạng cụ thể còn phụ thuộc serializer và metadata kiểu. Không phải mọi payload “trông như JSON” đều tương thích với `INCR`, và không phải mọi JSON serializer đều tạo cùng định dạng cho số hoặc object đa hình.

Redis Set so sánh member theo byte. Hai tài liệu JSON có ý nghĩa giống nhau nhưng khác thứ tự field hoặc biểu diễn số có thể là hai member khác nhau. Nếu cần danh tính ổn định của phần tử, cân nhắc dùng ID làm member rồi lưu nội dung ở nơi khác, thay vì dựa vào việc mọi writer luôn tạo cùng JSON.

## 6. Cấu hình template JSON có kiểu cụ thể

Giả sử cần cache ảnh chụp thông tin sản phẩm:

```java
import java.time.Instant;

public record ProductSnapshot(
        int schemaVersion,
        String id,
        String displayName,
        long priceMinor,
        String currency,
        Instant updatedAt) {
}
```

`priceMinor` là số tiền theo đơn vị nhỏ nhất đã quy định, chẳng hạn đồng hoặc cent tùy tiền tệ. Hợp đồng liên ngôn ngữ phải giữ được miền giá trị số nguyên; không chỉ dựa vào kiểu Java để suy ra mọi consumer đều có cùng độ chính xác.

Nếu ứng dụng chưa có các dependency JSON cần thiết, có thể dùng starter JSON tương thích với BOM Boot:

```kotlin
implementation("org.springframework.boot:spring-boot-starter-json")
```

Cấu hình một template riêng cho DTO:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.data.redis.serializer.Jackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration(proxyBeanMethods = false)
public class ProductRedisConfiguration {
    @Bean("productRedisTemplate")
    RedisTemplate<String, ProductSnapshot> productRedisTemplate(
            RedisConnectionFactory connectionFactory) {

        ObjectMapper mapper = new ObjectMapper();
        mapper.registerModule(new JavaTimeModule());
        mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
        mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

        var json = new Jackson2JsonRedisSerializer<>(
                mapper, ProductSnapshot.class);
        var strings = new StringRedisSerializer();

        RedisTemplate<String, ProductSnapshot> template = new RedisTemplate<>();
        template.setConnectionFactory(connectionFactory);
        template.setKeySerializer(strings);
        template.setValueSerializer(json);
        template.setHashKeySerializer(strings);
        template.setHashValueSerializer(json);
        return template;
    }
}
```

Spring thực hiện các callback khởi tạo của bean. Nếu tạo template ngoài container, ứng dụng phải thực hiện vòng đời khởi tạo theo hợp đồng API tương ứng.

Trong cấu hình này:

- Key Redis và field Hash dùng String UTF-8.
- Value dùng JSON được đọc về `ProductSnapshot`.
- Thời gian được viết theo cấu hình JSON thời gian đã chọn.
- Hash value cũng dùng serializer DTO; mỗi field Hash, nếu sử dụng, phải chứa một `ProductSnapshot` theo hợp đồng đó.

Không dùng template này để tùy tiện ghi một Hash có `priceMinor` là số và `displayName` là chuỗi rồi mong serializer DTO tự hiểu. Với Hash chứa scalar field, dùng một template hoặc cơ chế mapping phù hợp khác.

Tắt lỗi với field JSON chưa biết giúp hỗ trợ một số thay đổi bổ sung. Nó không giải quyết việc đổi nghĩa field, xóa field bắt buộc, đổi kiểu dữ liệu hoặc phiên bản payload không còn tương thích.

## 7. Inject đúng template và quản lý schema

Khi có nhiều template, dùng qualifier để làm rõ bean được chọn:

```java
import java.time.Duration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductSnapshotCache {
    private final RedisTemplate<String, ProductSnapshot> redis;

    public ProductSnapshotCache(
            @Qualifier("productRedisTemplate")
            RedisTemplate<String, ProductSnapshot> redis) {
        this.redis = redis;
    }

    public void put(ProductSnapshot snapshot) {
        if (snapshot.schemaVersion() != 1) {
            throw new IllegalArgumentException("Unsupported schema version");
        }
        redis.opsForValue().set(
                "catalog:v1:product:" + snapshot.id(),
                snapshot,
                Duration.ofMinutes(10));
    }

    public ProductSnapshot get(String id) {
        ProductSnapshot snapshot = redis.opsForValue()
                .get("catalog:v1:product:" + id);
        if (snapshot != null && snapshot.schemaVersion() != 1) {
            throw new IllegalStateException("Unsupported cached schema");
        }
        return snapshot;
    }
}
```

Đây là ví dụ tối thiểu về namespace, serializer và phiên bản. Sản phẩm thực tế còn cần kiểm tra các field bắt buộc, sự nhất quán giữa ID trong key và payload, miền giá trị và chính sách khi cache có dữ liệu không đọc được.

Generic type không ngăn một ứng dụng khác ghi byte khác vào cùng key. Redis không giữ kiểu Java của template. Hợp đồng namespace phải được mọi writer tôn trọng.

Không đóng connection factory hoặc template được inject ở cuối phương thức. Spring quản lý vòng đời những bean đó; thao tác dữ liệu dùng cơ chế cấp và giải phóng connection của framework.

## 8. Lưu JSON thủ công qua StringRedisTemplate

Một lựa chọn khác là tách JSON khỏi template:

```java
String json = objectMapper.writeValueAsString(snapshot);
stringRedisTemplate.opsForValue().set(
        key, json, Duration.ofMinutes(10));

String stored = stringRedisTemplate.opsForValue().get(key);
ProductSnapshot value = stored == null
        ? null
        : objectMapper.readValue(stored, ProductSnapshot.class);
```

Các ngoại lệ JSON phải được xử lý theo hợp đồng của ứng dụng. Cách này tạo byte JSON thông thường và dễ dùng cùng một định dạng với dịch vụ ngôn ngữ khác.

Typed JSON template giúp caller không lặp encode/decode; String template với JSON thủ công giúp ranh giới JSON được nhìn thấy rõ. Cả hai đều có thể phù hợp nếu giữ một hợp đồng nhất quán.

Không serialize JSON hai lần. Nếu đã có chuỗi `{"id":"815"}` rồi đưa chuỗi đó qua một JSON serializer cho String, dữ liệu có thể trở thành một JSON String với dấu nháy và escape, thay vì JSON object như reader mong đợi.

## 9. Typed JSON và generic JSON không cùng hợp đồng

Một serializer được cấu hình cho `ProductSnapshot.class` biết trước kiểu cần khôi phục. Nó phù hợp cho namespace chứa một loại DTO ổn định.

Một generic JSON serializer phải có cách xác định kiểu runtime hoặc chấp nhận cấu trúc tổng quát như Map/List. Tùy cấu hình, nó có thể lưu metadata kiểu, bao gồm tên class Java. Điều đó tiện cho một số ứng dụng Java nhưng làm dữ liệu phụ thuộc vào cấu trúc package, tên class và chính sách cho phép kiểu.

Các đánh đổi cần xem:

| Cách dùng | Ưu điểm | Ràng buộc |
|---|---|---|
| Typed DTO JSON | Reader biết kiểu, hợp đồng gọn | Mỗi namespace hoặc template cần kiểu phù hợp |
| JSON Map/List rõ schema | Dễ liên ngôn ngữ | Cần validate và chuyển sang domain type có kiểm soát |
| JSON có metadata kiểu Java | Hỗ trợ một số object đa hình | Phụ thuộc kiểu Java và cấu hình bảo mật |
| Java native serialization | Thuận tiện trong một số hệ Java cũ | Khó quan sát, khó liên ngôn ngữ, nhạy với tương thích class |

Không bật polymorphic deserialization rộng rãi cho mọi class chỉ để sửa một lỗi cast. Dữ liệu Redis có thể bị ghi bởi công cụ, dịch vụ khác hoặc tài khoản có quyền rộng; chính sách kiểu được phép là một phần của ranh giới tin cậy.

Tương tự, Java native deserialization không phù hợp với dữ liệu không đáng tin cậy nếu không có biện pháp kiểm soát tương ứng. Việc Redis ở trong mạng nội bộ không tự chứng minh mọi payload đều an toàn.

## 10. Hash không tự flatten DTO

Ví dụ với StringRedisTemplate:

```java
var hashes = stringRedisTemplate.<String, String>opsForHash();
hashes.put("product:815", "displayName", "Keyboard");
hashes.put("product:815", "currency", "VND");
String name = hashes.get("product:815", "displayName");
```

Đây là Redis Hash với field/value dạng String. Có thể cập nhật một field mà không ghi lại toàn bộ object JSON.

Ngược lại:

```text
SET product:815 <toàn bộ JSON>
```

là Redis String. Dùng `HGET` lên khóa đó sẽ gặp sai kiểu dữ liệu; đổi serializer không đổi kiểu key đang tồn tại.

Nếu muốn chuyển DTO thành Hash, cần một hợp đồng mapping rõ: tên field, biểu diễn số, thời gian, object lồng nhau và danh sách. Các cơ chế mapping hoặc repository của Spring Data Redis có quy tắc riêng; không đồng nhất chúng với việc thay value serializer của một RedisTemplate.

Hash operations cũng không tự gắn TTL riêng cho từng field theo mọi mô hình triển khai. Cần dựa trên tính năng máy chủ và API thực sự đang dùng, thay vì suy từ TTL của khóa String trong một ví dụ khác.

## 11. Null, cache miss và dữ liệu lỗi

Có những trạng thái khác nhau cần phân biệt:

| Trạng thái | Ý nghĩa |
|---|---|
| Key không tồn tại | Có thể là cache miss hoặc dữ liệu đã hết hạn |
| Chuỗi rỗng | Một value tồn tại với nội dung rỗng |
| JSON `null` | Một biểu diễn dữ liệu, không đồng nghĩa key không tồn tại |
| Không giải mã được | Byte không phù hợp hợp đồng serializer |
| Lỗi kết nối hoặc quyền | Chưa đọc được dữ liệu theo thao tác yêu cầu |

Không coi mọi ngoại lệ deserialization hoặc Redis access là cache miss mà không có metric và chính sách. Cách đó che khuất triển khai sai định dạng hoặc sự cố diện rộng.

Với cache có nguồn sự thật bên ngoài, có thể chọn ghi nhận lỗi, loại entry không hợp lệ trong phạm vi được phép và nạp lại. Với dữ liệu Redis là nguồn trách nhiệm chính, xóa entry lỗi có thể làm mất dữ liệu cần phục hồi.

Không dùng `opsForValue().set(key, null)` như một quy ước negative cache tùy tiện. Có thể dùng envelope có trạng thái `FOUND` hoặc `NOT_FOUND` và TTL đã định nghĩa. Nếu dùng Spring Cache với marker null, đó là hợp đồng của cache manager và serializer tương ứng, không tự áp dụng cho mọi template.

## 12. Các tích hợp khác có serializer riêng

Cấu hình một RedisTemplate không tự thay định dạng của mọi phần Spring dùng Redis.

| Thành phần | Điều cần kiểm tra |
|---|---|
| RedisCacheManager và Spring Cache | Serialization pair và cấu hình cache của manager |
| Redis repositories | Mapping, keyspace, index và metadata riêng |
| Pub/Sub | Serializer của publisher và message listener |
| Streams | Cách key, field, value và object được mapping |
| Lua hoặc pipeline qua template | Serializer cho key, argument và kết quả theo API |

Ví dụ, cấu hình template JSON không tự làm `@Cacheable` dùng chính serializer đó. Cache manager có thể tiếp tục dùng định dạng khác và namespace khác.

Với Lua, một argument là số lượng hoặc thời hạn không nhất thiết phù hợp với serializer DTO. Cần kiểm tra cách API script encode argument và decode kết quả, hoặc chỉ định serializer phù hợp ở overload được dùng.

Khi nhiều tích hợp cùng truy cập một key, phải thống nhất byte và kiểu dữ liệu Redis thật sự. Cùng tên Java là “product cache” chưa đủ để chứng minh chúng tương thích.

## 13. Thay đổi serializer là thay đổi hợp đồng dữ liệu

Đổi value serializer trong cấu hình không chuyển đổi những byte đã lưu. Reader JSON mới không tự đọc được payload Java serialization cũ. Đổi key serializer còn có thể làm ứng dụng tạo một key vật lý khác dù chuỗi trong source code giống nhau.

Một chiến lược an toàn cho cache thường là dùng namespace mới:

```text
catalog:v1:product:815
catalog:v2:product:815
```

Quy trình có thể là:

1. Định nghĩa schema và serializer `v2` cùng ví dụ byte/payload mong đợi.
2. Triển khai reader/writer phù hợp với giai đoạn chuyển tiếp.
3. Với cache, nạp lại `v2` từ nguồn sự thật hoặc đọc `v1` bằng serializer cũ đã xác định rồi chuyển đổi.
4. Theo dõi tỷ lệ đọc lỗi, cache miss, payload và TTL.
5. Ngừng sử dụng và dọn `v1` sau cửa sổ đã cam kết.

Nếu cần dual-read, reader phải biết chính xác định dạng cũ. Không thử hàng loạt deserializer tùy tiện trên cùng byte rồi chấp nhận bất kỳ object nào tạo ra được.

Khi di chuyển dữ liệu có TTL, phải hiểu `PTTL`: key không tồn tại, key không có TTL và TTL còn lại là ba trạng thái khác nhau. Không chuyển giá trị âm thành Duration hết hạn một cách máy móc. Việc đọc rồi ghi còn có cạnh tranh và làm thời gian trôi qua; dữ liệu quan trọng có thể cần kiểm soát phiên bản hoặc thao tác nguyên tử thích hợp.

Với dữ liệu có vai trò nguồn sự thật, cần kế hoạch migration và đối soát sâu hơn việc xóa cache. Không đổi serializer đồng thời với xóa namespace mà không có nguồn khôi phục.

## 14. Chẩn đoán byte và kiểu dữ liệu thực tế

Với key ví dụ được phép kiểm tra:

```redis
TYPE catalog:v1:product:815
PTTL catalog:v1:product:815
GET catalog:v1:product:815
```

Nếu là Hash:

```redis
HGETALL product:815
```

`TYPE` giúp xác định lệnh nào phù hợp, không cho biết class Java. Payload JSON hợp lệ cũng không chứng minh đúng schema nghiệp vụ.

Những dấu hiệu thường gặp:

| Triệu chứng | Khả năng cần kiểm tra |
|---|---|
| Key xuất hiện với header nhị phân | Key serializer Java native thay vì String |
| Java đọc được nhưng CLI GET tên key không thấy | Byte key, database hoặc namespace khác dự đoán |
| JSON có nhiều escape và nháy bao ngoài | Đã serialize một chuỗi JSON thêm lần nữa |
| LinkedHashMap không cast được sang DTO | Reader dùng kiểu tổng quát hoặc thiếu thông tin kiểu phù hợp |
| InvalidClassException | Không tương thích Java native serialization |
| Lỗi parse hoặc unknown type metadata | Writer và reader dùng hợp đồng JSON khác nhau |
| WRONGTYPE | Lệnh không khớp cấu trúc Redis của key |
| INCR báo dữ liệu không phải integer | Byte value không phải biểu diễn số Redis chấp nhận |

Không log toàn bộ payload có thông tin nhạy cảm để chẩn đoán. Có thể ghi schema version, kích thước byte, tên serializer, key namespace và một mã lỗi đã lọc. Khi cần xem byte, thực hiện trong phạm vi dữ liệu được phép và tránh quét toàn bộ Redis.

## 15. Kiểm chứng hợp đồng serializer

Round-trip cùng một serializer là bước cần thiết nhưng chưa đủ. Một writer và reader mới có thể cùng hiểu một định dạng mới trong khi vẫn không đọc được dữ liệu đang tồn tại.

Các trường hợp nên kiểm tra:

1. Key được encode thành byte đúng như quy ước tên khóa và hash tag.
2. DTO hợp lệ round-trip giữ nguyên các field cần thiết.
3. Timestamp và số có biểu diễn đúng hợp đồng liên ngôn ngữ.
4. Payload mẫu từ phiên bản cũ còn được đọc theo chiến lược tương thích.
5. Field mới, field thiếu và schema version không hỗ trợ có kết quả đã định nghĩa.
6. JSON String và JSON object không bị nhầm hoặc serialize hai lần.
7. Hash field/value dùng đúng serializer của vị trí đó.
8. Dữ liệu hỏng, sai kiểu Redis và lỗi kết nối được phân loại riêng.
9. Cache manager, template và consumer ngoài Java tương thích khi cùng chia sẻ dữ liệu.
10. Chuyển namespace hoặc serializer không làm mất TTL và không áp dụng nhầm payload cũ.

Serializer là một phần của thiết kế dữ liệu Redis, không chỉ là tiện ích chuyển object. Khi chọn template đúng phạm vi, cấu hình từng vị trí byte rõ ràng và quản lý phiên bản có kế hoạch, ứng dụng Spring có thể giữ dữ liệu dễ quan sát, tương thích và ít bất ngờ khi triển khai thay đổi.