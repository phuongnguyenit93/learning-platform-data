# Hệ nhị phân, thập lục phân và chuyển đổi cơ số

Máy tính lưu trữ và xử lý dữ liệu bằng các trạng thái vật lý có thể phân biệt, thường được mô hình hóa thành hai giá trị **0** và **1**. Vì vậy, hệ nhị phân là nền tảng của cách biểu diễn dữ liệu trong máy tính. Khi đọc địa chỉ bộ nhớ, mã lệnh, dữ liệu trong tệp hoặc giá trị thanh ghi, con người thường dùng hệ thập lục phân để viết gọn các dãy bit dài.

Để chuyển đổi giữa các cách viết này, cần hiểu nguyên tắc chung của hệ đếm theo vị trí: mỗi chữ số mang một trọng số phụ thuộc vào vị trí và cơ số. Từ nguyên tắc đó, ta có thể chuyển đổi giữa nhị phân, thập phân và thập lục phân bằng phép nhân, phép chia hoặc nhóm bit.

## 1. Hệ đếm theo vị trí và cơ số

Trong hệ đếm theo vị trí, giá trị của một chữ số phụ thuộc vào cả chữ số đó lẫn vị trí nó xuất hiện. **Cơ số (base hoặc radix)** cho biết mỗi vị trí có trọng số gấp bao nhiêu lần vị trí ngay bên phải.

Với cơ số `b`, các chữ số hợp lệ có giá trị từ `0` đến `b - 1`. Một số nguyên có các chữ số `d_n, d_(n-1), ..., d_1, d_0` được biểu diễn theo công thức:

\[
N = d_n b^n + d_{n-1}b^{n-1} + \cdots + d_1b + d_0
\]

Ví dụ, số `352` trong hệ thập phân có nghĩa là:

\[
352_{10}=3\times 10^2+5\times 10^1+2\times 10^0
=300+50+2
\]

Số `1011` trong hệ nhị phân có nghĩa là:

\[
1011_2=1\times 2^3+0\times 2^2+1\times 2^1+1\times 2^0
=8+0+2+1=11_{10}
\]

Các hệ đếm thường gặp trong khoa học máy tính:

| Hệ đếm | Cơ số | Chữ số hợp lệ | Cách ghi thường gặp |
| --- | ---: | --- | --- |
| Nhị phân (binary) | 2 | `0`, `1` | `1011₂`, `0b1011` |
| Bát phân (octal) | 8 | `0` đến `7` | `17₈`, `0o17` |
| Thập phân (decimal) | 10 | `0` đến `9` | `352₁₀` |
| Thập lục phân (hexadecimal) | 16 | `0` đến `9`, `A` đến `F` | `2D₁₆`, `0x2D` |

Chỉ số ở dưới như `1011₂` cho biết cơ số. Trong mã nguồn, tiền tố `0b`, `0o` và `0x` thường được dùng để phân biệt nhị phân, bát phân và thập lục phân. Quy ước cụ thể có thể khác giữa các ngôn ngữ lập trình.

## 2. Hệ nhị phân: cách biểu diễn bằng bit

Hệ nhị phân có cơ số 2, nên mỗi chữ số chỉ có thể là `0` hoặc `1`. Một chữ số nhị phân được gọi là **bit** (binary digit). Các vị trí từ phải sang trái có trọng số lần lượt là (2^0, 2^1, 2^2, 2^3, \ldots).

Ví dụ, chuyển `110101₂` sang thập phân bằng cách cộng các trọng số tại vị trí có bit bằng 1:

\[
\begin{aligned}
110101_2 &= 1\times 2^5+1\times 2^4+0\times 2^3\\
&\quad+1\times 2^2+0\times 2^1+1\times 2^0\\
&=32+16+0+4+0+1\\
&=53_{10}
\end{aligned}
\]

Các lũy thừa của 2 thường dùng:

| Số mũ | Giá trị | Số mũ | Giá trị |
| ---: | ---: | ---: | ---: |
| `2^0` | 1 | `2^8` | 256 |
| `2^1` | 2 | `2^9` | 512 |
| `2^2` | 4 | `2^10` | 1.024 |
| `2^3` | 8 | `2^11` | 2.048 |
| `2^4` | 16 | `2^12` | 4.096 |
| `2^5` | 32 | `2^13` | 8.192 |
| `2^6` | 64 | `2^14` | 16.384 |
| `2^7` | 128 | `2^15` | 32.768 |

