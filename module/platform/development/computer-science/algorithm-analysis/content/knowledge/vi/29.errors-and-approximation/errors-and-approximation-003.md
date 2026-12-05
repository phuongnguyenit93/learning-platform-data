# Sai số cộng khác với sai số nhân

*Chương: Sai số và xấp xỉ*

Khi tính toán bằng số đo, số thực dấu phẩy động hoặc thuật toán xấp xỉ, kết quả thường không trùng hoàn toàn với giá trị đúng. Muốn đánh giá mức sai lệch, trước hết phải chọn cách đo phù hợp. Hai cách đo cơ bản là **sai số cộng** (additive error) và **sai số nhân** (multiplicative error).

Với giá trị đúng \(x\) và giá trị gần đúng \(\widehat{x}\):

- Sai số tuyệt đối là \(|\widehat{x}-x|\). Nó đo khoảng cách theo đơn vị của đại lượng.
- Sai số tương đối là \(|\widehat{x}-x|/|x|\), khi \(x\ne0\). Nó đo sai lệch so với độ lớn của giá trị đúng.

Một bảo đảm cộng thường có dạng:

\[
|\widehat{x}-x|\le\varepsilon,
\]

còn bảo đảm nhân thường có dạng:

\[
|\widehat{x}-x|\le\varepsilon |x|,
\]

hay tương đương với:

\[
(1-\varepsilon)|x|
\le|\widehat{x}|
\le(1+\varepsilon)|x|
\]

trong trường hợp giá trị và dấu được xử lý phù hợp. Với \(x>0\), ta thường viết gọn:

\[
(1-\varepsilon)x\le\widehat{x}\le(1+\varepsilon)x.
\]

Sai số cộng thích hợp khi một độ lệch cố định có ý nghĩa, chẳng hạn sai số vị trí không quá 1 mm. Sai số nhân thích hợp khi mức sai lệch nên tỷ lệ với quy mô, chẳng hạn sai số đo không quá 1% dù đại lượng là 10 hay 10 triệu. Hai cách đo có hành vi rất khác khi giá trị gần 0, khi cộng nhiều số hoặc khi nhân nhiều thừa số.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Phân biệt sai số cộng và sai số nhân giúp phát biểu đúng độ chính xác, phân tích sự lan truyền sai số và lựa chọn thuật toán số học phù hợp.

## 1. Giá trị đúng, giá trị gần đúng và sai số

Ký hiệu:

- \(x\): giá trị đúng hoặc giá trị tham chiếu được xem là đúng trong mô hình.
- \(\widehat{x}\): giá trị thuật toán trả về hoặc giá trị đo được.
- \(e=\widehat{x}-x\): sai lệch có dấu.
- \(E_{\mathrm{abs}}=|e|\): sai số tuyệt đối.

Sai số tuyệt đối:

\[
\boxed{E_{\mathrm{abs}}=|\widehat{x}-x|.}
\]

Nếu \(x=100\) và \(\widehat{x}=101\), sai số tuyệt đối bằng 1. Nếu \(x=1\,000\,000\) và \(\widehat{x}=1\,000\,001\), sai số tuyệt đối vẫn bằng 1.

Hai kết quả có cùng sai số tuyệt đối, nhưng mức độ chính xác tương đối rất khác nhau. Trong ví dụ thứ nhất, độ lệch bằng 1% giá trị đúng; trong ví dụ thứ hai, độ lệch chỉ bằng 0,0001%.

## 2. Sai số cộng (absolute/additive error)

Một bảo đảm sai số cộng có dạng:

\[
\boxed{|\widehat{x}-x|\le\varepsilon.}
\]

Ở đây \(\varepsilon\) có cùng đơn vị với \(x\). Ví dụ:

- Sai số vị trí không quá \(0{,}5\) mm.
- Sai số nhiệt độ không quá \(0{,}1^\circ C\).
- Sai số khoảng cách không quá 2 m.
- Sai số của một hàm số không vượt quá \(10^{-6}\) trên miền đã nêu.

Điểm mạnh của bảo đảm cộng là nó vẫn có ý nghĩa khi \(x=0\). Nếu giá trị đúng bằng 0, ta vẫn có thể yêu cầu:

\[
|\widehat{x}|\le\varepsilon.
\]

Tuy nhiên, một sai số cộng cố định có thể quá lỏng với đại lượng nhỏ và quá nghiêm với đại lượng rất lớn. Sai số 1 m là đáng kể khi đo một đoạn dài 2 m, nhưng có thể không đáng kể khi đo khoảng cách giữa hai thành phố.

## 3. Sai số nhân (relative/multiplicative error)

Với \(x\ne0\), sai số tương đối được định nghĩa:

\[
\boxed{
E_{\mathrm{rel}}=
\frac{|\widehat{x}-x|}{|x|}.
}
\]

Một bảo đảm sai số nhân thường được viết:

\[
E_{\mathrm{rel}}\le\varepsilon,
\]

hay:

\[
|\widehat{x}-x|\le\varepsilon |x|.
\]

Với \(x>0\), điều này tương đương:

\[
(1-\varepsilon)x\le\widehat{x}\le(1+\varepsilon)x.
\]

