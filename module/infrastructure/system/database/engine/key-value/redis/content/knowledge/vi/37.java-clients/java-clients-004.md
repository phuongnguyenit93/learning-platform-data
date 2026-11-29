# Codec, tuần tự hóa khóa–giá trị và tương thích dữ liệu

## 1. Đối tượng Java kết thúc ở ranh giới byte

Một dịch vụ ghi đối tượng người dùng vào Redis bằng Lettuce. Dịch vụ khác đọc cùng dữ liệu bằng Jedis nhưng nhận được ký tự lạ hoặc lỗi JSON. Redis có thể vẫn đang lưu đúng những byte được gửi; hai ứng dụng chưa thống nhất cách diễn giải chúng.

**Tuần tự hóa** biến dữ liệu của ứng dụng thành một biểu diễn có thể lưu hoặc truyền. **Giải tuần tự hóa** dựng lại dữ liệu từ biểu diễn đó. **Codec** của client thực hiện việc chuyển đổi giữa kiểu ở API và byte trên đường truyền. Trong framework, serializer có thể thực hiện phần việc tương tự ở một lớp cao hơn.

Redis String là một dãy byte, có thể chứa văn bản, JSON hoặc dữ liệu nhị phân. Nó không đồng nghĩa với `java.lang.String` và cũng không tự biết class Java đã được dùng để tạo dữ liệu. Xem [mô hình Redis Strings](https://redis.io/docs/latest/develop/data-types/strings/).

Một hợp đồng dữ liệu đầy đủ phải trả lời:

- Khóa được tạo và mã hóa ra byte như thế nào?
- Value, hash field, member hoặc nội dung message dùng định dạng gì?
- Phiên bản schema được nhận biết ở đâu?
- Giá trị thiếu, `null`, dữ liệu lỗi và phiên bản chưa hỗ trợ được xử lý khác nhau thế nào?
- Reader cũ và reader mới có đọc được dữ liệu của nhau khi triển khai cuốn chiếu không?
- Khi đổi định dạng, TTL, cập nhật đồng thời và đường rollback được giữ ra sao?

## 2. Tách ba lớp: mô hình, định dạng và vận chuyển

```text
Đối tượng nghiệp vụ Java
       ↓ ánh xạ sang schema lưu trữ
DTO/envelope có phiên bản
       ↓ JSON, Protobuf hoặc định dạng đã chọn
byte[]
       ↓ codec/client và giao thức Redis
Redis key + value có kiểu cấu trúc dữ liệu tương ứng
```

Ba lớp này có trách nhiệm khác nhau:

| Lớp | Ví dụ | Trách nhiệm |
| --- | --- | --- |
| Mô hình ứng dụng | `UserAccount` | Quy tắc nghiệp vụ |
| Schema lưu trữ | `ProfileV1` | Hợp đồng field, kiểu và phiên bản |
| Mã hóa | JSON UTF-8 | Biến schema thành byte |
| Codec/serializer | String key, byte[] value | Đưa byte qua client đúng cách |
| Redis data type | String hoặc Hash | Cấu trúc và các phép toán phía Redis |

Không nhất thiết serialize nguyên entity ORM hoặc object graph nội bộ. Một DTO lưu trữ nhỏ, có trường rõ ràng thường dễ tiến hóa hơn: đổi package hoặc thêm một quan hệ trong mô hình Java không cần tự động thay đổi định dạng Redis.

Cũng không nên dùng `toString()` làm hợp đồng dữ liệu. Một chuỗi dùng để debug có thể đổi khi refactor, không có quy tắc escape đầy đủ và thường không có bộ giải mã đối xứng.

## 3. Khóa là dữ liệu phải tương thích lâu dài

### 3.1. Cùng chữ nhìn thấy chưa chắc cùng byte

Ví dụ khóa có hợp đồng:

```text
app:user:v1:{42}:profile
```

Các bên thống nhất:

- Các phần cố định là ASCII, toàn bộ khóa được mã hóa UTF-8.
- `42` là định danh dạng chuỗi thập phân, không tự thêm số 0 ở đầu.
- Phân biệt chữ hoa/chữ thường.
- Không thêm khoảng trắng, dấu nháy JSON hoặc tiền tố nhị phân của serializer.
- `v1` chỉ phiên bản của hợp đồng khóa/dữ liệu được quy ước.

Trong Java, luôn chỉ định charset ở ranh giới byte:

```java
byte[] keyBytes = key.getBytes(java.nio.charset.StandardCharsets.UTF_8);
String keyText = new String(keyBytes, java.nio.charset.StandardCharsets.UTF_8);
```

Không phụ thuộc charset mặc định của máy chạy. Một key được serialize thành JSON String sẽ chứa cả dấu nháy JSON; nó khác với byte UTF-8 của nội dung String đó.

Với Unicode, hai chuỗi hiển thị giống nhau có thể có cách biểu diễn ký tự khác nhau. Nếu cho phép tên tự do làm một phần khóa, phải định nghĩa chuẩn hóa và escape trước khi triển khai; cách đơn giản hơn thường là dùng định danh ổn định có tập ký tự giới hạn.

### 3.2. Hash tag cũng là một phần hợp đồng byte

Redis Cluster quyết định slot từ byte của khóa và quy tắc hash tag. Các khóa:

```text
app:user:v1:{42}:profile
app:user:v2:{42}:profile
```

có thể giữ cùng tag `{42}` để hỗ trợ thao tác nhiều khóa trong cùng slot. Nếu serializer thay đổi cách tạo byte hoặc bọc thêm ký tự không mong muốn, định tuyến và các phép so sánh có thể khác dự kiến. Xem [đặc tả Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

Không đưa dữ liệu người dùng tùy ý vào tag mà không có quy tắc escape/kiểm tra. Một định danh chứa `{`, `}` hoặc dấu phân cách có thể làm cấu trúc khóa mang ý nghĩa khác.

## 4. Codec áp dụng cho nhiều vị trí, không chỉ `SET` và `GET`

Một connection có codec giá trị JSON có thể thuận tiện khi chỉ đọc/ghi một loại object String. Nhưng cùng codec đó còn được dùng ở những vị trí khác trong API.

| Cấu trúc Redis | Thành phần cần định dạng rõ |
| --- | --- |
| String | Key và toàn bộ value |
| Hash | Key, tên field và value của field |
| Set | Key và member |
| Sorted Set | Key, member; score là tham số số theo API |
| Streams | Key, tên field và value của message theo API cụ thể |
| Pub/Sub | Channel/pattern và message |

Ở Lettuce, kiểu `K` của `RedisCodec<K,V>` bao gồm key và các hash field đi qua đường encode/decode key; `V` dùng cho các giá trị byte được lưu/đọc. Những token giao thức, tham số điều khiển và response số không phải đều được giải mã như một object `V`. Hợp đồng được mô tả trong [interface RedisCodec](https://github.com/redis/lettuce/blob/main/src/main/java/io/lettuce/core/codec/RedisCodec.java).

Hệ quả thực tế:

- Nếu member Set được serialize thành JSON object, tính duy nhất dựa trên byte, không dựa trên `equals()` của object Java.
- Hai JSON cùng ý nghĩa nhưng khác thứ tự field hoặc khoảng trắng có thể là hai member khác nhau.
- Không dùng một object JSON cho field số rồi mong `HINCRBY` hoạt động như với chuỗi số thuần.
- Một connection chuyên cho một kiểu DTO không nên tùy tiện dùng để đọc tất cả namespace có định dạng khác nhau.

Nếu cần Redis thao tác nguyên tử trên số lượng, có thể lưu field `quantity` dưới dạng chuỗi số thập phân theo hợp đồng, thay vì một blob JSON toàn bộ đơn hàng. Chọn cấu trúc dữ liệu trước, rồi chọn serializer phù hợp với phép toán cần thực hiện.

## 5. Chọn định dạng value theo cách dữ liệu được dùng

| Định dạng | Lợi ích | Điều cần quản lý |
| --- | --- | --- |
| Văn bản UTF-8 theo hợp đồng | Dễ đọc bằng CLI, ít lớp chuyển đổi | Cần escape, kiểu và quy tắc parse rõ ràng |
| JSON UTF-8 | Dễ trao đổi giữa ngôn ngữ, dễ kiểm tra | Schema, kiểu số, field thiếu và kích thước |
| Protobuf hoặc định dạng có schema | Có công cụ sinh mã, quy tắc tiến hóa rõ | Quản lý schema và quy tắc thay đổi field |
| Java native serialization | Thuận tiện cho một số object Java | Phụ thuộc class, tương thích triển khai và rủi ro giải tuần tự hóa |
| Định dạng nhị phân riêng/Kryo | Có thể phù hợp với một số workload | Khóa chặt cấu hình, type ID, phiên bản và bộ đọc |
| Byte thô | Phù hợp ảnh, vector, nội dung đã mã hóa | Loại nội dung, byte order, kích thước và version |

Không có định dạng luôn nhỏ hơn hoặc nhanh hơn trong mọi trường hợp. Đo với payload, CPU, bộ nhớ cấp phát và nhu cầu đọc thật sự của ứng dụng.

Một blob JSON trong Redis String vẫn là một String đối với Redis. Server không tự truy vấn hay cập nhật từng field bên trong nó chỉ vì client gọi nó là JSON. Nếu cần xử lý field ở phía server, cân nhắc Hash hoặc tính năng JSON tương ứng với môi trường triển khai.

### 5.1. Quy ước JSON phải cụ thể hơn “dùng JSON”

Cần thống nhất những điểm như:

- Định danh lớn được lưu dạng String để tránh mất chính xác ở reader có giới hạn số nguyên khác Java.
- Tiền tệ dùng số nguyên đơn vị nhỏ nhất hoặc biểu diễn thập phân đã thống nhất, không tùy ý đổi sang số thực.
- Thời gian là epoch mili giây hay chuỗi ISO-8601; nếu chuỗi, quy tắc múi giờ phải rõ.
- Field thiếu, field có `null`, chuỗi rỗng và collection rỗng có ý nghĩa gì.
- Enum không được nhận diện xử lý ra sao.
- Có cho phép field mới không, và khi nào bắt buộc tăng phiên bản.

Nếu Java ghi `long` vượt khoảng số nguyên chính xác của một hệ đọc khác, JSON vẫn hợp lệ nhưng dữ liệu nghiệp vụ có thể sai. Tính tương thích cần kiểm tra trên kiểu và ý nghĩa, không chỉ trên việc parser có báo lỗi hay không.

## 6. Lettuce: dùng codec đơn giản và serialize trước khi gửi

Lettuce cho phép chọn codec khi tạo connection. Có thể kết hợp key String UTF-8 với value `byte[]`:

```java
import io.lettuce.core.codec.ByteArrayCodec;
import io.lettuce.core.codec.RedisCodec;
import io.lettuce.core.codec.StringCodec;

RedisCodec<String, byte[]> codec = RedisCodec.of(
    StringCodec.UTF8,
    ByteArrayCodec.INSTANCE
);
```

Khi đó ứng dụng tự tạo byte JSON, protobuf hoặc định dạng khác trước khi gọi Redis. Connection không cần biết class DTO nào sẽ được lưu trong từng namespace.

Đây cũng là cách tách lỗi serialize khỏi quá trình gửi lệnh. Tài liệu Lettuce lưu ý lỗi encode xảy ra tại giai đoạn xử lý lệnh có thể làm trạng thái protocol không còn đồng bộ; việc serialize trước giúp phát hiện lỗi và tách chi phí đó khỏi event loop. Xem [Lettuce: Codecs và xử lý lỗi encoding](https://redis.github.io/lettuce/integration-extension/).

Điều này không có nghĩa mọi decode nên chạy tự do trên event loop. Nếu dữ liệu lớn hoặc xử lý JSON nặng, đọc byte rồi giải mã ở lớp ứng dụng với giới hạn tài nguyên phù hợp. API async không tự khiến việc parse JSON tốn CPU trở thành rẻ hơn.

### 6.1. Khi tự viết codec

Interface có bốn phương thức:

```java
K decodeKey(java.nio.ByteBuffer bytes);
V decodeValue(java.nio.ByteBuffer bytes);
java.nio.ByteBuffer encodeKey(K key);
java.nio.ByteBuffer encodeValue(V value);
```

Codec được dùng bởi nhiều luồng nên không được giữ một buffer mutable dùng chung cho mọi lời gọi. Không trả `null` thay cho buffer encode, không giữ lại vùng nhớ đầu vào để đọc sau khi vòng xử lý đã đi tiếp và không dùng một bộ serialize có trạng thái mà không bảo vệ đúng phạm vi.

Với `ByteBuffer`, không giả định luôn có backing array hoặc dữ liệu bắt đầu từ vị trí 0. Khi cần sở hữu một bản sao:

```java
static byte[] copyRemaining(java.nio.ByteBuffer source) {
    java.nio.ByteBuffer view = source.duplicate();
    byte[] result = new byte[view.remaining()];
    view.get(result);
    return result;
}
```

Cách này đọc vùng `position..limit`, làm việc với direct buffer và không thay đổi position của `source`. Một codec trả dữ liệu sai hoặc nuốt lỗi rồi trả chuỗi rỗng có thể làm mất thông tin mà không còn dấu vết lỗi.

## 7. Ví dụ JSON DTO có hợp đồng rõ ràng

Ví dụ dùng Java 17 và API Jackson 2.x có hỗ trợ record. Nếu dự án dùng Jackson thế hệ khác, cần điều chỉnh dependency/API theo bộ phiên bản của dự án; không trộn package giữa các thế hệ.

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.ObjectReader;
import com.fasterxml.jackson.databind.ObjectWriter;

import java.io.IOException;
import java.util.Objects;
import java.util.Optional;

public final class ProfileWire {
    private static final int MAX_BYTES = 64 * 1024;
    private static final ObjectMapper MAPPER = new ObjectMapper();
    private static final ObjectWriter WRITER = MAPPER.writerFor(ProfileV1.class);
    private static final ObjectReader READER = MAPPER.readerFor(ProfileV1.class);

    private ProfileWire() {}

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record ProfileV1(
        int schemaVersion,
        String userId,
        String displayName,
        String revision
    ) {
        public ProfileV1 {
            if (schemaVersion != 1) {
                throw new IllegalArgumentException("Unsupported profile version");
            }
            Objects.requireNonNull(userId, "userId");
            Objects.requireNonNull(displayName, "displayName");
            Objects.requireNonNull(revision, "revision");
        }
    }

    public static String key(String userId) {
        if (userId == null || !userId.matches("[0-9]+")) {
            throw new IllegalArgumentException("Numeric userId required in this demo");
        }
        return "app:user:v1:{" + userId + "}:profile";
    }

    public static byte[] encode(ProfileV1 profile) throws IOException {
        Objects.requireNonNull(profile, "profile");
        byte[] bytes = WRITER.writeValueAsBytes(profile);
        checkSize(bytes);
        return bytes;
    }

    public static Optional<ProfileV1> decode(byte[] bytes) throws IOException {
        if (bytes == null) {
            return Optional.empty(); // Redis nil / thiếu khóa ở đường gọi GET.
        }
        checkSize(bytes);
        ProfileV1 profile = READER.readValue(bytes);
        if (profile == null) {
            throw new IOException("JSON null is not a profile");
        }
        return Optional.of(profile);
    }

    private static void checkSize(byte[] bytes) throws IOException {
        if (bytes.length == 0 || bytes.length > MAX_BYTES) {
            throw new IOException("Invalid profile payload size");
        }
    }
}
```

Một payload minh họa:

```json
{
  "schemaVersion": 1,
  "userId": "42",
  "displayName": "Nguyễn An",
  "revision": "17"
}
```

Điểm cần hiểu trong ví dụ:

- `null` do `GET` không thấy khóa khác JSON literal `null`; trường hợp thứ hai bị từ chối.
- Field lạ được bỏ qua để hỗ trợ những bổ sung đã được đánh giá là tương thích, nhưng version chưa hỗ trợ vẫn bị từ chối.
- Field bắt buộc có kiểm tra thay vì âm thầm tạo đối tượng thiếu dữ liệu.
- Giới hạn byte được kiểm tra trước parse; trong sản phẩm còn cần giới hạn độ sâu, độ dài field và các ràng buộc nghiệp vụ phù hợp.
- Object mapper được cấu hình trước khi dùng. Không đổi cấu hình mapper chia sẻ theo từng request.

Jackson 2 cho phép dùng mapper đồng thời khi đã hoàn tất cấu hình trước lần đọc/ghi đầu; `ObjectReader` và `ObjectWriter` giúp giữ cấu hình theo phạm vi rõ ràng. Xem [tài liệu ObjectMapper](https://fasterxml.github.io/jackson-databind/javadoc/2.14/com/fasterxml/jackson/databind/ObjectMapper.html).

Ở đường cache, còn cần đối chiếu `userId` của payload với định danh yêu cầu, kiểm tra revision nếu có cập nhật đồng thời và xác định dữ liệu có quá cũ hay không. Parse thành công mới chỉ chứng minh định dạng đọc được.

## 8. Lettuce ghi, Jedis đọc cùng hợp đồng byte

Đoạn sau minh họa tương thích giữa hai thư viện với Redis standalone. Cần các dependency Lettuce, Jedis có `RedisClient` mới từ 7.2 trở lên và helper `ProfileWire` ở trên. Đây là ví dụ kiểm tra định dạng, không phải cấu hình triển khai đầy đủ.

```java
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.codec.ByteArrayCodec;
import io.lettuce.core.codec.RedisCodec;
import io.lettuce.core.codec.StringCodec;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;

String uri = System.getenv("REDIS_URI");
if (uri == null || uri.isBlank()) {
    throw new IllegalStateException("REDIS_URI is required");
}

String key = ProfileWire.key("42");
byte[] payload = ProfileWire.encode(
    new ProfileWire.ProfileV1(1, "42", "Nguyễn An", "17")
);

io.lettuce.core.RedisClient lettuce = io.lettuce.core.RedisClient.create(uri);
try (
    StatefulRedisConnection<String, byte[]> connection = lettuce.connect(
        RedisCodec.of(StringCodec.UTF8, ByteArrayCodec.INSTANCE)
    );
    redis.clients.jedis.RedisClient jedis =
        redis.clients.jedis.RedisClient.create(uri)
) {
    connection.sync().set(key, payload, SetArgs.Builder.ex(60));

    byte[] fromJedis = jedis.get(key.getBytes(StandardCharsets.UTF_8));
    if (!Arrays.equals(payload, fromJedis)) {
        throw new IllegalStateException("Wire bytes differ");
    }

    ProfileWire.ProfileV1 restored = ProfileWire.decode(fromJedis)
        .orElseThrow(() -> new IllegalStateException("Profile missing"));
    System.out.println(restored.displayName());
} finally {
    lettuce.shutdown();
}
```

Đặt đoạn lệnh trong một phương thức có xử lý/khai báo exception phù hợp. Hai client có lớp cùng tên nên ví dụ dùng tên package đầy đủ để tránh nhầm import. URI có thể chứa thông tin xác thực; không in nó vào log.

Tương thích ở đây đến từ cùng key UTF-8 và cùng payload byte, không đến từ việc hai thư viện chia sẻ một class Java nào. Các API byte[] của Jedis có thể đọc/ghi value nhị phân mà không cần chuyển qua String; xem [StringBinaryCommands](https://javadoc.io/static/redis.clients/jedis/8.0.1/redis/clients/jedis/commands/StringBinaryCommands.html).

Nếu dùng String API để đọc một payload nhị phân không phải UTF-8 rồi biến String đó trở lại byte, dữ liệu có thể bị thay đổi. Với dữ liệu opaque, giữ nguyên byte[] cho tới lớp giải mã đúng định dạng.

## 9. Cấu hình serializer trong Spring phải theo từng thành phần

Trong Spring Data Redis, các serializer của key, value, hash key và hash value là các cấu hình khác nhau. Khai báo generic `RedisTemplate<String, ProfileV1>` không tự bảo đảm khóa sẽ được mã hóa UTF-8 hoặc value sẽ là JSON theo schema của ứng dụng.

Cần kiểm tra bốn vị trí:

```text
keySerializer       → tên khóa Redis
valueSerializer     → value thông thường
hashKeySerializer   → tên field Hash
hashValueSerializer → value trong Hash
```

`StringRedisTemplate` và một `RedisTemplate` tổng quát có thể dùng định dạng khác nhau nếu được cấu hình khác nhau. Tương tự, cache abstraction có thể có cấu hình serializer riêng; đổi serializer của một template không tự di chuyển dữ liệu đã tồn tại hoặc đổi mọi cache manager.

Spring Data Redis mô tả các lựa chọn serializer và lưu ý rủi ro Java native deserialization tại [Working with Objects through RedisTemplate](https://docs.spring.io/spring-data/redis/reference/redis/template.html).

Với dữ liệu có thể bị tác động bởi nguồn không đáng tin, không dùng việc giải tuần tự hóa object tùy ý như một bộ đọc chung. Hạn chế kiểu được phép dựng, dùng schema rõ ràng và tránh bật polymorphic/default typing rộng chỉ để parser “đọc được mọi class”. Chọn JSON không tự động tạo ranh giới tin cậy nếu cấu hình vẫn cho payload chỉ định class tùy ý.

## 10. Tương thích tiến hóa dữ liệu có hai chiều

Đặt `W1`, `W2` là writer phiên bản 1 và 2; `R1`, `R2` là reader tương ứng.

| Kết hợp | Câu hỏi |
| --- | --- |
| `W1 → R1` | Định dạng cũ có còn đọc đúng không? |
| `W1 → R2` | Reader mới có đọc dữ liệu cũ không? |
| `W2 → R1` | Reader cũ trong giai đoạn rollout có đọc dữ liệu mới không? |
| `W2 → R2` | Định dạng mới có đúng ý nghĩa không? |

Khả năng reader mới đọc dữ liệu cũ thường được gọi là tương thích ngược. Khả năng reader cũ đọc dữ liệu mới thường được gọi là tương thích tiến. Khi triển khai cuốn chiếu, có thể cần cả hai trong một khoảng thời gian.

### 10.1. Thay đổi dễ tương thích hơn

- Thêm field tùy chọn với giá trị mặc định có ý nghĩa đã thống nhất.
- Giữ tên và kiểu của field cũ trong giai đoạn cùng tồn tại.
- Bỏ qua field mới chỉ khi việc bỏ qua không thay đổi quy tắc nghiệp vụ bắt buộc.
- Giữ cách biểu diễn ID, số tiền và timestamp.

### 10.2. Thay đổi thường cần kế hoạch riêng

| Thay đổi | Rủi ro |
| --- | --- |
| Đổi `userId` từ String sang số | Mất chính xác hoặc parser cũ từ chối |
| Đổi giây thành mili giây nhưng giữ tên field | Parse thành công nhưng sai thời gian |
| Đổi enum hoặc ý nghĩa enum cũ | Reader nhận sai trạng thái |
| Xóa/đổi tên field bắt buộc | Đối tượng thiếu dữ liệu hoặc fallback sai |
| Đổi blob String sang Hash trên cùng key | Lệnh cũ gặp `WRONGTYPE` hoặc ghi đè cấu trúc |
| Đổi Java class/package trong native serialization | Reader không dựng lại được object |
| Đổi codec nén/mã hóa mà không có dấu định dạng | Reader cũ diễn giải nhầm byte |

“Parser không lỗi” không đủ cho tương thích. Một field thời gian đổi đơn vị là ví dụ điển hình của lỗi ngữ nghĩa mà parser không phát hiện.

## 11. Chọn vị trí version để reader phân biệt được định dạng

Có thể dùng version trong key, trong envelope hoặc header nhị phân. Mỗi lựa chọn có vai trò khác nhau:

| Vị trí | Ưu điểm | Chi phí cần quản lý |
| --- | --- | --- |
| Key có `v1`, `v2` | Tách namespace, rollout/rollback rõ | Có thể phải giữ hai bản và đồng bộ cập nhật |
| JSON có `schemaVersion` | Reader đọc metadata cùng payload | Cần parse/dispatch có giới hạn trước khi dựng DTO |
| Header có magic/version/flags | Nhận dạng nhị phân/nén rõ ràng | Phải định nghĩa cấu trúc header và bộ đọc |

Không cần tăng version cho mọi thay đổi triển khai Java. Version nên biểu thị thay đổi của hợp đồng dữ liệu mà các bên cần phân biệt.

Cũng không nên suy định dạng bằng những mẹo như “byte đầu là `{` thì là JSON, còn lại thử deserialize Java”. Một định dạng không nhận diện được phải có đường lỗi rõ; thử nhiều bộ giải mã tùy ý có thể che lỗi dữ liệu và mở rộng bề mặt giải tuần tự hóa ngoài dự kiến.

## 12. Di chuyển định dạng mà không làm mất cập nhật hoặc TTL

### 12.1. Một kế hoạch triển khai cuốn chiếu

Ví dụ chuyển profile từ schema 1 sang schema 2:

1. Bổ sung reader có thể nhận diện và đọc những định dạng cần hỗ trợ.
2. Triển khai reader mới trước khi cho writer phát định dạng mới.
3. Chọn thời điểm chuyển writer hoặc tách key `v2` theo kế hoạch.
4. Quan sát decode error, cache miss, tỷ lệ fallback và độ mới dữ liệu.
5. Duy trì đường rollback tương thích trong cửa sổ cần thiết.
6. Chỉ loại reader/key cũ sau khi writer cũ đã dừng và dữ liệu cũ hết cửa sổ sử dụng.

Nếu không thể làm reader cũ đọc schema mới, namespace riêng thường rõ hơn việc thay byte trên cùng key rồi hy vọng các node cũ chưa đọc tới.

### 12.2. Migration theo lần đọc

Một mẫu read-through có thể là:

```text
đọc key v2
  ├── có và hợp lệ → dùng v2
  └── không có → đọc v1
                 → chuyển đổi bằng mapper v1→v2
                 → ghi v2 có điều kiện
                 → trả dữ liệu theo chính sách độ mới
```

Cần giải quyết các đua sau:

- Writer cập nhật v1 sau khi migrator đã đọc v1 nhưng trước khi ghi v2.
- Key v2 đã chứa một revision mới hơn.
- Writer cũ tiếp tục ghi v1 sau khi v2 đã được tạo.
- Đọc dữ liệu từ replica chậm rồi ghi đè một bản mới hơn trên primary.

`SET NX` bảo vệ việc không ghi đè key v2 đã tồn tại, nhưng không tự đồng bộ mọi cập nhật tương lai từ v1. Cần revision/CAS, một nguồn dữ liệu authoritative hoặc quy tắc dual-write/bàn giao rõ ràng. Dual-write cũng cần xử lý lỗi một phía; hai lệnh ghi độc lập không tự trở thành một giao dịch.

### 12.3. Giữ ý nghĩa TTL

Một lần `SET` ghi lại value có thể xóa TTL hiện tại nếu không dùng tùy chọn thích hợp. `KEEPTTL` giữ hạn sống của **key đích đã có**, không tự sao chép TTL của key nguồn sang một key v2 khác. Các quy tắc có trong [lệnh SET](https://redis.io/docs/latest/commands/set/).

Khi sao chép từ v1 sang v2:

- Xác định muốn giữ deadline cũ hay cấp thời gian cache mới theo hợp đồng.
- Với quy tắc giữ deadline, không cấp lại toàn bộ TTL ban đầu sau mỗi lần migration.
- Xử lý riêng `PTTL = -2` là key không tồn tại và `PTTL = -1` là key không có TTL.
- Không dùng `PX 0` cho key sắp hết hạn; có thể bỏ qua migration hoặc xử lý theo quy tắc đã định.
- Đọc value, kiểm tra revision/byte kỳ vọng và ghi có điều kiện cần một phạm vi nguyên tử phù hợp khi có cập nhật đồng thời.

Trong Cluster, giữ các key cần thao tác nguyên tử cùng hash tag. Tuy vậy, một script sao chép an toàn tại thời điểm chạy vẫn không thay thế kế hoạch xử lý writer cũ còn cập nhật sau đó.

## 13. Phân biệt thiếu dữ liệu, dữ liệu lỗi và lỗi hạ tầng

| Kết quả đọc | Ý nghĩa | Cách xử lý cần cân nhắc |
| --- | --- | --- |
| Redis trả nil | Không có key tại thời điểm đọc | Cache miss hoặc trạng thái thiếu theo hợp đồng |
| Byte tồn tại nhưng không parse được | Sai/hỏng định dạng | Ghi metric, phân loại, tái tạo hoặc cách ly theo loại dữ liệu |
| Schema version chưa hỗ trợ | Reader chưa tương thích | Không dựng object bằng đoán kiểu |
| Parse được nhưng sai field nghiệp vụ | Vi phạm hợp đồng nội dung | Từ chối dùng, đối soát nguồn authoritative |
| `WRONGTYPE` | Key có cấu trúc Redis khác lệnh yêu cầu | Kiểm tra namespace và đường ghi |
| Timeout/kết nối lỗi | Không có kết quả đọc đáng tin | Chính sách lỗi hạ tầng, không tự coi là nil |

Không `catch (Exception)` rồi trả `null` cho tất cả. Làm vậy sẽ biến lỗi triển khai schema thành cache miss và có thể tạo tải lớn xuống database.

Với cache có thể tái tạo, ứng dụng có thể coi một payload không tương thích là miss theo chính sách đã thống nhất, nhưng vẫn cần metric và đường rebuild có giới hạn. Với thông điệp Streams hoặc dữ liệu cần lưu giữ, không tự xóa/ACK chỉ vì consumer hiện tại chưa giải mã được; cần đường xử lý lỗi có giữ trách nhiệm.

Khi dọn một cache entry lỗi trong môi trường có writer đồng thời, tránh xóa luôn bản tốt vừa được ghi thay thế. Có thể kiểm tra byte/revision vẫn khớp trước khi xóa. Không dựa vào một lần đọc cũ rồi `DEL` vô điều kiện nếu điều đó làm mất cập nhật mới.

Log cần có key mẫu đã che thông tin nhạy cảm, version, độ dài và loại lỗi. Không ghi toàn bộ payload, token hoặc dữ liệu cá nhân chỉ để biết parser thất bại ở đâu.

## 14. Nén và mã hóa làm thay đổi hợp đồng lưu trữ

Nén có thể giảm RAM/băng thông cho payload đủ lớn nhưng tăng CPU và allocation. Payload nhỏ có thể tăng kích thước vì header. Cần đo cả latency đuôi và chi phí giải nén, không chỉ tỷ lệ giảm byte.

Nếu dùng nén hoặc mã hóa, reader cần nhận biết đúng:

```text
dấu định dạng | phiên bản | cờ nén/mã hóa | metadata cần thiết | payload
```

Không nhất thiết dùng đúng cấu trúc trên, nhưng phải có cách phân biệt được phiên bản, thuật toán/cấu hình và giới hạn. Thứ tự các bước nén/mã hóa là một phần hợp đồng. Giới hạn kích thước sau giải nén cũng cần thiết; một chuỗi nén nhỏ có thể tạo dữ liệu rất lớn.

Value đã nén hoặc mã hóa không còn là chuỗi số để `INCR` hay `HINCRBY` thao tác. Những chỉ mục/tính năng cần hiểu nội dung server-side cũng không tự đọc được dữ liệu opaque đó. Cần quyết định field nào giữ dạng có thể thao tác và field nào là blob.

Không biến byte nén hoặc ciphertext thành String bằng charset UTF-8. Nếu một kênh bắt buộc truyền văn bản, dùng encoding nhị phân sang text đã quy định và tính thêm chi phí kích thước. Tránh encode Base64 hai lần qua nhiều tầng serializer.

## 15. Kiểm chứng tương thích bằng fixture và ma trận reader–writer

Chỉ kiểm tra `decode(encode(x)) == x` trên cùng một phiên bản là chưa đủ. Hai hàm có thể cùng thay đổi theo một cách khiến dữ liệu cũ không đọc được mà bài kiểm tra vòng tròn vẫn PASS.

Một tập kiểm chứng có ích:

| Nhóm | Ví dụ |
| --- | --- |
| Fixture lịch sử | Byte do writer cũ tạo, reader mới phải đọc đúng |
| Reader cũ | Payload mới trong giai đoạn rollout có được đọc đúng hoặc từ chối rõ? |
| Tương thích client | Lettuce ghi/Jedis đọc và chiều ngược lại |
| Khóa | Cùng logical key phải tạo cùng byte và slot kỳ vọng |
| Unicode | Tiếng Việt, ký tự bổ sung, normalization nếu có quy định |
| Biên dữ liệu | Null, rỗng, field thiếu, field lạ, enum lạ, ID lớn |
| Lỗi định dạng | JSON bị cắt, byte sai UTF-8, version lạ, dữ liệu quá lớn |
| TTL/migration | Không reset thời hạn ngoài ý muốn, không ghi đè revision mới |
| Buffer | ByteBuffer có offset, limit khác capacity và direct buffer |

Với JSON, không đòi byte giống tuyệt đối nếu hợp đồng không cần thứ tự field/khoảng trắng. Nhưng với key, member Set, chữ ký hoặc mã băm trên payload, biểu diễn chuẩn hóa có thể là bắt buộc; khi đó phải có quy tắc canonicalization cụ thể.

Đo thêm thời gian serialize/deserialize, kích thước byte và allocation cho payload đại diện. Một codec chạy đúng chức năng nhưng parse dữ liệu lớn trên event loop vẫn có thể làm mọi request chậm.

## 16. Câu hỏi tự kiểm tra

1. Vì sao Redis String không đồng nghĩa với Java String?
2. Hai ứng dụng dùng cùng tên key nhìn thấy trong log nhưng vẫn đọc khác nhau có thể sai ở lớp nào?
3. Generic `RedisTemplate<String, Profile>` có tự quyết định định dạng byte không?
4. Tại sao một codec JSON cho toàn bộ object chưa chắc phù hợp với `HINCRBY` hoặc member Set?
5. Vì sao serialize trước khi gửi byte[] có lợi khi dùng Lettuce?
6. `W1 → R2` và `W2 → R1` kiểm tra hai chiều tương thích nào?
7. Vì sao migration sang key v2 phải xử lý riêng TTL và writer v1 còn đang chạy?
8. Một payload parse được nhưng đổi đơn vị timestamp có được coi là tương thích không?

Một hợp đồng khóa–giá trị tốt tồn tại độc lập với tên thư viện Java. Khi key, schema, byte encoding, version và hành vi lỗi được định nghĩa rõ, ứng dụng có thể nâng phiên bản, đổi client và triển khai cuốn chiếu mà không phải đoán dữ liệu trong Redis đang có ý nghĩa gì.