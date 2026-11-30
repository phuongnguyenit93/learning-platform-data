# Bit, byte, đơn vị dung lượng và số lượng trạng thái có thể biểu diễn

## 1. Từ thông tin đến những dãy bit

Trong một ứng dụng học tập, tên người học, điểm số, trạng thái hoàn thành bài, hình ảnh và video đều là **thông tin**. Máy tính không lưu trực tiếp những ý nghĩa như “đã hoàn thành”, “điểm 9” hay “màu đỏ”. Nó lưu **dữ liệu đã được biểu diễn theo quy ước**, thường ở dạng các dãy bit.

Ví dụ, một bản ghi cho biết bài học đã hoàn thành có thể được biểu diễn bằng bit `1`, còn chưa hoàn thành bằng bit `0`. Nhưng chính hai ký hiệu `0` và `1` không tự mang ý nghĩa đó: một chương trình khác hoàn toàn có thể quy ước ngược lại. Ý nghĩa đến từ **kiểu dữ liệu, định dạng và hợp đồng sử dụng dữ liệu**.

Chủ đề này đặt nền móng cho phần *Thông tin và biểu diễn* của khoa học máy tính. Sau bài học, người đọc có thể:

1. Phân biệt **bit**, **byte**, **mẫu bit** và **giá trị được biểu diễn**.
2. Tính số trạng thái có thể mã hóa bằng `n` bit, cũng như số bit tối thiểu cần dùng cho một tập trạng thái.
3. Đọc các số nhị phân, hiểu giới hạn của số nguyên không dấu, số nguyên có dấu và cách mã hóa ký tự.
4. Đổi đơn vị **b/B**, **kB/KB**, **MB**, **GB** với **KiB**, **MiB**, **GiB** một cách nhất quán.
5. Ước lượng kích thước dữ liệu và tốc độ truyền; nhận biết phần dung lượng phát sinh từ cách lưu trữ và tổ chức.
6. Áp dụng cách nghĩ về biểu diễn vào lựa chọn cấu trúc dữ liệu, thuật toán, tệp, mạng và cơ sở dữ liệu.

Mô hình tư duy chung:

~~~text
Thông tin muốn thể hiện
       |
       v
Chọn tập giá trị và quy tắc mã hóa
       |
       v
Một mẫu bit: 0 và 1
       |
       v
Lưu trong RAM/thiết bị lưu trữ hoặc gửi qua mạng
       |
       v
Giải mã theo đúng quy tắc -> khôi phục giá trị/ý nghĩa
~~~

Nếu hai phía dùng quy tắc mã hóa khác nhau, **cùng một dãy bit** có thể được hiểu thành **hai giá trị khác nhau**. Đây là nguyên nhân căn bản của nhiều lỗi kiểu dữ liệu, bảng mã, định dạng tệp và giao tiếp mạng.

## 2. Bit là gì? Vì sao máy tính dùng hai trạng thái?

**Bit** là viết tắt của *binary digit*, tức **chữ số nhị phân**. Một bit logic nhận một trong hai giá trị: **0** hoặc **1**.

Trong phần cứng số, các giá trị logic này được hiện thực bằng những trạng thái vật lý có thể phân biệt, chẳng hạn các miền điện áp của mạch điện. Chúng không buộc phải tương ứng đúng với điện áp 0 V và 1 V. Mạch có ngưỡng nhận biết, khoảng dung sai và cơ chế chống nhiễu. Ở tầng phần mềm, lập trình viên thường làm việc với giá trị trừu tượng 0/1 thay vì trực tiếp thao tác mức điện áp.

Một bit có thể biểu diễn:

- Một lựa chọn **đúng/sai**.
- Một trạng thái **bật/tắt**.
- Hai trạng thái **có/không**.
- Một chữ số ở vị trí bất kỳ trong biểu diễn nhị phân.
- Một thành phần của mẫu bit lớn hơn, được diễn giải thành số, văn bản hoặc dữ liệu khác.

Bit là đơn vị rất nhỏ. Khi biểu diễn nhiều khả năng hơn hai, ta dùng **nhiều bit kết hợp**.

### Một bit không nhất thiết đồng nghĩa với một biến Boolean chiếm đúng một bit bộ nhớ

Về mặt thông tin, một giá trị chỉ có hai khả năng có thể được **mã hóa bằng một bit**. Nhưng trong chương trình thực, một giá trị kiểu Boolean có thể chiếm một byte hoặc nhiều hơn vì cách bố trí dữ liệu, căn chỉnh bộ nhớ, mô hình đối tượng và quy ước của runtime.

Cần phân biệt:

- **Số bit tối thiểu về mặt biểu diễn:** bao nhiêu lựa chọn logic phải phân biệt?
- **Dung lượng lưu trữ thực tế:** kiểu dữ liệu và hệ thống đang dành bao nhiêu byte?

Hai con số này không nhất thiết bằng nhau.

## 3. Tại sao n bit có thể biểu diễn tối đa 2^n trạng thái?

Với một bit có 2 khả năng: `0`, `1`. Với hai bit, mỗi khả năng của bit đầu kết hợp với 2 khả năng của bit sau, tạo 4 mẫu:

~~~text
00
01
10
11
~~~

Với ba bit, mỗi mẫu hai bit lại có thể gắn thêm `0` hoặc `1`, tạo 8 mẫu:

~~~text
000  001  010  011
100  101  110  111
~~~

Theo **quy tắc nhân trong tổ hợp**, `n` vị trí độc lập, mỗi vị trí có 2 khả năng, tạo:

\[
\underbrace{2 \times 2 \times \cdots \times 2}_{n\ \text{vị trí}}
=2^n
\]

Đây là **số mẫu bit phân biệt có thể tạo được**. Nếu ánh xạ mỗi mẫu sang đúng một trạng thái, tối đa `2^n` trạng thái có thể được biểu diễn mà không gây nhầm lẫn.

| Số bit `n` | Số mẫu có thể tạo `2^n` | Ví dụ ý nghĩa |
| ---: | ---: | --- |
| 1 | 2 | Hai trạng thái bật/tắt |
| 2 | 4 | Bốn hướng hoặc bốn lựa chọn |
| 3 | 8 | Tối đa tám mã trạng thái |
| 4 | 16 | Một chữ số hệ thập lục phân |
| 8 | 256 | Một byte theo quy ước hiện đại |
| 10 | 1.024 | Mã cho tối đa 1.024 giá trị |
| 16 | 65.536 | Mẫu bit dài hai byte |
| 32 | 4.294.967.296 | Mẫu bit dài bốn byte |
| 64 | 18.446.744.073.709.551.616 | Mẫu bit dài tám byte |

**Thêm một bit làm gấp đôi số mẫu có thể biểu diễn.** Chẳng hạn, chuyển từ 8 bit sang 9 bit tăng từ 256 lên 512 mẫu, chứ không chỉ thêm một mẫu.

