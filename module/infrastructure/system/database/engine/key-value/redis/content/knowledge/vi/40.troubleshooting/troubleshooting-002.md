# WRONGTYPE, lỗi đối số và dữ liệu tuần tự hóa sai

## Mục tiêu và phạm vi

Trong chương **Xử lý sự cố**, bài này giúp phân biệt ba nhóm lỗi thường gặp khi ứng dụng Java làm việc với Redis:

1. Command không phù hợp với kiểu dữ liệu Redis đang nằm ở key.
2. Cú pháp, số lượng hoặc giá trị đối số không đúng hợp đồng command.
3. Byte dữ liệu có thể được Redis lưu/đọc bình thường nhưng không phù hợp serializer hoặc schema mà Java đang dùng.

Sau bài học, bạn có thể thu thập bằng chứng theo từng lớp, tái hiện lỗi trên namespace thử nghiệm, xác định bên ghi không đúng hợp đồng và chọn cách sửa mà không tự xóa dữ liệu cần giữ.

Ví dụ Redis CLI dành cho môi trường thử nghiệm riêng. Ví dụ Spring dùng **Spring Data Redis 3.5.x và Java 17 trở lên** làm mốc API; cần đối chiếu bộ phiên bản/serializer của dự án thật khi áp dụng.

## 1. Ba lớp hợp đồng dữ liệu

```mermaid
flowchart TD
    A[Key Java và object Java] --> B[Serializer/codec tạo byte]
    B --> C[Command và đối số gửi Redis]
    C --> D[Kiểu dữ liệu Redis tại key]
    D --> E[Byte kết quả]
    E --> F[Deserialize thành kiểu/schema Java]
```

| Lớp | Ví dụ hợp đồng | Lỗi điển hình |
|---|---|---|
| Kiểu Redis | `profile:data` là Hash, `counter` là String | WRONGTYPE khi dùng sai nhóm command |
| Command/đối số | HSET cần cặp field/value, INCR cần số nguyên hợp lệ | Sai arity, cú pháp, số, range hoặc option |
| Serialization/schema | Value String Redis chứa JSON Profile v2 bằng UTF-8 | Lỗi parse, không có class/type metadata, field không tương thích |

Redis String là chuỗi byte, không phải cam kết “UTF-8 text” hay “Java String”. JSON, Java serialization và dữ liệu nén đều có thể được lưu trong Redis String. TYPE chỉ nói lớp cấu trúc Redis, không xác nhận format object bên trong.

Một `RedisTemplate<String, Profile>` có generic Java không làm Redis biết class Profile. Chính serializer tạo và đọc byte; ứng dụng phải giữ hợp đồng đó.

## 2. Phân loại từ thông báo và thời điểm lỗi

| Quan sát | Nhóm cần kiểm tra trước |
|---|---|
| `WRONGTYPE Operation against a key holding the wrong kind of value` | Command so với TYPE hiện có |
| `wrong number of arguments` | Số đối số thực sự gửi, collection/map rỗng hoặc flatten sai |
| `syntax error` | Thứ tự/tổ hợp option, phiên bản command |
| `value is not an integer or out of range` | Nội dung số, format và giới hạn số nguyên |
| `invalid expire time` | Giá trị/đơn vị expiration và semantics của command |
| `unknown command` | Server/version/module và command thực tế |
| `SerializationException` | Chuỗi nguyên nhân bên dưới, serializer, format và class |
| JSON parse/type mismatch | Byte đầu vào, double encoding, schema/type metadata |
| `InvalidClassException` | Hợp đồng Java serialization/class tương thích |
| Đọc ra `null` nhưng CLI thấy key | Endpoint/database, key bytes/serializer, routing và race |

Không dùng cùng một retry policy cho mọi hàng. Lặp lại cùng HGETALL trên một String không sửa được kiểu dữ liệu. Retry deserialize cùng payload sai thường chỉ tăng tải và log.