Ví dụ, sai số tương đối 1% cho:

- Giá trị đúng 100: sai số tuyệt đối tối đa 1.
- Giá trị đúng 10.000: sai số tuyệt đối tối đa 100.
- Giá trị đúng 0,01: sai số tuyệt đối tối đa 0,0001.

Sai số nhân tự điều chỉnh theo quy mô. Nó phù hợp với đại lượng dương có thể thay đổi nhiều bậc độ lớn, như thời gian chạy, khoảng cách, xác suất dương, giá trị hàm hoặc chi phí.

## 4. Vì sao sai số tương đối không dùng được tại 0?

Nếu \(x=0\), biểu thức:

\[
\frac{|\widehat{x}-x|}{|x|}
\]

không xác định vì mẫu số bằng 0.

Ngay cả khi \(x\) rất gần 0, một sai lệch tuyệt đối nhỏ cũng có thể tạo ra sai số tương đối rất lớn. Ví dụ:

\[
x=10^{-9},\qquad \widehat{x}=2\cdot10^{-9}.
\]

Sai số tuyệt đối là \(10^{-9}\), nhưng sai số tương đối là 100%.

Vì vậy, với đại lượng có thể bằng hoặc gần 0, cần cân nhắc:

- Dùng sai số tuyệt đối.
- Dùng cả ngưỡng tuyệt đối và tương đối.
- Đổi sang một đại lượng hoặc chuẩn hóa khác có ý nghĩa.
- Phát biểu sai số theo từng miền giá trị.

Không nên công bố một cận sai số tương đối toàn cục nếu miền đầu vào cho phép giá trị đúng bằng 0 mà chưa xử lý trường hợp này.

## 5. Bảo đảm hỗn hợp tuyệt đối–tương đối

Nhiều thư viện số và API dùng tiêu chuẩn hỗn hợp:

\[
\boxed{
|\widehat{x}-x|
\le \varepsilon_{\mathrm{abs}}
+\varepsilon_{\mathrm{rel}}|x|.
}
\]

Trong đó:

- \(\varepsilon_{\mathrm{abs}}\) là ngưỡng tuyệt đối.
- \(\varepsilon_{\mathrm{rel}}\) là ngưỡng tương đối.

Khi \(x\) gần 0, thành phần tuyệt đối bảo vệ phép so sánh khỏi chia cho một số rất nhỏ. Khi \(|x|\) lớn, thành phần tương đối cho phép sai số tuyệt đối tăng theo quy mô.

Ví dụ, đặt:

\[
\varepsilon_{\mathrm{abs}}=10^{-8},
\qquad
\varepsilon_{\mathrm{rel}}=10^{-6}.
\]

Nếu \(x=0\), sai số cho phép là \(10^{-8}\). Nếu \(x=1000\), sai số cho phép là:

\[
10^{-8}+10^{-6}\cdot1000
=0{,}00100001.
\]

Khi kiểm tra kết quả số, cần dùng đúng tiêu chuẩn mà bài toán yêu cầu; không thể tự thay sai số tuyệt đối bằng sai số tương đối hoặc ngược lại.

## 6. So sánh trực tiếp bằng ví dụ

Giả sử thuật toán trả về \(\widehat{x}\) cho giá trị đúng \(x\):

| Giá trị đúng \(x\) | Giá trị gần đúng \(\widehat{x}\) | Sai số tuyệt đối | Sai số tương đối |
|---:|---:|---:|---:|
| 100 | 101 | 1 | 1% |
| 10.000 | 10.001 | 1 | 0,01% |
| 0,01 | 0,02 | 0,01 | 100% |
| 0 | 0,01 | 0,01 | Không xác định |

Một ngưỡng cộng \(\varepsilon=0{,}01\) chấp nhận cả ba sai lệch có độ lớn không quá 0,01, bất kể quy mô giá trị đúng. Một ngưỡng nhân 1% lại cho phép sai số tuyệt đối khác nhau theo \(|x|\), và không thể áp dụng trực tiếp khi \(x=0\).

## 7. Lan truyền sai số qua phép cộng

Giả sử hai giá trị được biểu diễn gần đúng:

\[
\widehat{x}=x+\Delta_x,\qquad
\widehat{y}=y+\Delta_y.
\]

Khi cộng:

\[
\widehat{s}=\widehat{x}+\widehat{y}.
\]

Giá trị đúng:

\[
s=x+y.
\]

Sai lệch:

\[
\widehat{s}-s
=(x+\Delta_x+y+\Delta_y)-(x+y)
=\Delta_x+\Delta_y.
\]

Do bất đẳng thức tam giác:

\[
\boxed{
|\widehat{s}-s|
\le|\Delta_x|+|\Delta_y|.
}
\]

Đây là quy tắc lan truyền sai số cộng: các cận sai số tuyệt đối được cộng lại.

Với \(n\) số:

\[
\widehat{x_i}=x_i+\Delta_i,
\]

ta có:

\[
\widehat{S}-S=\sum_{i=1}^{n}\Delta_i
\]

và:

\[
\boxed{
|\widehat{S}-S|
\le\sum_{i=1}^{n}|\Delta_i|.
}
\]

