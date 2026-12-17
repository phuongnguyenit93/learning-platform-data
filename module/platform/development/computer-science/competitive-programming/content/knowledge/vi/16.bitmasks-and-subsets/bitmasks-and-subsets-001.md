# Biểu diễn nhị phân và các phép AND, OR, XOR, NOT

Các phép toán bit xử lý trực tiếp từng chữ số nhị phân của số nguyên. Trong lập trình thi đấu, chúng thường dùng để lưu nhiều trạng thái đúng/sai trong một số, kiểm tra tính chẵn lẻ, biểu diễn một tập con nhỏ hoặc kết hợp các điều kiện với chi phí thấp.

Muốn dùng đúng, cần phân biệt ba điều: giá trị số, dãy bit đang quan sát và độ rộng của kiểu dữ liệu. Đặc biệt, phép NOT đảo toàn bộ các bit thuộc kiểu của biểu thức, không tự giới hạn ở vài bit đang được in trên giấy.

Các ví dụ trong bài ưu tiên số nguyên không dấu và C++17 để việc diễn giải bit rõ ràng. Những thao tác trên tập con sẽ được dùng ở mức minh họa ý nghĩa, chưa cần một thuật toán duyệt tập con hoàn chỉnh.

## 1. Nhị phân là hệ đếm theo lũy thừa của 2

Trong hệ thập phân, mỗi vị trí có trọng số là một lũy thừa của 10. Trong hệ nhị phân, mỗi vị trí có trọng số là một lũy thừa của 2.

Ví dụ:

```text
Nhị phân:    1  0  1  1  0  0
Vị trí bit:  5  4  3  2  1  0
Trọng số:   32 16  8  4  2  1
```

Do đó:

```text
101100₂ = 1*32 + 0*16 + 1*8 + 1*4 + 0*2 + 0*1
        = 44₁₀
```

Chỉ số bit được đếm từ phải sang trái, bắt đầu bằng `0`:

- Bit `0` có trọng số `2^0 = 1`, còn gọi là bit thấp nhất.
- Bit `1` có trọng số `2^1 = 2`.
- Bit `k` có trọng số `2^k`.

Nếu các bit là `b_0, b_1, ..., b_(W-1)`, giá trị số nguyên không dấu rộng `W` bit là:

```text
x = b_0 * 2^0 + b_1 * 2^1 + ... + b_(W-1) * 2^(W-1)
```

Mỗi `b_i` chỉ nhận giá trị `0` hoặc `1`.

### 1.1. Các số 0 ở đầu

Các cách viết sau biểu diễn cùng giá trị không âm:

```text
101100₂
00101100₂
00000000 00000000 00000000 00101100₂
```

Thêm các số 0 ở đầu không thay đổi giá trị. Tuy vậy, độ rộng đang dùng rất quan trọng khi thực hiện phép đảo bit.

Một số nguyên không dấu rộng `W` bit có `2^W` mẫu bit, biểu diễn các giá trị từ `0` đến `2^W - 1`. Ví dụ:

| Độ rộng | Giá trị nhỏ nhất | Giá trị lớn nhất |
|---:|---:|---:|
| 8 bit | 0 | 255 |
| 16 bit | 0 | 65535 |
| 32 bit | 0 | 4294967295 |
| 64 bit | 0 | 18446744073709551615 |

Số lượng mẫu bit và giá trị lớn nhất khác nhau một đơn vị vì mẫu toàn 0 cũng là một giá trị.

### 1.2. Đổi một số không âm sang nhị phân

Chia liên tiếp cho 2, ghi lại số dư, rồi đọc các số dư theo chiều ngược lại:

| Phép chia | Thương | Dư |
|---|---:|---:|
| `44 / 2` | 22 | 0 |
| `22 / 2` | 11 | 0 |
| `11 / 2` | 5 | 1 |
| `5 / 2` | 2 | 1 |
| `2 / 2` | 1 | 0 |
| `1 / 2` | 0 | 1 |

Đọc từ dưới lên được `101100`. Riêng số `0` được viết là `0`; một vòng lặp chỉ chạy khi `x > 0` cần xử lý riêng trường hợp này nếu đang tạo chuỗi nhị phân.

### 1.3. Cách viết hằng số trong C++17

```cpp
unsigned int decimalValue = 44u;
unsigned int binaryValue = 0b00101100u;
unsigned int hexadecimalValue = 0x2Cu;
```

Ba biến trên nhận cùng giá trị 44. Tiền tố `0b` báo cách viết nhị phân, `0x` báo cách viết thập lục phân. Hậu tố `u` chỉ hằng số không dấu; độ rộng cụ thể còn phụ thuộc kiểu mà hằng số nhận theo quy tắc của ngôn ngữ.

Không dùng một số có các chữ số 0 và 1 để thay cho dãy nhị phân mà bỏ tiền tố. Chẳng hạn, `101100` là một số thập phân. Trong C++, một hằng số nguyên bắt đầu bằng `0` còn có thể được hiểu là bát phân; vì vậy `00101100` không phải cách viết nhị phân của 44.

Bốn bit tương ứng với một chữ số thập lục phân, nên cách viết hex thường gọn hơn khi quan sát những mặt nạ dài:

```text
0010 1100₂ = 0x2C
0001 1010₂ = 0x1A
```

## 2. Mỗi phép toán bit xử lý từng cột độc lập

Với hai toán hạng có cùng độ rộng, hãy căn thẳng các vị trí bit. Kết quả ở bit `i` chỉ phụ thuộc bit `i` của các toán hạng, không có nhớ sang cột khác như phép cộng.

