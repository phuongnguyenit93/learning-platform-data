# Lựa chọn biểu diễn UUID trong dữ liệu và giao tiếp

## 1. UUID có thể được biểu diễn theo nhiều cách

UUID là định danh 128 bit. Trong Java, kiểu chuẩn `java.util.UUID` biểu diễn định danh đó dưới dạng hai giá trị long 64 bit. Khi lưu trữ hoặc truyền qua hệ thống, cùng một UUID có thể được mã hóa thành nhiều dạng:

- Chuỗi chuẩn có dấu gạch nối, ví dụ `550e8400-e29b-41d4-a716-446655440000`.
- Mảng 16 byte theo thứ tự byte đã quy ước.
- Kiểu UUID native của cơ sở dữ liệu.
- Chuỗi Base64/Base64 URL-safe được định nghĩa bởi một giao thức riêng.

Các dạng này có thể mang cùng 128 bit nhưng không thể tự động thay thế cho nhau nếu hai phía không thống nhất format, byte order, cách viết và quy tắc parse.

Bài này tập trung vào việc chọn biểu diễn phù hợp cho dữ liệu và giao tiếp trong Java hiện đại. UUID và `java.util.UUID` có từ Java 5 và vẫn là API chuẩn đang được sử dụng.

## 2. Chuỗi UUID chuẩn có dạng 8-4-4-4-12

Dạng văn bản thông dụng biểu diễn 128 bit bằng 32 chữ số hexadecimal, chia thành năm nhóm:

```text
xxxxxxxx-xxxx-Mxxx-Nxxx-xxxxxxxxxxxx
```

- Mỗi chữ số hex biểu diễn 4 bit.
- Tổng cộng có 32 chữ số hex, tương ứng 128 bit.
- Dấu gạch nối phân tách nhóm, không mang thêm dữ liệu.
- Chữ hex có thể được viết hoa hoặc viết thường; hệ thống thường chuẩn hóa đầu ra thành chữ thường.

Ví dụ:

```text
550e8400-e29b-41d4-a716-446655440000
```

Chuỗi canonical dài 36 ký tự ASCII, dễ đọc, dễ log, dễ copy và phù hợp với JSON, REST API, cấu hình hoặc URL path. Chi phí của dạng này là độ dài lớn hơn 16 byte nhị phân và cần parse/format khi chuyển đổi.

## 3. Tạo UUID và lấy dạng chuỗi trong Java

`UUID.toString()` trả về biểu diễn văn bản chuẩn của UUID. `UUID.fromString(String)` tạo lại UUID từ biểu diễn văn bản:

```java
import java.util.UUID;

public class UuidTextExample {
    public static void main(String[] args) {
        UUID id = UUID.randomUUID();

        String text = id.toString();
        UUID parsed = UUID.fromString(text);

        System.out.println(text);
        System.out.println(id.equals(parsed)); // true
    }
}
```

`UUID.randomUUID()` tạo UUID phiên bản 4. Dùng `toString()` khi cần đưa định danh ra log, JSON hoặc API nhận chuỗi.

Đối với dữ liệu từ bên ngoài, đừng coi một chuỗi bất kỳ là UUID hợp lệ chỉ vì có thể truyền vào parser. Hãy xác định format mà giao thức chấp nhận và validate theo đúng hợp đồng đó.

## 4. Kiểm tra định dạng canonical trước khi parse

Một hệ thống có thể yêu cầu đúng 36 ký tự theo nhóm 8-4-4-4-12. Có thể kiểm tra hình dạng chuỗi bằng regex rồi mới gọi `UUID.fromString`:

```java
import java.util.UUID;
import java.util.regex.Pattern;

public final class UuidParser {
    private static final Pattern CANONICAL = Pattern.compile(
            "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-"
          + "[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
          + "[0-9a-fA-F]{12}");

    public static UUID parseCanonical(String value) {
        if (value == null || !CANONICAL.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid UUID format");
        }

        return UUID.fromString(value);
    }
}
```

Regex này xác nhận nhóm ký tự và dấu gạch nối. Nó không bắt buộc version hoặc variant cụ thể; điều đó là chủ ý nếu hệ thống chấp nhận nhiều loại UUID hợp lệ.

Nếu giao thức yêu cầu chữ thường, có thể kiểm tra thêm hoặc chuẩn hóa đầu vào. Nếu giao thức chỉ yêu cầu dạng canonical không phân biệt hoa thường, regex trên cho phép cả hai dạng.

## 5. Định dạng canonical không đồng nghĩa với version hợp lệ theo nghiệp vụ

