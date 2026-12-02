# Mã hóa văn bản, dữ liệu nhị phân và giới hạn kích thước trong Redis

## 1. Vì sao chủ đề này quan trọng?

Redis là hệ thống dữ liệu khóa–giá trị. Ứng dụng thường lưu tên người dùng, JSON, token, ảnh thu nhỏ, kết quả nén, dữ liệu phiên hoặc thông điệp từ Redis Streams. Những dữ liệu này có cách biểu diễn khác nhau: một số là văn bản UTF-8, một số là **chuỗi byte bất kỳ**. Khi truyền qua mạng, Redis cần biết dữ liệu dài bao nhiêu byte để không nhầm nội dung với phần đánh dấu ranh giới của giao thức.

Ví dụ, một chuỗi Java chứa `"cà phê"` có 6 ký tự Unicode nhưng cần **8 byte** khi mã hóa UTF-8. Nếu ứng dụng tính độ dài bằng số ký tự thay vì số byte để tạo thông điệp Redis, server có thể đọc sai ranh giới. Ngược lại, một ảnh hay payload nén có thể chứa byte `0x00`, `0xFF` hoặc cả chuỗi byte giống dấu xuống dòng của giao thức. Redis vẫn lưu và trả lại chính xác nếu client sử dụng bộ mã hóa và khung giao thức đúng.

Bài học này thuộc phần **Giao thức và kết nối** trong mô-đun Redis, là nền tảng để thực hành String, Hash, Set, Sorted Set, Streams, thiết kế key, cache, TTL và Java client.

Sau bài này, bạn có thể:

1. Phân biệt **ký tự**, **điểm mã Unicode**, **byte**, **encoding** và **serialization**.
2. Giải thích vì sao RESP phân định dữ liệu bằng **độ dài tính theo byte** và cách Redis hỗ trợ dữ liệu nhị phân.
3. Dùng UTF-8 nhất quán cho dữ liệu văn bản; hiểu rủi ro khi chuẩn hóa Unicode hoặc chuyển đổi byte thành String.
4. Dùng Redis client Java để ghi và đọc `byte[]` mà không làm biến đổi dữ liệu.
5. Kiểm tra giới hạn kích thước, chi phí dữ liệu lớn, bộ đệm mạng và độ trễ trước khi chọn cách lưu.

## 2. Phân biệt các tầng biểu diễn dữ liệu

Ba tầng dễ bị nhầm khi nói “Redis lưu một chuỗi”:

| Tầng | Ví dụ | Ai quyết định ý nghĩa? |
|---|---|---|
| Giá trị logic trong ứng dụng | Tên `"cà phê"`, đơn hàng, ảnh PNG, số đếm | Kiểu dữ liệu và nghiệp vụ của ứng dụng |
| Chuỗi byte | UTF-8 của `"cà phê"` là `63 C3 A0 20 70 68 C3 AA` | Bộ mã hóa văn bản hoặc bộ tuần tự hóa |
| Khung giao thức RESP | Header độ dài, payload, dấu phân cách `CRLF` | Redis client và Redis server |

Redis không tự suy luận rằng byte `C3 A0` “là chữ à” hay rằng byte đầu tiên `89` “là ảnh PNG”. Đây là quyết định của ứng dụng khi tạo và giải mã nội dung. Một Redis String có thể chứa UTF-8, dữ liệu nén, JSON được mã hóa thành byte, protobuf, hoặc dữ liệu tùy ý.

~~~mermaid
flowchart LR
    A["Giá trị ứng dụng<br/>String / object / byte[]"] --> B["Encoding / serialization"]
    B --> C["Dãy byte"]
    C --> D["RESP đóng khung theo byte"]
    D --> E[("Redis lưu byte")]
    E --> F["RESP trả byte"]
    F --> G["Giải mã / deserialize"]
    G --> H["Giá trị ứng dụng"]
~~~

Có hai nguyên tắc:

- **Encoding** biến văn bản thành byte, ví dụ UTF-8. **Decoding** biến byte thành văn bản theo cùng encoding.
- **Serialization** biến cấu trúc như object, danh sách hoặc bản ghi thành dữ liệu truyền/lưu được, ví dụ JSON UTF-8, MessagePack hoặc Protocol Buffers. Tầng serialization có thể sử dụng encoding văn bản, nhưng không đồng nghĩa với encoding.

Nếu một bên ghi JSON UTF-8 và bên đọc giả định protobuf, cả hai có thể kết nối Redis thành công nhưng dữ liệu vẫn không giải mã được.

## 3. RESP xử lý văn bản và nhị phân như thế nào?

### 3.1. RESP là khung giao thức, không phải mặc định UTF-8