Bảng chân trị cho một cặp bit:

| `a` | `b` | `a AND b` | `a OR b` | `a XOR b` |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 |

Phép NOT chỉ có một toán hạng:

| `a` | `NOT a` |
|---:|---:|
| 0 | 1 |
| 1 | 0 |

Ký hiệu toán tử trong C++:

| Tên | Toán tử | Số toán hạng |
|---|---|---:|
| AND theo bit | `&` | 2 |
| OR theo bit | `|` | 2 |
| XOR theo bit | `^` | 2 |
| NOT theo bit | `~` | 1 |

Trong C++, `^` là XOR, không phải lũy thừa. Biểu thức `2 ^ 3` có giá trị `1`, không phải `8`.

## 3. AND: giữ những bit cùng bằng 1

Bit kết quả của AND bằng 1 khi và chỉ khi cả hai bit đầu vào đều bằng 1.

Với `A = 44`, `B = 26`, quan sát ở độ rộng 8 bit:

```text
A       00101100    44
B       00011010    26
A & B   00001000     8
```

Hai số chỉ có chung bit 3 đang bật, nên kết quả là `2^3 = 8`.

### 3.1. AND với mặt nạ

Một **mặt nạ bit** là một mẫu bit được dùng để chọn hoặc điều khiển những vị trí quan tâm. Với AND:

- Mặt nạ có bit 1: giữ lại bit tương ứng của số ban đầu.
- Mặt nạ có bit 0: kết quả tại vị trí đó bị xóa về 0.

Ví dụ chỉ giữ bốn bit thấp của 44:

```text
x       00101100    44
mask    00001111    15
x&mask  00001100    12
```

Đây là thao tác giữ một phần biểu diễn, không phải giảm số lượng chữ số in ra. Những bit ngoài mặt nạ thực sự trở thành 0 trong giá trị kết quả.

### 3.2. Kiểm tra bit thấp nhất và tính chẵn lẻ

Với số nguyên không âm, bit 0 cho biết tính chẵn lẻ:

```cpp
bool isOdd = (x & 1u) != 0;
```

Lý do: mọi trọng số `2^i` với `i >= 1` đều chẵn. Chỉ bit 0 có trọng số 1 quyết định phần dư khi chia cho 2.

Kiểm tra bit bất kỳ cũng dùng cùng ý tưởng, với một mặt nạ chỉ có một bit 1. Phần dịch bit ở dưới sẽ trình bày cách tạo mặt nạ này đúng kiểu dữ liệu.

## 4. OR: giữ mọi bit xuất hiện ở ít nhất một phía

Bit kết quả của OR bằng 1 nếu ít nhất một bit đầu vào bằng 1.

```text
A       00101100    44
B       00011010    26
A | B   00111110    62
```

OR không xóa một bit vốn đã bằng 1. Nó có thể bật thêm những bit được đánh dấu bởi toán hạng còn lại.

Ví dụ bật bit 4 của 44 bằng mặt nạ `00010000`:

```text
x       00101100    44
mask    00010000    16
x|mask  00111100    60
```

Nếu bit 4 đã bật, OR với cùng mặt nạ vẫn giữ nó bằng 1. Vì vậy OR phù hợp với yêu cầu “đảm bảo bit này được bật”, không phụ thuộc trạng thái ban đầu.

Không nên dùng phép cộng thay cho OR để bật bit. Với `x = 5 = 0101₂`, cộng mặt nạ `1` cho ra `6 = 0110₂`, làm bit 0 tắt và sinh nhớ sang bit 1. Trong khi đó, `5 | 1` vẫn bằng `5`, đúng với ý nghĩa giữ bit 0 ở trạng thái bật.

## 5. XOR: bật khi hai bit khác nhau

Bit kết quả XOR bằng 1 khi hai bit đầu vào khác nhau, và bằng 0 khi chúng giống nhau.

```text
A       00101100    44
B       00011010    26
A ^ B   00110110    54
```

XOR không giống OR tại những vị trí cả hai bên đều bằng 1: OR giữ 1, còn XOR cho 0.

### 5.1. Đảo trạng thái những bit trong mặt nạ

Với một bit mặt nạ:

- XOR với 0 giữ nguyên bit ban đầu.
- XOR với 1 đảo bit: 0 thành 1, 1 thành 0.

Ví dụ đảo bit 3 của 44:

```text
x       00101100    44
mask    00001000     8
x^mask  00100100    36
```

Vì bit 3 ban đầu đang bật, nó bị tắt. Thực hiện XOR lần nữa với cùng mặt nạ sẽ bật lại và trở về 44.

XOR phù hợp với yêu cầu “đổi trạng thái”, còn OR phù hợp với yêu cầu “bật lên”. Nếu dùng XOR để bật một cờ mà không biết cờ đang tắt, lần thao tác sau có thể vô tình tắt nó.

### 5.2. Các đẳng thức cần hiểu

Với các mẫu bit cùng độ rộng:

```text
x ^ 0 = x
x ^ x = 0
(x ^ y) ^ y = x
```

Các đẳng thức đúng ở từng vị trí bit. Chẳng hạn, XOR một bit với chính nó luôn cho 0, nên cả số trở thành 0.

XOR có tính giao hoán và kết hợp:

```text
x ^ y = y ^ x
(x ^ y) ^ z = x ^ (y ^ z)
```

