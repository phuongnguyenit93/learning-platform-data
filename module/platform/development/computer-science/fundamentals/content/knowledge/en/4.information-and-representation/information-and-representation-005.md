# Biểu diễn số nguyên, số có dấu và giới hạn miền giá trị

Máy tính lưu và xử lý thông tin bằng các bit, mỗi bit chỉ nhận giá trị **0** hoặc **1**. Trong toán học, tập số nguyên kéo dài vô hạn theo cả hai phía; trong phần lớn kiểu số nguyên có kích thước cố định của máy tính, ta chỉ có một số lượng bit hữu hạn. Vì vậy, các câu hỏi “giá trị này có biểu diễn được không?”, “dãy bit này là số bao nhiêu?”, “phép cộng này có tràn không?” đều cần **biết số bit và quy ước diễn giải**.

Bài học thuộc chương **Thông tin và biểu diễn** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Đây là nền tảng cho việc thiết kế thuật toán, chọn kiểu dữ liệu, phân tích tính đúng đắn và hiểu những giới hạn xuất hiện khi chương trình giao tiếp với bộ nhớ, hệ điều hành, mạng và cơ sở dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chuyển đổi giữa số nguyên không âm ở hệ thập phân, nhị phân và thập lục phân; nhận ra vai trò của **độ rộng bit**.
2. Phân biệt **dãy bit**, **giá trị số học** và **kiểu diễn giải có dấu/không dấu**.
3. Tính đúng miền giá trị của số nguyên không dấu và số nguyên có dấu theo **bù hai** (*two's complement*) với `n` bit.
4. Mã hóa và giải mã số âm trong bù hai; giải thích vì sao dải số âm và dải số dương không đối xứng.
5. Nhận diện tràn số, cắt bit, mở rộng dấu và các trường hợp biểu diễn sai do chọn kiểu không phù hợp.
6. Vận dụng kiến thức vào kiểm tra đầu vào, phép tính, truyền dữ liệu qua mạng, lưu trữ và đọc dữ liệu từ các ngôn ngữ lập trình.

## 2. Ba lớp ý nghĩa: giá trị, mã bit và quy ước

Hãy xem dãy 8 bit:

```text
1111 1111
```

Nếu coi đó là **số nguyên không dấu 8 bit** (*unsigned 8-bit integer*), giá trị là `255`. Nếu coi đó là **số nguyên có dấu 8 bit theo bù hai** (*signed 8-bit integer, two's complement*), giá trị là `-1`. Nếu coi đó là **một byte chứa các cờ**, mỗi bit có thể mang một ý nghĩa bật/tắt mà không cần hiểu cả byte là một số nguyên.

**Không có dấu “âm” tự nhiên nằm sẵn trong chuỗi bit.** Giá trị mà con người đọc ra phụ thuộc vào quy ước và độ rộng:

| Nội dung lưu | Cách hiểu | Giá trị / ý nghĩa |
| --- | --- | --- |
| `1111 1111` | Không dấu, 8 bit | `255` |
| `1111 1111` | Có dấu bù hai, 8 bit | `-1` |
| `1111 1111` | Một phần của số không dấu, 16 bit `0000 0000 1111 1111` | `255` |
| `1111 1111` | Dữ liệu cờ | Tám cờ đều bật, nếu giao thức quy định như vậy |

Điểm cần ghi nhớ: **bit là cách mã hóa, còn giá trị là kết quả giải mã theo một hợp đồng**. Khi đọc tệp nhị phân, gói tin hoặc dữ liệu bộ nhớ, biết nội dung các bit mà không biết kiểu/độ rộng vẫn chưa đủ.

### 2.1. Byte và bit

- **Bit** là đơn vị nhị phân nhỏ nhất, có giá trị 0 hoặc 1.
- **Byte** trên các hệ thống phổ biến hiện nay gồm **8 bit**; trong bài, ta dùng quy ước này.
- **Độ rộng `n` bit** nghĩa là có đúng `n` vị trí nhị phân để mã hóa một giá trị, chẳng hạn 8, 16, 32 hoặc 64 bit.
- Một dãy `n` bit có tất cả `2^n` cấu hình khác nhau. Điều này giới hạn số giá trị phân biệt có thể mã hóa.

Với 3 bit, tập mã có tám phần tử: `000`, `001`, `010`, `011`, `100`, `101`, `110`, `111`. Nếu quy ước mã hóa không có sự trùng lặp, tối đa cũng chỉ có tám giá trị khác nhau, dù miền số nguyên trong toán học là vô hạn.

## 3. Hệ nhị phân và hệ thập lục phân

Trong hệ thập phân, các hàng mang trọng số `10^0`, `10^1`, `10^2`... Trong hệ nhị phân, các vị trí mang trọng số `2^0`, `2^1`, `2^2`... tính từ phải sang trái.

Ví dụ, dãy `1011 0101₂` (8 bit) có các bit 1 ở vị trí 7, 5, 4, 2 và 0:

```text
Vị trí bit:    7 6 5 4   3 2 1 0
Trọng số:    128 64 32 16  8 4 2 1
Bit:          1 0 1 1   0 1 0 1

Giá trị = 128 + 32 + 16 + 4 + 1 = 181
```

Đổi một số nguyên không âm sang nhị phân bằng cách chia liên tiếp cho 2, lấy các số dư từ dưới lên. Chẳng hạn:

```text
13 / 2 = 6 dư 1
 6 / 2 = 3 dư 0
 3 / 2 = 1 dư 1
 1 / 2 = 0 dư 1

13 (thập phân) = 1101 (nhị phân)
Ở độ rộng 8 bit: 0000 1101
```

**Số 0 ở đầu** không làm thay đổi giá trị của số không dấu, nhưng có thể xác định độ rộng của một kiểu dữ liệu: `1101` là một dãy **4 bit**, còn `0000 1101` là một dãy **8 bit**. Độ rộng này ảnh hưởng trực tiếp đến cách giải mã số có dấu.

### 3.1. Tại sao kỹ sư thường dùng hệ 16?

Một chữ số thập lục phân (*hexadecimal*) biểu diễn đúng **4 bit**. Các chữ số đi từ `0` đến `9` rồi `A` đến `F`, tương ứng giá trị 10–15.

| Nhị phân | Hex | Thập phân |
| --- | --- | --- |
| `0000` | `0` | 0 |
| `0101` | `5` | 5 |
| `1010` | `A` | 10 |
| `1111` | `F` | 15 |

Vì vậy `1111 1011₂ = FB₁₆ = 251₁₀` nếu đọc là số không dấu. Trong mã nguồn, các tiền tố thường thấy là `0b` cho nhị phân và `0x` cho hex, chẳng hạn `0b11111011` và `0xFB`. Hex chỉ là cách **viết gọn các bit**; nó không tự quyết định số đó có dấu hay không.

## 4. Biểu diễn số nguyên **không dấu** (unsigned)

Với `n` bit, cách hiểu không dấu là tổng trọng số của những vị trí bit bằng 1:

```text
Giá trị = b[0]×2^0 + b[1]×2^1 + ... + b[n-1]×2^(n-1)
Trong đó mỗi b[i] thuộc {0, 1}.
```

Giá trị nhỏ nhất đạt được khi tất cả bit bằng 0; giá trị lớn nhất khi tất cả bit bằng 1:

**Miền không dấu `n` bit: từ `0` đến `2^n - 1`, kể cả hai đầu.**

Ví dụ 8 bit:

```text
0000 0000 ->   0
0000 0001 ->   1
0111 1111 -> 127
1000 0000 -> 128
1111 1111 -> 255
```

Lưu ý rằng **bit ngoài cùng bên trái không phải bit dấu** của kiểu không dấu: `1000 0000` là 128, không phải số âm.

Nếu dùng 8 bit không dấu để lưu số lượng mặt hàng, mọi giá trị từ 0 đến 255 đều biểu diễn được. Giá trị 256 cần ít nhất 9 bit, do `256 = 2^8`. Không thể lưu chính xác 256 trong 8 bit chỉ bằng việc “cố ép” nó vào ô nhớ.

## 5. Tại sao số nguyên có dấu cần quy ước?

Với số nguyên, ta muốn biểu diễn cả số âm, số 0 và số dương. Một ý tưởng ban đầu là dành bit ngoài cùng bên trái để thể hiện dấu, còn lại là trị tuyệt đối. Đây là cách **dấu và độ lớn** (*sign–magnitude*), nhưng không phải cách phổ biến để biểu diễn số nguyên có dấu trong các CPU hiện đại.

Có ba cách thường được giới thiệu:

| Quy ước 8 bit | Ví dụ mã cho `+5` | Ví dụ mã cho `-5` | Đặc điểm quan trọng |
| --- | --- | --- | --- |
| **Dấu và độ lớn** (*sign–magnitude*) | `0000 0101` | `1000 0101` | Bit đầu chỉ dấu; tồn tại hai cách viết số 0. |
| **Bù một** (*one's complement*) | `0000 0101` | `1111 1010` | Số âm là đảo từng bit của số dương; vẫn có hai mã số 0. |
| **Bù hai** (*two's complement*) | `0000 0101` | `1111 1011` | Số âm được biểu diễn theo modulo `2^n`; có duy nhất một mã cho 0. |

Với 8 bit, dấu–độ lớn có `+0 = 0000 0000` và `-0 = 1000 0000`. Bù một có `+0 = 0000 0000` và `-0 = 1111 1111`. Vì “hai số 0” chiếm hai mã mà cho cùng một giá trị, miền có dấu của hai cách này không đối xứng với bù hai.

Phần còn lại của bài tập trung vào **bù hai**, quy ước phổ biến cho kiểu số nguyên có dấu kích thước cố định. Khi đọc một chuẩn tệp hay giao thức cụ thể, vẫn phải xem chính xác chuẩn đó sử dụng quy ước nào.

## 6. Bù hai: một dãy bit, hai cách diễn giải

Giả sử một dãy có **đúng `n` bit** và giá trị **không dấu** của dãy đó là `U`, với `0 ≤ U ≤ 2^n - 1`. Trong cách hiểu có dấu bù hai:

```text
Nếu U < 2^(n-1):
    S = U
Nếu U >= 2^(n-1):
    S = U - 2^n
```

`S` là giá trị số nguyên có dấu. Vì thế, với 8 bit:

- `0111 1111`: `U = 127`, nên `S = 127`.
- `1000 0000`: `U = 128`, nên `S = 128 - 256 = -128`.
- `1111 1011`: `U = 251`, nên `S = 251 - 256 = -5`.
- `1111 1111`: `U = 255`, nên `S = 255 - 256 = -1`.

Bit cao nhất của giá trị bù hai 8 bit cho biết giá trị **không âm** (bit 0) hay **âm** (bit 1), nhưng không nên hiểu quy tắc này tách rời khỏi **độ rộng và kiểu**.

Một cách giải thích tương đương: trong bù hai, bit cao nhất có trọng số **`-2^(n-1)`**, các bit còn lại giữ trọng số dương. Ví dụ:

```text
1111 1011 (bù hai, 8 bit)
= -128 + 64 + 32 + 16 + 8 + 0 + 2 + 1
= -5
```

Hai công thức giải mã cho kết quả như nhau. Công thức `S = U - 2^n` khi bit cao nhất là 1 thường tiện nhất để kiểm tra bằng phép tính thập phân.

### 6.1. Mã hóa một số âm bằng “đảo bit rồi cộng 1”

Để mã hóa `-5` trong bù hai 8 bit:

```text
 +5:  0000 0101
Đảo:  1111 1010
Cộng 1:
       1111 1011  -> -5
```

Tương tự, mã của `-13`:

```text
 +13: 0000 1101
Đảo:  1111 0010
+1:   1111 0011  -> -13 (8 bit)
```

Quy tắc này sử dụng các phép toán trong **đúng độ rộng 8 bit**. Khi phát sinh bit thứ 9 sau phép cộng, bit ngoài độ rộng bị loại bỏ. Cũng có thể mã hóa số âm `x` bằng cách tính `x mod 2^n` rồi viết kết quả không âm thành đúng `n` bit, miễn là `x` nằm trong miền có dấu cho phép.

### 6.2. Giải mã trực tiếp từ bù hai

Ví dụ `1010 1101` (8 bit):

1. Đọc không dấu: `U = 128 + 32 + 8 + 4 + 1 = 173`.
2. Bit cao nhất là 1, nên giá trị có dấu là `173 - 256 = -83`.

Nếu đã biết đó là mã bù hai của số âm, có thể đảo bit và cộng 1 để tìm **độ lớn**:

```text
Mã gốc:      1010 1101
Đảo bit:     0101 0010
Cộng 1:      0101 0011 = 83
Giá trị:     -83
```

Không nên lẫn phép **đọc mã bù hai** với phép “cộng dấu trừ vào trước một số nhị phân không dấu”. Bản thân mã đã mang quy ước tính giá trị.

## 7. Giới hạn miền giá trị theo độ rộng bit

Với `n` bit có đúng `2^n` mã bit. Ở bù hai, một nửa mã dành cho số âm và nửa còn lại dành cho số không âm:

**Miền có dấu bù hai `n` bit: từ `-2^(n-1)` đến `2^(n-1) - 1`, kể cả hai đầu.**

| Độ rộng | Miền không dấu | Miền có dấu bù hai |
| --- | --- | --- |
| 4 bit | `0 … 15` | `-8 … 7` |
| 8 bit | `0 … 255` | `-128 … 127` |
| 16 bit | `0 … 65.535` | `-32.768 … 32.767` |
| 32 bit | `0 … 4.294.967.295` | `-2.147.483.648 … 2.147.483.647` |
| 64 bit | `0 … 18.446.744.073.709.551.615` | `-9.223.372.036.854.775.808 … 9.223.372.036.854.775.807` |

Các dấu chấm trong bảng là **dấu phân nhóm hàng nghìn** theo cách viết số ở Việt Nam, không phải dấu thập phân.

### 7.1. Vì sao số âm nhỏ nhất có độ lớn lớn hơn số dương lớn nhất?

Đối với 8 bit, có 256 mã:

- 128 mã cho các số `-128` đến `-1`.
- 128 mã cho các số `0` đến `127`.

Số 0 chiếm một mã phía không âm, vì vậy phía dương chỉ còn 127 giá trị dương, còn phía âm có 128 giá trị âm. Đây là lý do `-128` biểu diễn được nhưng `+128` không biểu diễn được trong số nguyên có dấu 8 bit.

Điều này dẫn đến trường hợp biên quan trọng: **`abs(-128) = 128` không thể biểu diễn trong cùng kiểu có dấu 8 bit**. Tương tự, phép đổi dấu của `-2^(n-1)` không có kết quả hợp lệ trong chính miền có dấu `n` bit. Phải xét chính sách tràn hoặc chuyển sang kiểu rộng hơn trước khi lấy trị tuyệt đối.

### 7.2. Chọn độ rộng tối thiểu

Giả sử cần biểu diễn tất cả các số nguyên từ `-20` đến `+20`:

- 5 bit có dấu: `-16 … 15`, **không đủ**.
- 6 bit có dấu: `-32 … 31`, **đủ**.

Nếu chỉ cần lưu số không âm từ 0 đến 20, thì 5 bit không dấu (`0 … 31`) đã đủ. Tuy nhiên, trong một ngôn ngữ lập trình, không nhất thiết có sẵn kiểu 5 hoặc 6 bit; ta thường chọn kiểu thực tế đủ rộng (8, 16, 32 hoặc 64 bit) và kiểm tra giới hạn nghiệp vụ riêng.

### 7.3. Giới hạn biểu diễn khác giới hạn nghiệp vụ

Một biến `uint16` về lý thuyết chứa được `0 … 65.535`. Nhưng nếu số chỗ tối đa trong một lớp học theo nghiệp vụ chỉ là 500, chương trình vẫn phải kiểm tra `0 ≤ capacity ≤ 500`. Biểu diễn được **không đồng nghĩa với hợp lệ** trong bài toán.

Ngược lại, nếu nghiệp vụ cho phép `capacity = 300` mà biến được lưu bằng số không dấu 8 bit, dữ liệu sẽ vượt khả năng biểu diễn dù nghiệp vụ chấp nhận. Cần lựa chọn kiểu dựa trên **miền giá trị hiện tại, khả năng tăng trưởng và phép tính trung gian**.

## 8. Phép cộng trong số bit cố định và hiện tượng tràn

Trong toán học, `127 + 1 = 128`. Nhưng kiểu bù hai 8 bit có dấu chỉ biểu diễn được đến `127`. Nếu phép cộng được thực hiện bằng mạch cộng 8 bit và **chỉ giữ lại 8 bit thấp**, ta có:

```text
  0111 1111   (127)
+ 0000 0001   (1)
------------
  1000 0000   (mẫu bit 8 bit)

Giải mã có dấu: -128
Kết quả toán học: 128 (ngoài miền [-128, 127])
```

Đây là **tràn số nguyên có dấu** (*signed integer overflow*). Nếu hệ thống dùng quy tắc “giữ `n` bit thấp” (*wrapping*), kết quả có thể được giải mã thành `-128`. Tuy nhiên, **không phải mọi ngôn ngữ đều quy định hành vi tràn giống nhau**; không được tự động suy luận rằng một biểu thức tràn trong mọi chương trình sẽ trả về đúng giá trị đã cuốn vòng.

Tương tự ở kiểu không dấu 8 bit:

```text
  1111 1111   (255)
+ 0000 0001   (1)
------------
1 0000 0000   (phép cộng toán học ra 256)

Giữ 8 bit thấp -> 0000 0000 -> 0 (theo modulo 256)
```

### 8.1. Phép toán modulo `2^n`

Nếu cố ý dùng phép toán cuốn vòng với `n` bit, mã kết quả là:

```text
Mã kết quả = (giá trị toán học) mod 2^n
```

Ví dụ:

- Không dấu 8 bit: `250 + 10 = 260`, mã còn lại `260 mod 256 = 4`.
- Không dấu 8 bit: `0 - 1 = -1`, mã còn lại `(-1) mod 256 = 255`.
- Bù hai 8 bit: `100 + 60 = 160`, mã `160 mod 256 = 160 = 1010 0000₂`, giải mã thành `-96` nếu cuốn vòng.
- Bù hai 8 bit: `-128 + (-1) = -129`, mã thấp 8 bit tương ứng `127`, nếu cuốn vòng.

**Không được nhầm kết quả modulo với kết quả toán học chính xác.** Trong một số ứng dụng, modulo là hành vi mong muốn (ví dụ bộ đếm chu kỳ, thuật toán băm). Trong số dư tài khoản, số lượng hàng tồn hoặc giá trị bảo mật, sự cuốn vòng ngoài ý muốn có thể gây sai nghiêm trọng.

### 8.2. Tràn có dấu không giống bit nhớ ra ngoài cùng

Phép cộng không dấu có thể tạo **bit nhớ (*carry-out*)** vượt quá độ rộng. Phép cộng có dấu bù hai xét **kết quả có còn thuộc miền có dấu hay không**. Hai khái niệm không tương đương.

Với cộng hai số có dấu `n` bit:

- Nếu **hai số cùng dấu dương** nhưng kết quả `n` bit được diễn giải thành âm, đã xảy ra tràn có dấu.
- Nếu **hai số cùng dấu âm** nhưng kết quả được diễn giải thành không âm, đã xảy ra tràn có dấu.
- Nếu hai số **khác dấu**, tổng toán học nằm trong miền biểu diễn có dấu của cùng độ rộng, nên phép cộng không gây tràn có dấu.

Ví dụ `127 + 1` tràn dù mẫu cộng 8 bit không nhất thiết có carry-out; còn `-1 + 1 = 0` có thể phát sinh carry-out khi xét phép cộng bit nhưng không tràn có dấu.

### 8.3. Ba chính sách xử lý ngoài miền

| Chính sách | Ý tưởng | Ví dụ với `127 + 1` trên số có dấu 8 bit |
| --- | --- | --- |
| **Checked** (kiểm tra) | Báo lỗi hoặc cho biết phép tính vượt miền. | Thông báo tràn; không coi `-128` là tổng hợp lệ. |
| **Wrapping** (cuốn vòng) | Giữ đúng `n` bit thấp và giải mã theo kiểu đã chọn. | Kết quả bit `1000 0000`, đọc thành `-128`. |
| **Saturating** (bão hòa) | Kẹp kết quả vào biên gần nhất. | `127`. |

Chính sách **bão hòa** khác với việc “bỏ các bit thừa”; bão hòa có kiểm tra miền và chọn biên. Khi thiết kế hàm, phải nói rõ dùng chính sách nào. Quy tắc được chọn có thể là đặc tính của kiểu, thư viện hoặc chuẩn dữ liệu, không phải mặc định chung của mọi máy tính.

## 9. Mở rộng dấu, mở rộng bằng 0 và cắt bit

Khi chuyển một giá trị từ kiểu hẹp sang kiểu rộng hơn, mục tiêu thông thường là **giữ nguyên giá trị số học**. Điều đó đòi hỏi cách bổ sung bit phù hợp.

### 9.1. Mở rộng không dấu (*zero extension*)

Với số không dấu 8 bit `1111 1011`, mở rộng thành 16 bit bằng cách thêm 0 ở đầu:

```text
8 bit không dấu:   1111 1011          = 251
16 bit không dấu:  0000 0000 1111 1011 = 251
```

### 9.2. Mở rộng có dấu (*sign extension*)

Với số có dấu bù hai 8 bit `1111 1011 = -5`, phải thêm các bit **1** ở đầu để bảo toàn số âm:

```text
8 bit có dấu:      1111 1011           = -5
16 bit có dấu:     1111 1111 1111 1011 = -5
```

Nếu thêm 0 như trường hợp không dấu, ta được `0000 0000 1111 1011 = 251`, tức đã **đổi giá trị**. Khi mở rộng số có dấu bù hai, lặp lại bit cao nhất: nếu bit dấu là 0 thì thêm 0; nếu là 1 thì thêm 1.

### 9.3. Thu hẹp độ rộng (*truncation*)

Giữ 8 bit thấp của số không dấu 16 bit `0000 0001 0010 1100` (giá trị 300) sẽ tạo `0010 1100` (giá trị 44). Giá trị bị thay đổi vì `300` vượt miền 8 bit không dấu. Tương tự, chỉ giữ 8 bit thấp của một số có dấu rộng hơn có thể tạo số âm không liên quan đến giá trị ban đầu.

Trong các chương trình cần tính đúng đắn, **hãy kiểm tra miền trước khi ép sang kiểu hẹp**. Không thể suy ra việc ép kiểu luôn bảo toàn giá trị chỉ từ cú pháp của ngôn ngữ.

### 9.4. Thứ tự byte (*endianness*) là một vấn đề khác

Một số nguyên 16 bit gồm hai byte. Trong biểu diễn `-2` theo bù hai 16 bit, mẫu bit là `1111 1111 1111 1110`, tương ứng hex `0xFFFE`.

| Quy tắc sắp xếp byte | Các byte theo thứ tự truyền/lưu |
| --- | --- |
| **Big-endian** | `FF FE` |
| **Little-endian** | `FE FF` |

**Endianness mô tả thứ tự byte**, còn bù hai mô tả cách đọc các bit như số có dấu. Hai khái niệm độc lập: cùng một giá trị `-2` có thể được gửi theo hai thứ tự byte khác nhau nhưng vẫn giải mã thành `-2` nếu bên nhận dùng đúng cả hai quy ước.

Với gói tin hoặc tệp nhị phân, hợp đồng dữ liệu phải ghi **độ rộng, tính có dấu, byte order và giới hạn hợp lệ**. Thiếu bất kỳ yếu tố nào đều có thể khiến hai hệ thống hiểu khác nhau.

## 10. Mô hình thuật toán: mã hóa, giải mã, kiểm tra miền

Python có kiểu `int` độ chính xác tùy ý trong giới hạn bộ nhớ, nên phép toán số nguyên Python thông thường **không tự cuốn vòng theo độ rộng 8/16/32 bit**. Ta có thể dùng Python để mô phỏng các quy tắc biểu diễn cố định mà không dựa vào hành vi tràn của ngôn ngữ.

### 10.1. Hàm kiểm tra miền và mã hóa

```python
def check_width(bits: int) -> None:
    if isinstance(bits, bool) or not isinstance(bits, int) or bits < 1:
        raise ValueError("Độ rộng bits phải là số nguyên >= 1")


def unsigned_range(bits: int) -> tuple[int, int]:
    check_width(bits)
    return 0, (1 << bits) - 1


def signed_range(bits: int) -> tuple[int, int]:
    check_width(bits)
    return -(1 << (bits - 1)), (1 << (bits - 1)) - 1


def encode_unsigned(value: int, bits: int) -> int:
    low, high = unsigned_range(bits)
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("Giá trị phải là số nguyên")
    if not low <= value <= high:
        raise OverflowError("Giá trị vượt miền không dấu")
    return value


def encode_signed(value: int, bits: int) -> int:
    """Trả mẫu bit dưới dạng một số không âm từ 0 đến 2^bits - 1."""
    low, high = signed_range(bits)
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("Giá trị phải là số nguyên")
    if not low <= value <= high:
        raise OverflowError("Giá trị vượt miền có dấu")
    return value % (1 << bits)


def decode_signed(raw: int, bits: int) -> int:
    """Đọc mẫu bit không âm đúng độ rộng thành số có dấu bù hai."""
    encode_unsigned(raw, bits)  # Kiểm tra raw có nằm trong n bit.
    sign_threshold = 1 << (bits - 1)
    return raw if raw < sign_threshold else raw - (1 << bits)
```

Ví dụ:

```python
print(f"{encode_signed(-5, 8):08b}")    # 11111011
print(decode_signed(0b11111011, 8))    # -5
print(decode_signed(0x80, 8))          # -128
print(unsigned_range(8))              # (0, 255)
print(signed_range(8))                # (-128, 127)

assert encode_signed(-128, 8) == 0x80
assert encode_signed(127, 8) == 0x7F
assert decode_signed(0xFF, 8) == -1
assert decode_signed(0xFF, 16) == 255  # 0000 0000 1111 1111

try:
    encode_signed(128, 8)
except OverflowError:
    print("128 không nằm trong miền có dấu 8 bit")
```

Hàm `encode_signed` trả về **mã bit** dưới dạng số nguyên Python không âm. Điều này không có nghĩa số âm đã biến thành số dương: giá trị `251` chỉ đại diện cho chuỗi bit `1111 1011`, được đọc lại thành `-5` khi gọi `decode_signed` với `bits=8`.

### 10.2. Phân biệt phép cộng có kiểm tra và phép cộng cuốn vòng

```python
def add_signed_checked(a: int, b: int, bits: int) -> int:
    low, high = signed_range(bits)
    if any(isinstance(x, bool) or not isinstance(x, int) for x in (a, b)):
        raise TypeError("Các toán hạng phải là số nguyên")
    if not (low <= a <= high and low <= b <= high):
        raise OverflowError("Toán hạng ngoài miền")
    result = a + b
    if not low <= result <= high:
        raise OverflowError("Tổng vượt miền có dấu")
    return result


def add_signed_wrapping(a: int, b: int, bits: int) -> int:
    encode_signed(a, bits)
    encode_signed(b, bits)
    raw = (a + b) % (1 << bits)
    return decode_signed(raw, bits)


assert add_signed_checked(100, 20, 8) == 120
assert add_signed_wrapping(127, 1, 8) == -128
assert add_signed_wrapping(-128, -1, 8) == 127

try:
    add_signed_checked(127, 1, 8)
except OverflowError:
    print("Phép cộng có dấu 8 bit bị tràn")
```

Từ những ví dụ này, có thể kiểm chứng chính xác mối quan hệ giữa **giá trị toán học**, **miền biểu diễn** và **chính sách xử lý ngoài miền**. Các câu lệnh mô phỏng giúp ta hiểu hành vi; trong hệ thống thực tế phải đọc quy định của ngôn ngữ và kiểu dữ liệu sử dụng.

### 10.3. Chuyển giữa byte và số nguyên

Python có các API thể hiện rõ tính có dấu và thứ tự byte:

```python
payload = (-2).to_bytes(2, byteorder="big", signed=True)
assert payload.hex() == "fffe"

value = int.from_bytes(payload, byteorder="big", signed=True)
assert value == -2

unsigned_value = int.from_bytes(payload, byteorder="big", signed=False)
assert unsigned_value == 65534

little_endian_payload = (-2).to_bytes(2, byteorder="little", signed=True)
assert little_endian_payload.hex() == "feff"
```

Nếu cố mã hóa `128` thành một byte có dấu, `(128).to_bytes(1, "big", signed=True)` sẽ phát sinh `OverflowError` vì miền cho phép chỉ đến `127`. Việc yêu cầu kiểm tra miền ngay tại biên giao tiếp dữ liệu giúp phát hiện lỗi sớm.

## 11. Khi chuyển từ kiến thức bit sang ngôn ngữ lập trình

Một quy tắc ở mức máy không nhất thiết là quy tắc của mọi kiểu số nguyên trong mã nguồn. Những điểm cần phân biệt:

| Môi trường / kiểu | Điều cần lưu ý |
| --- | --- |
| **Python `int`** | Độ chính xác tùy ý; không tự động tràn 8, 32 hay 64 bit trong phép cộng thông thường. |
| **Java `int`** | Kiểu có dấu 32 bit; phép cộng `int` thông thường dùng kết quả cuốn vòng theo bù hai, trừ khi dùng API kiểm tra tràn như `Math.addExact`. |
| **C/C++ với số không dấu** | Phép toán không dấu có quy tắc modulo theo độ rộng kiểu. |
| **C/C++ với số có dấu** | Tràn số nguyên có dấu trong phép toán thông thường là **hành vi không được định nghĩa**; không được dựa vào kết quả cuốn vòng. |
| **JavaScript `Number`** | Dùng số dấu phẩy động nhị phân; chỉ biểu diễn chính xác mọi số nguyên trong khoảng từ `-(2^53 - 1)` đến `2^53 - 1`; với số lớn cần cân nhắc `BigInt`. |
| **Kiểu số nguyên trong cơ sở dữ liệu** | Miền giá trị, điều kiện chuyển đổi và lỗi ngoài miền phụ thuộc hệ quản trị, kiểu cột và cấu hình; cần kiểm tra tài liệu của hệ được dùng. |

Để thấy khác biệt, `255 + 1` có thể được tính thành **256** bởi một kiểu đủ rộng, **0** trong phép toán không dấu 8 bit có cuốn vòng, hoặc **bị từ chối** nếu sử dụng API kiểm tra tràn. Câu hỏi “phép cộng trả bao nhiêu?” vì thế không có đáp án chính xác nếu thiếu ngữ cảnh kiểu và quy định thực thi.

Một lưu ý khác là phép **dịch bit** và phép **chia số nguyên âm** có thể khác nhau tùy ngôn ngữ, kiểu và toán tử. Ví dụ Python dùng `-5 // 2 == -3` (làm tròn xuống), còn một số ngôn ngữ chọn làm tròn phép chia nguyên về 0 (cho `-2`). Không nên đồng nhất hai phép toán này hoặc suy luận máy móc từ cách bit được mã hóa.

## 12. Tình huống thực tế: giới hạn bộ đếm và dữ liệu trên mạng

### 12.1. Bộ đếm số lượng bị chọn sai kiểu

Một hệ thống ghi số thiết bị trong kho và dùng số không dấu 8 bit. Số lượng hiện tại là `250`; một đợt hàng đến gồm `10` thiết bị.

Trong toán học: `250 + 10 = 260`. Nếu chương trình để phép cộng cuốn vòng 8 bit: `260 mod 256 = 4`. Báo cáo kho hiện “4 thiết bị” dù đã có 260. Kiểu 8 bit **không phù hợp với miền nghiệp vụ**, ngay cả khi hoạt động trơn tru trước thời điểm số lượng vượt 255.

Hướng khắc phục:

1. Xác định mức lớn nhất trong nghiệp vụ, gồm cả phép cộng/trừ trung gian.
2. Chọn kiểu đủ rộng và quy tắc giới hạn nghiệp vụ.
3. Kiểm tra tràn hoặc dùng phép tính có kiểm tra trước khi ghi lại.
4. Viết kiểm thử với các giá trị sát biên: `254`, `255`, `256`, và các trường hợp cộng vượt biên.

### 12.2. Một trường độ dài trong gói tin

Giả sử giao thức quy định **2 byte không dấu big-endian** cho độ dài thông điệp. Hai byte `FF FF` nghĩa là `65.535` byte. Nếu bên nhận giải mã như **số có dấu bù hai 16 bit**, cùng mã sẽ thành `-1`. Việc này có thể dẫn đến từ chối nhầm thông điệp, tính sai độ dài hoặc lỗi kiểm tra kích thước.

Một đặc tả trường nhị phân nên ghi rõ:

```text
Tên trường: payload_length
Kích thước: 16 bit (2 byte)
Độ dấu: unsigned
Thứ tự byte: big-endian
Miền biểu diễn: 0 .. 65535
Miền hợp lệ theo giao thức: 0 .. 4096
Đơn vị: byte
Quy tắc lỗi: từ chối giá trị ngoài 0 .. 4096
```

Miền `0..4096` là **quy tắc ví dụ** của giao thức giả định, khác với miền biểu diễn `0..65535`. Dù giải mã đúng 65.535, bên nhận vẫn phải từ chối nếu quy tắc nghiệp vụ chỉ cho tối đa 4.096. Đây là một minh họa cho mối liên hệ giữa biểu diễn bit và **đặc tả/kiểm tra đầu vào**.

### 12.3. Dữ liệu lưu bền vững và quá trình nâng cấp

Một trường `count` có thể ban đầu dùng 16 bit, sau vài năm cần giá trị lớn hơn. Việc chuyển sang 32 hoặc 64 bit không chỉ là đổi kiểu trong một hàm: có thể phải cập nhật lược đồ dữ liệu, trình đọc tệp cũ, giao thức mạng và các phép tính phụ thuộc. Nếu dữ liệu có dấu, cần bảo đảm chuyển đổi bằng **mở rộng dấu**, không phải lúc nào cũng thêm 0 vào trước.

Đối với ID, thời gian, kích thước tệp, tổng giao dịch và bộ đếm, độ rộng bit là một phần của **hợp đồng hệ thống**. Vì vậy, ngay từ thiết kế, hãy dự kiến thời gian tồn tại và mức phát triển của dữ liệu.

## 13. Một sơ đồ quyết định khi gặp kiểu số nguyên

```mermaid
flowchart TD
    A["Có một giá trị nguyên cần lưu hoặc truyền"] --> B{"Có thể âm không?"}
    B -->|Không| C["Cân nhắc kiểu không dấu"]
    B -->|Có| D["Cân nhắc kiểu có dấu"]
    C --> E["Xác định giá trị nhỏ nhất/lớn nhất"]
    D --> E
    E --> F["Chọn n đủ để chứa cả miền"]
    F --> G["Kiểm tra phép toán trung gian và tràn"]
    G --> H{"Truyền/lưu dưới dạng byte?"}
    H -->|Có| I["Cố định width, signedness, endianness"]
    H -->|Không| J["Giữ rõ hợp đồng kiểu trong mã"]
    I --> K["Kiểm thử các giá trị ở ranh giới"]
    J --> K
```

Sơ đồ là phương pháp suy nghĩ, không áp đặt rằng mọi ngôn ngữ đều cung cấp cả kiểu có dấu và không dấu ở mọi độ rộng. Một thiết kế tốt phải xét kiểu thực tế có sẵn, đặc tả của môi trường thực thi và mục tiêu an toàn dữ liệu.

## 14. Các lỗi tư duy thường gặp

| Nhận định dễ nhầm | Vì sao sai hoặc thiếu | Cách hiểu đúng |
| --- | --- | --- |
| “Bit trái nhất bằng 1 thì luôn là số âm.” | Chỉ đúng với một số cách diễn giải có dấu, chẳng hạn bù hai; không đúng với unsigned. | Phải biết độ rộng, cách mã hóa và kiểu dữ liệu. |
| “8 bit biểu diễn được từ -255 đến +255.” | 8 bit chỉ có 256 tổ hợp, trong khi miền đó có 511 giá trị. | Bù hai 8 bit: `-128..127`; không dấu 8 bit: `0..255`. |
| “Số âm được ghi bằng ký tự dấu trừ phía trước bit.” | Máy dùng mã bit theo quy ước; không có “ký tự trừ” trong số nguyên bù hai cố định. | Giải mã theo bù hai, ví dụ `1111 1111` là `-1` với 8 bit. |
| “Thêm các số 0 ở đầu luôn giữ giá trị.” | Mở rộng số âm có dấu bằng 0 có thể đổi giá trị. | Dùng mở rộng dấu khi bảo toàn số có dấu. |
| “Tràn có dấu chỉ cần xem có carry-out.” | Carry-out là tín hiệu khác với tràn phạm vi có dấu. | Dùng điều kiện tràn có dấu hoặc kiểm tra miền. |
| “Ép kiểu nhỏ hơn chỉ làm số chiếm ít bộ nhớ.” | Có thể làm mất bit cao và đổi giá trị. | Kiểm tra miền trước khi thu hẹp. |
| “Python cộng không tràn nên chương trình bên ngoài cũng không tràn.” | Kiểu số và quy tắc ngôn ngữ khác nhau. | Xem giới hạn ở mọi biên: API, driver, DB, tệp, giao thức. |
| “Một số lưu được trong kiểu thì luôn hợp lệ.” | Miền biểu diễn rộng hơn miền nghiệp vụ. | Kiểm tra điều kiện nghiệp vụ độc lập với khả năng lưu. |

## 15. Bài tập vận dụng có lời giải

### Bài tập 1 — Một mã, hai giá trị

**Đề:** Giải mã `1100 1000` theo unsigned 8 bit và signed bù hai 8 bit.

**Lời giải:** giá trị không dấu là `128 + 64 + 8 = 200`. Bit cao nhất bằng 1, nên giá trị có dấu là `200 - 256 = -56`. Cùng mã bit, khác cách diễn giải.

### Bài tập 2 — Biểu diễn `-13` và `+13`

**Đề:** Ghi mẫu bit bù hai 8 bit cho `+13` và `-13`.

**Lời giải:**

```text
 +13 = 0000 1101
 Đảo 1111 0010, cộng 1 -> 1111 0011 = -13
```

Kiểm tra: `1111 0011₂` có giá trị không dấu `243`, và `243 - 256 = -13`.

### Bài tập 3 — Số bit ít nhất

**Đề:** Cần biểu diễn mọi số từ `-40` đến `+40` bằng bù hai. Cần ít nhất bao nhiêu bit?

**Lời giải:** 6 bit có dấu cho miền `-32..31` nên không đủ. 7 bit có dấu cho miền `-64..63` nên đủ. **Đáp án: 7 bit**, nếu xét số bit tối thiểu theo lý thuyết; kiểu nguyên có sẵn trong ngôn ngữ có thể rộng hơn.

### Bài tập 4 — Tràn có dấu và không dấu

**Đề:** Xét hai phép cộng ở 8 bit: `200 + 100` (không dấu) và `100 + 60` (có dấu bù hai). Tính kết quả toán học và kết quả cuốn vòng nếu chỉ giữ 8 bit.

**Lời giải:** `200 + 100 = 300`; `300 mod 256 = 44`. Phép thứ hai `100 + 60 = 160` vượt `127`, mẫu 8 bit bằng `1010 0000`, giải mã có dấu thành `160 - 256 = -96`. Cả hai đều vượt miền của kiểu tương ứng, nhưng theo cách diễn giải khác nhau.

### Bài tập 5 — Mở rộng dấu

**Đề:** Mã `1111 1011` đang là số có dấu bù hai 8 bit. Mở rộng sang 16 bit mà giữ giá trị, rồi cho biết kết quả nếu nhầm lẫn dùng zero extension.

**Lời giải:**

```text
Sign extension: 1111 1111 1111 1011 = -5 (signed 16-bit)
Zero extension: 0000 0000 1111 1011 = 251 (signed 16-bit)
```

Mã 16 bit đầu tiên giữ giá trị `-5`; mã thứ hai biểu diễn `251`.

### Bài tập 6 — Phân biệt “biểu diễn được” và “hợp lệ”

**Đề:** Một API dùng trường không dấu 16 bit `quantity` nhưng chỉ chấp nhận số lượng từ 1 đến 1.000. Hãy phân loại `0`, `500`, `1000`, `1001`, `65535` và `65536`.

**Đáp án tham khảo:**

| Giá trị | Biểu diễn được bằng unsigned 16 bit? | Hợp lệ theo API? |
| --- | --- | --- |
| `0` | Có | Không |
| `500` | Có | Có |
| `1000` | Có | Có |
| `1001` | Có | Không |
| `65535` | Có | Không |
| `65536` | Không | Không |

Người lập trình cần kiểm tra **cả hai tầng** nếu dữ liệu đến từ nguồn chưa tin cậy: giải mã an toàn theo độ rộng/kiểu và đối chiếu với ràng buộc nghiệp vụ.

## 16. Bảng tra cứu nhanh và tự kiểm

### Công thức cần nhớ

| Trường hợp | Công thức |
| --- | --- |
| Số mã của `n` bit | `2^n` |
| Unsigned `n` bit | `0 … 2^n - 1` |
| Signed bù hai `n` bit | `-2^(n-1) … 2^(n-1) - 1` |
| Mã `n` bit của số nguyên `x` khi dùng wrapping | `x mod 2^n` |
| Giải mã signed từ mẫu không dấu `U` | `U` nếu `U < 2^(n-1)`; ngược lại `U - 2^n` |
| Mở rộng signed bù hai | Lặp bit cao nhất để giữ giá trị |
| Mở rộng unsigned | Thêm các bit 0 bên trái |

Trước khi làm việc với một kiểu số nguyên cố định, hãy tự hỏi:

1. Đây là **giá trị toán học**, **mẫu bit**, hay **số đã được giải mã**?
2. Độ rộng bao nhiêu bit, có dấu hay không, dùng bù hai hay quy ước khác?
3. Miền giá trị **biểu diễn được** là gì; miền **hợp lệ theo nghiệp vụ** là gì?
4. Các phép tính trung gian có thể vượt miền không; khi đó chương trình cần **báo lỗi, bão hòa hay cuốn vòng**?
5. Nếu đọc/ghi byte, bên gửi và bên nhận có thống nhất **byte order, signedness và width** không?
6. Khi đổi độ rộng, ta có đang **bảo toàn giá trị**, hay chỉ giữ các bit thấp?

## 17. Kết luận

Số nguyên trong toán học không bị giới hạn, nhưng với `n` bit, máy chỉ có `2^n` mẫu mã. Cách phân bổ những mã đó quyết định miền giá trị: số không dấu dùng toàn bộ mã cho `0..2^n-1`, còn số có dấu bù hai dùng miền `-2^(n-1)..2^(n-1)-1`. **Cùng một dãy bit có thể mang những giá trị khác nhau nếu thay đổi độ rộng hoặc cách diễn giải.**

Hiểu bù hai giúp giải thích số âm, giới hạn không đối xứng, phép cộng modulo, tràn số, mở rộng dấu và mất dữ liệu khi thu hẹp kiểu. Khi lập trình thực tế, cần thêm một lớp suy nghĩ: **ngôn ngữ xử lý tràn ra sao, dữ liệu được lưu và truyền theo quy ước nào, và giới hạn nghiệp vụ có chặt hơn giới hạn kiểu dữ liệu hay không**. Đó là cách chuyển kiến thức biểu diễn thông tin thành quyết định kỹ thuật có thể kiểm chứng và an toàn hơn.