Redis client thường nói chuyện với Redis qua **REdis Serialization Protocol (RESP)**. RESP2 và RESP3 có các kiểu phản hồi khác nhau; với dữ liệu bulk/blob string, nguyên tắc quan trọng vẫn là **gửi độ dài payload tính bằng byte**.

Trong RESP2, một bulk string có dạng:

~~~text
$<so-byte>\r\n
<payload-byte>\r\n
~~~

Dấu `$`, các chữ số ASCII và `\r\n` là thành phần điều khiển. Số byte trong header cho biết chính xác số byte dữ liệu nằm giữa hai dấu phân cách. Payload **không bị phân tách dựa trên ký tự NUL, dấu phẩy, dấu cách hay xuống dòng**.

Ví dụ lệnh `SET blob <5 byte nhị phân>` truyền theo khung RESP2 được biểu diễn dưới dạng chú giải:

~~~text
*3\r\n
$3\r\nSET\r\n
$4\r\nblob\r\n
$5\r\n\x00\xFF\x0A\x0D\x42\r\n
~~~

Trong khung trên:

- `*3` nghĩa là có ba phần tử của mảng lệnh: `SET`, `blob` và value.
- `$3` và `$4` khai báo lần lượt 3 byte ASCII của tên lệnh và 4 byte của key `blob`.
- `$5` cho biết value gồm **5 byte**: `00 FF 0A 0D 42` ở hệ thập lục phân.
- `\x00` và `\xFF` là cách tài liệu **ký hiệu byte**, không phải các ký tự backslash, `x` và chữ số được truyền nguyên văn.
- `\r\n` là ký hiệu hai byte `0D 0A` của phần bao ngoài khung. Nếu cặp byte `0D 0A` xuất hiện **bên trong** payload, Redis vẫn đọc đủ 5 byte theo độ dài và không coi chúng là kết thúc payload.

Các dòng trên được ngắt để dễ đọc; một thông điệp thực tế là dòng byte liên tục. Vì vậy việc tự ghép RESP với chiều dài lấy từ `String.length()` rất dễ sai. Thư viện Redis client đáng tin cậy sẽ lo đóng khung và tính byte length.

### 3.2. Khi độ dài bằng không, khi key không tồn tại

“Giá trị rỗng” và “không có giá trị” khác nhau:

| Trạng thái | Ví dụ phản hồi kiểu chuỗi trong RESP2 | Ý nghĩa |
|---|---|---|
| Giá trị rỗng, dài 0 byte | `$0\r\n\r\n` | Key có thể tồn tại và chứa empty string |
| Giá trị dài đúng 1 byte `00` | `$1\r\n\x00\r\n` | Một byte NUL, **không phải empty string** |
| Key không tồn tại khi `GET` | `$-1\r\n` | Null bulk string trong RESP2 |

Trong RESP3, null có biểu diễn riêng (`_\r\n`), còn blob string vẫn dùng chiều dài byte. Thương lượng `HELLO 3` với Redis và một client hỗ trợ RESP3 không tự chuyển đổi dữ liệu lưu trong key thành văn bản UTF-8. Một ứng dụng phải phân biệt `null`, mảng byte rỗng và mảng byte có giá trị `0x00`.

### 3.3. Những trường cần tuân thủ cú pháp riêng

Dù dữ liệu String hỗ trợ byte tùy ý, không có nghĩa **mọi tham số** của mọi lệnh đều nhận byte tùy ý. Tên lệnh dùng token được Redis nhận biết (như `GET`, `SET`), số lượng phần tử, offset, thời gian hết hạn và score của sorted set phải tuân thủ cú pháp tương ứng. Ví dụ:

- `SET key <byte[]>`: value có thể là byte bất kỳ.
- `INCR key`: value phải biểu diễn số nguyên Redis chấp nhận; không thể tăng một PNG.
- `ZADD leaderboard 12.5 member`: score được diễn giải là số; `member` có thể là dữ liệu nhị phân.
- `SET key value EX 60`: tham số `60` là số giây, không phải text tùy ý.

RESP chỉ đảm bảo **truyền byte nguyên vẹn**. Ý nghĩa và quy tắc hợp lệ của từng tham số được quyết định bởi lệnh Redis.

## 4. Unicode, UTF-8 và chiều dài dữ liệu

### 4.1. Ký tự nhìn thấy không bằng số byte

Unicode định nghĩa các điểm mã (code point); UTF-8 là cách mã hóa các điểm mã thành byte. UTF-8 dùng từ 1 đến 4 byte cho mỗi Unicode code point hợp lệ.

