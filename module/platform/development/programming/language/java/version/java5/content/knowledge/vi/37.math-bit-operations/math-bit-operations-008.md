# Integer, Long: highestOneBit và lowestOneBit

`Integer.highestOneBit(int)` và `Long.highestOneBit(long)` tạo một bit mask chỉ giữ lại bit 1 có vị trí cao nhất trong mẫu bit đầu vào. Tương tự, `lowestOneBit()` chỉ giữ lại bit 1 có vị trí thấp nhất. Nếu đầu vào bằng 0, cả hai trả về 0.

Hai phương thức trả về **giá trị bit mask**, không trả về chỉ số bit. Chúng hữu ích khi kiểm tra lũy thừa của 2, tìm bit quan trọng nhất, cô lập bit thấp nhất hoặc duyệt các cờ trong bit mask. Với số âm, chúng vẫn làm việc trên mẫu bit của kiểu `int` 32 bit hoặc `long` 64 bit; bit dấu cũng là một bit 1 hợp lệ.

Các phương thức này thuộc API chuẩn từ Java 5 và vẫn được sử dụng trong Java hiện đại.

## 1. Mẫu bit và vị trí bit

Java có hai kiểu số nguyên có dấu thường dùng cho thao tác bit:

| Kiểu | Độ rộng | Vị trí bit |
| --- | ---: | --- |
| `int` | 32 bit | 0 đến 31 |
| `long` | 64 bit | 0 đến 63 |

Vị trí 0 là bit thấp nhất (least significant bit, LSB). Vị trí 31 của `int` và vị trí 63 của `long` là bit cao nhất, đồng thời là bit dấu trong biểu diễn số có dấu.

Ví dụ giá trị `0x000000B4` có mẫu bit thấp:

```text
0xB4 = 1011 0100
       ^      ^
       |      +-- bit 2 là bit 1 thấp nhất
       +--------- bit 7 là bit 1 cao nhất
```

Vì vậy:

- `highestOneBit(0xB4)` trả về `0x80`.
- `lowestOneBit(0xB4)` trả về `0x04`.

Kết quả là một giá trị chỉ có đúng một bit 1, nếu đầu vào khác 0.

## 2. highestOneBit(): giữ bit 1 cao nhất

`Integer.highestOneBit(value)` trả về một `int` chỉ có bit 1 cao nhất trong `value`. Các bit còn lại đều bằng 0:

```java
int value = 0x000000B4;

int highest = Integer.highestOneBit(value);

System.out.println(Integer.toHexString(highest)); // 80
```

Với `0xB4`, bit 1 cao nhất nằm ở vị trí 7, nên mask kết quả là `1 << 7`, tức `0x80`.

Ví dụ khác:

| Đầu vào | Mẫu bit rút gọn | highestOneBit |
| --- | --- | --- |
| `0x00000001` | `...0001` | `0x00000001` |
| `0x0000000B` | `...1011` | `0x00000008` |
| `0x000000B4` | `...10110100` | `0x00000080` |
| `0x40000000` | bit 30 được bật | `0x40000000` |
| `0x00000000` | tất cả bit 0 | `0x00000000` |

Phương thức không trả về vị trí `7`; nó trả về mask `0x80`. Nếu cần vị trí bit, có thể kết hợp với `Integer.numberOfLeadingZeros()` hoặc `Long.numberOfLeadingZeros()`.

## 3. lowestOneBit(): giữ bit 1 thấp nhất

`Integer.lowestOneBit(value)` trả về một `int` chỉ giữ bit 1 thấp nhất:

```java
int value = 0x000000B4;

int lowest = Integer.lowestOneBit(value);

System.out.println(Integer.toHexString(lowest)); // 4
```

Trong `0xB4`, bit 1 thấp nhất ở vị trí 2, nên kết quả là `1 << 2`, tức `0x04`.

Ví dụ:

| Đầu vào | Mẫu bit rút gọn | lowestOneBit |
| --- | --- | --- |
| `0x00000001` | `...0001` | `0x00000001` |
| `0x0000000B` | `...1011` | `0x00000001` |
| `0x000000B4` | `...10110100` | `0x00000004` |
| `0x000000A0` | `...10100000` | `0x00000020` |
| `0x00000000` | tất cả bit 0 | `0x00000000` |

