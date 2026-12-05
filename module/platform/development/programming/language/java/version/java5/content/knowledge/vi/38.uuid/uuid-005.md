# Truy cập hai phần 64 bit của UUID

## 1. UUID gồm 128 bit và Java biểu diễn bằng hai long

UUID (Universally Unique Identifier) là định danh có độ dài 128 bit. Trong Java, lớp `java.util.UUID` biểu diễn 128 bit này bằng hai giá trị `long`:

- `getMostSignificantBits()` trả về 64 bit có trọng số cao.
- `getLeastSignificantBits()` trả về 64 bit có trọng số thấp.

Hai phương thức trả về kiểu `long` có dấu, nhưng khi xử lý UUID cần xem chúng như hai mẫu bit 64 bit. Một nửa có thể được Java diễn giải thành số âm nếu bit cao nhất bằng 1; điều đó không làm thay đổi bit pattern của UUID.

Khả năng truy cập hai nửa 64 bit hữu ích khi lưu trữ, truyền qua giao thức nhị phân, lập chỉ mục, so sánh, ghi log hoặc chuyển đổi UUID giữa dạng văn bản và dạng byte. Các API này có từ Java 5 và vẫn được dùng trong Java hiện đại.

Sau bài học, bạn có thể:

- Lấy hai nửa 64 bit của một UUID.
- Tạo lại UUID từ hai giá trị long.
- Định dạng bit pattern thành chuỗi hex đủ 16 chữ số cho mỗi nửa.
- Trích xuất các trường trong cấu trúc UUID bằng phép dịch bit và mask.
- Chuyển đổi UUID thành 16 byte và ngược lại theo byte order được quy định.
- Tránh nhầm giá trị long âm với dữ liệu UUID bị lỗi hoặc đảo byte.

## 2. Lấy hai phần 64 bit

Ví dụ lấy hai phần từ một UUID có sẵn:

```java
import java.util.UUID;

public class UuidHalvesExample {
    public static void main(String[] args) {
        UUID id = UUID.fromString(
                "00112233-4455-4677-8899-aabbccddeeff");

        long most = id.getMostSignificantBits();
        long least = id.getLeastSignificantBits();

        System.out.printf("most  = %016X%n", most);
        System.out.printf("least = %016X%n", least);
    }
}
```

Kết quả:

```text
most  = 0011223344554677
least = 8899AABBCCDDEEFF
```

Chuỗi UUID chuẩn có dạng năm nhóm hex:

```text
00112233-4455-4677-8899-aabbccddeeff
|       |    |    |    |
32 bit 16 bit 16 bit 16 bit 48 bit
```

Trong cách biểu diễn chuẩn, ba nhóm đầu nằm trong 64 bit có trọng số cao; hai nhóm cuối nằm trong 64 bit có trọng số thấp. Vì vậy, với ví dụ trên:

- Most significant bits: `0011223344554677`.
- Least significant bits: `8899AABBCCDDEEFF`.

Các dấu gạch nối chỉ giúp con người đọc chuỗi UUID. Chúng không phải bit dữ liệu và không được lưu trong hai giá trị long.

## 3. Định dạng long thành 16 chữ số hex

`Long.toHexString(value)` chuyển giá trị long thành chuỗi hex nhưng không thêm số zero ở đầu. Khi ghi log hoặc truyền dữ liệu, nên dùng định dạng cố định 16 chữ số cho mỗi nửa:

```java
long value = 0x00000000000000A5L;

System.out.println(Long.toHexString(value)); // a5
System.out.printf("%016X%n", value);         // 00000000000000A5
```

Với giá trị âm, định dạng hex vẫn thể hiện toàn bộ 64 bit theo two's complement:

```java
long bits = 0x8899AABBCCDDEEFFL;

System.out.println(bits < 0); // true
System.out.printf("%016X%n", bits); // 8899AABBCCDDEEFF
```

Bit cao nhất của mẫu trên bằng 1 nên cùng bit pattern đó được diễn giải là số long âm. Không dùng dấu của long để kết luận nửa UUID hợp lệ hay không. Khi cần giữ nguyên dữ liệu, hãy định dạng đủ 16 chữ số hex hoặc ghi đúng 8 byte của nó.

## 4. Tạo lại UUID từ hai phần 64 bit

Constructor `new UUID(long mostSigBits, long leastSigBits)` nhận đúng hai nửa bit:

```java
UUID original = UUID.fromString(
        "00112233-4455-4677-8899-aabbccddeeff");

long most = original.getMostSignificantBits();
long least = original.getLeastSignificantBits();

UUID restored = new UUID(most, least);

System.out.println(original);
System.out.println(restored);
System.out.println(original.equals(restored)); // true
```

