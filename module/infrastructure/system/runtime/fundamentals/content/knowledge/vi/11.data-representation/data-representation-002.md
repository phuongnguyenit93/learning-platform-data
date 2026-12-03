# Số nguyên có dấu, không dấu và biểu diễn giá trị

## 1. Một dãy bit có thể mang những giá trị khác nhau

Máy tính lưu và xử lý thông tin dưới dạng bit. Tuy nhiên, **một dãy bit không tự nói lên nó là số nguyên dương, số nguyên âm hay một loại dữ liệu khác**. Ý nghĩa của nó phụ thuộc vào cách hệ thống diễn giải dãy bit, độ rộng được quy định và hợp đồng giữa các thành phần đang trao đổi dữ liệu.

Ví dụ, cùng một mẫu bit 8 bit:

~~~text
1111 0110
~~~

có thể được hiểu là:

- Số nguyên **không dấu** 246.
- Số nguyên **có dấu theo bù hai** -10.
- Một mặt nạ bit, mã trạng thái hoặc tám cờ độc lập.

Không có mâu thuẫn ở đây. Các bit giống nhau; cách diễn giải khác nhau.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là cơ chế và dịch vụ phục vụ việc thực thi của **chương trình và phần mềm nói chung**, độc lập với một ngôn ngữ lập trình cụ thể. Bài này giải thích cách biểu diễn số nguyên ở mức bit, cách xác định miền giá trị và những hệ quả khi chuyển đổi hoặc tính toán. Quy tắc cụ thể về kiểu số, tràn số và ép kiểu có thể khác giữa ngôn ngữ, runtime, bộ xử lý và định dạng dữ liệu.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt giá trị số nguyên với mẫu bit dùng để lưu giá trị đó.
2. Tính miền giá trị của số nguyên không dấu và số nguyên có dấu theo bù hai.
3. Giải thích cách biểu diễn số âm bằng bù hai.
4. Phân biệt mở rộng dấu, mở rộng bằng 0, thu hẹp độ rộng và chuyển đổi giá trị.
5. Nhận biết tràn số, phép dịch bit và ảnh hưởng của thứ tự byte khi trao đổi dữ liệu.

## 2. Độ rộng bit và mẫu bit

**Độ rộng** của một số nguyên là số bit được dành để biểu diễn nó trong một ngữ cảnh nhất định. Một số nguyên có độ rộng 8 bit có 8 vị trí bit; một số nguyên có độ rộng 16 bit có 16 vị trí bit.

Mỗi bit có hai trạng thái 0 hoặc 1. Với n bit, có tổng cộng:

\[
2^n
\]

mẫu bit khác nhau.

Ví dụ với 4 bit:

| Mẫu bit | Giá trị nhị phân khi đọc như số không dấu |
| --- | ---: |
| 0000 | 0 |
| 0001 | 1 |
| 0010 | 2 |
| 0111 | 7 |
| 1000 | 8 |
| 1111 | 15 |

Nếu đọc cùng 4 bit theo một cách biểu diễn số có dấu, các giá trị tương ứng có thể khác. Do đó, khi nói một vùng nhớ chứa “giá trị 15”, cần biết:

- Độ rộng logic là bao nhiêu bit?
- Mẫu bit cụ thể là gì?
- Đang dùng quy ước số không dấu hay có dấu?
- Có quy tắc nào về byte order, căn chỉnh hoặc định dạng trao đổi không?

### 2.1. Bit cao nhất không tự động là bit dấu

Trong biểu diễn số nguyên không dấu, mọi bit đều góp phần vào giá trị theo trọng số lũy thừa của 2. Trong biểu diễn bù hai, bit cao nhất có vai trò đặc biệt trong cách tính giá trị có dấu.

Không nên nhìn thấy bit đầu tiên bằng 1 rồi kết luận số đó âm. Kết luận chỉ đúng khi đã biết dữ liệu được diễn giải theo một quy ước có dấu phù hợp.

### 2.2. Độ rộng lưu trữ khác độ lớn toán học

Trong toán học, số nguyên có thể lớn hoặc nhỏ tùy ý. Trong phần cứng và nhiều định dạng dữ liệu, số nguyên được lưu bằng một số bit hữu hạn. Một biểu diễn cố định n bit chỉ có thể phân biệt \(2^n\) mẫu bit.