`lowestOneBit()` không cho biết số có bao nhiêu bit 1. Nó chỉ cô lập bit 1 ở vị trí thấp nhất.

## 4. Dùng với Long cho mẫu bit 64 bit

Các phương thức trên `Long` có cùng semantics với `Integer`, nhưng làm việc trên 64 bit:

```java
long value = 0x00000001000000B4L;

long highest = Long.highestOneBit(value);
long lowest = Long.lowestOneBit(value);

System.out.println(Long.toHexString(highest)); // 100000000
System.out.println(Long.toHexString(lowest));  // 4
```

Ở đây bit cao nhất được bật nằm ở vị trí 32; bit thấp nhất được bật nằm ở vị trí 2.

Hãy dùng đúng kiểu khi xử lý mask 64 bit:

- Dùng `Integer` cho mask 32 bit.
- Dùng `Long` cho mask 64 bit.
- Dùng literal có hậu tố `L` khi cần biểu diễn hằng `long`.

Không ép một mask 64 bit sang `int` nếu cần giữ các bit từ vị trí 32 đến 63.

## 5. Trường hợp đầu vào bằng 0

Nếu đầu vào bằng 0, không có bit 1 nào được bật. Vì vậy cả hai phương thức đều trả về 0:

```java
System.out.println(Integer.highestOneBit(0)); // 0
System.out.println(Integer.lowestOneBit(0));  // 0

System.out.println(Long.highestOneBit(0L)); // 0
System.out.println(Long.lowestOneBit(0L));  // 0
```

Khi dùng kết quả để lặp qua các bit, phải xử lý trường hợp 0 để tránh vòng lặp không tiến triển hoặc hiểu nhầm 0 là một mask hợp lệ có bit được bật.

## 6. Số âm: bit dấu vẫn là bit 1

`int` và `long` là kiểu có dấu, nhưng các phép toán bit làm việc trên toàn bộ mẫu bit. Bit dấu không bị bỏ qua.

Với `int`:

```java
int minusOne = -1;
int minusEight = -8;

System.out.println(Integer.toHexString(
        Integer.highestOneBit(minusOne))); // 80000000
System.out.println(Integer.toHexString(
        Integer.lowestOneBit(minusOne)));  // 1

System.out.println(Integer.toHexString(
        Integer.highestOneBit(minusEight))); // 80000000
System.out.println(Integer.toHexString(
        Integer.lowestOneBit(minusEight)));  // 8
```

Giải thích:

- `-1` có mẫu bit 32 bit toàn 1. Bit cao nhất là bit 31 (`0x80000000`), bit thấp nhất là bit 0 (`0x00000001`).
- `-8` có các bit thấp kết thúc bằng `1000`; bit thấp nhất đang bật ở vị trí 3 (`0x00000008`). Bit cao nhất vẫn là bit dấu.

Với `long`, kết quả tương tự nhưng mask cao nhất ở vị trí 63:

```java
long minusOne = -1L;
long minusEight = -8L;

System.out.println(Long.toHexString(
        Long.highestOneBit(minusOne))); // 8000000000000000
System.out.println(Long.toHexString(
        Long.lowestOneBit(minusOne)));  // 1

System.out.println(Long.toHexString(
        Long.highestOneBit(minusEight))); // 8000000000000000
System.out.println(Long.toHexString(
        Long.lowestOneBit(minusEight)));  // 8
```

Đừng diễn giải `highestOneBit(-1)` là “bit cao nhất của trị tuyệt đối”. Phương thức không lấy trị tuyệt đối; nó đọc mẫu bit của giá trị đầu vào.

## 7. Giá trị MIN_VALUE là trường hợp biên quan trọng

`Integer.MIN_VALUE` chỉ có bit dấu được bật; `Long.MIN_VALUE` cũng chỉ có bit cao nhất được bật:

```java
int intMin = Integer.MIN_VALUE;
System.out.println(Integer.toHexString(
        Integer.highestOneBit(intMin))); // 80000000
System.out.println(Integer.toHexString(
        Integer.lowestOneBit(intMin)));  // 80000000

long longMin = Long.MIN_VALUE;
System.out.println(Long.toHexString(
        Long.highestOneBit(longMin))); // 8000000000000000
System.out.println(Long.toHexString(
        Long.lowestOneBit(longMin)));  // 8000000000000000
```

