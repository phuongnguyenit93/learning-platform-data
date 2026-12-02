# Số nguyên không dấu và số nguyên có dấu theo mã bù hai

## 1. Cùng một mẫu bit có thể mang ý nghĩa khác nhau

Máy tính lưu dữ liệu dưới dạng các bit 0 và 1. Một nhóm bit tự nó chỉ là một mẫu; ý nghĩa của mẫu phụ thuộc vào cách chương trình diễn giải nó.

Xét mẫu 8 bit:

~~~text
11111101
~~~

Nếu đọc như số nguyên không dấu, mẫu này có giá trị 253. Nếu đọc như số nguyên có dấu theo mã bù hai, nó có giá trị -3. Các bit được lưu giống hệt nhau; chỉ quy tắc diễn giải khác nhau.

Hai cách diễn giải quan trọng nhất là:

- **Số nguyên không dấu (unsigned integer):** mọi bit đều đóng góp trọng số dương.
- **Số nguyên có dấu theo mã bù hai (two's complement signed integer):** bit cao nhất biểu thị trọng số âm; các bit còn lại biểu thị trọng số dương.

Trong môn **Computer Science System Foundations**, cách biểu diễn này kết nối hệ nhị phân, logic số, thanh ghi CPU, phép toán số học, bộ nhớ và ngôn ngữ C. Hiểu đúng cách diễn giải bit giúp tránh lỗi tràn số, chuyển kiểu và đọc dữ liệu nhị phân.

## 2. Số nguyên không dấu

Một số nguyên không dấu có độ rộng \(N\) bit dùng tất cả các bit để biểu diễn giá trị không âm. Bit ở vị trí \(k\) có trọng số \(2^k\), với vị trí thấp nhất được đánh số 0.

Với mẫu bit \(b_{N-1}\ldots b_1b_0\), giá trị là:

\[
U = \sum_{k=0}^{N-1} b_k 2^k
\]

Vì tất cả bit đều bằng 0 cho giá trị nhỏ nhất và tất cả bit đều bằng 1 cho giá trị lớn nhất:

\[
\boxed{0 \le U \le 2^N-1}
\]

Ví dụ với 8 bit:

~~~text
00000000 = 0
00000001 = 1
00000101 = 5
01111111 = 127
10000000 = 128
11111111 = 255
~~~

Với 8 bit, có \(2^8=256\) mẫu khác nhau nên miền giá trị không dấu là từ 0 đến 255.

Số nguyên không dấu phù hợp khi dữ liệu luôn không âm, chẳng hạn kích thước, số lượng, bộ đếm, độ dài gói tin, chỉ số hoặc trường bit. Nó cũng thường được dùng khi cần thao tác mẫu bit theo modulo \(2^N\).

## 3. Số nguyên có dấu theo mã bù hai

Mã bù hai dùng cùng \(N\) bit nhưng dành bit cao nhất cho trọng số âm. Giá trị được tính theo:

\[
S = -b_{N-1}2^{N-1} + \sum_{k=0}^{N-2} b_k2^k
\]

Do đó, miền biểu diễn là:

\[
\boxed{-2^{N-1} \le S \le 2^{N-1}-1}
\]

Với 8 bit:

- Bit cao nhất có trọng số \(-128\).
- Các bit còn lại có trọng số 64, 32, 16, 8, 4, 2 và 1.
- Giá trị nhỏ nhất là -128.
- Giá trị lớn nhất là 127.

Ví dụ:

~~~text
00000000 =   0
00000001 =   1
00000101 =   5
01111111 = 127
10000000 = -128
11111111 =  -1
~~~

Mã bù hai có một số đặc điểm hữu ích:

- Chỉ có một cách biểu diễn số 0.
- Phép cộng và trừ có thể dùng chung phần lớn mạch số học.
- Phép cộng trên các mẫu bit có thể thực hiện theo quy tắc cộng nhị phân thông thường; nếu kết quả nằm trong miền biểu diễn thì diễn giải signed cho kết quả toán học đúng.
- Có nhiều giá trị âm hơn giá trị dương đúng một đơn vị: với N bit có 2^(N-1) giá trị âm, 2^(N-1)-1 giá trị dương và một giá trị 0.

## 4. Cách tạo biểu diễn bù hai của số âm

Để tạo biểu diễn bù hai của một số âm \(-x\) trong một độ rộng cố định:

1. Viết biểu diễn nhị phân của số dương \(x\) trong đúng \(N\) bit.
2. Đảo tất cả bit: 0 thành 1, 1 thành 0.
3. Cộng thêm 1.

Ví dụ tạo -5 trong 8 bit:

~~~text
+5:       00000101
Đảo bit:  11111010
Cộng 1:   11111011
~~~

Vì vậy:

\[
-5 \longleftrightarrow 11111011
\]

Một cách nhìn khác là lấy \(2^N-x\). Với \(N=8\) và \(x=5\):

\[
2^8-5 = 256-5 = 251
\]

251 ở dạng nhị phân 8 bit là 11111011. Khi diễn giải mẫu đó theo mã bù hai, ta nhận được -5.

### 4.1. Vì sao phép đảo rồi cộng 1 tạo số đối?

Với một từ \(N\) bit, phép đảo bit tương đương:

\[
\sim x = (2^N-1)-x
\]

Cộng thêm 1:

\[
\sim x + 1 = 2^N-x
\]

Theo số học modulo \(2^N\), giá trị này là số đối của \(x\). Khi diễn giải mẫu kết quả theo mã bù hai, ta thu được \(-x\), miễn giá trị nằm trong miền biểu diễn.

### 4.2. Trường hợp số nhỏ nhất

Với 8 bit, số nhỏ nhất là -128 và có mẫu:

~~~text
10000000
~~~

Không có số +128 trong miền signed 8 bit. Vì vậy, lấy trị tuyệt đối của -128 không thể cho kết quả +128 trong cùng kiểu signed 8 bit. Đây là một trường hợp biên cần chú ý khi viết hàm trị tuyệt đối hoặc xử lý số âm.

## 5. Giải mã một mẫu bit theo mã bù hai

Có hai cách thực hành phổ biến.

**Cách 1: dùng trọng số bit.** Nếu bit cao nhất bằng 1, lấy trọng số âm của bit đó rồi cộng các trọng số dương còn lại.

Ví dụ với 8 bit 11111011:

\[
-128+64+32+16+8+0+2+1=-5
\]

**Cách 2: xem như unsigned rồi trừ \(2^N\).** Nếu bit cao nhất bằng 1, giá trị signed bằng giá trị unsigned trừ \(2^N\).

Với 11111011:

- Giá trị unsigned là 251.
- Độ rộng là 8 bit nên \(2^N=256\).
- Giá trị signed là \(251-256=-5\).

Cách thứ hai rất thuận tiện khi phân tích dữ liệu nhận từ tệp, mạng hoặc thanh ghi phần cứng. Cần biết chính xác độ rộng trường bit trước khi áp dụng.

## 6. So sánh miền giá trị theo độ rộng

Cùng số bit, unsigned và signed phân chia miền giá trị khác nhau:

| Độ rộng | Số mẫu bit | Unsigned | Signed bù hai |
|---:|---:|---:|---:|
| 8 bit | \(2^8=256\) | 0 đến 255 | -128 đến 127 |
| 16 bit | \(2^{16}\) | 0 đến 65.535 | -32.768 đến 32.767 |
| 32 bit | \(2^{32}\) | 0 đến 4.294.967.295 | -2.147.483.648 đến 2.147.483.647 |
| 64 bit | \(2^{64}\) | 0 đến \(2^{64}-1\) | \(-2^{63}\) đến \(2^{63}-1\) |

Với \(N\) bit:

- Unsigned có \(2^N\) giá trị không âm.
- Signed bù hai có \(2^{N-1}\) giá trị âm và \(2^{N-1}\) giá trị không âm, trong đó có số 0.

Nếu bài toán cần biểu diễn số lượng lớn và không âm, unsigned có thể tận dụng toàn bộ bit cho phần giá trị dương. Nếu cần biểu diễn cả số âm lẫn số dương, signed bù hai dành một bit cao nhất làm bit dấu theo quy tắc trọng số âm.

## 7. Phép cộng và trừ trên các mẫu bit

Mạch cộng nhị phân cộng từng cặp bit và bit nhớ (carry). Phép cộng không cần một mạch riêng chỉ dành cho số signed: CPU có thể cộng các mẫu bit theo cùng quy tắc.

Ví dụ cộng 5 và -3 trong 8 bit:

~~~text
     00000101   (+5)
   + 11111101   (-3)
   ----------
   1 00000010
~~~

Bỏ carry vượt ra ngoài bit thứ 7, ta còn:

~~~text
00000010 = 2
~~~

Kết quả đúng là \(5+(-3)=2\).

Phép trừ có thể chuyển thành phép cộng với số đối:

\[
a-b = a+(\sim b+1)
\]

Ví dụ \(5-3\):

~~~text
  00000101   (+5)
+ 11111101   (-3)
----------
1 00000010
~~~

Kết quả 8 bit là 00000010, tức 2.

Với từ unsigned \(N\) bit, phép cộng và trừ thường được hiểu theo modulo \(2^N\): phần bit vượt khỏi độ rộng bị loại bỏ. Với signed bù hai, cùng mẫu kết quả chỉ biểu diễn đúng phép toán số học nếu kết quả toán học nằm trong miền signed. Đây là mô hình số học trên từ bit có độ rộng cố định; khi viết C cần xét thêm integer promotions của các kiểu nhỏ.

## 8. Tràn số (overflow)

Tràn số xảy ra khi kết quả toán học nằm ngoài miền giá trị mà kiểu dữ liệu có thể biểu diễn.

### 8.1. Tràn số unsigned

Với phép toán thực hiện ở kiểu unsigned có độ rộng \(N\) bit, kết quả được xác định theo modulo \(2^N\). Nếu kết quả vượt \(2^N-1\), các bit cao hơn bị loại theo quy tắc này. Trong C, kiểu nhỏ như uint8_t thường được nâng lên int trước phép cộng; phép tính trung gian khi đó có thể cho kết quả 256, rồi việc gán về uint8_t mới chuyển kết quả theo modulo 256.

Ví dụ 8 bit:

~~~text
  11111111   (255)
+ 00000001   (1)
----------
1 00000000
~~~

Bỏ carry ngoài 8 bit:

~~~text
00000000 = 0
~~~

Vì \(255+1=256\), và \(256 \bmod 256=0\), kết quả unsigned 8 bit là 0. Đây là hành vi có định nghĩa của phép toán unsigned trong C khi phép toán thực sự được thực hiện ở kiểu unsigned tương ứng.

### 8.2. Tràn số signed

Với signed 8 bit, miền giá trị chỉ từ -128 đến 127. Xét:

~~~text
  01111111   (+127)
+ 00000001   (+1)
----------
  10000000
~~~

Mẫu 10000000 được diễn giải là -128, nhưng kết quả toán học mong đợi là +128, nằm ngoài miền signed 8 bit. Đây là signed overflow.

Trên phần cứng, phép cộng có thể tạo ra mẫu bit 10000000. Tuy nhiên, trong ngôn ngữ C, tràn số của biểu thức số nguyên có dấu là **hành vi không xác định (undefined behavior)**. Trình biên dịch được phép dựa trên giả định rằng chương trình không gây signed overflow để tối ưu mã. Không nên dựa vào việc kết quả “quay vòng” giống unsigned.

### 8.3. Phát hiện tràn khi cộng signed

Khi cộng hai số signed theo mã bù hai, có thể nhận biết tràn từ dấu:

- Cộng hai số không âm mà kết quả mang dấu âm: có tràn dương.
- Cộng hai số âm mà kết quả mang dấu không âm: có tràn âm.
- Cộng hai số khác dấu: phép cộng không thể tràn theo quy tắc dấu này.

Trong C, không nên thực hiện phép cộng có nguy cơ overflow rồi mới kiểm tra kết quả, vì hành vi không xác định đã có thể xảy ra. Hãy kiểm tra giới hạn trước khi cộng hoặc dùng kiểu rộng hơn đủ chứa kết quả.

Ví dụ kiểm tra an toàn cho **int32_t**:

~~~c
#include <stdint.h>
#include <stdbool.h>
#include <limits.h>

bool add_i32(int32_t a, int32_t b, int32_t *out) {
    if (out == 0) {
        return false;
    }

    if (b > 0 && a > INT32_MAX - b) {
        return false; /* Tràn dương. */
    }

    if (b < 0 && a < INT32_MIN - b) {
        return false; /* Tràn âm. */
    }

    *out = a + b;
    return true;
}
~~~

Các phép tính trong điều kiện kiểm tra đều nằm trong miền **int32_t**. Chỉ thực hiện phép cộng sau khi đã xác nhận kết quả có thể biểu diễn.

## 9. Mở rộng và thu hẹp độ rộng bit

Khi chuyển một giá trị sang kiểu có độ rộng lớn hơn, cần chọn cách mở rộng phù hợp với ý nghĩa của dữ liệu.

### 9.1. Zero extension — mở rộng bằng 0

Với unsigned, thêm các bit 0 ở phía trái để tăng độ rộng mà không đổi giá trị.

~~~text
8 bit:   11111011   = 251 unsigned
16 bit:  0000000011111011 = 251 unsigned
~~~

### 9.2. Sign extension — mở rộng bit dấu

Với signed bù hai, lặp lại bit dấu ở phía trái để giữ nguyên giá trị số.

~~~text
8 bit:   11111011   = -5 signed
16 bit:  1111111111111011 = -5 signed
~~~

Nếu mở rộng một mẫu signed bằng 0 thay vì lặp bit dấu, giá trị có thể thay đổi. Ví dụ 11111011 nếu zero-extend thành 0000000011111011 sẽ là 251, không còn là -5.

### 9.3. Thu hẹp độ rộng

Khi thu hẹp độ rộng, các bit cao bị loại bỏ. Điều này có thể làm thay đổi giá trị.

Ví dụ:

~~~text
16 bit: 0001001000110100
8 bit:          00110100
~~~

Mẫu 16 bit 0x1234 khi giữ lại 8 bit thấp trở thành 0x34. Với unsigned, chuyển sang kiểu unsigned hẹp hơn được xác định theo modulo \(2^N\). Với signed nếu giá trị không biểu diễn được trong kiểu đích, không nên dựa vào kết quả chuyển đổi; quy tắc có thể phụ thuộc phiên bản chuẩn C và implementation.

## 10. Chuyển đổi giữa signed và unsigned trong C

Chuyển đổi giữa kiểu có dấu và không dấu là nguồn gây lỗi phổ biến. Các kiểu có độ rộng chính xác như uint8_t và uint32_t được định nghĩa trong stdint.h nếu implementation hỗ trợ đúng độ rộng đó; chúng không bắt buộc phải tồn tại trên mọi nền tảng C.

### 10.1. Signed âm sang unsigned

Khi chuyển một giá trị sang kiểu unsigned có độ rộng \(N\), kết quả được lấy modulo \(2^N\).

Ví dụ với 8 bit:

~~~c
#include <stdint.h>

uint8_t x = (uint8_t)-1;
~~~

Kết quả là 255 vì:

\[
-1 \bmod 256 = 255
\]

Tương tự, chuyển -1 sang **uint32_t** tạo **UINT32_MAX**.

### 10.2. Unsigned vượt miền sang signed

Nếu giá trị unsigned lớn hơn giá trị lớn nhất của kiểu signed đích, không nên giả định kết quả sẽ luôn giữ nguyên mẫu bit theo cách mong muốn. Với các phiên bản C truyền thống, kết quả chuyển đổi ngoài miền signed là implementation-defined hoặc implementation-defined signal. Hãy kiểm tra miền trước khi chuyển.

### 10.3. Phép toán trộn signed và unsigned

Trong các biểu thức trộn kiểu signed và unsigned, **usual arithmetic conversions** có thể chuyển toán hạng signed sang unsigned trước khi so sánh hoặc tính toán.

Ví dụ trên hệ thống có **int** và **unsigned int** cùng 32 bit:

~~~c
int a = -1;
unsigned int b = 1;

if (a < b) {
    /* Nhánh này không được chọn trên hệ thống thông dụng đó. */
}
~~~

Giá trị **a** được chuyển sang unsigned, thành một giá trị rất lớn (UINT_MAX), nên phép so sánh không còn là so sánh giữa -1 và 1 theo ý định ban đầu.

Cách viết rõ ràng hơn là bảo đảm hai toán hạng cùng miền và cùng ý nghĩa trước khi so sánh. Nếu dữ liệu có thể âm, hãy kiểm tra dấu trước khi chuyển sang unsigned.

## 11. Một số tình huống biên cần chú ý

### 11.1. Giá trị nhỏ nhất không có số đối trong cùng kiểu

Với signed 8 bit, miền giá trị là -128 đến 127. Số đối của -128 là +128, nhưng +128 không biểu diễn được trong kiểu đó.

Điều tương tự xảy ra với **INT32_MIN**: trị tuyệt đối toán học của nó lớn hơn **INT32_MAX** một đơn vị. Vì vậy, hàm **abs(INT_MIN)** không thể biểu diễn kết quả trong cùng kiểu **int**; cần xử lý riêng hoặc dùng kiểu rộng hơn có đủ miền.

### 11.2. Bộ đếm và phép trừ

Nếu dùng unsigned làm bộ đếm rồi trừ khi giá trị đang bằng 0, kết quả sẽ quay về giá trị lớn nhất của kiểu. Ví dụ:

~~~c
uint8_t count = 0;
count--;
~~~

Sau khi phép toán được chuyển về kiểu đích, giá trị của count là 255.

Nếu nghiệp vụ không cho phép âm hoặc quay vòng, cần kiểm tra trước khi giảm.

### 11.3. So sánh giá trị và so sánh mẫu bit

Hai mẫu bit giống nhau có thể mang ý nghĩa signed hoặc unsigned khác nhau. Ví dụ 11111111 là 255 unsigned nhưng là -1 signed. Vì vậy, kết quả so sánh phụ thuộc kiểu dữ liệu, không chỉ phụ thuộc chuỗi bit.

## 12. Biểu diễn trong bộ nhớ và endianness

Signed hay unsigned là cách diễn giải giá trị số. **Endianness** mô tả thứ tự các byte của một giá trị nhiều byte khi lưu trong bộ nhớ hoặc truyền theo một định dạng.

Ví dụ, giá trị 32 bit 0x12345678 có thể được lưu:

| Byte order | Thứ tự byte tại địa chỉ tăng dần |
|---|---|
| Big-endian | 12 34 56 78 |
| Little-endian | 78 56 34 12 |

Endianness không thay đổi giá trị số mà chương trình muốn biểu diễn. Nó chỉ ảnh hưởng cách các byte được sắp xếp. Khi đọc dữ liệu từ mạng hoặc tệp, chương trình phải tuân theo byte order được giao thức quy định.

Đối với một byte đơn lẻ, khái niệm byte order không làm thay đổi thứ tự bit trong cách viết nhị phân. Khi ghép nhiều byte thành một số 16, 32 hoặc 64 bit, thứ tự byte mới trở nên quan trọng.

Không nên ép kiểu con trỏ tùy tiện để đọc một vùng byte thành số nguyên nếu chưa xét alignment, aliasing và endianness. Dùng hàm chuyển đổi byte order hoặc ghép byte tường minh sẽ dễ kiểm soát hơn.

## 13. Chọn signed hay unsigned trong chương trình

Chọn kiểu theo ý nghĩa dữ liệu và phép toán:

| Dữ liệu | Kiểu thường phù hợp | Lý do |
|---|---|---|
| Nhiệt độ có thể âm | Signed | Cần biểu diễn cả hai phía của 0 |
| Số lượng phần tử | Unsigned hoặc kiểu đếm được quy định rõ | Giá trị nghiệp vụ không âm |
| Kích thước bộ nhớ, độ dài byte | Kiểu unsigned theo API, thường là **size_t** | Biểu diễn kích thước không âm |
| Độ lệch có thể âm | Signed | Cần biểu diễn hướng hoặc chênh lệch |
| Cờ và bit trạng thái | Unsigned | Thao tác bit rõ ràng, modulo có định nghĩa |
| Giá trị giao thức có quy định signed | Kiểu có độ rộng và cách giải mã theo giao thức | Phải khớp định dạng dữ liệu |

Không nên chọn unsigned chỉ vì dữ liệu “thường không âm”. Nếu thuật toán cần phép trừ có thể tạo giá trị âm, việc dùng unsigned có thể làm kết quả quay vòng và tạo lỗi khó nhận ra. Ngược lại, dùng signed cho một bộ đếm hoặc trường bit cần toàn bộ miền không âm có thể làm mất một nửa miền biểu diễn.

Trong C, **size_t** là kiểu unsigned dùng cho kích thước đối tượng và kết quả **sizeof**. Khi so sánh size_t với một biến signed, cần kiểm tra dấu và chuyển đổi có chủ đích để tránh phép so sánh bị biến thành unsigned ngoài dự kiến.

## 14. Ví dụ C: đọc một byte theo hai cách diễn giải

Một byte nhận từ tệp hoặc thiết bị có thể được diễn giải theo hai cách. Ví dụ sau cho thấy cùng mẫu 0xFD là 253 unsigned hoặc -3 theo bù hai 8 bit.

~~~c
#include <stdint.h>
#include <stdio.h>

int main(void) {
    uint8_t raw = UINT8_C(0xFD);

    /* Diễn giải không dấu. */
    unsigned int unsigned_value = raw;

    /* Giải mã bù hai 8 bit tường minh. */
    int signed_value;
    if ((raw & UINT8_C(0x80)) == 0) {
        signed_value = raw;
    } else {
        signed_value = (int)raw - 256;
    }

    printf("unsigned = %u\n", unsigned_value);
    printf("signed   = %d\n", signed_value);

    return 0;
}
~~~

Kết quả:

~~~text
unsigned = 253
signed   = -3
~~~

Ví dụ giải mã signed bằng số học trên **int**, kiểu có thể biểu diễn cả 0 đến 255 và kết quả -128 đến 127. Cách này thể hiện rõ quy tắc của giao thức và không phụ thuộc vào việc ép trực tiếp một giá trị unsigned ngoài miền sang kiểu signed hẹp.

## 15. Những hiểu lầm thường gặp

- **“Bit cao nhất bằng 1 thì số luôn âm.”** Chỉ đúng khi mẫu được diễn giải theo kiểu signed bù hai. Với unsigned, bit đó có trọng số dương.
- **“Unsigned không bao giờ tràn.”** Unsigned vẫn có wraparound theo modulo \(2^N\); điều đó có thể sai với logic nghiệp vụ.
- **“Signed overflow sẽ tự quay vòng.”** Phần cứng tạo ra một mẫu bit, nhưng signed overflow trong C là undefined behavior.
- **“Đảo bit là đổi dấu.”** Để tạo số đối theo bù hai phải đảo bit rồi cộng 1.
- **“Mọi số âm đều có số đối trong cùng kiểu.”** Giá trị nhỏ nhất của signed không có số đối biểu diễn được trong cùng độ rộng.
- **“Chuyển signed sang unsigned chỉ đổi cách nhìn.”** Chuyển đổi có quy tắc modulo \(2^N\), có thể tạo giá trị rất lớn.
- **“Cùng số bit thì so sánh luôn cho cùng kết quả.”** Kiểu signed/unsigned ảnh hưởng cách so sánh và chuyển kiểu trong biểu thức.
- **“Endianness quyết định số âm hay dương.”** Endianness chỉ quy định thứ tự byte; signedness quy định cách diễn giải giá trị.

## 16. Ghi nhớ

- Một mẫu bit không tự mang ý nghĩa signed hay unsigned; kiểu dữ liệu và quy tắc diễn giải quyết định giá trị.
- Unsigned \(N\) bit có miền từ 0 đến \(2^N-1\).
- Signed bù hai \(N\) bit có miền từ \(-2^{N-1}\) đến \(2^{N-1}-1\).
- Để tạo số âm theo bù hai, đảo bit của trị tuyệt đối rồi cộng 1.
- Phép cộng và trừ dùng cùng quy tắc bit; unsigned có modulo \(2^N\), còn signed chỉ hợp lệ nếu kết quả nằm trong miền biểu diễn.
- Signed overflow trong C là undefined behavior; không dựa vào wraparound của phần cứng.
- Zero extension giữ giá trị unsigned; sign extension giữ giá trị signed.
- Chuyển kiểu và phép toán trộn signed/unsigned có thể làm thay đổi kết quả; cần kiểm tra miền và dấu trước khi chuyển.
- Endianness nói về thứ tự byte trong bộ nhớ hoặc giao thức, độc lập với signedness.