> Từ “tối đa” rất quan trọng: hệ thống có thể **không dùng hết** các mẫu bit hoặc dành một số mẫu cho tín hiệu đặc biệt, lỗi, giá trị dự phòng. Vì vậy “có 256 mẫu bit” không có nghĩa mọi định dạng dùng 8 bit đều có 256 giá trị nghiệp vụ hợp lệ.

### Chứng minh nhanh bằng quy nạp

Với `n = 1`, có đúng hai mẫu. Giả sử `n` bit có `2^n` mẫu. Thêm một bit vào cuối mỗi mẫu cho hai lựa chọn, nên có `2 \times 2^n = 2^{n+1}` mẫu. Do đó công thức đúng với mọi số nguyên `n ≥ 1`. Về mặt toán học, dãy bit rỗng với `n = 0` có một mẫu duy nhất, nên công thức cũng đúng tại `n = 0`.

## 4. Cần bao nhiêu bit để biểu diễn M trạng thái?

Đặt bài toán ngược: hệ thống có **M trạng thái phân biệt**, cần chọn số bit nhỏ nhất `n` sao cho mọi trạng thái có thể có mã riêng.

Điều kiện là:

\[
2^n \ge M
\]

Với `M ≥ 1`, số bit tối thiểu trong mô hình mã cố định là:

\[
n_{\min}=\left\lceil\log_2 M\right\rceil
\]

Ký hiệu \(\lceil x\rceil\) nghĩa là **làm tròn lên đến số nguyên gần nhất**.

**Ví dụ 1 — Năm trạng thái bài học.** Giả sử một bài có các trạng thái:

`NEW`, `IN_PROGRESS`, `PASSED`, `FAILED`, `ARCHIVED`.

- 2 bit cho `2^2 = 4` mẫu: **không đủ**.
- 3 bit cho `2^3 = 8` mẫu: **đủ**.
- Có thể gán mã `000`, `001`, `010`, `011`, `100` cho năm trạng thái.
- Ba mã `101`, `110`, `111` chưa được sử dụng, có thể để dự phòng hoặc coi là không hợp lệ.

**Ví dụ 2 — Một nghìn nhãn phân loại.** Vì `2^9 = 512 < 1.000 ≤ 1.024 = 2^10`, cần ít nhất **10 bit** để biểu diễn 1.000 nhãn riêng biệt bằng mã có độ dài cố định.

**Ví dụ 3 — Một nghìn một trăm trạng thái.** `2^10 = 1.024` không đủ; cần **11 bit**, cho `2^11 = 2.048` mẫu.

**Ví dụ 4 — Chỉ một trạng thái.** Nếu chỉ có một kết quả có thể xảy ra, về lý thuyết không cần bit để phân biệt nó với kết quả khác: `ceil(log2 1) = 0`. Trong tệp hay giao thức thực tế, vẫn có thể cần độ dài, cấu trúc và metadata để diễn giải hoặc vận chuyển dữ liệu.

Một cách tính không cần máy tính:

1. Xác định chính xác số trạng thái **M**, tránh đếm trùng hoặc bỏ sót.
2. Tìm hai lũy thừa của 2 kề nhau bao quanh **M**.
3. Lấy số mũ nhỏ nhất có `2^n ≥ M`.
4. Kiểm tra còn mẫu chưa dùng, cần mã lỗi hay mở rộng định dạng không.

### Không phải mọi cờ có/không đều là một trạng thái độc lập

Giả sử một bản ghi có bốn thuộc tính độc lập: **đã xem**, **đã tải**, **đã đánh dấu**, **đã chia sẻ**. Mỗi thuộc tính có hai khả năng, cả hệ thống có thể có `2^4 = 16` tổ hợp, nên có thể mã hóa bằng 4 bit.

Ngược lại, nếu chỉ được chọn **một trong năm trạng thái** nêu trên, số khả năng là 5, không phải `2^5 = 32`. Dùng năm cờ độc lập khi các lựa chọn loại trừ lẫn nhau có thể tạo ra nhiều tổ hợp vô nghĩa, như cùng lúc vừa `NEW` vừa `ARCHIVED`.

**Việc đếm đúng các trạng thái hợp lệ phải xảy ra trước khi quyết định số bit.**

## 5. Hệ nhị phân: từ mẫu bit thành số nguyên

Con người thường viết số ở **hệ thập phân**, dùng các chữ số 0–9 và lũy thừa của 10. Máy tính thường thuận tiện khi thao tác **hệ nhị phân**, dùng chữ số 0, 1 và lũy thừa của 2.

Ví dụ, dãy nhị phân `1101₂` biểu diễn:

\[
1\cdot 2^3 + 1\cdot 2^2 + 0\cdot 2^1 + 1\cdot 2^0
=8+4+0+1=13_{10}
\]

Vị trí tính từ phải sang trái có trọng số `1, 2, 4, 8, 16, 32, ...`:

~~~text
Trọng số: 128  64  32  16   8   4   2   1
Bit:        0   0   0   0   1   1   0   1
             \_________________________/
                 00001101₂ = 13₁₀
~~~

Vì `00001101₂` và `1101₂` biểu diễn cùng số nguyên không dấu, **số bit dùng để lưu** và **cách viết số** là hai vấn đề khác nhau. Số nguyên 13 có thể lưu trong 4 bit, 8 bit, 16 bit hoặc nhiều hơn tùy định dạng; các số 0 thêm ở đầu không thay đổi giá trị của biểu diễn không dấu.

### Số nguyên không dấu (unsigned integer)

Với `n` bit chỉ dùng biểu diễn các số nguyên không âm, giá trị nhỏ nhất bằng 0 và lớn nhất bằng:

\[
\sum_{i=0}^{n-1}2^i=2^n-1
\]

| Độ rộng | Số mẫu | Miền số nguyên không dấu |
| --- | ---: | --- |
| 4 bit | 16 | 0 đến 15 |
| 8 bit | 256 | 0 đến 255 |
| 16 bit | 65.536 | 0 đến 65.535 |
| 32 bit | 4.294.967.296 | 0 đến 4.294.967.295 |

Một lỗi thường gặp là cho rằng “8 bit có thể lưu số 256” vì có 256 trạng thái. Thực ra đó là **256 giá trị đếm từ 0 đến 255**. Giá trị 256 cần ít nhất 9 bit trong biểu diễn nhị phân không dấu.

## 6. Cùng 8 bit có thể mang nghĩa khác: số có dấu và văn bản

Dãy `11111111` gồm 8 bit, có 256 khả năng cùng với các dãy khác, nhưng **giá trị giải mã** phụ thuộc quy tắc:

| Cách hiểu | Giá trị của `11111111` |
| --- | --- |
| Số nguyên không dấu 8 bit | 255 |
| Số nguyên có dấu 8 bit theo **bù hai** | −1 |
| Một byte trong dòng dữ liệu | Byte có giá trị thập phân 255, có thể thuộc tệp hay dữ liệu mã hóa |

### Biểu diễn bù hai (two's complement)

Với số nguyên có dấu `n` bit theo bù hai, miền biểu diễn là:

\[
-2^{n-1}\le x\le 2^{n-1}-1
\]

Với 8 bit: **−128 đến 127**. Có 256 giá trị tổng cộng, trong đó có 128 số âm, số 0 và 127 số dương.

Ví dụ:

~~~text
01111111  ->  127
00000000  ->    0
11111111  ->   -1
10000000  -> -128
~~~

Biểu diễn bù hai rất phổ biến, nhưng phải phân biệt **quy tắc biểu diễn bit** với **quy tắc tràn số của ngôn ngữ**. Phép cộng trên một miền số nguyên cố định có thể được định nghĩa là quay vòng theo mô-đun `2^n`, báo lỗi hoặc có hành vi khác. Ví dụ, Python dùng số nguyên có độ chính xác tùy ý đối với các phép toán thông thường; không tự biến `127 + 1` thành `−128` chỉ vì ví dụ đang nói tới 8 bit.

### Văn bản là các điểm mã và byte được mã hóa

Máy tính không biết byte `01000001` “là chữ A” nếu chưa biết bảng mã. Trong ASCII và UTF-8, ký tự **A** được mã hóa thành byte `0x41` (nhị phân `01000001`, thập phân 65). Nhưng kiểu dữ liệu không dấu vẫn có thể hiểu cùng byte đó là số 65.

Unicode định nghĩa các **điểm mã (code point)** cho văn bản; UTF-8 là một cách mã hóa các điểm mã thành **chuỗi byte có độ dài biến đổi**.

| Văn bản | Số điểm mã Unicode trong ví dụ | Byte UTF-8 | Số byte |
| --- | ---: | --- | ---: |
| `A` | 1 | `41` | 1 |
| `á` dạng U+00E1 | 1 | `C3 A1` | 2 |
| `中` | 1 | `E4 B8 AD` | 3 |
| `🙂` | 1 | `F0 9F 99 82` | 4 |

Văn bản nhìn giống nhau có thể dùng **các chuỗi điểm mã khác nhau**. Ví dụ chữ “á” có thể ở dạng điểm mã U+00E1 hoặc chuỗi `a` (U+0061) cộng dấu sắc kết hợp (U+0301). Hai dạng hiển thị thường giống nhau nhưng khác số điểm mã và số byte. Vì vậy:

- **Số byte** không đồng nghĩa **số điểm mã Unicode**.
- **Số điểm mã** cũng không luôn đồng nghĩa **số ký tự mà người đọc cảm nhận**, còn gọi là cụm tự vị (*grapheme cluster*).
- Khi giao tiếp qua mạng, lưu tệp hay giới hạn kích thước, cần nói rõ đang giới hạn **byte**, **điểm mã** hay **cụm ký tự hiển thị**.

Ví dụ Python:

~~~python
chuoi = "á"
print(len(chuoi))                   # 1 điểm mã trong ví dụ này
print(len(chuoi.encode("utf-8")))   # 2 byte
print(chuoi.encode("utf-8").hex())  # c3a1

so = 13
print(bin(so))                     # 0b1101
print(format(so, "08b"))           # 00001101
~~~

`0b` là ký hiệu tiền tố biểu diễn số nhị phân trong Python; `0x` biểu thị cách viết thập lục phân. Một chữ số thập lục phân có đúng **4 bit**, nên một byte thường được trình bày bằng **hai chữ số hex**, chẳng hạn `0xAF`.

## 7. Byte là gì? Bit và byte có quan hệ thế nào?

Trong hệ thống máy tính hiện đại, **1 byte = 8 bit**. Thuật ngữ *octet* cũng chỉ chính xác một nhóm 8 bit, thường gặp trong mô tả giao thức mạng. Trong lịch sử máy tính từng có kiến trúc dùng byte với độ rộng khác, nhưng khi nói đến dung lượng RAM, SSD và tệp ngày nay, ta gần như luôn dùng byte 8 bit.

Một byte có:

\[
2^8=256\ \text{mẫu bit}
\]

Do đó byte có thể chứa **một giá trị từ 0 đến 255** nếu được diễn giải thành số nguyên không dấu; hoặc một trong nhiều quy tắc biểu diễn khác tùy hệ thống.

| Ký hiệu | Tên | Quy đổi |
| --- | --- | --- |
| `b` | bit | Một chữ số nhị phân |
| `B` | byte | 8 bit |
| 2 B | Hai byte | 16 bit |
| 4 B | Bốn byte | 32 bit |
| 8 B | Tám byte | 64 bit |

**Chữ hoa và chữ thường mang ý nghĩa quan trọng:** `b` là bit, `B` là byte. Vì 1 B = 8 b nên nhầm chúng có thể gây sai lệch **8 lần** trong phép tính dung lượng hoặc tốc độ.

Ví dụ:

- 80 bit = **10 byte**.
- 15 byte = **120 bit**.
- Một mẫu bit dài 16 bit gồm **2 byte**.
- Một chuỗi 8 byte dài **64 bit** và có thể tạo `2^64` mẫu khác nhau nếu mọi bit được sử dụng độc lập.

### Byte là đơn vị lưu trữ; từ máy (word) phụ thuộc kiến trúc

Ngoài byte, máy tính còn có khái niệm **từ máy (machine word)** và độ rộng thanh ghi. Một CPU “64 bit” thường có khả năng xử lý các giá trị nguyên, thanh ghi hoặc địa chỉ theo các quy tắc kiến trúc 64 bit. Điều đó **không đồng nghĩa mỗi ký tự hay mỗi dữ liệu trên máy đều phải chiếm 8 byte**, cũng không chứng minh mọi địa chỉ bộ nhớ vật lý đều sử dụng đủ 64 bit.

## 8. Đơn vị dung lượng thập phân và nhị phân

Một nguồn nhầm lẫn phổ biến là tiền tố **kilo/mega/giga** và **kibi/mebi/gibi**.

Hệ SI dùng các tiền tố thập phân:

- **kilo (k)** = `10^3` = 1.000.
- **mega (M)** = `10^6` = 1.000.000.
- **giga (G)** = `10^9` = 1.000.000.000.
- **tera (T)** = `10^12` = 1.000.000.000.000.

Hệ tiền tố nhị phân theo IEC:

- **kibi (Ki)** = `2^10` = 1.024.
- **mebi (Mi)** = `2^20` = 1.048.576.
- **gibi (Gi)** = `2^30` = 1.073.741.824.
- **tebi (Ti)** = `2^40` = 1.099.511.627.776.

| Đơn vị | Số byte chính xác | Hệ |
| --- | ---: | --- |
| 1 kB | 1.000 B | Thập phân SI |
| 1 KiB | 1.024 B | Nhị phân IEC |
| 1 MB | 1.000.000 B | Thập phân SI |
| 1 MiB | 1.048.576 B | Nhị phân IEC |
| 1 GB | 1.000.000.000 B | Thập phân SI |
| 1 GiB | 1.073.741.824 B | Nhị phân IEC |
| 1 TB | 1.000.000.000.000 B | Thập phân SI |
| 1 TiB | 1.099.511.627.776 B | Nhị phân IEC |