Nếu mỗi số có sai số tuyệt đối không quá \(\varepsilon\), cận tổng đơn giản là \(n\varepsilon\).

## 8. Sai số tương đối của tổng

Từ cận tuyệt đối:

\[
|\widehat{S}-S|
\le\sum_i|\Delta_i|,
\]

với \(S\ne0\), ta suy ra:

\[
\frac{|\widehat{S}-S|}{|S|}
\le
\frac{\sum_i|\Delta_i|}{|S|}.
\]

Nếu mỗi số có sai số tương đối không quá \(\varepsilon\), nghĩa là:

\[
|\Delta_i|\le\varepsilon|x_i|,
\]

thì:

\[
\boxed{
\frac{|\widehat{S}-S|}{|S|}
\le
\varepsilon
\frac{\sum_i|x_i|}{|\sum_i x_i|}.
}
\]

Hệ số:

\[
\kappa_{\mathrm{sum}}
=\frac{\sum_i|x_i|}{|\sum_i x_i|}
\]

đo mức nhạy của phép cộng đối với nhiễu tương đối trên các số hạng. Nếu các số hạng cùng dấu, mẫu số gần bằng tổng độ lớn và hệ số gần 1. Nếu có triệt tiêu mạnh giữa số dương và âm, mẫu số có thể rất nhỏ và hệ số rất lớn.

## 9. Triệt tiêu số học và phép cộng các số gần nhau về độ lớn

Xét:

\[
x_1=1\,000\,000{,}01,\qquad
x_2=-1\,000\,000.
\]

Tổng đúng:

\[
S=0{,}01.
\]

Tổng độ lớn:

\[
|x_1|+|x_2|=2\,000\,000{,}01.
\]

Hệ số nhạy:

\[
\kappa_{\mathrm{sum}}
=\frac{2\,000\,000{,}01}{0{,}01}
\approx2\cdot10^8.
\]

Một nhiễu tương đối rất nhỏ ở từng số hạng có thể tạo ra sai lệch rất lớn so với tổng nhỏ sau triệt tiêu.

Đây là hiện tượng cancellation (triệt tiêu). Vấn đề không nhất thiết nằm ở phép cộng cuối cùng; dữ liệu đầu vào hoặc các giá trị trung gian đã chứa sai số có thể bị khuếch đại khi lấy hiệu hai số gần bằng nhau.

## 10. Lan truyền sai số qua phép nhân

Giả sử:

\[
\widehat{x}=x+\Delta_x,\qquad
\widehat{y}=y+\Delta_y.
\]

Tích gần đúng:

\[
\widehat{p}=\widehat{x}\widehat{y}.
\]

Khai triển:

\[
\widehat{p}
=(x+\Delta_x)(y+\Delta_y)
=xy+y\Delta_x+x\Delta_y+\Delta_x\Delta_y.
\]

Tích đúng là \(p=xy\). Sai lệch tuyệt đối:

\[
\boxed{
\widehat{p}-p
=y\Delta_x+x\Delta_y+\Delta_x\Delta_y.
}
\]

Do đó:

\[
|\widehat{p}-p|
\le |y||\Delta_x|
+|x||\Delta_y|
+|\Delta_x||\Delta_y|.
\]

Khác với phép cộng, sai số tuyệt đối của tích phụ thuộc vào độ lớn của cả hai thừa số. Một sai số nhỏ ở \(x\) có thể được nhân với \(|y|\), và ngược lại.

## 11. Sai số tương đối của tích

Với \(x,y\ne0\), viết sai số theo dạng nhân:

\[
\widehat{x}=x(1+\varepsilon_x),
\qquad
\widehat{y}=y(1+\varepsilon_y).
\]

Khi nhân:

\[
\widehat{p}
=xy(1+\varepsilon_x)(1+\varepsilon_y).
\]

Vì \(p=xy\), sai số tương đối có dấu là:

\[
\frac{\widehat{p}-p}{p}
=\varepsilon_x+\varepsilon_y
+\varepsilon_x\varepsilon_y.
\]

Nếu:

\[
|\varepsilon_x|\le\varepsilon,\qquad
|\varepsilon_y|\le\varepsilon,
\]

thì:

\[
\left|\frac{\widehat{p}-p}{p}\right|
\le2\varepsilon+\varepsilon^2.
\]

Khi \(\varepsilon\) nhỏ, thành phần bậc hai nhỏ hơn thành phần bậc nhất, nên sai số tương đối của tích xấp xỉ tổng sai số tương đối của các thừa số:

\[
E_{\mathrm{rel}}(xy)
\approx E_{\mathrm{rel}}(x)+E_{\mathrm{rel}}(y).
\]

Đây là lý do sai số nhân thường được dùng để phân tích chuỗi phép nhân và các đại lượng trải trên nhiều bậc độ lớn.

## 12. Tích của nhiều thừa số

Giả sử:

\[
\widehat{x_i}=x_i(1+\varepsilon_i)
\]

với mọi \(x_i\ne0\). Tích gần đúng:

\[
\widehat{P}
=\prod_{i=1}^{n}\widehat{x_i}
=\left(\prod_{i=1}^{n}x_i\right)
\left(\prod_{i=1}^{n}(1+\varepsilon_i)\right).
\]

