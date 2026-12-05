# Biểu diễn số theo cơ số và chuyển đổi cơ số

Máy tính lưu trữ và xử lý dữ liệu bằng các hệ biểu diễn số. Hệ thập phân quen thuộc với con người, còn hệ nhị phân gắn trực tiếp với hai trạng thái của mạch số. Hệ bát phân và thập lục phân thường được dùng để viết gọn các nhóm bit. Muốn đọc chính xác những biểu diễn này, cần hiểu giá trị theo vị trí, cơ số, chữ số hợp lệ và cách chuyển đổi giữa các hệ.

Bài học này trình bày nguyên tắc biểu diễn số theo cơ số \(b\), cách chuyển một số nguyên hoặc số hữu tỉ từ cơ số này sang cơ số khác, cách đổi nhanh giữa nhị phân, bát phân và thập lục phân, cùng các giới hạn khi biểu diễn phần lẻ trong máy tính.

## 1. Cơ số và chữ số

Một **hệ đếm theo cơ số \(b\)** sử dụng \(b\) ký hiệu chữ số, có giá trị từ 0 đến \(b-1\). Trong hệ vị trí, giá trị của một chữ số phụ thuộc vào vị trí mà nó đứng.

Với cơ số nguyên \(b\ge2\), các chữ số hợp lệ là:

\[
0,1,2,\ldots,b-1
\]

Một số viết trong cơ số \(b\) thường được ký hiệu:

\[
(a_na_{n-1}\ldots a_1a_0)_b
\]

Trong đó mỗi chữ số \(a_i\) thỏa \(0\le a_i<b\). Giá trị của số là:

\[
(a_na_{n-1}\ldots a_0)_b
=\sum_{i=0}^{n}a_i b^i
\]

Chữ số ngoài cùng bên phải có trọng số \(b^0=1\); vị trí tiếp theo có trọng số \(b^1\), rồi \(b^2\), và cứ thế tăng dần về bên trái.

Ví dụ:

\[
(347)_{10}=3\cdot10^2+4\cdot10^1+7\cdot10^0
=300+40+7=347
\]

Chỉ số dưới cho biết cơ số. Nếu không ghi cơ số, trong ngữ cảnh thông thường ta thường hiểu số được viết theo hệ thập phân.

### Những cơ số thường gặp

| Hệ đếm | Cơ số | Chữ số sử dụng | Cách dùng phổ biến |
|---|---:|---|---|
| Nhị phân | 2 | 0, 1 | Biểu diễn bit và trạng thái logic |
| Bát phân | 8 | 0 đến 7 | Viết gọn từng nhóm 3 bit |
| Thập phân | 10 | 0 đến 9 | Cách viết số thông dụng |
| Thập lục phân | 16 | 0 đến 9, A đến F | Viết gọn từng nhóm 4 bit |

Trong hệ thập lục phân, các chữ cái biểu diễn các giá trị tiếp theo:

| Ký hiệu | Giá trị | Ký hiệu | Giá trị |
|---|---:|---|---:|
| A | 10 | D | 13 |
| B | 11 | E | 14 |
| C | 12 | F | 15 |

Ví dụ, \((2D)_{16}\) hợp lệ vì \(D\) có giá trị 13, nhỏ hơn cơ số 16. Biểu diễn \((29)_{8}\) không hợp lệ vì chữ số 9 không thuộc tập chữ số của hệ bát phân.

## 2. Giá trị theo vị trí và phần lẻ

Một số có phần nguyên và phần lẻ được biểu diễn bằng dấu phân cách cơ số:

\[
(a_na_{n-1}\ldots a_0.a_{-1}a_{-2}\ldots)_b
\]

Giá trị của nó là:

\[
\sum_{i=0}^{n}a_i b^i+
\sum_{j=1}^{\infty}a_{-j}b^{-j}
\]

Vị trí đầu tiên bên phải dấu phân cách có trọng số \(b^{-1}\); vị trí tiếp theo có trọng số \(b^{-2}\), v.v.

Ví dụ:

\[
(101.101)_2
=1\cdot2^2+0\cdot2^1+1\cdot2^0
+1\cdot2^{-1}+0\cdot2^{-2}+1\cdot2^{-3}
\]

