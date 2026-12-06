# Integer, Long: numberOfLeadingZeros và numberOfTrailingZeros

## 1. Hai phép đếm bit 0 ở hai đầu mẫu bit

Java cung cấp hai phương thức tĩnh trong `Integer` và `Long` để tìm bit 1 đầu tiên khi nhìn từ hai phía của biểu diễn nhị phân:

- `numberOfLeadingZeros(value)` đếm số bit 0 liên tiếp từ bit có trọng số cao nhất (MSB) đi xuống.
- `numberOfTrailingZeros(value)` đếm số bit 0 liên tiếp từ bit có trọng số thấp nhất (LSB) đi lên.

`Integer` làm việc trên độ rộng 32 bit; `Long` làm việc trên độ rộng 64 bit. Các phương thức đếm toàn bộ mẫu bit của kiểu, kể cả bit dấu. Chúng không đếm chữ số 0 trong chuỗi thập phân và không bỏ qua bit dấu.

Bài thuộc chương **Toán học và bit** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào ý nghĩa của hai phép đếm, kết quả đặc biệt khi đầu vào bằng 0 hoặc âm, cách tìm độ dài bit và log cơ số 2, duyệt các bit 1, kiểm tra lũy thừa của 2, tính căn chỉnh và các lỗi thường gặp. Hai API này được đưa vào từ Java 5 và vẫn áp dụng trong Java hiện đại.

## 2. Độ rộng cố định của int và long

Trong Java, `int` là số nguyên có dấu 32 bit và `long` là số nguyên có dấu 64 bit. Các phép toán bit làm việc trên mẫu bit có độ rộng của kiểu:

| Kiểu | Độ rộng | Hằng số độ rộng |
|---|---:|---|
| `int` | 32 bit | `Integer.SIZE` |
| `long` | 64 bit | `Long.SIZE` |

Bit ở vị trí 0 là bit thấp nhất (LSB). Với int, bit ở vị trí 31 là bit cao nhất (MSB); với long, bit cao nhất là vị trí 63.

~~~java
int leading = Integer.numberOfLeadingZeros(value);
int trailing = Integer.numberOfTrailingZeros(value);

int longLeading = Long.numberOfLeadingZeros(longValue);
int longTrailing = Long.numberOfTrailingZeros(longValue);
~~~

Kết quả luôn nằm trong khoảng 0 đến độ rộng của kiểu. Kết quả bằng độ rộng chỉ xảy ra khi tất cả bit đều bằng 0.

Không dùng độ rộng của một kiểu khác khi diễn giải kết quả. Ví dụ, truyền một giá trị byte đã mở rộng dấu vào phương thức Integer vẫn làm phép đếm trên 32 bit, không phải 8 bit.

## 3. Ví dụ cơ bản với Integer

Xét giá trị 16:

~~~java
int value = 16;

System.out.println(Integer.toBinaryString(value)); // 10000
System.out.println(Integer.numberOfLeadingZeros(value)); // 27
System.out.println(Integer.numberOfTrailingZeros(value)); // 4
~~~

Mẫu bit đầy đủ của int có 32 bit:

~~~text
00000000 00000000 00000000 00010000
~~~

Có 27 bit 0 ở bên trái trước bit 1 đầu tiên và 4 bit 0 ở bên phải sau bit 1 thấp nhất.

| Giá trị int | Hexadecimal | Leading zeros | Trailing zeros |
|---:|---|---:|---:|
| 1 | `0x00000001` | 31 | 0 |
| 2 | `0x00000002` | 30 | 1 |
| 8 | `0x00000008` | 28 | 3 |
| 16 | `0x00000010` | 27 | 4 |
| 255 | `0x000000FF` | 24 | 0 |
| 256 | `0x00000100` | 23 | 8 |

Giá trị trả về cho biết vị trí bit 1 đầu tiên từ một phía, không phải tổng số bit 1. Muốn đếm tất cả bit 1, dùng `Integer.bitCount(value)` hoặc `Long.bitCount(value)`.

## 4. Ví dụ cơ bản với Long

Long có 64 bit nên số lượng leading/trailing zeros có thể từ 0 đến 64:

~~~java
long value = 256L;

System.out.println(Long.toBinaryString(value)); // 100000000
System.out.println(Long.numberOfLeadingZeros(value)); // 55
System.out.println(Long.numberOfTrailingZeros(value)); // 8
~~~