Constructor không tự tạo UUID mới và cũng không xác thực mục đích nghiệp vụ của các bit. Nó ghép nguyên hai mẫu bit thành một UUID. Nếu hai giá trị long được đọc sai thứ tự, đảo byte hoặc cắt mất bit trước khi truyền vào constructor, UUID tạo ra sẽ khác UUID ban đầu.

### 4.1. Round-trip qua hai nửa

Một round-trip đơn giản có thể dùng để kiểm tra việc lưu trữ:

```java
static UUID copyUuid(UUID source) {
    long most = source.getMostSignificantBits();
    long least = source.getLeastSignificantBits();
    return new UUID(most, least);
}
```

Với mọi UUID, kết quả của `copyUuid(source)` phải bằng `source` theo `UUID.equals()`. Đây là phép kiểm tra phù hợp cho logic tách và ghép hai nửa.

## 5. Cấu trúc các trường trong UUID

UUID chuẩn được chia thành các trường có kích thước cố định. Khi nhìn qua hai long, có thể ánh xạ các trường như sau:

| Trường UUID | Độ rộng | Nằm trong |
| --- | ---: | --- |
| time_low | 32 bit | 32 bit cao của most significant bits |
| time_mid | 16 bit | 16 bit tiếp theo của most significant bits |
| time_hi_and_version | 16 bit | 16 bit thấp của most significant bits |
| clock_seq_hi_and_reserved | 8 bit | 8 bit cao của least significant bits |
| clock_seq_low | 8 bit | 8 bit tiếp theo của least significant bits |
| node | 48 bit | 48 bit thấp của least significant bits |

Tên trường bắt nguồn từ cấu trúc UUID truyền thống. Các phiên bản UUID hiện đại có thể gán ý nghĩa khác cho một số vùng bit; không được diễn giải mọi UUID như UUID time-based đời cũ.

Có thể trích xuất các trường bit bằng unsigned shift và mask:

```java
UUID id = UUID.fromString(
        "00112233-4455-4677-8899-aabbccddeeff");

long most = id.getMostSignificantBits();
long least = id.getLeastSignificantBits();

long timeLow = (most >>> 32) & 0xFFFFFFFFL;
long timeMid = (most >>> 16) & 0xFFFFL;
long timeHiAndVersion = most & 0xFFFFL;

long clockSeqHi = (least >>> 56) & 0xFFL;
long clockSeqLow = (least >>> 48) & 0xFFL;
long node = least & 0x0000FFFFFFFFFFFFL;

System.out.printf("time_low             = %08X%n", timeLow);
System.out.printf("time_mid             = %04X%n", timeMid);
System.out.printf("time_hi_and_version  = %04X%n", timeHiAndVersion);
System.out.printf("clock_seq_hi         = %02X%n", clockSeqHi);
System.out.printf("clock_seq_low        = %02X%n", clockSeqLow);
System.out.printf("node                 = %012X%n", node);
```

Kết quả theo chuỗi ví dụ:

```text
time_low             = 00112233
time_mid             = 4455
time_hi_and_version  = 4677
clock_seq_hi         = 88
clock_seq_low        = 99
node                 = AABBCCDDEEFF
```

Sử dụng hậu tố `L` cho các mask long giúp phép toán được thực hiện trên 64 bit. Phép dịch `>>>` là dịch phải không dấu; nó đưa các bit cần lấy về phía thấp mà không sao chép bit dấu.

## 6. Đọc version và variant bằng API

Hai phần long chứa cả các bit version và variant. Với nhu cầu thông thường, nên dùng API của UUID:

- `version()` trả về phiên bản UUID.
- `variant()` trả về biến thể của UUID.

Ví dụ:

```java
UUID id = UUID.fromString(
        "00112233-4455-4677-8899-aabbccddeeff");

System.out.println(id.version()); // 4
System.out.println(id.variant()); // 2
```

Trong cấu trúc UUID này, version nằm ở bốn bit cao của trường `time_hi_and_version` (tức bốn bit từ vị trí 12 đến 15 trong most significant bits). Variant nằm ở các bit cao của least significant bits. Dùng `version()` và `variant()` rõ nghĩa hơn việc lặp lại mask ở nhiều nơi.

Không giả định mọi UUID đều là version 4. Các hệ thống hiện đại có thể dùng những phiên bản khác nhau, ví dụ UUID version 7. Cách diễn giải các bit khác ngoài version/variant phải dựa trên phiên bản UUID và đặc tả tạo UUID tương ứng.

Đặc biệt, không đọc ba trường `time_low`, `time_mid` và `time_hi_and_version` như một timestamp nếu chưa xác nhận phiên bản UUID và quy tắc của phiên bản đó. Các phương thức `timestamp()`, `clockSequence()` và `node()` chỉ có ý nghĩa với loại UUID time-based mà API hỗ trợ; chúng không phải accessor chung cho mọi UUID.

