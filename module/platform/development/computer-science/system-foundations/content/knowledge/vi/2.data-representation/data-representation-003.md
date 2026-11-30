# Phép toán bit, mặt nạ và dịch bit logic, số học

## 1. Vì sao cần thao tác trực tiếp trên bit?

Máy tính lưu và xử lý dữ liệu dưới dạng các bit 0 và 1. Phần lớn chương trình làm việc với số nguyên, ký tự, cấu trúc dữ liệu hoặc đối tượng cấp cao; trình biên dịch và CPU chuyển các thao tác đó thành những lệnh trên thanh ghi và bộ nhớ. Trong một số bài toán, lập trình viên cần kiểm soát trực tiếp từng bit để biểu diễn trạng thái gọn, giải mã trường dữ liệu, thao tác cờ, xử lý giao thức hoặc tối ưu một phép tính.

**Phép toán bit (bitwise operation)** thực hiện trên từng vị trí bit của toán hạng. **Mặt nạ bit (bit mask)** là một mẫu bit dùng để chọn, bật, tắt hoặc đảo một số vị trí. **Dịch bit (bit shift)** di chuyển các bit sang trái hoặc phải theo một số vị trí xác định.

Các kỹ thuật này xuất hiện trong:

- Cờ trạng thái và quyền truy cập, ví dụ một số bit biểu thị đọc, ghi và thực thi.
- Thanh ghi điều khiển thiết bị và các trường trạng thái phần cứng.
- Giao thức mạng, định dạng tệp và header nhị phân.
- Mã hóa, checksum, hash và thuật toán mật mã.
- Bộ cấp phát bộ nhớ, bitmap, bộ lập lịch và cấu trúc dữ liệu hiệu quả.

Trong môn **Computer Science System Foundations**, chủ đề này nối biểu diễn số nhị phân với logic số, kiến trúc CPU, ngôn ngữ C và cách dữ liệu được đóng gói trong bộ nhớ hoặc truyền qua hệ thống.

## 2. Đọc một giá trị dưới dạng bit

Một số nguyên có độ rộng cố định gồm một số vị trí bit. Ví dụ, xét mẫu 8 bit:

~~~text
Bit index:  7 6 5 4 3 2 1 0
Bit value:  1 0 1 1 0 0 1 0
Weight:   128 64 32 16 8 4 2 1
~~~

Mẫu nhị phân 10110010 có giá trị không dấu:

\[
128 + 32 + 16 + 2 = 178
\]

Vị trí ngoài cùng bên phải là bit thấp nhất (least significant bit, LSB), thường đánh số 0. Vị trí ngoài cùng bên trái là bit cao nhất (most significant bit, MSB), ở đây đánh số 7.

Với một số nguyên không dấu có N bit, bit thứ k có trọng số \(2^k\), trong đó \(0 \le k < N\). Giá trị của số có thể viết:

\[
x = \sum_{k=0}^{N-1} b_k 2^k,\quad b_k \in \{0,1\}
\]

Ví dụ, 8 bit có 256 mẫu khác nhau, biểu diễn các giá trị không dấu từ 0 đến 255. Nếu cùng 8 bit đó được hiểu là số có dấu theo bù hai, phạm vi là -128 đến 127. Mẫu bit không tự mang ý nghĩa số nguyên có dấu hay không dấu; kiểu dữ liệu và quy ước diễn giải quyết định ý nghĩa.

Khi viết mã, cần biết độ rộng của kiểu dữ liệu đang thao tác. Các ví dụ dưới đây dùng kiểu **uint32_t** trong C, tức kiểu số nguyên không dấu có đúng 32 bit khi implementation cung cấp kiểu này.

## 3. Bốn phép toán bit cơ bản

Các phép AND, OR, XOR và NOT áp dụng riêng cho từng cặp bit tương ứng.

| A | B | A AND B | A OR B | A XOR B |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 |

### 3.1. AND — phép VÀ bit

Kết quả bằng 1 chỉ khi cả hai bit đầu vào đều bằng 1.

\[
0 \land 0 = 0,\quad 0 \land 1 = 0,\quad
1 \land 0 = 0,\quad 1 \land 1 = 1
\]

AND thường dùng để giữ lại các bit được chọn và xóa các bit còn lại. Ví dụ:

~~~text
  10110110
