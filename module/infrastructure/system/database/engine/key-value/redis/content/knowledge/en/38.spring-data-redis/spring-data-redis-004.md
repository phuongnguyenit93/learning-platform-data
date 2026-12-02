# ValueOperations, HashOperations và các cấu trúc dữ liệu

## 1. Operation view là cách gọi một cấu trúc Redis

Spring Data Redis cung cấp `RedisTemplate` và các operation view để thao tác theo kiểu dữ liệu. Ví dụ, `opsForValue()` phục vụ Redis String, còn `opsForHash()` phục vụ Redis Hash. Chúng giúp ánh xạ lệnh và quản lý kết nối/serialization, không biến mọi cấu trúc Redis thành cùng một mô hình object Java.

```text
Mã ứng dụng
    ↓
RedisTemplate / StringRedisTemplate
    ├── opsForValue()  → String
    ├── opsForHash()   → Hash
    ├── opsForList()   → List
    ├── opsForSet()    → Set
    ├── opsForZSet()   → Sorted Set
    └── opsForStream() → Streams
    ↓ serializer + connection factory + driver
Redis
```

Một operation view không tự tạo một khóa mới chỉ vì được lấy ra từ template. Khóa thường được tạo khi lệnh ghi tương ứng chạy. Một key đang chứa Hash cũng không được chuyển thành String chỉ vì gọi `opsForValue()`; lệnh có thể báo sai kiểu, hoặc một lệnh ghi đè như `SET` có thể thay hẳn dữ liệu cũ.

