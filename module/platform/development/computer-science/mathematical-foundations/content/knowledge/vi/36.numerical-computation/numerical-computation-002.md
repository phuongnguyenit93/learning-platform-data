# Sai số tuyệt đối, sai số tương đối và số chữ số có nghĩa

Trong tính toán số, kết quả thường là một giá trị gần đúng thay vì giá trị chính xác. Máy tính lưu số với số bit hữu hạn; phép đo có độ phân giải hữu hạn; thuật toán lặp thường dừng khi sai khác đủ nhỏ. Vì vậy, khi báo cáo một kết quả, ta cần biết nó lệch khỏi giá trị đúng bao nhiêu và mức lệch đó có đáng kể so với quy mô của đại lượng hay không.

**Sai số tuyệt đối** đo độ lệch theo đơn vị gốc. **Sai số tương đối** so sánh độ lệch với độ lớn của giá trị đúng. **Số chữ số có nghĩa** cho biết độ chính xác được thể hiện trong cách ghi một số gần đúng. Ba khái niệm này giúp đánh giá kết quả tính toán, chọn ngưỡng dừng, so sánh các phép đo và tránh báo cáo nhiều chữ số hơn độ tin cậy của dữ liệu.

Bài học thuộc chương **Tính toán số** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Module xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; người học rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học.

Sau bài học, người học có thể:

- Phân biệt giá trị chính xác, giá trị gần đúng và sai số có dấu.
- Tính sai số tuyệt đối, sai số tương đối và sai số phần trăm.
- Chọn thước đo sai số phù hợp với đơn vị, quy mô và trường hợp giá trị đúng bằng 0.
- Diễn giải cận sai số khi không biết chính xác giá trị thật.
- Xác định số chữ số có nghĩa và làm tròn đúng theo yêu cầu.
- Phân biệt chữ số có nghĩa với số chữ số sau dấu thập phân.
- Mô tả sai số làm tròn trong hệ thống dấu phẩy động.
- Phân tích cách sai số lan truyền qua phép cộng, trừ, nhân, chia và hàm khả vi.
- Nhận biết hiện tượng triệt tiêu số có nghĩa và sự khác nhau giữa độ chính xác của dữ liệu với độ ổn định của thuật toán.
- Dùng tiêu chí sai số để đánh giá kết quả và đặt điều kiện dừng cho thuật toán số.

## 1. Giá trị chính xác, giá trị gần đúng và sai số

Gọi \(x\) là giá trị chính xác của một đại lượng và \(\hat{x}\) là giá trị gần đúng được tính toán hoặc đo được.

**Sai số có dấu** được định nghĩa:

\[
e=\hat{x}-x.
\]

- Nếu \(e>0\), giá trị gần đúng lớn hơn giá trị chính xác.
- Nếu \(e<0\), giá trị gần đúng nhỏ hơn giá trị chính xác.
- Nếu \(e=0\), hai giá trị bằng nhau.

Sai số có dấu cho biết hướng lệch, nhưng khi đánh giá độ lớn sai khác, ta thường dùng trị tuyệt đối.

### 1.1. Sai số tuyệt đối

**Sai số tuyệt đối** (absolute error) là:

\[
\boxed{E_{\mathrm{abs}}=|\hat{x}-x|=|e|.}
\]

Sai số tuyệt đối có cùng đơn vị với đại lượng được đo hoặc tính.

Ví dụ, nếu chiều dài chính xác là \(2.5\) m và kết quả đo là \(2.47\) m:

\[
E_{\mathrm{abs}}=|2.47-2.5|=0.03\text{ m}.
\]

Sai số tuyệt đối cho biết phép đo lệch 3 cm.

### 1.2. Sai số tương đối

Nếu \(x\ne0\), **sai số tương đối** (relative error) là:

\[
\boxed{
E_{\mathrm{rel}}
=\frac{|\hat{x}-x|}{|x|}.
}
\]

Sai số tương đối không có đơn vị. Nó cho biết sai số tuyệt đối chiếm bao nhiêu phần so với độ lớn của giá trị chính xác.

Sai số phần trăm là:

\[
\boxed{
E_{\%}=100E_{\mathrm{rel}}\%.
}
\]

Với ví dụ chiều dài:

\[
E_{\mathrm{rel}}=\frac{0.03}{2.5}=0.012,
\]

nên:

\[
E_{\%}=1.2\%.
\]

### 1.3. Vì sao cần cả hai thước đo?

Xét hai phép đo:

| Đại lượng chính xác | Giá trị gần đúng | Sai số tuyệt đối | Sai số tương đối |
|---:|---:|---:|---:|
| 1000 | 1001 | 1 | 0.1% |
| 2 | 3 | 1 | 50% |

Cả hai có sai số tuyệt đối bằng 1, nhưng mức độ sai khác rất khác nhau so với quy mô đại lượng. Sai số tương đối giúp so sánh độ chính xác giữa các đại lượng có độ lớn hoặc đơn vị khác nhau.

Ngược lại, sai số tuyệt đối vẫn quan trọng khi có dung sai theo đơn vị gốc, ví dụ độ lệch không được vượt quá 1 mili giây hoặc 0.1 mm.

## 2. Trường hợp giá trị chính xác bằng 0

Nếu \(x=0\), công thức sai số tương đối:

\[
\frac{|\hat{x}-x|}{|x|}
\]

không xác định. Khi đó cần dùng sai số tuyệt đối hoặc một thang tham chiếu khác đã được xác định rõ.