| Giá trị long | Hexadecimal | Leading zeros | Trailing zeros |
|---:|---|---:|---:|
| 1L | `0x0000000000000001` | 63 | 0 |
| 2L | `0x0000000000000002` | 62 | 1 |
| 8L | `0x0000000000000008` | 60 | 3 |
| 256L | `0x0000000000000100` | 55 | 8 |

Không chuyển long sang int chỉ để dùng API Integer. Việc ép kiểu có thể làm mất 32 bit cao và khiến kết quả đếm sai.

## 5. Giá trị 0: kết quả bằng toàn bộ độ rộng

Khi đầu vào bằng 0, không tồn tại bit 1 nào để dừng phép đếm. Java quy định kết quả bằng toàn bộ độ rộng:

~~~java
System.out.println(Integer.numberOfLeadingZeros(0)); // 32
System.out.println(Integer.numberOfTrailingZeros(0)); // 32

System.out.println(Long.numberOfLeadingZeros(0L)); // 64
System.out.println(Long.numberOfTrailingZeros(0L)); // 64
~~~

Đây là quy tắc hữu ích, không phải lỗi. Nó giúp kết quả luôn nằm trong miền hợp lệ và có thể dùng như một sentinel để nhận biết không có bit 1.

Khi dùng kết quả để tính chỉ số bit hoặc logarit, phải xử lý riêng trường hợp 0. Ví dụ, công thức `31 - Integer.numberOfLeadingZeros(value)` chỉ có ý nghĩa cho int dương; áp dụng trực tiếp cho 0 sẽ cho kết quả không phải logarit hợp lệ.

## 6. Số âm và biểu diễn bù hai

`int` và `long` là kiểu có dấu dùng biểu diễn bù hai. Các phép đếm bit vẫn nhìn toàn bộ mẫu bit cố định, không đếm theo độ lớn tuyệt đối.

Vì bit cao nhất của số âm là 1:

- `Integer.numberOfLeadingZeros(value)` trả 0 cho mọi int âm.
- `Long.numberOfLeadingZeros(value)` trả 0 cho mọi long âm.

Trailing zeros vẫn phụ thuộc các bit thấp:

~~~java
System.out.println(Integer.numberOfLeadingZeros(-1)); // 0
System.out.println(Integer.numberOfTrailingZeros(-1)); // 0

System.out.println(Integer.numberOfLeadingZeros(-8)); // 0
System.out.println(Integer.numberOfTrailingZeros(-8)); // 3

System.out.println(Integer.numberOfLeadingZeros(Integer.MIN_VALUE)); // 0
System.out.println(Integer.numberOfTrailingZeros(Integer.MIN_VALUE)); // 31
~~~

`-1` có toàn bộ bit bằng 1 nên không có bit 0 ở cả hai đầu. `-8` có mẫu bit kết thúc bằng ba bit 0. `Integer.MIN_VALUE` chỉ có bit dấu bằng 1, còn 31 bit thấp bằng 0.

Với long, `Long.MIN_VALUE` có một bit 1 tại vị trí 63 và 63 bit thấp bằng 0, nên leading zeros là 0 và trailing zeros là 63.

Nếu nghiệp vụ cần số bit của độ lớn tuyệt đối, không thể dùng trực tiếp các kết quả trên cho số âm. Cần xác định rõ miền đầu vào và cách xử lý giá trị nhỏ nhất, vì trị tuyệt đối của MIN_VALUE không biểu diễn được trong cùng kiểu có dấu.

## 7. Tìm vị trí bit 1 đầu tiên

Với giá trị khác 0:

- Vị trí bit 1 thấp nhất chính là `numberOfTrailingZeros(value)`.
- Vị trí bit 1 cao nhất là `SIZE - 1 - numberOfLeadingZeros(value)`.

~~~java
int value = 0x00000090; // 10010000

int lowestSetBitIndex =
    Integer.numberOfTrailingZeros(value);

int highestSetBitIndex =
    Integer.SIZE - 1 - Integer.numberOfLeadingZeros(value);

System.out.println(lowestSetBitIndex);  // 4
System.out.println(highestSetBitIndex); // 7
~~~

Nếu `value == 0`, không có vị trí bit 1. Các công thức chỉ số cần kiểm tra zero trước:

~~~java
if (value != 0) {
    int lowest = Integer.numberOfTrailingZeros(value);
    int highest = Integer.SIZE - 1
        - Integer.numberOfLeadingZeros(value);
    // sử dụng lowest và highest
}
~~~

Với long, thay `Integer.SIZE` bằng `Long.SIZE` và gọi các phương thức của `Long`.

## 8. Tính bit length của số nguyên không âm

Bit length là số bit cần thiết để biểu diễn một số nguyên dương ở dạng nhị phân không có các số 0 đứng đầu. Với 0, quy ước thường dùng là bit length bằng 0.

Với `value >= 0`:

\[
bitLength(value) = 32 - Integer.numberOfLeadingZeros(value)
\]

~~~java
static int bitLength(int value) {
    if (value < 0) {
        throw new IllegalArgumentException("value phải không âm");
    }

    return Integer.SIZE - Integer.numberOfLeadingZeros(value);
}
~~~

| value | Nhị phân rút gọn | bit length |
|---:|---|---:|
| 0 | 0 | 0 |
| 1 | 1 | 1 |
| 2 | 10 | 2 |
| 7 | 111 | 3 |
| 8 | 1000 | 4 |
| 255 | 11111111 | 8 |
| 256 | 100000000 | 9 |

Với long không âm:

~~~java
static int bitLength(long value) {
    if (value < 0L) {
        throw new IllegalArgumentException("value phải không âm");
    }

    return Long.SIZE - Long.numberOfLeadingZeros(value);
}
~~~

Không áp dụng trực tiếp công thức này cho số âm nếu mục tiêu là bit length của độ lớn. Hãy quy định riêng cách xử lý số âm và trường hợp MIN_VALUE.

## 9. Tính floor(log2(n)) và ceil(log2(n))

Với số nguyên dương `n`, vị trí bit 1 cao nhất bằng floor của log cơ số 2:

\[
\lfloor \log_2(n) \rfloor = 31 - Integer.numberOfLeadingZeros(n)
\]

Nếu cần số mũ nguyên nhỏ nhất `k` sao cho `2^k >= n`, tức ceil(log2(n)), có thể dùng:

\[
\lceil \log_2(n) \rceil = 32 - Integer.numberOfLeadingZeros(n - 1)
\]

Công thức ceil cần `n > 1`; xử lý riêng 1 và các đầu vào không dương.

~~~java
static int floorLog2(int n) {
    if (n <= 0) {
        throw new IllegalArgumentException("n phải dương");
    }

    return 31 - Integer.numberOfLeadingZeros(n);
}

static int ceilLog2(int n) {
    if (n <= 0) {
        throw new IllegalArgumentException("n phải dương");
    }

    if (n == 1) {
        return 0;
    }

    return 32 - Integer.numberOfLeadingZeros(n - 1);
}
~~~

| n | floor(log2(n)) | ceil(log2(n)) |
|---:|---:|---:|
| 1 | 0 | 0 |
| 2 | 1 | 1 |
| 3 | 1 | 2 |
| 8 | 3 | 3 |
| 9 | 3 | 4 |
| 16 | 4 | 4 |
| 17 | 4 | 5 |

Với long dương, dùng `63 - Long.numberOfLeadingZeros(n)` cho floor; với ceil, dùng `64 - Long.numberOfLeadingZeros(n - 1L)` sau khi xử lý `n == 1`.

Các công thức này thường dùng trong cấu trúc dữ liệu dạng cây, xác định số tầng, chọn kích thước bảng hoặc phân nhóm theo lũy thừa hai. Phải xác định giới hạn đầu vào để không vượt miền số nguyên khi tính kích thước tiếp theo.

## 10. Nhận biết lũy thừa của 2

Một số nguyên dương là lũy thừa của 2 khi biểu diễn nhị phân chỉ có đúng một bit 1.

Điều kiện thường dùng:

\[
n > 0 \quad \text{và} \quad (n \mathbin{\&} (n - 1)) = 0
\]

~~~java
static boolean isPowerOfTwo(int value) {
    return value > 0 && Integer.bitCount(value) == 1;
}

static int powerOfTwoExponent(int value) {
    if (value <= 0 || Integer.bitCount(value) != 1) {
        throw new IllegalArgumentException(
            "value phải là lũy thừa dương của 2"
        );
    }

    return Integer.numberOfTrailingZeros(value);
}
~~~

