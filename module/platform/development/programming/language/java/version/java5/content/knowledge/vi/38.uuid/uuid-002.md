# Phiên bản và biến thể của UUID

## 1. UUID 128 bit không chỉ là một chuỗi ngẫu nhiên

UUID (Universally Unique Identifier) là định danh có độ dài 128 bit, được chuẩn hóa để nhiều hệ thống có thể tạo và trao đổi ID mà không cần một bộ cấp số trung tâm. UUID thường được dùng cho khóa bản ghi, định danh tài nguyên, correlation ID và dữ liệu trao đổi giữa các dịch vụ.

Một UUID ở dạng văn bản chuẩn có 32 chữ số hex và 4 dấu gạch nối:

```text
xxxxxxxx-xxxx-Mxxx-Nxxx-xxxxxxxxxxxx
```

- M là chữ số hex đầu tiên của nhóm thứ ba, chứa version (4 bit).
- N là chữ số hex đầu tiên của nhóm thứ tư, chứa các bit variant ở những bit cao.
- Mỗi chữ số hex biểu diễn 4 bit; tổng cộng 32 chữ số hex là 128 bit.

Ví dụ:

```text
f47ac10b-58cc-4372-a567-0e02b2c3d479
```

Đây là dạng hiển thị canonical. Dấu gạch nối chỉ giúp đọc và trao đổi; chúng không chiếm bit trong giá trị UUID.

UUID không phải một thuật toán duy nhất. Các phiên bản khác nhau quy định cách tạo 128 bit và ý nghĩa của một số trường. Hai phần thông tin quan trọng để diễn giải UUID là **version** và **variant**.

## 2. Cấu trúc 128 bit và vị trí version/variant

UUID được biểu diễn bằng hai phần 64 bit:

```text
Most Significant Bits (64)              Least Significant Bits (64)
|--------------------------------------|--------------------------------------|
0                                    63 64                                   127
```

Dạng trường truyền thống trong cách viết canonical:

| Trường | Độ rộng | Vị trí |
| --- | ---: | --- |
| `time_low` | 32 bit | 32 bit đầu |
| `time_mid` | 16 bit | 16 bit tiếp theo |
| `time_hi_and_version` | 16 bit | 16 bit tiếp theo, có version nibble |
| `clock_seq_hi_and_reserved` | 8 bit | Byte đầu của nửa 64 bit thấp, có variant |
| `clock_seq_low` | 8 bit | Byte tiếp theo |
| `node` | 48 bit | 48 bit cuối |

Tên các trường trên xuất phát từ bố cục UUID thời gian truyền thống. Không được suy ra rằng mọi version đều lưu timestamp, clock sequence hoặc node theo cùng ý nghĩa. UUIDv4 dùng phần lớn bit cho dữ liệu ngẫu nhiên; UUIDv7 dùng phần đầu cho timestamp Unix milliseconds.

Hai nhóm bit điều khiển cần nhận diện:

- **Version:** 4 bit tại vị trí version nibble trong trường thứ ba của dạng canonical.
- **Variant:** các bit cao của trường thứ tư; RFC variant dùng mẫu bit bắt đầu bằng `10`.

Version cho biết cách diễn giải cấu trúc UUID. Variant cho biết họ bố cục/chuẩn UUID được sử dụng. Không nhầm variant với version.

## 3. Variant là gì?

Variant xác định cách diễn giải các bit trong UUID. Java `UUID.variant()` trả về một số nguyên đại diện cho variant:

| Giá trị trả về | Ý nghĩa |
| ---: | --- |
| `0` | Reserved for NCS backward compatibility |
| `2` | Variant theo chuẩn IETF UUID (RFC 9562, kế thừa RFC 4122) |
| `6` | Reserved for Microsoft compatibility |
| `7` | Reserved for future definition |

Trong ứng dụng Java hiện đại, UUID được tạo bằng `UUID.randomUUID()` thuộc IETF variant và `variant()` trả về `2`.