Trong tài liệu đời thường, người ta thường viết **KB** để chỉ kilobyte, nhưng cách dùng này không luôn thống nhất giữa các sản phẩm. Theo quy ước tiền tố SI chặt chẽ, **kB = 1.000 byte**, còn **KiB = 1.024 byte**. Khi cần tính toán chính xác, nên ưu tiên ký hiệu phân biệt rõ hệ hoặc ghi thẳng số byte.

### Tại sao ổ lưu trữ 1 TB hiển thị khoảng 931 GiB?

Nhà sản xuất có thể công bố dung lượng 1 TB theo hệ thập phân:

\[
1\ \mathrm{TB}=10^{12}\ \mathrm{B}
\]

Nếu hệ điều hành hiển thị theo GiB, ta tính:

\[
\frac{10^{12}}{2^{30}}\approx 931{,}32\ \mathrm{GiB}
\]

Hoặc:

\[
\frac{10^{12}}{2^{40}}\approx 0{,}9095\ \mathrm{TiB}
\]

Số `931,32 GiB` **không phải bằng chứng ổ bị mất gần 69 GB**; một phần chênh lệch hiển thị đến từ **đơn vị khác nhau**. Tuy vậy dung lượng sử dụng thực tế có thể thấp hơn nữa vì phân vùng, cấu trúc hệ thống tệp, vùng dự phòng và cách thiết bị báo dung lượng.

**Ghi nhớ:** không được lấy một số được ghi bằng **TB** trừ trực tiếp một số bằng **GiB** rồi kết luận có phần dữ liệu “biến mất”. Phải đổi về cùng đơn vị trước.

### Một số phép đổi nhanh

\[
1\ \mathrm{GiB}=1024\ \mathrm{MiB}=1\,073\,741\,824\ \mathrm{B}
\]

\[
1\ \mathrm{MiB}=1024\ \mathrm{KiB}=1\,048\,576\ \mathrm{B}
\]

\[
1\ \mathrm{GB}=1000\ \mathrm{MB}=1\,000\,000\,000\ \mathrm{B}
\]

Trong báo cáo tài nguyên, nên hiển thị **giá trị, đơn vị và cách đo**, ví dụ “RAM tiến trình: 512 MiB tại thời điểm đo”, thay vì chỉ “bộ nhớ: 512 MB”.

## 9. Dung lượng lưu trữ khác tốc độ truyền dữ liệu

Dung lượng tệp cho biết có **bao nhiêu byte hoặc bit**. Tốc độ truyền cho biết **bao nhiêu bit hoặc byte truyền được trong một đơn vị thời gian**.

Các ký hiệu thường gặp:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `Mb/s`, `Mbps` | Megabit mỗi giây, thường tính với M = 1.000.000 |
| `MB/s` | Megabyte mỗi giây, 1 MB/s = 8 Mb/s theo tiền tố SI |
| `MiB/s` | Mebibyte mỗi giây, 1 MiB/s = 1.048.576 B/s |
| `Gb/s`, `Gbps` | Gigabit mỗi giây, 1 Gb/s = 1.000 Mb/s |

Ví dụ kết nối có tốc độ danh nghĩa **100 Mb/s**:

\[
\frac{100\,000\,000\ \text{bit/s}}{8}
=12\,500\,000\ \text{byte/s}
=12{,}5\ \mathrm{MB/s}
\]

Đổi ra đơn vị nhị phân:

\[
\frac{12\,500\,000}{1\,048\,576}
\approx 11{,}92\ \mathrm{MiB/s}
\]

Đó là **tốc độ dữ liệu lý thuyết theo con số danh nghĩa**. Tốc độ hữu ích của ứng dụng có thể thấp hơn do phần đầu giao thức, độ trễ, truyền lại, giới hạn máy chủ, Wi-Fi, lưu trữ và chia sẻ đường truyền. Không nên mặc định một gói Internet “100 Mbps” sẽ tải tệp ở mức 100 MB/s.

### Ước lượng thời gian tải tệp

Giả sử cần tải tệp **500 MB** trên kết nối đạt **100 Mb/s** lý tưởng, không tính overhead:

\[
T=\frac{500\ \mathrm{MB}\times8\ \mathrm{Mb/MB}}{100\ \mathrm{Mb/s}}
=40\ \mathrm{s}
\]

Nếu tệp là **500 MiB**, số bit là `500 × 1.048.576 × 8`, nên thời gian lý tưởng trên đường 100 Mb/s khoảng **41,94 giây**, không phải đúng 40 giây.

**Nguyên tắc:** muốn ước lượng đúng, đổi dung lượng và tốc độ về **cùng hệ đơn vị**, ví dụ bit và bit/giây, rồi mới chia.

## 10. Dung lượng của ảnh, âm thanh và video được tính từ đâu?

Số bit thường suy ra từ **số phần tử thông tin** và **số bit trên mỗi phần tử**. Nhưng cần phân biệt dữ liệu **thô (raw)** với tệp có header, cấu trúc, metadata và thuật toán nén.

### 10.1. Ảnh raster

Một ảnh raster gồm các **pixel**. Ví dụ, mô hình màu RGB dùng ba kênh đỏ, xanh lá, xanh dương. Nếu mỗi kênh lưu bằng 8 bit thì mỗi pixel có:

\[
8+8+8=24\ \text{bit}=3\ \text{byte}
\]

Mỗi kênh có 256 mức nên số bộ ba RGB khả dĩ là:

\[
256^3=2^{24}=16\,777\,216
\]

Đây là số **tổ hợp giá trị kênh**, không phải số màu nhất thiết phân biệt được bằng mắt người trong mọi điều kiện hiển thị.

Với ảnh **1920 × 1080 pixel**, RGB 8 bit/kênh, dữ liệu pixel thô là:

\[
1920\times1080\times3
=6\,220\,800\ \mathrm{B}
\]

Tương đương khoảng **6,22 MB** hoặc **5,93 MiB**. Tệp PNG, JPEG hoặc định dạng khác có thể lớn hoặc nhỏ hơn tùy cách nén, nội dung ảnh, metadata và quy tắc lưu trữ. Riêng ảnh JPEG thường dùng biến đổi và nén mất mát, nên không thể tính kích thước tệp chỉ từ số pixel.

Nếu thêm kênh alpha 8 bit, mỗi pixel có thể cần **32 bit (4 byte)** trong biểu diễn RGBA 8 bit/kênh trước khi nén. Một số định dạng còn có 10, 12, 16 bit/kênh hoặc sử dụng số dấu phẩy động.

### 10.2. Âm thanh PCM không nén

Với âm thanh PCM, kích thước dữ liệu cơ bản phụ thuộc:

\[
\text{byte}
=\frac{\text{mẫu/giây}\times\text{bit/mẫu}\times\text{số kênh}\times\text{số giây}}{8}
\]

Ví dụ, 1 phút âm thanh **44.100 mẫu/giây**, **16 bit/mẫu**, **2 kênh stereo**:

\[
\frac{44\,100\times16\times2\times60}{8}
=10\,584\,000\ \mathrm{B}
\]

Tức **10,584 MB** hoặc xấp xỉ **10,09 MiB** dữ liệu mẫu thô. Một tệp WAV có thể chứa thêm header và metadata; định dạng nén như MP3/AAC có cách tính dung lượng khác.

### 10.3. Video

Một chuỗi video thô có thể xem như nhiều khung ảnh liên tiếp. Nếu dùng 30 khung/giây với các khung RGB 1920 × 1080, 24 bit/pixel, kích thước lý thuyết mỗi giây là:

\[
6\,220\,800\times30
=186\,624\,000\ \mathrm{B/s}
\]

Tức khoảng **186,6 MB mỗi giây**, chưa kể âm thanh và metadata. Video thực tế thường sử dụng cách biểu diễn màu khác RGB trực tiếp, nén trong từng khung và giữa các khung, nên bitrate đầu ra có thể nhỏ hơn nhiều. Thông số bitrate và codec thường hữu ích hơn công thức ảnh thô khi ước lượng kích thước video đã nén.

## 11. Số trạng thái và dung lượng tệp không phải cùng một đại lượng

Giả sử có **1.000.000 bài học**, mỗi bài cần lưu một trong **5 trạng thái**:

- Theo lý thuyết cần `ceil(log2 5) = 3 bit` cho một trạng thái.
- Nếu đóng gói sát các bit, tổng số là `3 × 1.000.000 = 3.000.000 bit`.
- Dữ liệu trạng thái thuần túy khi đó cần `3.000.000 / 8 = 375.000 byte` = **375 kB**, khoảng **366,21 KiB**.
- Nếu dùng mỗi trạng thái một byte, cần **1.000.000 byte = 1 MB**, bỏ qua chi phí khác.
- Nếu lưu mỗi trạng thái bằng chuỗi như `"IN_PROGRESS"`, kích thước còn tùy mã hóa, độ dài, dấu phân cách, chỉ mục và cấu trúc dữ liệu.

**Số bit tối thiểu để phân biệt trạng thái** là một **cận dưới thông tin**; nó không tự động bằng dung lượng mà một tệp, bảng cơ sở dữ liệu hoặc đối tượng trong bộ nhớ sử dụng.

Đặc biệt:

1. **Căn chỉnh (alignment) và đệm (padding):** hệ thống có thể bố trí dữ liệu trên ranh giới byte hoặc từ máy, thêm khoảng trống để truy cập thuận tiện.
2. **Metadata:** tệp cần header; bản ghi có thể có khóa, độ dài, phiên bản, loại giá trị, checksum và thông tin khác.
3. **Chỉ mục và cấu trúc quản lý:** cơ sở dữ liệu thêm các trang, chỉ mục, nhật ký và thông tin quản trị.
4. **Nén:** khai thác mẫu lặp và phân bố dữ liệu để dùng ít byte hơn, đổi lại cần công sức tính toán và ràng buộc giải mã.
5. **Độ tin cậy:** có thể thêm bit kiểm tra lỗi, bản sao, mã sửa lỗi hoặc dữ liệu dự phòng.

Một biểu diễn gọn nhất về số bit không luôn là **phương án tốt nhất**. Chẳng hạn, mã hóa 3 bit/trạng thái tiết kiệm dung lượng nhưng khiến việc cập nhật riêng từng trạng thái, xử lý truy cập đồng thời hay truy vấn chỉ mục phức tạp hơn so với dùng một byte hoặc một trường dữ liệu rõ ràng.

## 12. Đóng gói bit: thực hành với các cờ độc lập

Nếu có 8 thuộc tính Boolean độc lập, ta có thể gói chúng vào 1 byte, mỗi bit mang nghĩa một cờ.

Giả sử quy ước:

| Bit (từ thấp lên cao) | Mặt nạ nhị phân | Ý nghĩa |
| ---: | --- | --- |
| 0 | `00000001` | Đã xem |
| 1 | `00000010` | Đã thích |
| 2 | `00000100` | Đã đánh dấu |
| 3 | `00001000` | Đã tải về |

Các bit 4–7 để dự phòng. Mỗi cờ là một điều kiện độc lập; một bài có thể đồng thời “đã xem” và “đã đánh dấu”.

Trong Python:

~~~python
DA_XEM = 1 << 0
DA_THICH = 1 << 1
DA_DANH_DAU = 1 << 2
DA_TAI = 1 << 3

trang_thai = 0
trang_thai |= DA_XEM       # bật bit 0
trang_thai |= DA_DANH_DAU  # bật bit 2
print(format(trang_thai, "08b"))  # 00000101

co_danh_dau = (trang_thai & DA_DANH_DAU) != 0
print(co_danh_dau)  # True

trang_thai &= ~DA_XEM      # tắt bit 0
print(format(trang_thai, "08b"))  # 00000100
~~~

Trong đó:

- `1 << k`: dịch bit 1 sang trái `k` vị trí, tạo mặt nạ cho bit thứ `k`.
- `|` (OR): bật các bit xuất hiện trong mặt nạ.
- `&` (AND): kiểm tra bit có đang bật không.
- `~`: đảo bit theo quy tắc toán tử của ngôn ngữ; dùng với `&` để tắt cờ.

Python dùng số nguyên có độ chính xác tùy ý và `~` trên số nguyên theo ngữ nghĩa bit vô hạn có dấu; ví dụ trên chỉ tác động đến các bit được nhắm bằng phép AND. Trong trường dữ liệu có độ rộng cố định, cần xét rõ số bit hợp lệ và mặt nạ giới hạn tương ứng.

### Mã trạng thái và tập cờ là hai thiết kế khác nhau

- **Enum một lựa chọn:** chỉ có một trạng thái hợp lệ tại một thời điểm; với 5 trạng thái cần 3 bit về lý thuyết.
- **Tập cờ độc lập:** nhiều cờ có thể cùng bật; với 5 cờ độc lập có tới `2^5 = 32` tổ hợp và cần 5 bit để biểu diễn tất cả.

Không nên tự tiện dùng chung một cách mã hóa cho cả hai kiểu. Mã hóa không hợp lý có thể tạo tổ hợp mâu thuẫn hoặc khiến việc mở rộng dữ liệu khó khăn.

## 13. Thứ tự byte (endianness): vì sao phải biết định dạng?

Đối với dữ liệu nhiều byte, hai hệ thống có thể chọn thứ tự lưu byte khác nhau.

Giả sử số nguyên 16 bit có giá trị thập lục phân `0x1234`. Số này gồm hai byte `0x12` và `0x34`.

~~~text
Giá trị logic 16 bit: 0x1234

Địa chỉ thấp -----> Địa chỉ cao

Big-endian:         12  34
Little-endian:      34  12
~~~

- **Big-endian:** byte có trọng số cao hơn được lưu trước trong chuỗi byte theo thứ tự địa chỉ tăng.
- **Little-endian:** byte có trọng số thấp hơn được lưu trước.

