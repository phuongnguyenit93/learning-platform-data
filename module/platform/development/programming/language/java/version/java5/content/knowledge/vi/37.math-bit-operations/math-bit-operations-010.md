# Integer, Long: bitCount, rotateLeft và rotateRight

## 1. Bối cảnh và mục tiêu

Java cung cấp các phép toán bit cho kiểu nguyên và các phương thức tiện ích trong hai lớp wrapper Integer và Long. Trong số đó, bitCount đếm số bit 1 trong biểu diễn nhị phân, còn rotateLeft và rotateRight xoay vòng các bit trong một word 32 bit hoặc 64 bit.

Các thao tác này vẫn hữu ích trong xử lý bit mask, cờ trạng thái, bitmap, kiểm tra khác biệt nhị phân, hash và một số cấu trúc dữ liệu hiệu năng cao. Chúng cũng là nền tảng để đọc mã nguồn thư viện, định dạng nhị phân và thuật toán cấp thấp.

Java dùng số nguyên có độ rộng cố định: int có 32 bit và long có 64 bit. Số âm được biểu diễn theo two’s complement. Vì vậy, đếm bit 1 của một số âm vẫn có nghĩa rõ ràng: đếm các bit 1 trong biểu diễn 32 hoặc 64 bit tương ứng.

Sau bài học, bạn có thể:

- Dùng Integer.bitCount và Long.bitCount để đếm bit 1.
- Hiểu kết quả đếm bit đối với số âm và giá trị biên.
- Dùng rotateLeft và rotateRight để xoay vòng bit trong word.
- Phân biệt rotate với các phép shift <<, >> và >>>.
- Tính Hamming distance bằng XOR kết hợp bitCount.
- Áp dụng bit mask an toàn cho cờ trạng thái và bitmap.
- Tránh lỗi do độ rộng word, signed value và shift distance.

## 2. Word 32 bit và 64 bit trong Java

Các phép toán bit của Java làm việc trên biểu diễn cố định của kiểu nguyên:

| Kiểu | Độ rộng | Giá trị có dấu |
| --- | ---: | --- |
| int | 32 bit | -2^31 đến 2^31 - 1 |
| long | 64 bit | -2^63 đến 2^63 - 1 |

Java biểu diễn số nguyên có dấu bằng two’s complement. Bit cao nhất là bit dấu theo cách diễn giải signed, nhưng các phép toán bit vẫn thao tác trên toàn bộ bit pattern.

~~~java
int a = 5;       // ...00000101
int b = -1;      // 32 bit đều bằng 1
long c = -1L;    // 64 bit đều bằng 1
~~~

Integer.toBinaryString và Long.toBinaryString hữu ích khi debug:

~~~java
System.out.println(Integer.toBinaryString(5));   // 101
System.out.println(Integer.toBinaryString(-1));  // 32 ký tự 1
System.out.println(Long.toBinaryString(-1L));    // 64 ký tự 1
~~~

Với số dương, các phương thức chuyển sang chuỗi nhị phân không thêm số 0 ở đầu. Với số âm, kết quả thể hiện biểu diễn two’s complement đủ 32 hoặc 64 bit.

## 3. bitCount: đếm số bit 1

Integer.bitCount(int) và Long.bitCount(long) trả về số bit 1 trong biểu diễn nhị phân của giá trị.

~~~java
int count32 = Integer.bitCount(45); // 45 = 0x2D = 101101
int count64 = Long.bitCount(0x0000000100000001L);

System.out.println(count32); // 4
System.out.println(count64); // 2
~~~

Literal nhị phân dạng 0b... chỉ được hỗ trợ từ Java 7; ví dụ trên dùng decimal và hexadecimal nên tương thích Java 5.

Kết quả của bitCount nằm trong khoảng:

- Integer.bitCount: từ 0 đến 32.
- Long.bitCount: từ 0 đến 64.

### 3.1. Số âm vẫn được đếm theo toàn bộ word

bitCount không đếm chữ số 1 trong cách viết thập phân. Nó đếm bit 1 trong biểu diễn two’s complement:

~~~java
System.out.println(Integer.bitCount(0));                 // 0
System.out.println(Integer.bitCount(1));                 // 1
System.out.println(Integer.bitCount(-1));                // 32
System.out.println(Integer.bitCount(Integer.MIN_VALUE)); // 1

System.out.println(Long.bitCount(-1L));                  // 64
System.out.println(Long.bitCount(Long.MIN_VALUE));       // 1
~~~

