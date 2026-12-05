# Đảo bit và đảo thứ tự byte

## 1. Hai thao tác khác nhau trên biểu diễn nhị phân

Trong Java, số nguyên nguyên thủy như `int` và `long` có biểu diễn nhị phân với độ rộng cố định. Đôi khi chương trình cần đảo thứ tự các bit hoặc đảo thứ tự các byte trong biểu diễn đó, chẳng hạn khi xử lý giao thức nhị phân, định dạng tệp, checksum, mã hóa bit hoặc thuật toán mức thấp.

Java cung cấp các phương thức chuẩn:

- `Integer.reverse(int)` và `Long.reverse(long)` đảo thứ tự toàn bộ bit của giá trị.
- `Integer.reverseBytes(int)` và `Long.reverseBytes(long)` đảo thứ tự các byte, giữ nguyên thứ tự bit bên trong từng byte.
- `Short.reverseBytes(short)` đảo hai byte của một giá trị short.

Hai nhóm phương thức có mục đích khác nhau. Đảo bit biến bit thấp nhất thành bit cao nhất và ngược lại. Đảo byte chỉ hoán đổi vị trí các nhóm 8 bit. Không nên dùng thay thế cho nhau khi xử lý endianness hoặc định dạng dữ liệu.

Các API này có từ Java 5 và vẫn áp dụng trong Java hiện đại.

## 2. Biểu diễn số nguyên theo bit và byte

Một byte có 8 bit. Các kiểu số nguyên nguyên thủy có độ rộng cố định:

| Kiểu | Độ rộng | Số byte |
| --- | ---: | ---: |
| `short` | 16 bit | 2 |
| `int` | 32 bit | 4 |
| `long` | 64 bit | 8 |

Ví dụ, giá trị int `0x01234567` gồm bốn byte theo thứ tự từ byte có trọng số cao đến byte có trọng số thấp:

```text
Giá trị: 0x01234567

Byte:     01       23       45       67
Bit:    00000001 00100011 01000101 01100111
        byte cao                         byte thấp
```

Trong Java, biểu diễn hex giúp nhìn rõ ranh giới byte hơn số thập phân. `Integer.toHexString()` và `Long.toHexString()` hữu ích để quan sát bit pattern:

```java
int value = 0x01234567;
System.out.println(Integer.toHexString(value)); // 1234567
System.out.printf("%08X%n", value);             // 01234567
```

`toHexString()` không tự thêm các số zero ở đầu. Khi cần biểu diễn đủ 8 chữ số hex cho int hoặc 16 chữ số cho long, dùng định dạng độ rộng cố định như `%08X` và `%016X`.

## 3. Đảo thứ tự toàn bộ bit với Integer.reverse()

`Integer.reverse(int value)` trả về giá trị int có thứ tự 32 bit đảo ngược so với đối số:

- Bit ở vị trí 0 chuyển sang vị trí 31.
- Bit ở vị trí 1 chuyển sang vị trí 30.
- ...
- Bit ở vị trí 31 chuyển sang vị trí 0.

Ví dụ:

```java
int value = 0x01234567;
int reversed = Integer.reverse(value);

System.out.printf("original = %08X%n", value);
System.out.printf("reversed = %08X%n", reversed);
```

Kết quả:

```text
original = 01234567
reversed = E6A2C480
```

Mỗi bit được chuyển sang vị trí đối xứng trong toàn bộ 32 bit. Phương thức không chỉ đổi thứ tự bốn byte: thứ tự bit bên trong từng byte cũng bị đảo.

### 3.1. Ví dụ với mẫu bit đơn giản

Giả sử chỉ xét một byte có giá trị `00010010`. Đảo 8 bit của byte đó tạo thành `01001000`. Nhưng `Integer.reverse()` luôn đảo đủ 32 bit:

```text
8 bit:  00010010  ->  01001000

32 bit: 00000000 00000000 00000000 00010010
        01001000 00000000 00000000 00000000
```

Nếu cần đảo riêng 8 bit thấp của một giá trị int, có thể dùng `Integer.reverse()` rồi dịch phần byte đã đảo về vị trí thấp:

```java
int oneByte = 0x12;
int reversedEightBits = Integer.reverse(oneByte & 0xFF) >>> 24;

System.out.printf("%02X%n", reversedEightBits); // 48
```

Phép AND với `0xFF` loại bỏ các bit ngoài byte thấp. Phép dịch phải không dấu `>>> 24` đưa tám bit đã đảo từ đầu int về tám bit thấp. Cách này đảo bit trong một byte; nó không phải đảo thứ tự byte của int.

## 4. Đảo thứ tự bit của long với Long.reverse()

`Long.reverse(long value)` thực hiện thao tác tương tự trên đủ 64 bit của kiểu long:

```java
long value = 0x0123456789ABCDEFL;
long reversed = Long.reverse(value);

System.out.printf("original = %016X%n", value);
System.out.printf("reversed = %016X%n", reversed);
```

Kết quả:

```text
original = 0123456789ABCDEF
reversed = F7B3D591E6A2C480
```

Sự khác biệt giữa hai overload:

| Phương thức | Độ rộng được đảo |
| --- | ---: |
| `Integer.reverse(value)` | 32 bit |
| `Long.reverse(value)` | 64 bit |

Độ rộng cố định có ý nghĩa quan trọng. Cùng một mẫu bit ở phần thấp nhưng dùng int hay long sẽ có số bit được đảo khác nhau.

## 5. Đảo thứ tự byte với Integer.reverseBytes()

`Integer.reverseBytes(int value)` đổi thứ tự bốn byte trong giá trị int nhưng giữ nguyên thứ tự bit trong mỗi byte.

Ví dụ:

```java
int value = 0x01234567;
int reversedBytes = Integer.reverseBytes(value);

System.out.printf("original      = %08X%n", value);
System.out.printf("reversedBytes = %08X%n", reversedBytes);
```

Kết quả:

```text
original      = 01234567
reversedBytes = 67452301
```

Quan sát theo từng byte:

```text
Trước:  01  23  45  67
Sau:    67  45  23  01
```

Các bit bên trong byte `01` vẫn giữ thứ tự `00000001`; byte chỉ được chuyển sang vị trí khác. Đây là điểm khác biệt cốt lõi với `Integer.reverse()`.

### 5.1. Đảo byte không có nghĩa là đảo bit

Với `0x01234567`:

| Thao tác | Kết quả hex | Ý nghĩa |
| --- | --- | --- |
| `Integer.reverse(value)` | `E6A2C480` | Đảo toàn bộ 32 bit |
| `Integer.reverseBytes(value)` | `67452301` | Đảo bốn byte |

Không dùng `reverse()` để đổi byte order khi đọc tệp hoặc giao thức. Nó làm thay đổi cả thứ tự bit trong mỗi byte, khiến dữ liệu không còn đúng định dạng ban đầu.

## 6. Đảo thứ tự byte của long và short

### 6.1. Long.reverseBytes()

`Long.reverseBytes(long value)` đổi thứ tự tám byte của long:

```java
long value = 0x0123456789ABCDEFL;
long reversedBytes = Long.reverseBytes(value);

System.out.printf("original      = %016X%n", value);
System.out.printf("reversedBytes = %016X%n", reversedBytes);
```

Kết quả:

```text
original      = 0123456789ABCDEF
reversedBytes = EFCDAB8967452301
```

### 6.2. Short.reverseBytes()

`Short.reverseBytes(short value)` đổi hai byte của short:

```java
short value = (short) 0x1234;
short reversedBytes = Short.reverseBytes(value);

System.out.printf("original      = %04X%n", value & 0xFFFF);
System.out.printf("reversedBytes = %04X%n", reversedBytes & 0xFFFF);
```

Kết quả:

```text
original      = 1234
reversedBytes = 3412
```

Trong biểu thức in, `value & 0xFFFF` chuyển cách nhìn của short sang mẫu 16 bit không dấu. Khi short được nâng kiểu lên int, một giá trị short âm có thể được sign-extend; mask giúp chỉ giữ 16 bit cần quan sát.