| Nội dung | Số code point | Số byte UTF-8 | Điều cần nhớ |
|---|---:|---:|---|
| `A` | 1 | 1 | ASCII dùng 1 byte |
| `à` (U+00E0) | 1 | 2 | Ký tự có dấu có thể dùng nhiều byte |
| `cà phê` (dạng dựng sẵn NFC) | 6 | 8 | 6 code point nhưng 8 byte |
| `🧭` (U+1F9ED) | 1 | 4 | Trong Java UTF-16, `String.length()` trả 2 |
| Một byte `0xFF` đứng riêng | Không phải chuỗi UTF-8 hợp lệ | 1 byte dữ liệu thô | Không được tự xem là ký tự |

Trong Java, `String.length()` trả về số **đơn vị mã UTF-16**, không phải số byte UTF-8, cũng không đảm bảo bằng số ký tự hiển thị. Một ký tự hiển thị có thể kết hợp nhiều code point, chẳng hạn chữ cái cộng dấu tổ hợp hoặc emoji ghép.

Ví dụ:

~~~java
import java.nio.charset.StandardCharsets;

String name = "cà phê";
System.out.println(name.length());                           // 6 (UTF-16 code units)
System.out.println(name.codePointCount(0, name.length()));     // 6 (code points)
System.out.println(name.getBytes(StandardCharsets.UTF_8).length); // 8 bytes

String compass = "🧭";
System.out.println(compass.length());                         // 2 (UTF-16 code units)
System.out.println(compass.codePointCount(0, compass.length())); // 1
System.out.println(compass.getBytes(StandardCharsets.UTF_8).length); // 4 bytes
~~~

Ở tầng Redis, lệnh `STRLEN` trả về **số byte** của String value, không trả về số chữ cái hay số ký tự nhìn thấy. Không lấy kết quả `STRLEN` để tính số ký tự nhập trên giao diện.

### 4.2. UTF-8 là quy ước ứng dụng, không phải điều Redis tự áp đặt

Một cách triển khai dễ kiểm soát là dùng **UTF-8 cho mọi trường văn bản**: tên người dùng, nội dung JSON, thông báo, trường String/Hash/Stream có ý nghĩa văn bản. Tất cả producer và consumer cần cùng quy ước encoding.

Ví dụ minh họa trên terminal được cấu hình UTF-8:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 SET lab:enc:text "cà phê"
redis-cli -h 127.0.0.1 -p 6379 GET lab:enc:text
redis-cli -h 127.0.0.1 -p 6379 STRLEN lab:enc:text
~~~

Nếu shell và `redis-cli` thực sự gửi chuỗi `cà phê` ở dạng UTF-8 dựng sẵn như trong bảng, `STRLEN` sẽ trả `8`. Kết quả nhìn thấy có thể khác khi locale, terminal hoặc cơ chế nhập liệu sử dụng encoding hay dạng chuẩn hóa khác.

Redis sẽ lưu **đúng byte đã nhận**. Nếu client gửi một chuỗi mã hóa theo bảng mã khác, Redis không tự phát hiện và chuyển nó về UTF-8. Nếu client giải mã bằng encoding không đúng, ứng dụng có thể hiển thị ký tự lỗi (mojibake), ví dụ các dạng tương tự `cÃ  phÃª`.

### 4.3. Chuẩn hóa Unicode ảnh hưởng đến tính bằng nhau của key

Hai chuỗi nhìn giống nhau có thể là hai dãy byte khác nhau:

- `é` dựng sẵn: U+00E9 → UTF-8 `C3 A9`.
- `e` + dấu sắc tổ hợp: U+0065 U+0301 → UTF-8 `65 CC 81`.

Redis so sánh tên key ở mức byte, **không chuẩn hóa Unicode, không gộp hoa/thường và không suy diễn hai cách viết trên là một key**. Nếu producer dùng NFC còn consumer tạo key NFD, `GET` có thể trả null dù người dùng nhìn thấy cùng tên.

Khi key được tạo từ văn bản do người dùng nhập:

1. Xác định quy tắc chuẩn hóa cho **cùng một miền nghiệp vụ**, ví dụ NFC.
2. Áp dụng quy tắc một cách nhất quán trước khi mã hóa sang UTF-8 ở mọi client.
3. Quy định riêng xem có phân biệt chữ hoa/chữ thường, khoảng trắng đầu/cuối và dấu tiếng Việt không. Chuẩn hóa Unicode **không tự giải quyết** các quy tắc nghiệp vụ này.
4. Khi đã có dữ liệu, thay đổi quy tắc chuẩn hóa cần kế hoạch di chuyển key, xử lý trùng và tương thích.

Ví dụ Java chuẩn hóa NFC:

~~~java
import java.text.Normalizer;
import java.nio.charset.StandardCharsets;

String userInput = "e\u0301"; // U+0065 và U+0301
String canonical = Normalizer.normalize(userInput, Normalizer.Form.NFC);
byte[] keyBytes = ("profile:" + canonical).getBytes(StandardCharsets.UTF_8);
~~~

