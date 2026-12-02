# Bit, byte, từ máy và các đơn vị dung lượng thập phân, nhị phân

Trong học phần **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** (Nền tảng hệ thống máy tính), biểu diễn dữ liệu là điểm xuất phát để hiểu CPU tính toán thế nào, bộ nhớ lưu trữ ra sao và dữ liệu di chuyển qua mạng như thế nào. Từ một chuỗi bit, hệ thống có thể diễn giải thành số nguyên, ký tự, lệnh máy, màu của điểm ảnh hoặc một phần của gói tin. Việc hiểu các đơn vị đo còn giúp phân tích dung lượng ổ đĩa, kích thước bộ nhớ, tốc độ truyền và chi phí lưu trữ trong các hệ thống lớn.

Sau bài này, bạn có thể:

- Giải thích bit, byte, octet và lý do cùng một dãy bit có thể mang nhiều ý nghĩa.
- Đọc và chuyển đổi những biểu diễn nhị phân, thập phân, thập lục phân cơ bản.
- Phân biệt **từ máy** (machine word) với byte, con trỏ, thanh ghi, khối bộ nhớ và độ rộng địa chỉ.
- Chuyển đổi chính xác giữa **kB/MB/GB/TB** (hệ thập phân) và **KiB/MiB/GiB/TiB** (hệ nhị phân).
- Phân biệt **bit/giây** với **byte/giây** và giải thích chênh lệch dung lượng, tốc độ trong tình huống thực tế.

## 1. Từ tín hiệu vật lý đến bit

**Bit** (viết tắt của *binary digit*, chữ số nhị phân) là đơn vị thông tin cơ bản có hai trạng thái quy ước: `0` và `1`. Mạch số hiện thực hai trạng thái này thông qua các mức tín hiệu điện, trạng thái của phần tử nhớ hoặc cơ chế vật lý khác. Chúng ta dùng `0` và `1` như một **mô hình logic**; chúng không có nghĩa rằng mọi vị trí lưu trữ đều chứa ký tự văn bản “0” hoặc “1”.

Ví dụ:

- Một bit có thể biểu diễn trạng thái *tắt/bật*, *sai/đúng* hoặc một phần của số.
- Hai bit có bốn mẫu: `00`, `01`, `10`, `11`.
- Với `n` bit, số **mẫu bit khác nhau** là `2^n`, nếu mỗi bit có thể độc lập nhận một trong hai giá trị.

| Số bit | Số mẫu bit | Ví dụ cách sử dụng |
| ---: | ---: | --- |
| 1 | 2 | Một cờ đúng/sai |
| 4 | 16 | Một chữ số thập lục phân |
| 8 | 256 | Một byte trong hệ thống hiện đại |
| 16 | 65.536 | Một trường dữ liệu 16 bit |
| 32 | 4.294.967.296 | Một giá trị có 32 bit |
| 64 | `2^64` | Một giá trị có 64 bit |