& 00001111
-----------
  00000110
~~~

Mặt nạ 00001111 giữ bốn bit thấp nhất. Các bit cao hơn bị đưa về 0.

### 3.2. OR — phép HOẶC bit

Kết quả bằng 1 nếu ít nhất một trong hai bit đầu vào bằng 1.

~~~text
  10110000
| 00000101
-----------
  10110101
~~~

OR thường dùng để bật một hoặc nhiều bit mà không làm thay đổi các bit khác.

### 3.3. XOR — phép HOẶC loại trừ bit

Kết quả bằng 1 khi hai bit khác nhau:

\[
0 \oplus 0 = 0,\quad 0 \oplus 1 = 1,\quad
1 \oplus 0 = 1,\quad 1 \oplus 1 = 0
\]

~~~text
  10110110
^ 00001111
-----------
  10111001
~~~

XOR có một số tính chất hữu ích:

- \(x \oplus 0 = x\): XOR với 0 giữ nguyên bit.
- \(x \oplus x = 0\): XOR một giá trị với chính nó tạo ra 0.
- \(x \oplus y = y \oplus x\): có tính giao hoán.
- \((x \oplus y) \oplus y = x\): XOR cùng một mặt nạ hai lần khôi phục giá trị ban đầu.

Vì vậy XOR thường dùng để đảo có chọn lọc một số bit, so sánh sự khác biệt giữa hai mẫu bit hoặc xây dựng một số thuật toán mã hóa và kiểm tra.

### 3.4. NOT — phép PHỦ ĐỊNH bit

NOT đảo từng bit: 0 thành 1 và 1 thành 0.

~~~text
~ 10110010
-----------
  01001101
~~~

Kết quả phụ thuộc độ rộng của kiểu dữ liệu. Với 8 bit, NOT của 10110010 là 01001101. Với 32 bit, phép NOT đảo cả 32 bit. Trong C, biểu thức ~x chịu integer promotions trước khi thực hiện, nên khi viết mã cần chú ý kiểu của toán hạng và kiểu kết quả. Nếu cần kết quả đúng 8 bit, có thể chuyển kết quả về uint8_t sau khi phủ định, chẳng hạn (uint8_t)~value. Dùng kiểu unsigned có độ rộng đã biết giúp tránh nhầm lẫn.

## 4. Phân biệt phép toán bit và phép toán logic

Trong C, các toán tử bit và toán tử logic có ý nghĩa khác nhau:

| Mục đích | Toán tử bit | Toán tử logic |
|---|---|---|
| AND | & | && |
| OR | \| | \|\| |
| NOT | ~ | ! |
| XOR | ^ | Không có toán tử XOR logic riêng |

Phép toán bit thao tác trên từng bit của số nguyên. Phép toán logic đánh giá điều kiện đúng hoặc sai; trong C, giá trị 0 là false và giá trị khác 0 là true, kết quả của toán tử logic có kiểu int và bằng 0 hoặc 1.

Ví dụ:

~~~c
unsigned int a = 6;  /* Nhị phân ...0110 */
unsigned int b = 3;  /* Nhị phân ...0011 */

unsigned int bits = a & b;  /* 2: ...0010 */
int both_true = (a != 0) && (b != 0); /* 1: true */
~~~

Một khác biệt quan trọng nữa: && và || có tính short-circuit. Nếu vế trái đã quyết định kết quả, vế phải có thể không được đánh giá. Các phép & và | không có ngữ nghĩa short-circuit đó. Dùng nhầm toán tử có thể làm thay đổi cả kết quả lẫn hành vi chương trình.

## 5. Mặt nạ bit là gì?

**Mặt nạ bit** là một giá trị có các bit 1 ở những vị trí cần chọn hoặc tác động. Các bit 0 thường biểu thị vị trí không quan tâm trong phép AND, OR hoặc XOR tương ứng.

Ví dụ, mặt nạ 8 bit để chọn ba bit thấp nhất:

~~~text
Mask:       00000111
Data:       11010110
Data & Mask 00000110
~~~

Mặt nạ có thể được tạo từ một bit đơn lẻ. Với chỉ số bit k:

\[
mask = 1 \ll k
\]