Với các hệ thống phân tán, quy tắc canonicalization cần được thống nhất ở mọi dịch vụ, kể cả dịch vụ không viết bằng Java. Nếu dùng Redis Cluster, byte của key còn ảnh hưởng đến cách tính hash slot, nên khác biệt encoding có thể khiến dữ liệu được định tuyến tới slot khác.

## 5. Redis hỗ trợ nhị phân ở những vị trí nào?

### 5.1. Binary-safe key và String value

**Binary-safe** nghĩa là Redis có thể nhận biết ranh giới dãy byte theo độ dài, lưu và trả lại cả các byte đặc biệt như `00`, `0A`, `0D`, `FF`. Không dùng ký tự kết thúc chuỗi `\0` như một số API C cổ điển để quyết định kết thúc Redis String.

Redis key cũng binary-safe. Tuy nhiên, việc đặt key chứa NUL hoặc các byte khó hiển thị gây bất tiện khi quan sát bằng `redis-cli`, log, Redis Insight hay công cụ quản trị. Đối với key nghiệp vụ, thường nên chọn tên đọc được, ví dụ:

~~~text
user:42:profile
session:v2:<opaque-token>
cache:product:sku-123
stream:orders
~~~

Prefix, delimiter và định dạng khóa cần ổn định. Tránh nhúng trực tiếp dữ liệu người dùng không kiểm soát vào tên key; có thể dùng ID chuẩn hóa hoặc mã định danh đã được xác minh.

### 5.2. Các cấu trúc dữ liệu khác

| Cấu trúc Redis | Nơi chứa byte dữ liệu | Điểm cần phân biệt |
|---|---|---|
| String | Value của key | Có thể là text, JSON đã mã hóa, ảnh nhỏ, protobuf, dữ liệu nén... |
| Hash | Field name và field value | Các field/value là binary-safe; số field và kích thước tổng vẫn tiêu tốn bộ nhớ |
| List | Các phần tử list | Mỗi phần tử có thể là một payload nhị phân |
| Set | Các member | So sánh member dựa trên dữ liệu byte; hai biểu diễn văn bản khác byte là hai member khác nhau |
| Sorted Set | Member | Member binary-safe; score được Redis diễn giải như số |
| Streams | Field và value trong mỗi entry | Field/value là byte; entry ID có cú pháp và ngữ nghĩa riêng |

Ứng dụng dùng nhiều loại cấu trúc phải nhất quán định dạng từng field. Chẳng hạn, `user:42` trong Hash có thể chứa field `name` mã hóa UTF-8, field `avatar` là binary, field `age` lưu số ở dạng văn bản; không nên dùng một hàm `decodeUtf8` duy nhất cho cả ba.

### 5.3. Redis không tự biết content type

Redis trả byte nhưng không lưu một metadata chung cho biết value là UTF-8, Base64, gzip hay protobuf. Tùy hệ thống, có thể chọn:

- Quy ước qua tên key, ví dụ `user:<id>:profile:v2` mang JSON UTF-8.
- Lưu metadata tại một Hash field hoặc key liên quan, chẳng hạn `format` và `schema_version`.
- Đặt **magic bytes / version header** trong payload nhị phân để decoder phân biệt định dạng và phiên bản.

Ví dụ một payload ứng dụng có header khái niệm:

~~~text
[magic 2 byte][version 1 byte][codec 1 byte][payload bytes...]
~~~

Đây là **định dạng do ứng dụng tự thiết kế**, không phải header của Redis hay RESP. Redis chỉ quan tâm toàn bộ các byte đó là value. Nếu dùng format version, reader phải kiểm tra version trước khi giải mã.

## 6. Làm việc đúng với byte[] trong Java

### 6.1. Hai nhóm API cần phân biệt

Trong Java, Redis client như Jedis hoặc Lettuce thường cung cấp API thao tác với `String` (có codec) và API thao tác với `byte[]` hoặc buffer (nhị phân). Chọn API theo bản chất dữ liệu:

- Nếu dữ liệu là văn bản: **mã hóa UTF-8 một cách có chủ ý** và thống nhất codec giữa các client.
- Nếu dữ liệu là nhị phân: giữ dưới dạng `byte[]`/buffer từ đầu đến cuối, **không ép qua `new String(bytes)`**.
- Nếu dữ liệu là object: chọn một serializer có cấu trúc, schema và phiên bản; không phụ thuộc vào `toString()` để lưu object.

Ví dụ dưới đây dùng API nhị phân của **Jedis**, giả sử Redis thử nghiệm chạy ở `127.0.0.1:6379` và không yêu cầu xác thực. Có thể điều chỉnh kết nối theo môi trường.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import redis.clients.jedis.Jedis;

