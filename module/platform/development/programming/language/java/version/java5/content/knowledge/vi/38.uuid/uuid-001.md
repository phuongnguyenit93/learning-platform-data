# Cấu trúc định danh UUID 128 bit

UUID (Universally Unique Identifier) là định danh có độ dài 128 bit, thường được dùng để nhận diện bản ghi, tài nguyên hoặc sự kiện trong nhiều tiến trình và hệ thống phân tán. Một UUID có thể được biểu diễn thành chuỗi hexadecimal chuẩn gồm 32 chữ số hex và 4 dấu gạch nối, hoặc thành 16 byte nhị phân.

UUID không chỉ là một số ngẫu nhiên dài. Cấu trúc bit của nó có các trường dành cho version và variant; cách tạo UUID còn quyết định phần bit còn lại mang dữ liệu ngẫu nhiên, timestamp hoặc giá trị băm tên. Hiểu layout 128 bit giúp đọc UUID, kiểm tra loại UUID, chuyển đổi đúng giữa text và binary, và lưu trữ nhất quán giữa Java với database hoặc dịch vụ khác.

Java cung cấp lớp `java.util.UUID` từ Java 5. Các API cơ bản như `randomUUID()`, `fromString()`, `toString()`, `version()` và `variant()` vẫn dùng được trong Java hiện đại.

## 1. UUID có 128 bit

Một UUID có đúng 128 bit, tương đương 16 byte. Khi biểu diễn bằng hexadecimal, mỗi chữ số hex đại diện 4 bit, nên cần 32 chữ số hex:

\[
128\text{ bit} = 16\text{ byte} = 32\text{ hexadecimal digits}
\]

Biểu diễn dạng chuỗi chuẩn có 5 nhóm, phân cách bởi 4 dấu gạch nối:

```text
xxxxxxxx-xxxx-Mxxx-Nxxx-xxxxxxxxxxxx
```

Ví dụ:

```text
123e4567-e89b-42d3-a456-426614174000
```

Các nhóm có độ dài:

| Nhóm | Số chữ số hex | Số bit |
| --- | ---: | ---: |
| Nhóm 1 | 8 | 32 |
| Nhóm 2 | 4 | 16 |
| Nhóm 3 | 4 | 16 |
| Nhóm 4 | 4 | 16 |
| Nhóm 5 | 12 | 48 |
| **Tổng** | **32** | **128** |

Dấu gạch nối chỉ giúp con người đọc và chia trường. Chúng không chiếm bit trong UUID và không được lưu trong dạng binary 16 byte.

## 2. Version và variant nằm ở đâu?

Hai vị trí quan trọng trong UUID theo layout RFC là:

- **Version:** 4 bit cao nhất của nhóm thứ ba trong chuỗi canonical.
- **Variant:** các bit cao nhất của nhóm thứ tư, dùng để xác định layout/nhóm chuẩn UUID.

Có thể nhìn dạng tổng quát:

```text
xxxxxxxx-xxxx-Vxxx-Rxxx-xxxxxxxxxxxx
            ^    ^
            |    +-- Variant field bắt đầu tại bit cao của nhóm 4
            +------- Version nibble (4 bit)
```

Trong chuỗi ví dụ `123e4567-e89b-42d3-a456-426614174000`:

- Chữ số `4` đầu nhóm thứ ba cho biết version 4.
- Chữ số `a` đầu nhóm thứ tư có hai bit cao là `10`, xác định IETF/RFC variant.

Version mô tả cách tạo hoặc bố trí dữ liệu của UUID. Variant mô tả cách diễn giải layout. Hai khái niệm này không thay thế nhau.

### 2.1. Variant phổ biến

Trong API Java, `UUID.variant()` trả về mã variant:

| Giá trị trả về | Ý nghĩa |
| ---: | --- |
| 0 | NCS backward compatibility |
| 2 | IETF variant, dùng cho các UUID theo RFC |
| 6 | Microsoft compatibility |
| 7 | Reserved for future definition |

Ứng dụng hiện đại thường làm việc với IETF variant. Không nên tự suy luận một UUID là hợp lệ chỉ vì chuỗi có đủ 36 ký tự; nếu cần chấp nhận một profile cụ thể, hãy kiểm tra variant và version theo hợp đồng dữ liệu.