Với một giá trị chỉ có một bit 1, trailing zeros chính là số mũ của 2. Ví dụ 16 có trailing zeros bằng 4, tương ứng `2^4`.

Có thể kiểm tra trực tiếp bằng phép AND:

~~~java
static boolean isPowerOfTwoByMask(int value) {
    return value > 0 && (value & (value - 1)) == 0;
}
~~~

Điều kiện `value > 0` rất quan trọng. Nếu bỏ nó, số 0 cũng thỏa mãn biểu thức bit, còn các số âm có bit dấu cần được xử lý theo một hợp đồng khác. Với int có dấu, `1 << 31` tạo `Integer.MIN_VALUE`, không phải số dương; vì vậy hàm trên chỉ nhận các lũy thừa 2 dương biểu diễn được trong miền int dương.

## 11. Trailing zeros cho biết số lần chia hết cho 2

Với số nguyên khác 0, số trailing zeros của mẫu bit cho biết số bit thấp liên tiếp bằng 0. Với số nguyên dương, đó cũng là số lần có thể chia liên tiếp cho 2 mà vẫn được số nguyên.

| Giá trị | Nhị phân | Trailing zeros | Phân tích |
|---:|---|---:|---|
| 12 | 1100 | 2 | 12 = 3 × 2² |
| 40 | 101000 | 3 | 40 = 5 × 2³ |
| 96 | 1100000 | 5 | 96 = 3 × 2⁵ |
| 100 | 1100100 | 2 | 100 = 25 × 2² |

~~~java
static int powerOfTwoFactor(int value) {
    if (value <= 0) {
        throw new IllegalArgumentException("value phải dương");
    }

    return Integer.numberOfTrailingZeros(value);
}
~~~

Nếu cần phần lẻ sau khi loại bỏ thừa số 2, có thể dịch phải theo số trailing zeros:

~~~java
int value = 40;
int shift = Integer.numberOfTrailingZeros(value);
int oddPart = value >> shift;

System.out.println(shift);   // 3
System.out.println(oddPart); // 5
~~~

Với số dương, dịch phải số học `>>` giữ kết quả mong muốn. Với số âm, cần cân nhắc signed/unsigned shift và mục tiêu xử lý mẫu bit.

## 12. Lấy riêng bit 1 thấp nhất

Một mẫu bit có thể tách bit 1 thấp nhất bằng phép:

\[
lowestOneBit = value \mathbin{\&} (-value)
\]

~~~java
int value = 0x000000B0;

int lowest = value & -value;

System.out.printf("0x%08X%n", lowest); // 0x00000010
System.out.println(Integer.numberOfTrailingZeros(value)); // 4
~~~

`numberOfTrailingZeros(value)` trả vị trí của bit đó; phép AND trả mặt nạ chỉ giữ bit đó.

Java cũng có API dựng sẵn `Integer.lowestOneBit(value)` và `Long.lowestOneBit(value)`. Nếu chỉ cần mặt nạ, ưu tiên API diễn đạt trực tiếp mục đích; nếu cần vị trí, dùng phương thức đếm trailing zeros.

Với giá trị 0, không có bit 1 thấp nhất và kết quả của `lowestOneBit(0)` là 0. Với `Integer.MIN_VALUE`, phép `value & -value` vẫn trả `Integer.MIN_VALUE` do phép tràn bù hai; không suy ra rằng phép phủ định đã tạo ra trị tuyệt đối dương.

## 13. Duyệt tất cả bit 1 từ thấp lên cao

Có thể dùng `numberOfTrailingZeros` kết hợp phép xóa bit 1 thấp nhất:

~~~java
int bits = 0x000000A4;

while (bits != 0) {
    int bitIndex = Integer.numberOfTrailingZeros(bits);

    System.out.println(bitIndex);

    bits &= bits - 1;
}
~~~

Kết quả:

~~~text
2
5
7
~~~

`bits &= bits - 1` xóa bit 1 thấp nhất trong mẫu bit. Vòng lặp tiếp tục cho đến khi không còn bit 1.

Mẫu này làm việc trên cả bit dấu nếu coi int là một bitmap 32 bit. Ví dụ với số âm, bit dấu có thể được duyệt như bit ở vị trí 31. Nếu nghiệp vụ chỉ chấp nhận số dương, hãy validate trước.