### Bit, nibble, byte và word

- **Bit:** một chữ số nhị phân, nhận giá trị 0 hoặc 1.
- **Nibble:** nhóm 4 bit, biểu diễn được 16 giá trị từ 0 đến 15.
- **Byte:** thông thường gồm 8 bit, biểu diễn được 256 mẫu bit khác nhau.
- **Word:** đơn vị dữ liệu có độ rộng tự nhiên đối với kiến trúc hoặc bộ xử lý; độ rộng có thể là 16, 32, 64 bit hoặc giá trị khác tùy nền tảng.

Không nên mặc định mọi word đều bằng một byte hoặc mọi kiến trúc đều có cùng độ rộng word. Khi đọc dữ liệu, cần biết độ rộng trường và quy ước của định dạng đang sử dụng.

## 3. Hệ thập lục phân: viết gọn các nhóm bit

Hệ thập lục phân có cơ số 16. Vì cần 16 chữ số, ngoài `0` đến `9`, hệ này dùng thêm sáu ký tự:

| Thập phân | Thập lục phân | Nhị phân 4 bit |
| ---: | :---: | :---: |
| 0 | `0` | `0000` |
| 1 | `1` | `0001` |
| 2 | `2` | `0010` |
| 3 | `3` | `0011` |
| 4 | `4` | `0100` |
| 5 | `5` | `0101` |
| 6 | `6` | `0110` |
| 7 | `7` | `0111` |
| 8 | `8` | `1000` |
| 9 | `9` | `1001` |
| 10 | `A` | `1010` |
| 11 | `B` | `1011` |
| 12 | `C` | `1100` |
| 13 | `D` | `1101` |
| 14 | `E` | `1110` |
| 15 | `F` | `1111` |

Chữ `A` có giá trị 10, `B` là 11, tiếp tục đến `F` là 15. Chữ hoa và chữ thường thường được chấp nhận tương đương, ví dụ `0xAF` và `0xaf` biểu diễn cùng một giá trị.

Ví dụ:

\[
2D_{16}=2\times 16^1+13\times 16^0=32+13=45_{10}
\]

Thập lục phân đặc biệt hữu ích vì **một chữ số hex tương ứng chính xác với một nhóm 4 bit**. Do đó, một byte có thể viết bằng hai chữ số hex. Giá trị nhị phân `0010 1101` có thể viết gọn thành `2D`.

## 4. Chuyển từ nhị phân sang thập phân

Để đổi một số nhị phân nguyên sang thập phân, nhân mỗi bit với trọng số `2^i` tương ứng rồi cộng các kết quả.

Ví dụ, đổi `101101₂`:

| Bit | Vị trí từ phải (bắt đầu 0) | Trọng số | Đóng góp |
| ---: | ---: | ---: | ---: |
| 1 | 5 | 32 | 32 |
| 0 | 4 | 16 | 0 |
| 1 | 3 | 8 | 8 |
| 1 | 2 | 4 | 4 |
| 0 | 1 | 2 | 0 |
| 1 | 0 | 1 | 1 |
| | | **Tổng** | **45** |

Vậy:

\[
101101_2=45_{10}
\]

Một cách kiểm tra nhanh là cộng các lũy thừa của 2 tại vị trí có bit `1`. Bit `0` không đóng góp vào tổng.

## 5. Chuyển từ thập phân sang nhị phân

Với số nguyên không âm, có thể dùng phương pháp **chia liên tiếp cho 2**:

1. Chia số cần đổi cho 2.
2. Ghi lại phần dư (chỉ có thể là 0 hoặc 1).
3. Lấy thương tiếp tục chia cho 2 cho đến khi thương bằng 0.
4. Đọc các phần dư theo thứ tự từ dưới lên trên.

Ví dụ đổi `45₁₀` sang nhị phân:

| Phép chia | Thương | Phần dư |
| --- | ---: | ---: |
| 45 chia 2 | 22 | 1 |
| 22 chia 2 | 11 | 0 |
| 11 chia 2 | 5 | 1 |
| 5 chia 2 | 2 | 1 |
| 2 chia 2 | 1 | 0 |
| 1 chia 2 | 0 | 1 |