Nghĩa là dịch số 1 sang trái k vị trí. Trong mã C dùng kiểu unsigned, biểu thức nên có kiểu và độ rộng phù hợp. Chỉ số k phải nhỏ hơn số bit của kiểu dữ liệu; dịch bằng hoặc vượt quá độ rộng là hành vi không xác định trong C.

Ví dụ, với số nguyên không dấu 32 bit, bit số 5 được chọn bởi:

~~~c
uint32_t mask = UINT32_C(1) << 5;
~~~

Mẫu bit của mask có duy nhất bit 5 bằng 1, tức giá trị 32.

## 6. Bật, tắt, đảo và kiểm tra một bit

Bốn thao tác thường gặp có thể được viết gọn bằng mặt nạ.

Giả sử x là một giá trị unsigned và mask có bit 1 tại những vị trí cần thao tác.

| Thao tác | Biểu thức | Tác dụng |
|---|---|---|
| Bật bit (set) | **x \|= mask** | Các bit có mask=1 trở thành 1 |
| Tắt bit (clear) | **x &= ~mask** | Các bit có mask=1 trở thành 0 |
| Đảo bit (toggle) | **x ^= mask** | Các bit có mask=1 bị đảo |
| Kiểm tra bit (test) | **(x & mask) != 0** | Kiểm tra có ít nhất một bit được chọn đang bằng 1 |

Ví dụ với một cờ 8 bit ban đầu là 00010010 và mask 00000100:

~~~text
Set:
  00010010
| 00000100
-----------
  00010110

Clear:
  00010110
& 11111011
-----------
  00010010

Toggle:
  00010010
^ 00000100
-----------
  00010110
~~~

Để kiểm tra bit thứ 4, tạo mask 00010000 rồi tính AND. Nếu kết quả khác 0, bit đó đang bật.

~~~c
#include <stdint.h>
#include <stdbool.h>

bool is_bit_set(uint32_t value, unsigned bit) {
    if (bit >= 32) {
        return false;
    }

    uint32_t mask = UINT32_C(1) << bit;
    return (value & mask) != 0;
}
~~~

Trong ví dụ, điều kiện bit < 32 bảo đảm số lần dịch hợp lệ. Nếu bit là đầu vào không đáng tin cậy, kiểm tra phạm vi là cần thiết trước khi dịch.

## 7. Trích xuất và cập nhật một trường bit

Một số định dạng đóng gói nhiều trường trong cùng một số nguyên. Ví dụ, một byte có thể dành hai bit cho phiên bản, ba bit cho loại thông điệp và ba bit cho cờ trạng thái.

Giả sử một byte có cấu trúc:

~~~text
Bit:       7 6 | 5 4 3 | 2 1 0
Field:     Ver | Type  | Flags
Width:      2  |   3   |   3
~~~

Để trích xuất một trường, dịch trường đó về phía phải rồi AND với mặt nạ có số bit 1 bằng độ rộng trường.

Với trường Flags nằm ở ba bit thấp nhất:

~~~c
uint8_t flags = header & 0x07;
~~~

Với trường Type ở bit 3 đến bit 5:

~~~c
uint8_t type = (header >> 3) & 0x07;
~~~

Để cập nhật một trường, cần xóa trường cũ rồi chèn giá trị mới vào đúng vị trí:

1. Tạo mặt nạ của trường.
2. Dịch mặt nạ đến vị trí trường.
3. Dùng AND với phủ định mặt nạ để xóa các bit cũ.
4. Giới hạn giá trị mới trong độ rộng trường.
5. Dịch giá trị mới đến vị trí và OR vào.

Ví dụ, thay ba bit Type trong byte:

~~~c
uint8_t header = 0xAD;
uint8_t type_mask = 0x07;
uint8_t type_value = 0x02;

header = (uint8_t)((header & (uint8_t)~(type_mask << 3))
                 | ((type_value & type_mask) << 3));
~~~

Giới hạn type_value bằng type_mask ngăn các bit ngoài trường làm thay đổi những trường lân cận. Trong mã sản xuất, cần bảo đảm kiểu trung gian đủ rộng và kiểm tra giá trị đầu vào trước khi chuyển kiểu.

Một cách tổng quát với số nguyên không dấu 32 bit:

~~~c
#include <stdint.h>
#include <stdbool.h>

