# Làm tròn, mất chữ số và hiện tượng triệt tiêu

Máy tính lưu trữ số hữu hạn bằng một số bit, trong khi nhiều số thực cần vô hạn chữ số để biểu diễn chính xác. Vì vậy, kết quả tính toán thường là một giá trị gần đúng. Sai số làm tròn ở từng phép toán có thể tích lũy, và một phép trừ hai giá trị gần bằng nhau có thể làm các chữ số có nghĩa bị mất khỏi kết quả.

Hiện tượng này xuất hiện trong mô phỏng khoa học, đồ họa, xử lý tín hiệu, thống kê và thuật toán học máy. Để viết chương trình số đáng tin cậy, cần hiểu cách biểu diễn dấu phẩy động, phân biệt sai số làm tròn với sai số do bài toán nhạy cảm, nhận diện phép triệt tiêu và chọn cách biến đổi đại số ổn định hơn.

## 1. Vì sao máy tính phải làm tròn?

Tập số thực \(\mathbb{R}\) chứa vô hạn giá trị. Một kiểu số dấu phẩy động chỉ có số bit hữu hạn, nên nó biểu diễn được một tập hữu hạn các giá trị. Khi kết quả toán học không nằm đúng trong tập giá trị biểu diễn được, hệ thống phải chọn một số máy gần đó theo quy tắc làm tròn.

Ví dụ, phân số:

\[
\frac{1}{3}=0.333333333\ldots
\]

có biểu diễn thập phân vô hạn tuần hoàn. Tương tự, số thập phân \(0.1\) không có biểu diễn nhị phân hữu hạn. Khi lưu trong kiểu dấu phẩy động nhị phân, máy tính phải dùng một giá trị gần \(0.1\).

Vì vậy, phép tính trên máy thường thực hiện trên các giá trị gần đúng. Kết quả có thể khác kết quả toán học chính xác một lượng nhỏ, dù mã nguồn trông hoàn toàn hợp lý.

## 2. Biểu diễn dấu phẩy động

Một số dấu phẩy động nhị phân chuẩn hóa thường có dạng:

\[
x=(-1)^s(1.f)_2\,2^e,
\]

trong đó:

- \(s\) là bit dấu.
- \(f\) là phần phần trị (fraction/significand field).
- \(e\) là số mũ sau khi áp dụng độ lệch (bias).
- \((1.f)_2\) là phần trị ở hệ nhị phân.

Một định dạng dấu phẩy động chia số bit thành trường dấu, trường số mũ và trường phần trị. Số bit dành cho phần trị quyết định độ chính xác tương đối; số bit dành cho số mũ quyết định khoảng giá trị có thể biểu diễn.

### IEEE 754 binary64

Kiểu số thực dấu phẩy động thông dụng trong Python trên các nền tảng phổ biến thường dùng định dạng IEEE 754 binary64:

| Thành phần | Số bit |
|---|---:|
| Dấu | 1 |
| Số mũ | 11 |
| Phần trị lưu tường minh | 52 |
| Độ chính xác phần trị của số chuẩn hóa | 53 bit, tính cả bit 1 ẩn |

Binary64 có khoảng 15–17 chữ số thập phân có nghĩa. Đây là mức chính xác hữu ích cho nhiều ứng dụng, nhưng không có nghĩa mọi số thập phân gồm tối đa 17 chữ số đều được biểu diễn chính xác.

## 3. Làm tròn và sai số biểu diễn

Giả sử \(x\) là giá trị toán học cần biểu diễn và \(\operatorname{fl}(x)\) là giá trị dấu phẩy động được lưu. Sai số biểu diễn tuyệt đối:

\[
E_{\mathrm{abs}}=|\operatorname{fl}(x)-x|.
\]

Nếu \(x\neq0\), sai số tương đối:

\[
E_{\mathrm{rel}}
=\frac{|\operatorname{fl}(x)-x|}{|x|}.
\]

Sai số tuyệt đối đo độ lệch theo đơn vị của đại lượng. Sai số tương đối đo độ lệch so với độ lớn của giá trị thật. Một sai số tuyệt đối nhỏ có thể vẫn là sai số tương đối lớn nếu giá trị thật rất gần 0.