Vì thế khi XOR nhiều giá trị, các cặp giống nhau có thể triệt tiêu. Nếu một bài cho biết mọi giá trị xuất hiện đúng hai lần, trừ một giá trị xuất hiện đúng một lần, XOR toàn bộ dãy sẽ giữ lại giá trị xuất hiện một lần.

Giả thiết của bài toán rất quan trọng. Nếu nhiều giá trị có số lần xuất hiện lẻ, kết quả là XOR của tất cả những giá trị ấy, không nhất thiết là một phần tử đặc biệt nào trong đầu vào.
## 6. NOT: đảo tất cả bit trong độ rộng đang xét

Ở mô hình 8 bit, NOT của 44 là:

```text
x         00101100     44
NOT_8(x)  11010011    211
```

Mỗi bit đều bị đảo, kể cả các bit 0 ở đầu. Vì `255 = 11111111₂`, ta có:

```text
NOT_8(44) = 255 - 44 = 211
```

Tổng quát, nếu đảo đúng `W` bit của một số không dấu `x` thuộc miền đó:

```text
NOT_W(x) = (2^W - 1) - x
```

### 6.1. Vì sao ~44 không tự cho ra 211?

Trong C++, hằng số `44` thường có kiểu `int`. Biểu thức `~44` thực hiện phép đảo trên kiểu sau thăng hạng của toán hạng, không phải một số 8 bit chỉ vì ta đang viết 44 bằng tám chữ số nhị phân.

Muốn giải thích mẫu bit, nên chỉ rõ kiểu không dấu và độ rộng mong muốn:

```cpp
#include <cstdint>

std::uint32_t x = 44;
std::uint32_t inverted32 = static_cast<std::uint32_t>(~x);
```

Với độ rộng 32 bit, kết quả sau khi đưa về `uint32_t` là:

```text
x            00000000 00000000 00000000 00101100
inverted32   11111111 11111111 11111111 11010011

inverted32 = 4294967295 - 44 = 4294967251
```

Các kiểu `uint32_t`, `uint64_t` trong `<cstdint>` được dùng ở đây trên môi trường cung cấp các kiểu nguyên không dấu chính xác 32 và 64 bit, như các môi trường thi C++17 thông dụng.

### 6.2. Đảo chỉ n bit thấp

Nếu chỉ muốn đảo trong một miền có `n` bit, dùng mặt nạ gồm `n` bit 1:

```text
fullMask = 00...0011...11
                  n bit 1

result = (~x) & fullMask
```

Ví dụ với 8 bit:

```cpp
std::uint32_t x = 44;
std::uint32_t inverted8 = (~x) & std::uint32_t{255};
// inverted8 = 211
```

AND với 255 xóa toàn bộ bit phía trên bit 7. Vì thế kết quả được giới hạn đúng vào miền 8 bit.

Một cách tương đương là:

```cpp
std::uint32_t inverted8 = (x & std::uint32_t{255}) ^ std::uint32_t{255};
```

Nếu `x` đã được bảo đảm chỉ có 8 bit thấp, có thể viết gọn `x ^ 255`. Nếu chưa có bảo đảm ấy, XOR với 255 chỉ đảo tám bit thấp nhưng vẫn giữ các bit cao cũ; nó không tự xóa chúng.

### 6.3. Cẩn thận với uint8_t và thăng hạng số nguyên

Một biến có kiểu nhỏ không có nghĩa biểu thức trung gian vẫn giữ độ rộng nhỏ. Trong các môi trường thường gặp, kiểu `uint8_t` được thăng hạng thành `int` khi áp dụng nhiều toán tử số nguyên.

```cpp
std::uint8_t small = 44;
auto temporary = ~small;
```

Không nên coi `temporary` là một kết quả 8 bit. Nếu mục tiêu là đưa kết quả trở lại 8 bit, phải thể hiện điều đó:

```cpp
std::uint8_t inverted = static_cast<std::uint8_t>(~small);
```

Kết quả trong `inverted` là 211. Khi xuất giá trị kiểu `uint8_t`, nó thường được xử lý như một kiểu ký tự, nên có thể cần đổi sang kiểu số lớn hơn để in số:

```cpp
std::cout << static_cast<unsigned int>(inverted);
```

Để học phép toán bit và giảm các bất ngờ này, dùng `uint32_t` hoặc `uint64_t` cho biến làm việc thường dễ kiểm soát hơn.

## 7. Các tính chất để suy luận và tự kiểm tra

Xét các mẫu cùng độ rộng `W`, gọi `ALL` là mẫu toàn bit 1 và `0` là mẫu toàn bit 0.

| Phép toán | Tính chất |
|---|---|
| AND với 0 | `x & 0 = 0` |
| AND với toàn bit 1 | `x & ALL = x` |
| OR với 0 | `x | 0 = x` |
| OR với toàn bit 1 | `x | ALL = ALL` |
| AND với chính nó | `x & x = x` |
| OR với chính nó | `x | x = x` |
| XOR với chính nó | `x ^ x = 0` |
| AND với phần đảo | `x & NOT_W(x) = 0` |
| OR với phần đảo | `x | NOT_W(x) = ALL` |
| Đảo hai lần | `NOT_W(NOT_W(x)) = x` |

AND, OR, XOR đều giao hoán và kết hợp khi đang xét các toán hạng trong cùng mô hình độ rộng. Tuy nhiên, chúng không thay thế tùy ý cho nhau.

Hai đẳng thức De Morgan theo bit:

```text
NOT_W(a & b) = NOT_W(a) | NOT_W(b)
NOT_W(a | b) = NOT_W(a) & NOT_W(b)
```