### 2.2. Version phổ biến trong hệ thống hiện đại

RFC 9562 mô tả các layout UUID hiện hành. Một số version thường gặp:

| Version | Cách hình thành | Trường hợp sử dụng |
| ---: | --- | --- |
| 3 | Hash tên bằng MD5 cùng namespace | Định danh xác định khi cùng namespace và name |
| 4 | Dữ liệu ngẫu nhiên | Định danh độc lập, không cần thứ tự thời gian |
| 5 | Hash tên bằng SHA-1 cùng namespace | Định danh xác định khi cùng namespace và name |
| 7 | Timestamp Unix milliseconds kết hợp phần dữ liệu còn lại | Định danh có xu hướng sắp xếp theo thời gian tạo |
| 8 | Layout tùy biến theo profile được thỏa thuận | Hệ thống cần định dạng UUID tùy chỉnh theo RFC |

Version 4 và 7 thường được cân nhắc cho định danh mới: v4 ưu tiên ngẫu nhiên; v7 đưa timestamp lên phần đầu để hỗ trợ thứ tự theo thời gian. Version 3 và 5 hữu ích khi cần kết quả xác định từ namespace và tên. Không dùng UUID name-based làm cơ chế xác thực hoặc chữ ký bảo mật.

Lớp UUID có từ Java 5 cung cấp trực tiếp generator v4 và name-based v3. Việc tạo UUID v7 phụ thuộc API của JDK hiện đại hoặc thư viện hỗ trợ RFC 9562; không suy luận rằng mọi runtime Java 5 đều có generator v7 chỉ vì cùng biểu diễn bằng lớp UUID 128 bit.

## 3. Hai nửa 64 bit trong java.util.UUID

Lớp `java.util.UUID` biểu diễn 128 bit qua hai giá trị `long`:

- `getMostSignificantBits()` trả về 64 bit cao.
- `getLeastSignificantBits()` trả về 64 bit thấp.

Hai giá trị này là hai mẫu bit 64 bit. Vì `long` trong Java có dấu, một nửa có thể được in ra như số âm; điều đó không có nghĩa UUID là số âm theo một khái niệm định danh.

Với chuỗi canonical, ranh giới hai nửa nằm sau nhóm thứ ba:

```text
xxxxxxxx-xxxx-xxxx | xxxx-xxxxxxxxxxxx
      64 bit cao   |    64 bit thấp
```

Ví dụ đọc hai nửa:

```java
UUID id = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");

long most = id.getMostSignificantBits();
long least = id.getLeastSignificantBits();

System.out.println(Long.toHexString(most));
System.out.println(Long.toHexString(least));
```

Không dùng phép toán số học như trị tuyệt đối để diễn giải hai giá trị `long`. Hãy coi chúng là bit pattern và dùng phép toán bit hoặc hexadecimal khi cần phân tích.

## 4. Đọc version và variant bằng Java

Các accessor của UUID giúp đọc metadata từ cấu trúc bit mà không cần tự viết mask:

```java
UUID id = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");

System.out.println(id.version()); // 4
System.out.println(id.variant()); // 2
```

`version()` trả version nibble. `variant()` trả mã variant theo quy ước của Java. Hai phương thức chỉ đọc bit đã có; chúng không chứng minh nguồn tạo UUID đáng tin cậy hay UUID không bị giả mạo.

Khi nhận UUID từ bên ngoài, kiểm tra version/variant nếu ứng dụng chỉ chấp nhận một profile. Ví dụ, một trường dữ liệu chỉ được định nghĩa nhận UUID v4 thì không nên âm thầm chấp nhận mọi version khác.

## 5. Tạo và phân tích UUID bằng API Java 5

Lớp `UUID` có từ Java 5. Những API nền tảng vẫn hữu ích:

| API | Công dụng |
| --- | --- |
| `UUID.randomUUID()` | Tạo UUID version 4 bằng nguồn ngẫu nhiên |
| `UUID.nameUUIDFromBytes(byte[])` | Tạo UUID version 3 từ byte của tên |
| `UUID.fromString(String)` | Phân tích biểu diễn UUID dạng chuỗi |
| `uuid.toString()` | Tạo biểu diễn chuỗi canonical |
| `uuid.version()` | Đọc version |
| `uuid.variant()` | Đọc variant |
| `uuid.getMostSignificantBits()` | Lấy 64 bit cao |
| `uuid.getLeastSignificantBits()` | Lấy 64 bit thấp |