**Giá trị toán học vẫn là 0x1234** nếu chương trình giải mã theo đúng quy tắc. Nếu một phía ghi little-endian nhưng phía khác đọc như big-endian, kết quả có thể bị sai.

Python cho phép chỉ rõ thứ tự byte khi chuyển đổi:

~~~python
gia_tri = 0x1234

print(gia_tri.to_bytes(2, byteorder="big").hex())     # 1234
print(gia_tri.to_bytes(2, byteorder="little").hex())  # 3412

du_lieu = bytes.fromhex("3412")
print(int.from_bytes(du_lieu, byteorder="little"))   # 4660
~~~

Ví dụ này nói về **thứ tự byte**, không nhất thiết quy định thứ tự truyền từng bit trên dây. Các định dạng mạng, tệp nhị phân và giao thức cần thống nhất cả **độ rộng, kiểu số, thứ tự byte, cách mã hóa và phiên bản**.

## 14. Không phải 2^n mẫu đều hợp lệ: dự phòng và phát hiện lỗi

Số `2^n` là số mẫu bit lý thuyết, nhưng **bộ mã** có thể cố ý chỉ sử dụng một phần để dành chỗ cho kiểm tra lỗi hoặc mở rộng.

Ví dụ, muốn truyền 7 bit dữ liệu và thêm **một bit chẵn lẻ (parity bit)**, ta có khối 8 bit nhưng chỉ mã hóa được `2^7 = 128` tổ hợp dữ liệu độc lập. Bit thứ tám được tính từ bảy bit kia để tổng số bit 1 trong khối theo quy ước là chẵn.

~~~text
Dữ liệu 7 bit:       1011001
Số bit 1:           4 (chẵn)
Bit parity chẵn:    0
Khối truyền 8 bit:  10110010
~~~

Nếu một bit đơn lẻ bị đảo khi truyền, quy tắc parity sẽ bị vi phạm và bên nhận có thể **phát hiện lỗi**. Nhưng nếu số bit bị đảo là chẵn, parity có thể không phát hiện được. Nó cũng không tự chỉ ra bit nào bị sai, nên không mặc nhiên sửa được lỗi.

Những cơ chế như checksum, CRC và mã sửa lỗi dùng thêm quy tắc và dữ liệu dư để đạt các mức phát hiện hoặc sửa lỗi khác nhau. Ta phải phân biệt:

1. **Tổng số mẫu bit vật lý có thể xuất hiện.**
2. **Số từ mã hợp lệ theo quy tắc.**
3. **Số thông điệp hoặc giá trị mà hệ thống muốn phân biệt.**

Với trạng thái nghiệp vụ, các mẫu chưa dùng cũng nên được xử lý rõ ràng: từ chối, báo lỗi định dạng hoặc dành cho tương lai. Không nên tự diễn giải chúng thành trạng thái bất kỳ.

## 15. Số mẫu có thể biểu diễn khác với lượng thông tin thực tế

Công thức `2^n` đếm các chuỗi bit **có thể** tạo ra. Nó không nói các chuỗi đó xuất hiện với xác suất bằng nhau.

Nếu một nguồn phát sinh đúng 8 kết quả **có xác suất bằng nhau**, 3 bit là lượng mã cố định tối thiểu và cũng tương ứng **3 bit thông tin** mỗi kết quả theo mô hình lý tưởng.

Nhưng nếu một nguồn chủ yếu tạo ra một giá trị, còn các giá trị khác rất hiếm, **phân bố xác suất** ảnh hưởng đến khả năng nén trung bình. Các mã có độ dài thay đổi có thể dùng mã ngắn cho kết quả phổ biến và mã dài cho kết quả hiếm, với điều kiện phía nhận giải mã được duy nhất. Không thể mặc định mọi nguồn có 256 trạng thái đều mang đúng 8 bit thông tin mới trong mỗi lần quan sát.

Trong lý thuyết thông tin, entropy Shannon của một biến ngẫu nhiên rời rạc là:

\[
H(X)=-\sum_i p_i\log_2 p_i
\]

Với `p_i` là xác suất xảy ra của trạng thái `i` và quy ước hạng tử bằng 0 khi `p_i = 0`. Entropy đo mức bất định trung bình, có đơn vị **bit**, và không vượt `log2 M` nếu nguồn chỉ có `M` trạng thái khả dĩ.

Ví dụ với 8 trạng thái có xác suất đều, `H = 3` bit. Nếu một trạng thái gần như luôn xuất hiện thì `H < 3` bit. Đây là nguyên tắc phía sau nhiều thuật toán nén không mất dữ liệu, mặc dù kích thước một tệp cụ thể còn phụ thuộc độ dài, cấu trúc và overhead của định dạng.

### Một nhầm lẫn liên quan đến an toàn thông tin

Một khóa bí mật dài 128 bit có không gian tối đa `2^128` mẫu. Nhưng nếu hệ thống sinh khóa bằng bộ sinh yếu và chỉ có thể tạo ra một tập con rất nhỏ hoặc phân bố dễ đoán, **độ khó đoán thực tế** không đạt 128 bit. Tương tự, một mật khẩu gồm tám ký tự không tự động có “64 bit entropy” chỉ vì mỗi ký tự được lưu thành một byte.

**Độ dài biểu diễn**, **số trạng thái hợp lệ** và **độ bất định của giá trị được sinh ra** là ba câu hỏi khác nhau.

## 16. Biểu diễn dữ liệu ảnh hưởng thuật toán và cấu trúc dữ liệu như thế nào?

Trong học thuật toán, một phép toán số học thường được xem là đơn vị chi phí. Nhưng trong máy tính thật, cách biểu diễn có thể thay đổi cả **bộ nhớ** và **thời gian thực thi**.

### 16.1. Dung lượng tăng theo số phần tử

Nếu một phần tử dùng `s` byte và có `n` phần tử, phần dữ liệu thô cần khoảng:

\[
S_{\mathrm{raw}}=n\times s\ \text{byte}
\]

Nếu dùng một mảng các số nguyên 32 bit được đóng liên tiếp, một triệu phần tử cần khoảng:

\[
1\,000\,000\times4=4\,000\,000\ \mathrm{B}=4\ \mathrm{MB}
\]

Đây chỉ là **dung lượng dữ liệu các số**, chưa tính bộ chứa, tiêu đề, phân bổ và những thành phần khác. Một danh sách chứa các đối tượng số nguyên trong ngôn ngữ có runtime quản lý đối tượng có thể dùng nhiều bộ nhớ hơn đáng kể.

### 16.2. Chọn độ rộng cho dữ liệu

Nếu một bộ đếm chắc chắn chỉ nhận từ 0 đến 100, về mặt mã hóa không dấu cần ít nhất 7 bit vì `2^6 = 64 < 101 ≤ 128 = 2^7`. Nhưng lưu nó trong một byte thường thuận tiện.