Có thể kiểm tra từng cặp bit bằng bảng chân trị. Với số nguyên, các phép toán thực hiện độc lập trên từng cột nên đẳng thức vẫn đúng cho cả mẫu bit.

Trong mã C++, nếu chỉ làm việc trong `n` bit thấp của một kiểu rộng hơn, phải giữ nhất quán việc giới hạn kết quả về miền đó. Không dùng một vế NOT 8 bit và vế kia NOT 32 bit rồi so sánh hai giá trị như cùng một mô hình.

### 7.1. XOR không phải phép cộng thông thường

Ở từng bit:

```text
0 XOR 0 = 0
0 XOR 1 = 1
1 XOR 0 = 1
1 XOR 1 = 0
```

Điều này giống cộng theo mô-đun 2 tại từng vị trí, nhưng không có nhớ giữa các vị trí.

Ví dụ:

```text
5       0101
3       0011
5 ^ 3   0110 = 6
5 + 3   1000 = 8
```

Không thể lấy phép cộng thay cho XOR trong những lập luận về triệt tiêu cặp. Đẳng thức `x + x = 0` không đúng cho các số nguyên thông thường, trong khi `x ^ x = 0` luôn đúng theo bit.

## 8. Dịch bit để tạo mặt nạ đúng vị trí

Dù trọng tâm là AND, OR, XOR, NOT, cần biết một chút về dịch bit để tạo mặt nạ linh hoạt.

Với số không dấu, dịch trái một vị trí đưa các bit sang vị trí có trọng số gấp đôi và chèn bit 0 ở bên phải:

```text
00000101   5
00001010  10    sau khi dịch trái 1
```

Dịch phải đưa bit sang vị trí có trọng số nhỏ hơn, chèn bit 0 ở phía cao của số không dấu:

```text
00101100  44
00010110  22    sau khi dịch phải 1
```

Toán tử C++ là `<<` và `>>`.

### 8.1. Tạo một bit 1 tại vị trí k

```cpp
std::uint64_t bit = std::uint64_t{1} << k;
```

Điều kiện sử dụng trong bài là `0 <= k < 64`. Ví dụ `k = 3` cho mặt nạ có giá trị 8.

Không viết `1 << k` rồi cho rằng kết quả có kiểu 64 bit vì nó được gán vào một biến 64 bit. Toán hạng `1` có kiểu `int`; phép dịch được thực hiện trước phép gán. Nếu `k` vượt độ rộng hợp lệ của kiểu bên trái, việc gán vào kiểu rộng hơn ở cuối không sửa được lỗi.

Số lượng dịch phải không âm và nhỏ hơn độ rộng của toán hạng bên trái sau thăng hạng. Dịch đúng bằng độ rộng cũng không hợp lệ. Với một giá trị 64 bit, `x << 64` không phải cách tạo ra 0, và `1ULL << 64` không phải cách biểu diễn `2^64` trong một kiểu chỉ rộng 64 bit.

### 8.2. Khi nào dịch trái tương đương nhân?

Nếu không có bit giá trị nào bị mất, dịch trái `k` bit của số không dấu tương đương nhân với `2^k`. Nếu vượt miền biểu diễn của kiểu không dấu, kết quả tuân theo số học mô-đun của kiểu đó, không còn là tích toán học đầy đủ.

Với số không dấu, dịch phải `k` bit tương đương lấy phần nguyên của phép chia cho `2^k`.

Không nên chuyển nguyên các diễn giải này sang số âm. Trong C++17, một số phép dịch trên kiểu có dấu có điều kiện riêng, và dịch phải số âm phụ thuộc cách hiện thực. Khi đang thao tác mẫu bit, ưu tiên kiểu không dấu và tránh trộn kiểu để mục đích được thể hiện rõ.

### 8.3. Tạo mặt nạ n bit thấp trong miền 64 bit

Với `0 <= n < 64`:

```cpp
std::uint64_t lowMask = (std::uint64_t{1} << n) - 1;
```

Ví dụ `n = 4`:

```text
1 << 4   00010000
trừ 1    00001111
```

Công thức cũng cho 0 khi `n = 0`. Nhưng `n = 64` cần xử lý riêng vì không được dịch 64 vị trí:

```cpp
#include <cstdint>
#include <limits>

std::uint64_t makeLowMask(unsigned int n) {
    // Tien dieu kien: n <= 64.
    if (n == 64) {
        return std::numeric_limits<std::uint64_t>::max();
    }
    return (std::uint64_t{1} << n) - 1;
}
```

Hàm này không kiểm tra đầu vào vượt 64; người gọi phải bảo đảm tiền điều kiện đã nêu. Không nên bỏ qua trường hợp biên chỉ vì những ví dụ nhỏ đều hoạt động.

## 9. Bốn thao tác cơ bản trên một cờ

Giả sử `x` có kiểu `uint64_t`, `0 <= k < 64`, và:

```cpp
std::uint64_t bit = std::uint64_t{1} << k;
```

| Yêu cầu | Biểu thức | Lý do |
|---|---|---|
| Kiểm tra bit k | `(x & bit) != 0` | AND giữ riêng vị trí cần xem |
| Bật bit k | `x |= bit` | OR với 1 làm bit đó thành 1 |
| Tắt bit k | `x &= ~bit` | Mặt nạ chỉ có 0 tại vị trí cần xóa |
| Đảo bit k | `x ^= bit` | XOR với 1 đổi trạng thái |