-1 có tất cả bit bằng 1 trong two’s complement. Integer.MIN_VALUE chỉ có bit cao nhất bằng 1, các bit còn lại bằng 0; do đó kết quả là 1.

### 3.2. bitCount không bỏ qua bit dấu

bitCount chỉ đếm bit 1 trong bit pattern. Nó không cần chuyển giá trị sang số dương và không bỏ bit dấu.

~~~java
int flags = 0x80000001;
int enabledFlags = Integer.bitCount(flags);

System.out.println(enabledFlags); // 2
~~~

Không dùng Math.abs trước khi đếm bit. Math.abs(Integer.MIN_VALUE) vẫn là số âm do giá trị dương tương ứng không biểu diễn được trong kiểu int; hơn nữa việc lấy trị tuyệt đối làm thay đổi bit pattern cần đếm.

## 4. rotateLeft và rotateRight

Integer.rotateLeft và Integer.rotateRight xoay vòng bit trong word 32 bit. Long.rotateLeft và Long.rotateRight làm điều tương tự trong word 64 bit.

Khi xoay trái:

- Bit bị đẩy ra khỏi đầu trái được đưa về cuối phải.
- Không có bit nào bị loại bỏ.

Khi xoay phải:

- Bit bị đẩy ra khỏi đầu phải được đưa về đầu trái.
- Không có bit nào bị loại bỏ.

Ví dụ word 8 bit để dễ quan sát:

~~~text
Ban đầu:       10010001
Rotate left 1: 00100011
Rotate right 1:11001000
~~~

Các phương thức Java vẫn xoay toàn bộ 32 hoặc 64 bit, không có overload để chọn word 8 bit hay 16 bit. Ví dụ trên chỉ minh họa nguyên lý.

### 4.1. Xoay trái với Integer

~~~java
int value = 0x00000001;
int rotated = Integer.rotateLeft(value, 1);

System.out.println(Integer.toHexString(rotated)); // 2
~~~

Xoay trái một bit chuyển bit 0 sang vị trí 1. Với bit cao nhất:

~~~java
int value = 0x80000000;
int rotated = Integer.rotateLeft(value, 1);

System.out.println(Integer.toHexString(rotated)); // 1
~~~

Bit cao nhất được đưa vòng về bit thấp nhất.

### 4.2. Xoay phải với Integer

~~~java
int value = 0x80000000;
int rotated = Integer.rotateRight(value, 1);

System.out.println(Integer.toHexString(rotated)); // 40000000
~~~

Bit cao nhất dịch sang phải một vị trí và trở thành bit 30; nó không bị mất như phép shift phải thông thường.

### 4.3. Xoay với Long

Các phương thức của Long làm việc trên word 64 bit:

~~~java
long value = 0x8000000000000000L;
long left = Long.rotateLeft(value, 1);
long right = Long.rotateRight(value, 1);

System.out.println(Long.toHexString(left));  // 1
System.out.println(Long.toHexString(right)); // 4000000000000000
~~~

Đừng gọi Integer.rotateLeft cho giá trị cần giữ đủ 64 bit. Ép một long về int sẽ bỏ 32 bit cao; hãy dùng đúng lớp wrapper theo độ rộng dữ liệu.

## 5. Shift khác rotate

Java có ba phép shift chính:

| Toán tử | Tên | Bit trống được điền bằng |
| --- | --- | --- |
| << | Shift trái | 0 |
| >> | Shift phải có dấu (arithmetic) | Sao chép bit dấu |
| >>> | Shift phải không dấu (logical) | 0 |

Shift đẩy bit ra ngoài word và loại bỏ chúng. Rotate đưa các bit bị đẩy ra quay lại đầu kia của word.

~~~java
int value = 0x80000001;

int shifted = value >>> 1;
int rotated = Integer.rotateRight(value, 1);

System.out.println(Integer.toHexString(shifted)); // 40000000
System.out.println(Integer.toHexString(rotated)); // c0000000
~~~

Trong phép shift phải không dấu, bit cao nhất được điền bằng 0 và bit thấp nhất bị loại bỏ. Trong rotate phải, bit thấp nhất được đưa về bit cao nhất.

### 5.1. Rotate có thể mô tả bằng shift và OR

Về mặt ý tưởng, xoay trái một word 32 bit theo distance có thể biểu diễn:

~~~java
int value = 0x80000001;
int rotateLeftOne = (value << 1) | (value >>> 31);
~~~

Với distance tổng quát, biểu thức phải xử lý trường hợp distance bằng 0 và chuẩn hóa distance theo độ rộng word. Dùng API chuẩn Integer.rotateLeft hoặc Long.rotateLeft thường rõ ràng và ít lỗi hơn.