### Làm tròn đến số biểu diễn gần nhất

Với chế độ làm tròn gần nhất, hệ thống chọn số dấu phẩy động biểu diễn được gần kết quả chính xác nhất. IEEE 754 thường dùng quy tắc *round to nearest, ties to even*: nếu kết quả nằm đúng giữa hai số biểu diễn được, chọn số có bit cuối của phần trị chẵn.

Quy tắc này giúp tránh thiên lệch làm tròn có hệ thống khi xử lý nhiều phép tính. Tuy nhiên, nó không loại bỏ sai số biểu diễn.

### Ví dụ với số thập phân

Trong Python:

~~~python
print(0.1 + 0.2)
print(0.1 + 0.2 == 0.3)
~~~

Kết quả thường hiển thị gần 0.30000000000000004 và phép so sánh bằng cho kết quả False. Nguyên nhân là các giá trị 0.1, 0.2 và 0.3 đều được xấp xỉ trong hệ nhị phân; phép cộng làm tròn kết quả của các giá trị đã xấp xỉ đó.

Khi so sánh số thực, thường nên dùng sai số dung sai:

~~~python
def nearly_equal(a, b, abs_tol=1e-12, rel_tol=1e-9):
    return abs(a - b) <= max(
        abs_tol,
        rel_tol * max(abs(a), abs(b))
    )


print(nearly_equal(0.1 + 0.2, 0.3))
~~~

Giá trị dung sai cần được chọn theo đơn vị, thang đo và yêu cầu của bài toán. Không có một ngưỡng duy nhất phù hợp cho mọi chương trình.

## 4. Sai số đơn vị và machine epsilon

Với số dấu phẩy động chuẩn hóa, khoảng cách giữa hai số biểu diễn kề nhau phụ thuộc độ lớn của số. Gần 1, khoảng cách giữa 1 và số kế tiếp lớn hơn 1 trong binary64 là:

\[
\varepsilon_{\mathrm{machine}}=2^{-52}
\approx2.220446049250313\times10^{-16}.
\]

Trong phân tích sai số, **unit roundoff** của phép làm tròn gần nhất binary64 thường được ký hiệu \(u\):

\[
u=2^{-53}\approx1.1102230246251565\times10^{-16}.
\]

Hai đại lượng thường bị gọi chung là machine epsilon trong các tài liệu khác nhau. Cần xem định nghĩa được dùng: khoảng cách từ 1 đến số biểu diễn kế tiếp là \(2^{-52}\), còn chặn sai số tương đối của một lần làm tròn gần nhất trong mô hình chuẩn là \(2^{-53}\).

Với một phép toán cơ bản \(\circ\), mô hình dấu phẩy động thường được viết:

\[
\operatorname{fl}(a\circ b)
=(a\circ b)(1+\delta),\qquad |\delta|\leq u,
\]

trong điều kiện kết quả là số chuẩn hóa, không tràn và không rơi vào vùng dưới chuẩn. Đây là mô hình sai số tương đối cục bộ; nó không có nghĩa sai số tổng của một chuỗi phép toán luôn bị chặn bởi u.

## 5. Tràn số, hụt số và số dưới chuẩn

Ngoài làm tròn thông thường, số dấu phẩy động còn có giới hạn về miền giá trị.

- **Tràn số (overflow):** kết quả có độ lớn vượt quá giá trị hữu hạn lớn nhất của định dạng. Với binary64, phép tính có thể cho \(+\infty\) hoặc \(-\infty\).
- **Hụt số (underflow):** kết quả quá nhỏ về độ lớn để biểu diễn như một số chuẩn hóa. Nó có thể trở thành số dưới chuẩn hoặc bị làm tròn về 0.
- **Số dưới chuẩn (subnormal):** các giá trị rất nhỏ gần 0 được biểu diễn với độ chính xác tuyệt đối giảm dần, giúp chuyển tiếp dần về 0 thay vì nhảy ngay từ số chuẩn hóa nhỏ nhất về 0.

Ví dụ:

~~~python
large = 1e308
print(large * 1e10)  # có thể thành inf

tiny = 1e-300
print(tiny * 1e-100)  # có thể bị làm tròn về 0
~~~