Các phép gán kết hợp có ý nghĩa như `x = x | bit`, `x = x & ~bit`, `x = x ^ bit` trong những ví dụ biến đơn giản này.

Không viết `x &= bit` khi muốn tắt bit `k`: phép ấy giữ riêng bit `k` và xóa các bit khác. Muốn xóa một vị trí, cần phủ định mặt nạ đơn bit trước khi AND.

Ví dụ độc lập, cùng bắt đầu từ `x = 13 = 1101₂`:

| Thao tác | Kết quả nhị phân thấp | Giá trị |
|---|---|---:|
| Kiểm tra bit 0 | Đang bật | 1 nếu đổi kết quả kiểm tra sang số |
| Kiểm tra bit 1 | Đang tắt | 0 |
| Bật bit 1 | `1111` | 15 |
| Tắt bit 2 | `1001` | 9 |
| Đảo bit 3 | `0101` | 5 |

Các hàng sửa đổi trong bảng không được thực hiện nối tiếp nhau; mỗi hàng dùng lại giá trị ban đầu 13. Khi làm bài có chuỗi cập nhật, phải theo dõi giá trị sau từng bước.
## 10. Phân biệt toán tử theo bit với toán tử logic

Các cặp sau có mục đích khác nhau:

| Theo bit | Logic | Khác biệt chính |
|---|---|---|
| `a & b` | `a && b` | `&` kết hợp từng bit; `&&` xét đúng/sai |
| `a | b` | `a || b` | `|` kết hợp từng bit; `||` xét đúng/sai |
| `~a` | `!a` | `~` đảo các bit; `!` đảo giá trị logic |

Khi chuyển một số nguyên sang điều kiện logic, `0` là sai, số khác `0` là đúng. Toán tử logic dựng sẵn trả kết quả kiểu `bool`, không trả lại mẫu bit của toán hạng.

Ví dụ:

```text
6       = 0110₂
3       = 0011₂

6 & 3   = 0010₂ = 2
6 && 3  = true

6 | 3   = 0111₂ = 7
6 || 3  = true

!6      = false
```

Trong một câu `if`, cả `2` và `true` đều được hiểu là đúng. Vì vậy có những ví dụ dùng sai toán tử nhưng vẫn cho cùng nhánh điều kiện, làm lỗi khó bị phát hiện. Hãy kiểm tra giá trị thực sự hoặc chọn dữ liệu có các bit 1 không trùng nhau, chẳng hạn `2` và `4`:

```text
2 & 4  = 0        vì không có bit 1 chung
2 && 4 = true     vì cả hai số đều khác 0
```

### 10.1. Đánh giá ngắn mạch

Với các toán tử logic dựng sẵn:

- `a && b`: nếu `a` sai, không đánh giá `b`.
- `a || b`: nếu `a` đúng, không đánh giá `b`.

Các toán tử theo bit `&` và `|` không có quy tắc bỏ qua toán hạng còn lại như vậy.

Ví dụ một điều kiện tránh phép chia cho 0:

```cpp
if (denominator != 0 && numerator / denominator > 2) {
    // Dieu kien da duoc kiem tra an toan voi denominator khac 0.
}
```

Không đổi `&&` thành `&` trong điều kiện trên. Dù cả hai vế đều là biểu thức so sánh, toán tử theo bit không dùng vế đầu để bỏ qua phép chia ở vế sau.

### 10.2. Dùng dấu ngoặc khi kiểm tra bit

Nên viết:

```cpp
bool enabled = (x & bit) != 0;
```

Không viết:

```cpp
bool enabled = x & bit != 0;
```

Toán tử `!=` có độ ưu tiên cao hơn AND theo bit, nên dòng thứ hai được hiểu là:

```cpp
bool enabled = x & (bit != 0);
```

Nếu `bit` là một mặt nạ khác 0, biểu thức trong ngoặc trở thành `true`, được dùng như 1 trong phép AND. Kết quả lúc ấy có thể chỉ phản ánh bit thấp nhất của `x`, thay vì vị trí mà ta muốn kiểm tra.

Cũng không so sánh `(x & bit) == 1` cho mọi vị trí. Nếu bit 3 đang bật, `x & 8` trả về `8`, không phải `1`. Điều kiện tổng quát là khác 0, hoặc bằng đúng mặt nạ đơn bit đang kiểm tra.

## 11. Chương trình C++17 quan sát bốn phép toán

Chương trình dưới đây nhận hai số nguyên `a`, `b`, mỗi số trong khoảng `0..255`. Nó in AND, OR, XOR và phép đảo **đúng 8 bit thấp của a**. Kết quả mỗi dòng gồm tên phép toán, biểu diễn 8 bit và giá trị thập phân.

Ở đây dùng biến 32 bit để tính, sau đó dùng mặt nạ 255 khi cần kết quả NOT 8 bit. `bitset<8>` giúp hiển thị tám vị trí; bản thân việc hiển thị không thay thế bước giới hạn giá trị.

```cpp
#include <bitset>
#include <cstdint>
#include <iostream>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    uint32_t a, b;
    cin >> a >> b;
    // De bai cua chuong trinh bao dam 0 <= a, b <= 255.

    const uint32_t fullMask = 255;
    uint32_t andValue = a & b;
    uint32_t orValue = a | b;
    uint32_t xorValue = a ^ b;
    uint32_t not8Value = (~a) & fullMask;

    auto print = [](const char *name, uint32_t value) {
        cout << name << ' ' << bitset<8>(value) << ' ' << value << '\n';
    };

    print("AND", andValue);
    print("OR", orValue);
    print("XOR", xorValue);
    print("NOT8_A", not8Value);
}
```