Nếu bộ đếm có thể lên 1.000.000, cần ít nhất 20 bit không dấu vì `2^19 = 524.288`, `2^20 = 1.048.576`. Trong thực hành, người ta có thể chọn kiểu 32 bit để thao tác thuận tiện và có khoảng dự phòng.

Trước khi thu hẹp kiểu dữ liệu, phải xác định **miền giá trị tương lai**, phép tính trung gian, quy tắc tràn số và khả năng tương thích định dạng đã lưu.

### 16.3. Big-O và kích thước biểu diễn

Trong mô hình RAM thường dùng ở nhập môn thuật toán, một phép toán trên một **từ máy có độ rộng phù hợp** được coi là `O(1)`. Nếu thao tác với số nguyên cực lớn có hàng triệu bit, chi phí cộng, nhân và lưu trữ không còn độc lập với độ dài số; ta cần xét **độ phức tạp theo bit (bit complexity)**.

Tương tự, hai cấu trúc đều tìm kiếm `O(1)` trung bình theo số phần tử vẫn có thể khác nhau về bộ nhớ, tính cục bộ cache, số lần truy cập RAM và overhead đối tượng. Việc nắm được bit/byte giúp nối phân tích thuật toán với thực tế CPU, hệ điều hành và cơ sở dữ liệu.

### 16.4. Tối ưu hóa phải cân bằng

Đóng gói một triệu cờ vào một bitset có thể tiết kiệm bộ nhớ so với một triệu đối tượng Boolean. Tuy nhiên, một cơ sở dữ liệu cần lọc, lập chỉ mục và cập nhật các cờ từ nhiều giao dịch có thể hợp lý hơn khi dùng các trường dữ liệu rõ ràng.

Hãy ưu tiên:

1. **Tính đúng của mô hình dữ liệu.**
2. **Tính rõ ràng và khả năng bảo trì.**
3. **Đo chi phí thực tế** khi dung lượng hoặc hiệu năng trở thành vấn đề.
4. **Tối ưu biểu diễn** nếu lợi ích đo được bù được độ phức tạp bổ sung.

## 17. Một quy trình giải bài toán biểu diễn thông tin

Khi gặp yêu cầu “cần bao nhiêu bit/byte?”, hãy đi theo thứ tự:

**Bước 1 — Xác định thứ cần biểu diễn.** Đó là số nguyên, trạng thái loại trừ nhau, tập cờ độc lập, văn bản, pixel, mẫu âm thanh hay cả một bản ghi?

**Bước 2 — Đếm số khả năng hợp lệ.** Nếu có `M` trạng thái độc lập cần phân biệt, có thể dùng `ceil(log2 M)` để tìm cận dưới số bit cho mã cố định. Nếu đó là nhiều cờ độc lập, số tổ hợp có thể là tích số khả năng của từng cờ.

**Bước 3 — Quyết định quy tắc mã hóa.** Số có dấu hay không dấu? Bù hai hay định dạng khác? Văn bản UTF-8 hay định dạng khác? Có cần mã dự phòng và kiểm tra lỗi không?

**Bước 4 — Quy đổi sang byte và đơn vị dung lượng.** Chia cho 8 khi các bit được đóng gói; nếu hệ thống lưu theo byte riêng hoặc có căn chỉnh thì tính lại theo định dạng thực tế. Phân biệt `kB` với `KiB`.

**Bước 5 — Tính toàn bộ dữ liệu.** Nhân với số phần tử, số bản ghi, số pixel hoặc số mẫu theo thời gian. Bổ sung metadata, chỉ mục, overhead và nén nếu cần dự đoán dung lượng tệp thực tế.

**Bước 6 — Kiểm tra hệ thống sử dụng dữ liệu.** Việc đọc/ghi diễn ra trong RAM, thiết bị lưu trữ, mạng hay cơ sở dữ liệu? Khả năng tương thích, endian, giới hạn kiểu dữ liệu và truyền tải có thể ảnh hưởng kết quả.

Một phép tính đúng về số bit nhưng sai quy ước đơn vị hoặc sai giả định về cách dữ liệu được đóng gói sẽ đưa ra kết luận dung lượng sai.

## 18. Những ngộ nhận thường gặp

| Nhận định | Vấn đề | Cách hiểu đúng |
| --- | --- | --- |
| “8 bit lưu được số 256.” | Lẫn số lượng giá trị với giá trị lớn nhất | 8 bit không dấu có 256 giá trị, từ 0 đến 255 |
| “1 KB chắc chắn là 1.024 byte.” | Lẫn tiền tố thập phân và nhị phân | Dùng 1 kB = 1.000 B; 1 KiB = 1.024 B khi cần rõ ràng |
| “100 Mbps là 100 MB/s.” | Nhầm bit với byte | 100 Mb/s = 12,5 MB/s lý thuyết |
| “Một ký tự Unicode bằng một byte.” | Bỏ qua UTF-8 có độ dài biến đổi | Một điểm mã trong UTF-8 dùng 1–4 byte |
| “Một Boolean luôn chiếm đúng 1 bit RAM.” | Lẫn cận dưới thông tin với bố trí dữ liệu | Kích thước thực phụ thuộc kiểu và runtime |
| “Một ảnh 24 bit có 24 màu.” | Lẫn bit với số tổ hợp | 24 bit cho `2^24` tổ hợp |
| “Hai tệp hiển thị cùng chữ thì byte giống nhau.” | Có thể khác chuẩn hóa Unicode hoặc mã hóa | Phải xét các byte thực tế và quy tắc mã hóa |
| “Tệp 1 TB hiện 931 GiB nghĩa là mất 69 GB.” | Lấy chênh của hai đơn vị khác nhau | Quy đổi cả hai về cùng đơn vị trước |
| “2^n mẫu nghĩa là luôn có 2^n trạng thái sử dụng được.” | Có thể có mã không hợp lệ hoặc dự phòng | Cần xem quy tắc mã hóa, không chỉ độ dài |
| “Nén có thể luôn giảm mọi tệp.” | Không thể mã hóa mọi chuỗi cùng độ dài thành chuỗi ngắn hơn mà vẫn giải mã duy nhất | Mức nén phụ thuộc tính chất dữ liệu và định dạng |

## 19. Bài tập thực hành có lời giải

### Bài 1. Thiết kế mã cho 12 trạng thái

**Đề:** Một hệ thống có 12 trạng thái loại trừ nhau. Cần ít nhất bao nhiêu bit? Nếu dùng 4 bit, còn bao nhiêu mẫu chưa sử dụng?

**Giải:** `2^3 = 8 < 12 ≤ 16 = 2^4`. Cần **4 bit**. Tổng 16 mẫu, trong đó dùng 12 mẫu, còn **4 mẫu** chưa gán nghĩa.

### Bài 2. Số lớn nhất của 10 bit không dấu

**Đề:** Một số nguyên không dấu dùng đúng 10 bit. Giá trị lớn nhất là bao nhiêu? Có thể lưu số 1.024 không?

**Giải:** Giá trị lớn nhất là `2^10 − 1 = 1.023`. Không thể lưu `1.024` bằng 10 bit không dấu; cần ít nhất 11 bit.