**Lưu ý:** `2^n` là số mẫu có thể có, không tự quyết định miền giá trị số. Chẳng hạn, tám bit có thể được diễn giải thành số nguyên không dấu từ `0` đến `255`, hoặc số nguyên có dấu từ `-128` đến `127` theo biểu diễn *bù hai* (two's complement).

### 1.1. Hệ nhị phân là một hệ đếm theo vị trí

Hệ thập phân dùng cơ số 10: các vị trí từ phải sang trái có trọng số `10^0`, `10^1`, `10^2`, … Hệ nhị phân dùng cơ số 2: trọng số lần lượt là `2^0`, `2^1`, `2^2`, …

Ví dụ:

```text
Vị trí bit:     7 6 5 4 3 2 1 0
Dãy bit:        1 0 1 1 0 1 1 0
Trọng số:     128 64 32 16 8 4 2 1

10110110₂ = 128 + 32 + 16 + 4 + 2 = 182₁₀
```

Ký hiệu chỉ cơ số: `10110110₂` là số nhị phân; `182₁₀` là số thập phân. Trong mã nguồn, các ngôn ngữ thường viết số nhị phân với tiền tố `0b` và số thập lục phân với tiền tố `0x`:

```text
0b10110110 = 0xB6 = 182
      1011 0110
         B    6     (mỗi chữ số hex tương ứng 4 bit)
```

Thập lục phân (hexadecimal, cơ số 16) dùng `0`–`9` và `A`–`F` tương ứng giá trị 10–15. Vì mỗi chữ số hex mô tả đúng bốn bit nên hex giúp đọc byte, địa chỉ bộ nhớ, mã màu hoặc dữ liệu nhị phân ngắn gọn hơn.

### 1.2. Bit không tự mang kiểu dữ liệu

Cùng dãy `11111111` có thể mang các nghĩa khác nhau:

| Quy tắc diễn giải | Kết quả |
| --- | --- |
| Số nguyên 8 bit không dấu (unsigned) | `255` |
| Số nguyên 8 bit có dấu, bù hai | `-1` |
| Một byte dữ liệu thô | `0xFF` |
| Một phần của ảnh, âm thanh hoặc mã hóa văn bản | Phụ thuộc định dạng và ngữ cảnh |

Bù hai là cách biểu diễn số nguyên có dấu phổ biến: với `n` bit, miền giá trị là `-2^(n-1)` đến `2^(n-1)-1`. Do đó, *biết số bit chưa đủ để biết giá trị*; còn phải biết kiểu, quy ước mã hóa và thứ tự đọc dữ liệu. Đây là điều quan trọng khi trình biên dịch sinh mã máy, khi đọc một tệp nhị phân hoặc khi hai máy trao đổi gói tin.

## 2. Byte: nhóm bit dùng để lưu trữ và đánh địa chỉ

Trong hầu hết các hệ thống máy tính hiện đại, **1 byte (B) = 8 bit (b)**. Một byte có `2^8 = 256` mẫu, từ `00000000` đến `11111111`. Thuật ngữ **octet** luôn chỉ *đúng tám bit*, thường xuất hiện trong đặc tả giao thức mạng; còn về mặt lịch sử, “byte” đã từng có độ rộng khác tám bit trên một số máy.

```text
1 bit:     1
1 byte:    1 0 1 1 0 1 1 0    = 8 bit
            └──── 0xB6 ────┘

4 byte:   [B0][B1][B2][B3]    = 32 bit
8 byte:   [B0][B1] ... [B7]    = 64 bit
```

Đa số kiến trúc hiện đại tổ chức bộ nhớ theo **địa chỉ byte**: mỗi địa chỉ liên tiếp trỏ đến một byte. Vì thế, địa chỉ `0x1001` thường là byte ngay sau byte ở `0x1000`, dù CPU có thể tải hoặc ghi nhiều byte bằng một lệnh.

### 2.1. Byte là không gian lưu trữ; “ký tự” và “số” là cách diễn giải

Không nên đồng nhất một byte với một ký tự. Trong mã ASCII, ký tự `A` có mã `0x41` nên chiếm một byte khi lưu dưới dạng ASCII hoặc UTF-8. Nhưng trong UTF-8, ký tự `é` được mã hóa bằng hai byte `C3 A9`; nhiều ký tự khác dùng ba hoặc bốn byte. Độ dài văn bản tính theo ký tự, điểm mã Unicode và byte có thể khác nhau.

Tương tự, bốn byte không mặc nhiên là một số nguyên 32 bit. Chúng chỉ trở thành một số khi chương trình áp dụng kiểu và quy tắc giải mã phù hợp. Ví dụ, `00 00 80 3F` có thể là số thực IEEE 754 giá trị `1.0` nếu đọc như một `float` 32 bit ở thứ tự byte *little-endian*.

### 2.2. Phân biệt ký hiệu chữ hoa và chữ thường

| Ký hiệu | Nghĩa thông dụng | Ví dụ |
| --- | --- | --- |
| `b` | bit | `100 Mb/s`: một trăm megabit mỗi giây |
| `B` | byte | `100 MB`: một trăm megabyte |
| `Mb` | megabit | Dung lượng tính theo bit, hệ thập phân |
| `MB` | megabyte | Dung lượng tính theo byte, hệ thập phân |
| `MiB` | mebibyte | Dung lượng tính theo byte, hệ nhị phân |

Vì một byte hiện đại gồm tám bit, `1 MB = 8 Mb` khi cả hai đều dùng tiền tố thập phân. Nhưng `1 MiB` không bằng `1 MB`. Chỉ một chữ hoa/thường hoặc chữ `i` bị bỏ sót đã có thể gây sai số trong tính toán dung lượng và băng thông.

## 3. Từ máy (machine word) và độ rộng của kiến trúc

**Từ máy** (*machine word*, gọi ngắn là *word*) là một nhóm bit có độ rộng được xác định trong bối cảnh một kiến trúc hoặc tập lệnh máy. Nó thường gắn với độ rộng tự nhiên của phép toán hoặc thanh ghi đa dụng, nhưng **không có một kích thước word chung cho mọi CPU**.

| Bối cảnh minh họa | Độ rộng thường gặp | Số byte nếu 1 byte = 8 bit |
| --- | ---: | ---: |
| Kiến trúc 16 bit | 16 bit | 2 B |
| Kiến trúc 32 bit | 32 bit | 4 B |
| Kiến trúc 64 bit | 64 bit | 8 B |

Đây là mô hình giúp nhập môn, **không phải quy tắc định nghĩa mọi thuật ngữ trong từng tập lệnh**. Chẳng hạn, tài liệu x86 vẫn gọi `WORD` là 16 bit, `DWORD` là 32 bit và `QWORD` là 64 bit, ngay cả khi chương trình chạy trên CPU x86-64. Trong những tài liệu khác, “word” có thể được định nghĩa theo một kích thước khác; cần đọc định nghĩa của đúng nền tảng.

### 3.1. CPU 64 bit không đồng nghĩa “mọi thứ đều dài 8 byte”

Một hệ thống 64 bit có thể đồng thời xử lý các giá trị 8, 16, 32, 64 bit và các vector rộng hơn. Kích thước của `char`, `int`, `long`, con trỏ hay cấu trúc dữ liệu còn phụ thuộc ngôn ngữ lập trình, mô hình dữ liệu và ABI (*application binary interface*) của hệ điều hành.

Đặc biệt, cần tách biệt:

- **Độ rộng thanh ghi / phép toán:** số bit một thanh ghi hoặc một lệnh cụ thể xử lý.
- **Độ rộng con trỏ:** số byte dùng để lưu một địa chỉ trong môi trường chương trình cụ thể.
- **Độ rộng địa chỉ thực được hỗ trợ:** số bit địa chỉ ảo hoặc vật lý CPU và hệ điều hành triển khai.
- **Độ rộng đường truyền dữ liệu và kích thước cache line:** đặc tính khác của hệ thống bộ nhớ.

Trong mô hình đơn giản với địa chỉ theo byte, `32` bit địa chỉ khác nhau có thể đánh địa chỉ `2^32` byte, tức **4 GiB** không gian địa chỉ. Tuy nhiên, không thể từ câu “CPU 64 bit” kết luận máy có thể lắp đúng `2^64` byte RAM: phần cứng, hệ điều hành và cách tổ chức địa chỉ có giới hạn riêng; một số kiến trúc cũng có cơ chế mở rộng địa chỉ vật lý.

Ví dụ C dưới đây giúp quan sát kích thước dữ liệu trên môi trường thực thi đang dùng:

```c
#include <limits.h>
#include <stdint.h>
#include <stdio.h>

int main(void) {
    uint32_t x = 0x12345678u;
    printf("So bit moi byte C: %d\n", CHAR_BIT);
    printf("uint32_t chiem: %zu byte C\n", sizeof x);
    printf("Con tro chiem: %zu byte C\n", sizeof(void *));
    return 0;
}
```

Trên hệ thống thông dụng có `CHAR_BIT = 8`, `uint32_t` chiếm 4 byte. Con trỏ thường chiếm 4 byte trong môi trường 32 bit và 8 byte trong môi trường 64 bit, song chương trình nên kiểm tra thay vì giả định. `sizeof` trả về kích thước theo đơn vị *byte của ngôn ngữ C*; `CHAR_BIT` cho biết mỗi byte C có bao nhiêu bit.

### 3.2. Một từ máy nhiều byte được sắp xếp ra sao?

Một giá trị nhiều byte có thể được đặt vào bộ nhớ theo thứ tự byte khác nhau, gọi là **endianness**. Với giá trị 32 bit `0x12345678` tại các địa chỉ tăng dần:

```text
Địa chỉ       +0      +1      +2      +3
Little-endian  78      56      34      12
Big-endian     12      34      56      78
                (mỗi ô là một byte viết theo hex)
```

**Little-endian** đặt byte có trọng số thấp nhất ở địa chỉ thấp nhất; **big-endian** đặt byte có trọng số cao nhất ở địa chỉ thấp nhất. Cả hai đều biểu diễn **cùng một giá trị** nếu được giải mã đúng. Endianness liên quan thứ tự *các byte* của một giá trị nhiều byte, không tự quyết định thứ tự truyền từng bit trên dây dẫn.

Giao thức mạng và định dạng tệp có thể quy định thứ tự byte độc lập với máy đang xử lý. Chương trình cần chuyển đổi hoặc dùng hàm đọc/ghi phù hợp; việc chỉ ghép byte theo thứ tự xuất hiện có thể tạo kết quả sai.

### 3.3. Từ máy không phải đơn vị cấp phát bộ nhớ

Lập trình hệ thống còn thường gặp **page** (trang bộ nhớ) và **cache line** (dòng bộ nhớ đệm). Chúng có mục đích khác nhau:

| Khái niệm | Vai trò | Ví dụ thường gặp (không cố định) |
| --- | --- | --- |
| Byte | Đơn vị dữ liệu/địa chỉ cơ bản trên đa số máy hiện đại | 8 bit |
| Machine word | Độ rộng bit theo quy ước kiến trúc/tập lệnh | 32 hoặc 64 bit |
| Cache line | Khối dữ liệu chuyển giữa các mức cache | 64 B |
| Memory page | Đơn vị ánh xạ và bảo vệ bộ nhớ ảo | 4 KiB |

Ngay cả khi CPU xử lý một word 8 byte, tải dữ liệu từ RAM có thể liên quan cache line lớn hơn nhiều, còn hệ điều hành quản lý bộ nhớ ảo theo page. Căn chỉnh địa chỉ (*alignment*) và các byte đệm (*padding*) trong cấu trúc dữ liệu vì thế có thể làm kích thước thực tế lớn hơn tổng kích thước các trường.

## 4. Hai hệ đơn vị dung lượng: thập phân và nhị phân

Cả hai hệ đo đều lấy **byte (B)** làm đơn vị gốc, nhưng quy tắc nhân khác nhau:

- **Hệ thập phân (SI):** mỗi bậc lớn hơn gấp **1.000** lần bậc trước. Các tiền tố được viết `k` (kilo), `M` (mega), `G` (giga), `T` (tera).
- **Hệ nhị phân (IEC):** mỗi bậc lớn hơn gấp **1.024 = 2^10** lần bậc trước. Các tiền tố là `Ki` (kibi), `Mi` (mebi), `Gi` (gibi), `Ti` (tebi).

| Bậc | Hệ thập phân | Số byte | Hệ nhị phân | Số byte |
| --- | --- | ---: | --- | ---: |
| Gốc | 1 B | 1 | 1 B | 1 |
| Nghìn / `2^10` | 1 kB | 1.000 | 1 KiB | 1.024 |
| Triệu / `2^20` | 1 MB | 1.000.000 | 1 MiB | 1.048.576 |
| Tỷ / `2^30` | 1 GB | 1.000.000.000 | 1 GiB | 1.073.741.824 |
| Nghìn tỷ / `2^40` | 1 TB | 1.000.000.000.000 | 1 TiB | 1.099.511.627.776 |

Trong các số ở bảng, dấu chấm chỉ dùng để nhóm ba chữ số theo cách viết tiếng Việt. Ví dụ, **1.024 B** nghĩa là **một nghìn không trăm hai mươi bốn byte**, không phải số thập phân `1,024` byte.

Tại sao có hai hệ? Lũy thừa của 2 thuận tiện cho những cấu trúc như số ô nhớ, vùng địa chỉ và kích thước page; lũy thừa của 10 thuận tiện cho đo lường theo chuẩn SI và công bố dung lượng sản phẩm. Trong thực tế, cả hai cùng được dùng ở phần cứng, hệ điều hành, mạng và ứng dụng.

### 4.1. Cách đổi đơn vị đúng

Hãy **đổi về byte trước**, rồi chia cho hệ số của đơn vị đích:

```text
Số kB  = số byte / 1.000
Số MB  = số byte / 1.000.000
Số GB  = số byte / 1.000.000.000

Số KiB = số byte / 1.024
Số MiB = số byte / 1.048.576
Số GiB = số byte / 1.073.741.824
```

Ví dụ **1 GB** được định nghĩa là `1.000.000.000 B`:

```text
1 GB = 1.000.000.000 / 1.073.741.824 GiB
     ≈ 0,9313 GiB
```

Chiều ngược lại:

```text
1 GiB = 1.073.741.824 B
      ≈ 1,0737 GB
```

Vì `1.000^3` và `1.024^3` khác nhau, sai lệch trở nên dễ nhận thấy khi đo ở mức GB/TB. Không nên dùng tỷ lệ 1.024 cho mọi phép đổi: `1 GiB = 1.024 MiB`, nhưng `1 GiB` không phải `1.024 GB`.

### 4.2. Vì sao ổ đĩa “1 TB” có thể hiển thị khoảng “931 GB”?

Nhà sản xuất có thể công bố ổ đĩa **1 TB = 1.000.000.000.000 B** theo SI. Nếu hệ điều hành chia đúng số byte đó cho `2^30`, nó thu được:

```text
1.000.000.000.000 B / 1.073.741.824 B/GiB
≈ 931,32 GiB
```

Một số giao diện hiển thị giá trị theo bội số 1.024 nhưng vẫn gắn nhãn “GB”, khiến người dùng tưởng rằng ổ đĩa mất gần 69 GB. **Sự khác biệt đơn vị giải thích phần lớn chênh lệch này**; phân vùng, hệ thống tệp, vùng dành riêng và dữ liệu có sẵn trên ổ có thể gây thêm khác biệt. Những hệ điều hành hoặc công cụ khác nhau cũng có cách hiển thị khác nhau.

Tương tự:

```text
500 GB (SI) = 500.000.000.000 B ≈ 465,66 GiB
16 GiB      = 17.179.869.184 B   ≈ 17,18 GB (SI)
```

Khi đọc thông số RAM, ổ lưu trữ hoặc dịch vụ đám mây, nên kiểm tra tài liệu định nghĩa đơn vị: có sản phẩm dùng nhãn “GB” theo thói quen trong khi kích thước cơ sở lại tính theo lũy thừa của 2.

## 5. Dung lượng dữ liệu và tốc độ truyền là hai đại lượng khác nhau

**Dung lượng** trả lời “có bao nhiêu dữ liệu?”. **Tốc độ truyền dữ liệu** (*data rate*) trả lời “có bao nhiêu dữ liệu trong một đơn vị thời gian?”. Đơn vị thường gặp:

- `MB`, `MiB`, `GB`, `GiB`: lượng dữ liệu.
- `Mb/s`, `Gb/s`: megabit/gigabit mỗi giây; phổ biến trong công bố tốc độ đường truyền mạng, thường theo hệ thập phân.
- `MB/s`, `MiB/s`: megabyte/mebibyte mỗi giây; thường thấy trong tốc độ sao chép tệp, đọc ghi ổ đĩa và công cụ giám sát.

Nếu đơn vị đều theo SI, vì `1 B = 8 b`:

```text
100 Mb/s ÷ 8 = 12,5 MB/s
1 Gb/s   ÷ 8 = 125 MB/s
80 MB/s  × 8 = 640 Mb/s
```

Đây là **giới hạn quy đổi theo đơn vị**, không phải cam kết tốc độ tải một tệp thực tế. Giao thức mạng dùng một phần băng thông cho tiêu đề gói tin, xác nhận, truyền lại và điều khiển; mạng, CPU, bộ nhớ đệm, ổ đĩa và máy chủ cũng có thể thành nút thắt.

Giả sử phải chuyển một tệp đúng `1 GB = 10^9 B` qua một kết nối có tốc độ dữ liệu lý tưởng là `100 Mb/s = 10^8 b/s`:

```text
Lượng cần truyền = 1.000.000.000 × 8 = 8.000.000.000 bit
Thời gian lý tưởng = 8.000.000.000 / 100.000.000 = 80 giây
```

Thời gian thực tế thường dài hơn. Nếu thay “1 GB” bằng “1 GiB” thì lượng bit cũng khác và thời gian lý tưởng tăng lên khoảng `85,9` giây.

**Băng thông không đồng nghĩa độ trễ.** Một đường truyền có tốc độ công bố `1 Gb/s` vẫn có thể mất thời gian chờ đáng kể để thiết lập kết nối hoặc nhận phản hồi. Với hệ phân tán, cần xem đồng thời **số byte mỗi yêu cầu**, **lưu lượng theo giây** và **độ trễ**.

## 6. Ba tình huống cần tính đúng đơn vị

### Tình huống A: Ước lượng bộ đệm hoặc dữ liệu đọc từ ổ

Một hệ thống đọc từng khối **4 KiB**:

```text
4 KiB = 4 × 1.024 B = 4.096 B = 32.768 bit
```

Nếu tài liệu chỉ viết “4 KB”, cần kiểm tra nó có ý nói **4.000 B** theo SI hay **4.096 B** theo quy ước cũ. Với 10.000 khối 4 KiB, tổng dữ liệu là `40.960.000 B ≈ 39,06 MiB`. Nhầm lẫn 4.000 và 4.096 B trong mỗi khối sẽ tích lũy thành chênh lệch đáng kể khi xử lý nhiều khối.

Đây cũng là lý do các thông số như kích thước page bộ nhớ hoặc kích thước block của hệ thống tệp phải được đọc theo đơn vị chính xác, thay vì chỉ dựa trên chữ “K”.

### Tình huống B: Tính dung lượng thô của ảnh

Giả sử ảnh **1.920 × 1.080 pixel**, mỗi pixel RGB dùng **24 bit = 3 byte**, không xét kênh alpha, nén, metadata hoặc byte đệm mỗi hàng:

```text
Số pixel = 1.920 × 1.080 = 2.073.600
Số byte = 2.073.600 × 3 = 6.220.800 B
        ≈ 6,22 MB
        ≈ 5,93 MiB
```

Một ảnh PNG/JPEG lưu ra đĩa có thể nhỏ hơn hoặc lớn hơn mức dữ liệu pixel thô tùy nội dung, thuật toán mã hóa và thông tin phụ. **Bit trên mỗi pixel** quyết định dữ liệu mẫu trước khi xét định dạng nén.

### Tình huống C: Ước lượng bộ nhớ cho dữ liệu ứng dụng

Giả sử có 1.000.000 bản ghi, mỗi bản ghi chiếm **đúng 200 B** trong định dạng tuần tự cố định:

```text
1.000.000 × 200 B = 200.000.000 B
                  = 200 MB
                  ≈ 190,73 MiB
```

Nếu cùng dữ liệu được nạp thành một triệu đối tượng trong một ngôn ngữ lập trình, RAM thực tế có thể lớn hơn nhiều do header đối tượng, con trỏ, căn chỉnh, bộ cấp phát, bộ sưu tập và cấu trúc chỉ mục. Vì vậy, cần phân biệt **dung lượng dữ liệu đã tuần tự hóa** với **bộ nhớ của biểu diễn trong tiến trình**.

## 7. Cách kiểm tra một phép tính dung lượng trong hệ thống thật

Khi gặp một thông số kỹ thuật hoặc con số từ chương trình, hãy xác định lần lượt:

1. **Đang đo cái gì?** Số bit, số byte, số phần tử, số ký tự, kích thước vùng nhớ hay tốc độ mỗi giây?
2. **Đơn vị gốc là gì?** `b` hay `B`; `MB` hay `MiB`; `Mb/s` hay `MB/s`?
3. **Hệ nhân là bao nhiêu?** `1.000` theo SI hay `1.024` theo IEC?
4. **Có chi phí phụ không?** Metadata, padding, page, gói tin, hệ thống tệp, mã hóa, nén hoặc đối tượng trong bộ nhớ?
5. **Nguồn số liệu có nhất quán không?** Tài liệu thiết bị, API, công cụ đo và giao diện người dùng có thể chọn các quy ước hiển thị khác nhau.

Ví dụ, muốn tính dung lượng cần cho `n` giá trị có độ rộng `w` bit được đóng gói liên tục:

```text
Tổng bit = n × w
Số byte tối thiểu = ceil((n × w) / 8)    (nếu mỗi byte có 8 bit)
```

Nếu lưu mỗi giá trị vào một trường có độ rộng cố định hoặc có thêm căn chỉnh, số byte thực dùng có thể lớn hơn kết quả tối thiểu này. Công thức này cũng giúp hiểu vì sao kiểu dữ liệu, bố trí bộ nhớ và định dạng truyền tin ảnh hưởng trực tiếp đến hiệu năng và chi phí hạ tầng.

## 8. Những nhầm lẫn phổ biến

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “1 byte là một ký tự.” | Một byte lưu 8 bit trên hệ thống hiện đại; một ký tự UTF-8 có thể cần 1–4 byte. |
| “8 bit luôn là số từ 0 đến 255.” | Đó là miền số **không dấu**; cùng mẫu bit có thể diễn giải theo kiểu khác. |
| “Máy 64 bit có word, con trỏ, kiểu `int` và cache line đều 8 B.” | Đây là các khái niệm độc lập, kích thước tùy kiến trúc và ABI. |
| “1 KB chắc chắn bằng 1.024 byte.” | Theo chuẩn SI, `1 kB = 1.000 B`; `1 KiB = 1.024 B`. Chữ `KB` thiếu chuẩn hóa thường gây mơ hồ. |
| “1 GB bằng 1 GiB.” | `1 GB = 10^9 B`, còn `1 GiB = 2^30 B`. |
| “Mạng 100 Mbps tải tệp với 100 MB/s.” | `100 Mb/s` tương đương tối đa `12,5 MB/s` trước chi phí giao thức và giới hạn thực tế. |
| “Ổ 1 TB chỉ hiện 931 GB là bị mất dữ liệu.” | `1 TB` theo SI tương đương khoảng `931,32 GiB`; còn phải xét quy ước hiển thị và dung lượng dành riêng. |
| “Little-endian đảo ngược toàn bộ bit của một số.” | Endianness thường mô tả **thứ tự byte** trong giá trị nhiều byte. |

## 9. Ví dụ tự đối chiếu

**Ví dụ 1 — Hai cách hiểu của tám bit.** Dãy `11010010₂` có giá trị không dấu là `128 + 64 + 16 + 2 = 210`, viết hex là `0xD2`. Nếu đây là số nguyên 8 bit có dấu theo bù hai, giá trị là `210 - 256 = -46`.

**Ví dụ 2 — Đổi dung lượng.** `2 GiB = 2 × 2^30 = 2.147.483.648 B ≈ 2,147 GB`. Chia cho `10^9` để ra GB theo SI, không chia cho `2^30` một lần nữa.

**Ví dụ 3 — Đổi tốc độ.** Liên kết `800 Mb/s` có tốc độ quy đổi lý tưởng `800 / 8 = 100 MB/s`. Nếu một công cụ báo `90 MB/s`, cần xét số liệu đo, overhead và các nút thắt trước khi kết luận đường truyền gặp lỗi.

## Ghi nhớ

**Bit** là một chữ số nhị phân; **byte** là nhóm tám bit trên máy tính hiện đại; **machine word** là độ rộng theo ngữ cảnh kiến trúc và không nên suy ra từ một nhãn “64 bit” duy nhất. **kB, MB, GB, TB** đi theo lũy thừa 10; **KiB, MiB, GiB, TiB** đi theo lũy thừa 2. **b** và **B** khác nhau tám lần, còn hậu tố **/s** chuyển từ dung lượng sang tốc độ.

Các phân biệt này là nền tảng cho những chủ đề tiếp theo của hệ thống máy tính: mã hóa dữ liệu, thiết kế kiểu dữ liệu và trình biên dịch, bộ nhớ ảo, tối ưu cache, hệ thống tệp, mạng và bài toán lưu trữ hay truyền thông trong hệ phân tán.