Một chuỗi có đúng hình dạng 8-4-4-4-12 chưa chắc thuộc version mà ứng dụng cho phép. Hai nhóm bit chứa version và variant có ý nghĩa riêng.

`UUID.version()` trả về version; `UUID.variant()` trả về biến thể layout. Ví dụ, nếu một trường chỉ chấp nhận UUID v4:

```java
static UUID parseV4(String text) {
    UUID id = UuidParser.parseCanonical(text);

    if (id.version() != 4 || id.variant() != 2) {
        throw new IllegalArgumentException("Expected an IETF UUID v4");
    }

    return id;
}
```

Số variant 2 tương ứng layout UUID theo RFC của IETF. Chỉ áp dụng kiểm tra version nếu schema nghiệp vụ thật sự quy định như vậy. Không nên từ chối UUID v7 hoặc version khác chỉ vì một ví dụ cũ dùng v4.

## 6. Lưu UUID dưới dạng chuỗi

Dạng chuỗi canonical thuận tiện khi cần quan sát dữ liệu trực tiếp:

```java
UUID id = UUID.randomUUID();

String databaseValue = id.toString();
String messageValue = id.toString();
```

Ưu điểm:

- Con người đọc và đối chiếu được.
- Dễ copy giữa log, API, file cấu hình và công cụ quản trị.
- Dễ kiểm tra thủ công khi xử lý sự cố.
- Không cần thống nhất byte order riêng giữa các ngôn ngữ.

Nhược điểm:

- Tốn 36 byte nếu lưu bằng ASCII/UTF-8, chưa tính overhead của kiểu cột và index.
- Parse/format tốn thêm CPU.
- Cần quy ước hoa/thường, collation và validation thống nhất.
- Index chuỗi có thể lớn hơn index UUID native hoặc binary.

Với hệ thống ưu tiên khả năng đọc và tính tương thích, chuỗi canonical thường là lựa chọn thực tế.

## 7. Lưu UUID bằng kiểu UUID native của database

Một số hệ quản trị cơ sở dữ liệu có kiểu UUID riêng. Ví dụ PostgreSQL có kiểu `uuid`, lưu định danh 128 bit và hiển thị theo dạng canonical.

```sql
CREATE TABLE orders (
    id uuid PRIMARY KEY,
    customer_id uuid NOT NULL,
    created_at timestamptz NOT NULL
);
```

Ưu điểm:

- Schema thể hiện đúng ý nghĩa UUID.
- Database có thể kiểm tra và xử lý UUID theo kiểu dữ liệu chuyên biệt.
- Tránh phải lưu 36 ký tự văn bản trong mỗi hàng.
- Có thể dùng toán tử, index và hàm UUID do database cung cấp.

Cần kiểm tra khả năng hỗ trợ của database, driver JDBC, ORM và công cụ migration. Kiểu native của một database không tự động tương thích với kiểu native của database khác.

Khi di chuyển dữ liệu giữa các hệ quản trị, dùng chuỗi canonical hoặc quy ước 16 byte được tài liệu hóa làm định dạng trung gian có thể giúp giảm nhầm lẫn.

## 8. Lưu UUID bằng BINARY(16) hoặc VARBINARY(16)

Nếu database không có kiểu UUID native, có thể lưu đúng 16 byte:

```sql
CREATE TABLE events (
    id BINARY(16) PRIMARY KEY,
    event_type VARCHAR(80) NOT NULL
);
```

Tên kiểu cột cụ thể tùy database. Với kiểu nhị phân độ dài cố định, cần bảo đảm mọi giá trị luôn đủ 16 byte. Nếu dùng kiểu nhị phân độ dài thay đổi, cần constraint hoặc validation để từ chối độ dài khác 16.

Ưu điểm:

- Dữ liệu gọn hơn dạng chuỗi 36 ký tự.
- Không chịu ảnh hưởng của collation chữ hoa/thường.
- Phù hợp với hệ thống có lưu lượng lớn hoặc index lớn.
- Dễ ánh xạ sang giao thức nhị phân.

Nhược điểm:

- Không đọc trực tiếp được trong công cụ SQL.
- Hai phía phải thống nhất thứ tự byte.
- Debug cần chuyển đổi sang chuỗi canonical.
- Một số database/driver có quy tắc UUID byte order riêng.

Không lưu UUID thành 16 byte nếu chưa định nghĩa rõ thứ tự byte trong schema và tài liệu tích hợp.

## 9. Chuyển UUID sang 16 byte với ByteBuffer