public class RedisBinaryRoundTrip {
    public static void main(String[] args) {
        byte[] key = "lab:binary:payload".getBytes(StandardCharsets.UTF_8);
        byte[] original = new byte[] {
            0x00, (byte) 0xFF, 0x0A, 0x0D, 0x42
        };

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.set(key, original);       // Ghi đúng 5 byte payload.
            byte[] restored = jedis.get(key);

            if (!Arrays.equals(original, restored)) {
                throw new IllegalStateException("Binary round trip failed");
            }

            System.out.println("Equal bytes: " + Arrays.equals(original, restored));
            System.out.println("Length: " + restored.length); // 5
            jedis.del(key);                  // Dọn key thực hành.
        }
    }
}
~~~

Ví dụ có byte `0xFF`, vốn không phải một byte UTF-8 hợp lệ khi đứng riêng. Việc `Arrays.equals` trả true chứng minh đường ghi/đọc **của ví dụ này** bảo toàn chuỗi byte. Nếu cố tình biến `original` thành `String` bằng một decoder UTF-8 có chế độ thay ký tự lỗi, rồi mã hóa trở lại, byte `0xFF` có thể trở thành dãy byte của ký tự thay thế `U+FFFD`. Khi đó dữ liệu đã bị biến đổi.

### 6.2. Mã hóa văn bản có chủ đích

~~~java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import redis.clients.jedis.Jedis;

public class RedisTextRoundTrip {
    public static void main(String[] args) {
        String text = Normalizer.normalize("cà phê", Normalizer.Form.NFC);
        byte[] key = "lab:utf8:message".getBytes(StandardCharsets.US_ASCII);
        byte[] payload = text.getBytes(StandardCharsets.UTF_8);

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.set(key, payload);
            byte[] restored = jedis.get(key);
            String decoded = new String(restored, StandardCharsets.UTF_8);

            System.out.println(decoded);         // cà phê
            System.out.println(payload.length);  // 8 byte với dạng NFC
            jedis.del(key);
        }
    }
}
~~~

Ở hệ thống có dữ liệu không tin cậy, `new String(bytes, UTF_8)` có thể thay chuỗi byte lỗi bằng ký tự `�` tùy cách giải mã. Khi bắt buộc từ chối payload UTF-8 không hợp lệ, sử dụng `CharsetDecoder` với `CodingErrorAction.REPORT` thay vì im lặng thay thế; đồng thời giới hạn kích thước trước khi giải mã để tránh tiêu tốn bộ nhớ.

### 6.3. Redis connection không quyết định codec của ứng dụng

RESP sẽ bảo toàn byte, nhưng **client codec có thể thay đổi cách ứng dụng nhìn dữ liệu**. Ví dụ client A ghi key bằng serializer JSON, client B đọc cùng key với serializer Java object hoặc codec UTF-8: TCP và Redis đều đúng, lỗi nằm ở thỏa thuận dữ liệu của hai bên.

Khi dùng Spring Data Redis, kiểm tra serializer đã gán cho key, value, hash key và hash value; các serializer này có thể khác nhau. Khi dùng Lettuce, kiểm tra `RedisCodec` đang áp dụng. Khi dùng Jedis, chọn đúng overload `String` hoặc `byte[]`. Đừng mặc định mọi thư viện Java, mọi version hoặc mọi cấu hình dùng cùng charset/serializer.

## 7. Giới hạn kích thước: byte nào bị giới hạn?

### 7.1. Mốc giới hạn của Redis String và key

Với Redis thông dụng, tài liệu và cấu hình mặc định thường nêu giới hạn **512 MiB (536.870.912 byte)** cho một String value và giới hạn kích thước key ở mức tương ứng. Redis không cho phép payload đơn lẻ tăng vô hạn chỉ vì máy còn RAM. Những giới hạn thực tế còn phụ thuộc phiên bản và cấu hình đang chạy.

Ở tầng RESP, Redis có tham số `proto-max-bulk-len` dùng để kiểm soát kích thước tối đa của **một bulk request argument**; giá trị mặc định thông dụng là `512mb`. Tùy phiên bản, các giới hạn khác ở tầng loại dữ liệu hoặc bộ đệm cũng có thể áp dụng. Không suy từ việc thay một cấu hình giao thức rằng một Redis String sẽ tự động hỗ trợ mọi kích thước lớn hơn.

Khi có quyền phù hợp, kiểm tra cấu hình thực tế:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET proto-max-bulk-len
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET maxmemory
redis-cli -h 127.0.0.1 -p 6379 INFO memory
~~~

