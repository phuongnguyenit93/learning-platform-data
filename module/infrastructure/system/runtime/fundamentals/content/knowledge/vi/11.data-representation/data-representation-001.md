# Bit, byte, từ máy và độ rộng dữ liệu

## 1. Vì sao cần hiểu độ rộng dữ liệu?

Khi chương trình lưu một giá trị, truyền dữ liệu, tính toán hoặc truy cập bộ nhớ, hệ thống phải biểu diễn thông tin thành những đơn vị mà phần cứng và môi trường thực thi có thể xử lý. Các khái niệm **bit**, **byte**, **từ máy (machine word)** và **độ rộng dữ liệu (data width)** mô tả những đơn vị cơ bản đó.

Hiểu đúng độ rộng giúp giải thích vì sao một giá trị có thể chiếm nhiều byte, vì sao cùng một phép tính có thể cần nhiều bước trên những CPU khác nhau, vì sao dữ liệu bị tràn hoặc bị căn chỉnh trong bộ nhớ, và vì sao định dạng dữ liệu phải quy định thứ tự byte khi truyền giữa các hệ thống.

Bài thuộc chương **Biểu diễn dữ liệu** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime trong module này là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Những khái niệm được trình bày ở đây là nền tảng của CPU, bộ nhớ, định dạng dữ liệu và môi trường thực thi.

Sau bài này, người học có thể:

- Phân biệt bit, byte, octet và từ máy.
- Tính dung lượng và miền giá trị từ độ rộng bit.
- Phân biệt độ rộng thanh ghi, phép toán, địa chỉ và bus dữ liệu.
- Hiểu ảnh hưởng của signed/unsigned, overflow và alignment.
- Giải thích byte order (endianness) khi lưu hoặc truyền dữ liệu nhiều byte.
- Nhận diện những giả định về độ rộng có thể làm phần mềm lỗi khi chuyển nền tảng.

## 2. Bit: đơn vị thông tin nhị phân

**Bit** (binary digit) là đơn vị thông tin nhị phân, chỉ có hai trạng thái được ký hiệu là 0 và 1. Phần cứng số có thể biểu diễn hai trạng thái này bằng các mức điện áp, trạng thái mạch, từ hóa hoặc cơ chế vật lý khác. Số 0 và 1 là cách biểu diễn logic; không nên đồng nhất chúng với một mức điện áp cố định cho mọi thiết bị.

Một bit có thể biểu diễn hai khả năng. Với n bit độc lập, số tổ hợp có thể có là:

\[
2^n
\]

Ví dụ:

| Số bit | Số tổ hợp | Miền giá trị nếu xem là số nguyên không dấu |
| ---: | ---: | ---: |
| 1 | 2 | 0 đến 1 |
| 2 | 4 | 0 đến 3 |
| 4 | 16 | 0 đến 15 |
| 8 | 256 | 0 đến 255 |
| 16 | 65.536 | 0 đến 65.535 |

Bit cũng có thể biểu diễn cờ trạng thái, lựa chọn, thành phần của mã ký tự hoặc một phần của trường dữ liệu. Không phải mọi nhóm bit đều được hiểu là số nguyên; ý nghĩa phụ thuộc quy ước của định dạng hoặc chương trình.

### 2.1. Bit có vị trí và ý nghĩa

Trong một nhóm bit, vị trí thường có trọng số khác nhau nếu nhóm đó được diễn giải như số nhị phân. Với 8 bit:

~~~text
Bit:       1  0  1  1  0  0  1  0
Trọng số: 128 64 32 16  8  4  2  1
Giá trị:  128 + 32 + 16 + 2 = 178
~~~

Trong nhiều tài liệu, bit được đánh số từ 0 ở vị trí ít quan trọng nhất (least significant bit, LSB) đến bit có chỉ số lớn hơn. Đây là quy ước phổ biến, nhưng khi đọc một giao thức hoặc sơ đồ phần cứng vẫn phải kiểm tra cách đánh số cụ thể.

## 3. Byte và octet