Ví dụ, nếu nghiệm đúng của một phương trình là 0 và thuật toán trả về \(10^{-8}\), sai số tuyệt đối là \(10^{-8}\). Không thể chia cho độ lớn nghiệm đúng bằng 0 để tạo sai số tương đối thông thường.

Trong một số ứng dụng, người ta chuẩn hóa theo một đại lượng tham chiếu \(s>0\), chẳng hạn:

\[
E_{\mathrm{scaled}}=\frac{|\hat{x}-x|}{s}.
\]

Giá trị \(s\) phải có ý nghĩa đối với bài toán, ví dụ một thang đo vật lý hoặc chuẩn của dữ liệu. Không nên tự ý thay mẫu số bằng \(|\hat{x}|\) rồi gọi đó là sai số tương đối theo định nghĩa chuẩn mà không nêu quy ước.

### 2.1. Khi giá trị chính xác rất gần 0

Ngay cả khi \(x\ne0\), sai số tương đối có thể rất lớn nếu \(|x|\) rất nhỏ. Điều này không nhất thiết có nghĩa sai số tuyệt đối lớn.

Ví dụ:

\[
x=10^{-9},\qquad \hat{x}=2\times10^{-9}.
\]

Khi đó:

\[
E_{\mathrm{abs}}=10^{-9},
\qquad
E_{\mathrm{rel}}=1=100\%.
\]

Sai số tuyệt đối rất nhỏ theo thang đơn vị, nhưng kết quả gần đúng lớn gấp đôi giá trị đúng. Cần xem đại lượng nào có ý nghĩa trong ứng dụng trước khi đánh giá kết quả.

## 3. Cận sai số khi không biết giá trị chính xác

Trong tính toán thực tế, ta thường không biết \(x\) chính xác. Vì vậy, không thể trực tiếp tính \(|\hat{x}-x|\). Thay vào đó, ta có thể biết hoặc chứng minh một cận:

\[
\boxed{|\hat{x}-x|\leq\varepsilon.}
\]

Khi đó \(\varepsilon\) là **cận trên sai số tuyệt đối**.

Nếu còn biết \(|x|\geq m>0\), ta suy ra:

\[
E_{\mathrm{rel}}
=\frac{|\hat{x}-x|}{|x|}
\leq\frac{\varepsilon}{m}.
\]

Cận này hữu ích khi nghiệm đúng không được biết tường minh nhưng có thể chứng minh nó nằm ngoài một lân cận của 0.

### 3.1. Giá trị thật nằm trong một khoảng

Giả sử ta chỉ biết:

\[
x\in[a,b]
\]

và có kết quả gần đúng \(\hat{x}\). Cận sai số tuyệt đối là:

\[
\boxed{
E_{\mathrm{abs}}
\leq\max(|\hat{x}-a|,|\hat{x}-b|).
}
\]

Nếu \(\hat{x}\) là trung điểm của khoảng \([a,b]\), cận này bằng nửa độ rộng khoảng:

\[
E_{\mathrm{abs}}\leq\frac{b-a}{2}.
\]

Ví dụ, một phép đo được báo cáo là \(12.4\) với độ không đảm bảo do làm tròn là \(\pm0.05\). Ta có thể biểu diễn:

\[
x\in[12.35,12.45]
\]

theo quy ước làm tròn đến một chữ số thập phân, trừ các quy ước xử lý trường hợp đúng giữa hai mức. Khi đó cận sai số tuyệt đối xấp xỉ \(0.05\).

### 3.2. Sai số và độ không đảm bảo đo

Trong đo lường, **sai số** là độ lệch giữa kết quả và giá trị tham chiếu đúng; **độ không đảm bảo đo** mô tả mức độ nghi ngờ hoặc khoảng biến thiên gắn với kết quả đo. Hai khái niệm liên quan nhưng không đồng nhất.

Một phép đo có thể được báo cáo dưới dạng:

\[
x=12.40\pm0.03.
\]

Dấu \(\pm\) phải được hiểu theo quy ước của báo cáo: cận sai số, độ không đảm bảo chuẩn hay khoảng mở rộng. Cần nêu rõ ý nghĩa thay vì xem mọi ký hiệu \(\pm\) là cùng một loại bảo đảm.

## 4. So sánh sai số tuyệt đối và tương đối trong bài toán số

### 4.1. Sai số tuyệt đối phù hợp khi

- Dung sai được quy định theo đơn vị gốc.
- Giá trị đúng có thể bằng 0.
- Đại lượng có thang đo cố định và một mức lệch tuyệt đối đã đủ để đánh giá.
- Ta cần một cận trực tiếp cho độ lệch.

Ví dụ, một bộ điều khiển phải giữ nhiệt độ sai khác không quá \(0.2^\circ C\). Khi đó cận sai số tuyệt đối là tiêu chí tự nhiên.

### 4.2. Sai số tương đối phù hợp khi

- So sánh độ chính xác giữa các giá trị có độ lớn khác nhau.
- Quan tâm tỷ lệ sai lệch so với giá trị thật.
- Kiểm tra độ chính xác tương đối của một phép tính.
- Đặt tiêu chí dừng theo tỷ lệ thay đổi.

Ví dụ, sai số 1 đơn vị trong phép tính giá trị \(10^6\) có ý nghĩa khác sai số 1 đơn vị trong phép tính giá trị 2.

### 4.3. Có thể cần kết hợp hai tiêu chí

Một điều kiện chấp nhận thường dùng là:

\[
|\hat{x}-x|
\leq \varepsilon_{\mathrm{abs}}
+\varepsilon_{\mathrm{rel}}|x|.
\]

Trong đó:

- \(\varepsilon_{\mathrm{abs}}\) kiểm soát sai số khi giá trị gần 0.
- \(\varepsilon_{\mathrm{rel}}\) kiểm soát sai số theo quy mô đại lượng.

Trong chương trình, nếu không biết \(x\), một phép so sánh có thể dùng thang đo của hai giá trị gần đúng, nhưng phải nêu rõ quy ước và cẩn thận khi cả hai gần 0.

## 5. Số chữ số có nghĩa

**Chữ số có nghĩa** (significant digits hoặc significant figures) là các chữ số thể hiện độ chính xác của một số theo cách ghi và quy tắc làm tròn.

Với một số thập phân khác 0, có thể viết ở dạng khoa học:

\[
x=\pm m\times10^e,
\qquad 1\leq |m|<10.
\]

Các chữ số trong phần định trị \(m\) là những chữ số có nghĩa. Dạng khoa học giúp xác định rõ số chữ số có nghĩa, đặc biệt với các số có nhiều số 0 ở đầu hoặc cuối.

### 5.1. Quy tắc nhận diện chữ số có nghĩa

- Các chữ số khác 0 luôn có nghĩa.
- Số 0 nằm giữa hai chữ số khác 0 có nghĩa.
- Các số 0 đứng trước chữ số khác 0 đầu tiên không có nghĩa; chúng chỉ xác định vị trí dấu thập phân.
- Các số 0 ở cuối phần thập phân có nghĩa nếu được ghi để thể hiện độ chính xác.
- Các số 0 ở cuối một số nguyên không có dấu thập phân có thể gây mơ hồ; nên dùng dạng khoa học để nói rõ.

Ví dụ:

| Cách viết | Số chữ số có nghĩa | Giải thích |
|---|---:|---|
| \(0.00450\) | 3 | Hai số 0 đầu không có nghĩa; 4, 5 và số 0 cuối có nghĩa |
| \(105.0\) | 4 | Số 0 ở giữa và số 0 sau dấu thập phân đều có nghĩa |
| \(7.020\) | 4 | Số 0 giữa và số 0 cuối có nghĩa |
| \(3.4\times10^5\) | 2 | Phần định trị có hai chữ số |
| \(3.400\times10^5\) | 4 | Phần định trị có bốn chữ số |
| \(1500\) | Mơ hồ | Không rõ các số 0 cuối có biểu thị độ chính xác hay chỉ là vị trí |

### 5.2. Chữ số có nghĩa khác số chữ số sau dấu thập phân

- \(123.45\) có 5 chữ số có nghĩa và 2 chữ số sau dấu thập phân.
- \(0.0012345\) cũng có 5 chữ số có nghĩa nhưng có 7 chữ số sau dấu thập phân.
- \(12300\) có thể được hiểu theo nhiều cách nếu không ghi rõ độ chính xác.

Vì vậy, không thể xác định số chữ số có nghĩa chỉ bằng cách đếm chữ số sau dấu phẩy.

## 6. Làm tròn đến n chữ số có nghĩa

Để làm tròn một số thập phân đến \(n\) chữ số có nghĩa:

1. Bỏ qua các số 0 ở đầu.
2. Xác định chữ số có nghĩa thứ \(n\).
3. Xem chữ số ngay sau nó.
4. Nếu chữ số tiếp theo từ 5 đến 9, tăng chữ số giữ lại cuối cùng lên 1; nếu từ 0 đến 4, giữ nguyên.
5. Xử lý phần nhớ nếu chữ số cuối là 9.
6. Giữ số 0 cuối cần thiết để thể hiện đúng số chữ số có nghĩa.

Quy tắc trên mô tả cách làm tròn gần nhất phổ biến. Một số hệ thống dùng quy tắc khác cho trường hợp đúng giữa hai mức, chẳng hạn làm tròn về số chẵn gần nhất.

### 6.1. Ví dụ làm tròn

| Số ban đầu | Số chữ số có nghĩa cần giữ | Kết quả |
|---:|---:|---:|
| 12345.6 | 4 | \(1.235\times10^4\) |
| 0.00456789 | 3 | 0.00457 |
| 98.765 | 3 | 98.8 |
| 9.996 | 3 | 10.0 |
| 0.00081234 | 2 | \(8.1\times10^{-4}\) |

Ở ví dụ \(9.996\), làm tròn đến ba chữ số có nghĩa tạo ra \(10.0\). Cách ghi \(10.0\) thể hiện ba chữ số có nghĩa; viết đơn giản là \(10\) sẽ không cho biết rõ ý định về độ chính xác.

### 6.2. Làm tròn một giá trị gần đúng có thể làm thay đổi sai số

Giả sử giá trị chính xác là:

\[
x=12.34567.
\]

Làm tròn đến bốn chữ số có nghĩa cho:

\[
\hat{x}=12.35.
\]

Sai số tuyệt đối:

\[
E_{\mathrm{abs}}=|12.35-12.34567|=0.00433.
\]

Sai số tương đối:

\[
E_{\mathrm{rel}}
=\frac{0.00433}{12.34567}
\approx3.51\times10^{-4}.
\]

Số chữ số có nghĩa được giữ không trực tiếp cho biết sai số tuyệt đối; cần xét cả vị trí thập phân và quy mô số.

## 7. Liên hệ giữa số chữ số có nghĩa và sai số tương đối

Với quy tắc làm tròn gần nhất trong hệ thập phân, nếu một số khác 0 được làm tròn đến \(n\) chữ số có nghĩa, sai số tuyệt đối không vượt quá nửa đơn vị ở vị trí chữ số có nghĩa cuối cùng.

Nếu:

\[
x=m\times10^e,\qquad1\leq |m|<10,
\]