Ví dụ tạo UUID v4 và chuyển đổi qua chuỗi:

```java
UUID id = UUID.randomUUID();
String text = id.toString();
UUID parsed = UUID.fromString(text);

System.out.println(id.equals(parsed)); // true
```

`randomUUID()` trả UUID version 4. Phần bit dành cho version và variant được đặt theo layout tương ứng; các bit còn lại được tạo từ nguồn ngẫu nhiên của JDK.

`nameUUIDFromBytes()` tạo UUID version 3 bằng MD5 từ byte đầu vào. Nếu dùng API này, ứng dụng phải tự định nghĩa encoding và cách kết hợp namespace với tên để các hệ thống tạo cùng một kết quả. Không truyền chuỗi theo charset mặc định của máy vì kết quả có thể khác giữa môi trường.

## 6. Cấu trúc UUID version 4

UUID v4 dành phần lớn bit cho dữ liệu ngẫu nhiên:

| Thành phần | Số bit |
| --- | ---: |
| Version | 4 |
| Variant | 2 |
| Bit ngẫu nhiên | 122 |
| **Tổng** | **128** |

Version và variant chiếm 6 bit cố định theo layout; 122 bit còn lại được tạo ngẫu nhiên. Đây là lý do UUID v4 có không gian giá trị rất lớn.

Trong Java:

```java
UUID id = UUID.randomUUID();

if (id.version() != 4) {
    throw new IllegalStateException("Expected UUID v4");
}
```

UUID v4 không mã hóa timestamp có thể đọc trực tiếp trong layout. Không dựa vào thứ tự từ điển của UUID v4 để suy ra thứ tự tạo.

## 7. Cấu trúc UUID version 7

UUID v7 được RFC 9562 định nghĩa cho trường hợp muốn định danh có thứ tự gần với thời gian tạo. Các trường chính:

| Thành phần | Số bit |
| --- | ---: |
| Unix timestamp milliseconds | 48 |
| Version | 4 |
| Rand A | 12 |
| Variant | 2 |
| Rand B | 62 |
| **Tổng** | **128** |

Timestamp 48 bit nằm ở phần đầu của UUID. Vì vậy, khi lưu hoặc so sánh theo byte order chuẩn, UUID v7 có xu hướng sắp xếp theo thời gian. Các bit còn lại có thể chứa dữ liệu ngẫu nhiên hoặc cơ chế tăng đơn điệu theo cách triển khai phù hợp RFC.

Không nên suy luận rằng mọi UUID v7 đều có thứ tự tuyệt đối toàn cục:

- Nhiều UUID có thể được tạo trong cùng một millisecond.
- Đồng hồ hệ thống có thể điều chỉnh hoặc lệch giữa các máy.
- Cách triển khai phần bit còn lại có thể khác nhau.
- Thứ tự commit vào database không nhất thiết trùng thứ tự tạo UUID.

V7 phù hợp khi cần giảm phân tán dữ liệu theo thời gian trong index hoặc hỗ trợ sắp xếp gần thời điểm tạo. Nếu chỉ cần định danh không mang timestamp, UUID v4 vẫn là lựa chọn đơn giản.

## 8. Name-based UUID và namespace

UUID v3 và v5 được tạo từ namespace cùng tên đầu vào. Cùng namespace và cùng chuỗi byte đầu vào sẽ tạo cùng UUID:

- V3 dùng MD5.
- V5 dùng SHA-1.

Đây là đặc tính deterministic, hữu ích khi nhiều hệ thống cần tái tạo cùng định danh từ một tên chuẩn. Nhưng kết quả phụ thuộc chính xác vào byte đầu vào, không chỉ cách hiển thị chuỗi:

```java
static UUID customerId(UUID namespace, String name)
        throws UnsupportedEncodingException {
    byte[] nameBytes = name.getBytes("UTF-8");

    ByteBuffer input = ByteBuffer.allocate(16 + nameBytes.length);
    input.order(ByteOrder.BIG_ENDIAN);
    input.putLong(namespace.getMostSignificantBits());
    input.putLong(namespace.getLeastSignificantBits());
    input.put(nameBytes);

    return UUID.nameUUIDFromBytes(input.array());
}
```