Java UUID cung cấp hai phần 64 bit qua `getMostSignificantBits()` và `getLeastSignificantBits()`. Có thể ghi hai long theo thứ tự big-endian để tạo mảng 16 byte:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.UUID;

public final class UuidBytes {
    public static byte[] toBytes(UUID id) {
        return ByteBuffer.allocate(16)
                .order(ByteOrder.BIG_ENDIAN)
                .putLong(id.getMostSignificantBits())
                .putLong(id.getLeastSignificantBits())
                .array();
    }
}
```

`ByteBuffer` mặc định đã dùng big-endian, nhưng chỉ định `ByteOrder.BIG_ENDIAN` tường minh giúp hợp đồng dễ đọc và tránh phụ thuộc vào mặc định bị hiểu nhầm.

Thứ tự này ghi 64 bit cao trước, sau đó 64 bit thấp. Nó phù hợp với thứ tự byte của biểu diễn UUID theo octet được quy định trong RFC, miễn là hệ thống khác cũng dùng cùng quy ước.

## 10. Chuyển 16 byte trở lại UUID

Để đọc lại, cần yêu cầu đầu vào có đúng 16 byte và dùng cùng thứ tự big-endian:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.UUID;

public final class UuidBytes {
    public static UUID fromBytes(byte[] bytes) {
        if (bytes == null || bytes.length != 16) {
            throw new IllegalArgumentException("UUID requires 16 bytes");
        }

        ByteBuffer buffer = ByteBuffer.wrap(bytes)
                .order(ByteOrder.BIG_ENDIAN);

        long most = buffer.getLong();
        long least = buffer.getLong();

        return new UUID(most, least);
    }
}
```

Constructor `new UUID(long, long)` nhận hai phần bit cao/thấp. Không đảo thứ tự hai long và không đổi endian giữa lúc encode và decode.

Nên kiểm thử round-trip:

```java
UUID original = UUID.randomUUID();

byte[] bytes = UuidBytes.toBytes(original);
UUID decoded = UuidBytes.fromBytes(bytes);

if (!original.equals(decoded)) {
    throw new AssertionError("UUID round-trip failed");
}
```

Round-trip trong cùng một codebase chưa đủ chứng minh tương thích liên hệ thống. Cần thêm test vector cố định được chia sẻ với implementation ở ngôn ngữ hoặc database khác.

## 11. Byte order là một phần của hợp đồng dữ liệu

Một UUID có 128 bit, nhưng các hệ thống có thể diễn giải thứ tự byte khác nhau khi lưu dạng nhị phân. Ví dụ, một thư viện có thể ghi 16 byte theo thứ tự network/big-endian, trong khi một hàm database có thể đổi vị trí một số trường để tối ưu index.

Hợp đồng nhị phân cần ghi rõ:

1. Byte 0 đến 7 biểu diễn 64 bit cao hay thấp.
2. Byte 8 đến 15 biểu diễn phần còn lại.
3. Thứ tự byte bên trong mỗi long.
4. Có hoán đổi các trường UUID hay không.
5. Có thêm prefix, version byte hoặc padding hay không.

Không được chỉ ghi "UUID được lưu bằng 16 byte". Mô tả đó chưa đủ để hai implementation độc lập trao đổi dữ liệu chính xác.

## 12. Cẩn thận với quy tắc hoán đổi byte riêng của database

Một số database hoặc hàm tiện ích có tùy chọn hoán đổi các trường trong UUID để cải thiện locality của index với một số version UUID cũ. Khi bật tùy chọn đó, 16 byte trong database không còn là chuỗi octet canonical theo thứ tự thông thường.

Nếu một hệ thống ghi bằng chế độ swap nhưng hệ thống khác đọc như byte order chuẩn, UUID sẽ bị biến đổi thành định danh khác.

Quy tắc:

- Chọn một quy ước byte order cho toàn bộ hệ thống.
- Nếu database yêu cầu swap, ghi rõ chế độ swap trong schema và adapter.
- Khi export/import, chuyển đổi đúng chiều.
- Không áp dụng swap tùy tiện cho UUID v7; layout v7 đã đặt timestamp ở phần đầu để hỗ trợ sắp xếp theo thời gian.

Khi cần tương thích nhiều nền tảng, thứ tự octet canonical theo RFC thường dễ trao đổi hơn quy ước riêng của một database.

## 13. Biểu diễn UUID trong JSON và REST API

JSON không có kiểu UUID riêng. Cách tương thích rộng nhất là gửi UUID dưới dạng chuỗi canonical:

```json
{
  "orderId": "550e8400-e29b-41d4-a716-446655440000",
  "customerId": "7d444840-9dc0-11d1-b245-5ffdce74fad2"
}
```

Phía Java có thể parse thành `UUID` sau validation. Khi trả response, dùng `toString()` hoặc serializer đã được cấu hình thống nhất.

Không gửi 128 bit UUID dưới dạng một JSON number. Nhiều runtime JavaScript biểu diễn number bằng IEEE-754 double và không thể giữ chính xác mọi số nguyên 128 bit. Dạng chuỗi tránh mất bit và không phụ thuộc độ chính xác số của client.

Tên field, nullability, casing và quy tắc version cần được ghi trong API schema.

## 14. UUID trong URL và header

UUID dạng canonical có thể dùng trong path hoặc query parameter:

```text
GET /api/orders/550e8400-e29b-41d4-a716-446655440000
```

Ưu điểm là dễ đọc, dễ copy và không cần encoding đặc biệt ngoài URL. Dùng một dạng chữ thường nhất quán giúp log, cache key và so sánh chuỗi dễ dự đoán.

Nếu UUID được truyền trong header hoặc message metadata, cần quy định tên header, format, cách xử lý khoảng trắng và trường hợp thiếu/không hợp lệ.

Đừng tự thay dấu gạch nối bằng dấu khác trong một API rồi mong parser chuẩn hiểu được. Nếu muốn format rút gọn, phải định nghĩa encoding mới và version hóa hợp đồng.

## 15. Dùng Base64 URL-safe khi cần chuỗi ngắn hơn

Một UUID có 16 byte. Base64 URL-safe không padding có thể biểu diễn 16 byte bằng 22 ký tự, ngắn hơn 36 ký tự canonical. Đây là encoding giao thức riêng; không phải dạng chuỗi canonical UUID.

Java 8 trở lên có `java.util.Base64`:

```java
import java.util.Base64;
import java.util.UUID;

UUID id = UUID.randomUUID();
byte[] bytes = UuidBytes.toBytes(id);

String compact = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(bytes);

byte[] decodedBytes = Base64.getUrlDecoder().decode(compact);
UUID restored = UuidBytes.fromBytes(decodedBytes);

System.out.println(id.equals(restored)); // true
```

Nếu dùng encoding này trong URL, cần quy định rõ Base64 URL-safe, không padding, đúng 16 byte sau decode và không được parse bằng `UUID.fromString`.

Dạng canonical vẫn dễ tương tác hơn với công cụ và API phổ biến. Chỉ dùng Base64 khi độ dài thực sự quan trọng và cả hai phía kiểm soát được schema.

## 16. Ánh xạ UUID qua JDBC

Nếu database có kiểu UUID native và JDBC driver hỗ trợ ánh xạ `java.util.UUID`, có thể dùng `setObject` và `getObject` với kiểu đích:

```java
UUID id = UUID.randomUUID();

try (PreparedStatement statement =
        connection.prepareStatement(
                "INSERT INTO orders(id) VALUES (?)")) {
    statement.setObject(1, id);
    statement.executeUpdate();
}

try (PreparedStatement statement =
        connection.prepareStatement(
                "SELECT id FROM orders WHERE id = ?")) {
    statement.setObject(1, id);

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            UUID loaded = result.getObject(1, UUID.class);
        }
    }
}
```

Khả năng hỗ trợ phụ thuộc database và JDBC driver. Không giả định mọi driver đều ánh xạ UUID giống nhau.

Nếu driver không hỗ trợ UUID object, dùng chuỗi canonical qua `setString`/`getString` và parse có validation, hoặc dùng byte array theo hợp đồng binary của ứng dụng.

## 17. JDBC với cột lưu chuỗi

Khi cột là CHAR/VARCHAR chứa UUID canonical, trao đổi String rõ ràng:

```java
UUID id = UUID.randomUUID();

try (PreparedStatement statement =
        connection.prepareStatement(
                "INSERT INTO orders(id) VALUES (?)")) {
    statement.setString(1, id.toString());
    statement.executeUpdate();
}

try (PreparedStatement statement =
        connection.prepareStatement(
                "SELECT id FROM orders WHERE id = ?")) {
    statement.setString(1, id.toString());

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            UUID loaded = UuidParser.parseCanonical(
                    result.getString(1));
        }
    }
}
```

PreparedStatement tránh nối chuỗi SQL trực tiếp từ dữ liệu đầu vào. Validation ở tầng ứng dụng vẫn cần thiết để trả lỗi rõ ràng và giữ schema thống nhất.