Với những giá trị này, bit 1 cao nhất và thấp nhất chính là cùng một bit. Không có lỗi tràn số trong hai phương thức; chúng chỉ cô lập bit theo mẫu bit có sẵn.

## 8. Kiểm tra một số dương có phải lũy thừa của 2

Một số nguyên dương là lũy thừa của 2 khi biểu diễn nhị phân có đúng một bit 1. `highestOneBit()` có thể hỗ trợ kiểm tra:

```java
static boolean isPositivePowerOfTwo(int value) {
    return value > 0
            && Integer.highestOneBit(value) == value;
}
```

Ví dụ:

| Giá trị | highestOneBit | Là lũy thừa của 2? |
| ---: | ---: | --- |
| 1 | 1 | Có |
| 2 | 2 | Có |
| 8 | 8 | Có |
| 10 | 8 | Không |
| 16 | 16 | Có |
| 0 | 0 | Không, do điều kiện `value > 0` |
| -8 | bit dấu | Không, do điều kiện `value > 0` |

Điều kiện dương là quan trọng. Nếu chỉ so sánh `highestOneBit(value) == value`, `Integer.MIN_VALUE` cũng thỏa phép so sánh vì mẫu bit của nó chỉ có một bit 1, nhưng nó không phải số nguyên dương trong miền số học.

Có thể dùng công thức bit phổ biến `value > 0 && (value & (value - 1)) == 0` cho cùng mục tiêu. `highestOneBit()` thường dễ đọc hơn khi muốn diễn đạt rõ ý giữ bit cao nhất.

## 9. Lấy lũy thừa của 2 lớn nhất không vượt quá một số dương

Với `value > 0`, `highestOneBit(value)` chính là lũy thừa của 2 lớn nhất không vượt quá value:

```java
int value = 150;
int floorPowerOfTwo = Integer.highestOneBit(value);

System.out.println(floorPowerOfTwo); // 128
```

Ví dụ:

| value | highestOneBit(value) |
| ---: | ---: |
| 1 | 1 |
| 7 | 4 |
| 8 | 8 |
| 150 | 128 |
| 1023 | 512 |
| 1024 | 1024 |

Chỉ dùng cách diễn giải này cho số dương. Với số 0, kết quả là 0; với số âm, bit dấu có thể được trả về và không còn ý nghĩa “lũy thừa của 2 lớn nhất không vượt quá giá trị” theo nghĩa thông thường.

Đừng tự động dùng `highestOneBit(value) << 1` để tính lũy thừa 2 kế tiếp mà không kiểm tra biên. Với số gần giới hạn kiểu, phép dịch có thể tràn sang bit dấu hoặc thành 0. Hãy xác định giới hạn đầu vào và cách báo overflow theo hợp đồng của ứng dụng.

## 10. Cô lập bit 1 thấp nhất để duyệt bit mask

`lowestOneBit()` hữu ích khi cần xử lý từng cờ đang bật. Mỗi vòng lặp lấy bit thấp nhất, xử lý nó rồi xóa bit đó khỏi mask:

```java
static void visitSetBits(int flags) {
    while (flags != 0) {
        int bit = Integer.lowestOneBit(flags);
        processFlag(bit);
        flags &= ~bit;
    }
}
```

Vòng lặp dừng vì mỗi lần xóa đi đúng một bit 1. Cách này cũng hoạt động với mask âm: bit dấu có thể được xử lý như một cờ ở vị trí cao nhất. Nếu domain chỉ cho phép các cờ không âm, hãy kiểm tra điều kiện đầu vào riêng.

Một cách khác để xóa bit 1 thấp nhất là:

```java
flags &= flags - 1;
```

Hai cách có liên quan nhưng mục đích viết khác nhau:

- `lowestOneBit(flags)` lấy riêng mask của bit thấp nhất để xử lý.
- `flags & (flags - 1)` xóa bit 1 thấp nhất khỏi mask.

Khi cần xử lý chính bit vừa lấy, dùng `lowestOneBit()` giúp code thể hiện rõ ý định.