Phần lớn hệ thống ứng dụng nên làm việc với IETF variant. Các variant còn lại chủ yếu quan trọng khi đọc dữ liệu tương thích từ hệ thống cũ hoặc định dạng chuyên biệt. Không tự gán ý nghĩa version của RFC cho một UUID thuộc variant khác.

## 4. Version là gì?

Version là 4 bit mô tả cách tạo UUID và ý nghĩa các trường. RFC 9562 là chuẩn hiện hành thay thế RFC 4122, duy trì các định dạng quen thuộc và bổ sung những lựa chọn phù hợp hơn cho hệ thống hiện đại.

Các version quan trọng:

| Version | Cách tạo/ý nghĩa chính | Khi cân nhắc |
| --- | --- | --- |
| 1 | Dựa trên timestamp và node/clock sequence | Chủ yếu để tương thích dữ liệu hiện hữu; có thể làm lộ thông tin node |
| 3 | Name-based, dùng MD5 | Tương thích hệ thống deterministic ID đã triển khai |
| 4 | Dựa trên dữ liệu ngẫu nhiên | Lựa chọn tổng quát cho ID không cần sắp xếp theo thời gian |
| 5 | Name-based, dùng SHA-1 | Tương thích hệ thống deterministic ID đã triển khai |
| 6 | Timestamp-based, sắp xếp lại trường thời gian của họ v1 | Hệ thống cần thứ tự thời gian và tương thích kiểu dữ liệu này |
| 7 | Timestamp Unix milliseconds ở phần đầu, phần còn lại có dữ liệu ngẫu nhiên/đơn điệu | ID mới cần tính sắp xếp theo thời gian và locality tốt hơn |
| 8 | Bố cục tùy chỉnh theo quy ước được thống nhất | Hệ thống có yêu cầu riêng và kiểm soát được quy tắc liên thông |

Không có một version tốt nhất cho mọi ứng dụng. Chọn theo nhu cầu về tính ngẫu nhiên, thứ tự thời gian, khả năng tái tạo ID, quyền riêng tư, tương thích và cách lưu trữ.

## 5. UUIDv4: định danh ngẫu nhiên

UUIDv4 dành phần lớn 128 bit cho dữ liệu ngẫu nhiên:

- 4 bit được dành cho version `0100`.
- 2 bit variant theo IETF là `10`.
- Còn lại 122 bit là dữ liệu ngẫu nhiên.

Trong Java:

```java
import java.util.UUID;

UUID id = UUID.randomUUID();

System.out.println(id);
System.out.println(id.version()); // 4
System.out.println(id.variant()); // 2
```

`UUID.randomUUID()` tạo UUID version 4 bằng bộ sinh số giả ngẫu nhiên mạnh về mặt mật mã theo hợp đồng API Java. Đây là lựa chọn tiện lợi cho ID phân tán khi không cần thông tin thời gian nằm trong ID.

Vì có 122 bit ngẫu nhiên, xác suất va chạm rất thấp trong các quy mô sử dụng thông thường, nhưng không bằng zero. Hệ thống vẫn phải đặt unique constraint ở cơ sở dữ liệu hoặc có cơ chế phát hiện và xử lý va chạm.

UUIDv4 không mã hóa dữ liệu nghiệp vụ. Không thể suy ra tên người dùng, loại bản ghi hoặc quyền truy cập từ các bit ngẫu nhiên.

## 6. UUIDv7: định danh có thứ tự thời gian

UUIDv7 được RFC 9562 chuẩn hóa để có thứ tự gần theo thời gian tạo. Cấu trúc chính:

| Thành phần | Độ rộng |
| --- | ---: |
| Unix timestamp tính bằng milliseconds | 48 bit |
| Version | 4 bit |
| `rand_a` | 12 bit |
| Variant | 2 bit |
| `rand_b` | 62 bit |