Không phải tài khoản nào cũng có quyền `CONFIG GET`. Giá trị giới hạn do cấu hình công bố là dữ kiện để vận hành, **không phải chỉ tiêu thiết kế cho kích thước value**. Hệ thống cache hay queue thường nên giới hạn payload thấp hơn nhiều so với trần kỹ thuật, dựa trên độ trễ, thông lượng và khả năng khôi phục.

### 7.2. Phân biệt giới hạn giá trị và giới hạn tài nguyên

| Loại giới hạn | Tác động | Kiểm tra / biện pháp |
|---|---|---|
| Kích thước một String hoặc một key | Một value/key không thể dài vô hạn | Xem tài liệu phiên bản, đo byte trước khi ghi |
| `proto-max-bulk-len` | Giới hạn kích thước một bulk argument qua giao thức | Xem cấu hình; không tự ý nâng trần |
| Bộ đệm truy vấn của client kết nối | Request quá lớn hoặc dồn dập có thể tiêu tốn RAM và chạm giới hạn buffer | Theo dõi client/query buffer, kiểm soát kích thước yêu cầu |
| Output buffer của kết nối | Trả phản hồi lớn hoặc client đọc chậm có thể làm tăng bộ nhớ, ngắt client theo chính sách | Giới hạn kết quả mỗi request, kiểm tra output buffer |
| `maxmemory` và eviction policy | Áp lực bộ nhớ toàn server; write có thể bị từ chối hoặc key bị eviction tùy chính sách | Quan sát `INFO memory`, policy và tỉ lệ eviction |
| Dung lượng mạng/CPU | Value lớn tăng chi phí serialize, copy, truyền, mã hóa/giải mã | Theo dõi p95/p99, throughput, bandwidth và CPU |
| RDB/AOF/replication | Đối tượng lớn có thể làm tăng lưu bền và lưu lượng đồng bộ | Kiểm tra thời gian snapshot, AOF, replication lag |

**`512 MiB` không phải tổng dung lượng tối đa của Redis**, cũng không nghĩa mỗi lệnh luôn nên gửi payload gần 512 MiB. Nhiều cấu trúc như Hash, List, Set, Sorted Set và Streams có thể chứa rất nhiều phần tử; chi phí tổng phụ thuộc số lượng phần tử, kích thước từng phần tử và cách Redis biểu diễn chúng trong bộ nhớ.

### 7.3. Đo kích thước byte trước khi ghi

Với Redis String:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 STRLEN lab:enc:text
redis-cli -h 127.0.0.1 -p 6379 MEMORY USAGE lab:enc:text
~~~

- `STRLEN`: độ dài **logic của String value bằng byte**. Giá trị rỗng có độ dài 0.
- `MEMORY USAGE`: lượng bộ nhớ ước tính mà key và dữ liệu liên quan sử dụng theo cách Redis cấp phát và biểu diễn; có thêm overhead nên không bằng `STRLEN`.
- `HSTRLEN hash field`: kích thước **byte** của value của một field trong Hash, khi muốn đo một field.
- `GET`: nếu value rất lớn, chính việc lấy toàn bộ để “kiểm tra” cũng gây tải và ảnh hưởng tới kết nối khác.

Với dữ liệu lớn, đo kích thước tại **producer** trước khi ghi và ghi số byte dự kiến vào metric; không liên tục dùng `GET` rồi đếm tại client chỉ để kiểm tra kích thước.

### 7.4. Base64, JSON và nén ảnh hưởng kích thước ra sao?

| Cách biểu diễn | Ưu điểm | Chi phí và giới hạn |
|---|---|---|
| Byte thô | Không tăng kích thước chỉ vì mã hóa dạng văn bản | Công cụ text khó hiển thị, phải dùng binary-safe API |
| UTF-8 | Gọn cho text và JSON, hỗ trợ đa ngôn ngữ | Độ dài byte khác số ký tự, cần codec đồng nhất |
| Base64 | Đưa byte bất kỳ thành ký tự ASCII, tiện cho hệ thống bắt buộc chỉ có text | Dữ liệu tăng gần 33% trước các lớp bao ngoài; cần giải mã khi đọc |
| JSON UTF-8 | Dễ quan sát và tương tác nhiều ngôn ngữ | Field name, escape và cấu trúc làm tăng kích thước; JSON không nhúng binary thô trực tiếp |
| Nén như gzip/zstd | Có thể giảm kích thước với dữ liệu phù hợp | Tốn CPU; byte đầu ra là binary; dữ liệu đã nén/ảnh có thể không giảm đáng kể |

Base64 mã hóa `n` byte thành `4 × ceil(n/3)` ký tự ASCII (chưa kể xuống dòng nếu định dạng có chèn thêm). Ví dụ 3 byte thành 4 ký tự; 12 MiB thành khoảng 16 MiB trước khi đưa vào JSON hay giao thức khác. Base64 **không phải mã hóa bảo mật**.

