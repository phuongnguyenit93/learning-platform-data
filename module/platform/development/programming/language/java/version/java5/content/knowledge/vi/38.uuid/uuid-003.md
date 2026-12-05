# Tạo UUID ngẫu nhiên bằng randomUUID

## 1. Mục tiêu và phạm vi

UUID (*Universally Unique Identifier*) là định danh 128 bit được thiết kế để có xác suất trùng lặp cực thấp khi nhiều tiến trình hoặc hệ thống độc lập cùng tạo ID. Java cung cấp lớp `java.util.UUID` từ Java 5; factory `UUID.randomUUID()` tạo UUID ngẫu nhiên kiểu version 4 (UUIDv4).

Trong module `JAVA_VERSION_JAVA5`, bài học đặt API này trong bối cảnh hiện đại: cách tạo ID, kiểm tra và chuyển đổi biểu diễn, lưu trữ, xử lý xác suất va chạm và chọn đúng loại UUID cho yêu cầu ứng dụng. `UUID.randomUUID()` vẫn là API chuẩn, gọn và áp dụng được trong Java hiện nay.

Sau bài học, bạn có thể:

1. Tạo UUIDv4 bằng một lời gọi `UUID.randomUUID()`.
2. Hiểu cấu trúc 128 bit, version, variant và dạng chuỗi chuẩn.
3. Dùng `UUID` như một kiểu dữ liệu trong domain thay vì xử lý ID như chuỗi tùy tiện.
4. Parse, xác thực và lưu UUID đúng cách.
5. Đánh giá xác suất va chạm mà không nhầm “rất khó trùng” với “không thể trùng”.
6. Tránh các lỗi về vòng đời ID, bảo mật, thứ tự sắp xếp và kiểm thử.
7. Phân biệt UUIDv4 với UUIDv7 trong các JDK hiện đại.

## 2. Tạo UUID ngẫu nhiên với randomUUID()

Cách sử dụng cơ bản chỉ cần import `java.util.UUID` và gọi factory tĩnh:

```java
import java.util.UUID;

public class UuidDemo {
    public static void main(String[] args) {
        UUID id = UUID.randomUUID();

        System.out.println(id);
        System.out.println("version = " + id.version());
        System.out.println("variant = " + id.variant());
    }
}
```

Một kết quả có thể có:

```text
8b6f7c2a-9d14-4e51-8c32-4b5a6d7e8f90
version = 4
variant = 2
```

Giá trị cụ thể thay đổi ở mỗi lần chạy. Ví dụ chỉ minh họa hình thức; không dùng một UUID cố định trong tài liệu như thể đó là kết quả bắt buộc.

`UUID.randomUUID()` có các đặc điểm quan trọng:

- Trả về một đối tượng `UUID` mới, bất biến.
- Sinh UUID kiểu version 4, tức UUID được tạo từ dữ liệu giả ngẫu nhiên.
- Java API quy định nguồn sinh là bộ sinh số giả ngẫu nhiên mạnh về mặt mật mã (*cryptographically strong pseudo random number generator*).
- Không cần tự ghép timestamp, số thứ tự, địa chỉ máy hay các đoạn random.
- Không nhận tham số và không cần đăng ký một bộ đếm ID dùng chung giữa các tiến trình.

API này có từ Java 5 (Java 1.5), vì vậy có thể dùng trong code nền tảng Java 5 trở lên. Trong ứng dụng hiện đại, vẫn nên giữ kiểu `UUID` trong domain và chỉ chuyển sang chuỗi ở ranh giới cần biểu diễn văn bản.

## 3. UUID có cấu trúc như thế nào?

Một UUID có độ dài 128 bit, tương đương 16 byte. Dạng văn bản chuẩn thường gồm 32 chữ số hexadecimal chia thành năm nhóm, ngăn cách bằng bốn dấu gạch ngang:

```text
xxxxxxxx-xxxx-Mxxx-Nxxx-xxxxxxxxxxxx
```