Một số runtime còn hỗ trợ **số nguyên độ chính xác tùy ý** (*arbitrary-precision integer* hoặc *bignum*). Khi đó, vùng lưu trữ có thể tăng theo độ lớn của giá trị thay vì giới hạn ở một độ rộng cố định. Dù vậy, khi ghi dữ liệu ra tệp, gửi qua mạng hoặc tương tác với giao diện nhị phân, hệ thống vẫn cần một định dạng có quy tắc về độ rộng và phạm vi.

## 3. Số nguyên không dấu

Với số nguyên không dấu n bit, mỗi bit đóng góp theo trọng số của một lũy thừa 2. Bit phải nhất có trọng số \(2^0\), bit kế tiếp \(2^1\), và bit trái nhất \(2^{n-1}\).

Giá trị của mẫu bit có thể viết:

\[
v = \sum_{i=0}^{n-1} b_i 2^i
\]

trong đó \(b_i\) là bit ở vị trí i, nhận giá trị 0 hoặc 1.

Vì tất cả bit đều không âm, miền biểu diễn là:

\[
0 \leq v \leq 2^n - 1
\]

### 3.1. Ví dụ số không dấu 8 bit

Xét mẫu:

~~~text
1111 0110
~~~

Giá trị không dấu:

\[
128 + 64 + 32 + 16 + 4 + 2 = 246
\]

Vì vậy, mẫu 8 bit này biểu diễn số 246 khi được diễn giải như số nguyên không dấu.

### 3.2. Miền giá trị theo độ rộng

| Độ rộng | Số mẫu bit | Miền số nguyên không dấu |
| ---: | ---: | ---: |
| 4 bit | 16 | 0 đến 15 |
| 8 bit | 256 | 0 đến 255 |
| 16 bit | 65.536 | 0 đến 65.535 |
| 32 bit | \(2^{32}\) | 0 đến 4.294.967.295 |
| 64 bit | \(2^{64}\) | 0 đến \(2^{64}-1\) |

Khi chọn độ rộng, phải xét giá trị lớn nhất có thể xuất hiện. Ví dụ, một trường 8 bit không dấu không thể lưu số 300 mà vẫn giữ nguyên giá trị; cần độ rộng lớn hơn hoặc một cách mã hóa nhiều byte.

## 4. Số nguyên có dấu: vì sao cần quy ước biểu diễn?

Số nguyên có dấu cần biểu diễn cả giá trị âm lẫn giá trị không âm. Với cùng n bit, hệ thống có thể dùng những quy ước khác nhau để ánh xạ mẫu bit thành số.

Một số quy ước từng được sử dụng hoặc có thể gặp trong các bối cảnh khác nhau:

- **Dấu và độ lớn (sign-magnitude):** một bit chỉ dấu, các bit còn lại biểu diễn độ lớn.
- **Bù một (one's complement):** số âm được tạo bằng cách đảo mọi bit của biểu diễn số dương tương ứng.
- **Bù hai (two's complement):** số âm được tạo bằng cách đảo bit rồi cộng 1 theo độ rộng cố định.

Trong hầu hết CPU và định dạng số nguyên có dấu hiện đại, **bù hai là quy ước phổ biến**. Bài học dùng bù hai làm mô hình chính, đồng thời giới thiệu các quy ước khác để tránh coi cách diễn giải bit là điều tự nhiên hoặc duy nhất.

### 4.1. Dấu và độ lớn

Với n bit, một bit dành cho dấu và n-1 bit còn lại biểu diễn độ lớn. Theo quy ước thường gặp, bit dấu 0 là dương hoặc không âm, bit dấu 1 là âm.

Với 8 bit:

~~~text
0000 0101  = +5
1000 0101  = -5
~~~

Biểu diễn này có hai mẫu cho số 0:

~~~text
0000 0000  = +0
1000 0000  = -0
~~~

Hai mẫu zero làm phức tạp phép so sánh và số học, vì vậy cách biểu diễn này không phải lựa chọn phổ biến cho số nguyên có dấu trong CPU hiện đại.

### 4.2. Bù một

Trong biểu diễn bù một, mẫu của số âm được tạo bằng cách đảo từng bit của mẫu số dương có cùng độ lớn.

Ví dụ 8 bit:

~~~text
 +5: 0000 0101
 -5: 1111 1010
~~~

Bù một cũng có hai mẫu zero:

~~~text
 +0: 0000 0000
 -0: 1111 1111
~~~

Đây là một lý do bù một ít phổ biến hơn bù hai trong các hệ thống số nguyên có dấu thông dụng.

## 5. Biểu diễn bù hai

Trong biểu diễn bù hai n bit, các bit có thể được diễn giải theo trọng số:

- Các bit từ vị trí 0 đến n-2 có trọng số dương \(2^i\).
- Bit cao nhất có trọng số âm \(-2^{n-1}\).

Do đó:

\[
v = -b_{n-1}2^{n-1} + \sum_{i=0}^{n-2} b_i2^i
\]

Biểu diễn bù hai có đúng một mẫu cho số 0 và tạo ra một miền giá trị hơi bất đối xứng: có thêm một giá trị âm so với số dương.

### 5.1. Miền giá trị của số nguyên bù hai

Với n bit:

\[
-2^{n-1} \leq v \leq 2^{n-1}-1
\]

Ví dụ:

| Độ rộng | Miền số nguyên có dấu theo bù hai |
| ---: | ---: |
| 4 bit | -8 đến 7 |
| 8 bit | -128 đến 127 |
| 16 bit | -32.768 đến 32.767 |
| 32 bit | -2.147.483.648 đến 2.147.483.647 |
| 64 bit | \(-2^{63}\) đến \(2^{63}-1\) |

Với 8 bit, có 256 mẫu bit. Một nửa biểu diễn giá trị từ 0 đến 127; nửa còn lại biểu diễn từ -128 đến -1.

### 5.2. Đọc một mẫu bit bù hai

Xét mẫu 8 bit:

~~~text
1111 0110
~~~

Bit cao nhất bằng 1, nên khi đọc theo bù hai, giá trị là:

\[
-128 + 64 + 32 + 16 + 4 + 2 = -10
\]

Vậy:

| Cách diễn giải | Giá trị |
| --- | ---: |
| Không dấu 8 bit | 246 |
| Có dấu bù hai 8 bit | -10 |

Mẫu bit không đổi. Chính quy ước có dấu hay không dấu làm thay đổi kết quả.

## 6. Tạo số âm bằng phép bù hai

Để tạo biểu diễn bù hai của một số âm, ta có thể:

1. Viết biểu diễn nhị phân của độ lớn trên đúng n bit.
2. Đảo tất cả bit (0 thành 1, 1 thành 0).
3. Cộng 1, giữ kết quả trong độ rộng n bit.

Ví dụ tạo -10 trên 8 bit:

~~~text
 +10: 0000 1010
Đảo: 1111 0101
+  1: 1111 0110
 -10: 1111 0110
~~~

Nếu cộng mẫu của +10 và -10 trong độ rộng 8 bit:

~~~text
  0000 1010
+ 1111 0110
------------
1 0000 0000
~~~

Bit thứ chín bị bỏ khỏi kết quả 8 bit, còn lại:

~~~text
0000 0000
~~~

Đó là mẫu biểu diễn 0.

### 6.1. Vì sao bù hai thuận tiện?

Bù hai cho phép phần cứng dùng cùng một mạch cộng nhị phân để xử lý cả phép cộng số có dấu và không dấu ở mức bit. Sự khác biệt chủ yếu nằm ở cách diễn giải kết quả và cách xác định điều kiện tràn.

Ngoài ra, bù hai chỉ có một biểu diễn zero, thuận tiện cho so sánh và các thao tác số học. Đây là lý do nó trở thành lựa chọn phổ biến trong máy tính hiện đại.

### 6.2. Giá trị âm nhỏ nhất có độ lớn không biểu diễn được dưới dạng dương cùng độ rộng

Với 8 bit bù hai, miền là -128 đến 127. Giá trị -128 tồn tại nhưng +128 không biểu diễn được trong cùng độ rộng.

Vì vậy, nếu lấy trị tuyệt đối của số âm nhỏ nhất, kết quả toán học nằm ngoài miền có thể biểu diễn. Cách xử lý khi đó phụ thuộc hợp đồng số học của hệ thống: có thể báo tràn, trả lỗi, giữ mẫu bit theo quy tắc wrap hoặc có hành vi khác được quy định.

## 7. Diễn giải giá trị từ mẫu bit: đừng nhầm số với kiểu dữ liệu

Một mẫu bit có thể được đọc theo nhiều cách. Ví dụ:

~~~text
Mẫu 8 bit: 1111 1111

Không dấu:       255
Bù hai có dấu:    -1
Mặt nạ bit:       tất cả 8 cờ đều bật
~~~

Khi đọc dữ liệu từ tệp, bộ nhớ dùng chung hoặc mạng, bên nhận phải biết **định dạng trường**. Nếu bên gửi ghi số 255 dưới dạng byte không dấu nhưng bên nhận diễn giải thành số bù hai có dấu, bên nhận sẽ đọc thành -1. Không có byte nào bị thay đổi; hai bên không thống nhất hợp đồng.

Một hợp đồng biểu diễn số nguyên cần xác định ít nhất:

- Độ rộng trường (8, 16, 32, 64 bit hay độ dài biến đổi).
- Có dấu hay không dấu, và nếu có dấu thì quy ước nào.
- Thứ tự byte đối với trường nhiều byte.
- Quy tắc mã hóa và phiên bản định dạng.
- Cách xử lý giá trị nằm ngoài miền, thiếu dữ liệu hoặc trường không hợp lệ.

## 8. Mở rộng độ rộng: sign extension và zero extension

Khi chuyển một mẫu bit sang độ rộng lớn hơn, cần chọn cách mở rộng phù hợp với ý nghĩa của giá trị.

- **Zero extension (mở rộng bằng 0):** thêm các bit 0 ở bên trái. Thường dùng để giữ nguyên giá trị không dấu.
- **Sign extension (mở rộng dấu):** lặp lại bit dấu ở bên trái. Thường dùng để giữ nguyên giá trị số nguyên bù hai có dấu.

### 8.1. Ví dụ với cùng mẫu 8 bit

Mẫu:

~~~text
1111 0110
~~~

Nếu diễn giải là số không dấu 246 và mở rộng lên 16 bit:

~~~text
0000 0000 1111 0110
~~~

Giá trị vẫn là 246.

Nếu diễn giải là số bù hai -10 và mở rộng lên 16 bit:

~~~text
1111 1111 1111 0110
~~~

Giá trị vẫn là -10.

| Cách mở rộng | Mẫu 16 bit | Diễn giải tương ứng |
| --- | --- | ---: |
| Zero extension | 0000 0000 1111 0110 | 246 không dấu |
| Sign extension | 1111 1111 1111 0110 | -10 bù hai |

Nếu dùng sai kiểu mở rộng, giá trị có thể thay đổi đáng kể. Do đó, phải biết dữ liệu đang được coi là có dấu hay không dấu trước khi mở rộng.

## 9. Thu hẹp độ rộng và chuyển đổi giữa có dấu/không dấu

Khi chuyển từ độ rộng lớn sang độ rộng nhỏ, một số bit cao có thể bị loại bỏ. Nếu giá trị không nằm trong miền của độ rộng mới, kết quả phụ thuộc quy tắc chuyển đổi của hệ thống.

Phải phân biệt hai ý:

- **Diễn giải lại mẫu bit:** giữ nguyên các bit nhưng đọc theo quy ước khác.
- **Chuyển đổi giá trị số:** cố gắng biểu diễn cùng giá trị toán học trong kiểu đích; nếu không thể, hệ thống áp dụng quy tắc đã định.

### 9.1. Cùng mẫu, đổi cách diễn giải

~~~text
Mẫu 8 bit: 1111 0110

Không dấu:       246
Bù hai có dấu:   -10
~~~

Đây là thay đổi cách diễn giải, không cần thay đổi các bit.

### 9.2. Thu hẹp có thể làm mất thông tin

Ví dụ lấy 16 bit:

~~~text
0000 0001 1111 0110
~~~

và chỉ giữ 8 bit thấp:

~~~text
1111 0110
~~~

Giá trị ban đầu là 502 nếu đọc không dấu 16 bit. Mẫu 8 bit sau là 246 nếu đọc không dấu, hoặc -10 nếu đọc bù hai. Không cách diễn giải nào giữ được giá trị 502.

Vì vậy, trước khi thu hẹp cần kiểm tra giá trị có nằm trong miền đích không, trừ khi hợp đồng định dạng chủ ý yêu cầu lấy các bit thấp.

### 9.3. Chuyển đổi số có dấu và không dấu

Một hệ thống có thể định nghĩa phép chuyển đổi theo nhiều cách: giữ mẫu bit, giữ giá trị toán học khi có thể, báo lỗi nếu ngoài miền hoặc áp dụng quy tắc riêng. Không thể khẳng định mọi ngôn ngữ và runtime đều xử lý giống nhau.

Khi thiết kế giao diện giữa các thành phần, hãy chỉ rõ:

- Kiểu nguồn và kiểu đích.
- Có kiểm tra miền trước chuyển đổi không.
- Giá trị âm có được phép chuyển sang không dấu không.
- Giá trị lớn hơn miền đích được báo lỗi, bão hòa hay cắt bit.

## 10. Tràn số nguyên

**Tràn số (overflow)** xảy ra khi kết quả toán học không thể biểu diễn trong miền giá trị của kiểu hoặc độ rộng đang sử dụng.

Với số nguyên không dấu n bit, cộng theo modulo \(2^n\) sẽ quay về 0 sau giá trị lớn nhất. Nhưng không phải mọi API hoặc ngôn ngữ đều tự động quy định mọi phép toán theo cách wrap này.

Với số nguyên có dấu bù hai, kết quả toán học cũng có thể nằm ngoài miền:

\[
-2^{n-1} \ldots 2^{n-1}-1
\]

Cách xử lý overflow có thể là:

- **Wraparound:** kết quả quay vòng theo độ rộng bit.
- **Trap/exception:** báo lỗi hoặc kích hoạt xử lý đặc biệt.
- **Checked arithmetic:** thao tác trả thêm trạng thái thành công/thất bại.
- **Saturating arithmetic:** kết quả bị chặn tại giá trị nhỏ nhất hoặc lớn nhất.
- **Quy tắc đặc thù của môi trường:** ví dụ một số thao tác ở mức ngôn ngữ không được phép dựa vào overflow có dấu.

### 10.1. Ví dụ tràn số không dấu 8 bit

Giá trị lớn nhất là 255. Nếu thực hiện phép cộng 255 + 1 theo modulo 256:

~~~text
  1111 1111   (255)
+ 0000 0001   (1)
------------
1 0000 0000
~~~

Giữ lại 8 bit thấp sẽ được 0000 0000, tức 0.

### 10.2. Ví dụ tràn số có dấu bù hai 8 bit

Giá trị lớn nhất là 127. Nếu cộng 127 + 1:

~~~text
  0111 1111   (127)
+ 0000 0001   (1)
------------
  1000 0000
~~~

Mẫu 1000 0000 được diễn giải là -128 theo bù hai. Kết quả toán học 128 nằm ngoài miền -128 đến 127, vì vậy đây là overflow có dấu nếu phép toán được yêu cầu giữ ngữ nghĩa số nguyên có dấu.

### 10.3. Carry và signed overflow không giống nhau

**Carry** thường mô tả bit nhớ vượt ra ngoài độ rộng ở phép cộng không dấu. **Signed overflow** mô tả kết quả có dấu nằm ngoài miền biểu diễn.

Hai khái niệm không đồng nhất:

- Cộng hai số không dấu có thể có carry nhưng không mang ý nghĩa overflow có dấu.
- Phép cộng hai số có dấu cùng dấu có thể overflow dù bit carry cuối không phản ánh điều đó theo cách trực tiếp.

Với phép cộng bù hai, một quy tắc nhận biết signed overflow là: hai toán hạng cùng dấu nhưng kết quả có dấu ngược lại. Đây là cách diễn giải trạng thái kết quả, không thay thế quy tắc cụ thể của mọi bộ lệnh.

### 10.4. Tràn số có thể gây lỗi logic

Ví dụ, một chương trình tính kích thước vùng nhớ bằng:

~~~text
byteCount = itemCount * bytesPerItem
allocate(byteCount)
~~~

Nếu phép nhân tràn và tạo ra một kích thước nhỏ hơn dự kiến, chương trình có thể cấp phát thiếu bộ nhớ rồi ghi vượt giới hạn. Do đó, phải kiểm tra miền giá trị trước các phép nhân/cộng dùng để tính kích thước, offset, số lượng phần tử hoặc thời gian.

## 11. Phép dịch bit và diễn giải số có dấu

Phép dịch bit dịch các bit sang trái hoặc sang phải một số vị trí. Chúng thường được dùng trong thao tác mặt nạ, mã hóa, giải mã và số học mức thấp.

### 11.1. Dịch trái

Dịch trái k bit thường đẩy các bit về phía trái và đưa 0 vào phía phải. Với độ rộng cố định, các bit vượt khỏi bên trái có thể bị loại bỏ theo quy tắc thao tác.

~~~text
8 bit:
0000 0101   (5)
dịch trái 1
0000 1010   (10)
~~~

Trong ví dụ này, kết quả bằng 5 nhân 2. Nhưng nếu các bit cao bị loại bỏ hoặc kết quả nằm ngoài miền số có dấu, không nên mặc định phép dịch trái luôn tương đương phép nhân toán học với lũy thừa 2.

### 11.2. Dịch phải logic và dịch phải số học

Hai dạng dịch phải thường gặp:

- **Logical right shift:** đưa 0 vào các bit trống bên trái.
- **Arithmetic right shift:** lặp bit dấu ở bên trái theo quy ước phổ biến cho số bù hai có dấu.

Ví dụ với mẫu 8 bit 1111 0110:

~~~text
Logical shift right 1:
0111 1011

Arithmetic shift right 1:
1111 1011
~~~

Nếu đọc ban đầu là -10 bù hai, phép dịch phải số học cho kết quả thường tương ứng -5 theo cách làm tròn về phía âm trong ví dụ này. Logical shift lại tạo mẫu khác, được đọc là 123 không dấu hoặc 123 bù hai dương.

Quy tắc dịch phải số học và cách xử lý số lần dịch không hợp lệ có thể khác theo bộ lệnh, runtime hoặc ngôn ngữ. Cần kiểm tra hợp đồng của môi trường cụ thể.

### 11.3. Dịch bit không thay thế kiểm tra phạm vi

Dịch trái có thể làm mất bit cao. Dịch phải có thể loại bỏ thông tin ở phía thấp. Nếu dữ liệu mang ý nghĩa số học, phải kiểm tra miền và cách làm tròn. Nếu dữ liệu là bit field, cần hiểu vị trí và ý nghĩa của từng bit.

## 12. Thứ tự byte (endianness) và lưu trữ nhiều byte

Độ rộng số nguyên lớn hơn 8 bit thường chiếm nhiều byte. **Endianness** mô tả thứ tự các byte của một giá trị nhiều byte được sắp xếp trong bộ nhớ hoặc định dạng dữ liệu.

Hai quy ước phổ biến:

- **Little-endian:** byte ít quan trọng nhất được đặt trước ở địa chỉ thấp hơn.
- **Big-endian:** byte quan trọng nhất được đặt trước ở địa chỉ thấp hơn.

Ví dụ giá trị 16 bit 0x012C:

| Quy ước | Thứ tự byte trong bộ nhớ/luồng |
| --- | --- |
| Little-endian | 2C 01 |
| Big-endian | 01 2C |

Endianness **không quyết định số có dấu hay không dấu**. Nó chỉ quy định thứ tự byte; sau khi ghép byte thành mẫu bit, bên nhận vẫn cần biết độ rộng và quy tắc diễn giải.

Một giao thức mạng hoặc định dạng tệp thường quy định byte order cụ thể để các máy khác nhau trao đổi dữ liệu nhất quán. Không nên ghi trực tiếp cấu trúc số nguyên trong bộ nhớ của máy này rồi giả định máy khác có cùng endianness, kích thước kiểu và cách căn chỉnh.

## 13. Biểu diễn số nguyên trong tệp và giao tiếp giữa các thành phần

Khi số nguyên đi qua ranh giới giữa tiến trình, thiết bị, tệp hoặc mạng, nó trở thành một phần của **hợp đồng dữ liệu**. Hai bên cần thống nhất:

| Thuộc tính | Câu hỏi |
| --- | --- |
| Độ rộng | Trường chiếm 1, 2, 4, 8 byte hay có độ dài biến đổi? |
| Signedness | Giá trị được đọc là có dấu hay không dấu? |
| Quy ước có dấu | Nếu có dấu, dùng bù hai hay quy tắc khác? |
| Byte order | Byte thấp trước hay byte cao trước? |
| Encoding | Dữ liệu nhị phân cố định, varint, văn bản thập phân hay định dạng khác? |
| Phạm vi | Giá trị hợp lệ nhỏ nhất/lớn nhất là bao nhiêu? |
| Phiên bản | Quy tắc có thay đổi giữa các phiên bản giao thức không? |
| Lỗi | Xử lý thế nào khi trường thiếu, sai độ dài hoặc ngoài miền? |

### 13.1. Số nguyên độ dài biến đổi

Một số định dạng dùng **varint** hoặc cách mã hóa độ dài biến đổi để tiết kiệm byte cho các giá trị nhỏ. Khi đó, độ dài trường không cố định và cách đọc không đơn giản là lấy 4 hoặc 8 byte.

Một số cách mã hóa dùng bit tiếp tục để báo còn byte kế tiếp; một số dùng phép biến đổi như ZigZag để ánh xạ số có dấu nhỏ, cả âm lẫn dương, sang số không dấu nhỏ trước khi mã hóa. Đây là quy tắc của định dạng, không phải bản chất của số nguyên có dấu.

Khi đọc varint, cần giới hạn số byte, kiểm tra tràn trong quá trình ghép và từ chối biểu diễn vượt quá độ rộng mà định dạng cho phép.

### 13.2. Giá trị văn bản và giá trị nhị phân

Số 246 có thể được truyền dưới dạng văn bản ký tự “246”, hoặc dưới dạng một byte 0xF6, hoặc dưới dạng hai byte theo một quy ước cụ thể. Các biểu diễn này không thể thay thế nhau nếu không có quy tắc giải mã.

Văn bản thập phân dễ đọc và ít phụ thuộc byte order, nhưng cần quy tắc encoding, dấu, dấu phân cách và giới hạn độ dài. Biểu diễn nhị phân gọn hơn trong nhiều trường hợp, nhưng cần xác định chính xác độ rộng, signedness và byte order.

## 14. Chọn biểu diễn phù hợp

Việc chọn kiểu số nguyên nên xuất phát từ miền giá trị và cách sử dụng:

| Nhu cầu | Lựa chọn thường phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| Bộ đếm không âm, số lượng phần tử | Số nguyên không dấu hoặc kiểu đếm có miền phù hợp | Giá trị tối đa, phép trừ, và cách xử lý khi giảm dưới 0. |
| Nhiệt độ có thể âm | Số nguyên có dấu hoặc dạng fixed-point có dấu | Đơn vị, độ phân giải, miền cực trị. |
| Mã bit/cờ trạng thái | Mặt nạ bit với độ rộng xác định | Ý nghĩa từng bit và quy tắc thao tác. |
| Giá trị tiền tệ theo đơn vị nhỏ nhất | Số nguyên có độ rộng đủ lớn | Giới hạn giao dịch, phép nhân, tổng lũy kế và overflow. |
| Kích thước hoặc offset | Kiểu có miền đủ rộng theo nền tảng | Tràn khi cộng/nhân, chuyển đổi giữa độ rộng. |
| Giao thức trao đổi | Trường có độ rộng và byte order quy định | Không phụ thuộc layout bộ nhớ của máy gửi. |
| Số nguyên vượt miền cố định | Bignum hoặc định dạng độ dài biến đổi | Chi phí bộ nhớ, hiệu năng và giới hạn đầu vào. |

Không nên chọn kiểu chỉ dựa trên việc “máy hiện tại có đủ bit”. Hãy xét giá trị lớn nhất có thể phát sinh, khả năng tăng trưởng theo thời gian, dữ liệu từ bên ngoài và yêu cầu tương thích lâu dài.

## 15. Các lỗi thường gặp khi xử lý số nguyên

1. **Đọc sai signedness:** cùng byte 0xFF nhưng bên gửi hiểu 255, bên nhận hiểu -1.
2. **Mở rộng sai:** zero extension một số âm làm thay đổi giá trị; sign extension một số không dấu có bit cao bằng 1 cũng làm sai giá trị.
3. **Thu hẹp không kiểm tra:** bỏ mất bit cao khiến giá trị thay đổi hoặc quay vòng.
4. **Nhầm carry với signed overflow:** kiểm tra sai cờ có thể bỏ sót kết quả vượt miền.
5. **Giả định phép toán luôn wrap:** một runtime có thể trap, kiểm tra lỗi hoặc có quy tắc khác.
6. **Lấy trị tuyệt đối giá trị nhỏ nhất:** kết quả dương có thể không biểu diễn được trong cùng độ rộng.
7. **Dịch bit quá số vị trí hợp lệ:** hành vi có thể không xác định, bị giới hạn hoặc theo quy tắc riêng của nền tảng.
8. **Nhầm endianness với signedness:** thứ tự byte và cách diễn giải dấu là hai vấn đề độc lập.
9. **Dùng kích thước kiểu nội bộ làm định dạng tệp:** độ rộng và layout có thể khác giữa nền tảng.
10. **Không kiểm tra dữ liệu ngoài:** giá trị rất lớn hoặc mã hóa độ dài bất thường có thể gây tràn, cấp phát quá mức hoặc lỗi xử lý.

## 16. Tự kiểm tra kiến thức

### Tình huống A: cùng mẫu bit

Mẫu 8 bit 1111 1111 có giá trị bao nhiêu?

**Gợi ý:** 255 nếu không dấu; -1 nếu diễn giải theo bù hai. Cần biết quy ước trước khi kết luận.

### Tình huống B: miền số có dấu

Một trường dùng số nguyên bù hai 8 bit. Giá trị lớn nhất và nhỏ nhất là bao nhiêu?

**Gợi ý:** -128 đến 127. Miền có một giá trị âm nhiều hơn giá trị dương.

### Tình huống C: mở rộng độ rộng

Mẫu 8 bit 1111 0110 được diễn giải là -10 bù hai. Khi mở rộng lên 16 bit để giữ nguyên giá trị, nên dùng cách nào?

**Gợi ý:** sign extension, tạo mẫu 1111 1111 1111 0110.

### Tình huống D: overflow

Với số nguyên có dấu bù hai 8 bit, phép tính 127 + 1 cho ra mẫu 1000 0000. Vì sao đây là overflow có dấu?

**Gợi ý:** kết quả toán học 128 nằm ngoài miền -128 đến 127. Mẫu bit kết quả được diễn giải thành -128.

### Tình huống E: byte order

Giá trị 16 bit 0x012C được lưu little-endian thành hai byte nào?

**Gợi ý:** 2C 01. Endianness quy định thứ tự byte, không quyết định signedness.

### Tình huống F: chuyển đổi

Một trường 16 bit không dấu chứa 502. Nếu chỉ giữ 8 bit thấp, mẫu kết quả là 1111 0110. Giá trị ban đầu còn được giữ không?

**Gợi ý:** không. 502 không biểu diễn được trong 8 bit. Mẫu sau là 246 nếu không dấu hoặc -10 nếu đọc bù hai.

## 17. Ghi nhớ cốt lõi

**Số nguyên có dấu và không dấu không phải hai tập bit khác nhau; chúng là những cách diễn giải khác nhau của mẫu bit theo một hợp đồng xác định.**

- Với n bit không dấu, miền giá trị là 0 đến \(2^n-1\).
- Với n bit bù hai có dấu, miền giá trị là \(-2^{n-1}\) đến \(2^{n-1}-1\).
- Bù hai tạo số âm bằng cách đảo bit rồi cộng 1 trong độ rộng cố định.
- Mở rộng dấu và mở rộng bằng 0 phục vụ hai cách diễn giải khác nhau.
- Thu hẹp, chuyển đổi và phép toán có thể làm mất thông tin hoặc tràn miền.
- Carry, signed overflow, dịch bit và endianness là những khái niệm cần phân biệt.
- Khi trao đổi dữ liệu, phải quy định độ rộng, signedness, byte order, encoding và phạm vi hợp lệ.

Hiểu đúng cách biểu diễn số nguyên giúp tránh lỗi ở phép tính, cấp phát bộ nhớ, giao tiếp nhị phân và xử lý dữ liệu. Đây là kiến thức nền tảng về **biểu diễn dữ liệu trong runtime của chương trình và phần mềm nói chung**, không phụ thuộc một ngôn ngữ lập trình cụ thể.