Đọc phần dư từ dưới lên được `101101`, do đó:

\[
45_{10}=101101_2
\]

Lý do phải đọc ngược là phần dư đầu tiên biểu diễn bit có trọng số thấp nhất (`2^0`); các phần dư tiếp theo biểu diễn các vị trí có trọng số cao hơn.

## 6. Chuyển đổi giữa nhị phân và thập lục phân

Vì `16 = 2^4`, mỗi chữ số hex khớp với đúng 4 bit. Đây là cách chuyển đổi trực tiếp và ít nhầm lẫn nhất giữa hai hệ.

### Từ nhị phân sang thập lục phân

Nhóm các bit thành từng nhóm 4 bit, bắt đầu từ bên phải. Nếu nhóm ngoài cùng bên trái chưa đủ 4 bit, thêm các số 0 ở đầu để đủ nhóm. Đổi từng nhóm theo bảng hex.

Ví dụ:

```text
Nhị phân:       11010110
Chia nhóm:      1101  0110
Đổi từng nhóm:    D     6
Thập lục phân:  0xD6
```

Nếu số bit không chia hết cho 4, chỉ thêm số 0 ở đầu phần nguyên:

```text
Nhị phân:       101101
Bổ sung số 0:   0010 1101
Chia nhóm:      0010  1101
Đổi từng nhóm:     2     D
Thập lục phân:  0x2D
```

Việc thêm số 0 ở đầu không làm thay đổi giá trị số nguyên. Tuy nhiên, khi dữ liệu có độ rộng cố định, số 0 ở đầu vẫn có thể mang ý nghĩa về định dạng hoặc kích thước trường.

### Từ thập lục phân sang nhị phân

Đổi mỗi chữ số hex thành đúng 4 bit rồi ghép các nhóm theo thứ tự.

Ví dụ:

```text
Thập lục phân:  0x3A7
3       A       7
0011    1010    0111
Nhị phân:      001110100111
```

Không bỏ các số 0 ở đầu từng nhóm trong lúc chuyển đổi. Ví dụ, chữ số hex `3` phải đổi thành `0011`, không phải `11`, nếu muốn giữ ranh giới 4 bit và độ rộng biểu diễn.

## 7. Chuyển từ thập phân sang thập lục phân và ngược lại

### Từ thập lục phân sang thập phân

Áp dụng công thức giá trị theo vị trí, nhưng dùng lũy thừa của 16. Ví dụ:

\[
3A7_{16}=3\times16^2+10\times16^1+7\times16^0
\]

\[
=768+160+7=935_{10}
\]

Hãy thay chữ cái bằng giá trị tương ứng trước khi tính: `A` là 10, `B` là 11, ..., `F` là 15.

### Từ thập phân sang thập lục phân

Chia liên tiếp cho 16, ghi lại phần dư. Phần dư từ 0 đến 9 giữ nguyên; phần dư từ 10 đến 15 đổi thành `A` đến `F`. Đọc các phần dư từ dưới lên.

Ví dụ đổi `935₁₀`:

| Phép chia | Thương | Phần dư |
| --- | ---: | ---: |
| 935 chia 16 | 58 | 7 |
| 58 chia 16 | 3 | 10 (`A`) |
| 3 chia 16 | 0 | 3 |

Đọc từ dưới lên được `3A7`, vậy:

\[
935_{10}=3A7_{16}
\]

## 8. Biểu diễn phần lẻ

Các chữ số ở bên phải dấu phân cách phần nguyên có trọng số là lũy thừa âm của cơ số. Trong hệ nhị phân, các vị trí sau dấu chấm lần lượt có trọng số (2^{-1}, 2^{-2}, 2^{-3}, \ldots).

Ví dụ:

\[
101.101_2=1\times2^2+0\times2^1+1\times2^0
+1\times2^{-1}+0\times2^{-2}+1\times2^{-3}
\]

\[
=4+0+1+0.5+0+0.125=5.625_{10}
\]

### Từ phần lẻ thập phân sang nhị phân

Với phần lẻ trong khoảng từ 0 đến 1, có thể dùng phương pháp **nhân liên tiếp với 2**:

1. Nhân phần lẻ với 2.
2. Ghi phần nguyên của kết quả (0 hoặc 1) làm bit tiếp theo sau dấu chấm.
3. Lấy phần lẻ còn lại nhân tiếp với 2.
4. Lặp lại đến khi phần lẻ bằng 0 hoặc đạt độ chính xác mong muốn.