- Mỗi ký tự `x` đại diện một chữ số hexadecimal.
- Nhóm thứ ba chứa trường version; với UUIDv4, nibble version là `4`.
- Trường variant xác định cách diễn giải layout. Với variant IETF/RFC 9562 được Java sử dụng, hai bit đầu của trường này là `10`; ký tự hexadecimal tương ứng ở vị trí đầu nhóm thứ tư thuộc `8`, `9`, `a` hoặc `b`.
- Chuỗi do `UUID.toString()` tạo có dạng chữ thường, ví dụ `xxxxxxxx-xxxx-4xxx-8xxx-xxxxxxxxxxxx`.

Dạng chuẩn có 36 ký tự: 32 ký tự hexadecimal và 4 dấu gạch ngang. Dấu gạch ngang chỉ là cách biểu diễn; giá trị UUID bên trong vẫn là 128 bit.

### 3.1. Version và variant không phải một khái niệm

Hai trường này có vai trò khác nhau:

| Trường | Ý nghĩa | Giá trị với UUIDv4 do randomUUID tạo |
| --- | --- | --- |
| Version | Cách UUID được tạo hoặc loại layout theo phiên bản | `4` |
| Variant | Họ layout/diễn giải các bit của UUID | `2` trong API Java |

Không nhầm version 4 với variant 2. Có thể kiểm tra trực tiếp:

```java
UUID id = UUID.randomUUID();

if (id.version() != 4) {
    throw new IllegalStateException("Expected UUID version 4");
}

if (id.variant() != 2) {
    throw new IllegalStateException("Expected IETF UUID variant");
}
```

Các kiểm tra này hữu ích trong test hoặc khi cần xác nhận loại UUID. Chúng không chứng minh một chuỗi do client gửi thực sự được sinh bằng bộ sinh số ngẫu nhiên an toàn; người gửi có thể tự tạo một giá trị mang các bit version/variant tương ứng.

## 4. Vì sao UUIDv4 có 122 bit ngẫu nhiên?

UUID có 128 bit. Với UUIDv4 theo RFC 9562:

- 4 bit được dành cho trường version và được đặt thành giá trị 4.
- 2 bit được dành cho trường variant và được đặt theo layout IETF.
- 122 bit còn lại là dữ liệu ngẫu nhiên hoặc giả ngẫu nhiên.

Vì vậy, không nên mô tả UUIDv4 là có đủ 128 bit ngẫu nhiên. Không gian giá trị ngẫu nhiên hữu hiệu có kích thước \(2^{122}\).

UUIDv4 không mã hóa thời điểm tạo theo cấu trúc của nó. Không thể suy ra timestamp, máy tạo hay thứ tự phát sinh từ một UUIDv4 thông thường. Các bit version/variant là metadata của định dạng, không phải dữ liệu thời gian.

## 5. Dùng UUID làm ID cho đối tượng nghiệp vụ

Một ID nên được tạo một lần cho mỗi thực thể logic và giữ nguyên trong suốt vòng đời của thực thể đó:

```java
import java.util.UUID;

public final class Invoice {
    private final UUID id;
    private final String invoiceNumber;

    public Invoice(String invoiceNumber) {
        this(UUID.randomUUID(), invoiceNumber);
    }

    // Constructor nhận ID có sẵn hữu ích cho việc khôi phục dữ liệu và test.
    public Invoice(UUID id, String invoiceNumber) {
        if (id == null) {
            throw new IllegalArgumentException("id must not be null");
        }
        if (invoiceNumber == null) {
            throw new IllegalArgumentException(
                    "invoiceNumber must not be null");
        }

        this.id = id;
        this.invoiceNumber = invoiceNumber;
    }

    public UUID getId() {
        return id;
    }

    public String getInvoiceNumber() {
        return invoiceNumber;
    }
}
```

Cách tổ chức này giúp:

- ID được tạo đúng một lần khi khởi tạo thực thể.
- Getter chỉ trả lại ID đã có, không sinh ID mới.
- Có thể tái tạo đối tượng từ ID đã đọc trong database.
- Test có thể truyền một UUID xác định thay vì phụ thuộc vào giá trị ngẫu nhiên.
- Kiểu dữ liệu trong domain thể hiện rõ đây là UUID, không phải một chuỗi tùy ý.

Không viết getter như sau:

```java
public UUID getId() {
    return UUID.randomUUID(); // Sai: mỗi lần gọi lại trả một ID khác.
}
```

Cũng không tạo lại ID mỗi lần retry cùng một thao tác logic. Nếu request đã có ID dùng làm khóa idempotency, cần giữ và gửi lại đúng ID đó trong các lần retry.

## 6. Chuyển UUID thành chuỗi và parse ngược lại

### 6.1. toString()

Dùng `toString()` khi cần đưa UUID vào log, JSON, URL, message hoặc giao diện:

```java
UUID id = UUID.randomUUID();
String text = id.toString();

System.out.println(text);
```

Không cần tự viết code nối các nhóm hexadecimal. `toString()` đã cung cấp biểu diễn chuẩn của API.

### 6.2. fromString()

Dùng `UUID.fromString(String)` để tạo lại đối tượng từ biểu diễn chuẩn:

```java
String text = "8b6f7c2a-9d14-4e51-8c32-4b5a6d7e8f90";
UUID id = UUID.fromString(text);

System.out.println(id.equals(UUID.fromString(id.toString())));
```

Nếu chuỗi không phù hợp biểu diễn UUID mà API chấp nhận, phương thức ném `IllegalArgumentException`. Ứng dụng nhận dữ liệu bên ngoài nên bắt lỗi tại ranh giới parse và trả phản hồi validation phù hợp; không để input sai lan thành lỗi xử lý nội bộ.

### 6.3. Kiểm tra biểu diễn canonical và version

Nếu API yêu cầu đúng dạng canonical 8-4-4-4-12, có thể parse rồi so sánh round-trip. Nếu endpoint chỉ chấp nhận UUIDv4 variant IETF, kiểm tra thêm version và variant:

```java
public static UUID parseCanonicalV4(String value) {
    if (value == null) {
        throw new IllegalArgumentException("UUID must not be null");
    }

    UUID id = UUID.fromString(value);

    // Cho phép chữ hexadecimal viết hoa hoặc viết thường,
    // nhưng không chấp nhận dạng rút gọn hay có khoảng trắng.
    if (!id.toString().equalsIgnoreCase(value)) {
        throw new IllegalArgumentException("UUID is not canonical");
    }

    if (id.version() != 4 || id.variant() != 2) {
        throw new IllegalArgumentException("Expected an IETF UUIDv4");
    }

    return id;
}
```

Chỉ áp dụng kiểm tra version 4 nếu contract thực sự yêu cầu UUIDv4. Một API nhận UUID tổng quát có thể hợp lệ khi nhận version khác. Không tự động biến mọi UUID thành UUIDv4 chỉ vì một endpoint khác đang dùng v4.

## 7. Các method thường dùng của java.util.UUID

| Method | Công dụng | Lưu ý |
| --- | --- | --- |
| `randomUUID()` | Tạo UUIDv4 ngẫu nhiên | Factory chính của bài học |
| `fromString(String)` | Parse chuỗi UUID | Có thể ném `IllegalArgumentException` |
| `toString()` | Lấy biểu diễn văn bản | Dạng hexadecimal có dấu gạch ngang |
| `version()` | Đọc version | UUIDv4 trả về 4 |
| `variant()` | Đọc variant | UUID IETF thông thường trả về 2 |
| `equals(Object)` | So sánh giá trị UUID | Không so sánh chuỗi thủ công |
| `hashCode()` | Tính hash code | Hash code không phải ID duy nhất |
| `compareTo(UUID)` | So sánh theo giá trị UUID | Không phải thứ tự thời gian tạo |
| `getMostSignificantBits()` | Lấy 64 bit cao | Chủ yếu hữu ích khi cần biểu diễn nhị phân |
| `getLeastSignificantBits()` | Lấy 64 bit thấp | Chủ yếu hữu ích khi cần biểu diễn nhị phân |