### Bài 3. Tệp 2 MiB có bao nhiêu bit?

**Đề:** Đổi 2 MiB sang byte và bit.

**Giải:**

\[
2\ \mathrm{MiB}=2\times2^{20}=2\,097\,152\ \mathrm{B}
\]

\[
2\,097\,152\times8=16\,777\,216\ \mathrm{bit}
\]

Đáp án là **2.097.152 byte** và **16.777.216 bit**.

### Bài 4. Tại sao tốc độ tải khác con số ghi trên gói mạng?

**Đề:** Một đường truyền ghi 80 Mb/s. Tốc độ lý thuyết theo MB/s bằng bao nhiêu? Một tệp 100 MB sẽ cần ít nhất khoảng bao lâu nếu đạt toàn bộ tốc độ này?

**Giải:** `80 / 8 = 10 MB/s`. Trong mô hình lý tưởng, `100 / 10 = 10 giây`. Thực tế có overhead và các giới hạn khác, nên thời gian có thể lớn hơn.

### Bài 5. Tính dung lượng một bảng trạng thái

**Đề:** Có 2.000.000 tài khoản, mỗi tài khoản có một trạng thái trong 6 lựa chọn. Hãy tính dung lượng lý thuyết nếu đóng gói số bit tối thiểu và so sánh với cách dùng 1 byte/tài khoản.

**Giải:** 6 trạng thái cần `ceil(log2 6) = 3 bit`. Tổng `2.000.000 × 3 = 6.000.000 bit = 750.000 B = 750 kB`. Dùng một byte mỗi tài khoản cần `2.000.000 B = 2 MB`. Cách đóng gói giảm phần dữ liệu trạng thái thô xuống 37,5% so với một byte/trạng thái. Chưa tính metadata, chỉ mục và chi phí truy cập.

### Bài 6. Đếm byte của chuỗi tiếng Việt

**Đề:** Vì sao ký tự `A` chiếm 1 byte UTF-8 nhưng `á` dạng dựng sẵn chiếm 2 byte? Điều này có mâu thuẫn với định nghĩa byte không?

**Giải:** Không. Byte luôn là 8 bit, nhưng UTF-8 dùng **số byte khác nhau để mã hóa các điểm mã khác nhau**. `A` (U+0041) mã hóa thành `41`; `á` (U+00E1) thành `C3 A1`. Cần phân biệt đơn vị byte với quy tắc mã hóa văn bản.

### Bài 7. So sánh ảnh thô và tệp nén

**Đề:** Một ảnh 100 × 100 pixel có ba kênh RGB, mỗi kênh 8 bit. Phần dữ liệu pixel thô có bao nhiêu byte? Có kết luận chính xác tệp PNG sẽ lớn bao nhiêu không?

**Giải:** `100 × 100 × 3 = 30.000 B = 30 kB` pixel thô. **Không** thể suy ra chính xác kích thước PNG chỉ từ các thông số này: kích thước phụ thuộc nội dung, bộ lọc, mức nén và các thành phần định dạng khác.

### Bài 8. Phân biệt trạng thái với các cờ

**Đề:** Một đơn hàng có đúng một trong bốn trạng thái `NEW`, `PAID`, `SHIPPED`, `DONE`. Một bài học lại có bốn cờ độc lập `VIEWED`, `LIKED`, `SAVED`, `SHARED`. Cả hai cần bao nhiêu bit về mặt lý thuyết?

**Giải:** Đơn hàng có 4 lựa chọn loại trừ nhau nên chỉ cần **2 bit**. Bài học có `2^4 = 16` tổ hợp cờ nên cần **4 bit** để biểu diễn mọi tổ hợp.

### Bài 9. Khi nào 8 bit không còn đủ?

**Đề:** Hệ thống mã hóa 256 loại sự kiện bằng một byte và muốn thêm sự kiện thứ 257. Có thể gán mã byte mới mà vẫn phân biệt tất cả 257 loại không?

**Giải:** Không, nếu yêu cầu **một mã byte cố định cho từng loại** và tất cả 256 mã đã được sử dụng. Cần chuyển sang biểu diễn dài hơn, chẳng hạn 9 bit hoặc 2 byte; hoặc thiết kế định dạng có phần mở rộng/độ dài biến đổi. Nếu dùng mã thoát (*escape code*), phải sửa giao thức giải mã và cân nhắc tính tương thích.

### Bài 10. Suy luận về entropy

**Đề:** Một cảm biến luôn gửi trạng thái `0` trong mọi lần đo. Nó vẫn có thể lưu bằng một bit cho mỗi lần đo. Điều này có nghĩa mỗi lần đo mang 1 bit thông tin mới không?

**Giải:** Không. Nếu trạng thái luôn chắc chắn là 0, **entropy của nguồn là 0 bit** mỗi lần quan sát trong mô hình đó. Việc lưu 1 bit chỉ là lựa chọn định dạng, còn độ bất định của nguồn không tăng.

## 20. Tự kiểm tra trước khi đưa ra một con số dung lượng

Hãy trả lời lần lượt những câu hỏi sau trước khi kết luận một hệ thống “cần bao nhiêu bit”:

1. Có bao nhiêu **giá trị hợp lệ**? Các lựa chọn loại trừ nhau hay độc lập?
2. Tôi đang đếm **mẫu bit**, **giá trị số**, **ký tự**, **byte** hay **bản ghi**?
3. Dữ liệu có định dạng **cố định độ rộng**, **biến đổi độ dài** hay được **nén**?
4. Các mẫu bit chưa sử dụng có được dành cho lỗi hoặc mở rộng không?
5. Nếu là số, kiểu dữ liệu **có dấu hay không dấu**, giới hạn lớn nhất bao nhiêu?
6. Nếu là văn bản, dùng **mã hóa nào**? Đang nói đến byte, điểm mã hay ký tự hiển thị?
7. Nếu là dung lượng, tiền tố đang dùng là **thập phân** hay **nhị phân**?
8. Nếu là truyền tải, đơn vị là **bit/giây** hay **byte/giây**?
9. Tôi đã tính đến **header, padding, metadata, chỉ mục, dữ liệu dự phòng** chưa?
10. Kết quả có còn đúng khi đổi nền tảng, giao thức, runtime hoặc yêu cầu tăng số trạng thái không?

Bit và byte là những đơn vị rất nhỏ nhưng nối trực tiếp **logic, phép đếm tổ hợp, biểu diễn dữ liệu, thuật toán và vận hành máy tính**. Nguyên lý `n bit → 2^n mẫu` cho biết giới hạn mã hóa; hệ nhị phân và quy tắc kiểu dữ liệu cho biết **các mẫu ấy có nghĩa gì**; đơn vị dung lượng cho biết **cần bao nhiêu nơi lưu và bao nhiêu thời gian truyền**. Hiểu cả ba lớp câu hỏi giúp thiết kế dữ liệu chính xác, tránh lỗi chuyển đổi và đưa ra những ước lượng có cơ sở.