Không thay rotate bằng << hoặc >> nếu yêu cầu là giữ lại các bit bị đẩy ra ngoài.

## 6. Shift distance và quy tắc modulo word size

Các phương thức rotate xử lý distance theo độ rộng word:

- Integer.rotateLeft và Integer.rotateRight dùng 5 bit thấp của distance, tương đương modulo 32.
- Long.rotateLeft và Long.rotateRight dùng 6 bit thấp của distance, tương đương modulo 64.

Do đó, xoay int 32 bit một lượng 32 tương đương không xoay; xoay long 64 bit một lượng 64 cũng tương đương không xoay.

~~~java
int value = 0x12345678;

System.out.println(Integer.rotateLeft(value, 0) == value);  // true
System.out.println(Integer.rotateLeft(value, 32) == value); // true
System.out.println(Integer.rotateLeft(value, 33)
        == Integer.rotateLeft(value, 1)); // true
~~~

Distance âm cũng được hỗ trợ:

- rotateLeft(value, -1) tương đương xoay phải một bit.
- rotateRight(value, -1) tương đương xoay trái một bit.

Không cần tự lấy trị tuyệt đối của distance; cách đó có thể gây lỗi với giá trị âm cực tiểu. API đã chuẩn hóa distance theo word size.

Lưu ý: toán tử shift của Java cũng giới hạn distance theo các bit thấp của toán hạng phải, nhưng ý nghĩa của shift vẫn khác rotate vì bit bị đẩy ra ngoài không quay lại.

## 7. Kết hợp bitCount với XOR: Hamming distance

Hamming distance giữa hai word có cùng độ rộng là số vị trí bit khác nhau. XOR tạo bit 1 tại các vị trí mà hai đầu vào khác nhau; sau đó bitCount đếm số bit đó.

~~~java
public static int hammingDistance(int left, int right) {
    return Integer.bitCount(left ^ right);
}

public static int hammingDistance(long left, long right) {
    return Long.bitCount(left ^ right);
}
~~~

Ví dụ:

~~~java
int a = 0x2D; // 101101
int b = 0x21; // 100001

System.out.println(Integer.bitCount(a ^ b)); // 2
~~~

Hamming distance được dùng để đo khác biệt giữa bitmap, word trạng thái, mã nhị phân hoặc một số biểu diễn đặc trưng. Nếu dữ liệu có độ rộng nhỏ hơn 32/64 bit, phải mask các bit ngoài miền trước khi so sánh.

## 8. Ứng dụng trong bit mask và cờ trạng thái

Bit mask lưu nhiều cờ boolean trong một số nguyên:

~~~java
final int READ    = 1 << 0;
final int WRITE   = 1 << 1;
final int EXECUTE = 1 << 2;

int permissions = READ | EXECUTE;

boolean canRead = (permissions & READ) != 0;
boolean canWrite = (permissions & WRITE) != 0;
int enabledCount = Integer.bitCount(permissions);
~~~

bitCount có thể đếm số quyền đang bật. Với cờ có vị trí cao, int vẫn có thể dùng toàn bộ 32 bit, nhưng biểu diễn signed có thể in ra số âm; điều đó không làm mask mất hiệu lực.

### 8.1. Bit 31 và literal int

Biểu thức 1 << 31 tạo bit cao nhất của int và giá trị signed thu được là số âm. Đây là bit pattern hợp lệ:

~~~java
int highBit = 1 << 31;
System.out.println(Integer.bitCount(highBit)); // 1
~~~

Khi cần mask 64 bit, dùng literal long:

~~~java
long highBit64 = 1L << 63;
System.out.println(Long.bitCount(highBit64)); // 1
~~~

Không viết 1 << 63 rồi kỳ vọng có word 64 bit; literal 1 là int và phép shift vẫn thực hiện trong 32 bit. Dùng 1L để phép toán có kiểu long.

## 9. Ứng dụng rotate trong vòng trạng thái và hash

Rotate thường xuất hiện trong thuật toán làm việc trên word cố định, ví dụ trộn bit trong hash, checksum hoặc bộ xử lý trạng thái. Việc xoay giúp các bit ở nhiều vị trí ảnh hưởng lẫn nhau qua các vòng biến đổi.

Ví dụ minh họa cập nhật trạng thái 32 bit:

~~~java
int state = 0x13579BDF;
int input = 0x2468ACE0;

state = Integer.rotateLeft(state, 5) ^ input;
~~~