Với long, dùng `Long.numberOfTrailingZeros(bits)` và `bits &= bits - 1L`. Vòng lặp chạy một lần cho mỗi bit 1, phù hợp khi mẫu bit thưa hơn so với duyệt cố định tất cả 32 hoặc 64 vị trí.

## 14. Duyệt bit 1 của Long

~~~java
long bits = 0x0000000100000080L;

while (bits != 0L) {
    int bitIndex = Long.numberOfTrailingZeros(bits);

    System.out.println(bitIndex);

    bits &= bits - 1L;
}
~~~

Kết quả:

~~~text
7
32
~~~

Chỉ số bit chạy từ 0 đến 63. Đừng ép `bits` sang int trước khi đếm vì những bit từ 32 đến 63 sẽ bị mất.

Khi xử lý mask từ file hoặc giao thức, hãy xác định thứ tự bit theo đặc tả. `numberOfTrailingZeros` luôn xem bit thấp nhất của giá trị Java là vị trí 0; nó không tự hiểu thứ tự byte big-endian/little-endian của dữ liệu nguồn.

## 15. Tính căn chỉnh theo lũy thừa của 2

Trailing zeros giúp kiểm tra một offset có chia hết cho lũy thừa 2 hay không. Với alignment dương là lũy thừa của 2:

~~~java
static boolean isAligned(long offset, long alignment) {
    if (alignment <= 0
            || (alignment & (alignment - 1L)) != 0L) {
        throw new IllegalArgumentException(
            "alignment phải là lũy thừa dương của 2"
        );
    }

    return (offset & (alignment - 1L)) == 0L;
}
~~~

Ví dụ alignment 8 byte yêu cầu ba bit thấp của offset đều bằng 0. Điều đó tương đương `Long.numberOfTrailingZeros(offset) >= 3` khi offset khác 0, nhưng kiểm tra bằng mask thường trực tiếp hơn.

Có thể lấy số bit 0 thấp nhất để xác định mức căn chỉnh tự nhiên của offset khác 0:

~~~java
long offset = 40L;

int alignmentPower =
    Long.numberOfTrailingZeros(offset);

System.out.println(alignmentPower); // 3
~~~

Offset 40 chia hết cho 8 nhưng không chia hết cho 16, nên mức căn chỉnh lớn nhất theo lũy thừa 2 là `2^3`.

Đây là kỹ thuật về bit và số học. Khi thao tác bộ nhớ native, file format hoặc giao thức, vẫn phải tuân theo alignment và byte order do API/đặc tả quy định; không tự suy ra rằng mọi địa chỉ đều có thể truy cập an toàn chỉ vì offset chia hết cho alignment.

## 16. Biểu diễn fixed-width khi debug

`Integer.toBinaryString(value)` và `Long.toBinaryString(value)` không thêm các số 0 ở đầu cho số dương. Điều này thuận tiện khi đọc nhanh, nhưng đôi khi khó so sánh hai mẫu bit có độ rộng cố định.

Có thể định dạng int thành 32 bit:

~~~java
static String toFixed32(int value) {
    String binary = Integer.toBinaryString(value);

    StringBuilder result = new StringBuilder();
    for (int i = binary.length(); i < Integer.SIZE; i++) {
        result.append('0');
    }

    return result.append(binary).toString();
}
~~~

Với long, thay `Integer.toBinaryString` bằng `Long.toBinaryString` và dùng `Long.SIZE`.

Khi debug, hexadecimal thường ngắn gọn hơn:

~~~java
int value = 0x00000090;

System.out.printf("0x%08X%n", value);
System.out.printf("%s%n", toFixed32(value));
~~~

Giá trị âm khi chuyển sang binary string được biểu diễn theo mẫu bit đầy đủ của kiểu có dấu, nên thường có 32 hoặc 64 ký tự. Hãy phân biệt biểu diễn rút gọn để đọc với mẫu bit fixed-width mà hai phương thức đang đếm.

## 17. Sử dụng cho dữ liệu nhỏ hơn int

Các phương thức `Integer` luôn đếm 32 bit. Nếu dữ liệu logic chỉ có 8 bit hoặc 16 bit, cần giới hạn phần bit có ý nghĩa trước khi diễn giải kết quả.