**Byte** là đơn vị dữ liệu cơ bản được nhiều hệ thống dùng để tổ chức bộ nhớ và tệp. Trong máy tính hiện đại, một byte thông thường gồm **8 bit**. Thuật ngữ **octet** chỉ chính xác một nhóm 8 bit, hữu ích khi cần diễn đạt rõ độ rộng mà không phụ thuộc cách định nghĩa byte của một kiến trúc đặc biệt.

Trong phần lớn phần mềm phổ thông:

\[
1\ \text{byte} = 8\ \text{bits}
\]

Vì vậy:

- 1 byte có 256 mẫu bit khác nhau.
- 2 byte có 16 bit và 65.536 mẫu bit.
- 4 byte có 32 bit.
- 8 byte có 64 bit.

Byte thường là đơn vị địa chỉ hóa của bộ nhớ: mỗi địa chỉ trỏ đến một byte. Tuy nhiên, đây là đặc điểm phổ biến chứ không phải quy luật bắt buộc cho mọi kiến trúc phần cứng lịch sử hoặc chuyên dụng.

### 3.1. Đơn vị dung lượng và cách viết

Khi nói dung lượng lưu trữ, cần phân biệt bit với byte:

- **b** thường dùng cho bit, ví dụ Mb/s (megabit mỗi giây).
- **B** thường dùng cho byte, ví dụ MB (megabyte).
- 1 byte = 8 bit theo quy ước octet phổ biến.

Hai cách dùng tiền tố cũng cần phân biệt:

| Đơn vị | Giá trị |
| --- | ---: |
| 1 kB (kilobyte) | 1.000 byte |
| 1 KiB (kibibyte) | 1.024 byte |
| 1 MB (megabyte) | 1.000.000 byte |
| 1 MiB (mebibyte) | 1.048.576 byte |
| 1 GB (gigabyte) | 1.000.000.000 byte |
| 1 GiB (gibibyte) | 1.073.741.824 byte |

Trong một số ngữ cảnh, người ta dùng KB/MB theo lũy thừa 2 dù cách viết chuẩn của tiền tố SI là bội số 1.000. Khi đọc thông số bộ nhớ, tệp hoặc mạng, hãy xem đơn vị được dùng theo quy ước nào.

## 4. Từ máy (machine word)

**Từ máy (machine word)** là đơn vị dữ liệu có độ rộng tự nhiên hoặc quan trọng đối với kiến trúc xử lý. Nó thường liên quan đến độ rộng các thanh ghi tổng quát, đường xử lý số nguyên hoặc cách CPU thao tác với dữ liệu. Một số kiến trúc có từ máy 16, 32 hoặc 64 bit; các kiến trúc khác có khái niệm và độ rộng khác.

Từ máy không phải lúc nào cũng đồng nghĩa với:

- Kích thước của mọi thanh ghi CPU.
- Kích thước của mọi phép toán số học.
- Độ rộng địa chỉ ảo hoặc vật lý.
- Kích thước con trỏ trong mọi ABI.
- Độ rộng bus dữ liệu hoặc cache line.

Những thông số này có thể tương quan nhưng là các thuộc tính riêng. Ví dụ, một CPU có thanh ghi tổng quát 64 bit có thể hỗ trợ địa chỉ vật lý ít hơn 64 bit; một bus bộ nhớ có thể truyền dữ liệu theo khối rộng hơn hoặc hẹp hơn từ máy; một phép toán số học có thể hỗ trợ toán hạng 128 bit thông qua nhiều lệnh.

### 4.1. Vì sao từ máy quan trọng?

Độ rộng tự nhiên có thể ảnh hưởng:

- Số bit CPU có thể xử lý thuận tiện trong một số phép toán.
- Kích thước hoặc cách tổ chức một số thanh ghi.
- Chi phí xử lý số nguyên lớn hơn từ máy.
- Cách ABI truyền tham số, trả kết quả và bố trí dữ liệu.
- Cấu trúc dữ liệu và kích thước một số trường hệ thống.

Tuy nhiên, không thể chỉ biết CPU là “32-bit” hoặc “64-bit” rồi suy ra toàn bộ cách phần mềm sử dụng bộ nhớ. Cần xem thêm kiến trúc lệnh, ABI, OS và mô hình dữ liệu của nền tảng.

## 5. Độ rộng dữ liệu và miền giá trị