bool replace_field_u32(uint32_t *value,
                       unsigned shift,
                       unsigned width,
                       uint32_t field_value) {
    if (value == 0 || width == 0 || width > 32 ||
        shift >= 32 || width > 32 - shift) {
        return false;
    }

    uint32_t field_mask =
        UINT32_MAX >> (32 - width);

    uint32_t shifted_mask = field_mask << shift;

    *value = (*value & ~shifted_mask)
           | ((field_value & field_mask) << shift);

    return true;
}
~~~

Điều kiện width > 32 - shift bảo đảm trường không vượt ra ngoài 32 bit. Biểu thức UINT32_MAX >> (32 - width) cũng tránh dịch 32 vị trí khi width bằng 32.

## 8. Dịch bit trái và dịch bit phải

Dịch bit di chuyển các bit trong một số nguyên theo một số vị trí. Hai toán tử trong C là:

- Dịch trái: **x << k**
- Dịch phải: **x >> k**

Ví dụ với 8 bit:

~~~text
x             = 00101101
x << 2        = 10110100
x >> 2        = 00001011
~~~

Khi dịch trái, các bit mới ở phía phải được điền bằng 0; các bit bị đẩy ra ngoài phía trái bị loại khỏi kết quả trong phép dịch trên giá trị không dấu có độ rộng cố định. Khi dịch phải logic, các bit mới ở phía trái được điền bằng 0.

Với kiểu unsigned có N bit, số lần dịch phải nằm trong khoảng từ 0 đến N-1. Trong C, nếu số lần dịch âm hoặc lớn hơn hay bằng độ rộng kiểu sau integer promotions, hành vi không xác định. Không được giả định phép dịch tự động lấy modulo theo độ rộng.

### 8.1. Dịch logic (logical shift)

Dịch phải logic luôn điền 0 vào các bit mới bên trái. Nó phù hợp với dữ liệu được xem như mẫu bit không dấu.

Ví dụ:

~~~text
  11010000
>> 3
---------
  00011010
~~~

Ngay cả khi bit cao nhất ban đầu là 1, dịch phải logic vẫn đưa 0 vào từ trái. Đây là hành vi cần dùng khi giải mã trường bit hoặc thao tác số nguyên không dấu.

### 8.2. Dịch số học (arithmetic shift)

Dịch phải số học giữ bit dấu bằng cách lặp lại bit cao nhất ở phía trái. Trên phần cứng, đây là cách thường dùng để dịch một số có dấu theo biểu diễn bù hai.

Ví dụ minh họa 8 bit:

~~~text
  11110000
>> 2 (arithmetic)
---------------
  11111100
~~~

Mẫu 11110000 là -16 nếu diễn giải theo bù hai 8 bit. Dịch số học phải hai vị trí tạo mẫu 11111100, tương ứng -4.

Trong C, hành vi dịch phải một số nguyên có dấu âm phụ thuộc quy tắc của phiên bản chuẩn và implementation; không nên dựa vào nó để viết mã portable. Khi cần dịch logic, hãy dùng kiểu unsigned. Khi cần chia số có dấu cho lũy thừa của hai, dùng phép chia với quy tắc làm tròn được định nghĩa rõ ràng hoặc viết hàm phù hợp thay vì giả định dịch phải có dấu luôn tương đương.

### 8.3. Dịch trái có dấu và tràn số

Dưới góc nhìn một từ bit N bit, dịch trái trên giá trị không dấu giữ N bit thấp, tương đương phép toán modulo \(2^N\), miễn số lần dịch hợp lệ. Trong C, phép dịch được thực hiện sau integer promotions; kiểu kết quả là kiểu của toán hạng trái sau khi nâng kiểu. Vì vậy, với kiểu nhỏ như uint8_t, phép dịch có thể được thực hiện trong int rồi mới chuyển về 8 bit. Khi cần hành vi theo độ rộng 32 bit, hãy dùng toán hạng uint32_t. Với số nguyên có dấu, dịch trái giá trị âm hoặc tạo kết quả không biểu diễn được là hành vi không xác định trong các chuẩn C phổ biến. Vì vậy, nên dùng kiểu unsigned khi thao tác bit.

Dịch trái cũng không tự động phát hiện tràn theo ý nghĩa nghiệp vụ. Ví dụ, dịch 100 sang trái 1 vị trí trong uint8_t có thể làm mất bit cao sau khi chuyển về 8 bit. Nếu kết quả cần nằm trong phạm vi, hãy kiểm tra trước khi dịch hoặc tính trong kiểu rộng hơn.