Ví dụ với một byte không dấu:

~~~java
int unsignedByte = byteValue & 0xFF;

int leadingZerosInByte =
    Integer.numberOfLeadingZeros(unsignedByte) - 24;

int trailingZerosInByte =
    unsignedByte == 0
        ? 8
        : Integer.numberOfTrailingZeros(unsignedByte);
~~~

`byteValue & 0xFF` mở rộng byte thành giá trị 0..255 mà không sign-extend. Trừ 24 khỏi leading-zero count vì 24 bit cao của int đã được thêm vào khi mở rộng byte.

Tương tự, với 16 bit:

~~~java
int unsignedShort = shortValue & 0xFFFF;

int leadingZerosIn16Bits =
    Integer.numberOfLeadingZeros(unsignedShort) - 16;
~~~

Cần xử lý zero theo độ rộng logic: byte zero có 8 trailing zeros, short zero có 16, còn Integer API trả 32. Đừng quên điều chỉnh kết quả nếu thuật toán làm việc trên bitmap có độ rộng nhỏ hơn kiểu Java chứa nó.

## 18. Phân biệt leading/trailing zeros với bitCount và highest/lowestOneBit

Các API bit của Integer và Long có mục tiêu khác nhau:

| API | Kết quả |
|---|---|
| `numberOfLeadingZeros(x)` | Số bit 0 liên tiếp từ MSB |
| `numberOfTrailingZeros(x)` | Số bit 0 liên tiếp từ LSB |
| `bitCount(x)` | Tổng số bit 1 |
| `highestOneBit(x)` | Mặt nạ chỉ giữ bit 1 cao nhất |
| `lowestOneBit(x)` | Mặt nạ chỉ giữ bit 1 thấp nhất |

~~~java
int value = 0x00000090;

System.out.println(Integer.numberOfLeadingZeros(value)); // 24
System.out.println(Integer.numberOfTrailingZeros(value)); // 4
System.out.println(Integer.bitCount(value)); // 2
System.out.printf("0x%08X%n", Integer.highestOneBit(value)); // 0x00000080
System.out.printf("0x%08X%n", Integer.lowestOneBit(value));  // 0x00000010
~~~

Chọn API theo kết quả cần dùng. Nếu cần chỉ số bit, leading/trailing zeros là phù hợp. Nếu cần mặt nạ, dùng highest/lowestOneBit. Nếu cần số lượng bit được bật, dùng bitCount.

## 19. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ leading zeros bỏ qua bit dấu | Diễn giải sai số âm | Nhớ API đếm trên mẫu bit đủ 32/64 bit |
| Nghĩ trailing zeros của 0 bằng 0 | Tính sai chỉ số hoặc số mũ | Zero trả 32 với int và 64 với long |
| Dùng kết quả Integer cho long | Mất thông tin bit cao | Dùng API Long |
| Dùng công thức log2 cho 0 hoặc số âm | Kết quả không có ý nghĩa | Validate đầu vào dương |
| Nhầm leading/trailing zeros với số bit 1 | Chọn sai API | Dùng bitCount khi cần tổng bit 1 |
| Quên kiểm tra số 0 trước khi lấy vị trí bit | Coi sentinel là index hợp lệ | Xử lý zero riêng |
| Dùng Integer API cho byte nhưng quên mask | Sign extension làm leading zeros sai | Dùng `value & 0xFF` và hiệu chỉnh độ rộng |
| Nghĩ số âm là trị tuyệt đối khi đếm | Sai vị trí bit | Hiểu mẫu bù hai hoặc chuyển miền có kiểm soát |
| Ép long sang int để đếm | Mất 32 bit cao | Giữ kiểu long xuyên suốt |
| Dùng trailing zeros để kiểm tra alignment bất kỳ | Sai với alignment không phải lũy thừa 2 | Kiểm tra alignment trước hoặc dùng phép chia/modulo |
| Dùng binary string rút gọn để suy ra độ rộng | Nhầm số bit biểu diễn | Định dạng fixed-width khi debug |

## 20. Ví dụ thực hành: phân tích bitmap quyền truy cập

Một trường quyền có thể biểu diễn các cờ độc lập bằng bit:

~~~java
public final class PermissionBits {

    private static final int READ = 1 << 0;
    private static final int WRITE = 1 << 2;
    private static final int DELETE = 1 << 5;
    private static final int ADMIN = 1 << 7;