Lớp `UUID` là immutable, implement `Serializable` và `Comparable`. Có thể dùng làm key trong `HashMap` hoặc phần tử trong `HashSet`. Dùng `equals()` để so sánh hai giá trị UUID; không dùng `hashCode()` như một định danh vì hash code có thể trùng.

### 7.1. Không đọc timestamp từ UUIDv4

Các method `timestamp()`, `clockSequence()` và `node()` chỉ có ý nghĩa với UUID time-based version 1 theo hợp đồng API. Gọi các method này trên UUIDv4 sẽ ném `UnsupportedOperationException`.

Không dùng `timestamp()` để đoán thời điểm tạo UUIDv4. Nếu nghiệp vụ cần thời điểm tạo, lưu timestamp thành một trường riêng.

## 8. Xác suất va chạm và tính duy nhất

UUIDv4 có 122 bit ngẫu nhiên, do đó số giá trị có thể có là \(2^{122}\), xấp xỉ \(5.3 \times 10^{36}\). Với `n` UUID được tạo độc lập, khi xác suất va chạm còn nhỏ, xấp xỉ birthday bound là:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2 \cdot 2^{122}}
\]

Ví dụ minh họa:

| Số UUID được tạo | Xác suất va chạm xấp xỉ |
| ---: | ---: |
| \(10^6\) | \(9.4 \times 10^{-26}\) |
| \(10^9\) | \(9.4 \times 10^{-20}\) |
| \(10^{12}\) | \(9.4 \times 10^{-14}\) |

Các con số này là xấp xỉ theo giả định nguồn ngẫu nhiên tốt và các lần tạo độc lập. Chúng cho thấy va chạm rất khó xảy ra trong phần lớn hệ thống, nhưng không biến UUID thành bảo đảm duy nhất tuyệt đối.

### 8.1. Vẫn cần unique constraint

Nếu UUID được dùng làm primary key, hãy khai báo ràng buộc duy nhất ở database. Tính duy nhất cần được bảo vệ tại nơi lưu trữ có thẩm quyền, không chỉ dựa vào xác suất.

Khi insert gặp duplicate key:

1. Xác định constraint nào vi phạm.
2. Nếu đúng là xung đột trên cột UUID do va chạm, có thể sinh UUID mới và thử lại theo chính sách có giới hạn.
3. Nếu xung đột nằm ở mã nghiệp vụ hoặc constraint khác, không được coi đó là va chạm UUID rồi retry mù quáng.
4. Ghi nhận lỗi và dừng nếu số lần thử vượt ngưỡng.

Không tạo UUID theo kiểu `timestamp + counter` hoặc `random + machine id` để cố tự bảo đảm duy nhất; cách đó tạo thêm trạng thái phối hợp và các trường hợp biên mà `randomUUID()` đã tránh được.

## 9. Lưu UUID trong database và truyền qua API

Có ba cách lưu phổ biến, tùy database và driver:

| Cách lưu | Ưu điểm | Điểm cần cân nhắc |
| --- | --- | --- |
| Kiểu UUID native của database | Biểu diễn đúng kiểu, thường gọn hơn chuỗi | Cần driver/ORM hỗ trợ mapping phù hợp |
| Binary 16 byte | Không lưu các dấu gạch ngang, kích thước cố định | Phải thống nhất byte order và mapping |
| Chuỗi canonical 36 ký tự | Dễ đọc, dễ debug và tương thích rộng | Tốn dung lượng hơn binary và cần index theo chuỗi |

Ưu tiên kiểu UUID native nếu database và driver hỗ trợ ổn định. Nếu lưu dạng binary, RFC 9562 quy định thứ tự byte network là big-endian trong trường hợp không có protocol khác quy định; tránh tự tách hai giá trị long rồi ghi theo byte order không thống nhất.