Với đầu vào:

```text
44 26
```

Đầu ra cần có theo bảng chân trị:

```text
AND 00001000 8
OR 00111110 62
XOR 00110110 54
NOT8_A 11010011 211
```

Các giá trị trên là kết quả suy ra từ phép tính bit, không phải báo cáo đã chạy hoặc nộp chương trình.

### 11.1. Độ phức tạp

Với các số nằm trong một kiểu nguyên có độ rộng cố định và được xử lý như một từ máy, mỗi phép AND, OR, XOR, NOT có chi phí `O(1)` trong mô hình phân tích thông thường. Chương trình in một số dòng cố định và tám bit mỗi kết quả, nên thời gian, bộ nhớ bổ sung đều là `O(1)` theo kích thước dữ liệu đầu vào đã quy định.

Nếu biểu diễn các số bằng chuỗi nhị phân dài `L`, phép kết hợp từng bit trên toàn chuỗi cần xử lý `L` vị trí, thường là `O(L)`. Không nên dùng kết luận “mọi phép bit đều hằng số” cho các số có độ dài tăng tùy ý hoặc một tập hợp được lưu bằng nhiều từ máy.

## 12. Cách nhìn một mặt nạ như một tập nhỏ

Giả sử có bốn đối tượng mang chỉ số `0, 1, 2, 3`. Ta quy ước:

```text
Bit i bằng 1 <=> đối tượng i có mặt trong tập
```

Mặt nạ `1101₂ = 13` biểu diễn tập `{0, 2, 3}`. Vị trí bit được đọc từ phải sang trái; chữ số 1 ngoài cùng bên trái trong mẫu bốn bit này tương ứng đối tượng 3, không phải đối tượng 0.

Xét:

```text
A = 1101₂ = {0, 2, 3}
B = 0110₂ = {1, 2}
```

| Ý nghĩa tập hợp | Phép bit | Kết quả |
|---|---|---|
| Có trong cả A và B | `A & B` | `0100₂ = {2}` |
| Có trong ít nhất một tập | `A | B` | `1111₂ = {0, 1, 2, 3}` |
| Có trong đúng một tập | `A ^ B` | `1011₂ = {0, 1, 3}` |
| Có trong A, không có trong B | `A & ~B` | `1001₂ = {0, 3}` trong bốn bit thấp |
| Không có trong A, xét vũ trụ bốn đối tượng | `(~A) & 1111₂` | `0010₂ = {1}` |

Phần bù phải có một **vũ trụ xác định**. Khi chỉ có bốn đối tượng, các bit từ 4 trở lên không biểu diễn đối tượng hợp lệ; chúng phải được loại bằng mặt nạ khi lấy phần bù.

Với phép hiệu `A & ~B`, nếu `A` đã bảo đảm chỉ chứa bit trong vũ trụ, các bit cao do `~B` tạo ra không thể lọt vào kết quả vì bị AND với các bit cao bằng 0 của `A`.

### 12.1. Những kiểm tra đơn giản trên nhiều cờ

Giả sử `selected` là các cờ đang bật, `required` là các cờ cần kiểm tra, và hai mặt nạ theo cùng một quy ước:

```cpp
bool hasAny = (selected & required) != 0;
bool hasAll = (selected & required) == required;
bool hasNone = (selected & required) == 0;
```

- `hasAny`: có ít nhất một cờ được yêu cầu đang bật.
- `hasAll`: mọi cờ được yêu cầu đều đang bật.
- `hasNone`: không có cờ được yêu cầu nào đang bật.

Nếu `required = 0`, `hasAny` là sai, `hasAll` là đúng, `hasNone` là đúng. Đây là hệ quả của các định nghĩa: không có yêu cầu nào bị thiếu và cũng không có cờ yêu cầu nào được chọn.

Không thay điều kiện “có tất cả” bằng `(selected & required) != 0`, vì một bit chung chưa bảo đảm toàn bộ các bit yêu cầu đều có mặt.

### 12.2. Lưu nhiều trạng thái không làm mất số lượng cấu hình

`n` cờ độc lập có `2^n` tổ hợp đúng/sai. Một mặt nạ có thể lưu gọn một tổ hợp, nhưng duyệt tất cả các tổ hợp vẫn cần xét `2^n` trường hợp.

Một kiểu 64 bit lưu được 64 cờ đơn giản không có nghĩa mọi thuật toán duyệt toàn bộ tập con của 64 đối tượng đều khả thi. Cần phân biệt khả năng **biểu diễn một trạng thái** với chi phí **liệt kê mọi trạng thái**.

## 13. Chọn kiểu dữ liệu và giữ nhất quán độ rộng

Khi dùng bit trong một bài thi, nên quyết định từ đầu:

1. Có bao nhiêu bit có ý nghĩa trong mô hình bài toán?
2. Dùng kiểu nào để chứa chúng?
3. Mọi mặt nạ được tạo với toán hạng bên trái đủ rộng chưa?
4. Có phép phủ định nào cần xóa các bit ngoài miền không?
5. Đầu vào, hằng số và biến trung gian có bị trộn có dấu với không dấu không?

Ví dụ, nếu có tối đa 60 đối tượng, `uint64_t` có thể chứa một bit cho mỗi đối tượng, và `uint64_t{1} << k` với `0 <= k < 60` tạo đúng mặt nạ đơn bit. Với `n = 60`, mặt nạ miền là `(uint64_t{1} << 60) - 1`.