\[
=4+1+\frac12+\frac18=5.625
\]

Trong hệ thập phân, \((12.34)_{10}=1\cdot10+2+3/10+4/100=12.34\).

## 3. Chuyển một số từ cơ số bất kỳ sang thập phân

Để đổi số từ cơ số \(b\) sang cơ số 10, nhân từng chữ số với trọng số vị trí rồi cộng các kết quả.

### Ví dụ: nhị phân sang thập phân

Đổi:

\[
(1101011.101)_2
\]

Phần nguyên:

\[
1\cdot2^6+1\cdot2^5+0\cdot2^4+1\cdot2^3
+0\cdot2^2+1\cdot2^1+1\cdot2^0
=107
\]

Phần lẻ:

\[
1\cdot2^{-1}+0\cdot2^{-2}+1\cdot2^{-3}
=\frac12+\frac18=0.625
\]

Vậy:

\[
(1101011.101)_2=(107.625)_{10}
\]

### Ví dụ: thập lục phân sang thập phân

Đổi \((2D.A)_{16}\):

\[
2\cdot16^1+13\cdot16^0+10\cdot16^{-1}
=32+13+\frac{10}{16}
=45.625
\]

Do đó:

\[
(2D.A)_{16}=(45.625)_{10}
\]

### Kiểm tra chữ số trước khi tính

Trước khi chuyển đổi, hãy xác nhận mọi chữ số đều nhỏ hơn cơ số. Nếu gặp chữ số không hợp lệ, biểu diễn ban đầu không phải một số trong hệ đó; không nên tiếp tục tính như thể nó hợp lệ.

## 4. Chuyển số nguyên thập phân sang cơ số khác

Muốn đổi số nguyên không âm \(N\) từ cơ số 10 sang cơ số \(b\), dùng phép chia liên tiếp cho \(b\):

1. Chia \(N\) cho \(b\), ghi lại thương nguyên và số dư.
2. Lấy thương vừa tìm được tiếp tục chia cho \(b\).
3. Dừng khi thương bằng 0.
4. Đọc các số dư theo thứ tự ngược lại, từ lần chia cuối về lần chia đầu.

Các số dư chính là chữ số của biểu diễn theo cơ số \(b\), bắt đầu từ hàng thấp nhất.

### Ví dụ: đổi 45 sang nhị phân

| Phép chia | Thương | Số dư |
|---|---:|---:|
| \(45\div2\) | 22 | 1 |
| \(22\div2\) | 11 | 0 |
| \(11\div2\) | 5 | 1 |
| \(5\div2\) | 2 | 1 |
| \(2\div2\) | 1 | 0 |
| \(1\div2\) | 0 | 1 |

Đọc số dư từ dưới lên:

\[
(45)_{10}=(101101)_2
\]

Kiểm tra:

\[
101101_2=32+8+4+1=45
\]

### Ví dụ: đổi 45 sang bát phân và thập lục phân

Chia cho 8:

\[
45=8\cdot5+5
\]

nên \((45)_{10}=(55)_8\).

Chia cho 16:

\[
45=16\cdot2+13
\]

Vì 13 được ký hiệu là \(D\), ta có:

\[
(45)_{10}=(2D)_{16}
\]

Với số nguyên âm, có thể chuyển đổi độ lớn \(|N|\) trước rồi gắn dấu âm vào biểu diễn toán học. Cách này mô tả giá trị số có dấu; nó chưa phải quy tắc mã hóa số âm ở dạng nhị phân độ rộng cố định như bù hai.

## 5. Chuyển phần lẻ thập phân sang cơ số khác

Với phần lẻ \(x\) thỏa \(0\le x<1\), ta dùng phép nhân liên tiếp với cơ số \(b\):

1. Nhân \(x\) với \(b\).
2. Phần nguyên của kết quả là chữ số tiếp theo sau dấu phân cách.
3. Lấy phần lẻ còn lại tiếp tục nhân với \(b\).
4. Dừng khi phần lẻ bằng 0 hoặc khi đã đạt độ chính xác mong muốn.

Các chữ số được đọc theo thứ tự tạo ra, từ trái sang phải.