thì đơn vị của chữ số có nghĩa thứ \(n\) là \(10^{e-n+1}\). Do đó:

\[
E_{\mathrm{abs}}
\leq\frac12\,10^{e-n+1}.
\]

Vì \(|x|\geq10^e\), ta có cận tương đối:

\[
\begin{aligned}
E_{\mathrm{rel}}
&=\frac{E_{\mathrm{abs}}}{|x|}\\
&\leq
\frac{\frac12\,10^{e-n+1}}{10^e}\\
&=\frac12\,10^{1-n}.
\end{aligned}
\]

Vậy một điều kiện đủ thường dùng để nói kết quả đúng đến \(n\) chữ số có nghĩa là:

\[
\boxed{
E_{\mathrm{rel}}<\frac12\,10^{1-n}
=5\times10^{-n}.
}
\]

Cận này gắn với làm tròn gần nhất và cách biểu diễn chuẩn hóa. Với quy tắc cắt cụt, cận sai số có thể lớn gần gấp đôi:

\[
E_{\mathrm{rel}}<10^{1-n}.
\]

### 7.1. Bảng ngưỡng tham khảo

| Số chữ số có nghĩa \(n\) | Cận tương đối làm tròn gần nhất |
|---:|---:|
| 1 | \(5\times10^{-1}=0.5\) |
| 2 | \(5\times10^{-2}=0.05\) |
| 3 | \(5\times10^{-3}=0.005\) |
| 4 | \(5\times10^{-4}=0.0005\) |
| 5 | \(5\times10^{-5}=0.00005\) |
| 6 | \(5\times10^{-6}=0.000005\) |

Ví dụ, muốn bảo đảm đúng ít nhất 4 chữ số có nghĩa theo tiêu chí này, cần cận sai số tương đối nhỏ hơn \(5\times10^{-4}\).

### 7.2. Ví dụ kiểm tra số chữ số có nghĩa

Giả sử giá trị chính xác là \(x=250\), còn kết quả tính là \(\hat{x}=250.08\).

Ta có:

\[
E_{\mathrm{abs}}=0.08,
\]

\[
E_{\mathrm{rel}}=\frac{0.08}{250}=0.00032.
\]

Vì:

\[
0.00032<5\times10^{-4},
\]

kết quả thỏa điều kiện đủ để đúng 4 chữ số có nghĩa theo quy tắc làm tròn gần nhất. Nó cũng thỏa ngưỡng cho 3 chữ số có nghĩa.

## 8. Sai số làm tròn trong máy tính

Máy tính thường biểu diễn số thực bằng một số hữu hạn bit. Nhiều số thập phân không thể biểu diễn chính xác trong hệ nhị phân, nên giá trị được lưu là một số gần nhất có thể biểu diễn.

Ví dụ, phân số thập phân \(0.1\) có biểu diễn nhị phân tuần hoàn vô hạn. Trong định dạng dấu phẩy động nhị phân hữu hạn, nó phải được làm tròn.

Một mô hình thường dùng cho kết quả của một phép toán dấu phẩy động là:

\[
\boxed{
\operatorname{fl}(z)=z(1+\delta),
\qquad |\delta|\leq u,
}
\]

trong đó \(z\) là kết quả chính xác của phép toán, \(\operatorname{fl}(z)\) là kết quả máy và \(u\) là **đơn vị làm tròn** (unit roundoff).

Mô hình này áp dụng khi kết quả nằm trong vùng số chuẩn hóa, phép toán được làm tròn theo quy tắc đã giả định và không có tràn số hay hụt số làm thay đổi hành vi.

### 8.1. Đơn vị làm tròn và độ chính xác máy

Với hệ cơ số \(\beta\) và \(t\) chữ số trong phần định trị, làm tròn gần nhất có cận điển hình:

\[
\boxed{u=\frac12\beta^{1-t}.}
\]

Nếu cắt cụt thay vì làm tròn gần nhất, cận tương ứng có thể là:

\[
u_{\mathrm{chop}}=\beta^{1-t}.
\]

Trong số học nhị phân IEEE 754 với \(p\) bit chính xác trong phần định trị, unit roundoff chuẩn cho làm tròn gần nhất là:

\[
u=2^{-p}.
\]

Cần phân biệt unit roundoff với epsilon máy theo một số thư viện. Trong hệ nhị phân có \(p\) bit phần định trị, khoảng cách từ 1 đến số máy kế tiếp lớn hơn 1 thường là:

\[
\varepsilon_{\mathrm{mach}}=2^{1-p}=2u.
\]

Tên gọi trong phần mềm có thể khác nhau; khi dùng một hằng số máy, cần kiểm tra định nghĩa của thư viện.

### 8.2. Sai số biểu diễn và sai số thuật toán

- **Sai số biểu diễn** xuất hiện khi giá trị đầu vào không thể lưu chính xác trong định dạng số máy.
- **Sai số làm tròn phép toán** xuất hiện sau các phép cộng, nhân, chia hoặc phép toán khác.
- **Sai số thuật toán** có thể tích lũy từ nhiều bước tính toán và từ cách thiết kế phương pháp.

Một kết quả có thể sai do dữ liệu đầu vào đã gần đúng, do từng phép toán làm tròn hoặc do thuật toán khuếch đại nhiễu.

## 9. Lan truyền sai số qua phép toán

Giả sử:

\[
\hat{x}=x+\Delta x,\qquad
\hat{y}=y+\Delta y.
\]

Các sai số đầu vào có thể ảnh hưởng đến kết quả sau khi thực hiện phép toán.