## 9. Dịch bit và số học với lũy thừa của hai

Ở mức mô hình số nguyên không dấu N bit, dịch trái k vị trí tương đương nhân với \(2^k\) theo modulo \(2^N\):

\[
x \ll k \equiv x \times 2^k \pmod{2^N}
\]

Nếu kết quả không tràn khỏi N bit, có thể xem đó là phép nhân với \(2^k\). Khi áp dụng trong C, cần xét integer promotions: biểu thức dịch dùng độ rộng của kiểu toán hạng trái sau khi nâng kiểu, không nhất thiết là độ rộng ban đầu của một kiểu nhỏ như uint8_t. Dùng kiểu unsigned có độ rộng mong muốn và kiểm tra số lần dịch.

Dịch phải logic trên số nguyên không dấu N bit k vị trí tương đương chia nguyên không dấu cho \(2^k\), bỏ phần dư:

\[
x \gg k = \left\lfloor \frac{x}{2^k} \right\rfloor
\]

Ví dụ:

~~~text
13 = 00001101
13 >> 1 = 00000110 = 6
13 / 2 = 6, dư 1
~~~

Các bit thấp bị dịch ra chính là phần thông tin tương ứng với phần dư. Với k bit thấp, có thể lấy phần dư khi chia số nguyên không dấu cho \(2^k\) bằng mặt nạ:

\[
x \bmod 2^k = x \mathbin{\&} (2^k - 1)
\]

Ví dụ, lấy ba bit thấp nhất:

~~~text
x       = 11010110  (214)
mask    = 00000111  (7)
x & mask= 00000110  (6)
214 chia 8 dư 6
~~~

Các phép tương đương này áp dụng thuận tiện cho unsigned. Với số có dấu âm, dịch phải số học và phép chia số nguyên có thể làm tròn khác nhau; không thay phép chia có dấu bằng dịch bit nếu chưa xét quy tắc làm tròn và phạm vi.

## 10. Cộng và trừ ở mức bit

Bộ cộng nhị phân hoạt động theo nguyên tắc cộng từng cặp bit cùng bit nhớ (carry), tương tự phép cộng thập phân nhưng chỉ có hai chữ số 0 và 1.

| A | B | Carry in | Sum bit | Carry out |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 1 | 0 |
| 0 | 1 | 0 | 1 | 0 |
| 0 | 1 | 1 | 0 | 1 |
| 1 | 0 | 0 | 1 | 0 |
| 1 | 0 | 1 | 0 | 1 |
| 1 | 1 | 0 | 0 | 1 |
| 1 | 1 | 1 | 1 | 1 |

Với một bit cộng đầy đủ, bit tổng là A XOR B XOR Carry-in; carry-out bằng (A AND B) OR (Carry-in AND (A XOR B)). Trong mô hình cộng hai số không dấu nhiều bit, có thể lặp:

~~~text
sum   = a XOR b
carry = (a AND b) dịch trái 1 bit
a = sum
b = carry
~~~

Khi carry bằng 0, sum là kết quả. Đây là mô hình khái niệm của bộ cộng; CPU thực tế dùng mạch cộng chuyên dụng để xử lý nhiều bit song song và tối ưu đường truyền carry.

Với biểu diễn bù hai, phép trừ có thể thực hiện bằng phép cộng với số đối:

\[
a - b = a + (\sim b + 1)
\]

Trong một kiểu unsigned N bit, phép toán diễn ra theo modulo \(2^N\). Điều này giải thích vì sao bù hai cho phép dùng cùng mạch cộng để thực hiện cả phép cộng và trừ.

## 11. Xoay bit (rotate)

Dịch bit loại bỏ những bit bị đẩy ra khỏi độ rộng. **Xoay bit (rotate)** đưa các bit bị đẩy ra quay trở lại đầu bên kia.

Ví dụ xoay trái 8 bit một vị trí:

~~~text
Trước:       10010110
Rotate left: 00101101
~~~

Bit 1 ở vị trí cao nhất được đưa vòng về vị trí thấp nhất. Xoay phải làm ngược lại.

Một hàm xoay trái 32 bit có thể viết:

~~~c
#include <stdint.h>

uint32_t rotate_left32(uint32_t x, unsigned count) {
    count &= 31u;
    return (x << count) | (x >> ((32u - count) & 31u));
}
~~~

Phép AND với 31 giới hạn count trong 0 đến 31. Biểu thức dịch phải cũng được đưa về số lần dịch hợp lệ khi count bằng 0. Xoay bit xuất hiện trong một số hàm hash, checksum, mã hóa và xử lý từ máy. Xoay không giống dịch: không có bit nào bị mất.

## 12. Ứng dụng: cờ quyền và trạng thái

Giả sử một chương trình cần lưu quyền đọc, ghi và thực thi trong một biến 32 bit:

~~~c
#include <stdint.h>
#include <stdbool.h>

enum {
    PERM_READ    = 1u << 0,
    PERM_WRITE   = 1u << 1,
    PERM_EXECUTE = 1u << 2
};

void permissions_example(void) {
    uint32_t permissions = 0;

    permissions |= PERM_READ | PERM_WRITE; /* Bật đọc và ghi. */
    permissions &= ~PERM_WRITE;            /* Tắt quyền ghi. */
    permissions ^= PERM_EXECUTE;           /* Đảo cờ thực thi. */

    bool can_read = (permissions & PERM_READ) != 0;
    (void)can_read;
}
~~~

Mỗi quyền có một bit riêng. Một biến có thể lưu nhiều cờ mà không cần một biến boolean riêng cho từng cờ. OR kết hợp các quyền; AND kiểm tra hoặc lọc; AND với NOT xóa quyền; XOR đảo trạng thái.

Trong chương trình thực tế, nên đặt tên mặt nạ có ý nghĩa, định nghĩa rõ bit nào dành cho chức năng nào và tránh dùng cùng một bit cho hai ý nghĩa khác nhau.

## 13. Ứng dụng: giải mã một byte header

Giả sử một giao thức tự định nghĩa header một byte gồm:

- Hai bit cao nhất là phiên bản.
- Ba bit tiếp theo là loại bản tin.
- Ba bit thấp nhất là cờ.

~~~text
Bit:       7 6 | 5 4 3 | 2 1 0
Field:     Ver | Type  | Flags
~~~

Có thể giải mã:

~~~c
#include <stdint.h>

void decode_header(uint8_t header) {
    uint8_t version = (uint8_t)((header >> 6) & 0x03);
    uint8_t type    = (uint8_t)((header >> 3) & 0x07);
    uint8_t flags   = (uint8_t)(header & 0x07);

    /* Sử dụng version, type và flags theo giao thức. */
    (void)version;
    (void)type;
    (void)flags;
}
~~~

Ví dụ nếu header là 10101101:

- Version = 10 nhị phân = 2.
- Type = 101 nhị phân = 5.
- Flags = 101 nhị phân = 5.

Việc giải mã chỉ đúng khi hai bên thống nhất độ rộng, thứ tự và ý nghĩa của các trường. Với dữ liệu nhận từ mạng hoặc tệp, cần kiểm tra độ dài đầu vào, phiên bản và các giá trị có được phép hay không trước khi sử dụng.

## 14. Độ rộng kiểu dữ liệu, integer promotions và tính portable trong C

C có các quy tắc chuyển kiểu số nguyên trước khi thực hiện nhiều phép toán. Các kiểu nhỏ như uint8_t hoặc uint16_t thường được nâng lên int hoặc unsigned int (integer promotions). Vì vậy, biểu thức bit trên kiểu nhỏ có thể được tính trong kiểu rộng hơn rồi mới chuyển về kiểu đích.

Một số nguyên tắc an toàn:

- Dùng kiểu unsigned có độ rộng xác định như uint8_t, uint16_t hoặc uint32_t khi cần định nghĩa mẫu bit.
- Dùng hằng số có kiểu phù hợp như UINT32_C(1), tránh dịch một literal có dấu không phù hợp.
- Kiểm tra số lần dịch nhỏ hơn độ rộng của kiểu sau integer promotions.
- Không dịch trái số âm hoặc dựa vào tràn số có dấu.
- Không giả định dịch phải số âm có cùng hành vi trên mọi compiler.
- Khi ghép hoặc tách trường, dùng kiểu trung gian đủ rộng và kiểm tra dữ liệu đầu vào.
- Dùng static assertion hoặc kiểm tra ở thời điểm biên dịch nếu thuật toán phụ thuộc vào độ rộng cụ thể.