Ở tầng Java, giữ thuộc tính là `UUID` nếu framework/driver hỗ trợ. Chỉ chuyển thành `String` ở boundary như JSON, URL hoặc định dạng văn bản. Contract JSON thường biểu diễn UUID bằng chuỗi canonical; hai phía cần thống nhất cách parse và validation.

Ví dụ payload:

```json
{
  "invoiceId": "8b6f7c2a-9d14-4e51-8c32-4b5a6d7e8f90"
}
```

Không dùng chuỗi UUID làm nơi nhúng thông tin nghiệp vụ, tên người dùng, timestamp hoặc dữ liệu bí mật. UUID là định danh, không phải cấu trúc lưu nhiều thuộc tính.

## 10. UUIDv4 trong hệ thống phân tán

UUIDv4 phù hợp khi nhiều service, node hoặc tiến trình cần tự tạo ID mà không phải gọi một máy chủ cấp số trung tâm:

- Service có thể tạo ID trước khi ghi database.
- Các message có thể mang ID ổn định xuyên qua nhiều thành phần.
- Các batch hoặc worker độc lập có thể tạo ID mà không chia sẻ bộ đếm.
- Khi import dữ liệu từ nhiều nguồn, UUID giảm nhu cầu đổi ID do trùng sequence cục bộ.

Tuy vậy, UUID không giải quyết mọi vấn đề của hệ thống phân tán. Nó không thay thế idempotency key, transaction, kiểm soát truy cập hay cơ chế đồng bộ dữ liệu.

Ví dụ, nếu một message được xử lý lại, consumer nên dùng ID của message hoặc khóa idempotency đã được xác định để nhận diện cùng một thao tác. Không tạo một UUID mới mỗi lần retry rồi coi đó là một thao tác khác nếu nghiệp vụ yêu cầu xử lý đúng một lần.

## 11. UUID là định danh, không tự tạo quyền truy cập

`UUID.randomUUID()` sử dụng bộ sinh số giả ngẫu nhiên mạnh về mặt mật mã theo Java API. Điều đó làm UUIDv4 khó đoán hơn một ID tuần tự đơn giản, nhưng không có nghĩa biết UUID là được phép truy cập tài nguyên.

Các nguyên tắc an toàn:

- Luôn kiểm tra quyền của người gọi đối với tài nguyên sau khi tra cứu theo UUID.
- Không dùng tính khó đoán của ID thay cho authorization.
- Không đưa thông tin nhạy cảm vào UUID hoặc coi UUID là dữ liệu đã mã hóa.
- Hạn chế ghi các token hoặc định danh có khả năng liên kết người dùng vào log công khai.
- Nếu dùng UUID làm bearer secret, phải đánh giá riêng entropy, khả năng lộ qua log/URL/referrer, thời hạn, thu hồi, sử dụng một lần và cách lưu trữ. Với token bảo mật chuyên dụng, nên thiết kế token lifecycle rõ ràng thay vì mặc định một ID nghiệp vụ là token.

Kiểm tra `version() == 4` chỉ kiểm tra các bit version. Nó không xác thực nguồn gốc hoặc chứng minh giá trị được tạo bằng CSPRNG.

## 12. Chọn UUIDv4 hay UUIDv7 trong Java hiện đại?

UUIDv4 và UUIDv7 đều thuộc họ UUID variant IETF, nhưng có mục tiêu khác nhau:

| Tiêu chí | UUIDv4 | UUIDv7 |
| --- | --- | --- |
| Thành phần chính | 122 bit ngẫu nhiên | Timestamp Unix millisecond và phần ngẫu nhiên |
| Thứ tự theo thời gian | Không | Có tính sắp xếp gần theo thời gian |
| Dấu thời gian trong ID | Không | Có |
| Phù hợp | ID ngẫu nhiên, không yêu cầu thứ tự thời gian | ID cần locality/sort gần theo thời điểm tạo |
| API Java | `UUID.randomUUID()` từ Java 5 | `UUID.ofEpochMillis(long)` từ Java 26 |