Khi kết quả tràn hoặc hụt số, mô hình sai số tương đối đơn giản ở phần trước không còn áp dụng trực tiếp. Chương trình cần kiểm tra miền giá trị và chọn cách tính phù hợp.

## 6. Mất chữ số có nghĩa

Một số gần đúng có thể được lưu với nhiều chữ số, nhưng không phải tất cả đều có độ tin cậy như nhau. **Chữ số có nghĩa** là các chữ số đóng góp vào độ chính xác của giá trị.

Khi thực hiện phép trừ hai số gần bằng nhau, các chữ số đầu của chúng có thể triệt tiêu. Kết quả có ít chữ số có nghĩa đáng tin cậy hơn so với từng toán hạng.

Ví dụ về độ chính xác của dữ liệu đo:

\[
a=9.87654,\qquad b=9.87651.
\]

Hiệu là:

\[
a-b=0.00003.
\]

Nếu mỗi số ban đầu chỉ đáng tin đến khoảng \(5\times10^{-6}\), sai số tuyệt đối của hiệu có thể cùng cấp với \(10^{-5}\) trong trường hợp xấu. So với kết quả \(3\times10^{-5}\), sai số tương đối có thể rất lớn. Các chữ số đầu của hai số đã triệt tiêu, làm phần thông tin còn lại trở nên nhạy với sai số đầu vào.

Mất chữ số có nghĩa không nhất thiết có nghĩa máy vừa làm tròn sai ở phép trừ cuối. Nhiều khi mỗi toán hạng đã chứa sai số từ bước trước; phép trừ làm sai số đó trở nên lớn so với kết quả nhỏ.

## 7. Hiện tượng triệt tiêu số học

**Triệt tiêu (cancellation)** xảy ra khi cộng hoặc trừ các đại lượng gần đối nhau hoặc gần bằng nhau, khiến kết quả nhỏ hơn nhiều so với từng toán hạng.

Ví dụ:

\[
(10^8+1)-10^8=1.
\]

Trong số học chính xác, kết quả bằng 1. Nhưng nếu \(10^8+1\) đã bị làm tròn thành \(10^8\) trong một định dạng hoặc quy trình tính có độ chính xác không đủ, phép trừ sau đó cho 0.

Một ví dụ trong binary64 là:

~~~python
x = 1e16
print((x + 1.0) - x)
~~~

Giá trị x + 1.0 có thể được làm tròn thành x vì khoảng cách giữa các số biểu diễn gần \(10^{16}\) lớn hơn 1. Phép trừ sau đó trả về 0, dù biểu thức toán học chính xác bằng 1.

### Triệt tiêu không phải lúc nào cũng tạo thêm sai số làm tròn ở phép trừ

Một điểm tinh tế: với hai số dấu phẩy động dương thỏa điều kiện của bổ đề Sterbenz:

\[
\frac{x}{2}\leq y\leq2x,
\]

phép trừ \(x-y\) có thể được thực hiện chính xác trong hệ dấu phẩy động nhị phân, nếu không gặp ngoại lệ dưới chuẩn. Điều này không khắc phục sai số đã có trong x và y trước phép trừ.

Vì thế, điều đáng lo thường là **độ nhạy của hiệu đối với sai số trong toán hạng**, chứ không đơn giản là máy luôn làm tròn sai ở lệnh trừ.

## 8. Điều kiện của phép trừ hai số gần nhau

Xét kết quả:

\[
r=a-b.
\]

Nếu a và b gần bằng nhau, \(|a-b|\) nhỏ trong khi \(|a|\) và \(|b|\) lớn. Sai số tuyệt đối nhỏ trong a hoặc b có thể trở thành sai số tương đối lớn trong r.

Một hệ số điều kiện tương đối đơn giản cho phép trừ là:

\[
\boxed{
\kappa_{\mathrm{sub}}
=\frac{|a|+|b|}{|a-b|}
}
\]

với \(a\neq b\). Khi a và b gần nhau, mẫu số nhỏ nên \(\kappa_{\mathrm{sub}}\) lớn.

Nếu mỗi toán hạng có sai số tương đối cỡ \(\epsilon\), sai số tương đối của hiệu trong trường hợp xấu có thể được khuếch đại theo cỡ:

\[
\kappa_{\mathrm{sub}}\epsilon.
\]

Đây là lý do phép trừ hai số gần nhau được xem là một phép toán có điều kiện kém. Kết quả có thể nhạy với những thay đổi rất nhỏ của đầu vào.

## 9. Ví dụ kinh điển: căn bậc hai gần 1

Xét biểu thức:

\[
f(x)=\sqrt{1+x}-1
\]

khi x dương rất nhỏ.

Về mặt đại số, có thể nhân cả tử và mẫu với biểu thức liên hợp:

\[
\begin{aligned}
\sqrt{1+x}-1
&=\frac{(\sqrt{1+x}-1)(\sqrt{1+x}+1)}
{\sqrt{1+x}+1}\\
&=\boxed{\frac{x}{\sqrt{1+x}+1}}.
\end{aligned}
\]

Hai biểu thức tương đương trong số học chính xác, nhưng có hành vi số khác nhau.

Nếu x rất nhỏ, \(\sqrt{1+x}\) gần 1. Biểu thức ban đầu trừ hai số gần bằng nhau. Trong binary64, với \(x=10^{-16}\), phép tính \(1+x\) có thể được làm tròn thành đúng 1, khiến biểu thức ban đầu trả về 0.

Biểu thức đã biến đổi:

\[
\frac{x}{\sqrt{1+x}+1}
\]

không trừ hai số gần bằng nhau. Mẫu số gần 2, nên kết quả vẫn giữ được cỡ \(x/2\).

~~~python
import math

x = 1e-16

naive = math.sqrt(1.0 + x) - 1.0
stable = x / (math.sqrt(1.0 + x) + 1.0)

print(naive)
print(stable)
~~~

Ví dụ minh họa một nguyên tắc quan trọng: khi một biểu thức chứa hiệu của hai giá trị gần nhau, hãy tìm một biểu thức đại số tương đương mà không tạo ra phép triệt tiêu.

## 10. Ví dụ: công thức nghiệm phương trình bậc hai

Phương trình:

\[
ax^2+bx+c=0,\qquad a\neq0
\]

có nghiệm theo công thức:

\[
x_{1,2}=\frac{-b\pm\sqrt{b^2-4ac}}{2a}.
\]

Nếu \(|b|\) lớn và \(\sqrt{b^2-4ac}\) gần bằng \(|b|\), một trong hai tử số có thể là hiệu của hai số gần bằng nhau. Nghiệm tương ứng dễ mất độ chính xác.

Một cách tính ổn định hơn là đặt:

\[
q=-\frac12\left(b+\operatorname{copysign}
(\sqrt{b^2-4ac},b)\right),
\]

trong đó \(\operatorname{copysign}(r,b)\) lấy độ lớn r và dấu của b. Sau đó tính:

\[
\boxed{x_1=\frac{q}{a},\qquad x_2=\frac{c}{q}}
\]

với các trường hợp đặc biệt như \(q=0\) cần được xử lý riêng.

Ý tưởng là chọn dấu để phép cộng trong q không triệt tiêu, rồi dùng tích hai nghiệm \(x_1x_2=c/a\) để tính nghiệm còn lại. Cách viết này thường giữ độ chính xác tốt hơn cho nghiệm nhỏ.

Trong triển khai thực tế, còn phải xét độ ổn định khi tính biệt thức \(b^2-4ac\), tràn số khi bình phương và trường hợp nghiệm kép. Có thể cần chuẩn hóa hệ số trước khi tính.

## 11. Hàm chuyên dụng giúp tránh triệt tiêu

Thư viện toán học thường cung cấp các hàm được thiết kế để tính chính xác hơn trong những miền dễ mất chữ số.

### expm1(x)

Biểu thức:

\[
e^x-1
\]

có thể bị triệt tiêu khi x gần 0 vì \(e^x\) gần 1. Hàm **expm1(x)** tính trực tiếp giá trị \(e^x-1\) với độ chính xác tốt hơn trong vùng này.

~~~python
import math

x = 1e-16
print(math.exp(x) - 1.0)
print(math.expm1(x))
~~~

### log1p(x)

Biểu thức:

\[
\ln(1+x)
\]