Nén hoặc giải nén payload lớn cần giới hạn kích thước **sau giải nén** và xác thực định dạng để tránh cấp phát bộ nhớ quá mức. Với các payload nhạy cảm, TLS bảo vệ đường truyền; tính bảo mật của dữ liệu lưu trong Redis cần được thiết kế theo chính sách truy cập, khóa mã hóa và hạ tầng, không dựa vào Base64.

## 8. Hậu quả hiệu năng của value và phản hồi lớn

Redis xử lý nhiều lệnh qua đường thực thi tuần tự được tối ưu. Một key hoặc value lớn không nhất thiết khiến mọi thao tác chậm, nhưng những lệnh phải thao tác hoặc trả **toàn bộ** dữ liệu có thể tăng đáng kể độ trễ của các kết nối khác. Ví dụ:

- `GET` một payload vài chục MiB khiến client phải nhận, cấp phát và giải mã nhiều byte; chi phí truyền phản hồi có thể lớn.
- `HGETALL` trên Hash có rất nhiều field, `SMEMBERS` trên Set lớn, hoặc `LRANGE key 0 -1` trên List dài tạo phản hồi lớn.
- `MGET` hàng trăm key có value lớn dễ làm tăng tổng kích thước response.
- Pipeline quá lớn làm giảm round trip nhưng có thể dồn nhiều yêu cầu/phản hồi và tạo áp lực bộ đệm.
- Redis Streams có thể được đọc theo đợt; thiết kế `XREAD`/`XREADGROUP` với giới hạn `COUNT` phù hợp để kiểm soát lượng dữ liệu trên mỗi lần đọc.

Do vậy, **binary-safe không đồng nghĩa miễn phí về hiệu năng**. Cần giới hạn kích thước key/value phù hợp nghiệp vụ, giới hạn số phần tử trong truy vấn, chia trang/đợt, xác định TTL và cân nhắc đưa tệp lớn vào object storage rồi chỉ lưu metadata hoặc đường dẫn tham chiếu trong Redis.

Một giá trị 50 MiB có thể cần thêm bản sao ở client khi serialize, thêm byte trong buffer mạng và byte trong các thành phần replication/persistence. Chi phí bộ nhớ và I/O thực tế vượt quá phép đo kích thước payload.

## 9. Xử lý lỗi và chẩn đoán dữ liệu sai

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Chữ có dấu hiện thành `cÃ  phÃª` hoặc `�` | Producer/consumer dùng codec khác, hoặc byte UTF-8 bị giải mã sai | Ghi lại encoding được chọn, so sánh byte hex trước ghi và sau đọc |
| `GET` trả null dù key “trông giống” | Tên key khác byte, chuẩn hóa Unicode khác, sai key prefix, database hoặc instance | So sánh byte key ở cả hai phía, xác nhận host/port/database |
| Binary có `0x00` bị cắt ngắn | Một lớp ứng dụng hoặc FFI xử lý dữ liệu như C string kết thúc NUL | Kiểm tra length và byte[] tại ranh giới API |
| Binary có byte thay đổi sau khi đọc | Bị biến đổi qua `String` và decoder không phù hợp | Dùng binary API và `Arrays.equals` với payload gốc |
| `STRLEN` khác số ký tự nhìn thấy | UTF-8 sử dụng nhiều byte hoặc có ký tự tổ hợp | Đếm số byte UTF-8, code point và đơn vị UTF-16 riêng |
| `ERR Protocol error` khi tự viết client | Độ dài bulk argument hoặc vị trí `CRLF` sai | Kiểm tra frame RESP **theo byte**, đặc biệt dữ liệu Unicode |
| Client lỗi khi value quá lớn | Vượt giới hạn giao thức/server, timeout, bộ nhớ hoặc output buffer | Kiểm tra byte length, cấu hình và log server/client |
| Redis ghi không thành công khi thiếu bộ nhớ | Chạm chính sách `maxmemory` / tình trạng OOM | Xem `INFO memory`, eviction policy và mức tiêu thụ |

Lưu ý khi dùng `redis-cli`: các chế độ in kết quả có thể thêm dấu nháy/escape cho dễ xem hoặc in trực tiếp byte; `redis-cli --raw` có thể ghi byte điều khiển và byte không hợp lệ theo encoding của terminal. Không dùng terminal làm công cụ xác minh dữ liệu nhị phân bất kỳ. Để kiểm tra chính xác, dùng client API trả `byte[]` và so sánh ở mức byte, hoặc sử dụng công cụ hex dump trong môi trường thực hành được kiểm soát.

Không in toàn bộ secret, token, session ID hoặc payload dữ liệu cá nhân ra log chỉ để gỡ lỗi encoding. Ghi kích thước, định dạng, version và hash kiểm tra khi phù hợp sẽ an toàn hơn.