Không chọn kiểu chỉ dựa vào một giá trị mẫu nhỏ. Một chương trình đúng cho bit 3 có thể sai khi đề yêu cầu bit 40 nếu vẫn dùng `1 << k` với `1` kiểu `int`.

Khi chỉ in tám bit thấp bằng `bitset<8>`, phần hiển thị có thể trông đúng dù biến chứa nhiều bit cao đang bật. Nếu cần kiểm tra giá trị thực, hãy in cả giá trị thập phân hoặc dùng độ rộng hiển thị khớp với kiểu đang xét.

Nếu đầu vào cho số âm nhưng thuật toán muốn thao tác mẫu bit của chúng, cần có quy ước rõ về chuyển đổi và độ rộng. Không tự đổi bài toán số học có dấu thành bài toán không dấu mà chưa xét ý nghĩa của kết quả. Trong bài cơ bản này, các ví dụ bit sử dụng miền không âm hoặc mẫu không dấu đã xác định.

## 14. Các lỗi thường gặp và cách tìm nguyên nhân

| Biểu hiện | Nguyên nhân thường gặp | Cách kiểm tra hoặc sửa |
|---|---|---|
| XOR bị tính như lũy thừa | Dùng `^` theo thói quen ký hiệu toán học | Viết lại mục tiêu; trong C++ `^` chỉ là XOR |
| Bật cờ lần thứ hai lại làm cờ tắt | Dùng XOR thay OR | Bật bằng `|=`, đảo mới dùng `^=` |
| Xóa một bit nhưng mất các bit còn lại | Dùng `x & bit` thay vì `x & ~bit` | Viết mặt nạ ra nhị phân để quan sát |
| Bit cao đang bật nhưng kiểm tra cho sai | So sánh `(x & bit) == 1` | Kiểm tra khác 0 hoặc bằng đúng `bit` |
| Kiểm tra vị trí khác thành kiểm tra chẵn lẻ | Thiếu ngoặc trong `x & bit != 0` | Viết `(x & bit) != 0` |
| NOT cho số lớn ngoài dự kiến | Chưa xác định độ rộng hoặc chưa giới hạn miền | Chọn kiểu rõ ràng và AND với mặt nạ miền |
| Biến 8 bit nhưng biểu thức trung gian rộng hơn | Thăng hạng số nguyên | Đổi về đúng kiểu hoặc dùng mặt nạ tường minh |
| In giá trị uint8_t thành ký tự lạ | Kiểu được xuất như ký tự | Ép sang `unsigned int` khi in số |
| Phép dịch chỉ sai ở vị trí lớn | Toán hạng `1` không đủ rộng | Tạo mặt nạ bằng kiểu đủ rộng trước khi dịch |
| Dùng `&&` nhưng mong giữ giao các bit | Nhầm logic với toán theo bit | Chọn `&` khi cần mẫu bit, giữ `&&` khi cần điều kiện logic |
| Phần bù chứa nhiều đối tượng không có thật | Không giới hạn theo vũ trụ của tập | Dùng `(~mask) & fullMask` |

Khi một phép toán sai, cách kiểm tra trực tiếp thường hiệu quả hơn việc đổi toán tử theo phỏng đoán: in hai toán hạng với cùng độ rộng, gạch từng cột, áp dụng bảng chân trị rồi so sánh với kết quả.

## 15. Tự tạo ca kiểm thử

Các giá trị dưới đây đều xét trên mô hình 8 bit đối với cột NOT. Chúng là kết quả đối chiếu từ định nghĩa, không phải khẳng định chương trình đã vượt qua hệ thống chấm.

| `a` | `b` | `a & b` | `a | b` | `a ^ b` | `NOT_8(a)` |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 | 255 |
| 255 | 0 | 0 | 255 | 255 | 0 |
| 255 | 255 | 255 | 255 | 0 | 0 |
| 44 | 26 | 8 | 62 | 54 | 211 |
| 170 | 85 | 0 | 255 | 255 | 85 |
| 128 | 128 | 128 | 128 | 0 | 127 |

Ca `170 = 10101010₂` và `85 = 01010101₂` kiểm tra các bit xen kẽ. Ca `128` kiểm tra vị trí cao nhất trong miền 8 bit. Ca hai toán hạng bằng nhau phân biệt rõ OR và XOR.

Với các thao tác trên cờ, nên thử:

- Bit ban đầu tắt, rồi bật một lần và bật lần nữa: phải vẫn bật.
- Bit ban đầu bật, rồi tắt một lần và tắt lần nữa: phải vẫn tắt.
- Đảo cùng một bit hai lần: phải trở lại giá trị ban đầu.
- Thay đổi một bit: các bit khác phải giữ nguyên.
- Bit `0` và bit cao nhất được phép sử dụng: cả hai phải hoạt động đúng.

Có thể kiểm tra các đẳng thức thay vì chỉ kiểm tra vài kết quả cố định. Ví dụ, với `a`, `b` trong miền 8 bit:

```text
(a ^ b) ^ b = a
(a & b) | (a ^ b) = a | b
a & NOT_8(a) = 0
a | NOT_8(a) = 255
```

Nếu đối chiếu tự động trên miền nhỏ, có thể dùng một cách tính độc lập: lấy từng chữ số nhị phân bằng phép chia và dư cho 2, áp dụng bảng chân trị, rồi dựng lại tổng trọng số. Bộ đối chiếu ấy chậm hơn toán tử máy nhưng phù hợp để kiểm tra định nghĩa trên dữ liệu nhỏ.