Nếu cột dùng CHAR(36), cần xem database có padding khoảng trắng khi đọc hay không. Có thể dùng VARCHAR(36), native UUID hoặc adapter xử lý padding theo đúng đặc tính database.

## 18. JDBC với cột nhị phân 16 byte

Với cột binary, truyền byte array theo byte order đã thống nhất:

```java
UUID id = UUID.randomUUID();
byte[] bytes = UuidBytes.toBytes(id);

try (PreparedStatement statement =
        connection.prepareStatement(
                "INSERT INTO events(id) VALUES (?)")) {
    statement.setBytes(1, bytes);
    statement.executeUpdate();
}

try (PreparedStatement statement =
        connection.prepareStatement(
                "SELECT id FROM events WHERE id = ?")) {
    statement.setBytes(1, bytes);

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            UUID loaded = UuidBytes.fromBytes(result.getBytes(1));
        }
    }
}
```

Kiểm tra độ dài 16 byte cả khi đọc lẫn ghi. Nếu database driver hoặc schema sử dụng byte order riêng, adapter cần chuyển đổi rõ ràng; không dùng trực tiếp helper big-endian trong trường hợp đó.

## 19. UUID trong message broker và event schema

Với event hoặc message, chọn biểu diễn dựa trên hệ sinh thái và schema:

| Kiểu payload | Cách biểu diễn | Điểm cần thống nhất |
|---|---|---|
| JSON | Chuỗi canonical | Casing, format, nullability |
| Avro | String hoặc fixed 16-byte | Schema và logical type nếu dùng |
| Protocol Buffers | string hoặc bytes | Quy ước 16 byte và byte order |
| Message header | Chuỗi canonical hoặc 16 byte | Encoding và version header |
| Binary custom | 16 byte | Byte order, version và framing |

Nếu message được nhiều ngôn ngữ tiêu thụ, chuỗi canonical thường giảm rủi ro endian. Payload nhị phân gọn hơn nhưng yêu cầu tài liệu byte order và test vector dùng chung.

Không đổi một field từ String sang bytes trong schema đã công bố mà không có kế hoạch versioning và migration cho consumer.

## 20. UUID version ảnh hưởng lựa chọn index và dữ liệu

UUID có nhiều version với mục tiêu tạo định danh khác nhau. Một số dạng thường gặp:

- Version 4: ngẫu nhiên; Java `UUID.randomUUID()` tạo dạng này.
- Version 3: xác định từ namespace và tên bằng hash MD5; Java có `UUID.nameUUIDFromBytes()` cho kiểu name-based tương ứng.
- Version 5: name-based dùng SHA-1 theo RFC.
- Version 7: chứa timestamp Unix milliseconds ở phần đầu và phần còn lại có dữ liệu ngẫu nhiên/sequence theo RFC 9562.

RFC 9562 là chuẩn hiện hành mô tả UUID. Không phải mọi generator hoặc database đều hỗ trợ tất cả version.

`nameUUIDFromBytes(byte[])` nhận byte đã chuẩn bị sẵn và tạo UUID version 3. Nếu muốn theo quy tắc name-based của RFC, caller phải tự ghép byte của namespace UUID với byte của tên theo encoding đã quy định; method không nhận namespace như một tham số riêng. Không dùng MD5/UUID v3 cho mục đích bảo mật hoặc chữ ký.

`java.util.UUID` cung cấp biểu diễn và các thao tác chung như `version()`, `variant()`, parse/format; `randomUUID()` tạo v4. Không giả định `randomUUID()` tạo v7. Nếu cần v7, chọn generator có tài liệu rõ ràng và kiểm tra khả năng tương thích của các hệ thống lưu trữ/giao tiếp.

## 21. UUID v4 và UUID v7 trong database

UUID v4 phân bố ngẫu nhiên trong không gian khóa. Khi dùng làm khóa chính B-tree, insert có thể rải ra nhiều vùng index, làm giảm locality so với khóa tăng dần trong một số workload.

UUID v7 đặt timestamp ở phần đầu của UUID, nên các giá trị được tạo theo thời gian thường có xu hướng gần nhau trong thứ tự byte canonical. Điều này có thể cải thiện locality của index trong nhiều database.

Tuy nhiên:

- Không phải mọi UUID v7 đều được tạo bởi cùng một clock hoặc cùng quy tắc sequence.
- Nhiều generator có thể tạo cùng timestamp millisecond.
- Thứ tự byte/collation của database phải được kiểm chứng.
- Java `UUID.compareTo` hoặc thứ tự sort ở database không nên được dùng thay cho hợp đồng thời gian nghiệp vụ nếu hệ thống có nhiều version hoặc encoding khác nhau.
- UUID v7 tiết lộ thời điểm tạo ở mức xấp xỉ.