Java có phương thức `reverseBytes()` cho short, int và long. Không có overload tương ứng cho byte vì một byte chỉ có một byte nên không có thứ tự byte bên trong để hoán đổi.

## 7. Hiểu đúng endianness

**Endianness** mô tả thứ tự byte khi một giá trị nhiều byte được lưu hoặc truyền:

- **Big-endian**: byte có trọng số cao được đặt trước.
- **Little-endian**: byte có trọng số thấp được đặt trước.

Với giá trị 32 bit `0x01234567`:

```text
Big-endian:     01 23 45 67
Little-endian:  67 45 23 01
```

Hai dãy byte biểu diễn cùng một giá trị nếu bên đọc và bên ghi thống nhất byte order. Endianness chỉ quy định thứ tự byte; nó không đảo thứ tự bit trong mỗi byte.

`Integer.reverseBytes()` có thể hữu ích khi cần chuyển đổi bit pattern theo byte order đối diện. Tuy nhiên, primitive int trong Java không tự mang metadata endian. Bản thân giá trị `0x01234567` vẫn là cùng một giá trị số; byte order chỉ xuất hiện khi đọc/ghi giá trị thành dãy byte.

## 8. Dùng ByteBuffer và ByteOrder khi đọc/ghi dữ liệu

Khi xử lý dữ liệu nhị phân, `ByteBuffer` cho phép chỉ định byte order trực tiếp:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

int value = 0x01234567;

ByteBuffer bigEndian = ByteBuffer.allocate(4);
bigEndian.order(ByteOrder.BIG_ENDIAN);
bigEndian.putInt(value);

ByteBuffer littleEndian = ByteBuffer.allocate(4);
littleEndian.order(ByteOrder.LITTLE_ENDIAN);
littleEndian.putInt(value);

byte[] bigBytes = bigEndian.array();
byte[] littleBytes = littleEndian.array();
```

Hai mảng byte có thứ tự khác nhau nhưng đều mã hóa cùng một int. Cách này thể hiện ý định rõ ràng và tránh phải tự đảo byte trước khi ghi.

### 8.1. Đọc dữ liệu theo byte order được quy định

Giả sử một định dạng tệp quy định số nguyên 4 byte theo little-endian:

```java
byte[] data = {
        (byte) 0x67, (byte) 0x45,
        (byte) 0x23, (byte) 0x01
};

ByteBuffer buffer = ByteBuffer.wrap(data);
buffer.order(ByteOrder.LITTLE_ENDIAN);

int value = buffer.getInt();
System.out.printf("%08X%n", value); // 01234567
```

Không cần gọi `Integer.reverseBytes()` nếu đã cấu hình `ByteBuffer.order()` đúng theo định dạng. Tránh đảo byte hai lần vì có thể đưa dữ liệu về sai byte order.

`ByteBuffer` mặc định dùng big-endian. Hãy đặt byte order theo đặc tả của tệp hoặc giao thức, không dựa vào byte order của máy đang chạy.

## 9. Khi nào dùng reverseBytes() trực tiếp?

Có trường hợp chương trình đã đọc được một giá trị int/long nhưng cần đổi thứ tự byte trong bit pattern trước khi chuyển tiếp sang API khác. Khi đó `reverseBytes()` có thể là thao tác phù hợp.

Ví dụ:

```java
int networkValue = 0x12345678;
int swapped = Integer.reverseBytes(networkValue);

System.out.printf("value   = %08X%n", networkValue);
System.out.printf("swapped = %08X%n", swapped);
```

Tuy nhiên, trong ứng dụng giao tiếp mạng, cần nhớ giao thức có thể đã quy định big-endian (network byte order). Nếu dùng `ByteBuffer` hoặc API serialization có cấu hình byte order rõ ràng, hãy ưu tiên khai báo byte order tại điểm đọc/ghi. Chỉ dùng reverseBytes khi hợp đồng dữ liệu thực sự yêu cầu chuyển đổi bit pattern.

## 10. Kết hợp đảo bit và đảo byte

Hai thao tác có thể được kết hợp, nhưng thứ tự và mục đích phải rõ ràng:

```java
int value = 0x01234567;