Ví dụ đổi `0.625₁₀`:

| Phép nhân | Kết quả | Bit lấy được | Phần lẻ tiếp theo |
| --- | ---: | ---: | ---: |
| 0.625 × 2 | 1.25 | 1 | 0.25 |
| 0.25 × 2 | 0.5 | 0 | 0.5 |
| 0.5 × 2 | 1.0 | 1 | 0 |

Đọc các bit theo thứ tự thu được:

\[
0.625_{10}=0.101_2
\]

Không phải mọi phân số thập phân hữu hạn đều có biểu diễn nhị phân hữu hạn. Chẳng hạn, `0.1₁₀` có biểu diễn nhị phân tuần hoàn. Máy tính dùng số bit hữu hạn nên phải làm tròn khi lưu các giá trị không thể biểu diễn chính xác; đây là một nguyên nhân gây sai số dấu phẩy động.

## 9. Đổi cơ số tổng quát

Với một cơ số bất kỳ `b`, có thể áp dụng cùng một nguyên tắc:

- **Từ cơ số `b` sang thập phân:** nhân từng chữ số với lũy thừa của `b` tương ứng rồi cộng lại.
- **Từ thập phân sang cơ số `b`:** chia liên tiếp cho `b`, ghi phần dư và đọc phần dư từ dưới lên.
- **Giữa hai cơ số không có quan hệ nhóm thuận tiện:** có thể đổi qua một cơ số trung gian, thường là thập phân.

Ví dụ, để đổi `725₈` sang nhị phân, mỗi chữ số bát phân tương ứng với 3 bit vì `8 = 2^3`:

```text
7       2       5
111     010     101

725₈ = 111010101₂
```

Tương tự, hex và binary chuyển đổi trực tiếp theo nhóm 4 bit vì `16 = 2^4`. Mối quan hệ này là lý do hệ thập lục phân được dùng rộng rãi khi đọc dữ liệu nhị phân.

## 10. Vì sao hệ thập lục phân xuất hiện thường xuyên trong máy tính?

Một chuỗi nhị phân dài khó đọc và dễ đếm nhầm bit. Hex rút gọn mỗi 4 bit thành một ký tự, trong khi vẫn giữ được ánh xạ trực tiếp tới từng nhóm bit.

Ví dụ, một byte có thể được viết theo hai cách:

```text
Nhị phân:       11111111
Thập lục phân:  FF
Thập phân:      255
```

Các ứng dụng phổ biến:

- **Địa chỉ bộ nhớ:** địa chỉ thường được hiển thị bằng hex để dễ đọc các giá trị có độ rộng lớn.
- **Dump dữ liệu:** công cụ hex editor hiển thị byte trong tệp dưới dạng hai chữ số hex.
- **Mã màu:** một số định dạng màu biểu diễn thành phần đỏ, xanh lá và xanh dương bằng các cặp hex, ví dụ `#FF8000`.
- **Mã máy và giao thức:** byte trong mã lệnh, gói tin hoặc cấu trúc dữ liệu thường được ghi dưới dạng hex.
- **Thanh ghi phần cứng:** tài liệu kỹ thuật thường dùng hex để mô tả giá trị thanh ghi và mặt nạ bit.

Khi đọc hex dump, cần chú ý thứ tự byte (endianness). Hex cho biết giá trị của từng byte, còn thứ tự các byte trong bộ nhớ hoặc trên đường truyền phụ thuộc định dạng. Ví dụ, cùng một số 32-bit `0x12345678` có thể được lưu thành các byte `12 34 56 78` theo big-endian hoặc `78 56 34 12` theo little-endian.

## 11. Độ rộng biểu diễn, số 0 ở đầu và số có dấu

Một giá trị số có thể được viết với nhiều số bit khác nhau mà vẫn giữ nguyên giá trị. Ví dụ, `101₂`, `0101₂` và `00000101₂` đều biểu diễn số nguyên không dấu 5. Số 0 ở đầu không làm đổi giá trị số nguyên, nhưng độ rộng trường có thể quan trọng khi lưu trong bộ nhớ, truyền qua mạng hoặc giải mã cấu trúc dữ liệu.