Đo hiệu năng bằng workload và database thật. Đừng chọn version chỉ dựa vào giả định rằng mọi index sẽ nhanh hơn.

## 22. UUID không phải bí mật hay cơ chế phân quyền

UUID là định danh, không tự động là credential. UUID v4 có thành phần ngẫu nhiên lớn, nhưng ứng dụng không nên coi việc khó đoán một ID là cơ chế kiểm soát truy cập.

Một endpoint nhận UUID vẫn phải kiểm tra người gọi có quyền truy cập resource tương ứng hay không. Không để lộ dữ liệu chỉ vì ID có vẻ khó đoán.

UUID v7 tiết lộ timestamp gần đúng. UUID v4 ít mang metadata thời gian hơn nhưng vẫn không thay thế token xác thực chuyên dụng.

Nếu UUID xuất hiện trong URL, log hoặc event, đánh giá việc lộ định danh theo threat model và quyền truy cập dữ liệu.

## 23. So sánh các biểu diễn

| Biểu diễn | Kích thước dữ liệu cơ bản | Dễ đọc | Tương thích liên hệ thống |
|---|---:|---|---|
| Chuỗi canonical | 36 ký tự ASCII | Cao | Cao |
| Binary | 16 byte | Thấp | Cao nếu byte order được chuẩn hóa |
| Database UUID native | 128 bit logic | Tùy công cụ | Phụ thuộc DB/driver |
| Base64 URL-safe không padding | 22 ký tự | Trung bình/thấp | Chỉ khi schema định nghĩa rõ |

Kích thước trên chưa tính overhead của object, row, index, encoding và giao thức. Hãy benchmark storage/index thực tế nếu UUID là khóa xuất hiện trong khối lượng dữ liệu lớn.

## 24. Quyết định biểu diễn theo từng ranh giới

Một ứng dụng có thể dùng nhiều biểu diễn nhưng cần chuyển đổi ở adapter rõ ràng:

| Ranh giới | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Domain model Java | `UUID` | Kiểu mạnh, immutable |
| REST/JSON | String canonical | Dễ đọc và tương thích |
| URL | String canonical | Dễ copy và debug |
| PostgreSQL có kiểu uuid | Native UUID | Schema thể hiện đúng kiểu |
| Database không có UUID native, ưu tiên gọn | Binary 16 byte | Tiết kiệm dung lượng |
| Log và trace | String canonical | Con người kiểm tra được |
| Message nhị phân đa ngôn ngữ | 16 byte với RFC byte order | Payload gọn, có hợp đồng |
| URL cần định danh ngắn | Base64 URL-safe | 22 ký tự, cần schema riêng |

Không cần buộc toàn bộ ứng dụng chỉ có một biểu diễn vật lý. Điều quan trọng là mỗi ranh giới có một adapter duy nhất, quy tắc encode/decode được kiểm thử và không làm thay đổi 128 bit gốc.

## 25. Viết adapter chuyển đổi tập trung

Đừng rải logic byte order và validation ở nhiều repository hoặc service. Đóng gói chuyển đổi vào một lớp tiện ích có hợp đồng rõ ràng:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.UUID;
import java.util.regex.Pattern;

public final class UuidCodec {
    private static final Pattern TEXT = Pattern.compile(
            "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-"
          + "[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
          + "[0-9a-fA-F]{12}");

    private UuidCodec() {
    }

    public static UUID parse(String value) {
        if (value == null || !TEXT.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid UUID text");
        }
        return UUID.fromString(value);
    }

    public static byte[] encode(UUID id) {
        if (id == null) {
            throw new IllegalArgumentException("UUID is required");
        }

        return ByteBuffer.allocate(16)
                .order(ByteOrder.BIG_ENDIAN)
                .putLong(id.getMostSignificantBits())
                .putLong(id.getLeastSignificantBits())
                .array();
    }

    public static UUID decode(byte[] bytes) {
        if (bytes == null || bytes.length != 16) {
            throw new IllegalArgumentException("Expected 16 bytes");
        }

        ByteBuffer buffer = ByteBuffer.wrap(bytes)
                .order(ByteOrder.BIG_ENDIAN);

        return new UUID(buffer.getLong(), buffer.getLong());
    }
}
```

Lớp này gom format chuỗi canonical và byte order vào một nơi. Với dự án thực tế, cần bổ sung test vector cố định, xử lý null theo hợp đồng API và kiểm thử tương thích với database/consumer.

## 26. Kiểm thử tương thích bằng test vector cố định

Dùng UUID cố định giúp nhiều implementation kiểm tra cùng một byte sequence:

```java
UUID id = UUID.fromString(
        "550e8400-e29b-41d4-a716-446655440000");