Spring mô tả các operation view và vai trò template tại [Working with Objects through RedisTemplate](https://docs.spring.io/spring-data/redis/reference/redis/template.html).

Sau bài này, người học có thể chọn cấu trúc phù hợp, dùng ValueOperations/HashOperations đúng semantics, phối hợp TTL và serializer, nhận ra giới hạn nguyên tử và tránh các thao tác đọc toàn bộ dữ liệu ngoài ý muốn.

## 2. Chọn cấu trúc từ phép toán cần thực hiện

| Nhu cầu | Cấu trúc phù hợp để đánh giá | Operation view |
| --- | --- | --- |
| Cache một nội dung hoàn chỉnh | String | `ValueOperations` |
| Bộ đếm nguyên hoặc số thực theo quy tắc Redis | String | `ValueOperations` |
| Đọc/cập nhật một vài thuộc tính của một đối tượng | Hash | `HashOperations` |
| Danh sách có thứ tự và cho phép phần tử lặp | List | `ListOperations` |
| Thành viên duy nhất, kiểm tra thuộc tập | Set | `SetOperations` |
| Thành viên duy nhất đi kèm score và truy vấn thứ hạng | Sorted Set | `ZSetOperations` |
| Nhật ký sự kiện, đọc theo ID, consumer group | Streams | `StreamOperations` |
| Đếm số phần tử phân biệt theo xác suất | HyperLogLog | `HyperLogLogOperations` |
| Tìm kiếm theo tọa độ địa lý | Cấu trúc GEO của Redis | `GeoOperations` |

Ví dụ, một danh sách tag duy nhất không nên bị biến thành một String JSON chỉ để ứng dụng đọc toàn bộ rồi tự thêm/bớt. Nếu cần kiểm tra thành viên thường xuyên, Set có phép toán phù hợp hơn. Ngược lại, một response cache luôn được đọc/ghi trọn có thể đơn giản hơn khi lưu String chứa JSON.

Cấu trúc dữ liệu và cách serialize là hai quyết định khác nhau. Một String có JSON vẫn là String phía Redis; một Hash có field String vẫn là một tập field riêng mà server có thể thao tác trực tiếp.

## 3. Chuẩn bị template và hợp đồng dữ liệu

Các ví dụ dùng Java 17 và `StringRedisTemplate` với lối gọi imperative thông thường. Giả sử ứng dụng đã cấu hình `RedisConnectionFactory` và inject template. Nếu dùng Spring Boot, sử dụng dependency/configuration do bộ phiên bản của dự án quản lý; không cần khởi tạo một client Redis mới cho từng operation.

Ví dụ constructor injection:

```java
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public final class RedisExamples {
    private final StringRedisTemplate redis;

    public RedisExamples(StringRedisTemplate redis) {
        this.redis = redis;
    }

    // Các ví dụ ở dưới có thể đặt trong những phương thức của lớp này.
}
```

Nếu tự tạo bean trong một cấu hình không có bean tương ứng:

```java
@Bean
StringRedisTemplate stringRedisTemplate(RedisConnectionFactory factory) {
    return new StringRedisTemplate(factory);
}
```

Các import cho đoạn cấu hình thuộc Spring context và Spring Data Redis. Không khai báo trùng bean một cách vô ý khi framework đã cung cấp bean theo cấu hình ứng dụng.

`StringRedisTemplate` dùng biểu diễn String cho key/value và hash field/value theo serializer của nó, giúp ví dụ số và văn bản có thể kiểm tra bằng CLI. Với một `RedisTemplate` tổng quát, cần xem riêng `keySerializer`, `valueSerializer`, `hashKeySerializer`, `hashValueSerializer`; generic Java không tự chọn định dạng byte.

Template đã cấu hình có thể được tái sử dụng. Không đổi serializer trên một singleton template theo từng request vì các request khác đang dùng cùng cấu hình.

## 4. ValueOperations: đọc và ghi một giá trị hoàn chỉnh

```java
import org.springframework.data.redis.core.ValueOperations;
import java.time.Duration;

ValueOperations<String, String> values = redis.opsForValue();
String key = "demo:spring:value:welcome";

values.set(key, "Xin chào Redis", Duration.ofSeconds(60));
String message = values.get(key);
```

`set` có TTL gắn giá trị và thời hạn trong một thao tác Redis phù hợp, tránh khoảng trống giữa ghi value rồi mới đặt hạn sống. `get` ở đường gọi thông thường trả `null` nếu không có giá trị; lỗi mạng hoặc lỗi kiểu không được coi là cache miss tự động.

Những phương thức thường dùng:

| API | Ý nghĩa cơ bản |
| --- | --- |
| `get(key)` | Đọc value |
| `set(key, value)` | Ghi/ghi đè value, không cung cấp TTL mới |
| `set(key, value, duration)` | Ghi value cùng TTL |
| `setIfAbsent(key, value, duration)` | Ghi có điều kiện khóa chưa tồn tại, kèm TTL |
| `increment(key, delta)` | Tăng một số ở phía Redis |
| `multiGet(keys)` | Đọc nhiều key |
| `multiSet(map)` | Ghi nhiều key, không mang TTL riêng cho từng key trong API này |

Đối chiếu overload và yêu cầu phiên bản tại [ValueOperations Javadoc](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/core/ValueOperations.html). Các ví dụ ở bài không sử dụng các overload mới nhất chỉ vì chúng có mặt trong Javadoc hiện hành; khi triển khai cần khớp phiên bản Spring, driver và Redis.

### 4.1. TTL có thể bị thay đổi khi ghi đè

Một khóa đã có TTL không có nghĩa các lần ghi sau luôn giữ TTL đó. `SET` thông thường thay giá trị và có thể làm mất hạn sống hiện tại. Nếu mọi lần ghi cache phải sống 60 giây, đường ghi cần dùng overload có thời hạn theo chính sách đó.

Phân biệt hai chính sách:

- **Thời hạn từ lần ghi cuối:** mỗi lần ghi hợp lệ cấp lại TTL.
- **Giữ deadline ban đầu:** cập nhật nội dung không được kéo dài thời hạn.

Không thay thế chính sách thứ hai bằng cách gọi lại `set(..., Duration)` mỗi lần rồi coi như tương đương. Các tùy chọn giữ TTL/đặt deadline cần được chọn theo API và phiên bản được hỗ trợ.

### 4.2. Ghi khi chưa có là một điều kiện nguyên tử

```java
Boolean created = values.setIfAbsent(
    "demo:spring:value:request:r-731",
    "received",
    Duration.ofMinutes(5)
);

if (Boolean.TRUE.equals(created)) {
    // Khóa được tạo trong lần gọi thông thường này.
}
```

Trong ngữ cảnh đồng bộ bình thường, `true` cho biết ghi thành công theo điều kiện, `false` cho biết điều kiện chưa tồn tại không thỏa. Không thay bằng `hasKey()` rồi `set()` vì một request khác có thể ghi xen giữa hai lệnh.

Đây chỉ là thao tác ghi có điều kiện. Nếu dùng làm dấu chống lặp cho một nghiệp vụ, còn phải xác định điều gì xảy ra khi nghiệp vụ thất bại sau khi dấu đã được tạo, khi hết TTL hoặc khi kết quả ghi chưa biết do timeout. Một dòng `setIfAbsent` không tự tạo giao dịch với database/API khác.

## 5. Bộ đếm: dùng phép toán ở server

Cách dễ mất cập nhật:

```java
String before = values.get("demo:spring:counter:views");
long next = before == null ? 1 : Long.parseLong(before) + 1;
values.set("demo:spring:counter:views", Long.toString(next));
```

Hai request có thể cùng đọc 10 rồi cùng ghi 11. Hãy dùng phép tăng nguyên tử:

```java
Long views = values.increment("demo:spring:counter:views", 1L);
```

Value phía Redis cần là biểu diễn số hợp lệ theo lệnh; `StringRedisTemplate` phù hợp cho chuỗi số thập phân. Nếu một serializer đã ghi JSON object hoặc Java binary vào key đó, `increment` không tự biết giải mã object rồi sửa thuộc tính bên trong.

Kết quả `Long` là kiểu response của phép tăng; điều đó không mâu thuẫn với việc value lưu dưới dạng chuỗi số. Cũng cần quản lý tràn giới hạn số nguyên của Redis và miền nghiệp vụ.

Một phép tăng nguyên tử không tự bảo vệ mọi điều kiện. Ví dụ giảm tồn kho bằng `increment(key, -quantity)` có thể tạo số âm nếu không có kiểm tra và cập nhật trong cùng phạm vi nguyên tử. Không ghép `GET`, kiểm tra Java rồi `increment` và gọi đó là một phép “kiểm tra rồi trừ” nguyên tử.

## 6. Đọc nhiều key và hiểu vị trí kết quả

```java
List<String> keys = List.of(
    "demo:profile:{42}:name",
    "demo:profile:{42}:locale",
    "demo:profile:{42}:timezone"
);
List<String> result = values.multiGet(keys);
```

Ở lối gọi thông thường, kết quả tương ứng thứ tự key yêu cầu và có thể chứa phần tử `null` khi giá trị tương ứng thiếu. Không loại bỏ các phần tử null trước rồi tiếp tục ghép theo index vì sẽ làm lệch quan hệ key–value.

Giới hạn kích thước batch theo số key và byte response. Một `multiGet` có hàng trăm nghìn key có thể gây áp lực RAM phía server, đường truyền và heap JVM.

Các key trong ví dụ dùng chung tag `{42}`. Với Cluster, nhiều API/lệnh nhiều key có ràng buộc slot; một số client có thể phân tán một số phép đọc thành nhiều lời gọi. Cần kiểm tra semantics thực tế, không tự suy một lời gọi Java luôn là một thao tác nguyên tử toàn cụm.

## 7. HashOperations: field riêng, cập nhật riêng

```java
import org.springframework.data.redis.core.HashOperations;
import java.util.Map;

HashOperations<String, String, String> hashes = redis.opsForHash();
String profileKey = "demo:spring:hash:{42}:profile";

hashes.putAll(profileKey, Map.of(
    "displayName", "Nguyễn An",
    "locale", "vi-VN",
    "visits", "0"
));

String locale = hashes.get(profileKey, "locale");
hashes.put(profileKey, "locale", "en-US");
Long visits = hashes.increment(profileKey, "visits", 1L);
```

Ba generic có ý nghĩa khác nhau:

```text
HashOperations<H, HK, HV>
               │   │   └── kiểu value của field
               │   └────── kiểu tên field
               └────────── kiểu key Redis chứa Hash
```

Trong ví dụ cả ba là String. Việc khai báo `HV` là một class Java khác không tự thay `hashValueSerializer` tương ứng; cần giữ kiểu API và định dạng byte đồng nhất.

Một Hash có thể được dùng như bản đồ field, nhưng nó không phải Java `Map` được tải sẵn trong bộ nhớ. Mỗi lời gọi thường dẫn tới một tương tác Redis hoặc một nhóm lệnh theo API.

### 7.1. Những thao tác Hash thường dùng

| API | Ý nghĩa | Điểm cần nhớ |
| --- | --- | --- |
| `put(key, field, value)` | Ghi một field | Không thay toàn bộ Hash |
| `putAll(key, map)` | Ghi/ghi đè các field có trong map | Các field cũ không được nhắc tới vẫn còn |
| `get(key, field)` | Đọc một field | Field thiếu có thể trả null ở đường gọi thường |
| `multiGet(key, fields)` | Đọc một nhóm field | Giữ quan hệ theo thứ tự yêu cầu |
| `entries(key)` | Đọc toàn bộ Hash | Cẩn thận Hash lớn |
| `hasKey(key, field)` | Kiểm tra field | Khác `redis.hasKey(key)` kiểm tra key Redis |
| `putIfAbsent(key, field, value)` | Ghi nếu field chưa có | Điều kiện ở cấp field |
| `increment(key, field, delta)` | Tăng số trong field | Value field phải là số hợp lệ |
| `delete(key, fields...)` | Xóa field | Khác `redis.delete(key)` xóa toàn bộ key |
| `size(key)` | Số field | Không phải byte hoặc số object nghiệp vụ |

Các phương thức và yêu cầu API có tại [HashOperations Javadoc](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/core/HashOperations.html).

### 7.2. `putAll` là merge, không phải thay object trọn vẹn

Giả sử Hash có ba field `name`, `locale`, `phone`. Gọi `putAll` với chỉ `name` và `locale` không xóa `phone`.

Điều này phù hợp với cập nhật một phần, nhưng dễ gây field cũ còn sót khi ứng dụng nghĩ đang thay toàn bộ object. Nếu cần thay trọn, phải có quy tắc xóa field thừa hoặc một thao tác thay thế có kiểm soát. `DEL` rồi `putAll` là hai lệnh và có khoảng trống/cửa sổ lỗi; không tự coi đó là một lần thay nguyên tử.

### 7.3. Hash không tự ánh xạ mọi quan hệ object

Một DTO có collection lồng nhau không tự biến thành nhiều Hash liên kết chỉ vì dùng `HashOperations`. Có thể lưu field lồng nhau bằng JSON, tách cấu trúc riêng hoặc dùng cơ chế mapping phù hợp; cần định nghĩa schema và vòng đời các key/field.

Không trộn một field số cần `HINCRBY` với một serializer tạo ra chuỗi JSON có dấu nháy hoặc object wrapper mà không kiểm tra byte thực tế.

## 8. TTL cho Hash và các cấu trúc khác

Các thao tác cấp key thuộc template, không chỉ một operation view:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

Boolean expiryApplied = redis.expire(profileKey, Duration.ofMinutes(30));
Long ttlSeconds = redis.getExpire(profileKey, TimeUnit.SECONDS);
```

Thao tác này đặt TTL cho toàn bộ `profileKey`. Khi key hết hạn, cả Hash ở key đó hết hiệu lực. Field đang được cập nhật không có nghĩa TTL của cả key tự động được cấp lại theo chính sách ứng dụng.

Trong lối gọi thông thường, TTL có các giá trị đặc biệt như `-1` cho key không có hạn sống và `-2` cho key không tồn tại. Với key đã mất giữa hai bước, `expire` có thể không áp dụng được.

Các Redis/API mới có hỗ trợ TTL cấp field cho Hash; đó là nhóm lệnh và API riêng, có yêu cầu phiên bản server, Spring Data và driver. Không khẳng định “Hash không bao giờ có TTL field”, cũng không giả định `redis.expire(key, ...)` đang đặt TTL cho từng field.

Hai bước sau không phải một thao tác nguyên tử:

```java
hashes.put(profileKey, "locale", "vi-VN");
redis.expire(profileKey, Duration.ofMinutes(30));
```

Nếu tiến trình chết sau bước ghi, key mới có thể chưa có TTL. Nếu yêu cầu bắt buộc ghi và TTL đi cùng nhau, dùng cơ chế nguyên tử phù hợp, chẳng hạn script ngắn. Cũng xác định rõ TTL là từ lúc tạo, lúc cập nhật hay thời điểm nghiệp vụ cố định.

TTL cũng áp dụng ở cấp key cho List, Set, Sorted Set và Stream theo cách tương ứng. Không đặt TTL cả Stream quan trọng mà quên rằng nó có thể xóa luôn thông điệp chưa xử lý và trạng thái gắn với key đó.

## 9. ListOperations: thứ tự và phần tử lặp

```java
import org.springframework.data.redis.core.ListOperations;

ListOperations<String, String> lists = redis.opsForList();
String queueKey = "demo:spring:list:jobs";

lists.rightPush(queueKey, "job-A");
lists.rightPush(queueKey, "job-B");
String first = lists.leftPop(queueKey); // job-A nếu chưa có client khác can thiệp.
```

Đẩy bên phải và lấy bên trái tạo thứ tự FIFO trong mô hình này. Đẩy/lấy cùng một đầu tạo hành vi giống stack. List cho phép phần tử trùng nhau; mỗi lần thêm là một vị trí riêng.

Các lệnh range dùng chỉ số và đầu/cuối có semantics Redis:

```java
List<String> firstTen = lists.range(queueKey, 0, 9);
```

Chỉ số kết thúc là bao gồm, nên `0..9` tối đa 10 phần tử. Không dùng `0..-1` để đọc cả một List có thể tăng vô hạn trong request thông thường.

Một thao tác pop loại phần tử khỏi List ngay. Nếu worker chết sau pop nhưng trước khi xử lý xong, List đơn giản không có cơ chế ACK/PEL để tự phục hồi công việc. Có thể cần thiết kế chuyển sang vùng processing hoặc dùng Streams với consumer group, tùy yêu cầu độ tin cậy.

Nếu dùng thao tác blocking, phải tính ngân sách kết nối và timeout; không dùng một kết nối chia sẻ cho lệnh chờ dài rồi kỳ vọng mọi lệnh khác không bị ảnh hưởng. Tham khảo [ListOperations](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/core/ListOperations.html).

## 10. SetOperations: thành viên duy nhất

```java
import org.springframework.data.redis.core.SetOperations;

SetOperations<String, String> sets = redis.opsForSet();
String tagsKey = "demo:spring:set:{sku:42}:tags";

Long added = sets.add(tagsKey, "redis", "java", "redis");
Boolean containsJava = sets.isMember(tagsKey, "java");
Long size = sets.size(tagsKey);
```

Nếu key ban đầu chưa có, chỉ hai member khác nhau được thêm. `added` là số member mới, không phải tổng số member sau lệnh.

Set không có thứ tự chèn để ứng dụng dựa vào. Tính duy nhất dựa trên biểu diễn byte của member đã serialize. Hai JSON object có cùng ý nghĩa nhưng khác byte có thể trở thành hai member.

Giao, hợp và hiệu phù hợp với các bài toán tập hợp, nhưng cần tính kích thước dữ liệu và ràng buộc slot khi nhiều key ở Cluster. Không tải mọi member vào JVM rồi mới xử lý nếu server đã có phép toán cần thiết.

`members(key)` đọc toàn bộ Set. Với tập lớn, cân nhắc scan hoặc truy vấn/thiết kế khác có giới hạn. Các API có tại [SetOperations](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/core/SetOperations.html).

## 11. ZSetOperations: member đi kèm score

```java
import org.springframework.data.redis.core.ZSetOperations;
import java.util.Set;

ZSetOperations<String, String> rankings = redis.opsForZSet();
String boardKey = "demo:spring:zset:{game:7}:weekly";

rankings.add(boardKey, "player-42", 120.0);
rankings.add(boardKey, "player-51", 95.0);
Double newScore = rankings.incrementScore(boardKey, "player-51", 30.0);

Set<ZSetOperations.TypedTuple<String>> top =
    rankings.reverseRangeWithScores(boardKey, 0, 9);
```

Member là duy nhất; thêm lại cùng member cập nhật score thay vì tạo một bản thứ hai. `reverseRangeWithScores` phục vụ đoạn thứ hạng theo score giảm dần; muốn tìm theo ngưỡng score dùng nhóm API range-by-score.

Phân biệt:

- **Rank:** vị trí trong thứ tự, thường bắt đầu từ 0 theo API Redis tương ứng.
- **Score:** giá trị số gắn với member.
- **Member:** định danh dữ liệu, đi qua value serializer.

Khi score bằng nhau, thứ tự không được hiểu là thứ tự chèn; Redis có quy tắc theo byte của member. Score dùng số thực double, nên không dùng tùy tiện như một định dạng số nguyên có độ chính xác vô hạn hoặc tiền tệ yêu cầu biểu diễn chính xác.

Lưu timestamp làm score có thể phục vụ lịch/chỉ mục thời gian, nhưng score quá hạn không làm member tự bị xóa trong mô hình chỉ mục thông thường. Ứng dụng vẫn phải lọc/dọn theo score và hợp đồng retention. Tham khảo [ZSetOperations](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/core/ZSetOperations.html).

## 12. Streams và các operation view chuyên biệt

Với một sự kiện có field riêng:

```java
import org.springframework.data.redis.core.StreamOperations;
import org.springframework.data.redis.connection.stream.RecordId;
import java.util.Map;

StreamOperations<String, String, String> streams = redis.opsForStream();
RecordId id = streams.add(
    "demo:spring:stream:{orders:p7}",
    Map.of("eventType", "ORDER_CREATED", "orderId", "731")
);
```

Streams thêm ID và semantics đọc sự kiện khác với Hash thông thường. Append một record không tự tạo consumer group, không tự ACK và không tự thiết lập retry/retention. Khi dùng như hàng đợi công việc, phải quản lý các phần đó theo hợp đồng xử lý thông điệp.

GEO và HyperLogLog cũng có operation view riêng cho phép toán đặc thù. HyperLogLog ước lượng số phần tử phân biệt và không thay thế Set khi cần liệt kê hoặc kiểm tra membership chính xác. Không chọn cấu trúc chỉ vì API có tên gần giống collection Java.

## 13. Bound operations giảm lặp key, không tạo giao dịch

Khi thao tác nhiều lần trên cùng key, có thể dùng bound view:

```java
import org.springframework.data.redis.core.BoundHashOperations;

BoundHashOperations<String, String, String> profile =
    redis.boundHashOps("demo:spring:hash:{42}:profile");

profile.put("locale", "vi-VN");
profile.increment("visits", 1L);
String name = profile.get("displayName");
```

Bound view gắn sẵn key, giúp mã rõ và tránh truyền nhầm key lặp lại. Nó không tải toàn bộ Hash vào local cache, không khóa key và không tự gom ba dòng trên thành một transaction nguyên tử.

Cùng nguyên tắc đó áp dụng cho việc giữ `ValueOperations` hoặc `HashOperations` trong field của service: tái sử dụng view không có nghĩa giữ độc quyền một kết nối hoặc một snapshot của dữ liệu.

## 14. Null, rỗng và ngữ cảnh thực thi

Các ví dụ trên giả định gọi trực tiếp, không đang ở `MULTI` hoặc callback pipeline. Trong transaction/pipeline, nhiều phương thức không có response ngay và trả `null` ở thời điểm gọi; kết quả thực được thu ở lúc exec/đóng pipeline qua API tương ứng.

Spring nêu rõ điều này trong [RedisOperations Javadoc](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/core/RedisOperations.html).

| Giá trị nhìn thấy | Diễn giải cần kiểm tra |
| --- | --- |
| `get(key) == null` ở lối gọi thường | Không có value theo phép đọc đó |
| `hashes.get(key, field) == null` ở lối gọi thường | Không có field/key tương ứng |
| Map/Set/List rỗng | Kết quả không có phần tử theo semantics phương thức |
| `null` trong pipeline/transaction | Có thể chưa có kết quả, không phải cache miss |
| Exception timeout/kết nối | Không có kết quả đáng tin, không chuyển thành rỗng tự động |

Không unbox `Boolean`/`Long` ngay ở nơi có thể chạy dưới ngữ cảnh deferred response. `Boolean.TRUE.equals(result)` tránh lỗi unboxing nhưng cũng không biến `null` thành một kết quả nghiệp vụ đã biết; muốn rẽ nhánh theo kết quả phải đọc tại thời điểm kết quả đã có.

## 15. Ghép cập nhật và TTL bằng một script ngắn

Giả sử yêu cầu là tăng một field thống kê rồi làm mới TTL của cả Hash. Hai lời gọi độc lập không đủ loại bỏ cửa sổ crash. Có thể dùng script với `StringRedisTemplate`:

```java
import org.springframework.data.redis.core.script.DefaultRedisScript;
import java.util.List;

private static final DefaultRedisScript<String> INCREMENT_AND_REFRESH_TTL =
    new DefaultRedisScript<>("""
        local delta = tonumber(ARGV[2])
        local ttl = tonumber(ARGV[3])
        if not delta or delta ~= math.floor(delta)
           or delta < 1 or delta > 1000000 then
            return redis.error_reply('INVALID_DELTA')
        end
        if not ttl or ttl ~= math.floor(ttl)
           or ttl < 1 or ttl > 86400 then
            return redis.error_reply('INVALID_TTL')
        end
        redis.call('HINCRBY', KEYS[1], ARGV[1], ARGV[2])
        redis.call('EXPIRE', KEYS[1], ARGV[3])
        return redis.call('HGET', KEYS[1], ARGV[1])
        """, String.class);

String current = redis.execute(
    INCREMENT_AND_REFRESH_TTL,
    List.of("demo:spring:hash:{42}:metrics"),
    "views",
    "1",
    "3600"
);
```

Script dùng một key và các argument String để khớp serializer của `StringRedisTemplate`. Kết quả là chuỗi số đọc lại từ field; không cần chuyển một số nguyên lớn qua phép tính double của Lua để tạo kết quả đếm.

Spring xử lý serialize key/argument và dùng script cache theo cơ chế `EVALSHA`/fallback `EVAL`. Tái sử dụng một `DefaultRedisScript` thay vì tạo lại mỗi lần; xem [Spring Data Redis Scripting](https://docs.spring.io/spring-data/redis/reference/redis/scripting.html).

Script này có chính sách cụ thể: mỗi lần tăng thành công làm mới TTL một giờ trong ví dụ. Nó không phải chính sách giữ deadline ban đầu. Nếu `HINCRBY` báo sai kiểu hoặc value không hợp lệ, không coi thao tác đã thành công.

Tính nguyên tử của script là không có lệnh client khác chen giữa các bước khi nó chạy. Không có bảo đảm rollback tổng quát nếu một lệnh sau đó lỗi, và không có giao dịch tự động với database hoặc API ngoài Redis. Script phải ngắn, kiểm tra đầu vào trước khi ghi và giữ giới hạn tài nguyên.

## 16. Tránh đọc toàn bộ và thiết kế key quá lớn

Những phương thức dễ dùng nhưng cần giới hạn gồm `entries`, `members`, `range(0,-1)` và các biến thể lấy toàn bộ kết quả. Một lời gọi Java có thể tạo response rất lớn và tốn cả CPU Redis, băng thông, allocation JVM.

Với Hash lớn có thể dùng cursor:

```java
import org.springframework.data.redis.core.Cursor;
import org.springframework.data.redis.core.ScanOptions;
import java.util.Map;

ScanOptions options = ScanOptions.scanOptions().count(100).build();
try (Cursor<Map.Entry<String, String>> cursor =
        hashes.scan(profileKey, options)) {
    int processed = 0;
    while (cursor.hasNext() && processed < 1000) {
        Map.Entry<String, String> field = cursor.next();
        // Xử lý theo lô với ngân sách thời gian và bộ nhớ phù hợp.
        processed++;
    }
}
```

`count(100)` là gợi ý quét, không phải một cam kết mỗi response đúng 100 field. Cursor cần được đóng khi kết thúc hoặc khi dừng sớm. Scan khi dữ liệu đang thay đổi không tạo snapshot giao dịch; nếu tác vụ yêu cầu đúng một lần trên từng field, cần cơ chế riêng để xử lý thay đổi/trùng.

Đặt mọi người dùng trong một Hash toàn cục có thể tạo hot key, khó chia slot và gộp vòng đời không phù hợp. Cân nhắc ranh giới key theo đối tượng, nhóm truy cập và TTL, đồng thời đo overhead thực tế thay vì chỉ tối thiểu hóa số key.

## 17. Chẩn đoán theo kiểu dữ liệu và byte thực tế

Khi code không trả kết quả như mong đợi, bắt đầu từ đúng key trong môi trường thử nghiệm:

```redis
TYPE demo:spring:value:welcome
GET demo:spring:value:welcome
TTL demo:spring:value:welcome
TYPE demo:spring:hash:{42}:profile
HGETALL demo:spring:hash:{42}:profile
```

Với cấu trúc lớn, dùng lệnh giới hạn/scan thay vì đọc toàn bộ. Nếu dữ liệu dùng serializer nhị phân, CLI không hiển thị như văn bản không có nghĩa Redis làm hỏng byte; phải kiểm tra hợp đồng serializer.

| Hiện tượng | Hướng kiểm tra |
| --- | --- |
| `WRONGTYPE` | Cùng key bị dùng cho nhiều cấu trúc, writer cũ hoặc namespace sai |
| Counter không tăng được | Value/field không phải số thuần hoặc đã vượt miền số |
| Ghi lại cache rồi key không hết hạn | Đường ghi không giữ/đặt TTL theo chính sách |
| Hash còn field cũ | `putAll` merge, không thay trọn object |
| Đọc CLI có key nhưng template trả thiếu | Byte key, database, serializer, endpoint/replica khác |
| Null khi pipeline | Response chưa có tại thời điểm gọi |
| Heap tăng khi đọc dữ liệu | Dùng API lấy toàn bộ, batch quá lớn hoặc deserialize nặng |

Không bắt mọi exception rồi trả collection rỗng. Làm vậy che lỗi hạ tầng, lỗi schema và lỗi chọn cấu trúc thành một kết quả “không có dữ liệu”.

## 18. Thực hành và điều cần kiểm chứng

Trong một môi trường Redis thử nghiệm tương thích phiên bản ứng dụng:

1. Ghi String có TTL, đọc lại và xác nhận key hết hạn theo một vòng chờ có giới hạn.
2. Ghi String có TTL rồi ghi lại không TTL, quan sát chính sách thực tế của đường ghi.
3. Chạy nhiều cập nhật counter đồng thời, so sánh `get → set` với `increment`.
4. Tạo Hash ba field rồi `putAll` hai field để xác nhận field thứ ba vẫn còn.
5. Tăng một Hash field số và thử với field không phải số để hiểu lỗi.
6. Thử List FIFO, Set loại trùng và Sorted Set cập nhật score của member cũ.
7. Đổi nhầm kiểu trên một key riêng của bài thử, quan sát `WRONGTYPE` hoặc hành vi ghi đè.
8. Đọc nhóm key/field có phần tử thiếu, kiểm tra thứ tự và null.
9. Thử script tăng field kèm TTL; kiểm tra cả kết quả số và thời hạn.
10. Kiểm tra cursor được đóng khi kết thúc sớm và workload không tải toàn bộ cấu trúc lớn.

Mock operation view có thể kiểm tra luồng gọi ở lớp nghiệp vụ, nhưng không chứng minh serialization, semantics TTL, kiểu Redis hoặc atomicity thực sự. Những phần đó cần kiểm chứng với Redis và phiên bản driver/framework tương ứng.

## 19. Câu hỏi tự kiểm tra

1. Vì sao `opsForValue()` dùng cho Redis String dù generic value có thể là một object Java?
2. Tại sao khai báo `HashOperations<String,String,Long>` chưa đủ bảo đảm field lưu thành số có thể `HINCRBY`?
3. `putAll` khác thay toàn bộ một Hash như thế nào?
4. `redis.expire(hashKey, ...)` tác động đến key hay từng field?
5. Bound operations có làm nhiều lời gọi thành một transaction không?
6. Vì sao `null` trong pipeline không được luôn coi là cache miss?
7. List pop đơn giản thiếu phần nào nếu muốn xử lý công việc có phục hồi sau crash?
8. Một script tăng đếm kèm TTL có tự tạo giao dịch với database quan hệ không?

Các operation view phát huy giá trị khi cấu trúc Redis được chọn theo phép toán thật, serializer giữ đúng hợp đồng byte và mỗi chuỗi cập nhật có phạm vi nguyên tử rõ ràng. Khi đó API Spring giúp mã Java dễ đọc mà vẫn giữ được semantics dữ liệu, thời hạn và tài nguyên của Redis.