Đoạn code ghép 16 byte của namespace trước byte tên theo thứ tự big-endian, dùng UTF-8 tường minh và khai báo checked exception của `getBytes(String)`. Trong class thực tế cần import `java.io.UnsupportedEncodingException`, `java.nio.ByteBuffer`, `java.nio.ByteOrder` và `java.util.UUID`. Với v3, phương thức chuẩn của Java áp dụng MD5 trên toàn bộ byte đã ghép. Nếu hệ thống cần UUID v5, cần triển khai theo đặc tả hoặc dùng thư viện phù hợp; không thay v5 bằng `nameUUIDFromBytes()` vì phương thức Java này tạo v3.

UUID name-based không phải hash password, token xác thực hoặc MAC. MD5/SHA-1 trong các định dạng name-based phục vụ quy tắc định danh tương thích, không cung cấp tính bí mật hay khả năng chống tấn công cho mục đích bảo mật.

## 9. Chuyển UUID thành 16 byte

Khi truyền qua giao thức nhị phân hoặc lưu cột binary, UUID thường được chuyển thành đúng 16 byte. Hãy xác định byte order rõ ràng. Với thứ tự big-endian, byte có trọng số cao của mỗi nửa `long` được ghi trước:

```java
static byte[] toBytes(UUID uuid) {
    ByteBuffer buffer = ByteBuffer.allocate(16);
    buffer.order(ByteOrder.BIG_ENDIAN);
    buffer.putLong(uuid.getMostSignificantBits());
    buffer.putLong(uuid.getLeastSignificantBits());
    return buffer.array();
}
```

Đọc lại:

```java
static UUID fromBytes(byte[] bytes) {
    if (bytes == null || bytes.length != 16) {
        throw new IllegalArgumentException(
                "A UUID must contain exactly 16 bytes");
    }

    ByteBuffer buffer = ByteBuffer.wrap(bytes);
    buffer.order(ByteOrder.BIG_ENDIAN);

    long most = buffer.getLong();
    long least = buffer.getLong();
    return new UUID(most, least);
}
```

`ByteBuffer` mặc định dùng big-endian, nhưng đặt tường minh giúp hợp đồng byte order dễ đọc và tránh phụ thuộc vào giả định của người bảo trì. Cả hai hàm dùng API có trong Java 5.

### 9.1. Không trộn byte order giữa hệ thống

Một số thư viện hoặc nền tảng có quy ước lưu UUID theo thứ tự byte khác nhau, đặc biệt khi ánh xạ các trường lịch sử thành integer. Nếu Java ghi 16 byte big-endian nhưng dịch vụ khác diễn giải một số trường theo little-endian, cùng một UUID có thể hiển thị thành chuỗi khác.

Hợp đồng tích hợp nên ghi rõ:

- UUID được truyền dưới dạng canonical text hay 16 byte.
- Nếu là binary, byte order của 16 byte.
- Thứ tự hai nửa 64 bit.
- Cách chuyển đổi giữa binary và canonical text.
- Test vector cố định để hai phía xác nhận cùng kết quả.

Không dựa vào tên kiểu GUID hay UUID để đoán byte order của driver hoặc database. Kiểm tra tài liệu của thư viện đang dùng và xác minh bằng test vector.

## 10. Lưu UUID trong database

Các hệ thống lưu UUID theo một trong hai dạng phổ biến:

| Dạng lưu | Kích thước logic | Đặc điểm |
| --- | ---: | --- |
| Binary 16 byte | 16 byte | Gọn, cần thống nhất byte order |
| Canonical text | 36 ký tự | Dễ đọc và trao đổi, tốn dung lượng hơn |

Nếu database có kiểu UUID native, ưu tiên kiểu đó khi driver và hệ sinh thái hỗ trợ đúng semantics. Nếu dùng binary, xác định thứ tự byte; nếu dùng text, thống nhất chữ hoa/chữ thường và canonical format ở biên hệ thống.