int bitReversed = Integer.reverse(value);
int byteReversed = Integer.reverseBytes(value);
int both = Integer.reverse(Integer.reverseBytes(value));

System.out.printf("original = %08X%n", value);
System.out.printf("bits     = %08X%n", bitReversed);
System.out.printf("bytes    = %08X%n", byteReversed);
System.out.printf("both     = %08X%n", both);
```

Với một giá trị có độ rộng cố định, đảo bit hai lần trả về bit pattern ban đầu; đảo byte hai lần cũng vậy. Đảo bit rồi đảo byte có thể được hiểu như hai phép hoán vị độc lập trên bit pattern, nhưng không nên ghép chúng chỉ để “chuẩn hóa” dữ liệu nếu định dạng không yêu cầu.

Một số tính chất có thể dùng khi kiểm thử:

- `Integer.reverse(Integer.reverse(x)) == x`.
- `Integer.reverseBytes(Integer.reverseBytes(x)) == x`.
- `Long.reverse(Long.reverse(x)) == x`.
- `Long.reverseBytes(Long.reverseBytes(x)) == x`.
- `Short.reverseBytes(Short.reverseBytes(x)) == x`.

Các phép đảo là phép biến đổi có thể đảo ngược trên toàn bộ bit pattern của kiểu tương ứng.

## 11. Giá trị âm và biểu diễn two's complement

Java dùng biểu diễn số nguyên có dấu theo two's complement. Các phương thức reverse vẫn thao tác trên toàn bộ bit pattern cố định, kể cả khi giá trị số đang âm.

Ví dụ:

```java
int negative = -2;
int reversed = Integer.reverse(negative);
int reversedBytes = Integer.reverseBytes(negative);