## 11. Ứng dụng với cấu trúc dữ liệu và cờ

Một số trường hợp dùng các API này:

- **Bit flags:** cô lập một cờ đang bật để tra bảng hoặc gọi xử lý tương ứng.
- **Fenwick tree (Binary Indexed Tree):** giá trị `i & -i` chính là bit 1 thấp nhất của `i`, dùng để xác định bước nhảy theo cấu trúc cây.
- **Phân tích mask:** tìm bit quan trọng nhất để xác định vùng hoặc kích thước theo lũy thừa 2.
- **Kiểm tra ranh giới:** xác định bit cao nhất được bật khi kiểm tra miền giá trị hoặc định dạng bit.
- **Mã hóa giao thức:** đọc từng cờ trong trường bit, với điều kiện đặc tả giao thức quy định đúng thứ tự và độ rộng bit.

Ví dụ lấy bước nhảy Fenwick:

```java
static int lowestSetBit(int index) {
    return Integer.lowestOneBit(index);
}

int index = 12;
System.out.println(lowestSetBit(index)); // 4
```

Trong Fenwick tree, index thường là số nguyên dương. Không truyền index bằng 0 vào vòng cập nhật nếu thuật toán dùng `index += lowestOneBit(index)`, vì `lowestOneBit(0)` bằng 0 và index sẽ không tiến triển.

## 12. Lấy vị trí bit thay vì mask

Nếu mục tiêu là lấy chỉ số bit, hãy dùng API đếm bit liên quan:

- `Integer.numberOfLeadingZeros(value)` đếm số bit 0 liên tiếp từ phía cao nhất.
- `Integer.numberOfTrailingZeros(value)` đếm số bit 0 liên tiếp từ phía thấp nhất.
- `Long` cung cấp các phương thức tương ứng cho 64 bit.

Ví dụ:

```java
int value = 0x000000B4;
int highestMask = Integer.highestOneBit(value);
int highestIndex = 31 - Integer.numberOfLeadingZeros(value);
int lowestIndex = Integer.numberOfTrailingZeros(value);

System.out.println(Integer.toHexString(highestMask)); // 80
System.out.println(highestIndex); // 7
System.out.println(lowestIndex);  // 2
```

Với `value == 0`, `numberOfLeadingZeros(0)` trả 32 và `numberOfTrailingZeros(0)` cũng trả 32; vì vậy công thức `31 - numberOfLeadingZeros(value)` cho -1. Cần xử lý zero riêng nếu đang chuyển từ mask sang chỉ số.

`highestOneBit()`/`lowestOneBit()` trả về mask; `numberOfLeadingZeros()`/`numberOfTrailingZeros()` trả về số lượng bit 0. Chọn API theo dạng kết quả cần dùng.

## 13. Dùng hexadecimal để quan sát mask

Kết quả của `highestOneBit()` có thể là số âm nếu bit dấu được bật. Khi debug, in hexadecimal thường dễ đọc mẫu bit hơn in số thập phân:

```java
int value = -1;
int highest = Integer.highestOneBit(value);
int lowest = Integer.lowestOneBit(value);

System.out.println(highest); // -2147483648
System.out.println(Integer.toHexString(highest)); // 80000000
System.out.println(Integer.toHexString(lowest));  // 1
```

`Integer.toHexString()` không thêm các số 0 ở đầu. Nếu cần hiển thị đủ 8 chữ số hex cho `int`, dùng định dạng có độ rộng cố định, chẳng hạn `String.format("%08X", value)`; với `long`, dùng `%016X`. Đây là quy tắc hiển thị, không làm thay đổi mask.