### Ví dụ: đổi 0.625 sang nhị phân

| Phép nhân | Phần nguyên (chữ số) | Phần lẻ còn lại |
|---|---:|---:|
| \(0.625\cdot2=1.25\) | 1 | 0.25 |
| \(0.25\cdot2=0.5\) | 0 | 0.5 |
| \(0.5\cdot2=1.0\) | 1 | 0 |

Đọc các chữ số theo thứ tự:

\[
(0.625)_{10}=(0.101)_2
\]

Kiểm tra:

\[
0.101_2=\frac12+\frac18=0.625
\]

### Ví dụ: đổi 0.1 thập phân sang nhị phân

Với \(x=0.1\), phép nhân liên tiếp không đạt phần lẻ 0 sau hữu hạn bước. Các chữ số đầu là:

\[
(0.1)_{10}=(0.0001100110011\ldots)_2
\]

Biểu diễn nhị phân này kéo dài vô hạn và có chu kỳ. Vì vậy không phải mọi phân số hữu hạn trong hệ thập phân đều có biểu diễn hữu hạn trong hệ nhị phân.

## 6. Khi nào phần lẻ có biểu diễn hữu hạn?

Xét một phân số tối giản:

\[
\frac{p}{q},\qquad \gcd(p,q)=1,\quad q>0
\]

Phân số này có biểu diễn hữu hạn trong cơ số \(b\) khi và chỉ khi tồn tại số nguyên \(k\ge0\) sao cho:

\[
q\mid b^k
\]

Nói cách khác, mọi thừa số nguyên tố của mẫu \(q\) phải là thừa số nguyên tố của cơ số \(b\).

Ví dụ:

- \(\frac58\) có biểu diễn hữu hạn trong nhị phân vì \(8=2^3\): \((0.101)_2\).
- \(\frac1{10}\) không có biểu diễn hữu hạn trong nhị phân vì mẫu 10 có thừa số 5, trong khi cơ số 2 chỉ có thừa số nguyên tố 2.
- \(\frac1{10}\) có biểu diễn hữu hạn trong thập phân vì \(10\mid10^1\).
- \(\frac1{12}\) không có biểu diễn hữu hạn trong cơ số 10 vì mẫu tối giản có thừa số 3, không phải thừa số nguyên tố của 10.

Nếu biểu diễn không hữu hạn, ta có thể giữ thêm số chữ số theo yêu cầu và làm tròn. Khi đó cần phân biệt giá trị chính xác với giá trị gần đúng.

## 7. Chuyển đổi nhanh giữa nhị phân, bát phân và thập lục phân

Vì:

\[
8=2^3,\qquad16=2^4
\]

mỗi chữ số bát phân tương ứng đúng 3 bit, còn mỗi chữ số thập lục phân tương ứng đúng 4 bit. Ta có thể chuyển đổi trực tiếp bằng cách nhóm bit.

### Nhị phân sang bát phân

Nhóm các bit thành từng nhóm 3:

- Phần nguyên: nhóm từ dấu phân cách sang trái.
- Phần lẻ: nhóm từ dấu phân cách sang phải.
- Nếu nhóm ngoài cùng thiếu bit, thêm số 0 ở bên ngoài để đủ 3 bit.

Ví dụ:

\[
(1101011.101)_2
\]

Nhóm phần nguyên từ phải sang trái và thêm số 0 ở đầu:

\[
001\quad101\quad011
\]

Phần lẻ có nhóm:

\[
101
\]

Tra bảng 3 bit:

| Nhị phân | Bát phân | Nhị phân | Bát phân |
|---|---:|---|---:|
| 000 | 0 | 100 | 4 |
| 001 | 1 | 101 | 5 |
| 010 | 2 | 110 | 6 |
| 011 | 3 | 111 | 7 |

Vì vậy:

\[
(1101011.101)_2=(153.5)_8
\]

### Nhị phân sang thập lục phân

Nhóm bit thành từng nhóm 4 theo cùng quy tắc:

\[
1101011.101_2
=0110\quad1011.1010_2
\]

Ở phần nguyên, thêm 0 bên trái để đủ nhóm 4 bit. Ở phần lẻ, thêm 0 bên phải. Ta có:

- \(0110_2=6\).
- \(1011_2=B\).
- \(1010_2=A\).

Do đó:

\[
(1101011.101)_2=(6B.A)_{16}
\]

### Thập lục phân sang nhị phân

Thay mỗi chữ số thập lục phân bằng đúng 4 bit:

\[
(2D.A)_{16}
=(0010\ 1101.1010)_2
\]

Có thể bỏ các số 0 không cần thiết ở đầu phần nguyên hoặc cuối phần lẻ nếu không làm thay đổi giá trị:

\[
(2D.A)_{16}=(101101.101)_2
\]

## 8. Biểu diễn số âm và số có dấu trong máy tính

Gắn dấu trừ vào một số trong hệ đếm là cách viết giá trị toán học, ví dụ:

\[
(-13)_{10}=-(1101)_2
\]

Nhưng máy tính thường lưu số nguyên có dấu trong một số bit cố định. Một phương pháp phổ biến là **bù hai (two's complement)**.

Với \(n\) bit, biểu diễn bù hai có miền giá trị:

\[
-2^{n-1}\le x\le2^{n-1}-1
\]

Ví dụ với 8 bit:

- \(13\) được biểu diễn là '00001101'.
- \(-13\) được biểu diễn bằng cách đảo bit của '00001101' thành '11110010', rồi cộng 1, thu được '11110011'.

Vì vậy, chuỗi bit '11110011' có thể biểu diễn số \(-13\) trong kiểu số nguyên có dấu 8 bit bù hai; nếu đọc như số nguyên không dấu, nó có giá trị 243. Ý nghĩa phụ thuộc vào kiểu dữ liệu và quy ước diễn giải bit.

Không nên nhầm chuyển đổi cơ số thông thường với việc mã hóa số nguyên có dấu. Chuyển đổi cơ số thay cách viết một giá trị; bù hai xác định cách diễn giải một mẫu bit có độ rộng cố định.

## 9. Biểu diễn dấu phẩy động và sai số

Số thực trong máy tính thường được biểu diễn bằng dấu phẩy động nhị phân. Một giá trị được lưu gần đúng dưới dạng có dấu, phần định trị và số mũ. Do số bit hữu hạn, nhiều số thực không thể biểu diễn chính xác.

Ví dụ, \(0.1\) thập phân có biểu diễn nhị phân vô hạn tuần hoàn. Một định dạng dấu phẩy động hữu hạn chỉ lưu một giá trị gần với 0.1. Vì vậy, phép so sánh trực tiếp các số thực sau nhiều phép tính có thể gặp sai số làm tròn.

Trong chương trình:

- Dùng kiểu số nguyên khi bài toán yêu cầu số nguyên chính xác.
- Dùng số dấu phẩy động khi cần dải giá trị và độ chính xác gần đúng phù hợp.
- Khi kiểm tra hai số thực, có thể so sánh sai khác với một ngưỡng sai số được chọn theo yêu cầu bài toán.
- Với tiền tệ hoặc số thập phân cần chính xác theo đơn vị quy định, cân nhắc lưu số nguyên theo đơn vị nhỏ nhất hoặc dùng kiểu thập phân phù hợp.

## 10. Quy trình chuyển đổi cơ số

Khi đổi một số giữa hai cơ số, hãy làm theo trình tự:

1. **Kiểm tra cơ số:** cơ số phải là số nguyên \(b\ge2\).
2. **Kiểm tra chữ số:** mỗi chữ số phải có giá trị nhỏ hơn cơ số.
3. **Tách phần nguyên và phần lẻ:** xử lý hai phần bằng thuật toán tương ứng.
4. **Nếu đổi sang thập phân:** khai triển theo tổng các chữ số nhân với lũy thừa của cơ số.
5. **Nếu đổi phần nguyên từ thập phân:** chia liên tiếp cho cơ số và đọc số dư ngược thứ tự.
6. **Nếu đổi phần lẻ từ thập phân:** nhân liên tiếp với cơ số và lấy phần nguyên theo thứ tự.
7. **Nếu dùng nhóm bit:** nhóm 3 bit cho bát phân hoặc 4 bit cho thập lục phân.
8. **Kiểm tra lại:** chuyển ngược về giá trị ban đầu hoặc tính lại tổng trọng số để xác nhận.

Với số lớn, khi cài đặt thuật toán chuyển đổi, cần chú ý nguy cơ tràn số trong phép nhân và phép cộng. Có thể dùng số nguyên độ dài tùy ý hoặc xử lý trực tiếp chuỗi chữ số nếu giá trị vượt phạm vi kiểu số nguyên thông thường.

## 11. Những lỗi thường gặp

- **Dùng chữ số không hợp lệ:** ví dụ chữ số 2 trong hệ nhị phân hoặc chữ số 9 trong hệ bát phân.
- **Đọc sai thứ tự số dư:** khi đổi phần nguyên bằng phép chia liên tiếp, phải đọc số dư từ lần cuối về lần đầu.
- **Đọc sai thứ tự chữ số phần lẻ:** khi đổi phần lẻ bằng phép nhân liên tiếp, đọc phần nguyên theo đúng thứ tự tạo ra.
- **Nhầm trọng số bên phải dấu phân cách:** các vị trí lần lượt có trọng số \(b^{-1},b^{-2},\ldots\).
- **Nhóm bit sai phía:** phần nguyên nhóm từ phải sang trái; phần lẻ nhóm từ trái sang phải.
- **Thêm số 0 sai phía:** phần nguyên thêm 0 bên trái, phần lẻ thêm 0 bên phải.
- **Cho rằng mọi phân số thập phân đều hữu hạn trong nhị phân:** chỉ các mẫu tối giản có thừa số nguyên tố thuộc cơ số 2 mới có biểu diễn nhị phân hữu hạn.
- **Nhầm số âm với bù hai:** dấu âm trong ký hiệu số và mã hóa số nguyên có dấu là hai khái niệm khác nhau.
- **Bỏ qua sai số dấu phẩy động:** biểu diễn hữu hạn có thể chỉ là giá trị gần đúng của số thực ban đầu.

## 12. Tự kiểm tra

**Bài 1.** Đổi \((101101)_2\) sang thập phân.

\[
1\cdot2^5+0\cdot2^4+1\cdot2^3+1\cdot2^2
+0\cdot2^1+1\cdot2^0
=32+8+4+1=45
\]

**Bài 2.** Đổi \((156)_8\) sang thập phân.

\[
1\cdot8^2+5\cdot8+6=64+40+6=110
\]

**Bài 3.** Đổi \(45_{10}\) sang hệ thập lục phân.

\[
45=16\cdot2+13
\]

Vì \(13=D\), kết quả là \((2D)_{16}\).

**Bài 4.** Đổi \(13.625_{10}\) sang nhị phân.

Phần nguyên \(13=8+4+1=(1101)_2\). Với phần lẻ:

\[
0.625\cdot2=1.25,\quad
0.25\cdot2=0.5,\quad
0.5\cdot2=1.0
\]

Phần lẻ là \((.101)_2\). Vậy:

\[
(13.625)_{10}=(1101.101)_2
\]

**Bài 5.** Vì sao \(0.1_{10}\) không có biểu diễn nhị phân hữu hạn?

Vì \(0.1=1/10\) là phân số tối giản có mẫu 10 chứa thừa số nguyên tố 5, trong khi các lũy thừa của cơ số 2 chỉ có thừa số nguyên tố 2. Không tồn tại \(k\) sao cho \(10\mid2^k\).

**Bài 6.** Đổi \((6B.A)_{16}\) sang nhị phân.

Thay từng chữ số bằng 4 bit:

\[
6=0110,\quad B=1011,\quad A=1010
\]

Do đó:

\[
(6B.A)_{16}=(01101011.1010)_2
=(1101011.101)_2
\]

Biểu diễn theo cơ số là cách viết một giá trị bằng các chữ số có trọng số theo lũy thừa của cơ số. Khi hiểu quy tắc vị trí và các thuật toán chuyển đổi, ta có thể đọc và kiểm tra số nhị phân, bát phân, thập phân, thập lục phân, đồng thời nhận biết giới hạn của biểu diễn phần lẻ và số có dấu trong máy tính.