### 12.1. UUIDv4 vẫn là lựa chọn mặc định tốt khi không cần thứ tự thời gian

`UUID.randomUUID()` không phụ thuộc đồng hồ hệ thống để tạo cấu trúc ID. Các UUID được tạo phân tán không tự sắp xếp theo thời gian. Điều này thường phù hợp cho định danh opaque, nơi yêu cầu chính là xác suất trùng cực thấp.

Một hệ quả là các khóa UUIDv4 phân bố ngẫu nhiên trong index. Với một số database có clustered index, insert ngẫu nhiên có thể làm giảm locality và tăng chi phí page split/cache miss so với khóa gần tuần tự. Cần đo trên workload thực tế trước khi đổi chiến lược khóa.

### 12.2. UUIDv7 với Java 26

Từ Java 26, `java.util.UUID` có factory:

```java
import java.util.UUID;

UUID timeOrderedId = UUID.ofEpochMillis(System.currentTimeMillis());

System.out.println(timeOrderedId);
System.out.println(timeOrderedId.version()); // 7
```

`UUID.ofEpochMillis(long)` tạo UUIDv7 từ timestamp Unix tính bằng millisecond. Timestamp nằm trong 48 bit đầu; version/variant chiếm các bit định dạng; phần còn lại được tạo từ dữ liệu ngẫu nhiên bằng bộ sinh mạnh về mặt mật mã. API này được đánh dấu có từ Java 26.

Phân biệt rõ:

- `UUID.randomUUID()` luôn là factory UUIDv4; nó không tự chuyển sang v7 ở Java 26.
- `UUID.ofEpochMillis(...)` là API khác, tạo UUIDv7.
- Nếu cần monotonicity, caller phải bảo đảm timestamp truyền vào tăng theo chính sách của ứng dụng. Nhiều lần gọi trong cùng một millisecond hoặc đồng hồ lùi không tự động tạo cam kết thứ tự tuyệt đối.
- UUIDv7 để lộ thời điểm tạo gần đúng; cân nhắc yêu cầu riêng tư và threat model.
- Nếu target runtime thấp hơn Java 26, không gọi `ofEpochMillis`. Dùng thư viện UUIDv7 được duy trì và tuân thủ RFC 9562 nếu thật sự cần, thay vì tự viết thuật toán bit-level.

Chọn v4 hay v7 theo yêu cầu về thứ tự, database index và mức độ chấp nhận lộ thời gian. Không thay v4 bằng v7 chỉ vì v7 mới hơn.

## 13. Kiểm thử code sinh UUID

Không kiểm tra một UUID ngẫu nhiên phải bằng một literal cố định. Hãy kiểm tra các thuộc tính được bảo đảm:

```java
import java.util.UUID;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class UuidTest {
    @Test
    void randomUUIDHasExpectedVersionAndVariant() {
        UUID id = UUID.randomUUID();

        assertNotNull(id);
        assertEquals(4, id.version());
        assertEquals(2, id.variant());
        assertEquals(36, id.toString().length());
        assertEquals(id, UUID.fromString(id.toString()));
    }
}
```

Các nhóm kiểm thử nên có:

- UUID do `randomUUID()` tạo có version 4 và variant 2.
- Chuỗi `toString()` parse ngược lại thành cùng giá trị.
- Chuỗi sai định dạng bị từ chối ở boundary.
- Nếu endpoint yêu cầu canonical v4, chuỗi sai version/variant bị từ chối.
- Entity giữ nguyên ID qua getter, serialize và retry.
- Database unique constraint thực sự được áp dụng.
- Hai đối tượng khác nhau không bị so sánh bằng `hashCode()` thay cho `equals()`.

Không viết test khẳng định hai lần gọi randomUUID chắc chắn khác nhau. Xác suất trùng rất nhỏ nhưng hợp đồng đúng không phải là bảo đảm toán học rằng hai lần gọi bất kỳ luôn khác nhau.