byte[] bytes = UuidCodec.encode(id);

if (bytes.length != 16) {
    throw new AssertionError("Wrong UUID length");
}

UUID decoded = UuidCodec.decode(bytes);

if (!id.equals(decoded)) {
    throw new AssertionError("UUID conversion mismatch");
}

System.out.println(id);
```

Trong kiểm thử liên hệ thống, lưu cả ba dữ liệu kỳ vọng:

- Chuỗi canonical.
- 16 byte ở dạng hex theo thứ tự byte quy định.
- Hai long high/low nếu hệ thống dùng constructor UUID.

Không chỉ test encode/decode của cùng một thư viện vì cùng một lỗi đảo byte ở cả hai chiều vẫn có thể round-trip thành công.

Với UUID mẫu trong bài, byte sequence big-endian kỳ vọng là:

```text
55 0e 84 00 e2 9b 41 d4 a7 16 44 66 55 44 00 00
```

Có thể cố định test vector trong Java:

```java
import java.util.Arrays;
import java.util.UUID;

UUID sample = UUID.fromString(
        "550e8400-e29b-41d4-a716-446655440000");

byte[] expected = {
        0x55, 0x0e, (byte) 0x84, 0x00,
        (byte) 0xe2, (byte) 0x9b, 0x41, (byte) 0xd4,
        (byte) 0xa7, 0x16, 0x44, 0x66,
        0x55, 0x44, 0x00, 0x00
};