Với async/reactive hoặc pipeline, lỗi có thể xuất hiện khi future hoàn tất, subscription nhận error hoặc lúc thu kết quả batch. Vị trí stack trace không luôn là thời điểm command đầu tiên được tạo. Cần nối được lỗi với command/key và request tương ứng.

## 3. WRONGTYPE: kiểm tra cấu trúc Redis trước

### 3.1. Một ví dụ tái hiện nhỏ

Trên namespace thử nghiệm chưa có dữ liệu:

```text
HSET demo:wrongtype:profile:42 name An locale vi
TYPE demo:wrongtype:profile:42
GET demo:wrongtype:profile:42
```

TYPE trả `hash`; GET đòi String nên trả WRONGTYPE. Command phù hợp để đọc field đã biết là:

```text
HGET demo:wrongtype:profile:42 name
```

Đổi chiều cũng tạo vấn đề:

```text
SET demo:wrongtype:profile-json:42 '{"id":"42","name":"An"}'
TYPE demo:wrongtype:profile-json:42
HGETALL demo:wrongtype:profile-json:42
```

Value chứa JSON nhưng TYPE vẫn là `string`, nên HGETALL không phù hợp. Redis không tự biến object JSON trong một String thành Redis Hash. Xem [TYPE](https://redis.io/docs/latest/commands/type/), [GET](https://redis.io/docs/latest/commands/get/) và [HGETALL](https://redis.io/docs/latest/commands/hgetall/).

### 3.2. Những nguồn tạo sai kiểu thường gặp

- Hai service dùng cùng key pattern nhưng một bên lưu JSON String, bên kia dùng Hash.
- Cache key đụng key domain, session, lock hoặc counter.
- Một lần triển khai đổi cách lưu nhưng vẫn đọc namespace cũ bằng code mới.
- Script, công cụ quản trị hoặc test seed tạo dữ liệu khác hợp đồng.
- Key builder bỏ mất prefix/tenant khiến hai đối tượng độc lập trùng key.
- Một template được inject nhầm vào đường truy cập khác.

Lỗi đọc là nơi phát hiện, không nhất thiết là nơi gây lỗi. Cần tìm writer và owner của key.

### 3.3. SET có thể làm đổi kiểu mà không báo WRONGTYPE

SET thường có thể thay giá trị key theo semantics của nó, kể cả khi key trước đó chứa một kiểu khác. Vì vậy, việc tất cả lần SET đều trả thành công không chứng minh không có xung đột kiểu.

Ví dụ một writer SET JSON lên key Hash có thể làm reader HGET lỗi sau đó. SET còn có semantics TTL cần xét: nếu không chọn expiration/KEEPTTL thích hợp, thời hạn cũ có thể bị xóa hoặc thay đổi. Xem [SET](https://redis.io/docs/latest/commands/set/).

Không dùng SET như thao tác “sửa kiểu” trong production khi chưa xác định dữ liệu cũ, ownership và TTL.

### 3.4. TYPE rồi thao tác không tạo transaction

Trong hệ thống đang có writer cạnh tranh:

```text
reader TYPE key -> hash
writer SET key -> string
reader HGET key -> WRONGTYPE
```

Một TYPE trước command chỉ là bước chẩn đoán tại một thời điểm, không phải hàng rào chống race. Nếu bất biến cần được bảo vệ, phải sửa key ownership hoặc dùng cơ chế cập nhật nguyên tử/phối hợp thích hợp. Đừng thêm TYPE trước mọi GET rồi coi nguyên nhân đã được xử lý.

## 4. Quy trình thu thập bằng chứng có giới hạn

### 4.1. Xác minh đúng nơi đang đọc

Ghi rõ:

```text
môi trường và endpoint/factory
Redis logical database nếu topology hỗ trợ
primary/replica và shard liên quan
key pattern cùng byte key thực tế theo serializer
command, số đối số và loại option
phiên bản ứng dụng/driver/server
thời điểm lỗi và writer gần nhất có thể xác minh
```

Không log password hoặc URI có bí mật. Key có thể chứa thông tin nhạy cảm; dùng quy tắc che/correlation phù hợp nhưng vẫn đủ phân biệt key thực.

Cùng hostname cấu hình chưa chắc cùng node sau topology discovery. Cùng String key Java cũng chưa chắc cùng key byte nếu serializer khác nhau.

### 4.2. Bắt đầu bằng metadata nhỏ

Ví dụ trên một key đã biết và được phép kiểm tra:

```text
TYPE app:profile:v1:42
PTTL app:profile:v1:42
```

Sau khi biết type, chọn quan sát giới hạn:

| TYPE | Quan sát ban đầu |
|---|---|
| string | STRLEN, sau đó GETRANGE một đoạn nhỏ nếu được phép |
| hash | HLEN và HGET những field đã biết; HSCAN có giới hạn theo quy trình |
| list | LLEN, LRANGE một đoạn ngắn |
| set | SCARD, SSCAN theo phạm vi cần thiết |
| zset | ZCARD, ZRANGE một đoạn nhỏ có score khi cần |
| stream | XLEN, XRANGE giới hạn hoặc thông tin group theo mục tiêu |
| none | Xem miss, expiry, routing và race; không có dữ liệu hiện tại để suy format |

Không lấy HGETALL của Hash lớn hoặc toàn bộ Stream chỉ để nhìn nhanh. STRLEN/HLEN giúp chọn cách đọc phù hợp; xem [STRLEN](https://redis.io/docs/latest/commands/strlen/) và [HLEN](https://redis.io/docs/latest/commands/hlen/).

### 4.3. Byte mẫu chỉ thu trong phạm vi cần thiết

```text
GETRANGE app:profile:v1:42 0 63
```

Đây là ví dụ giới hạn 64 byte cho String, không phải cho phép đổ payload vào log. Một đoạn đầu vẫn có thể chứa dữ liệu nhạy cảm. Chỉ thu khi được phép và lưu bằng công cụ giữ nguyên byte, có kiểm soát truy cập.

`redis-cli` có thể hiển thị escape của dữ liệu binary. Chế độ raw chỉ đổi cách hiển thị, không chuyển byte cũ thành JSON hợp lệ. Xem [GETRANGE](https://redis.io/docs/latest/commands/getrange/).

### 4.4. Đừng nhầm encoding nội bộ và serialization ứng dụng

`OBJECT ENCODING` có thể trả cách Redis biểu diễn object nội bộ như một encoding tối ưu. Nó không nói rằng object Java đang dùng Jackson hay JDK serialization. Xem [OBJECT ENCODING](https://redis.io/docs/latest/commands/object-encoding/).

DUMP trả một biểu diễn binary của Redis dành cho mục đích tương ứng, không phải JSON gốc của ứng dụng và không tự bao gồm thông tin expire. Nếu quy trình sao lưu/điều tra dùng DUMP, cần giữ TTL và metadata riêng theo công cụ đã thiết kế. Xem [DUMP](https://redis.io/docs/latest/commands/dump/).

## 5. Lỗi đối số: xem command thực tế, không chỉ method Java

### 5.1. Arity và cấu trúc cặp

Các ví dụ lỗi trên namespace thử nghiệm:

```text
HSET demo:args:profile name An locale
```

HSET yêu cầu các cặp field/value hợp lệ; phần cuối đang thiếu value. Trong Java, lỗi tương tự có thể đến từ việc tự flatten một map/list sai cách hoặc truyền một collection rỗng vào một API không có semantics phù hợp.

Không bắt null/collection rỗng rồi tự chuyển thành chuỗi `"null"` để làm command có đủ đối số. Cần quyết định hợp đồng đầu vào của ứng dụng.

### 5.2. Đơn vị thời gian không được suy từ chuỗi

```text
EXPIRE demo:args:key 5m
```

Đối số CLI của EXPIRE là số theo đơn vị command, không phải chuỗi Duration kiểu Spring. `5m` có thể hợp lệ ở property cấu hình của một framework nhưng không hợp lệ khi gửi nguyên văn vào command cần số.

Tương tự, zero/âm, seconds/milliseconds và timestamp tuyệt đối phải được kiểm tra theo từng command. Một giá trị timeout Java không tự được chuyển thành expiration Redis đúng đơn vị nếu code chọn sai API.

### 5.3. Version và option

Một command/option không có ở server hiện tại có thể báo unknown command hoặc syntax error. Cần xác minh server thực, module, proxy tương thích protocol và phiên bản client.

Không tự xóa option an toàn chỉ để lệnh chạy được mà không đánh giá semantics mới. Nếu một code path yêu cầu EXPIRE condition, GETEX hay một command module, cần công bố và kiểm tra điều kiện triển khai đó.

### 5.4. Lỗi trước dispatch và lỗi server khác nhau

Client có thể từ chối null, kiểu hoặc tham số trước khi gửi. Server có thể trả lỗi sau khi nhận. Với script hoặc nhóm thao tác, một lỗi còn có thể xảy ra sau một số ghi trước đó.

Giữ nguyên nguyên nhân gốc trong chuỗi exception. Không đổi mọi lỗi thành “Redis unavailable”: lỗi schema/đối số cần sửa code hoặc dữ liệu, không phải tăng timeout/retry.

## 6. TYPE string nhưng INCR vẫn lỗi

### 6.1. Nội dung số là một hợp đồng khác

```text
SET demo:number:count hello
TYPE demo:number:count
INCR demo:number:count
```

TYPE trả string, nhưng nội dung không phải số nguyên hợp lệ cho INCR. Đây không phải WRONGTYPE của cấu trúc Redis.

Các dạng cần xét:

- Text không phải số.
- Số thập phân được gửi vào command số nguyên.
- JSON object hoặc JSON string literal thay vì biểu diễn số mà command yêu cầu.
- Byte Java serialization hoặc dữ liệu nén.
- Giá trị vượt giới hạn số nguyên được Redis hỗ trợ cho command.

INCR có quy tắc số và range riêng; xem [INCR](https://redis.io/docs/latest/commands/incr/).

### 6.2. Serializer có thể làm hỏng counter về mặt hợp đồng

Một writer lưu Java `Long` qua serializer object có thể tạo byte không phải text số Redis mong muốn. Writer khác dùng `increment` lại kỳ vọng Redis String chứa số hợp lệ.

Không chọn serializer chỉ dựa trên generic Java `Long`. Cần chốt biểu diễn lưu trữ của counter. Nếu counter cần thao tác số tại Redis, hãy dùng hợp đồng byte/command tương thích thay vì serialize một object rồi mong Redis đọc hiểu nó.

### 6.3. Không reset counter về 0 để che lỗi

Counter có thể là quota, số thứ tự hoặc trạng thái nghiệp vụ. Xóa/đặt lại 0 có thể làm mất bất biến. Phải tìm nguồn chuẩn, giá trị hợp lệ và writer gây sai trước khi sửa.

Nếu chỉ là cache có thể tái tạo, quy trình rebuild vẫn cần ownership, giới hạn tải và cách ngăn writer sai tiếp tục ghi dữ liệu mới.

## 7. Serialization sai: Redis có thể không báo lỗi

### 7.1. Các format đều có thể là Redis String

| Writer lưu | Reader kỳ vọng | Kết quả có thể gặp |
|---|---|---|
| UTF-8 text | JDK serialization | Stream/header không hợp lệ |
| JDK serialization | JSON | Parse error hoặc byte không phù hợp JSON |
| JSON object | Một JSON string literal | Type mismatch |
| JSON generic có metadata class | Typed DTO không cùng hợp đồng | Field/type metadata không tương thích |
| Typed JSON v2 | Class v1 không tương thích | Thiếu field, kiểu field hoặc semantics sai |
| Dữ liệu nén | JSON chưa giải nén | Parse error |
| Byte UTF-8 | Codec charset khác | Ký tự hỏng hoặc key/value khác |

Một GET CLI đọc được byte không chứng minh Java sẽ deserialize được. Redis chỉ xác nhận thao tác với String đã hợp lệ ở lớp server.

### 7.2. Generic Java không cấu hình serializer

```java
RedisTemplate<String, Profile> template = new RedisTemplate<>();
```

Dòng này không tự chọn JSON Profile cho value hay UTF-8 cho key. Mặc định và quá trình khởi tạo template còn quyết định byte thực tế. API RedisTemplate 3.5 mô tả serializer mặc định và vai trò serializer riêng; xem [RedisTemplate](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/core/RedisTemplate.html).

Có bốn vị trí thường phải xem riêng:

```text
key serializer
value serializer
hash key serializer
hash value serializer
```

Cấu hình value serializer không tự đặt hợp đồng cho mọi field Hash. `StringRedisTemplate`, template nghiệp vụ, cache manager, session repository và repository mapping cũng có thể dùng serializer/keyspace khác nhau.

### 7.3. Key serialization khác có thể tạo hai key

Cùng chuỗi Java `profile:42` được String serializer và JDK serializer mã hóa có thể thành hai dãy byte khác nhau. Một tool hiển thị dạng escaped khiến chúng trông giống hoặc khó nhận ra.

Không kết luận key đã mất chỉ từ `GET profile:42` bằng CLI nếu ứng dụng dùng byte key khác. Cần kiểm tra key serializer thực, endpoint/database và keyspace theo phạm vi được phép.

Thay key serializer trong code mà giữ nguyên dữ liệu không tự đổi tên key đã tồn tại.

## 8. Các lỗi format thường gặp trong Java

### 8.1. Double encoding JSON

JSON object mong muốn:

```json
{"id":"42","displayName":"An"}
```

Nhưng nếu đã `writeValueAsString(profile)` rồi tiếp tục đưa chuỗi đó vào một JSON serializer như một object String, byte lưu có thể là JSON string literal:

```json
"{\"id\":\"42\",\"displayName\":\"An\"}"
```

Cả hai đều có thể là JSON hợp lệ nhưng có kiểu gốc khác nhau. Reader kỳ vọng Profile object có thể thất bại khi nhận một string. Chọn một nơi chịu trách nhiệm serialize: lưu object với serializer phù hợp hoặc lưu text JSON bằng String template theo hợp đồng rõ.

### 8.2. Metadata class và classpath

Một serializer generic có thể lưu metadata kiểu. Đổi package/class name, thiếu class trên app khác hoặc thay policy type có thể làm deserialize lỗi.

Không sửa bằng cách cho phép mọi subtype tùy ý mà không có ranh giới tin cậy. Với dữ liệu Redis có thể bị ứng dụng khác ghi, lựa chọn deserialize và quyền ghi phải được xem cùng nhau.

### 8.3. JDK serialization và thay class

`InvalidClassException` có thể liên quan tới class không đáp ứng hợp đồng serialization, gồm khác `serialVersionUID`. `StreamCorruptedException` chỉ ra thông tin stream không nhất quán theo parser, chẳng hạn reader nhận format khác.

Không đổi serialVersionUID cho qua lỗi rồi giả định dữ liệu đã tương thích về ý nghĩa. Cần test schema và trạng thái thật. Tham chiếu [InvalidClassException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/InvalidClassException.html) và [StreamCorruptedException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/StreamCorruptedException.html).

### 8.4. JSON parse thành công chưa có nghĩa dữ liệu đúng

Một field `price` đọc được thành số nhưng đơn vị đã đổi từ đồng sang xu vẫn là lỗi hợp đồng. Một field mới được bỏ qua có thể hợp lệ hoặc làm mất thông tin bắt buộc.

Cần kiểm tra schemaVersion, field bắt buộc, range, enum, ID và bất biến nghiệp vụ sau deserialize. Không chỉ assert mapper không ném exception.

## 9. Cấu hình một template có hợp đồng rõ

Ví dụ này dành riêng cho value JSON Profile trong Redis String, với mốc Spring Data Redis 3.5. Các template cho Hash flat/String nên được cấu hình theo hợp đồng riêng.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.data.redis.serializer.Jackson2JsonRedisSerializer;
import org.springframework.data.redis.serializer.StringRedisSerializer;

@Configuration(proxyBeanMethods = false)
public class ProfileRedisConfig {
    public record Profile(int schemaVersion, String id, String displayName) {}

    @Bean("profileJsonRedisTemplate")
    public RedisTemplate<String, Profile> profileJsonRedisTemplate(
            RedisConnectionFactory connectionFactory) {
        RedisTemplate<String, Profile> template = new RedisTemplate<>();
        template.setConnectionFactory(connectionFactory);
        template.setEnableDefaultSerializer(false);
        template.setKeySerializer(StringRedisSerializer.UTF_8);
        template.setValueSerializer(
            new Jackson2JsonRedisSerializer<>(Profile.class));
        return template;
    }
}
```

Spring quản lý initialization của bean này. Vì default serializer đã tắt và ví dụ không khai báo hash serializers, không dùng nó như một template đa dụng cho mọi thao tác Hash/object. Việc cấu hình hẹp giúp tránh sự ngầm định không mong muốn.

Tầng dùng phải inject đúng bean bằng qualifier khi có nhiều template:

```java
public ProfileStore(
        @Qualifier("profileJsonRedisTemplate")
        RedisTemplate<String, ProfileRedisConfig.Profile> redis) {
    this.redis = redis;
}
```

Các kiểu `Qualifier`, field `redis` và lớp bao ngoài cần được khai báo theo service của dự án. Ví dụ phần ghi:

```java
redis.opsForValue().set(
    "app:profile:json:v2:42",
    new ProfileRedisConfig.Profile(2, "42", "An"),
    Duration.ofMinutes(5)
);
```

Dùng namespace version mới có chủ đích giúp tránh vô tình đọc byte của format cũ. Đó chưa là kế hoạch migration hoàn chỉnh và có thể tạo cache lạnh; cần thiết kế phần chuyển đổi phù hợp.

API serializer tham chiếu tại [Jackson2JsonRedisSerializer 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/serializer/Jackson2JsonRedisSerializer.html) và [StringRedisSerializer 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/serializer/StringRedisSerializer.html).

## 10. Sửa nguyên nhân và dữ liệu theo mức trách nhiệm

### 10.1. Tìm đúng writer trước khi rebuild

Một quy trình tham khảo:

```text
xác định key/namespace và owner
    -> xác định hợp đồng type/format/schema mong muốn
    -> tìm các phiên bản/writer đang ghi
    -> ngăn writer sai tiếp tục tạo dữ liệu mới
    -> chọn repair/rebuild/migrate theo nguồn chuẩn
    -> kiểm chứng reader cũ/mới và TTL
```

Nếu chỉ xóa key lỗi nhưng writer sai vẫn sống, lỗi có thể quay lại ngay. Nếu cả hai writer đều “đúng” theo hợp đồng riêng của họ, vấn đề là xung đột namespace/ownership, không chỉ là một payload hỏng.

### 10.2. Dữ liệu cache có nguồn chuẩn

Có thể chọn invalidate/rebuild khi đã xác minh dữ liệu thực sự là cache có thể tái tạo và không chứa trách nhiệm chưa hoàn tất. Cần:

- Giữ bằng chứng cần thiết trước khi sửa.
- Giới hạn tải rebuild để tránh stampede vào nguồn.
- Bảo đảm writer mới dùng format đã chốt.
- Giữ đúng TTL và policy freshness.
- Kiểm tra cache cũ không được ghi đè dữ liệu mới do race.

Không mở rộng cách này sang session, lock, queue, counter hoặc ledger nghiệp vụ chỉ vì chúng đều nằm trong Redis.

### 10.3. Dữ liệu cần giữ hoặc có nhiều reader

Có thể cần migration với keyspace/schema mới, chuyển từng phạm vi và đối soát. Các câu hỏi phải trả lời:

```text
Có nguồn chuẩn để tái tạo không?
Reader/writer cũ còn hoạt động bao lâu?
Có dual-read không, và phân biệt format thế nào?
Writer chỉ ghi format nào trong giai đoạn chuyển tiếp?
TTL/deadline cũ có phải giữ nguyên không?
Nếu rollback thì code cũ còn đọc được dữ liệu nào?
Khi nào được xóa dữ liệu cũ và ai sở hữu thao tác đó?
```

Một fallback “JSON parse lỗi thì thử JDK deserialize mọi byte” có thể mở rộng rủi ro và che lỗi hợp đồng. Nếu cần dual-format, dùng quy tắc nhận diện có kiểm soát, giới hạn kiểu được phép và kế hoạch kết thúc migration rõ ràng.

### 10.4. Migration online phải tính writer cạnh tranh

Đọc value cũ, chuyển đổi rồi SET lại có thể ghi đè một cập nhật mới xảy ra ở giữa. Đọc PTTL rồi dùng cùng số milliseconds sau nhiều giây xử lý có thể kéo dài hạn.

Cần version/CAS, snapshot hoặc cơ chế migration nguyên tử/phối hợp phù hợp với dữ liệu. Nếu Redis 7+ và hợp đồng dùng deadline tuyệt đối, thông tin deadline có thể giúp tránh reset thời hạn, nhưng vẫn phải xử lý key đã hết hạn và trạng thái bị thay đổi trong quá trình chuyển.

Đừng dùng một script dài quét/convert toàn keyspace để giải quyết nhanh; nó có thể làm các client khác chờ và còn có đường lỗi riêng.

## 11. Transaction, script và pipeline: lỗi không luôn có nghĩa không có ghi

### 11.1. Transaction runtime error

Một WRONGTYPE khi EXEC không có nghĩa các command khác trong transaction được rollback. Một số command có thể đã thành công. Lỗi queue và lỗi thực thi có semantics khác nhau; xem [Redis transactions](https://redis.io/docs/latest/develop/using-commands/transactions/).

Vì vậy, khi nhận lỗi từ transaction cần đối soát các bất biến liên quan và cách adapter cung cấp kết quả, không tự gửi lại toàn bộ nhóm lệnh theo phản xạ.

### 11.2. Script partial side effects

Một script có thể đã ghi key A rồi lỗi khi thao tác key B sai kiểu. Tính nguyên tử về không xen kẽ không tự tạo rollback mọi lệnh đã ghi trước lỗi.

Cần kiểm tra kiểu/đầu vào và thiết kế đường lỗi trước khi viết. Sau sự cố, không kết luận “script lỗi nên không có gì thay đổi”.

### 11.3. Pipeline che vị trí lỗi nếu không gắn kết quả

Các lệnh pipeline có thể được gửi trước khi thu phản hồi. Lỗi được báo lúc thu kết quả không tự xác định command nào nếu ứng dụng mất mapping đầu vào/kết quả.

Giữ thông tin thứ tự batch, command category và phạm vi key an toàn để đối chiếu. Không ghi cả payload nhạy cảm chỉ để tìm phần tử lỗi. Pipeline không làm một batch thành all-or-nothing.

## 12. Kiểm chứng sau sửa và phòng tái diễn

### 12.1. Contract test giữa writer và reader

Một bộ test có ý nghĩa nên gồm:

| Ca kiểm tra | Điều cần chứng minh |
|---|---|
| Writer ghi, reader đọc bằng serializer thật | Type Redis và object/schema khớp |
| Code cũ ghi, code mới đọc | Tương thích trong rollout |
| Code mới ghi, code cũ đọc nếu còn phục vụ | Tương thích hai chiều theo policy |
| Payload sai format/schema | Lỗi được phân loại, không bị che như miss |
| Key sai kiểu | Phát hiện đúng và không xóa dữ liệu tự động |
| Chuỗi rỗng, null/miss, Unicode | Không gộp các trạng thái khác nhau |
| Counter với serializer đã chọn | INCR thao tác đúng biểu diễn số |
| TTL sau update/migration | Không vô tình bỏ hạn hoặc gia hạn ngoài policy |
| Namespace của hai luồng | Không đụng key hoặc metadata phụ |

Test round-trip chỉ dùng cùng một serializer có thể chưa đủ: writer và reader production có thể là hai thành phần/phiên bản khác nhau. Phải dựng đúng cặp cần tương thích.

### 12.2. Metric và log giúp thấy pattern

Theo dõi lỗi theo nhóm, command, template/codec, schema version và phiên bản writer nếu có. Không dùng mỗi key hay payload làm label metric có cardinality cao.

Các pattern đáng chú ý:

```text
WRONGTYPE tăng ngay sau một rollout -> xem thay đổi key/type hoặc writer mới
parse lỗi chỉ ở app B -> xem serializer/classpath/module của B
lỗi ngẫu nhiên cùng một prefix -> xem nhiều writer và race
miss sau đổi template -> xem key serializer và factory/database
counter lỗi sau chuyển JSON -> xem format số thực trong Redis String
```

Không gán nguyên nhân chỉ từ tương quan thời điểm; dùng một key/sample an toàn và đường ghi thực để xác minh.

## 13. Bài thực hành xử lý sự cố

Trên namespace thử nghiệm riêng:

1. Tạo một Hash rồi GET để quan sát WRONGTYPE, xác nhận bằng TYPE.
2. Tạo một JSON String rồi HGETALL, giải thích vì sao JSON không tự thành Redis Hash.
3. Tạo String `hello` và gọi INCR, phân biệt lỗi nội dung số với lỗi type.
4. Tạo một command thiếu đối số hoặc expiration sai đơn vị, xác định lỗi ở client hay server.
5. Dùng hai serializer không tương thích trên dữ liệu thử, đọc chuỗi nguyên nhân lỗi thay vì chỉ exception ngoài cùng.
6. So byte key của String serializer với key serializer object trong một test, giải thích trường hợp CLI và Java nhìn thấy các key khác nhau.
7. Tạo JSON double encoded rồi sửa đường serialize tại đúng một lớp.
8. Thiết kế chuyển format v1 sang v2 có giữ TTL, writer concurrency và rollback.
9. Viết contract test cho cặp writer/reader thật, gồm một phiên bản rollout cũ/mới nếu cần.

Hồ sơ điều tra cần chốt:

```text
Command và key byte nào thực sự được dùng?
TYPE/TTL/size quan sát ở endpoint và thời điểm nào?
Writer nào sở hữu key, hợp đồng format/schema nào?
Serializer key/value/hash nào đang có hiệu lực?
Lỗi cú pháp, lỗi kiểu Redis hay lỗi deserialize?
Trước lỗi đã có tác động nào cần đối soát?
Cách sửa, giữ dữ liệu/TTL và ngăn writer sai tiếp tục ghi?
Bằng chứng sau sửa và test phòng tái diễn?
```

Mục tiêu là nối được thông báo lỗi với một hợp đồng bị vi phạm. Khi phân biệt rõ cấu trúc Redis, command và byte/schema Java, việc sửa có thể tập trung đúng lớp thay vì xóa key, đổi serializer hoặc tăng retry theo phỏng đoán.