    public static void printEnabledPermissions(int mask) {
        int remaining = mask;

        while (remaining != 0) {
            int bitIndex =
                Integer.numberOfTrailingZeros(remaining);

            System.out.println("Enabled bit: " + bitIndex);

            remaining &= remaining - 1;
        }
    }

    public static boolean hasExactlyOneFlag(int mask) {
        return mask != 0 && Integer.bitCount(mask) == 1;
    }

    public static void main(String[] args) {
        int permissions = READ | DELETE | ADMIN;

        printEnabledPermissions(permissions);

        System.out.println(
            hasExactlyOneFlag(WRITE)
        ); // true
    }
}
~~~

Với mask gồm READ, DELETE và ADMIN, vòng lặp in các vị trí bit 0, 5, 7. `numberOfTrailingZeros` tìm bit thấp nhất còn bật; `remaining & (remaining - 1)` loại bỏ bit đó để lần lặp sau tìm bit kế tiếp.

Trong ứng dụng thực tế, định nghĩa mask cần gắn với hợp đồng dữ liệu và kiểm soát bit chưa biết. Nếu trường được xem như unsigned 32-bit từ giao thức, hãy quy định rõ cách chuyển đổi và không diễn giải bit dấu thành giá trị số dương theo cách tùy tiện.

## 21. Bài tập tự kiểm tra

### Bài 1 — Integer 16

`Integer.numberOfLeadingZeros(16)` và `Integer.numberOfTrailingZeros(16)` trả về bao nhiêu?

**Đáp án:** 27 và 4, vì mẫu 32 bit có 27 bit 0 trước bit 1 duy nhất và 4 bit 0 phía sau.

### Bài 2 — Long zero

`Long.numberOfTrailingZeros(0L)` trả về bao nhiêu?

**Đáp án:** 64, bằng độ rộng của long.

### Bài 3 — Số âm

Vì sao `Integer.numberOfLeadingZeros(-1)` trả 0?

**Đáp án:** Mẫu bù hai của -1 có toàn bộ 32 bit bằng 1, bao gồm bit cao nhất.

### Bài 4 — Vị trí bit thấp nhất

Muốn tìm vị trí bit 1 thấp nhất của một int khác 0, dùng phương thức nào?

**Đáp án:** `Integer.numberOfTrailingZeros(value)`.

### Bài 5 — Độ dài bit

Với `n > 0`, công thức bit length của int là gì?

**Đáp án:** `Integer.SIZE - Integer.numberOfLeadingZeros(n)`.

### Bài 6 — Lũy thừa của 2

Điều kiện bit phổ biến để kiểm tra một int dương có phải lũy thừa của 2 là gì?

**Đáp án:** `n > 0 && (n & (n - 1)) == 0`.

### Bài 7 — Đếm tất cả bit 1

`numberOfTrailingZeros` có đếm tổng số bit 1 không?

**Đáp án:** Không. Dùng `Integer.bitCount` hoặc `Long.bitCount`.

### Bài 8 — Bitmap 64 bit

Khi duyệt bit 1 của một long, vì sao phải dùng `Long.numberOfTrailingZeros`?

**Đáp án:** Vì Long đếm đủ 64 bit; dùng Integer hoặc ép sang int có thể bỏ mất bit ở nửa cao.

## 22. Ghi nhớ khi áp dụng trong Java hiện đại

**`numberOfLeadingZeros` đếm bit 0 từ MSB; `numberOfTrailingZeros` đếm bit 0 từ LSB.** Integer luôn đếm trên 32 bit, Long trên 64 bit. Với giá trị 0, kết quả của cả hai phương thức bằng độ rộng kiểu; với số âm, phép đếm vẫn dựa trên mẫu bù hai, nên leading zeros bằng 0.

Các phương thức này hữu ích để tìm vị trí bit 1, tính bit length và log2 cho số dương, xác định thừa số 2, duyệt bitmap và phân tích alignment. Xử lý zero và miền số âm theo hợp đồng trước khi dùng kết quả làm index hoặc số mũ. Dùng API Integer hay Long đúng với độ rộng dữ liệu, và dùng bitCount/highestOneBit/lowestOneBit khi mục tiêu lần lượt là đếm bit 1 hoặc lấy mặt nạ bit.