### 9.1. Phép cộng

Ta có:

\[
\hat{x}+\hat{y}=(x+y)+(\Delta x+\Delta y).
\]

Sai số tuyệt đối của tổng trước khi tính thêm làm tròn là:

\[
\boxed{
|\Delta(x+y)|
\leq|\Delta x|+|\Delta y|.
}
\]

Nếu hai sai số có dấu ngược nhau, chúng có thể triệt tiêu; nhưng khi cần bảo đảm an toàn, ta dùng cận tổng trị tuyệt đối.

### 9.2. Phép trừ và triệt tiêu số có nghĩa

Với hiệu:

\[
\hat{x}-\hat{y}
=(x-y)+(\Delta x-\Delta y).
\]

Cận sai số tuyệt đối vẫn là:

\[
|\Delta(x-y)|\leq|\Delta x|+|\Delta y|.
\]

Tuy nhiên, nếu \(x\) và \(y\) rất gần nhau, \(|x-y|\) nhỏ. Sai số tuyệt đối đầu vào có thể trở thành sai số tương đối rất lớn của hiệu. Hiện tượng này liên quan đến **triệt tiêu số có nghĩa** (cancellation).

Ví dụ:

\[
x=1.23456,\qquad y=1.23455.
\]

Hiệu chính xác là:

\[
x-y=0.00001.
\]

Nếu mỗi số đầu vào đã có sai số tuyệt đối khoảng \(0.000005\), thì sai số của hiệu có thể cùng cỡ với chính hiệu. Nhiều chữ số có nghĩa của kết quả bị mất dù hai số đầu vào trông khá chính xác.

### 9.3. Phép nhân

Ta có:

\[
\begin{aligned}
\hat{x}\hat{y}
&=(x+\Delta x)(y+\Delta y)\\
&=xy+x\Delta y+y\Delta x+\Delta x\Delta y.
\end{aligned}
\]

Vì vậy sai số tuyệt đối là:

\[
\Delta(xy)
=x\Delta y+y\Delta x+\Delta x\Delta y.
\]

Nếu \(x,y\ne0\), đặt sai số tương đối có dấu:

\[
\delta_x=\frac{\Delta x}{x},\qquad
\delta_y=\frac{\Delta y}{y},
\]

thì:

\[
\frac{\hat{x}\hat{y}-xy}{xy}
=
\delta_x+\delta_y+\delta_x\delta_y.
\]

Khi sai số nhỏ, số hạng tích thường nhỏ hơn bậc đầu, nên sai số tương đối của tích xấp xỉ tổng hai sai số tương đối có dấu.

### 9.4. Phép chia

Giả sử \(y\ne0\) và \(|\Delta y|<|y|\), khi đó mẫu số gần đúng không bằng 0. Ta có:

\[
\frac{\hat{x}}{\hat{y}}
=
\frac{x(1+\delta_x)}{y(1+\delta_y)}.
\]

Sai số tương đối có dấu của thương là:

\[
\frac{\hat{x}/\hat{y}-x/y}{x/y}
=
\frac{1+\delta_x}{1+\delta_y}-1
=
\frac{\delta_x-\delta_y}{1+\delta_y}.
\]

Với \(|\delta_y|\) nhỏ, sai số tương đối của thương xấp xỉ \(\delta_x-\delta_y\). Nếu mẫu số rất gần 0, thương có thể rất nhạy với nhiễu.

## 10. Lan truyền sai số qua hàm khả vi

Giả sử đầu vào \(x\) bị nhiễu một lượng nhỏ \(\Delta x\), và \(f\) khả vi tại \(x\). Xấp xỉ Taylor bậc nhất:

\[
f(x+\Delta x)
\approx f(x)+f'(x)\Delta x.
\]

Do đó sai số tuyệt đối đầu ra xấp xỉ:

\[
\boxed{
|\Delta f|\approx|f'(x)|\,|\Delta x|.
}
\]

Nếu \(x\ne0\) và \(f(x)\ne0\), sai số tương đối xấp xỉ:

\[
\frac{|\Delta f|}{|f(x)|}
\approx
\left|\frac{xf'(x)}{f(x)}\right|
\frac{|\Delta x|}{|x|}.
\]

Đại lượng:

\[
\boxed{
\kappa_{\mathrm{rel}}(x)
=
\left|\frac{xf'(x)}{f(x)}\right|
}
\]

là số điều kiện tương đối cục bộ của bài toán \(f\) tại \(x\), khi các đại lượng khác 0.

Nếu \(\kappa_{\mathrm{rel}}\) lớn, một sai số tương đối nhỏ ở đầu vào có thể tạo sai số tương đối lớn ở đầu ra.

### 10.1. Ví dụ hàm bình phương

Với:

\[
f(x)=x^2,
\]

ta có:

\[
f'(x)=2x.
\]

Vì vậy:

\[
\kappa_{\mathrm{rel}}(x)
=\left|\frac{x(2x)}{x^2}\right|=2
\]

với \(x\ne0\). Sai số tương đối nhỏ ở đầu vào được khuếch đại xấp xỉ hai lần ở đầu ra.

### 10.2. Ví dụ hàm nghịch đảo

Với:

\[
f(x)=\frac1x,
\]

ta có:

\[
f'(x)=-\frac1{x^2}.
\]

Suy ra:

\[
\kappa_{\mathrm{rel}}(x)
=\left|\frac{x(-1/x^2)}{1/x}\right|=1.
\]

Với \(x\ne0\), sai số tương đối đầu vào nhỏ được truyền sang đầu ra với cùng cấp độ ở xấp xỉ bậc nhất.

## 11. Độ chính xác của bài toán và độ ổn định của thuật toán

Hai khái niệm cần phân biệt:

- **Điều kiện của bài toán** (conditioning) mô tả mức độ đầu ra nhạy với thay đổi nhỏ ở dữ liệu đầu vào.
- **Độ ổn định của thuật toán** (stability) mô tả thuật toán có kiểm soát tốt sai số trong quá trình tính toán hay không.

Một bài toán có điều kiện xấu có thể nhạy với dữ liệu đầu vào ngay cả khi dùng thuật toán ổn định. Ngược lại, một bài toán có điều kiện tốt vẫn có thể cho kết quả kém nếu thuật toán không ổn định.

### 11.1. Ví dụ triệt tiêu

Xét biểu thức:

\[
f(x)=\sqrt{x+1}-\sqrt{x}
\]

với \(x\) rất lớn. Hai căn bậc hai gần nhau, nên phép trừ có thể làm mất nhiều chữ số có nghĩa.

Ta biến đổi đại số:

\[
\begin{aligned}
f(x)
&=\frac{(\sqrt{x+1}-\sqrt{x})(\sqrt{x+1}+\sqrt{x})}
{\sqrt{x+1}+\sqrt{x}}\\
&=\frac1{\sqrt{x+1}+\sqrt{x}}.
\end{aligned}
\]

Biểu thức tương đương thứ hai tránh phép trừ hai số gần nhau và thường ổn định số hơn khi \(x\) lớn.

Bài học: cùng một hàm toán học có thể có nhiều biểu thức tính toán tương đương, nhưng độ nhạy với sai số làm tròn của chúng khác nhau.

## 12. Tiêu chí sai số và điều kiện dừng thuật toán

Trong thuật toán lặp, nghiệm chính xác thường chưa biết nên ta không thể tính trực tiếp sai số thật. Ta thường dùng **sai số ước lượng** giữa hai lần lặp liên tiếp.

Nếu \(x_k\) và \(x_{k+1}\) là hai xấp xỉ liên tiếp, sai khác tuyệt đối là:

\[
d_k=|x_{k+1}-x_k|.
\]

Sai khác tương đối ước lượng có thể định nghĩa:

\[
r_k=
\frac{|x_{k+1}-x_k|}
{|x_{k+1}|}
\]

nếu \(x_{k+1}\ne0\).

Một tiêu chí dừng kết hợp thường dùng:

\[
\boxed{
|x_{k+1}-x_k|
\leq
\varepsilon_{\mathrm{abs}}
+
\varepsilon_{\mathrm{rel}}|x_{k+1}|.
}
\]

Tiêu chí này kiểm soát thay đổi giữa hai lần lặp, không tự động chứng minh sai số so với nghiệm thật nhỏ hơn ngưỡng đó. Để có bảo đảm sai số thật, cần thêm phân tích hội tụ hoặc một cận sai số phù hợp.

### 12.1. Ví dụ tiêu chí dừng

Giả sử:

\[
x_k=2.7180,\qquad x_{k+1}=2.7183,
\]

và chọn:

\[
\varepsilon_{\mathrm{abs}}=10^{-5},
\qquad
\varepsilon_{\mathrm{rel}}=10^{-4}.
\]

Sai khác tuyệt đối:

\[
d_k=0.0003.
\]

Ngưỡng cho phép:

\[
10^{-5}+10^{-4}(2.7183)=0.00028183.
\]

Vì \(0.0003>0.00028183\), điều kiện dừng chưa đạt.

Nếu lần tiếp theo cho \(x_{k+2}=2.71828\), sai khác mới:

\[
|2.71828-2.7183|=0.00002.
\]

Ngưỡng:

\[
10^{-5}+10^{-4}(2.71828)=0.000281828.
\]

Điều kiện dừng đạt ở bước này. Kết luận chính xác là hai xấp xỉ liên tiếp đã đủ gần theo tiêu chí đã chọn; muốn khẳng định sai số so với nghiệm thật, cần một lập luận bổ sung.

## 13. Cài đặt tính sai số

Có thể viết các hàm nhỏ để tính sai số tuyệt đối, tương đối và số chữ số có nghĩa được bảo đảm theo ngưỡng làm tròn gần nhất.

### 13.1. Mã Python

~~~python
def absolute_error(approx, exact):
    return abs(approx - exact)


def relative_error(approx, exact):
    if exact == 0:
        raise ValueError("relative error is undefined when exact is zero")
    return abs(approx - exact) / abs(exact)


def percent_error(approx, exact):
    return 100.0 * relative_error(approx, exact)


def guaranteed_significant_digits(approx, exact):
    """
    Return the largest n for which
    relative error < 0.5 * 10**(1-n).
    This criterion assumes decimal rounding-to-nearest.
    """
    if exact == 0:
        raise ValueError("significant-digit relative criterion needs nonzero exact value")

    rel = relative_error(approx, exact)
    if rel == 0:
        return None  # exact equality: no finite upper limit

    n = 0
    while rel < 0.5 * 10 ** (1 - (n + 1)):
        n += 1
    return n


x = 12.34567
x_hat = 12.35

print("Absolute error:", absolute_error(x_hat, x))
print("Relative error:", relative_error(x_hat, x))
print("Percent error:", percent_error(x_hat, x))
print("Guaranteed significant digits:",
      guaranteed_significant_digits(x_hat, x))
~~~

Hàm cuối dùng cận tương đối đủ để bảo đảm số chữ số có nghĩa theo quy tắc làm tròn gần nhất; nó không thay thế quy tắc làm tròn của một hệ thống đo lường cụ thể. Trong chương trình thực tế, cần cân nhắc sai số dấu phẩy động khi tính chính các đại lượng sai số.

### 13.2. Kiểm tra gần bằng nhau trong chương trình

So sánh số thực bằng phép bằng tuyệt đối thường không phù hợp khi kết quả được tạo ra bởi các phép tính dấu phẩy động. Thay vào đó, có thể dùng:

\[
|a-b|\leq\text{atol}+\text{rtol}\cdot|b|.
\]

Trong đó atol là dung sai tuyệt đối và rtol là dung sai tương đối. Một số thư viện dùng thang đo đối xứng hơn, chẳng hạn chuẩn hóa theo \(\max(|a|,|b|)\). Cần đọc đúng quy ước của hàm so sánh đang dùng.

## 14. Những lỗi thường gặp

**Nhầm sai số tuyệt đối với sai số tương đối.** Sai số tuyệt đối có đơn vị; sai số tương đối là tỷ lệ không đơn vị.

**Chia cho giá trị gần đúng thay vì giá trị chính xác mà không nêu quy ước.** Định nghĩa chuẩn dùng \(|x|\) ở mẫu. Khi \(x\) chưa biết, cần gọi rõ đó là sai số tương đối ước lượng hoặc một tiêu chí thay thế.

**Tính sai số tương đối khi giá trị đúng bằng 0.** Phép chia cho 0 không xác định; dùng sai số tuyệt đối hoặc thang chuẩn khác.

**Cho rằng cùng sai số tuyệt đối nghĩa là cùng độ chính xác.** Sai số 1 trên giá trị 1000 khác rất xa sai số 1 trên giá trị 2.

**Đếm các số 0 ở đầu thành chữ số có nghĩa.** Trong \(0.00045\), chỉ có hai chữ số có nghĩa.

**Bỏ số 0 cuối thể hiện độ chính xác.** \(2.50\) thể hiện ba chữ số có nghĩa, trong khi \(2.5\) thể hiện hai chữ số theo cách ghi thông thường.

**Nhầm chữ số có nghĩa với chữ số thập phân.** Hai số có cùng số chữ số có nghĩa có thể có số chữ số sau dấu thập phân rất khác nhau.

**Báo cáo quá nhiều chữ số.** Một kết quả in ra 15 chữ số không có nghĩa dữ liệu hoặc thuật toán chính xác đến 15 chữ số.

**Cộng sai số có dấu khi cần cận an toàn.** Sai số có thể triệt tiêu trong một trường hợp cụ thể, nhưng cận tổng quát thường dùng tổng các trị tuyệt đối.

**Bỏ qua triệt tiêu số có nghĩa.** Trừ hai số gần nhau có thể làm sai số tương đối của kết quả tăng mạnh.

**Đồng nhất sai số lặp nhỏ với sai số nghiệm nhỏ.** Hai lần lặp gần nhau chưa chắc đã gần nghiệm thật nếu thuật toán chưa hội tụ hoặc đang dừng ở vùng phẳng.

**Nhầm điều kiện bài toán với độ ổn định thuật toán.** Bài toán nhạy với đầu vào và thuật toán khuếch đại sai số là hai nguồn vấn đề khác nhau.

**Bỏ qua tràn số và hụt số.** Mô hình sai số tương đối đơn giản của dấu phẩy động có thể không áp dụng khi kết quả vượt phạm vi biểu diễn hoặc rơi vào vùng số dưới chuẩn.

## 15. Quy trình đánh giá sai số và báo cáo kết quả

Khi nhận một kết quả tính toán hoặc đo lường, hãy thực hiện:

1. **Xác định giá trị tham chiếu.** Nêu rõ giá trị chính xác, giá trị chuẩn hoặc khoảng chứa giá trị thật.
2. **Xác định quy ước sai số.** Dùng sai số có dấu, sai số tuyệt đối, tương đối hay phần trăm.
3. **Kiểm tra mẫu số.** Nếu giá trị đúng bằng 0 hoặc gần 0, tránh dùng sai số tương đối thông thường mà không giải thích.
4. **Tính hoặc chứng minh cận sai số.** Phân biệt sai số thực đã biết với cận bảo đảm.
5. **Xác định số chữ số có nghĩa.** Dùng dạng khoa học để làm rõ các số 0 cuối.
6. **Làm tròn nhất quán.** Không giữ chữ số vượt quá mức được dữ liệu hỗ trợ.
7. **Xem xét lan truyền sai số.** Phân tích các phép toán và hàm có thể khuếch đại sai số.
8. **Kiểm tra độ nhạy và ổn định.** Phân biệt bài toán điều kiện xấu với thuật toán không ổn định.
9. **Chọn tiêu chí dừng.** Dùng cả dung sai tuyệt đối và tương đối khi quy mô kết quả thay đổi.
10. **Báo cáo đầy đủ.** Ghi giá trị, đơn vị, số chữ số có nghĩa, sai số hoặc độ không đảm bảo và giả định liên quan.

## 16. Bài tập tự kiểm tra

**Bài 1 — Sai số tuyệt đối.** Giá trị chính xác là 25.0, giá trị gần đúng là 24.7. Tính sai số có dấu và sai số tuyệt đối.

**Bài 2 — Sai số tương đối.** Với dữ liệu bài 1, tính sai số tương đối và sai số phần trăm.

**Bài 3 — So sánh thước đo.** Hai phép đo có sai số tuyệt đối bằng 0.5. Giá trị chính xác lần lượt là 10 và 1000. Tính sai số tương đối và giải thích phép đo nào chính xác hơn theo tỷ lệ.

**Bài 4 — Giá trị đúng bằng 0.** Một nghiệm chính xác bằng 0, thuật toán trả về \(10^{-7}\). Có thể tính sai số tương đối chuẩn không? Nên báo cáo đại lượng nào?

**Bài 5 — Số chữ số có nghĩa.** Đếm số chữ số có nghĩa của các số: \(0.003040\), \(120.50\), \(7.001\), \(5.0\times10^3\).

**Bài 6 — Làm tròn.** Làm tròn \(0.00987654\) đến 3 chữ số có nghĩa.

**Bài 7 — Cận số chữ số có nghĩa.** Muốn bảo đảm đúng 5 chữ số có nghĩa theo tiêu chí làm tròn gần nhất, sai số tương đối phải nhỏ hơn ngưỡng nào?

**Bài 8 — Sai số tổng.** Hai số có sai số tuyệt đối không vượt quá 0.01 và 0.02. Hãy cho cận trên sai số tuyệt đối của tổng trước khi xét làm tròn phép cộng.

**Bài 9 — Sai số tương đối của tích.** Hai đầu vào có sai số tương đối có dấu lần lượt là \(0.001\) và \(-0.002\). Tính sai số tương đối có dấu chính xác của tích trước khi xét làm tròn phép nhân.

**Bài 10 — Triệt tiêu.** Giải thích vì sao phép trừ hai số gần bằng nhau có thể làm sai số tương đối của kết quả lớn dù sai số tuyệt đối đầu vào nhỏ.

**Bài 11 — Số điều kiện.** Với \(f(x)=x^3\), tính số điều kiện tương đối cục bộ tại \(x\ne0\). Sai số tương đối đầu vào nhỏ được khuếch đại xấp xỉ bao nhiêu lần?

**Bài 12 — Điều kiện dừng.** Cho \(x_k=5.0000\), \(x_{k+1}=5.0004\), \(\varepsilon_{\mathrm{abs}}=10^{-4}\), \(\varepsilon_{\mathrm{rel}}=10^{-4}\). Kiểm tra điều kiện:
\[
|x_{k+1}-x_k|
\leq\varepsilon_{\mathrm{abs}}+\varepsilon_{\mathrm{rel}}|x_{k+1}|.
\]

**Đáp án gợi ý:**

1. \(e=24.7-25.0=-0.3\); \(E_{\mathrm{abs}}=0.3\).
2. \(E_{\mathrm{rel}}=0.3/25=0.012\); sai số phần trăm là 1.2%.
3. Với giá trị 10: \(0.5/10=5\%\). Với giá trị 1000: \(0.5/1000=0.05\%\). Phép đo thứ hai chính xác hơn theo tỷ lệ.
4. Không, vì mẫu số bằng 0. Báo cáo sai số tuyệt đối \(10^{-7}\), hoặc dùng thang chuẩn khác nếu bài toán quy định.
5. \(0.003040\): 4; \(120.50\): 5; \(7.001\): 4; \(5.0\times10^3\): 2.
6. \(0.00988\).
7. \(5\times10^{-5}=0.00005\).
8. Không vượt quá \(0.01+0.02=0.03\).
9. \(\delta=\delta_x+\delta_y+\delta_x\delta_y=0.001-0.002-0.000002=-0.001002\), tức \(-0.1002\%\).
10. Hiệu thật nhỏ nên cùng một sai số tuyệt đối chiếm tỷ lệ lớn hơn nhiều so với hiệu; các chữ số đầu có thể triệt tiêu.
11. \(\kappa_{\mathrm{rel}}=|x(3x^2)/x^3|=3\). Sai số tương đối đầu vào được khuếch đại xấp xỉ 3 lần.
12. Vế trái \(=0.0004\). Vế phải \(=0.0001+0.0001(5.0004)=0.00060004\). Vì \(0.0004\leq0.00060004\), điều kiện dừng đạt.

## 17. Kết luận học tập

Với giá trị chính xác \(x\) và giá trị gần đúng \(\hat{x}\), sai số tuyệt đối và sai số tương đối là:

\[
E_{\mathrm{abs}}=|\hat{x}-x|,
\qquad
E_{\mathrm{rel}}=\frac{|\hat{x}-x|}{|x|}
\quad(x\ne0).
\]

Sai số tuyệt đối đo độ lệch theo đơn vị gốc; sai số tương đối đo độ lệch so với quy mô của giá trị đúng. Khi \(x=0\), cần dùng sai số tuyệt đối hoặc một thang chuẩn được xác định rõ.

Số chữ số có nghĩa thể hiện độ chính xác trong cách ghi số. Với làm tròn gần nhất trong hệ thập phân, điều kiện đủ thường dùng để bảo đảm \(n\) chữ số có nghĩa là:

\[
E_{\mathrm{rel}}<5\times10^{-n}.
\]

Trong máy tính, sai số biểu diễn và sai số làm tròn phát sinh do độ chính xác hữu hạn. Sai số có thể lan truyền qua các phép toán, tăng mạnh khi trừ hai số gần nhau hoặc khi bài toán nhạy với dữ liệu đầu vào. Vì vậy, đánh giá một kết quả cần xét cả sai số, số chữ số có nghĩa, điều kiện của bài toán và độ ổn định của thuật toán.

Trong khoa học máy tính, các khái niệm này hỗ trợ kiểm tra kết quả số, chọn ngưỡng dừng, phân tích thuật toán và báo cáo kết quả đo lường. Hãy nêu rõ thước đo sai số, đơn vị, quy tắc làm tròn và giả định trước khi kết luận một kết quả đủ chính xác.