UUID v4 phân tán giá trị ngẫu nhiên trên không gian khóa. UUID v7 có phần timestamp đầu nên có thể cải thiện locality của index theo thời gian, nhưng cần đánh giá trên database và workload thật. Không chọn version chỉ dựa trên một giả định chung về hiệu năng.

## 11. Đọc và kiểm tra chuỗi canonical

Chuỗi canonical có 36 ký tự: 32 hex và 4 dấu gạch nối tại các vị trí cố định. Ví dụ:

```java
String text = "123e4567-e89b-42d3-a456-426614174000";
UUID id = UUID.fromString(text);

System.out.println(id.toString());
System.out.println(id.version()); // 4
System.out.println(id.variant()); // 2
```

`fromString()` phân tích biểu diễn UUID theo hợp đồng của JDK. Nếu ứng dụng yêu cầu đầu vào phải đúng canonical form 36 ký tự, có thể kiểm tra dạng chuẩn riêng tại biên API, sau đó parse:

```java
static UUID parseCanonicalUuid(String text) {
    if (text == null || text.length() != 36) {
        throw new IllegalArgumentException("Invalid UUID length");
    }

    UUID id = UUID.fromString(text);
    if (!id.toString().equalsIgnoreCase(text)) {
        throw new IllegalArgumentException("UUID is not canonical");
    }
    return id;
}
```

Kiểm tra này chấp nhận chữ hex hoa hoặc thường nhưng yêu cầu cách nhóm canonical. Nếu giao thức yêu cầu chữ thường tuyệt đối, thay kiểm tra bằng `id.toString().equals(text)`.

## 12. UUID không phải một số nguyên để dùng phép toán tùy ý

UUID có thể được nhìn như 128 bit, nhưng ý nghĩa của nó là định danh. Tránh:

- Cộng hoặc trừ UUID như số thứ tự.
- Cắt một nửa UUID để dùng làm ID mới mà không có đặc tả.
- Dùng một phần UUID làm quyền truy cập.
- Giả định mọi version đều chứa timestamp hoặc dữ liệu ngẫu nhiên.
- So sánh số học trên hai `long` có dấu để thay thế thứ tự UUID đã quy định.

Nếu cần thứ tự, hãy xác định rõ đang so sánh canonical text, 16 byte theo byte order nào, hay một comparator theo cấu trúc version cụ thể. Nếu cần sequence tăng dần, UUID không tự thay thế bộ cấp số thứ tự của database.

## 13. Collision và ý nghĩa của 128 bit

Không gian UUID có `2^128` mẫu bit tổng thể, nhưng một version dành một số bit cho metadata nên số giá trị khả dụng ít hơn. Với UUID v4, 122 bit còn lại là ngẫu nhiên theo layout chuẩn.

Không gian lớn làm xác suất va chạm rất thấp trong các hệ thống thông thường, nhưng không phải bằng không. Hệ thống lưu UUID làm khóa chính vẫn nên có unique constraint và xử lý trường hợp insert trùng khóa bằng cơ chế retry phù hợp.

Độ dài 128 bit cũng không khiến UUID tự động trở thành bí mật. Một định danh có thể được quan sát qua URL, log, telemetry hoặc thông điệp mạng. Quyền truy cập tài nguyên phải được kiểm tra độc lập với việc người gọi có biết UUID hay không.

## 14. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ chuỗi UUID có 36 byte dữ liệu | Nhầm dấu gạch nối với bit định danh | Phân biệt 36 ký tự text với 16 byte binary |
| Nghĩ version và variant là cùng một trường | Đọc sai layout hoặc chấp nhận nhầm profile | Kiểm tra riêng `version()` và `variant()` |
| Nghĩ hai long là hai số có dấu thông thường | Diễn giải sai khi một nửa âm | Coi chúng là bit pattern 64 bit |
| Giả định UUID v4 có timestamp | Suy ra sai thứ tự tạo | V4 dùng bit ngẫu nhiên, không mã hóa timestamp |
| Nghĩ UUID v7 luôn có thứ tự toàn cục tuyệt đối | Sai khi cùng millisecond hoặc clock lệch | Chỉ xem là time-ordered theo thiết kế, không thay sequence |
| Dùng `nameUUIDFromBytes()` để tạo UUID v5 | Tạo version 3 thay vì version 5 | Chọn thuật toán đúng version và đặc tả |
| Dùng charset mặc định cho name-based UUID | Cùng tên có thể thành byte khác nhau giữa máy | Chọn UTF-8 hoặc encoding được đặc tả |
| Không thống nhất byte order | Hai hệ thống đọc ra UUID khác nhau | Quy định big-endian/field order và test vector |
| Dùng UUID làm secret xác thực | Định danh bị lộ có thể bị dùng lại như credential | Dùng token bí mật riêng và authorization |
| Cho rằng 128 bit loại bỏ hoàn toàn collision | Thiếu xử lý unique constraint | Giữ unique constraint và retry có kiểm soát |
| Tin mọi chuỗi parse được đều thuộc version ứng dụng chấp nhận | Nhận nhầm UUID sai profile | Kiểm tra canonical form, variant và version theo contract |