**Độ rộng dữ liệu** là số bit được dùng để biểu diễn một giá trị hoặc trường dữ liệu. Với n bit, có tổng cộng 2ⁿ mẫu bit. Miền giá trị cụ thể phụ thuộc cách diễn giải các mẫu ấy.

### 5.1. Số nguyên không dấu

Với n bit không dấu, mọi mẫu được diễn giải thành số từ 0 đến:

\[
2^n - 1
\]

Ví dụ:

| Độ rộng | Giá trị nhỏ nhất | Giá trị lớn nhất |
| ---: | ---: | ---: |
| 8 bit | 0 | 255 |
| 16 bit | 0 | 65.535 |
| 32 bit | 0 | 4.294.967.295 |
| 64 bit | 0 | 18.446.744.073.709.551.615 |

### 5.2. Số nguyên có dấu

Nhiều máy tính hiện đại biểu diễn số nguyên có dấu bằng **bù hai (two's complement)**. Với n bit, miền giá trị là:

\[
-2^{n-1}\ \text{đến}\ 2^{n-1}-1
\]

Ví dụ:

| Độ rộng | Giá trị nhỏ nhất | Giá trị lớn nhất |
| ---: | ---: | ---: |
| 8 bit | -128 | 127 |
| 16 bit | -32.768 | 32.767 |
| 32 bit | -2.147.483.648 | 2.147.483.647 |
| 64 bit | -9.223.372.036.854.775.808 | 9.223.372.036.854.775.807 |

Với cùng 8 bit, cách diễn giải không dấu cho giá trị từ 0 đến 255; cách diễn giải bù hai cho giá trị từ -128 đến 127. **Các bit không tự mang dấu**: ý nghĩa dấu đến từ quy ước diễn giải.

### 5.3. Mở rộng và thu hẹp độ rộng

Khi chuyển giá trị từ trường hẹp sang trường rộng, hệ thống cần quy tắc mở rộng:

- **Zero extension:** thêm các bit 0 ở phía có trọng số cao; thường dùng khi mở rộng số không dấu.
- **Sign extension:** lặp lại bit dấu ở phía có trọng số cao; thường dùng để giữ giá trị số có dấu theo bù hai.

Khi thu hẹp độ rộng, các bit cao có thể bị loại bỏ hoặc hệ thống có thể kiểm tra giá trị có nằm trong miền cho phép hay không. Kết quả phụ thuộc quy tắc của phép chuyển đổi và môi trường thực thi.

Ví dụ với 8 bit:

~~~text
0000 1010  (10 không dấu)
-> zero-extend thành 16 bit:
0000 0000 0000 1010

1111 0110  (-10 theo bù hai 8 bit)
-> sign-extend thành 16 bit:
1111 1111 1111 0110
~~~

## 6. Độ rộng thanh ghi, ALU và phép toán

CPU có nhiều loại thanh ghi phục vụ những mục đích khác nhau: thanh ghi tổng quát, thanh ghi địa chỉ, bộ đếm chương trình, thanh ghi trạng thái, thanh ghi vector và thanh ghi điều khiển. Chúng không nhất thiết có cùng độ rộng.

**ALU (Arithmetic Logic Unit)** hoặc các đơn vị thực thi tương đương thực hiện phép toán số học và logic. Độ rộng toán hạng mà đơn vị hỗ trợ có thể khác nhau theo loại lệnh. Một CPU có thể hỗ trợ phép cộng số nguyên 8, 16, 32 và 64 bit, đồng thời hỗ trợ vector rộng hơn thông qua đơn vị chuyên biệt.

Vì vậy, câu “CPU 64-bit” thường mô tả một đặc tính kiến trúc quan trọng, nhưng không có nghĩa mọi phép tính, mọi thanh ghi và mọi dữ liệu đều rộng 64 bit. Các phép toán lớn hơn độ rộng tự nhiên có thể được thực hiện qua nhiều lệnh hoặc các đơn vị chuyên dụng.

### Ví dụ: cộng hai số 64 bit trên bộ xử lý có đường xử lý 32 bit

Một hệ thống có thể biểu diễn số 64 bit bằng hai phần 32 bit. Khi cộng:

1. Cộng 32 bit thấp và lấy bit carry nếu có.
2. Cộng 32 bit cao.
3. Cộng thêm carry từ phần thấp.
4. Ghép hai phần thành kết quả 64 bit.

Đây là ví dụ khái niệm; CPU thực tế có thể có lệnh hỗ trợ số rộng, cặp thanh ghi hoặc cơ chế khác. Điều quan trọng là **độ rộng dữ liệu không nhất thiết bằng độ rộng một thao tác đơn lẻ**.

## 7. Độ rộng địa chỉ và kích thước con trỏ

Độ rộng địa chỉ cho biết số bit được dùng để biểu diễn địa chỉ trong một không gian địa chỉ. Nếu có n bit địa chỉ, về lý thuyết có thể biểu diễn 2ⁿ giá trị địa chỉ khác nhau. Nhưng không gian địa chỉ sử dụng được còn phụ thuộc kiến trúc, OS, phân vùng, chính sách và số bit thực sự được triển khai.

Phải phân biệt:

- **Độ rộng địa chỉ ảo:** số bit có ý nghĩa trong địa chỉ mà tiến trình sử dụng.
- **Độ rộng địa chỉ vật lý:** số bit mà hệ thống dùng để định vị vị trí trong bộ nhớ vật lý hoặc miền địa chỉ phần cứng.
- **Kích thước con trỏ:** số bit/byte mà ABI dùng để biểu diễn một con trỏ trong một mô hình cụ thể.
- **Độ rộng từ máy:** độ rộng tự nhiên của một số thao tác hoặc thanh ghi kiến trúc.

Các giá trị này thường liên quan nhưng không nhất thiết bằng nhau. Ví dụ, kiến trúc 64-bit có thể chỉ triển khai một số bit thấp hơn cho địa chỉ ảo/vật lý; một ABI có thể dùng con trỏ 64 bit dù không phải toàn bộ bit đều tham gia dịch địa chỉ.

### Mô hình dữ liệu và ABI

Một số hệ thống 64-bit dùng mô hình trong đó kiểu số nguyên cơ bản và con trỏ có độ rộng khác nhau. Vì vậy, không thể suy kích thước của mọi kiểu dữ liệu từ tên “64-bit”. ABI (Application Binary Interface) quy định nhiều chi tiết như kích thước kiểu, căn chỉnh, cách truyền tham số và bố trí cấu trúc để các thành phần nhị phân tương thích.

Khi phần mềm giao tiếp qua thư viện, plugin hoặc tệp nhị phân, việc hai thành phần cùng chạy trên CPU 64-bit chưa đủ để đảm bảo ABI tương thích. Chúng còn phải thống nhất quy ước gọi, bố trí dữ liệu, định dạng và các quy tắc khác.

## 8. Độ rộng bus và cache line

**Bus dữ liệu** là đường truyền dữ liệu giữa các thành phần. Độ rộng bus cho biết có bao nhiêu bit được truyền trong một đơn vị truyền theo cách mô tả của bus. Bus ngoài CPU, bus bộ nhớ và liên kết thiết bị có thể có độ rộng khác nhau.

**Cache line** là đơn vị dữ liệu mà hệ thống cache thường nạp, lưu hoặc quản lý cùng nhau. Kích thước cache line thường lớn hơn một byte hoặc một từ máy, nhưng giá trị cụ thể phụ thuộc CPU. Một lần truy cập một giá trị nhỏ có thể làm cả cache line được đưa vào cache.

| Thuộc tính | Mô tả | Không nên nhầm với |
| --- | --- | --- |
| Độ rộng từ máy | Đơn vị dữ liệu tự nhiên/quan trọng của kiến trúc. | Độ rộng bus. |
| Độ rộng thanh ghi | Số bit của một thanh ghi cụ thể. | Độ rộng của tất cả thanh ghi. |
| Độ rộng ALU/toán hạng | Kích thước dữ liệu mà phép toán hoặc đơn vị thực thi xử lý. | Kích thước dữ liệu ứng dụng luôn dùng. |
| Độ rộng bus | Số bit truyền trong một đơn vị truyền theo thiết kế bus. | Độ rộng địa chỉ hoặc con trỏ. |
| Cache line | Khối dữ liệu cache quản lý cùng nhau. | Một biến hoặc một từ máy. |

Những đặc tính này ảnh hưởng đến hiệu năng, nhưng không thể suy luận thông lượng bộ nhớ chỉ bằng phép nhân độ rộng bus với xung nhịp. Còn có tốc độ truyền, số kênh, giao thức, độ trễ, cache, controller và mức song song.

## 9. Căn chỉnh dữ liệu (alignment)

**Alignment** là yêu cầu hoặc quy ước đặt dữ liệu tại địa chỉ thỏa mãn một ranh giới nhất định. Ví dụ, một giá trị 4 byte có thể được yêu cầu bắt đầu tại địa chỉ chia hết cho 4; một giá trị 8 byte có thể cần địa chỉ chia hết cho 8 trên một số ABI/kiến trúc.

Căn chỉnh có thể giúp phần cứng truy cập hiệu quả hoặc cần thiết để một số lệnh hoạt động đúng. Quy tắc chính xác phụ thuộc CPU, ABI, kiểu dữ liệu và cấu hình. Có kiến trúc hỗ trợ truy cập không căn chỉnh nhưng có thể chậm hơn; có kiến trúc hoặc thao tác yêu cầu căn chỉnh và có thể gây fault nếu vi phạm.

### 9.1. Padding trong cấu trúc dữ liệu

Khi một cấu trúc chứa nhiều trường có alignment khác nhau, trình biên dịch hoặc cơ chế bố trí dữ liệu có thể chèn **padding** giữa các trường hoặc ở cuối để đáp ứng căn chỉnh.

Ví dụ khái niệm với byte và trường 32 bit:

~~~text
Không có padding (giả định):
offset 0: field A (1 byte)
offset 1: field B (4 byte)  <- bắt đầu tại địa chỉ chưa căn chỉnh

Có padding để field B căn chỉnh 4 byte:
offset 0: field A (1 byte)
offset 1-3: padding (3 byte)
offset 4: field B (4 byte)
~~~

Ví dụ giả định này cho thấy hai trường có tổng kích thước nội dung 5 byte nhưng cấu trúc có thể chiếm 8 byte. Bố trí thực tế phụ thuộc quy tắc alignment của ABI và cách đóng gói cấu trúc.

### 9.2. Alignment và hiệu năng

Truy cập không căn chỉnh có thể:

- Cần nhiều lần truy cập bộ nhớ hơn nếu dữ liệu nằm qua ranh giới word/cache line.
- Làm tăng độ trễ hoặc số lệnh phụ trợ.
- Không được hỗ trợ bởi một số lệnh/kiến trúc.
- Ảnh hưởng đến tính nguyên tử của thao tác đọc/ghi trong một số trường hợp.

Không nên tự ý giả định rằng đọc/ghi một giá trị nhiều byte luôn nguyên tử. Tính nguyên tử phụ thuộc kích thước, alignment, kiến trúc, OS và quy tắc đồng bộ.

## 10. Overflow: khi kết quả vượt miền biểu diễn

Với độ rộng cố định, số mẫu bit là hữu hạn. Khi kết quả toán học nằm ngoài miền giá trị biểu diễn được, xảy ra **overflow (tràn số)** hoặc một tình huống chuyển đổi ngoài miền. Cách xử lý phụ thuộc loại dữ liệu và mô hình thực thi.

Ví dụ số nguyên không dấu 8 bit:

\[
250 + 10 = 260
\]

Nhưng miền 8 bit không dấu chỉ từ 0 đến 255. Nếu phép toán dùng quy tắc modulo 256, kết quả lưu lại là:

\[
260 \bmod 256 = 4
\]

Đối với số nguyên có dấu, hành vi khi overflow phụ thuộc ngôn ngữ, runtime, kiểu phép toán và nền tảng. Có môi trường định nghĩa wraparound, có môi trường báo lỗi/trap, có môi trường xem một số trường hợp là hành vi không được đảm bảo. Không được suy ra một quy tắc chung từ phần cứng hoặc từ cách một ngôn ngữ cụ thể xử lý.

### 10.1. Vì sao overflow quan trọng với runtime?

Overflow có thể làm:

- Bộ đếm quay về giá trị nhỏ, gây sai logic giới hạn.
- Tính sai kích thước cấp phát bộ nhớ.
- Tính sai offset khi truy cập mảng hoặc tệp.
- Làm sai kiểm tra quyền, thời gian hoặc số lượng.
- Tạo điều kiện cho lỗi bảo mật khi kích thước đầu vào vượt dự kiến.

Ví dụ, nếu chương trình tính số byte cần cấp bằng phép nhân số phần tử với kích thước phần tử, kết quả có thể overflow trước khi allocator nhận yêu cầu. Khi đó, vùng nhớ cấp phát nhỏ hơn dữ liệu sẽ ghi vào.

### 10.2. Kiểm tra trước phép toán

Một cách tư duy an toàn là kiểm tra xem phép toán có nằm trong miền trước khi thực hiện:

~~~text
nếu số_phần_tử > giới_hạn / kích_thước_mỗi_phần_tử:
    báo lỗi kích thước vượt giới hạn
ngược lại:
    tổng_kích_thước = số_phần_tử * kích_thước_mỗi_phần_tử
~~~

Đây là mã giả minh họa, không phải cú pháp của một ngôn ngữ cụ thể. Trong triển khai thật, cần dùng kiểu phù hợp và xử lý cả trường hợp giá trị âm, chuyển kiểu, phép cộng offset và giới hạn của allocator.

## 11. Byte order (endianness)

Khi một giá trị nhiều byte được lưu trong bộ nhớ hoặc truyền qua một định dạng, cần quy định byte nào đứng trước. **Endianness** mô tả thứ tự byte của một giá trị nhiều byte.

Giả sử số 32 bit có dạng hex:

\[
0x12345678
\]

Nếu lưu thành bốn byte:

~~~text
Byte có trọng số cao -> thấp:
12 34 56 78
~~~

- **Big-endian:** byte có trọng số cao nhất được đặt ở địa chỉ thấp hơn.
- **Little-endian:** byte có trọng số thấp nhất được đặt ở địa chỉ thấp hơn.

| Địa chỉ tăng dần | Big-endian | Little-endian |
| --- | --- | --- |
| A | 12 | 78 |
| A + 1 | 34 | 56 |
| A + 2 | 56 | 34 |
| A + 3 | 78 | 12 |

Endianness chỉ thay đổi thứ tự byte khi biểu diễn giá trị nhiều byte; nó không thay đổi giá trị toán học của số khi được diễn giải đúng theo cùng quy ước.

### 11.1. Vì sao cần thống nhất byte order?

Khi hai hệ thống trao đổi dữ liệu, bên gửi và bên nhận phải thống nhất thứ tự byte. Nếu không, cùng bốn byte có thể bị diễn giải thành giá trị khác.

Ví dụ, dữ liệu byte 12 34 56 78:

- Diễn giải big-endian thành số 0x12345678.
- Diễn giải little-endian như một số 32 bit tại cùng thứ tự byte thành 0x78563412.

Các giao thức mạng thường quy định byte order riêng, phổ biến là network byte order theo big-endian đối với một số trường số nhiều byte. Không phải mọi định dạng tệp hoặc giao thức đều dùng cùng một thứ tự; cần đọc đặc tả.

### 11.2. Endianness không phải bit order

Thứ tự byte của một số nhiều byte khác với thứ tự bit bên trong một byte hoặc thứ tự bit được truyền trên đường dây. Một giao thức có thể quy định byte order và đồng thời quy định bit order riêng. Không nên dùng từ “big-endian” mà không xác định đang nói về byte, bit hay thứ tự trường trong giao thức.

## 12. Độ rộng dữ liệu trong bộ nhớ và định dạng

Một trường dữ liệu có thể được lưu dưới nhiều dạng:

- Một bit cờ được đóng gói trong byte hoặc word.
- Một số nguyên 16/32/64 bit.
- Một chuỗi byte có độ dài thay đổi.
- Một cấu trúc có trường, padding và alignment.
- Một giá trị dấu phẩy động theo định dạng xác định.
- Một con trỏ hoặc địa chỉ có độ rộng theo ABI.

Độ rộng lưu trữ không nhất thiết bằng độ rộng phép tính. Ví dụ, dữ liệu 8 bit có thể được mở rộng vào thanh ghi 32 bit trước khi tính; một số nguyên 64 bit có thể được xử lý bằng nhiều thao tác 32 bit; một trường 12 bit có thể được đóng gói vào hai byte để tiết kiệm dung lượng.

### 12.1. Đóng gói bit (bit packing)

Khi lưu nhiều giá trị nhỏ, có thể ghép chúng vào một byte hoặc word. Ví dụ, bốn cờ Boolean có thể được lưu trong bốn bit thấp của một byte. Cách này tiết kiệm bộ nhớ nhưng cần thao tác mask và shift để đọc/ghi từng cờ.

~~~text
Một byte:  b7 b6 b5 b4 b3 b2 b1 b0
           0  0  0  0  1  0  1  1

Ba cờ được lưu ở bit 0, 1, 2:
flag_0 = bit 0
flag_1 = bit 1
flag_2 = bit 2
~~~

Khi nhiều luồng cùng cập nhật các cờ trong một byte, cần đồng bộ phù hợp vì thao tác đọc-sửa-ghi có thể tác động lên các bit lân cận. Tiết kiệm bộ nhớ không tự đảm bảo an toàn đồng thời.

### 12.2. Padding và định dạng nhị phân

Không nên ghi trực tiếp một cấu trúc bộ nhớ tùy ý ra tệp hoặc mạng rồi giả định máy khác có cùng bố trí. ABI, alignment, padding, endianness và độ rộng con trỏ có thể khác nhau.

Định dạng nhị phân ổn định thường định nghĩa rõ:

- Kích thước mỗi trường theo bit/byte.
- Kiểu số và cách diễn giải dấu.
- Byte order.
- Offset trường và quy tắc padding.
- Phiên bản định dạng và cách xử lý trường chưa biết.
- Giới hạn độ dài và cách xác thực dữ liệu.

Đây là lý do một giao thức hoặc định dạng tệp nên mô tả biểu diễn dữ liệu độc lập với bố trí bộ nhớ nội bộ của một chương trình.

## 13. Ảnh hưởng đến runtime và tính tương thích

Độ rộng dữ liệu tác động đến nhiều hoạt động của chương trình:

| Hoạt động | Ảnh hưởng của độ rộng |
| --- | --- |
| **Tính toán** | Số bit của toán hạng, cách mở rộng, overflow và số thao tác cần thiết. |
| **Cấp phát bộ nhớ** | Kích thước phần tử, tổng dung lượng, padding và alignment. |
| **Truy cập địa chỉ** | Độ rộng con trỏ/địa chỉ, cách tính offset và giới hạn không gian địa chỉ. |
| **Liên kết nhị phân** | ABI, kích thước kiểu, cách truyền tham số và relocation. |
| **Lưu/đọc dữ liệu** | Byte order, kích thước trường và phiên bản định dạng. |
| **Giao tiếp mạng** | Đơn vị bit/byte, byte order và quy tắc đóng gói giao thức. |
| **Hiệu năng** | Số thao tác, alignment, cache line, băng thông và tính cục bộ dữ liệu. |

### Ví dụ: chuyển phần mềm từ môi trường 32-bit sang 64-bit

Khi chuyển sang môi trường có mô hình địa chỉ và ABI khác, có thể phát sinh:

- Con trỏ lớn hơn, làm tăng kích thước một số cấu trúc chứa nhiều con trỏ.
- Thay đổi padding/alignment, khiến bố trí cấu trúc khác.
- Tràn hoặc cắt cụt khi lưu địa chỉ vào trường số nguyên quá hẹp.
- Thay đổi ABI khiến thư viện nhị phân cũ không tương thích.
- Khác biệt trong cách biểu diễn số nguyên có độ rộng phụ thuộc nền tảng.

Không phải mọi dữ liệu đều tăng gấp đôi kích thước. Một trường 8 bit vẫn có thể là 8 bit; một định dạng tệp quy định số nguyên 32 bit vẫn giữ 32 bit dù chương trình chạy trên CPU 64-bit. Điều thay đổi là các kiểu và quy tắc phụ thuộc ABI/kiến trúc.

## 14. Những nhầm lẫn thường gặp

**“Một byte luôn là một từ máy.”** Không. Byte thường là 8 bit; từ máy có độ rộng phụ thuộc kiến trúc và thường lớn hơn.

**“CPU 64-bit nghĩa là mọi giá trị đều chiếm 8 byte.”** Không. Kích thước dữ liệu phụ thuộc kiểu, ABI, định dạng và mục đích. Một byte vẫn là một byte.

**“CPU 64-bit có nghĩa địa chỉ vật lý luôn rộng 64 bit.”** Không. Số bit địa chỉ vật lý được triển khai có thể ít hơn; không gian địa chỉ ảo và vật lý cũng khác nhau.

**“Độ rộng bus là độ rộng thanh ghi.”** Không. Bus, thanh ghi, ALU, từ máy và cache line là những thuộc tính riêng.

**“Cùng một chuỗi byte thì luôn có cùng giá trị số.”** Không. Cần biết độ rộng, signedness, endianness và cách diễn giải trường.

**“Overflow luôn wrap về 0.”** Không. Wraparound chỉ là một quy tắc trong một số mô hình; nơi khác có thể trap, báo lỗi hoặc không định nghĩa kết quả.

**“Dữ liệu được căn chỉnh thì thao tác luôn nguyên tử.”** Không. Alignment có thể là điều kiện cần cho một số thao tác nhưng không tự đảm bảo atomicity.

**“Có thể ghi trực tiếp cấu trúc trong bộ nhớ ra tệp để dùng trên mọi máy.”** Không. Padding, alignment, endianness, kích thước con trỏ và ABI có thể khác nhau.

## 15. Tình huống tự kiểm tra

**Tình huống A — Một byte có bao nhiêu trạng thái?** Với quy ước byte 8 bit, có bao nhiêu mẫu bit khác nhau? **256 mẫu**, từ 00000000 đến 11111111.

**Tình huống B — Số không dấu 12 bit.** Giá trị lớn nhất có thể biểu diễn là bao nhiêu? **2¹² − 1 = 4095.**

**Tình huống C — Số có dấu 8 bit theo bù hai.** Miền giá trị là bao nhiêu? **-128 đến 127.**

**Tình huống D — CPU 64-bit.** Có thể kết luận mọi địa chỉ vật lý đều có 64 bit có ý nghĩa không? **Không.** Độ rộng địa chỉ vật lý được triển khai là thuộc tính riêng của kiến trúc.

**Tình huống E — Cùng byte, khác endianness.** Bốn byte 01 02 03 04 được diễn giải như số 32 bit. Big-endian và little-endian cho kết quả hex nào? **Big-endian: 0x01020304; little-endian: 0x04030201.**

**Tình huống F — Cấu trúc có padding.** Một cấu trúc gồm trường 1 byte và trường 4 byte có thể chiếm 8 byte thay vì 5 không? **Có**, nếu trường thứ hai cần căn chỉnh 4 byte và ABI chèn 3 byte padding.

**Tình huống G — Tràn kích thước cấp phát.** Chương trình nhân số phần tử với kích thước phần tử nhưng không kiểm tra overflow. Nguy cơ là gì? **Tính ra dung lượng nhỏ hơn cần thiết**, sau đó ghi vượt vùng nhớ được cấp.

## 16. Ghi nhớ

**Bit** là đơn vị thông tin nhị phân; **byte** là đơn vị dữ liệu phổ biến, thường gồm 8 bit; **từ máy** là đơn vị có độ rộng tự nhiên hoặc quan trọng đối với kiến trúc. Độ rộng dữ liệu quyết định số mẫu bit và miền giá trị, nhưng cách diễn giải còn phụ thuộc signedness, định dạng và quy ước của hệ thống.

Khi phân tích một chương trình, hãy phân biệt độ rộng thanh ghi, ALU, địa chỉ, con trỏ, bus và cache line. Đồng thời kiểm tra overflow, alignment, padding và endianness khi dữ liệu được lưu hoặc trao đổi. Những quy tắc này là nền tảng của runtime và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