Nếu cần test nghiệp vụ với ID cố định, truyền UUID qua constructor hoặc inject một thành phần tạo ID. Tránh mock static factory chỉ để làm test có kết quả xác định nếu constructor injection đã đủ đơn giản.

## 14. Lỗi thường gặp và cách khắc phục

| Lỗi | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| Tự ghép timestamp và số random | Không có bảo đảm uniqueness hoặc phân bố tốt | Dùng `UUID.randomUUID()` |
| Nghĩ UUIDv4 chứa timestamp | V4 là dạng random, không phải time-based | Lưu timestamp riêng hoặc chọn v7 nếu phù hợp |
| Gọi randomUUID trong getter | Mỗi lần đọc trả ID mới | Tạo một lần và lưu vào field |
| Sinh ID mới ở mỗi lần retry | Một thao tác logic bị biến thành nhiều ID | Giữ ID/idempotency key xuyên suốt retry |
| Xem UUID là duy nhất tuyệt đối | Xác suất trùng không bằng zero | Dùng unique constraint và xử lý duplicate |
| Dùng hashCode làm ID | Hash code có thể trùng | Dùng UUID và equals |
| Chấp nhận mọi chuỗi mà không validation | Input lỗi lan vào domain hoặc truy vấn | Parse ở boundary, kiểm tra contract |
| Chỉ kiểm tra version để xác thực nguồn random | Bit version có thể được tự tạo | Kiểm tra quyền và trust boundary độc lập |
| Dùng UUID làm authorization | Biết ID không đồng nghĩa có quyền | Kiểm tra access policy cho từng tài nguyên |
| Gọi timestamp() trên UUIDv4 | Method không có ý nghĩa với v4 | Lưu thời gian riêng |
| Nghĩ compareTo là thứ tự tạo | V4 không mã hóa thời gian | Dùng createdAt hoặc UUIDv7 khi cần |
| Tự serialize hai long mà không quy ước byte order | Các hệ thống có thể đọc khác nhau | Dùng native UUID hoặc chuẩn hóa big-endian |
| Dùng API v7 khi target Java 5/25 | `ofEpochMillis` chỉ có từ Java 26 | Kiểm tra target runtime hoặc chọn thư viện phù hợp |

## 15. Bài tập tự đánh giá

### Bài 1. Tạo ID

Viết một đoạn code tạo UUID ngẫu nhiên và in ra biểu diễn chuẩn.

**Đáp án:** Import `java.util.UUID`, gọi `UUID.randomUUID()` rồi in đối tượng hoặc gọi `toString()`.

### Bài 2. Version và variant

Một UUID sinh bởi `UUID.randomUUID()` có `version()` và `variant()` bằng bao nhiêu?

**Đáp án:** Version bằng 4, variant IETF mà Java sử dụng có giá trị 2.

### Bài 3. Dạng văn bản

Vì sao chuỗi UUID chuẩn có 36 ký tự thay vì 32?

**Đáp án:** 32 ký tự hexadecimal được chia thành năm nhóm và ngăn cách bằng bốn dấu gạch ngang.

### Bài 4. Parse dữ liệu đầu vào

Phương thức nào chuyển chuỗi thành UUID và exception nào có thể xuất hiện khi chuỗi không hợp lệ?

**Đáp án:** `UUID.fromString(String)`; phương thức ném `IllegalArgumentException` khi chuỗi không phù hợp biểu diễn được chấp nhận.

### Bài 5. Tính duy nhất

UUIDv4 có 128 bit nhưng chỉ có 122 bit ngẫu nhiên. Vì sao?

**Đáp án:** 4 bit được dành cho version và 2 bit cho variant; 122 bit còn lại mang dữ liệu ngẫu nhiên.

### Bài 6. Database

Vì sao vẫn cần unique constraint khi xác suất va chạm UUIDv4 rất nhỏ?

**Đáp án:** Xác suất không bằng zero. Constraint bảo vệ tính duy nhất tại nơi lưu trữ có thẩm quyền và xử lý cả lỗi dữ liệu/ứng dụng khác.