có thể mất độ chính xác khi x rất nhỏ vì phép cộng \(1+x\) có thể làm tròn thành 1. Hàm **log1p(x)** được thiết kế để tính \(\ln(1+x)\) chính xác hơn trong vùng x gần 0.

~~~python
import math

x = 1e-16
print(math.log(1.0 + x))
print(math.log1p(x))
~~~

Khi tính các biểu thức có cấu trúc đặc biệt, nên tìm hàm thư viện được thiết kế cho trường hợp đó thay vì ghép các phép toán cơ bản một cách ngây thơ. Ví dụ, các hàm tính hiệu logarit, hàm lượng giác gần 0 hoặc tổng bình phương có thể có cách cài đặt ổn định hơn.

## 12. Triệt tiêu trong tổng nhiều số

Triệt tiêu cũng xảy ra khi cộng một dãy số có độ lớn rất khác nhau hoặc có cả số dương và số âm.

Ví dụ toán học:

\[
10^{16}+1-10^{16}=1.
\]

Nếu máy tính cộng \(10^{16}+1\) trước và làm tròn kết quả thành \(10^{16}\), rồi trừ \(10^{16}\), kết quả có thể thành 0.

Đổi thứ tự cộng có thể giúp trong một số trường hợp nhưng không phải giải pháp tổng quát. Kết quả dấu phẩy động phụ thuộc thứ tự thực hiện, nên cần chọn thuật toán cộng phù hợp.

### Cộng theo cặp (pairwise summation)

Thay vì cộng tuần tự từ trái sang phải, chia dãy thành các nhóm, cộng từng nhóm rồi ghép các tổng. Cách này thường giảm độ sâu tích lũy sai số so với cộng tuần tự trên dãy dài, dù kết quả vẫn phụ thuộc thứ tự và dữ liệu.

### Cộng bù Kahan

Thuật toán Kahan duy trì một biến hiệu chỉnh để theo dõi phần nhỏ bị mất trong mỗi bước cộng:

~~~python
def kahan_sum(values):
    total = 0.0
    correction = 0.0

    for value in values:
        adjusted = value - correction
        updated = total + adjusted
        correction = (updated - total) - adjusted
        total = updated

    return total


values = [1e16, 1.0, 1.0, -1e16]
print(sum(values))
print(kahan_sum(values))
~~~

Kahan summation thường cải thiện độ chính xác của tổng nhiều số, nhưng không phải lời giải cho mọi bài toán số. Nó không khôi phục thông tin đã mất trước khi các giá trị được đưa vào thuật toán và không sửa được bài toán vốn có điều kiện kém.

## 13. Sai số của bài toán và độ ổn định của thuật toán

Khi một kết quả tính toán không chính xác, cần phân biệt hai nguyên nhân:

- **Điều kiện của bài toán (conditioning):** mức độ kết quả toán học thay đổi khi đầu vào thay đổi nhỏ.
- **Độ ổn định của thuật toán (stability):** mức độ thuật toán khuếch đại sai số làm tròn trong quá trình tính.

Một bài toán có điều kiện kém rất nhạy với dữ liệu đầu vào. Ngay cả thuật toán tốt cũng không thể bảo đảm kết quả chính xác cao nếu dữ liệu đầu vào không đủ chính xác.

Ngược lại, một bài toán có điều kiện tốt vẫn có thể cho kết quả sai nếu thuật toán không ổn định và tích lũy sai số quá lớn.

### Ví dụ về bài toán nhạy

Xét:

\[
r=a-b
\]

với a và b gần nhau. Hệ số điều kiện:

\[
\kappa_{\mathrm{sub}}
=\frac{|a|+|b|}{|a-b|}
\]

lớn, nên sai số nhỏ trong a và b có thể tạo sai số tương đối lớn trong r. Đây là vấn đề điều kiện của phép trừ.

### Ví dụ về thuật toán không ổn định

Nếu tính \(\sqrt{1+x}-1\) bằng cách tính căn rồi trừ 1 khi x rất nhỏ, biểu thức tính toán có thể mất thông tin do triệt tiêu. Dùng biểu thức liên hợp giúp thuật toán ổn định hơn cho miền đó.