Timestamp nằm ở phần đầu của UUID, vì vậy các UUIDv7 được mã hóa theo thứ tự byte/canonical có xu hướng sắp xếp gần theo thời gian. Các bit còn lại cung cấp tính duy nhất xác suất; một generator có thể dùng bộ đếm hoặc chiến lược monotonic để cải thiện thứ tự khi tạo nhiều UUID trong cùng một millisecond.

Ưu điểm thường gặp:

- Có thể sắp xếp gần theo thời gian tạo mà không cần thêm cột timestamp để có thứ tự sơ bộ.
- Có thể cải thiện locality khi insert vào B-tree so với UUIDv4 phân bố ngẫu nhiên.
- Không cần dùng node identifier kiểu địa chỉ phần cứng.

Giới hạn:

- Timestamp làm lộ gần đúng thời điểm tạo ID.
- Thứ tự trong cùng millisecond phụ thuộc chiến lược generator.
- Đồng hồ hệ thống lệch hoặc lùi có thể ảnh hưởng thứ tự.
- Không bảo đảm thứ tự toàn cục tuyệt đối giữa nhiều máy.
- Vẫn có xác suất va chạm; unique constraint vẫn cần thiết.

Java `java.util.UUID` có thể biểu diễn và parse một UUIDv7, nhưng API chuẩn `UUID.randomUUID()` tạo UUIDv4. Không giả định `UUID.timestamp()` đọc timestamp của UUIDv7; phương thức đó dành cho version 1. Nếu hệ thống cần tạo UUIDv7, sử dụng generator tương thích RFC 9562 đã được kiểm chứng hoặc triển khai đúng đặc tả và kiểm thử interoperability.

## 7. Name-based UUID: version 3 và 5

UUIDv3 và UUIDv5 được tạo từ namespace và tên. Cùng namespace và cùng chuỗi byte tên theo cùng một quy tắc sẽ cho cùng một UUID. Tính deterministic này hữu ích khi nhiều hệ thống độc lập cần tái tạo cùng một ID.

- UUIDv3 sử dụng MD5.
- UUIDv5 sử dụng SHA-1.

Các thuật toán hash này được giữ trong chuẩn vì tương thích và định danh deterministic. Không dùng chúng như chữ ký số, mật khẩu, secret token hoặc bằng chứng xác thực. Nếu cần thiết kế định danh deterministic mới với yêu cầu mật mã riêng, phải chọn chuẩn/thuật toán phù hợp và thống nhất định dạng giữa các hệ thống.

Java cung cấp `UUID.nameUUIDFromBytes(byte[])`, tạo UUID version 3:

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

byte[] nameBytes = "customer:42".getBytes(StandardCharsets.UTF_8);
UUID deterministicId = UUID.nameUUIDFromBytes(nameBytes);