Do đó, sai số tương đối có dấu:

\[
\boxed{
\frac{\widehat{P}-P}{P}
=\prod_{i=1}^{n}(1+\varepsilon_i)-1.
}
\]

Nếu \(|\varepsilon_i|\le\varepsilon\), với \(0\le\varepsilon<1\), một cận đơn giản là:

\[
\left|\frac{\widehat{P}-P}{P}\right|
\le(1+\varepsilon)^n-1
\]

khi xét trường hợp tất cả sai lệch cùng hướng là bất lợi nhất theo cận này.

Với \(\varepsilon\) nhỏ và \(n\varepsilon\) không quá lớn:

\[
(1+\varepsilon)^n-1
\approx n\varepsilon.
\]

Khi số phép nhân tăng, sai số nhân có thể tích lũy theo hệ số tích. Nếu các sai lệch có dấu khác nhau, chúng có thể bù trừ một phần, nhưng không nên dựa vào sự bù trừ đó trong một bảo đảm worst-case.

## 13. Ví dụ tích lũy sai số nhân

Giả sử mỗi bước nhân tạo ra sai lệch tương đối cùng chiều 1%:

\[
\widehat{x_i}=1{,}01x_i.
\]

Sau \(n\) bước, hệ số tổng là:

\[
(1{,}01)^n.
\]

Với \(n=10\):

\[
(1{,}01)^{10}\approx1{,}1046.
\]

Sai số tương đối tổng khoảng 10,46%, không phải đúng 10%.

Với \(n=100\):

\[
(1{,}01)^{100}\approx2{,}7048.
\]

Giá trị tính được lớn hơn giá trị đúng khoảng 170,48%. Ví dụ cho thấy cộng tuyến tính các tỷ lệ sai số chỉ là xấp xỉ khi sai số nhỏ và tổng số bước chưa làm tích số sai lệch tăng quá lớn.

## 14. Cộng sai số cộng và nhân sai số nhân

Có thể ghi nhớ hai quy tắc cơ bản:

| Phép toán | Mô hình sai số đầu vào | Cách lan truyền đơn giản |
|---|---|---|
| Cộng | \(\widehat{x_i}=x_i+\Delta_i\) | Sai số tuyệt đối cộng theo tổng \(\sum_i|\Delta_i|\) |
| Nhân | \(\widehat{x_i}=x_i(1+\varepsilon_i)\) | Hệ số sai lệch nhân thành \(\prod_i(1+\varepsilon_i)\) |

Các quy tắc trên mô tả lan truyền sai số đầu vào. Khi thực hiện bằng số thực dấu phẩy động, bản thân phép cộng hoặc phép nhân cũng có thể phát sinh làm tròn; cần cộng thêm sai số do từng phép toán.

Không nên áp dụng máy móc câu “cộng sai số tuyệt đối, nhân sai số tương đối” mà bỏ qua dấu, độ lớn toán hạng, triệt tiêu, số lượng phép toán và cách biểu diễn số.

## 15. Mô hình sai số dấu phẩy động

Trong số học dấu phẩy động, một phép toán cơ bản thường được mô hình hóa:

\[
\operatorname{fl}(a\circ b)
=(a\circ b)(1+\delta),
\qquad |\delta|\le u,
\]

trong đó:

- \(\circ\) là phép cộng, trừ, nhân hoặc chia được hỗ trợ.
- \(\operatorname{fl}\) là kết quả sau làm tròn.
- \(u\) là unit roundoff, phụ thuộc định dạng và quy tắc làm tròn.

Mô hình tương đối này áp dụng khi kết quả chính xác nằm trong miền chuẩn hóa và không có tràn hoặc underflow làm thay đổi giả định. Với kết quả bằng 0 hoặc rất gần vùng subnormal, cần dùng mô hình sai số tuyệt đối thích hợp hơn.

Trong định dạng IEEE 754 với làm tròn về số gần nhất, unit roundoff thường bằng một nửa khoảng cách tương đối giữa 1 và số dấu phẩy động kế tiếp lớn hơn 1. Ví dụ, với binary64:

\[
u=2^{-53}\approx1{,}11\cdot10^{-16}.
\]

Đây là độ chính xác của một phép toán cơ bản theo mô hình, không phải bảo đảm rằng toàn bộ chương trình có sai số chỉ bằng \(u\).

## 16. Sai số của một chuỗi phép nhân dấu phẩy động

Giả sử tính tích của \(n\) thừa số bằng \(n-1\) phép nhân dấu phẩy động, không tràn/underflow và mỗi phép nhân thỏa mô hình:

\[
\operatorname{fl}(a\cdot b)=ab(1+\delta_i),
\qquad|\delta_i|\le u.
\]

Kết quả cuối có dạng:

\[
\widehat{P}
=P\prod_{i=1}^{n-1}(1+\delta_i),
\]

với \(P=\prod_{i=1}^{n}x_i\) là tích chính xác của các đầu vào máy đã cho.

Đặt:

\[
\gamma_k=\frac{ku}{1-ku},
\qquad ku<1.
\]

Ta có cận chuẩn:

\[
\left|\prod_{i=1}^{k}(1+\delta_i)-1\right|
\le\gamma_k.
\]

Với \(k=n-1\):

\[
\boxed{
\frac{|\widehat{P}-P|}{|P|}
\le\gamma_{n-1}.
}
\]

Khi \(nu\ll1\), ta có \(\gamma_{n-1}\approx(n-1)u\). Đây là cận worst-case; sai số thực tế có thể nhỏ hơn, nhưng không nên giả định các lỗi làm tròn độc lập hoặc tự triệt tiêu nếu chưa có mô hình xác suất.

## 17. Sai số của phép cộng nhiều số dấu phẩy động

Xét tổng tuần tự:

\[
s=x_1+x_2+\cdots+x_n.
\]

Mỗi phép cộng được làm tròn. Trong mô hình chuẩn và giả sử không có overflow/underflow, một cận sai số tuyệt đối thường dùng là:

\[
|\widehat{s}-s|
\le\gamma_{n-1}\sum_{i=1}^{n}|x_i|.
\]

Nếu \(s\ne0\), chia hai vế cho \(|s|\):

\[
\frac{|\widehat{s}-s|}{|s|}
\le\gamma_{n-1}
\frac{\sum_i|x_i|}{|\sum_i x_i|}.
\]

Hệ số thứ hai chính là hệ số nhạy của phép cộng đã nêu trước đó. Vì vậy, sai số của tổng có thể lớn khi các số hạng triệt tiêu mạnh, ngay cả khi từng phép cộng chỉ làm tròn rất ít.

Nếu tổng có các số hạng cùng dấu, hệ số nhạy gần 1. Nếu có cả số dương và âm với tổng gần 0, hệ số có thể rất lớn.

## 18. Cộng tuần tự và cộng theo cặp

Với tổng \(n\) số, cộng tuần tự có độ sâu phép toán \(n-1\). Cận sai số làm tròn phụ thuộc \(\gamma_{n-1}\).

Nếu chia dãy thành các cặp, cộng từng cặp song song rồi tiếp tục cộng các tổng theo cây cân bằng, số tầng chỉ khoảng:

\[
\lceil\log_2 n\rceil.
\]

Trong một mô hình làm tròn tương tự, cận sai số của pairwise summation có dạng:

\[
|\widehat{s}-s|
\le\gamma_{\lceil\log_2 n\rceil}
\sum_i|x_i|
\]

với giả định triển khai cây và mô hình làm tròn tương ứng. Cận này thường tốt hơn cận tuần tự khi \(n\) lớn vì \(\log n\) nhỏ hơn \(n\).

Pairwise summation còn có depth song song thấp hơn. Tuy nhiên, kết quả dấu phẩy động có thể khác tổng tuần tự do thứ tự đặt ngoặc khác nhau. Nếu cần kết quả tái lập, cần cố định cấu trúc cây và môi trường thực thi.

## 19. Ví dụ triệt tiêu trong phép cộng dấu phẩy động

Xét ba giá trị:

\[
a=10^{16},\qquad b=-10^{16},\qquad c=1.
\]

Trong một định dạng dấu phẩy động có độ chính xác hữu hạn:

- Cách tính \((a+b)+c\) có thể cho 1 vì \(a+b\) triệt tiêu về 0 chính xác.
- Cách tính \(a+(b+c)\) có thể cho 0 nếu \(b+c\) bị làm tròn thành \(b\) trước khi cộng với \(a\).

Ví dụ này minh họa rằng phép cộng máy không có tính kết hợp tuyệt đối. Thứ tự tính có thể ảnh hưởng kết quả, dù phép cộng số thực toán học là kết hợp.

Nó cũng cho thấy sai số không chỉ phụ thuộc số phép toán mà còn phụ thuộc cấu trúc DAG và thứ tự thực hiện.

## 20. Sai số cộng trong thuật toán xấp xỉ

Một thuật toán xấp xỉ có thể bảo đảm:

\[
|\widehat{f(x)}-f(x)|\le\varepsilon.
\]

Đây là bảo đảm cộng. Ví dụ:

- Giá trị khoảng cách được ước lượng với sai số không quá 0,01.
- Nghiệm số của phương trình có residual hoặc sai số nghiệm được chặn bởi một ngưỡng tuyệt đối.
- Giá trị tích phân được ước lượng trong một khoảng cộng \(\varepsilon\).

Bảo đảm cộng đặc biệt hữu ích khi giá trị đúng có thể gần 0, hoặc khi ứng dụng có một dung sai đo cố định.

Tuy nhiên, với một hàm có giá trị rất lớn, \(\varepsilon\) cố định có thể là yêu cầu quá nghiêm. Khi giá trị thay đổi theo quy mô, bảo đảm tương đối có thể phù hợp hơn.

## 21. Sai số nhân trong thuật toán xấp xỉ

Với đại lượng không âm, thuật toán xấp xỉ thường bảo đảm:

\[
(1-\varepsilon)f(x)
\le\widehat{f(x)}
\le(1+\varepsilon)f(x).
\]

Đây là bảo đảm nhân hai phía. Một số bài toán tối thiểu hóa dùng:

\[
f(x)\le\widehat{f(x)}
\le(1+\varepsilon)f(x),
\]