System.out.printf("negative       = %08X%n", negative);
System.out.printf("reversed bits  = %08X%n", reversed);
System.out.printf("reversed bytes = %08X%n", reversedBytes);
```

Kết quả hex cho thấy bit pattern sau biến đổi. Nếu in trực tiếp dưới dạng số thập phân, kết quả có thể âm vì bit cao nhất của int/long được diễn giải là bit dấu. Điều đó không có nghĩa phép đảo bị lỗi.

Để kiểm tra mẫu bit, dùng định dạng hex đủ độ rộng hoặc `Integer.toBinaryString()` / `Long.toBinaryString()`. Hai hàm chuyển đổi chuỗi nhị phân hiển thị bit pattern; với số âm, chúng hiển thị dạng two's complement không thêm dấu âm.

## 12. Những giới hạn và lưu ý khi làm việc với bit

- `Integer.reverse()` luôn đảo 32 bit; `Long.reverse()` luôn đảo 64 bit. Nếu cần đảo một trường bit ngắn hơn, phải mask và dịch đúng độ rộng.
- `reverseBytes()` chỉ đổi vị trí byte, không chuyển đổi encoding ký tự hay định dạng số.
- Primitive Java không có byte order gắn kèm; byte order là thuộc tính của thao tác đọc/ghi.
- Không giả định byte order native của máy. Định dạng dữ liệu phải quy định endian rõ ràng.
- Đảo byte hai lần hoặc đảo bit hai lần khôi phục bit pattern ban đầu.
- Khi dùng kiểu short, nhớ phép nâng kiểu có dấu sang int và mask `0xFFFF` khi quan sát 16 bit.
- Khi dịch bit trong Java, dùng `>>>` nếu muốn dịch phải không dấu; `>>` giữ bit dấu.
- Tránh dùng các phép đảo này thay cho mã hóa, checksum hoặc bảo vệ dữ liệu. Chúng chỉ hoán vị bit/byte, không cung cấp tính bảo mật.

## 13. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Dùng `Integer.reverse()` để đổi endian | Phương thức đảo cả bit trong từng byte | Dùng `Integer.reverseBytes()` hoặc ByteBuffer.order() |
| Nghĩ `reverseBytes()` đảo bit trong byte | Phương thức chỉ hoán đổi vị trí byte | Dùng `reverse()` nếu thật sự cần đảo toàn bộ bit |
| Giả định int có endian cố định trong Java | Primitive là giá trị số, không phải mảng byte | Quy định byte order ở tầng đọc/ghi |
| Gọi reverseBytes sau khi ByteBuffer đã đọc đúng endian | Có thể đảo byte lần thứ hai và làm sai giá trị | Chọn một nơi chịu trách nhiệm chuyển endian |
| In short trực tiếp và thấy số âm | Short được sign-extend khi nâng kiểu | Mask với `0xFFFF` khi hiển thị mẫu 16 bit |
| Đảo 8 bit bằng Integer.reverse rồi lấy sai byte | Reverse đảo đủ 32 bit | Mask byte đầu vào và dịch `>>> 24` |
| Dùng `>>` khi cần dịch phải không dấu | `>>` sao chép bit dấu | Dùng `>>>` |
| Dùng đảo bit/byte như mã hóa bảo mật | Hoán vị có thể đảo ngược và không có khóa | Dùng thuật toán mật mã phù hợp nếu cần bảo mật |

## 14. Bài tập tự kiểm tra

1. Giải thích khác biệt giữa `Integer.reverse()` và `Integer.reverseBytes()`.
2. Tính kết quả hex của `Integer.reverseBytes(0x01234567)`.
3. Dùng `Integer.reverse()` để đảo toàn bộ 32 bit của `0x01234567`.
4. Dùng `Long.reverseBytes()` với `0x0123456789ABCDEF`.
5. Dùng `Short.reverseBytes()` với `0x1234`; giải thích vì sao cần mask `0xFFFF` khi in.
6. Viết hàm đảo 8 bit thấp của một int bằng `Integer.reverse()` và phép dịch không dấu.
7. Mô tả byte sequence của `0x01234567` trong big-endian và little-endian.
8. Dùng ByteBuffer để đọc bốn byte little-endian thành một int.
9. Vì sao không cần gọi reverseBytes nếu ByteBuffer đã đặt đúng ByteOrder?
10. Chứng minh bằng mã rằng đảo bit hai lần khôi phục giá trị ban đầu.
11. Vì sao kết quả reverse của một số âm có thể vẫn là số âm?
12. Giải thích vì sao đảo byte hoặc đảo bit không phải là một cơ chế mã hóa an toàn.

## 15. Nguyên tắc áp dụng trong Java hiện đại

- Dùng `Integer.reverse()` và `Long.reverse()` khi cần đảo thứ tự toàn bộ bit của kiểu có độ rộng tương ứng.
- Dùng `Integer.reverseBytes()`, `Long.reverseBytes()` hoặc `Short.reverseBytes()` khi cần hoán đổi thứ tự byte.
- Phân biệt đảo bit với đổi endian; hai thao tác tạo ra bit pattern khác nhau.
- Ưu tiên ByteBuffer cùng ByteOrder để đọc/ghi định dạng nhị phân có endian được quy định.
- Không suy luận byte order từ hệ điều hành hoặc CPU; theo đặc tả dữ liệu.
- Mask đúng độ rộng khi xử lý byte/short và dùng `>>>` cho phép dịch phải không dấu.
- Kiểm tra kết quả bằng hex đủ độ rộng và các tính chất đảo hai lần.
- Không dùng phép đảo bit/byte như thuật toán mã hóa hoặc biện pháp bảo mật.

## Tài liệu tham khảo

- [Java SE 25 API – Integer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Integer.html) — `reverse(int)`, `reverseBytes(int)` và các tiện ích hiển thị bit.
- [Java SE 25 API – Long](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Long.html) — `reverse(long)` và `reverseBytes(long)`.
- [Java SE 25 API – Short](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Short.html) — `reverseBytes(short)`.
- [Java SE 25 API – ByteBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html) — đọc/ghi kiểu nguyên thủy theo byte order.
- [Java SE 25 API – ByteOrder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteOrder.html) — big-endian, little-endian và native byte order.