System.out.println(deterministicId.version()); // 3
```

API này hash mảng byte được truyền vào; nó không tự nhận namespace riêng. Nếu cần tuân thủ một quy ước name-based UUID theo RFC, caller phải tạo đúng byte sequence chứa namespace và tên theo quy tắc đã thống nhất. Đừng để hai dịch vụ dùng encoding hoặc cách chuẩn hóa tên khác nhau rồi mong nhận cùng UUID.

Java SE không có phương thức `nameUUIDFromBytes` riêng cho UUIDv5. Nếu cần UUIDv5, dùng thư viện hỗ trợ RFC 9562/RFC 4122 và xác minh kết quả bằng test vector chung.

## 8. UUIDv1, v6 và quyền riêng tư

UUIDv1 kết hợp timestamp, clock sequence và node identifier. Trong nhiều triển khai truyền thống, node có thể dựa trên địa chỉ MAC hoặc một giá trị thay thế. Vì vậy UUIDv1 có thể tiết lộ thông tin về thời điểm tạo và định danh node.

UUIDv6 sắp xếp lại phần timestamp của họ UUIDv1 để phù hợp hơn với thứ tự từ điển và lưu trữ. Dù cải thiện khả năng sắp xếp, nó vẫn thuộc họ time-based; không nên chọn chỉ vì nhìn thấy UUID có thứ tự.

Đối với hệ thống mới:

- Cân nhắc UUIDv4 nếu cần ID ngẫu nhiên và không muốn timestamp nằm trong ID.
- Cân nhắc UUIDv7 nếu cần tính sắp xếp theo thời gian và chấp nhận việc lộ gần đúng thời điểm tạo.
- Chỉ dùng v1/v6 khi có yêu cầu tương thích hoặc đặc tính time-based đã được đánh giá.
- Không đưa UUID vào log công khai nếu nó có thể giúp liên kết hoạt động của cùng một tài nguyên ngoài phạm vi cần thiết.

UUID không tự mã hóa hay bảo vệ dữ liệu gắn với nó. Quyền truy cập phải được xác thực và phân quyền ở tầng ứng dụng.

## 9. Version 8 và quy ước tùy chỉnh

UUIDv8 dành cho bố cục tùy chỉnh theo quy ước riêng, trong khi vẫn giữ các bit version và variant cần thiết để nhận diện UUID. Nó phù hợp khi tổ chức có yêu cầu đặc thù mà các version chuẩn khác không đáp ứng.

Một UUIDv8 chỉ liên thông tốt nếu các bên thống nhất:

- Ý nghĩa từng bit và thứ tự byte.
- Cách tạo giá trị và nguồn entropy.
- Cách kiểm tra version/variant.
- Cách xử lý collision.
- Cách parse, hiển thị và lưu trữ.
- Quy tắc nâng phiên bản và tương thích dữ liệu.

Không tự lấy các bit chưa dùng của UUIDv4 hoặc UUIDv7 để nhét dữ liệu riêng. Nếu cần custom layout, tuân thủ cấu trúc v8 của RFC 9562 và công bố specification của hệ thống.

## 10. Đọc version và variant bằng java.util.UUID

`java.util.UUID` là kiểu immutable đại diện cho 128 bit. Có thể đọc version và variant mà không cần tự cắt chuỗi:

```java
import java.util.UUID;

UUID id = UUID.fromString("f47ac10b-58cc-4372-a567-0e02b2c3d479");

int version = id.version(); // 4
int variant = id.variant(); // 2

long mostSignificant = id.getMostSignificantBits();
long leastSignificant = id.getLeastSignificantBits();

System.out.println("version=" + version);
System.out.println("variant=" + variant);
```

Hai phương thức `getMostSignificantBits()` và `getLeastSignificantBits()` trả về hai nửa 64 bit. Có thể dựng lại UUID từ chúng:

```java
UUID restored = new UUID(
        id.getMostSignificantBits(),
        id.getLeastSignificantBits());

System.out.println(id.equals(restored)); // true
```

Nên dùng API `version()` và `variant()` thay vì tự parse ký tự thứ 15 hoặc 20 trong chuỗi. Nếu xử lý dạng byte, cần thống nhất thứ tự byte với hệ thống khác.

## 11. Những API UUID cần hiểu đúng

| API | Tác dụng | Lưu ý |
| --- | --- | --- |
| `UUID.randomUUID()` | Tạo UUIDv4 ngẫu nhiên | Không tạo UUIDv7 |
| `UUID.nameUUIDFromBytes(bytes)` | Tạo UUIDv3 từ byte array | Không tự thêm namespace |
| `UUID.fromString(text)` | Parse dạng chuỗi UUID | Chuỗi không hợp lệ làm phát sinh `IllegalArgumentException` |
| `uuid.toString()` | Trả về dạng canonical | Phù hợp log, cấu hình và trao đổi văn bản |
| `uuid.version()` | Lấy version nibble | Không xác thực toàn bộ semantics riêng của version |
| `uuid.variant()` | Lấy variant | Giá trị `2` là IETF variant |
| `uuid.getMostSignificantBits()` | Lấy 64 bit cao | Không tự diễn giải thành timestamp nếu chưa biết version |
| `uuid.getLeastSignificantBits()` | Lấy 64 bit thấp | Không tự diễn giải thành node nếu chưa biết version |
| `uuid.equals()` / `hashCode()` | So sánh và dùng trong collection | Phù hợp làm key của Map/Set |
| `uuid.compareTo()` | So sánh hai UUID | Không dùng như cam kết thứ tự thời gian giữa mọi version |

Các phương thức `timestamp()`, `clockSequence()` và `node()` chỉ có ý nghĩa với UUIDv1 theo hợp đồng API. Gọi chúng với version không hỗ trợ sẽ ném `UnsupportedOperationException`. Đặc biệt, không dùng `timestamp()` để đọc timestamp 48 bit của UUIDv7.

## 12. Kiểm tra đầu vào và xử lý UUID không hợp lệ

Khi nhận UUID từ HTTP request, message hoặc file, parse một lần ở biên hệ thống và chuyển sang kiểu `UUID`:

```java
import java.util.UUID;