| Khái niệm | Câu hỏi cần trả lời | Cách cải thiện |
|---|---|---|
| Điều kiện bài toán | Kết quả thật nhạy đến đâu với đầu vào? | Đo sai số đầu vào, chuẩn hóa mô hình, thu thập dữ liệu tốt hơn |
| Độ ổn định thuật toán | Thuật toán tạo và khuếch đại sai số số học thế nào? | Biến đổi công thức, dùng thuật toán ổn định, tăng độ chính xác khi phù hợp |
| Sai số làm tròn | Giá trị máy khác giá trị chính xác bao nhiêu? | Phân tích sai số, chọn định dạng và quy tắc tính phù hợp |

## 14. Khi nào nên dùng độ chính xác cao hơn?

Tăng độ chính xác có thể giúp giảm sai số làm tròn, nhưng không phải giải pháp đầu tiên cho mọi vấn đề.

Các lựa chọn gồm:

- Dùng binary64 thay cho binary32 nếu cần thêm chữ số có nghĩa.
- Dùng số thập phân chính xác (decimal) cho tiền tệ hoặc quy tắc nghiệp vụ thập phân.
- Dùng số nguyên có tỷ lệ (scaled integer) khi miền dữ liệu cho phép, chẳng hạn lưu số tiền theo đơn vị xu.
- Dùng số học độ chính xác tùy ý khi cần nhiều chữ số hơn định dạng cố định.
- Dùng thuật toán ổn định hơn trước khi tăng độ chính xác.

Ví dụ, nếu cần biểu diễn chính xác các phép cộng và trừ số tiền có hai chữ số thập phân, có thể lưu số tiền bằng số nguyên đơn vị nhỏ nhất thay vì dùng số nhị phân dấu phẩy động. Nếu cần tính hàm liên tục hoặc mô phỏng khoa học, kiểu decimal không nhất thiết là lựa chọn tốt nhất; binary floating point thường phù hợp hơn về hiệu năng và thư viện số.

Tăng độ chính xác cũng làm tăng bộ nhớ và thời gian tính toán. Nếu bài toán có điều kiện cực kém, thêm vài chữ số có thể chỉ trì hoãn việc mất chính xác.

## 15. Các kỹ thuật giảm mất chữ số

Khi thiết kế thuật toán số, có thể áp dụng các nguyên tắc:

1. **Tránh trừ hai giá trị gần nhau:** tìm biểu thức đại số tương đương ít triệt tiêu hơn.
2. **Dùng hàm chuyên dụng:** ưu tiên expm1, log1p hoặc hàm ổn định tương ứng khi đối số nhỏ.
3. **Chuẩn hóa thang đo:** đưa các đại lượng về cỡ hợp lý để tránh tràn, hụt và chênh lệch quá lớn.
4. **Cộng theo cấu trúc phù hợp:** dùng pairwise summation hoặc Kahan cho tổng dài khi cần.
5. **Tránh tính trung gian quá lớn hoặc quá nhỏ:** biến đổi công thức để giảm nguy cơ overflow và underflow.
6. **Không dùng kiểm tra bằng nhau tuyệt đối cho số thực:** dùng dung sai có cơ sở theo đơn vị và mục tiêu.
7. **So sánh với tham chiếu chính xác hơn:** dùng số học độ chính xác cao hoặc lời giải giải tích cho các ca kiểm thử nhỏ.
8. **Phân tích điều kiện:** nếu bài toán vốn nhạy, báo cáo độ bất định của đầu vào và giới hạn của kết quả.
9. **Giữ lại cấu trúc dữ liệu có ý nghĩa:** tránh làm tròn sớm hoặc chuyển kiểu nhiều lần khi chưa cần.

## 16. Kiểm thử và chẩn đoán sai số

Một thuật toán số nên được kiểm tra ở những trường hợp dễ phát sinh sai số, không chỉ ở dữ liệu thông thường.

Các nhóm kiểm thử hữu ích:

- Giá trị rất lớn và rất nhỏ.
- Hai giá trị gần bằng nhau.
- Đầu vào gần 0.
- Số âm và số dương có độ lớn gần nhau.
- Trường hợp kết quả đúng bằng 0 hoặc gần 0.
- Dãy số có độ lớn chênh lệch nhiều bậc.
- Giá trị gần biên overflow hoặc underflow.