Đây chỉ là minh họa thao tác bit, không phải một thuật toán hash hoặc mã hóa hoàn chỉnh. Một thuật toán thực tế cần đặc tả toàn bộ hằng số, thứ tự phép toán, độ rộng word và phân tích tính đúng đắn/an toàn.

Không tự thiết kế thuật toán mật mã từ rotate, XOR và bitCount. Các phép toán này là thành phần cấp thấp; an toàn mật mã phụ thuộc thiết kế đã được phân tích, triển khai chống side-channel và quản lý khóa.

## 10. Lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| bitCount đếm số chữ số 1 trong cách viết thập phân. | Nó đếm bit 1 trong biểu diễn nhị phân 32 hoặc 64 bit. |
| Số âm không thể đếm bit. | Số âm có bit pattern two’s complement; bitCount(-1) là 32 hoặc 64. |
| Bit dấu bị bỏ qua. | bitCount đếm cả bit cao nhất. |
| rotateLeft giống shift trái. | Shift loại bit bị đẩy ra; rotate đưa chúng về đầu kia. |
| rotateRight điền 0 ở đầu trái. | Nó chuyển bit thấp nhất sang bit cao nhất. |
| Integer.rotateLeft làm việc trên 64 bit nếu truyền long. | Nó chỉ nhận và trả int; dùng Long cho word 64 bit. |
| Distance 32 luôn xoay int thêm 32 bit. | Distance được chuẩn hóa theo 32 bit; xoay 32 tương đương không xoay. |
| Distance âm không hợp lệ. | Rotate hỗ trợ distance âm, tương đương xoay theo chiều ngược lại. |
| 1 << 63 tạo mask long. | Literal 1 là int; dùng 1L << 63. |
| bitCount(a ^ b) đo khoảng cách số học. | Nó đo Hamming distance, tức số vị trí bit khác nhau. |
| Rotate/XOR tự tạo thành thuật toán mã hóa an toàn. | Đây chỉ là phép toán nền; không tự thiết kế mật mã từ các thao tác này. |

## 11. Bài tập tự kiểm tra

**Câu 1.** Integer.bitCount(-1) trả về bao nhiêu?

**Đáp án:** 32, vì biểu diễn two’s complement của -1 có toàn bộ 32 bit bằng 1.

**Câu 2.** Long.bitCount(Long.MIN_VALUE) trả về bao nhiêu?

**Đáp án:** 1, vì chỉ bit cao nhất bằng 1.

**Câu 3.** Integer.rotateLeft(0x80000000, 1) cho bit cao nhất đi đâu?

**Đáp án:** Bit cao nhất quay vòng về bit thấp nhất, kết quả là 0x00000001.

**Câu 4.** Khác biệt giữa value >>> 1 và Integer.rotateRight(value, 1) là gì?

**Đáp án:** Shift phải không dấu điền 0 ở đầu trái và loại bit thấp nhất; rotate đưa bit thấp nhất về đầu trái.

**Câu 5.** Xoay một int 32 bit trái 33 vị trí tương đương xoay bao nhiêu vị trí?

**Đáp án:** Một vị trí, vì distance được chuẩn hóa modulo 32.

**Câu 6.** Công thức Hamming distance của hai int là gì?

**Đáp án:** Integer.bitCount(left ^ right).

**Câu 7.** Vì sao cần viết 1L << 63 khi tạo mask bit cao nhất của long?

**Đáp án:** Vì literal 1L làm phép shift có kiểu long 64 bit; literal int chỉ có 32 bit.

## Ghi nhớ

Integer.bitCount đếm bit 1 trong word int 32 bit; Long.bitCount đếm bit 1 trong word long 64 bit, kể cả bit cao nhất của số âm. rotateLeft và rotateRight xoay vòng bit nên không làm mất bit bị đẩy ra ngoài; shift thì loại bit đó và điền bit mới theo quy tắc signed hoặc unsigned. Distance của rotate được chuẩn hóa theo 32 hoặc 64 bit. Kết hợp XOR với bitCount để tính Hamming distance; dùng đúng kiểu int/long và không xem các phép toán bit cấp thấp là thuật toán mật mã hoàn chỉnh.

### Tài liệu tham khảo

- [Java SE API — Integer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Integer.html): bitCount, rotateLeft, rotateRight và các phép chuyển đổi bit.
- [Java SE API — Long](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Long.html): các thao tác bit trên word 64 bit.
- [Java Language Specification — Integral Types and Values](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.2): độ rộng và biểu diễn kiểu nguyên.
- [Java Language Specification — Shift Operators](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.19): quy tắc shift và masking shift distance.