Cũng cần phân biệt **cách viết một giá trị** với **cách lưu số có dấu**. Dãy bit `11111111` có thể biểu diễn 255 nếu đọc như số nguyên không dấu 8-bit, nhưng biểu diễn -1 nếu đọc theo mã bù hai 8-bit. Muốn hiểu đúng một dãy bit, phải biết độ rộng và kiểu dữ liệu hoặc quy ước mã hóa được áp dụng.

Trong mã bù hai với `n` bit, giá trị số có dấu được diễn giải theo miền từ `-2^(n-1)` đến `2^(n-1) - 1`. Đây là quy ước quan trọng khi học biểu diễn số nguyên có dấu; bản thân phép đổi cơ số chỉ chuyển cách viết của một giá trị và không tự quyết định ý nghĩa có dấu hay không dấu.

## 12. Các lỗi thường gặp khi chuyển đổi

- **Đọc phần dư sai chiều:** khi chia liên tiếp, phải đọc phần dư từ dưới lên, vì phần dư đầu tiên là chữ số có trọng số thấp nhất.
- **Dùng chữ số không hợp lệ:** hệ nhị phân không có chữ số 2; hệ bát phân không có 8 hoặc 9; hệ thập lục phân không có chữ cái sau `F`.
- **Quên giá trị của A đến F:** `A` là 10 và `F` là 15, không phải các ký tự có giá trị tùy ý.
- **Nhóm bit từ sai phía:** khi đổi binary sang hex cho số nguyên, nhóm 4 bit bắt đầu từ bên phải; chỉ thêm số 0 vào nhóm ngoài cùng bên trái nếu cần.
- **Bỏ số 0 trong một nhóm hex:** mỗi chữ số hex luôn tương ứng 4 bit. Ví dụ `0x05` tương ứng `0000 0101`, không phải `101` nếu cần giữ độ rộng byte.
- **Nhầm giá trị với độ rộng:** `F` và `0F` có cùng giá trị số, nhưng biểu diễn bằng 4 bit và 8 bit khác nhau.
- **Bỏ qua dấu và kiểu dữ liệu:** cần biết một dãy bit được đọc là số nguyên không dấu, số bù hai, ký tự hay trường bit của giao thức.

## 13. Quy trình tự kiểm tra kết quả

Khi giải một bài chuyển đổi, hãy ghi rõ cơ số ở đầu và cuối, sau đó kiểm tra theo cách độc lập:

1. **Kiểm tra chữ số:** mọi chữ số có hợp lệ trong cơ số đang dùng không?
2. **Kiểm tra trọng số:** vị trí từ phải sang trái đã gắn đúng (b^0, b^1, b^2, \ldots) chưa?
3. **Kiểm tra chiều đọc:** nếu chia liên tiếp, phần dư đã được đọc từ dưới lên chưa?
4. **Kiểm tra nhóm bit:** mỗi chữ số hex có đúng 4 bit tương ứng không?
5. **Đổi ngược lại:** lấy kết quả đổi về cơ số ban đầu. Nếu nhận được giá trị ban đầu, phép tính có thêm một bước kiểm chứng.

Ví dụ, với kết quả `45₁₀ = 101101₂ = 2D₁₆`, có thể kiểm tra hai đẳng thức:

\[
101101_2=32+8+4+1=45
\]

\[
2D_{16}=2\times16+13=45
\]

Hai cách tính độc lập cùng cho kết quả 45.

## Ghi nhớ

- Hệ đếm theo vị trí xác định giá trị bằng tổng các chữ số nhân với lũy thừa của cơ số.
- Hệ nhị phân dùng hai chữ số 0 và 1; mỗi bit có trọng số là một lũy thừa của 2.
- Hệ thập lục phân dùng các chữ số 0–9 và A–F; một chữ số hex tương ứng đúng 4 bit.
- Đổi từ thập phân sang cơ số khác bằng phép chia liên tiếp và đọc phần dư từ dưới lên; đổi về thập phân bằng cách cộng các trọng số.
- Với phần lẻ, có thể dùng phép nhân liên tiếp với cơ số; một số phân số cần biểu diễn gần đúng bằng số bit hữu hạn.
- Khi diễn giải dữ liệu máy tính, phải biết cơ số, độ rộng, thứ tự byte và kiểu dữ liệu để hiểu đúng ý nghĩa của dãy bit.