Khi có nghiệm tham chiếu \(r_{\mathrm{ref}}\), có thể đo:

\[
E_{\mathrm{abs}}=|r-r_{\mathrm{ref}}|,
\qquad
E_{\mathrm{rel}}=
\frac{|r-r_{\mathrm{ref}}|}{|r_{\mathrm{ref}}|}
\]

nếu \(r_{\mathrm{ref}}\neq0\). Khi nghiệm tham chiếu gần 0, sai số tương đối có thể không có ý nghĩa; khi đó nên báo cáo sai số tuyệt đối hoặc một thang dung sai hỗn hợp.

Một cách kiểm tra khác là so sánh hai biểu thức đại số tương đương trên một dải đầu vào, đặc biệt ở vùng mà dự đoán có triệt tiêu. Kết quả khác biệt lớn là tín hiệu để phân tích sâu hơn, không tự động chứng minh biểu thức nào đúng hơn nếu chưa có tham chiếu.

## 17. Ví dụ Python tổng hợp

Đoạn mã sau so sánh một số cách tính và kiểm tra dung sai:

~~~python
import math


def nearly_equal(a, b, abs_tol=1e-14, rel_tol=1e-10):
    return abs(a - b) <= max(
        abs_tol,
        rel_tol * max(abs(a), abs(b))
    )


def sqrt_one_plus_x_minus_one(x):
    # Stable form for x near zero.
    return x / (math.sqrt(1.0 + x) + 1.0)


x = 1e-16
naive = math.sqrt(1.0 + x) - 1.0
stable = sqrt_one_plus_x_minus_one(x)

print("naive:", naive)
print("stable:", stable)

print("expm1:", math.expm1(x))
print("log1p:", math.log1p(x))

print("comparison:", nearly_equal(0.1 + 0.2, 0.3))
~~~

Đoạn mã cho thấy công thức ổn định và hàm thư viện chuyên dụng giữ được thông tin tốt hơn trong một số miền đầu vào. Không nên kết luận rằng một công thức luôn ổn định trên mọi miền; cần phân tích miền sử dụng và kiểm thử biên.

## 18. Quy trình phân tích một biểu thức có nguy cơ triệt tiêu

Khi gặp biểu thức số đáng ngờ:

1. **Xác định miền đầu vào:** biểu thức có thể gần 0, rất lớn hoặc chứa hai số gần nhau không?
2. **Ước lượng độ lớn các hạng tử:** so sánh \(|a|\), \(|b|\) với \(|a-b|\).
3. **Kiểm tra độ điều kiện:** xác định đầu ra có nhạy với sai số đầu vào không.
4. **Xem thứ tự phép toán:** có phép cộng số nhỏ vào số lớn trước khi trừ lại không?
5. **Tìm biến đổi tương đương:** nhân liên hợp, dùng đồng nhất thức, logarit hoặc hàm thư viện chuyên dụng.
6. **Kiểm tra overflow/underflow:** đánh giá các giá trị trung gian, không chỉ kết quả cuối.
7. **So sánh với tham chiếu:** dùng độ chính xác cao hơn hoặc nghiệm giải tích nếu có.
8. **Đặt dung sai phù hợp:** căn cứ vào đơn vị và độ chính xác mà ứng dụng cần.

## 19. Lỗi thường gặp

- **Cho rằng số thập phân ngắn luôn biểu diễn chính xác:** nhiều phân số thập phân có biểu diễn nhị phân vô hạn.
- **So sánh số thực bằng dấu bằng tuyệt đối:** sai số biểu diễn có thể khiến hai giá trị toán học bằng nhau có biểu diễn khác nhau.
- **Nhầm machine epsilon với unit roundoff:** cần nêu rõ quy ước và định dạng.
- **Cho rằng mọi phép trừ gần nhau đều tự làm tròn sai:** toán hạng có thể đã mang sai số từ trước; phép trừ có thể còn chính xác theo bổ đề Sterbenz.
- **Bỏ qua điều kiện bài toán:** thuật toán ổn định không thể khôi phục thông tin không có trong dữ liệu đầu vào.
- **Tăng độ chính xác mà không đổi công thức:** công thức không ổn định vẫn có thể mất nhiều chữ số.
- **Cộng số theo thứ tự bất kỳ:** thứ tự cộng ảnh hưởng kết quả dấu phẩy động.
- **Bỏ qua tràn và hụt số:** kết quả có thể thành vô cực, số dưới chuẩn hoặc 0.
- **Dùng dung sai cố định cho mọi đại lượng:** dung sai cần phù hợp thang đo và yêu cầu.
- **Tin rằng biểu thức đại số tương đương luôn tương đương về số học:** thứ tự và cấu trúc phép toán ảnh hưởng sai số làm tròn.