nghĩa là nghiệm trả về khả thi và không đắt hơn \((1+\varepsilon)\) lần tối ưu.

Đây là dạng approximation ratio. Cần phân biệt nó với sai số làm tròn của số học:

- Approximation ratio so sánh chất lượng nghiệm thuật toán với optimum của bài toán.
- Relative numerical error so sánh giá trị tính gần đúng với giá trị toán học đúng.

Một thuật toán có thể có approximation ratio tốt nhưng vẫn tính các đại lượng nội bộ bằng số học gần đúng; ngược lại, một phép tính số học chính xác không đảm bảo thuật toán giải bài toán tối ưu.

## 22. Chọn loại sai số theo bài toán

| Tình huống | Thước đo thường phù hợp | Lý do |
|---|---|---|
| Tọa độ có dung sai mm | Sai số cộng | Đơn vị và dung sai cố định |
| Đại lượng dương trên nhiều bậc độ lớn | Sai số nhân | Tỷ lệ sai lệch quan trọng hơn khoảng cách tuyệt đối |
| Kết quả có thể bằng 0 | Sai số cộng hoặc hỗn hợp | Sai số tương đối không xác định tại 0 |
| Tính tổng có triệt tiêu | Sai số tuyệt đối và hệ số điều kiện | Sai số tương đối có thể bị khuếch đại |
| Tích nhiều thừa số dương | Sai số nhân | Sai lệch tương đối tích lũy theo tích các hệ số |
| Khoảng cách xấp xỉ trong đồ thị | Additive hoặc multiplicative guarantee theo yêu cầu | Tùy có chấp nhận lệch cố định hay tỷ lệ |
| Tối ưu hóa có giá trị mục tiêu dương | Approximation ratio | So sánh chi phí nghiệm với optimum |
| So sánh hai số gần 0 trong chương trình | Mixed absolute-relative tolerance | Tránh chia cho giá trị rất nhỏ |

Thước đo phải xuất phát từ yêu cầu của ứng dụng và hợp đồng thuật toán, không chỉ từ sự tiện lợi của công thức.

## 23. Sai số, độ ổn định và điều kiện của bài toán

Ba khái niệm cần phân biệt:

- **Sai số (error):** chênh lệch giữa kết quả tính và kết quả đúng.
- **Conditioning:** mức độ nhạy của bài toán toán học đối với nhiễu đầu vào.
- **Stability:** mức độ kiểm soát sai số do thuật toán số học tạo ra trong quá trình tính.

Một bài toán có thể nhạy (ill-conditioned): thay đổi đầu vào rất nhỏ nhưng kết quả đúng thay đổi lớn. Khi đó, thuật toán ổn định vẫn có thể cho kết quả có sai số tương đối lớn vì dữ liệu đầu vào đã bị nhiễu và bài toán khuếch đại nhiễu đó.

Ngược lại, một bài toán được điều kiện tốt có thể vẫn bị thuật toán không ổn định làm tăng sai số do cách tính.

Ví dụ tổng:

\[
f(x_1,\ldots,x_n)=\sum_i x_i
\]

có hệ số nhạy tương đối:

\[
\kappa_{\mathrm{sum}}
=\frac{\sum_i|x_i|}{|\sum_i x_i|}.
\]

Nếu tổng gần 0 do triệt tiêu, hệ số này lớn. Điều đó mô tả độ nhạy của bài toán tổng, không tự nó chứng minh thuật toán cộng cụ thể ổn định hay không ổn định.

## 24. Sai số cộng và nhân qua hàm biến đổi

Giả sử cần tính \(y=f(x)\), đầu vào có nhiễu nhỏ \(\Delta x\). Với hàm khả vi và \(\Delta x\) đủ nhỏ:

\[
f(x+\Delta x)
\approx f(x)+f'(x)\Delta x.
\]

Sai số tuyệt đối bậc nhất:

\[
|\Delta y|\approx|f'(x)|\,|\Delta x|.
\]

Nếu \(x\ne0\) và \(f(x)\ne0\), sai số tương đối bậc nhất:

\[
\frac{|\Delta y|}{|f(x)|}
\approx
\left|\frac{x f'(x)}{f(x)}\right|
\frac{|\Delta x|}{|x|}.
\]

Đại lượng:

\[
\kappa_f(x)=\left|\frac{x f'(x)}{f(x)}\right|
\]

được gọi là hệ số điều kiện tương đối cục bộ trong trường hợp một biến và các điều kiện trên thỏa mãn.

Nếu \(\kappa_f(x)\) lớn, một sai số tương đối nhỏ ở đầu vào có thể tạo ra sai số tương đối lớn ở đầu ra. Nếu \(f(x)=0\), công thức tương đối này không dùng được; cần phân tích theo sai số tuyệt đối hoặc một chuẩn khác.

## 25. Logarit biến sai số nhân thành sai số cộng

Với các đại lượng dương, phép nhân có thể được phân tích qua logarit:

\[
\log(xy)=\log x+\log y.
\]

Nếu:

\[
\widehat{x}=x(1+\varepsilon_x),
\]

thì:

\[
\log\widehat{x}-\log x
=\log(1+\varepsilon_x).
\]

Khi \(|\varepsilon_x|\) nhỏ:

\[
\log(1+\varepsilon_x)\approx\varepsilon_x.
\]

Vì vậy, sai số tương đối nhỏ trong miền giá trị dương tương ứng gần với sai số cộng trong miền logarit. Điều này hữu ích khi:

- Dữ liệu trải trên nhiều bậc độ lớn.
- Tính tích của nhiều thừa số.
- Mô hình hóa tăng trưởng theo tỷ lệ.
- So sánh các hệ số nhân hoặc xác suất rất nhỏ.

Tuy nhiên, logarit không áp dụng trực tiếp cho giá trị âm hoặc 0; cần xử lý dấu và miền xác định riêng.

## 26. Sai số một phía và bảo đảm khoảng

Không phải mọi bài toán chỉ cần độ lớn sai số đối xứng. Có trường hợp chỉ quan tâm thuật toán không đánh giá thấp hoặc không vượt quá một ngưỡng.

Ví dụ:

- Cận dưới của khoảng cách phải không lớn hơn khoảng cách thật.
- Cận trên của chi phí phải không nhỏ hơn chi phí thật.
- Một nghiệm tối thiểu hóa phải có chi phí không vượt quá \((1+\varepsilon)\) lần optimum.

Một bảo đảm khoảng có dạng:

\[
L\le x\le U.
\]

Nếu thuật toán trả trung điểm:

\[
\widehat{x}=(L+U)/2,
\]

thì sai số tuyệt đối không vượt:

\[
\frac{U-L}{2}.
\]

Nếu \(L>0\), có thể chuyển sang một cận tương đối bằng cách so sánh độ rộng khoảng với quy mô của \(L\) hoặc \(U\), nhưng phải nêu rõ mẫu số dùng trong định nghĩa.

## 27. Cách kiểm tra sai số trong chương trình

Khi kiểm tra một kết quả gần đúng:

1. Tạo hoặc lấy giá trị tham chiếu đủ chính xác.
2. Tính sai lệch có dấu \(\widehat{x}-x\).
3. Tính sai số tuyệt đối.
4. Nếu \(x\ne0\), tính sai số tương đối.
5. Nếu \(x\) gần 0, dùng ngưỡng tuyệt đối hoặc tiêu chuẩn hỗn hợp.
6. Kiểm tra dấu và điều kiện một phía nếu bài toán yêu cầu.
7. Kiểm tra nhiều thang giá trị, không chỉ một bộ dữ liệu.
8. Kiểm tra trường hợp triệt tiêu và giá trị rất nhỏ.

Một phép so sánh phổ biến:

\[
|\widehat{x}-x|
\le \varepsilon_{\mathrm{abs}}
+\varepsilon_{\mathrm{rel}}|x|.
\]

Trong code, cần chú ý kiểu dữ liệu của phép tính sai số. Nếu trừ hai số quá lớn hoặc tính chuẩn bằng cùng định dạng thiếu chính xác, chính bước kiểm tra cũng có thể tràn hoặc làm tròn.

## 28. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Gọi sai số tuyệt đối là phần trăm | Sai số tuyệt đối có đơn vị, không phải tỷ lệ | Dùng đúng định nghĩa và đơn vị |
| Chia cho giá trị đúng bằng 0 để tính sai số tương đối | Biểu thức không xác định | Dùng sai số cộng hoặc tiêu chuẩn hỗn hợp |
| Coi sai số cộng 1 là như nhau ở mọi quy mô | Mức ảnh hưởng tương đối thay đổi | Báo cả absolute và relative error khi thích hợp |
| Cộng các tỷ lệ sai số qua nhiều phép nhân mà không xét tích | Sai số nhân thực sự tạo tích các hệ số | Dùng \(\prod_i(1+\varepsilon_i)-1\) |
| Cộng sai số tương đối của các số hạng rồi bỏ hệ số triệt tiêu | Tổng có thể gần 0 | Dùng \(\kappa_{\mathrm{sum}}\) |
| Giả định sai số làm tròn tự triệt tiêu | Worst-case có thể cùng chiều | Dùng cận xác định hoặc nêu mô hình xác suất |
| Nhầm condition number với stability | Một đại lượng thuộc bài toán, một đại lượng thuộc thuật toán | Phân tích riêng conditioning và backward/forward error |
| Nhầm approximation ratio với numerical relative error | Một cái so sánh nghiệm với optimum, một cái so sánh số gần đúng với giá trị đúng | Nêu rõ đối tượng so sánh |
| Dùng ngưỡng tương đối duy nhất gần 0 | Ngưỡng tuyệt đối tiến về 0 | Dùng mixed tolerance hoặc miền giá trị riêng |
| Bỏ qua overflow/underflow trong mô hình dấu phẩy động | Mô hình tương đối chuẩn có thể không còn đúng | Kiểm tra miền biểu diễn và dùng mô hình thích hợp |

## 29. Quy trình chọn và phân tích thước đo sai số

Khi thiết kế hoặc đánh giá một thuật toán gần đúng:

1. **Xác định giá trị tham chiếu.** Giá trị đúng là nghiệm toán học, nghiệm tối ưu hay kết quả độ chính xác cao?
2. **Xác định miền giá trị.** Kết quả có thể bằng 0, gần 0, âm hoặc trải trên nhiều bậc độ lớn không?
3. **Chọn thước đo.** Sai số tuyệt đối, tương đối, hỗn hợp, một phía hay khoảng?
4. **Nêu đơn vị và ngưỡng.** \(\varepsilon_{\mathrm{abs}}\) có cùng đơn vị với kết quả; \(\varepsilon_{\mathrm{rel}}\) không có đơn vị.
5. **Phân tích phép toán.** Cộng làm sai số tuyệt đối cộng dồn; nhân làm hệ số sai lệch nhân dồn.
6. **Tính điều kiện.** Kiểm tra bài toán có khuếch đại nhiễu đầu vào hay không.
7. **Phân tích làm tròn.** Dùng unit roundoff và cận \(\gamma_n\) khi mô hình dấu phẩy động phù hợp.
8. **Xem xét cấu trúc tính toán.** Thứ tự cộng, cây reduction và số bước có thể ảnh hưởng sai số.
9. **Tính cận đầu ra.** Phân biệt bảo đảm numerical error với approximation ratio.
10. **Kiểm tra biên.** Bao gồm 0, giá trị rất nhỏ/lớn, triệt tiêu, overflow và underflow.
11. **Đo thực nghiệm.** Báo sai số lớn nhất, phân vị hoặc phân phối theo tập đầu vào.
12. **Công bố giả định.** Nêu định dạng số, quy tắc làm tròn, miền đầu vào và loại bảo đảm.

## 30. Bài tập tự kiểm tra

### Bài 1

Giá trị đúng là 200, kết quả gần đúng là 202. Sai số tuyệt đối và tương đối là bao nhiêu?

**Đáp án:** Sai số tuyệt đối là 2; sai số tương đối là \(2/200=1\%\).

### Bài 2

Một thuật toán bảo đảm \(|\widehat{x}-x|\le0{,}01\). Đây là bảo đảm cộng hay nhân?

**Đáp án:** Bảo đảm sai số cộng (tuyệt đối), vì ngưỡng 0,01 không phụ thuộc \(|x|\).

### Bài 3

Nếu hai thừa số có sai số tương đối có dấu \(\varepsilon_x=0{,}01\) và \(\varepsilon_y=0{,}02\), sai số tương đối của tích theo mô hình chính xác là bao nhiêu?

**Đáp án:**

\[
(1{,}01)(1{,}02)-1=0{,}0302=3{,}02\%.
\]

### Bài 4

Vì sao tổng \(10^8+(-10^8+1)\) có thể nhạy với sai số đầu vào?

**Đáp án:** Hai số hạng lớn gần triệt tiêu, tạo tổng nhỏ. Hệ số \(\sum|x_i|/|\sum x_i|\) lớn, nên nhiễu nhỏ tương đối ở từng số hạng có thể trở thành sai số lớn tương đối ở tổng.

### Bài 5

Với chuỗi \(k\) phép nhân dấu phẩy động, unit roundoff \(u\) và \(ku<1\), cận chuẩn thường dùng cho sai số tương đối là gì?

**Đáp án:**

\[
\gamma_k=\frac{ku}{1-ku}.
\]

### Bài 6

Khi giá trị đúng bằng 0, nên dùng sai số tương đối hay tuyệt đối?

**Đáp án:** Sai số tương đối không xác định. Dùng sai số tuyệt đối hoặc tiêu chuẩn hỗn hợp.

### Bài 7

Approximation ratio \((1+\varepsilon)\) có đồng nghĩa với sai số số học tương đối không?

**Đáp án:** Không. Approximation ratio so sánh chất lượng nghiệm với optimum; numerical relative error so sánh giá trị tính gần đúng với giá trị toán học đúng.

## 31. Kết luận

Sai số cộng đo độ lệch theo đơn vị tuyệt đối:

\[
|\widehat{x}-x|\le\varepsilon,
\]

trong khi sai số nhân đo độ lệch theo tỷ lệ:

\[
|\widehat{x}-x|\le\varepsilon|x|.
\]

Sai số cộng vẫn có nghĩa khi giá trị đúng bằng 0; sai số nhân thích hợp khi độ chính xác cần tỷ lệ với quy mô nhưng không xác định tại 0. Qua phép cộng, các cận sai số tuyệt đối được cộng lại; qua phép nhân, các hệ số sai lệch tương đối được nhân lại. Triệt tiêu có thể khuếch đại sai số tương đối của tổng, còn chuỗi phép nhân có thể làm sai số tương đối tích lũy.

Trong số học dấu phẩy động, unit roundoff và các cận \(\gamma_n\) giúp định lượng sai số làm tròn, nhưng phải kiểm tra giả định về overflow, underflow và độ lớn kết quả. Cũng cần phân biệt sai số số học, độ nhạy của bài toán và tỷ lệ xấp xỉ của thuật toán tối ưu. Khi chọn đúng thước đo, mô hình lan truyền và miền áp dụng, ta có thể phát biểu bảo đảm chính xác và đánh giá công bằng chất lượng của thuật toán.