## 7. Chuyển UUID thành mảng 16 byte

Một UUID có đúng 16 byte. Có thể ghi hai nửa long vào `ByteBuffer` theo thứ tự big-endian:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.UUID;

static byte[] toBytes(UUID id) {
    if (id == null) {
        throw new IllegalArgumentException("UUID must not be null");
    }

    ByteBuffer buffer = ByteBuffer.allocate(16);
    buffer.order(ByteOrder.BIG_ENDIAN);
    buffer.putLong(id.getMostSignificantBits());
    buffer.putLong(id.getLeastSignificantBits());
    return buffer.array();
}
```

Với thứ tự này, các byte được ghi từ byte có trọng số cao đến byte có trọng số thấp trong từng long. Mảng kết quả tương ứng với 16 byte của UUID theo thứ tự chuẩn:

```text
00 11 22 33 44 55 46 77 88 99 AA BB CC DD EE FF
```

Khi giao thức hoặc định dạng lưu trữ quy định một thứ tự byte cụ thể, hãy đặt `ByteOrder` tường minh. Đừng dựa vào byte order native của máy.

## 8. Tạo UUID từ mảng 16 byte

Đọc lại hai long theo cùng thứ tự byte rồi gọi constructor:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.UUID;

static UUID fromBytes(byte[] bytes) {
    if (bytes == null || bytes.length != 16) {
        throw new IllegalArgumentException(
                "UUID must contain exactly 16 bytes");
    }

    ByteBuffer buffer = ByteBuffer.wrap(bytes);
    buffer.order(ByteOrder.BIG_ENDIAN);

    long most = buffer.getLong();
    long least = buffer.getLong();
    return new UUID(most, least);
}
```

Kiểm tra độ dài là cần thiết để tránh đọc thiếu hoặc đọc thừa dữ liệu. Trong giao thức có offset hoặc nhiều trường liên tiếp, cần tạo slice hoặc thiết lập position/limit phù hợp trước khi đọc; không được mặc định toàn bộ buffer chỉ chứa UUID.

Có thể kiểm tra round-trip:

```java
UUID original = UUID.fromString(
        "00112233-4455-4677-8899-aabbccddeeff");

byte[] bytes = toBytes(original);
UUID restored = fromBytes(bytes);

System.out.println(original.equals(restored)); // true
```

Trong ví dụ này `toBytes()` là hàm chuyển đổi ở phần trước. Hai phía phải thống nhất cùng một byte order. Nếu ghi big-endian rồi đọc little-endian, hai nửa long sẽ bị đảo byte và UUID không còn giống ban đầu.

## 9. Chuyển đổi thủ công giữa hai long và byte

Nếu cần làm việc với byte array mà không dùng ByteBuffer, có thể trích xuất từng byte bằng dịch phải không dấu và mask:

```java
static void writeLongBigEndian(long value, byte[] target, int offset) {
    for (int i = 7; i >= 0; i--) {
        target[offset + (7 - i)] = (byte) (value >>> (i * 8));
    }
}

static long readLongBigEndian(byte[] source, int offset) {
    long value = 0L;
    for (int i = 0; i < 8; i++) {
        value = (value << 8) | (source[offset + i] & 0xFFL);
    }
    return value;
}
```

Khi đọc byte, `source[offset + i]` là kiểu byte có dấu trong Java. Mask `0xFFL` biến giá trị thành byte không dấu trước khi ghép vào long. Khi ghi, phép dịch và ép kiểu byte lấy đúng 8 bit thấp ở mỗi lượt.

Trong ứng dụng thông thường, `ByteBuffer` dễ đọc và ít lỗi hơn. Hàm thủ công chỉ hữu ích khi cần kiểm soát định dạng byte hoặc học cách ghép bit.

## 10. Không nhầm hai nửa UUID với hai số nghiệp vụ

Hai giá trị long là cách lưu bit pattern 128 bit, không phải hai số độc lập có ý nghĩa nghiệp vụ. Một nửa có thể âm do bit cao nhất bằng 1; phép cộng, trừ hoặc so sánh số học trên hai nửa không tạo ra phép toán UUID có ý nghĩa.

Không nên:

- Coi most significant bits là timestamp cho mọi UUID.
- Coi least significant bits luôn là node hoặc địa chỉ phần cứng.
- Dùng phép so sánh số học hai long để thay cho `UUID.compareTo()`.
- Bỏ số zero đầu khi serialize thành chuỗi hex độ rộng cố định.
- Đổi byte order một nửa mà không đổi nửa còn lại theo cùng hợp đồng.
- Tự sửa version hoặc variant bits sau khi UUID đã được tạo.