## 10. Bài thực hành từng bước

### Bài 1 — Quan sát số ký tự so với số byte

1. Trên terminal có hỗ trợ UTF-8, dùng `redis-cli` ghi `cà phê` vào key riêng.
2. Dùng `GET` để xem nội dung, `STRLEN` để xem kích thước byte.
3. Trong Java, so sánh `String.length()`, `codePointCount(...)` và `getBytes(UTF_8).length` của cùng chuỗi.
4. Giải thích vì sao `STRLEN` không trả về 6 trong ví dụ NFC.

~~~bash
redis-cli SET lab:enc:practice "cà phê"
redis-cli GET lab:enc:practice
redis-cli STRLEN lab:enc:practice
redis-cli DEL lab:enc:practice
~~~

**Kỳ vọng:** nếu môi trường gửi UTF-8 dạng NFC, `STRLEN` cho kết quả 8. Nếu khác, trước hết kiểm tra cách terminal nhập/mã hóa chuỗi thay vì kết luận Redis làm hỏng văn bản.

### Bài 2 — Kiểm tra round trip với byte không phải UTF-8

Dùng chương trình `RedisBinaryRoundTrip` ở phần 6 để ghi value có byte `00 FF 0A 0D 42`, đọc lại bằng `byte[]` và so sánh `Arrays.equals`. Sau đó thử thêm byte `0x00` ở cuối payload rồi xác minh cả chiều dài và dữ liệu vẫn được bảo toàn. Không ép mảng byte thành String trong đường ghi/đọc.

**Kỳ vọng:** dữ liệu nhị phân sau khi lấy lại phải bằng byte gốc, kể cả NUL hoặc xuống dòng.

### Bài 3 — Hai tên key nhìn giống nhau

Tạo hai chuỗi `é`, một theo NFC và một theo NFD, rồi ghi chúng qua API byte với cùng prefix. Dùng `Arrays.equals(keyNfc, keyNfd)` để xem chúng khác byte; đọc đúng từng key theo dãy byte đã ghi. Tiếp đó chuẩn hóa cả hai về NFC và kiểm tra chúng có cùng chuỗi byte.

**Câu hỏi:** điều gì xảy ra nếu một Java service chuẩn hóa còn một service khác không chuẩn hóa, đặc biệt khi dùng cache key hoặc Redis Cluster?

### Bài 4 — Chọn phương án lưu payload

Giả sử một API muốn cache kết quả JSON 10 KiB, một thumbnail 200 KiB và một video 30 MiB. Hãy xác định:

- Dữ liệu nào nên mã hóa UTF-8, dữ liệu nào nên giữ binary.
- Trường hợp nào cần version schema, TTL và giới hạn kích thước.
- Trường hợp nào nên cân nhắc object storage thay vì lưu nguyên tệp vào Redis.
- Giới hạn request/response, chi phí Base64, latency p99 và hành vi khi mất cache cần được kiểm tra ra sao.

## 11. Câu hỏi tự kiểm tra

1. Vì sao Redis có thể lưu byte `0x00` hoặc `0xFF` trong String mà không nhầm với dấu kết thúc giá trị?
2. Với `"🧭"`, vì sao `String.length()` của Java trả 2 nhưng UTF-8 cần 4 byte? Điều gì xảy ra nếu dùng 2 để tạo RESP bulk length?
3. Redis có tự sửa byte của chuỗi từ NFD thành NFC khi ghi hoặc đọc không? Vì sao điều này ảnh hưởng đến tên key và hash slot?
4. Khi dùng `byte[]` để chứa ảnh, vì sao chuyển qua `new String(bytes, UTF_8)` rồi mã hóa lại có thể phá hỏng ảnh?
5. `STRLEN` và `MEMORY USAGE` đo hai đại lượng khác nhau như thế nào?
6. Base64 có giúp tăng giới hạn kích thước value hoặc bảo mật dữ liệu không? Tác động của Base64 lên kích thước là gì?
7. Vì sao việc một Redis String có thể chứa payload rất lớn không có nghĩa ứng dụng nên đặt video lớn trực tiếp trong Redis?
8. Nêu cách kiểm tra lỗi mojibake khi Redis server hoạt động bình thường và `PING` vẫn trả `PONG`.

**Ghi nhớ:** RESP truyền dữ liệu bằng **độ dài byte**, Redis lưu **dãy byte**, còn encoding/serialization là **hợp đồng giữa các ứng dụng**. Để sử dụng Redis ổn định, cần nhất quán UTF-8 cho text, giữ binary nguyên vẹn, chuẩn hóa key theo quy ước, đo byte thay vì đếm ký tự và áp dụng giới hạn kích thước phù hợp với tài nguyên thực tế.