## 14. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ highestOneBit trả về chỉ số bit | Dùng nhầm mask như một vị trí | Nhớ kết quả là mask; dùng numberOfLeadingZeros để tìm vị trí |
| Nghĩ lowestOneBit đếm số bit 1 | Dùng sai cho thống kê bit | Dùng bitCount() nếu cần đếm |
| Bỏ qua đầu vào 0 | Vòng lặp xử lý bit có thể không tiến triển | Kiểm tra mask khác 0 trước khi xử lý |
| Coi số âm là trị tuyệt đối | highestOneBit có thể trả về bit dấu | Phân tích mẫu bit, không diễn giải theo độ lớn tuyệt đối |
| Chỉ kiểm thử số dương | Bỏ sót bit dấu và MIN_VALUE | Kiểm thử -1, -8, MIN_VALUE và 0 |
| Dùng Integer cho mask 64 bit | Mất các bit cao khi ép kiểu | Dùng Long và literal hậu tố L |
| So sánh kết quả với 1 để kiểm tra power of two | Chỉ nhận số 1 | So sánh highestOneBit(value) với value sau khi xác nhận value > 0 |
| Dùng highestOneBit để tính next power of two không kiểm tra tràn | Kết quả có thể âm hoặc 0 | Kiểm tra giới hạn trước khi dịch bit |
| Dùng lowestOneBit(0) làm bước nhảy | Bước nhảy bằng 0, vòng lặp không tiến triển | Bảo đảm chỉ số dương trước thuật toán |
| In mask âm dưới dạng thập phân rồi hiểu nhầm | Bit dấu trông như số âm lớn | Dùng hexadecimal để kiểm tra mẫu bit |

## 15. Bài tập thực hành

### Bài 1 — Tìm bit cao nhất và thấp nhất

Với `int value = 0xB4`, `highestOneBit()` và `lowestOneBit()` trả về gì?

**Đáp án:** highest là `0x80` (bit 7); lowest là `0x04` (bit 2).

### Bài 2 — Giá trị zero

Kết quả của `Integer.highestOneBit(0)` và `Integer.lowestOneBit(0)` là gì?

**Đáp án:** cả hai đều bằng 0 vì không có bit 1 nào được bật.

### Bài 3 — Số âm

Với `-1`, hai phương thức của Integer trả về mask nào?

**Đáp án:** highest là `0x80000000`, lowest là `0x00000001`, vì mẫu bit 32 bit của -1 toàn bit 1.

### Bài 4 — Kiểm tra lũy thừa của 2

Viết điều kiện kiểm tra một int dương là lũy thừa của 2 bằng highestOneBit().

**Đáp án:** `value > 0 && Integer.highestOneBit(value) == value`.

### Bài 5 — Lấy lũy thừa 2 thấp nhất

Với giá trị dương 150, lũy thừa của 2 lớn nhất không vượt quá 150 là bao nhiêu?

**Đáp án:** `Integer.highestOneBit(150)` trả 128.

### Bài 6 — Duyệt các bit đang bật

Viết một vòng lặp lấy từng bit 1 thấp nhất từ mask và xóa bit đó sau khi xử lý.

**Đáp án:**

```java
while (mask != 0) {
    int bit = Integer.lowestOneBit(mask);
    processFlag(bit);
    mask &= ~bit;
}
```

### Bài 7 — Mask 64 bit

Với `Long.MIN_VALUE`, highestOneBit và lowestOneBit trả về gì?

**Đáp án:** cả hai đều trả về `0x8000000000000000`, vì chỉ bit 63 được bật.

## Ghi nhớ

- `highestOneBit()` giữ bit 1 cao nhất; `lowestOneBit()` giữ bit 1 thấp nhất. Cả hai trả về mask, không phải chỉ số bit.
- `Integer` làm việc trên 32 bit; `Long` làm việc trên 64 bit. Các API này có từ Java 5.
- Đầu vào 0 cho kết quả 0 ở cả hai phương thức.
- Với số âm, bit dấu vẫn được xem là bit 1 trong mẫu bit; không lấy trị tuyệt đối trước khi diễn giải.
- Với số dương, `highestOneBit(value)` là lũy thừa 2 lớn nhất không vượt quá value.
- Kiểm tra power of two bằng `value > 0 && highestOneBit(value) == value`.
- Dùng `lowestOneBit()` để cô lập cờ thấp nhất; dùng `mask & (mask - 1)` để xóa cờ thấp nhất.
- Dùng `numberOfLeadingZeros()` hoặc `numberOfTrailingZeros()` nếu cần vị trí/số lượng bit 0 thay vì mask.
- Kiểm thử 0, số âm, MIN_VALUE và biên độ rộng kiểu; dùng hexadecimal để đọc mask dễ hơn.