## 20. Bài tập tự kiểm tra

**Bài 1.** Vì sao giá trị 0.1 thường không được biểu diễn chính xác trong dấu phẩy động nhị phân?

**Đáp án:** Vì phân số \(1/10\) có khai triển nhị phân vô hạn tuần hoàn. Định dạng hữu hạn phải làm tròn thành một số nhị phân gần đó.

**Bài 2.** Phân biệt sai số tuyệt đối và sai số tương đối.

**Đáp án:** Sai số tuyệt đối là độ lớn chênh lệch giữa giá trị gần đúng và giá trị thật. Sai số tương đối là sai số tuyệt đối chia cho độ lớn giá trị thật, nếu giá trị thật khác 0.

**Bài 3.** Vì sao phép tính \(a-b\) dễ mất chữ số có nghĩa khi a và b gần nhau?

**Đáp án:** Các chữ số đầu của hai toán hạng triệt tiêu, khiến kết quả nhỏ. Sai số tuyệt đối đã có trong mỗi toán hạng trở nên lớn so với kết quả, làm sai số tương đối tăng mạnh.

**Bài 4.** Biến đổi biểu thức \(\sqrt{1+x}-1\) để giảm triệt tiêu khi x gần 0.

**Đáp án:**

\[
\sqrt{1+x}-1
=\frac{x}{\sqrt{1+x}+1}.
\]

Biểu thức mới tránh trừ hai số gần bằng nhau.

**Bài 5.** Với binary64, khoảng cách giữa 1 và số biểu diễn kế tiếp lớn hơn 1 là bao nhiêu? Unit roundoff theo làm tròn gần nhất là bao nhiêu?

**Đáp án:**

\[
\varepsilon_{\mathrm{machine}}=2^{-52},
\qquad u=2^{-53}.
\]

Khoảng cách đến số biểu diễn kế tiếp và unit roundoff là hai đại lượng liên quan nhưng khác nhau theo hệ quy ước đã nêu.

**Bài 6.** Phân biệt điều kiện bài toán và độ ổn định thuật toán.

**Đáp án:** Điều kiện bài toán đo mức nhạy của kết quả thật với thay đổi nhỏ ở đầu vào. Độ ổn định thuật toán đo cách sai số số học phát sinh và được khuếch đại trong quá trình tính.

**Bài 7.** Vì sao hàm expm1(x) thường phù hợp hơn exp(x) - 1 khi x rất nhỏ?

**Đáp án:** Khi x gần 0, \(e^x\) gần 1 nên phép trừ 1 có thể làm mất chữ số có nghĩa. Hàm expm1 được thiết kế để tính trực tiếp \(e^x-1\) với độ chính xác tốt hơn trong vùng này.

**Bài 8.** Thuật toán Kahan summation giúp ích trong tình huống nào? Nó có khắc phục mọi sai số không?

**Đáp án:** Nó thường cải thiện độ chính xác khi cộng nhiều số có độ lớn khác nhau bằng cách theo dõi phần bị mất trong mỗi bước. Nó không khôi phục thông tin đã mất trước khi đầu vào được tạo ra và không sửa được bài toán có điều kiện kém.

Làm tròn là hệ quả tất yếu của việc biểu diễn số bằng hữu hạn bit. Mất chữ số và triệt tiêu trở nên nghiêm trọng khi kết quả nhỏ được tạo từ các đại lượng lớn gần nhau hoặc khi thứ tự tính toán làm mất thông tin. Hiểu sự khác nhau giữa sai số làm tròn, điều kiện bài toán và độ ổn định thuật toán giúp ta lựa chọn biểu thức, cấu trúc tính toán và tiêu chí kiểm tra phù hợp.