Ví dụ, biểu thức 1 << 31 có thể không an toàn nếu literal 1 có kiểu int có dấu 32 bit. Với dữ liệu 32 bit không dấu, nên viết:

~~~c
uint32_t high_bit = UINT32_C(1) << 31;
~~~

Không được dịch 1 bit 32 vị trí trong uint32_t. Muốn tạo mặt nạ toàn bộ 32 bit, dùng UINT32_MAX thay vì tính (1u << 32) - 1.

## 15. Bit numbering không đồng nghĩa với byte order

Khi nói bit 0, bit 1 hay bit cao nhất của một số nguyên, ta đang nói về vị trí trong giá trị số theo quy ước. **Endianness** lại mô tả thứ tự các byte khi một giá trị nhiều byte được lưu trong bộ nhớ hoặc truyền theo một định dạng cụ thể.

Ví dụ, giá trị 0x12345678 được lưu thành các byte:

- Big-endian: 12 34 56 78.
- Little-endian: 78 56 34 12.

Các phép AND, OR, XOR và dịch trên giá trị số không tự đổi ý nghĩa chỉ vì máy dùng little-endian hay big-endian. Nhưng khi đọc các byte từ mạng, tệp hoặc vùng nhớ rồi ghép thành một số nguyên, chương trình phải tuân theo byte order của định dạng. Không nên ép kiểu con trỏ tùy tiện để đọc dữ liệu ngoài vì còn có vấn đề alignment, aliasing và endian.

## 16. Lỗi thường gặp khi thao tác bit

1. **Nhầm & với && hoặc | với ||:** một bên thao tác trên từng bit, bên kia đánh giá điều kiện logic.
2. **Quên giới hạn số lần dịch:** dịch bằng hoặc vượt độ rộng kiểu làm hành vi không xác định trong C.
3. **Dùng kiểu có dấu không phù hợp:** dịch trái số âm hoặc tràn số có dấu có thể gây hành vi không xác định.
4. **Không giới hạn giá trị trường trước khi chèn:** bit ngoài trường có thể ghi đè các trường lân cận.
5. **Nhầm phép dịch với phép xoay:** dịch làm mất bit bị đẩy ra; rotate đưa chúng quay lại đầu kia.
6. **Cho rằng một mặt nạ luôn có cùng độ rộng:** ~mask đảo tất cả bit của kiểu sau integer promotions, không chỉ những bit được viết trong một literal ngắn.
7. **Nhầm thứ tự bit với thứ tự byte:** bit numbering trong giá trị và endian trong bộ nhớ là hai vấn đề khác nhau.
8. **Dùng phép dịch thay cho chia số có dấu:** kết quả với số âm có thể khác quy tắc làm tròn của phép chia.

Khi gặp lỗi, hãy viết giá trị ra dạng nhị phân, đánh số bit, xác định độ rộng và thực hiện phép toán từng bước. Cách này thường làm rõ lỗi mặt nạ hoặc vị trí dịch.

## 17. Ghi nhớ

- Phép toán bit tác động lên từng vị trí của mẫu nhị phân; AND chọn bit, OR bật bit, XOR đảo có chọn lọc và NOT phủ định các bit.
- Mặt nạ bit dùng để chọn, kiểm tra, bật, tắt, đảo, trích xuất hoặc cập nhật trường bit.
- Dịch trái và dịch phải di chuyển bit; dịch logic điền 0, còn dịch số học thường lặp bit dấu trên phần cứng.
- Với số nguyên không dấu, dịch phải tương đương chia nguyên cho lũy thừa của hai; dịch trái tương đương nhân modulo theo độ rộng nếu không xét tràn nghiệp vụ.
- Xoay bit đưa các bit bị đẩy ra quay lại đầu kia, khác với dịch.
- Cần hiểu độ rộng kiểu, integer promotions, số lần dịch và quy tắc số có dấu trong C.
- Bit numbering và endianness là hai khái niệm riêng: một nói về vị trí bit trong giá trị, một nói về thứ tự byte khi lưu hoặc truyền dữ liệu.