Nếu cần so sánh UUID, dùng `equals()` hoặc `compareTo()`. Nếu cần văn bản chuẩn, dùng `toString()`. Nếu cần hai nửa nhị phân, dùng hai getter. Mỗi API thể hiện đúng mục tiêu và tránh tự định nghĩa lại quy tắc.

## 11. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Nghĩ getter trả về số dương | `long` có dấu, bit cao nhất có thể bằng 1 | Xem giá trị như bit pattern 64 bit |
| Dùng `Long.toHexString()` rồi bỏ qua zero đầu | Hàm không pad đủ 16 chữ số | Dùng `%016X` khi cần biểu diễn cố định |
| Ghép ngược thứ tự hai long | Nhầm most/least significant bits | Giữ đúng thứ tự constructor và getter |
| Đảo byte trước khi gọi constructor mà không có lý do | Thay đổi bit pattern UUID | Thống nhất byte order ở tầng serialization |
| Đọc mảng có độ dài khác 16 | UUID cần đúng 128 bit | Kiểm tra độ dài trước khi đọc |
| Dùng phép dịch có dấu | Bit dấu được sao chép khi dịch phải | Dùng `>>>` khi trích xuất trường bit |
| Dùng mask int cho trường long | Có thể mất bit cao hoặc sign extension | Dùng literal long như `0xFFFFL` và `0xFFFFFFFFL` |
| Diễn giải trường time theo mọi UUID version | Layout có thể mang ý nghĩa khác giữa phiên bản | Kiểm tra version và đặc tả UUID |
| Dùng node/clock sequence như thuộc tính luôn tồn tại | Không phải mọi version đều có semantics đó | Dùng accessor chỉ khi UUID version phù hợp |
| Dùng hai long như hai số để cộng/trừ | Chúng là hai nửa của một định danh | Dùng API UUID cho so sánh và chuyển đổi |

## 12. Bài tập tự kiểm tra

1. Lấy hai nửa 64 bit của một UUID bằng hai getter nào?
2. Vì sao một trong hai giá trị long có thể âm mà UUID vẫn hợp lệ?
3. Định dạng một long thành đúng 16 chữ số hex bằng Formatter.
4. Tạo UUID mới từ hai nửa đã lấy và kiểm tra bằng equals().
5. Trích xuất time_low, time_mid và time_hi_and_version bằng shift/mask.
6. Trích xuất clock sequence và node từ least significant bits.
7. Dùng version() và variant() thay cho tự đọc các bit tương ứng.
8. Vì sao không được diễn giải trường timestamp của mọi UUID theo cùng cách?
9. Chuyển UUID thành 16 byte bằng ByteBuffer big-endian.
10. Đọc lại 16 byte thành UUID và xác nhận round-trip.
11. Vì sao cần mask byte với 0xFF khi ghép byte thành long?
12. Điều gì xảy ra nếu một phía ghi big-endian còn phía kia đọc little-endian?

## 13. Nguyên tắc áp dụng trong Java hiện đại

- Dùng `getMostSignificantBits()` và `getLeastSignificantBits()` để truy cập nguyên vẹn 128 bit UUID.
- Dùng constructor `UUID(long, long)` để tái tạo UUID từ hai nửa.
- Xem long là bit pattern có độ rộng 64 bit; không suy luận tính hợp lệ từ dấu âm/dương.
- Dùng định dạng hex đủ 16 chữ số cho mỗi nửa khi ghi log hoặc trao đổi dạng text nội bộ.
- Dùng shift không dấu và mask long đúng độ rộng khi cần trích xuất trường.
- Ưu tiên `version()` và `variant()` để đọc hai thuộc tính này.
- Không diễn giải timestamp, clock sequence hoặc node nếu chưa xác định UUID version tương ứng.
- Khi chuyển thành byte array, thống nhất thứ tự 16 byte theo đặc tả; dùng ByteBuffer và ByteOrder tường minh.
- Kiểm tra byte array có đúng 16 byte và kiểm thử round-trip sau serialization.
- Dùng `UUID.equals()`, `compareTo()` và `toString()` cho các thao tác định danh ở mức API.

## Tài liệu tham khảo

- [Java SE 25 API – UUID](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/UUID.html) — hai getter 64 bit, constructor, version, variant và chuyển đổi chuỗi.
- [Java SE 25 API – ByteBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html) — đọc/ghi long và quản lý byte order.
- [Java SE 25 API – ByteOrder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteOrder.html) — big-endian và little-endian.
- [RFC 9562 – Universally Unique IDentifiers (UUIDs)](https://www.rfc-editor.org/rfc/rfc9562.html) — cấu trúc UUID 128 bit, các trường, version, variant và thứ tự byte.