## 15. Bài tập thực hành

### Bài 1 — Kích thước UUID

Một UUID có bao nhiêu bit, bao nhiêu byte và bao nhiêu chữ số hex trong chuỗi canonical?

**Đáp án:** 128 bit, 16 byte, 32 chữ số hex; chuỗi canonical dài 36 ký tự vì có thêm 4 dấu gạch nối.

### Bài 2 — Nhận diện version và variant

Với chuỗi `123e4567-e89b-42d3-a456-426614174000`, version và variant theo Java là gì?

**Đáp án:** version là 4; variant là 2 (IETF/RFC variant).

### Bài 3 — Hai nửa long

Hai phương thức nào của UUID trả về 64 bit cao và 64 bit thấp?

**Đáp án:** `getMostSignificantBits()` trả 64 bit cao; `getLeastSignificantBits()` trả 64 bit thấp.

### Bài 4 — Chuyển sang binary

Một UUID được lưu thành bao nhiêu byte? Vì sao phải quy định byte order?

**Đáp án:** 16 byte. Hai phía cần thống nhất thứ tự byte để cùng tái tạo đúng hai nửa bit và cùng canonical UUID.

### Bài 5 — Version 4

UUID v4 có bao nhiêu bit dành cho phần ngẫu nhiên theo layout chuẩn?

**Đáp án:** 122 bit; 4 bit version và 2 bit variant được dành cho metadata.

### Bài 6 — Version 7

Timestamp của UUID v7 chiếm bao nhiêu bit và nằm ở đâu?

**Đáp án:** 48 bit Unix timestamp milliseconds nằm ở phần đầu UUID, hỗ trợ sắp xếp gần theo thời gian.

### Bài 7 — API Java

`UUID.nameUUIDFromBytes()` tạo loại UUID name-based nào? Nó có phải API tạo v5 không?

**Đáp án:** API này tạo UUID version 3 bằng MD5; không phải API tạo version 5.

### Bài 8 — Xác thực đầu vào

Một endpoint chỉ chấp nhận UUID v4 IETF variant. Cần kiểm tra gì sau khi parse?

**Đáp án:** kiểm tra `version() == 4` và `variant() == 2`, đồng thời áp dụng kiểm tra canonical form nếu hợp đồng API yêu cầu.

## Ghi nhớ

- UUID có 128 bit = 16 byte = 32 chữ số hex; dạng canonical có 36 ký tự vì thêm 4 dấu gạch nối.
- Version nằm ở 4 bit cao của nhóm thứ ba; variant nằm ở các bit cao của nhóm thứ tư.
- `java.util.UUID` biểu diễn 128 bit bằng hai `long`: most significant và least significant.
- `version()` và `variant()` đọc metadata của layout, không xác thực nguồn tạo hoặc quyền truy cập.
- `randomUUID()` tạo UUID v4; `nameUUIDFromBytes()` tạo UUID v3. Không nhầm API v3 với v5.
- UUID v4 có 122 bit ngẫu nhiên; UUID v7 đặt timestamp 48 bit ở đầu và hỗ trợ thứ tự gần theo thời gian.
- Khi chuyển binary, dùng 16 byte và quy định byte order rõ ràng; không giả định mọi driver dùng cùng thứ tự.
- UUID không thay thế sequence nghiệp vụ, credential bí mật hoặc kiểm tra authorization.
- Kiểm tra canonical form, version và variant theo contract; duy trì unique constraint để xử lý collision.