static UUID parseId(String input) {
    try {
        return UUID.fromString(input);
    } catch (IllegalArgumentException ex) {
        throw new IllegalArgumentException("Invalid UUID", ex);
    }
}
```

Nếu giao thức yêu cầu đúng dạng canonical 36 ký tự, kiểm tra định dạng theo hợp đồng giao thức trước hoặc sau parse. Không dựa vào việc parser chấp nhận một chuỗi để kết luận chuỗi đó đã được chuẩn hóa đúng quy ước của hệ thống.

Không tự sửa chuỗi UUID bằng cách xóa mọi ký tự không phải hex. Cách đó có thể biến input sai thành một ID khác và làm che khuất lỗi hoặc hành vi giả mạo.

Sau khi parse:

- Dùng `UUID.equals()` để so sánh giá trị.
- Dùng UUID làm khóa Map/Set nếu cần.
- Xác thực quyền sở hữu tài nguyên ở tầng nghiệp vụ.
- Không xem việc parse thành công là bằng chứng người gửi được quyền truy cập ID đó.

## 13. Collision, tính duy nhất và bảo mật

UUID thường được gọi là định danh duy nhất, nhưng với các version dựa trên random/hash, tính duy nhất là xác suất hoặc phụ thuộc quy tắc tạo. Nó không phải bảo đảm toán học rằng không bao giờ trùng.

Với UUIDv4 có 122 bit ngẫu nhiên, số lượng giá trị có thể tạo là rất lớn. Xác suất collision theo birthday bound tăng xấp xỉ theo bình phương số UUID đã tạo, nhưng vẫn cực nhỏ trong quy mô phổ biến. Dù vậy:

- Đặt unique constraint cho cột UUID trong database.
- Khi insert bị vi phạm unique constraint, xử lý như collision và tạo ID khác nếu nghiệp vụ cho phép.
- Không dùng timestamp đơn lẻ hoặc bộ đếm không đồng bộ làm nguồn duy nhất cho ID phân tán.
- Với UUIDv7, bảo đảm generator xử lý nhiều ID trong cùng millisecond và tình huống đồng hồ lùi theo đặc tả/thư viện đang dùng.

UUID cũng không mặc nhiên là bearer credential:

- UUIDv4 khó đoán hơn ID tuần tự, nhưng ID vẫn có thể bị lộ qua URL, log, referrer hoặc telemetry.
- UUIDv7 để lộ gần đúng thời gian tạo.
- UUIDv1 có thể để lộ node identifier và thời gian.
- UUIDv3/v5 có tính deterministic; người biết namespace và tên có thể tái tạo ID.

Nếu cần token xác thực, dùng cơ chế token có entropy, thời hạn, phạm vi và quy trình thu hồi phù hợp; không dựa vào việc ID có 128 bit để thay thế authorization.

## 14. Chọn cách lưu UUID trong database và message

UUID có thể được lưu dưới dạng 16 byte hoặc dạng văn bản canonical 36 ký tự:

| Cách lưu | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Kiểu UUID native của database | Kiểu dữ liệu rõ, so sánh và index theo semantics database | Cần hỗ trợ từ database/driver |
| Binary 16 byte | Tiết kiệm dung lượng so với text | Phải thống nhất byte order và cách serialize |
| Text canonical 36 ký tự | Dễ đọc, debug và trao đổi | Tốn dung lượng và index lớn hơn binary |

Trong hệ thống có lưu lượng lớn, chọn kiểu native UUID hoặc binary 16 byte thường giúp giảm kích thước lưu trữ/index. Với API và log, dạng canonical dễ trao đổi hơn.

Không chuyển giữa các dạng binary bằng cách tự đảo byte theo quy ước của một thư viện cụ thể. Các hệ thống phải thống nhất byte order và test vector để cùng đọc ra một UUID.

Về locality của index:

- UUIDv4 phân bố ngẫu nhiên, có thể làm insert vào B-tree phân tán nhiều vùng index.
- UUIDv7 có phần đầu theo timestamp, thường tạo locality tốt hơn cho dữ liệu mới.
- UUIDv7 vẫn có thể tạo hotspot theo thời gian và làm lộ thời điểm tạo.

Chọn theo workload, kích thước index, tốc độ insert, nhu cầu truy vấn và chính sách riêng tư; đo trên database thực tế trước khi quyết định.

## 15. Quy tắc chọn version theo tình huống

| Nhu cầu | Hướng lựa chọn |
| --- | --- |
| ID ngẫu nhiên, không cần thứ tự thời gian | UUIDv4 |
| ID gần theo thứ tự tạo, cần locality cho index | UUIDv7 |
| Tái tạo ID ổn định từ namespace và tên theo hệ thống đã có | Duy trì version 3/5 theo quy ước hiện hữu |
| Tương thích dữ liệu time-based cũ | Giữ v1/v6 khi có lý do tương thích rõ |
| Bố cục đặc thù đã có specification và nhiều consumer | UUIDv8 |
| Token bí mật hoặc quyền truy cập | Dùng token/authentication design chuyên dụng, không dùng UUID như cơ chế phân quyền |

Đừng chọn version chỉ vì chuỗi nhìn ngẫu nhiên hoặc đẹp. Cần ghi rõ version, generator, quy tắc lưu trữ và cách consumer kiểm tra.

## 16. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Nghĩ mọi UUID đều ngẫu nhiên | v1/v6/v7 có yếu tố thời gian; v3/v5 deterministic | Đọc version trước khi diễn giải |
| Nhầm version với variant | Hai trường bit có vị trí và mục đích khác nhau | Dùng `version()` và `variant()` |
| Coi 128 bit đồng nghĩa không thể collision | UUID random/hash không bảo đảm duy nhất tuyệt đối | Dùng unique constraint và xử lý va chạm |
| Dùng `timestamp()` cho UUIDv7 | API timestamp của Java UUID dành cho v1 | Parse theo đặc tả v7 hoặc dùng thư viện tương thích |
| Nghĩ `randomUUID()` tạo v7 | API này tạo version 4 | Chọn generator v7 riêng nếu cần |
| Dùng UUID như secret token | ID có thể bị lộ và không có expiry/scope | Dùng cơ chế credential chuyên dụng |
| Dùng v1 mà không đánh giá privacy | Có thể lộ node/time | Cân nhắc v4/v7 theo yêu cầu |
| Dùng v3/v5 như hash bảo mật | MD5/SHA-1 không phải cơ chế xác thực hiện đại | Dùng thuật toán mật mã phù hợp cho mục đích bảo mật |
| Tự sửa chuỗi UUID sai | Có thể biến input thành ID khác | Parse và từ chối input không hợp lệ |
| Giả định UUIDv7 sắp xếp tuyệt đối toàn cụm | Đồng hồ, cùng millisecond và generator nhiều node ảnh hưởng thứ tự | Xem nó là time-ordered gần đúng, không phải global sequence |
| Tự đổi byte order khi serialize | Các hệ thống có thể đọc thành UUID khác | Chuẩn hóa byte order và dùng test vector |

## 17. Bài tập tự kiểm tra

### Bài 1: Độ dài UUID

Một UUID có bao nhiêu bit và dạng canonical có bao nhiêu chữ số hex?

**Đáp án:** 128 bit và 32 chữ số hex, thường được nhóm thành 8-4-4-4-12 với bốn dấu gạch nối.

### Bài 2: Version và variant

`UUID.variant()` trả về `2` biểu thị điều gì?

**Đáp án:** UUID thuộc IETF variant theo họ RFC 9562/RFC 4122; đây không phải UUID version 2.

### Bài 3: UUIDv4

UUIDv4 có bao nhiêu bit ngẫu nhiên sau khi dành bit version và variant?

**Đáp án:** 122 bit ngẫu nhiên.

### Bài 4: UUIDv7

Phần đầu 48 bit của UUIDv7 biểu diễn gì?

**Đáp án:** Unix timestamp tính theo milliseconds. Vì vậy UUIDv7 có thể làm lộ gần đúng thời điểm tạo.

### Bài 5: API Java

`UUID.randomUUID()` tạo version nào? Nếu cần UUIDv7 có thể dùng trực tiếp phương thức này không?

**Đáp án:** Tạo UUIDv4. Cần generator khác tương thích RFC 9562 cho UUIDv7.

### Bài 6: Name-based UUID

Hai hệ thống dùng cùng chuỗi tên nhưng encoding byte khác nhau. Chúng có chắc tạo cùng name-based UUID không?

**Đáp án:** Không. Cần thống nhất namespace, encoding và cách chuẩn hóa byte sequence. `nameUUIDFromBytes` chỉ hash byte array được truyền vào.

### Bài 7: Collision

UUIDv4 có xác suất collision cực thấp. Có cần unique constraint ở database không?

**Đáp án:** Có. Xác suất không phải zero; constraint bảo vệ tính duy nhất ở tầng lưu trữ.

### Bài 8: UUID và bảo mật

Một endpoint trả dữ liệu chỉ dựa vào việc caller biết UUID. Đây có phải authorization an toàn không?

**Đáp án:** Không. UUID là identifier. Phải xác thực caller và kiểm tra quyền truy cập tài nguyên.

## 18. Tài liệu đối chiếu

- [RFC 9562 — Universally Unique IDentifiers (UUIDs)](https://www.rfc-editor.org/rfc/rfc9562): chuẩn UUID hiện hành, layout, variant và các version 1, 3, 4, 5, 6, 7, 8.
- [Java SE 25 API — UUID](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/UUID.html): constructor, randomUUID, nameUUIDFromBytes, parse, version, variant và các trường bit.
- [RFC 9562, UUID Version 4](https://www.rfc-editor.org/rfc/rfc9562#section-5.4): cấu trúc UUID ngẫu nhiên.
- [RFC 9562, UUID Version 7](https://www.rfc-editor.org/rfc/rfc9562#section-5.7): timestamp Unix milliseconds và phần random/monotonic.
- [RFC 9562, UUID Version 8](https://www.rfc-editor.org/rfc/rfc9562#section-5.8): bố cục tùy chỉnh.

**Ghi nhớ:** UUID luôn có 128 bit, nhưng ý nghĩa các bit phụ thuộc version và variant. UUIDv4 phù hợp cho ID ngẫu nhiên; UUIDv7 bổ sung thứ tự gần theo thời gian; v3/v5 tạo ID deterministic; v8 dành cho bố cục tùy chỉnh có specification. Trong Java, dùng `version()`/`variant()` để nhận diện, không suy diễn timestamp hoặc node nếu chưa xác định version. UUID không thay thế unique constraint hay authorization.