### Bài 7. Retry

Một request tạo hóa đơn được retry do timeout. Có nên tạo UUID mới cho cùng hóa đơn ở lần retry không?

**Đáp án:** Không nếu đó là cùng một thao tác logic. Giữ ID hoặc idempotency key ban đầu để retry không tạo bản ghi trùng.

### Bài 8. Chọn v4 hay v7

Một hệ thống cần khóa có thể sắp xếp gần theo thời gian tạo và đang chạy Java 26. API chuẩn nào tạo UUIDv7?

**Đáp án:** `UUID.ofEpochMillis(long)`. `UUID.randomUUID()` vẫn tạo UUIDv4. Caller cần quản lý timestamp nếu yêu cầu thứ tự tăng nghiêm ngặt.

## 16. Checklist đưa UUID vào production

1. ID có được tạo một lần cho mỗi thực thể logic không?
2. Field domain có dùng kiểu `UUID` thay vì chuỗi tùy tiện không?
3. Có dùng `UUID.randomUUID()` thay cho thuật toán tự ghép ID không?
4. Có hiểu v4 có 122 bit ngẫu nhiên và không mang timestamp không?
5. API nhận chuỗi có parse và validate ở boundary không?
6. Có kiểm tra version/variant chỉ khi contract thực sự yêu cầu không?
7. Database có unique constraint trên khóa UUID không?
8. Retry có giữ nguyên ID/idempotency key của thao tác không?
9. Lưu trữ native UUID, binary hay text đã được chọn theo driver và database chưa?
10. Nếu dùng binary, byte order đã thống nhất chưa?
11. Authorization có độc lập với việc biết UUID không?
12. Có tránh log hoặc công khai các token nhạy cảm không?
13. Test có kiểm tra thuộc tính thay vì literal random cố định không?
14. Có đo tác động của khóa random lên index trước khi tối ưu không?
15. Nếu cần UUIDv7, runtime có hỗ trợ API hoặc thư viện tương thích RFC 9562 không?
16. Nếu cần monotonicity, chính sách timestamp có được bảo đảm ở caller không?

## 17. Kết luận

`UUID.randomUUID()` là factory chuẩn từ Java 5 để tạo UUIDv4. UUID có 128 bit, trong đó v4 có 122 bit ngẫu nhiên và các bit còn lại dành cho version/variant. Java API dùng bộ sinh giả ngẫu nhiên mạnh về mặt mật mã; kết quả là một đối tượng `UUID` immutable có thể dùng trực tiếp trong domain.

Trong production, hãy tạo ID một lần, giữ nguyên qua retry, parse ở boundary, lưu bằng kiểu phù hợp và vẫn đặt unique constraint. UUID là định danh chứ không phải quyền truy cập, timestamp hay cam kết thứ tự tạo. Khi cần thứ tự gần theo thời gian, Java 26 bổ sung `UUID.ofEpochMillis(long)` cho UUIDv7; lựa chọn đó có yêu cầu và trade-off riêng, không làm thay đổi hành vi của `randomUUID()`.

## 18. Tài liệu tham khảo

- [Java SE 26 API — UUID](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/UUID.html): hợp đồng của `UUID`, `randomUUID()`, `fromString()`, version/variant và `ofEpochMillis(long)` (Java 26).
- [RFC 9562 — Universally Unique IDentifiers (UUIDs)](https://www.rfc-editor.org/rfc/rfc9562.html): định dạng 128 bit, variant, version 4, version 7, byte order và cân nhắc bảo mật.
- [Java SE 26 Documentation](https://docs.oracle.com/en/java/javase/26/): tài liệu nền tảng và API Java hiện hành.

**Ghi nhớ:** `UUID.randomUUID()` tạo UUIDv4, không phải UUID có timestamp hoặc ID tuần tự. Hãy dùng UUID như một giá trị định danh bất biến, giữ nguyên qua vòng đời thực thể, bảo vệ unique constraint và kiểm soát quyền truy cập độc lập.