if (!Arrays.equals(expected, UuidCodec.encode(sample))) {
    throw new AssertionError("Unexpected UUID byte order");
}
```

## 27. Migration từ chuỗi sang binary hoặc native UUID

Khi schema hiện tại lưu UUID dạng chuỗi và muốn chuyển sang binary/native:

1. Xác định format hiện tại và kiểm tra dữ liệu lỗi.
2. Viết migration đọc chuỗi canonical, parse thành UUID và ghi cột mới.
3. So sánh số lượng hàng, null, duplicate và giá trị sau round-trip.
4. Tạo index mới và đo truy vấn trên dữ liệu đại diện.
5. Cập nhật writer/reader theo giai đoạn, có version hoặc dual-write nếu cần.
6. Chỉ xóa cột cũ sau khi consumer và backup đã được xác nhận.

Không đổi byte order trong cùng migration mà không có test vector. Một thay đổi representation sai có thể khiến toàn bộ khóa ngoại hoặc event tham chiếu tới UUID khác.

Nếu UUID được phát ra ngoài hệ thống, giữ ổn định hợp đồng wire format hoặc version hóa API/message schema.

## 28. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ nói "lưu UUID 16 byte" | Hai phía có thể đảo byte khác nhau | Đặc tả big-endian/network order và test vector |
| Dùng UUID thành JSON number | Client có thể mất bit do giới hạn precision | Dùng chuỗi canonical |
| Gọi `UUID.fromString` mà không validate schema | Chấp nhận format ngoài hợp đồng hoặc lỗi khó kiểm soát | Kiểm tra canonical shape và version nếu cần |
| Mặc định mọi UUID là v4 | Từ chối version hợp lệ khác | Chỉ kiểm tra version theo nghiệp vụ |
| Nghĩ `randomUUID()` tạo UUID v7 | Nhầm version và đặc tính index | API này tạo UUID v4 |
| Dùng byte order riêng của DB nhưng export theo chuẩn | Định danh bị biến đổi | Adapter chuyển đổi rõ ràng và ghi tài liệu |
| Dùng CHAR(36) nhưng bỏ qua padding/collation | So sánh và parse không nhất quán | Chọn native/VARCHAR hoặc xử lý padding |
| Chuyển sang binary mà không kiểm tra độ dài | Dữ liệu hỏng hoặc bị cắt | Yêu cầu đúng 16 byte |
| Dùng Base64 nhưng vẫn parse như UUID text | Parse lỗi | Định nghĩa codec riêng |
| Dùng UUID như token phân quyền | ID lộ có thể dẫn tới truy cập trái phép | Kiểm tra authorization độc lập |
| Cho rằng UUID v7 luôn tăng tuyệt đối | Clock lệch hoặc generator khác nhau phá thứ tự | Dùng timestamp/sequence nghiệp vụ riêng khi cần |
| Thay schema mà không version hóa message | Consumer cũ đọc sai | Migration và schema evolution có kế hoạch |

## 29. Bài thực hành

**Bối cảnh:** Một dịch vụ Java tạo order ID, lưu vào database và gửi event cho nhiều consumer. Một consumer dùng Java, consumer khác dùng ngôn ngữ có runtime không giữ chính xác integer 128 bit.

### Bài A — Dạng chuỗi canonical

1. Tạo UUID bằng `UUID.randomUUID()`.
2. Gọi `toString()`.
3. Parse lại bằng `UUID.fromString()`.
4. Viết validator kiểm tra nhóm 8-4-4-4-12.
5. Kiểm tra version và variant theo yêu cầu cụ thể.

### Bài B — Dạng binary

1. Chuyển UUID thành 16 byte bằng hai long.
2. Quy định big-endian cho 16 byte.
3. Chuyển ngược thành UUID.
4. Dùng test vector cố định để kiểm tra byte sequence.
5. Thử implementation khác ngôn ngữ và xác nhận cùng kết quả.

### Bài C — Database và JDBC

1. Tạo bảng dùng UUID native nếu database hỗ trợ.
2. Tạo biến thể cột binary 16 byte.
3. Dùng setObject/getObject với driver hỗ trợ UUID.
4. Dùng setBytes/getBytes cho binary schema.
5. Đo kích thước index và thời gian truy vấn trên dữ liệu mẫu.

### Bài D — REST và event

1. Thiết kế JSON field UUID dưới dạng chuỗi.
2. Gửi UUID qua URL path.
3. Thiết kế schema event dùng String và bytes.
4. Kiểm thử consumer không chuyển UUID thành number.
5. Version hóa schema nếu thay đổi biểu diễn.

### Bài E — Version, ordering và privacy

1. Tạo UUID v4 bằng randomUUID.
2. Đọc version và variant.
3. Nghiên cứu UUID v7 theo RFC 9562 và generator đang dùng.
4. Kiểm tra thứ tự byte/index trong database thực tế.
5. Phân tích metadata thời gian và xác thực quyền truy cập độc lập với UUID.

**Tiêu chí hoàn thành:** chọn được dạng biểu diễn theo từng ranh giới, chuyển đổi đúng 128 bit, thống nhất byte order, ánh xạ JDBC/JSON an toàn, kiểm tra version theo nghiệp vụ và có test vector liên hệ thống.

## 30. Ghi nhớ trọng tâm

- UUID là định danh 128 bit; Java dùng `java.util.UUID` với hai phần long 64 bit.
- Chuỗi canonical có 32 chữ số hex, dấu gạch nối theo nhóm 8-4-4-4-12 và dài 36 ký tự.
- Dùng `toString()` để xuất canonical text và `fromString()` để parse; validate format theo hợp đồng giao tiếp.
- UUID dạng nhị phân có đúng 16 byte; cần quy định byte order, thứ tự high/low và test vector.
- `ByteBuffer.BIG_ENDIAN` với most-significant bits trước least-significant bits tạo codec byte order rõ ràng.
- Ưu tiên kiểu UUID native nếu database/driver hỗ trợ; nếu không, chọn VARCHAR/CHAR hoặc BINARY(16) theo nhu cầu.
- JSON/REST nên dùng chuỗi canonical; không gửi UUID dưới dạng JSON number.
- JDBC `setObject/getObject(UUID.class)` phụ thuộc driver; fallback String hoặc byte[] theo schema.
- Base64 URL-safe không padding là encoding riêng, không phải canonical UUID text.
- `UUID.randomUUID()` tạo UUID v4; không mặc định đó là UUID v7.
- UUID v7 theo RFC 9562 có timestamp ở phần đầu, có thể hỗ trợ locality của index nhưng làm lộ thời điểm gần đúng.
- Không giả định thứ tự sort của mọi database, byte encoding và UUID.compareTo là cùng một hợp đồng thời gian.
- UUID là định danh, không phải bí mật hoặc cơ chế authorization.
- Mọi thay đổi representation cần adapter, migration, schema versioning và test vector.

### Tài liệu tham khảo chuẩn

- [Java SE API — UUID](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/UUID.html)
- [Java SE API — ByteBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html)
- [Java SE API — ByteOrder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteOrder.html)
- [Java SE API — Base64](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Base64.html)
- [Java SE API — JDBC PreparedStatement](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/PreparedStatement.html)
- [RFC 9562 — Universally Unique IDentifiers (UUIDs)](https://www.rfc-editor.org/rfc/rfc9562.html)
