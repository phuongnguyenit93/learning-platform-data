# Miền giá trị, mở rộng dấu, cắt bớt bit và tràn số nguyên

## 1. Độ rộng bit quyết định miền giá trị

Máy tính lưu số nguyên bằng một số lượng bit hữu hạn. Một giá trị có thể được biểu diễn bằng 8, 16, 32, 64 bit hoặc độ rộng khác tùy kiểu dữ liệu và kiến trúc. Khi độ rộng cố định là \(n\) bit, chỉ có \(2^n\) mẫu bit khác nhau. Vì vậy, kiểu số nguyên luôn có một miền giá trị hữu hạn.

Hai cách diễn giải phổ biến là:

- **Số nguyên không dấu (unsigned):** mọi mẫu bit biểu diễn một giá trị không âm.
- **Số nguyên có dấu (signed):** một số bit được diễn giải để biểu diễn cả giá trị âm và dương; cách phổ biến trên CPU hiện đại là bù hai (two's complement).

Các phép chuyển đổi giữa kiểu có độ rộng khác nhau có thể cần thêm bit, bỏ bớt bit hoặc diễn giải lại cùng một mẫu bit. Nếu không hiểu chính xác quy tắc, chương trình có thể tạo ra giá trị khác dự kiến, so sánh sai, tính toán sai hoặc cấp phát bộ nhớ với kích thước không an toàn.

Bài học này tập trung vào bốn khái niệm có liên quan:

- **Miền giá trị:** các giá trị có thể biểu diễn với một độ rộng bit và cách diễn giải nhất định.
- **Mở rộng dấu (sign extension):** tăng độ rộng số có dấu bằng cách lặp lại bit dấu.
- **Cắt bớt bit (truncation):** giảm độ rộng bằng cách giữ lại các bit thấp.
- **Tràn số nguyên (integer overflow):** kết quả toán học nằm ngoài miền mà kiểu đích có thể biểu diễn.

## 2. Miền giá trị của số nguyên không dấu

Với số nguyên không dấu \(n\) bit, tất cả bit đều đóng góp vào giá trị theo trọng số nhị phân:

\[
x = \sum_{i=0}^{n-1} b_i 2^i
\]

Mỗi bit \(b_i\) nhận giá trị 0 hoặc 1. Giá trị nhỏ nhất xuất hiện khi tất cả bit bằng 0; giá trị lớn nhất xuất hiện khi tất cả bit bằng 1.

\[
0 \leq x \leq 2^n - 1
\]

Ví dụ:

| Độ rộng | Giá trị nhỏ nhất | Giá trị lớn nhất |
|---:|---:|---:|
| 8 bit | 0 | 255 |
| 16 bit | 0 | 65.535 |
| 32 bit | 0 | 4.294.967.295 |
| 64 bit | 0 | 18.446.744.073.709.551.615 |

Với 8 bit:

\[
11111111_2 = 128+64+32+16+8+4+2+1 = 255
\]

Không có mẫu bit nào khác để biểu diễn 256 trong 8 bit không dấu. Nếu phép toán cần kết quả lớn hơn 255, chương trình phải dùng kiểu rộng hơn, phát hiện tràn hoặc chủ động áp dụng quy tắc modulo/saturation theo yêu cầu.

## 3. Miền giá trị của số nguyên có dấu bù hai

### 3.1. Cách diễn giải bù hai

Với số nguyên có dấu \(n\) bit theo bù hai, bit cao nhất là bit dấu. Nếu bit cao nhất bằng 0, giá trị không âm; nếu bằng 1, giá trị âm. Công thức diễn giải một mẫu bit là:

\[
x = -b_{n-1}2^{n-1} + \sum_{i=0}^{n-2} b_i2^i
\]

Miền giá trị:

\[
-2^{n-1} \leq x \leq 2^{n-1}-1
\]

Ví dụ:

| Độ rộng | Giá trị nhỏ nhất | Giá trị lớn nhất |
|---:|---:|---:|
| 8 bit | -128 | 127 |
| 16 bit | -32.768 | 32.767 |
| 32 bit | -2.147.483.648 | 2.147.483.647 |
| 64 bit | -9.223.372.036.854.775.808 | 9.223.372.036.854.775.807 |

### 3.2. Vì sao miền âm có thêm một giá trị?

Với \(n\) bit, có \(2^n\) mẫu bit. Bù hai phân chia các mẫu thành \(2^{n-1}\) giá trị âm và \(2^{n-1}\) giá trị không âm. Vì số 0 nằm trong nhóm không âm, miền âm có độ lớn lớn hơn miền dương một đơn vị.

Với 8 bit:

- Giá trị không âm: 0 đến 127.
- Giá trị âm: -128 đến -1.

Do đó, trị tuyệt đối của giá trị âm nhỏ nhất không thể biểu diễn bằng cùng kiểu có dấu 8 bit:

\[
|-128| = 128 > 127
\]

Đây là nguồn gây lỗi phổ biến khi chương trình lấy trị tuyệt đối của số nguyên có dấu nhỏ nhất hoặc cố gắng đổi dấu nó trong cùng độ rộng.

### 3.3. Cùng bit nhưng khác giá trị

Mẫu bit `11111111` có thể được diễn giải như sau:

- Unsigned 8-bit: 255.
- Signed two's complement 8-bit: -1.

Các bit không thay đổi; chỉ cách diễn giải thay đổi. Vì vậy, khi đọc dữ liệu nhị phân từ tệp, mạng hoặc thanh ghi thiết bị, chương trình phải biết kiểu dữ liệu, độ rộng và quy ước biểu diễn.

## 4. Mở rộng dấu và mở rộng không dấu

Khi đưa một số có độ rộng nhỏ vào phép toán hoặc thanh ghi rộng hơn, CPU hay compiler cần mở rộng mẫu bit. Cách mở rộng phụ thuộc cách diễn giải số.

### 4.1. Zero extension

**Zero extension** tăng độ rộng bằng cách thêm các bit 0 vào bên trái. Cách này bảo toàn giá trị của số nguyên không dấu.

Ví dụ mở rộng 8 bit thành 16 bit:

\[
11111011_2 \quad \longrightarrow \quad 0000000011111011_2
\]

Nếu diễn giải ban đầu là unsigned:

\[
11111011_2 = 251
\]

Sau zero extension, giá trị vẫn là 251.

### 4.2. Sign extension

**Sign extension** tăng độ rộng bằng cách sao chép bit dấu của số có dấu vào các vị trí mới ở bên trái. Nếu bit dấu là 0, các bit thêm vào là 0; nếu bit dấu là 1, các bit thêm vào là 1.

Ví dụ số -5 ở dạng bù hai 8 bit:

\[
-5 = 11111011_2
\]

Mở rộng thành 16 bit:

\[
11111011_2 \quad \longrightarrow \quad 1111111111111011_2
\]

Mẫu bit 16 bit mới vẫn biểu diễn -5. Các bit 1 được thêm vào giữ nguyên giá trị số âm khi độ rộng tăng.

### 4.3. So sánh hai cách mở rộng

Cùng mẫu bit 8 bit `11111011`:

| Cách diễn giải ban đầu | Phép mở rộng | Mẫu 16 bit | Giá trị sau mở rộng |
|---|---|---|---:|
| Unsigned 251 | Zero extension | `0000000011111011` | 251 |
| Signed -5 | Sign extension | `1111111111111011` | -5 |

Nếu lấy một số âm rồi zero-extend, kết quả sẽ khác:

\[
0000000011111011_2 = 251
\]

Do đó, dùng sai kiểu mở rộng có thể biến một số âm thành số dương lớn.

### 4.4. Quy tắc tổng quát

- Mở rộng số nguyên không dấu: thêm bit 0 ở bên trái.
- Mở rộng số nguyên có dấu bù hai: lặp lại bit dấu.
- Mở rộng địa chỉ hoặc bitmask: cần theo quy ước kiểu dữ liệu; không mặc định sign extension.
- Khi chuyển từ kiểu nhỏ sang kiểu lớn trong ngôn ngữ lập trình: quy tắc phụ thuộc kiểu nguồn, kiểu đích và quy tắc chuyển đổi của ngôn ngữ.

Trong assembly, một số ISA cung cấp lệnh riêng cho sign extension và zero extension. Ví dụ trên x86 có các dạng lệnh như `MOVSX`/`MOVSXD` để mở rộng có dấu và `MOVZX` để mở rộng không dấu. Tên lệnh cụ thể phụ thuộc kiến trúc.

## 5. Cắt bớt bit (Truncation)

### 5.1. Cắt bớt hoạt động thế nào?

Khi chuyển từ kiểu rộng sang kiểu hẹp, các bit cao bị loại bỏ và chỉ giữ lại \(m\) bit thấp nếu kiểu đích có độ rộng \(m\).

Ví dụ cắt từ 16 bit xuống 8 bit:

\[
0000000100101100_2 \quad \longrightarrow \quad 00101100_2
\]

Giá trị ban đầu là 300; mẫu 8 bit còn lại là 44. Phần bit bị bỏ chứa thông tin cần thiết để phân biệt 300 với 44.

Với số nguyên không dấu, giữ lại \(m\) bit thấp tương đương lấy phần dư theo modulo \(2^m\):

\[
x_{\text{truncated}} = x \bmod 2^m
\]

Do đó, truncation chỉ bảo toàn giá trị nếu giá trị ban đầu nằm trong miền của kiểu đích.

### 5.2. Cắt bớt số có dấu

Cắt bớt số có dấu cũng giữ các bit thấp, nhưng cách diễn giải mẫu bit sau đó vẫn theo kiểu đích. Giá trị có thể đổi dấu hoặc đổi độ lớn.

Ví dụ, số -130 ở dạng bù hai 16 bit:

\[
-130 = 1111111101111110_2
\]

Cắt xuống 8 bit:

\[
01111110_2 = 126
\]

Ví dụ này cho thấy việc cắt bớt có thể thay đổi cả độ lớn và dấu của giá trị. Đây là mô hình cắt bit ở mức biểu diễn; khi chuyển kiểu trong ngôn ngữ lập trình, cần tuân theo quy tắc chuyển đổi của ngôn ngữ. Một trường hợp khác:

\[
-129 \; (16\text{-bit}) \longrightarrow 01111111_2 = 127 \; (8\text{-bit})
\]

Cả hai kết quả đều không còn biểu diễn giá trị ban đầu.

### 5.3. Khi nào truncation bảo toàn giá trị?

Đối với kiểu đích không dấu \(m\) bit, giá trị được bảo toàn nếu:

\[
0 \leq x \leq 2^m - 1
\]

Đối với kiểu đích có dấu bù hai \(m\) bit, giá trị được bảo toàn nếu:

\[
-2^{m-1} \leq x \leq 2^{m-1}-1
\]

Trước khi thu hẹp kiểu, nên kiểm tra giá trị nằm trong miền đích. Nếu không, cần quy định rõ ứng dụng muốn báo lỗi, bão hòa, wrap modulo hay dùng kiểu rộng hơn.

### 5.4. Truncation không giống làm tròn

Truncation ở đây là loại bỏ các bit cao khi giảm độ rộng số nguyên. Nó không phải phép làm tròn số thực. Khi chuyển số thực sang số nguyên, ngôn ngữ có quy tắc riêng về phần thập phân, miền giá trị và trường hợp không biểu diễn được.

## 6. Tràn số nguyên (Integer Overflow)

### 6.1. Tràn là gì?

Tràn xảy ra khi kết quả toán học nằm ngoài miền giá trị mà kiểu đích có thể biểu diễn. Với phép toán số nguyên độ rộng cố định, phần cứng vẫn tạo ra một mẫu bit có độ rộng xác định; mẫu đó có thể không còn biểu diễn kết quả toán học dự định.

Ví dụ với unsigned 8 bit:

\[
250 + 10 = 260
\]

Nhưng miền unsigned 8 bit chỉ từ 0 đến 255. Nếu kết quả được giữ lại trong 8 bit theo modulo:

\[
260 \bmod 256 = 4
\]

Mẫu bit kết quả là `00000100`, tức 4. Đây là wraparound.

### 6.2. Tràn số có dấu

Với signed 8 bit bù hai, miền giá trị là -128 đến 127. Phép cộng:

\[
127 + 1 = 128
\]

không thể biểu diễn trong signed 8 bit. Phần cứng tạo mẫu bit `10000000`; nếu diễn giải mẫu đó theo bù hai 8 bit, giá trị là -128. Đây là dấu hiệu signed overflow ở mức phép toán phần cứng.

Một ví dụ khác:

\[
-128 - 1 = -129
\]

Kết quả toán học nhỏ hơn giá trị nhỏ nhất -128. Nếu chỉ giữ 8 bit, mẫu kết quả sẽ quay về một giá trị khác trong miền biểu diễn.

Điểm quan trọng: hành vi của phép toán trong ngôn ngữ lập trình không nhất thiết giống cách mô tả bit-level của phần cứng. Ví dụ, signed overflow trong C là hành vi không xác định (undefined behavior); compiler được phép giả định chương trình không thực hiện phép tràn có dấu hợp lệ. Vì vậy không được dựa vào wraparound signed trong C chỉ vì CPU tạo ra một mẫu bit cụ thể.

## 7. Phân biệt Carry và Signed Overflow

Hai khái niệm này thường bị nhầm:

- **Carry-out:** bit nhớ thoát ra khỏi bit cao nhất khi cộng theo phép toán nhị phân không dấu.
- **Signed overflow:** kết quả phép toán có dấu nằm ngoài miền biểu diễn của kiểu có dấu.

### 7.1. Ví dụ unsigned có carry

Cộng 8 bit:

\[
11111111_2 + 00000001_2 = 1\,00000000_2
\]

Kết quả đầy đủ cần 9 bit. Nếu chỉ giữ 8 bit, kết quả là `00000000` và carry-out bằng 1. Với unsigned, đây là dấu hiệu tổng vượt quá 255.

### 7.2. Ví dụ signed overflow không cần carry-out

Cộng signed 8 bit:

\[
01111111_2 + 00000001_2 = 10000000_2
\]

Carry-out cuối cùng bằng 0, nhưng phép toán +127 + 1 vượt miền signed 8 bit. Vì vậy có signed overflow.

### 7.3. Quy tắc nhận biết signed overflow khi cộng

Với phép cộng bù hai, signed overflow xảy ra khi hai toán hạng có cùng dấu nhưng kết quả có dấu khác:

- Số dương + số dương cho kết quả âm.
- Số âm + số âm cho kết quả không âm.

Một công thức phần cứng phổ biến:

\[
V = C_{\text{in,MSB}} \oplus C_{\text{out,MSB}}
\]

Trong đó \(C_{\text{in,MSB}}\) là carry vào bit dấu, còn \(C_{\text{out,MSB}}\) là carry ra khỏi bit dấu.

Carry và overflow có thể cùng xuất hiện hoặc không; ý nghĩa của chúng phụ thuộc cách diễn giải có dấu hay không dấu và cờ trạng thái mà ISA cung cấp.

### 7.4. Tràn khi trừ

Với phép trừ, điều kiện overflow có dấu cũng có thể được suy ra từ dấu của hai toán hạng và dấu kết quả. Với \(A-B\), overflow xảy ra khi A và B khác dấu, còn kết quả có dấu khác A.

Cờ carry/borrow sau phép trừ có quy ước khác nhau giữa các ISA. Một số kiến trúc biểu diễn carry như “không mượn” (no borrow), vì vậy phải đọc tài liệu ISA trước khi dùng cờ cho so sánh unsigned.

## 8. Tràn ở các phép toán khác

Tràn không chỉ xảy ra với phép cộng:

- **Nhân:** tích của hai số n bit có thể cần tới 2n bit để giữ toàn bộ kết quả.
- **Trừ:** phép trừ unsigned có thể cần borrow; phép trừ signed có thể overflow nếu kết quả nằm ngoài miền.
- **Dịch trái:** các bit cao bị đẩy ra ngoài độ rộng có thể làm thay đổi giá trị; quy tắc của ngôn ngữ đối với dịch số có dấu cần được kiểm tra.
- **Tăng/giảm:** tăng giá trị lớn nhất hoặc giảm giá trị nhỏ nhất có thể tràn.
- **Tính kích thước:** phép nhân số phần tử với kích thước mỗi phần tử có thể overflow trước khi cấp phát bộ nhớ.
- **Chuyển kiểu:** chuyển sang kiểu hẹp hoặc kiểu có dấu khác có thể làm mất thông tin hoặc tạo giá trị không như mong đợi.

Khi thiết kế thuật toán, cần xem độ rộng của cả toán hạng trung gian, không chỉ kiểu của biến nhận kết quả. Gán kết quả rộng vào biến hẹp sau khi phép toán đã tràn ở kiểu trung gian không thể khôi phục phần thông tin bị mất.

## 9. Quy tắc của ngôn ngữ lập trình

Phần cứng có độ rộng thanh ghi và cờ trạng thái, nhưng ngôn ngữ lập trình quyết định phép toán được diễn giải ra sao ở cấp chương trình.

| Ngôn ngữ / kiểu | Hành vi đáng chú ý |
|---|---|
| C unsigned | Phép toán unsigned được thực hiện theo modulo \(2^n\) của kiểu unsigned tương ứng; cần chú ý integer promotions và kiểu của biểu thức trung gian |
| C signed | Signed overflow trong phép toán số nguyên là undefined behavior; không dựa vào wraparound |
| Java `int` / `long` | Số nguyên có dấu bù hai; phép cộng/nhân thông thường wrap theo độ rộng kiểu; có các hàm `Math.addExact`/`multiplyExact` để phát hiện tràn |
| Rust | Có các phương thức tường minh như `checked_add`, `wrapping_add`, `saturating_add`, `overflowing_add`; hành vi toán tử thông thường khi tràn phụ thuộc cấu hình kiểm tra overflow của build |
| Python `int` | Số nguyên có độ chính xác tùy ý về mặt ngữ nghĩa; vẫn bị giới hạn bởi bộ nhớ và thời gian thực thi |

### 9.1. Integer promotion trong C

Các kiểu số nguyên hẹp như `uint8_t` hoặc `int16_t` có thể được nâng lên `int` hoặc `unsigned int` trước khi thực hiện phép toán. Vì vậy, kiểu của biến nhận không nhất thiết là kiểu mà phép cộng đang sử dụng.

Ví dụ:

~~~c
#include <stdint.h>

uint8_t a = 250;
uint8_t b = 10;

/* a và b thường được integer-promote lên int trước phép cộng. */
int sum = a + b;          /* 260 trên nền tảng có int đủ rộng */
uint8_t wrapped = (uint8_t)sum; /* chuyển sang unsigned 8 bit: 4 */
~~~

Ép kiểu sang `uint8_t` làm kết quả modulo 256 theo quy tắc chuyển đổi sang kiểu unsigned. Điều này khác với việc thực hiện phép cộng signed 8 bit và giả định nó wrap.

### 9.2. Phát hiện tràn trước khi cộng

Với unsigned 32 bit, có thể kiểm tra trước khi thực hiện phép cộng:

~~~c
#include <stdint.h>
#include <stdbool.h>

bool add_u32(uint32_t a, uint32_t b, uint32_t *out) {
    if (UINT32_MAX - a < b) {
        return false; /* overflow */
    }

    *out = a + b;
    return true;
}
~~~

Với signed 32 bit, cần kiểm tra giới hạn trước phép cộng để tránh thực hiện chính phép toán có thể gây undefined behavior:

~~~c
#include <stdint.h>
#include <stdbool.h>
#include <limits.h>

bool add_i32(int32_t a, int32_t b, int32_t *out) {
    if (b > 0 && a > INT32_MAX - b) {
        return false;
    }
    if (b < 0 && a < INT32_MIN - b) {
        return false;
    }

    *out = a + b;
    return true;
}
~~~

Các hàm minh họa giả định con trỏ `out` hợp lệ và không null. Trong thư viện thực tế cần kiểm tra con trỏ, xác định cách báo lỗi và kiểm thử biên của từng kiểu.

## 10. Các chiến lược xử lý overflow

Không phải ứng dụng nào cũng cần cùng một hành vi khi kết quả vượt miền biểu diễn. Cần chọn chiến lược dựa trên ý nghĩa dữ liệu.

### 10.1. Checked arithmetic

Checked arithmetic kiểm tra phép toán có tràn hay không. Nếu tràn, hàm trả trạng thái lỗi hoặc giá trị biểu thị thất bại để ứng dụng quyết định.

Phù hợp với:

- Số tiền và số lượng hàng hóa.
- Kích thước bộ nhớ.
- Bộ đếm cần chính xác.
- Chỉ số và offset trong tệp.
- Các phép tính có thể ảnh hưởng đến quyền truy cập hoặc an toàn bộ nhớ.

### 10.2. Saturating arithmetic

Saturating arithmetic giới hạn kết quả ở giá trị nhỏ nhất hoặc lớn nhất thay vì wrap. Ví dụ với unsigned 8 bit:

\[
\min(250+10,255)=255
\]

Kết quả bị chặn tại 255. Cách này hữu ích trong xử lý tín hiệu, màu sắc, âm thanh hoặc bộ điều khiển, nơi giá trị vượt ngưỡng nên được kẹp lại.

### 10.3. Wrapping arithmetic

Wrapping arithmetic chủ động lấy kết quả modulo \(2^n\). Ví dụ unsigned 8 bit:

\[
250 + 10 \pmod{256} = 4
\]

Cách này phù hợp với bộ đếm vòng, thao tác bit hoặc thuật toán được thiết kế dựa trên số học modulo. Cần dùng API hoặc kiểu có ngữ nghĩa rõ ràng thay vì vô tình để overflow xảy ra.

### 10.4. Widening arithmetic

Có thể dùng kiểu rộng hơn để chứa kết quả trung gian. Ví dụ, nhân hai giá trị unsigned 16 bit có thể cần kiểu 32 bit để giữ tích đầy đủ.

Widening chỉ giúp nếu kiểu đích thực sự đủ rộng. Tổng của rất nhiều số vẫn có thể vượt kiểu 64 bit; việc tăng độ rộng không thay thế kiểm tra giới hạn.

### 10.5. Arbitrary-precision arithmetic

Một số ngôn ngữ và thư viện cung cấp số nguyên có độ chính xác tùy ý. Chúng mở rộng số bit khi cần, trong giới hạn bộ nhớ và tài nguyên. Cách này hữu ích cho số học lớn, mật mã và tính toán chính xác, nhưng có chi phí thời gian và bộ nhớ cao hơn số nguyên máy có độ rộng cố định.

## 11. Overflow và an toàn bộ nhớ

Tràn số nguyên có thể trở thành lỗ hổng bảo mật khi kết quả được dùng để cấp phát bộ nhớ, tính offset hoặc kiểm tra ranh giới.

Ví dụ, ứng dụng muốn cấp phát bộ đệm cho `count` phần tử, mỗi phần tử có `element_size` byte:

\[
size = count \times element\_size
\]

Nếu phép nhân overflow, `size` có thể nhỏ hơn kích thước thực cần thiết. Chương trình cấp phát vùng nhớ quá nhỏ nhưng sau đó vẫn ghi đủ `count` phần tử, dẫn tới ghi vượt bộ đệm.

Một mẫu kiểm tra unsigned an toàn trước phép nhân:

\[
count \leq \left\lfloor \frac{SIZE\_MAX}{element\_size} \right\rfloor
\]

Ví dụ C:

~~~c
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

bool checked_array_size(size_t count,
                        size_t element_size,
                        size_t *result) {
    if (element_size != 0 && count > SIZE_MAX / element_size) {
        return false;
    }

    *result = count * element_size;
    return true;
}
~~~

Nếu `element_size` bằng 0, tích bằng 0 và phép chia cần được tránh để không chia cho 0. Trong ứng dụng thực tế cũng cần xác minh `result` hợp lệ, kiểm tra giới hạn nghiệp vụ và xử lý trường hợp cấp phát thất bại.

Các tình huống cần đặc biệt chú ý:

- Tính `count + header_size` trước khi cấp phát.
- Tính offset `base + length`.
- Chuyển độ dài từ kiểu rộng sang kiểu hẹp.
- Nhận kích thước từ tệp hoặc gói mạng do bên ngoài kiểm soát.
- Tính số byte khi chuyển đổi giữa phần tử và byte.
- Tính chỉ số cuối `start + count - 1`.

Kiểm tra sau khi phép toán đã overflow thường quá muộn. Nên kiểm tra trước phép toán hoặc dùng hàm checked arithmetic.

## 12. Ví dụ tổng hợp

Giả sử một bộ cảm biến gửi giá trị nhiệt độ dưới dạng số nguyên 8 bit có dấu, còn bộ điều khiển xử lý bằng thanh ghi 32 bit.

- Giá trị `-5` được mã hóa 8 bit là `11111011`.
- Bộ điều khiển phải sign-extend thành 32 bit: `11111111...11111011`.
- Nếu đọc nhầm thành unsigned rồi zero-extend, cùng byte sẽ trở thành 251.
- Nếu lưu kết quả vào một trường 8 bit nhưng giá trị vượt miền -128 đến 127, việc thu hẹp có thể làm thay đổi giá trị.
- Nếu cộng nhiều mẫu cảm biến, tổng trung gian có thể vượt miền 8 bit; cần dùng kiểu rộng hơn hoặc kiểm tra overflow.
- Nếu ứng dụng chuyển kết quả sang phần trăm hoặc đơn vị khác, phép nhân trước khi chia cũng có thể overflow dù kết quả cuối cùng nằm trong miền.

Một quy trình xử lý an toàn:

1. Xác định độ rộng và signedness của dữ liệu nguồn.
2. Giải mã đúng thứ tự byte và quy ước biểu diễn.
3. Mở rộng đúng kiểu trước khi tính toán.
4. Dùng kiểu trung gian đủ rộng.
5. Kiểm tra phép toán có vượt miền hay không.
6. Chỉ thu hẹp sau khi xác nhận giá trị nằm trong miền đích hoặc đã chọn rõ quy tắc wrap/saturate.
7. Kiểm tra lại dữ liệu khi serialize hoặc gửi sang hệ thống khác.

## 13. Những nhầm lẫn thường gặp

**“Thêm bit 0 luôn là mở rộng đúng.”** Zero extension phù hợp với unsigned. Số signed âm theo bù hai cần sign extension để giữ nguyên giá trị.

**“Cắt bớt bit chỉ làm giảm độ chính xác một chút.”** Với số nguyên, cắt bit cao có thể thay đổi hoàn toàn giá trị hoặc dấu; 300 thu hẹp xuống 8 bit thành 44.

**“Carry-out và signed overflow là cùng một cờ.”** Carry-out liên quan phép toán unsigned; signed overflow liên quan miền số có dấu. Chúng có thể khác nhau trong cùng phép cộng.

**“CPU wrap thì mọi ngôn ngữ cũng wrap.”** Phần cứng tạo mẫu bit hữu hạn, nhưng ngôn ngữ định nghĩa hoặc giới hạn cách chương trình được phép quan sát phép toán. Signed overflow trong C là undefined behavior.

**“Ép kiểu sang biến rộng sau phép toán sẽ cứu được overflow.”** Nếu phép toán đã tràn trong kiểu hẹp trước khi gán, phần thông tin đã mất. Cần mở rộng toán hạng trước phép toán.

**“Dùng kiểu 64 bit là không thể tràn.”** Giá trị đủ lớn hoặc phép nhân/tổng đủ nhiều vẫn có thể vượt 64 bit. Cần kiểm tra theo miền dữ liệu thực tế.

**“Overflow luôn là lỗi.”** Một số thuật toán cố ý dùng arithmetic modulo hoặc saturating arithmetic. Điều quan trọng là chọn và ghi rõ ngữ nghĩa, không để wrap xảy ra ngoài dự kiến.

## 14. Kết nối với nền tảng hệ thống máy tính

Miền giá trị, mở rộng dấu, truncation và overflow kết nối nhiều tầng của hệ thống:

- **Biểu diễn nhị phân:** mẫu bit chỉ có ý nghĩa khi biết độ rộng và cách diễn giải signed/unsigned.
- **Logic số và ALU:** mạch cộng tạo bit tổng, carry và cờ overflow theo độ rộng phần cứng.
- **ISA và thanh ghi CPU:** lệnh mở rộng dấu/không dấu, phép cộng và cờ trạng thái quyết định cách dữ liệu đi qua datapath.
- **Compiler và ngôn ngữ:** integer promotion, conversion và quy tắc undefined/wrapping ảnh hưởng kết quả mà chương trình được phép dựa vào.
- **Bộ nhớ và I/O:** kích thước, offset và chỉ số cần được kiểm tra để tránh cấp phát sai hoặc truy cập ngoài vùng.
- **Mạng và định dạng dữ liệu:** trường độ dài, counter và số nguyên serialize phải thống nhất độ rộng, signedness và byte order.
- **Bảo mật:** integer overflow trong tính kích thước hoặc giới hạn có thể dẫn tới buffer overflow, bypass kiểm tra và lỗi logic.

Khi gặp một kết quả số nguyên bất thường, hãy xác định kiểu nguồn, kiểu trung gian, kiểu đích, độ rộng bit, signedness và quy tắc của ngôn ngữ. Sau đó kiểm tra phép toán có cần mở rộng, có làm mất bit hay có thể vượt miền hay không. Cách phân tích này nối biểu diễn bit ở mức phần cứng với hành vi thực tế của chương trình.