## 16. Đọc phản hồi chấm và khoanh vùng lỗi

**Wrong Answer ở các số nhỏ:** kiểm tra bảng chân trị, thứ tự chỉ số bit, việc dùng XOR hay OR, và ngoặc trong điều kiện. Một biểu thức chỉ thiếu ngoặc có thể luôn nhìn vào bit 0.

**Wrong Answer sau phép NOT:** xác định kết quả cần là phần bù trong bao nhiêu bit. In đủ độ rộng và xem các bit cao có bị bỏ quên không. Đồng thời kiểm tra kiểu của biểu thức trung gian khi dùng những kiểu nhỏ.

**Lỗi chỉ xuất hiện với giá trị lớn:** xem lại kiểu của hằng số tạo mặt nạ và giới hạn lượng dịch. Việc biến nhận kết quả có 64 bit không bảo đảm phép dịch trước đó được thực hiện trên 64 bit.

**Runtime Error hoặc kết quả thay đổi theo cấu hình biên dịch:** kiểm tra lượng dịch âm, dịch không nhỏ hơn độ rộng và các thao tác có dấu không thỏa điều kiện. Không dùng một lần chạy tình cờ ra kết quả mong muốn để chứng minh biểu thức hợp lệ.

**Time Limit Exceeded trong bài mặt nạ:** phân biệt thao tác trên một mặt nạ với số lượng mặt nạ phải duyệt. Bản thân AND là nhanh, nhưng vòng lặp qua `2^n` tổ hợp vẫn có thể quá lớn. Cần phân tích thuật toán bao quanh các phép bit.

## 17. Bài tập tự kiểm tra

### Câu 1

Đổi `22` và `13` sang nhị phân, rồi tính AND, OR và XOR của chúng. Có thể dùng 5 bit để quan sát.

### Câu 2

Phần bù 8 bit của 22 là bao nhiêu? Vì sao câu trả lời thay đổi nếu đảo trong miền 32 bit?

### Câu 3

Với `x = 40`, bit 3 có đang bật không? Biểu thức `(x & 8) == 1` cho kết quả gì, và vì sao không phù hợp để kiểm tra bit đó?

### Câu 4

Từ `x = 13`, hãy bật bit 1 hai lần bằng OR. Sau đó xét một phép thử độc lập: cũng từ 13, đảo bit 1 hai lần bằng XOR. So sánh kết quả sau lần thứ nhất và thứ hai.

### Câu 5

Có năm đối tượng từ 0 đến 4. Tập A gồm `{0, 2, 4}`, tập B gồm `{1, 2}`. Hãy viết mặt nạ của hai tập, tìm giao, hợp và phần bù của A trong vũ trụ năm đối tượng.

### Câu 6

Một bạn viết `uint64_t bit = 1 << 40;`. Vì sao kiểu của biến `bit` chưa đủ để bảo đảm biểu thức đúng? Hãy sửa phần tạo mặt nạ.

### Câu 7

Hai điều kiện `(2 & 4) != 0` và `2 && 4` có cùng kết quả không? Hãy giải thích theo cả mẫu bit và giá trị logic.

## 18. Đáp án tự đối chiếu

### Câu 1

```text
22        10110
13        01101
AND       00100 = 4
OR        11111 = 31
XOR       11011 = 27
```

### Câu 2

`22 = 00010110₂`, nên phần bù 8 bit là `11101001₂ = 233`. Cũng có thể tính `255 - 22 = 233`.

Trong miền không dấu 32 bit, các bit cao vốn bằng 0 cũng bị đảo thành 1, nên kết quả là `4294967295 - 22 = 4294967273`. Cùng một giá trị đầu vào nhưng hai độ rộng phủ định khác nhau cho hai giá trị đầu ra khác nhau.

### Câu 3

`40 = 101000₂`, gồm các bit 5 và 3 đang bật. `40 & 8 = 8`, nên `(40 & 8) == 1` là sai dù bit 3 có bật. Dùng `(40 & 8) != 0` để kiểm tra.

### Câu 4

Với OR: `13 | 2 = 15`, rồi `15 | 2 = 15`. Cờ sau khi bật vẫn được giữ bật.

Với XOR: `13 ^ 2 = 15`, rồi `15 ^ 2 = 13`. Lần đầu bật bit 1, lần sau tắt nó, trở về giá trị ban đầu.

### Câu 5

```text
A           10101₂ = 21
B           00110₂ = 6
A & B       00100₂ = 4  = {2}
A | B       10111₂ = 23 = {0, 1, 2, 4}
NOT_5(A)    01010₂ = 10 = {1, 3}
```

Mặt nạ vũ trụ là `11111₂ = 31`, nên phần bù được tính bằng `(~A) & 31` trong một kiểu không dấu phù hợp.

### Câu 6

Toán hạng trái `1` có kiểu `int`; phép dịch xảy ra trước khi gán kết quả vào `uint64_t`. Trên môi trường có `int` 32 bit, dịch 40 vị trí không hợp lệ. Viết:

```cpp
std::uint64_t bit = std::uint64_t{1} << 40;
```

Số 1 đã có kiểu đủ rộng trước khi thực hiện phép dịch.

### Câu 7

Không. `2 = 0010₂`, `4 = 0100₂` không có vị trí nào cùng bằng 1 nên `2 & 4 = 0`, điều kiện thứ nhất là sai. Cả 2 và 4 đều khác 0 nên chúng đều đúng về mặt logic, do đó `2 && 4` là đúng.